import json
from datetime import date

import click
import pytest
from typer.testing import CliRunner

from accounti.cli import app
from accounti.db import init_db, session_factory
from accounti.models.elster import Modus
from accounti.steuer.fristenliste import Fristwerte, fristenliste
from tests.meldestand_hilfe import frei, gemeldet

runner = CliRunner()


def text(ergebnis):
    """Ausgabe ohne Zeilenumbrüche und Tabellenrahmen."""
    return " ".join(ergebnis.output.replace("│", " ").split())


def test_fristenkalender_aus_der_konfiguration(tmp_path):
    konfig = tmp_path / "accounti.yaml"
    konfig.write_text(
        "elster:\n  dauerfristverlaengerung: true\n  bundesland: BY\n", encoding="utf-8"
    )
    r = runner.invoke(app, ["fristen", "--jahr", "2026", "--config", str(konfig)])
    assert r.exit_code == 0, r.output
    ausgabe = text(r)
    assert "Fristenkalender 2026" in ausgabe
    assert "Bayern" in ausgabe
    assert "10.02.2026" in ausgabe  # Sondervorauszahlung
    # August mit Dauerfristverlängerung: 10.10.2026 ist ein Samstag
    assert "12.10.2026" in ausgabe and "statt 10.10.2026 (Samstag)" in ausgabe


def test_optionen_ueberschreiben_konfiguration(tmp_path):
    r = runner.invoke(
        app,
        [
            "fristen",
            "--jahr",
            "2026",
            "--quartal",
            "--zm",
            "quartal",
            "--oss",
            "--config",
            str(tmp_path / "fehlt.yaml"),
        ],
    )
    assert r.exit_code == 0, r.output
    ausgabe = text(r)
    assert "2026-Q3" in ausgabe
    assert "26.10.2026 ZM 2026-Q3 statt 25.10.2026 (Sonntag)" in ausgabe
    assert "31.10.2026 OSS 2026-Q3" in ausgabe
    assert "ZM = Zusammenfassende Meldung" in ausgabe
    assert "bundeseinheitliche Feiertage" in ausgabe


def test_unbekanntes_bundesland(tmp_path):
    r = runner.invoke(
        app,
        ["fristen", "--jahr", "2026", "--bundesland", "XY", "--config", "fehlt.yaml"],
    )
    assert r.exit_code == 2
    assert "XY" in r.output


# ---------------------------------------------------------------------------
# Baustein 10c P2, Schritt 3: --monate, --ab, --json (A120, AK64, F23)
# ---------------------------------------------------------------------------


@pytest.fixture
def umgebung(tmp_path, monkeypatch):
    """Datenbank mit Geschichte (Freigaben, Protokoll) und eine Konfiguration;
    Rückgabe ``(url, konfig, session)``."""
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    url = f"sqlite:///{(tmp_path / 'fristen.db').as_posix()}"
    konfig = tmp_path / "accounti.yaml"
    konfig.write_text("elster:\n  voranmeldungszeitraum: monat\n", encoding="utf-8")
    engine, make_session = session_factory(url)
    init_db(engine)
    with make_session() as s:
        yield url, konfig, s
    engine.dispose()


def _fristen(url, konfig, *args):
    r = runner.invoke(app, ["fristen", *args, "--db", url, "--config", str(konfig)])
    return r, " ".join(click.unstyle(r.output).replace("│", " ").split())


def test_monate_mit_stand_und_ueberfaelligen(umgebung):
    url, konfig, s = umgebung
    frei(s, "2026-08", "anna")
    s.commit()
    r, ausgabe = _fristen(url, konfig, "--monate", "12", "--ab", "2026-11-20")
    assert r.exit_code == 0, r.output
    assert "Stand" in ausgabe
    assert "12.10.2026 UStVA 2026-09 vorbereitet überfällig seit 39 Tagen" in ausgabe
    assert "10.09.2026 UStVA 2026-08 freigegeben überfällig seit 71 Tagen" in ausgabe
    assert "10.12.2026 UStVA 2026-11 offen" in ausgabe
    assert "2026-07" not in ausgabe
    # überfällige zuerst
    assert ausgabe.index("2026-08") < ausgabe.index("2026-11")


def test_json_gleich_fachfunktion(umgebung):
    url, konfig, s = umgebung
    frei(s, "2026-10", "anna")
    gemeldet(s, "2026-10", None, modus=Modus.ECHT)
    s.commit()
    r = runner.invoke(
        app,
        ["fristen", "--monate", "12", "--ab", "2026-12-01", "--json"]
        + ["--zm", "quartal", "--db", url, "--config", str(konfig)],
    )
    assert r.exit_code == 0, r.output
    daten = json.loads(r.output)
    heute = date(2026, 12, 1)
    w = Fristwerte(
        dict.fromkeys(range(2025, 2028), "monat"),
        dict.fromkeys(range(2025, 2028), False),
        dict.fromkeys(range(2025, 2028), frozenset()),
        "quartal",
        None,
        False,
    )
    erwartet = fristenliste(s, heute, w)
    assert [
        (d["art"], d["zeitraum"], d["faellig_am"], d["resttage"], d["stand"])
        for d in daten
    ] == [
        (
            e.frist.art,
            e.frist.zeitraum,
            e.frist.faellig_am.isoformat(),
            e.resttage,
            e.stand.value,
        )
        for e in erwartet
    ]
    assert set(daten[0]) == {
        "art",
        "bezeichnung",
        "zeitraum",
        "faellig_am",
        "gesetzlich",
        "grund",
        "resttage",
        "stand",
        "erste_person",
        "berichtigung",
        "meldeweg",
    }
    zm = next(d for d in daten if d["art"] == "ZM")
    assert zm["stand"] == "offen" and zm["meldeweg"] is False
    assert zm["bezeichnung"] == "Zusammenfassende Meldung"


def test_jahr_bleibt_wie_bisher(umgebung):
    """Ohne ``--monate`` der Kalender eines Jahres — ohne Spalte „Stand“, auch mit
    Geschichte in der Datenbank."""
    url, konfig, s = umgebung
    frei(s, "2026-08", "anna")
    s.commit()
    r, ausgabe = _fristen(url, konfig, "--jahr", "2026")
    assert r.exit_code == 0, r.output
    assert "Fristenkalender 2026" in ausgabe
    assert "Stand" not in ausgabe and "überfällig" not in ausgabe
    assert "10.02.2026 UStVA 2026-01" in ausgabe
    r, ohne = _fristen(url, konfig)
    assert r.exit_code == 0, r.output
    assert f"Fristenkalender {date.today().year}" in ohne


def test_zm_option_ueberschreibt_feld(umgebung):
    """``--zm`` überschreibt ``elster.zm_zeitraum``; die ZM gibt man im BZSt-Portal ab
    (überfällig höchstens sieben Tage)."""
    url, konfig, _ = umgebung
    konfig.write_text("elster:\n  zm_zeitraum: monat\n", encoding="utf-8")
    r, ausgabe = _fristen(url, konfig, "--monate", "2", "--ab", "2026-11-01")
    assert r.exit_code == 0, r.output
    assert "25.11.2026 ZM 2026-10 im BZSt-Portal" in ausgabe
    assert "ZM 2026-11" in ausgabe and "ZM 2026-Q3" not in ausgabe
    r, ausgabe = _fristen(
        url, konfig, "--monate", "2", "--ab", "2026-11-01", "--zm", "quartal"
    )
    assert r.exit_code == 0, r.output
    assert "ZM 2026-10" not in ausgabe and "ZM 2026-11" not in ausgabe
    assert "26.10.2026 ZM 2026-Q3 im BZSt-Portal überfällig seit 6 Tagen" in ausgabe
    assert "ZM 2026-Q4" not in ausgabe  # fällig 25.01.2027, nach dem Fenster
    r, ausgabe = _fristen(
        url, konfig, "--monate", "3", "--ab", "2026-11-01", "--zm", "quartal"
    )
    assert "25.01.2027 ZM 2026-Q4 offen" in ausgabe


def test_kalender_liest_zm_zeitraum(umgebung):
    """D6 (Prüfung A, F5): Auch der Kalender eines Jahres nimmt ``elster.zm_zeitraum``;
    ``--zm`` überschreibt das Feld wie in der Liste."""
    url, konfig, _ = umgebung
    konfig.write_text("elster:\n  zm_zeitraum: monat\n", encoding="utf-8")
    r, ausgabe = _fristen(url, konfig, "--jahr", "2026")
    assert r.exit_code == 0, r.output
    assert "25.11.2026 ZM 2026-10" in ausgabe and "ZM 2026-Q3" not in ausgabe
    r, ausgabe = _fristen(url, konfig, "--jahr", "2026", "--zm", "quartal")
    assert r.exit_code == 0, r.output
    assert "26.10.2026 ZM 2026-Q3" in ausgabe and "ZM 2026-10" not in ausgabe
    konfig.write_text("elster:\n  voranmeldungszeitraum: monat\n", encoding="utf-8")
    r, ausgabe = _fristen(url, konfig, "--jahr", "2026")
    assert r.exit_code == 0, r.output
    assert "ZM 2026-" not in ausgabe  # ohne Feld keine ZM


def test_monate_mit_quartal_ueberschreibt_alle_jahre(umgebung):
    """F23: ``--quartal`` gilt für alle Jahre des Fensters — auch 2027, obwohl die
    Konfiguration für 2027 monatlich sagt."""
    url, konfig, _ = umgebung
    konfig.write_text(
        "elster:\n  voranmeldungszeitraum: {2026: monat, 2027: monat}\n",
        encoding="utf-8",
    )
    r = runner.invoke(
        app,
        ["fristen", "--monate", "12", "--ab", "2026-12-01", "--quartal", "--json"]
        + ["--db", url, "--config", str(konfig)],
    )
    assert r.exit_code == 0, r.output
    zeitraeume = [d["zeitraum"] for d in json.loads(r.output) if d["art"] == "UStVA"]
    assert zeitraeume == ["2026-Q4", "2027-Q1", "2027-Q2", "2027-Q3"]


@pytest.mark.parametrize(
    "zusatz", [["--monate", "12"], ["--ab", "2026-12-01"], ["--json"]]
)
def test_monate_und_jahr_zusammen_ist_fehler(umgebung, zusatz):
    url, konfig, _ = umgebung
    r, ausgabe = _fristen(url, konfig, "--jahr", "2026", *zusatz)
    assert r.exit_code == 2
    assert "--jahr" in ausgabe


def test_ab_ungueltig_ist_fehler(umgebung):
    url, konfig, _ = umgebung
    r, ausgabe = _fristen(url, konfig, "--ab", "1.12.2026")
    assert r.exit_code == 2
    assert "JJJJ-MM-TT" in ausgabe


def test_wirksamer_schalter_aus_der_datenbank(umgebung, tmp_path, monkeypatch):
    """T1, F4 (Prüfung A, F1): ``elster.vier_augen`` als Version in der Datenbank; eine
    eigene Konfiguration legt ``elster`` fest und sagt aus. Eine Freigabe ohne Vermerk
    trägt dann nicht — „vorbereitet“ wie in Freigabe und Abgabe."""
    for name in ("ACCOUNTI_DB", "ACCOUNTI_GESELLSCHAFT", "ACCOUNTI_SYSTEM_DB"):
        monkeypatch.delenv(name, raising=False)
    url, konfig, s = umgebung
    frei(s, "2026-10", "anna")
    s.commit()
    eigen = tmp_path / "eigen.yaml"
    eigen.write_text(
        "elster:\n  voranmeldungszeitraum: monat\n  vier_augen: false\n"
        "einstellungen:\n  quelle: datei\n",
        encoding="utf-8",
    )

    def stand(datei):
        r = runner.invoke(
            app,
            ["fristen", "--ab", "2026-11-20", "--json"]
            + ["--db", url, "--config", str(datei)],
        )
        assert r.exit_code == 0, r.output
        (oktober,) = [d for d in json.loads(r.output) if d["zeitraum"] == "2026-10"]
        return oktober["stand"]

    assert stand(eigen) == "freigegeben"  # ohne Version: der Schalter ist aus
    r = runner.invoke(
        app,
        ["einstellungen", "setzen", "elster.vier_augen", "true", "--grund", "K"]
        + ["--db", url, "--config", str(konfig)],
    )
    assert r.exit_code == 0, r.output
    assert stand(eigen) == "vorbereitet"
    assert stand(konfig) == "vorbereitet"


def test_vor_der_untergrenze_neutral_ohne_meldezeile(umgebung):
    """D6, D6b (Prüfung A, F2): September vor der ersten Freigabe (Oktober) steht mit
    Dauerfrist neutral als „offen“ da; die Zeile „noch keine Freigabe“ erscheint nicht,
    denn die USt-VA hat einen Meldeweg über accounti."""
    url, konfig, s = umgebung
    frei(s, "2026-10", "anna")
    s.commit()
    r, ausgabe = _fristen(
        url, konfig, "--monate", "2", "--ab", "2026-11-05", "--dauerfrist"
    )
    assert r.exit_code == 0, r.output
    assert "10.11.2026 UStVA 2026-09 offen" in ausgabe
    assert "2026-09 vorbereitet" not in ausgabe
    assert "10.12.2026 UStVA 2026-10 freigegeben" in ausgabe
    assert "noch keine Freigabe" not in ausgabe


def test_json_nennt_meldeweg(umgebung):
    """D6b: Ohne Geschichte keine überfälligen, ``meldeweg`` false — mit Hinweis im
    Textmodus."""
    url, konfig, _ = umgebung
    r = runner.invoke(
        app,
        ["fristen", "--ab", "2026-12-05", "--json"]
        + ["--db", url, "--config", str(konfig)],
    )
    assert r.exit_code == 0, r.output
    daten = json.loads(r.output)
    assert daten and {d["meldeweg"] for d in daten} == {False}
    assert {d["stand"] for d in daten} == {"offen"}
    assert all(d["resttage"] >= 0 for d in daten)
    assert daten[0]["faellig_am"] == "2026-12-10"
    r, ausgabe = _fristen(url, konfig, "--monate", "2", "--ab", "2026-12-05")
    assert r.exit_code == 0, r.output
    assert "noch keine Freigabe" in ausgabe


# ---------------------------------------------------------------------------
# Prüfung A, F4: Optionen und Textform der Liste
# ---------------------------------------------------------------------------


def _json(url, konfig, *args):
    r = runner.invoke(
        app, ["fristen", *args, "--json", "--db", url, "--config", str(konfig)]
    )
    assert r.exit_code == 0, r.output
    return json.loads(r.output)


def test_ab_und_json_ohne_monate_sind_zwoelf(umgebung):
    """``--ab``/``--json`` ohne ``--monate`` zeigen zwölf Monate: bis vor den
    01.12.2027."""
    url, konfig, _ = umgebung
    daten = _json(url, konfig, "--ab", "2026-12-01")
    ustva = [d["zeitraum"] for d in daten if d["art"] == "UStVA"]
    assert ustva[0] == "2026-11" and ustva[-1] == "2027-10"
    assert max(d["faellig_am"] for d in daten) < "2027-12-01"


def test_dauerfrist_und_bundesland_fuer_alle_jahre(umgebung):
    """F23: ``--ohne-dauerfrist``/``--dauerfrist`` und ``--bundesland`` gelten in der
    Liste für alle Jahre des Fensters."""
    url, konfig, _ = umgebung
    konfig.write_text(
        "elster:\n  voranmeldungszeitraum: monat\n"
        "  dauerfristverlaengerung: {2026: true, 2027: true}\n",
        encoding="utf-8",
    )

    def faellig(*args):
        daten = _json(url, konfig, "--ab", "2026-12-01", *args)
        return {d["zeitraum"]: d["faellig_am"] for d in daten if d["art"] == "UStVA"}

    mit = faellig()
    assert (mit["2026-12"], mit["2027-05"]) == ("2027-02-10", "2027-07-12")
    ohne = faellig("--ohne-dauerfrist")
    # 10.01.2027 ist ein Sonntag
    assert (ohne["2026-12"], ohne["2027-05"]) == ("2027-01-11", "2027-06-10")
    konfig.write_text("elster:\n  voranmeldungszeitraum: monat\n", encoding="utf-8")
    assert faellig("--dauerfrist") == mit
    r, ausgabe = _fristen(url, konfig, "--ab", "2026-12-01", "--bundesland", "by")
    assert r.exit_code == 0, r.output
    assert "Fristen ab 01.12.2026 – 12 Monate (Bayern)" in ausgabe


def test_oss_aus_mandant_je_quartal_ohne_option(umgebung):
    """Ohne ``--oss`` gilt ``mandant.oss`` je Quartal (auch in der Liste); ``--oss``
    schaltet alle Quartale an."""
    url, konfig, _ = umgebung
    konfig.write_text(
        "mandant:\n  name: X\n  oss: {2026-Q1: false, 2026-Q3: true}\n"
        "elster:\n  voranmeldungszeitraum: monat\n",
        encoding="utf-8",
    )
    oss = [
        d["zeitraum"]
        for d in _json(url, konfig, "--ab", "2026-07-01")
        if d["art"] == "OSS"
    ]
    assert oss == ["2026-Q3", "2026-Q4", "2027-Q1"]
    alle = [
        d["zeitraum"]
        for d in _json(url, konfig, "--ab", "2026-07-01", "--oss")
        if d["art"] == "OSS"
    ]
    assert alle == ["2026-Q2", "2026-Q3", "2026-Q4", "2027-Q1"]


def test_stand_text_mit_erster_person_und_berichtigung(umgebung):
    """A125: „1 von 2 (anna)“; nach der Abgabe „übermittelt, Berichtigung 1 von 2
    (anna)“ (Vier-Augen-Prinzip in der Konfiguration)."""
    url, konfig, s = umgebung
    konfig.write_text(
        "elster:\n  voranmeldungszeitraum: monat\n  vier_augen: true\n",
        encoding="utf-8",
    )
    frei(s, "2026-05", "anna", 1, vermerk=True)
    zweite = frei(s, "2026-05", "bert", 2, vermerk=True)
    gemeldet(s, "2026-05", zweite, 40)
    frei(s, "2026-05", "anna", 60, vermerk=True, zahllast="99.00")
    frei(s, "2026-08", "anna", 70, vermerk=True)
    s.commit()
    r, ausgabe = _fristen(url, konfig, "--ab", "2026-11-05")
    assert r.exit_code == 0, r.output
    assert "10.09.2026 UStVA 2026-08 1 von 2 (anna) überfällig" in ausgabe
    assert (
        "10.06.2026 UStVA 2026-05 übermittelt, Berichtigung 1 von 2 (anna)" in ausgabe
    )


def test_farben_ueberfaellig_rot_heute_gelb(umgebung, monkeypatch):
    """Überfällige Zeilen rot, heute fällige gelb, übrige ohne Farbe."""
    from rich.console import Console

    monkeypatch.setattr(
        "accounti.befehle.fristen.console",
        Console(force_terminal=True, color_system="standard", width=200),
    )
    url, konfig, s = umgebung
    frei(s, "2026-10", "anna")
    s.commit()
    r = runner.invoke(
        app,
        ["fristen", "--monate", "2", "--ab", "2026-12-10"]
        + ["--db", url, "--config", str(konfig)],
    )
    assert r.exit_code == 0, r.output

    def zeile(zeitraum):
        (treffer,) = [z for z in r.output.splitlines() if zeitraum in z]
        return treffer

    rot, gelb = "\x1b[31m", "\x1b[33m"
    assert rot in zeile("2026-10") and gelb not in zeile("2026-10")
    assert gelb in zeile("2026-11") and rot not in zeile("2026-11")
    assert rot not in zeile("2026-12") and gelb not in zeile("2026-12")
