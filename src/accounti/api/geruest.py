"""Gerüst der Oberfläche (Baustein 10c, Plan P1): alles, was ``basis.html`` und die
Navigationsmakros brauchen, an einer Stelle.

Die Navigationsmakros in ``_komponenten.html`` (Seitenleiste, untere Leiste) arbeiten
nur mit ``NavEintrag``. ``geruest()`` befüllt den ``Geruest`` aus der Registry
(``app.state.navigation``), den Rechten der Rolle und — nur für ganze Seiten — den
Zählern über den Lesezugriff (``api.lesezugriff``).
"""

from __future__ import annotations

import asyncio
import hashlib
import re
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import TYPE_CHECKING

from starlette.concurrency import run_in_threadpool

from accounti.api.hilfe_inhalt import HILFE, Hilfethema
from accounti.api.lesezugriff import Lesezugriff, Zaehler, zaehle
from accounti.api.registry import UNTEN, Bereich, Navigationspunkt, Zaehlkontext
from accounti.api.sicherheit import FEHLER
from accounti.auth.dienst import rechte_in
from accounti.i18n import N_
from accounti.models.auth import Recht

if TYPE_CHECKING:
    from fastapi import Request

    from accounti.api.dienste import Dienste
    from accounti.api.sitzung import Angemeldet
    from accounti.betrieb.gesellschaften import Gesellschaft


@dataclass(frozen=True)
class NavEintrag:
    """Ein Ziel der Navigation (Seitenleiste, untere Leiste, ``/menue``).

    ``titel`` und ``kurztitel`` sind Texte des Katalogs (``N_()``), die Makros
    übersetzen sie; ``zaehler`` fehlt (``None``), wenn es keinen gibt oder er nicht
    rechtzeitig kam; ``betont`` zeichnet ihn im Akzent (Prüfen)."""

    titel: str
    pfad: str
    symbol: str
    kurztitel: str = ""
    zaehler: int | None = None
    betont: bool = False
    aktiv: bool = False

    @property
    def kurz(self) -> str:
        return self.kurztitel or self.titel


@dataclass(frozen=True)
class Marke:
    """Kennfarbe (``marke-1`` … ``marke-6``) und Monogramm einer Gesellschaft (A5)."""

    kuerzel: str
    name: str
    farbe: int
    monogramm: str


@dataclass(frozen=True)
class Geruest:
    bereiche: tuple[NavEintrag, ...] = ()
    einstellungen: NavEintrag | None = None
    unten: tuple[NavEintrag, ...] = ()
    brotkrumen: tuple[tuple[str, str | None], ...] = ()
    hilfe_pfad: str = "/hilfe"
    marke: Marke | None = None
    marken: dict[str, Marke] = field(default_factory=dict)
    darstellung: str = "auto"
    color_scheme: str = "light dark"
    tastenkuerzel: bool = True
    fachansicht: bool = False
    betraege_verbergen: bool = False
    druck_datum: date | None = None
    initialen: str = ""


# Darstellung am Benutzer → <meta name="color-scheme"> (E16)
COLOR_SCHEME = {"auto": "light dark", "hell": "light", "dunkel": "dark"}


KENNFARBEN = 6
WORT = re.compile(r"[^\W_]+")


def kennfarben(
    kuerzel_alle: Iterable[str], gewaehlt: Mapping[str, int] | None = None
) -> dict[str, int]:
    """Kennfarbe (1–6) je Gesellschaft — **immer** über alle Gesellschaften der
    Registry, damit jeder Benutzer dieselbe Gesellschaft in derselben Farbe sieht (A5).
    Gewählte Farben (P5) zuerst, dann in alphabetischer Reihenfolge der Kürzel
    ``1 + (erste 4 Byte von SHA-256(kuerzel)) % 6``, bei Belegung die nächste freie;
    ab sieben Gesellschaften wiederholen sich Farben."""
    gewaehlt = dict(gewaehlt or {})
    farben = {k: f for k, f in gewaehlt.items() if 1 <= f <= KENNFARBEN}
    belegt = set(farben.values())
    for kuerzel in sorted(set(kuerzel_alle) - set(farben)):
        start = int.from_bytes(hashlib.sha256(kuerzel.encode()).digest()[:4], "big")
        kandidaten = [(start + i) % KENNFARBEN + 1 for i in range(KENNFARBEN)]
        frei = [f for f in kandidaten if f not in belegt]
        farben[kuerzel] = frei[0] if frei else kandidaten[0]
        belegt.add(farben[kuerzel])
    return farben


def monogramme(namen_alle: Mapping[str, str]) -> dict[str, str]:
    """Monogramm (zwei Großbuchstaben) je Gesellschaft — über alle der Registry, in
    alphabetischer Reihenfolge der Kürzel vergeben (Plan P1, B24): Anfangsbuchstaben
    der ersten zwei Wörter des Namens (ein Wort: seine ersten zwei Zeichen); schon
    vergeben → die ersten zwei Zeichen des Registry-Kürzels; auch vergeben → erstes
    Zeichen und eine Ziffer 2–9."""
    vergeben: dict[str, str] = {}
    for kuerzel in sorted(namen_alle):
        woerter: list[str] = WORT.findall(namen_alle[kuerzel])
        erste = (
            woerter[0][0] + woerter[1][0]
            if len(woerter) > 1
            else woerter[0][:2]
            if woerter
            else ""
        ).upper()[:2]
        kandidaten = [erste, kuerzel[:2].upper()]
        anfang = (erste or kuerzel.upper())[:1]
        kandidaten += [f"{anfang}{ziffer}" for ziffer in range(2, 10)]
        frei = [k for k in kandidaten if len(k) == 2 and k not in vergeben.values()]
        vergeben[kuerzel] = frei[0] if frei else kandidaten[-1]
    return vergeben


def marken(
    gesellschaften: Mapping[str, Gesellschaft],
    gewaehlt: Mapping[str, int] | None = None,
) -> dict[str, Marke]:
    """Kennfarbe und Monogramm je Gesellschaft der Registry (Kopf, ``/menue``,
    ``/gesellschaft``)."""
    farben = kennfarben(gesellschaften, gewaehlt)
    zeichen = monogramme({k: g.name for k, g in gesellschaften.items()})
    return {
        k: Marke(k, g.name, farben[k], zeichen[k]) for k, g in gesellschaften.items()
    }


def initialen(name: str) -> str:
    """Initialen für den Avatar: zwei Zeichen aus Anzeigename oder Benutzername."""
    woerter: list[str] = WORT.findall(name)
    if len(woerter) > 1:
        return (woerter[0][0] + woerter[1][0]).upper()[:2]
    return (woerter[0][:2] if woerter else "?").upper()


MEHR = NavEintrag(N_("Mehr"), "/menue", "menu")


def aktiver_punkt(
    punkte: Sequence[Navigationspunkt], pfad: str
) -> Navigationspunkt | None:
    """Der Punkt mit dem längsten Pfadpräfix der Anfrage; ``/`` nur genau."""
    beste: Navigationspunkt | None = None
    for p in punkte:
        if p.pfad == "/":
            treffer = pfad == "/"
        else:
            treffer = pfad == p.pfad or pfad.startswith(p.pfad.rstrip("/") + "/")
        if treffer and (beste is None or len(p.pfad) > len(beste.pfad)):
            beste = p
    return beste


def bereichspunkte(
    punkte: Sequence[Navigationspunkt], rechte: Collection[Recht]
) -> dict[Bereich, Navigationspunkt]:
    """Je Bereich der erlaubte Punkt mit der kleinsten Reihenfolge (A2) — in der
    Reihenfolge der Bereiche (A1)."""
    gewaehlt: dict[Bereich, Navigationspunkt] = {}
    for p in sorted(punkte, key=lambda p: (p.reihenfolge, p.titel)):
        if p.erlaubt(rechte) and p.bereich not in gewaehlt:
            gewaehlt[p.bereich] = p
    return {b: gewaehlt[b] for b in Bereich if b in gewaehlt}


def _eintrag(
    p: Navigationspunkt, zahlen: Mapping[str, int], aktiv: Bereich | None
) -> NavEintrag:
    return NavEintrag(
        titel=p.titel,
        pfad=p.pfad,
        symbol=p.symbol,
        kurztitel=p.kurztitel or "",
        zaehler=zahlen.get(p.bereich.value) if p.zaehlt else None,
        betont=p.zaehler_betont,
        aktiv=p.bereich is aktiv,
    )


def navigation_des_geruests(
    punkte: Sequence[Navigationspunkt],
    rechte: Collection[Recht],
    pfad: str,
    zahlen: Mapping[str, int],
) -> tuple[tuple[NavEintrag, ...], NavEintrag | None, tuple[NavEintrag, ...]]:
    """Bereiche (Seitenleiste, ``/menue``), abgesetzt Einstellungen, untere Leiste
    (höchstens vier Bereiche und „Mehr“)."""
    gewaehlt = bereichspunkte(punkte, rechte)
    treffer = aktiver_punkt([p for p in punkte if p.erlaubt(rechte)], pfad)
    aktiv = treffer.bereich if treffer is not None else None
    eintraege = {b: _eintrag(p, zahlen, aktiv) for b, p in gewaehlt.items()}
    bereiche = tuple(e for b, e in eintraege.items() if b is not Bereich.EINSTELLUNGEN)
    mehr = NavEintrag(MEHR.titel, MEHR.pfad, MEHR.symbol, aktiv=pfad == MEHR.pfad)
    unten = (*(eintraege[b] for b in UNTEN if b in eintraege), mehr)
    return bereiche, eintraege.get(Bereich.EINSTELLUNGEN), unten


def zaehlfunktionen(
    punkte: Sequence[Navigationspunkt],
    rechte: Collection[Recht],
    kontext: Zaehlkontext | None = None,
) -> dict[str, Zaehler]:
    """Je erlaubtem Bereich sein Zähler; mit ``kontext`` die Zähler aus
    ``zaehler_fuer`` (Einstellungen der Gesellschaft, Plan P2, D14) — sie stehen
    **zuletzt**, denn ``zaehle`` arbeitet in dieser Reihenfolge und gibt bei
    Fristablauf die fertigen zurück: Ein hängender Schnappschuss nimmt dann nur ihre
    Zahl weg."""
    ohne: dict[str, Zaehler] = {}
    mit: dict[str, Zaehler] = {}
    for b, p in bereichspunkte(punkte, rechte).items():
        if kontext is not None and p.zaehler_fuer is not None:
            mit[b.value] = p.zaehler_fuer(kontext)
        elif p.zaehler is not None:
            ohne[b.value] = p.zaehler
    return {**ohne, **mit}


def zaehlkontext(dienste: Dienste, g: Gesellschaft) -> Zaehlkontext:
    """Kontext der Zähler einer Gesellschaft: ihre Konfiguration, ihre Zählquelle
    (kurze Wartezeit) und der Tag der Uhr (Plan P2, D14, D23). Verbindet nicht und
    nimmt nie ``Dienste._sperre`` — darf im Event-Loop laufen (Prüfung B, B1)."""
    return Zaehlkontext(
        g.konfiguration, dienste.zaehlquelle(g.kuerzel), dienste.uhr().date()
    )


def hilfe_pfad(aktiv: Bereich | None, pfad: str) -> str:
    """Ziel des Hilfe-Links: die Hilfe des aktiven Bereichs, auf der Anmeldung die der
    Anmeldung, auf „Mein Konto“ die des Kontos, sonst die Übersicht der Hilfe."""
    if pfad.startswith("/anmelden"):
        return "/hilfe/anmeldung"
    if pfad == "/konto" or pfad.startswith("/konto/"):
        return "/hilfe/konto"
    if aktiv is not None and Hilfethema(aktiv.value) in HILFE:
        return f"/hilfe/{aktiv.value}"
    return "/hilfe"


def brotkrumen(
    punkte: Sequence[Navigationspunkt], rechte: Collection[Recht], pfad: str
) -> tuple[tuple[str, str | None], ...]:
    """Unterhalb eines Bereichs (Pfad beginnt mit dem Pfad des Bereichs und „/“) der
    Bereich als erster Eintrag; den Seitentitel hängt ``basis.html`` an (A7). Liegt
    schon die erste Seite eines Bereichs unter seinem Wurzelpfad (``/steuern/fristen``,
    Plan P2, D13), trägt auch sie die Kette „Steuern › Fristen“."""
    gewaehlt = bereichspunkte(punkte, rechte)
    treffer = aktiver_punkt([p for p in punkte if p.erlaubt(rechte)], pfad)
    if treffer is None or treffer.bereich not in gewaehlt:
        return ()
    bereich = gewaehlt[treffer.bereich]
    erste_seite_darunter = pfad == bereich.pfad and bereich.pfad.strip("/").count("/")
    if bereich.pfad == "/" or not (
        erste_seite_darunter or pfad.startswith(bereich.pfad.rstrip("/") + "/")
    ):
        return ()
    return ((bereich.titel, bereich.pfad),)


def zurueck_pfad(request: Request, a: Angemeldet | None) -> str:
    """Weg zurück von einer Fehlerseite: ``request.state.zurueck``, wenn die Route ihn
    vorgibt (nur Pfade, die sie selbst bildet), sonst der Start des aktiven Bereichs,
    sonst ``/``."""
    if a is None:
        return "/"
    vorgabe: str | None = getattr(request.state, "zurueck", None)
    if vorgabe is not None:
        return vorgabe
    punkte: Sequence[Navigationspunkt] = getattr(request.app.state, "navigation", [])
    aktiv = _aktiver_bereich(punkte, a.rechte, request.url.path)
    gewaehlt = bereichspunkte(punkte, a.rechte)
    return gewaehlt[aktiv].pfad if aktiv in gewaehlt else "/"


def _aktiver_bereich(
    punkte: Sequence[Navigationspunkt], rechte: Collection[Recht], pfad: str
) -> Bereich | None:
    treffer = aktiver_punkt([p for p in punkte if p.erlaubt(rechte)], pfad)
    return treffer.bereich if treffer is not None else None


# request.state: Zahlen der aktiven Gesellschaft aus gesellschaften_mit_zaehlern
# (/gesellschaft, /menue) — die Navigation fragt nicht ein zweites Mal (P1 Runde 2)
ZAHLEN_AKTIV = "zahlen_der_aktiven_gesellschaft"


async def geruest(
    request: Request, a: Angemeldet | None, *, zaehler: bool = True
) -> Geruest:
    """Alles, was ``basis.html`` braucht. Zähler nur mit ``zaehler`` (ganze Seiten mit
    Status < 400, ``seite()`` entscheidet) — in **einem** Aufruf des Lesezugriffs mit
    **einer** Sitzung der aktiven Gesellschaft; fehlt eine Zahl, fehlt nur sie. Hat die
    Seite die Gesellschaften schon gezählt (``gesellschaften_mit_zaehlern``), nimmt die
    Navigation deren Zahlen der aktiven Gesellschaft — höchstens eine Frist je Seite."""
    pfad = request.url.path
    if a is None:
        return Geruest(hilfe_pfad=hilfe_pfad(None, pfad))
    dienste = request.app.state.dienste
    punkte: Sequence[Navigationspunkt] = getattr(request.app.state, "navigation", [])
    zahlen: dict[str, int] = {}
    lesezugriff = getattr(request.app.state, "lesezugriff", None)
    if zaehler and lesezugriff is not None:
        if hasattr(request.state, ZAHLEN_AKTIV):
            zahlen = getattr(request.state, ZAHLEN_AKTIV) or {}
        else:
            # der Kontext nur, wenn gezählt wird (Prüfung B, B1)
            funktionen = zaehlfunktionen(
                punkte, a.rechte, zaehlkontext(dienste, a.gesellschaft)
            )
            if funktionen:
                zahlen = (
                    await zaehle(lesezugriff, a.gesellschaft.datenbank, funktionen)
                    or {}
                )
    bereiche, einstellungen, unten = navigation_des_geruests(
        punkte, a.rechte, pfad, zahlen
    )
    alle_marken = marken(dienste.gesellschaften)
    b = a.benutzer
    return Geruest(
        bereiche=bereiche,
        einstellungen=einstellungen,
        unten=unten,
        brotkrumen=brotkrumen(punkte, a.rechte, pfad),
        hilfe_pfad=hilfe_pfad(_aktiver_bereich(punkte, a.rechte, pfad), pfad),
        marke=alle_marken.get(a.gesellschaft.kuerzel),
        marken=alle_marken,
        darstellung=b.darstellung,
        color_scheme=COLOR_SCHEME[b.darstellung],
        tastenkuerzel=b.tastenkuerzel,
        fachansicht=b.fachansicht,
        betraege_verbergen=b.betraege_verbergen,
        druck_datum=dienste.uhr().date(),
        initialen=initialen(b.anzeigename or b.name),
    )


# Die Zahlen einer Gesellschaftszeile (/gesellschaft, /menue, „In anderen
# Gesellschaften“; A17, D15): Prüfungen und Freigaben — Aufgaben zählt nur die
# Navigation
ZEILENZAHLEN = frozenset({Bereich.PRUEFEN.value, Bereich.FREIGABEN.value})


@dataclass(frozen=True)
class GesellschaftsZeile:
    """Eine Gesellschaft des Benutzers mit Marke und Zählern (``/gesellschaft``,
    ``/menue``; P2: „In anderen Gesellschaften“). Zähler nur mit dem Recht des Zählers
    in dieser Gesellschaft; ``erreichbar`` falsch, wenn ihre Datenbank nicht innerhalb
    der Frist antwortet oder fehlt oder keine Zahl der Zeile liefert;
    ``nichts_offen`` nur, wenn jede Zahl der Zeile da und 0 ist
    (``AndereGesellschaft``)."""

    gesellschaft: Gesellschaft
    marke: Marke
    pruefen: int | None
    freigaben: int | None
    erreichbar: bool
    aktiv: bool
    nichts_offen: bool
    vollstaendig: bool = True  # jede Zahl der Zeile da (P2: „Zahlen unvollständig“)


@dataclass(frozen=True)
class AndereGesellschaft:
    """Zahlen einer Gesellschaft für „In anderen Gesellschaften“ (A17, D15) und den
    Wechsel — Web und CLI (Plan P2, D30, T11). ``zahlen``: je Bereich, ``None``: die
    Datenbank antwortete nicht (fehlt, Frist, alle Zähler gescheitert). ``erlaubt``:
    die Bereiche, deren Zähler die Rechte in dieser Gesellschaft erlauben — so viele
    wurden gezählt; fehlt eine davon in ``zahlen``, scheiterte ihr Zähler oder lief in
    die Frist (D14)."""

    gesellschaft: Gesellschaft
    zahlen: Mapping[str, int] | None
    erlaubt: frozenset[str]

    @property
    def _gezeigt(self) -> frozenset[str]:
        """Die Zahlen der Zeile, die die Rechte zeigen."""
        return self.erlaubt & ZEILENZAHLEN

    @property
    def erreichbar(self) -> bool:
        """Antwortet die Datenbank mit mindestens einer Zahl der Zeile? Ein Zähler,
        den die Zeile nicht zeigt (Aufgaben), genügt nicht — sonst stünde sie still
        leer da (P1 Runde 2, N2; Prüfung B, B4)."""
        if self.zahlen is None:
            return False
        gezeigt = self._gezeigt
        return not gezeigt or any(b in self.zahlen for b in gezeigt)

    @property
    def vollstaendig(self) -> bool:
        """Ist jede Zahl der Zeile da, die die Rechte zeigen?"""
        return self.erreichbar and all(b in (self.zahlen or {}) for b in self._gezeigt)

    @property
    def nichts_offen(self) -> bool:
        """„nichts offen“ (D15) nur, wenn jede Zahl der Zeile da und 0 ist. Fehlt eine
        (D14, Teilergebnis), ist das keine Entwarnung — dort kann etwa eine USt-VA auf
        Freigabe warten (Prüfung B, B2)."""
        zahlen = self.zahlen or {}
        return self.vollstaendig and not any(zahlen[b] for b in self._gezeigt)

    @property
    def pruefen(self) -> int | None:
        return (self.zahlen or {}).get(Bereich.PRUEFEN.value)

    @property
    def freigaben(self) -> int | None:
        return (self.zahlen or {}).get(Bereich.FREIGABEN.value)


async def zaehle_andere(
    lesezugriff: Lesezugriff,
    punkte: Sequence[Navigationspunkt],
    gesellschaften: Iterable[Gesellschaft],
    rechte_je: Mapping[str, Collection[Recht]],
    kontext_fuer: Callable[[Gesellschaft], Zaehlkontext] | None = None,
) -> list[AndereGesellschaft]:
    """Je Gesellschaft mit Rechten in ``rechte_je`` (Reihenfolge von
    ``gesellschaften``) die Zähler der Registry — parallel über den Lesezugriff: nur
    lesend, mit Frist; eine fehlende SQLite-Datei entsteht nicht, eine hängende hält
    die anderen nicht auf. Ohne Recht in einer Gesellschaft fehlt sie (F9). Mit
    ``kontext_fuer`` zählen auch die Zähler mit Einstellungen, jede Gesellschaft mit
    ihren eigenen (D14). Gemeinsamer Kern von Web und ``accounti uebersicht`` (Plan P2,
    D30). Die Kontexte entstehen alle **vor** dem ersten Zählen, im Event-Loop:
    ``zaehlquelle`` nimmt nur die Quellensperre der Dienste, die nie über I/O gehalten
    wird (Prüfung B, B1)."""

    async def eine(
        g: Gesellschaft, funktionen: Mapping[str, Zaehler]
    ) -> AndereGesellschaft:
        zahlen: dict[str, int] | None
        try:
            zahlen = await zaehle(lesezugriff, g.datenbank, funktionen)
        except Exception as fehler:  # noqa: BLE001 - nur die Zahlen fehlen
            FEHLER.warning("Zähler nicht verfügbar (%s)", type(fehler).__name__)
            zahlen = None
        return AndereGesellschaft(g, zahlen, frozenset(funktionen))

    mit_rechten = [g for g in gesellschaften if rechte_je.get(g.kuerzel)]
    auftraege = [
        (
            g,
            zaehlfunktionen(
                punkte,
                rechte_je[g.kuerzel],
                kontext_fuer(g) if kontext_fuer is not None else None,
            ),
        )
        for g in mit_rechten
    ]
    return list(await asyncio.gather(*(eine(g, f) for g, f in auftraege)))


async def gesellschaften_mit_zaehlern(
    request: Request, a: Angemeldet
) -> list[GesellschaftsZeile]:
    """Je Gesellschaft mit Rolle die Zähler aus der Registry — parallel über den
    Lesezugriff (ohne ``init_db``, nur lesend, mit Frist); eine nicht erreichbare oder
    hängende Gesellschaft hält die anderen nicht auf und entsteht nicht neu."""
    dienste = request.app.state.dienste
    punkte: Sequence[Navigationspunkt] = getattr(request.app.state, "navigation", [])
    lesezugriff = request.app.state.lesezugriff

    def rechte_lesen() -> dict[str, frozenset[Recht]]:
        with dienste.system() as s:
            return {
                g.kuerzel: frozenset(rechte_in(s, a.benutzer.id, g.kuerzel))
                for g in a.gesellschaften
            }

    rechte = await run_in_threadpool(rechte_lesen)
    alle = marken(dienste.gesellschaften)
    gezaehlt = {
        x.gesellschaft.kuerzel: x
        for x in await zaehle_andere(
            lesezugriff,
            punkte,
            a.gesellschaften,
            rechte,
            lambda g: zaehlkontext(dienste, g),
        )
    }
    zeilen = []
    for g in a.gesellschaften:
        x = gezaehlt.get(g.kuerzel)  # ohne Recht: ohne Zähler, erreichbar
        zeilen.append(
            GesellschaftsZeile(
                gesellschaft=g,
                marke=alle[g.kuerzel],
                pruefen=x.pruefen if x is not None else None,
                freigaben=x.freigaben if x is not None else None,
                erreichbar=x is None or x.erreichbar,
                aktiv=g.kuerzel == a.gesellschaft.kuerzel,
                nichts_offen=x is not None and x.nichts_offen,
                vollstaendig=x is None or x.vollstaendig,
            )
        )
    aktiv = gezaehlt.get(a.gesellschaft.kuerzel)
    setattr(
        request.state,
        ZAHLEN_AKTIV,
        dict(aktiv.zahlen) if aktiv is not None and aktiv.zahlen is not None else None,
    )
    return zeilen
