"""Fristenliste mit Stand (Baustein 10c P2, D6, D6a, D6b; A120, AK11, AK64).

Die Fristen der nächsten zwölf Monate und alle überfälligen — je Zeitraum mit dem
Meldestand aus der Datenbank (``elster.meldestand``), ohne die Voranmeldung zu rechnen
(A19). ``steuer.fristen`` bleibt rein; hier kommen Periodenwerte je Jahr, Geschichte
und Uhr dazu.

- **Fenster:** ``fristenkalender`` läuft für jedes berührte Jahr mit den Werten dieses
  Jahres — vom früheren aus ``heute.year − 1`` und dem Jahr der Untergrenze bis zum
  Jahr von ``heute + monate``. Künftig ist ``heute ≤ faellig_am < heute + monate``.
- **Meldeweg über accounti** (D6b): je Meldeart (USt-VA, Sondervorauszahlung) erst mit
  einer Freigabe oder echten Übermittlung, und erst ab dem ersten Zeitraum mit
  Geschichte (Untergrenze, D6). Ohne ihn, auch für einen Zeitraum vor der Untergrenze,
  stehen nur die künftigen Fristen da, neutral (``OFFEN``, ohne Stufe): accounti kann
  „noch nie abgegeben“ nicht von „woanders abgegeben“ unterscheiden.
- **Überfällig** (nur mit Meldeweg): abgelaufen und nicht übermittelt, ab der
  Untergrenze. Abgelaufene, übermittelte Zeiträume bleiben nur mit laufender
  Berichtigung in der Liste (Plan P2, W3).
- **ZM und OSS** gibt man im BZSt-Portal ab: ``OFFEN``, solange der Zeitraum läuft,
  danach ``IM_PORTAL``; überfällig bis sieben Tage nach der Frist, dann nicht mehr in
  der Liste.
- **Reihenfolge:** überfällige zuerst, dann ``(faellig_am, art)`` wie
  ``fristenkalender``.
"""

from __future__ import annotations

import calendar
import enum
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Literal

from sqlalchemy.orm import Session

from accounti.elster.meldestand import (
    Meldegeschichte,
    Meldestand,
    MeldestandInfo,
    lade_geschichte,
    meldestand,
)
from accounti.models.elster import Meldeart
from accounti.steuer.fristen import Frist, faellige_fristen, fristenkalender
from accounti.steuer.zeitraum import Zeitraum

__all__ = [
    "Fristeintrag",
    "Fristwerte",
    "Meldestand",
    "Stufe",
    "bereite_meldungen",
    "freigegebene_meldungen",
    "fristenliste",
    "fristwerte",
    "jahre_im_fenster",
    "lade_meldegeschichten",
    "offene_fristen",
]

BALD_TAGE = 7  # Stufe „bald“ (A14) über faellige_fristen
NACHLAUF_PORTAL = 7  # ZM und OSS: „überfällig“ bis sieben Tage nach der Frist
# Meldearten mit Meldeweg über accounti; ZM und OSS gibt man im BZSt-Portal ab
MELDEARTEN = {"UStVA": Meldeart.USTVA, "Sondervorauszahlung": Meldeart.DAUERFRIST}
_BEREIT = (Meldestand.VORBEREITET, Meldestand.EINE_VON_ZWEI)
_ZUR_FREIGABE = (*_BEREIT, Meldestand.FREIGEGEBEN)
Meldezeitraum = Literal["monat", "quartal"]


class Stufe(enum.IntEnum):
    """Dringlichkeit (A14); Schritt 7 verschiebt sie nach ``uebersicht``."""

    UEBERFAELLIG = 0
    HEUTE = 1
    BALD = 2
    UEBRIG = 3


@dataclass(frozen=True)
class Fristwerte:
    """Periodenwerte je Jahr und der wirksame Vier-Augen-Schalter (T1)."""

    voranmeldungszeitraum: Mapping[int, Meldezeitraum]
    dauerfrist: Mapping[int, bool]
    oss_quartale: Mapping[int, frozenset[int]]
    zm: Meldezeitraum | None
    bundesland: str | None
    vier_augen: bool  # wirksamer_schalter(lade_elster(pfad).vier_augen).an


@dataclass(frozen=True)
class Fristeintrag:
    frist: Frist
    stand: Meldestand
    resttage: int  # negativ: überfällig seit
    stufe: Stufe
    erste_person: str | None  # bei „1 von 2“ (auch als Berichtigung)
    zahllast: Decimal | None  # nur aus einer Freigabe (Kz 83)
    freigabe_am: datetime | None  # „laut Freigabe vom …“ (F5)
    berichtigung: Meldestand | None  # „1 von 2“ bzw. freigegeben nach der Abgabe
    meldeweg: bool  # Stand über accounti: Meldeart aktiv, ab der Untergrenze (D6b, D6)
    ziel: str | None  # Freigabe auf /freigaben, sonst None


def fristwerte(
    pfad: str | Path,
    jahre: Iterable[int],
    *,
    zm: str | None = None,
    voranmeldungszeitraum: str | None = None,
    dauerfrist: bool | None = None,
    oss: bool | None = None,
    bundesland: str | None = None,
) -> Fristwerte:
    """Liest die Werte der Jahre über den gebundenen Stand (``lade_elster``,
    ``lade_oss``). Überschreibungen der CLI gelten für alle Jahre (F23): ``oss`` an =
    alle Quartale, aus = keine, ``None`` = ``mandant.oss`` je Quartal.
    ``KonfigurationError`` bzw. ``ValueError`` bei ungültigen Werten."""
    from accounti.elster.freigabe import wirksamer_schalter
    from accounti.elster.konfiguration import BUNDESLAENDER, lade_elster, lade_oss

    einstellungen = lade_elster(pfad)
    jahre = sorted(set(jahre))
    zm = zm if zm is not None else einstellungen.zm_zeitraum
    zm_wert = _meldezeitraum(zm, "ZM-Meldezeitraum") if zm is not None else None
    vz = (
        _meldezeitraum(voranmeldungszeitraum, "Voranmeldungszeitraum")
        if voranmeldungszeitraum is not None
        else None
    )
    land = (bundesland or einstellungen.bundesland or "").upper() or None
    if land is not None and land not in BUNDESLAENDER:
        raise ValueError(f"Bundesland {land} unbekannt")
    if oss is None:
        oss_quartale = {
            j: frozenset(
                q for q in range(1, 5) if lade_oss(pfad, date(j, 3 * q - 2, 1))
            )
            for j in jahre
        }
    else:
        alle = frozenset(range(1, 5)) if oss else frozenset()
        oss_quartale = dict.fromkeys(jahre, alle)
    return Fristwerte(
        voranmeldungszeitraum={
            j: vz or einstellungen.voranmeldungszeitraum_fuer(j) for j in jahre
        },
        dauerfrist={
            j: einstellungen.dauerfrist_fuer(j) if dauerfrist is None else dauerfrist
            for j in jahre
        },
        oss_quartale=oss_quartale,
        zm=zm_wert,
        bundesland=land,
        vier_augen=wirksamer_schalter(einstellungen.vier_augen).an,
    )


def _meldezeitraum(wert: str, was: str) -> Meldezeitraum:
    if wert == "monat":
        return "monat"
    if wert == "quartal":
        return "quartal"
    raise ValueError(f"{was} {wert!r}: erwartet monat oder quartal")


def lade_meldegeschichten(session: Session) -> dict[Meldeart, Meldegeschichte]:
    """Je Meldeart zwei Abfragen (T6)."""
    return {art: lade_geschichte(session, art) for art in Meldeart}


def _ende(heute: date, monate: int) -> date:
    """``heute + monate`` Monate (am Monatsende gekürzt)."""
    jahr, monat = divmod(heute.month - 1 + monate, 12)
    jahr, monat = heute.year + jahr, monat + 1
    return date(jahr, monat, min(heute.day, calendar.monthrange(jahr, monat)[1]))


def jahre_im_fenster(
    heute: date,
    monate: int = 12,
    geschichte: Mapping[Meldeart, Meldegeschichte] | None = None,
) -> range:
    """Die Jahre, für die ``fristenliste`` Periodenwerte braucht (Plan P2, W4)."""
    beginn = heute.year - 1
    for g in (geschichte or {}).values():
        erster = g.erster_zeitraum()
        if erster is not None:
            beginn = min(beginn, Zeitraum.lies(erster).jahr)
    return range(beginn, _ende(heute, monate).year + 1)


def fristenliste(
    session: Session,
    heute: date,
    werte: Fristwerte,
    *,
    monate: int = 12,
    geschichte: Mapping[Meldeart, Meldegeschichte] | None = None,
) -> list[Fristeintrag]:
    """Künftige Fristen bis ``heute + monate`` und alle überfälligen, mit Stand; lädt
    die Geschichte selbst, wenn ``geschichte`` fehlt. ``ValueError``, wenn ``werte``
    ein Jahr des Fensters fehlt."""
    if geschichte is None:
        geschichte = lade_meldegeschichten(session)
    jahre = jahre_im_fenster(heute, monate, geschichte)
    fehlen = [
        j
        for j in jahre
        if j not in werte.voranmeldungszeitraum
        or j not in werte.dauerfrist
        or j not in werte.oss_quartale
    ]
    if fehlen:
        msg = f"Fristwerte fehlen für {', '.join(map(str, fehlen))}"
        raise ValueError(msg)
    ende = _ende(heute, monate)
    eintraege: list[Fristeintrag] = []
    for jahr in jahre:
        for frist in fristenkalender(
            jahr,
            voranmeldungszeitraum=werte.voranmeldungszeitraum[jahr],
            dauerfrist=werte.dauerfrist[jahr],
            zm=werte.zm,
            oss=werte.oss_quartale[jahr],
            bundesland=werte.bundesland,
        ):
            art = MELDEARTEN.get(frist.art)
            if art is None:
                eintrag = _im_portal(frist, heute, ende)
            else:
                g = geschichte.get(art)
                eintrag = _ueber_accounti(frist, heute, ende, g, werte.vier_augen)
            if eintrag is not None:
                eintraege.append(eintrag)
    return sorted(
        eintraege,
        key=lambda e: (
            e.stufe is not Stufe.UEBERFAELLIG,
            e.frist.faellig_am,
            e.frist.art,
        ),
    )


def _stufe(frist: Frist, heute: date) -> Stufe:
    if frist.faellig_am < heute:
        return Stufe.UEBERFAELLIG
    if frist.faellig_am == heute:
        return Stufe.HEUTE
    if faellige_fristen([frist], heute, vorlauf_tage=BALD_TAGE):
        return Stufe.BALD
    return Stufe.UEBRIG


def _im_portal(frist: Frist, heute: date, ende: date) -> Fristeintrag | None:
    """ZM und OSS: accounti sieht die Abgabe im BZSt-Portal nicht."""
    resttage = (frist.faellig_am - heute).days
    if resttage < -NACHLAUF_PORTAL or frist.faellig_am >= ende:
        return None
    laeuft = heute <= Zeitraum.lies(frist.zeitraum).bis
    return Fristeintrag(
        frist=frist,
        stand=Meldestand.OFFEN if laeuft else Meldestand.IM_PORTAL,
        resttage=resttage,
        stufe=_stufe(frist, heute),
        erste_person=None,
        zahllast=None,
        freigabe_am=None,
        berichtigung=None,
        meldeweg=False,
        ziel=None,
    )


def _ueber_accounti(
    frist: Frist,
    heute: date,
    ende: date,
    geschichte: Meldegeschichte | None,
    vier_augen: bool,
) -> Fristeintrag | None:
    """USt-VA und Sondervorauszahlung (Zeitraum = Jahr, vorbereitet ab 1. Januar).
    Ohne Meldeweg und vor der Untergrenze (D6, D6b): nur künftige Fristen, neutral —
    ``OFFEN``, ohne Stufe, ``meldeweg`` aus (Plan P2, Prüfung A, F2)."""
    resttage = (frist.faellig_am - heute).days
    kuenftig = heute <= frist.faellig_am < ende
    erster = geschichte.erster_zeitraum() if geschichte is not None else None
    zeitraum = Zeitraum.lies(frist.zeitraum)
    if geschichte is None or erster is None or zeitraum.von < Zeitraum.lies(erster).von:
        if not kuenftig:
            return None
        return Fristeintrag(
            frist=frist,
            stand=Meldestand.OFFEN,
            resttage=resttage,
            stufe=Stufe.UEBRIG,  # ohne Stufe (D6b)
            erste_person=None,
            zahllast=None,
            freigabe_am=None,
            berichtigung=None,
            meldeweg=False,
            ziel=None,
        )
    if frist.faellig_am >= ende:
        return None
    info = meldestand(geschichte, frist.zeitraum, vier_augen=vier_augen)
    if not kuenftig and info.stand is Meldestand.UEBERMITTELT and not info.berichtigung:
        return None
    laeuft = (
        heute < zeitraum.von
        if frist.art == "Sondervorauszahlung"
        else heute <= zeitraum.bis
    )
    stand = info.stand
    if laeuft and stand is Meldestand.VORBEREITET:
        stand = Meldestand.OFFEN
    stufe = Stufe.UEBRIG if stand is Meldestand.UEBERMITTELT else _stufe(frist, heute)
    return Fristeintrag(
        frist=frist,
        stand=stand,
        resttage=resttage,
        stufe=stufe,
        erste_person=_erste_person(info),
        zahllast=info.zahllast,
        freigabe_am=info.freigabe_am,
        berichtigung=info.berichtigung,
        meldeweg=True,
        ziel=_ziel(frist, stand, info.berichtigung),
    )


def _erste_person(info: MeldestandInfo) -> str | None:
    eine = Meldestand.EINE_VON_ZWEI
    if (info.stand is eine or info.berichtigung is eine) and info.personen:
        return info.personen[0]
    return None


def _ziel(
    frist: Frist, stand: Meldestand, berichtigung: Meldestand | None
) -> str | None:
    """Die Freigabe auf ``/freigaben`` — bei vorbereitet, „1 von 2“, freigegeben und
    laufender Berichtigung (Plan P2, W8)."""
    if stand not in _ZUR_FREIGABE and berichtigung is None:
        return None
    if frist.art == "Sondervorauszahlung":
        return f"/freigaben#dauerfrist-{frist.zeitraum}"
    return f"/freigaben#ustva-{frist.zeitraum}"


def bereite_meldungen(eintraege: Iterable[Fristeintrag]) -> list[Fristeintrag]:
    """Wartet auf Freigabe (D5, D14): vorbereitet oder „1 von 2“, dazu eine
    Berichtigung „1 von 2“ — freigegebene, noch nicht übermittelte zählen nicht."""
    return [
        e
        for e in eintraege
        if e.meldeweg
        and (e.stand in _BEREIT or e.berichtigung is Meldestand.EINE_VON_ZWEI)
    ]


def freigegebene_meldungen(eintraege: Iterable[Fristeintrag]) -> list[Fristeintrag]:
    """Freigegeben, noch nicht übermittelt — auch als Berichtigung (D22)."""
    return [
        e
        for e in eintraege
        if e.meldeweg
        and (
            e.stand is Meldestand.FREIGEGEBEN
            or e.berichtigung is Meldestand.FREIGEGEBEN
        )
    ]


def offene_fristen(eintraege: Iterable[Fristeintrag]) -> list[Fristeintrag]:
    """Offen für die Fristen-Karte (D6a): nicht übermittelt und Stufe ≤ BALD oder (mit
    Meldeweg) vorbereitet, „1 von 2“, freigegeben — dazu eine laufende Berichtigung."""
    return [e for e in eintraege if _offen(e)]


def _offen(e: Fristeintrag) -> bool:
    if e.meldeweg and e.berichtigung is not None:
        return True
    if e.stand is Meldestand.UEBERMITTELT:
        return False
    if e.stufe <= Stufe.BALD:
        return True
    return e.meldeweg and e.stand in _ZUR_FREIGABE
