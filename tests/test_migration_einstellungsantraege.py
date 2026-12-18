"""Migration ``REV`` (Baustein 10c P4b): Trigger für ``einstellungsantraege``.

Ein Antrag ändert sich auch für rohes SQL nur einmal — aus „offen“ in einen Status, nur
Status und Entscheidungsfelder —, wird nie gelöscht und nie ersetzt
(``schutz.nur_entscheiden_sql``). Die Migration bringt nur Trigger; ``db upgrade``
erkennt ihren Schritt an den Tabellen mit Trigger (``upgrade._merkmale``).

Alle Tests hängen an ``REV`` und ``VOR`` aus dem ``ScriptDirectory`` (Wächter
``tests/test_migration_regeln.py``, Plan G-M1).
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import pytest
from typer.testing import CliRunner

from accounti.cli import app
from tests.pg_hilfe import mit_postgresql
from tests.pg_hilfe import pg_datenbank as pg_datenbank  # noqa: F401 (Fixture)
from tests.test_migration_web import WURZEL, alembic, bestand, ok

REV = "7741b6c9930b"
TRIGGER = {
    "einstellungsantraege_nur_entscheiden",
    "einstellungsantraege_nie_loeschen",
    "einstellungsantraege_kein_ersetzen",
}
ANTRAG = (
    "INSERT INTO einstellungsantraege (aenderungen, inhalt_hash, grund, "
    "antragsteller, erstellt_am, gueltig_bis, kontrolle, recht, felder, status) "
    "VALUES ('[]', 'h', 'g', 'jan', '2026-11-04 10:00:00', '2026-11-11 10:00:00', "
    "'zahlung.vier_augen', 'zahlung_freigeben', '[]', 'offen')"
)
runner = CliRunner()


def _skripte():  # noqa: ANN202
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    return ScriptDirectory.from_config(Config(str(WURZEL / "alembic.ini")))


def _vor() -> str:
    vor = _skripte().get_revision(REV).down_revision
    assert isinstance(vor, str)
    return vor


VOR = _vor()


@pytest.fixture(autouse=True)
def _umgebung(tmp_path, monkeypatch):
    monkeypatch.setenv("ACCOUNTI_KONFIG", str(tmp_path / "fehlt.yaml"))
    for name in ("ACCOUNTI_DB", "ACCOUNTI_GESELLSCHAFT", "ACCOUNTI_SYSTEM_DB"):
        monkeypatch.delenv(name, raising=False)


def _trigger(db: Path) -> set[str]:
    with sqlite3.connect(db) as v:
        return {
            n
            for (n,) in v.execute(
                "SELECT name FROM sqlite_master WHERE type='trigger' "
                "AND tbl_name='einstellungsantraege'"
            )
        }


def _geschuetzt(db: Path) -> None:
    with sqlite3.connect(db) as v:
        v.execute(ANTRAG)
        v.commit()
        for sql in (
            "UPDATE einstellungsantraege SET antragsteller = 'mallory'",
            "UPDATE einstellungsantraege SET status = 'offen'",
            "DELETE FROM einstellungsantraege",
            "REPLACE INTO einstellungsantraege SELECT * FROM einstellungsantraege",
        ):
            with pytest.raises(sqlite3.DatabaseError, match="Einstellungsantrag"):
                v.execute(sql)
        v.execute("UPDATE einstellungsantraege SET status = 'abgelaufen'")
        assert set(
            v.execute("SELECT antragsteller, status FROM einstellungsantraege")
        ) == {("jan", "abgelaufen")}


def test_ein_kopf(tmp_path):
    from accounti.db import SCHEMA_STAND

    assert ok(alembic(tmp_path / "x.db", "heads")).count("(head)") == 1
    skripte = _skripte()
    assert skripte.get_heads() == [SCHEMA_STAND]
    vorfahren = [r.revision for r in skripte.iterate_revisions(SCHEMA_STAND, "base")]
    assert vorfahren.index(VOR) == vorfahren.index(REV) + 1
    assert VOR == "83dfa5750c7f"  # P4a: die Tabelle kam dort ohne Trigger


def test_upgrade_auf_bestand(tmp_path):
    db = tmp_path / "alt.db"
    bestand(db)
    ok(alembic(db, "upgrade", VOR))
    with sqlite3.connect(db) as v:  # ein Antrag aus P4a bleibt erhalten
        v.execute(ANTRAG)
    assert _trigger(db) == set()
    ok(alembic(db, "upgrade", REV))
    assert _trigger(db) == TRIGGER
    with sqlite3.connect(db) as v:
        assert v.execute("SELECT count(*) FROM einstellungsantraege").fetchone() == (1,)
        assert v.execute("SELECT count(*) FROM buchungssaetze").fetchone() == (1,)
        v.execute("DELETE FROM einstellungsantraege WHERE false")  # leer: geht
    _geschuetzt(db)
    ok(alembic(db, "upgrade", "head"))
    assert "No new upgrade operations detected" in ok(alembic(db, "check"))


def test_migration_nutzt_die_werte_der_tabelle():
    """Eigene Konstanten in der Migration — gleich denen der Tabelle."""
    from accounti.db import tabellen_einstellungen as tabelle

    modul = _skripte().get_revision(REV).module
    assert modul.TRIGGER_TEXT == tabelle.ANTRAG_TRIGGER_TEXT
    assert modul.FEST == tabelle.ANTRAG_FEST
    offen, *ende = tabelle.ANTRAGSSTATUS
    assert (offen, tuple(ende)) == (modul.OFFEN, modul.ENDE)


def test_init_db_vor_der_migration_bringt_keine_trigger(tmp_path):
    """Die Tabelle gibt es seit ``VOR`` — ``init_db`` legt sie nicht neu an, ihr
    ``after_create`` feuert nicht; erst die Migration bringt die Trigger."""
    from accounti.db import init_db, session_factory

    db = tmp_path / "alt.db"
    ok(alembic(db, "upgrade", VOR))
    engine, _ = session_factory(f"sqlite:///{db}")
    init_db(engine)
    engine.dispose()
    assert _trigger(db) == set()
    ok(alembic(db, "upgrade", REV))
    assert _trigger(db) == TRIGGER


def test_downgrade_und_wieder_hinauf_mit_antraegen(tmp_path):
    """Das Downgrade entfernt nur Trigger — Anträge bleiben, es geht auch mit Zeilen."""
    db = tmp_path / "alt.db"
    ok(alembic(db, "upgrade", REV))
    with sqlite3.connect(db) as v:
        v.execute(ANTRAG)
    ok(alembic(db, "downgrade", VOR))
    assert _trigger(db) == set()
    with sqlite3.connect(db) as v:
        assert v.execute("SELECT count(*) FROM einstellungsantraege").fetchone() == (1,)
    ok(alembic(db, "upgrade", REV))
    assert _trigger(db) == TRIGGER
    ok(alembic(db, "upgrade", "head"))
    assert "No new upgrade operations detected" in ok(alembic(db, "check"))


def test_db_upgrade_ohne_vermerk_auf_vor_holt_die_trigger_nach(tmp_path):
    """Ohne Vermerk auf dem Stand ``VOR``: Der Schritt ``REV`` hat keine Tabellen und
    Spalten — ``db upgrade`` erkennt an den fehlenden Triggern, dass er fehlt, leitet
    ``VOR`` ab und führt ``REV`` aus (sonst hielte es ``REV`` für erledigt)."""
    db = tmp_path / "alt.db"
    ok(alembic(db, "upgrade", VOR))
    with sqlite3.connect(db) as v:
        v.execute("DROP TABLE alembic_version")
    r = runner.invoke(
        app, ["db", "upgrade", "--db", f"sqlite:///{db}"], env={"COLUMNS": "250"}
    )
    assert r.exit_code == 0, r.output
    assert f"abgeleitet: {VOR}" in r.output
    assert _trigger(db) == TRIGGER
    _geschuetzt(db)


def test_db_upgrade_ohne_vermerk_nach_init_db_leitet_rev_ab(tmp_path):
    """Neue Datenbank über ``init_db`` (Tabellen und Trigger aus ``after_create``),
    Vermerk verloren — ``db upgrade`` leitet ``REV`` (oder einen Nachfolger) ab."""
    from accounti.db import init_db, session_factory

    db = tmp_path / "neu.db"
    engine, _ = session_factory(f"sqlite:///{db}")
    init_db(engine)
    engine.dispose()
    assert _trigger(db) == TRIGGER
    with sqlite3.connect(db) as v:
        v.execute("DROP TABLE alembic_version")
    r = runner.invoke(
        app, ["db", "upgrade", "--db", f"sqlite:///{db}"], env={"COLUMNS": "250"}
    )
    assert r.exit_code == 0, r.output
    (abgeleitet,) = re.findall(r"Stand aus dem Schema abgeleitet: (\w+)", r.output)
    kette = [x.revision for x in _skripte().iterate_revisions(abgeleitet, "base")]
    assert REV in kette
    assert "No new upgrade operations detected" in ok(alembic(db, "check"))


@mit_postgresql
def test_postgresql_rundlauf(pg_datenbank):  # noqa: F811
    """PostgreSQL: hinauf mit Funktion und Triggern, zurück (Funktion weg, Anträge
    bleiben), wieder hinauf."""
    from sqlalchemy import create_engine, text

    url = pg_datenbank()
    ok(alembic(url, "upgrade", VOR))
    engine = create_engine(url)
    abfrage = text(
        "SELECT t.tgname FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid "
        "WHERE c.relname = 'einstellungsantraege' AND NOT t.tgisinternal"
    )
    funktion = text(
        "SELECT count(*) FROM pg_proc WHERE proname = 'accounti_einstellungsantrag'"
    )
    try:
        with engine.begin() as v:
            v.execute(text(ANTRAG))
        ok(alembic(url, "upgrade", REV))
        with engine.connect() as v:
            assert set(v.execute(abfrage).scalars()) == {
                "einstellungsantraege_nur_entscheiden",
                "einstellungsantraege_nicht_leeren",
            }
            assert v.execute(funktion).scalar() == 1
        ok(alembic(url, "upgrade", "head"))
        assert "No new upgrade operations detected" in ok(alembic(url, "check"))
        ok(alembic(url, "downgrade", VOR))
        with engine.connect() as v:
            assert set(v.execute(abfrage).scalars()) == set()
            assert v.execute(funktion).scalar() == 0
            assert (
                v.execute(text("SELECT count(*) FROM einstellungsantraege")).scalar()
                == 1
            )
        ok(alembic(url, "upgrade", REV))
        with engine.connect() as v:
            assert v.execute(funktion).scalar() == 1
    finally:
        engine.dispose()


@mit_postgresql
def test_postgresql_db_upgrade_ohne_vermerk_erkennt_den_trigger_schritt(
    pg_datenbank,  # noqa: F811
):
    """PostgreSQL (Prüfung P4b tests-11): ``upgrade._mit_trigger`` liest die Trigger aus
    ``pg_trigger``. Ohne Vermerk auf ``VOR`` leitet ``db upgrade`` ``VOR`` ab und holt
    nur die Trigger nach; ohne Vermerk auf ``REV`` leitet es ``REV`` ab (sähe es die
    Trigger nicht, hielte es ``REV`` für offen)."""
    from sqlalchemy import create_engine, text

    abfrage = text(
        "SELECT t.tgname FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid "
        "WHERE c.relname = 'einstellungsantraege' AND NOT t.tgisinternal"
    )
    erwartet = {
        "einstellungsantraege_nur_entscheiden",
        "einstellungsantraege_nicht_leeren",
    }
    for stand, trigger_vorher in ((VOR, set()), (REV, erwartet)):
        url = pg_datenbank()
        ok(alembic(url, "upgrade", stand))
        engine = create_engine(url)
        try:
            with engine.begin() as v:
                v.execute(text("DROP TABLE alembic_version"))
                assert set(v.execute(abfrage).scalars()) == trigger_vorher
            r = runner.invoke(
                app, ["db", "upgrade", "--db", url], env={"COLUMNS": "250"}
            )
            assert r.exit_code == 0, r.output
            assert f"abgeleitet: {stand}" in r.output, r.output
            with engine.connect() as v:
                assert set(v.execute(abfrage).scalars()) == erwartet
            assert "No new upgrade operations detected" in ok(alembic(url, "check"))
        finally:
            engine.dispose()
