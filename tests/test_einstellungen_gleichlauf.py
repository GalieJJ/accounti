"""CLI und Dienst schreiben dasselbe (Baustein 10c P4b, Plan Schritt 17).

``accounti einstellungen setzen`` ist nur eine Hülle um ``einstellungen.dienst``: Mit
denselben Angaben entstehen dieselben Daten, derselbe Hash (Zeit und Person
herausgerechnet, über die ganze Kette) und dieselben Journalvorgänge.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from accounti.cli import app
from accounti.db import init_db, session_factory
from accounti.db.repo_einstellungen import lade_versionen, versionshash
from accounti.db.tabellen_einstellungen import EinstellungRow
from accounti.einstellungen.dienst import (
    Bestaetigung,
    setze_abschnitt,
    setze_feld,
    setze_periodenwert,
)
from accounti.einstellungen.leser import DatenbankQuelle, mit_quelle
from accounti.pruefung.journal import lade_journal
from tests.test_einstellungen_dienst import MANDANT

ELSTER = "elster:\n  voranmeldungszeitraum: monat\n"
ZEIT = datetime(2026, 1, 1)
# (CLI-Argumente, Aufruf des Dienstes) — dieselbe Änderung auf beiden Wegen
SCHRITTE: list[tuple[tuple[str, ...], tuple[str, tuple[Any, ...]]]] = [
    (
        ("mandant.rechnung.zahlungsziel_tage", "21"),
        ("feld", ("mandant.rechnung.zahlungsziel_tage", 21)),
    ),
    (
        ("mandant.kontakt.telefon", "0880"),
        ("feld", ("mandant.kontakt.telefon", "0880")),
    ),
    (
        ("elster.voranmeldungszeitraum", "quartal", "--ab", "2027"),
        ("periode", ("elster.voranmeldungszeitraum", "2027", "quartal")),
    ),
    (
        ("kasse", "--datei", "kasse.yaml"),
        ("abschnitt", ("kasse", {"konto": "1010"})),
    ),
]


@pytest.fixture(autouse=True)
def _umgebung(tmp_path, monkeypatch):
    monkeypatch.setenv("ACCOUNTI_KONFIG", str(tmp_path / "fehlt.yaml"))
    for name in (
        "ACCOUNTI_DB",
        "ACCOUNTI_GESELLSCHAFT",
        "ACCOUNTI_SYSTEM_DB",
        "ACCOUNTI_EINMALCODE",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ACCOUNTI_BENUTZER", "jan")
    monkeypatch.chdir(tmp_path)


def _ordner(wurzel: Path, name: str) -> tuple[str, Path]:
    ordner = wurzel / name
    ordner.mkdir()
    konfig = ordner / "accounti.yaml"
    konfig.write_text(MANDANT + ELSTER, encoding="utf-8")
    (wurzel / "kasse.yaml").write_text("konto: '1010'\n", encoding="utf-8")
    url = f"sqlite:///{ordner / 'a.db'}"
    engine, _ = session_factory(url)
    init_db(engine)
    engine.dispose()
    return url, konfig


def _ueber_cli(url: str, konfig: Path) -> None:
    for argumente, _ in SCHRITTE:
        r = CliRunner().invoke(
            app,
            [
                "einstellungen",
                "setzen",
                *argumente,
                "--grund",
                "Probe",
                "--db",
                url,
                "--config",
                str(konfig),
            ],
        )
        assert r.exit_code == 0, r.output


def _ueber_dienst(url: str, konfig: Path) -> None:
    kw: dict[str, Any] = {
        "person": "jan",
        "grund": "Probe",
        "quelle": "cli",
        "bestaetigung": Bestaetigung(k2=True, verfahren="ohne_benutzer"),
        "berechtigte": lambda recht: None,
    }
    engine, fabrik = session_factory(url)
    for _, (art, werte) in SCHRITTE:
        with mit_quelle(DatenbankQuelle(url), konfig), fabrik() as s:
            if art == "feld":
                setze_feld(s, konfig, *werte, **kw)
            elif art == "periode":
                setze_periodenwert(s, konfig, *werte, **kw)
            else:
                setze_abschnitt(s, konfig, *werte, **kw)
            s.commit()
    engine.dispose()


def _stand(url: str) -> tuple[list[dict[str, Any]], list[tuple[Any, ...]]]:
    """Versionen mit Hash ohne Zeit und Person (über die Kette neu gerechnet) und die
    Journalvorgänge ohne Zeit."""
    engine, fabrik = session_factory(url)
    with fabrik() as s:
        versionen = []
        vorgaenger: dict[str, str] = {}
        for v in lade_versionen(s):
            spalten = {
                c.name: getattr(s.get(EinstellungRow, v.id), c.name)
                for c in EinstellungRow.__table__.columns
            }
            spalten |= {
                "erstellt_am": ZEIT,
                "person": "?",
                "vorgaenger_hash": vorgaenger.get(v.abschnitt, ""),
            }
            ohne = versionshash(spalten)
            vorgaenger[v.abschnitt] = ohne
            versionen.append(
                v.model_dump(exclude={"id", "erstellt_am", "hash", "vorgaenger_hash"})
                | {"hash_ohne_zeit": ohne}
            )
        journal = [
            (
                e.vorgang,
                e.objekt_typ,
                e.objekt_id,
                e.vorher,
                e.nachher,
                e.grund,
                e.bezug,
            )
            + (e.person,)
            for e in lade_journal(s)
            if e.vorgang.startswith("einstellung")
        ]
    engine.dispose()
    return versionen, journal


def test_cli_und_dienst_gleicher_zustand(tmp_path):
    cli = _ordner(tmp_path, "cli")
    dienst = _ordner(tmp_path, "dienst")
    _ueber_cli(*cli)
    _ueber_dienst(*dienst)
    versionen_cli, journal_cli = _stand(cli[0])
    versionen_dienst, journal_dienst = _stand(dienst[0])
    assert len(versionen_cli) == len(SCHRITTE)
    assert versionen_cli == versionen_dienst
    assert {e[0] for e in journal_cli} == {
        "einstellung_geaendert",
        "einstellung_standards",
    }
    assert journal_cli == journal_dienst
