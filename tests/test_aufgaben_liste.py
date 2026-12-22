"""Aufgabenliste als Fachfunktion (Baustein 10c P2, D11; A10, AK62).

Aufgaben über ``aufgaben/erzeugung.py``, Rollen über ``AufgabenEinstellungen.rollen``;
``heute`` ist der 20.11.2026.
"""

from datetime import date, datetime

import pytest
from sqlalchemy import text

from accounti.aufgaben.einstellungen import AufgabenEinstellungen
from accounti.aufgaben.erzeugung import erledige, melde_aufgabe
from accounti.aufgaben.liste import Filter, liste, zaehle_filter
from accounti.db import init_db, session_factory
from accounti.db.repo_aufgaben import anzahl_aufgaben, lade_aufgaben
from accounti.models.aufgaben import AKTIVE_STATUS, Objekt, Prioritaet
from tests.pg_hilfe import mit_postgresql, pg_datenbank  # noqa: F401

HEUTE = date(2026, 11, 20)
EINSTELLUNGEN = AufgabenEinstellungen(
    rollen={"buchhaltung": ["jan", "eva"], "steuer": ["eva"]}
)


def lege_an(s, einstellungen=EINSTELLUNGEN):
    """Sieben Aufgaben; #6 ist erledigt."""

    def neu(objekt, art, faellig, **kw):
        melde_aufgabe(
            s,
            art,
            Objekt("beleg", objekt),
            f"Aufgabe {objekt}",
            faellig_am=faellig,
            einstellungen=einstellungen,
            jetzt=datetime(2026, 11, 1, 9, 0),
            **kw,
        )

    neu("a", "beleg_fehlt", date(2026, 11, 25), zustaendig="jan")  # 1
    neu("b", "beleg_fehlt", date(2026, 11, 18), rolle="buchhaltung")  # 2
    neu("c", "kontierung_pruefen", date(2026, 11, 20))  # 3 gemeinsam
    neu("d", "kontierung_pruefen", date(2026, 11, 10), zustaendig="bert")  # 4
    neu("e", "beleg_fehlt", date(2026, 12, 5), rolle="steuer")  # 5
    neu("f", "beleg_fehlt", date(2026, 11, 1), zustaendig="jan")  # 6
    neu(
        "g",
        "kontierung_pruefen",
        date(2026, 11, 25),
        zustaendig="jan",
        prioritaet=Prioritaet.HOCH,
    )  # 7
    erledige(s, 6, "jan", text="Beleg liegt vor", jetzt=datetime(2026, 11, 2, 9, 0))
    s.commit()


@pytest.fixture
def aufgaben(tmp_path):
    engine, make_session = session_factory(
        f"sqlite:///{(tmp_path / 'aufgaben.db').as_posix()}"
    )
    init_db(engine)
    with make_session() as s:
        lege_an(s)
        yield lade_aufgaben(s)
    engine.dispose()


def nrn(eintraege):
    return [a.nr for a in eintraege]


def test_an_mich_nur_direkt_zugewiesene(aufgaben):
    assert nrn(liste(aufgaben, Filter.AN_MICH, "jan", EINSTELLUNGEN, HEUTE)) == [7, 1]
    assert nrn(liste(aufgaben, Filter.AN_MICH, "bert", EINSTELLUNGEN, HEUTE)) == [4]
    assert liste(aufgaben, Filter.AN_MICH, "eva", EINSTELLUNGEN, HEUTE) == []


def test_an_meine_rolle_ueber_aufgaben_rollen(aufgaben):
    """Ohne die direkt zugewiesenen; die Rollen kommen aus ``aufgaben.rollen``."""
    jan = liste(aufgaben, Filter.AN_MEINE_ROLLE, "jan", EINSTELLUNGEN, HEUTE)
    assert nrn(jan) == [2]
    eva = liste(aufgaben, Filter.AN_MEINE_ROLLE, "eva", EINSTELLUNGEN, HEUTE)
    assert nrn(eva) == [2, 5]
    ohne_rollen = AufgabenEinstellungen()
    assert liste(aufgaben, Filter.AN_MEINE_ROLLE, "eva", ohne_rollen, HEUTE) == []


def test_unzugewiesen_gemeinsame_liste(aufgaben):
    for person in ("jan", "bert", "niemand"):
        treffer = liste(aufgaben, Filter.UNZUGEWIESEN, person, EINSTELLUNGEN, HEUTE)
        assert nrn(treffer) == [3]


def test_ueberfaellig_streng_vor_heute_gleich_wem(aufgaben):
    """``faellig_am < heute``: #3 ist heute fällig, nicht überfällig; #6 ist
    erledigt."""
    treffer = liste(aufgaben, Filter.UEBERFAELLIG, "eva", EINSTELLUNGEN, HEUTE)
    assert nrn(treffer) == [4, 2]
    morgen = liste(
        aufgaben, Filter.UEBERFAELLIG, "eva", EINSTELLUNGEN, date(2026, 11, 21)
    )
    assert nrn(morgen) == [4, 2, 3]


def test_alle_aktiven_ist_standard(aufgaben):
    assert Filter("alle") is Filter.ALLE
    alle = liste(aufgaben, Filter.ALLE, "jan", EINSTELLUNGEN, HEUTE)
    assert nrn(alle) == [4, 2, 3, 7, 1, 5]
    assert all(a.aktiv for a in alle)
    assert [f.value for f in Filter] == [
        "an-mich",
        "an-meine-rolle",
        "unzugewiesen",
        "alle",
        "ueberfaellig",
    ]


@pytest.mark.parametrize(
    ("filter", "erwartet"),
    [
        (Filter.AN_MICH, [7]),
        (Filter.AN_MEINE_ROLLE, []),
        (Filter.UNZUGEWIESEN, [3]),
        (Filter.ALLE, [4, 3, 7]),
        (Filter.UEBERFAELLIG, [4]),
    ],
)
def test_art_schraenkt_jeden_filter_ein(aufgaben, filter, erwartet):
    treffer = liste(
        aufgaben, filter, "jan", EINSTELLUNGEN, HEUTE, art="kontierung_pruefen"
    )
    assert nrn(treffer) == erwartet


def test_sortierung_wie_bisher(aufgaben):
    """Fälligkeit, Priorität (hoch zuerst), Nr — wie ``aufgaben liste`` bisher; ohne
    Fälligkeit ans Ende."""
    bisher = sorted(
        (a for a in aufgaben if a.aktiv),
        key=lambda a: (a.faellig_am or date.max, -a.prioritaet.rang, a.nr),
    )
    assert nrn(liste(aufgaben, Filter.ALLE, "jan", EINSTELLUNGEN, HEUTE)) == nrn(bisher)
    ohne_frist = aufgaben[0].model_copy(update={"faellig_am": None, "nr": 99})
    treffer = liste(
        [ohne_frist, *aufgaben], Filter.AN_MICH, "jan", EINSTELLUNGEN, HEUTE
    )
    assert nrn(treffer) == [7, 1, 99]


def test_zaehle_filter_gleich_laenge_der_listen(aufgaben):
    for person in ("jan", "eva", "bert"):
        for art in (None, "beleg_fehlt"):
            zahlen = zaehle_filter(aufgaben, person, EINSTELLUNGEN, HEUTE, art=art)
            assert list(zahlen) == list(Filter)
            assert zahlen == {
                f: len(liste(aufgaben, f, person, EINSTELLUNGEN, HEUTE, art=art))
                for f in Filter
            }
    assert zaehle_filter(aufgaben, "jan", EINSTELLUNGEN, HEUTE) == {
        Filter.AN_MICH: 2,
        Filter.AN_MEINE_ROLLE: 1,
        Filter.UNZUGEWIESEN: 1,
        Filter.ALLE: 6,
        Filter.UEBERFAELLIG: 2,
    }


@mit_postgresql
def test_filter_und_anzahl_unter_postgresql(aufgaben, pg_datenbank):  # noqa: F811
    """SI-5 (D11): Filter, Reihenfolge, Zahlen und der ``COUNT`` der Navigation sind
    unter PostgreSQL dieselben wie unter SQLite — auch mit einer Aufgabe ohne
    Fälligkeit (NULL), die am Ende steht."""
    engine, make_session = session_factory(pg_datenbank())
    init_db(engine)
    try:
        with make_session() as s:
            lege_an(s)
            gelesen = lade_aufgaben(s)
            for person in ("jan", "eva", "bert"):
                for f in Filter:
                    pg, sqlite = (
                        nrn(liste(a, f, person, EINSTELLUNGEN, HEUTE))
                        for a in (gelesen, aufgaben)
                    )
                    assert pg == sqlite, (person, f)
                assert zaehle_filter(
                    gelesen, person, EINSTELLUNGEN, HEUTE
                ) == zaehle_filter(aufgaben, person, EINSTELLUNGEN, HEUTE)
            assert anzahl_aufgaben(s) == 7
            assert anzahl_aufgaben(s, status=AKTIVE_STATUS) == 6
            melde_aufgabe(
                s,
                "beleg_fehlt",
                Objekt("beleg", "h"),
                "Aufgabe h",
                zustaendig="jan",
                einstellungen=EINSTELLUNGEN,
                jetzt=datetime(2026, 11, 1, 9, 0),
            )
            # neue Aufgaben bekommen immer eine Fälligkeit; die Spalte erlaubt NULL
            s.execute(text("UPDATE aufgaben SET faellig_am = NULL WHERE nr = 8"))
            s.commit()
            s.expire_all()
            ohne_frist = lade_aufgaben(s, status=AKTIVE_STATUS)
            assert {a.nr for a in ohne_frist if a.faellig_am is None} == {8}
            treffer = liste(ohne_frist, Filter.AN_MICH, "jan", EINSTELLUNGEN, HEUTE)
            assert nrn(treffer) == [7, 1, 8]
            assert anzahl_aufgaben(s, status=AKTIVE_STATUS) == 7
    finally:
        engine.dispose()
