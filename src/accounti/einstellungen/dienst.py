"""Einstellungen schreiben (Baustein 10c, Paket P4b) — in der Sitzung des Aufrufers
(``flush``, nie ``commit``; der Aufrufer committet, ein Rollback nimmt Versionen und
Journal gemeinsam zurück, A40).

``speichere`` schreibt eine Änderung über einen oder mehrere Abschnitte ganz oder gar
nicht (A45):

1. Der Stand des Befehls bzw. der Anfrage hat seinen Schnappschuss **vor** der
   Schreibsperre (im Web sonst erst beim ersten Lesen, D4): Was die Anfrage danach
   liest, ist der Stand vor dem Schreiben, und kein später Schnappschuss wartet hinter
   der eigenen Sperre (D3 b). Er gehört zur Datenbank der Sitzung (fail-closed).
2. Unter ``journal.schreibsperre`` werden die Versionen **frisch** gelesen; weicht die
   aktuelle von ``erwartete_version`` ab, folgt ``KonfliktError`` (Person, Zeitpunkt).
   ``setze_feld`` & Co. nehmen Basis und Version aus dem gelesenen Stand — so prüft der
   Dienst gegen das, was der Aufrufer gesehen hat (auch ein zweites Speichern im selben
   Stand ist ein Konflikt, statt still auf alter Basis zu schreiben).
3. Festgelegte Abschnitte, Betriebsfelder (unter Alias und Feldname), Geheimnisse im
   Klartext, eigene ``${…}`` und unbekannte Felder der Änderung werden abgewiesen
   (E2, A42, D7, D8, M4); unbekannte Felder der Basis entfallen mit Hinweis,
   ``mandant.kontenrahmen`` zieht nach ``buchhaltung.kontenrahmen`` um (G-M2).
4. Gespeichert wird ohne Platzhalterblätter und Betriebsfelder (G-N3), höchstens 64 KB
   je Abschnitt; gleiche Daten ergeben keine Version.
5. Validierung über die Lader (D16), Querprüfungen, Sperren (D15).
6. Standards festhalten (D6), dann je Abschnitt Version und Journaleintrag.

Bestätigungsstufen und Anträge (K2/K3) kommen mit Schritt 9 dazu.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from accounti.db.repo_einstellungen import (
    aktuelle_zeilen,
    fuege_version_an,
    lade_chiffrate,
    neueste_versionen,
)
from accounti.db.tabellen_einstellungen import QUELLEN
from accounti.einstellungen.fehler import (
    BetriebsfeldError,
    Einstellungsfehler,
    Feldfehler,
    FestgelegtError,
    GeheimnisImKlartextError,
    KonfliktError,
    PlatzhalterError,
    ValidierungError,
)
from accounti.einstellungen.inventar import (
    ABSCHNITTE,
    GEHEIMFELDER,
    MELDEPFLICHTIG,
    PERIODENFELDER,
    UMZUG,
    info,
)
from accounti.einstellungen.leser import (
    FEHLT,
    EinstellungsquelleFehlt,
    KonfigurationError,
    Pfad,
    Schnappschuss,
    abschnitt_hash,
    aktueller_stand,
    datei_abschnitt,
    datenbank_schluessel,
    festgelegt,
    gespeichert,
    lies_abschnitt,
    lies_datei,
    mit_schnappschuss,
    normalform,
    pfadtext,
    platzhalterblaetter,
    wert_an,
    zum_speichern,
)
from accounti.einstellungen.perioden import _schluessel, pruefe_sperren, setze_ab
from accounti.einstellungen.pruefung import (
    flach,
    modell,
    querpruefungen,
    standards,
    unbekannte_felder,
    validiere,
)
from accounti.models.einstellungen import Ergebnis
from accounti.pruefung.journal import lade_journal, schreibe, schreibsperre

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

GRENZE = 64 * 1024  # Bytes je Abschnitt in Normalform (wie leser.parse_text)
VORGANG = "einstellung_geaendert"
VORGANG_STANDARDS = "einstellung_standards"


@dataclass(frozen=True)
class Aenderung:
    """Der neue Inhalt eines Abschnitts (ganz) auf Grundlage von
    ``erwartete_version`` (0 = noch keine)."""

    abschnitt: str
    daten: dict[str, Any]
    erwartete_version: int


# ---------------------------------------------------------------------------
# Prüfen der neuen Daten (vor der Validierung)
# ---------------------------------------------------------------------------


def _json(wert: Any) -> str:
    return json.dumps(wert, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _groesse(abschnitt: str, daten: Mapping[str, Any]) -> None:
    """Höchstens ``GRENZE`` Bytes in Normalform (Offener Punkt 9: die Datei des
    Betreibers darf Anker haben, die sich beim Speichern als JSON vervielfachen)."""
    try:
        groesse = len(_json(normalform(dict(daten))).encode("utf-8"))
    except TypeError as fehler:
        raise Einstellungsfehler(
            abschnitt, f"Wert ohne Normalform ({fehler})"
        ) from None
    if groesse > GRENZE:
        msg = f"zu groß ({groesse} Bytes, höchstens {GRENZE})"
        raise Einstellungsfehler(abschnitt, msg)


def _gleich(neu: Any, datei: Any) -> bool:
    """Gleich dem Blatt der Datei? ``None`` gilt wie „fehlt“."""
    if datei is FEHLT:
        datei = None
    return bool(normalform(neu) == normalform(datei))


def _pruefe_betrieb(
    pfad: Path, abschnitt: str, daten: Mapping[str, Any], datei: Mapping[str, Any]
) -> None:
    """Betriebsfelder nur aus Datei bzw. Umgebung (A42, D7) — unter Alias und Feldname
    (``BETRIEBSFELD_NAMEN``, Prüfung sicher-2); gleich der Datei ist keine Änderung."""
    from accounti.einstellungen.leser import betriebsblaetter

    for stelle, wert in betriebsblaetter(abschnitt, daten):
        if not _gleich(wert, wert_an(datei, stelle)):
            raise BetriebsfeldError(
                pfadtext(abschnitt, stelle),
                f"Betriebswert — vom Betreiber in {pfad} bzw. über die Umgebung "
                "festgelegt, hier nicht änderbar",
            )


def _pruefe_geheimnisse(
    abschnitt: str, daten: Mapping[str, Any], datei: Mapping[str, Any]
) -> None:
    """Ein Geheimfeld fehlt oder ist derselbe Platzhalter wie in der Datei (D8);
    Klartext wird abgewiesen — auch beim Übernehmen aus einer Datei mit Klartext."""
    for feld in GEHEIMFELDER:
        kopf, _, rest = feld.partition(".")
        if kopf != abschnitt:
            continue
        stelle: Pfad = tuple(rest.split("."))
        wert = wert_an(daten, stelle)
        if wert is FEHLT or wert is None:
            continue
        if isinstance(wert, str) and "${" in wert:
            continue  # ein Platzhalter: prüft _pruefe_platzhalter
        raise GeheimnisImKlartextError(
            feld,
            "Geheimnis im Klartext — als ${VARIABLE} in der Datei oder als Geheimnis "
            "speichern (einstellungen geheimnis setzen)",
        )


def _pruefe_platzhalter(
    abschnitt: str, daten: Mapping[str, Any], datei: Mapping[str, Any]
) -> None:
    """Jedes Blatt mit ``${`` muss so in der Datei stehen (D7, H1): Sonst gäbe die
    Einstellung Umgebungsvariablen (``ACCOUNTI_SCHLUESSEL``, Datenbank-Passwörter) an
    jeden, der Einstellungen ändern darf."""
    for stelle, wert in platzhalterblaetter(daten):
        if not _gleich(wert, wert_an(datei, stelle)):
            raise PlatzhalterError(
                pfadtext(abschnitt, stelle),
                "eigener Platzhalter ${…} — Umgebungsvariablen nur in der Datei",
            )


def _entferne(daten: dict[str, Any], stelle: tuple[Any, ...]) -> None:
    knoten: Any = daten
    for segment in stelle[:-1]:
        if isinstance(segment, tuple):
            knoten = next(
                (
                    e
                    for e in knoten
                    if isinstance(e, dict) and e.get("name") == segment[1]
                ),
                None,
            )
        elif isinstance(segment, int):
            knoten = knoten[segment] if isinstance(knoten, list) else None
        else:
            knoten = knoten.get(segment) if isinstance(knoten, dict) else None
        if knoten is None:
            return
    if isinstance(knoten, dict):
        knoten.pop(stelle[-1], None)


def _ohne_unbekannte(
    abschnitt: str,
    daten: dict[str, Any],
    basis: Mapping[str, Any],
    datei: Mapping[str, Any],
) -> list[str]:
    """Unbekannte Felder der Änderung sind ein Fehler mit Vorschlag; solche der Basis
    (gleich der Version bzw. Datei) entfallen mit Hinweis (D16, M4, G-M2)."""
    fehler: list[Feldfehler] = []
    hinweise: list[str] = []
    for f in unbekannte_felder(abschnitt, daten):
        stelle = f.stelle
        wert = _wert_an_stelle(daten, stelle)
        if any(
            _gleich(wert, _wert_an_stelle(quelle, stelle)) for quelle in (basis, datei)
        ):
            _entferne(daten, stelle)
            hinweise.append(f"{f.feld}: unbekanntes Feld der Datei — nicht übernommen")
        else:
            fehler.append(f)
    if fehler:
        raise ValidierungError(fehler)
    return hinweise


def _wert_an_stelle(knoten: Any, stelle: tuple[Any, ...]) -> Any:
    for segment in stelle:
        if isinstance(segment, int):
            if not isinstance(knoten, list) or segment >= len(knoten):
                return FEHLT
            knoten = knoten[segment]
        else:
            knoten = wert_an(knoten, (segment,))
            if knoten is FEHLT:
                return FEHLT
    return knoten


def _umzug(
    pfad: Path, neu: dict[str, dict[str, Any]], basis: Mapping[str, Mapping[str, Any]]
) -> list[str]:
    """``mandant.kontenrahmen`` (ältere Dateien) nach ``buchhaltung.kontenrahmen``
    (D16, G-M2): Die Version von ``mandant`` lässt ihn fallen, die von ``buchhaltung``
    nimmt ihn auf, solange dort keiner steht — der wirksame Wert bleibt gleich. Ein
    anderer Wert unter ``mandant`` ist ein Fehler (gehört nach ``buchhaltung``)."""
    hinweise: list[str] = []
    for von, nach in UMZUG.items():
        quelle, _, feld = von.partition(".")
        ziel, _, ziel_feld = nach.partition(".")
        wert: Any = FEHLT
        if quelle in neu and feld in neu[quelle]:
            wert = neu[quelle].pop(feld)
            if not _gleich(wert, basis[quelle].get(feld, FEHLT)):
                raise ValidierungError(
                    [Feldfehler(von, f"gehört nach {nach}", "umzug")]
                )
        elif ziel in neu:  # wirksam, auch aus einer festgelegten Datei
            wert = lies_abschnitt(pfad, quelle).get(feld, FEHLT)
        if wert is FEHLT or wert is None:
            continue
        stand_ziel = neu.get(ziel) or gespeichert(pfad, ziel)[0]
        if stand_ziel.get(ziel_feld) is not None:
            continue
        if festgelegt(pfad, ziel):
            raise FestgelegtError(
                nach,
                f"{ziel} ist in der Datei festgelegt — {von} dort als {nach} "
                f"eintragen ({pfad})",
            )
        neu[ziel] = {**copy.deepcopy(dict(stand_ziel)), ziel_feld: wert}
        if quelle in neu:
            hinweise.append(f"{von} nach {nach} übernommen")
    return hinweise


# ---------------------------------------------------------------------------
# Speichern
# ---------------------------------------------------------------------------


def _gelesener_stand(s: Session) -> None:
    """Den Schnappschuss des Stands nehmen (falls noch nicht geschehen), bevor der
    Dienst die Schreibsperre holt — und prüfen, dass er zur Datenbank der Sitzung
    gehört (fail-closed, D5)."""
    stand = aktueller_stand()
    if stand is None:
        return  # Werkzeug ohne Stand: liest nur die Datei
    stand.schnappschuss()  # im Web: EinstellungsquelleFehlt ohne Bindung
    schluessel = stand.quellschluessel
    if schluessel is None:
        return
    url = s.get_bind().engine.url.render_as_string(hide_password=False)
    if datenbank_schluessel(url) != schluessel:
        msg = (
            "Einstellungen gespeichert in einer anderen Datenbank als der, aus der "
            "der Befehl bzw. die Anfrage liest"
        )
        raise EinstellungsquelleFehlt(msg)


def _unterschied(
    alt: Mapping[str, Any], neu: Mapping[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]]:
    """(vorher, nachher) der geänderten Punkt-Pfade (A40)."""
    a, n = flach(alt), flach(neu)
    geaendert = [k for k in sorted(set(a) | set(n)) if a.get(k) != n.get(k)]
    return {k: a.get(k) for k in geaendert}, {k: n.get(k) for k in geaendert}


def _meldepflichtig(abschnitt: str, felder: Iterable[str]) -> set[str]:
    treffer = set()
    for feld in felder:
        voll = f"{abschnitt}.{feld}"
        treffer |= {m for m in MELDEPFLICHTIG if voll == m or voll.startswith(f"{m}.")}
    return treffer


def speichere(
    s: Session,
    pfad: str | Path,
    aenderungen: Sequence[Aenderung],
    *,
    person: str,
    grund: str,
    quelle: str,
    jetzt: datetime | None = None,
) -> Ergebnis:
    """Die Änderungen speichern — alle oder keine (A45); siehe Modul."""
    pfad = Path(pfad)
    if not grund.strip():
        raise Einstellungsfehler("", "Grund fehlt — jede Änderung braucht einen Grund")
    if quelle not in QUELLEN:
        raise Einstellungsfehler("", f"unbekannte Quelle {quelle!r}")
    namen = [a.abschnitt for a in aenderungen]
    for name in namen:
        if name not in ABSCHNITTE:
            raise Einstellungsfehler(name, "unbekannter Abschnitt")
        if info(name).ziel == "datei":
            raise BetriebsfeldError(
                name, f"Betriebsabschnitt — nur in {pfad} bzw. über die Umgebung"
            )
        if namen.count(name) > 1:
            raise Einstellungsfehler(name, "zweimal in derselben Änderung")
    for a in aenderungen:
        _groesse(a.abschnitt, a.daten)
    _gelesener_stand(s)
    for a in aenderungen:  # die Festlegung steht in der Datei, nicht in der Version
        if festgelegt(pfad, a.abschnitt):
            raise FestgelegtError(
                a.abschnitt,
                f"in der Datei festgelegt ({pfad}, einstellungen) — dort ändern",
            )

    schreibsperre(s.connection())  # erst sperren, dann frisch lesen (A45)
    frisch = aktuelle_zeilen(s)
    for a in aenderungen:
        zeile = frisch.get(a.abschnitt)
        aktuell = zeile.version if zeile is not None else 0
        if aktuell != a.erwartete_version:
            raise KonfliktError(
                a.abschnitt,
                a.erwartete_version,
                aktuell,
                zeile.person if zeile is not None else None,
                zeile.erstellt_am if zeile is not None else None,
            )

    schnappschuss = Schnappschuss(versionen=frisch, chiffrate=lade_chiffrate(s))
    hinweise: list[str] = []
    with mit_schnappschuss(schnappschuss):
        neu: dict[str, dict[str, Any]] = {}
        basis: dict[str, dict[str, Any]] = {}
        for a in aenderungen:
            datei = datei_abschnitt(pfad, a.abschnitt) or {}
            basis[a.abschnitt] = gespeichert(pfad, a.abschnitt)[0]
            _pruefe_betrieb(pfad, a.abschnitt, a.daten, datei)
            _pruefe_geheimnisse(a.abschnitt, a.daten, datei)
            _pruefe_platzhalter(a.abschnitt, a.daten, datei)
            neu[a.abschnitt] = copy.deepcopy(dict(a.daten))
        hinweise += _umzug(pfad, neu, basis)
        for abschnitt, daten in neu.items():
            datei = datei_abschnitt(pfad, abschnitt) or {}
            hinweise += _ohne_unbekannte(
                abschnitt, daten, basis.get(abschnitt, {}), datei
            )
        speicher = {ab: zum_speichern(ab, d) for ab, d in neu.items()}
        for abschnitt, daten in speicher.items():
            _groesse(abschnitt, daten)
        geaendert = {
            ab: d
            for ab, d in speicher.items()
            if ab not in frisch or normalform(d) != frisch[ab].daten
        }
        if not geaendert:
            return Ergebnis(hinweise=[*hinweise, "keine Änderung — keine neue Version"])
        pruefung = validiere(s, pfad, geaendert)
        quer = querpruefungen(s, pfad, geaendert)
        if pruefung.fehler or quer.fehler:
            raise ValidierungError([*pruefung.fehler, *quer.fehler])
        hinweise += [*pruefung.hinweise, *quer.hinweise]
        if gesperrt := pruefe_sperren(s, pfad, {}, geaendert):
            raise gesperrt[0]
        vorher_stand = {
            ab: frisch[ab].daten
            if ab in frisch
            else zum_speichern(ab, datei_abschnitt(pfad, ab) or {})
            for ab in geaendert
        }
        datei_hashes = {
            ab: abschnitt_hash(datei_abschnitt(pfad, ab)) for ab in geaendert
        }

    halte_standards_fest(s)  # vor der ersten Version der Transaktion (D6)
    ergebnis = Ergebnis(hinweise=hinweise)
    melden: set[str] = set()
    for abschnitt, daten in geaendert.items():
        version = fuege_version_an(
            s,
            abschnitt,
            daten,
            person=person,
            grund=grund,
            quelle=quelle,
            schema_version=info(abschnitt).schema_version,
            vollstaendig=pruefung.vollstaendig(abschnitt),
            fehlend=pruefung.fehlend.get(abschnitt, []),
            datei_hash=datei_hashes[abschnitt],
            jetzt=jetzt,
        )
        vorher, nachher = _unterschied(vorher_stand[abschnitt], daten)
        if abschnitt not in frisch:  # die erste Version: ihr ganzer Inhalt (D27)
            nachher = flach(daten) | nachher
        schreibe(
            s,
            VORGANG,
            "einstellung",
            abschnitt,
            vorher=vorher,
            nachher=nachher,
            grund=grund,
            bezug=f"einstellung:{abschnitt}:v{version.version}",
            person=person,
        )
        ergebnis.versionen[abschnitt] = version.version
        melden |= _meldepflichtig(abschnitt, nachher)
    ergebnis.meldepflichtig = sorted(melden)
    return ergebnis


# ---------------------------------------------------------------------------
# Wege zum Speichern
# ---------------------------------------------------------------------------


def _setze_pfad(daten: dict[str, Any], ziel: str, teile: list[str], wert: Any) -> None:
    knoten: Any = daten
    for i, teil in enumerate(teile):
        if not isinstance(knoten, dict):
            raise Einstellungsfehler(
                ziel, "Listen nur als ganzer Abschnitt (setzen ABSCHNITT --datei)"
            )
        if i == len(teile) - 1:
            knoten[teil] = copy.deepcopy(wert)
            return
        if knoten.get(teil) is None:
            knoten[teil] = {}
        knoten = knoten[teil]


def _ziel(ziel: str) -> tuple[str, list[str]]:
    abschnitt, _, rest = ziel.partition(".")
    teile = rest.split(".") if rest else []
    if not teile or any(not t for t in teile) or "[" in ziel or "]" in ziel:
        raise Einstellungsfehler(
            ziel,
            "Feld als Punktpfad ohne Listenindex "
            "(z. B. mandant.rechnung.zahlungsziel_tage)",
        )
    if ziel in UMZUG:
        raise Einstellungsfehler(ziel, f"gehört nach {UMZUG[ziel]}")
    return abschnitt, teile


def setze_feld(
    s: Session, pfad: str | Path, ziel: str, wert: Any, **kw: Any
) -> Ergebnis:
    """Ein Feld setzen (``mandant.rechnung.zahlungsziel_tage``) — auf Basis des
    gelesenen Stands (Version und Inhalt, A45)."""
    abschnitt, teile = _ziel(ziel)
    if abschnitt not in ABSCHNITTE:
        raise Einstellungsfehler(abschnitt, "unbekannter Abschnitt")
    basis, version = gespeichert(pfad, abschnitt)
    daten = copy.deepcopy(basis)
    _setze_pfad(daten, ziel, teile, wert)
    return speichere(s, pfad, [Aenderung(abschnitt, daten, version)], **kw)


def setze_periodenwert(
    s: Session, pfad: str | Path, ziel: str, ab: str | int, wert: Any, **kw: Any
) -> Ergebnis:
    """„ab ``ab``: ``wert``“ für ein Periodenfeld (D14) — frühere Zeiträume behalten
    ihren Wert (ohne Angabe den Standard des Modells)."""
    art = PERIODENFELDER.get(ziel)
    if art is None:
        raise Einstellungsfehler(
            ziel, "kein Periodenwert (--ab nur für Periodenfelder)"
        )
    abschnitt, teile = _ziel(ziel)
    try:
        schluessel = _schluessel(art, ab)
    except ValueError as fehler:
        raise Einstellungsfehler(ziel, str(fehler)) from None
    basis, version = gespeichert(pfad, abschnitt)
    alt = _wert_an_stelle(basis, tuple(teile))
    if alt is FEHLT or alt is None:
        alt = _standardwert(abschnitt, teile)
    daten = copy.deepcopy(basis)
    _setze_pfad(daten, ziel, teile, normalform(setze_ab(alt, schluessel, wert)))
    return speichere(s, pfad, [Aenderung(abschnitt, daten, version)], **kw)


def _standardwert(abschnitt: str, teile: list[str]) -> Any:
    """Der Standard des Modellfelds (Datei-Schlüssel bzw. Feldname)."""
    m: Any = modell(abschnitt)
    for i, teil in enumerate(teile):
        felder = getattr(m, "model_fields", None)
        if not felder:
            return None
        treffer = next((f for n, f in felder.items() if teil in (n, f.alias)), None)
        if treffer is None:
            return None
        if i == len(teile) - 1:
            return treffer.get_default(call_default_factory=True)
        m = treffer.annotation
    return None


def setze_abschnitt(
    s: Session, pfad: str | Path, abschnitt: str, daten: Mapping[str, Any], **kw: Any
) -> Ergebnis:
    """Einen ganzen Abschnitt setzen (``--datei``, später die Experten-Ansicht)."""
    if abschnitt not in ABSCHNITTE:
        raise Einstellungsfehler(abschnitt, "unbekannter Abschnitt")
    _groesse(abschnitt, daten)
    _, version = gespeichert(pfad, abschnitt)
    return speichere(s, pfad, [Aenderung(abschnitt, dict(daten), version)], **kw)


def uebernehme_aus_datei(
    s: Session,
    pfad: str | Path,
    abschnitte: list[str] | None = None,
    *,
    person: str,
    grund: str,
    jetzt: datetime | None = None,
) -> Ergebnis:
    """Den Stand der Datei als Version übernehmen (A43) — nur Abschnitte, die in der
    Datei stehen; ohne Auswahl alle, außer festgelegten (Hinweis)."""
    pfad = Path(pfad)
    hinweise: list[str] = []
    if abschnitte is None:
        auswahl = []
        for name in lies_datei(pfad):
            if name not in ABSCHNITTE:
                hinweise.append(f"{name}: unbekannter Abschnitt — nicht übernommen")
            elif info(name).ziel != "db":
                continue
            elif festgelegt(pfad, name):
                hinweise.append(f"{name}: in der Datei festgelegt — nicht übernommen")
            else:
                auswahl.append(name)
    else:
        auswahl = list(abschnitte)
    aenderungen = []
    for name in auswahl:
        if name not in ABSCHNITTE or info(name).ziel != "db":
            raise Einstellungsfehler(name, "kein Abschnitt der Datenbank")
        roh = datei_abschnitt(pfad, name)
        if roh is None:
            raise Einstellungsfehler(name, f"steht nicht in {pfad}")
        _, version = gespeichert(pfad, name)
        aenderungen.append(Aenderung(name, roh, version))
    if not aenderungen:
        return Ergebnis(hinweise=[*hinweise, "nichts zu übernehmen"])
    ergebnis = speichere(
        s,
        pfad,
        aenderungen,
        person=person,
        grund=grund,
        quelle="datei_uebernahme",
        jetzt=jetzt,
    )
    ergebnis.hinweise = [*hinweise, *ergebnis.hinweise]
    return ergebnis


# ---------------------------------------------------------------------------
# Standards festhalten (D6, G-M4)
# ---------------------------------------------------------------------------


def festgehaltene_standards(s: Session) -> dict[str, dict[str, Any]]:
    """Je Abschnitt der zuletzt festgehaltene Stand der Standards (Journal, je
    Schlüssel fortgeschrieben wie D27)."""
    stand: dict[str, dict[str, Any]] = {}
    for e in lade_journal(s, vorgang=VORGANG_STANDARDS):
        stand.setdefault(e.objekt_id, {}).update(json.loads(e.nachher or "{}"))
    return stand


def halte_standards_fest(s: Session) -> list[str]:
    """Weichen die Standards (``pruefung.standards``) vom zuletzt festgehaltenen
    Stand ab, je betroffenen Abschnitt ein Journaleintrag ``einstellung_standards``
    mit den geänderten Pfaden alt → neu (Person „accounti“, Grund „Programmstand“) —
    so ist der wirksame Wert zum Stichtag aus Version und Standard bestimmbar, auch
    nach einem Update zwischen zwei Versionen. Liefert die betroffenen Abschnitte."""
    jetzt = standards()
    bisher = festgehaltene_standards(s)
    geaendert = []
    for abschnitt in sorted(set(jetzt) | set(bisher)):
        alt, neu = bisher.get(abschnitt, {}), jetzt.get(abschnitt, {})
        vorher = {
            k: alt.get(k)
            for k in sorted(set(alt) | set(neu))
            if alt.get(k) != neu.get(k)
        }
        if not vorher:
            continue
        schreibe(
            s,
            VORGANG_STANDARDS,
            "einstellungsstandard",
            abschnitt,
            vorher=vorher,
            nachher={k: neu.get(k) for k in vorher},
            grund="Programmstand",
            person="accounti",
        )
        geaendert.append(abschnitt)
    return geaendert


def halte_standards_nach_upgrade(s: Session) -> list[str]:
    """Für ``accounti db upgrade``: nur, wenn die Datenbank Versionen hat (sonst gibt
    es nichts, wofür die Standards gelten)."""
    if not neueste_versionen(s):
        return []
    return halte_standards_fest(s)


__all__ = [
    "GRENZE",
    "Aenderung",
    "KonfigurationError",
    "festgehaltene_standards",
    "halte_standards_fest",
    "halte_standards_nach_upgrade",
    "setze_abschnitt",
    "setze_feld",
    "setze_periodenwert",
    "speichere",
    "uebernehme_aus_datei",
]
