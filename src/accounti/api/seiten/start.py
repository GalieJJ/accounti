"""Startseite „Heute zu tun“ (Spec 10c A12–A21, AK9–AK12, AK63; Plan P2, Schritt 12).

Dieselbe Fachfunktion wie ``accounti uebersicht`` (``uebersicht.lade_uebersicht``, D1,
AK14): die Ziele aus der Registry der App (Navigation und GET-Endpunkte in
``app.state``, D3), die Uhr der Dienste (D23), die Rechte und der Name der Person. In
**einem** Threadpool-Aufruf die Systemlage (Systemdatenbank, nur mit ``VERWALTEN`` für
„Einrichtung & Betrieb“, D18) und die Übersicht; parallel dazu die Zähler der anderen
Gesellschaften (A17, D15) — deren Zahlen der aktiven Gesellschaft übernimmt die
Navigation, ohne ein zweites Mal zu zählen. Mit ``HX-Request`` nur der Inhalt.

Texte (D28): Die Karten tragen msgids mit Platzhaltern. ``KARTENTEXTE`` führt sie für
den Katalog und trennt sie vom Freitext (Titel einer Aufgabe, Bezeichnung eines Kontos
oder Prüflaufs), der unübersetzt bleibt. Datum, Zeitpunkt und Zeitraum in Platzhaltern
formatiert ``_Wert`` erst beim Rendern, in der Sprache der Seite.

„Beträge verbergen“ (A18, D16): Die Seite lässt jeden strukturierten Betrag weg (Lauf,
Zahllast, Kennzahlen) und zeigt „•••“, auch im Fragment; Freitext bleibt, wie er ist.
Sind die Einstellungen nicht lesbar (D21a), fehlen nur die Karten, die sie brauchen;
die Seite bleibt 200 und meldet das ohne Ursache.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from typing import TYPE_CHECKING, Annotated, Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from accounti import i18n
from accounti.api.geruest import GesellschaftsZeile, gesellschaften_mit_zaehlern
from accounti.api.registry import Bereich, Navigationspunkt, registrierte_ziele
from accounti.api.seiten.aufgaben import ART_TEXT
from accounti.api.seiten.steuern import FRISTART_TEXT
from accounti.api.sitzung import Angemeldet, dienste_von, erfordert, gesellschaft_db
from accounti.api.vorlagen import seite, zeitraum
from accounti.i18n import N_, Text
from accounti.models.auth import Recht
from accounti.uebersicht import (
    TITEL,
    Eintrag,
    Karte,
    Kartenart,
    Stufe,
    Uebersicht,
    Uebersichtseinstellungen,
    Zahl,
    lade_uebersicht,
)

if TYPE_CHECKING:
    from accounti.api.dienste import Dienste
    from accounti.steuer.fristenliste import Fristeintrag
    from accounti.uebersicht.system import Systemlage

router = APIRouter()
NAVIGATION = [
    Navigationspunkt(N_("Übersicht"), "/", Bereich.UEBERSICHT, "house", Recht.LESEN, 0)
]

# Die msgids der Karten (``accounti.uebersicht``): hier für den Katalog und die Wahl
# zwischen Übersetzung und Freitext; ``tests/test_api_uebersicht.py`` hält sie gleich
KARTENTEXTE = frozenset(
    {
        N_("Prüfen"),
        N_("Wartet auf Freigabe"),
        N_("Fristen"),
        N_("Zahlungen"),
        N_("Forderungen"),
        N_("Aufgaben & Rückfragen"),
        N_("Bank"),
        N_("Prüfhinweise"),
        N_("Einrichtung & Betrieb"),
        N_("wartet auf eine zweite Person (freigegeben von %(personen)s)"),
        N_("offen"),
        N_("vorbereitet"),
        N_("1 von 2"),
        N_("freigegeben"),
        N_("übermittelt"),
        N_("übermittelt · Berichtigung 1 von 2"),
        N_("übermittelt · Berichtigung freigegeben, noch nicht übermittelt"),
        N_("Abgabe im BZSt-Portal"),
        N_("bereit"),
        N_("Freigabe in der Bank nötig"),
        N_("Bankzugang abgelehnt"),
        N_("Fehler beim Abruf"),
        N_("Dauerfristverlängerung %(zeitraum)s"),
        N_(
            "Antrag nur in der CLI: accounti ustva dauerfrist --jahr %(zeitraum)s "
            "--freigeben"
        ),
        N_("überfällig seit %(tage)s Tag"),
        N_("überfällig seit %(tage)s Tagen"),
        N_("an mich"),
        N_("an meine Rolle"),
        N_("unzugewiesen"),
        N_("überfällig"),
        N_("letzter Abruf älter als 3 Tage"),
        N_("Zahlungslauf %(nr)s"),
        N_("%(anzahl)s Zahlung · Ausführung %(ausfuehrung)s"),
        N_("%(anzahl)s Zahlungen · Ausführung %(ausfuehrung)s"),
        N_("Berichtigung der Umsatzsteuer-Voranmeldung %(zeitraum)s"),
        N_("Umsatzsteuer-Voranmeldung %(zeitraum)s"),
        N_("Zahllast laut Freigabe vom %(freigabe_am)s"),
        N_("fällig am %(faellig_am)s"),
        N_("heute fällig"),
        N_("fällig am %(faellig_am)s, in %(tage)s Tag"),
        N_("fällig am %(faellig_am)s, in %(tage)s Tagen"),
        N_("Frist war am %(faellig_am)s"),
        N_("Achtung"),
        N_(
            "ACCOUNTI_SCHLUESSEL fehlt — einen Schlüssel erzeugt accounti bank "
            "schluessel"
        ),
        N_(
            "Benutzer gesperrt — accounti benutzer liste, dann accounti benutzer "
            "entsperren NAME"
        ),
        N_(
            "Bankzugang abgelehnt oder abgelaufen — accounti bank verbinde bzw. "
            "accounti fints zugang"
        ),
        N_("Bankabruf wartet auf Freigabe — accounti bank abrufen (mit TAN)"),
        N_(
            "Einstellungen: Datei weicht von der Datenbank ab — accounti "
            "einstellungen pruefen"
        ),
        N_("Freigaben ansehen"),
        N_("angelegt von Ihnen – freigeben muss eine andere Person"),
        N_("Alle Fristen"),
        N_("Alle Aufgaben"),
        N_("Buchungen zur Prüfung"),
        N_("Prüfen starten"),
        N_("neue Rückfrage"),
        N_("Belege mit unsicherer Erkennung"),
        N_("letzter Abruf %(letzter_abruf)s, Stand %(abrufstand)s"),
        N_("noch nie abgerufen"),
        N_("älteste seit %(tage)s Tag"),
        N_("älteste seit %(tage)s Tagen"),
        N_("Jahresabschluss %(jahr)s vorbereiten"),
    }
)

# Pille im Kopf einer Karte nach ihrer Stufe (D2, GD D3); „bald“ ohne Pille
PILLE = {
    Stufe.UEBERFAELLIG: ("fehler", N_("überfällig")),
    Stufe.HEUTE: ("warn", N_("heute fällig")),
}


class _Wert:
    """Wert in einem Platzhalter: Datum, Zeitpunkt und Zeitraum formatiert ``str()``
    erst beim Rendern — in der Sprache, die dann gilt (``i18n.sprache_aktiv``)."""

    __slots__ = ("art", "wert")

    def __init__(self, wert: object, art: str = "") -> None:
        self.wert = wert
        self.art = art

    def __str__(self) -> str:
        w = self.wert
        if self.art == "zeitraum":
            return zeitraum(w)
        if isinstance(w, datetime):
            return f"{i18n.datum(w.date())} {w:%H:%M}"
        if isinstance(w, date):
            return i18n.datum(w)
        return str(w)


class _Frist:
    """Kurzform und Zeitraum einer Frist („USt-VA November 2026“), übersetzt beim
    Rendern (``FRISTART_TEXT``, F19)."""

    __slots__ = ("art", "zeitraum")

    def __init__(self, art: str, zeitraum_: str) -> None:
        self.art = art
        self.zeitraum = zeitraum_

    def __str__(self) -> str:
        kurz = FRISTART_TEXT.get(self.art, (self.art, self.art))[1]
        return f"{i18n.gettext(kurz)} {zeitraum(self.zeitraum)}"


class _Liste:
    """Kartentitel als Aufzählung im Begrüßungssatz, übersetzt beim Rendern."""

    __slots__ = ("titel",)

    def __init__(self, titel: list[str]) -> None:
        self.titel = titel

    def __str__(self) -> str:
        return ", ".join(i18n.gettext(t) for t in self.titel)


@dataclass(frozen=True)
class Zeile:
    """Ein Eintrag einer Karte: Titel (msgid oder Freitext), Nebenzeile, Stand, die
    Zahl mit ihrem Ziel (A16) bzw. das Ziel des Titels."""

    titel: object
    neben: object | None
    stand: object | None
    zahl: Zahl | None
    ziel: str | None


@dataclass(frozen=True)
class Kartenansicht:
    art: str
    titel: Text
    anzahl: Zahl | None
    kennzahl: Zeile | None  # Prüfen: die Zahl der Buchungen groß (GD 3.1)
    zeilen: tuple[Zeile, ...]
    pille: tuple[str, Text] | None
    hauptaktion: tuple[Text, str, str] | None
    meldungen: tuple[Text, ...]


def _text(msgid: object, werte: Mapping[str, object]) -> object:
    """msgid der Karten → ``Text`` mit formatierten Werten; Freitext bleibt."""
    if not isinstance(msgid, str) or msgid not in KARTENTEXTE:
        return msgid
    return Text(msgid, **_werte(werte))


def _werte(werte: Mapping[str, object]) -> dict[str, object]:
    return {
        name: _Wert(wert, "zeitraum" if name == "zeitraum" else "")
        for name, wert in werte.items()
    }


def _zeile(art: Kartenart, e: Eintrag) -> Zeile:
    titel = _text(e.titel, e.werte)
    stand = e.stand
    if art is Kartenart.FRISTEN:
        titel = _Frist(str(e.werte["art"]), str(e.werte["zeitraum"]))
    elif art is Kartenart.PRUEFHINWEISE and e.werte.get("art") in ART_TEXT:
        titel = Text(ART_TEXT[str(e.werte["art"])])
    elif art is Kartenart.BANK and e.werte.get("warnung"):
        stand = str(e.werte["warnung"])  # die Warnung statt „bereit“ (A13, AK12)
    return Zeile(
        titel=titel,
        neben=_text(e.neben, e.werte) if e.neben else None,
        stand=_text(stand, e.werte) if stand else None,
        zahl=e.zahl,
        ziel=e.ziel,
    )


def kartenansicht(k: Karte) -> Kartenansicht:
    zeilen = tuple(_zeile(k.art, e) for e in k.eintraege)
    kennzahl = None
    if k.art is Kartenart.PRUEFEN and k.anzahl is not None and zeilen:
        kennzahl, zeilen = zeilen[0], zeilen[1:]
    pille = PILLE.get(k.stufe)
    if pille is None and k.warnung:
        pille = ("warn", k.warnung)
    h = k.hauptaktion
    return Kartenansicht(
        art=k.art.value,
        titel=Text(k.titel),
        anzahl=None if kennzahl is not None else k.anzahl,
        kennzahl=kennzahl,
        zeilen=zeilen,
        pille=(pille[0], Text(pille[1])) if pille else None,
        hauptaktion=(Text(h.text), h.ziel, h.art) if h else None,
        meldungen=tuple(Text(m) for m in k.meldungen),
    )


def begruessung(jetzt: datetime, anzeigename: str | None) -> Text:
    """D17: Tageszeit der Uhr und Vorname (erstes Wort des Anzeigenamens), sonst
    „Hallo“."""
    teile = (anzeigename or "").split()
    if not teile:
        return Text(N_("Hallo"))
    if jetzt.hour < 11:
        return Text(N_("Guten Morgen, %(name)s"), name=teile[0])
    if jetzt.hour < 18:
        return Text(N_("Guten Tag, %(name)s"), name=teile[0])
    return Text(N_("Guten Abend, %(name)s"), name=teile[0])


def satz(u: Uebersicht) -> list[Text]:
    """D17: überfällige, dann heute fällige Karten, zusammen höchstens drei."""
    ueberfaellig, heute = u.dringend
    teile = []
    if ueberfaellig:
        teile.append(
            Text(
                N_("Überfällig: %(karten)s."),
                karten=_Liste([TITEL[a] for a in ueberfaellig]),
            )
        )
    if heute:
        teile.append(
            Text(
                N_("Heute fällig: %(karten)s."),
                karten=_Liste([TITEL[a] for a in heute]),
            )
        )
    return teile


def _naechste(e: Fristeintrag | None, msgid: str) -> Text | None:
    if e is None:
        return None
    f = e.frist
    return Text(msgid, frist=_Frist(f.art, f.zeitraum), datum=_Wert(f.faellig_am))


def _hat_betrag(u: Uebersicht) -> bool:
    if u.kennzahlen:
        return True
    for k in u.karten:
        zahlen = [k.anzahl, *(e.zahl for e in k.eintraege)]
        if any(z is not None and z.betrag for z in zahlen):
            return True
    return False


def _systemlage(dienste: Dienste, a: Angemeldet, jetzt: datetime) -> Systemlage:
    """D18: Sperren und Schlüssel; die Abweichung der Einstellungen im Stand der
    Anfrage (nur, wer ``VERWALTEN`` hat, ruft dies auf)."""
    from accounti.uebersicht.system import lade_systemlage

    with dienste.system() as ss:
        return lade_systemlage(
            ss,
            a.gesellschaft.kuerzel,
            jetzt,
            a.gesellschaft.konfiguration,
            schluessel=dienste.schluessel,
        )


def lade_start(
    s: Session,
    a: Angemeldet,
    dienste: Dienste,
    ziele: frozenset[str],
    jetzt: datetime,
) -> Uebersicht:
    """Systemlage (nur für „Einrichtung & Betrieb“) und Übersicht — ein Aufruf im
    Threadpool."""
    system = _systemlage(dienste, a, jetzt) if Recht.VERWALTEN in a.rechte else None
    return lade_uebersicht(
        s,
        a.rechte,
        jetzt.date(),
        Uebersichtseinstellungen(a.gesellschaft.konfiguration),
        person=a.benutzer.name,
        ziele=ziele,
        system=system,
        jetzt=jetzt,
    )


async def _andere(request: Request, a: Angemeldet) -> list[GesellschaftsZeile]:
    """A17, D15: die übrigen Gesellschaften mit Rolle; mit nur einer entfällt das
    Zählen hier (die Navigation zählt dann wie sonst)."""
    if len(a.gesellschaften) < 2:
        return []
    zeilen = await gesellschaften_mit_zaehlern(request, a)
    return [z for z in zeilen if not z.aktiv]


@router.get("/", response_class=HTMLResponse)
async def start(
    request: Request,
    a: Annotated[Angemeldet, Depends(erfordert(Recht.LESEN))],
    s: Annotated[Session, Depends(gesellschaft_db)],
) -> HTMLResponse:
    dienste = dienste_von(request)
    jetzt = dienste.uhr()
    zustand = request.app.state
    ziele = registrierte_ziele(
        getattr(zustand, "navigation", []), getattr(zustand, "endpunkte", [])
    )
    u, andere = await asyncio.gather(
        run_in_threadpool(lade_start, s, a, dienste, ziele, jetzt),
        _andere(request, a),
    )
    werte: dict[str, Any] = {
        "titel": N_("Übersicht"),
        "begruessung": begruessung(jetzt, a.benutzer.anzeigename),
        "heute": jetzt.date(),
        "satz": satz(u),
        "uebersicht": u,
        "karten": [kartenansicht(k) for k in u.karten],
        "erledigt": [
            (Text(TITEL[art]), art is Kartenart.FRISTEN) for art in u.erledigt
        ],
        "naechste": _naechste(u.naechste_frist, N_("nächste: %(frist)s am %(datum)s")),
        "naechste_frist": _naechste(
            u.naechste_frist, N_("Nächste Steuerfrist: %(frist)s am %(datum)s")
        ),
        "bankabruf": (
            Text(
                N_("Letzter Bankabruf: %(zeitpunkt)s"),
                zeitpunkt=_Wert(u.letzter_bankabruf),
            )
            if u.letzter_bankabruf is not None
            else None
        ),
        "kennzahlen": [
            (_text(kz.titel, {}), Zahl(kz.betrag, kz.ziel, betrag=True))
            for kz in u.kennzahlen or ()
        ],
        "mit_kennzahlen": u.kennzahlen is not None,
        "mit_schalter": _hat_betrag(u),  # nicht „schalter“: so heißt das Makro
        "verborgen": a.benutzer.betraege_verbergen,
        "andere": andere,
    }
    return await seite(request, "start.html", werte, teil="inhalt")
