"""Standards festhalten (Baustein 10c P4b, Schritt 7; D6 vom Nutzer entschieden:
„nur Datei + Änderung“, G-M4, A51).

Versionen frieren die Standards der Modelle nicht ein. Damit der wirksame Wert zum
Stichtag bestimmbar bleibt, hält die Datenbank die Standards selbst fest: als
Journaleinträge ``einstellung_standards`` je Abschnitt, mit den geänderten Pfaden
alt → neu — vor der ersten Version einer Transaktion und in ``accounti db upgrade``.
"""

from __future__ import annotations

import json

import pytest
from typer.testing import CliRunner

import accounti.einstellungen.dienst as dienst
from accounti.db import init_db, session_factory
from accounti.einstellungen.dienst import (
    Bestaetigung,
    halte_standards_fest,
    setze_feld,
)
from accounti.einstellungen.leser import DatenbankQuelle, mit_quelle
from accounti.einstellungen.pruefung import standards
from accounti.pruefung.journal import lade_journal, pruefe_journal

MANDANT = """mandant:
  name: Muster GmbH
  anschrift: {strasse: Weg 1, plz: "12345", ort: Musterstadt}
  ust_id: DE123456789
  email: rechnung@muster.example
  kontakt: {name: Erika Muster, telefon: "0123", email: e@muster.example}
  bank: {iban: DE89370400440532013000}
"""
# ohne Benutzer, mit K2-Bestätigung (Schritt 9: Stufen und Anträge prüft
# test_einstellungen_antraege)
KW = {
    "person": "erika",
    "grund": "Probe",
    "quelle": "cli",
    "bestaetigung": Bestaetigung(k2=True, verfahren="ohne_benutzer"),
    "berechtigte": lambda recht: None,
}


@pytest.fixture
def db(tmp_path):
    url = f"sqlite:///{tmp_path / 'a.db'}"
    engine, fabrik = session_factory(url)
    init_db(engine)
    yield url, fabrik
    engine.dispose()


def _eintraege(fabrik):
    with fabrik() as s:
        return lade_journal(s, vorgang="einstellung_standards")


def _setze(url, fabrik, pfad, ziel, wert):
    with mit_quelle(DatenbankQuelle(url)), fabrik() as s:
        setze_feld(s, pfad, ziel, wert, **KW)
        s.commit()


def test_erste_version_haelt_standards_fest(db, tmp_path):
    """Vor der ersten Version: je Abschnitt ein Eintrag mit allen Standards (Person
    „accounti“, Grund „Programmstand“), vor dem Eintrag der Version."""
    url, fabrik = db
    pfad = tmp_path / "accounti.yaml"
    pfad.write_text(MANDANT, encoding="utf-8")
    _setze(url, fabrik, pfad, "mandant.rechnung.zahlungsziel_tage", 21)
    eintraege = _eintraege(fabrik)
    mit_wert = {
        a for a, w in standards().items() if any(v is not None for v in w.values())
    }
    assert {e.objekt_id for e in eintraege} == mit_wert
    mandant = next(e for e in eintraege if e.objekt_id == "mandant")
    assert mandant.objekt_typ == "einstellungsstandard"
    assert mandant.person == "accounti" and mandant.grund == "Programmstand"
    assert json.loads(mandant.nachher)["rechnung.zahlungsziel_tage"] == 14
    buchhaltung = json.loads(
        next(e for e in eintraege if e.objekt_id == "buchhaltung").nachher
    )
    assert buchhaltung["skonto_erhalten.19"] == "3736"
    assert buchhaltung["SKR04:kontenrahmen"] == "SKR04"
    with fabrik() as s:
        alle = lade_journal(s)
    version = next(e for e in alle if e.vorgang == "einstellung_geaendert")
    assert all(e.nr < version.nr for e in eintraege)
    _setze(url, fabrik, pfad, "mandant.rechnung.zahlungsziel_tage", 30)
    assert len(_eintraege(fabrik)) == len(eintraege)  # nichts geändert


def test_geaenderter_standard_nur_geaenderte_pfade(db, tmp_path, monkeypatch):
    """Ein Update ändert einen Standard: ``db upgrade`` schreibt nur diesen Pfad
    alt → neu, ein zweiter Lauf nichts."""
    from accounti.cli import app

    url, fabrik = db
    pfad = tmp_path / "accounti.yaml"
    pfad.write_text(MANDANT, encoding="utf-8")
    _setze(url, fabrik, pfad, "mandant.name", "Neu GmbH")
    vorher = len(_eintraege(fabrik))
    echt = standards()
    geaendert = {
        **echt,
        "mandant": {**echt["mandant"], "rechnung.zahlungsziel_tage": 10},
    }
    monkeypatch.setattr(dienst, "standards", lambda: geaendert)
    runner = CliRunner()
    ergebnis = runner.invoke(app, ["db", "upgrade", "--db", url])
    assert ergebnis.exit_code == 0, ergebnis.output
    assert "Standards festgehalten: mandant" in ergebnis.output
    eintraege = _eintraege(fabrik)
    assert len(eintraege) == vorher + 1
    assert json.loads(eintraege[-1].vorher) == {"rechnung.zahlungsziel_tage": 14}
    assert json.loads(eintraege[-1].nachher) == {"rechnung.zahlungsziel_tage": 10}
    ergebnis = runner.invoke(app, ["db", "upgrade", "--db", url])
    assert ergebnis.exit_code == 0, ergebnis.output
    assert "Standards festgehalten" not in ergebnis.output
    assert len(_eintraege(fabrik)) == vorher + 1


def test_ohne_versionen_kein_eintrag(db):
    """Hat die Datenbank keine Version, schreibt ``db upgrade`` nichts."""
    from accounti.cli import app

    url, fabrik = db
    ergebnis = CliRunner().invoke(app, ["db", "upgrade", "--db", url])
    assert ergebnis.exit_code == 0, ergebnis.output
    assert _eintraege(fabrik) == []


def test_journal_pruefen_mit_standard_eintraegen(db):
    """D27: Einträge der Standards tragen nur geänderte Pfade — kein Befund."""
    url, fabrik = db
    echt = standards()
    with fabrik() as s:
        erste = len(halte_standards_fest(s))
        s.commit()
    zweiter = {**echt, "llm": {**echt["llm"], "auto_buchen_schwelle": 0.9}}
    dritter = {**zweiter, "mandant": {**echt["mandant"], "sachkonten_laenge": 6}}
    for stand in (zweiter, dritter, echt):
        with pytest.MonkeyPatch.context() as m, fabrik() as s:
            m.setattr(dienst, "standards", lambda stand=stand: stand)
            halte_standards_fest(s)
            s.commit()
    with fabrik() as s:
        p = pruefe_journal(s)
    assert p.in_ordnung, [b.text for b in p.befunde]
    assert len(_eintraege(fabrik)) == erste + 4  # llm, mandant, beide zurück


def test_standards_unabhaengig_von_datei_und_datenbank(db, tmp_path, monkeypatch):
    """Die Standards hängen weder an der Datei noch an Versionen noch an der
    Umgebung (Betriebs- und Geheimfelder fehlen)."""
    url, fabrik = db
    leer = standards()
    pfad = tmp_path / "accounti.yaml"
    pfad.write_text(MANDANT + "buchhaltung:\n  kontenrahmen: SKR04\n", encoding="utf-8")
    _setze(url, fabrik, pfad, "buchhaltung.bank_konto", "1810")
    monkeypatch.setenv("ACCOUNTI_EVATR_URL", "https://anders.example")
    monkeypatch.setenv("ACCOUNTI_FINTS_PRODUKT_ID", "ANDERS")
    with mit_quelle(DatenbankQuelle(url)):
        assert standards() == leer
    assert not any(k.startswith("url") for k in leer["ustid_pruefung"])
    assert not any("passwort" in k for k in leer["versand"])
    assert "api_key" not in leer["llm"]
