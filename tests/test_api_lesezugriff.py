"""Lesezugriff für die Zähler der Navigation (Spec 10c A5; Plan P1, Schritt 6, B14):
ohne ``init_db``, nur lesend, kurze Fristen, eigener Pool — eine fehlende oder hängende
Datenbank hält weder die Seite noch andere Gesellschaften auf und entsteht nicht neu."""

from __future__ import annotations

import asyncio
import sqlite3
import threading
import time
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from accounti.api.lesezugriff import LeseError, Lesezugriff, verbindung, zaehle
from accounti.db import init_db, session_factory
from tests.pg_hilfe import mit_postgresql, pg_datenbank  # noqa: F401


def _url(pfad: Path) -> str:
    return f"sqlite:///{pfad.as_posix()}"


@pytest.fixture
def db(tmp_path) -> str:
    url = _url(tmp_path / "a.db")
    engine, _ = session_factory(url)
    init_db(engine)
    engine.dispose()
    return url


@pytest.fixture
def lz():
    zugriff = Lesezugriff()
    yield zugriff
    zugriff.schliesse()


def _tabellen(pfad: Path) -> list[str]:
    with sqlite3.connect(pfad) as v:
        return [r[0] for r in v.execute("SELECT name FROM sqlite_master")]


def test_sqlite_nur_lesend(lz, db):
    with lz.sitzung(db) as s:
        assert s.execute(text("SELECT count(*) FROM buchungssaetze")).scalar() == 0
        with pytest.raises(OperationalError, match="readonly"):
            s.execute(text("CREATE TABLE neu (x INTEGER)"))


def test_fehlende_sqlite_datei_wird_nicht_angelegt(lz, tmp_path):
    pfad = tmp_path / "fehlt.db"
    with pytest.raises(LeseError), lz.sitzung(_url(pfad)):
        pass
    assert asyncio.run(zaehle(lz, _url(pfad), {"x": lambda s: 1})) is None
    assert not pfad.exists()


def test_legt_keine_tabelle_an(lz, tmp_path):
    pfad = tmp_path / "leer.db"
    with sqlite3.connect(pfad) as v:
        v.execute("CREATE TABLE fremd (x INTEGER)")
    ergebnis = asyncio.run(
        zaehle(
            lz, _url(pfad), {"fremd": lambda s: s.execute(text("SELECT 7")).scalar()}
        )
    )
    assert ergebnis == {"fremd": 7}
    assert _tabellen(pfad) == ["fremd"]


def test_zaehler_fehler_laesst_die_anderen_stehen(lz, db, caplog):
    def kaputt(s):  # noqa: ANN001, ANN202
        raise RuntimeError("geheim-4711")

    ergebnis = asyncio.run(
        zaehle(
            lz,
            db,
            {"kaputt": kaputt, "gut": lambda s: s.execute(text("SELECT 3")).scalar()},
        )
    )
    assert ergebnis == {"gut": 3}
    assert "RuntimeError" in caplog.text and "geheim-4711" not in caplog.text


def test_frist_bei_haengender_verbindung(lz, tmp_path, db):
    andere = _url(tmp_path / "b.db")
    engine, _ = session_factory(andere)
    init_db(engine)
    engine.dispose()
    frei = threading.Event()
    threads: list[str] = []

    def haengt(s):  # noqa: ANN001, ANN202
        threads.append(threading.current_thread().name)
        frei.wait(10)
        return 1

    async def beide() -> tuple[object, object, float, float]:
        beginn = time.monotonic()
        haengend = asyncio.create_task(zaehle(lz, db, {"x": haengt}, frist=0.5))
        await asyncio.sleep(0.05)
        zweite = await zaehle(lz, andere, {"y": lambda s: 2}, frist=0.5)
        mitte = time.monotonic() - beginn
        return await haengend, zweite, mitte, time.monotonic() - beginn

    try:
        erste, zweite, mitte, dauer = asyncio.run(beide())
    finally:
        frei.set()
    assert erste is None and zweite == {"y": 2}
    assert mitte < 0.5 and dauer < 1.5
    assert threads and threads[0].startswith("zaehler")


def test_teilergebnis_bei_fristablauf(lz, db, caplog):
    """Plan P2, D14/T5: Hängt der zweite Zähler, liefert ``zaehle`` nach der Frist den
    ersten — nur die hängende Zahl fehlt, die Datenbank gilt als erreichbar."""
    frei = threading.Event()

    def haengt(s):  # noqa: ANN001, ANN202
        frei.wait(10)
        return 1

    try:
        beginn = time.monotonic()
        ergebnis = asyncio.run(
            zaehle(lz, db, {"erst": lambda s: 4, "haengt": haengt}, frist=0.5)
        )
        dauer = time.monotonic() - beginn
    finally:
        frei.set()
    assert ergebnis == {"erst": 4}
    assert dauer < 1.5 and "Zeitüberschreitung" in caplog.text


def test_zaehler_ohne_stand_liest_keine_datenbank_einstellungen(lz, db, tmp_path):
    """Plan P2, D14/T5: Im Thread des Lesezugriffs gilt ein Web-Stand ohne Bindung —
    wer Einstellungen ohne ``mit_quelle`` liest, scheitert, statt still die Datei zu
    nehmen; nur seine Zahl fehlt."""
    from accounti.einstellungen.leser import EinstellungsquelleFehlt, lies_abschnitt

    konfig = tmp_path / "k.yaml"
    konfig.write_text("elster:\n  voranmeldungszeitraum: quartal\n", encoding="utf-8")
    gesehen: list[type[BaseException]] = []

    def liest(s):  # noqa: ANN001, ANN202
        try:
            return len(lies_abschnitt(konfig, "elster"))
        except EinstellungsquelleFehlt as fehler:
            gesehen.append(type(fehler))
            raise

    ergebnis = asyncio.run(zaehle(lz, db, {"liest": liest, "gut": lambda s: 2}))
    assert ergebnis == {"gut": 2} and gesehen == [EinstellungsquelleFehlt]


def _zaehlt(s) -> int:  # noqa: ANN001
    return int(s.execute(text("SELECT count(*) FROM buchungssaetze")).scalar())


def test_gesperrte_datenbank_belegt_thread_nur_einmal(lz, db, caplog):
    """Gesamtprüfung P2, SI-7 (D14): Wartet der erste Zähler vergeblich auf eine
    gesperrte Datenbank, versuchen es die übrigen nicht mehr — sonst hielte jeder den
    Thread erneut 2 s, und wenige Aufrufe nähmen gesunden Gesellschaften die Zahlen."""
    aufrufe: list[str] = []

    def zaehler(name: str):  # noqa: ANN202
        def zaehle_echt(s) -> int:  # noqa: ANN001
            aufrufe.append(name)
            return _zaehlt(s)

        return zaehle_echt

    sperre = sqlite3.connect(db.removeprefix("sqlite:///"), isolation_level=None)
    sperre.execute("BEGIN EXCLUSIVE")
    try:
        beginn = time.monotonic()
        ergebnis = asyncio.run(
            zaehle(lz, db, {n: zaehler(n) for n in ("a", "b", "c")}, frist=10)
        )
        dauer = time.monotonic() - beginn
    finally:
        sperre.rollback()
        sperre.close()
    assert ergebnis is None and aufrufe == ["a"]
    assert dauer < 3, dauer
    assert "OperationalError" in caplog.text


def test_fehlende_tabelle_laesst_die_anderen_zaehlen(lz, db):
    """SI-7: Ein anderer Datenbankfehler (Tabelle fehlt) nimmt weiter nur seine Zahl
    weg."""

    def ohne_tabelle(s) -> int:  # noqa: ANN001
        return int(s.execute(text("SELECT count(*) FROM gibt_es_nicht")).scalar())

    assert asyncio.run(zaehle(lz, db, {"fehlt": ohne_tabelle, "gut": _zaehlt})) == {
        "gut": 0
    }


def test_antwortet_nicht_erkennt_sperre_zeitlimit_und_verbindung():
    """SI-7 für PostgreSQL ohne Server: Zeitlimit der Anweisung (57014), Sperre und
    fehlende Verbindung ja, ein Fehler der Anweisung selbst nein."""
    from psycopg import OperationalError as Verbindungsfehler
    from psycopg import errors
    from sqlalchemy.exc import InterfaceError, ProgrammingError

    from accounti.api.datenbankfehler import antwortet_nicht, datenbank_beschaeftigt

    def op(orig: BaseException) -> OperationalError:
        return OperationalError("SELECT 1", {}, orig)

    for orig in (
        errors.QueryCanceled("canceling statement due to statement timeout"),
        errors.LockNotAvailable("lock timeout"),
        errors.AdminShutdown("terminating connection"),
        errors.ConnectionFailure("server closed the connection"),  # 08006 (N-6)
        Verbindungsfehler("connection timeout expired"),
        sqlite3.OperationalError("database is locked"),
    ):
        assert antwortet_nicht(op(orig)), type(orig).__name__
    # SQLAlchemy hat die Verbindung verworfen, gleich mit welcher Art Fehler (N-6)
    getrennt = Exception("connection is closed")
    for verworfen in (True, False):
        fehler = InterfaceError("SELECT 1", {}, getrennt, False, verworfen)
        assert antwortet_nicht(fehler) is verworfen
    assert not antwortet_nicht(op(sqlite3.OperationalError("no such table: x")))
    tabelle = ProgrammingError("SELECT 1", {}, errors.UndefinedTable("fehlt"))
    assert not antwortet_nicht(tabelle)
    assert not antwortet_nicht(RuntimeError("database is locked"))
    # die 503-Seite bleibt bei Sperren — ein Zeitlimit setzen nur die Zähler
    assert not datenbank_beschaeftigt(op(errors.QueryCanceled("timeout")))


def test_schliessen_wartet_nicht_auf_haengende_zaehler(db):
    zugriff = Lesezugriff()
    frei = threading.Event()

    async def starten() -> None:
        aufgabe = asyncio.create_task(
            zaehle(zugriff, db, {"x": lambda s: frei.wait(10)})
        )
        await asyncio.sleep(0.1)
        beginn = time.monotonic()
        zugriff.schliesse()
        assert time.monotonic() - beginn < 0.5
        aufgabe.cancel()

    try:
        asyncio.run(starten())
    finally:
        frei.set()
    assert asyncio.run(zaehle(zugriff, db, {"x": lambda s: 1})) is None


def test_verbindung_mit_fristen():
    sqlite = verbindung("sqlite:////daten/a.db")
    assert sqlite.url.startswith("sqlite:///file:") and "mode=ro" in sqlite.url
    assert sqlite.optionen == {"timeout": 2}
    pg = verbindung("postgresql+psycopg://u:p@h/db")
    assert pg.optionen["connect_timeout"] == 3
    assert "statement_timeout=2000" in pg.optionen["options"]
    assert "default_transaction_read_only=on" in pg.optionen["options"]
    with pytest.raises(LeseError):
        verbindung("sqlite://")


def test_zaehlquelle_postgresql_nur_lesend_mit_zeitlimit(tmp_path, monkeypatch):
    """Gesamtprüfung P2, SI-7 (D14): Die Zählquelle der Dienste bekommt unter
    PostgreSQL dieselben Grenzen wie der Lesezugriff, sonst hielte eine Sperre auf
    ``einstellungen`` den Thread unbegrenzt; ``options`` der Adresse bleiben. Die
    Quelle der Anfragen bleibt, wie sie ist."""
    import sqlalchemy

    from accounti.api.dienste import Dienste, einzelne_gesellschaft

    optionen: list[dict[str, object]] = []

    def merke(_url, *, connect_args, **_kw):  # noqa: ANN001, ANN202
        optionen.append(connect_args)
        raise OperationalError("SELECT 1", {}, Exception("kein Server"))

    monkeypatch.setattr(sqlalchemy, "create_engine", merke)
    url = "postgresql+psycopg://u:p@127.0.0.1:1/x?options=-csearch_path%3Dbuch"
    g = einzelne_gesellschaft(url, str(tmp_path), str(tmp_path / "k.yaml"))
    dienste = Dienste(_url(tmp_path / "system.db"), {g.kuerzel: g})
    optionen.clear()  # der Name der Gesellschaft kam schon aus der Datenbank
    assert dienste.zaehlquelle(g.kuerzel).schnappschuss().fehler
    assert dienste.quelle(g.kuerzel).schnappschuss().fehler
    zaehlend, anfrage = optionen
    assert zaehlend == {
        "connect_timeout": 1,
        "options": "-csearch_path=buch -c statement_timeout=2000 "
        "-c default_transaction_read_only=on",
    }
    assert anfrage == {"connect_timeout": 3}
    assert str(verbindung(url).optionen["options"]).startswith("-csearch_path=buch ")


@mit_postgresql
def test_postgresql_mit_zeitlimits(lz, pg_datenbank):  # noqa: F811
    url = pg_datenbank()
    engine, _ = session_factory(url)
    init_db(engine)
    engine.dispose()
    with lz.sitzung(url) as s:
        assert s.execute(text("SHOW statement_timeout")).scalar() == "2s"
        with pytest.raises(OperationalError):
            s.execute(text("SELECT pg_sleep(3)"))
    with lz.sitzung(url) as s, pytest.raises(Exception, match="read-only"):
        s.execute(text("CREATE TABLE neu (x INTEGER)"))


@mit_postgresql
def test_postgresql_zaehlquelle_mit_zeitlimit(pg_datenbank):  # noqa: F811
    """Gesamtprüfung P2, SI-7: Eine Sperre auf ``einstellungen`` hält den Schnappschuss
    der Zählquelle höchstens bis zum Zeitlimit ihrer Anweisung auf."""
    from accounti.api.dienste import (
        ZAEHLER_QUELLE_ANWEISUNG,
        ZAEHLER_QUELLE_WARTEN,
        neue_zaehlquelle,
    )

    url = pg_datenbank()
    engine, _ = session_factory(url)
    init_db(engine)
    quelle = neue_zaehlquelle(url, behalten=True)
    try:
        assert quelle.schnappschuss().fehler is None
        with engine.connect() as sperre, sperre.begin():
            sperre.execute(text("LOCK TABLE einstellungen IN ACCESS EXCLUSIVE MODE"))
            beginn = time.monotonic()
            ergebnis = quelle.schnappschuss()
            dauer = time.monotonic() - beginn
        assert ergebnis.fehler and "statement timeout" in ergebnis.fehler
        assert dauer < ZAEHLER_QUELLE_WARTEN + ZAEHLER_QUELLE_ANWEISUNG + 1
    finally:
        quelle.schliesse()
        engine.dispose()


@mit_postgresql
def test_zaehler_fuer_unter_postgresql(lz, pg_datenbank, caplog):  # noqa: F811
    """SI-5 (D14): Der Freigaben-Zähler mit Kontext zählt je Gesellschaft nach ihren
    eigenen Einstellungen. Zwei Datenbanken mit derselben Geschichte: monatlich sind
    08 und 09/2026 vorbereitet, vierteljährlich nichts. Sperrt eine fremde Verbindung
    ``einstellungen``, fehlt nur die Freigaben-Zahl (SI-7)."""
    from accounti.api.dienste import neue_zaehlquelle
    from accounti.api.registry import Zaehlkontext
    from accounti.api.seiten.freigaben import freigaben_zaehler
    from accounti.aufgaben.erzeugung import melde_aufgabe
    from accounti.db.repo_aufgaben import anzahl_aufgaben
    from accounti.db.repo_einstellungen import fuege_version_an
    from accounti.models.aufgaben import Objekt
    from tests.meldestand_hilfe import frei, gemeldet

    urls, quellen = {}, {}
    erwartet = {"monat": 2, "quartal": 0}
    for periode in erwartet:
        url = urls[periode] = pg_datenbank()
        engine, fabrik = session_factory(url)
        init_db(engine)
        with fabrik() as s:
            gemeldet(s, "2026-07", frei(s, "2026-07", "anna"))
            gemeldet(s, "2026-Q3", frei(s, "2026-Q3", "anna"))
            melde_aufgabe(s, "beleg_fehlt", Objekt("beleg", "a"), "Beleg fehlt")
            fuege_version_an(
                s,
                "elster",
                {"voranmeldungszeitraum": periode},
                person="erika",
                grund="Probe",
                quelle="cli",
            )
            s.commit()
        engine.dispose()
        quellen[periode] = neue_zaehlquelle(url, behalten=True)

    def zahlen(periode: str) -> dict[str, int] | None:
        kontext = Zaehlkontext(
            "gibt-es-nicht.yaml", quellen[periode], date(2026, 10, 20)
        )
        funktionen = {
            "aufgaben": anzahl_aufgaben,
            "freigaben": freigaben_zaehler(kontext),
        }
        return asyncio.run(zaehle(lz, urls[periode], funktionen))

    engine, _ = session_factory(urls["monat"])
    try:
        with engine.connect() as sperre, sperre.begin():
            sperre.execute(text("LOCK TABLE einstellungen IN ACCESS EXCLUSIVE MODE"))
            assert zahlen("monat") == {"aufgaben": 1}
        # das Zeitlimit der Anweisung beendet den Zähler, nicht erst die Frist der Seite
        assert "Zähler freigaben nicht verfügbar" in caplog.text
        assert "Zeitüberschreitung" not in caplog.text
        for periode, anzahl in erwartet.items():
            assert zahlen(periode) == {"aufgaben": 1, "freigaben": anzahl}, periode
    finally:
        engine.dispose()
        for quelle in quellen.values():
            quelle.schliesse()
