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
   Klartext, eigene ``${…}``, unbekannte Felder und Feldnamen statt Datei-Schlüssel
   (``oss_roh``, Prüfung P4b sicher-2) der Änderung werden abgewiesen (E2, A42, D7,
   D8, M4); unbekannte Felder der Basis entfallen mit Hinweis, Feldnamen der Basis
   stehen danach unter dem Datei-Schlüssel, ``mandant.kontenrahmen`` zieht nach
   ``buchhaltung.kontenrahmen`` um (G-M2).
4. Gespeichert wird ohne Platzhalterblätter und Betriebsfelder (G-N3), höchstens 64 KB
   je Abschnitt; gleiche Daten ergeben keine Version.
5. Validierung über die Lader (D16), Querprüfungen, kein Aussperren (A125, R13),
   Sperren (D15).
6. Bestätigungsstufen (``stufen``, Spec E6, Anhang A mit D26): K2 braucht eine
   Bestätigung (``BestaetigungNoetig``); eine Lockerung bei aktiver Kontrolle (K3)
   macht die **ganze** Änderung zu einem Antrag, und es wird nichts gespeichert (D11).
7. Standards festhalten (D6), dann je Abschnitt Version und Journaleintrag.

**Anträge** (D11, D12, D13, N7, N14): Erst ``bestaetige_antrag`` schreibt die
Versionen (``quelle="antrag"``, ``antrag_id``) — durch eine zweite Person mit dem Recht
der Kontrolle und eigenem Einmalcode, solange der Antrag offen, nicht abgelaufen
(7 Tage) und seine Basis noch aktuell ist; Inhalt und angezeigter ``inhalt_hash``
müssen passen. Ohne Benutzer zählt bei K3 der Anmeldename über die UID, nicht
``person`` (``betriebssystem_benutzer``, wie ``zahlung.vier_augen``).
"""

from __future__ import annotations

import copy
import json
import os
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from pydantic_core import PydanticUndefined

from accounti.anzeige import steuerzeichen
from accounti.bank.tresor import UMGEBUNG, TresorError, verschluessele
from accounti.db.repo_einstellungen import (
    aktuelle_zeilen,
    entscheide_antrag,
    fuege_version_an,
    inhalt_unveraendert,
    lade_antraege,
    lade_antrag,
    lade_chiffrate,
    lade_geheimnisse,
    lege_antrag_an,
    loesche_geheimnis,
    neueste_versionen,
    speichere_geheimnis,
)
from accounti.db.tabellen_einstellungen import QUELLEN
from accounti.einstellungen import stufen
from accounti.einstellungen.fehler import (
    AntragError,
    AntragVerfallenError,
    BestaetigungNoetig,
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
    Geheimfeld,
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
    betriebsblaetter,
    datei_abschnitt,
    datenbank_schluessel,
    datenbank_version,
    festgelegt,
    gespeichert,
    lies_abschnitt,
    lies_datei,
    mit_schnappschuss,
    normalform,
    pfadtext,
    platzhalterblaetter,
    pruefmodus,
    ueberlagert,
    wert_an,
    zum_speichern,
)
from accounti.einstellungen.perioden import _schluessel, pruefe_sperren, setze_ab
from accounti.einstellungen.pruefung import (
    HAUPTLADER,
    aufloesen,
    flach,
    mit_umzug_der_datei,
    modell,
    querpruefungen,
    serialisiere,
    standards,
    unbekannte_felder,
    unter_alias,
    validiere,
)
from accounti.models.auth import RECHT_TEXT, Recht
from accounti.models.einstellungen import Antrag, Ergebnis, GeheimnisInfo
from accounti.pruefung.journal import lade_journal, schreibe, schreibsperre
from accounti.zahlung.freigabe import betriebssystem_benutzer

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

GRENZE = 64 * 1024  # Bytes je Abschnitt in Normalform (wie leser.parse_text)
VORGANG = "einstellung_geaendert"
VORGANG_STANDARDS = "einstellung_standards"
VORGANG_BEANTRAGT = "einstellung_beantragt"
GUELTIG = timedelta(days=7)  # ein Antrag läuft nach 7 Tagen ab (Spec E6)

# Wie die handelnde Person bestätigt ist (E6, A59, D12): mit Einmalcode, im
# Verwaltungsmodus (P5), ohne eingerichtete Benutzer — oder nur angemeldet (Sitzung
# ohne Code, P5: K1 und Anträge, keine K2-Felder)
Verfahren = Literal["einmalcode", "verwaltungsmodus", "ohne_benutzer", "sitzung"]
_K2_JE_VERFAHREN: dict[str, bool] = {
    "einmalcode": True,
    "verwaltungsmodus": True,
    "ohne_benutzer": True,
    "sitzung": False,
}
# Zählt aktive Benutzer mit dem Recht in der Gesellschaft — ``None``: keine Benutzer
# eingerichtet (``auth.dienst.berechtigte``)
Berechtigte = Callable[[Recht], int | None]


@dataclass(frozen=True)
class Bestaetigung:
    """Wie die Person bestätigt ist, die speichert, bestätigt oder ablehnt.

    ``k2`` folgt aus dem Verfahren (nur die Sitzung ohne Code ist ohne K2) — beides
    muss zusammenpassen. ``rechte``: die Rechte der per Code bestätigten Person in der
    Gesellschaft; der Dienst prüft beim Bestätigen und Ablehnen eines Antrags selbst,
    ob das Recht der Kontrolle dabei ist (fail-closed, auch für P5)."""

    k2: bool
    verfahren: Verfahren
    rechte: frozenset[Recht] = field(default_factory=frozenset)

    def __post_init__(self) -> None:
        if self.verfahren not in _K2_JE_VERFAHREN:
            msg = f"unbekanntes verfahren {self.verfahren!r}"
            raise ValueError(msg)
        if self.k2 is not _K2_JE_VERFAHREN[self.verfahren]:
            msg = f"k2={self.k2} passt nicht zum Verfahren {self.verfahren!r}"
            raise ValueError(msg)


def _ohne_benutzer(bestaetigung: Bestaetigung, berechtigte: Berechtigte) -> bool:
    """Sind keine Benutzer eingerichtet? Das Verfahren muss dazu passen — „ohne
    Benutzer“ bestätigt nichts, sobald es Benutzer gibt (fail-closed)."""
    ohne = berechtigte(Recht.VERWALTEN) is None
    if ohne != (bestaetigung.verfahren == "ohne_benutzer"):
        msg = (
            "Bestätigung „ohne Benutzer“, obwohl Benutzer eingerichtet sind — Rolle "
            "und Einmalcode nötig"
            if not ohne
            else "keine Benutzer eingerichtet — Bestätigung „ohne Benutzer“ erwartet"
        )
        raise Einstellungsfehler("", msg)
    return ohne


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


def _steuerzeichen_meldung(was: str, text: str) -> str | None:
    """Freitext steht in Anzeigen anderer Personen (Antrag vor der Bestätigung,
    Verlauf, Journal) — ein Steuerzeichen könnte sie dort überschreiben oder umordnen
    (Prüfung P4b sicher-1). Die Meldung nennt das Zeichen, nie den Text."""
    zeichen = steuerzeichen(text)
    if zeichen is None:
        return None
    return (
        f"{was} enthält ein Steuerzeichen ({zeichen}) — erlaubt sind Text, "
        "Zeilenumbruch und Tabulator"
    )


def _ohne_steuerzeichen(text: str, was: str = "Grund", feld: str = "") -> None:
    if meldung := _steuerzeichen_meldung(was, text):
        raise Einstellungsfehler(feld, meldung)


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


def _pruefe_platzhalterfelder(
    pfad: Path, abschnitt: str, daten: Mapping[str, Any], datei: Mapping[str, Any]
) -> None:
    """Ein Platzhalter der Datei legt sein Blatt fest (D7): Der Leser legt es immer aus
    der Datei darüber, ein anderer Wert dort (auch ``None``) bliebe still ohne Wirkung.
    Fehlen darf das Blatt, gleich der Datei sein auch (wie bei Betriebsfeldern)."""
    for stelle, wert_der_datei in platzhalterblaetter(datei):
        wert = wert_an(daten, stelle)
        if wert is not FEHLT and not _gleich(wert, wert_der_datei):
            raise PlatzhalterError(
                pfadtext(abschnitt, stelle),
                f"in {pfad} als Platzhalter ${{…}} festgelegt — der Wert kommt aus der "
                "Umgebung, hier nicht änderbar",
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
    (gleich der Version bzw. Datei) entfallen mit Hinweis (D16, M4, G-M2).

    Ein Feldname statt des Datei-Schlüssels (``oss_roh`` statt ``oss``; das Modell
    nimmt ihn mit ``populate_by_name`` an) wird nie gespeichert (Prüfung P4b
    sicher-2): In der Änderung ist er ein Fehler, der den Datei-Schlüssel nennt — sonst
    gingen Sperren, Stufen und Leser an ihm vorbei. Kommt er aus Basis oder Datei (die
    das Modell so liest, etwa beim Übernehmen), steht er danach mit Hinweis unter dem
    Datei-Schlüssel; steht der schon da, gilt er (wie beim Lesen), und der Feldname
    entfällt. Betriebsfelder entfernt ``zum_speichern`` (``BETRIEBSFELD_NAMEN``)."""
    fehler: list[Feldfehler] = []
    hinweise: list[str] = []
    feldnamen: list[Feldfehler] = []
    betrieb = {stelle for stelle, _ in betriebsblaetter(abschnitt, daten)}
    for f in unbekannte_felder(abschnitt, daten):
        stelle = f.stelle
        wert = _wert_an_stelle(daten, stelle)
        aus_basis = any(
            _gleich(wert, _wert_an_stelle(quelle, stelle)) for quelle in (basis, datei)
        )
        if f.art == "feldname":
            if stelle not in betrieb:
                (feldnamen if aus_basis else fehler).append(f)
        elif aus_basis:
            _entferne(daten, stelle)
            hinweise.append(f"{f.feld}: unbekanntes Feld der Datei — nicht übernommen")
        else:
            fehler.append(f)
    if fehler:
        raise ValidierungError(fehler)
    for f, uebernommen in unter_alias(daten, feldnamen):
        hinweise.append(
            f"{f.feld}: Feldname — als {f.ziel} übernommen"
            if uebernommen
            else f"{f.feld}: Feldname — es gilt {f.ziel}, nicht übernommen"
        )
    rest = [
        f
        for f in unbekannte_felder(abschnitt, daten)
        if not (f.art == "feldname" and f.stelle in betrieb)
    ]
    if rest:  # unter dem Datei-Schlüssel neu geprüft (fail-closed)
        raise ValidierungError(rest)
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
    nimmt ihn auf, solange dort keiner steht — der wirksame Wert bleibt gleich.

    Unter ``mandant`` gilt ein Wert als Basis, wenn er gleich dem der Version bzw.
    Datei oder dem wirksamen ``buchhaltung.kontenrahmen`` ist: Er entfällt mit Hinweis
    (wie ein unbekanntes Feld der Datei — so auch beim Übernehmen, nachdem die Version
    ihn schon abgegeben hat; Prüfung P4b verhalten-3). Ein anderer Wert ist ein Fehler
    (gehört nach ``buchhaltung``)."""
    hinweise: list[str] = []
    for von, nach in UMZUG.items():
        quelle, _, feld = von.partition(".")
        ziel, _, ziel_feld = nach.partition(".")
        wert: Any = FEHLT
        if quelle in neu and feld in neu[quelle]:
            wert = neu[quelle].pop(feld)
            wirksam_ziel = lies_abschnitt(pfad, ziel).get(ziel_feld)
            if wirksam_ziel is None:
                wirksam_ziel = lies_abschnitt(pfad, quelle).get(feld)
            # „fehlt“ zählt nur bei der Basis — sonst fiele ein gelöschter Wert still
            # auf den Standard zurück
            datei_wert = (datei_abschnitt(pfad, quelle) or {}).get(feld)
            als_basis = [
                basis[quelle].get(feld, FEHLT),
                *(w for w in (datei_wert, wirksam_ziel) if w is not None),
            ]
            if not any(_gleich(wert, b) for b in als_basis):
                raise ValidierungError(
                    [Feldfehler(von, f"gehört nach {nach}", "umzug")]
                )
        elif ziel in neu:  # wirksam, auch aus einer festgelegten Datei
            wert = lies_abschnitt(pfad, quelle).get(feld, FEHLT)
        if wert is FEHLT or wert is None:
            continue
        stand_ziel = neu.get(ziel) or gespeichert(pfad, ziel)[0]
        if stand_ziel.get(ziel_feld) is not None:
            if quelle in neu:
                hinweise.append(f"{von}: es gilt {nach} — nicht übernommen")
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


def _meldewert(abschnitt: str, daten: Mapping[str, Any], feld: str) -> dict[str, Any]:
    """Was für das Feld ``abschnitt.feld`` gilt, als Blätter (``flach``): Fehlt es, der
    Standard des Modells (ein Pflichtfeld bzw. ein Standard ohne Normalform: fehlt);
    ``None`` und leere Zuordnungen zählen wie „fehlt“."""
    teile = feld.split(".")
    wert = _wert_an_stelle(daten, tuple(teile))
    if wert is FEHLT or wert is None:
        standard = _standardwert(abschnitt, teile)
        try:
            wert = None if standard is PydanticUndefined else serialisiere(standard)
        except TypeError:
            wert = None  # im Zweifel gilt ein gesetzter Wert als Änderung
    return {k: v for k, v in flach({"": wert}).items() if v is not None and v != {}}


def _meldepflichtig(
    abschnitt: str, vorher: Mapping[str, Any], nachher: Mapping[str, Any]
) -> set[str]:
    """Die meldepflichtigen Felder (A60), deren geltender Wert sich ändert — gegenüber
    dem Stand davor, bei der ersten Version gegenüber Datei bzw. Standard. Nicht der
    ganze Inhalt der ersten Version: Der steht nur im Journal (D27; Prüfung P4b
    verhalten-1, fach-3)."""
    kopf = f"{abschnitt}."
    treffer = set()
    for m in MELDEPFLICHTIG:
        if not m.startswith(kopf):
            continue
        feld = m.removeprefix(kopf)
        if _meldewert(abschnitt, vorher, feld) != _meldewert(abschnitt, nachher, feld):
            treffer.add(m)
    return treffer


def speichere(
    s: Session,
    pfad: str | Path,
    aenderungen: Sequence[Aenderung],
    *,
    person: str,
    grund: str,
    quelle: str,
    bestaetigung: Bestaetigung,
    berechtigte: Berechtigte,
    jetzt: datetime | None = None,
) -> Ergebnis:
    """Die Änderungen speichern — alle oder keine (A45); siehe Modul. Lockert die
    Änderung eine aktive Kontrolle (K3), entsteht statt der Versionen ein Antrag
    (``Ergebnis.antrag``)."""
    if quelle == "antrag":
        raise Einstellungsfehler(
            "", "Quelle „antrag“ nur über die Bestätigung eines Antrags"
        )
    ohne_benutzer = _ohne_benutzer(bestaetigung, berechtigte)
    return _speichere(
        s,
        Path(pfad),
        aenderungen,
        person=person,
        grund=grund,
        quelle=quelle,
        berechtigte=berechtigte,
        bestaetigung=bestaetigung,
        ohne_benutzer=ohne_benutzer,
        jetzt=jetzt,
    )


def _kopf(feld: str) -> str:
    return feld.partition(".")[0]


@dataclass
class _Vergleich:
    """Der wirksame Abschnitt vor der Änderung (Stand jetzt) und danach — als Ergebnis
    des Hauptladers (Werte wie im Modell, Standards eingesetzt), sonst roh (die Stufen
    deuten Rohwerte fail-closed). Je Abschnitt und Seite einmal, erst bei Bedarf."""

    pfad: Path
    neu: Mapping[str, Mapping[str, Any]]
    _werte: dict[tuple[str, bool], tuple[dict[str, Any] | None, dict[str, Any]]] = (
        field(default_factory=dict)
    )

    def _lies(
        self, abschnitt: str, nachher: bool
    ) -> tuple[dict[str, Any] | None, dict[str, Any]]:
        schluessel = (abschnitt, nachher)
        if schluessel not in self._werte:
            name = HAUPTLADER.get(abschnitt)
            typisiert: dict[str, Any] | None = None
            with pruefmodus(), ueberlagert(self.neu if nachher else {}):
                if name is not None:
                    try:
                        ergebnis = serialisiere(aufloesen(name)(self.pfad))
                    except (KonfigurationError, TypeError):
                        ergebnis = None
                    if isinstance(ergebnis, Mapping):
                        typisiert = dict(ergebnis)
                roh = copy.deepcopy(dict(lies_abschnitt(self.pfad, abschnitt)))
            self._werte[schluessel] = (typisiert, roh)
        return self._werte[schluessel]

    def paar(self, abschnitt: str) -> tuple[dict[str, Any], dict[str, Any], bool]:
        """(vorher, nachher, typisiert) — beide typisiert oder beide roh."""
        (ta, ra), (tn, rn) = self._lies(abschnitt, False), self._lies(abschnitt, True)
        if ta is not None and tn is not None:
            return ta, tn, True
        return ra, rn, False

    def gemischt(self, abschnitt: str) -> bool:
        """Liefert der Hauptlader nur auf einer Seite ein Ergebnis (der Abschnitt wird
        gültig bzw. ungültig)? Dann vergleicht ``paar`` Rohwerte, obwohl eine Seite
        wirkt, wie das Modell sie liest (Prüfung P4b sicher-4)."""
        (ta, _), (tn, _) = self._lies(abschnitt, False), self._lies(abschnitt, True)
        return (ta is None) != (tn is None)

    def vorher(self, abschnitt: str) -> tuple[dict[str, Any], bool]:
        typisiert, roh = self._lies(abschnitt, False)
        return (typisiert, True) if typisiert is not None else (roh, False)

    def nachher(self, abschnitt: str) -> tuple[dict[str, Any], bool]:
        typisiert, roh = self._lies(abschnitt, True)
        return (typisiert, True) if typisiert is not None else (roh, False)


def _in_der_version_an(kontrolle: str) -> bool:
    """Schaltet die jüngste Datenbank-Version die Kontrolle ein — auch wenn die Datei
    den Abschnitt festlegt (``datenbank_version``)? Was kein klares Aus ist, gilt als
    an (``kontrolle_an`` mit Rohwerten); ist die Datenbank nicht lesbar, scheitert die
    Änderung."""
    version = datenbank_version(_kopf(kontrolle))
    return version is not None and stufen.kontrolle_an(
        kontrolle, version, typisiert=False
    )


def _basis(abschnitt: str) -> dict[str, Any]:
    """Die Basis, die die Datei nicht wählen kann (Nachprüfung P4c, code-m1): die
    jüngste Datenbank-Version des Abschnitts — auch wenn die Datei ihn festlegt —,
    ohne Version ``{}`` (je Feld der Standard des Modells). Ist die Datenbank nicht
    lesbar, scheitert die Änderung (``EinstellungenNichtLesbar``, fail-closed wie
    ``_in_der_version_an``)."""
    return datenbank_version(abschnitt) or {}


def _bewerte(vergleich: _Vergleich) -> stufen.Bewertung:
    """Die höchste Stufe über alle geänderten Abschnitte (E6, Anhang A). Ob eine
    Kontrolle an ist, entscheidet der **alte** wirksame Stand (``stufen``); eine
    Kontrolle aus ``stufen.NUR_EINSCHALTBAR`` (``elster.vier_augen``) ist auch an, wenn
    sie nur die Datenbank-Version einschaltet — wie für Freigabe und Abgabe
    (``elster.freigabe.wirksamer_schalter``; Prüfung P4c, Gegenprüfung code-n2: eine
    eigene Konfiguration, die ``elster`` mit ``vier_augen: false`` festlegt, machte
    sonst die Lockerungen zu K2). Ist eine solche Kontrolle an, zählen ihre
    Lockerungen auch gegenüber ``_basis`` (``stufen.gegen_basis``; Nachprüfung P4c,
    code-m1: ohne Version des Abschnitts kam der alte Wert sonst aus der Datei des
    Aufrufers, und eine eigene Konfiguration mit dem gelockerten Wert speicherte ihn
    ohne Antrag). Wird ein Abschnitt gültig bzw. ungültig, ist die Änderung
    mindestens K2 (``gemischt``)."""
    kontrollen: dict[str, bool] = {}
    for regel in stufen.LOCKERUNGEN:
        if _kopf(regel.feld) not in vergleich.neu or regel.kontrolle in kontrollen:
            continue
        werte, typisiert = vergleich.vorher(_kopf(regel.kontrolle))
        kontrollen[regel.kontrolle] = stufen.kontrolle_an(
            regel.kontrolle, werte, typisiert=typisiert
        ) or (
            regel.kontrolle in stufen.NUR_EINSCHALTBAR
            and _in_der_version_an(regel.kontrolle)
        )
    bewertung = stufen.Bewertung()
    for abschnitt in vergleich.neu:
        alt, neu, typisiert = vergleich.paar(abschnitt)
        bewertung |= stufen.stufe(abschnitt, alt, neu, kontrollen, typisiert=typisiert)
        if any(kontrollen.get(k, False) for k in stufen.NUR_EINSCHALTBAR):
            nachher, typ = vergleich.nachher(abschnitt)
            bewertung |= stufen.gegen_basis(
                abschnitt, _basis(abschnitt), nachher, kontrollen, typisiert=typ
            )
        if vergleich.gemischt(abschnitt):
            # vorher gültig, nachher nicht (oder umgekehrt): fail-closed mindestens
            # K2 für den ganzen Abschnitt — sonst ginge ein K2-Feld über einen
            # ungültigen Zwischenstand ohne Code durch (Prüfung P4b sicher-4)
            bewertung |= stufen.Bewertung("K2", (abschnitt,))
    return bewertung


def _pruefe_aussperren(vergleich: _Vergleich, berechtigte: Berechtigte) -> None:
    """Kein Aussperren (A125, R13): Eine Kontrolle aus ``NUR_MIT_ZWEITER_PERSON``
    lässt sich mit eingerichteten Benutzern nur einschalten, wenn mindestens zwei
    aktive Personen das Recht haben — sonst wartete jede Meldung auf eine Person, die
    es nicht gibt. Ohne Benutzer ist Einschalten erlaubt (Anmeldename, D13)."""
    fehler: list[Feldfehler] = []
    for feld, recht in stufen.NUR_MIT_ZWEITER_PERSON.items():
        if _kopf(feld) not in vergleich.neu:
            continue
        alt, neu, typisiert = vergleich.paar(_kopf(feld))
        if stufen.kontrolle_an(
            feld, alt, typisiert=typisiert
        ) or not stufen.kontrolle_an(feld, neu, typisiert=typisiert):
            continue  # nicht eingeschaltet
        anzahl = berechtigte(recht)
        if anzahl is not None and anzahl < 2:
            text = (
                f"Vier-Augen braucht eine zweite Person mit dem Recht "
                f"‚{RECHT_TEXT[recht]}‘ – zuerst einladen (Einstellungen › Benutzer & "
                "Rollen)"
            )
            fehler.append(Feldfehler(feld, text, "aussperren"))
    if fehler:
        raise ValidierungError(fehler)


def _bezug_antrag(antrag_id: int) -> str:
    return f"einstellungsantrag:{antrag_id}"


def _beantrage(
    s: Session,
    geaendert: Mapping[str, dict[str, Any]],
    frisch: Mapping[str, Any],
    bewertung: stufen.Bewertung,
    *,
    person: str,
    grund: str,
    ohne_benutzer: bool,
    jetzt: datetime | None,
    hinweise: list[str],
) -> Ergebnis:
    """Die ganze Änderung als Antrag (D11) — keine Version. Wer bestätigt, hängt an
    der Kontrolle: Lockert eine Änderung zwei, ist sie getrennt zu beantragen."""
    recht = bewertung.recht
    if recht is None:
        kontrollen = ", ".join(sorted(bewertung.kontrollen))
        raise Einstellungsfehler(
            "",
            f"lockert mehrere Kontrollen ({kontrollen}) — je Kontrolle getrennt "
            "beantragen",
        )
    (kontrolle,) = bewertung.kontrollen
    antragsteller = betriebssystem_benutzer() if ohne_benutzer else person
    erstellt = jetzt or datetime.now()
    antrag = lege_antrag_an(
        s,
        [
            {
                "abschnitt": abschnitt,
                "basis": frisch[abschnitt].version if abschnitt in frisch else 0,
                "daten": normalform(daten),
            }
            for abschnitt, daten in geaendert.items()
        ],
        grund=grund,
        antragsteller=antragsteller,
        kontrolle=kontrolle,
        recht=recht.value,
        felder=bewertung.k3,
        erstellt_am=erstellt,
        gueltig_bis=erstellt + GUELTIG,
    )
    schreibe(
        s,
        VORGANG_BEANTRAGT,
        "einstellungsantrag",
        str(antrag.id),
        nachher={
            "status": antrag.status,
            "antragsteller": antrag.antragsteller,
            "abschnitte": [a["abschnitt"] for a in antrag.aenderungen],
            "felder": antrag.felder,
            "kontrolle": antrag.kontrolle,
            "recht": antrag.recht,
            "inhalt_hash": antrag.inhalt_hash,
            "gueltig_bis": antrag.gueltig_bis.isoformat(),
        },
        grund=grund,
        bezug=_bezug_antrag(antrag.id),
        person=antragsteller,
    )
    hinweis = (
        f"Antrag {antrag.id} angelegt ({', '.join(antrag.felder)} lockert "
        f"{kontrolle}) — eine zweite Person mit dem Recht ‚{RECHT_TEXT[recht]}‘ "
        "bestätigt ihn innerhalb von 7 Tagen; bis dahin gilt der bisherige Stand"
    )
    return Ergebnis(antrag=antrag.id, hinweise=[*hinweise, hinweis])


def _speichere(
    s: Session,
    pfad: Path,
    aenderungen: Sequence[Aenderung],
    *,
    person: str,
    grund: str,
    quelle: str,
    berechtigte: Berechtigte,
    bestaetigung: Bestaetigung | None,
    ohne_benutzer: bool,
    jetzt: datetime | None,
    antrag: Antrag | None = None,
) -> Ergebnis:
    """Der gemeinsame Weg von ``speichere`` und ``bestaetige_antrag`` (``antrag``:
    die Stufen sind dann schon entschieden; Validierung, Aussperren und Sperren
    gelten erneut)."""
    if not grund.strip():
        raise Einstellungsfehler("", "Grund fehlt — jede Änderung braucht einen Grund")
    _ohne_steuerzeichen(grund)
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
            _pruefe_platzhalterfelder(pfad, a.abschnitt, a.daten, datei)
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
        vergleich = _Vergleich(pfad, geaendert)
        _pruefe_aussperren(vergleich, berechtigte)
        if gesperrt := pruefe_sperren(s, pfad, {}, geaendert):
            raise gesperrt[0]
        bewertung = _bewerte(vergleich)  # auch beim Antrag: neu bewertet (sicher-3)
        vorher_stand = {
            ab: frisch[ab].daten
            if ab in frisch
            else zum_speichern(ab, datei_abschnitt(pfad, ab) or {})
            for ab in geaendert
        }
        datei_hashes = {
            ab: abschnitt_hash(datei_abschnitt(pfad, ab)) for ab in geaendert
        }

    if antrag is not None:
        _passt_zum_antrag(antrag, bewertung)
    elif bewertung.stufe == "K3":
        return _beantrage(
            s,
            geaendert,
            frisch,
            bewertung,
            person=person,
            grund=grund,
            ohne_benutzer=ohne_benutzer,
            jetzt=jetzt,
            hinweise=hinweise,
        )
    elif bewertung.stufe == "K2" and bestaetigung is not None and not bestaetigung.k2:
        raise BestaetigungNoetig("K2", list(bewertung.k2))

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
            antrag_id=antrag.id if antrag is not None else None,
            datei_hash=datei_hashes[abschnitt],
            jetzt=jetzt,
        )
        vorher, nachher = _unterschied(vorher_stand[abschnitt], daten)
        melden |= _meldepflichtig(abschnitt, vorher_stand[abschnitt], daten)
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
        if not version.vollstaendig:
            ergebnis.unvollstaendig[abschnitt] = list(version.fehlend)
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
    bestaetigung: Bestaetigung,
    berechtigte: Berechtigte,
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
        # der Kontenrahmen, wie er in der Datei wirkt — nicht aus der Version von
        # mandant, die ihn schon abgegeben hat (Prüfung P4b verhalten-3)
        roh, umzug = mit_umzug_der_datei(pfad, name, roh)
        hinweise += umzug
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
        bestaetigung=bestaetigung,
        berechtigte=berechtigte,
        jetzt=jetzt,
    )
    ergebnis.hinweise = [*hinweise, *ergebnis.hinweise]
    return ergebnis


# ---------------------------------------------------------------------------
# Anträge (K3, D11, D12, D13, N7, N14)
# ---------------------------------------------------------------------------


def recht_zum_bestaetigen(antrag: Antrag) -> Recht:
    """Das Recht, das den Antrag bestätigt (D12): das seiner Kontrolle
    (``stufen.KONTROLLEN``), nicht die gespeicherte Spalte ``recht``. Ist die Kontrolle
    unbekannt oder passt die Spalte nicht dazu (an accounti vorbei angelegt):
    ``AntragError`` — fest, bevor der Code abgefragt wird (fail-closed, Prüfung P4b
    sicher-3)."""
    recht = stufen.KONTROLLEN.get(antrag.kontrolle)
    if recht is None:
        raise AntragError(
            antrag.id,
            "unbekannte Kontrolle — an accounti vorbei angelegt; ablehnen und neu "
            "beantragen",
        )
    if antrag.recht != recht.value:
        raise AntragError(
            antrag.id,
            f"Recht passt nicht zur Kontrolle {antrag.kontrolle} (bestätigt mit "
            f"‚{RECHT_TEXT[recht]}‘) — an accounti vorbei angelegt; ablehnen und neu "
            "beantragen",
        )
    return recht


def recht_zum_ablehnen(antrag: Antrag, person: str) -> Recht:
    """Das Recht, mit dem ``person`` den Antrag ablehnt (D12, N7) — fest, bevor der
    Code abgefragt wird: Die antragstellende Person zieht mit ``VERWALTEN`` zurück,
    jede andere braucht das Recht der Kontrolle (aus ``KONTROLLEN``, nicht aus der
    Spalte ``recht``; bei unbekannter Kontrolle ``VERWALTEN``)."""
    if person == antrag.antragsteller:
        return Recht.VERWALTEN
    return stufen.KONTROLLEN.get(antrag.kontrolle, Recht.VERWALTEN)


def _passt_zum_antrag(antrag: Antrag, bewertung: stufen.Bewertung) -> None:
    """Beim Bestätigen ist die Stufe neu bewertet: Die Änderung muss genau die
    Kontrolle des Antrags mit genau seinen Feldern lockern. Sonst bräuchte sie ein
    anderes Recht (K2 bzw. K1: ``VERWALTEN``, kein Antrag) oder „lockert …“ zeigte
    etwas anderes, als geschieht — fail-closed abgewiesen (Prüfung P4b sicher-3)."""
    if bewertung.stufe != "K3":
        raise AntragError(
            antrag.id,
            f"lockert {antrag.kontrolle} nicht — neu bewertet {bewertung.stufe} "
            f"(Recht ‚{RECHT_TEXT[Recht.VERWALTEN]}‘, kein Antrag); ablehnen",
        )
    if bewertung.kontrollen != {antrag.kontrolle} or set(bewertung.k3) != set(
        antrag.felder
    ):
        raise AntragError(
            antrag.id,
            f"lockert nicht genau {antrag.kontrolle} mit den Feldern des Antrags — "
            "ablehnen und neu beantragen",
        )


def _entscheidende_person(
    antrag: Antrag,
    person: str,
    bestaetigung: Bestaetigung,
    berechtigte: Berechtigte,
    recht: Callable[[str], Recht],
) -> str:
    """Wer bestätigt bzw. ablehnt: ohne Benutzer der Anmeldename über die UID (D13),
    sonst die per **eigenem Einmalcode** bestätigte Person mit dem nötigen Recht."""
    try:
        ohne = _ohne_benutzer(bestaetigung, berechtigte)
    except Einstellungsfehler as fehler:
        raise AntragError(antrag.id, fehler.meldung) from None
    if ohne:
        return betriebssystem_benutzer()
    if bestaetigung.verfahren != "einmalcode":
        raise AntragError(
            antrag.id, "nur mit eigenem Code (Einmalcode, nicht im Verwaltungsmodus)"
        )
    noetig = recht(person)
    if noetig not in bestaetigung.rechte:
        raise AntragError(antrag.id, f"braucht das Recht ‚{RECHT_TEXT[noetig]}‘")
    return person


def _offen(s: Session, antrag_id: int) -> Antrag:
    antrag = lade_antrag(s, antrag_id)
    if antrag is None:
        raise AntragError(antrag_id, "gibt es nicht")
    if antrag.status != "offen":
        raise AntragError(antrag_id, f"ist nicht mehr offen ({antrag.status})")
    return antrag


def _verfall(
    antrag: Antrag, jetzt: datetime, frisch: Mapping[str, Any]
) -> tuple[str, str] | None:
    """(Status, Meldung), wenn der Antrag abgelaufen (7 Tage) oder veraltet ist (eine
    Basisversion ist nicht mehr die aktuelle), sonst ``None``."""
    if jetzt > antrag.gueltig_bis:
        return (
            "abgelaufen",
            f"abgelaufen am {antrag.gueltig_bis:%d.%m.%Y %H:%M} (7 Tage) — neu "
            "beantragen",
        )
    veraltet = [
        a["abschnitt"]
        for a in antrag.aenderungen
        if (frisch[a["abschnitt"]].version if a["abschnitt"] in frisch else 0)
        != a["basis"]
    ]
    if veraltet:
        return (
            "veraltet",
            f"veraltet — {', '.join(veraltet)} inzwischen geändert; neu beantragen",
        )
    return None


def _setze_verfallen(
    s: Session, antrag: Antrag, status: str, meldung: str, jetzt: datetime
) -> None:
    entscheide_antrag(s, antrag.id, status, am=jetzt)
    schreibe(
        s,
        f"einstellungsantrag_{status}",
        "einstellungsantrag",
        str(antrag.id),
        vorher={"status": "offen"},
        nachher={"status": status},
        grund=meldung,
        bezug=_bezug_antrag(antrag.id),
        person="accounti",
    )


def bestaetige_antrag(
    s: Session,
    pfad: str | Path,
    antrag_id: int,
    *,
    person: str,
    bestaetigung: Bestaetigung,
    berechtigte: Berechtigte,
    inhalt_hash: str | None = None,
    jetzt: datetime | None = None,
) -> Ergebnis:
    """Den Antrag bestätigen und seine Versionen schreiben (``quelle="antrag"``,
    ``antrag_id``; Person und Grund der antragstellenden Person).

    Bestätigt nur eine **zweite** Person mit dem Recht der Kontrolle und eigenem
    Einmalcode (ohne Benutzer: ein anderer Anmeldename). Der gespeicherte Inhalt muss
    zu ``inhalt_hash`` passen, und — wenn angegeben — ``inhalt_hash`` zu dem, was die
    Person gesehen hat (N14). Abgelaufen bzw. veraltet → ``AntragVerfallenError`` (der
    Status ist dann geschrieben, der Aufrufer committet). Validierung, Aussperren und
    Sperren gelten erneut (``GesperrtError`` lässt den Antrag offen)."""
    pfad = Path(pfad)
    _gelesener_stand(s)
    schreibsperre(s.connection())  # erst sperren, dann den Antrag frisch lesen
    antrag = _offen(s, antrag_id)
    recht = recht_zum_bestaetigen(antrag)
    wer = _entscheidende_person(
        antrag, person, bestaetigung, berechtigte, lambda _: recht
    )
    if wer == antrag.antragsteller:
        raise AntragError(
            antrag_id,
            f"von {wer} selbst gestellt — eine zweite Person muss bestätigen",
        )
    if not inhalt_unveraendert(s, antrag_id):
        raise AntragError(
            antrag_id,
            "Inhalt passt nicht zum Hash — an accounti vorbei geändert; ablehnen und "
            "neu beantragen",
        )
    if inhalt_hash is not None and inhalt_hash != antrag.inhalt_hash:
        raise AntragError(
            antrag_id,
            "nicht der angezeigte Antrag (Hash weicht ab) — neu anzeigen und prüfen",
        )
    if meldung := _steuerzeichen_meldung("Grund des Antrags", antrag.grund):
        # an accounti vorbei gesetzt: Die Anzeige vor dem Code war nicht verlässlich
        raise AntragError(antrag_id, f"{meldung}; ablehnen und neu beantragen")
    zeit = jetzt or datetime.now()
    if verfallen := _verfall(antrag, zeit, aktuelle_zeilen(s)):
        status, meldung = verfallen
        _setze_verfallen(s, antrag, status, meldung, zeit)
        raise AntragVerfallenError(antrag_id, status, meldung)
    ergebnis = _speichere(
        s,
        pfad,
        [Aenderung(a["abschnitt"], a["daten"], a["basis"]) for a in antrag.aenderungen],
        person=antrag.antragsteller,
        grund=antrag.grund,
        quelle="antrag",
        berechtigte=berechtigte,
        bestaetigung=None,
        ohne_benutzer=False,
        jetzt=jetzt,
        antrag=antrag,
    )
    entschieden = entscheide_antrag(
        s, antrag_id, "bestaetigt", am=zeit, von=wer, versionen=ergebnis.versionen
    )
    schreibe(
        s,
        "einstellungsantrag_bestaetigt",
        "einstellungsantrag",
        str(antrag_id),
        vorher={"status": "offen"},
        nachher={
            "status": entschieden.status,
            "antragsteller": entschieden.antragsteller,
            "entschieden_von": entschieden.entschieden_von,
            "versionen": entschieden.versionen,
        },
        grund=antrag.grund,
        bezug=_bezug_antrag(antrag_id),
        person=wer,
    )
    ergebnis.antrag = antrag_id
    return ergebnis


def lehne_antrag_ab(
    s: Session,
    antrag_id: int,
    *,
    person: str,
    grund: str,
    bestaetigung: Bestaetigung,
    berechtigte: Berechtigte,
    jetzt: datetime | None = None,
) -> Antrag:
    """Den Antrag ablehnen bzw. zurückziehen (D12, N7) — mit Grund; Recht nach
    ``recht_zum_ablehnen``, mit eigenem Einmalcode (ohne Benutzer: Anmeldename)."""
    if not grund.strip():
        raise Einstellungsfehler("", "Grund fehlt — eine Ablehnung braucht einen Grund")
    _ohne_steuerzeichen(grund)
    schreibsperre(s.connection())
    antrag = _offen(s, antrag_id)
    wer = _entscheidende_person(
        antrag,
        person,
        bestaetigung,
        berechtigte,
        lambda p: recht_zum_ablehnen(antrag, p),
    )
    entschieden = entscheide_antrag(
        s, antrag_id, "abgelehnt", am=jetzt or datetime.now(), von=wer, grund=grund
    )
    schreibe(
        s,
        "einstellungsantrag_abgelehnt",
        "einstellungsantrag",
        str(antrag_id),
        vorher={"status": "offen"},
        nachher={"status": entschieden.status, "entschieden_von": wer},
        grund=grund,
        bezug=_bezug_antrag(antrag_id),
        person=wer,
    )
    return entschieden


def verfalle_antraege(s: Session, *, jetzt: datetime | None = None) -> list[int]:
    """Offene Anträge, die abgelaufen oder veraltet sind, so kennzeichnen (Journal) —
    für die Liste der Anträge; liefert ihre Nummern."""
    schreibsperre(s.connection())
    zeit = jetzt or datetime.now()
    frisch = aktuelle_zeilen(s)
    verfallen: list[int] = []
    for antrag in lade_antraege(s, "offen"):
        if ergebnis := _verfall(antrag, zeit, frisch):
            _setze_verfallen(s, antrag, *ergebnis, zeit)
            verfallen.append(antrag.id)
    return verfallen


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
    "GUELTIG",
    "Aenderung",
    "Berechtigte",
    "Bestaetigung",
    "KonfigurationError",
    "bestaetige_antrag",
    "entferne_geheimnis",
    "festgehaltene_standards",
    "halte_standards_fest",
    "halte_standards_nach_upgrade",
    "lehne_antrag_ab",
    "recht_zum_ablehnen",
    "recht_zum_bestaetigen",
    "setze_abschnitt",
    "setze_feld",
    "setze_geheimnis",
    "setze_periodenwert",
    "speichere",
    "uebernehme_aus_datei",
    "verfalle_antraege",
]


# ---------------------------------------------------------------------------
# Geheimnisse (E4, A48, D8, D22)
# ---------------------------------------------------------------------------


def _geheimfeld(name: str) -> Geheimfeld:
    feld = GEHEIMFELDER.get(name)
    if feld is None:
        namen = ", ".join(sorted(GEHEIMFELDER))
        raise Einstellungsfehler(name, f"kein Geheimfeld (erlaubt: {namen})")
    return feld


def setze_geheimnis(
    s: Session,
    kuerzel: str,
    name: str,
    wert: str,
    *,
    person: str,
    schluessel: str | None,
    jetzt: datetime | None = None,
) -> GeheimnisInfo:
    """Das Geheimnis ``name`` setzen bzw. ersetzen — nur als Chiffrat (AES-GCM mit
    ``ACCOUNTI_SCHLUESSEL``, gebunden an ``<kürzel>:<name>``, D22). Erlaubt sind die
    Namen aus ``GEHEIMFELDER`` mit ihrer Formprüfung; keine Meldung und kein
    Journaleintrag nennt den Wert (nur „Geheimnis <name> gesetzt/ersetzt“)."""
    feld = _geheimfeld(name)
    if fehler := feld.pruefe(wert):
        raise Einstellungsfehler(name, fehler)
    if not schluessel:
        msg = (
            f"{UMGEBUNG} fehlt — Geheimnisse werden nur verschlüsselt gespeichert; "
            "einen Schlüssel erzeugt 'accounti bank schluessel'"
        )
        raise TresorError(msg)
    chiffrat = verschluessele({"wert": wert}, schluessel, f"{kuerzel}:{name}")
    schreibsperre(s.connection())
    info, ersetzt = speichere_geheimnis(
        s, name, chiffrat, am=jetzt or datetime.now(), von=person
    )
    vorgang = "ersetzt" if ersetzt else "gesetzt"
    schreibe(
        s,
        f"geheimnis_{vorgang}",
        "geheimnis",
        name,
        vorher={"gesetzt": True} if ersetzt else None,
        nachher={"gesetzt": True},
        grund=f"Geheimnis {name} {vorgang}",
        bezug=f"geheimnis:{name}",
        person=person,
    )
    return info


def entferne_geheimnis(
    s: Session, name: str, *, person: str, grund: str, jetzt: datetime | None = None
) -> None:
    """Das Geheimnis ``name`` löschen (Journal „Geheimnis <name> entfernt“ mit Grund);
    danach gilt wieder nur der Wert im Modell."""
    _geheimfeld(name)
    if not grund.strip():
        raise Einstellungsfehler(name, "Grund fehlt — Entfernen braucht einen Grund")
    _ohne_steuerzeichen(grund, feld=name)
    schreibsperre(s.connection())
    if not loesche_geheimnis(s, name):
        raise Einstellungsfehler(name, "Geheimnis nicht gesetzt — nichts zu entfernen")
    schreibe(
        s,
        "geheimnis_entfernt",
        "geheimnis",
        name,
        vorher={"gesetzt": True},
        nachher=None,
        grund=f"Geheimnis {name} entfernt: {grund}",
        bezug=f"geheimnis:{name}",
        person=person,
    )


# ---------------------------------------------------------------------------
# Anzeige (CLI ``zeigen``, ab P5 die Seiten): Geheimfelder nur als Markierung (A48)
# ---------------------------------------------------------------------------

_VARIABLE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


def _markierung(
    wert: Any, info: GeheimnisInfo | None, umgebung: Mapping[str, str]
) -> str:
    if isinstance(wert, str) and (namen := _VARIABLE.findall(wert)):
        da = "gesetzt" if all(n in umgebung for n in namen) else "nicht gesetzt"
        return f"«aus Umgebungsvariable {', '.join(namen)} ({da})»"
    if wert is not FEHLT and wert is not None and wert != "":
        return "«in der Datei gesetzt»"
    if info is not None:
        return f"«gesetzt am {info.gesetzt_am:%d.%m.%Y} von {info.gesetzt_von}»"
    return "«nicht gesetzt»"


def geheimnisstand(
    s: Session, pfad: str | Path, umgebung: Mapping[str, str] | None = None
) -> dict[str, str]:
    """Je Geheimfeld, woher der Wert kommt — als Markierung, nie der Wert: „«aus
    Umgebungsvariable SMTP_PASS (gesetzt)»“ (ein ``${VAR}`` der Datei geht vor),
    „«gesetzt am 21.10.2026 von jan»“ oder „«nicht gesetzt»“."""
    umgebung = os.environ if umgebung is None else umgebung
    gesetzt = {g.name: g for g in lade_geheimnisse(s)}
    stand: dict[str, str] = {}
    for feld in GEHEIMFELDER:
        abschnitt, _, rest = feld.partition(".")
        wert = wert_an(lies_abschnitt(pfad, abschnitt), tuple(rest.split(".")))
        stand[feld] = _markierung(wert, gesetzt.get(feld), umgebung)
    return stand


def wirksam(s: Session, pfad: str | Path, abschnitt: str) -> dict[str, Any]:
    """Der wirksame Abschnitt für Anzeigen (``lies_abschnitt``, Platzhalter als Text)
    mit den Geheimfeldern als Markierung (``geheimnisstand``) — nie ein Geheimnis."""
    daten = lies_abschnitt(pfad, abschnitt)
    for feld, marke in geheimnisstand(s, pfad).items():
        kopf, _, rest = feld.partition(".")
        if kopf != abschnitt:
            continue
        knoten: Any = daten
        *weg, blatt = rest.split(".")
        for teil in weg:
            if not isinstance(knoten, dict):
                break
            if not isinstance(knoten.get(teil), dict):
                knoten[teil] = {}
            knoten = knoten[teil]
        if isinstance(knoten, dict):
            knoten[blatt] = marke
    return daten
