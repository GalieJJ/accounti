"""``accounti einstellungen`` (Baustein 10c P4b, Schritt 12; Spec A49, AK24 CLI-Teil,
AK30 CLI-Teil, AK79; Plan D12, D13, D17, N7, N14).

Schreibende Befehle brauchen mit eingerichteten Benutzern ``VERWALTEN`` und immer den
Einmalcode (in der CLI gibt es keinen Verwaltungsmodus); Anträge bestätigt eine zweite
Person mit dem Recht der Kontrolle und eigenem Code. Ohne Benutzer läuft alles wie
bisher (Person bei K3: der Anmeldename). Lesende Befehle prüfen nicht.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy.orm import Session, sessionmaker
from typer.testing import CliRunner

from accounti.cli import app
from accounti.db import init_db, session_factory
from accounti.db.repo_einstellungen import lade_antraege, lade_versionen
from accounti.einstellungen.leser import DatenbankQuelle, mit_quelle
from accounti.konfiguration import lade_firma
from accounti.models.auth import Rolle
from accounti.pruefung.journal import lade_journal
from tests.auth_hilfe import billige_hashes, lege_person_an, setze_schluessel
from tests.test_einstellungen_antraege import ZAHLUNG
from tests.test_einstellungen_dienst import MANDANT

runner = CliRunner()


@pytest.fixture(autouse=True)
def _umgebung(monkeypatch, tmp_path):
    billige_hashes(monkeypatch)
    monkeypatch.setenv("ACCOUNTI_KONFIG", str(tmp_path / "fehlt.yaml"))
    for name in (
        "ACCOUNTI_DB",
        "ACCOUNTI_GESELLSCHAFT",
        "ACCOUNTI_EINMALCODE",
        "ACCOUNTI_BENUTZER",
        "ACCOUNTI_SYSTEM_DB",
        "ACCOUNTI_SCHLUESSEL",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)  # nie die Standarddatenbank des Arbeitsordners


@dataclass
class Welt:
    url: str
    fabrik: sessionmaker[Session]
    ordner: Path
    konfig: Path

    def schreibe(self, text: str) -> Path:
        self.konfig.write_text(text, encoding="utf-8")
        return self.konfig

    def run(self, *argumente: str, eingabe: str | None = None, env=None):
        return runner.invoke(
            app,
            [*argumente, "--db", self.url, "--config", str(self.konfig)],
            input=eingabe,
            env={"COLUMNS": "250", **(env or {})},
        )

    def versionen(self, abschnitt: str | None = None) -> list:
        with self.fabrik() as s:
            return lade_versionen(s, abschnitt)

    def antraege(self) -> list:
        with self.fabrik() as s:
            return lade_antraege(s)

    def journal(self, vorgang: str = "einstellung_geaendert") -> list:
        with self.fabrik() as s:
            return lade_journal(s, vorgang=vorgang)

    def person(self, name: str, *rollen: Rolle):
        with self.fabrik() as s:
            return lege_person_an(s, name, *rollen, jetzt=datetime.now())


@pytest.fixture
def welt(tmp_path) -> Welt:
    url = f"sqlite:///{tmp_path / 'a.db'}"
    engine, fabrik = session_factory(url)
    init_db(engine)
    w = Welt(url, fabrik, tmp_path, tmp_path / "accounti.yaml")
    w.schreibe(MANDANT)
    yield w
    engine.dispose()


def text(r) -> str:
    return " ".join(r.output.split())


# ---------------------------------------------------------------------------
# setzen, zeigen, verlauf
# ---------------------------------------------------------------------------


def test_setzen_mit_grund_neue_version(welt):
    """AK24 (CLI-Teil): Die neue Version wirkt im nächsten Befehl — in ``zeigen`` und
    in ``lade_firma``; das Journal nennt die Person."""
    r = welt.run(
        "einstellungen",
        "setzen",
        "mandant.rechnung.zahlungsziel_tage",
        "21",
        "--grund",
        "Probe",
        env={"ACCOUNTI_BENUTZER": "jan"},
    )
    assert r.exit_code == 0, r.output
    assert "mandant: Version 1 gespeichert" in text(r)
    (v,) = welt.versionen("mandant")
    assert v.daten["rechnung"]["zahlungsziel_tage"] == 21
    assert (v.person, v.grund, v.quelle) == ("jan", "Probe", "cli")
    (eintrag,) = welt.journal()
    assert eintrag.person == "jan" and eintrag.grund == "Probe"
    r = welt.run("einstellungen", "zeigen", "mandant")
    assert r.exit_code == 0, r.output
    assert "zahlungsziel_tage: 21" in r.output
    with mit_quelle(DatenbankQuelle(welt.url)):
        assert lade_firma(welt.konfig).zahlungsziel_tage == 21


def test_setzen_ohne_grund_fehler(welt):
    r = welt.run("einstellungen", "setzen", "mandant.rechnung.zahlungsziel_tage", "21")
    assert r.exit_code != 0
    assert "--grund" in r.output
    r = welt.run(
        "einstellungen",
        "setzen",
        "mandant.rechnung.zahlungsziel_tage",
        "21",
        "--grund",
        "  ",
    )
    assert r.exit_code == 1, r.output
    assert "Grund fehlt" in text(r)
    assert welt.versionen() == []


def test_k2_ohne_code_scheitert(welt, monkeypatch):
    """AK79: Mit Benutzern fehlt der Code bzw. ist falsch → Exit 1, keine Version."""
    setze_schluessel(monkeypatch)
    welt.person("anna", Rolle.VERWALTER)
    monkeypatch.setenv("ACCOUNTI_BENUTZER", "anna")
    befehl = ["einstellungen", "setzen", "mandant.ust_id", "DE987654321"]
    r = welt.run(*befehl, "--grund", "Probe", eingabe="")
    assert r.exit_code == 1, r.output
    r = welt.run(*befehl, "--grund", "Probe", env={"ACCOUNTI_EINMALCODE": "000000"})
    assert r.exit_code == 1, r.output
    assert "Einmalcode falsch" in text(r)
    assert welt.versionen() == []


def test_k2_mit_code_und_recht(welt, monkeypatch):
    setze_schluessel(monkeypatch)
    anna = welt.person("anna", Rolle.VERWALTER)
    bert = welt.person("bert", Rolle.FREIGEBER)
    befehl = ["einstellungen", "setzen", "mandant.ust_id", "DE987654321"]
    # ohne das Recht VERWALTEN: abgewiesen, bevor ein Code gebraucht wird
    r = welt.run(
        *befehl,
        "--grund",
        "Probe",
        env={"ACCOUNTI_BENUTZER": "bert", "ACCOUNTI_EINMALCODE": bert.codes[0]},
    )
    assert r.exit_code == 1, r.output
    assert "darf" in text(r) and "Einstellungen" in text(r)
    r = welt.run(
        *befehl,
        "--grund",
        "Probe",
        env={"ACCOUNTI_BENUTZER": "anna", "ACCOUNTI_EINMALCODE": anna.codes.pop()},
    )
    assert r.exit_code == 0, r.output
    (v,) = welt.versionen("mandant")
    assert v.person == "anna" and v.daten["ust_id"] == "DE987654321"
    (eintrag,) = welt.journal()
    assert eintrag.person == "anna"  # bestätigt, nicht „(ungeprüft)“


def test_fachfehler_vor_dem_code(welt, monkeypatch):
    """Ein Fachfehler kommt vor der Code-Abfrage — der Code bleibt unverbraucht
    (Fachprobe wie in 10a)."""
    setze_schluessel(monkeypatch)
    anna = welt.person("anna", Rolle.VERWALTER)
    code = anna.codes.pop()
    env = {"ACCOUNTI_BENUTZER": "anna", "ACCOUNTI_EINMALCODE": code}
    r = welt.run(
        "einstellungen",
        "setzen",
        "mandant.rechnung.zahlungsziel_tage",
        "viele",
        "--grund",
        "Probe",
        env=env,
    )
    assert r.exit_code == 1, r.output
    assert "zahlungsziel_tage" in text(r)
    r = welt.run(
        "einstellungen",
        "setzen",
        "mandant.rechnung.zahlungsziel_tage",
        "21",
        "--grund",
        "Probe",
        env=env,
    )
    assert r.exit_code == 0, r.output  # derselbe Code gilt noch


def test_festgelegt_abgewiesen(welt):
    """AK79: ein in der Datei festgelegter Abschnitt ist hier nicht änderbar."""
    welt.schreibe(MANDANT + "einstellungen:\n  festgelegt: [mandant]\n")
    r = welt.run(
        "einstellungen",
        "setzen",
        "mandant.rechnung.zahlungsziel_tage",
        "21",
        "--grund",
        "Probe",
    )
    assert r.exit_code == 1, r.output
    assert "festgelegt" in text(r)
    assert welt.versionen() == []


def test_wert_als_skalar_text_vorrang(welt):
    """D17: Erwartet das Modell Text, gilt der Text wörtlich (``1200`` bleibt
    ``"1200"``); sonst der YAML-Wert (``21`` ist eine Zahl)."""
    welt.schreibe(MANDANT + "buchhaltung:\n  kontenrahmen: SKR03\n")
    r = welt.run(
        "einstellungen", "setzen", "buchhaltung.bank_konto", "1200", "--grund", "g"
    )
    assert r.exit_code == 0, r.output
    (v,) = welt.versionen("buchhaltung")
    assert v.daten["bank_konto"] == "1200"
    r = welt.run(
        "einstellungen", "setzen", "mandant.kontakt.telefon", "0880", "--grund", "g"
    )
    assert r.exit_code == 0, r.output
    (v,) = welt.versionen("mandant")
    assert v.daten["kontakt"]["telefon"] == "0880"
    r = welt.run(
        "einstellungen",
        "setzen",
        "mandant.rechnung.zahlungsziel_tage",
        "21",
        "--grund",
        "g",
    )
    assert r.exit_code == 0, r.output
    assert welt.versionen("mandant")[-1].daten["rechnung"]["zahlungsziel_tage"] == 21


def test_liste_nur_ueber_datei(welt, tmp_path):
    """Listen und Zuordnungen gehen nur über ``--datei`` (A49, D17)."""
    welt.schreibe(MANDANT + ZAHLUNG)
    r = welt.run(
        "einstellungen", "setzen", "zahlung.freigeber", "[anna, eva]", "--grund", "g"
    )
    assert r.exit_code == 1, r.output
    assert "--datei" in text(r)
    teil = tmp_path / "zahlung.yaml"
    # weniger Freigeber: keine Lockerung, eine Version
    teil.write_text(
        "zahlung:\n  vier_augen: true\n  freigeber: [anna]\n  hoechstbetrag: 1000\n",
        encoding="utf-8",
    )
    r = welt.run(
        "einstellungen", "setzen", "zahlung", "--datei", str(teil), "--grund", "g"
    )
    assert r.exit_code == 0, r.output
    (v,) = welt.versionen("zahlung")
    assert v.daten["freigeber"] == ["anna"]
    # ohne den Abschnittsnamen als obersten Schlüssel ebenso
    teil.write_text(
        "vier_augen: true\nfreigeber: [anna]\nhoechstbetrag: 500\n", encoding="utf-8"
    )
    r = welt.run(
        "einstellungen", "setzen", "zahlung", "--datei", str(teil), "--grund", "g"
    )
    assert r.exit_code == 0, r.output
    assert welt.versionen("zahlung")[-1].daten["hoechstbetrag"] == 500


def test_ab_fuer_periodenwert(welt):
    """D14: ``--ab`` für Periodenfelder; frühere Zeiträume behalten ihren Wert."""
    welt.schreibe(MANDANT + "elster:\n  voranmeldungszeitraum: monat\n")
    r = welt.run(
        "einstellungen",
        "setzen",
        "elster.voranmeldungszeitraum",
        "quartal",
        "--ab",
        "2027",
        "--grund",
        "Bescheid",
    )
    assert r.exit_code == 0, r.output
    (v,) = welt.versionen("elster")
    assert v.daten["voranmeldungszeitraum"] == {"2026": "monat", "2027": "quartal"}
    r = welt.run(
        "einstellungen",
        "setzen",
        "mandant.rechnung.zahlungsziel_tage",
        "21",
        "--ab",
        "2027",
        "--grund",
        "g",
    )
    assert r.exit_code == 1, r.output
    assert "Periodenfeld" in text(r)


def test_datei_mit_anker_abgewiesen(welt, tmp_path):
    teil = tmp_path / "mandant.yaml"
    teil.write_text(
        "mandant:\n  name: &n Muster GmbH\n  kontakt: {name: *n}\n", encoding="utf-8"
    )
    r = welt.run(
        "einstellungen", "setzen", "mandant", "--datei", str(teil), "--grund", "g"
    )
    assert r.exit_code == 1, r.output
    assert "Anker" in text(r) or "Alias" in text(r)
    assert welt.versionen() == []
    teil.write_bytes(b"mandant:\n  name: " + b"x" * (65 * 1024) + b"\n")
    r = welt.run(
        "einstellungen", "setzen", "mandant", "--datei", str(teil), "--grund", "g"
    )
    assert r.exit_code == 1, r.output
    assert "64" in text(r)
    assert welt.versionen() == []


def test_eigener_platzhalter_abgewiesen(welt):
    """H1: ein ``${…}``, das nicht so in der Datei steht, gäbe Umgebungsvariablen
    preis — abgewiesen, keine Version."""
    r = welt.run(
        "einstellungen", "setzen", "versand.betreff", "x ${HOME}", "--grund", "g"
    )
    assert r.exit_code == 1, r.output
    assert "Platzhalter" in text(r)
    assert welt.versionen() == []


def test_ohne_benutzer_wie_bisher(welt):
    """Ohne Benutzer kein Code; Person ist ``ACCOUNTI_BENUTZER`` bzw. der
    Anmeldename (wie bisher)."""
    r = welt.run(
        "einstellungen",
        "setzen",
        "mandant.ust_id",
        "DE987654321",
        "--grund",
        "g",
        env={"ACCOUNTI_BENUTZER": "erika"},
    )
    assert r.exit_code == 0, r.output
    assert welt.versionen("mandant")[0].person == "erika"


def test_mit_gesellschaft_eigene_datenbank(tmp_path, monkeypatch):
    """Mit Registry schreibt ``-g b`` in die Datenbank von b und liest deren
    Konfiguration; a bleibt unberührt."""
    from tests.gesellschaft_hilfe import zwei_gesellschaften

    u = zwei_gesellschaften(tmp_path)
    monkeypatch.setenv("ACCOUNTI_KONFIG", str(u.registry))
    r = runner.invoke(
        app,
        [
            "-g",
            "b",
            "einstellungen",
            "setzen",
            "mandant.rechnung.zahlungsziel_tage",
            "30",
            "--grund",
            "g",
        ],
    )
    assert r.exit_code == 0, r.output
    for kuerzel, anzahl in (("a", 0), ("b", 1)):
        engine, fabrik = session_factory(u.db[kuerzel])
        with fabrik() as s:
            assert len(lade_versionen(s, "mandant")) == anzahl, kuerzel
        engine.dispose()
    r = runner.invoke(app, ["-g", "b", "einstellungen", "zeigen", "mandant"])
    assert r.exit_code == 0, r.output
    assert "Beta Rahmen KG" in r.output and "zahlungsziel_tage: 30" in r.output
    r = runner.invoke(app, ["-g", "a", "einstellungen", "zeigen", "mandant"])
    assert "Alpha Papier GmbH" in r.output and "zahlungsziel_tage: 30" not in r.output


def test_hilfe_ohne_gesellschaft(tmp_path, monkeypatch):
    """Paket A: Die Hilfe braucht keine Gesellschaft — auch bei mehreren."""
    from tests.gesellschaft_hilfe import zwei_gesellschaften

    u = zwei_gesellschaften(tmp_path)
    monkeypatch.setenv("ACCOUNTI_KONFIG", str(u.registry))
    for befehl in (
        ["einstellungen", "--help"],
        ["einstellungen", "setzen", "--help"],
        ["einstellungen", "antraege", "bestaetigen", "--help"],
        ["einstellungen", "geheimnis", "setzen", "--help"],
    ):
        r = runner.invoke(app, befehl, env={"COLUMNS": "250"})
        assert r.exit_code == 0, (befehl, r.output)
        assert "Usage" in r.output and "--gesellschaft angeben" not in r.output


def test_zeigen_mit_herkunft_und_json(welt):
    welt.schreibe(MANDANT + "buchhaltung:\n  kontenrahmen: SKR03\n")
    r = welt.run(
        "einstellungen",
        "setzen",
        "mandant.rechnung.zahlungsziel_tage",
        "21",
        "--grund",
        "Probe",
        env={"ACCOUNTI_BENUTZER": "jan"},
    )
    assert r.exit_code == 0, r.output
    r = welt.run("einstellungen", "zeigen", "--herkunft")
    assert r.exit_code == 0, r.output
    heute = date.today().strftime("%d.%m.%Y")
    assert f"# mandant: Datenbank, Version 1 vom {heute}, jan" in r.output
    assert f"# buchhaltung: Datei {welt.konfig}" in r.output
    assert "Muster GmbH" in r.output
    r = welt.run("einstellungen", "zeigen", "mandant", "--json")
    assert r.exit_code == 0, r.output
    daten = json.loads(r.output)
    assert daten["mandant"]["daten"]["rechnung"]["zahlungsziel_tage"] == 21
    assert daten["mandant"]["herkunft"]["art"] == "datenbank"
    assert daten["mandant"]["herkunft"]["version"] == 1
    r = welt.run("einstellungen", "zeigen", "database")
    assert r.exit_code == 1, r.output
    assert "Betriebsabschnitt" in text(r)
    r = welt.run("einstellungen", "zeigen", "gibtsnicht")
    assert r.exit_code == 1, r.output


def test_verlauf_alt_neu_ohne_geheimnis(welt, monkeypatch):
    """Verlauf je Version: Feld alt → neu, Person, Grund — Geheimnisse nie."""
    monkeypatch.setenv("SMTP_PASS", "sehr-geheim-4711")
    welt.schreibe(
        MANDANT
        + "versand:\n  absender: r@muster.example\n  smtp:\n    host: smtp.example\n"
        "    benutzer: r@muster.example\n    passwort: ${SMTP_PASS}\n"
    )
    for tage in ("21", "30"):
        r = welt.run(
            "einstellungen",
            "setzen",
            "mandant.rechnung.zahlungsziel_tage",
            tage,
            "--grund",
            f"Probe {tage}",
            env={"ACCOUNTI_BENUTZER": "jan"},
        )
        assert r.exit_code == 0, r.output
    r = welt.run(
        "einstellungen",
        "setzen",
        "versand.betreff",
        "Rechnung {nummer}",
        "--grund",
        "g",
    )
    assert r.exit_code == 0, r.output
    r = welt.run("einstellungen", "verlauf", "mandant")
    assert r.exit_code == 0, r.output
    assert "Version 2" in r.output and "Probe 30" in r.output and "jan" in r.output
    assert "rechnung.zahlungsziel_tage: 21 → 30" in r.output
    r = welt.run("einstellungen", "verlauf", "versand", "--json")
    assert r.exit_code == 0, r.output
    (version,) = json.loads(r.output)
    felder = {a["feld"]: a for a in version["aenderungen"]}
    assert felder["betreff"]["neu"] == "Rechnung {nummer}"
    assert "smtp.passwort" not in felder
    assert "sehr-geheim" not in r.output and "SMTP_PASS" not in r.output
    r = welt.run("einstellungen", "zeigen", "versand")
    assert "sehr-geheim" not in r.output
    assert "«aus Umgebungsvariable SMTP_PASS (gesetzt)»" in r.output


def test_sperre_gilt_in_der_cli(welt):
    """A46: Die Sperrprüfung ist Fachfunktion — in der CLI ebenso (Kontenrahmen nach
    der ersten Buchung)."""
    from accounti.db.repository import speichere_buchung
    from accounti.models import Buchungssatz

    welt.schreibe(MANDANT + "buchhaltung:\n  kontenrahmen: SKR03\n")
    with welt.fabrik() as s:
        speichere_buchung(
            s,
            Buchungssatz(
                datum=date(2026, 3, 1),
                soll_konto="4930",
                haben_konto="1200",
                betrag_netto=Decimal("1.00"),
                buchungstext="x",
            ),
        )
        s.commit()
    r = welt.run(
        "einstellungen", "setzen", "buchhaltung.kontenrahmen", "SKR04", "--grund", "g"
    )
    assert r.exit_code == 1, r.output
    assert "gesperrt" in text(r)
    assert welt.versionen() == []
