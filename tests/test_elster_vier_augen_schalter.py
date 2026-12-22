"""Vier-Augen für Steuermeldungen: Die Konfiguration kann ``elster.vier_augen`` nur
einschalten, nicht abschalten (gegnerische Prüfung P4c, sicher-1 = verhalten-1 =
fach-1).

``ustva uebermitteln`` und ``ustva dauerfrist --uebermitteln`` prüfen keine Rechte. Eine
eigene ``--config`` mit ``einstellungen.quelle: datei`` bzw. ``festgelegt: [elster]``
und ``vier_augen: false`` schaltete deshalb den Schalter der Datenbank ab — auch mit
Registry und Benutzern —, und eine Freigabe allein trug die echte Abgabe. Jetzt gilt
für Freigabe und Abgabe die jüngste Datenbank-Version ODER der geladene Stand (wie
``auth.cli.streng``). Die zweite Linie (eine erste Freigabe unter dem Schalter trägt nie
allein) prüft ``test_elster_vier_augen``.
"""

from datetime import date, datetime, time

import click
import pytest
from typer.testing import CliRunner

from accounti.cli import app
from accounti.db import init_db, session_factory
from accounti.db.repo_elster import lade_freigaben, lade_uebermittlungen
from accounti.db.repository import lade_posten
from accounti.elster.freigabe import wirksamer_schalter
from accounti.models.auth import Rolle
from accounti.models.elster import Meldeart, Modus
from tests.auth_hilfe import billige_hashes, lege_person_an, setze_schluessel
from tests.elster_hilfe import als_eric
from tests.test_cli_ustva import KONFIG, mit_attrappe, umgebung

runner = CliRunner()
ATTRAPPE = "  uebermittler: attrappe\n  hersteller_id: '12345'\n"
FESTLEGUNG = {
    "quelle_datei": "einstellungen:\n  quelle: datei\n",
    "festgelegt": "einstellungen:\n  festgelegt: [elster]\n",
}
ZWEITE = "erst eine Freigabe — eine zweite Person muss freigeben"
AUS_DB = "Vier-Augen-Prinzip aus der Datenbank-Version"


def text(r):
    """Ausgabe ohne Farben (GITHUB_ACTIONS) und ohne die Umbrüche der Konsole."""
    return " ".join(click.unstyle(r.output).split())


def run(*argumente):
    return runner.invoke(app, list(argumente))


def _url(pfad):
    return f"sqlite:///{pfad.as_posix()}"


def _eigene(tmp_path, festlegung, zusatz=""):
    """Selbst geschriebene Konfiguration: dieselben Mandantendaten, der Abschnitt
    ``elster`` in der Datei festgelegt, ``vier_augen: false``."""
    eigen = tmp_path / "eigen.yaml"
    eigen.write_text(
        KONFIG + ATTRAPPE + zusatz + "  vier_augen: false\n" + FESTLEGUNG[festlegung],
        encoding="utf-8",
    )
    return str(eigen)


def _echte(url, art=Meldeart.USTVA, zeitraum="2026-08"):
    engine, fabrik = session_factory(url)
    with fabrik() as s:
        echte = [
            u
            for u in lade_uebermittlungen(s, art, zeitraum, Modus.ECHT)
            if u.erfolgreich
        ]
        posten = lade_posten(s)
        freigaben = [f.freigegeben_von for f in lade_freigaben(s, art, zeitraum)]
    engine.dispose()
    return echte, posten, freigaben


@pytest.fixture
def leer(tmp_path, monkeypatch):
    """Ohne Registry, ohne Benutzer; ERiC-Doppel statt Attrappe."""
    billige_hashes(monkeypatch)
    setze_schluessel(monkeypatch)
    for name in (
        "ACCOUNTI_DB", "ACCOUNTI_ARCHIV", "ACCOUNTI_GESELLSCHAFT",
        "ACCOUNTI_EINMALCODE", "ACCOUNTI_SYSTEM_DB", "ACCOUNTI_BENUTZER",
    ):  # fmt: skip
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ACCOUNTI_KONFIG", str(tmp_path / "fehlt.yaml"))
    monkeypatch.chdir(tmp_path)
    url, konfig = umgebung(tmp_path)
    mit_attrappe(konfig)
    return url, konfig, als_eric(monkeypatch)


@pytest.fixture
def registry(tmp_path, monkeypatch, leer):
    """Registry mit Gesellschaft a; chef (freigeber, verwalter) und vize (freigeber);
    ``elster.vier_augen`` als Version in der Datenbank eingeschaltet (K2)."""
    url, konfig, eric = leer
    system = _url(tmp_path / "system.db")
    datei = tmp_path / "registry.yaml"
    datei.write_text(
        "gesellschaften:\n"
        f"  systemdatenbank: '{system}'\n"
        "  eintraege:\n"
        "    a:\n"
        "      name: Galerie\n"
        f"      datenbank: '{url}'\n"
        f"      archiv: '{(tmp_path / 'archiv').as_posix()}'\n"
        f"      konfiguration: '{konfig}'\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("ACCOUNTI_KONFIG", str(datei))
    engine, fabrik = session_factory(system)
    init_db(engine)
    jetzt = datetime.now()
    with fabrik() as s:
        personen = {
            "chef": lege_person_an(
                s, "chef", Rolle.FREIGEBER, Rolle.VERWALTER, gesellschaft="a",
                jetzt=jetzt,
            ),
            "vize": lege_person_an(
                s, "vize", Rolle.FREIGEBER, gesellschaft="a", jetzt=jetzt
            ),
        }  # fmt: skip
    engine.dispose()
    monkeypatch.setenv("ACCOUNTI_BENUTZER", "chef")
    monkeypatch.setenv("ACCOUNTI_EINMALCODE", personen["chef"].codes.pop())
    r = run("-g", "a", "einstellungen", "setzen", "elster.vier_augen", "true",
            "--grund", "Kontrolle")  # fmt: skip
    assert r.exit_code == 0, r.output
    monkeypatch.delenv("ACCOUNTI_EINMALCODE")
    return url, konfig, eric, personen


@pytest.mark.parametrize("festlegung", sorted(FESTLEGUNG))
def test_eigene_config_schaltet_vier_augen_mit_registry_nicht_ab(
    tmp_path, monkeypatch, registry, festlegung
):
    """Das Szenario der Prüfer: chef gibt mit Code allein frei; die Abgabe über eine
    eigene Konfiguration (Abschnitt ``elster`` festgelegt, ``vier_augen: false``) sendet
    nichts und bucht keine Zahllast."""
    url, _, eric, p = registry
    periode = ["--period", "2026-08"]
    monkeypatch.setenv("ACCOUNTI_EINMALCODE", p["chef"].codes.pop())
    r = run("-g", "a", "ustva", "freigeben", *periode, "--von", "chef")
    assert r.exit_code == 0, r.output
    assert "Erste Freigabe von chef" in text(r)
    monkeypatch.delenv("ACCOUNTI_EINMALCODE")
    r = run("-g", "a", "ustva", "uebermitteln", *periode, "--test")
    assert r.exit_code == 0, r.output
    r = run("-g", "a", "ustva", "uebermitteln", *periode)
    assert r.exit_code == 1 and ZWEITE in text(r)
    eigen = _eigene(tmp_path, festlegung)
    r = run("-g", "a", "ustva", "uebermitteln", *periode, "--config", eigen)
    assert r.exit_code == 1, r.output
    assert ZWEITE in text(r)
    # knapp, warum: die Datei hat den Schalter aus, die Datenbank an
    assert f"{AUS_DB} (elster.vier_augen)" in text(r)
    assert eric.gesendet == []
    echte, posten, freigaben = _echte(url)
    assert echte == [] and posten == [] and freigaben == ["chef"]
    # die zweite Person — dann geht die Abgabe auch über die eigene Datei
    monkeypatch.setenv("ACCOUNTI_EINMALCODE", p["vize"].codes.pop())
    r = run("-g", "a", "ustva", "freigeben", *periode, "--von", "vize")
    assert r.exit_code == 0 and "Freigegeben von chef und vize" in text(r)
    monkeypatch.delenv("ACCOUNTI_EINMALCODE")
    r = run("-g", "a", "ustva", "uebermitteln", *periode, "--config", eigen)
    assert r.exit_code == 0, r.output
    assert "freigegeben von chef und vize" in text(r)
    assert len(eric.gesendet) == 1


@pytest.mark.parametrize("festlegung", sorted(FESTLEGUNG))
def test_dauerfrist_eigene_config_schaltet_nicht_ab(
    tmp_path, monkeypatch, registry, festlegung
):
    from tests.test_elster_dauerfrist import vorjahr

    url, konfig, eric, p = registry
    with open(konfig, "a", encoding="utf-8") as datei:
        datei.write("  dauerfristverlaengerung: true\n")
    engine, fabrik = session_factory(url)
    with fabrik() as s:
        vorjahr(s, svz="5000.00")
    engine.dispose()
    basis = ["-g", "a", "ustva", "dauerfrist", "--jahr", "2026",
             "--summe-vorjahr", "39000", "--svz-vorjahr", "5000"]  # fmt: skip
    monkeypatch.setenv("ACCOUNTI_EINMALCODE", p["chef"].codes.pop())
    r = run(*basis, "--freigeben", "--von", "chef")
    assert r.exit_code == 0 and "Erste Freigabe von chef" in text(r)
    monkeypatch.delenv("ACCOUNTI_EINMALCODE")
    r = run(*basis, "--uebermitteln")
    assert r.exit_code == 0 and "Erster Lauf" in text(r)  # Testmodus
    r = run(*basis, "--uebermitteln")
    assert r.exit_code == 1 and ZWEITE in text(r)
    eigen = _eigene(tmp_path, festlegung, "  dauerfristverlaengerung: true\n")
    r = run(*basis, "--uebermitteln", "--config", eigen)
    assert r.exit_code == 1, r.output
    assert ZWEITE in text(r) and AUS_DB in text(r)
    assert eric.gesendet == []
    echte, posten, freigaben = _echte(url, Meldeart.DAUERFRIST, "2026")
    assert echte == [] and posten == [] and freigaben == ["chef"]


def test_ohne_registry_und_benutzer_eigene_config(tmp_path, monkeypatch, leer):
    """Ohne Registry und Benutzer: Freigabe und Abgabe über die eigene Datei folgen dem
    Schalter der Datenbank — ``--von`` zählt nicht, die zweite Person meldet sich
    selbst an."""
    url, konfig, eric = leer
    angemeldet = {"name": "anna"}
    monkeypatch.setattr(
        "accounti.elster.freigabe.betriebssystem_benutzer", lambda: angemeldet["name"]
    )
    r = run("einstellungen", "setzen", "elster.vier_augen", "true", "--grund",
            "Kontrolle", "--db", url, "--config", konfig)  # fmt: skip
    assert r.exit_code == 0, r.output
    eigen = _eigene(tmp_path, "quelle_datei")
    aufruf = ["--period", "2026-08", "--db", url, "--config", eigen]
    archiv = ["--archiv", str(tmp_path / "archiv")]
    # vorher: ohne Vermerk freigegeben, dann allein abgegeben
    r = run("ustva", "freigeben", *aufruf, "--von", "Bert")
    assert r.exit_code == 1, r.output
    assert "--von ist mit elster.vier_augen nicht erlaubt" in text(r)
    assert AUS_DB in text(r)
    r = run("ustva", "freigeben", *aufruf)
    assert r.exit_code == 0 and "Erste Freigabe von anna" in text(r)
    assert run("ustva", "uebermitteln", *aufruf, "--test", *archiv).exit_code == 0
    r = run("ustva", "uebermitteln", *aufruf, *archiv)
    assert r.exit_code == 1 and ZWEITE in text(r) and AUS_DB in text(r)
    assert eric.gesendet == []
    angemeldet["name"] = "bert"
    r = run("ustva", "freigeben", *aufruf)
    assert r.exit_code == 0 and "Freigegeben von anna und bert" in text(r)
    r = run("ustva", "uebermitteln", *aufruf, *archiv)
    assert r.exit_code == 0 and "freigegeben von anna und bert" in text(r)
    assert len(eric.gesendet) == 1


def test_mit_benutzern_ohne_registry_eigene_config(tmp_path, monkeypatch, leer):
    """Mit Benutzern in der Gesellschafts-Datenbank, ohne Registry: Der Code bestätigt
    chef; der Schalter kommt trotzdem aus der Datenbank — die Freigabe ist die erste,
    die Abgabe über die eigene Datei bleibt aus."""
    url, konfig, eric = leer
    jetzt = datetime.now()
    engine, fabrik = session_factory(url)
    with fabrik() as s:
        chef = lege_person_an(s, "chef", Rolle.FREIGEBER, Rolle.VERWALTER, jetzt=jetzt)
        lege_person_an(s, "vize", Rolle.FREIGEBER, jetzt=jetzt)
    engine.dispose()
    monkeypatch.setenv("ACCOUNTI_BENUTZER", "chef")
    monkeypatch.setenv("ACCOUNTI_EINMALCODE", chef.codes.pop())
    r = run("einstellungen", "setzen", "elster.vier_augen", "true", "--grund",
            "Kontrolle", "--db", url, "--config", konfig)  # fmt: skip
    assert r.exit_code == 0, r.output
    eigen = _eigene(tmp_path, "festgelegt")
    aufruf = ["--period", "2026-08", "--db", url, "--config", eigen]
    archiv = ["--archiv", str(tmp_path / "archiv")]
    monkeypatch.setenv("ACCOUNTI_EINMALCODE", chef.codes.pop())
    r = run("ustva", "freigeben", *aufruf, "--von", "chef")
    assert r.exit_code == 0, r.output
    assert "Erste Freigabe von chef" in text(r) and AUS_DB in text(r)
    monkeypatch.delenv("ACCOUNTI_EINMALCODE")
    assert run("ustva", "uebermitteln", *aufruf, "--test", *archiv).exit_code == 0
    r = run("ustva", "uebermitteln", *aufruf, *archiv)
    assert r.exit_code == 1 and ZWEITE in text(r)
    assert eric.gesendet == []
    assert _echte(url)[0] == []


def test_eigene_config_lockert_unter_dem_schalter_nur_per_antrag(
    tmp_path, monkeypatch, leer
):
    """Gegenprüfung der Behebung, code-n2: Auch die Stufen nehmen den Schalter der
    Datenbank. Mit einer eigenen Konfiguration (``elster`` festgelegt, ``vier_augen:
    false``) bleiben Schwelle senken und Prüfregeln abschalten Anträge für eine zweite
    Person — wie Freigabe und Abgabe im selben Aufbau."""
    url, konfig, _ = leer
    jetzt = datetime.now()
    engine, fabrik = session_factory(url)
    with fabrik() as s:
        chef = lege_person_an(s, "chef", Rolle.FREIGEBER, Rolle.VERWALTER, jetzt=jetzt)
        lege_person_an(s, "vize", Rolle.FREIGEBER, jetzt=jetzt)
    engine.dispose()
    monkeypatch.setenv("ACCOUNTI_BENUTZER", "chef")
    monkeypatch.setenv("ACCOUNTI_EINMALCODE", chef.codes.pop())
    r = run("einstellungen", "setzen", "elster.vier_augen", "true", "--grund",
            "Kontrolle", "--db", url, "--config", konfig)  # fmt: skip
    assert r.exit_code == 0, r.output
    eigen = _eigene(tmp_path, "festgelegt")
    teil = tmp_path / "pruefung.yaml"
    teil.write_text("abgeschaltet: [steuerschluessel_konto]\n", encoding="utf-8")
    for nr, aenderung in enumerate(
        (
            ["llm.auto_buchen_schwelle", "0.8"],
            ["pruefung", "--datei", str(teil)],
        ),
        start=1,
    ):
        monkeypatch.setenv("ACCOUNTI_EINMALCODE", chef.codes.pop())
        r = run("einstellungen", "setzen", *aenderung, "--grund", "lockern",
                "--db", url, "--config", eigen)  # fmt: skip
        assert r.exit_code == 0, r.output
        assert f"Antrag {nr} angelegt" in text(r)
        assert "gespeichert" not in text(r)
    r = run("einstellungen", "zeigen", "llm", "--db", url, "--config", konfig)
    assert "0.8" not in text(r)
    r = run("einstellungen", "zeigen", "pruefung", "--db", url, "--config", konfig)
    assert "steuerschluessel_konto" not in text(r)


def test_eigene_config_ohne_festlegung_lockert_nur_per_antrag(
    tmp_path, monkeypatch, leer
):
    """Nachprüfung P4c, code-m1: Eine eigene ``--config`` ohne Festlegung, die die
    gesenkte Schwelle bzw. die abgeschaltete Prüfregel schon enthält — ``llm`` und
    ``pruefung`` ohne Version. Der alte Wert kam aus dieser Datei, und ``setzen``
    speicherte die Lockerung ohne Antrag; danach galt sie auch mit der Konfiguration
    der Gesellschaft. Jetzt ein Antrag wie mit der Datei der Gesellschaft."""
    url, konfig, _ = leer
    jetzt = datetime.now()
    engine, fabrik = session_factory(url)
    with fabrik() as s:
        chef = lege_person_an(s, "chef", Rolle.FREIGEBER, Rolle.VERWALTER, jetzt=jetzt)
        lege_person_an(s, "vize", Rolle.FREIGEBER, jetzt=jetzt)
    engine.dispose()
    monkeypatch.setenv("ACCOUNTI_BENUTZER", "chef")
    monkeypatch.setenv("ACCOUNTI_EINMALCODE", chef.codes.pop())
    r = run("einstellungen", "setzen", "elster.vier_augen", "true", "--grund",
            "Kontrolle", "--db", url, "--config", konfig)  # fmt: skip
    assert r.exit_code == 0, r.output
    eigen = tmp_path / "eigen.yaml"
    eigen.write_text(
        KONFIG + ATTRAPPE + "llm:\n  auto_buchen_schwelle: 0.8\n"
        "pruefung:\n  abgeschaltet: [steuerschluessel_konto]\n",
        encoding="utf-8",
    )
    teil = tmp_path / "pruefung.yaml"
    teil.write_text("abgeschaltet: [steuerschluessel_konto]\n", encoding="utf-8")
    for nr, aenderung in enumerate(
        (
            ["llm.auto_buchen_schwelle", "0.8"],
            ["pruefung", "--datei", str(teil)],
        ),
        start=1,
    ):
        monkeypatch.setenv("ACCOUNTI_EINMALCODE", chef.codes.pop())
        r = run("einstellungen", "setzen", *aenderung, "--grund", "lockern",
                "--db", url, "--config", str(eigen))  # fmt: skip
        assert r.exit_code == 0, r.output
        assert f"Antrag {nr} angelegt" in text(r)
        assert "gespeichert" not in text(r)
    r = run("einstellungen", "zeigen", "llm", "--db", url, "--config", konfig)
    assert "0.8" not in text(r)
    r = run("einstellungen", "zeigen", "pruefung", "--db", url, "--config", konfig)
    assert "steuerschluessel_konto" not in text(r)


def test_schalter_nur_in_der_datei_haelt_erst_eine_version_fest(
    tmp_path, monkeypatch, leer
):
    """Grenze (Gegenprüfung der Behebung, tests-doku-n2; Handbuch Kapitel 8, Grenzen):
    Steht ``vier_augen: true`` nur in der Datei der Gesellschaft (keine Version),
    übergeht ihn ohne Registry eine eigene ``--config`` — der Aufrufer ist Betreiber.
    Erst als Version (``einstellungen setzen elster.vier_augen true``) kann ihn keine
    Konfiguration mehr abschalten."""
    url, konfig, eric = leer
    with open(konfig, "a", encoding="utf-8") as datei:
        datei.write("  vier_augen: true\n")
    jetzt = datetime.now()
    engine, fabrik = session_factory(url)
    with fabrik() as s:
        chef = lege_person_an(s, "chef", Rolle.FREIGEBER, Rolle.VERWALTER, jetzt=jetzt)
        lege_person_an(s, "vize", Rolle.FREIGEBER, jetzt=jetzt)
    engine.dispose()
    monkeypatch.setenv("ACCOUNTI_BENUTZER", "chef")
    eigen = _eigene(tmp_path, "festgelegt")
    periode = ["--period", "2026-08", "--db", url]
    monkeypatch.setenv("ACCOUNTI_EINMALCODE", chef.codes.pop())
    r = run("ustva", "freigeben", *periode, "--config", eigen, "--von", "chef")
    assert r.exit_code == 0, r.output
    assert "Freigegeben von chef" in text(r) and "Erste Freigabe" not in text(r)
    # als Version festgehalten: jetzt gilt der Schalter auch für die eigene Datei
    monkeypatch.setenv("ACCOUNTI_EINMALCODE", chef.codes.pop())
    r = run("einstellungen", "setzen", "elster.vier_augen", "true", "--grund",
            "als Version festhalten", "--db", url, "--config", konfig)  # fmt: skip
    assert r.exit_code == 0, r.output
    assert "elster: Version 1 gespeichert" in text(r)
    monkeypatch.setenv("ACCOUNTI_EINMALCODE", chef.codes.pop())
    r = run("ustva", "freigeben", *periode, "--config", eigen, "--von", "chef")
    assert r.exit_code == 0, r.output
    assert "Erste Freigabe von chef" in text(r) and AUS_DB in text(r)
    monkeypatch.delenv("ACCOUNTI_EINMALCODE")
    archiv = ["--archiv", str(tmp_path / "archiv")]
    aufruf = [*periode, "--config", eigen, *archiv]
    assert run("ustva", "uebermitteln", *aufruf, "--test").exit_code == 0
    r = run("ustva", "uebermitteln", *aufruf)
    assert r.exit_code == 1 and ZWEITE in text(r)
    assert eric.gesendet == []


def test_datei_schaltet_ein_auch_wenn_die_datenbank_aus_sagt(
    tmp_path, monkeypatch, leer
):
    """Gegenprobe: Die Konfiguration kann den Schalter einschalten — auch gegen eine
    Datenbank-Version mit ``vier_augen: false``; ohne Festlegung gilt die Version."""
    url, konfig, eric = leer
    monkeypatch.setattr(
        "accounti.elster.freigabe.betriebssystem_benutzer", lambda: "anna"
    )
    with open(konfig, "a", encoding="utf-8") as datei:
        datei.write("  vier_augen: false\n")
    r = run("einstellungen", "uebernehmen", "elster", "--aus-datei", "--grund",
            "Ausgangsstand", "--db", url, "--config", konfig)  # fmt: skip
    assert r.exit_code == 0, r.output
    # die Version sagt aus: ohne --von keine Freigabe
    r = run(
        "ustva", "freigeben", "--period", "2026-08", "--db", url, "--config", konfig
    )
    assert r.exit_code == 2 and "Wer gibt frei? Name angeben (--von)" in text(r)
    assert AUS_DB not in text(r)
    eigen = tmp_path / "eigen.yaml"
    eigen.write_text(
        KONFIG + ATTRAPPE + "  vier_augen: true\n" + FESTLEGUNG["quelle_datei"],
        encoding="utf-8",
    )
    aufruf = ["--period", "2026-08", "--db", url, "--config", str(eigen)]
    r = run("ustva", "freigeben", *aufruf)
    assert r.exit_code == 0 and "Erste Freigabe von anna" in text(r)
    assert AUS_DB not in text(r)
    archiv = ["--archiv", str(tmp_path / "archiv")]
    assert run("ustva", "uebermitteln", *aufruf, "--test", *archiv).exit_code == 0
    r = run("ustva", "uebermitteln", *aufruf, *archiv)
    assert r.exit_code == 1 and ZWEITE in text(r)
    assert eric.gesendet == []


# ---------------------------------------------------------------------------
# wirksamer_schalter: fail-closed
# ---------------------------------------------------------------------------


def test_schalter_ohne_stand_und_ohne_version_wie_geladen():
    assert wirksamer_schalter(False).an is False
    assert wirksamer_schalter(True).an is True
    assert wirksamer_schalter(True).hinweis == ""


def test_schalter_datenbank_nicht_lesbar_gilt_als_an():
    """Lässt sich die Datenbank-Version nicht lesen, gilt der Schalter als an — mit
    einer Meldung ohne den Fehlertext (er kann Adresse oder Pfad nennen)."""
    from accounti.einstellungen.leser import Schnappschuss, mit_schnappschuss

    kaputt = Schnappschuss(fehler="OperationalError: geheim.example:5432 verweigert")
    with mit_schnappschuss(kaputt):
        schalter = wirksamer_schalter(False)
    assert schalter.an is True
    assert "nicht lesbar" in schalter.hinweis
    assert "geheim" not in schalter.hinweis and "5432" not in schalter.hinweis


@pytest.mark.parametrize(
    ("wert", "an"),
    [
        (True, True),
        ("yes", True),
        ("kaputt", True),
        (None, True),
        (False, False),
        ("false", False),
    ],
)
def test_schalter_aus_der_version(wert, an):
    """Was in der Version kein klares Aus ist, schaltet ein (fail-closed)."""
    from accounti.einstellungen.leser import Schnappschuss, Zeile, mit_schnappschuss

    zeile = Zeile("elster", 1, "h", {"vier_augen": wert}, None, "chef", None)
    with mit_schnappschuss(Schnappschuss(versionen={"elster": zeile})):
        schalter = wirksamer_schalter(False)
    assert schalter.an is an
    assert (AUS_DB in schalter.hinweis) is an
    with mit_schnappschuss(Schnappschuss(versionen={"elster": zeile})):
        assert wirksamer_schalter(True).an is True


@pytest.mark.parametrize(
    "daten",
    [
        {"vier_augen": True},
        {"vier_augen": "yes"},
        {"vier_augen": "kaputt"},
        {"vier_augen": None},
        {"vier_augen": False},
        {"vier_augen": "false"},
        {},
    ],
)
def test_stufen_lesen_die_version_wie_freigabe_und_abgabe(daten):
    """code-n2: Die Stufen (``dienst._in_der_version_an``) lesen die Datenbank-Version
    genauso wie ``wirksamer_schalter`` — sonst sähen Lockerung und Abgabe wieder
    verschiedene Schalterstände."""
    from accounti.einstellungen import dienst
    from accounti.einstellungen.leser import Schnappschuss, Zeile, mit_schnappschuss

    zeile = Zeile("elster", 1, "h", daten, None, "chef", None)
    with mit_schnappschuss(Schnappschuss(versionen={"elster": zeile})):
        assert dienst._in_der_version_an("elster.vier_augen") is (
            wirksamer_schalter(False).an
        )


# ---------------------------------------------------------------------------
# Browser: dieselbe Regel für die Konfiguration der Gesellschaft
# ---------------------------------------------------------------------------


def test_web_festlegung_schaltet_nicht_ab(tmp_path, monkeypatch):
    """Legt die Konfiguration der Gesellschaft ``elster`` mit ``vier_augen: false``
    fest, gilt im Browser trotzdem die Datenbank-Version: Die erste Freigabe ist die
    erste von zweien (mit Hinweis)."""
    from accounti.api.dienste import Dienste, einzelne_gesellschaft
    from accounti.einstellungen.dienst import Bestaetigung, setze_feld
    from accounti.einstellungen.leser import DatenbankQuelle, mit_quelle
    from tests.api_hilfe import Uhr, Webwelt, csrf, werte_hash
    from tests.auth_hilfe import SCHLUESSEL

    billige_hashes(monkeypatch)
    url, konfig = umgebung(tmp_path)
    engine, fabrik = session_factory(url)
    with mit_quelle(DatenbankQuelle(url)), fabrik() as s:
        setze_feld(
            s, konfig, "elster.vier_augen", True, grund="Kontrolle", quelle="cli",
            bestaetigung=Bestaetigung(k2=True, verfahren="einmalcode"),
            berechtigte=lambda recht: 2, person="chef",
        )  # fmt: skip
        s.commit()
    engine.dispose()
    with open(konfig, "a", encoding="utf-8") as datei:
        datei.write("  vier_augen: false\n" + FESTLEGUNG["festgelegt"])
    uhr = Uhr(datetime.combine(date.today(), time(9, 0)))
    g = einzelne_gesellschaft(url, str(tmp_path / "archiv"), konfig)
    dienste = Dienste(url, {g.kuerzel: g}, schluessel=lambda: SCHLUESSEL, uhr=uhr)
    welt = Webwelt(None, dienste, uhr)
    welt.person("chef", Rolle.FREIGEBER, gesellschaft="standard")
    client = welt.angemeldet("chef")
    uhr.weiter(30)
    r = client.post(
        "/freigaben/ustva",
        data={
            "csrf": csrf(client),
            "zeitraum": "2026-08",
            "werte_hash": werte_hash(client, "2026-08"),  # umgestellt (P2, S. 13)
            "einmalcode": welt.code("chef"),
        },
    )
    assert r.status_code == 200, r.text
    seite = " ".join(r.text.split())
    assert "Erste Freigabe von chef" in seite
    assert "Datenbank-Version" in seite
    engine, fabrik = session_factory(url)
    with fabrik() as s:
        (f,) = lade_freigaben(s, Meldeart.USTVA, "2026-08")
    engine.dispose()
    assert "vier_augen: erste Freigabe" in f.hinweise


def test_verfahrensdoku_nennt_den_wirksamen_schalter(tmp_path, monkeypatch, leer):
    """Die Verfahrensdokumentation beschreibt, was gilt: Legt die Konfiguration
    ``elster`` mit ``vier_augen: false`` fest, gilt trotzdem die Datenbank-Version."""
    url, konfig, _ = leer
    r = run("einstellungen", "setzen", "elster.vier_augen", "true", "--grund",
            "Kontrolle", "--db", url, "--config", konfig)  # fmt: skip
    assert r.exit_code == 0, r.output
    with open(konfig, "a", encoding="utf-8") as datei:
        datei.write("  vier_augen: false\n" + FESTLEGUNG["festgelegt"])
    ausgabe = tmp_path / "vd.md"
    r = run(
        "verfahrensdoku", "--db", url, "--config", konfig, "--ausgabe", str(ausgabe)
    )
    assert r.exit_code == 0, r.output
    doku = " ".join(ausgabe.read_text(encoding="utf-8").split())
    assert "Dauerfristantrag): Vier-Augen-Prinzip ja" in doku
