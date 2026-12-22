"""Oberfläche auf Deutsch und Englisch (Spec 4.5; Baustein 10b, Paket 2)."""

from __future__ import annotations

import re
from html.parser import HTMLParser

import pytest

from accounti import i18n
from accounti.models.auth import Rolle
from tests.api_hilfe import csrf, webwelt
from tests.auth_hilfe import billige_hashes

EN = {"Accept-Language": "en-GB,en;q=0.9"}
DE = {"Accept-Language": "de-DE,de;q=0.9"}


@pytest.fixture(autouse=True)
def _billig(monkeypatch):
    billige_hashes(monkeypatch)


@pytest.fixture
def welt(tmp_path):
    w = webwelt(tmp_path)
    w.person("jan", Rolle.BUCHHALTER)
    w.person("leo", Rolle.BETRACHTER)
    return w


def test_html_lang_und_navigation_englisch(welt):
    client = welt.angemeldet("jan")
    seite = client.get("/", headers=EN).text
    assert '<html lang="en" ' in seite
    # umgestellt (Plan P1, Schritt 7): Titel statt der Zeile „Gesellschaft: …“
    assert "<title>Overview · Alpha Papier GmbH · accounti</title>" in seite
    # umgestellt (Plan P1, B9): jan ist buchhalter — Freigaben sieht nur, wer freigeben
    # darf; „Navigation englisch“ prüft Übersicht und Prüfen bzw. Freigaben für fritz
    assert ">Overview<" in seite and ">Review<" in seite and "Sign out" in seite
    assert ">Approvals<" not in seite
    welt.person("fritz", Rolle.FREIGEBER)
    assert ">Approvals<" in welt.angemeldet("fritz").get("/", headers=EN).text
    seite = client.get("/", headers=DE).text
    assert '<html lang="de" ' in seite
    assert "<title>Übersicht · Alpha Papier GmbH · accounti</title>" in seite


def test_anmeldeseite_nach_accept_language(welt):
    client = welt.client()
    assert "<h1>Sign in</h1>" in client.get("/anmelden", headers=EN).text
    assert "<h1>Anmelden</h1>" in client.get("/anmelden", headers=DE).text
    assert "<h1>Anmelden</h1>" in client.get("/anmelden").text  # Standard: de


def test_fehlerseite_uebersetzt(welt):
    client = welt.angemeldet("leo")
    daten = {"csrf": csrf(client), "zeitraum": "2026-09"}
    r = client.post("/freigaben/ustva", data=daten, headers=EN)
    assert r.status_code == 403
    assert "Your role in Alpha Papier GmbH does not allow this" in r.text
    r = client.post("/freigaben/ustva", data=daten, headers=DE)
    assert "Ihre Rolle in Alpha Papier GmbH erlaubt das nicht" in r.text


def test_vary_accept_language(welt):
    assert welt.client().get("/anmelden").headers["vary"] == "Accept-Language"
    client = welt.angemeldet("jan")
    assert "Accept-Language" in client.get("/").headers["vary"]


def test_sprache_leckt_nicht_in_die_naechste_anfrage(welt):
    client = welt.angemeldet("jan")
    assert '<html lang="en" ' in client.get("/", headers=EN).text
    assert i18n.aktive_sprache.get() == "de"
    assert '<html lang="de" ' in client.get("/", headers=DE).text
    assert '<html lang="de" ' in client.get("/").text


def _waehle(client, sprache: str, mit_csrf: bool = True):  # noqa: ANN001, ANN202
    daten = {"sprache": sprache, "weiter": "/freigaben"}
    if mit_csrf:
        daten["csrf"] = csrf(client)
    # umgestellt (Plan P1, Schritt 9): die Sprachwahl liegt bei den Vorlieben
    return client.post("/konto/vorlieben", data=daten, follow_redirects=False)


def test_sprache_wechseln_braucht_csrf(welt):
    client = welt.angemeldet("jan")
    r = _waehle(client, "en", mit_csrf=False)
    assert r.status_code == 403
    assert '<html lang="de" ' in client.get("/", headers=DE).text
    r = _waehle(client, "en")
    assert r.status_code == 303 and r.headers["location"] == "/freigaben"
    assert '<html lang="en" ' in client.get("/", headers=DE).text
    assert _waehle(client, "fr").status_code == 422


def test_sprache_bleibt_nach_neuer_anmeldung(welt):
    client = welt.angemeldet("jan")
    _waehle(client, "en")
    client.post("/abmelden", data={"csrf": csrf(client)})
    neu = welt.angemeldet("jan")
    seite = neu.get("/", headers=DE).text
    assert '<html lang="en" ' in seite
    # umgestellt (Plan P1, Schritt 7): die Wahl steht im Benutzermenü als Wahlpille
    assert 'id="menue-sprache-en" name="sprache" value="en" checked' in seite


def test_automatisch_folgt_wieder_dem_browser(welt):
    client = welt.angemeldet("jan")
    _waehle(client, "en")
    _waehle(client, "")
    assert '<html lang="de" ' in client.get("/", headers=DE).text
    assert '<html lang="en" ' in client.get("/", headers=EN).text


def test_jede_seite_in_beiden_sprachen(welt):
    from accounti.api.app import erstelle_app

    pfade = sorted(
        {
            e.pfad
            for e in erstelle_app(welt.dienste).state.endpunkte
            if e.methode == "GET"
            and "{" not in e.pfad
            and not e.pfad.startswith(("/api", "/anmelden"))
        }
    )
    client = welt.angemeldet("jan")
    for pfad in pfade:
        # umgestellt (Plan P1, Schritt 7): die Gesellschaft im Titel statt in der Zeile
        firma = " · Alpha Papier GmbH · accounti</title>"
        for kopf, lang in ((DE, "de"), (EN, "en")):
            r = client.get(pfad, headers=kopf)
            assert r.status_code == 200, (pfad, lang)
            assert f'<html lang="{lang}" ' in r.text and firma in r.text, (pfad, lang)


# ---------------------------------------------------------------------------
# Plan P2, Schritt 14 (AK57, A112, A119, D28): die Seiten von P2 auf Englisch
# ---------------------------------------------------------------------------

P2_SEITEN = (
    "/",
    "/steuern/fristen",
    "/aufgaben",
    "/aufgaben/{nr}",
    "/freigaben",
    # die Hilfe dazu (Schritt 14)
    "/hilfe/uebersicht",
    "/hilfe/steuern",
    "/hilfe/aufgaben",
    "/hilfe/freigaben",
)
# Freitexte der Welt (Titel, Namen, Objekte): bleiben, wie sie sind (D28-Grenze)
P2_FREITEXT = (
    "Rückruf Steuerbüro",
    "Beleg fehlt – Amazon",
    "Hausbank",
    "Tagesgeld",
    "Lieferant 100",
    "RE-100 vom 10.10.2026",
)


def _deutsche_msgids() -> list[tuple[str, re.Pattern[str]]]:
    """Je msgid mit eigener englischer Übersetzung ein Muster für ihre deutschen
    Textteile (ohne Platzhalter und Markup; ganze Wörter). Teile unter vier Zeichen
    und reine Fachbegriffe (Übersetzung gleich der msgid) zählen nicht."""
    from accounti.i18n import katalog, katalogtexte

    muster = []
    for msgid, eintrag in katalog("en").items():
        texte = set(katalogtexte(eintrag).values())
        if texte == {msgid}:
            continue
        ohne_markup = re.sub(r"<[^>]+>", " ", msgid.replace("%%", "%"))
        for teil in re.split(r"%\([a-z_]+\)s|%s", ohne_markup):
            teil = " ".join(teil.split()).strip(" ·:,.;–—()")
            if len(teil) < 4 or any(teil in t for t in texte):
                continue
            muster.append(
                (msgid, re.compile(r"(?<![\w-])" + re.escape(teil) + r"(?![\w-])"))
            )
    return muster


class _OhneDeutsch(HTMLParser):
    """Text eines HTML-Stücks ohne die als deutsch ausgezeichneten Teile
    (``lang="de"``, A112: deutsche Fachtexte in der englischen Oberfläche)."""

    LEER = frozenset({"br", "hr", "img", "input", "link", "meta", "source", "wbr"})

    def __init__(self) -> None:
        super().__init__()
        self.stapel: list[bool] = []
        self.teile: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self.LEER:
            return
        deutsch = (bool(self.stapel) and self.stapel[-1]) or ("lang", "de") in attrs
        self.stapel.append(deutsch)
        self.teile.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag not in self.LEER and self.stapel:
            self.stapel.pop()
        self.teile.append(" ")

    def handle_data(self, data: str) -> None:
        if not (self.stapel and self.stapel[-1]):
            self.teile.append(data)


def _text_ohne_deutsche_teile(stueck: str) -> str:
    leser = _OhneDeutsch()
    leser.feed(stueck)
    leser.close()
    return " ".join("".join(leser.teile).split())


def _p2_welt(tmp_path):  # noqa: ANN001, ANN202
    """Webwelt am 20.11.2026 mit jeder Karte der Übersicht offen (wie
    ``tests/test_api_uebersicht._alle_karten_offen``) und einer Rückfrage."""
    import itertools
    from datetime import datetime
    from pathlib import Path

    from accounti.db import session_factory
    from accounti.models import KontoZustand
    from tests import uebersicht_hilfe as uh
    from tests.api_hilfe import Uhr
    from tests.meldestand_hilfe import frei, gemeldet

    w = webwelt(tmp_path, Uhr(datetime(2026, 11, 20, 9, 0)))
    w.person("alle", *Rolle)
    engine, fabrik = session_factory(w.umgebung.db["a"])
    nr = uh._NR
    uh._NR = itertools.count(100)  # Kreditorkonten ab 70100 (70001/70009: a und b)
    try:
        d = uh.Welt(fabrik, Path(w.umgebung.config["a"]))
        uh.buchung_zur_pruefung(d)
        uh.lauf(d, person="bert")
        d.mit(lambda s: gemeldet(s, "2026-09", frei(s, "2026-09", "anna")))
        rueckfrage = uh.aufgabe(d, "Rückruf Steuerbüro", zustaendig="alle")
        uh.aufgabe(d, "Beleg fehlt – Amazon", art="beleg_fehlt", typ="transaktion")
        uh.bankkonto(d, letzter_abruf=datetime(2026, 11, 10, 8, 0))
        uh.bankkonto(d, "Tagesgeld", zustand=KontoZustand.FREIGABE_NOETIG)
    finally:
        uh._NR = nr
        engine.dispose()
    return w, rueckfrage


def test_p2_seiten_englisch(tmp_path):
    """AK57: Auf Englisch steht auf den Seiten von P2 kein deutscher Text der
    Oberfläche — nur Fachbegriffe (``FACHBEGRIFFE``, z. B. USt-VA, ELSTER) und
    Freitexte. Fristarten kommen aus ``FRISTART_TEXT`` (F19)."""
    w, nr = _p2_welt(tmp_path)
    client = w.angemeldet("alle")
    muster = _deutsche_msgids()
    assert len(muster) > 300
    gefunden: dict[str, list[str]] = {}
    for vorlage in P2_SEITEN:
        pfad = vorlage.replace("{nr}", str(nr))
        r = client.get(pfad, headers=EN)
        assert r.status_code == 200, pfad
        assert '<html lang="en" ' in r.text, pfad
        inhalt = r.text[r.text.index('<main id="inhalt"') : r.text.index("</main>")]
        text = _text_ohne_deutsche_teile(inhalt)
        for frei_text in P2_FREITEXT:
            text = text.replace(frei_text, " ")
        for msgid, m in muster:
            if m.search(text):
                gefunden.setdefault(pfad, []).append(msgid)
        for deutsch in ("Zusammenfassende", "Umsatzsteuer", "Voranmeldung", "fällig"):
            if deutsch in text:
                gefunden.setdefault(pfad, []).append(deutsch)
    assert gefunden == {}
