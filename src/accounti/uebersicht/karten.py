"""Die Karten der Übersicht (Plan P2, D1–D6a, D11a, D18–D21a).

Je Karte eine Ladefunktion; ``KARTEN`` hält sie in der Reihenfolge der Tabelle A13. Eine
Ladefunktion liefert eine ``Karte`` (offene Einträge), ``Erledigt`` (keine offenen
Einträge) oder ``None`` (die Karte gibt es nicht, z. B. Bank ohne Konten). Zahlungen,
Forderungen und Kennzahlen haben in P2 keine Quelle (``lade=None``, 10b-2, E19).

Was teuer wäre, rechnet keine Karte (A19): die Zahllast kommt nur aus einer Freigabe,
Prüfhinweise nur aus Aufgaben des letzten Prüflaufs.
"""

from __future__ import annotations

import calendar
import logging
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from functools import cached_property
from typing import TYPE_CHECKING

from accounti.einstellungen.leser import (
    EinstellungenNichtLesbar,
    EinstellungsquelleFehlt,
    KonfigurationError,
)
from accounti.i18n import N_
from accounti.models import KontoZustand
from accounti.models.auth import Recht
from accounti.uebersicht import (
    TITEL,
    Eintrag,
    Hauptaktion,
    Karte,
    Kartenart,
    Kennzahl,
    Stufe,
    Uebersicht,
    Zahl,
    stufe_zum,
    ziel_registriert,
)

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from accounti.elster.meldestand import Meldegeschichte
    from accounti.models import Bankkonto
    from accounti.models.aufgaben import Aufgabe
    from accounti.models.elster import Meldeart
    from accounti.models.zahlung import Zahlungslauf
    from accounti.steuer.fristenliste import Fristeintrag
    from accounti.uebersicht.einstellungen import Uebersichtseinstellungen
    from accounti.uebersicht.system import Systemlage

LOG = logging.getLogger("accounti.uebersicht")

# Fehler beim Lesen der Einstellungen: die Karte entfällt (D21a)
NICHT_LESBAR = (EinstellungenNichtLesbar, EinstellungsquelleFehlt, KonfigurationError)

MONATE = 12  # Fenster der Fristenliste
BANK_TAGE = 3  # Abruf älter: Warnung (A13, AK12)
ZEILEN_FRISTEN = 3  # D6a: offene Fristen, aufgefüllt bis drei
RUECKFRAGEN = 3  # D11a: die jüngsten drei

PRUEFEN_ZIEL = "/pruefen"
BELEGE_ZIEL = "/belege?status=pruefung"
FREIGABEN_ZIEL = "/freigaben"
FRISTEN_ZIEL = "/steuern/fristen"
AUFGABEN_ZIEL = "/aufgaben"
AUSWERTUNGEN_ZIEL = "/auswertungen"
JAHRESABSCHLUSS_ZIEL = "/hilfe/uebersicht#jahresabschluss"

ZWEITE_PERSON = N_("wartet auf eine zweite Person (freigegeben von %(personen)s)")


@dataclass(frozen=True)
class Erledigt:
    """Die Karte gibt es, aber ohne offene Einträge (Zeile „Erledigt“)."""

    art: Kartenart


@dataclass
class Lage:
    """Was die Karten lesen — je Anfrage einmal (Fristenliste, Konten, Aufgaben)."""

    s: Session
    rechte: frozenset[Recht]
    heute: date
    jetzt: datetime
    person: str
    ziele: frozenset[str]
    einstellungen: Uebersichtseinstellungen
    system: Systemlage | None
    nicht_lesbar: bool = False

    def registriert(self, ziel: str) -> bool:
        return ziel_registriert(ziel, self.ziele)

    @cached_property
    def geschichte(self) -> dict[Meldeart, Meldegeschichte]:
        from accounti.steuer.fristenliste import lade_meldegeschichten

        return lade_meldegeschichten(self.s)

    @cached_property
    def fristen(self) -> list[Fristeintrag]:
        """Die Fristenliste (D6) — liest die Fristwerte (Einstellungen)."""
        from accounti.steuer.fristenliste import fristenliste, jahre_im_fenster

        jahre = jahre_im_fenster(self.heute, MONATE, self.geschichte)
        werte = self.einstellungen.fristwerte(jahre)
        return fristenliste(
            self.s, self.heute, werte, monate=MONATE, geschichte=self.geschichte
        )

    @cached_property
    def bankkonten(self) -> list[Bankkonto]:
        from accounti.db.repository import lade_bankkonten

        return lade_bankkonten(self.s)

    @cached_property
    def aufgaben(self) -> list[Aufgabe]:
        """Die aktiven Aufgaben (offen, in Arbeit, wartet)."""
        from accounti.db.repo_aufgaben import lade_aufgaben
        from accounti.models.aufgaben import AKTIVE_STATUS

        return lade_aufgaben(self.s, status=AKTIVE_STATUS)


@dataclass(frozen=True)
class Kartenquelle:
    """``ziel``: muss registriert sein (A16), ``None``: die Karte hat kein Ziel (Bank,
    Einrichtung) oder prüft ihre Ziele selbst (Prüfhinweise)."""

    art: Kartenart
    ziel: str | None
    recht: Recht | frozenset[Recht]
    lade: Callable[[Lage], Karte | Erledigt | None] | None

    def erlaubt(self, rechte: frozenset[Recht]) -> bool:
        if isinstance(self.recht, frozenset):
            return bool(self.recht & rechte)
        return self.recht in rechte


def _karte(
    art: Kartenart,
    eintraege: Sequence[Eintrag],
    *,
    anzahl: Zahl | None = None,
    stufe: Stufe | None = None,
    warnung: str | None = None,
    hauptaktion: Hauptaktion | None = None,
    meldungen: tuple[str, ...] = (),
) -> Karte:
    return Karte(
        art=art,
        titel=TITEL[art],
        anzahl=anzahl,
        eintraege=tuple(eintraege),
        stufe=(
            stufe
            if stufe is not None
            else min((e.stufe for e in eintraege), default=Stufe.UEBRIG)
        ),
        warnung=warnung,
        hauptaktion=hauptaktion,
        meldungen=meldungen,
    )


# ---------------------------------------------------------------------------
# Prüfen (D4)
# ---------------------------------------------------------------------------


def _pruefen(lage: Lage) -> Karte | Erledigt:
    from accounti.buchung.pruefschlange import aelteste_offen, anzahl_offen

    eintraege = []
    offen = anzahl_offen(lage.s)
    if offen:
        aelteste = aelteste_offen(lage.s)
        tage = (lage.heute - aelteste).days if aelteste is not None else None
        eintraege.append(
            Eintrag(
                titel=N_("Buchungen zur Prüfung"),
                neben=(
                    None
                    if tage is None
                    else N_("älteste seit %(tage)s Tag")
                    if tage == 1
                    else N_("älteste seit %(tage)s Tagen")
                ),
                werte={"tage": tage} if tage is not None else {},
                zahl=Zahl(offen, PRUEFEN_ZIEL),
                stufe=Stufe.UEBRIG,
                faellig_am=None,
                ziel=PRUEFEN_ZIEL,
            )
        )
    if lage.registriert(BELEGE_ZIEL):  # erst mit P3 (GS 6.4)
        from accounti.db.repository import anzahl_belege
        from accounti.models import BelegStatus

        belege = anzahl_belege(lage.s, {BelegStatus.ZUR_PRUEFUNG})
        if belege:
            eintraege.append(
                Eintrag(
                    titel=N_("Belege mit unsicherer Erkennung"),
                    neben=None,
                    werte={},
                    zahl=Zahl(belege, BELEGE_ZIEL),
                    stufe=Stufe.UEBRIG,
                    faellig_am=None,
                    ziel=BELEGE_ZIEL,
                )
            )
    if not eintraege:
        return Erledigt(Kartenart.PRUEFEN)
    knopf = bool(lage.rechte & {Recht.BUCHEN, Recht.BUCHUNG_FREIGEBEN})
    return _karte(
        Kartenart.PRUEFEN,
        eintraege,
        anzahl=Zahl(offen, PRUEFEN_ZIEL) if offen else None,
        hauptaktion=(
            Hauptaktion(N_("Prüfen starten"), PRUEFEN_ZIEL, "primaer")
            if knopf
            else None
        ),
    )


# ---------------------------------------------------------------------------
# Wartet auf Freigabe (D5, D10, A125)
# ---------------------------------------------------------------------------


def _freigabe(lage: Lage) -> Karte | Erledigt:
    eintraege: list[Eintrag] = []
    if Recht.ZAHLUNG_FREIGEBEN in lage.rechte:
        eintraege.extend(_laeufe(lage))
    if Recht.STEUER_FREIGEBEN in lage.rechte:
        from accounti.steuer.fristenliste import bereite_meldungen

        eintraege.extend(_meldung(e) for e in bereite_meldungen(lage.fristen))
    if not eintraege:
        return Erledigt(Kartenart.FREIGABE)
    eintraege.sort(key=lambda e: e.stufe)  # stabil: Läufe, dann Fristenliste
    return _karte(
        Kartenart.FREIGABE,
        eintraege,
        anzahl=Zahl(len(eintraege), FREIGABEN_ZIEL),
        hauptaktion=Hauptaktion(N_("Freigaben ansehen"), FREIGABEN_ZIEL, "primaer"),
    )


def _laeufe(lage: Lage) -> list[Eintrag]:
    from accounti.db.repo_zahlung import lade_laeufe
    from accounti.models.zahlung import LaufStatus
    from accounti.zahlung.freigabe import stand_der_freigaben_fuer

    laeufe = lade_laeufe(lage.s, [LaufStatus.ENTWURF])
    if not laeufe:
        return []
    zahlung = lage.einstellungen.zahlung()
    staende = stand_der_freigaben_fuer(lage.s, laeufe, zahlung)
    eintraege = []
    for lauf in laeufe:
        stand = staende[lauf.nr]
        werte: dict[str, object] = {
            "nr": lauf.nr,
            "anzahl": len(lauf.zahlungen),
            "ausfuehrung": lauf.ausfuehrung,
        }
        text = None
        if stand.fehlt_zweite:
            text = ZWEITE_PERSON
            werte["personen"] = ", ".join(stand.personen)
        elif stand.ersteller == lage.person and not zahlung.ersteller_darf_freigeben:
            text = N_("angelegt von Ihnen – freigeben muss eine andere Person")
        eintraege.append(_lauf_eintrag(lauf, werte, text, lage.heute))
    return eintraege


def _lauf_eintrag(
    lauf: Zahlungslauf, werte: dict[str, object], stand: str | None, heute: date
) -> Eintrag:
    ziel = f"{FREIGABEN_ZIEL}#lauf-{lauf.nr}"
    return Eintrag(
        titel=N_("Zahlungslauf %(nr)s"),
        # Einzahl nach der Zahl wie „älteste seit %(tage)s Tag“ (Prüfung C, C-6, W79)
        neben=(
            N_("%(anzahl)s Zahlung · Ausführung %(ausfuehrung)s")
            if len(lauf.zahlungen) == 1
            else N_("%(anzahl)s Zahlungen · Ausführung %(ausfuehrung)s")
        ),
        werte=werte,
        zahl=Zahl(lauf.summe, ziel, betrag=True),
        stufe=stufe_zum(lauf.ausfuehrung, heute),
        faellig_am=lauf.ausfuehrung,
        ziel=ziel,
        stand=stand,
    )


def _meldung(e: Fristeintrag) -> Eintrag:
    """USt-VA bereit (auch eine Berichtigung „1 von 2“) oder Dauerfrist-Antrag."""
    from accounti.elster.meldestand import Meldestand

    f = e.frist
    werte: dict[str, object] = {
        "art": f.art,
        "zeitraum": f.zeitraum,
        "faellig_am": f.faellig_am,
    }
    ziel = e.ziel or FREIGABEN_ZIEL
    zahl = None
    if f.art == "Sondervorauszahlung":
        titel = N_("Dauerfristverlängerung %(zeitraum)s")
        neben = N_(
            "Antrag nur in der CLI: accounti ustva dauerfrist --jahr %(zeitraum)s "
            "--freigeben"
        )
    else:
        berichtigung = e.berichtigung is Meldestand.EINE_VON_ZWEI
        titel = (
            N_("Berichtigung der Umsatzsteuer-Voranmeldung %(zeitraum)s")
            if berichtigung
            else N_("Umsatzsteuer-Voranmeldung %(zeitraum)s")
        )
        if e.zahllast is not None and e.freigabe_am is not None:
            zahl = Zahl(e.zahllast, ziel, betrag=True)
            neben = N_("Zahllast laut Freigabe vom %(freigabe_am)s")
            werte["freigabe_am"] = e.freigabe_am.date()
        else:
            neben = N_("fällig am %(faellig_am)s")
    if e.erste_person:
        stand = ZWEITE_PERSON
        werte["personen"] = e.erste_person
    else:
        stand = N_("vorbereitet")
    return Eintrag(
        titel=titel,
        neben=neben,
        werte=werte,
        zahl=zahl,
        stufe=e.stufe,
        faellig_am=f.faellig_am,
        ziel=ziel,
        stand=stand,
    )


# ---------------------------------------------------------------------------
# Fristen (D6a)
# ---------------------------------------------------------------------------

STAND_TEXT = {
    "offen": N_("offen"),
    "vorbereitet": N_("vorbereitet"),
    "eine_von_zwei": N_("1 von 2"),
    "freigegeben": N_("freigegeben"),
    "uebermittelt": N_("übermittelt"),
    "im_portal": N_("Abgabe im BZSt-Portal"),
}
# übermittelt, danach neu freigegeben: der Stand der Berichtigung (D6, D7; FA-1)
STAND_BERICHTIGUNG = {
    "eine_von_zwei": N_("übermittelt · Berichtigung 1 von 2"),
    "freigegeben": N_("übermittelt · Berichtigung freigegeben, noch nicht übermittelt"),
}


def _fristen(lage: Lage) -> Karte | Erledigt:
    from accounti.elster.meldestand import Meldestand
    from accounti.steuer.fristenliste import offene_fristen

    alle = lage.fristen
    offen = offene_fristen(alle)
    if not offen:
        return Erledigt(Kartenart.FRISTEN)
    zeilen = list(offen)
    for e in alle:  # aufgefüllt bis drei mit den nächsten übrigen
        if len(zeilen) >= ZEILEN_FRISTEN:
            break
        if e not in zeilen and e.stand is not Meldestand.UEBERMITTELT:
            zeilen.append(e)
    ustva = naechste_ustva(alle, lage.heute)
    if ustva is not None and ustva not in zeilen:
        zeilen.append(ustva)  # AK11: die nächste USt-VA immer dabei
    return _karte(
        Kartenart.FRISTEN,
        [_frist_eintrag(e, e.stufe if e in offen else Stufe.UEBRIG) for e in zeilen],
        stufe=min(e.stufe for e in offen),
        hauptaktion=Hauptaktion(N_("Alle Fristen"), FRISTEN_ZIEL, "link"),
    )


def naechste_ustva(alle: Sequence[Fristeintrag], heute: date) -> Fristeintrag | None:
    from accounti.elster.meldestand import Meldestand

    return next(
        (
            e
            for e in alle
            if e.frist.art == "UStVA"
            and e.frist.faellig_am >= heute
            and e.stand is not Meldestand.UEBERMITTELT
        ),
        None,
    )


def naechste_frist(alle: Sequence[Fristeintrag], heute: date) -> Fristeintrag | None:
    """Die nächste künftige, nicht übermittelte Frist (Erledigt-Zeile, D6a)."""
    from accounti.elster.meldestand import Meldestand

    return next(
        (
            e
            for e in alle
            if e.frist.faellig_am >= heute and e.stand is not Meldestand.UEBERMITTELT
        ),
        None,
    )


def _frist_eintrag(e: Fristeintrag, stufe: Stufe) -> Eintrag:
    """Frist und Stand. Eine laufende Berichtigung hat Stufe „übrig“ (W3), auch wenn
    ihre Frist vorbei ist: dann „Frist war am …“, nie negative Tage (FA-1, GA-1)."""
    f = e.frist
    werte: dict[str, object] = {
        "art": f.art,
        "zeitraum": f.zeitraum,
        "faellig_am": f.faellig_am,
        "stand": e.stand.value,
    }
    stand = STAND_TEXT[e.stand.value]
    if e.stufe is Stufe.UEBERFAELLIG:
        werte["tage"] = -e.resttage
        neben = (
            N_("überfällig seit %(tage)s Tag")
            if e.resttage == -1
            else N_("überfällig seit %(tage)s Tagen")
        )
    elif e.resttage < 0:
        neben = N_("Frist war am %(faellig_am)s")
    elif e.resttage == 0:
        neben = N_("heute fällig")
    else:
        werte["tage"] = e.resttage
        neben = (
            N_("fällig am %(faellig_am)s, in %(tage)s Tag")
            if e.resttage == 1
            else N_("fällig am %(faellig_am)s, in %(tage)s Tagen")
        )
    if e.erste_person:
        werte["personen"] = e.erste_person
    if e.berichtigung is not None:
        werte["berichtigung"] = e.berichtigung.value
        stand = STAND_BERICHTIGUNG[e.berichtigung.value]
    return Eintrag(
        titel=f.bezeichnung,
        neben=neben,
        werte=werte,
        zahl=None,  # ein Datum ist keine Zahl (A16)
        stufe=stufe,
        faellig_am=f.faellig_am,
        ziel=e.ziel or FRISTEN_ZIEL,
        stand=stand,
    )


# ---------------------------------------------------------------------------
# Aufgaben & Rückfragen (D11a)
# ---------------------------------------------------------------------------

FILTERZEILEN = (
    ("an-mich", N_("an mich")),
    ("an-meine-rolle", N_("an meine Rolle")),
    ("unzugewiesen", N_("unzugewiesen")),
    ("ueberfaellig", N_("überfällig")),
)


def _aufgaben(lage: Lage) -> Karte | Erledigt:
    from accounti.aufgaben.erzeugung import RUECKFRAGE
    from accounti.aufgaben.liste import Filter, liste
    from accounti.aufgaben.zustaendigkeit import ist_zustaendig
    from accounti.models.aufgaben import AufgabenStatus

    einstellungen = lage.einstellungen.aufgaben()
    eintraege = []
    for wert, text in FILTERZEILEN:
        treffer = liste(
            lage.aufgaben, Filter(wert), lage.person, einstellungen, lage.heute
        )
        if not treffer:
            continue
        ziel = f"{AUFGABEN_ZIEL}?filter={wert}"
        eintraege.append(
            Eintrag(
                titel=text,
                neben=None,
                werte={"filter": wert},
                zahl=Zahl(len(treffer), ziel),
                stufe=min(stufe_zum(a.faellig_am, lage.heute) for a in treffer),
                faellig_am=min(
                    (a.faellig_am for a in treffer if a.faellig_am), default=None
                ),
                ziel=ziel,
            )
        )
    if not eintraege:
        return Erledigt(Kartenart.AUFGABEN)
    stufe = min(e.stufe for e in eintraege)
    rueckfragen = sorted(
        (
            a
            for a in lage.aufgaben
            if a.art == RUECKFRAGE
            and a.status is AufgabenStatus.OFFEN
            and ist_zustaendig(a, lage.person, einstellungen)
        ),
        key=lambda a: (a.erstellt_am, a.nr),
        reverse=True,
    )[:RUECKFRAGEN]
    for a in rueckfragen:
        ziel = f"{AUFGABEN_ZIEL}/{a.nr}"
        eintraege.append(
            Eintrag(
                titel=a.titel,
                neben=N_("neue Rückfrage"),
                werte={"nr": a.nr},
                zahl=None,
                stufe=stufe_zum(a.faellig_am, lage.heute),
                faellig_am=a.faellig_am,
                ziel=ziel if lage.registriert(ziel) else None,
            )
        )
    return _karte(
        Kartenart.AUFGABEN,
        eintraege,
        stufe=stufe,
        hauptaktion=Hauptaktion(N_("Alle Aufgaben"), AUFGABEN_ZIEL, "link"),
    )


# ---------------------------------------------------------------------------
# Bank (D19, AK12)
# ---------------------------------------------------------------------------

ZUSTAND_TEXT = {
    KontoZustand.BEREIT: N_("bereit"),
    KontoZustand.FREIGABE_NOETIG: N_("Freigabe in der Bank nötig"),
    KontoZustand.ZUGANG_ABGELEHNT: N_("Bankzugang abgelehnt"),
    KontoZustand.FEHLER: N_("Fehler beim Abruf"),
}


def konto_warnung(k: Bankkonto, jetzt: datetime) -> str | None:
    """Warnung eines Kontos (A13): Zustand, sonst Abruf älter als drei Tage; ohne
    Abruf keine (F22)."""
    if k.zustand is not KontoZustand.BEREIT:
        return ZUSTAND_TEXT[k.zustand]
    if k.letzter_abruf is not None and jetzt - k.letzter_abruf > timedelta(
        days=BANK_TAGE
    ):
        return N_("letzter Abruf älter als 3 Tage")
    return None


def _bank(lage: Lage) -> Karte | Erledigt | None:
    konten = lage.bankkonten
    if not konten:
        return None
    eintraege = []
    warnt = False
    for k in konten:
        warnung = konto_warnung(k, lage.jetzt)
        warnt = warnt or warnung is not None
        eintraege.append(
            Eintrag(
                titel=k.bezeichnung,
                neben=(
                    N_("letzter Abruf %(letzter_abruf)s, Stand %(abrufstand)s")
                    if k.letzter_abruf is not None
                    else N_("noch nie abgerufen")
                ),
                werte={
                    "letzter_abruf": k.letzter_abruf,
                    "abrufstand": k.abrufstand,
                    "zustand": k.zustand.value,
                    "meldung": k.meldung,
                    "warnung": warnung,
                },
                zahl=None,
                stufe=Stufe.UEBRIG,
                faellig_am=None,
                ziel=None,  # das Ziel kommt mit P5/P8 (A131)
                stand=ZUSTAND_TEXT[k.zustand],
            )
        )
    if not warnt:
        return Erledigt(Kartenart.BANK)
    return _karte(Kartenart.BANK, eintraege, warnung=N_("Achtung"))


# ---------------------------------------------------------------------------
# Prüfhinweise (D20, F12)
# ---------------------------------------------------------------------------


def _pruefhinweise(lage: Lage) -> Karte | Erledigt | None:
    zaehlen = lage.registriert(AUFGABEN_ZIEL)
    abschluss = lage.registriert(JAHRESABSCHLUSS_ZIEL)
    if not (zaehlen or abschluss):
        return None
    eintraege = []
    if zaehlen:
        from accounti.aufgaben.anbindung import lade_anbindungen
        from accounti.aufgaben.prueflaeufe import PRUEFLAEUFE

        lade_anbindungen()
        je_art = Counter(a.art for a in lage.aufgaben if a.art in PRUEFLAEUFE)
        for art, lauf in PRUEFLAEUFE.items():
            if je_art[art]:
                ziel = f"{AUFGABEN_ZIEL}?filter=alle&art={art}"
                eintraege.append(
                    Eintrag(
                        titel=lauf.beschreibung,
                        neben=None,
                        werte={"art": art},
                        zahl=Zahl(je_art[art], ziel),
                        stufe=Stufe.UEBRIG,
                        faellig_am=None,
                        ziel=ziel,
                    )
                )
    if abschluss:
        try:
            jahr = jahresabschluss_faellig(lage)
        except NICHT_LESBAR as fehler:  # D21a: nur der Hinweis fehlt
            _nicht_lesbar(lage, Kartenart.PRUEFHINWEISE, fehler)
            if not eintraege:
                return None
        else:
            if jahr is not None:
                eintraege.append(
                    Eintrag(
                        titel=N_("Jahresabschluss %(jahr)s vorbereiten"),
                        neben=None,
                        werte={"jahr": jahr},
                        zahl=None,
                        stufe=Stufe.UEBRIG,
                        faellig_am=None,
                        ziel=JAHRESABSCHLUSS_ZIEL,
                    )
                )
    if not eintraege:
        return Erledigt(Kartenart.PRUEFHINWEISE)
    return _karte(Kartenart.PRUEFHINWEISE, eintraege)


def jahresabschluss_faellig(lage: Lage) -> int | None:
    """Das Wirtschaftsjahr, dessen Abschluss vorzubereiten ist: ab dem ersten Tag
    seines letzten Monats, bis es gesperrt ist, längstens bis zum Ende des sechsten
    Monats danach (§ 264 Abs. 1 Satz 4 HGB) — das laufende und das vorige (D20, F12)."""
    from accounti.abschluss.konfiguration import wirtschaftsjahr, wirtschaftsjahr_zum
    from accounti.db.repo_abschluss import lade_gesperrte_jahre

    beginn = lage.einstellungen.wj_beginn()
    laufend = wirtschaftsjahr_zum(lage.heute, beginn)
    gesperrt: set[int] | None = None
    for wj in (wirtschaftsjahr(laufend.jahr - 1, beginn), laufend):
        ab = wj.bis.replace(day=1)
        if ab <= lage.heute <= _monatsende_nach(wj.bis, 6):
            if gesperrt is None:
                gesperrt = lade_gesperrte_jahre(lage.s)
            if wj.jahr not in gesperrt:
                return wj.jahr
    return None


def _monatsende_nach(tag: date, monate: int) -> date:
    """Letzter Tag des ``monate``-ten Monats nach dem von ``tag`` (WJ bis 30.06.:
    31.12.; bis 31.12.: 30.06.)."""
    jahr, monat = divmod(tag.month - 1 + monate, 12)
    jahr += tag.year
    monat += 1
    return date(jahr, monat, calendar.monthrange(jahr, monat)[1])


# ---------------------------------------------------------------------------
# Einrichtung & Betrieb (D18)
# ---------------------------------------------------------------------------


def _einrichtung(lage: Lage) -> Karte | Erledigt:
    meldungen = []
    system = lage.system
    if system is not None and system.schluessel_fehlt:
        meldungen.append(
            N_(
                "ACCOUNTI_SCHLUESSEL fehlt — einen Schlüssel erzeugt accounti bank "
                "schluessel"
            )
        )
    if system is not None and system.gesperrte:
        meldungen.append(
            N_(
                "Benutzer gesperrt — accounti benutzer liste, dann accounti benutzer "
                "entsperren NAME"
            )
        )
    zustaende = {k.zustand for k in lage.bankkonten}
    if KontoZustand.ZUGANG_ABGELEHNT in zustaende:
        meldungen.append(
            N_(
                "Bankzugang abgelehnt oder abgelaufen — accounti bank verbinde bzw. "
                "accounti fints zugang"
            )
        )
    if KontoZustand.FREIGABE_NOETIG in zustaende:
        meldungen.append(
            N_("Bankabruf wartet auf Freigabe — accounti bank abrufen (mit TAN)")
        )
    if system is not None and system.abweichungen:
        meldungen.append(
            N_(
                "Einstellungen: Datei weicht von der Datenbank ab — accounti "
                "einstellungen pruefen"
            )
        )
    if not meldungen:
        return Erledigt(Kartenart.EINRICHTUNG)
    return _karte(
        Kartenart.EINRICHTUNG, (), warnung=N_("Achtung"), meldungen=tuple(meldungen)
    )


# ---------------------------------------------------------------------------
# Alle Karten
# ---------------------------------------------------------------------------

FREIGEBEN = frozenset({Recht.ZAHLUNG_FREIGEBEN, Recht.STEUER_FREIGEBEN})

KARTEN: tuple[Kartenquelle, ...] = (
    Kartenquelle(Kartenart.PRUEFEN, PRUEFEN_ZIEL, Recht.LESEN, _pruefen),
    Kartenquelle(Kartenart.FREIGABE, FREIGABEN_ZIEL, FREIGEBEN, _freigabe),
    Kartenquelle(Kartenart.FRISTEN, FRISTEN_ZIEL, Recht.LESEN, _fristen),
    Kartenquelle(Kartenart.ZAHLUNGEN, AUSWERTUNGEN_ZIEL, Recht.LESEN, None),
    Kartenquelle(Kartenart.FORDERUNGEN, AUSWERTUNGEN_ZIEL, Recht.LESEN, None),
    Kartenquelle(Kartenart.AUFGABEN, AUFGABEN_ZIEL, Recht.LESEN, _aufgaben),
    Kartenquelle(Kartenart.BANK, None, Recht.LESEN, _bank),
    Kartenquelle(Kartenart.PRUEFHINWEISE, None, Recht.LESEN, _pruefhinweise),
    Kartenquelle(Kartenart.EINRICHTUNG, None, Recht.VERWALTEN, _einrichtung),
)
# Kennzahlen (Saldo, Einnahmen/Ausgaben, vorläufige Zahllast) trägt 10b-2 ein (E19)
KENNZAHLEN: Callable[[Lage], Sequence[Kennzahl]] | None = None


def _nicht_lesbar(lage: Lage, art: Kartenart, fehler: Exception) -> None:
    """D21a: die Ursache nur ins Protokoll (ohne Text, er kann eine Adresse tragen)."""
    lage.nicht_lesbar = True
    LOG.warning(
        "Übersicht: Karte %s ohne lesbare Einstellungen (%s)",
        art.value,
        type(fehler).__name__,
    )


def lade(
    s: Session,
    rechte: frozenset[Recht],
    heute: date,
    einstellungen: Uebersichtseinstellungen,
    *,
    person: str,
    ziele: frozenset[str],
    system: Systemlage | None,
    jetzt: datetime,
) -> Uebersicht:
    lage = Lage(s, rechte, heute, jetzt, person, ziele, einstellungen, system)
    offen: list[tuple[Stufe, int, Karte]] = []
    erledigt: list[Kartenart] = []
    for index, quelle in enumerate(KARTEN):
        if quelle.lade is None or not quelle.erlaubt(rechte):
            continue
        if quelle.ziel is not None and not lage.registriert(quelle.ziel):
            continue
        try:
            ergebnis = quelle.lade(lage)
        except NICHT_LESBAR as fehler:
            _nicht_lesbar(lage, quelle.art, fehler)
            continue
        if isinstance(ergebnis, Karte):
            offen.append((ergebnis.stufe, index, ergebnis))
        elif isinstance(ergebnis, Erledigt):
            erledigt.append(ergebnis.art)
    offen.sort(key=lambda t: (t[0], t[1]))
    return Uebersicht(
        heute=heute,
        karten=tuple(k for _, _, k in offen),
        erledigt=tuple(erledigt),
        letzter_bankabruf=(
            max(
                (k.letzter_abruf for k in lage.bankkonten if k.letzter_abruf),
                default=None,
            )
            if Recht.LESEN in rechte
            else None
        ),
        kennzahlen=_kennzahlen(lage),
        naechste_frist=_naechste_frist(lage),
        einstellungen_lesbar=not lage.nicht_lesbar,
    )


def _naechste_frist(lage: Lage) -> Fristeintrag | None:
    if Recht.LESEN not in lage.rechte or not lage.registriert(FRISTEN_ZIEL):
        return None
    try:
        return naechste_frist(lage.fristen, lage.heute)
    except NICHT_LESBAR:
        return None  # schon bei der Karte gemeldet


def _kennzahlen(lage: Lage) -> tuple[Kennzahl, ...] | None:
    if KENNZAHLEN is None or Recht.LESEN not in lage.rechte:
        return None
    if not lage.registriert(AUSWERTUNGEN_ZIEL):
        return None
    return tuple(KENNZAHLEN(lage))
