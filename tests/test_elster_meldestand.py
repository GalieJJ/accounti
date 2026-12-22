"""Meldestand nur aus der Datenbank (Baustein 10c P2, D7; T1, T6, F4, F15).

Der Stand eines Zeitraums kommt aus Freigaben und Übermittlungsprotokoll, ohne die
Voranmeldung zu rechnen (A19), und folgt denselben Regeln wie ``offene_freigabe``:
die jüngste unverbrauchte Freigabe, mit dem wirksamen Vier-Augen-Schalter und der
zweiten Linie (eine Freigabe mit Vermerk trägt nur mit einer zweiten Person).
"""

from decimal import Decimal
from uuid import UUID

import pytest
from sqlalchemy import event

from accounti.db import init_db, session_factory
from accounti.db.repo_elster import lade_freigaben, lade_uebermittlungen
from accounti.elster.freigabe import (
    ZWEITE_FEHLT,
    FreigabeError,
    offene_freigabe,
    unverbrauchte,
)
from accounti.elster.meldestand import (
    Meldegeschichte,
    Meldestand,
    lade_geschichte,
    meldestand,
)
from accounti.models.elster import Freigabe, Meldeart, Modus
from tests.meldestand_hilfe import T0, daten, frei, gemeldet
from tests.pg_hilfe import mit_postgresql, pg_datenbank  # noqa: F401

ZR = "2026-09"


@pytest.fixture
def db(tmp_path):
    engine, make_session = session_factory(
        f"sqlite:///{(tmp_path / 'meldestand.db').as_posix()}"
    )
    init_db(engine)
    with make_session() as s:
        yield s, engine
    engine.dispose()


def _stand(s, *, vier_augen, zeitraum=ZR):
    return meldestand(
        lade_geschichte(s, Meldeart.USTVA), zeitraum, vier_augen=vier_augen
    )


@pytest.mark.parametrize("vier_augen", [False, True])
def test_ohne_freigabe_vorbereitet(db, vier_augen):
    s, _ = db
    info = _stand(s, vier_augen=vier_augen)
    assert info.stand is Meldestand.VORBEREITET
    assert info.personen == ()
    assert (info.zahllast, info.freigabe_am, info.freigabe_hash) == (None, None, None)
    assert info.berichtigung is None


def test_eine_freigabe_ohne_schalter_ist_freigegeben(db):
    s, _ = db
    frei(s, ZR, "anna")
    info = _stand(s, vier_augen=False)
    assert info.stand is Meldestand.FREIGEGEBEN
    assert info.personen == ("anna",)


@pytest.mark.parametrize("vier_augen", [False, True])
def test_vermerk_und_eine_person_ist_eine_von_zwei(db, vier_augen):
    """Schalter an: zwei Personen nötig. Schalter aus: die jüngste Freigabe trägt den
    Vermerk, also braucht sie trotzdem eine zweite Person (zweite Linie)."""
    s, _ = db
    frei(s, ZR, "anna", vermerk=True)
    info = _stand(s, vier_augen=vier_augen)
    assert info.stand is Meldestand.EINE_VON_ZWEI
    assert info.personen == ("anna",)


def test_schalter_an_alte_freigabe_ohne_vermerk_ist_vorbereitet(db):
    """T1, F4: Eine Freigabe von vor dem Einschalten (ohne Vermerk) zählt nicht."""
    s, _ = db
    frei(s, ZR, "anna")
    assert _stand(s, vier_augen=True).stand is Meldestand.VORBEREITET
    assert _stand(s, vier_augen=False).stand is Meldestand.FREIGEGEBEN


@pytest.mark.parametrize("vier_augen", [False, True])
@pytest.mark.parametrize("vermerk", [False, True])
@pytest.mark.parametrize("personen", [("anna",), ("anna", "bert")])
def test_gleich_offene_freigabe(db, vier_augen, vermerk, personen):
    """``FREIGEGEBEN`` genau dann, wenn ``offene_freigabe`` mit denselben Werten trägt;
    „1 von 2“ genau dann, wenn sie eine zweite Person verlangt."""
    s, _ = db
    for minute, von in enumerate(personen):
        frei(s, ZR, von, minute, vermerk=vermerk)
    try:
        offene_freigabe(s, Meldeart.USTVA, ZR, daten(ZR), vier_augen=vier_augen)
    except FreigabeError as fehler:
        erwartet = (
            Meldestand.EINE_VON_ZWEI
            if ZWEITE_FEHLT in str(fehler)
            else Meldestand.VORBEREITET
        )
    else:
        erwartet = Meldestand.FREIGEGEBEN
    assert _stand(s, vier_augen=vier_augen).stand is erwartet


def test_zwei_personen_gleicher_hash_freigegeben(db):
    s, _ = db
    frei(s, ZR, "anna", vermerk=True)
    frei(s, ZR, "bert", 1, vermerk=True)
    info = _stand(s, vier_augen=True)
    assert info.stand is Meldestand.FREIGEGEBEN
    assert info.personen == ("anna", "bert")


def test_neuer_hash_zaehlt_neu(db):
    """Andere Werte: Es gilt die jüngste Freigabe; die Personen der alten zählen
    nicht."""
    s, _ = db
    frei(s, ZR, "anna", vermerk=True)
    neu = frei(s, ZR, "bert", 1, vermerk=True, zahllast="1300.00")
    info = _stand(s, vier_augen=True)
    assert info.stand is Meldestand.EINE_VON_ZWEI
    assert info.personen == ("bert",)
    assert info.freigabe_hash == neu.inhalt_hash
    assert info.zahllast == Decimal("1300.00")


def test_echte_abgabe_ist_uebermittelt_und_verbraucht(db):
    s, _ = db
    f = frei(s, ZR, "anna")
    gemeldet(s, ZR, f)
    info = _stand(s, vier_augen=False)
    assert info.stand is Meldestand.UEBERMITTELT
    assert info.berichtigung is None
    assert unverbrauchte(s, Meldeart.USTVA, ZR) == []


def test_pruefmodus_zaehlt_nicht_als_uebermittelt(db):
    s, _ = db
    f = frei(s, ZR, "anna")
    gemeldet(s, ZR, f, 10, modus=Modus.PRUEFUNG)
    gemeldet(s, ZR, f, 11, modus=Modus.TESTFALL)
    gemeldet(s, ZR, f, 12, erfolgreich=False)  # echt, aber gescheitert
    info = _stand(s, vier_augen=False)
    assert info.stand is Meldestand.FREIGEGEBEN
    assert info.personen == ("anna",)


def test_berichtigung_eine_von_zwei_nach_abgabe(db):
    """F15: Nach der Abgabe gibt anna geänderte Werte frei — übermittelt, Berichtigung
    „1 von 2“ mit ihrer Zahllast."""
    s, _ = db
    frei(s, ZR, "anna", vermerk=True)
    zweite = frei(s, ZR, "bert", 1, vermerk=True)
    gemeldet(s, ZR, zweite, 30)
    neu = frei(s, ZR, "anna", 60, vermerk=True, zahllast="1500.00")
    info = _stand(s, vier_augen=True)
    assert info.stand is Meldestand.UEBERMITTELT
    assert info.berichtigung is Meldestand.EINE_VON_ZWEI
    assert info.personen == ("anna",)
    assert info.zahllast == Decimal("1500.00")
    assert info.freigabe_am == neu.zeitpunkt
    frei(s, ZR, "bert", 61, vermerk=True, zahllast="1500.00")
    assert _stand(s, vier_augen=True).berichtigung is Meldestand.FREIGEGEBEN


def test_alte_freigabe_vor_abgabe_ist_keine_berichtigung(db):
    """Eine unverbrauchte Freigabe anderer Werte von vor der Abgabe ist veraltet."""
    s, _ = db
    genutzt = frei(s, ZR, "anna")
    frei(s, ZR, "bert", 1, zahllast="1300.00")
    gemeldet(s, ZR, genutzt, 30)
    assert len(unverbrauchte(s, Meldeart.USTVA, ZR)) == 1
    info = _stand(s, vier_augen=False)
    assert info.stand is Meldestand.UEBERMITTELT
    assert info.berichtigung is None
    assert info.personen == () and info.zahllast is None


def test_zahllast_und_freigabe_am_aus_der_freigabe(db):
    s, _ = db
    f = frei(s, ZR, "anna", 5, zahllast="1234.56")
    info = _stand(s, vier_augen=False)
    assert info.zahllast == Decimal("1234.56")
    assert info.freigabe_am == f.zeitpunkt == T0.replace(minute=5)
    assert info.freigabe_hash == f.inhalt_hash


def test_geschichte_zwei_abfragen_ohne_datensatz(db):
    """T6: Eine Meldeart lädt mit zwei Abfragen — ohne den ELSTER-Datensatz."""
    s, engine = db
    f = frei(s, ZR, "anna")
    gemeldet(s, ZR, f)
    gemeldet(s, "2026-08", None, 40, modus=Modus.PRUEFUNG)
    s.commit()
    abfragen: list[str] = []

    def mitschreiben(_conn, _cursor, sql, *_args):
        abfragen.append(sql)

    event.listen(engine, "before_cursor_execute", mitschreiben)
    try:
        g = lade_geschichte(s, Meldeart.USTVA)
    finally:
        event.remove(engine, "before_cursor_execute", mitschreiben)
    assert len(abfragen) == 2, abfragen
    assert not any("datensatz" in sql.lower() for sql in abfragen), abfragen
    assert [x.id for x in g.freigaben] == [f.id]
    assert [(u.zeitraum, u.modus, u.erfolgreich) for u in g.uebermittlungen] == [
        (ZR, Modus.ECHT, True),
        ("2026-08", Modus.PRUEFUNG, True),
    ]
    assert g.uebermittlungen[0].freigabe_id == f.id


def test_aktiv_nur_mit_freigabe_oder_echter_uebermittlung(db):
    """D6b: Meldeweg über accounti erst mit einer Freigabe oder einer echten
    Übermittlung (auch gescheitert); Prüf- und Testfall-Läufe zählen nicht."""
    s, _ = db
    g = lade_geschichte(s, Meldeart.USTVA)
    assert not g.aktiv and g.erster_zeitraum() is None
    gemeldet(s, "2026-05", modus=Modus.PRUEFUNG)
    gemeldet(s, "2026-04", modus=Modus.TESTFALL)
    g = lade_geschichte(s, Meldeart.USTVA)
    assert not g.aktiv and g.erster_zeitraum() is None
    gemeldet(s, "2026-07", erfolgreich=False)
    g = lade_geschichte(s, Meldeart.USTVA)
    assert g.aktiv and g.erster_zeitraum() == "2026-07"
    frei(s, "2026-Q2", "anna")  # beginnt am 01.04. — vor dem Juli
    assert lade_geschichte(s, Meldeart.USTVA).erster_zeitraum() == "2026-Q2"
    assert not lade_geschichte(s, Meldeart.DAUERFRIST).aktiv
    nur_freigabe = Meldegeschichte(Meldeart.USTVA, tuple(lade_freigaben(s)), ())
    assert nur_freigabe.aktiv and nur_freigabe.erster_zeitraum() == "2026-Q2"


def _unverbrauchte_bisher(s, art, zeitraum) -> list[Freigabe]:
    """``elster.freigabe.unverbrauchte`` vor Plan P2 (Fassung von P4c)."""
    alle = lade_freigaben(s, art, zeitraum)
    nach_id = {f.id: f for f in alle}
    verbraucht: set[UUID] = set()
    for u in lade_uebermittlungen(s, art, zeitraum, Modus.ECHT):
        if not u.erfolgreich or u.freigabe_id is None:
            continue
        verbraucht.add(u.freigabe_id)
        genutzt = nach_id.get(u.freigabe_id)
        if genutzt is None:
            continue
        verbraucht |= {
            f.id
            for f in alle
            if f.inhalt_hash == genutzt.inhalt_hash and f.zeitpunkt <= genutzt.zeitpunkt
        }
    return [f for f in alle if f.id not in verbraucht]


def test_unverbrauchte_unveraendert(db):
    """``unverbrauchte`` rechnet über die reine Hilfsfunktion ``_unverbrauchte`` —
    dasselbe Ergebnis wie vorher, auch mit Fehlschlag, Prüflauf, fremder Freigabe-ID
    und späterer Freigabe derselben Werte."""
    from accounti.db.repo_elster import lade_uebermittlungen_kurz
    from accounti.elster.freigabe import _unverbrauchte

    s, _ = db
    anna = frei(s, ZR, "anna")
    bert = frei(s, ZR, "bert", 1)
    carl = frei(s, ZR, "carl", 2, zahllast="1300.00")
    gemeldet(s, ZR, bert, 30)  # verbraucht anna und bert (gleiche Werte, nicht später)
    dora = frei(s, ZR, "dora", 40)  # gleiche Werte, nach der Abgabe
    gemeldet(s, ZR, carl, 41, erfolgreich=False)
    gemeldet(s, ZR, carl, 42, modus=Modus.PRUEFUNG)
    fremd = Freigabe(
        art=Meldeart.USTVA,
        zeitraum=ZR,
        inhalt_hash="x",
        werte="{}",
        freigegeben_von="eva",
    )
    gemeldet(s, ZR, fremd, 43)  # Freigabe-ID ohne Freigabe in der Tabelle
    frei(s, "2026-10", "anna", 50)  # anderer Zeitraum
    erwartet = _unverbrauchte_bisher(s, Meldeart.USTVA, ZR)
    assert [f.id for f in erwartet] == [carl.id, dora.id]
    assert unverbrauchte(s, Meldeart.USTVA, ZR) == erwartet
    rein = _unverbrauchte(
        lade_freigaben(s, Meldeart.USTVA, ZR),
        lade_uebermittlungen_kurz(s, Meldeart.USTVA, ZR),
    )
    assert rein == erwartet
    assert anna.id not in {f.id for f in rein}


def test_dauerfrist_zeitraum_ist_das_jahr(db):
    """Bei der Sondervorauszahlung ist der Zeitraum das Jahr
    (``elster/dauerfrist.py``)."""
    s, _ = db
    f = frei(s, "2027", "anna", art=Meldeart.DAUERFRIST)
    g = lade_geschichte(s, Meldeart.DAUERFRIST)
    assert g.aktiv and g.erster_zeitraum() == "2027"
    info = meldestand(g, "2027", vier_augen=False)
    assert info.stand is Meldestand.FREIGEGEBEN and info.freigabe_hash == f.inhalt_hash
    assert meldestand(g, "2026", vier_augen=False).stand is Meldestand.VORBEREITET


def _verlauf(s) -> list[tuple]:
    """Eine Geschichte in Schritten: vorbereitet, „1 von 2“, freigegeben, geprüft,
    übermittelt, Berichtigung „1 von 2“ und freigegeben — je Schritt der Stand und ob
    ``offene_freigabe`` die Werte trägt."""
    ergebnis = []

    def schritt(zahllast: str = "1200.00") -> None:
        s.commit()
        info = _stand(s, vier_augen=True)
        try:
            offene_freigabe(s, Meldeart.USTVA, ZR, daten(ZR, zahllast), vier_augen=True)
            traegt = True
        except FreigabeError:
            traegt = False
        ergebnis.append(
            (
                info.stand.value,
                info.berichtigung.value if info.berichtigung else None,
                info.personen,
                info.zahllast,
                info.freigabe_am,
                traegt,
            )
        )

    schritt()
    frei(s, ZR, "anna", vermerk=True)
    schritt()
    zweite = frei(s, ZR, "bert", 1, vermerk=True)
    schritt()
    gemeldet(s, ZR, zweite, 20, modus=Modus.PRUEFUNG)
    schritt()
    gemeldet(s, ZR, zweite, 30)
    schritt()
    frei(s, ZR, "anna", 60, vermerk=True, zahllast="1500.00")
    schritt("1500.00")
    frei(s, ZR, "bert", 61, vermerk=True, zahllast="1500.00")
    schritt("1500.00")
    return ergebnis


@mit_postgresql
def test_geschichte_und_stand_unter_postgresql(db, pg_datenbank):  # noqa: F811
    """SI-5 (D7): Dieselbe Geschichte ergibt unter PostgreSQL denselben Stand wie unter
    SQLite, und „freigegeben“ heißt in beiden: ``offene_freigabe`` trägt."""
    unter_sqlite = _verlauf(db[0])
    engine, make_session = session_factory(pg_datenbank())
    init_db(engine)
    try:
        with make_session() as s:
            unter_postgresql = _verlauf(s)
    finally:
        engine.dispose()
    assert unter_postgresql == unter_sqlite
    assert [(stand, b, traegt) for stand, b, _, _, _, traegt in unter_postgresql] == [
        ("vorbereitet", None, False),
        ("eine_von_zwei", None, False),
        ("freigegeben", None, True),
        ("freigegeben", None, True),
        ("uebermittelt", None, False),
        ("uebermittelt", "eine_von_zwei", False),
        ("uebermittelt", "freigegeben", True),
    ]
