"""Fehlende oder kaputte ``pruefung.kontenrahmen_datei`` (Gesamttest 10b-1, Runde 5:
g4w N3): ``kasse buchen --konto …`` und ``korrigiere`` endeten mit einem Traceback
(``KonfigurationError`` aus der Prüfregel ``steuerschluessel_konto``) — jetzt eine
Meldung mit Exit 1, vor dem Einmalcode und ohne Buchung."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest
from typer.testing import CliRunner

from accounti.cli import app
from accounti.db.repository import lade_buchungen
from accounti.models import BuchungStatus
from tests.pruefung_hilfe import anlegen, buchung, db_url, kurz, umsatz

runner = CliRunner()


@pytest.fixture(params=["fehlt", "kaputt", "latin1", "gesperrt"])
def welt(request, tmp_path, monkeypatch):
    for name in ("ACCOUNTI_DB", "ACCOUNTI_GESELLSCHAFT", "ACCOUNTI_EINMALCODE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)
    datei = tmp_path / "kontenrahmen.yaml"
    if request.param == "kaputt":
        datei.write_text("konten: [1, 2\n", encoding="utf-8")
    elif request.param == "latin1":  # Gesamtprüfung P2, FA-2: UnicodeDecodeError
        datei.write_bytes("konten: {'4930': {name: Bürobedarf}}\n".encode("latin-1"))
    elif request.param == "gesperrt":  # N-6: OSError (root liest trotz chmod 000)
        datei.write_text("konten: {}\n", encoding="utf-8")
        lies = Path.read_text

        def read_text(self, *args, **kwargs):  # noqa: ANN001, ANN002, ANN003, ANN202
            if self == datei:
                raise PermissionError(13, "Permission denied", str(datei))
            return lies(self, *args, **kwargs)

        monkeypatch.setattr(Path, "read_text", read_text)
    konfig = tmp_path / "accounti.yaml"
    konfig.write_text(
        "buchhaltung:\n  kontenrahmen: SKR03\n"
        f"pruefung:\n  kontenrahmen_datei: {datei}\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("ACCOUNTI_KONFIG", str(konfig))
    from accounti.db import init_db, session_factory

    url = db_url(tmp_path)
    engine, fabrik = session_factory(url)
    init_db(engine)
    yield url, fabrik, str(konfig)
    engine.dispose()


def _ohne_traceback(r) -> str:  # noqa: ANN001
    text = " ".join(r.output.split())
    assert r.exit_code == 1, r.output
    assert r.exception is None or isinstance(r.exception, SystemExit), r.exception
    assert "Kontenrahmen-Datei" in text and "Traceback" not in text
    return text


@pytest.mark.parametrize("steuer", [[], ["--steuer", "19"]])
def test_kasse_buchen_mit_konto_meldet_die_datei(welt, steuer):
    url, fabrik, konfig = welt
    c = ["--db", url, "--config", konfig]
    r = runner.invoke(
        app, ["kasse", "anfangsbestand", "--betrag", "100", "--datum", "2026-10-01", *c]
    )
    assert r.exit_code == 0, r.output
    r = runner.invoke(
        app,
        ["kasse", "buchen", "--betrag", "-10.70", "--text", "Porto", "--datum",
         "2026-10-02", "--konto", "4980", *steuer, *c],
        env={"COLUMNS": "250"},
    )  # fmt: skip
    _ohne_traceback(r)
    with fabrik() as s:
        assert lade_buchungen(s) == []


def test_korrigiere_meldet_die_datei(welt):
    url, fabrik, konfig = welt
    tx = umsatz("-119.00", date(2026, 10, 5))
    b = buchung(tx, status=BuchungStatus.ZUR_PRUEFUNG)
    anlegen(fabrik, tx, b)
    r = runner.invoke(
        app,
        ["korrigiere", kurz(b.id), "--soll", "4930", "--haben", "1200", "--steuer",
         "9", "--db", url, "--config", konfig],
        env={"COLUMNS": "250"},
    )  # fmt: skip
    _ohne_traceback(r)
    with fabrik() as s:
        assert [x.soll_konto for x in lade_buchungen(s)] == ["4900"]


def test_pruefen_meldet_die_datei(welt):
    url, fabrik, konfig = welt
    tx = umsatz("-119.00", date(2026, 10, 5))
    anlegen(fabrik, tx, buchung(tx))
    r = runner.invoke(
        app,
        ["pruefen", "--period", "2026-10", "--db", url, "--config", konfig],
        env={"COLUMNS": "250"},
    )
    _ohne_traceback(r)


def test_ustva_json_mit_warnung_ohne_pfad(welt):
    """Gesamtprüfung P2 (FA-2, FA-4, SI-6): Die Voranmeldung läuft weiter; die Warnung
    nennt keinen Serverpfad. N-3: Sie verweist auch auf „accounti pruefen“ — nur dieser
    Befehl nennt eine defekte Kontenrahmen-Datei, „accounti einstellungen pruefen“
    prüft allein die Einstellungen."""
    url, fabrik, konfig = welt
    tx = umsatz("-119.00", date(2026, 10, 5))
    anlegen(fabrik, tx, buchung(tx))
    r = runner.invoke(
        app,
        ["ustva", "--period", "2026-10", "--stichtag", "2026-11-20", "--json",
         "--db", url, "--config", konfig],
    )  # fmt: skip
    assert r.exit_code == 0, r.output
    (warnung,) = [
        b for b in json.loads(r.stdout)["befunde"] if b["regel"] == "pruefung"
    ]
    assert warnung["schweregrad"] == "warnung"
    assert warnung["text"] == (
        "Prüfregeln (Baustein 7) nicht gelaufen: Einstellungen ungültig — accounti "
        "einstellungen pruefen, sonst accounti pruefen"
    )
    r = runner.invoke(
        app, ["pruefen", "--db", url, "--config", konfig], env={"COLUMNS": "250"}
    )
    _ohne_traceback(r)
