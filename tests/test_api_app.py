"""App-Fabrik, Router-Registry und Grundlayout (Schnittstelle der Web-Oberfläche)."""

import importlib
import sys

import pytest

from accounti.api.registry import endpunkte, navigation, routermodule
from accounti.models.auth import Recht, Rolle
from tests.api_hilfe import webwelt
from tests.auth_hilfe import billige_hashes


@pytest.fixture(autouse=True)
def _billig(monkeypatch):
    billige_hashes(monkeypatch)


@pytest.fixture
def paket(tmp_path, monkeypatch):
    """Ein Paket mit zwei Seitenmodulen — eines mit router, eines ohne."""
    wurzel = tmp_path / "probe_seiten"
    wurzel.mkdir()
    (wurzel / "__init__.py").write_text("", encoding="utf-8")
    (wurzel / "pruefen.py").write_text(
        "from fastapi import APIRouter\n"
        "from accounti.api.registry import Bereich, Navigationspunkt\n"
        "from accounti.models.auth import Recht\n"
        "router = APIRouter()\n"
        "NAVIGATION = [Navigationspunkt('Prüfen', '/pruefen', Bereich.PRUEFEN,\n"
        "    'square-check-big', Recht.BUCHEN, 10)]\n"
        "@router.get('/pruefen')\n"
        "def pruefen() -> dict[str, str]:\n"
        "    return {}\n",
        encoding="utf-8",
    )
    (wurzel / "hilfe.py").write_text("X = 1\n", encoding="utf-8")
    (wurzel / "_privat.py").write_text(
        "from fastapi import APIRouter\nrouter = APIRouter()\n", encoding="utf-8"
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    yield importlib.import_module("probe_seiten")
    for name in [n for n in sys.modules if n.startswith("probe_seiten")]:
        del sys.modules[name]


def test_registry_findet_router_module(paket):
    module = routermodule(paket)
    assert [m.__name__ for m in module] == ["probe_seiten.pruefen"]
    assert [(e.methode, e.pfad) for e in endpunkte(module, "/x")] == [
        ("GET", "/x/pruefen")
    ]
    assert [p.titel for p in navigation(module)] == ["Prüfen"]


def test_navigation_nur_mit_recht(tmp_path):
    """Umgestellt (Plan P1, Schritt 6): ein Punkt ohne Recht fehlt — Freigaben ist für
    den betrachter jetzt der Beispielfall (sichtbar nur mit Freigaberecht, A2)."""
    from accounti.api import seiten
    from accounti.api.registry import Bereich, Navigationspunkt

    welt = webwelt(tmp_path)
    welt.person("jan", Rolle.BETRACHTER)
    welt.person("fritz", Rolle.FREIGEBER)
    app_punkte = navigation(routermodule(seiten))
    assert ("Übersicht", "/") in [(p.titel, p.pfad) for p in app_punkte]
    client = welt.client()
    client.app.state.navigation = [
        *app_punkte,
        Navigationspunkt(
            "Nur Buchhaltung", "/geheim", Bereich.BANK, "landmark", Recht.BUCHEN
        ),
    ]
    welt.anmelden(client, "jan")
    r = client.get("/")
    pfade = [e.pfad for e in r.context["geruest"].bereiche]
    # umgestellt (Plan P2, Schritt 9): Steuern und Aufgaben liest jede Rolle
    assert pfade == ["/", "/pruefen", "/steuern/fristen", "/aufgaben"]
    assert 'href="/freigaben"' not in r.text and "/geheim" not in r.text
    fritz = welt.angemeldet("fritz")
    assert 'href="/freigaben"' in fritz.get("/").text


def test_vorlagen_escapen(tmp_path):
    from accounti.db.repo_auth import speichere_benutzer

    welt = webwelt(tmp_path)
    p = welt.person("jan", Rolle.BETRACHTER)

    with welt.system() as s:
        speichere_benutzer(
            s, p.benutzer.model_copy(update={"anzeigename": "<script>x()</script>"})
        )
        s.commit()
    client = welt.client()
    welt.anmelden(client, "jan")
    seite = client.get("/").text
    assert "<script>x()</script>" not in seite
    assert "&lt;script&gt;" in seite


def _leere_posten(welt) -> None:  # noqa: ANN001
    """Ohne den offenen Posten der Welt (für die leeren Zustände,
    ``tests/test_api_bestand_design.py``)."""
    from sqlalchemy import text

    from accounti.db import session_factory

    engine, fabrik = session_factory(welt.umgebung.db["a"])
    with fabrik() as s:
        s.execute(text("DELETE FROM offene_posten"))
        s.commit()
    engine.dispose()


def test_uebersicht_karten_im_design(tmp_path):
    """Umgestellt (Plan P2, Schritt 12; vorher die vier Zahlen aus 10a/10b und die
    Posten-Tabelle, D21): die Karten in ``.layout-karten`` als ``karte(ebene=3)``, die
    Prüfen-Zahl groß als Link, darunter die Erledigt-Zeile; ohne Offenes „Alles
    erledigt“ mit der nächsten Frist als Link."""
    from datetime import datetime

    from accounti.db import session_factory
    from tests.api_hilfe import Uhr
    from tests.uebersicht_hilfe import Welt, buchung_zur_pruefung

    welt = webwelt(tmp_path, Uhr(datetime(2026, 11, 20, 9, 0)))
    welt.person("jan", Rolle.BUCHHALTER)
    client = welt.angemeldet("jan")
    leer = client.get("/").text
    assert "<table" not in leer and 'class="layout-karten"' not in leer
    assert (
        '<div class="leer"><svg class="symbol symbol-28" aria-hidden="true" '
        'focusable="false"><use href="/statisch/symbole.svg?v=' in leer
    )
    assert (
        '<p class="leer-satz">Alles erledigt</p><a class="leer-aktion" '
        'href="/steuern/fristen">Nächste Steuerfrist: USt-VA Oktober 2026 am '
        "10.11.2026</a></div>"
    ) not in leer  # die Frist für Oktober ist am 20.11. schon gemeldet …
    assert "Nächste Steuerfrist: USt-VA" in leer  # … die nächste steht da
    engine, fabrik = session_factory(welt.umgebung.db["a"])
    buchung_zur_pruefung(Welt(fabrik, welt.umgebung.config["a"]))
    engine.dispose()
    html = client.get("/").text
    abschnitt = html[
        html.index('<section class="abschnitt" aria-labelledby="heute-titel">') :
    ]
    assert abschnitt.startswith(
        '<section class="abschnitt" aria-labelledby="heute-titel">\n'
        '<h2 class="etikett" id="heute-titel">Heute zu tun</h2>\n'
        '<div class="layout-karten">\n'
        '<section class="karte"><div class="karte-kopf"><h3 class="karte-titel">Prüfen'
        '</h3></div><p class="kennzahl"><a class="kennzahl-wert" href="/pruefen">1</a> '
        '<span class="kennzahl-satz">Buchungen zur Prüfung · älteste seit 18 Tagen'
        '</span></p><div class="karte-fuss"><a class="knopf knopf-primaer" '
        'href="/pruefen">Prüfen starten</a></div></section></div>'
    ), abschnitt[:900]
    assert '<p class="meldezeile meldezeile-ok">' in html
    assert '<strong>Erledigt:</strong> Fristen (<a href="/steuern/fristen">' in html
    assert "<table" not in html and "/konto/vorlieben" not in html.split("<main")[1]
