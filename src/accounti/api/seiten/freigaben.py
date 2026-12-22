"""Freigaben im Browser — dieselben Funktionen wie ``accounti zahlung freigeben`` und
``accounti ustva freigeben``, gebunden an Rolle **und** frischen Einmalcode.

Freigebende Person ist der angemeldete Benutzer; mit ``zahlung.vier_augen`` braucht
ein Lauf zwei verschiedene Benutzer, ``zahlung.freigeber`` gilt wie in der CLI, und
wer den Lauf angelegt hat, gibt ihn nicht frei (``zahlung.ersteller_darf_freigeben``).
Der Einmalcode (``auth.einmalcode_bestaetigung``) bindet jede einzelne Freigabe an
den zweiten Faktor — eine offene Sitzung allein genügt nicht.

Die Seite für unterwegs (Plan P2, Schritt 13, D22; A126, AK101, A125): je Lauf eine
Karte mit Angaben, zugeklappten Zahlungen, Prüfsumme und Formular; je bereiter
Voranmeldung (Fristenliste, D6) eine Karte — die ersten zwei mit Werten aus
``vorbereitungen`` (Vorrang ``?zeitraum=``), die übrigen als Zeilen mit Link. Beide
Formulare schicken den Hash des angezeigten Inhalts mit (Lauf: ``freigabe_hash``,
USt-VA: ``werte_hash``, D9); weicht er beim Absenden ab, gibt es 409 statt einer
Freigabe für etwas Ungesehenes — vor dem Einmalcode ohne verbrauchten Code.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, Annotated, Any

from anyio import CapacityLimiter
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from accounti.anzeige import betrag_de
from accounti.api.dienste import Dienste
from accounti.api.einmalcode import (
    bestaetige_einmalcode,
    code_variante,
    code_wechsel,
    freigabesperre,
)
from accounti.api.formular import formular
from accounti.api.lesezugriff import Zaehler
from accounti.api.registry import Bereich, Navigationspunkt, Zaehlkontext
from accounti.api.sitzung import (
    Angemeldet,
    dienste_von,
    erfordert,
    gesellschaft_db,
)
from accounti.api.vorlagen import Seitenfehler, seite
from accounti.db.repo_zahlung import anzahl_laeufe, lade_laeufe, lade_lauf
from accounti.i18n import N_, Text
from accounti.models.auth import RECHT_TEXT, Recht
from accounti.models.zahlung import LaufStatus, Zahlungslauf
from accounti.pruefung.person import geprueft_als

if TYPE_CHECKING:
    from collections.abc import Iterable

    from accounti.elster.meldestand import MeldestandInfo
    from accounti.elster.ustva import Vorbereitung
    from accounti.steuer.fristenliste import Fristeintrag
    from accounti.steuer.plausibilitaet import Befund
    from accounti.zahlung.freigabe import LaufStand

router = APIRouter()
LOG = logging.getLogger("accounti.api")
ERGEBNIS = N_("Ergebnis der Freigabe")  # Titel der Seite nach einer Freigabe


def laeufe_im_entwurf(s: Session) -> int:
    """Zähler der Navigation ohne Kontext: Zahlungsläufe, die auf Freigabe warten."""
    return anzahl_laeufe(s, [LaufStatus.ENTWURF])


def freigaben_zaehler(kontext: Zaehlkontext) -> Zaehler:
    """Zähler der Navigation mit Kontext (Plan P2, D14): Läufe im Entwurf plus die
    USt-VA, die auf Freigabe warten (``bereite_meldungen``) — so viele Einträge wie
    „Wartet auf Freigabe“. Die Fristwerte samt wirksamem Vier-Augen-Schalter liest er
    unter ``mit_quelle`` mit der Zählquelle **seiner** Gesellschaft.

    Leistung: Ohne Meldegeschichte (keine Meldeart über accounti) ist keine Meldung
    bereit — dann kein Schnappschuss der Einstellungen."""
    from accounti.einstellungen.leser import mit_quelle
    from accounti.steuer.fristenliste import (
        bereite_meldungen,
        fristenliste,
        fristwerte,
        jahre_im_fenster,
        lade_meldegeschichten,
    )
    from accounti.uebersicht.karten import MONATE  # Fenster wie die Karte

    def zaehler(s: Session) -> int:
        laeufe = laeufe_im_entwurf(s)
        geschichte = lade_meldegeschichten(s)
        if all(g.erster_zeitraum() is None for g in geschichte.values()):
            return laeufe
        jahre = jahre_im_fenster(kontext.heute, MONATE, geschichte)
        with mit_quelle(kontext.quelle, kontext.konfiguration):
            werte = fristwerte(kontext.konfiguration, jahre)
        eintraege = fristenliste(
            s, kontext.heute, werte, monate=MONATE, geschichte=geschichte
        )
        return laeufe + len(bereite_meldungen(eintraege))

    return zaehler


# sichtbar nur mit Freigaberecht (eines genügt); die Seite selbst lesen alle (LESEN)
NAVIGATION = [
    Navigationspunkt(
        N_("Freigaben"),
        "/freigaben",
        Bereich.FREIGABEN,
        "shield-check",
        frozenset({Recht.ZAHLUNG_FREIGEBEN, Recht.STEUER_FREIGEBEN}),
        50,
        zaehler=laeufe_im_entwurf,
        zaehler_fuer=freigaben_zaehler,
    )
]


PRUEFREGELN = "pruefung"  # ``Befund.regel`` der Prüfregeln aus Baustein 7
WAHL_MONATE = 24  # „Anderer Zeitraum …“: Voranmeldungszeiträume der letzten 24 Monate
KARTEN_MIT_WERTEN = 2  # höchstens zwei Vorbereitungen je Seite (D22, T2)


def kurz(wert: str) -> str:
    """Prüfsumme gekürzt wie auf der Leinwand: „7c2e … 41a0“."""
    return f"{wert[:4]} … {wert[-4:]}"


@dataclass(frozen=True)
class LaufKarte:
    """Ein Zahlungslauf im Entwurf mit Stand (D10) und Formular ja/nein."""

    lauf: Zahlungslauf
    inhalt: str  # freigabe_hash des angezeigten Inhalts
    stand: LaufStand | None
    ersteller_ich: bool  # angelegt von der Person, die ihn nicht freigeben darf
    formular: bool


@dataclass(frozen=True)
class Meldekarte:
    """Eine USt-VA (bzw. Dauerfrist) auf ``/freigaben``: Eintrag der Fristenliste,
    Meldestand und — für höchstens zwei — die Vorbereitung mit Werten."""

    zeitraum: str
    eintrag: Fristeintrag | None
    info: MeldestandInfo
    v: Vorbereitung | None = None
    werte_hash: str | None = None
    kennziffern: tuple[tuple[int, str, Decimal], ...] = ()
    formular: bool = False
    veraltet: bool = False  # freigegeben, aber die Werte sind jetzt andere (T4)
    erste_abweichend: bool = False  # „1 von 2“ mit anderem Hash (F5, AK10)
    befunde: tuple[tuple[str, str, str], ...] = field(default=())  # (art, wort, text)

    @property
    def wartet(self) -> str | None:
        """Erste Person bei „1 von 2“ (auch als Berichtigung)."""
        from accounti.elster.meldestand import Meldestand

        eine = Meldestand.EINE_VON_ZWEI
        if (self.info.stand is eine or self.info.berichtigung is eine) and (
            self.info.personen
        ):
            return self.info.personen[0]
        return None

    @property
    def abweichend(self) -> bool:
        """Die Buchungen passen nicht mehr zur abgegebenen Voranmeldung (Befund
        ``abgegeben_abweichend``)."""
        return self.v is not None and any(
            b.regel == "abgegeben_abweichend" for b in self.v.befunde
        )


@dataclass
class Freigabeseite:
    laeufe: list[LaufKarte]
    karten: list[Meldekarte]  # mit Werten, Abschnitt „Umsatzsteuer-Voranmeldung“
    zeilen: list[Meldekarte]  # ohne Werte (Link ``?zeitraum=``)
    dauerfrist: list[Meldekarte]  # Abschnitt „Hinweise“
    freigegeben: list[Meldekarte]  # „Freigegeben, noch nicht übermittelt“
    zur_wahl: list[tuple[str, Any]]
    gewaehlt: str | None
    zeitraum_fehler: Text | None
    # False: die Fachkonfiguration ist ungültig (``KonfigurationError``) — der
    # USt-VA-Teil fehlt fail-closed, die Läufe bleiben (Prüfung C, C-1, W76)
    ustva_lesbar: bool = True


class _ZeitraumText:
    """Beschriftung einer Option, formatiert beim Rendern in der Seitensprache."""

    __slots__ = ("wert",)

    def __init__(self, wert: str) -> None:
        self.wert = wert

    def __str__(self) -> str:
        from accounti.api.vorlagen import zeitraum

        return zeitraum(self.wert)


def zeitraeume_zur_wahl(heute: date, periodenwert: Any) -> list[str]:
    """Die Voranmeldungszeiträume der letzten 24 Monate nach Periodenwert des Jahres
    (``monat``/``quartal``), neueste zuerst — auch der laufende (D22)."""
    from accounti.steuer.zeitraum import Zeitraum

    ergebnis: list[str] = []
    jahr, monat = heute.year, heute.month
    for _ in range(WAHL_MONATE):
        if periodenwert[jahr] == "quartal":
            z = Zeitraum(jahr, quartal=(monat - 1) // 3 + 1)
        else:
            z = Zeitraum(jahr, monat=monat)
        if str(z) not in ergebnis:
            ergebnis.append(str(z))
        jahr, monat = (jahr, monat - 1) if monat > 1 else (jahr - 1, 12)
    return ergebnis


def _als_meldezeilen(befunde: Iterable[Befund]) -> tuple[tuple[str, str, str], ...]:
    """Befunde als Meldezeilen ``(art, wort, text)``."""
    from accounti.steuer.plausibilitaet import Schweregrad

    art = {
        Schweregrad.FEHLER: ("warn", N_("Fehler:")),
        Schweregrad.WARNUNG: ("warn", N_("Achtung:")),
        Schweregrad.HINWEIS: ("info", N_("Hinweis:")),
    }
    return tuple((*art[b.schweregrad], b.text) for b in befunde)


def _befunde(v: Vorbereitung) -> tuple[tuple[str, str, str], ...]:
    """Befunde der Voranmeldung als Meldezeilen: ihre Fehler sperren (dann ohne
    Formular). Die Prüfregeln laufen auf der Seite nicht (Prüfung D, D-1); ihr
    Hinweis „hier nicht gelaufen“ entfällt, denn die Karte lädt ihre Befunde nach
    (``/freigaben/ustva/{zeitraum}/pruefregeln``). Sie sperren nie (B22)."""
    return _als_meldezeilen(b for b in v.befunde if b.regel != PRUEFREGELN)


def _kennziffern(v: Vorbereitung) -> tuple[tuple[int, str, Decimal], ...]:
    """Kennziffern wie ``accounti ustva`` (Zeile des Formulars), mit Bezeichnung."""
    from accounti.steuer.voranmeldung import KENNZIFFERN_2026

    werte = v.voranmeldung.formularwerte()
    return tuple(
        (kz, KENNZIFFERN_2026[kz].bezeichnung, Decimal(werte[kz]))
        for kz in sorted(werte, key=lambda k: KENNZIFFERN_2026[k].zeile)
    )


def _mit_werten(
    karte: Meldekarte, v: Vorbereitung, person: str, darf: bool
) -> Meldekarte:
    """Werte, Hash und Formular: keins bei sperrendem Befund, ohne Recht und wenn die
    Person genau diese Werte schon freigegeben hat bzw. sie freigegeben sind."""
    from dataclasses import replace

    from accounti.elster.freigabe import inhalt_hash, ustva_inhalt
    from accounti.elster.meldestand import Meldestand

    info = karte.info
    werte_hash = inhalt_hash(ustva_inhalt(v))
    freigegeben = Meldestand.FREIGEGEBEN in (info.stand, info.berichtigung)
    gleich = info.freigabe_hash == werte_hash
    erledigt = gleich and (freigegeben or person in info.personen)
    return replace(
        karte,
        v=v,
        werte_hash=werte_hash,
        kennziffern=_kennziffern(v),
        befunde=_befunde(v),
        formular=darf and not v.gesperrt and not erledigt,
        veraltet=freigegeben and not gleich,
        erste_abweichend=(
            karte.wartet is not None and not gleich and info.zahllast is not None
        ),
    )


def lade_freigaben(
    s: Session,
    a: Angemeldet,
    heute: date,
    zeitraum_text: str | None,
) -> Freigabeseite:
    """Alles für ``/freigaben`` im Threadpool (D22): die Einstellung einmal
    (``fristwerte`` samt Schalter), die Geschichte einmal je Meldeart (D7), das
    Protokoll aller Läufe einmal (D10), höchstens zwei Vorbereitungen (D8, T2).

    Ist die Fachkonfiguration ungültig (``KonfigurationError`` aus ``fristwerte`` oder
    ``vorbereitungen``), fehlt nur der USt-VA-Teil (C-1, W76); unlesbare Einstellungen
    (``EinstellungenNichtLesbar``) bleiben 500 (D21a, Q31)."""
    from accounti.konfiguration import KonfigurationError
    from accounti.zahlung.freigabe import freigabe_hash, stand_der_freigaben_fuer
    from accounti.zahlung.konfiguration import lade_zahlung

    pfad = a.gesellschaft.konfiguration
    person = a.benutzer.name

    # Zahlungsläufe im Entwurf (Stand je Lauf aus einem Protokoll, D10)
    laeufe = lade_laeufe(s, [LaufStatus.ENTWURF])
    stand: dict[int, LaufStand] = {}
    ausgeschlossen = False
    if laeufe:
        einstellungen = lade_zahlung(pfad)
        ausgeschlossen = not einstellungen.ersteller_darf_freigeben
        stand = stand_der_freigaben_fuer(s, laeufe, einstellungen)
    lauf_karten = []
    for lauf in laeufe:
        st = stand.get(lauf.nr)
        ich = ausgeschlossen and lauf.erstellt_von == person
        lauf_karten.append(
            LaufKarte(
                lauf=lauf,
                inhalt=freigabe_hash(lauf),
                stand=st,
                ersteller_ich=ich,
                formular=a.darf(Recht.ZAHLUNG_FREIGEBEN)
                and not ich
                and not (st is not None and person in st.personen),
            )
        )

    try:
        return _mit_ustva(s, a, heute, zeitraum_text, lauf_karten)
    except KonfigurationError as fehler:
        # C-1 (W76): nur der USt-VA-Teil fällt weg; die Ursache nur ins Protokoll
        # (ohne Text, er kann Werte der Konfiguration tragen) — wie D21a
        LOG.warning(
            "Freigaben: Umsatzsteuer-Voranmeldung ohne gültige Konfiguration (%s)",
            type(fehler).__name__,
        )
        return Freigabeseite(
            laeufe=lauf_karten,
            karten=[],
            zeilen=[],
            dauerfrist=[],
            freigegeben=[],
            zur_wahl=[],
            gewaehlt=None,
            zeitraum_fehler=None,
            ustva_lesbar=False,
        )


def _mit_ustva(
    s: Session,
    a: Angemeldet,
    heute: date,
    zeitraum_text: str | None,
    lauf_karten: list[LaufKarte],
) -> Freigabeseite:
    """Der USt-VA-Teil von ``/freigaben`` (Fristenliste, Karten, Zeilen, Auswahl)."""
    from accounti.elster.meldestand import meldestand
    from accounti.elster.ustva import vorbereitungen
    from accounti.models.elster import Meldeart
    from accounti.steuer.fristenliste import (
        bereite_meldungen,
        freigegebene_meldungen,
        fristenliste,
        fristwerte,
        jahre_im_fenster,
        lade_meldegeschichten,
    )
    from accounti.steuer.zeitraum import Zeitraum
    from accounti.uebersicht.karten import MONATE

    pfad = a.gesellschaft.konfiguration
    person = a.benutzer.name

    # Fristenliste: Einstellung und Geschichte je einmal (D7, D22)
    geschichte = lade_meldegeschichten(s)
    jahre = set(jahre_im_fenster(heute, MONATE, geschichte))
    jahre |= set(range(heute.year - WAHL_MONATE // 12, heute.year + 1))
    werte = fristwerte(pfad, jahre)
    eintraege = fristenliste(s, heute, werte, monate=MONATE, geschichte=geschichte)
    zur_wahl = zeitraeume_zur_wahl(heute, werte.voranmeldungszeitraum)

    def ist(e: Fristeintrag, art: str) -> bool:
        return e.frist.art == art

    bereit = bereite_meldungen(eintraege)
    frei = freigegebene_meldungen(eintraege)

    # ``?zeitraum=``: aus der Auswahl (24 Monate, W69) oder ein Eintrag der Seite —
    # auch ein bereiter bzw. freigegebener älter als 24 Monate, damit jede Zeile auf
    # ihre Freigabe führt (A16, D22; Prüfung C, C-2, W77)
    erlaubt = set(zur_wahl) | {
        e.frist.zeitraum for e in bereit + frei if ist(e, "UStVA")
    }
    gewaehlt: str | None = None
    zeitraum_fehler: Text | None = None
    if zeitraum_text is not None:
        if zeitraum_text.strip() in erlaubt and zeitraum_text.isascii():
            gewaehlt = zeitraum_text.strip()
        else:
            zeitraum_fehler = Text(
                "Diesen Zeitraum gibt es hier nicht — bitte einen aus der Liste wählen"
            )
    ustva = {e.frist.zeitraum: e for e in eintraege if ist(e, "UStVA")}
    ustva_geschichte = geschichte[Meldeart.USTVA]
    dauer_geschichte = geschichte[Meldeart.DAUERFRIST]

    def karte(zeitraum: str, e: Fristeintrag | None, dauer: bool = False) -> Meldekarte:
        info = meldestand(
            dauer_geschichte if dauer else ustva_geschichte,
            zeitraum,
            vier_augen=werte.vier_augen,
        )
        return Meldekarte(zeitraum=zeitraum, eintrag=e, info=info)

    # Reihenfolge der Werte: gewählt, dann bereit (nach Frist), dann freigegeben
    frei_ustva = [e.frist.zeitraum for e in frei if ist(e, "UStVA")]
    reihenfolge: list[str] = [gewaehlt] if gewaehlt else []
    for z in [e.frist.zeitraum for e in bereit if ist(e, "UStVA")] + frei_ustva:
        if z not in reihenfolge:
            reihenfolge.append(z)
    mit_werten = reihenfolge[:KARTEN_MIT_WERTEN]
    # ohne Prüfregeln (Prüfung D, D-1; Q25, N2): sie kosten bei vielen Buchungen
    # Sekunden je Zeitraum und sperren nie (B22) — die Karte lädt sie nach
    vorb = (
        vorbereitungen(
            s,
            [Zeitraum.lies(z) for z in mit_werten],
            pfad,
            heute=heute,
            pruefregeln=False,
        )
        if mit_werten
        else {}
    )
    darf = a.darf(Recht.STEUER_FREIGEBEN)
    alle = {}
    for z in reihenfolge:
        k = karte(z, ustva.get(z))
        v = vorb.get(Zeitraum.lies(z))
        alle[z] = _mit_werten(k, v, person, darf) if v is not None else k

    karten = [alle[z] for z in mit_werten if z not in frei_ustva]
    zeilen = [alle[z] for z in reihenfolge[KARTEN_MIT_WERTEN:] if z not in frei_ustva]
    freigegeben = [alle[z] for z in reihenfolge if z in frei_ustva]
    dauerfrist = [
        karte(e.frist.zeitraum, e, dauer=True)
        for e in bereit
        if ist(e, "Sondervorauszahlung")
    ]
    freigegeben += [
        karte(e.frist.zeitraum, e, dauer=True)
        for e in frei
        if ist(e, "Sondervorauszahlung")
    ]
    return Freigabeseite(
        laeufe=lauf_karten,
        karten=karten,
        zeilen=zeilen,
        dauerfrist=dauerfrist,
        freigegeben=freigegeben,
        zur_wahl=[(z, _ZeitraumText(z)) for z in zur_wahl],
        gewaehlt=gewaehlt,
        zeitraum_fehler=zeitraum_fehler,
    )


@router.get("/freigaben", response_class=HTMLResponse)
async def uebersicht(
    request: Request,
    a: Annotated[Angemeldet, Depends(erfordert(Recht.LESEN))],
    s: Annotated[Session, Depends(gesellschaft_db)],
    code: str | None = None,
    zeitraum: str | None = None,
) -> HTMLResponse:
    from accounti.api.seiten.steuern import FRISTART_TEXT, STAND_TEXT

    dienste = dienste_von(request)
    variante = code_variante(code)
    daten: Freigabeseite = await run_in_threadpool(
        lade_freigaben, s, a, dienste.uhr().date(), zeitraum
    )
    abfrage = {"zeitraum": daten.gewaehlt} if daten.gewaehlt else {}
    return await seite(
        request,
        "freigaben.html",
        {
            "titel": N_("Freigaben"),
            "seite_daten": daten,
            "darf_zahlung": a.darf(Recht.ZAHLUNG_FREIGEBEN),
            "darf_steuer": a.darf(Recht.STEUER_FREIGEBEN),
            "recht_zahlung": RECHT_TEXT[Recht.ZAHLUNG_FREIGEBEN],
            "recht_steuer": RECHT_TEXT[Recht.STEUER_FREIGEBEN],
            "mit_einmalcode": dienste.auth.einmalcode_bestaetigung,
            "code_variante": variante,
            "code_wechsel": code_wechsel("/freigaben", variante, **abfrage),
            "kurz": kurz,
            "stand_text": STAND_TEXT,
            "fristart": FRISTART_TEXT,
        },
        status=422 if daten.zeitraum_fehler is not None else 200,
        teil="inhalt",
    )


@dataclass(frozen=True)
class Pruefregelbefunde:
    """Die nachgeladenen Befunde der Prüfregeln einer Karte (Prüfung D, D-1)."""

    zeitraum: str
    befunde: tuple[tuple[str, str, str], ...] = ()
    lesbar: bool = True  # False: ungültige Fachkonfiguration (wie C-1, W76)


def lade_pruefregelbefunde(
    s: Session, a: Angemeldet, zeitraum_text: str, heute: date
) -> Pruefregelbefunde:
    """Die Prüfregeln (Baustein 7) über einen Zeitraum — dieselbe Fachfunktion wie
    ``bereite_vor`` mit ``konfiguration`` (``pruef_befunde``, Stichtag ``heute``,
    T10), aber ohne die Voranmeldung: deren Werte und sperrende Befunde zeigt die
    Karte schon. 422 bei unbekanntem Zeitraum; eine ungültige Fachkonfiguration
    ergibt fail-closed keine Befunde und eine Meldezeile, die Ursache nur als
    Typname im Protokoll — ebenso ein ungültiger Abschnitt ``pruefung``, den
    ``pruef_befunde`` als Warnung meldet (Gesamtprüfung FA-4, SI-6)."""
    from accounti import konfiguration
    from accounti.elster.ustva import pruef_befunde
    from accounti.steuer.zeitraum import Zeitraum, ZeitraumError

    try:
        if not zeitraum_text.isascii():
            raise ZeitraumError(zeitraum_text)
        zeitraum = Zeitraum.lies(zeitraum_text)
    except ZeitraumError as fehler:
        raise HTTPException(
            422, Text("Diesen Zeitraum gibt es nicht — erwartet z.B. 2026-08, 2026-Q3")
        ) from fehler
    pfad = a.gesellschaft.konfiguration
    try:
        buchhaltung = konfiguration.lade_buchhaltung(pfad)
        befunde = pruef_befunde(s, zeitraum, buchhaltung, pfad, heute)
    except konfiguration.KonfigurationError as fehler:
        LOG.warning(
            "Freigaben: Prüfregeln ohne gültige Konfiguration (%s)",
            type(fehler).__name__,
        )
        return Pruefregelbefunde(str(zeitraum), lesbar=False)
    finally:
        s.rollback()  # nur gelesen
    return Pruefregelbefunde(str(zeitraum), _als_meldezeilen(befunde))


@router.get("/freigaben/ustva/{zeitraum}/pruefregeln", response_class=HTMLResponse)
async def pruefregeln(
    request: Request,
    a: Annotated[Angemeldet, Depends(erfordert(Recht.LESEN))],
    s: Annotated[Session, Depends(gesellschaft_db)],
    zeitraum: str,
) -> Response:
    """Befunde der Prüfregeln einer USt-VA-Karte (Prüfung D, D-1): mit htmx der
    Block ``befunde`` (die Karte lädt ihn mit ``hx-trigger="load"`` nach), ohne
    JavaScript eine ganze Seite mit Rückweg zur Karte.

    Höchstens zwei Prüfläufe je App zugleich (``app.state.prueflaeufe``); die übrigen
    warten im Event-Loop, ohne Platz im gemeinsamen Threadpool und ohne
    Datenbankverbindung (Gesamtprüfung SI-2). Hat der Browser die Seite inzwischen
    verlassen, entfällt der Lauf — die leere Antwort liest niemand mehr."""
    dienste = dienste_von(request)
    plaetze: CapacityLimiter = request.app.state.prueflaeufe
    async with plaetze:
        if await request.is_disconnected():
            return Response(status_code=204)
        daten = await run_in_threadpool(
            lade_pruefregelbefunde, s, a, zeitraum, dienste.uhr().date()
        )
    return await seite(
        request,
        "freigaben_pruefregeln.html",
        {"titel": N_("Prüfregeln"), "p": daten},
        teil="befunde",
    )


def _gesehen(s: Session, nr: int, gesehen: str) -> None:
    """Vor dem Einmalcode: zeigt die Seite noch den aktuellen Entwurf? (409)"""
    from accounti.zahlung.freigabe import freigabe_hash

    try:
        lauf = lade_lauf(s, nr)
    except ValueError as fehler:
        raise HTTPException(404, str(fehler)) from fehler
    finally:
        s.rollback()
    if not gesehen or freigabe_hash(lauf) != gesehen:
        msg = Text(
            "Zahlungslauf %(nr)s hat sich seit der Anzeige geändert — bitte neu laden "
            "und erneut prüfen",
            nr=nr,
        )
        raise Seitenfehler(409, msg, titel=N_("Inzwischen geändert"))


def _laufnummer(nr: str) -> int:
    """Nummer des Laufs aus dem Pfad — nur ASCII-Ziffern in der Größe einer
    Datenbank-Ganzzahl, sonst 404 (Runde 3: ab 2^63 bzw. mehr als 4300 Ziffern 500)."""
    from accounti.api.seiten.pruefen import ascii_zahl

    wert = ascii_zahl(nr)
    if wert is None:
        raise HTTPException(404, Text("Seite nicht gefunden"))
    return wert


def _zahlungslauf(
    dienste: Dienste,
    a: Angemeldet,
    s: Session,
    nr: int,
    gesehen: str,
    probe: bool = False,
) -> Text:
    # angemeldet und mit frischem Einmalcode: die Person ist geprüft (Journal)
    with geprueft_als(a.benutzer.name):
        return _zahlungslauf_freigeben(dienste, a, s, nr, gesehen, probe)


def _zahlungslauf_freigeben(
    dienste: Dienste,
    a: Angemeldet,
    s: Session,
    nr: int,
    gesehen: str,
    probe: bool = False,
) -> Text:
    from accounti.konfiguration import KonfigurationError
    from accounti.zahlung import freigabe
    from accounti.zahlung.konfiguration import lade_zahlung

    try:
        einstellungen = lade_zahlung(a.gesellschaft.konfiguration)
        lauf = freigabe.freigeben(
            s,
            nr,
            a.benutzer.name,
            einstellungen,
            dienste.uhr().date(),  # eine Uhr (D23)
            gesehen=gesehen,
            ersteller_ausgeschlossen=not einstellungen.ersteller_darf_freigeben,
        )
    except freigabe.LaufGesperrtError as fehler:
        s.rollback()
        raise HTTPException(409, str(fehler)) from fehler
    except (freigabe.LaufError, KonfigurationError) as fehler:
        s.rollback()
        raise HTTPException(409, str(fehler)) from fehler
    except ValueError as fehler:  # Lauf unbekannt
        s.rollback()
        raise HTTPException(404, str(fehler)) from fehler
    if probe:
        s.rollback()  # Fachprobe vor dem Einmalcode: nichts bleibt
    else:
        s.commit()
    if lauf.status is LaufStatus.FREIGEGEBEN:
        return Text(
            "Zahlungslauf %(nr)s freigegeben von %(person)s: %(anzahl)s Zahlungen über "
            "%(summe)s €.",
            nr=nr,
            person=a.benutzer.name,
            anzahl=len(lauf.zahlungen),
            summe=betrag_de(lauf.summe),
        )
    return Text(
        "Erste Freigabe von %(person)s — das Vier-Augen-Prinzip verlangt eine zweite "
        "Person.",
        person=a.benutzer.name,
    )


@router.post("/freigaben/zahlungslauf/{nr}", response_class=HTMLResponse)
async def zahlungslauf_freigeben(
    nr: str,
    request: Request,
    a: Annotated[Angemeldet, Depends(erfordert(Recht.ZAHLUNG_FREIGEBEN))],
    s: Annotated[Session, Depends(gesellschaft_db)],
) -> HTMLResponse:
    """Stand (Freigabe-Hash) prüfen, die Freigabe zur Probe ausführen und
    zurückrollen (409/404 ohne verbrauchten Code), dann unter der Freigabesperre der
    Gesellschaft beides erneut, Einmalcode, Freigabe — wie Storno und Korrektur
    (gw-storno N2/N3): Ein Doppelklick bekommt 409 ohne Fehlversuch (Runde 3)."""
    lauf_nr = _laufnummer(nr)
    dienste = dienste_von(request)
    felder = await formular(request)
    gesehen = felder.get("freigabe_hash", "")
    await run_in_threadpool(_gesehen, s, lauf_nr, gesehen)
    await run_in_threadpool(_zahlungslauf, dienste, a, s, lauf_nr, gesehen, True)

    def abschliessen() -> Text:
        with freigabesperre(a.gesellschaft.datenbank):
            _gesehen(s, lauf_nr, gesehen)
            _zahlungslauf(dienste, a, s, lauf_nr, gesehen, True)
            bestaetige_einmalcode(dienste, a, felder.get("einmalcode", ""))
            return _zahlungslauf(dienste, a, s, lauf_nr, gesehen)

    text = await run_in_threadpool(abschliessen)
    return await seite(
        request,
        "meldung.html",
        {"titel": ERGEBNIS, "ergebnis": text, "zurueck": "/freigaben"},
    )


def _ustva(
    dienste: Dienste,
    a: Angemeldet,
    s: Session,
    zeitraum_text: str,
    gesehen: str,
    probe: bool = False,
) -> dict[str, Any]:
    with geprueft_als(a.benutzer.name):
        return _ustva_freigeben(dienste, a, s, zeitraum_text, gesehen, probe)


def _inzwischen_geaendert(zeitraum: object, nach_code: bool) -> Seitenfehler:
    if nach_code:
        msg = Text(
            "Umsatzsteuer-Voranmeldung %(zeitraum)s hat sich während der Freigabe "
            "geändert — keine Freigabe; bitte neu laden und mit neuem Code freigeben",
            zeitraum=str(zeitraum),
        )
    else:
        msg = Text(
            "Umsatzsteuer-Voranmeldung %(zeitraum)s hat sich seit der Anzeige "
            "geändert — bitte neu laden und erneut prüfen",
            zeitraum=str(zeitraum),
        )
    return Seitenfehler(409, msg, titel=N_("Inzwischen geändert"))


def _ustva_freigeben(
    dienste: Dienste,
    a: Angemeldet,
    s: Session,
    zeitraum_text: str,
    gesehen: str,
    probe: bool = False,
) -> dict[str, Any]:
    """Freigabe der Voranmeldung mit dem gesehenen Werte-Hash (D9). ``probe``: ohne
    Prüfregeln (D8) Zeitraum, Werte, Befunde und Hash prüfen, zurückrollen — 409
    „Inzwischen geändert“ bei anderem Hash, 409, wenn genau diese Werte schon offen
    freigegeben sind (der zweite Klick eines Doppelklicks, Runde 3). Ohne ``probe``
    (nach dem Code) mit Prüfregeln; ändern sich die Werte noch, 409 mit verbrauchtem
    Code (fail-closed)."""
    from accounti.elster.freigabe import (
        FreigabeError,
        InhaltGeaendertError,
        gib_frei,
        inhalt_hash,
        offene_freigabe,
        stand_der_freigaben,
        ustva_inhalt,
        wirksamer_schalter,
    )
    from accounti.elster.konfiguration import lade_elster
    from accounti.elster.ustva import lade_vorbereitung
    from accounti.konfiguration import KonfigurationError
    from accounti.models.elster import Meldeart
    from accounti.steuer.zeitraum import Zeitraum, ZeitraumError

    pfad = a.gesellschaft.konfiguration
    jetzt = dienste.uhr()  # eine Uhr (D23): Befunde und Zeitpunkt der Freigabe
    try:
        zeitraum = Zeitraum.lies(zeitraum_text)
        # die Konfiguration kann den Schalter nur einschalten (Prüfung P4c sicher-1)
        schalter = wirksamer_schalter(lade_elster(pfad).vier_augen)
        v = lade_vorbereitung(
            s, zeitraum, pfad, heute=jetzt.date(), pruefregeln=not probe
        )
        inhalt = ustva_inhalt(v)
        if probe:
            if not gesehen or inhalt_hash(inhalt) != gesehen:
                s.rollback()
                raise _inzwischen_geaendert(zeitraum, nach_code=False)
            try:
                schon = offene_freigabe(
                    s,
                    Meldeart.USTVA,
                    str(zeitraum),
                    inhalt,
                    vier_augen=schalter.an,
                )
            except FreigabeError:
                schon = None
            if schon is not None:
                s.rollback()
                raise HTTPException(
                    409,
                    Text(
                        "Umsatzsteuer-Voranmeldung %(zeitraum)s ist mit genau diesen "
                        "Werten schon freigegeben (von %(person)s) — nichts zu tun",
                        zeitraum=str(zeitraum),
                        person=schon.freigegeben_von,
                    ),
                )
        f = gib_frei(
            s, v, a.benutzer.name, jetzt, vier_augen=schalter.an, gesehen=gesehen
        )
        stand = stand_der_freigaben(
            s,
            Meldeart.USTVA,
            str(zeitraum),
            inhalt,
            vier_augen=schalter.an,
        )
    except InhaltGeaendertError as fehler:
        s.rollback()
        raise _inzwischen_geaendert(zeitraum_text, nach_code=not probe) from fehler
    except (ZeitraumError, KonfigurationError) as fehler:
        s.rollback()
        raise HTTPException(422, str(fehler)) from fehler
    except FreigabeError as fehler:
        s.rollback()
        raise HTTPException(409, str(fehler)) from fehler
    if probe:
        s.rollback()  # Fachprobe vor dem Einmalcode: nichts bleibt
    else:
        s.commit()
    if stand.fehlt_zweite and schalter.hinweis:  # der Schalter nur aus der Datenbank
        ergebnis = Text(
            "Umsatzsteuer-Voranmeldung %(zeitraum)s: Erste Freigabe von %(person)s — "
            "das Vier-Augen-Prinzip (Datenbank-Version, die Konfiguration kann es nur "
            "einschalten) verlangt eine zweite Person.",
            zeitraum=str(zeitraum),
            person=f.freigegeben_von,
        )
    elif stand.fehlt_zweite:  # Vier-Augen-Prinzip (A125): die zweite Person fehlt
        ergebnis = Text(
            "Umsatzsteuer-Voranmeldung %(zeitraum)s: Erste Freigabe von %(person)s — "
            "das Vier-Augen-Prinzip verlangt eine zweite Person.",
            zeitraum=str(zeitraum),
            person=f.freigegeben_von,
        )
    else:
        ergebnis = Text(
            "Umsatzsteuer-Voranmeldung %(zeitraum)s freigegeben von %(person)s — "
            "Kz 83 %(kz83)s €.",
            zeitraum=str(zeitraum),
            person=stand.von if stand.vier_augen else f.freigegeben_von,
            kz83=betrag_de(v.voranmeldung.kz83),
        )
    return {"titel": ERGEBNIS, "ergebnis": ergebnis, "zurueck": "/freigaben"}


def _zurueck_zur_karte(request: Request, zeitraum_text: str) -> None:
    """„Zurück“ jeder Fehlerseite der Freigabe führt auf die Karte des Zeitraums, auch
    wenn er über „Anderer Zeitraum …“ gewählt war (Gesamtprüfung N-4); ist er
    unverständlich, bleibt ``/freigaben``."""
    from accounti.steuer.zeitraum import Zeitraum, ZeitraumError

    try:
        z = Zeitraum.lies(zeitraum_text)
    except ZeitraumError:
        return
    request.state.zurueck = f"/freigaben?zeitraum={z}#ustva-{z}"


@router.post("/freigaben/ustva", response_class=HTMLResponse)
async def ustva_freigeben(
    request: Request,
    a: Annotated[Angemeldet, Depends(erfordert(Recht.STEUER_FREIGEBEN))],
    s: Annotated[Session, Depends(gesellschaft_db)],
) -> HTMLResponse:
    dienste = dienste_von(request)
    felder = await formular(request)
    zeitraum = felder.get("zeitraum", "")
    gesehen = felder.get("werte_hash", "")
    if not zeitraum.isascii():
        # nur ASCII-Ziffern wie bei Seite und Steuerschlüssel (``Zeitraum.lies`` läse
        # „２０２６-09“ als 2026-09) — abgewiesen vor dem Einmalcode
        raise HTTPException(
            422, Text("Zeitraum unverständlich — erwartet z.B. 2026-08, 2026-Q3")
        )
    _zurueck_zur_karte(request, zeitraum)
    # Zeitraum, Werte, Hash und Befunde zur Probe ohne Prüfregeln (422/409 ohne
    # verbrauchten Code), dann unter der Freigabesperre erneut, Einmalcode, Freigabe
    # mit Prüfregeln (gw-storno N3, Runde 3; Plan P2, D8, D9)
    await run_in_threadpool(_ustva, dienste, a, s, zeitraum, gesehen, True)

    def abschliessen() -> dict[str, Any]:
        with freigabesperre(a.gesellschaft.datenbank):
            _ustva(dienste, a, s, zeitraum, gesehen, True)
            bestaetige_einmalcode(dienste, a, felder.get("einmalcode", ""))
            return _ustva(dienste, a, s, zeitraum, gesehen)

    werte = await run_in_threadpool(abschliessen)
    return await seite(request, "meldung.html", werte)
