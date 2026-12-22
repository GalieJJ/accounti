"""Aufgaben im Browser: ``/aufgaben`` und ``/aufgaben/{nr}`` (Spec 10c A10, AK54, AK62;
Plan P2, Schritt 11, D11, D11b, D12).

Die sieben Aufgaben aus ``tests/test_aufgaben_liste.py`` (#6 erledigt, Objekte
``beleg:a`` … ``beleg:g``), die Rollen in ``aufgaben.rollen`` der Gesellschaft a:
buchhaltung = jan und eva, steuer = eva. Die Welt steht am 20.11.2026. Gleichlauf mit
der CLI (AK62): dieselben Einträge wie ``accounti aufgaben liste --filter … --json``;
nach einer Aktion derselbe Zustand wie nach dem CLI-Befehl in einer Zwillingswelt.
"""

from __future__ import annotations

import json
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path

import click
import pytest
from typer.testing import CliRunner

from accounti.aufgaben.liste import Filter
from accounti.models.auth import Rolle
from tests.api_hilfe import Uhr, Webwelt, csrf, webwelt
from tests.auth_hilfe import billige_hashes
from tests.pg_hilfe import mit_postgresql, pg_datenbank  # noqa: F401
from tests.test_api_bestand_design import Baum, Element, text
from tests.test_aufgaben_liste import EINSTELLUNGEN, lege_an

HX = {"HX-Request": "true"}
ROLLEN = "aufgaben:\n  rollen:\n    buchhaltung: [jan, eva]\n    steuer: [eva]\n"
FILTER = [f.value for f in Filter]
# Erwartete Nummern je Filter für jan (wie tests/test_cli_aufgaben.py)
ERWARTET = {
    "an-mich": [7, 1],
    "an-meine-rolle": [2],
    "unzugewiesen": [3],
    "alle": [4, 2, 3, 7, 1, 5],
    "ueberfaellig": [4, 2],
}
PILLEN = ["An mich", "An meine Rolle", "Unzugewiesen", "Alle", "Überfällig"]
LEER = {
    "an-mich": "Keine Aufgaben an Sie.",
    "an-meine-rolle": "Keine Aufgaben an Ihre Rollen.",
    "unzugewiesen": "Keine unzugewiesenen Aufgaben.",
    "alle": "Keine offene Aufgabe.",
    "ueberfaellig": "Keine überfälligen Aufgaben.",
}


def _mit_db(w: Webwelt, funktion) -> object:  # noqa: ANN001
    from accounti.db import session_factory

    engine, fabrik = session_factory(w.umgebung.db["a"])
    try:
        with fabrik() as s:
            ergebnis = funktion(s)
            s.commit()
            return ergebnis
    finally:
        engine.dispose()


def _welt(
    pfad: Path, *, aufgaben: bool = True, db: dict[str, str] | None = None
) -> Webwelt:
    pfad.mkdir()
    w = webwelt(pfad, Uhr(datetime(2026, 11, 20, 9, 0)), db=db)
    with open(w.umgebung.config["a"], "a", encoding="utf-8") as datei:
        datei.write(ROLLEN)
    if aufgaben:
        _mit_db(w, lambda s: lege_an(s, EINSTELLUNGEN))
    return w


def _personen(w: Webwelt) -> Webwelt:
    w.person("jan", Rolle.BUCHHALTER)
    w.person("eva", Rolle.FREIGEBER)
    w.person("bea", Rolle.BETRACHTER)
    w.person("vera", Rolle.VERWALTER)
    return w


@pytest.fixture
def welt(tmp_path, monkeypatch):
    billige_hashes(monkeypatch)
    return _personen(_welt(tmp_path / "web"))


@pytest.fixture
def zwilling(tmp_path):
    """Dieselben Aufgaben ohne Benutzer — für den CLI-Befehl."""
    return _welt(tmp_path / "cli")


def _cli(w: Webwelt, monkeypatch, *args: str) -> str:  # noqa: ANN001
    from accounti.cli import app

    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    r = CliRunner().invoke(
        app,
        ["aufgaben", *args]
        + ["--db", w.umgebung.db["a"], "--config", str(w.umgebung.config["a"])],
    )
    assert r.exit_code == 0, r.output
    return click.unstyle(r.output)


def _cli_liste(w: Webwelt, monkeypatch, filter_: str, art: str | None = None):  # noqa: ANN001, ANN202
    args = ["liste", "--filter", filter_, "--stichtag", "2026-11-20", "--json"]
    if filter_ in ("an-mich", "an-meine-rolle"):
        args += ["--person", "jan"]
    if art is not None:
        args += ["--art", art]
    return json.loads(_cli(w, monkeypatch, *args))


def _zustand(w: Webwelt, nr: int) -> dict:
    """Was eine Aktion ändert — ohne Zeitpunkte und IDs."""
    from accounti.db.repo_aufgaben import lade_aufgabe, lade_kommentare

    def lesen(s) -> dict:  # noqa: ANN001
        a = lade_aufgabe(s, nr)
        return {
            "status": a.status.value,
            "quittiert_von": a.quittiert_von,
            "zustaendig": a.zustaendig,
            "rolle": a.rolle,
            "version": a.version,
            "verlauf": [
                (k.art.value, k.autor, k.text)
                for k in lade_kommentare(s, aufgabe_id=a.id)
            ],
        }

    return _mit_db(w, lesen)  # type: ignore[return-value]


def _aufgabe(w: Webwelt, nr: int):  # noqa: ANN202
    from accounti.db.repo_aufgaben import lade_aufgabe

    return _mit_db(w, lambda s: lade_aufgabe(s, nr))


def _main(html: str) -> str:
    return html[html.index('<main id="inhalt"') : html.index("</main>")]


def _seite(client, pfad: str, **kwargs) -> str:  # noqa: ANN001
    r = client.get(pfad, **kwargs)
    assert r.status_code == 200, (pfad, r.status_code, r.text)
    return r.text


def _in(e: Element, vorfahr: Element) -> bool:
    return vorfahr in e.eltern


def _nrn(html: str) -> list[int]:
    """Nummern der Zeilen in der Reihenfolge der Tabelle (Link auf das Detail)."""
    baum = Baum(html)
    koerper = baum.alle("tbody")
    if not koerper:
        return []
    (tbody,) = koerper
    return [
        int(e.attrs["href"].rsplit("/", 1)[1])
        for e in baum.alle("a")
        if _in(e, tbody) and re.fullmatch(r"/aufgaben/\d+", e.attrs.get("href", ""))
    ]


def _pillen(html: str) -> list[tuple[str, str, str, bool]]:
    """(Text, Zahl, href, aktiv) je Filterpille."""
    baum = Baum(html)
    (nav,) = [e for e in baum.alle("nav") if "filter" in e.klassen]
    ergebnis = []
    for a in [e for e in baum.alle("a") if _in(e, nav)]:
        (zahl,) = [
            e for e in baum.elemente if _in(e, a) and "filter-anzahl" in e.klassen
        ]
        ganz = text(a)
        ergebnis.append(
            (
                ganz.removesuffix(text(zahl)).strip(),
                text(zahl),
                a.attrs["href"],
                a.attrs.get("aria-current") == "page",
            )
        )
    return ergebnis


def _formulare(html: str) -> dict[str, Element]:
    """Formulare der Aktionen nach ihrem Ziel (``erledigen``, ``zuweisen`` …)."""
    baum = Baum(html)
    return {
        f.attrs["action"].rsplit("/", 1)[1]: f
        for f in baum.alle("form")
        if re.fullmatch(r"/aufgaben/\d+/\w+", f.attrs.get("action", ""))
    }


def _post(w: Webwelt, client, nr: int, aktion: str, kopf=None, **felder):  # noqa: ANN001, ANN202
    daten = {"csrf": csrf(client), "version": str(_aufgabe(w, nr).version), **felder}
    return client.post(
        f"/aufgaben/{nr}/{aktion}", data=daten, headers=kopf, follow_redirects=False
    )


def _rollen_im_403(html: str) -> list[str]:
    """Die Rollen aus „Enthalten in den Rollen: …“ der 403-Seite."""
    baum = Baum(html)
    (seite,) = [e for e in baum.elemente if "fehlerseite" in e.klassen]
    return [
        text(e)
        for e in baum.alle("span")
        if e.attrs.get("lang") == "de" and _in(e, seite)
    ]


# --- Liste -------------------------------------------------------------------------


@pytest.mark.parametrize("filter_", FILTER)
def test_ak62_filter_gleich_cli(welt, monkeypatch, filter_):
    """AK62: dieselben Aufgaben, gleich sortiert wie die CLI mit ``--filter``."""
    html = _seite(welt.angemeldet("jan"), f"/aufgaben?filter={filter_}")
    daten = _cli_liste(welt, monkeypatch, filter_)
    assert _nrn(html) == [d["nr"] for d in daten] == ERWARTET[filter_]


def test_ohne_filter_alle(welt):
    jan = welt.angemeldet("jan")
    assert _nrn(_seite(jan, "/aufgaben")) == ERWARTET["alle"]
    # ein unbekannter Filter gilt als „alle“, ohne Fehler
    assert _nrn(_seite(jan, "/aufgaben?filter=xyz")) == ERWARTET["alle"]


def test_art_filter_gleich_cli(welt, monkeypatch):
    jan = welt.angemeldet("jan")
    for filter_, art, erwartet in [
        ("alle", "beleg_fehlt", [2, 1, 5]),
        ("an-mich", "kontierung_pruefen", [7]),
        ("ueberfaellig", "kontierung_pruefen", [4]),
    ]:
        html = _seite(jan, f"/aufgaben?filter={filter_}&art={art}")
        daten = _cli_liste(welt, monkeypatch, filter_, art)
        assert _nrn(html) == [d["nr"] for d in daten] == erwartet
    baum = Baum(_seite(jan, "/aufgaben?art=beleg_fehlt"))
    (zeile,) = [e for e in baum.elemente if "meldezeile" in e.klassen]
    assert text(zeile) == "Nur Aufgaben der Art „Beleg fehlt“. Alle Arten"
    (alle_arten,) = [e for e in baum.alle("a") if _in(e, zeile)]
    assert alle_arten.attrs["href"] == "/aufgaben?filter=alle"


def test_filterpillen_mit_zahl_und_aria_current(welt):
    """A10, N7: fünf Pillen in der Reihenfolge der Spec, je mit der Zahl ihrer Liste,
    die aktive mit ``aria-current``; ``art`` bleibt in jedem Link."""
    jan = welt.angemeldet("jan")
    pillen = _pillen(_seite(jan, "/aufgaben?filter=an-mich"))
    assert [p[0] for p in pillen] == PILLEN
    assert [p[1] for p in pillen] == ["2", "1", "1", "6", "2"]
    assert [p[2] for p in pillen] == [f"/aufgaben?filter={f}" for f in FILTER]
    assert [p[3] for p in pillen] == [True, False, False, False, False]
    assert [p[3] for p in _pillen(_seite(jan, "/aufgaben"))] == [
        False,
        False,
        False,
        True,
        False,
    ]
    mit_art = _pillen(_seite(jan, "/aufgaben?filter=ueberfaellig&art=beleg_fehlt"))
    assert [p[1] for p in mit_art] == ["1", "1", "0", "3", "1"]
    assert [p[2] for p in mit_art] == [
        f"/aufgaben?filter={f}&art=beleg_fehlt" for f in FILTER
    ]
    assert [p[3] for p in mit_art] == [False, False, False, False, True]


def test_zeilen_mit_art_objekt_zustaendig_faellig_stand(welt):
    """GD 3.3: Titel als Link aufs Detail, darunter Art · Objekt; Zuständig; Fällig
    mit „überfällig“ (fehler) bzw. „heute fällig“ (warn); Stand als Pille."""
    html = _seite(welt.angemeldet("jan"), "/aufgaben")
    baum = Baum(html)
    (tbody,) = baum.alle("tbody")
    zeilen = {}
    for tr in [e for e in baum.alle("tr") if _in(e, tbody)]:
        drin = [e for e in baum.elemente if _in(e, tr)]
        (th,) = [e for e in drin if e.tag == "th"]
        assert th.attrs.get("scope") == "row"
        zellen = {e.attrs["data-label"]: e for e in drin if e.tag == "td"}
        (link,) = [e for e in drin if e.tag == "a" and _in(e, th)]
        status = {
            k: [
                sorted(x.klassen - {"status"})[0]
                for x in drin
                if "status" in x.klassen and _in(x, zelle)
            ]
            for k, zelle in zellen.items()
        }
        (haupt,) = [e for e in drin if "hauptzeile" in e.klassen]
        (neben,) = [e for e in drin if "neben" in e.klassen and _in(e, th)]
        zeilen[int(link.attrs["href"].rsplit("/", 1)[1])] = (
            (text(haupt), text(neben)),
            {k: text(v) for k, v in zellen.items()},
            status,
        )
    titel, zellen, status = zeilen[2]
    # Objekt aus beschreibe (deutsch); beleg:b gibt es in dieser Welt nicht
    assert titel == ("Aufgabe b", "Beleg fehlt · beleg:b (nicht gefunden)")
    assert zellen["Zuständig"] == "Rolle buchhaltung"
    assert zellen["Fällig"] == "18.11.2026 überfällig seit 2 Tagen"
    assert status["Fällig"] == ["status-fehler"]
    assert zellen["Stand"] == "offen" and status["Stand"] == ["status-neutral"]
    assert zeilen[3][1]["Zuständig"] == "unzugewiesen"
    assert zeilen[3][1]["Fällig"] == "20.11.2026 heute fällig"
    assert zeilen[3][2]["Fällig"] == ["status-warn"]
    assert zeilen[7][0] == ("Aufgabe g", "Kontierung prüfen · beleg:g (nicht gefunden)")
    assert zeilen[7][1]["Zuständig"] == "jan"
    assert zeilen[7][1]["Fällig"] == "25.11.2026" and zeilen[7][2]["Fällig"] == []
    assert "Aufgaben aus Prüfläufen schließt das System selbst" in html


@pytest.mark.parametrize("filter_", FILTER)
def test_leer_je_filter(tmp_path, monkeypatch, filter_):
    """AK54: ohne Treffer ein Satz je Filter und ein Link zur nächsten Aktion."""
    billige_hashes(monkeypatch)
    w = _welt(tmp_path / "leer", aufgaben=False)
    w.person("jan", Rolle.BUCHHALTER)
    html = _seite(w.angemeldet("jan"), f"/aufgaben?filter={filter_}")
    baum = Baum(html)
    (leer,) = [e for e in baum.elemente if "leer" in e.klassen]
    (satz,) = [e for e in baum.elemente if "leer-satz" in e.klassen]
    assert text(satz) == LEER[filter_]
    (link,) = [e for e in baum.alle("a") if _in(e, leer)]
    if filter_ == "alle":
        assert link.attrs["href"] == "/hilfe/aufgaben#aufgaben"
    else:
        assert (text(link), link.attrs["href"]) == (
            "Alle Aufgaben",
            "/aufgaben?filter=alle",
        )
    assert not baum.alle("table")


def test_stiller_link_freigaben_nur_mit_freigaberecht(welt):
    """LA1: Freigaben bleiben eine eigene Seite; auf ``/aufgaben`` nur ein stiller Link
    „Freigaben (n)“ — mit der Zahl der Navigation, nur mit Freigaberecht."""
    from tests.gesellschaft_hilfe import zahlungslauf

    zahlungslauf(welt.umgebung, "a")
    eva = _main(_seite(welt.angemeldet("eva"), "/aufgaben"))
    (link,) = [e for e in Baum(eva).alle("a") if e.attrs.get("href") == "/freigaben"]
    assert text(link) == "Freigaben (1)"
    for name in ("jan", "bea", "vera"):
        html = _main(_seite(welt.angemeldet(name), "/aufgaben"))
        assert 'href="/freigaben"' not in html, name
    # als Fragment ohne Zähler der Navigation: der Link ohne Zahl
    fragment = _seite(welt.angemeldet("eva"), "/aufgaben", headers=HX)
    (link,) = [
        e for e in Baum(fragment).alle("a") if e.attrs.get("href") == "/freigaben"
    ]
    assert text(link) == "Freigaben"


# --- Detail ------------------------------------------------------------------------


def test_detail_verlauf_und_formulare_nur_mit_recht(welt):
    """Kopf „Nr. · Art“, h1 Titel, Angaben, Verlauf (N9); die Formulare nur mit einem
    Recht außer Lesen (D12) — der Betrachter liest nur."""
    from accounti.aufgaben.erzeugung import kommentiere

    _mit_db(
        welt,
        lambda s: kommentiere(
            s, "Beleg liegt beim Steuerbüro", "eva", aufgabe=2, jetzt=welt.uhr.jetzt
        ),
    )
    html = _seite(welt.angemeldet("jan"), "/aufgaben/2")
    baum = Baum(_main(html))
    (h1,) = baum.alle("h1")
    assert text(h1) == "Aufgabe b"
    assert "Nr. 2 · Beleg fehlt" in [
        text(e) for e in baum.elemente if "neben" in e.klassen
    ]
    assert [text(dt) for dt in baum.alle("dt")] == [
        "Objekt",
        "Zuständig",
        "Fällig",
        "Stand",
    ]
    werte = {
        text(dt): text(dd)
        for dt, dd in zip(baum.alle("dt"), baum.alle("dd"), strict=True)
    }
    assert werte["Objekt"] == "beleg:b (nicht gefunden)"
    assert werte["Zuständig"] == "Rolle buchhaltung"
    assert werte["Fällig"] == "18.11.2026 überfällig seit 2 Tagen"
    assert werte["Stand"] == "offen"
    (ol,) = [e for e in baum.alle("ol") if "verlauf" in e.klassen]
    eintraege = [e for e in baum.alle("li") if _in(e, ol)]
    assert [sorted(e.klassen)[0] for e in eintraege] == [
        "verlauf-ereignis",  # angelegt (Fachfunktion, deutsch)
        "verlauf-kommentar",
    ]
    assert "system · Ereignis" in text(eintraege[0])
    assert "eva · Kommentar" in text(eintraege[1])
    assert "Beleg liegt beim Steuerbüro" in text(eintraege[1])
    assert "20.11.2026 09:00" in text(eintraege[1])
    formulare = _formulare(html)
    assert set(formulare) == {"erledigen", "zuweisen", "kommentieren"}
    for f in formulare.values():
        assert f.attrs["method"] == "post"
        assert f.attrs["hx-post"] == f.attrs["action"]
    # Erledigen steht im <details> „Erledigt …“ (ohne JS aufklappbar)
    assert formulare["erledigen"].in_tag("details") is not None
    # der Betrachter: Angaben und Verlauf, keine Formulare
    bea = _seite(welt.angemeldet("bea"), "/aufgaben/2")
    assert _formulare(bea) == {}
    assert "Beleg liegt beim Steuerbüro" in bea
    # schon zugewiesen: kein „Mir zuweisen“
    assert "zuweisen" not in _formulare(_seite(welt.angemeldet("jan"), "/aufgaben/7"))


def test_objektlinks_buchung_beleg_lauf_sonst_text(welt, tmp_path):
    """D11: Buchung → /pruefen/{id}, Beleg → /belege/{id}, Zahlungslauf →
    /freigaben#lauf-{nr}; andere Objekte (und IDs, die keine sind) nur als Text."""
    from accounti.aufgaben.erzeugung import melde_aufgabe
    from accounti.db.repo_zahlung import lade_lauf
    from accounti.models.aufgaben import Objekt
    from tests.gesellschaft_hilfe import zahlungslauf
    from tests.pruefen_hilfe import Queuewelt, pdf

    qw = Queuewelt(welt, tmp_path)
    buchung = qw.buchung()
    beleg = qw.beleg(pdf())
    zahlungslauf(welt.umgebung, "a")
    lauf_id = _mit_db(welt, lambda s: str(lade_lauf(s, 1).id))
    objekte = [
        Objekt("buchung", str(buchung.id)),
        Objekt("beleg", str(beleg.id)),
        Objekt("zahlungslauf", str(lauf_id)),
        Objekt("kontakt", "70001"),
    ]

    def anlegen(s) -> list[int]:  # noqa: ANN001
        return [
            melde_aufgabe(s, "rueckfrage", o, f"Frage {i}").aufgabe.nr
            for i, o in enumerate(objekte)
        ]

    nrn = _mit_db(welt, anlegen)
    jan = welt.angemeldet("jan")

    def objekt(nr: int) -> tuple[str | None, str]:
        """(Link, Text) der Angabe „Objekt“."""
        baum = Baum(_main(_seite(jan, f"/aufgaben/{nr}")))
        (dd,) = [e for e in baum.alle("dd") if text(e.eltern[-1]).startswith("Objekt")]
        links = [e.attrs["href"] for e in baum.alle("a") if _in(e, dd)]
        assert len(links) <= 1
        return (links[0] if links else None), text(dd)

    assert objekt(nrn[0])[0] == f"/pruefen/{buchung.id}"
    assert objekt(nrn[1])[0] == f"/belege/{beleg.id}"
    assert objekt(nrn[2])[0] == "/freigaben#lauf-1"
    link, beschreibung = objekt(nrn[3])
    assert link is None and beschreibung.startswith("Kontakt Alpha Papier GmbH (70001)")
    assert objekt(1) == (None, "beleg:a (nicht gefunden)")  # keine Beleg-ID: Text


def test_nr_nicht_ascii_oder_zu_gross_404(welt):
    """T8, D11b: Nummer nur aus ASCII-Ziffern in der Größe einer Datenbank-Ganzzahl —
    sonst 404, nie 500; ein ID-Präfix nimmt die Route nicht (bleibt der CLI)."""
    jan = welt.angemeldet("jan")
    praefix = str(_aufgabe(welt, 1).id)[:13]  # mit „-“
    token = csrf(jan)
    # 2147483648: größer als die Spalte aufgaben.nr (32 Bit) — PostgreSQL gäbe 500
    # (Gesamtprüfung SI-4)
    zu_gross = ("99999999999999999999", "2147483648")
    for nr in ("abc", "２", *zu_gross, "0", "999", praefix):
        assert jan.get(f"/aufgaben/{nr}").status_code == 404, nr
        for aktion in ("erledigen", "zuweisen", "kommentieren"):
            r = jan.post(
                f"/aufgaben/{nr}/{aktion}",
                data={"csrf": token, "version": "1", "text": "x"},
                follow_redirects=False,
            )
            assert r.status_code == 404, (nr, aktion, r.status_code)


# --- Aktionen ----------------------------------------------------------------------


def test_ascii_zahl_hoechstens_32_bit():
    """Gesamtprüfung SI-4: Die Nummernspalten sind INTEGER (32 Bit); was nicht passt,
    ist keine Nummer."""
    from accounti.api.seiten.pruefen import ascii_zahl

    assert ascii_zahl("2147483647") == 2147483647
    assert ascii_zahl("0002147483647") == 2147483647
    for wert in ("2147483648", "3000000000", "999999999999999999", "9" * 5000):
        assert ascii_zahl(wert) is None, wert[:20]


def test_ak62_erledigen_wie_cli(welt, zwilling, monkeypatch):
    """AK62: nach dem Browser derselbe Zustand wie nach ``aufgaben erledigen 7 --text …
    --von jan``: Status, quittiert von, Kommentar und Ereignis im Verlauf."""
    r = _post(welt, welt.angemeldet("jan"), 7, "erledigen", text="Konto 4930 passt")
    assert r.status_code == 303
    assert r.headers["location"] == "/aufgaben/7?erledigt=erledigt"
    _cli(
        zwilling,
        monkeypatch,
        "erledigen",
        "7",
        "--text",
        "Konto 4930 passt",
        "--von",
        "jan",
    )
    browser = _zustand(welt, 7)
    assert browser == _zustand(zwilling, 7)
    assert browser["status"] == "erledigt" and browser["quittiert_von"] == "jan"
    assert browser["verlauf"][1:] == [
        ("kommentar", "jan", "Konto 4930 passt"),
        ("ereignis", "jan", "erledigt von jan"),
    ]
    # die Uhr der Anwendung, nicht die des Rechners
    assert _aufgabe(welt, 7).erledigt_am.date() == date(2026, 11, 20)
    seite = _seite(welt.angemeldet("jan"), "/aufgaben/7?erledigt=erledigt")
    assert "Aufgabe abgeschlossen." in seite
    assert set(_formulare(seite)) == {"kommentieren"}


def test_ak62_mir_zuweisen_wie_cli(welt, zwilling, monkeypatch):
    r = _post(welt, welt.angemeldet("jan"), 3, "zuweisen")
    assert r.status_code == 303
    assert r.headers["location"] == "/aufgaben/3?erledigt=zugewiesen"
    _cli(zwilling, monkeypatch, "zuweisen", "3", "--an", "jan", "--von", "jan")
    assert _zustand(welt, 3) == _zustand(zwilling, 3)
    assert _zustand(welt, 3)["zustaendig"] == "jan"


def test_ak62_kommentieren_wie_cli(welt, zwilling, monkeypatch):
    r = _post(
        welt, welt.angemeldet("jan"), 2, "kommentieren", text="  Beleg kommt per Post "
    )
    assert r.status_code == 303
    assert r.headers["location"] == "/aufgaben/2?erledigt=kommentiert"
    _cli(
        zwilling,
        monkeypatch,
        "kommentieren",
        "2",
        "--text",
        "  Beleg kommt per Post ",
        "--von",
        "jan",
    )
    assert _zustand(welt, 2) == _zustand(zwilling, 2)
    assert _zustand(welt, 2)["verlauf"][1:] == [
        ("kommentar", "jan", "Beleg kommt per Post")
    ]


def test_ak62_ohne_recht_403(welt):
    """AK62, AK48: der Betrachter liest, jede Aktion ergibt 403 mit den Rollen, die
    sie erlauben; nichts ändert sich."""
    bea = welt.angemeldet("bea")
    vorher = _zustand(welt, 3)
    for aktion in ("erledigen", "zuweisen", "kommentieren"):
        r = _post(welt, bea, 3, aktion, text="Darf ich?")
        assert r.status_code == 403, aktion
        assert "Keine Berechtigung" in r.text
        assert _rollen_im_403(r.text) == ["buchhalter", "freigeber", "verwalter"]
    assert _zustand(welt, 3) == vorher
    # 403 vor der Prüfung der Nummer (D11b)
    r = bea.post(
        "/aufgaben/abc/erledigen", data={"csrf": csrf(bea)}, follow_redirects=False
    )
    assert r.status_code == 403


def test_veraltete_version_409_ohne_aenderung(welt):
    """D11b: ``version`` aus dem Formular weicht ab oder fehlt → 409 „Inzwischen
    geändert“, ohne Schreiben."""
    from accounti.aufgaben.erzeugung import weise_zu

    jan = welt.angemeldet("jan")
    alt = _aufgabe(welt, 3).version
    _mit_db(welt, lambda s: weise_zu(s, 3, an="eva", von="eva"))
    vorher = _zustand(welt, 3)
    for aktion in ("erledigen", "zuweisen", "kommentieren"):
        for version in (str(alt), "", "x"):
            r = jan.post(
                f"/aufgaben/3/{aktion}",
                data={"csrf": csrf(jan), "version": version, "text": "Erledigt"},
                follow_redirects=False,
            )
            assert r.status_code == 409, (aktion, version)
            (h1,) = Baum(r.text).alle("h1")
            assert text(h1) == "Inzwischen geändert"
            assert "Aufgabe Nr. 3 wurde seit der Anzeige geändert" in r.text
    assert _zustand(welt, 3) == vorher


@pytest.mark.parametrize("aktion", ["zuweisen", "erledigen"])
def test_aenderung_zwischen_pruefung_und_schreiben_409(welt, monkeypatch, aktion):
    """Gesamtprüfung SI-1 (D11b): Ändert jemand die Aufgabe, nachdem die Seite die
    Version geprüft hat, aber vor dem Schreiben, gibt es 409 — die fremde Zuweisung
    bleibt stehen. Vorher galt sie als gesehen und wurde still überschrieben."""
    from accounti.api.seiten import aufgaben as modul
    from accounti.aufgaben.erzeugung import weise_zu

    original = modul._pruefe_aktiv

    def dazwischen(aufgabe) -> None:  # noqa: ANN001
        original(aufgabe)
        _mit_db(welt, lambda s: weise_zu(s, aufgabe.nr, an="eva", von="eva"))

    jan = welt.angemeldet("jan")
    version = _aufgabe(welt, 3).version
    monkeypatch.setattr(modul, "_pruefe_aktiv", dazwischen)
    r = _post(welt, jan, 3, aktion, text="Kontoführungsgebühr")
    assert r.status_code == 409, r.status_code
    (h1,) = Baum(r.text).alle("h1")
    assert text(h1) == "Inzwischen geändert"
    danach = _zustand(welt, 3)
    assert (danach["status"], danach["zustaendig"]) == ("offen", "eva")
    assert danach["version"] == version + 1
    assert "jan" not in {autor for _, autor, _ in danach["verlauf"]}


def test_nul_im_formular_400_ohne_schreiben(welt):
    """Gesamtprüfung SI-4: Ein NUL-Zeichen lehnt PostgreSQL ab (500), SQLite speicherte
    es — jedes Formular weist es mit 400 ab."""
    jan = welt.angemeldet("jan")
    vorher = _zustand(welt, 3)
    for felder in ({"text": "a\x00b"}, {"text": "ab", "x\x00": "1"}):
        for aktion in ("kommentieren", "erledigen"):
            r = _post(welt, jan, 3, aktion, **felder)
            assert r.status_code == 400, (aktion, felder, r.status_code)
            assert "Formular nicht lesbar" in r.text
    assert _zustand(welt, 3) == vorher


def test_begruendung_fehlt_422_mit_fehlerliste(welt):
    """A108: „Beleg fehlt“ nur mit Begründung — ohne sie 422 mit Fehlerliste (Link
    aufs Feld), am Feld ``aria-invalid``; das Formular steht offen, nichts ändert
    sich."""
    jan = welt.angemeldet("jan")
    vorher = _zustand(welt, 1)
    r = _post(welt, jan, 1, "erledigen", text="   ")
    assert r.status_code == 422
    baum = Baum(r.text)
    (liste,) = [e for e in baum.elemente if "fehlerliste" in e.klassen]
    assert liste.attrs.get("role") == "alert"
    links = [e.attrs["href"] for e in baum.alle("a") if _in(e, liste)]
    assert links == ["#erledigen-text"]
    (feld,) = [e for e in baum.elemente if e.attrs.get("id") == "erledigen-text"]
    assert feld.attrs.get("aria-invalid") == "true"
    assert "erledigen-text-fehler" in feld.attrs.get("aria-describedby", "").split()
    details = feld.in_tag("details")
    assert details is not None and "open" in details.attrs
    assert _zustand(welt, 1) == vorher
    # mit htmx: nur der Inhalt, ebenfalls 422
    r = _post(welt, jan, 1, "erledigen", kopf=HX, text="")
    assert r.status_code == 422 and "<html" not in r.text
    assert "fehlerliste" in r.text
    # mit Begründung erledigt
    r = _post(welt, jan, 1, "erledigen", text="Kontoführung, belegfrei")
    assert r.status_code == 303
    assert _zustand(welt, 1)["status"] == "erledigt"


def test_leerer_kommentar_422(welt):
    jan = welt.angemeldet("jan")
    vorher = _zustand(welt, 3)
    r = _post(welt, jan, 3, "kommentieren", text=" \n ")
    assert r.status_code == 422
    baum = Baum(r.text)
    (liste,) = [e for e in baum.elemente if "fehlerliste" in e.klassen]
    assert [e.attrs["href"] for e in baum.alle("a") if _in(e, liste)] == [
        "#kommentar-text"
    ]
    (feld,) = [e for e in baum.elemente if e.attrs.get("id") == "kommentar-text"]
    assert feld.attrs.get("aria-invalid") == "true"
    assert _zustand(welt, 3) == vorher


def test_schon_erledigt_409(welt):
    """D11b: eine erledigte Aufgabe (Nr. 6) erledigt und weist niemand mehr zu — 409
    mit dem Stand; das Detail zeigt nur noch den Kommentar."""
    jan = welt.angemeldet("jan")
    vorher = _zustand(welt, 6)
    for aktion in ("erledigen", "zuweisen"):
        r = _post(welt, jan, 6, aktion, text="noch einmal")
        assert r.status_code == 409, aktion
        assert "Aufgabe Nr. 6 ist schon erledigt." in r.text
    assert _zustand(welt, 6) == vorher
    seite = _seite(jan, "/aufgaben/6")
    assert set(_formulare(seite)) == {"kommentieren"}
    werte = {
        text(dt): text(dd)
        for dt, dd in zip(
            Baum(_main(seite)).alle("dt"), Baum(_main(seite)).alle("dd"), strict=True
        )
    }
    assert werte["Stand"] == "erledigt"
    assert werte["Fällig"] == "01.11.2026"  # erledigt: nicht mehr überfällig


def test_beleg_fehlt_erledigen_nur_mit_buchen(welt):
    """D12, T18: „Beleg fehlt“ erledigen ist eine Buchungsentscheidung — nur mit
    ``buchen`` oder ``buchung_freigeben``. Der Verwalter bekommt 403 mit den Rollen
    und sieht das Formular nicht; Kommentieren und Zuweisen darf er."""
    vera = welt.angemeldet("vera")
    vorher = _zustand(welt, 2)
    assert set(_formulare(_seite(vera, "/aufgaben/2"))) == {"zuweisen", "kommentieren"}
    r = _post(welt, vera, 2, "erledigen", text="belegfrei")
    assert r.status_code == 403
    assert _rollen_im_403(r.text) == ["buchhalter", "freigeber"]
    assert _zustand(welt, 2) == vorher
    # eine andere Art erledigt auch der Verwalter
    assert _post(welt, vera, 3, "erledigen").status_code == 303
    # Buchhalter und Freigeber (buchung_freigeben) dürfen
    assert "erledigen" in _formulare(_seite(welt.angemeldet("eva"), "/aufgaben/2"))
    r = _post(welt, welt.angemeldet("eva"), 2, "erledigen", text="belegfrei")
    assert r.status_code == 303
    r = _post(welt, welt.angemeldet("jan"), 5, "erledigen", text="belegfrei")
    assert r.status_code == 303


def test_mir_zuweisen_ignoriert_fremdes_an(welt):
    """T18: „Mir zuweisen“ nimmt die angemeldete Person — ein mitgeschicktes ``an``
    zählt nicht."""
    r = _post(welt, welt.angemeldet("jan"), 3, "zuweisen", an="chefin", rolle="x")
    assert r.status_code == 303
    zustand = _zustand(welt, 3)
    assert (zustand["zustaendig"], zustand["rolle"]) == ("jan", None)


def test_htmx_fragment_und_ohne_js_303(welt):
    """A115: GET mit ``HX-Request`` nur der Inhalt; eine Aktion mit htmx gibt das
    Detail als Fragment mit Meldung zurück, ohne htmx 303 auf das Detail."""
    jan = welt.angemeldet("jan")
    for pfad in ("/aufgaben", "/aufgaben?filter=an-mich", "/aufgaben/2"):
        fragment = _seite(jan, pfad, headers=HX)
        assert "<html" not in fragment and "<main" not in fragment, pfad
    r = _post(welt, jan, 2, "kommentieren", kopf=HX, text="Mit htmx")
    assert r.status_code == 200
    assert "<html" not in r.text
    baum = Baum(r.text)
    (huelle,) = [e for e in baum.elemente if e.attrs.get("id") == "aufgabe"]
    assert huelle.eltern == ()  # ersetzt sich selbst (hx-swap outerHTML)
    (meldung,) = [e for e in baum.elemente if "hinweis-ok" in e.klassen]
    assert meldung.attrs.get("role") == "status"
    assert "Kommentar gespeichert." in text(meldung)
    assert "Mit htmx" in r.text
    for f in _formulare(r.text).values():
        assert f.attrs["hx-target"] == "#aufgabe"
        assert f.attrs["hx-swap"] == "outerHTML"
    # ohne htmx: 303 und die Meldung auf der Seite
    r = _post(welt, jan, 2, "kommentieren", text="Ohne htmx")
    assert r.status_code == 303
    seite = _seite(jan, r.headers["location"])
    assert "Kommentar gespeichert." in seite and "Ohne htmx" in seite
    # ein unbekannter Wert von ?erledigt= zeigt nichts
    assert "hinweis-ok" not in _seite(jan, "/aufgaben/2?erledigt=xyz")
    # ein Konflikt mit htmx: Fragment mit role="alert"
    r = jan.post(
        "/aufgaben/2/zuweisen",
        data={"csrf": csrf(jan), "version": str(_aufgabe(welt, 2).version + 1)},
        headers=HX,
        follow_redirects=False,
    )
    assert r.status_code == 409 and "<html" not in r.text
    assert 'role="alert"' in r.text


def test_englisch_ohne_deutsche_texte_der_oberflaeche(welt):
    """Die Texte der Seite kommen aus dem Katalog; Titel, Objekte und Ereignisse der
    Fachfunktionen bleiben deutsch (Grenze wie ``beschreibe``)."""
    en = {"Accept-Language": "en"}
    jan = welt.angemeldet("jan")
    liste = _main(_seite(jan, "/aufgaben?filter=an-mich", headers=en))
    for deutsch in (
        "An mich",
        "Zuständig",
        "Fällig",
        "Kontierung prüfen",
        "Beleg fehlt",
    ):
        assert deutsch not in liste, deutsch
    detail = _main(_seite(jan, "/aufgaben/2", headers=en))
    for deutsch in ("Zuständig", "Erledigt …", "Mir zuweisen", "Kommentieren"):
        assert deutsch not in detail, deutsch


# --- PostgreSQL (Gesamtprüfung SI-5) ------------------------------------------------


@pytest.fixture
def pg_welt(tmp_path, monkeypatch, pg_datenbank):  # noqa: F811
    """Wie ``welt``, die Gesellschaft a liegt auf PostgreSQL."""
    billige_hashes(monkeypatch)
    return _personen(_welt(tmp_path / "pg", db={"a": pg_datenbank()}))


@mit_postgresql
def test_posts_unter_postgresql(pg_welt):
    """D11b: Liste, Erledigen, Zuweisen und Kommentieren wie unter SQLite; eine
    veraltete Version ist 409. Was die Spalten nicht fassen, scheitert vor der
    Datenbank (SI-4): Nummern über 32 Bit 404, NUL im Formular 400 — nicht 500."""
    jan = pg_welt.angemeldet("jan")
    for filter_, nummern in ERWARTET.items():
        assert _nrn(_seite(jan, f"/aufgaben?filter={filter_}")) == nummern, filter_
    alt = str(_aufgabe(pg_welt, 3).version)
    assert _post(pg_welt, jan, 3, "zuweisen").status_code == 303
    assert _post(pg_welt, jan, 3, "kommentieren", text="Rückfrage").status_code == 303
    r = _post(pg_welt, jan, 3, "erledigen", text="passt", version=alt)
    assert r.status_code == 409
    assert _zustand(pg_welt, 3)["status"] == "offen"
    assert _post(pg_welt, jan, 3, "erledigen", text="passt").status_code == 303
    danach = _zustand(pg_welt, 3)
    assert (danach["status"], danach["zustaendig"]) == ("erledigt", "jan")
    assert ("kommentar", "jan", "Rückfrage") in danach["verlauf"]

    vorher = _zustand(pg_welt, 7)
    for nr in ("2147483648", "3000000000", "99999999999999999999"):
        assert jan.get(f"/aufgaben/{nr}").status_code == 404, nr
        r = jan.post(
            f"/aufgaben/{nr}/kommentieren",
            data={"csrf": csrf(jan), "version": "1", "text": "x"},
        )
        assert r.status_code == 404, nr
    for aktion in ("kommentieren", "erledigen"):
        r = _post(pg_welt, jan, 7, aktion, text="a\x00b")
        assert r.status_code == 400, aktion
    assert _zustand(pg_welt, 7) == vorher


@mit_postgresql
@pytest.mark.parametrize("schreiben", ["zugleich", "nacheinander"])
def test_gleichzeitige_zuweisung_unter_postgresql(pg_welt, monkeypatch, schreiben):
    """SI-1: Zwei Personen weisen sich dieselbe Aufgabe zugleich zu — beide haben
    denselben Stand geprüft, genau eine Zuweisung gelingt, die andere ist 409; auch
    wenn die zweite erst schreibt, nachdem die erste fertig ist."""
    from accounti.api.seiten import aufgaben as modul

    original = modul._pruefe_aktiv
    beide, fertig = threading.Barrier(2), threading.Event()

    def geprueft(aufgabe) -> None:  # noqa: ANN001
        original(aufgabe)
        if beide.wait(10) and schreiben == "nacheinander":
            fertig.wait(10)

    clients = {name: pg_welt.angemeldet(name) for name in ("jan", "eva")}
    version = str(_aufgabe(pg_welt, 3).version)
    daten = {n: {"csrf": csrf(c), "version": version} for n, c in clients.items()}
    monkeypatch.setattr(modul, "_pruefe_aktiv", geprueft)

    def zuweisen(name: str) -> int:
        r = clients[name].post(
            "/aufgaben/3/zuweisen", data=daten[name], follow_redirects=False
        )
        fertig.set()
        return r.status_code

    with ThreadPoolExecutor(2) as pool:
        stati = dict(zip(clients, pool.map(zuweisen, clients), strict=True))
    assert sorted(stati.values()) == [303, 409], stati
    (sieger,) = [n for n, status in stati.items() if status == 303]
    danach = _zustand(pg_welt, 3)
    assert danach["zustaendig"] == sieger
    assert danach["version"] == int(version) + 1
