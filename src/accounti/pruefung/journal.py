"""Das Journal — fortlaufend, nur anfügbar, jeder Eintrag an seinen Vorgänger gekettet.

Jeder Eintrag trägt laufende Nummer, Zeitpunkt, Person, Vorgang, Objekt und den
Stand vorher/nachher als kanonisches JSON (alle Spalten der Zeile, Beträge mit der
Skala ihrer Spalte). Der Hash ist SHA-256 über alle Felder außer dem Hash selbst —
inklusive Vorgänger-Hash. So fällt auf (``pruefe_journal``):

* ein veränderter Eintrag (Hash stimmt nicht),
* ein entfernter oder eingeschobener Eintrag (Nummer oder Verkettung),
* eine Buchung oder ein Beleg, der an accounti vorbei geändert, gelöscht oder
  angelegt wurde (Abgleich des Bestands mit dem letzten Stand im Journal) — damit
  fällt auch ein am Ende abgeschnittenes Journal auf, solange die Daten noch da sind,
* eine solche Änderung auch dann, wenn ein späterer regulärer Vorgang die Zeile
  wieder ins Journal gebracht hat (Verlauf: Vorher-Stand = letzter Nachher-Stand),
* ein Stornovermerk ohne zurückzeigende Stornobuchung.

Vor dem Lesen holt jede schreibende Transaktion die Schreibsperre (``schreibsperre``):
Prüfung, Nummernvergabe und Schreiben sind so atomar gegenüber anderen Schreibern.

Angefügt wird über die Verbindung der laufenden Transaktion: Ein Rollback nimmt
Vorgang und Eintrag gemeinsam zurück. Die Einträge zu Buchungen, Belegen,
Zahlungsläufen und Abschlüssen entstehen von selbst (``ereignisse``); ``schreibe``
ist für Vorgänge ohne eigene Zeile (Export, Verfahrensdokumentation).
"""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import Column, Connection, Float, Numeric, Table, insert, select, text
from sqlalchemy.orm import Session

from accounti.db.tabellen import BelegRow, BuchungssatzRow, VerrechnungRow
from accounti.db.tabellen_abschluss import AbschlussRow
from accounti.db.tabellen_kontierung import KontierungsregelRow
from accounti.db.tabellen_pruefung import JournalRow, PeriodenabschlussRow
from accounti.models.pruefung import Journaleintrag
from accounti.pruefung.person import aktuelle_person, kontext

GENESIS = "0" * 64
PERSON_LAENGE = 100
GRUND_LAENGE = 500
BEZUG_LAENGE = 100
# Postgres: Nummernvergabe serialisieren (beliebige, feste Schlüsselzahl)
_SPERRSCHLUESSEL = 7_202_610


def kanonisch(daten: Mapping[str, Any] | None) -> str | None:
    if daten is None:
        return None
    return json.dumps(daten, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _allgemein(wert: Any) -> Any:
    if wert is None or isinstance(wert, bool | int | str):
        return wert
    if isinstance(wert, datetime | date):
        return wert.isoformat()
    return str(wert)


def _umwandler(spalte: Column[Any]) -> Callable[[Any], Any]:
    """Wie ein Spaltenwert normiert wird — je Spaltentyp einmal bestimmt."""
    typ = spalte.type
    if isinstance(typ, Float):
        return lambda wert: None if wert is None else float(wert)
    if isinstance(typ, Numeric):
        skala = typ.scale

        def zahl(wert: Any) -> Any:
            if wert is None:
                return None
            d = Decimal(str(wert))
            return f"{d:.{skala}f}" if skala is not None else str(d)

        return zahl
    return _allgemein


def _wert(spalte: Column[Any], wert: Any) -> Any:
    """Spaltenwert so, dass Python-Stand und Datenbankstand gleich aussehen."""
    return _umwandler(spalte)(wert)


_SPALTEN: dict[tuple[int, frozenset[str]], list[tuple[str, Callable[[Any], Any]]]] = {}


def schnappschuss(
    tabelle: Table, zeile: Mapping[Any, Any], ohne: Iterable[str] = ()
) -> dict[str, Any]:
    """Alle Spalten einer Zeile, normiert — ohne die genannten."""
    weg = frozenset(ohne)
    schluessel = (id(tabelle), weg)
    spalten = _SPALTEN.get(schluessel)
    if spalten is None:
        spalten = [
            (s.name, _umwandler(s)) for s in tabelle.columns if s.name not in weg
        ]
        _SPALTEN[schluessel] = spalten
    return {name: f(zeile[name]) for name, f in spalten if name in zeile}


def _hash(daten: Mapping[str, Any]) -> str:
    roh = json.dumps(daten, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(roh.encode()).hexdigest()


def eintrag_hash(e: Journaleintrag) -> str:
    return _hash(e.model_dump(mode="json", exclude={"hash"}))


def journal_vorhanden(verbindung: Connection) -> bool:
    """Gibt es die Tabelle? (Eine Datenbank von vor Baustein 7 hat sie nicht.)"""
    if verbindung.info.get("accounti_journal"):
        return True
    da = verbindung.dialect.has_table(verbindung, JournalRow.__tablename__)
    if da:
        verbindung.info["accounti_journal"] = True
    return bool(da)


# SQLite: Tabelle, deren leeres UPDATE die Schreibsperre holt (Name → Spalte)
_SCHREIBSPERRE = {"buchungssaetze": "id", "journal": "nr"}


def schreibsperre(verbindung: Connection) -> None:
    """Die Schreibsperre der Transaktion holen — bevor geprüft und gelesen wird.

    Prüfen (gespeicherter Stand, Monats- und Jahressperre, höchste Journalnummer) und
    Schreiben müssen atomar sein; sonst ändert ein zweiter Schreiber den geprüften
    Stand dazwischen. SQLite: ein UPDATE ohne Treffer holt die RESERVED-Sperre (auch
    in einem Savepoint) — andere Schreiber warten bis zum Ende der Transaktion
    (busy timeout) und scheitern dann mit „database is locked“. PostgreSQL: dieselbe
    transaktionsweite Advisory-Sperre wie die Nummernvergabe. Wiederholt aufrufbar.
    """
    dialekt = verbindung.dialect.name
    if dialekt == "postgresql":  # pragma: no cover — nur Postgres
        verbindung.execute(text(f"SELECT pg_advisory_xact_lock({_SPERRSCHLUESSEL})"))
        return
    if dialekt != "sqlite":  # pragma: no cover — andere Datenbanken
        return
    tabelle = verbindung.info.get("accounti_sperrtabelle")
    if tabelle is None:
        tabelle = next(
            (
                name
                for name in _SCHREIBSPERRE
                if verbindung.dialect.has_table(verbindung, name)
            ),
            None,
        )
        if tabelle is None:
            return
        verbindung.info["accounti_sperrtabelle"] = tabelle
    spalte = _SCHREIBSPERRE[tabelle]
    verbindung.exec_driver_sql(f"UPDATE {tabelle} SET {spalte} = {spalte} WHERE 0")


@dataclass
class Vorgang:
    """Ein Journaleintrag, bevor er Nummer und Hash bekommt."""

    vorgang: str
    objekt_typ: str
    objekt_id: str
    vorher: dict[str, Any] | None = None
    nachher: dict[str, Any] | None = None
    grund: str | None = None
    bezug: str | None = None
    person: str | None = None


def _kurz(wert: str | None, laenge: int) -> str | None:
    return wert[:laenge] if wert is not None else None


UNGEPRUEFT = " (ungeprüft)"
_BENUTZER_GEMERKT = "accounti_benutzer_eingerichtet"
_BENUTZER_FRIST = 60.0  # Sekunden — neue Benutzer gelten spätestens danach


def benutzer_eingerichtet(verbindung: Connection) -> bool:
    """Gehört die Datenbank zu einer Benutzerverwaltung (Baustein 10a)?

    Ja, wenn sie an eine Systemdatenbank gebunden ist (Merker
    ``benutzerverwaltung``, gesetzt bei der Rollenvergabe bzw. der ersten
    Rechteprüfung) oder selbst Benutzer hat. Je Verbindung eine Minute gemerkt."""
    gemerkt = verbindung.info.get(_BENUTZER_GEMERKT)
    jetzt = time.monotonic()
    if gemerkt is not None and jetzt - gemerkt[1] < _BENUTZER_FRIST:
        return bool(gemerkt[0])
    da = False
    if verbindung.dialect.has_table(verbindung, "auth_merker"):
        da = (
            verbindung.execute(
                text(
                    "SELECT 1 FROM auth_merker WHERE schluessel = 'benutzerverwaltung'"
                )
            ).first()
            is not None
        )
    if not da and verbindung.dialect.has_table(verbindung, "auth_benutzer"):
        da = (
            verbindung.execute(text("SELECT 1 FROM auth_benutzer LIMIT 1")).first()
            is not None
        )
    verbindung.info[_BENUTZER_GEMERKT] = (da, jetzt)
    return da


def fuege_an(verbindung: Connection, vorgaenge: list[Vorgang]) -> list[Journaleintrag]:
    """Hängt die Vorgänge in dieser Reihenfolge an das Journal an."""
    if not vorgaenge:
        return []
    schreibsperre(verbindung)  # erst sperren, dann die höchste Nummer lesen
    letzter = verbindung.execute(
        select(JournalRow.nr, JournalRow.hash).order_by(JournalRow.nr.desc()).limit(1)
    ).first()
    nr, vorgaenger = (letzter[0], letzter[1]) if letzter else (0, GENESIS)
    ctx = kontext()
    jetzt = datetime.now()
    # der Zeitpunkt so, wie ihn eintrag_hash serialisiert — einmal je Aufruf
    vorlage = Journaleintrag(
        zeitpunkt=jetzt, person="", vorgang="", objekt_typ="", objekt_id=""
    )
    zeit = vorlage.model_dump(mode="json")["zeitpunkt"]
    # nicht über Rolle und Einmalcode bestätigt (Läufe, Importe, Freitext): mit
    # eingerichteten Benutzern gekennzeichnet — auch eine Person, die der Vorgang
    # selbst mitbringt (Protokoll, geprueft_von), sonst ließe sie sich vorschieben
    ungeprueft = not ctx.geprueft and benutzer_eingerichtet(verbindung)

    def gekennzeichnet(name: str) -> str:
        if ungeprueft:
            return name[: PERSON_LAENGE - len(UNGEPRUEFT)] + UNGEPRUEFT
        return name[:PERSON_LAENGE]

    person = gekennzeichnet(ctx.person or aktuelle_person())
    zeilen = []
    for v in vorgaenge:
        nr += 1
        daten = {
            "nr": nr,
            "zeitpunkt": zeit,
            "person": gekennzeichnet(v.person) if v.person else person,
            "vorgang": v.vorgang,
            "objekt_typ": v.objekt_typ,
            "objekt_id": v.objekt_id,
            "vorher": kanonisch(v.vorher),
            "nachher": kanonisch(v.nachher),
            "grund": _kurz(v.grund if v.grund is not None else ctx.grund, GRUND_LAENGE),
            "bezug": _kurz(v.bezug if v.bezug is not None else ctx.bezug, BEZUG_LAENGE),
            "vorgaenger_hash": vorgaenger,
        }
        vorgaenger = _hash(daten)  # wie eintrag_hash, ohne Modell je Eintrag
        zeilen.append({**daten, "zeitpunkt": jetzt, "hash": vorgaenger})
    verbindung.execute(insert(JournalRow), zeilen)
    return [Journaleintrag.model_construct(**z) for z in zeilen]


def schreibe(
    session: Session,
    vorgang: str,
    objekt_typ: str,
    objekt_id: str,
    *,
    vorher: dict[str, Any] | None = None,
    nachher: dict[str, Any] | None = None,
    grund: str | None = None,
    bezug: str | None = None,
    person: str | None = None,
) -> Journaleintrag | None:
    """Ein Vorgang ohne eigene Zeile (z.B. Export) — ``None`` ohne Journal-Tabelle."""
    session.flush()
    verbindung = session.connection()
    if not journal_vorhanden(verbindung):
        return None
    (e,) = fuege_an(
        verbindung,
        [
            Vorgang(
                vorgang, objekt_typ, objekt_id, vorher, nachher, grund, bezug, person
            )
        ],
    )
    return e


# ---------------------------------------------------------------------------
# Lesen
# ---------------------------------------------------------------------------


def _eintrag(r: JournalRow) -> Journaleintrag:
    return Journaleintrag.model_validate(
        {f: getattr(r, f) for f in Journaleintrag.model_fields}
    )


def lade_journal(
    session: Session,
    *,
    von: date | None = None,
    bis: date | None = None,
    objekt_id: str | None = None,
    vorgang: str | None = None,
) -> list[Journaleintrag]:
    """Einträge in Nummernfolge; ``objekt_id`` als Anfang (z.B. 8 Zeichen)."""
    query = session.query(JournalRow).order_by(JournalRow.nr)
    if von is not None:
        query = query.filter(
            JournalRow.zeitpunkt >= datetime.combine(von, datetime.min.time())
        )
    if bis is not None:
        query = query.filter(
            JournalRow.zeitpunkt <= datetime.combine(bis, datetime.max.time())
        )
    if objekt_id is not None:
        query = query.filter(JournalRow.objekt_id.like(f"{objekt_id.lower()}%"))
    if vorgang is not None:
        query = query.filter(JournalRow.vorgang == vorgang)
    return [_eintrag(r) for r in query.all()]


def lade_eintrag(session: Session, nr: int) -> Journaleintrag | None:
    r = session.get(JournalRow, nr)
    return _eintrag(r) if r is not None else None


# ---------------------------------------------------------------------------
# Prüfen
# ---------------------------------------------------------------------------

# Objekte, deren Bestand mit dem Journal abgeglichen wird
BESTAND: dict[str, Table] = {
    "buchung": BuchungssatzRow.__table__,  # type: ignore[dict-item]
    "beleg": BelegRow.__table__,  # type: ignore[dict-item]
    # gelernte Regeln buchen künftig automatisch — eine an accounti vorbei geänderte
    # Regel soll auffallen (Baustein 10b)
    "kontierungsregel": KontierungsregelRow.__table__,  # type: ignore[dict-item]
    "verrechnung": VerrechnungRow.__table__,  # type: ignore[dict-item]
}


def _bestandstabellen(verbindung: Connection) -> list[tuple[str, Table]]:
    """Nur vorhandene Tabellen — vor der Migration fehlt etwa ``kontierungsregeln``."""
    return [
        (typ, tabelle)
        for typ, tabelle in BESTAND.items()
        if verbindung.dialect.has_table(verbindung, tabelle.name)
    ]


# Vorgänge der Bestandsübernahme — nur vor dem ersten regulären Eintrag zulässig
UEBERNAHMEN = frozenset({"bestand_uebernommen", "sperre_uebernommen"})


class UebernahmeError(ValueError):
    """Bestand lässt sich nur übernehmen, solange das Journal sonst leer ist."""


@dataclass(frozen=True)
class Journalbefund:
    # luecke, verkettung, veraendert, kopf, ohne_eintrag, abweichung, fehlt, verlauf,
    # storno, uebernahme
    art: str
    text: str
    nr: int | None = None
    objekt: str | None = None


@dataclass
class Journalpruefung:
    anzahl: int = 0
    kopf_nr: int = 0
    kopf_hash: str = GENESIS
    befunde: list[Journalbefund] = field(default_factory=list)
    vorhanden: bool = True

    @property
    def in_ordnung(self) -> bool:
        return self.vorhanden and not self.befunde


def _pruefe_kette(eintraege: list[Journaleintrag], p: Journalpruefung) -> None:
    vorher, erwartet = GENESIS, 1
    for e in eintraege:
        if e.nr != erwartet:
            luecke = f"{erwartet} bis {e.nr - 1}" if e.nr - 1 > erwartet else erwartet
            p.befunde.append(
                Journalbefund("luecke", f"Eintrag {luecke} fehlt", nr=e.nr)
            )
        if e.vorgaenger_hash != vorher:
            p.befunde.append(
                Journalbefund(
                    "verkettung",
                    f"Eintrag {e.nr}: Verkettung zum Vorgänger gebrochen",
                    nr=e.nr,
                )
            )
        if eintrag_hash(e) != e.hash:
            p.befunde.append(
                Journalbefund("veraendert", f"Eintrag {e.nr} wurde verändert", nr=e.nr)
            )
        vorher, erwartet = e.hash, e.nr + 1


def _pruefe_kopf(
    eintraege: list[Journaleintrag], kopf: str, p: Journalpruefung
) -> None:
    nr_text, _, erwartet = kopf.partition(":")
    if not nr_text.strip().isdigit() or not erwartet.strip():
        p.befunde.append(Journalbefund("kopf", f"Anker {kopf!r}: erwartet NR:HASH"))
        return
    nr = int(nr_text)
    gefunden = next((e for e in eintraege if e.nr == nr), None)
    if gefunden is None:
        p.befunde.append(Journalbefund("kopf", f"Eintrag {nr} des Ankers fehlt", nr=nr))
    elif not gefunden.hash.startswith(erwartet.strip().lower()):
        p.befunde.append(
            Journalbefund(
                "kopf", f"Eintrag {nr} hat nicht mehr den notierten Hash", nr=nr
            )
        )


def _pruefe_uebernahmen(eintraege: list[Journaleintrag], p: Journalpruefung) -> None:
    """Eine Übernahme nach dem ersten regulären Eintrag hat einen Bestand für in
    Ordnung erklärt, der an accounti vorbei entstand — das meldet die Prüfung."""
    erster = next((e for e in eintraege if e.vorgang not in UEBERNAHMEN), None)
    if erster is None:
        return
    for e in eintraege:
        if e.nr > erster.nr and e.vorgang in UEBERNAHMEN:
            p.befunde.append(
                Journalbefund(
                    "uebernahme",
                    f"Eintrag {e.nr}: {e.objekt_typ} {e.objekt_id[:8]} nachträglich "
                    f"übernommen ({e.vorgang}, {e.person}) — nach dem ersten "
                    f"regulären Eintrag {erster.nr}; was danach ohne Eintrag war, "
                    "entstand an accounti vorbei",
                    nr=e.nr,
                    objekt=f"{e.objekt_typ} {e.objekt_id}",
                )
            )


def _als_objekt(text: str) -> dict[str, Any] | None:
    """Vorher/Nachher als Objekt — ``None``, wenn es kein JSON-Objekt ist."""
    try:
        wert = json.loads(text)
    except ValueError:
        return None
    return wert if isinstance(wert, dict) else None


def _pruefe_staende(eintraege: list[Journaleintrag], p: Journalpruefung) -> None:
    """Vorher und Nachher sind JSON-Objekte — sonst ein Befund statt eines Absturzes."""
    for e in eintraege:
        for name, stand in (("Vorher", e.vorher), ("Nachher", e.nachher)):
            if stand is not None and _als_objekt(stand) is None:
                p.befunde.append(
                    Journalbefund(
                        "unlesbar",
                        f"Eintrag {e.nr} ({e.vorgang}): {name}-Stand ist kein "
                        "JSON-Objekt",
                        nr=e.nr,
                        objekt=e.objekt_id,
                    )
                )


def letzter_stand(eintraege: list[Journaleintrag]) -> dict[tuple[str, str], Any]:
    """Je Objekt der letzte Stand laut Journal — ``None`` nach dem Verwerfen."""
    stand: dict[tuple[str, str], Any] = {}
    for e in eintraege:
        if e.objekt_typ not in BESTAND:
            continue
        schluessel = (e.objekt_typ, e.objekt_id)
        if e.nachher is not None:
            stand[schluessel] = _als_objekt(e.nachher) or {}
        elif e.vorher is not None:
            stand[schluessel] = None
    return stand


def _unterschiede(alt: Mapping[str, Any], neu: Mapping[str, Any]) -> list[str]:
    return [
        f"{k}: {alt.get(k)!r} → {neu.get(k)!r}"
        for k in sorted(set(alt) | set(neu))
        if alt.get(k) != neu.get(k)
    ]


# Objekte, deren Einträge nur die geänderten Felder tragen (Einstellungen als
# Punkt-Pfade, Baustein 10c P4b, D27): Der Stand wird je Schlüssel fortgeschrieben
TEILSTAENDE = frozenset({"einstellung", "einstellungsantrag", "einstellungsstandard"})


def _teilunterschiede(
    bisher: Mapping[str, Any], vorher: Mapping[str, Any]
) -> list[str]:
    """Nur die Schlüssel des Vorher-Stands, die der bisherige Stand kennt."""
    return [
        f"{k}: {bisher[k]!r} → {vorher[k]!r}"
        for k in sorted(vorher)
        if k in bisher and bisher[k] != vorher[k]
    ]


def _pruefe_verlauf(eintraege: list[Journaleintrag], p: Journalpruefung) -> None:
    """Verlauf je Objekt: Der Vorher-Stand eines Eintrags ist der letzte Nachher-Stand.

    So fällt auch eine Änderung an accounti vorbei (rohes SQL) auf, die ein späterer
    regulärer Vorgang an derselben Zeile „gewaschen“ hat — der Bestand passt dann
    wieder zum letzten Eintrag, der Übergang nicht. Mehrere Einträge eines Flushs zu
    einer Zeile (z.B. korrigiert und freigegeben) tragen dasselbe Paar aus Vorher und
    Nachher und zählen als ein Übergang.

    Objekte in ``TEILSTAENDE`` tragen je Eintrag nur die geänderten Felder: Ihr Stand
    wird je Schlüssel fortgeschrieben (Nachher in den bisherigen Stand gemischt), und
    verglichen werden nur die Schlüssel des Vorher-Stands, die er schon kennt (D27)."""
    letzter: dict[tuple[str, str], Any] = {}
    paar: dict[tuple[str, str], tuple[str | None, str | None]] = {}
    for e in eintraege:
        if e.vorher is None and e.nachher is None:
            continue
        schluessel = (e.objekt_typ, e.objekt_id)
        teil = e.objekt_typ in TEILSTAENDE
        if (
            e.vorher is not None
            and letzter.get(schluessel) is not None
            and (e.vorher, e.nachher) != paar.get(schluessel)
        ):
            zuletzt, stand = letzter[schluessel], _als_objekt(e.vorher) or {}
            # über die Felder: eine später hinzugekommene Spalte fehlt in alten
            # Einträgen und gilt dort als None (keine dauerhaften Befunde)
            if unterschiede := (
                _teilunterschiede(zuletzt, stand)
                if teil
                else _unterschiede(zuletzt, stand)
            ):
                felder = "; ".join(unterschiede)
                p.befunde.append(
                    Journalbefund(
                        "verlauf",
                        f"Eintrag {e.nr} ({e.vorgang}): {e.objekt_typ} "
                        f"{e.objekt_id[:8]} wurde vorher an accounti vorbei geändert "
                        f"({felder})",
                        nr=e.nr,
                        objekt=e.objekt_id,
                    )
                )
        if teil:
            letzter[schluessel] = {
                **(letzter.get(schluessel) or {}),
                **(_als_objekt(e.nachher or "{}") or {}),
            }
        else:
            letzter[schluessel] = (
                (_als_objekt(e.nachher) or {}) if e.nachher is not None else None
            )
        paar[schluessel] = (e.vorher, e.nachher)


def _pruefe_stornovermerke(
    buchungen: Mapping[str, Mapping[str, Any]], p: Journalpruefung
) -> None:
    """Jeder Stornovermerk zeigt auf eine vorhandene Stornobuchung, die zurückzeigt."""
    for ident, zeile in buchungen.items():
        storno = zeile.get("storniert_durch")
        if storno is None:
            continue
        ziel = buchungen.get(str(storno))
        if ziel is None or ziel.get("storno_von") != ident:
            p.befunde.append(
                Journalbefund(
                    "storno",
                    f"buchung {ident[:8]} trägt einen Stornovermerk "
                    f"({str(storno)[:8]}) ohne passende Stornobuchung — sie fiele "
                    "aus allen Läufen",
                    objekt=ident,
                )
            )


def _pruefe_bestand(
    session: Session, eintraege: list[Journaleintrag], p: Journalpruefung
) -> None:
    stand = letzter_stand(eintraege)
    verbindung = session.connection()
    # vor dem ersten regulären Eintrag lässt sich Bestand noch übernehmen
    uebernahme = all(e.vorgang in UEBERNAHMEN for e in eintraege)
    weg = (
        "Bestand von vor dem Journal: accounti journal uebernehmen"
        if uebernahme
        else "das Journal führt schon, übernehmen lässt sich nichts mehr: Herkunft "
        "klären, eine falsche Buchung mit accounti buchung storniere aufheben bzw. "
        "einen Beleg neu erfassen"
    )
    for typ, tabelle in _bestandstabellen(verbindung):
        aktuell = {
            str(z["id"]): schnappschuss(tabelle, z)
            for z in verbindung.execute(select(tabelle)).mappings()
        }
        for ident, jetzt in aktuell.items():
            objekt = f"{typ} {ident[:8]}"
            if (typ, ident) not in stand:
                p.befunde.append(
                    Journalbefund(
                        "ohne_eintrag",
                        f"{objekt} hat keinen Journaleintrag (an accounti vorbei "
                        f"angelegt? {weg})",
                        objekt=ident,
                    )
                )
                continue
            zuletzt = stand[(typ, ident)]
            if zuletzt is None:
                p.befunde.append(
                    Journalbefund(
                        "abweichung",
                        f"{objekt} ist laut Journal verworfen, steht aber im Bestand",
                        objekt=ident,
                    )
                )
            elif unterschiede := _unterschiede(zuletzt, jetzt):
                felder = "; ".join(unterschiede)
                p.befunde.append(
                    Journalbefund(
                        "abweichung",
                        f"{objekt} wurde an accounti vorbei geändert ({felder})",
                        objekt=ident,
                    )
                )
        if typ == "buchung":
            _pruefe_stornovermerke(aktuell, p)
        for (t, ident), zuletzt in stand.items():
            if t == typ and zuletzt is not None and ident not in aktuell:
                p.befunde.append(
                    Journalbefund(
                        "fehlt",
                        f"{typ} {ident[:8]} fehlt im Bestand (an accounti vorbei "
                        "gelöscht)",
                        objekt=ident,
                    )
                )


# Sperren: Vorgang im Journal → gesperrt?  (Objekt „periode“ bzw. „geschaeftsjahr“)
_SPERRVORGAENGE = {
    "periode_geschlossen": True,
    "periode_geoeffnet": False,
    "jahr_abgeschlossen": True,
    "jahr_geoeffnet": False,
    "sperre_uebernommen": True,  # vor dem Journal gesperrt (uebernehme_bestand)
}
_SPERRTABELLEN = (
    ("periode", PeriodenabschlussRow.__tablename__, "monat"),
    ("geschaeftsjahr", AbschlussRow.__tablename__, "jahr"),
)


def _sperren_laut_journal(
    eintraege: list[Journaleintrag],
) -> dict[tuple[str, str], bool]:
    laut_journal: dict[tuple[str, str], bool] = {}
    for e in eintraege:
        if e.vorgang in _SPERRVORGAENGE:
            laut_journal[(e.objekt_typ, e.objekt_id)] = _SPERRVORGAENGE[e.vorgang]
    return laut_journal


def _sperren_im_bestand(verbindung: Connection) -> dict[tuple[str, str], bool]:
    tatsaechlich: dict[tuple[str, str], bool] = {}
    for typ, tabelle, spalte in _SPERRTABELLEN:
        if not verbindung.dialect.has_table(verbindung, tabelle):
            continue
        zeilen = verbindung.execute(
            text(f"SELECT {spalte}, gesperrt FROM {tabelle}")  # feste Namen
        )
        for ident, gesperrt in zeilen:
            tatsaechlich[(typ, str(ident))] = bool(gesperrt)
    return tatsaechlich


def _pruefe_sperren(
    session: Session, eintraege: list[Journaleintrag], p: Journalpruefung
) -> None:
    """Monats- und Jahressperre müssen dem letzten Vorgang im Journal entsprechen."""
    laut_journal = _sperren_laut_journal(eintraege)
    tatsaechlich = _sperren_im_bestand(session.connection())
    for (typ, ident), gesperrt in sorted(tatsaechlich.items()):
        erwartet = laut_journal.get((typ, ident), False)
        if gesperrt != erwartet:
            was = "Monat" if typ == "periode" else "Geschäftsjahr"
            p.befunde.append(
                Journalbefund(
                    "abweichung",
                    f"{was} {ident} ist {'gesperrt' if gesperrt else 'offen'}, laut "
                    f"Journal {'gesperrt' if erwartet else 'offen'} — an accounti "
                    "vorbei geändert",
                    objekt=ident,
                )
            )


@contextmanager
def lesestand(session: Session) -> Iterator[Connection]:
    """Journal und Bestand aus *einem* Stand lesen, auch wenn andere schreiben.

    PostgreSQL: ein Schnappschuss (``REPEATABLE READ READ ONLY``, wie die Sicherung)
    — Schreiber werden nicht aufgehalten; läuft in der Sitzung schon eine
    Transaktion, die Schreibsperre der accounti-Schreiber. SQLite: eine (verzögerte)
    Lesetransaktion — die erste Abfrage hält ihren Stand bis zum Ende (Schreiber
    warten mit dem Commit, busy timeout); eine schon laufende schreibende
    Transaktion hält ohnehin die Sperre. Eigene offene Änderungen schreibt der
    Aufrufer vorher per Flush in seine Transaktion — der Lesestand schreibt nichts
    fest, was ein späteres ``rollback`` zurücknehmen soll."""
    if session.get_bind().dialect.name == "postgresql" and not session.in_transaction():
        try:
            yield session.connection(
                execution_options={
                    "isolation_level": "REPEATABLE READ",
                    "postgresql_readonly": True,
                }
            )
        finally:
            session.rollback()  # keine Read-only-Transaktion in der Sitzung lassen
        return
    verbindung = session.connection()
    begonnen = False
    if verbindung.dialect.name == "sqlite":
        roh: Any = verbindung.connection.dbapi_connection
        if roh is not None and not roh.in_transaction:
            verbindung.exec_driver_sql("BEGIN")
            begonnen = True
    else:
        schreibsperre(verbindung)
    try:
        yield verbindung
    finally:
        if begonnen:
            verbindung.connection.dbapi_connection.commit()  # type: ignore[union-attr]


def pruefe_journal(session: Session, kopf: str | None = None) -> Journalpruefung:
    """Kette, optional Anker ``NR:HASH``, Verlauf je Objekt und Abgleich mit dem
    Bestand — alles aus einem Stand (``lesestand``)."""
    p = Journalpruefung()
    session.flush()  # eigene Änderungen in die eigene Transaktion, nicht in BEGIN
    with session.no_autoflush, lesestand(session) as verbindung:
        if not journal_vorhanden(verbindung):
            p.vorhanden = False
            return p
        return _pruefe(session, kopf, p)


def _pruefe(session: Session, kopf: str | None, p: Journalpruefung) -> Journalpruefung:
    eintraege = lade_journal(session)
    p.anzahl = len(eintraege)
    if eintraege:
        p.kopf_nr, p.kopf_hash = eintraege[-1].nr, eintraege[-1].hash
    _pruefe_kette(eintraege, p)
    if kopf is not None:
        _pruefe_kopf(eintraege, kopf, p)
    _pruefe_uebernahmen(eintraege, p)
    _pruefe_staende(eintraege, p)
    _pruefe_verlauf(eintraege, p)
    _pruefe_bestand(session, eintraege, p)
    _pruefe_sperren(session, eintraege, p)
    return p


def uebernehme_bestand(session: Session, person: str | None = None) -> int:
    """Buchungen, Belege und Sperren ohne Journaleintrag einmal als Bestand eintragen.

    Sperren: ein Jahr oder Monat, das vor dem Journal abgeschlossen wurde, steht danach
    als ``sperre_uebernommen`` im Journal — sonst meldete ``pruefe_journal`` es auf
    jeder aktualisierten Datenbank als „an accounti vorbei gesperrt“. Ein Objekt, zu
    dem das Journal schon einen Sperrvorgang kennt, bleibt unberührt: Weicht es ab, ist
    das ein echter Befund.

    Erst die Schreibsperre, dann lesen: Ein zweiter gleichzeitiger Lauf wartet und
    findet danach nichts mehr ohne Eintrag — statt denselben Bestand noch einmal
    einzutragen.

    Nur auf dem Upgrade-Weg: Steht im Journal schon ein regulärer Eintrag, entstand
    alles, was jetzt ohne Eintrag ist, an accounti vorbei — dann ``UebernahmeError``
    statt es für in Ordnung zu erklären (``journal pruefen`` meldet es weiter)."""
    verbindung = session.connection()
    if not journal_vorhanden(verbindung):
        return 0
    session.flush()
    schreibsperre(verbindung)
    eintraege = lade_journal(session)
    bekannt = {(e.objekt_typ, e.objekt_id) for e in eintraege}
    vorgaenge = []
    laut_journal = _sperren_laut_journal(eintraege)
    for (typ, ident), gesperrt in sorted(_sperren_im_bestand(verbindung).items()):
        if gesperrt and (typ, ident) not in laut_journal:
            vorgaenge.append(
                Vorgang(
                    "sperre_uebernommen",
                    typ,
                    ident,
                    nachher={"gesperrt": True},
                    grund="Sperre von vor dem Journal übernommen",
                    person=person,
                )
            )
    for typ, tabelle in _bestandstabellen(verbindung):
        for z in verbindung.execute(select(tabelle)).mappings():
            ident = str(z["id"])
            if (typ, ident) in bekannt:
                continue
            vorgaenge.append(
                Vorgang(
                    "bestand_uebernommen",
                    typ,
                    ident,
                    nachher=schnappschuss(tabelle, z),
                    grund="Bestand von vor dem Journal übernommen",
                    person=person,
                )
            )
    erster = next((e for e in eintraege if e.vorgang not in UEBERNAHMEN), None)
    if vorgaenge and erster is not None:
        raise UebernahmeError(
            f"Das Journal führt schon seit Eintrag {erster.nr} ({erster.vorgang}) — "
            "Bestand lässt sich nur einmal nach der Migration übernehmen, bevor "
            f"accounti selbst schreibt. Die {len(vorgaenge)} Objekte ohne Eintrag "
            "entstanden an accounti vorbei: accounti journal pruefen nennt sie"
        )
    fuege_an(verbindung, vorgaenge)
    return len(vorgaenge)
