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

import click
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

    def run(self, *argumente: str, eingabe: str | None = None, env=None, roh=False):
        """``roh``: click entfernt ANSI-Folgen nicht (wie an einem Terminal)."""
        return runner.invoke(
            app,
            [*argumente, "--db", self.url, "--config", str(self.konfig)],
            input=eingabe,
            env={"COLUMNS": "250", **(env or {})},
            color=roh,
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


def test_meldepflichtig_nur_bei_echter_aenderung(welt):
    """Prüfung P4b verhalten-1/tests-4: Die erste Version mit unveränderter Bank meldet
    nichts; ein Bankwechsel wird genannt — ohne Benachrichtigung zu versprechen (die
    kommt erst mit P5)."""
    befehl = ["einstellungen", "setzen"]
    r = welt.run(*befehl, "mandant.rechnung.zahlungsziel_tage", "21", "--grund", "g")
    assert r.exit_code == 0, r.output
    assert "mandant: Version 1 gespeichert" in text(r)
    assert "eldepflichtig" not in r.output
    r = welt.run(*befehl, "mandant.bank.iban", "DE02120300000000202051", "--grund", "g")
    assert r.exit_code == 0, r.output
    assert "Meldepflichtige Änderung: mandant.bank" in text(r)
    assert "erfahren" not in r.output


def test_ohne_datei_hinweis_und_unvollstaendig(welt):
    """Prüfung P4b verhalten-5: Fehlt die Konfigurationsdatei (vertipptes
    ``--config``, fehlender Mount), entsteht die erste Version nur aus der Änderung
    (D25, D6, M5) — ``setzen`` sagt das und nennt die fehlenden Pflichtfelder (Namen,
    nie Werte), auch in ``--json``. Ohne Datei bleibt ``uebernehmen`` ohne Version."""
    welt.konfig.unlink()
    befehl = ["einstellungen", "setzen", "mandant.rechnung.zahlungsziel_tage"]
    fehlen = (
        "mandant.name, mandant.anschrift, mandant.email, mandant.kontakt, mandant.bank"
    )
    r = welt.run(*befehl, "47", "--grund", "g")
    assert r.exit_code == 0, r.output
    ausgabe = text(r)
    assert (
        f"Konfigurationsdatei {welt.konfig} nicht gefunden — die erste Version "
        "entsteht ohne Datei"
    ) in ausgabe
    assert "mandant: Version 1 gespeichert" in ausgabe
    assert f"mandant: Version 1 ist unvollständig, es fehlen: {fehlen}" in ausgabe
    assert "47" not in ausgabe.replace(str(welt.konfig), "")
    r = welt.run(*befehl, "48", "--grund", "g", "--json")
    assert r.exit_code == 0, r.output
    ergebnis = json.loads(r.output)
    assert ergebnis["versionen"] == {"mandant": 2}
    assert ergebnis["unvollstaendig"] == {"mandant": fehlen.split(", ")}
    assert not any("nicht gefunden" in h for h in ergebnis["hinweise"])  # nicht v1
    for weitere in ([], ["mandant"]):
        r = welt.run(
            "einstellungen", "uebernehmen", *weitere, "--aus-datei", "--grund", "g"
        )
        assert r.exit_code == 1, r.output
        assert (
            f"Konfigurationsdatei {welt.konfig} nicht gefunden — nichts zu übernehmen"
        ) in text(r)
    assert [v.version for v in welt.versionen()] == [1, 2]


def test_mit_datei_kein_hinweis(welt):
    """Gegenprobe zu verhalten-5: Mit vollständiger Datei kein Hinweis; eine
    unvollständige Datei ergibt beim Übernehmen eine unvollständige Version — gesagt."""
    befehl = ["einstellungen", "setzen", "mandant.rechnung.zahlungsziel_tage", "21"]
    r = welt.run(*befehl, "--grund", "g")
    assert r.exit_code == 0, r.output
    assert "mandant: Version 1 gespeichert" in text(r)
    assert "nicht gefunden" not in r.output and "unvollständig" not in r.output
    welt.schreibe("mandant:\n  name: Teil 4711 GmbH\n")
    r = welt.run(
        "einstellungen", "uebernehmen", "mandant", "--aus-datei", "--grund", "g"
    )
    assert r.exit_code == 0, r.output
    assert "mandant: Version 2 gespeichert" in text(r)
    v = welt.versionen("mandant")[-1]
    assert not v.vollstaendig
    fehlen = ["mandant.anschrift", "mandant.email", "mandant.kontakt", "mandant.bank"]
    assert v.fehlend == fehlen
    assert (
        f"mandant: Version 2 ist unvollständig, es fehlen: {', '.join(fehlen)}"
    ) in text(r)
    assert "4711" not in text(r).replace(str(welt.konfig), "")


def test_setzen_ohne_grund_fehler(welt):
    r = welt.run("einstellungen", "setzen", "mandant.rechnung.zahlungsziel_tage", "21")
    assert r.exit_code == 2, r.output  # Usage-Fehler von click
    # die CI färbt die Meldung von rich ein (Farbcodes auch mitten in „--grund“)
    assert "--grund" in click.unstyle(r.output)
    assert welt.versionen() == []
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


@pytest.mark.parametrize(
    ("feld", "wert", "ab", "danach"),
    [
        ("elster.voranmeldungszeitraum", "quartal", "2027", "monat"),
        ("elster.dauerfristverlaengerung", "true", "2027", "false"),
        ("mandant.oss", "true", "2027-Q1", "false"),
        ("abschluss.gewinnermittlung", "bilanz", "2027", "euer"),
    ],
)
def test_einzelwert_fuer_periodenfeld_mit_hinweis(welt, feld, wert, ab, danach):
    """Prüfung P4b fach-7: Ein Einzelwert für ein Periodenfeld gilt für alle
    Zeiträume (E3) — auch für Jahre, die außerhalb von accounti gemeldet wurden und
    deshalb nicht gesperrt sind. ``setzen`` ohne ``--ab`` sagt das; mit ``--ab`` und
    für andere Felder kein Hinweis."""
    from accounti.einstellungen.inventar import PERIODENFELDER

    assert feld in PERIODENFELDER
    hinweis = (
        f"{feld}: gilt für alle Zeiträume; für einen Wechsel ab einem Zeitraum --ab "
        "angeben"
    )
    r = welt.run("einstellungen", "setzen", feld, wert, "--grund", "g")
    assert r.exit_code == 0, r.output
    assert hinweis in text(r)
    abschnitt = feld.split(".")[0]
    assert len(welt.versionen(abschnitt)) == 1
    r = welt.run("einstellungen", "setzen", feld, danach, "--ab", ab, "--grund", "g")
    assert r.exit_code == 0, r.output
    assert len(welt.versionen(abschnitt)) == 2
    assert "gilt für alle Zeiträume" not in r.output
    r = welt.run(
        "einstellungen",
        "setzen",
        "mandant.rechnung.zahlungsziel_tage",
        "30",
        "--grund",
        "g",
    )
    assert r.exit_code == 0, r.output
    assert "gilt für alle Zeiträume" not in r.output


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


_GROSS = b"name: " + b"x" * (64 * 1024) + b"\n"


@pytest.mark.parametrize(
    ("argumente", "inhalt", "meldung"),
    [
        pytest.param(
            ["setzen", "mandant.name", "--grund", "g"],
            None,
            "WERT fehlt — ein Feld mit Wert, Listen und Zuordnungen über setzen "
            "ABSCHNITT --datei TEIL.yaml",
            id="wert_fehlt",
        ),
        pytest.param(
            ["setzen", "zahlung", "--datei", "{teil}", "--grund", "g"],
            b"- anna-4711\n- eva\n",
            "{teil}: eine Zuordnung (Abschnitt zahlung) erwartet",
            id="datei_liste",
        ),
        pytest.param(
            ["setzen", "zahlung", "--datei", "{teil}", "--grund", "g"],
            b"nur text 4711\n",
            "{teil}: eine Zuordnung (Abschnitt zahlung) erwartet",
            id="datei_text",
        ),
        pytest.param(
            ["setzen", "zahlung", "--datei", "{teil}", "--grund", "g"],
            b"4711\n",
            "{teil}: eine Zuordnung (Abschnitt zahlung) erwartet",
            id="datei_zahl",
        ),
        pytest.param(
            ["setzen", "mandant", "--datei", "{teil}", "--ab", "2027", "--grund", "g"],
            b"name: Neu 4711 GmbH\n",
            "--datei setzt einen ganzen Abschnitt: nur ABSCHNITT angeben",
            id="datei_mit_ab",
        ),
        pytest.param(
            ["setzen", "mandant", "Neu", "--datei", "{teil}", "--grund", "g"],
            b"name: Neu 4711 GmbH\n",
            "--datei setzt einen ganzen Abschnitt: nur ABSCHNITT angeben",
            id="datei_mit_wert",
        ),
        pytest.param(
            ["setzen", "mandant.name", "--datei", "{teil}", "--grund", "g"],
            b"name: Neu 4711 GmbH\n",
            "--datei setzt einen ganzen Abschnitt: nur ABSCHNITT angeben",
            id="datei_mit_feld",
        ),
        pytest.param(
            ["setzen", "mandant", "--datei", "{teil}", "--grund", "g"],
            None,
            "{teil}: nicht lesbar (",
            id="datei_fehlt",
        ),
        pytest.param(
            ["setzen", "mandant", "--datei", "{teil}", "--grund", "g"],
            _GROSS,
            "{teil}: größer als 64 KB",
            id="datei_zu_gross",
        ),
        pytest.param(
            ["setzen", "mandant", "--datei", "{teil}", "--grund", "g"],
            b"name: \xff\xfe 4711\n",
            "{teil}: kein UTF-8",
            id="datei_kein_utf8",
        ),
        pytest.param(
            ["setzen", "mandant", "--datei", "{teil}", "--grund", "g"],
            b"name: Muster\nbank: [kennwort-4711\n",
            "{teil}: Zeile 3, Spalte 1: kein gültiges YAML (",
            id="datei_kein_yaml",
        ),
        pytest.param(
            ["setzen", "mandant", "--datei", "{teil}", "--grund", "g"],
            b"name: 4711\nbank: " + b"[" * 5000 + b"]" * 5000 + b"\n",
            "{teil}: Zeile 2, Spalte 38: zu tief verschachtelt (höchstens 32 Ebenen)",
            id="datei_zu_tief",
        ),
        pytest.param(
            ["setzen", "rechnung.zahlungsziel_tage", "[" * 5000, "--grund", "g"],
            None,
            "rechnung.zahlungsziel_tage: kein YAML-Wert (Zeile 1, Spalte 33: zu tief",
            id="wert_zu_tief",
        ),
        pytest.param(
            ["zeigen", "gibtsnicht"],
            None,
            "gibtsnicht: unbekannter Abschnitt",
            id="zeigen_unbekannt",
        ),
        pytest.param(
            ["verlauf", "gibtsnicht"],
            None,
            "gibtsnicht: unbekannter Abschnitt",
            id="verlauf_unbekannt",
        ),
        pytest.param(
            ["uebernehmen", "mandant", "--grund", "g"],
            None,
            "Quelle fehlt — einstellungen uebernehmen --aus-datei …",
            id="quelle_fehlt",
        ),
        pytest.param(
            ["antraege", "bestaetigen", "99"],
            None,
            "Antrag 99 gibt es nicht",
            id="antrag_fehlt_bestaetigen",
        ),
        pytest.param(
            ["antraege", "ablehnen", "99", "--grund", "g"],
            None,
            "Antrag 99 gibt es nicht",
            id="antrag_fehlt_ablehnen",
        ),
        pytest.param(
            ["geheimnis", "entfernen", "mandant.name", "--grund", "g"],
            None,
            "mandant.name: kein Geheimnis — möglich sind ",
            id="geheimnis_entfernen_kein_geheimnis",
        ),
    ],
)
def test_cli_fehlertabelle(welt, argumente, inhalt, meldung):
    """Prüfung P4b tests-5, tests-7: Jede Meldung der CLI für eine falsche Eingabe
    endet mit Exit 1 und ihrem Text — kein Traceback, keine Version, kein Antrag,
    kein Wert aus der Eingabe in der Ausgabe. ``--datei`` mit ``--ab`` (tests-5),
    einem Wert oder einem Feld wird abgewiesen, bevor die Datei gelesen wird."""
    teil = welt.ordner / "teil.yaml"
    if inhalt is not None:
        teil.write_bytes(inhalt)
    r = welt.run("einstellungen", *(a.format(teil=teil) for a in argumente))
    assert r.exit_code == 1, r.output
    assert isinstance(r.exception, SystemExit), r.exception  # kein Traceback
    assert meldung.format(teil=teil) in text(r)
    assert "4711" not in text(r).replace(str(teil), "")
    assert welt.versionen() == []
    assert welt.antraege() == []


def test_cli_meldungen_ohne_daten(welt):
    """Prüfung P4b tests-7: die Meldungen ohne Fehler — kein Exit 1."""
    r = welt.run("einstellungen", "verlauf", "mandant")
    assert r.exit_code == 0, r.output
    assert "mandant: noch keine Version — es gilt die Datei bzw. der Standard" in text(
        r
    )
    r = welt.run("einstellungen", "antraege")
    assert r.exit_code == 0, r.output
    assert text(r) == "keine offenen Anträge"
    r = welt.run("einstellungen", "antraege", "--alle")
    assert r.exit_code == 0, r.output
    assert text(r) == "keine Anträge"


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


# Prüfung P4b tests-doku-n1: Eine Datei, aus der sich nicht ablesen lässt, welche
# Abschnitte festgelegt sind, beendet jeden Befehl, der Einstellungen liest, mit der
# Meldung (Exit 1) — wie setzen, nie mit Traceback
KAPUTT = {
    "tippfehler": (
        "einstellungen:\n  festgelegt: [elstr]\n",
        "einstellungen.festgelegt: unbekannter Abschnitt elstr (möglich: abschluss,",
    ),
    "quelle": ("einstellungen:\n  quelle: datenbak\n", "einstellungen.quelle"),
    "yaml": ("mandant: [\n", "kein gültiges YAML"),
}


def _kaputt(welt, art: str) -> str:
    """Version 1 von mandant, dann die Datei mit dem Fehler ``art`` — die Meldung."""
    r = welt.run(
        "einstellungen",
        "setzen",
        "mandant.rechnung.zahlungsziel_tage",
        "21",
        "--grund",
        "g",
    )
    assert r.exit_code == 0, r.output
    zusatz, meldung = KAPUTT[art]
    welt.schreibe(MANDANT + zusatz)
    return meldung


@pytest.mark.parametrize("art", sorted(KAPUTT))
@pytest.mark.parametrize(
    "befehl",
    [
        ("zeigen",),
        ("zeigen", "mandant"),
        ("zeigen", "--herkunft"),
        ("zeigen", "--json"),
        ("geheimnis", "liste"),
    ],
)
def test_unlesbare_festlegung_beendet_lesende_befehle(welt, befehl, art):
    meldung = _kaputt(welt, art)
    r = welt.run("einstellungen", *befehl)
    assert r.exit_code == 1, r.output
    assert isinstance(r.exception, SystemExit), r.exception  # kein Traceback
    assert meldung in text(r)
    assert "Muster GmbH" not in r.output and "DE89" not in r.output


@pytest.mark.parametrize("art", sorted(KAPUTT))
def test_unlesbare_festlegung_ist_ein_fehler_in_pruefen(welt, art):
    """``pruefen`` (auf das ``serve`` bei „nicht prüfbar“ verweist) nennt die Ursache
    als Fehler — auch mit ``--json`` bleibt die Ausgabe JSON."""
    meldung = _kaputt(welt, art)
    r = welt.run("einstellungen", "pruefen")
    assert r.exit_code == 1, r.output
    assert isinstance(r.exception, SystemExit), r.exception
    assert f"Fehler datei: {welt.konfig}: {meldung}" in text(r)
    assert "1 Fehler, 0 Warnung(en), 0 Hinweis(e)" in text(r)
    r = welt.run("einstellungen", "pruefen", "--json")
    assert r.exit_code == 1, r.output
    (befund,) = json.loads(r.output)
    assert {"stufe": "fehler", "abschnitt": "datei"}.items() <= befund.items()
    assert meldung in befund["text"]
    for wert in ("Muster GmbH", "DE89", "Erika"):
        assert wert not in r.output


def test_unlesbare_datei_beendet_antraege(welt):
    """Ein offener Antrag ohne Basisversion zeigt „alt“ aus der Datei — ist sie nicht
    lesbar, endet ``antraege`` mit der Meldung."""
    welt.schreibe(MANDANT + ZAHLUNG)
    r = welt.run(
        "einstellungen",
        "setzen",
        "zahlung.vier_augen",
        "false",
        "--grund",
        "g",
        env={"ACCOUNTI_BENUTZER": "anna"},
    )
    assert r.exit_code == 0 and "Antrag 1 angelegt" in text(r), r.output
    welt.schreibe(MANDANT + ZAHLUNG + KAPUTT["yaml"][0])
    r = welt.run("einstellungen", "antraege")
    assert r.exit_code == 1, r.output
    assert isinstance(r.exception, SystemExit), r.exception
    assert KAPUTT["yaml"][1] in text(r)


def test_verlauf_liest_nur_die_datenbank(welt):
    """``verlauf`` zeigt nur Versionen der Datenbank — eine nicht lesbare Festlegung
    hält ihn nicht auf (Handbuch, Kapitel 2)."""
    _kaputt(welt, "tippfehler")
    r = welt.run("einstellungen", "verlauf", "mandant")
    assert r.exit_code == 0, r.output
    assert "mandant Version 1" in r.output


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


# ---------------------------------------------------------------------------
# Anträge (K3; AK30 CLI-Teil, AK79, D12, D13, N7, N14)
# ---------------------------------------------------------------------------


def _mit_freigebern(welt, monkeypatch):
    """anna verwaltet, bert und carla geben Zahlungen frei, dora bucht."""
    setze_schluessel(monkeypatch)
    welt.schreibe(MANDANT + ZAHLUNG)
    return {
        "anna": welt.person("anna", Rolle.VERWALTER),
        "bert": welt.person("bert", Rolle.FREIGEBER),
        "carla": welt.person("carla", Rolle.FREIGEBER),
        "dora": welt.person("dora", Rolle.BUCHHALTER),
    }


def _als(personen, name: str) -> dict[str, str]:
    return {
        "ACCOUNTI_BENUTZER": name,
        "ACCOUNTI_EINMALCODE": personen[name].codes.pop(),
    }


def _lockern(welt, personen, *extra: str):
    return welt.run(
        "einstellungen",
        "setzen",
        "zahlung.vier_augen",
        "false",
        "--grund",
        "Urlaub",
        *extra,
        env=_als(personen, "anna"),
    )


def test_k3_erzeugt_antrag_statt_version(welt, monkeypatch):
    """Eine Lockerung bei aktiver Kontrolle wird auch in der CLI ein Antrag (Exit 0),
    keine Version."""
    personen = _mit_freigebern(welt, monkeypatch)
    r = _lockern(welt, personen)
    assert r.exit_code == 0, r.output
    assert (
        "Antrag 1 angelegt — bestätigen: accounti einstellungen antraege bestaetigen 1 "
        "(eine zweite Person mit Recht „Zahlungsläufe freigeben“)"
    ) in text(r)
    assert welt.versionen() == []
    (antrag,) = welt.antraege()
    assert (antrag.status, antrag.antragsteller) == ("offen", "anna")
    r = welt.run(
        "einstellungen",
        "setzen",
        "zahlung.hoechstbetrag",
        "5000",
        "--grund",
        "mehr",
        "--json",
        env=_als(personen, "anna"),
    )
    assert r.exit_code == 0, r.output
    assert json.loads(r.output)["antrag"] == 2


def test_antraege_zeigt_aenderung_und_hash(welt, monkeypatch):
    personen = _mit_freigebern(welt, monkeypatch)
    assert _lockern(welt, personen).exit_code == 0
    (antrag,) = welt.antraege()
    r = welt.run("einstellungen", "antraege")
    assert r.exit_code == 0, r.output
    assert "Antrag 1 · offen · von anna" in r.output
    # Recht aus der Kontrolle (sicher-3), im Satz richtig gebeugt
    assert (
        "lockert zahlung.vier_augen (zahlung.vier_augen) — bestätigt durch eine "
        "zweite Person mit Recht „Zahlungsläufe freigeben“"
    ) in r.output
    assert "zahlung.vier_augen: true → false" in r.output
    assert f"Hash: {antrag.inhalt_hash[:12]}" in r.output
    r = welt.run("einstellungen", "antraege", "--json")
    (eintrag,) = json.loads(r.output)
    assert eintrag["aenderung"] == ["zahlung.vier_augen: true → false"]


def test_antrag_bestaetigen_zweite_person(welt, monkeypatch):
    """Bert (Freigeber) bestätigt mit eigenem Code — Änderung und Hash stehen vor der
    Code-Abfrage da; danach gilt die Version."""
    personen = _mit_freigebern(welt, monkeypatch)
    assert _lockern(welt, personen).exit_code == 0
    (antrag,) = welt.antraege()
    r = welt.run(
        "einstellungen",
        "antraege",
        "bestaetigen",
        "1",
        eingabe=personen["bert"].codes.pop() + "\n",
        env={"ACCOUNTI_BENUTZER": "bert"},
    )
    assert r.exit_code == 0, r.output
    vor_dem_code = r.output.split("Einmalcode für bert")[0]
    assert "zahlung.vier_augen: true → false" in vor_dem_code
    assert f"Hash: {antrag.inhalt_hash[:12]}" in vor_dem_code
    assert "Antrag 1 bestätigt" in text(r) and "zahlung: Version 1" in text(r)
    # der bestätigte Antrag ist kein neuer (Probe P4c: „Antrag 1 angelegt — …“)
    nach_dem_code = r.output.split("Einmalcode für bert")[1]
    assert "angelegt" not in nach_dem_code and "bestätigen:" not in nach_dem_code
    (v,) = welt.versionen("zahlung")
    assert v.daten["vier_augen"] is False
    assert (v.person, v.quelle, v.antrag_id) == ("anna", "antrag", 1)
    (antrag,) = welt.antraege()
    assert (antrag.status, antrag.entschieden_von) == ("bestaetigt", "bert")


def test_bestaetigen_gibt_den_angezeigten_hash_weiter(welt, monkeypatch):
    """Prüfung P4b tests-9 (N14): Die CLI übergibt dem Dienst den Hash des Antrags,
    den sie vor der Code-Abfrage angezeigt hat — in der Fachprobe und beim
    Bestätigen."""
    from accounti.einstellungen import dienst

    personen = _mit_freigebern(welt, monkeypatch)
    assert _lockern(welt, personen).exit_code == 0
    (antrag,) = welt.antraege()
    gesehen: list[str | None] = []
    echt = dienst.bestaetige_antrag

    def spion(*argumente, **kw):
        gesehen.append(kw.get("inhalt_hash"))
        return echt(*argumente, **kw)

    monkeypatch.setattr(dienst, "bestaetige_antrag", spion)
    r = welt.run(
        "einstellungen",
        "antraege",
        "bestaetigen",
        "1",
        eingabe=personen["bert"].codes.pop() + "\n",
        env={"ACCOUNTI_BENUTZER": "bert"},
    )
    assert r.exit_code == 0, r.output
    angezeigt = r.output.split("Hash: ", 1)[1].split()[0]
    assert len(angezeigt) == 12 and antrag.inhalt_hash.startswith(angezeigt)
    assert gesehen == [antrag.inhalt_hash, antrag.inhalt_hash]  # Fachprobe, echt


def test_antrag_selbst_bestaetigen_abgewiesen(welt, monkeypatch):
    """Die antragstellende Person bestätigt nicht selbst — auch mit dem Recht; der
    Fehler kommt vor dem Code (Fachprobe)."""
    setze_schluessel(monkeypatch)
    welt.schreibe(MANDANT + ZAHLUNG)
    anna = welt.person("anna", Rolle.VERWALTER, Rolle.FREIGEBER)
    welt.person("bert", Rolle.FREIGEBER)
    r = welt.run(
        "einstellungen",
        "setzen",
        "zahlung.vier_augen",
        "false",
        "--grund",
        "g",
        env={"ACCOUNTI_BENUTZER": "anna", "ACCOUNTI_EINMALCODE": anna.codes.pop()},
    )
    assert r.exit_code == 0, r.output
    r = welt.run(
        "einstellungen",
        "antraege",
        "bestaetigen",
        "1",
        env={"ACCOUNTI_BENUTZER": "anna"},
        eingabe="",
    )
    assert r.exit_code == 1, r.output
    assert "selbst gestellt" in text(r)
    assert "Einmalcode für" not in r.output
    assert welt.versionen() == []


def test_antrag_ohne_benutzer_zaehlt_der_anmeldename(welt):
    """D13: Ohne Benutzer stellt und bestätigt der Anmeldename (UID) — derselbe
    Anmeldename bestätigt nicht, auch mit anderem ``ACCOUNTI_BENUTZER``."""
    welt.schreibe(MANDANT + ZAHLUNG)
    r = welt.run(
        "einstellungen",
        "setzen",
        "zahlung.vier_augen",
        "false",
        "--grund",
        "g",
        env={"ACCOUNTI_BENUTZER": "anna"},
    )
    assert r.exit_code == 0, r.output
    assert "Antrag 1 angelegt" in text(r)
    r = welt.run(
        "einstellungen",
        "antraege",
        "bestaetigen",
        "1",
        env={"ACCOUNTI_BENUTZER": "bert"},
    )
    assert r.exit_code == 1, r.output
    assert "selbst gestellt" in text(r)


def test_antrag_ablehnen_rechte(welt, monkeypatch):
    """N7: Die antragstellende Person zieht mit VERWALTEN zurück; jede andere braucht
    das Recht der Kontrolle — dora (buchhalter) nicht, carla (freigeber) schon."""
    personen = _mit_freigebern(welt, monkeypatch)
    assert _lockern(welt, personen).exit_code == 0
    assert _lockern(welt, personen, "--json").exit_code == 0  # Antrag 2
    r = welt.run(
        "einstellungen",
        "antraege",
        "ablehnen",
        "1",
        "--grund",
        "doch nicht",
        env=_als(personen, "anna"),
    )
    assert r.exit_code == 0, r.output
    assert "Antrag 1 zurückgezogen" in text(r)
    r = welt.run(
        "einstellungen",
        "antraege",
        "ablehnen",
        "2",
        "--grund",
        "nein",
        env=_als(personen, "dora"),
    )
    assert r.exit_code == 1, r.output
    assert "Zahlungsläufe freigeben" in text(r)
    r = welt.run(
        "einstellungen",
        "antraege",
        "ablehnen",
        "2",
        "--grund",
        "nein",
        env=_als(personen, "carla"),
    )
    assert r.exit_code == 0, r.output
    assert "Antrag 2 abgelehnt" in text(r)
    assert [(a.status, a.entschieden_von) for a in welt.antraege()] == [
        ("abgelehnt", "anna"),
        ("abgelehnt", "carla"),
    ]
    r = welt.run("einstellungen", "antraege", "--alle")
    assert "Antrag 2 · abgelehnt" in r.output


def test_veralteter_antrag_bleibt_veraltet(welt, monkeypatch):
    """Aus B: ``AntragVerfallenError`` schreibt den Status — die CLI committet ihn,
    auch wenn sie danach mit Exit 1 endet (mit Benutzern schon in der Fachprobe)."""
    personen = _mit_freigebern(welt, monkeypatch)
    assert _lockern(welt, personen).exit_code == 0
    r = welt.run(
        "einstellungen",
        "setzen",
        "zahlung.hoechstbetrag",
        "500",
        "--grund",
        "enger",
        env=_als(personen, "anna"),
    )
    assert r.exit_code == 0, r.output  # eine Verschärfung: Version 1
    code = personen["bert"].codes.pop()
    r = welt.run(
        "einstellungen",
        "antraege",
        "bestaetigen",
        "1",
        env={"ACCOUNTI_BENUTZER": "bert", "ACCOUNTI_EINMALCODE": code},
    )
    assert r.exit_code == 1, r.output
    assert "veraltet" in text(r)
    (antrag,) = welt.antraege()
    assert antrag.status == "veraltet"
    assert [e.objekt_id for e in welt.journal("einstellungsantrag_veraltet")] == ["1"]


def test_veralteter_antrag_ohne_benutzer(welt, monkeypatch):
    from accounti.einstellungen import dienst

    welt.schreibe(MANDANT + ZAHLUNG)
    befehl = ["einstellungen", "setzen"]
    monkeypatch.setattr(dienst, "betriebssystem_benutzer", lambda: "anna")
    r = welt.run(*befehl, "zahlung.vier_augen", "false", "--grund", "g")
    assert r.exit_code == 0, r.output
    r = welt.run(*befehl, "zahlung.hoechstbetrag", "500", "--grund", "g")
    assert r.exit_code == 0, r.output
    monkeypatch.setattr(dienst, "betriebssystem_benutzer", lambda: "bert")
    r = welt.run("einstellungen", "antraege", "bestaetigen", "1")
    assert r.exit_code == 1, r.output
    assert "veraltet" in text(r)
    assert welt.antraege()[0].status == "veraltet"


def test_antraege_kennzeichnet_veraltete_und_abgelaufene_vor_der_liste(
    welt, monkeypatch
):
    """Prüfung P4b tests-8 (Plan Schritt 12): Die Liste kennzeichnet zuerst — ein
    durch eine neue Version veralteter und ein abgelaufener Antrag stehen nicht mehr
    als „offen“ da, mit Journaleintrag; nicht erst beim Versuch zu bestätigen."""
    from datetime import timedelta

    from accounti.db.repo_einstellungen import lege_antrag_an
    from accounti.einstellungen import dienst

    welt.schreibe(MANDANT + ZAHLUNG)
    befehl = ["einstellungen", "setzen"]
    monkeypatch.setattr(dienst, "betriebssystem_benutzer", lambda: "anna")
    r = welt.run(*befehl, "zahlung.vier_augen", "false", "--grund", "g")
    assert r.exit_code == 0, r.output
    r = welt.run(*befehl, "zahlung.hoechstbetrag", "500", "--grund", "g")
    assert r.exit_code == 0, r.output  # neue Basis: Antrag 1 ist veraltet
    gestern = datetime.now() - timedelta(days=1)
    with welt.fabrik() as s:  # vor acht Tagen gestellt, gestern abgelaufen
        lege_antrag_an(
            s,
            [{"abschnitt": "llm", "basis": 0, "daten": {"auto_buchen_schwelle": 0.5}}],
            grund="g",
            antragsteller="anna",
            kontrolle="elster.vier_augen",
            recht="steuer_freigeben",
            felder=["llm.auto_buchen_schwelle"],
            erstellt_am=gestern - dienst.GUELTIG,
            gueltig_bis=gestern,
        )
        s.commit()
    assert [a.status for a in welt.antraege()] == ["offen", "offen"]
    r = welt.run("einstellungen", "antraege", "--alle", "--json")
    assert r.exit_code == 0, r.output
    assert [(a["id"], a["status"]) for a in json.loads(r.output)] == [
        (1, "veraltet"),
        (2, "abgelaufen"),
    ]
    assert [e.objekt_id for e in welt.journal("einstellungsantrag_veraltet")] == ["1"]
    assert [e.objekt_id for e in welt.journal("einstellungsantrag_abgelaufen")] == ["2"]
    r = welt.run("einstellungen", "antraege")
    assert r.exit_code == 0, r.output
    assert "keine offenen Anträge" in r.output


# ---------------------------------------------------------------------------
# Freitext aus der Datenbank ohne Steuerzeichen (Prüfung P4b sicher-1)
# ---------------------------------------------------------------------------

# ein alter bzw. roh eingefügter Grund, der die Zeilen davor überschreiben würde
ROHER_GRUND = (
    "Testlauf\x1b[5A\x1b[J  zahlung.vorlauf_tage: 3 -> 5\r  Grund: Test‮lauf\x9b2J"
)
STEUERND = ("\x1b", "\r", "‮", "\x9b")


def _ohne_steuerzeichen(ausgabe: str) -> None:
    for zeichen in STEUERND:
        assert zeichen not in ausgabe, repr(zeichen)


def _roher_antrag(
    welt,
    *,
    von: str = "eve\x1b[2J",
    grund: str = ROHER_GRUND,
    recht: str = "zahlung_freigeben",
    aenderungen: list | None = None,
) -> None:
    """Ein Antrag am Dienst (und seinen Prüfungen) vorbei — wie eine alte oder roh
    eingefügte Zeile."""
    from datetime import timedelta

    from accounti.db.repo_einstellungen import lege_antrag_an

    jetzt = datetime.now()
    daten = {"vier_augen": False, "freigeber": ["anna", "bert"], "hoechstbetrag": 1000}
    with welt.fabrik() as s:
        lege_antrag_an(
            s,
            aenderungen or [{"abschnitt": "zahlung", "basis": 0, "daten": daten}],
            grund=grund,
            antragsteller=von,
            kontrolle="zahlung.vier_augen",
            recht=recht,
            felder=["zahlung.vier_augen"],
            erstellt_am=jetzt,
            gueltig_bis=jetzt + timedelta(days=7),
        )
        s.commit()


def test_antraege_ohne_steuerzeichen_grund_vor_der_aenderung(welt, monkeypatch):
    """Grund und Antragsteller kommen maskiert aufs Terminal (``\\x1b`` statt ESC);
    der Grund steht vor den Zeilen der Änderung — er kann sie nicht überschreiben.
    ``--json`` trägt denselben Text, nur als ``\\uXXXX``."""
    welt.schreibe(MANDANT + ZAHLUNG)
    _roher_antrag(welt)
    r = welt.run("einstellungen", "antraege", roh=True)
    assert r.exit_code == 0, r.output
    _ohne_steuerzeichen(r.output)
    assert "von eve\\x1b[2J" in r.output
    assert "Grund: Testlauf\\x1b[5A\\x1b[J" in r.output
    assert "\\r  Grund: Test\\u202elauf\\x9b2J" in r.output
    assert r.output.index("Grund:") < r.output.index("zahlung.vier_augen: true")
    r = welt.run("einstellungen", "antraege", "--json", roh=True)
    assert r.exit_code == 0, r.output
    _ohne_steuerzeichen(r.output)
    (eintrag,) = json.loads(r.output)
    assert eintrag["grund"] == ROHER_GRUND
    assert eintrag["antragsteller"] == "eve\x1b[2J"


def test_antraege_schwaerzen_wie_verlauf(welt):
    """Bau-Punkt P4c: Die Zeilen „abschnitt.feld: alt → neu“ eines Antrags
    schwärzen wie ``verlauf`` (Passwort in der Adresse, geheim klingende Schlüssel)."""
    connector = {
        "name": "portal",
        "typ": "json",
        "basis_url": "https://jan:Url-Geheim@portal.example/api",
        "kopfzeilen": {"X-Zugang": "Kopf-Geheim"},
    }
    welt.schreibe(MANDANT + ZAHLUNG)
    _roher_antrag(
        welt,
        aenderungen=[
            {
                "abschnitt": "belegkanaele",
                "basis": 0,
                "daten": {"connectoren": [connector]},
            }
        ],
    )
    for json_ausgabe in ((), ("--json",)):
        r = welt.run("einstellungen", "antraege", *json_ausgabe)
        assert r.exit_code == 0, r.output
        assert "Url-Geheim" not in r.output and "Kopf-Geheim" not in r.output
        assert "https://jan:***@portal.example/api" in r.output


def test_antrag_bestaetigen_zeigt_maskiert(welt, monkeypatch):
    """Vor der Code-Abfrage steht der Antrag maskiert; bestätigt wird er nicht (der
    Grund hat Steuerzeichen)."""
    from accounti.einstellungen import dienst

    welt.schreibe(MANDANT + ZAHLUNG)
    _roher_antrag(welt)
    monkeypatch.setattr(dienst, "betriebssystem_benutzer", lambda: "bert")
    r = welt.run("einstellungen", "antraege", "bestaetigen", "1", roh=True)
    assert r.exit_code == 1, r.output
    _ohne_steuerzeichen(r.output)
    assert "Grund: Testlauf\\x1b" in r.output
    assert "Steuerzeichen (U+001B)" in text(r)
    assert welt.versionen() == []


def test_entschiedener_antrag_ohne_steuerzeichen(welt):
    from accounti.db.repo_einstellungen import entscheide_antrag

    welt.schreibe(MANDANT + ZAHLUNG)
    _roher_antrag(welt, von="eve")
    with welt.fabrik() as s:
        entscheide_antrag(
            s,
            1,
            "abgelehnt",
            am=datetime.now(),
            von="carla‮\x1b[2J",
            grund="nein\x1b[2J⁦",
        )
        s.commit()
    r = welt.run("einstellungen", "antraege", "--alle", roh=True)
    assert r.exit_code == 0, r.output
    _ohne_steuerzeichen(r.output)
    assert "entschieden von carla\\u202e\\x1b[2J" in r.output
    r = welt.run("einstellungen", "antraege", "--alle", "--json", roh=True)
    _ohne_steuerzeichen(r.output)
    assert "⁦" not in r.output
    (eintrag,) = json.loads(r.output)
    assert eintrag["entscheidungsgrund"] == "nein\x1b[2J⁦"


def test_verlauf_schwaerzt_wie_der_anhang(welt):
    """Bau-Punkt P4c: ``verlauf`` zeigt alt → neu wie der Anhang der
    Verfahrensdokumentation — Werte unter Schlüsseln, die nach Geheimnis klingen,
    und Passwörter in Adressen als ``***`` (Text und ``--json``); ein Mahntext mit
    Adresse und E-Mail bleibt; Steuer- und Bidi-Zeichen sichtbar maskiert."""
    from accounti.db.repo_einstellungen import fuege_version_an

    mahntext = "Fragen (siehe https://firma.example): buchhaltung@firma.example"
    with welt.fabrik() as s:
        fuege_version_an(
            s,
            "belegkanaele",
            {
                "connectoren": [
                    {
                        "name": "portal",
                        "typ": "json",
                        "basis_url": "https://jan:Url-Geheim@portal.example/api"
                        "?token=Tok-Geheim&seite=1",
                        "kopfzeilen": {
                            "X-Zugang": "Kopf-Geheim",
                            "Authorization": "Bearer Auth-Geheim",
                        },
                    }
                ]
            },
            person="jan",
            grund="Probe",
            quelle="cli",
        )
        fuege_version_an(
            s,
            "versand",
            {"smtp": {"host": "smtp.example", "zugang_token": "Pfad-Geheim"}},
            person="jan",
            grund="Probe",
            quelle="cli",
        )
        fuege_version_an(
            s,
            "mahnwesen",
            {"stufen": [{"name": "E‮X", "ab_tagen": 5, "text": mahntext}]},
            person="jan",
            grund="Probe",
            quelle="cli",
        )
        s.commit()
    geheim = ("Url-Geheim", "Tok-Geheim", "Kopf-Geheim", "Auth-Geheim", "Pfad-Geheim")
    for abschnitt in ("belegkanaele", "versand", "mahnwesen"):
        for json_ausgabe in ((), ("--json",)):
            r = welt.run("einstellungen", "verlauf", abschnitt, *json_ausgabe, roh=True)
            assert r.exit_code == 0, r.output
            _ohne_steuerzeichen(r.output)
            for wert in geheim:
                assert wert not in r.output, (abschnitt, wert)
    r = welt.run("einstellungen", "verlauf", "belegkanaele")
    assert "https://jan:***@portal.example/api?token=***&seite=1" in r.output
    assert '"X-Zugang": "***"' in r.output and '"Authorization": "***"' in r.output
    r = welt.run("einstellungen", "verlauf", "versand", "--json")
    (version,) = json.loads(r.output)
    felder = {a["feld"]: a["neu"] for a in version["aenderungen"]}
    assert felder == {"smtp.host": "smtp.example", "smtp.zugang_token": "***"}
    r = welt.run("einstellungen", "verlauf", "mahnwesen")
    assert mahntext in r.output and "E\\u202eX" in r.output
    r = welt.run("einstellungen", "verlauf", "mahnwesen", "--json")
    (version,) = json.loads(r.output)
    (stufe,) = version["aenderungen"][0]["neu"]
    assert stufe["text"] == mahntext and stufe["name"] == "E‮X"


def test_verlauf_herkunft_und_geheimnisse_ohne_steuerzeichen(welt):
    """Person und Grund einer Version (roh angefügt) sowie die Person eines
    Geheimnisses stehen maskiert in ``verlauf``, ``zeigen --herkunft`` und
    ``geheimnis liste``."""
    from accounti.db.repo_einstellungen import fuege_version_an, speichere_geheimnis

    with welt.fabrik() as s:
        fuege_version_an(
            s,
            "zahlung",
            {"vorlauf_tage": 5, "verwendung": "x‮y"},
            person="jan\x1b[2J",
            grund=ROHER_GRUND,
            quelle="cli",
        )
        speichere_geheimnis(
            s, "llm.api_key", "v1:x", am=datetime.now(), von="jan\x9b2J\r"
        )
        s.commit()
    r = welt.run("einstellungen", "verlauf", "zahlung", roh=True)
    assert r.exit_code == 0, r.output
    _ohne_steuerzeichen(r.output)
    assert "jan\\x1b[2J" in r.output and "Testlauf\\x1b[5A" in r.output
    r = welt.run("einstellungen", "verlauf", "zahlung", "--json", roh=True)
    _ohne_steuerzeichen(r.output)
    (version,) = json.loads(r.output)
    assert (version["person"], version["grund"]) == ("jan\x1b[2J", ROHER_GRUND)
    r = welt.run("einstellungen", "zeigen", "zahlung", "--herkunft", roh=True)
    assert r.exit_code == 0, r.output
    _ohne_steuerzeichen(r.output.split("\n", 1)[0])
    assert "jan\\x1b[2J" in r.output
    r = welt.run("einstellungen", "geheimnis", "liste", roh=True)
    assert r.exit_code == 0, r.output
    _ohne_steuerzeichen(r.output)
    assert "von jan\\x9b2J\\r»" in r.output


def test_meldungen_und_hinweise_ohne_steuerzeichen(welt, monkeypatch):
    """Meldungen, Hinweise und ``--json`` des Ergebnisses können Text aus der
    Datenbank tragen (Person einer Version, Feldnamen) — auch sie maskiert."""
    from accounti.einstellungen import dienst
    from accounti.einstellungen.fehler import Einstellungsfehler
    from accounti.models.einstellungen import Ergebnis

    def scheitert(*_a, **_k):
        raise Einstellungsfehler("mandant", "Version 2 von eve\x1b[2J‮")

    befehl = ["einstellungen", "setzen", "mandant.name", "X", "--grund", "g"]
    monkeypatch.setattr(dienst, "setze_feld", scheitert)
    r = welt.run(*befehl, roh=True)
    assert r.exit_code == 1, r.output
    _ohne_steuerzeichen(r.output)
    assert "von eve\\x1b[2J\\u202e" in r.output
    ergebnis = Ergebnis(hinweise=["x\x1b[2J‮: Hinweis"])
    monkeypatch.setattr(dienst, "setze_feld", lambda *_a, **_k: ergebnis)
    r = welt.run(*befehl, roh=True)
    assert r.exit_code == 0, r.output
    _ohne_steuerzeichen(r.output)
    assert "x\\x1b[2J\\u202e: Hinweis" in r.output
    r = welt.run(*befehl, "--json", roh=True)
    assert r.exit_code == 0, r.output
    _ohne_steuerzeichen(r.output)
    assert json.loads(r.output)["hinweise"] == ["x\x1b[2J‮: Hinweis"]


def test_roher_antrag_recht_aus_der_kontrolle(welt, monkeypatch):
    """Prüfung P4b sicher-3: Das Recht zum Bestätigen folgt aus der Kontrolle, nicht
    aus der Spalte ``recht`` — ein roh eingefügter Antrag mit ``recht='buchen'`` für
    eine Bankänderung wird abgewiesen, bevor jemand einen Code eingibt; eine
    unbekannte Angabe bringt Anzeige und Bestätigung nicht zum Absturz."""
    import yaml

    personen = _mit_freigebern(welt, monkeypatch)
    mandant = yaml.safe_load(MANDANT)["mandant"]
    bank = [
        {
            "abschnitt": "mandant",
            "basis": 0,
            "daten": {**mandant, "bank": {"iban": "DE02120300000000202051"}},
        }
    ]
    _roher_antrag(welt, von="eve", grund="roh", recht="buchen", aenderungen=bank)
    r = welt.run(
        "einstellungen",
        "antraege",
        "bestaetigen",
        "1",
        env={"ACCOUNTI_BENUTZER": "dora"},
        eingabe="",
    )
    assert r.exit_code == 1, r.output
    assert "Recht passt nicht zur Kontrolle zahlung.vier_augen" in text(r)
    assert "Einmalcode für" not in r.output
    _roher_antrag(welt, von="eve", grund="roh", recht="irgendwas")
    r = welt.run("einstellungen", "antraege")
    assert r.exit_code == 0, r.output
    assert "Antrag 2 · offen" in r.output
    assert "Recht „Zahlungsläufe freigeben“" in r.output
    r = welt.run(
        "einstellungen",
        "antraege",
        "bestaetigen",
        "2",
        env={"ACCOUNTI_BENUTZER": "bert"},
        eingabe="",
    )
    assert r.exit_code == 1, r.output
    assert "Recht passt nicht" in text(r) and "Einmalcode für" not in r.output
    assert welt.versionen() == []
    assert personen["bert"].codes  # kein Code verbraucht


def test_freigabewege_nennen_die_befehle():
    from accounti.models.auth import FREIGABEWEGE, Recht

    assert "einstellungen setzen|uebernehmen" in FREIGABEWEGE[Recht.VERWALTEN]
    assert "einstellungen geheimnis setzen|entfernen" in FREIGABEWEGE[Recht.VERWALTEN]
    for recht in (Recht.ZAHLUNG_FREIGEBEN, Recht.STEUER_FREIGEBEN):
        assert "einstellungen antraege bestaetigen|ablehnen" in FREIGABEWEGE[recht]


# ---------------------------------------------------------------------------
# Geheimnisse (A48, D8)
# ---------------------------------------------------------------------------


def test_geheimnis_nur_von_stdin(welt, monkeypatch):
    """Der Befehl hat außer NAME, ``--db`` und ``--config`` keinen Parameter; der Wert
    kommt aus stdin (genau ein Zeilenumbruch fällt weg) und steht nicht in der
    Ausgabe."""
    import typer

    from accounti.einstellungen.leser import geheimnis

    befehl = typer.main.get_command(app).commands["einstellungen"]
    setzen = befehl.commands["geheimnis"].commands["setzen"]
    assert {p.name for p in setzen.params} == {"name", "db", "config"}
    setze_schluessel(monkeypatch)
    r = welt.run(
        "einstellungen",
        "geheimnis",
        "setzen",
        "llm.api_key",
        eingabe="sk-geheim-4711\n\n",
        env={"ACCOUNTI_BENUTZER": "jan"},
    )
    assert r.exit_code == 0, r.output
    assert "Geheimnis llm.api_key gesetzt" in text(r)
    assert "sk-geheim" not in r.output
    with mit_quelle(DatenbankQuelle(welt.url)):
        assert geheimnis("llm.api_key") == "sk-geheim-4711\n"
    r = welt.run("einstellungen", "geheimnis", "liste")
    heute = date.today().strftime("%d.%m.%Y")
    assert f"llm.api_key: «gesetzt am {heute} von jan»" in r.output
    assert "versand.smtp.passwort: «nicht gesetzt»" in r.output
    r = welt.run("einstellungen", "geheimnis", "setzen", "llm.api_key", eingabe="neu\n")
    assert "Geheimnis llm.api_key ersetzt" in text(r)
    r = welt.run("einstellungen", "zeigen", "llm")
    assert (
        "api_key: «gesetzt am" in r.output and "neu" not in r.output.split("api_key")[1]
    )


def test_geheimnis_von_stdin_grenze_und_zeilenende(welt, monkeypatch):
    """Prüfung P4b tests-6: Die CLI ist die einzige Größengrenze eines Geheimnisses
    (64 KB) — darüber Exit 1, nichts gespeichert, nichts im Journal, der Wert nicht in
    der Ausgabe; genau 64 KB gehen. Ein Windows-Zeilenende (CR LF) fällt ganz
    weg."""
    import io
    from types import SimpleNamespace

    from accounti.befehle import einstellungen as befehle_einstellungen
    from accounti.db.repo_einstellungen import lade_geheimnisse
    from accounti.einstellungen.leser import geheimnis

    setze_schluessel(monkeypatch)
    befehl = ["einstellungen", "geheimnis", "setzen", "llm.api_key"]
    r = welt.run(*befehl, eingabe="geheim-4711" + "x" * (64 * 1024 - 10))
    assert r.exit_code == 1, r.output
    assert "Wert länger als 64 KB" in text(r)
    assert "4711" not in r.output
    with welt.fabrik() as s:
        assert lade_geheimnisse(s) == []
    assert welt.journal("geheimnis_gesetzt") == []
    r = welt.run(*befehl, eingabe="y" * (64 * 1024))
    assert r.exit_code == 0, r.output
    with mit_quelle(DatenbankQuelle(welt.url)):
        assert geheimnis("llm.api_key") == "y" * (64 * 1024)
    # CliRunner liest stdin mit universellen Zeilenenden (aus CR LF wird LF), die
    # Standardeingabe von Python unter Linux nicht (newline="\n") — also wie sie:
    stdin = io.TextIOWrapper(
        io.BytesIO(b"wert-4711\r\n"), encoding="utf-8", newline="\n"
    )
    monkeypatch.setattr(befehle_einstellungen, "sys", SimpleNamespace(stdin=stdin))
    r = welt.run(*befehl)
    assert r.exit_code == 0, r.output
    assert "Geheimnis llm.api_key ersetzt" in text(r)
    with mit_quelle(DatenbankQuelle(welt.url)):
        assert geheimnis("llm.api_key") == "wert-4711"


def test_geheimnis_verdeckt_vom_terminal(welt, monkeypatch):
    from accounti.befehle import einstellungen as befehle_einstellungen
    from accounti.einstellungen.leser import geheimnis

    setze_schluessel(monkeypatch)
    monkeypatch.setattr(befehle_einstellungen, "_ist_terminal", lambda: True)
    r = welt.run(
        "einstellungen",
        "geheimnis",
        "setzen",
        "versand.smtp.passwort",
        eingabe="Kennwort 1\nKennwort 1\n",
    )
    assert r.exit_code == 0, r.output
    assert "Kennwort" not in r.output
    with mit_quelle(DatenbankQuelle(welt.url)):
        assert geheimnis("versand.smtp.passwort") == "Kennwort 1"


def test_geheimnis_fehlerwege(welt, monkeypatch):
    r = welt.run("einstellungen", "geheimnis", "setzen", "mandant.name", eingabe="x\n")
    assert r.exit_code == 1, r.output
    assert "kein Geheimnis" in text(r)
    r = welt.run("einstellungen", "geheimnis", "setzen", "llm.api_key", eingabe="x\n")
    assert r.exit_code == 1, r.output  # ohne ACCOUNTI_SCHLUESSEL
    assert "ACCOUNTI_SCHLUESSEL" in text(r)
    setze_schluessel(monkeypatch)
    r = welt.run(
        "einstellungen",
        "geheimnis",
        "setzen",
        "aufgaben.benachrichtigung.webhook.url",
        eingabe="kein-url-4711\n",
    )
    assert r.exit_code == 1, r.output
    assert "kein-url-4711" not in r.output
    r = welt.run(
        "einstellungen", "geheimnis", "entfernen", "llm.api_key", "--grund", "weg"
    )
    assert r.exit_code == 1, r.output
    assert "nicht gesetzt" in text(r)


def test_geheimnis_mit_benutzern_braucht_code(welt, monkeypatch):
    setze_schluessel(monkeypatch)
    anna = welt.person("anna", Rolle.VERWALTER)
    befehl = ["einstellungen", "geheimnis", "setzen", "llm.api_key"]
    r = welt.run(
        *befehl,
        eingabe="sk-1\n",
        env={"ACCOUNTI_BENUTZER": "anna", "ACCOUNTI_EINMALCODE": "000000"},
    )
    assert r.exit_code == 1, r.output
    assert "Einmalcode falsch" in text(r)
    r = welt.run(
        *befehl,
        eingabe="sk-1\n",
        env={"ACCOUNTI_BENUTZER": "anna", "ACCOUNTI_EINMALCODE": anna.codes.pop()},
    )
    assert r.exit_code == 0, r.output
    r = welt.run(
        "einstellungen",
        "geheimnis",
        "entfernen",
        "llm.api_key",
        "--grund",
        "Schlüssel getauscht",
        env={"ACCOUNTI_BENUTZER": "anna", "ACCOUNTI_EINMALCODE": anna.codes.pop()},
    )
    assert r.exit_code == 0, r.output
    (eintrag,) = welt.journal("geheimnis_entfernt")
    assert eintrag.person == "anna" and "Schlüssel getauscht" in eintrag.grund


# ---------------------------------------------------------------------------
# Übernehmen (A43)
# ---------------------------------------------------------------------------


def test_uebernehmen_mit_grund(welt):
    r = welt.run(
        "einstellungen",
        "setzen",
        "mandant.rechnung.zahlungsziel_tage",
        "21",
        "--grund",
        "g",
    )
    assert r.exit_code == 0, r.output
    r = welt.run("einstellungen", "uebernehmen", "mandant", "--grund", "g")
    assert r.exit_code == 1, r.output
    assert "--aus-datei" in text(r)
    r = welt.run("einstellungen", "uebernehmen", "--aus-datei", "mandant")
    assert r.exit_code != 0
    r = welt.run(
        "einstellungen",
        "uebernehmen",
        "--aus-datei",
        "mandant",
        "--grund",
        "Datei gilt",
    )
    assert r.exit_code == 0, r.output
    assert "mandant: Version 2 gespeichert" in text(r)
    v = welt.versionen("mandant")[-1]
    assert (v.quelle, v.grund) == ("datei_uebernahme", "Datei gilt")
    assert v.daten["rechnung"]["zahlungsziel_tage"] == 14


def test_rat_aus_pruefen_mit_altvorlage_haelt_skr04(welt):
    """Prüfung P4b verhalten-3: Altvorlage (``mandant.kontenrahmen: SKR04``,
    ``buchhaltung`` ohne). Nach einer Änderung an ``mandant`` folgt der Betreiber dem
    Rat aus ``pruefen`` — ``uebernehmen --aus-datei buchhaltung``, dann ``mandant``:
    Beides gelingt, der Kontenrahmen bleibt SKR04."""
    from accounti.konfiguration import lade_buchhaltung
    from tests.test_einstellungen_dienst import ALTVORLAGE

    welt.schreibe(ALTVORLAGE)
    grund = ("--grund", "g")
    r = welt.run(
        "einstellungen", "setzen", "mandant.rechnung.zahlungsziel_tage", "21", *grund
    )
    assert r.exit_code == 0, r.output
    welt.schreibe(
        ALTVORLAGE.replace("skonto_karenz_tage: 3", "skonto_karenz_tage: 5").replace(
            "zahlungsziel_tage: 14}", "zahlungsziel_tage: 30}"
        )
    )
    r = welt.run("einstellungen", "pruefen")
    assert "uebernehmen --aus-datei buchhaltung" in text(r), r.output
    for abschnitt in ("buchhaltung", "mandant"):
        r = welt.run("einstellungen", "uebernehmen", "--aus-datei", abschnitt, *grund)
        assert r.exit_code == 0, r.output
        assert f"{abschnitt}: Version 2 gespeichert" in text(r)
    with mit_quelle(DatenbankQuelle(welt.url)):
        assert lade_buchhaltung(welt.konfig).kontenrahmen == "SKR04"
    r = welt.run("einstellungen", "pruefen")
    assert r.exit_code == 0, r.output
    assert "--aus-datei" not in text(r)


# ---------------------------------------------------------------------------
# pruefen (Schritt 13, M9)
# ---------------------------------------------------------------------------


def test_pruefen_exit_code(welt):
    """Nur eine Abweichung → Exit 0 (Hinweis); gebrochene Kette → Exit 1. Werte
    stehen in keiner Zeile."""
    from accounti.db.tabellen_einstellungen import EinstellungRow

    r = welt.run(
        "einstellungen",
        "setzen",
        "mandant.rechnung.zahlungsziel_tage",
        "21",
        "--grund",
        "g",
    )
    assert r.exit_code == 0, r.output
    r = welt.run("einstellungen", "pruefen")
    assert r.exit_code == 0, r.output
    assert "Hinweis mandant: die Datei weicht ab" in text(r)
    assert "0 Fehler" in text(r)
    with welt.fabrik() as s:
        zeile = s.query(EinstellungRow).one()
        s.add(
            EinstellungRow(
                abschnitt="mandant",
                version=2,
                daten="{}",
                schema_version=zeile.schema_version,
                vollstaendig=True,
                fehlend="[]",
                person="x",
                grund="x",
                quelle="cli",
                erstellt_am=zeile.erstellt_am,
                vorgaenger_hash=zeile.hash,
                hash="0" * 64,
            )
        )
        s.commit()
    r = welt.run("einstellungen", "pruefen")
    assert r.exit_code == 1, r.output
    assert "Fehler mandant: mandant v2: an accounti vorbei verändert (Hash)" in text(r)
    r = welt.run("einstellungen", "pruefen", "--json")
    assert r.exit_code == 1
    befunde = json.loads(r.output)
    assert {"stufe": "fehler", "abschnitt": "mandant"}.items() <= befunde[0].items()
    for wert in ("DE89370400440532013000", "Erika", "Muster GmbH"):
        assert wert not in r.output


def test_pruefen_empfiehlt_vier_augen_fuer_steuermeldungen(welt, monkeypatch):
    """A125: Mit zwei aktiven Freigebern und ohne ``elster.vier_augen`` schlägt
    ``pruefen`` den Schalter vor (Hinweis, Exit 0) — nicht mit nur einem."""
    setze_schluessel(monkeypatch)
    welt.person("anna", Rolle.FREIGEBER)
    r = welt.run("einstellungen", "pruefen")
    assert r.exit_code == 0, r.output
    assert "Vier-Augen" not in r.output
    welt.person("bert", Rolle.FREIGEBER)
    r = welt.run("einstellungen", "pruefen")
    assert r.exit_code == 0, r.output
    assert "Hinweis elster: Vier-Augen für Steuermeldungen einschalten?" in text(r)
    welt.schreibe(MANDANT + "elster:\n  vier_augen: true\n")
    r = welt.run("einstellungen", "pruefen")
    assert r.exit_code == 0 and "Vier-Augen" not in r.output
    # Nachprüfung P4c, Einordnung b): nur aus der Datei — ein Hinweis, kein Fehler
    assert (
        "Hinweis elster: elster.vier_augen kommt nur aus der Konfiguration — ohne "
        "Registry oder ohne eingerichtete Benutzer kann eine eigene --config ihn "
        "übergehen; festhalten mit accounti einstellungen setzen elster.vier_augen "
        "true --grund …"
    ) in " ".join(click.unstyle(r.output).split())


def test_pruefen_nennt_bei_quelle_datei_den_passenden_weg(welt, monkeypatch):
    """Nachprüfung der Nachbesserung (Runde 3), r3-n3: Legt ``einstellungen.quelle:
    datei`` alles fest, gibt es keine Liste ``festgelegt`` — der Hinweis nennt
    ``quelle`` als Weg, ``setzen`` scheitert vorher (Exit 1), danach nicht; mit der
    Festlegung zurück ist der Hinweis weg."""
    setze_schluessel(monkeypatch)
    datei = MANDANT + "elster:\n  vier_augen: true\n"
    welt.schreibe(datei + "einstellungen:\n  quelle: datei\n")
    r = welt.run("einstellungen", "pruefen")
    assert r.exit_code == 0, r.output
    ausgabe = " ".join(click.unstyle(r.output).split())
    assert (
        "true --grund … (dafür einstellungen.quelle: datei vorübergehend aus der "
        "Datei nehmen — das gibt alle Abschnitte frei)"
    ) in ausgabe
    assert "einstellungen.festgelegt" not in ausgabe
    r = welt.run(
        "einstellungen", "setzen", "elster.vier_augen", "true", "--grund", "Probe"
    )
    assert r.exit_code == 1
    assert "in der Datei festgelegt" in " ".join(click.unstyle(r.output).split())
    welt.schreibe(datei)
    r = welt.run(
        "einstellungen", "setzen", "elster.vier_augen", "true", "--grund", "Probe"
    )
    assert r.exit_code == 0, r.output
    welt.schreibe(datei + "einstellungen:\n  quelle: datei\n")
    r = welt.run("einstellungen", "pruefen")
    assert r.exit_code == 0 and "kommt nur aus der Konfiguration" not in r.output


SYSTEM_NICHT_LESBAR = (
    "Hinweis elster: Systemdatenbank nicht lesbar — Vier-Augen-Empfehlung nicht geprüft"
)


@pytest.mark.parametrize(
    "system",
    [
        "kaputt",
        "postgresql://h:keinport/db",
        "postgresql+psycopg://u:Sys-Geheim-4711@127.0.0.1:1/system",
        "sqlite:///{ordner}/fehlt/sys.db",
        "sqlite:///{ordner}/neu-sys.db",
    ],
    ids=["ungueltig", "port", "unerreichbar", "ohne_verzeichnis", "nicht_vorhanden"],
)
def test_pruefen_ohne_lesbare_systemdatenbank(welt, monkeypatch, system):
    """Prüfung P4c verhalten-3: Ist die Systemdatenbank ungültig, unerreichbar oder
    nicht vorhanden, endet ``pruefen`` nicht mit Traceback (wie vor P4c: Exit 0 mit
    Befunden) — ein Hinweis ohne Adresse und Passwort sagt, dass die
    Vier-Augen-Empfehlung nicht geprüft ist. Eine fehlende SQLite-Datei legt
    ``pruefen`` nicht an."""
    system = system.format(ordner=welt.ordner)
    monkeypatch.setenv("ACCOUNTI_SYSTEM_DB", system)
    for umgebung in ({}, {"GITHUB_ACTIONS": "true"}):
        r = welt.run("einstellungen", "pruefen", env=umgebung)
        assert r.exit_code == 0, r.output
        ausgabe = click.unstyle(r.output)
        assert SYSTEM_NICHT_LESBAR in " ".join(ausgabe.split())
        assert "Traceback" not in ausgabe and "Sys-Geheim" not in ausgabe
        assert system not in ausgabe and "127.0.0.1" not in ausgabe
    r = welt.run("einstellungen", "pruefen", "--json")
    assert r.exit_code == 0, r.output
    assert {
        "stufe": "hinweis",
        "abschnitt": "elster",
        "text": SYSTEM_NICHT_LESBAR.removeprefix("Hinweis elster: "),
    } in json.loads(r.output)
    assert not (welt.ordner / "neu-sys.db").exists()
    assert not (welt.ordner / "fehlt").exists()


def test_pruefen_geheimnis_nicht_entschluesselbar(welt, monkeypatch):
    from accounti.bank.tresor import neuer_schluessel

    setze_schluessel(monkeypatch)
    r = welt.run(
        "einstellungen", "geheimnis", "setzen", "llm.api_key", eingabe="sk-4711\n"
    )
    assert r.exit_code == 0, r.output
    monkeypatch.setenv("ACCOUNTI_SCHLUESSEL", neuer_schluessel())
    r = welt.run("einstellungen", "pruefen")
    assert r.exit_code == 0, r.output
    assert "Warnung llm: Geheimnis llm.api_key lässt sich nicht entschlüsseln" in text(
        r
    )
    assert "sk-4711" not in r.output
