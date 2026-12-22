"""Vier-Augen-Prinzip für Steuermeldungen (A125, AK100, D19, N15; Plan 10c P4c,
Schritt 11).

Mit ``elster.vier_augen`` braucht die Abgabe zwei Freigaben derselben Werte von zwei
Personen; als Person zählt der angemeldete bzw. per Einmalcode bestätigte Benutzer,
nie ``--von``. Eine erfolgreiche Abgabe verbraucht alle Freigaben derselben Werte bis
zur genutzten — auch ohne den Schalter (N15).
"""

import json
from datetime import datetime, timedelta

import pytest
from typer.testing import CliRunner

from accounti.belege.archiv import BelegArchiv
from accounti.cli import app
from accounti.db import session_factory
from accounti.db.repo_elster import lade_freigaben, lade_uebermittlungen
from accounti.db.repository import speichere_buchung
from accounti.elster.dauerfrist import (
    berechne_svz,
    gib_dauerfrist_frei,
    uebermittle_dauerfrist,
)
from accounti.elster.freigabe import (
    FreigabeError,
    gib_frei,
    stand_der_freigaben,
    ustva_inhalt,
)
from accounti.elster.konfiguration import lade_elster
from accounti.elster.uebermittlung import UebermittlungError
from accounti.elster.ustva import hat_testlauf, uebermittle
from accounti.models.auth import Rolle
from accounti.models.elster import Meldeart, Modus
from tests.auth_hilfe import billige_hashes
from tests.elster_hilfe import EricDoppel, als_eric
from tests.test_cli_ustva import buchung, mit_attrappe, text, umgebung
from tests.test_elster_dauerfrist import MONATLICH, vorjahr
from tests.test_elster_ustva import JETZT, KONTEXT, _testlauf, vorbereiten

runner = CliRunner()
ZWEITE = "eine zweite Person muss freigeben"
ERSTE = "Erste Freigabe von {} — das Vier-Augen-Prinzip verlangt eine zweite Person"


@pytest.fixture
def db(tmp_path):
    url, konfig = umgebung(tmp_path)
    engine, make_session = session_factory(url)
    yield make_session, lade_elster(konfig), BelegArchiv(tmp_path / "archiv")
    engine.dispose()


def frei(s, einstellungen, von, *, vier_augen=True, minute=0):
    f = gib_frei(
        s,
        vorbereiten(s, einstellungen),
        von,
        jetzt=JETZT + timedelta(minutes=minute),
        vier_augen=vier_augen,
    )
    s.commit()
    return f


def abgabe(s, einstellungen, archiv, eric, *, vier_augen=True, minute=30):
    if not hat_testlauf(s, Meldeart.USTVA, eric.weg):
        _testlauf(s, einstellungen, archiv, eric)
    u = uebermittle(
        s, vorbereiten(s, einstellungen), modus=Modus.ECHT, kontext=KONTEXT,
        uebermittler=eric, archiv=archiv, vier_augen=vier_augen,
        jetzt=JETZT + timedelta(minutes=minute),
    )  # fmt: skip
    s.commit()
    return u


def stand(s, einstellungen, *, vier_augen=True):
    inhalt = ustva_inhalt(vorbereiten(s, einstellungen))
    return stand_der_freigaben(
        s, Meldeart.USTVA, "2026-08", inhalt, vier_augen=vier_augen
    )


def echte(s):
    return [
        u
        for u in lade_uebermittlungen(s, Meldeart.USTVA, "2026-08", Modus.ECHT)
        if u.erfolgreich
    ]


# ---------------------------------------------------------------------------
# Fachlogik (elster.freigabe)
# ---------------------------------------------------------------------------


def test_ohne_schalter_eine_freigabe_wie_bisher(db):
    """AK100: Ohne Schalter genügt eine Freigabe — wie vor 10c."""
    make_session, einstellungen, archiv = db
    assert einstellungen.vier_augen is False  # Standard aus (A125)
    eric = EricDoppel()
    with make_session() as s:
        f = frei(s, einstellungen, "Erika Muster", vier_augen=False)
        # kein Vermerk ohne Schalter (die Hinweise sind die gesehenen Befunde)
        assert not [h for h in json.loads(f.hinweise) if h.startswith("vier_augen")]
        u = abgabe(s, einstellungen, archiv, eric, vier_augen=False)
    assert u.erfolgreich and u.freigabe_id == f.id
    assert u.freigegeben_von == "Erika Muster"
    assert eric.gesendet == [u.datensatz]


def test_erste_freigabe_abgabe_verweigert(db):
    make_session, einstellungen, archiv = db
    eric = EricDoppel()
    with make_session() as s:
        f = frei(s, einstellungen, "anna")
        # die erste Freigabe ist vermerkt (A125)
        assert json.loads(f.hinweise)[-1] == (
            "vier_augen: erste Freigabe – eine zweite Person muss freigeben"
        )
        jetzt = stand(s, einstellungen)
        assert jetzt.personen == ("anna",)
        assert jetzt.fehlt_zweite and not jetzt.freigegeben
        with pytest.raises(UebermittlungError, match=ZWEITE) as fehler:
            abgabe(s, einstellungen, archiv, eric)
        assert "anna" not in str(fehler.value)  # kein Name in der Meldung
        assert echte(s) == []
        assert [u.modus for u in lade_uebermittlungen(s)] == [Modus.PRUEFUNG]
    assert eric.gesendet == []


def test_selbe_person_nicht_zweimal(db):
    make_session, einstellungen, archiv = db
    with make_session() as s:
        frei(s, einstellungen, "anna")
        with pytest.raises(
            FreigabeError, match=f"anna hat bereits freigegeben — {ZWEITE}"
        ):
            frei(s, einstellungen, "anna", minute=1)
        s.rollback()
        assert len(lade_freigaben(s)) == 1
        with pytest.raises(UebermittlungError, match=ZWEITE):
            abgabe(s, einstellungen, archiv, EricDoppel())


def test_freigabe_ohne_schalter_zaehlt_nicht_als_person(db):
    """Vor dem Einschalten trug ``--von`` einen frei gewählten Namen — eine solche
    Freigabe ist keine bestätigte Person und zählt mit dem Schalter nicht (A125)."""
    make_session, einstellungen, archiv = db
    with make_session() as s:
        frei(s, einstellungen, "Bert", vier_augen=False)
        frei(s, einstellungen, "anna", minute=1)
        assert stand(s, einstellungen).personen == ("anna",)
        with pytest.raises(UebermittlungError, match=ZWEITE):
            abgabe(s, einstellungen, archiv, EricDoppel())
        # ohne Schalter zählt sie wie bisher
        assert stand(s, einstellungen, vier_augen=False).personen == ("Bert", "anna")


def test_zweite_person_dann_abgabe(db):
    make_session, einstellungen, archiv = db
    eric = EricDoppel()
    with make_session() as s:
        frei(s, einstellungen, "anna")
        zweite = frei(s, einstellungen, "bert", minute=1)
        assert json.loads(zweite.hinweise)[-1] == (
            "vier_augen: zweite Person – Vier-Augen-Prinzip erfüllt"
        )
        jetzt = stand(s, einstellungen)
        assert jetzt.personen == ("anna", "bert") and jetzt.freigegeben
        assert not jetzt.fehlt_zweite and jetzt.von == "anna und bert"
        u = abgabe(s, einstellungen, archiv, eric)
    assert u.erfolgreich and u.modus is Modus.ECHT
    assert u.freigabe_id == zweite.id and u.freigegeben_von == "anna und bert"
    assert eric.gesendet == [u.datensatz]


def test_freigegeben_von_passt_in_die_spalte(db):
    """``freigegeben_von`` (String(100)) nennt beide Personen — lange Namen gekürzt."""
    make_session, einstellungen, archiv = db
    lang_a, lang_b = "a" * 90, "b" * 90
    with make_session() as s:
        frei(s, einstellungen, lang_a)
        frei(s, einstellungen, lang_b, minute=1)
        u = abgabe(s, einstellungen, archiv, EricDoppel())
    assert u.erfolgreich and len(u.freigegeben_von) <= 100
    erste, zweite = u.freigegeben_von.split(" und ")
    assert erste.startswith("aaa") and erste.endswith("…")
    assert zweite.startswith("bbb") and zweite.endswith("…")


def test_geaenderte_buchung_entwertet_erste_freigabe(db):
    make_session, einstellungen, archiv = db
    with make_session() as s:
        frei(s, einstellungen, "anna")
        speichere_buchung(s, buchung("10001", "8400", "100.00", 3, "19.00"))
        s.commit()
        frei(s, einstellungen, "bert", minute=1)  # andere Werte
        assert stand(s, einstellungen).personen == ("bert",)
        with pytest.raises(UebermittlungError, match=ZWEITE):
            abgabe(s, einstellungen, archiv, EricDoppel())
        frei(s, einstellungen, "anna", minute=2)  # anna sieht die neuen Werte
        u = abgabe(s, einstellungen, archiv, EricDoppel())
    assert u.erfolgreich and u.freigegeben_von == "bert und anna"


def _berichtigt(s, einstellungen, archiv, eric):
    """Erste Abgabe; danach trägt jede Freigabe Kz 10 — dieselben Werte (gleicher
    Hash) können wieder freigegeben werden."""
    frei(s, einstellungen, "Erika Muster", vier_augen=False)
    erste = abgabe(s, einstellungen, archiv, eric, vier_augen=False, minute=5)
    assert erste.erfolgreich and not erste.berichtigt
    assert vorbereiten(s, einstellungen).voranmeldung.berichtigt


def test_eine_abgabe_verbraucht_beide(db):
    """D19: Eine erfolgreiche Abgabe verbraucht alle Freigaben derselben Werte bis
    zur genutzten — eine dritte Person allein erlaubt keine zweite Abgabe."""
    make_session, einstellungen, archiv = db
    eric = EricDoppel()
    with make_session() as s:
        _berichtigt(s, einstellungen, archiv, eric)
        frei(s, einstellungen, "anna", minute=10)
        frei(s, einstellungen, "bert", minute=11)
        zweite = abgabe(s, einstellungen, archiv, eric, minute=12)
        assert zweite.erfolgreich and zweite.berichtigt
        assert stand(s, einstellungen).personen == ()
        frei(s, einstellungen, "carl", minute=13)
        with pytest.raises(UebermittlungError, match=ZWEITE):
            abgabe(s, einstellungen, archiv, eric, minute=14)
        assert len(echte(s)) == 2


def test_ausschalten_belebt_keine_alte_freigabe(db):
    """N15: Nach einer Abgabe mit Schalter bleibt die erste Freigabe verbraucht — auch
    wenn der Schalter danach aus ist (sonst gäbe sie eine zweite Abgabe frei)."""
    make_session, einstellungen, archiv = db
    eric = EricDoppel()
    with make_session() as s:
        _berichtigt(s, einstellungen, archiv, eric)
        frei(s, einstellungen, "anna", minute=10)
        frei(s, einstellungen, "bert", minute=11)
        assert abgabe(s, einstellungen, archiv, eric, minute=12).erfolgreich
        assert stand(s, einstellungen, vier_augen=False).personen == ()
        with pytest.raises(UebermittlungError, match="nicht freigegeben"):
            abgabe(s, einstellungen, archiv, eric, vier_augen=False, minute=13)
        assert len(echte(s)) == 2


NUR_ERSTE = (
    "UStVA 2026-08: erst eine Freigabe unter dem Vier-Augen-Prinzip — eine zweite "
    "Person muss freigeben, oder nach dem Abschalten von elster.vier_augen neu "
    "freigeben"
)


def test_erste_freigabe_unter_dem_schalter_traegt_nie_allein(db):
    """Zweite Linie (Prüfung P4c sicher-1): Die jüngste unverbrauchte Freigabe mit dem
    Vermerk der ersten Freigabe trägt allein keine Abgabe — auch wenn der Schalter
    inzwischen aus ist (sonst schaltete ihn ab, wer abgibt). Ausweg nach dem
    Abschalten: neu freigeben; die neue Freigabe ohne Vermerk ist die jüngste und
    trägt, die Abgabe verbraucht beide (D19)."""
    from accounti.elster.freigabe import offene_freigabe, unverbrauchte

    make_session, einstellungen, archiv = db
    eric = EricDoppel()
    with make_session() as s:
        frei(s, einstellungen, "anna")
        inhalt = ustva_inhalt(vorbereiten(s, einstellungen))
        with pytest.raises(FreigabeError) as fehler:
            offene_freigabe(s, Meldeart.USTVA, "2026-08", inhalt, vier_augen=False)
        assert str(fehler.value) == NUR_ERSTE  # ohne Namen (kann ins Protokoll)
        with pytest.raises(UebermittlungError, match=NUR_ERSTE):
            abgabe(s, einstellungen, archiv, eric, vier_augen=False)
        assert echte(s) == [] and eric.gesendet == []
        neu = frei(s, einstellungen, "anna", vier_augen=False, minute=1)
        u = abgabe(s, einstellungen, archiv, eric, vier_augen=False)
        assert u.erfolgreich and u.freigabe_id == neu.id
        assert u.freigegeben_von == "anna"
        assert unverbrauchte(s, Meldeart.USTVA, "2026-08") == []
    assert eric.gesendet == [u.datensatz]


def test_zwei_personen_unter_dem_schalter_tragen_auch_ausgeschaltet(db):
    """Haben zwei Personen unter dem Schalter freigegeben, trägt die Freigabe auch
    nach dem Abschalten — das Protokoll nennt beide."""
    make_session, einstellungen, archiv = db
    eric = EricDoppel()
    with make_session() as s:
        frei(s, einstellungen, "anna")
        zweite = frei(s, einstellungen, "bert", minute=1)
        u = abgabe(s, einstellungen, archiv, eric, vier_augen=False)
    assert u.erfolgreich and u.freigabe_id == zweite.id
    assert u.freigegeben_von == "anna und bert"


def test_dauerfrist_erste_freigabe_traegt_nie_allein(tmp_path):
    engine, make_session = session_factory(f"sqlite:///{tmp_path / 'd.db'}")
    from accounti.db import init_db

    init_db(engine)
    eric = EricDoppel()
    zeit = datetime(2026, 2, 2, 9, 0)
    try:
        with make_session() as s:
            vorjahr(s, svz="5000.00")
            svz = berechne_svz(s, 2026, MONATLICH)
            gib_dauerfrist_frei(s, svz, "anna", jetzt=zeit, vier_augen=True)
            s.commit()

            def lauf(modus):
                u = uebermittle_dauerfrist(
                    s, svz, modus=modus, kontext=KONTEXT, uebermittler=eric,
                    archiv=BelegArchiv(tmp_path / "archiv"), vier_augen=False,
                    jetzt=zeit,
                )  # fmt: skip
                s.commit()
                return u

            assert lauf(Modus.PRUEFUNG).erfolgreich
            with pytest.raises(UebermittlungError) as fehler:
                lauf(Modus.ECHT)
            assert "erst eine Freigabe unter dem Vier-Augen-Prinzip" in str(
                fehler.value
            )
    finally:
        engine.dispose()
    assert eric.gesendet == []


def test_ohne_schalter_doppelte_freigabe_mit_verbraucht(db):
    """N15 ohne Schalter: Wer dieselben Werte zweimal freigibt, gibt eine Abgabe frei,
    nicht zwei (CHANGELOG „Geändert“)."""
    make_session, einstellungen, archiv = db
    eric = EricDoppel()
    with make_session() as s:
        _berichtigt(s, einstellungen, archiv, eric)
        frei(s, einstellungen, "Erika Muster", vier_augen=False, minute=10)
        frei(s, einstellungen, "Erika Muster", vier_augen=False, minute=11)
        zweite = abgabe(s, einstellungen, archiv, eric, vier_augen=False, minute=12)
        assert zweite.erfolgreich and zweite.berichtigt
        with pytest.raises(UebermittlungError, match="nicht freigegeben"):
            abgabe(s, einstellungen, archiv, eric, vier_augen=False, minute=13)
        assert len(echte(s)) == 2


@pytest.mark.parametrize("vier_augen", [False, True])
def test_gleichzeitige_freigaben_werden_beide_verbraucht(db, vier_augen):
    """tests-1 (D19/N15): Verbraucht wird bis **einschließlich** zum Zeitpunkt der
    genutzten Freigabe — zwei Freigaben derselben Werte mit gleichem Zeitpunkt tragen
    eine Abgabe, nicht zwei (mit Schalter bliebe sonst eine erste Person übrig)."""
    from accounti.elster.freigabe import offene_freigabe, unverbrauchte

    make_session, einstellungen, archiv = db
    eric = EricDoppel()
    personen = ("anna", "bert") if vier_augen else ("Erika Muster", "Erika Muster")
    with make_session() as s:
        for person in personen:
            frei(s, einstellungen, person, vier_augen=vier_augen, minute=10)
        u = abgabe(s, einstellungen, archiv, eric, vier_augen=vier_augen, minute=20)
        assert u.erfolgreich
        assert unverbrauchte(s, Meldeart.USTVA, "2026-08") == []
        inhalt = ustva_inhalt(vorbereiten(s, einstellungen))
        for schalter in (False, True):
            with pytest.raises(FreigabeError, match="ist nicht freigegeben"):
                offene_freigabe(
                    s, Meldeart.USTVA, "2026-08", inhalt, vier_augen=schalter
                )
    assert len(eric.gesendet) == 1


def test_spaetere_freigabe_derselben_werte_bleibt_offen(db):
    """Verbraucht wird bis zur genutzten Freigabe — eine danach erteilte Freigabe
    derselben Werte (Zeitpunkt später) bleibt für die nächste Abgabe."""
    from accounti.elster.freigabe import offene_freigabe

    make_session, einstellungen, archiv = db
    with make_session() as s:
        _berichtigt(s, einstellungen, archiv, EricDoppel())
        frei(s, einstellungen, "Erika Muster", vier_augen=False, minute=10)
        inhalt = ustva_inhalt(vorbereiten(s, einstellungen))
        genutzt = offene_freigabe(
            s, Meldeart.USTVA, "2026-08", inhalt, vier_augen=False
        )
        spaeter = frei(s, einstellungen, "Erika Muster", vier_augen=False, minute=20)
        # eine Abgabe mit der früheren Freigabe (wie zwischen Auswahl und Abgabe)
        from accounti.elster.protokoll import neuer_eintrag, protokolliere

        protokolliere(
            s,
            neuer_eintrag(
                None, art=Meldeart.USTVA, zeitraum="2026-08", modus=Modus.ECHT,
                weg="eric", datensatz="<x/>", erfolgreich=True, ergebnis="übermittelt",
                pruefbericht="{}", freigabe_id=genutzt.id,
            ),
        )  # fmt: skip
        s.commit()
        jetzt = stand(s, einstellungen, vier_augen=False)
    assert [f.id for f in jetzt.freigaben] == [spaeter.id]


def test_dauerfrist_freigeben_und_uebermitteln_ebenso(tmp_path):
    """AK100: Dasselbe gilt für den Dauerfristantrag."""
    engine, make_session = session_factory(f"sqlite:///{tmp_path / 'd.db'}")
    from accounti.db import init_db

    init_db(engine)
    archiv = BelegArchiv(tmp_path / "archiv")
    eric = EricDoppel()
    zeit = datetime(2026, 2, 2, 9, 0)

    def lauf(s, svz, modus=Modus.ECHT, vier_augen=True):
        u = uebermittle_dauerfrist(
            s, svz, modus=modus, kontext=KONTEXT, uebermittler=eric, archiv=archiv,
            vier_augen=vier_augen, jetzt=zeit,
        )  # fmt: skip
        s.commit()
        return u

    try:
        with make_session() as s:
            vorjahr(s, svz="5000.00")
            svz = berechne_svz(s, 2026, MONATLICH)
            erste = gib_dauerfrist_frei(s, svz, "anna", jetzt=zeit, vier_augen=True)
            s.commit()
            assert json.loads(erste.hinweise) == [
                "vier_augen: erste Freigabe – eine zweite Person muss freigeben"
            ]
            lauf(s, svz, Modus.PRUEFUNG)
            with pytest.raises(UebermittlungError, match=ZWEITE):
                lauf(s, svz)
            with pytest.raises(FreigabeError, match="anna hat bereits freigegeben"):
                gib_dauerfrist_frei(
                    s, svz, "anna", jetzt=zeit + timedelta(minutes=1), vier_augen=True
                )
            s.rollback()
            zweite = gib_dauerfrist_frei(
                s, svz, "bert", jetzt=zeit + timedelta(minutes=2), vier_augen=True
            )
            s.commit()
            u = lauf(s, svz)
            assert u.erfolgreich and u.freigabe_id == zweite.id
            assert u.freigegeben_von == "anna und bert"
            # verbraucht — auch ohne Schalter keine zweite Abgabe derselben Werte
            with pytest.raises(UebermittlungError, match="freigeben"):
                lauf(s, svz, vier_augen=False)
    finally:
        engine.dispose()


# ---------------------------------------------------------------------------
# CLI ohne Benutzer: Person ist der Anmeldename (D13), nie --von
# ---------------------------------------------------------------------------


def _cli_umgebung(tmp_path, monkeypatch, vier_augen=True):
    url, konfig = umgebung(tmp_path)
    if vier_augen:
        with open(konfig, "a", encoding="utf-8") as datei:
            datei.write("  vier_augen: true\n")
    mit_attrappe(konfig)
    eric = als_eric(monkeypatch)
    angemeldet = {"name": "anna"}
    monkeypatch.setattr(
        "accounti.elster.freigabe.betriebssystem_benutzer", lambda: angemeldet["name"]
    )
    return url, konfig, angemeldet, eric


def ustva(url, konfig, tmp_path, *argumente):
    archiv = (
        ["--archiv", str(tmp_path / "archiv")] if "uebermitteln" in argumente else []
    )
    return runner.invoke(
        app,
        ["ustva", *argumente, "--period", "2026-08", "--db", url, "--config", konfig]
        + archiv,
    )


def test_von_zaehlt_nicht_als_person(tmp_path, monkeypatch):
    """AK100: ``--von`` zählt mit dem Schalter nicht — es gibt frei, wer am Rechner
    angemeldet ist; ein anderer Name ist ein Fehler (wie ``zahlung.vier_augen``)."""
    url, konfig, angemeldet, _ = _cli_umgebung(tmp_path, monkeypatch)
    r = ustva(url, konfig, tmp_path, "freigeben", "--von", "Bert")
    assert r.exit_code == 1, r.output
    assert "--von ist mit elster.vier_augen nicht erlaubt" in text(r)
    assert "angemeldet ist (anna)" in text(r)
    engine, make_session = session_factory(url)
    with make_session() as s:
        assert lade_freigaben(s) == []
    r = ustva(url, konfig, tmp_path, "freigeben")
    assert r.exit_code == 0, r.output
    assert ERSTE.format("anna") in text(r)
    r = ustva(url, konfig, tmp_path, "freigeben", "--von", "anna")  # = angemeldet
    assert r.exit_code == 1 and f"anna hat bereits freigegeben — {ZWEITE}" in text(r)
    with make_session() as s:
        assert [f.freigegeben_von for f in lade_freigaben(s)] == ["anna"]
    engine.dispose()
    assert angemeldet["name"] == "anna"


def test_cli_zweite_person_dann_abgabe(tmp_path, monkeypatch):
    url, konfig, angemeldet, eric = _cli_umgebung(tmp_path, monkeypatch)
    assert ustva(url, konfig, tmp_path, "freigeben").exit_code == 0
    test = ustva(url, konfig, tmp_path, "uebermitteln", "--test")
    assert test.exit_code == 0, test.output
    r = ustva(url, konfig, tmp_path, "uebermitteln")
    assert r.exit_code == 1 and ZWEITE in text(r)
    assert eric.gesendet == []
    angemeldet["name"] = "bert"
    r = ustva(url, konfig, tmp_path, "freigeben")
    assert r.exit_code == 0, r.output
    assert "Freigegeben von anna und bert" in text(r)
    assert "Erste Freigabe" not in text(r)
    r = ustva(url, konfig, tmp_path, "uebermitteln")
    assert r.exit_code == 0, r.output
    assert "freigegeben von anna und bert" in text(r)
    assert len(eric.gesendet) == 1


def test_cli_ohne_schalter_braucht_von(tmp_path, monkeypatch):
    """Ohne Schalter bleibt ``--von`` wie bisher Pflicht (Name der freigebenden
    Person) — der Anmeldename wird nicht stillschweigend eingesetzt."""
    url, konfig, _, _ = _cli_umgebung(tmp_path, monkeypatch, vier_augen=False)
    r = ustva(url, konfig, tmp_path, "freigeben")
    assert r.exit_code == 2 and "Wer gibt frei? Name angeben (--von)" in text(r)
    r = ustva(url, konfig, tmp_path, "freigeben", "--von", "Erika Muster")
    assert r.exit_code == 0 and "Freigegeben von Erika Muster" in text(r)


def test_cli_dauerfrist_vier_augen(tmp_path, monkeypatch):
    from tests.test_cli_ustva import KONFIG

    als_eric(monkeypatch)
    angemeldet = {"name": "anna"}
    monkeypatch.setattr(
        "accounti.elster.freigabe.betriebssystem_benutzer", lambda: angemeldet["name"]
    )
    konfig = tmp_path / "accounti.yaml"
    konfig.write_text(
        KONFIG
        + "  dauerfristverlaengerung: true\n  vier_augen: true\n"
        + "  uebermittler: attrappe\n  hersteller_id: '12345'\n",
        encoding="utf-8",
    )
    url = f"sqlite:///{tmp_path / 'c.db'}"
    basis = ["ustva", "dauerfrist", "--jahr", "2026", "--db", url]
    basis += ["--config", str(konfig), "--summe-vorjahr", "39000"]
    basis += ["--svz-vorjahr", "5000"]
    archiv = ["--archiv", str(tmp_path / "archiv")]
    r = runner.invoke(app, [*basis, "--freigeben", "--von", "Bert"])
    assert r.exit_code == 1 and "--von ist mit elster.vier_augen" in text(r)
    r = runner.invoke(app, [*basis, "--freigeben"])
    assert r.exit_code == 0, r.output
    assert ERSTE.format("anna") in text(r)
    r = runner.invoke(app, [*basis, "--freigeben"])
    assert r.exit_code == 1 and "anna hat bereits freigegeben" in text(r)
    erster = runner.invoke(app, [*basis, "--uebermitteln", *archiv])
    assert erster.exit_code == 0 and "Erster Lauf" in text(erster)  # Testmodus
    r = runner.invoke(app, [*basis, "--uebermitteln", *archiv])
    assert r.exit_code == 1 and ZWEITE in text(r)
    angemeldet["name"] = "bert"
    r = runner.invoke(app, [*basis, "--freigeben"])
    assert r.exit_code == 0 and "Freigegeben von anna und bert" in text(r)
    r = runner.invoke(app, [*basis, "--uebermitteln", *archiv])
    assert r.exit_code == 0, r.output
    assert "freigegeben von anna und bert" in text(r)


# ---------------------------------------------------------------------------
# CLI mit Benutzern: Person ist, wen der Einmalcode bestätigt
# ---------------------------------------------------------------------------


@pytest.fixture
def mit_benutzern(tmp_path, monkeypatch):
    from tests.auth_hilfe import lege_person_an, setze_schluessel

    billige_hashes(monkeypatch)
    setze_schluessel(monkeypatch)
    monkeypatch.setenv("ACCOUNTI_KONFIG", str(tmp_path / "fehlt.yaml"))
    for name in ("ACCOUNTI_DB", "ACCOUNTI_GESELLSCHAFT", "ACCOUNTI_EINMALCODE"):
        monkeypatch.delenv(name, raising=False)
    url, konfig, _, eric = _cli_umgebung(tmp_path, monkeypatch)
    engine, fabrik = session_factory(url)
    jetzt = datetime.now()
    with fabrik() as s:
        personen = {
            name: lege_person_an(s, name, rolle, jetzt=jetzt)
            for name, rolle in (
                ("chef", Rolle.FREIGEBER),
                ("vize", Rolle.FREIGEBER),
                ("eva", Rolle.BUCHHALTER),
            )
        }
    engine.dispose()
    return url, konfig, personen, eric


def test_mit_benutzern_zaehlt_die_bestaetigte_person(
    tmp_path, monkeypatch, mit_benutzern
):
    """Mit Benutzern zählt, wen der Einmalcode bestätigt (A125) — nicht der
    Anmeldename am Rechner; dieselbe Person auch mit neuem Code nur einmal."""
    url, konfig, p, eric = mit_benutzern
    monkeypatch.setenv("ACCOUNTI_EINMALCODE", p["chef"].codes.pop())
    r = ustva(url, konfig, tmp_path, "freigeben", "--von", "chef")
    assert r.exit_code == 0, r.output
    assert ERSTE.format("chef") in text(r)
    monkeypatch.setenv("ACCOUNTI_EINMALCODE", p["chef"].codes.pop())
    r = ustva(url, konfig, tmp_path, "freigeben", "--von", "chef")
    assert r.exit_code == 1 and "chef hat bereits freigegeben" in text(r)
    monkeypatch.setenv("ACCOUNTI_EINMALCODE", p["eva"].codes.pop())
    r = ustva(url, konfig, tmp_path, "freigeben", "--von", "eva")
    assert r.exit_code == 1  # buchhalter darf nicht freigeben
    monkeypatch.setenv("ACCOUNTI_EINMALCODE", p["vize"].codes.pop())
    r = ustva(url, konfig, tmp_path, "freigeben", "--von", "vize")
    assert r.exit_code == 0, r.output
    assert "Freigegeben von chef und vize" in text(r)
    engine, make_session = session_factory(url)
    with make_session() as s:
        assert [f.freigegeben_von for f in lade_freigaben(s)] == ["chef", "vize"]
    engine.dispose()


def test_dauerfrist_zweite_freigabe_kostet_den_code_nicht(
    tmp_path, monkeypatch, mit_benutzern
):
    """verhalten-5: Wie ``ustva freigeben`` prüft ``dauerfrist --freigeben`` vor dem
    Einmalcode, ob dieselbe Person genau diese Werte schon freigegeben hat — der
    Befehl endet vor der Code-Abfrage, der Code (hier ein Wiederherstellungscode)
    bleibt gültig."""
    url, konfig, p, _ = mit_benutzern
    with open(konfig, "a", encoding="utf-8") as datei:
        datei.write("  dauerfristverlaengerung: true\n")
    basis = ["ustva", "dauerfrist", "--jahr", "2026", "--db", url, "--config"]
    basis += [konfig, "--svz-vorjahr", "5000", "--freigeben", "--von", "chef"]
    monkeypatch.setenv("ACCOUNTI_EINMALCODE", p["chef"].codes.pop())
    r = runner.invoke(app, [*basis, "--summe-vorjahr", "39000"])
    assert r.exit_code == 0 and ERSTE.format("chef") in text(r)
    monkeypatch.setenv("ACCOUNTI_EINMALCODE", p["chef"].codes.pop())
    r = runner.invoke(app, [*basis, "--summe-vorjahr", "39000"])
    assert r.exit_code == 1 and f"chef hat bereits freigegeben — {ZWEITE}" in text(r)
    assert "Einmalcode" not in text(r)
    # derselbe Code gilt noch: chef gibt damit andere Werte frei
    r = runner.invoke(app, [*basis, "--summe-vorjahr", "42000"])
    assert r.exit_code == 0, r.output
    assert ERSTE.format("chef") in text(r)
    engine, make_session = session_factory(url)
    with make_session() as s:
        freigaben = lade_freigaben(s, Meldeart.DAUERFRIST, "2026")
    engine.dispose()
    assert [f.freigegeben_von for f in freigaben] == ["chef", "chef"]
    assert len({f.inhalt_hash for f in freigaben}) == 2


# ---------------------------------------------------------------------------
# Browser
# ---------------------------------------------------------------------------


def test_web_meldung_erste_freigabe(tmp_path, monkeypatch):
    from accounti.api.dienste import Dienste, einzelne_gesellschaft
    from tests.api_hilfe import Uhr, Webwelt, csrf, werte_hash
    from tests.auth_hilfe import SCHLUESSEL

    billige_hashes(monkeypatch)
    url, konfig = umgebung(tmp_path)
    with open(konfig, "a", encoding="utf-8") as datei:
        datei.write("  vier_augen: true\n")
    uhr = Uhr(datetime(2026, 10, 20, 9, 0))
    g = einzelne_gesellschaft(url, str(tmp_path / "archiv"), konfig)
    dienste = Dienste(url, {g.kuerzel: g}, schluessel=lambda: SCHLUESSEL, uhr=uhr)
    welt = Webwelt(None, dienste, uhr)
    welt.person("chef", Rolle.FREIGEBER, gesellschaft="standard")
    welt.person("vize", Rolle.FREIGEBER, gesellschaft="standard")

    clients = {name: welt.angemeldet(name) for name in ("chef", "vize")}

    def freigeben(name):
        client = clients[name]
        uhr.weiter(30)  # jeder Einmalcode nur einmal
        return client.post(
            "/freigaben/ustva",
            data={
                "csrf": csrf(client),
                "zeitraum": "2026-08",
                # umgestellt (Plan P2, Schritt 13): der gesehene Werte-Hash (D9) —
                # ohne Formular (schon freigegeben) aus den Kennziffern der Karte
                "werte_hash": werte_hash(client, "2026-08"),
                "einmalcode": welt.code(name),
            },
        )

    r = freigeben("chef")
    assert r.status_code == 200, r.text
    assert (
        "Erste Freigabe von chef — das Vier-Augen-Prinzip verlangt eine zweite"
        in r.text
    )
    assert "2026-08" in r.text
    r = freigeben("chef")
    assert r.status_code == 409 and "chef hat bereits freigegeben" in r.text
    r = freigeben("vize")
    assert r.status_code == 200, r.text
    assert "freigegeben von chef und vize" in r.text and "2.145,18" in r.text
    r = freigeben("vize")
    assert r.status_code == 409 and "schon freigegeben (von chef und vize)" in r.text
    engine, fabrik = session_factory(url)
    with fabrik() as s:
        freigaben = lade_freigaben(s, Meldeart.USTVA, "2026-08")
    engine.dispose()
    assert [f.freigegeben_von for f in freigaben] == ["chef", "vize"]


def test_cli_namen_maskiert(tmp_path, monkeypatch):
    """Namen kommen aus der Datenbank (ohne Schalter: frei gewähltes ``--von``) — die
    Ausgaben nach Freigabe und Abgabe zeigen Steuerzeichen nur sichtbar (wie P4b)."""
    url, konfig, _, _ = _cli_umgebung(tmp_path, monkeypatch, vier_augen=False)
    name = "Eva‮X"
    r = ustva(url, konfig, tmp_path, "freigeben", "--von", name)
    assert r.exit_code == 0, r.output
    assert "Freigegeben von Eva\\u202eX" in text(r) and "‮" not in r.output
    assert ustva(url, konfig, tmp_path, "uebermitteln", "--test").exit_code == 0
    r = ustva(url, konfig, tmp_path, "uebermitteln")
    assert r.exit_code == 0, r.output
    assert "freigegeben von Eva\\u202eX" in text(r) and "‮" not in r.output


def test_protokoll_namen_maskiert(tmp_path, monkeypatch):
    """``elster protokoll`` setzt die Freigebenden („frei: …“) maskiert in die
    Tabelle wie die übrigen Freitexte — Bidi- und Escape-Zeichen nur sichtbar (offener
    Punkt aus dem Bau P4c)."""
    url, konfig, _, _ = _cli_umgebung(tmp_path, monkeypatch, vier_augen=False)
    name = "Eva‮X\x1b[2JY"
    assert ustva(url, konfig, tmp_path, "freigeben", "--von", name).exit_code == 0
    assert ustva(url, konfig, tmp_path, "uebermitteln", "--test").exit_code == 0
    assert ustva(url, konfig, tmp_path, "uebermitteln").exit_code == 0
    r = runner.invoke(
        app,
        ["elster", "protokoll", "--db", url, "--archiv", str(tmp_path / "archiv")],
        env={"COLUMNS": "250"},
    )
    assert r.exit_code == 0, r.output
    assert "frei: Eva\\u202eX\\x1b[2JY" in text(r)
    assert "‮" not in r.output and "\x1b" not in r.output


# ---------------------------------------------------------------------------
# Verfahrensdokumentation
# ---------------------------------------------------------------------------


def test_verfahrensdoku_nennt_den_schalter(tmp_path):
    """AK100: ``accounti verfahrensdoku`` nennt neben den Zahlungsläufen, ob
    Steuermeldungen zwei Personen brauchen (A125) — und was dann gilt."""
    url, konfig = umgebung(tmp_path)
    ausgabe = tmp_path / "vd.md"
    aufruf = ["verfahrensdoku", "--db", url, "--config", konfig, "--ausgabe"]
    steuer = "Steuermeldungen (Umsatzsteuer-Voranmeldung, Dauerfristantrag): "
    r = runner.invoke(app, [*aufruf, str(ausgabe)])
    assert r.exit_code == 0, r.output
    ohne = ausgabe.read_text(encoding="utf-8")
    assert f"{steuer}Vier-Augen-Prinzip nein" in ohne
    assert "eine Freigabe durch einen Menschen genügt" in " ".join(ohne.split())
    with open(konfig, "a", encoding="utf-8") as datei:
        datei.write("  vier_augen: true\n")
    r = runner.invoke(app, [*aufruf, str(ausgabe)])
    assert r.exit_code == 0, r.output
    mit = " ".join(ausgabe.read_text(encoding="utf-8").split())
    assert f"{steuer}Vier-Augen-Prinzip ja" in mit
    assert "zwei Freigaben derselben Werte von zwei Personen" in mit
    assert "--von zählt nicht als Person" in mit


# ---------------------------------------------------------------------------
# Gesehener Inhalt (P2 Schritt 5, D9, A126): ``gib_frei(gesehen=)``
# ---------------------------------------------------------------------------


def test_gib_frei_mit_gesehen_gleich(db):
    """Stimmt der gesehene Werte-Hash, gibt ``gib_frei`` wie bisher frei — mit und
    ohne Schalter."""
    from accounti.elster.freigabe import inhalt_hash

    make_session, einstellungen, _ = db
    with make_session() as s:
        v = vorbereiten(s, einstellungen)
        werte_hash = inhalt_hash(ustva_inhalt(v))
        f = gib_frei(s, v, "anna", jetzt=JETZT, vier_augen=True, gesehen=werte_hash)
        s.commit()
        g = gib_frei(
            s, vorbereiten(s, einstellungen), "Erika", vier_augen=False,
            gesehen=werte_hash,
        )  # fmt: skip
        s.commit()
        assert [x.inhalt_hash for x in lade_freigaben(s)] == [werte_hash] * 2
    assert f.inhalt_hash == g.inhalt_hash == werte_hash


@pytest.mark.parametrize("vier_augen", [False, True])
def test_gib_frei_mit_gesehen_abweichend_schreibt_nichts(db, vier_augen):
    """Weicht der gesehene Hash ab (eine Buchung kam dazu), folgt
    ``InhaltGeaendertError`` — vor jedem Schreiben: keine Zeile in
    ``steuermeldung_freigaben``, auch keine erste Freigabe unter dem Schalter."""
    from accounti.elster.freigabe import InhaltGeaendertError, inhalt_hash

    make_session, einstellungen, _ = db
    with make_session() as s:
        gesehen = inhalt_hash(ustva_inhalt(vorbereiten(s, einstellungen)))
        speichere_buchung(s, buchung("4930", "70001", "10.00", 9, "1.90"))
        s.commit()
        v = vorbereiten(s, einstellungen)
        assert inhalt_hash(ustva_inhalt(v)) != gesehen
        with pytest.raises(InhaltGeaendertError, match="geändert") as fehler:
            gib_frei(s, v, "anna", jetzt=JETZT, vier_augen=vier_augen, gesehen=gesehen)
        assert isinstance(fehler.value, FreigabeError)
        s.commit()
        assert lade_freigaben(s) == []
        # ohne ``gesehen`` (CLI ohne --gesehen) wie bisher
        gib_frei(s, v, "anna", jetzt=JETZT, vier_augen=vier_augen)
        s.commit()
        assert len(lade_freigaben(s)) == 1


def test_gib_frei_mit_leerem_gesehen_schreibt_nichts(db):
    """Prüfung B, B3: Ein leerer Hash (``--gesehen ""``, etwa aus einem leeren
    jq-Ergebnis) ist kein „nicht geprüft“ — er passt zu keinen Werten, nichts wird
    geschrieben."""
    from accounti.elster.freigabe import InhaltGeaendertError

    make_session, einstellungen, _ = db
    with make_session() as s:
        v = vorbereiten(s, einstellungen)
        with pytest.raises(InhaltGeaendertError, match="geändert"):
            gib_frei(s, v, "anna", jetzt=JETZT, vier_augen=False, gesehen="")
        s.commit()
        assert lade_freigaben(s) == []


def test_speichere_hinweise_unveraendert(db, tmp_path):
    """Die Umbenennung der Hinweisliste (``hinweise_gesehen``) ändert die
    gespeicherten ``hinweise`` nicht: alle Befunde außer Fehlern als
    „schweregrad: text“, in der Reihenfolge der Vorbereitung, dazu der Vermerk."""
    from datetime import date

    from accounti.elster.ustva import bereite_vor
    from accounti.konfiguration import Buchhaltung
    from tests.test_elster_ustva import AUGUST

    make_session, einstellungen, _ = db
    with make_session() as s:
        v = bereite_vor(
            s,
            AUGUST,
            buchhaltung=Buchhaltung(),
            einstellungen=einstellungen,
            konfiguration=str(tmp_path / "accounti.yaml"),  # mit Prüfregeln
            heute=date(2026, 10, 20),
        )
        erwartet = [f"{b.schweregrad.value}: {b.text}" for b in v.befunde]
        assert erwartet and any(h.startswith("warnung: ") for h in erwartet)
        ohne = gib_frei(s, v, "Erika", jetzt=JETZT, vier_augen=False)
        mit = gib_frei(s, v, "anna", jetzt=JETZT, vier_augen=True)
        s.commit()
    assert json.loads(ohne.hinweise) == erwartet
    assert json.loads(mit.hinweise) == [
        *erwartet,
        "vier_augen: erste Freigabe – eine zweite Person muss freigeben",
    ]
