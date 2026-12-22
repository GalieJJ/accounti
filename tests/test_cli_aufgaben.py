"""CLI ``accounti aufgaben`` — Liste, Zuweisung, Rückfragen, Prüfläufe, Übersicht."""

import json
from datetime import date

import click
import pytest
from typer.testing import CliRunner

from accounti.cli import app
from accounti.db import init_db, session_factory
from accounti.db.repository import (
    speichere_beleg,
    speichere_buchung,
    speichere_transaktion,
)
from tests.aufgaben_hilfe import SmtpTestserver, buchung
from tests.test_bank_abgleich import quittung, umsatz

runner = CliRunner()


def _text(ergebnis):
    return " ".join(ergebnis.output.split())


@pytest.fixture
def umgebung(tmp_path, monkeypatch):
    """DB mit einem Umsatz ohne Beleg und einer unsicheren Buchung; leere Config."""
    monkeypatch.setenv("ACCOUNTI_BENUTZER", "jan")
    url = f"sqlite:///{(tmp_path / 'a.db').as_posix()}"
    engine, factory = session_factory(url)
    init_db(engine)
    tx = umsatz()
    with factory() as s:
        speichere_transaktion(s, tx)
        speichere_buchung(s, buchung(datum=date(2026, 3, 13)))
        s.commit()
    engine.dispose()
    config = tmp_path / "accounti.yaml"
    config.write_text("aufgaben: {}\n", encoding="utf-8")
    return url, str(config), factory


def _run(umgebung, *args):
    url, config, _ = umgebung
    return runner.invoke(app, ["aufgaben", *args, "--db", url, "--config", config])


def _pruefen(umgebung, *args):
    return _run(umgebung, "pruefen", "--stichtag", "2026-03-31", *args)


def test_pruefen_ist_idempotent(umgebung):
    r = _pruefen(umgebung)
    assert r.exit_code == 0, r.output
    assert "kontierung_pruefen: 1 neu" in _text(r)
    assert "beleg_fehlt: 1 neu" in _text(r)
    r = _pruefen(umgebung)
    assert r.exit_code == 0, r.output
    assert "kontierung_pruefen: 0 neu, 1 unverändert" in _text(r)
    assert "beleg_fehlt: 0 neu, 1 unverändert" in _text(r)


def test_unzugewiesen_in_der_gemeinsamen_liste(umgebung):
    """Akzeptanz 6."""
    _pruefen(umgebung, "--lauf", "beleg_fehlt")
    r = _run(umgebung, "liste")
    assert r.exit_code == 0, r.output
    assert "Beleg fehlt" in _text(r) and "gemeinsam" in _text(r)
    r = _run(umgebung, "liste", "--unzugewiesen")
    assert "Beleg fehlt" in _text(r)
    r = _run(umgebung, "liste", "--zustaendig", "ich")
    assert "Keine Aufgaben für jan" in _text(r)
    assert "1 Aufgabe in der gemeinsamen Liste" in _text(r)
    assert "accounti aufgaben liste --unzugewiesen" in _text(r)


def test_zuweisen_kommentieren_zeigen_erledigen(umgebung):
    _pruefen(umgebung, "--lauf", "beleg_fehlt")
    r = _run(umgebung, "zuweisen", "1", "--an", "jan")
    assert r.exit_code == 0, r.output
    assert "#1 zugewiesen an jan" in _text(r)
    r = _run(umgebung, "liste", "--zustaendig", "ich")
    assert "Beleg fehlt" in _text(r)
    r = _run(umgebung, "kommentieren", "1", "--text", "Beim Lieferanten angefragt")
    assert r.exit_code == 0, r.output
    r = _run(umgebung, "status", "1", "wartet")
    assert r.exit_code == 0, r.output
    r = _run(umgebung, "zeige", "1")
    assert r.exit_code == 0, r.output
    t = _text(r)
    assert "Aufgabe #1" in t and "beleg_fehlt" in t and "wartet" in t
    assert "Umsatz 13.03.2026 -59,50 €" in t  # Bezugsobjekt
    assert "Beim Lieferanten angefragt" in t and "zugewiesen an jan" in t
    r = _run(umgebung, "erledigen", "1", "--text", "Beleg liegt vor")
    assert r.exit_code == 0, r.output
    assert "#1 erledigt" in _text(r)
    assert "Beleg fehlt" not in _text(_run(umgebung, "liste"))
    r = _run(umgebung, "liste", "--alle")
    assert "erledigt" in _text(r)
    r = _run(umgebung, "zuweisen", "1", "--frei")
    assert r.exit_code == 1 and "erledigt" in _text(r)


def test_rueckfrage_am_beleg_und_wiederfinden(umgebung):
    """Akzeptanz 4 über die Kommandozeile."""
    _, _, factory = umgebung
    b = quittung(dateiname="bewirtung.jpg")
    with factory() as s:
        speichere_beleg(s, b)
        s.commit()
    kurz = str(b.id)[:8]
    r = _run(umgebung, "rueckfrage", kurz, "--text", "Wer war beim Essen dabei?")
    assert r.exit_code == 0, r.output
    assert "Rückfrage am Beleg" in _text(r)
    r = _run(umgebung, "objekt", "beleg", kurz)
    assert r.exit_code == 0, r.output
    t = _text(r)
    assert "bewirtung.jpg" in t and "Wer war beim Essen dabei?" in t
    assert "Rückfrage" in t and "jan" in t
    r = _run(
        umgebung, "rueckfrage", kurz, "--text", "Bitte bis Freitag", "--an", "erika"
    )
    assert "#1" in _text(r) and "erika" in _text(r)
    r = _run(umgebung, "kommentieren", "--beleg", kurz, "--text", "Teilnehmerliste da")
    assert r.exit_code == 0, r.output
    t = _text(_run(umgebung, "objekt", "beleg", kurz))
    assert "Teilnehmerliste da" in t and "#1" in t


def test_beleg_trifft_ein_cli(umgebung):
    """Akzeptanz 3 mit vorhandenen Befehlen: bank abgleich, dann aufgaben pruefen."""
    url, _, factory = umgebung
    _pruefen(umgebung, "--lauf", "beleg_fehlt")
    with factory() as s:
        speichere_beleg(s, quittung())
        s.commit()
    r = runner.invoke(app, ["bank", "abgleich", "--db", url])
    assert r.exit_code == 0 and "1 abgeglichen" in _text(r)
    r = _pruefen(umgebung, "--lauf", "beleg_fehlt")
    assert "1 hinfällig" in _text(r)
    r = _run(umgebung, "zeige", "1")
    assert "hinfaellig" in _text(r) and "Beleg zugeordnet" in _text(r)


def test_fehler(umgebung):
    r = _run(umgebung, "zeige", "99")
    assert r.exit_code == 1 and "Keine Aufgabe" in _text(r)
    r = _run(umgebung, "status", "99", "fertig")
    assert r.exit_code == 1 and "offen, in_arbeit, wartet" in _text(r)
    r = _pruefen(umgebung, "--zeitraum", "März")
    assert r.exit_code == 1 and "JJJJ-MM" in _text(r)
    r = _run(umgebung, "kommentieren", "--text", "ohne Ziel")
    assert r.exit_code == 1


def test_falsche_angaben_ohne_traceback(umgebung):
    def fehler(*args, meldung):
        r = _run(umgebung, *args)
        assert r.exit_code == 1 and isinstance(r.exception, SystemExit), r.output
        assert meldung in _text(r)

    fehler("objekt", "Beleg", "123", meldung="Objekttyp 'Beleg' ungültig")
    fehler("rueckfrage", "abc", "--typ", "Beleg", "--text", "Frage", meldung="ungültig")
    fehler(
        "rueckfrage",
        "ustva-2026-09",
        "--typ",
        "frist",
        "--text",
        "Frage",
        "--an",
        "jan",
        "--rolle",
        "buchhaltung",
        meldung="nicht beides",
    )
    _pruefen(umgebung, "--lauf", "beleg_fehlt")
    fehler("erledigen", "1", meldung="nur mit Begründung")
    r = _run(umgebung, "erledigen", "1", "--text", "Kontoführungsgebühr, belegfrei")
    assert r.exit_code == 0, r.output


def test_erinnern_vorschau_und_versand(umgebung, tmp_path):
    url, _, _ = umgebung
    _pruefen(umgebung)
    server = SmtpTestserver().starte()
    try:
        config = tmp_path / "mit_versand.yaml"
        config.write_text(
            f"""
versand:
  absender: "Firma <rechnung@firma.example>"
  smtp: {{host: 127.0.0.1, port: {server.port}, verschluesselung: keine}}
aufgaben:
  benachrichtigung:
    empfaenger: {{gemeinsam: buchhaltung@firma.example}}
""",
            encoding="utf-8",
        )

        def erinnern(*args):
            return runner.invoke(
                app,
                ["aufgaben", "erinnern", "--stichtag", "2026-03-31", *args]
                + ["--db", url, "--config", str(config)],
            )

        r = erinnern("--vorschau")
        assert r.exit_code == 0, r.output
        assert "Gemeinsame Liste — Tagesübersicht vom 31.03.2026" in _text(r)
        assert server.nachrichten == []
        r = erinnern()
        assert r.exit_code == 0, r.output
        assert "gemeinsam: email an buchhaltung@firma.example — 2 Aufgaben" in _text(r)
        assert len(server.nachrichten) == 1
        r = erinnern()
        assert "heute schon zugestellt" in _text(r) or "Nichts zu melden" in _text(r)
        assert len(server.nachrichten) == 1
    finally:
        server.stoppe()


def test_erinnern_ohne_versand_konfiguration(umgebung):
    _pruefen(umgebung)
    r = _run(umgebung, "erinnern", "--stichtag", "2026-03-31")
    assert r.exit_code == 1
    assert "versand" in _text(r)


def test_lauf_fuer_cron(umgebung, tmp_path):
    url, _, _ = umgebung
    server = SmtpTestserver().starte()
    try:
        config = tmp_path / "lauf.yaml"
        config.write_text(
            f"""
versand:
  absender: "Firma <rechnung@firma.example>"
  smtp: {{host: 127.0.0.1, port: {server.port}, verschluesselung: keine}}
aufgaben:
  benachrichtigung:
    empfaenger: {{gemeinsam: buchhaltung@firma.example}}
""",
            encoding="utf-8",
        )
        r = runner.invoke(
            app,
            ["aufgaben", "lauf", "--stichtag", "2026-03-31"]
            + ["--db", url, "--config", str(config)],
        )
        assert r.exit_code == 0, r.output
        assert "beleg_fehlt: 1 neu" in _text(r)
        assert len(server.nachrichten) == 1
    finally:
        server.stoppe()


# ---------------------------------------------------------------------------
# Baustein 10c P2, Schritt 4: --filter, --person, --stichtag, --json (A10, AK62)
# ---------------------------------------------------------------------------

JSON_FELDER = {
    "nr",
    "art",
    "titel",
    "zustaendig",
    "rolle",
    "faellig_am",
    "status",
    "prioritaet",
    "objekt",
    "version",
}


@pytest.fixture
def liste_welt(umgebung):
    """Die sieben Aufgaben aus ``test_aufgaben_liste`` (#6 erledigt) und Rollen in
    der Konfiguration; ``ACCOUNTI_BENUTZER`` ist jan."""
    from tests.test_aufgaben_liste import EINSTELLUNGEN, lege_an

    url, config, _ = umgebung
    engine, factory = session_factory(url)
    with factory() as s:
        lege_an(s, EINSTELLUNGEN)
    engine.dispose()
    with open(config, "w", encoding="utf-8") as datei:
        datei.write(
            "aufgaben:\n  rollen:\n    buchhaltung: [jan, eva]\n    steuer: [eva]\n"
        )
    return umgebung


def _liste_json(umgebung, *args, stichtag="2026-11-20"):
    r = _run(umgebung, "liste", "--stichtag", stichtag, "--json", *args)
    assert r.exit_code == 0, r.output
    return json.loads(r.output)


def _klar(ergebnis):
    """Ausgabe ohne Farben (``GITHUB_ACTIONS=true``) und Zeilenumbrüche."""
    return " ".join(click.unstyle(ergebnis.output).split())


def _nrn(daten):
    return [d["nr"] for d in daten]


@pytest.mark.parametrize(
    ("filter", "erwartet"),
    [
        ("an-mich", [7, 1]),
        ("an-meine-rolle", [2]),
        ("unzugewiesen", [3]),
        ("alle", [4, 2, 3, 7, 1, 5]),
        ("ueberfaellig", [4, 2]),
    ],
)
def test_liste_filter_json(liste_welt, filter, erwartet):
    daten = _liste_json(liste_welt, "--filter", filter)
    assert _nrn(daten) == erwartet
    assert all(set(d) == JSON_FELDER for d in daten)
    erste = daten[0]
    assert erste["objekt"].startswith("beleg:")
    assert erste["status"] in ("offen", "in_arbeit", "wartet")
    assert erste["prioritaet"] in ("niedrig", "normal", "hoch")
    assert isinstance(erste["version"], int)
    assert date.fromisoformat(erste["faellig_am"])


def test_liste_json_felder(liste_welt):
    (sieben,) = [
        d for d in _liste_json(liste_welt, "--filter", "an-mich") if d["nr"] == 7
    ]
    assert sieben == {
        "nr": 7,
        "art": "kontierung_pruefen",
        "titel": "Aufgabe g",
        "zustaendig": "jan",
        "rolle": None,
        "faellig_am": "2026-11-25",
        "status": "offen",
        "prioritaet": "hoch",
        "objekt": "beleg:g",
        "version": sieben["version"],
    }
    (zwei,) = _liste_json(liste_welt, "--filter", "an-meine-rolle")
    assert (zwei["zustaendig"], zwei["rolle"]) == (None, "buchhaltung")


def test_alte_optionen_gleichbedeutend(liste_welt):
    """``--zustaendig ich`` = an-mich ∪ an-meine-rolle; ``--unzugewiesen`` =
    unzugewiesen; ohne Option = alle — Ausgabe und Reihenfolge gleich."""
    ich = _liste_json(liste_welt, "--zustaendig", "ich")
    mich = _liste_json(liste_welt, "--filter", "an-mich")
    rolle = _liste_json(liste_welt, "--filter", "an-meine-rolle")
    assert sorted(_nrn(ich)) == sorted(_nrn(mich) + _nrn(rolle))
    assert _nrn(ich) == [2, 7, 1]
    assert _liste_json(liste_welt, "--unzugewiesen") == _liste_json(
        liste_welt, "--filter", "unzugewiesen"
    )
    assert _liste_json(liste_welt) == _liste_json(liste_welt, "--filter", "alle")
    # Text der alten Optionen wie bisher
    r = _run(liste_welt, "liste", "--zustaendig", "eva")
    assert r.exit_code == 0, r.output
    assert "1 Aufgabe in der gemeinsamen Liste" in _klar(r)
    assert "accounti aufgaben liste --unzugewiesen" in _klar(r)
    r = _run(liste_welt, "liste", "--alle", "--zustaendig", "jan")
    assert "erledigt" in _klar(r)  # #6 bleibt mit --alle sichtbar


@pytest.mark.parametrize(
    "alt", [["--zustaendig", "ich"], ["--unzugewiesen"], ["--faellig"], ["--alle"]]
)
def test_filter_mit_alter_option_ist_fehler(liste_welt, alt):
    r = _run(liste_welt, "liste", "--filter", "an-mich", *alt)
    assert r.exit_code == 2
    assert "--filter" in _klar(r)


def test_person_option_statt_wer_bin_ich(liste_welt):
    assert _nrn(_liste_json(liste_welt, "--filter", "an-mich", "--person", "bert")) == [
        4
    ]
    eva = _liste_json(liste_welt, "--filter", "an-meine-rolle", "--person", "eva")
    assert _nrn(eva) == [2, 5]
    r = _run(liste_welt, "liste", "--filter", "an-mich", "--person", "eva")
    assert r.exit_code == 0, r.output
    assert "Keine Aufgaben für eva" in _klar(r)
    assert "accounti aufgaben liste --filter unzugewiesen" in _klar(r)
    # --stichtag verschiebt „überfällig“
    spaeter = _liste_json(liste_welt, "--filter", "ueberfaellig", stichtag="2026-11-21")
    assert _nrn(spaeter) == [4, 2, 3]


def test_faellig_mit_stichtag(liste_welt):
    """``--stichtag`` gilt auch für ``--faellig`` (heute oder früher fällig; Prüfung
    A, F7)."""
    assert _nrn(_liste_json(liste_welt, "--faellig")) == [4, 2, 3]
    assert _nrn(_liste_json(liste_welt, "--faellig", stichtag="2026-11-25")) == [
        4,
        2,
        3,
        7,
        1,
    ]


@pytest.mark.parametrize(
    "zusatz",
    [
        [],
        ["--filter", "alle"],
        ["--filter", "unzugewiesen"],
        ["--filter", "ueberfaellig"],
        ["--zustaendig", "eva"],
        ["--unzugewiesen"],
        ["--faellig"],
    ],
)
def test_person_ohne_passenden_filter_ist_fehler(liste_welt, zusatz):
    """``--person`` gilt nur für ``--filter an-mich``, ``--filter an-meine-rolle``
    und ``--zustaendig ich`` — sonst ein Fehler statt still übergangen (Prüfung A,
    F7)."""
    r = _run(liste_welt, "liste", "--person", "bert", *zusatz)
    assert r.exit_code == 2, r.output
    assert "--person" in _klar(r)
    ich = _liste_json(liste_welt, "--zustaendig", "ich", "--person", "eva")
    assert _nrn(ich) == [2, 5]
