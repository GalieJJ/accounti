"""Querschnitt A102–A119 für die Seiten von P2 (Plan P2, Schritt 15).

Die vorhandenen Querschnittstests (``test_api_bestand_design``, ``test_api_vorlagen``,
``test_api_rechte_matrix``, ``test_api_vollstaendigkeit``, ``test_api_fehlerseiten``)
führen ``/``, ``/steuern/fristen``, ``/aufgaben``, ``/aufgaben/{nr}`` und ``/freigaben``
in ihren Listen. Hier steht, was P2 darüber hinaus verlangt: Formulare und Tabellen
der neuen Seiten in der Welt mit jeder Karte, die 44-px-Regel der Kartenaktion, die
Fehlerwege der Aufgaben mit und ohne htmx, keine neue Abhängigkeit, keine Migration
und ein Protokoll ohne Personenbezug.
"""

from __future__ import annotations

import hashlib
import io
import logging
import re
import tomllib
from datetime import datetime
from pathlib import Path

import pytest

from accounti.models.auth import Rolle
from tests.api_hilfe import csrf
from tests.auth_hilfe import billige_hashes
from tests.test_api_bestand_design import Baum, Element, text

WURZEL = Path(__file__).resolve().parents[1]
HX = {"HX-Request": "true"}
P2_SEITEN = ("/", "/steuern/fristen", "/aufgaben", "/aufgaben/{nr}", "/freigaben")


@pytest.fixture(autouse=True)
def _billig(monkeypatch):
    billige_hashes(monkeypatch)


@pytest.fixture
def p2(tmp_path):
    """Die Welt aus ``test_api_sprache``: jede Karte der Übersicht offen, ein
    Zahlungslauf, eine USt-VA mit einer von zwei Freigaben und eine Rückfrage."""
    from tests.test_api_sprache import _p2_welt

    return _p2_welt(tmp_path)


def _main(html: str) -> str:
    return html[html.index('<main id="inhalt"') : html.index("</main>")]


def _seiten(w, nr: int) -> dict[str, str]:  # noqa: ANN001
    client = w.angemeldet("alle")
    seiten = {}
    for vorlage in P2_SEITEN:
        r = client.get(vorlage.replace("{nr}", str(nr)))
        assert r.status_code == 200, (vorlage, r.status_code)
        seiten[vorlage] = r.text
    return seiten


def _label_fuer(baum: Baum, ident: str) -> Element | None:
    for e in baum.alle("label"):
        if e.attrs.get("for") == ident and not e.versteckt and text(e):
            return e
    return None


# --- A108: Formulare ---------------------------------------------------------------


def test_formulare_mit_label_und_fehlerliste(p2):
    """A108: Kommentarfeld und Begründung im Detail einer Aufgabe, die Auswahl des
    Voranmeldungszeitraums auf ``/freigaben`` — je mit sichtbarem ``<label for>``. Ein
    Fehler ergibt 422 mit einer Fehlerliste (``role="alert"``), deren Link aufs Feld
    zeigt, und ``aria-invalid`` am Feld."""
    w, nr = p2
    seiten = _seiten(w, nr)
    erwartet = {
        "/aufgaben/{nr}": ("kommentar-text", "erledigen-text"),
        "/freigaben": ("zeitraum",),
    }
    for vorlage, felder in erwartet.items():
        baum = Baum(_main(seiten[vorlage]))
        idents = {e.attrs.get("id") for e in baum.elemente}
        for ident in felder:
            assert ident in idents, (vorlage, ident)
            assert _label_fuer(baum, ident) is not None, (vorlage, ident)
    client = w.angemeldet("alle")
    detail = Baum(seiten["/aufgaben/{nr}"])
    (version,) = {
        e.attrs["value"]
        for e in detail.alle("input")
        if e.attrs.get("name") == "version"
    }
    faelle = [
        (
            client.post(
                f"/aufgaben/{nr}/kommentieren",
                data={"csrf": csrf(client), "version": version, "text": "  "},
            ),
            "kommentar-text",
        ),
        (client.get("/freigaben?zeitraum=quatsch"), "zeitraum"),
    ]
    for r, ident in faelle:
        assert r.status_code == 422, (ident, r.status_code)
        baum = Baum(_main(r.text))
        (liste,) = [e for e in baum.elemente if "fehlerliste" in e.klassen]
        assert liste.attrs.get("role") == "alert", ident
        links = [e.attrs.get("href") for e in baum.alle("a") if liste in e.eltern]
        assert f"#{ident}" in links, (ident, links)
        (feld,) = [e for e in baum.elemente if e.attrs.get("id") == ident]
        assert feld.attrs.get("aria-invalid") == "true", ident


# --- A111: Tabellen ----------------------------------------------------------------


def test_tabellen_mit_caption_und_rollen(p2):
    """A111: Fristen, Aufgaben, Kennziffern und die Zahlungsliste des Laufs sind
    Tabellen mit ``caption`` und ausdrücklichen Rollen (``role="table"``, ``row``,
    ``columnheader``/``rowheader``, ``cell``, ``rowgroup``)."""
    w, nr = p2
    seiten = _seiten(w, nr)
    erwartet = {
        "/steuern/fristen": ["Steuerfristen"],
        "/aufgaben": ["Aufgaben"],
        "/freigaben": ["Kennziffern", "Zahlungen"],
    }
    rollen = {"tr": "row", "th": "columnheader", "td": "cell"}
    for vorlage, beschriftungen in erwartet.items():
        baum = Baum(_main(seiten[vorlage]))
        captions = {id(c.in_tag("table")): text(c) for c in baum.alle("caption")}
        tabellen = baum.alle("table")
        for wort in beschriftungen:
            assert any(wort in c for c in captions.values()), (vorlage, wort, captions)
        for t in tabellen:
            assert id(t) in captions, (vorlage, t.attrs)
            assert t.attrs.get("role") == "table", (vorlage, t.attrs)
        for e in baum.elemente:
            if e.in_tag("table") is None:
                continue
            if e.tag in rollen:
                soll = "rowheader" if e.attrs.get("scope") == "row" else rollen[e.tag]
                assert e.attrs.get("role") == soll, (vorlage, e.tag, e.attrs)
            if e.tag in ("thead", "tbody", "tfoot"):
                assert e.attrs.get("role") == "rowgroup", (vorlage, e.tag)


# --- F7: Hauptaktion schmal --------------------------------------------------------


def _rem(wert: str | None) -> float:
    treffer = re.fullmatch(r"([\d.]+)rem", wert or "")
    assert treffer, wert
    return float(treffer.group(1))


def test_hauptaktion_44px_regel():
    """F7, A21: Unter 40rem gehen Knopf **und** Navigationslink im Kartenfuß über die
    volle Breite und sind mindestens 2,75rem (44 px) hoch. Gemessen wird in Schritt 17
    (Browserprobe)."""
    from tests.design_hilfe import css, selektoren, stilregeln

    for selektor in (".karte-fuss .knopf", ".karte-fuss .karte-aktion"):
        werte: dict[str, str] = {}
        for s in stilregeln(css()):
            if any("min-width: 40rem" in m for m in s.medien) and (
                selektor in selektoren(s.regel.kopf)
            ):
                werte.update(dict(s.regel.deklarationen))
        assert werte.get("width") == "100%", (selektor, werte)
        assert _rem(werte.get("min-height")) >= 2.75, (selektor, werte)


# --- D11b: Fehlerwege der Aufgaben -------------------------------------------------


def _fehlerwege(w) -> list[tuple[str, str, str, dict[str, str], int]]:  # noqa: ANN001
    """(Person, Methode, Pfad, Formular, Status) — jeder Fehlerweg der Aufgaben."""
    from tests.test_api_aufgaben import _aufgabe

    v1 = str(_aufgabe(w, 1).version)
    v3 = str(_aufgabe(w, 3).version)
    v6 = str(_aufgabe(w, 6).version)
    return [
        ("jan", "GET", "/aufgaben/abc", {}, 404),
        ("jan", "GET", "/aufgaben/999", {}, 404),
        ("jan", "GET", "/aufgaben/99999999999999999999", {}, 404),
        ("jan", "POST", "/aufgaben/999/erledigen", {"version": "1", "text": "x"}, 404),
        ("jan", "POST", "/aufgaben/abc/zuweisen", {"version": "1"}, 404),
        ("bea", "POST", "/aufgaben/3/kommentieren", {"version": v3, "text": "x"}, 403),
        ("bea", "POST", "/aufgaben/3/erledigen", {"version": v3, "text": "x"}, 403),
        ("vera", "POST", "/aufgaben/1/erledigen", {"version": v1, "text": "x"}, 403),
        ("jan", "POST", "/aufgaben/3/zuweisen", {"version": "999"}, 409),
        ("jan", "POST", "/aufgaben/3/erledigen", {"version": "", "text": "x"}, 409),
        ("jan", "POST", "/aufgaben/6/erledigen", {"version": v6, "text": "x"}, 409),
        ("jan", "POST", "/aufgaben/6/zuweisen", {"version": v6}, 409),
        ("jan", "POST", "/aufgaben/1/erledigen", {"version": v1, "text": " "}, 422),
        ("jan", "POST", "/aufgaben/3/kommentieren", {"version": v3, "text": ""}, 422),
    ]


def test_fehlerwege_aufgaben_ohne_500(tmp_path):
    """D11b, AK48: Jeder Fehlerweg der Aufgaben-Routen (404 Nummer, 403 Rolle bzw.
    „Beleg fehlt“ ohne Buchungsrecht, 409 Version bzw. schon erledigt, 422 ohne Text)
    antwortet ohne htmx als ganze Seite im Design und mit htmx als Fragment mit
    ``role="alert"`` — nie 500, und nichts ändert sich. Ohne CSRF-Token: 403."""
    from tests.test_api_aufgaben import _personen, _welt, _zustand

    w = _personen(_welt(tmp_path / "aufgaben"))
    vorher = {nr: _zustand(w, nr) for nr in (1, 3, 6)}
    clients = {name: w.angemeldet(name) for name in ("jan", "bea", "vera")}
    for name, methode, pfad, felder, status in _fehlerwege(w):
        client = clients[name]
        for kopf in (None, HX):
            if methode == "GET":
                r = client.get(pfad, headers=kopf)
            else:
                daten = {"csrf": csrf(client), **felder}
                r = client.post(pfad, data=daten, headers=kopf, follow_redirects=False)
            fall = (name, methode, pfad, kopf is not None)
            assert r.status_code == status, (*fall, r.status_code, r.text[:300])
            if kopf is None:
                assert "<html" in r.text and '<main id="inhalt"' in r.text, fall
            else:
                assert "<html" not in r.text, fall
            assert 'role="alert"' in r.text, fall
    jan = clients["jan"]
    ohne_csrf = jan.post(
        "/aufgaben/3/kommentieren", data={"version": "1", "text": "x"}, headers=HX
    )
    assert ohne_csrf.status_code == 403 and "<html" not in ohne_csrf.text
    assert {nr: _zustand(w, nr) for nr in (1, 3, 6)} == vorher


# --- A117, A118: keine Abhängigkeit, keine Migration -------------------------------

# Stand auf main (bcbad88): Paketlisten aus ``pyproject.toml`` und die Prüfsummen der
# Browserprobe. Die Marker in ``[tool.pytest.ini_options]`` (Schritt 16) zählen nicht.
ABHAENGIGKEITEN = [
    "sqlalchemy>=2.0",
    "psycopg[binary]>=3.1",
    "alembic>=1.13",
    "pydantic>=2.5",
    "pydantic-settings>=2.1",
    "typer>=0.9",
    "rich>=13.0",
    "pyyaml>=6.0",
    "litellm>=1.0",
    "fastapi>=0.110",
    "uvicorn>=0.27",
    "jinja2>=3.1",
    "python-dateutil>=2.8",
    "pypdf>=4.0",
    "fpdf2>=2.8.9,<2.9",
    "pillow>=10,<13",
    "cryptography>=50.0.2,<51",
]
OPTIONAL = {
    "fints": ["fints==5.0.0"],
    "dev": [
        "pytest>=8.0",
        "pytest-cov>=4.1",
        "pytest-asyncio>=0.23",
        "ruff>=0.3",
        "mypy>=1.8",
        "pre-commit>=3.6",
        "types-PyYAML>=6.0",
    ],
}
BAU = {"requires": ["hatchling"], "build-backend": "hatchling.build"}
BROWSERPROBE = {
    "package.json": "8d1f81dbdefb68b67ad47e6588efed268562c21487dcc723c05554a7e8834837",
    "package-lock.json": (
        "1e870127e0662f4042381f0f986dcdd74f5ba44e8f3d539971ffc234cf686ef5"
    ),
}
ALEMBIC_KOPF = "7741b6c9930b"  # Schritt 0 (wie main)


def test_keine_neue_abhaengigkeit():
    """A117, AK60: P2 bringt keine Abhängigkeit — die Paketlisten in
    ``pyproject.toml`` (samt Versionsgrenzen) und ``package.json``/``package-lock.json``
    der Browserprobe sind die von ``main``."""
    projekt = tomllib.loads((WURZEL / "pyproject.toml").read_text(encoding="utf-8"))
    assert projekt["project"]["dependencies"] == ABHAENGIGKEITEN
    assert projekt["project"]["optional-dependencies"] == OPTIONAL
    assert projekt["build-system"] == BAU
    for name, summe in BROWSERPROBE.items():
        inhalt = (WURZEL / "scripts" / "browserprobe" / name).read_bytes()
        assert hashlib.sha256(inhalt).hexdigest() == summe, name


def test_keine_migration():
    """A118: P2 ändert kein Schema — der Alembic-Kopf ist der aus Schritt 0, und
    ``SCHEMA_STAND`` zeigt darauf."""
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    from accounti.db import SCHEMA_STAND

    skripte = ScriptDirectory.from_config(Config(str(WURZEL / "alembic.ini")))
    assert skripte.get_heads() == [ALEMBIC_KOPF]
    assert SCHEMA_STAND == ALEMBIC_KOPF


# --- A116, AK59: Protokoll ohne Personenbezug --------------------------------------

MARKER_IBAN = "DE02120300000000202051"
MARKEN = (
    MARKER_IBAN,
    "120300000000202051",
    "Empfaenger-Marke",
    "Aufgaben-Marke",
    "Kommentar-Marke",
    "Begruendung-Marke",
    "erika",
)


@pytest.fixture
def protokoll():
    from accounti.betrieb.protokoll import richte_protokoll_ein

    puffer = io.StringIO()
    wurzel = logging.getLogger()
    vorher = (wurzel.handlers[:], wurzel.level)
    richte_protokoll_ein("DEBUG", "text", puffer)
    yield puffer
    wurzel.handlers, stufe = vorher
    wurzel.setLevel(stufe)


def _form(html: str, ziel: str) -> dict[str, str]:
    """Versteckte Felder des Formulars mit ``action`` = ``ziel``."""
    baum = Baum(html)
    (form,) = [f for f in baum.alle("form") if f.attrs.get("action") == ziel]
    return {
        e.attrs["name"]: e.attrs.get("value", "")
        for e in baum.alle("input")
        if form in e.eltern and e.attrs.get("type") == "hidden" and "name" in e.attrs
    }


def test_protokoll_ohne_personenbezug_p2(tmp_path, protokoll):
    """A116, AK59: Marker in IBAN und Name eines Zahlungsempfängers, im Titel einer
    Aufgabe, in einem Kommentar und einer Begründung. Nach allen Routen von P2 (Seiten,
    Filter, Aktionen, Fehlerwege, htmx, Englisch) steht keiner im Protokoll — es nennt
    nur Methode, Route und Status."""
    from accounti.db import session_factory
    from tests.api_hilfe import Uhr, webwelt
    from tests.gesellschaft_hilfe import zahlungslauf
    from tests.uebersicht_hilfe import Welt, aufgabe
    from tests.zahlung_hilfe import STICHTAG, kreditor, posten, speichere

    w = webwelt(tmp_path, Uhr(datetime(2026, 11, 20, 9, 0)))
    w.person("erika.muster", *Rolle)
    engine, fabrik = session_factory(w.umgebung.db["a"])
    try:
        m = kreditor("Empfaenger-Marke GmbH", "79001", iban=MARKER_IBAN)
        speichere(fabrik, [m], [posten(m, "RE-M1", "250.00", faellig=STICHTAG)])
        daten = Welt(fabrik, Path(w.umgebung.config["a"]))
        nr = aufgabe(
            daten, "Aufgaben-Marke", art="rueckfrage", zustaendig="erika.muster"
        )
    finally:
        engine.dispose()
    zahlungslauf(w.umgebung, "a")
    client = w.angemeldet("erika.muster")
    gesehen = {
        pfad: client.get(pfad)
        for pfad in (
            "/",
            "/steuern/fristen",
            "/aufgaben",
            "/aufgaben?filter=an-mich",
            "/aufgaben?filter=alle&art=rueckfrage",
            f"/aufgaben/{nr}",
            "/freigaben",
            "/freigaben?zeitraum=2026-10",
            "/hilfe/uebersicht",
        )
    }
    assert all(r.status_code == 200 for r in gesehen.values()), {
        p: r.status_code for p, r in gesehen.items()
    }
    assert "Aufgaben-Marke" in gesehen["/"].text  # die Seite zeigt den Titel …
    assert "Empfaenger-Marke GmbH" in gesehen["/freigaben"].text
    for pfad in ("/", "/aufgaben", f"/aufgaben/{nr}", "/freigaben"):
        assert client.get(pfad, headers=HX).status_code == 200, pfad
        assert client.get(pfad, headers={"Accept-Language": "en"}).status_code == 200
    detail = gesehen[f"/aufgaben/{nr}"].text
    kommentar = _form(detail, f"/aufgaben/{nr}/kommentieren")
    r = client.post(
        f"/aufgaben/{nr}/kommentieren",
        data={**kommentar, "text": "Kommentar-Marke an erika.muster@galerie.example"},
        follow_redirects=False,
    )
    assert r.status_code == 303, r.text[:300]
    assert "Kommentar-Marke" in client.get(f"/aufgaben/{nr}").text
    for aktion, felder in (
        ("kommentieren", {"version": "999", "text": "Kommentar-Marke"}),  # 409
        ("erledigen", {"version": "x", "text": "Begruendung-Marke"}),  # 409
    ):
        r = client.post(
            f"/aufgaben/{nr}/{aktion}",
            data={"csrf": csrf(client), **felder},
            headers=HX,
        )
        assert r.status_code == 409, (aktion, r.status_code)
    erledigen = _form(client.get(f"/aufgaben/{nr}").text, f"/aufgaben/{nr}/erledigen")
    r = client.post(
        f"/aufgaben/{nr}/erledigen",
        data={**erledigen, "text": "Begruendung-Marke"},
        follow_redirects=False,
    )
    assert r.status_code == 303, r.text[:300]
    assert client.get("/aufgaben/Aufgaben-Marke").status_code == 404
    r = client.post(
        "/freigaben/ustva",
        data={"csrf": csrf(client), "zeitraum": "2026-10", "einmalcode": "000000"},
    )
    assert r.status_code in (403, 409, 422), r.status_code
    text_ = protokoll.getvalue()
    for marke in MARKEN:
        assert marke not in text_, marke
    assert "GET /aufgaben/{nr} 200" in text_, text_[-2000:]
    assert "POST /aufgaben/{nr}/kommentieren 303" in text_  # … das Protokoll nicht


def test_zielgroessen_der_p2_links():
    """AK55/A106 (Schritt 17, Browserprobe): Die Zahl am Ende einer Kartenzeile der
    Übersicht (``1``, ``4.489,10 €``) und der Titel-Link in der Zeilenüberschrift der
    Aufgabenliste waren 10 × 24 bzw. 19 px hoch. Sie sind mindestens 1,5rem groß, mit
    grobem Zeiger 2,75rem hoch — ebenso eine Kennzahl als Link („3“ war 27 × 40 px)."""
    from tests.design_hilfe import css, selektoren, stilregeln

    def werte(selektor: str, grob: bool) -> dict[str, str]:
        gefunden: dict[str, str] = {}
        for s in stilregeln(css()):
            medien = " ".join(s.medien)
            if grob != ("pointer: coarse" in medien) or "min-width: 40rem" in medien:
                continue
            if selektor in selektoren(s.regel.kopf):
                gefunden.update(dict(s.regel.deklarationen))
        return gefunden

    zahl = ".karte-liste > li > a:last-child"
    titel = ".tabelle th > .hauptzeile > a"
    for selektor in (zahl, titel):
        fein = werte(selektor, grob=False)
        assert _rem(fein.get("min-height")) >= 1.5, (selektor, fein)
        assert fein.get("display") == "inline-flex", (selektor, fein)
    assert _rem(werte(zahl, grob=False).get("min-width")) >= 1.5
    for selektor in (zahl, titel, "a.kennzahl-wert"):
        grob = werte(selektor, grob=True)
        assert _rem(grob.get("min-height")) >= 2.75, (selektor, grob)
    for selektor in (zahl, "a.kennzahl-wert"):  # kurze Zahlen: auch die Breite
        assert _rem(werte(selektor, grob=True).get("min-width")) >= 2.75, selektor
