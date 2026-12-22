"""Fristenliste ``/steuern/fristen`` (Spec 10c A120, AK46, AK54, AK64; Plan P2,
Schritt 10).

Die Welt steht am 01.12.2026; der Elster-Abschnitt liegt als Version in der Datenbank
der Gesellschaft: 2026 monatlich mit Dauerfristverlängerung, 2027 vierteljährlich ohne.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime

import click
import pytest
from typer.testing import CliRunner

from accounti.i18n import MONATE
from accounti.models.auth import Rolle
from tests.api_hilfe import Uhr, webwelt
from tests.auth_hilfe import billige_hashes
from tests.test_api_bestand_design import Baum, Element, text

EN = {"Accept-Language": "en"}
ELSTER = {
    "voranmeldungszeitraum": {"2026": "monat", "2027": "quartal"},
    "dauerfristverlaengerung": {"2026": True, "2027": False},
}
ART = {
    "UStVA": "Umsatzsteuer-Voranmeldung",
    "Sondervorauszahlung": "Dauerfristverlängerung/Sondervorauszahlung",
    "ZM": "Zusammenfassende Meldung",
    "OSS": "OSS-Steuererklärung",
}
STAND = {
    "offen": "offen",
    "vorbereitet": "vorbereitet",
    "eine_von_zwei": "1 von 2 Freigaben",
    "freigegeben": "freigegeben",
    "uebermittelt": "übermittelt",
    "im_portal": "Abgabe im BZSt-Portal",
}
MELDEZEILE = (
    "Umsatzsteuer-Voranmeldung noch nie über accounti freigegeben — Stand und "
    "‚überfällig‘ erscheinen ab der ersten Freigabe (Freigaben › Anderer Zeitraum … "
    "oder accounti ustva freigeben)."
)


@pytest.fixture
def welt(tmp_path, monkeypatch):
    billige_hashes(monkeypatch)
    w = webwelt(tmp_path, Uhr(datetime(2026, 12, 1, 9, 0)))
    w.person("bea", Rolle.BETRACHTER)
    w.person("fritz", Rolle.FREIGEBER)
    _version(w, ELSTER)
    return w


def _mit_db(welt, funktion) -> None:  # noqa: ANN001
    from accounti.db import session_factory

    engine, fabrik = session_factory(welt.umgebung.db["a"])
    try:
        with fabrik() as s:
            funktion(s)
            s.commit()
    finally:
        engine.dispose()


def _version(welt, daten: dict) -> None:  # noqa: ANN001
    from accounti.db.repo_einstellungen import fuege_version_an

    _mit_db(
        welt,
        lambda s: fuege_version_an(
            s, "elster", daten, person="erika", grund="Probe", quelle="cli"
        ),
    )


def _gemeldet_bis(zeitraum: str):  # noqa: ANN202
    """Meldeweg über accounti ab ``zeitraum`` (Untergrenze), dort übermittelt."""
    from tests.meldestand_hilfe import frei, gemeldet

    return lambda s: gemeldet(s, zeitraum, frei(s, zeitraum, "anna"))


@dataclass
class Zeile:
    art: str
    zeitraum: str
    datum: str  # ISO aus <time datetime>
    datum_text: str
    datum_neben: str
    resttage: str
    stand: str  # Wort der ersten Status-Pille
    stand_zelle: Element
    resttage_status: list[str]  # Arten der Pillen in „Resttage“
    stand_status: list[str]


def _in(e: Element, vorfahr: Element) -> bool:
    return vorfahr in e.eltern


def _zeilen(html: str) -> list[Zeile]:
    baum = Baum(html)
    (tbody,) = baum.alle("tbody")
    zeilen = []
    for tr in [e for e in baum.alle("tr") if _in(e, tbody)]:
        drin = [e for e in baum.elemente if _in(e, tr)]
        (th,) = [e for e in drin if e.tag == "th"]
        assert th.attrs.get("scope") == "row", th.attrs
        zellen = {e.attrs["data-label"]: e for e in drin if e.tag == "td"}
        haupt = [e for e in drin if "hauptzeile" in e.klassen and _in(e, th)]
        neben = [e for e in drin if "neben" in e.klassen and _in(e, th)]
        (zeit,) = [e for e in drin if e.tag == "time" and _in(e, zellen["Datum"])]
        datum_neben = [
            e for e in drin if "neben" in e.klassen and _in(e, zellen["Datum"])
        ]
        status = [e for e in drin if "status" in e.klassen and _in(e, zellen["Stand"])]
        pillen = [
            k
            for e in drin
            if "status" in e.klassen and _in(e, zellen["Resttage"])
            for k in sorted(e.klassen - {"status"})
        ]
        zeilen.append(
            Zeile(
                art=text(haupt[0]),
                zeitraum=text(neben[0]),
                datum=zeit.attrs["datetime"],
                datum_text=text(zeit),
                datum_neben=text(datum_neben[0]) if datum_neben else "",
                resttage=text(zellen["Resttage"]),
                stand=text(status[0]),
                stand_zelle=zellen["Stand"],
                resttage_status=pillen,
                stand_status=[
                    k for e in status for k in sorted(e.klassen - {"status"})
                ],
            )
        )
    return zeilen


def _zeitraum(wert: str) -> str:
    if "-Q" in wert:
        jahr, quartal = wert.split("-Q")
        return f"{quartal}. Quartal {jahr}"
    if "-" in wert:
        jahr, monat = wert.split("-")
        return f"{MONATE[int(monat) - 1]} {jahr}"
    return wert


def _cli(welt, monkeypatch) -> list[dict]:  # noqa: ANN001
    from accounti.cli import app

    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    r = CliRunner().invoke(
        app,
        ["fristen", "--monate", "12", "--ab", "2026-12-01", "--json"]
        + ["--db", welt.umgebung.db["a"], "--config", str(welt.umgebung.config["a"])],
    )
    assert r.exit_code == 0, r.output
    return json.loads(click.unstyle(r.output))


def _seite(client, **kwargs) -> str:  # noqa: ANN001
    r = client.get("/steuern/fristen", **kwargs)
    assert r.status_code == 200, r.text
    return r.text


def _main(html: str) -> str:
    return html[html.index('<main id="inhalt"') : html.index("</main>")]


def test_ak64_seite_gleich_cli(welt, monkeypatch):
    """AK64: dieselben Einträge wie ``accounti fristen --monate 12 --ab … --json`` —
    Art, Zeitraum, Datum und Stand; Dezember 2026 mit Dauerfrist am 10.02.2027, das
    1. Quartal 2027 ohne am 12.04.2027 (10.04. ist ein Samstag)."""
    _mit_db(welt, _gemeldet_bis("2026-08"))
    zeilen = _zeilen(_seite(welt.angemeldet("fritz")))
    daten = _cli(welt, monkeypatch)
    assert len(daten) >= 5
    assert [(z.art, z.zeitraum, z.datum, z.stand) for z in zeilen] == [
        (ART[d["art"]], _zeitraum(d["zeitraum"]), d["faellig_am"], STAND[d["stand"]])
        for d in daten
    ]
    nach_zeitraum = {z.zeitraum: z for z in zeilen}
    assert nach_zeitraum["Dezember 2026"].datum_text == "10.02.2027"
    assert nach_zeitraum["1. Quartal 2027"].datum_text == "12.04.2027"
    for z in zeilen:  # Datum im deutschen Format, ISO nur im Attribut
        assert z.datum_text == datetime.fromisoformat(z.datum).strftime("%d.%m.%Y")


def test_vorbereitet_und_eine_von_zwei_verlinken_freigaben(welt):
    """A120, A125: „vorbereitet“ und „1 von 2 Freigaben“ führen auf die Freigabe in
    ``/freigaben``; die erste Person steht daneben."""
    from tests.meldestand_hilfe import frei

    _version(welt, {**ELSTER, "vier_augen": True})
    _mit_db(welt, _gemeldet_bis("2026-08"))
    _mit_db(welt, lambda s: frei(s, "2026-10", "anna", vermerk=True))
    zeilen = {z.zeitraum: z for z in _zeilen(_seite(welt.angemeldet("fritz")))}
    september, oktober = zeilen["September 2026"], zeilen["Oktober 2026"]
    assert september.stand == "vorbereitet"
    assert oktober.stand == "1 von 2 Freigaben"
    assert "freigegeben von anna" in text(oktober.stand_zelle)
    html = _seite(welt.angemeldet("fritz"))
    for zeitraum in ("2026-09", "2026-10"):
        ziel = f"/freigaben#ustva-{zeitraum}"
        assert f'<a href="{ziel}"><span class="status status-info">' in html, ziel
    # der laufende Monat ist offen: kein Link
    assert zeilen["Dezember 2026"].stand == "offen"
    assert 'href="/freigaben#ustva-2026-12"' not in html


def test_ohne_meldeweg_meldezeile_und_neutral(welt):
    """D6b, F3: ohne Freigabe oder echte Übermittlung steht über der Tabelle die
    Meldezeile; alle Fristen sind künftig und neutral (offen, ohne „überfällig“)."""
    html = _seite(welt.angemeldet("bea"))
    main = _main(html)
    assert MELDEZEILE in main
    assert 'class="meldezeile meldezeile-info"' in main
    assert main.index(MELDEZEILE) < main.index("<table")
    zeilen = _zeilen(html)
    assert zeilen and {z.stand for z in zeilen} == {"offen"}
    assert not any("überfällig" in z.resttage for z in zeilen)
    assert "status-fehler" not in main
    assert all(z.stand_status == ["status-neutral"] for z in zeilen)
    assert all(z.resttage_status == [] for z in zeilen)
    # mit Meldeweg keine Meldezeile mehr
    _mit_db(welt, _gemeldet_bis("2026-08"))
    assert MELDEZEILE not in _seite(welt.angemeldet("bea"))


def test_englisch_ohne_deutsche_fristart(welt):
    """F19: Fristarten und Wochentage auf Englisch (``FRISTART_TEXT``), Zeiträume über
    den Filter ``zeitraum``."""
    _version(welt, {**ELSTER, "zm_zeitraum": "quartal"})
    html = _main(_seite(welt.angemeldet("bea"), headers=EN))
    assert "<table" in html
    for deutsch in (
        "Zusammenfassende",
        "Umsatzsteuer-Voranmeldung",
        "Samstag",
        "Sonntag",
        "Quartal",
        "Dezember",
        "gesetzlich",
        "Fristen",
    ):
        assert deutsch not in html, deutsch
    assert "EC sales list" in html and "Saturday" in html and "Q1 2027" in html
    assert "December 2026" in html


def test_verschiebung_mit_grund(welt):
    """Fällt das Fristende auf Samstag, Sonntag oder einen Feiertag: „gesetzlich
    {Datum} · {Grund}“ unter dem Datum."""
    zeilen = {z.zeitraum: z for z in _zeilen(_seite(welt.angemeldet("bea")))}
    assert zeilen["1. Quartal 2027"].datum_neben == "gesetzlich 10.04. · Samstag"
    assert zeilen["Dezember 2026"].datum_neben == ""  # 10.02.2027 ist ein Mittwoch
    assert zeilen["November 2026"].datum_neben == "gesetzlich 10.01. · Sonntag"


def test_ueberfaellig_oben_mit_wort_und_status_fehler(welt):
    """A13/A14, D3: überfällig zuerst, mit dem Wort und der Pille „fehler“; die
    übrigen ohne Pille in der Spalte Resttage."""
    _mit_db(welt, _gemeldet_bis("2026-08"))
    zeilen = _zeilen(_seite(welt.angemeldet("bea")))
    erste = zeilen[0]
    assert erste.zeitraum == "September 2026"  # fällig 10.11.2026
    assert erste.resttage == "überfällig seit 21 Tagen"
    assert erste.resttage_status == ["status-fehler"]
    assert zeilen[1].zeitraum == "Oktober 2026"  # fällig 10.12.2026
    assert zeilen[1].resttage == "in 9 Tagen"
    assert all(z.resttage_status == [] for z in zeilen[1:])


def test_heute_faellig_warn(tmp_path, monkeypatch):
    """D3: heute fällig ist ``warn`` mit dem Wort „heute fällig“."""
    billige_hashes(monkeypatch)
    w = webwelt(tmp_path, Uhr(datetime(2026, 12, 10, 9, 0)))
    w.person("bea", Rolle.BETRACHTER)
    _version(w, ELSTER)
    _mit_db(w, _gemeldet_bis("2026-08"))
    zeilen = {z.zeitraum: z for z in _zeilen(_seite(w.angemeldet("bea")))}
    oktober = zeilen["Oktober 2026"]
    assert oktober.resttage == "heute fällig"
    assert oktober.resttage_status == ["status-warn"]


def test_leer_ein_satz_und_ein_link(welt, monkeypatch):
    """AK54: ohne Fristen ein Satz und ein Link zur Hilfe, ohne ``role``, ohne
    Tabelle. Mit der Standardkonfiguration (monatlich) ist die Liste nie leer — der
    leere Zustand kommt hier aus einer leeren Fristenliste."""
    import accounti.steuer.fristenliste as modul

    monkeypatch.setattr(modul, "fristenliste", lambda *a, **k: [])
    html = _seite(welt.angemeldet("bea"))
    baum = Baum(_main(html))
    (zustand,) = [e for e in baum.elemente if "leer" in e.klassen]
    assert "role" not in zustand.attrs
    inhalt = [e for e in baum.elemente if zustand in e.eltern]
    assert not any("role" in e.attrs for e in inhalt)
    assert "Keine Steuerfristen in den nächsten 12 Monaten." in text(zustand)
    links = [e.attrs["href"] for e in inhalt if e.tag == "a"]
    assert links == ["/hilfe/steuern#fristen"]
    assert "<table" not in html and MELDEZEILE not in html
    hilfe = welt.angemeldet("bea").get("/hilfe/steuern").text
    assert 'id="fristen"' in hilfe


def test_betrachter_liest_ohne_knopf(welt):
    """A120: nur lesend (``LESEN``) — kein Knopf, kein Formular im Inhalt; die Links
    auf ``/freigaben`` bleiben."""
    _mit_db(welt, _gemeldet_bis("2026-08"))
    main = _main(_seite(welt.angemeldet("bea")))
    assert "<table" in main
    assert "<button" not in main and "<form" not in main
    assert 'href="/freigaben#ustva-2026-09"' in main


def test_ein_h1_und_brotkrumen(welt):
    """AK46, A7: genau ein ``h1`` („Fristen“), Brotkrumen „Steuern › Fristen“."""
    html = _seite(welt.angemeldet("bea"))
    assert html.count("<h1") == 1 and "<h1>Fristen</h1>" in html
    nav = html[html.index('<nav class="brotkrumen"') :]
    nav = nav[: nav.index("</nav>")]
    assert 'aria-label="Brotkrumen"' in nav
    assert '<a href="/steuern/fristen">Steuern</a>' in nav
    assert '<span aria-current="page">Fristen</span>' in nav
    englisch = _seite(welt.angemeldet("bea"), headers=EN)
    assert '<span aria-current="page">Deadlines</span>' in englisch


def test_fragment_mit_hx_request(welt):
    """A115: mit ``HX-Request`` nur der Inhalt (ohne Gerüst), mit Tabelle und ``h1``."""
    r = welt.angemeldet("bea").get("/steuern/fristen", headers={"HX-Request": "true"})
    assert r.status_code == 200
    assert "<html" not in r.text and 'class="kopfleiste' not in r.text
    assert "<h1>Fristen</h1>" in r.text and "<table" in r.text
    ganz = welt.angemeldet("bea").get("/steuern/fristen").text
    assert "<html" in ganz and 'class="kopfleiste' in ganz
