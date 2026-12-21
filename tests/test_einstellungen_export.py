"""Export der Einstellungen (Baustein 10c P4c, Schritt 14; Spec A50, AK32, AK33; Plan
N12, G-N5).

``accounti einstellungen export`` schreibt den wirksamen Stand aller Abschnitte als
YAML — den Rückweg aus der Datenbank in die Datei. Zusammen mit
``einstellungen: {quelle: datei}`` ergibt er dieselben Werte (Rundlauf über alle
Lader). Geheimnisse stehen nur als ``${…}``, Passwörter in Adressen als ``***``;
Kommentare (Herkunft, Hinweise) bleiben je eine Zeile und sind maskiert.
"""

from __future__ import annotations

import json
import os
import re
import stat
import typing
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import click
import pytest
import yaml
from pydantic import BaseModel
from sqlalchemy.orm import Session, sessionmaker
from typer.testing import CliRunner

from accounti.anzeige import STEUERZEICHEN
from accounti.aufgaben.benachrichtigung import _webhook_aus_konfiguration
from accounti.aufgaben.einstellungen import lade_aufgaben_einstellungen
from accounti.bank.tresor import neuer_schluessel
from accounti.betrieb.kontext import ohne_passwort
from accounti.cli import app
from accounti.db import init_db, session_factory
from accounti.einstellungen.dienst import (
    Bestaetigung,
    setze_feld,
    setze_geheimnis,
    setze_periodenwert,
)
from accounti.einstellungen.export import (
    _GEHEIMER_NAME,
    _KEIN_GEHEIMNIS,
    REIHENFOLGE,
    exportiere,
    geschwaerzt,
    klingt_geheim,
    ohne_zugang,
)
from accounti.einstellungen.inventar import ABSCHNITTE, LADER, MODELL
from accounti.einstellungen.leser import (
    DatenbankQuelle,
    KonfigurationError,
    geheimnis,
    lies_abschnitt,
    mit_quelle,
    parse_text,
)
from accounti.einstellungen.pruefung import serialisiere
from accounti.erechnung.versand import lade_versand
from accounti.klassifikation.einstellungen import lade_llm
from tests.test_einstellungen_dienst import MANDANT
from tests.test_lader_umbau import AUFRUF, objekt
from tests.werkzeuge.golden_lader import feste_umgebung, ohne_pfad

WURZEL = Path(__file__).resolve().parents[1]
VORLAGE = WURZEL / "config" / "accounti.example.yaml"
JETZT = datetime(2026, 10, 21, 9, 30)
runner = CliRunner()

KW = {
    "grund": "Probe",
    "quelle": "cli",
    "bestaetigung": Bestaetigung(k2=True, verfahren="ohne_benutzer"),
    "berechtigte": lambda recht: None,
}


@pytest.fixture(autouse=True)
def _umgebung(monkeypatch, tmp_path):
    monkeypatch.setenv("ACCOUNTI_KONFIG", str(tmp_path / "fehlt.yaml"))
    monkeypatch.setenv("ACCOUNTI_SCHLUESSEL", neuer_schluessel())
    for name in (
        "ACCOUNTI_DB",
        "ACCOUNTI_GESELLSCHAFT",
        "ACCOUNTI_EINMALCODE",
        "ACCOUNTI_BENUTZER",
        "ACCOUNTI_SYSTEM_DB",
    ):
        monkeypatch.delenv(name, raising=False)
    for name in list(os.environ):
        if name.startswith("ACCOUNTI_GEHEIMNIS_"):
            monkeypatch.delenv(name)
    monkeypatch.chdir(tmp_path)  # nie die Standarddatenbank des Arbeitsordners


@dataclass
class Umgebung:
    url: str
    fabrik: sessionmaker[Session]
    ordner: Path
    konfig: Path

    def schreibe(self, text: str) -> Path:
        self.konfig.write_text(text, encoding="utf-8")
        return self.konfig

    def setze(
        self,
        ziel: str,
        wert: Any,
        *,
        ab: str | None = None,
        person: str = "erika",
        jetzt: datetime | None = None,
    ) -> None:
        kw = {**KW, "person": person, "jetzt": jetzt}
        with mit_quelle(DatenbankQuelle(self.url)), self.fabrik() as s:
            if ab is None:
                setze_feld(s, self.konfig, ziel, wert, **kw)
            else:
                setze_periodenwert(s, self.konfig, ziel, ab, wert, **kw)
            s.commit()

    def geheimnis(self, name: str, wert: str) -> None:
        with self.fabrik() as s:
            setze_geheimnis(
                s,
                "standard",
                name,
                wert,
                person="erika",
                schluessel=os.environ["ACCOUNTI_SCHLUESSEL"],
            )
            s.commit()

    def export(self) -> str:
        with mit_quelle(DatenbankQuelle(self.url)), self.fabrik() as s:
            return exportiere(s, self.konfig)

    def run(self, *argumente: str, mit_db: bool = True) -> Any:
        zusatz = ["--db", self.url, "--config", str(self.konfig)] if mit_db else []
        return runner.invoke(app, [*argumente, *zusatz], env={"COLUMNS": "250"})


@pytest.fixture
def u(tmp_path) -> Iterator[Umgebung]:
    url = f"sqlite:///{tmp_path / 'a.db'}"
    engine, fabrik = session_factory(url)
    init_db(engine)
    yield Umgebung(url, fabrik, tmp_path, tmp_path / "accounti.yaml")
    engine.dispose()


def kommentare(text: str) -> list[str]:
    return [z for z in text.splitlines() if z.startswith("#")]


def zeile_mit(text: str, *teile: str) -> str:
    """Die eine Kommentarzeile, die alle ``teile`` enthält."""
    (treffer,) = [z for z in kommentare(text) if all(t in z for t in teile)]
    return treffer


# ---------------------------------------------------------------------------
# Rundlauf (AK33)
# ---------------------------------------------------------------------------


def _alle_lader() -> dict[str, Callable[[Path], Any]]:
    """Jeder Lader aus ``inventar.LADER`` mit seiner Signatur (wie
    ``test_lader_umbau``)."""
    return {name: AUFRUF.get(name) or objekt(name) for name in LADER}


def _lauf(lader: Callable[[Path], Any], pfad: Path) -> Any:
    try:
        wert = lader(pfad)
    except Exception as fehler:  # noqa: BLE001 — der Fehler ist das Ergebnis
        wert = fehler
    return ohne_pfad(serialisiere(wert), pfad)


GEHEIME_SCHLUESSEL = {"passwort", "api_key"}


def _ohne_geheimes(wert: Any) -> Any:
    """Werte von Geheimfeldern weg — sie vergleicht ``_wirksame_geheimnisse``: ein
    Geheimnis der Datenbank steht nie im Modell (D8), nach dem Export kommt es aus
    der Umgebung."""
    if isinstance(wert, dict):
        return {
            k: "<geheim>" if k in GEHEIME_SCHLUESSEL else _ohne_geheimes(v)
            for k, v in wert.items()
        }
    if isinstance(wert, list):
        return [_ohne_geheimes(v) for v in wert]
    return wert


def _wirksame_geheimnisse(pfad: Path) -> dict[str, str | None]:
    """Was die Verbrauchsstellen bekommen: Wert im Modell, sonst das Geheimnis."""
    return {
        "versand.smtp.passwort": lade_versand(pfad).smtp.passwort
        or geheimnis("versand.smtp.passwort"),
        "llm.api_key": lade_llm(pfad).api_key or geheimnis("llm.api_key"),
    }


def test_rundlauf_gleiche_wirksame_werte(u, monkeypatch):
    """AK33: Versionen in drei Abschnitten (mit ``elster.vier_augen`` aus Schritt 11
    und einem Periodenwert; dazu Geheimnisse der Datenbank) →
    Export → mit ``einstellungen: {quelle: datei}`` liefern alle Lader dasselbe —
    gegen dieselbe Datenbank (die Versionen ruhen) und gegen eine leere (die Datei
    allein). Geheimnisse mit gesetzter Umgebungsvariable gleich."""
    vorlage = VORLAGE.read_text(encoding="utf-8")
    smtp = next(z for z in vorlage.splitlines() if "ACCOUNTI_SMTP_PASSWORT" in z)
    u.schreibe(vorlage.replace(smtp + "\n", ""))  # SMTP-Passwort als Geheimnis
    lader = _alle_lader()
    with feste_umgebung():
        u.setze("mandant.rechnung.zahlungsziel_tage", 21)
        u.setze("elster.voranmeldungszeitraum", "quartal", ab="2027")
        u.setze("elster.vier_augen", True)  # Schritt 11 (A125)
        u.setze("zahlung.vorlauf_tage", 5)
        u.geheimnis("versand.smtp.passwort", "rundlauf-smtp-4711")
        u.geheimnis("llm.api_key", "rundlauf-llm-4711")
        u.geheimnis("elster.pin", "PIN-90817")
        with mit_quelle(DatenbankQuelle(u.url)):
            vorher = {n: _lauf(f, u.konfig) for n, f in lader.items()}
            geheim_vorher = _wirksame_geheimnisse(u.konfig)
        firma = vorher["accounti.konfiguration.lade_firma"]
        assert firma["rechnung"]["zahlungsziel_tage"] == 21
        assert vorher["accounti.elster.konfiguration.lade_elster"]["vier_augen"] is True
        export = u.export()
        for wert in ("rundlauf-smtp-4711", "rundlauf-llm-4711", "PIN-90817", "v1:"):
            assert wert not in export, wert
        datei = u.ordner / "export.yaml"
        datei.write_text("einstellungen:\n  quelle: datei\n" + export, "utf-8")
        monkeypatch.setenv(
            "ACCOUNTI_GEHEIMNIS_VERSAND_SMTP_PASSWORT", "rundlauf-smtp-4711"
        )
        leer = DatenbankQuelle(f"sqlite:///{u.ordner / 'leer.db'}")
        for quelle in (DatenbankQuelle(u.url), leer):
            with mit_quelle(quelle):
                nachher = {n: _lauf(f, datei) for n, f in lader.items()}
                assert _wirksame_geheimnisse(datei) == geheim_vorher
            for name in lader:
                assert _ohne_geheimes(nachher[name]) == _ohne_geheimes(vorher[name]), (
                    name
                )
    assert geheim_vorher == {
        "versand.smtp.passwort": "rundlauf-smtp-4711",
        "llm.api_key": "golden-llm-schluessel",  # ${ANTHROPIC_API_KEY} der Datei
    }


# ---------------------------------------------------------------------------
# Geheimnisse und Passwörter (AK32, N12)
# ---------------------------------------------------------------------------

GEHEIM = "Sehr-Geheim-4711"
LLM_GEHEIM = "sk-llm-geheim-0815"
URL_GEHEIM = "https://hooks.example/T0/token-geheim-0042"
PIN = "PIN-55117"
MIT_GEHEIMFELDERN = """versand:
  absender: "Muster <r@muster.example>"
  smtp: {host: smtp.muster.example, port: 587, benutzer: r@muster.example}
llm:
  api_key: "${MEIN_LLM_SCHLUESSEL}"
aufgaben:
  benachrichtigung:
    kanaele: [webhook]
elster:
  bundesland: BY
"""


def test_geheimnis_als_platzhalter(u, monkeypatch):
    """AK32: Gesetzte Geheimnisse stehen nie im Export, nur als
    ``${ACCOUNTI_GEHEIMNIS_<NAME>}`` mit Hinweis; ein ``${VAR}`` der Datei bleibt;
    ``elster.pin`` ist nur ein Kommentar mit dem Weg über ``accounti elster pin``.
    Mit gesetzter Variable bekommt die Verbrauchsstelle denselben Wert."""
    u.schreibe(MIT_GEHEIMFELDERN)
    u.geheimnis("versand.smtp.passwort", GEHEIM)
    u.geheimnis("llm.api_key", LLM_GEHEIM)
    u.geheimnis("aufgaben.benachrichtigung.webhook.url", URL_GEHEIM)
    u.geheimnis("elster.pin", PIN)
    export = u.export()
    for wert in (GEHEIM, LLM_GEHEIM, URL_GEHEIM, "token-geheim", PIN, "v1:"):
        assert wert not in export, wert
    daten = yaml.safe_load(export)
    smtp = "ACCOUNTI_GEHEIMNIS_VERSAND_SMTP_PASSWORT"
    webhook = "ACCOUNTI_GEHEIMNIS_AUFGABEN_BENACHRICHTIGUNG_WEBHOOK_URL"
    assert daten["versand"]["smtp"]["passwort"] == f"${{{smtp}}}"
    assert daten["llm"]["api_key"] == "${MEIN_LLM_SCHLUESSEL}"  # der Datei
    assert daten["aufgaben"]["benachrichtigung"]["webhook"]["url"] == f"${{{webhook}}}"
    assert "pin" not in daten["elster"]
    for name in (smtp, webhook):
        assert "Wert als Umgebungsvariable" in zeile_mit(export, name, "bereitstellen")
    assert not [z for z in kommentare(export) if "MEIN_LLM_SCHLUESSEL" in z]
    assert "accounti elster pin" in zeile_mit(export, "elster.pin")
    # die Datei allein (ohne Datenbank), Werte aus der Umgebung
    datei = u.ordner / "export.yaml"
    datei.write_text(export, encoding="utf-8")
    monkeypatch.setenv(smtp, GEHEIM)
    monkeypatch.setenv(webhook, URL_GEHEIM)
    with mit_quelle(None):
        assert lade_versand(datei).smtp.passwort == GEHEIM
        einst = lade_aufgaben_einstellungen(datei)
        assert _webhook_aus_konfiguration(einst, datei).url == URL_GEHEIM


def test_ohne_geheimnis_kein_platzhalter(u):
    """Nicht gesetzte Geheimfelder bekommen keinen Platzhalter (der Lader nähme sonst
    eine fehlende Variable als Fehler) und keinen Hinweis."""
    u.schreibe(MIT_GEHEIMFELDERN)
    export = u.export()
    daten = yaml.safe_load(export)
    assert "passwort" not in daten["versand"]["smtp"]
    assert "webhook" not in daten["aufgaben"]["benachrichtigung"]
    assert "ACCOUNTI_GEHEIMNIS_" not in export
    assert not [z for z in kommentare(export) if "elster.pin" in z]


KLARTEXT = """versand:
  absender: "Muster <r@muster.example>"
  smtp: {host: smtp.muster.example, benutzer: r, passwort: "Klar-Smtp-4711"}
belegkanaele:
  email:
    - {name: rechnungen, host: imap.example, benutzer: r, passwort: "Klar-Imap-4711"}
  connectoren:
    - name: portal
      typ: json
      basis_url: "https://api.portal.example/v1"
      kopfzeilen: {Authorization: "Bearer Klar-Kopf-4711", X-Api-Key: "{zugang}"}
elster:
  pin: "Klar-Pin-4711"
aufgaben:
  benachrichtigung:
    kanaele: [webhook]
    webhook: {url: "https://hooks.example/T0/Klar-Hook-4711", timeout_sekunden: 5}
altsystem:
  api_token: "Klar-Token-4711"
  zugang: {passwort: "Klar-Alt-4711", benutzer: jan}
  liste: ["Klar-Liste-4711"]
  hook: "https://x.example/h?a=1&token=Klar-Abfrage-4711&b=2"
  quelle: "https://jan:Klar-Url-4711@x.example/daten"
  credentials: {id: "Klar-Unter-4711", aktiv: true, versuche: 3}
"""


def test_klartext_der_datei_nie_im_export(u):
    """Klartext in einem Geheimfeld der Datei gibt der Export nie weiter: Er wird zum
    Platzhalter — ebenso ein Wert unter einem Schlüssel, der nach Geheimnis klingt
    (und alles darunter), auch in einem unbekannten Abschnitt; Zugangsdaten und
    Token in Adressen werden ``***``. Platzhalter (``{zugang}``, ``${VAR}``),
    Wahrheitswerte und andere Werte bleiben."""
    u.schreibe(KLARTEXT)
    export = u.export()
    assert "Klar-" not in export.replace("Klar-Liste-4711", "")
    daten = yaml.safe_load(export)
    assert daten["versand"]["smtp"]["passwort"] == (
        "${ACCOUNTI_GEHEIMNIS_VERSAND_SMTP_PASSWORT}"
    )
    (postfach,) = daten["belegkanaele"]["email"]
    assert postfach["passwort"] == (
        "${ACCOUNTI_GEHEIMNIS_BELEGKANAELE_EMAIL_RECHNUNGEN_PASSWORT}"
    )
    assert postfach["benutzer"] == "r"
    (connector,) = daten["belegkanaele"]["connectoren"]
    assert connector["kopfzeilen"] == {
        "Authorization": (
            "${ACCOUNTI_GEHEIMNIS_BELEGKANAELE_CONNECTOREN_PORTAL_KOPFZEILEN_"
            "AUTHORIZATION}"
        ),
        "X-Api-Key": "{zugang}",
    }
    assert "pin" not in daten["elster"]
    assert "accounti elster pin" in zeile_mit(export, "elster.pin")
    assert daten["aufgaben"]["benachrichtigung"]["webhook"] == {
        "url": "${ACCOUNTI_GEHEIMNIS_AUFGABEN_BENACHRICHTIGUNG_WEBHOOK_URL}",
        "timeout_sekunden": 5,
    }
    assert daten["altsystem"] == {
        "api_token": "${ACCOUNTI_GEHEIMNIS_ALTSYSTEM_API_TOKEN}",
        "zugang": {  # „zugang“ klingt nach Geheimnis (Prüfung P4c sicher-2)
            "passwort": "${ACCOUNTI_GEHEIMNIS_ALTSYSTEM_ZUGANG_PASSWORT}",
            "benutzer": "${ACCOUNTI_GEHEIMNIS_ALTSYSTEM_ZUGANG_BENUTZER}",
        },
        "liste": ["Klar-Liste-4711"],  # kein Schlüssel, der nach Geheimnis klingt
        "hook": "https://x.example/h?a=1&token=***&b=2",
        "quelle": "https://jan:***@x.example/daten",
        "credentials": {
            "id": "${ACCOUNTI_GEHEIMNIS_ALTSYSTEM_CREDENTIALS_ID}",
            "aktiv": True,
            "versuche": "${ACCOUNTI_GEHEIMNIS_ALTSYSTEM_CREDENTIALS_VERSUCHE}",
        },
    }
    for feld in ("altsystem.hook", "altsystem.quelle"):
        assert "Passwort ergänzen oder ${VAR}" in zeile_mit(export, f"# {feld}:")
    for name in (
        "VERSAND_SMTP_PASSWORT",
        "AUFGABEN_BENACHRICHTIGUNG_WEBHOOK_URL",
        "ALTSYSTEM_API_TOKEN",
    ):
        assert "Umgebungsvariable" in zeile_mit(export, f"ACCOUNTI_GEHEIMNIS_{name}")


def _modelle(typ: Any, gesehen: set[type]) -> Iterator[type[BaseModel]]:
    """``typ`` und jedes Modell darin (auch in ``list[…]``, ``X | None``)."""
    if typing.get_origin(typ) is not None:
        for arg in typing.get_args(typ):
            yield from _modelle(arg, gesehen)
    elif isinstance(typ, type) and issubclass(typ, BaseModel) and typ not in gesehen:
        gesehen.add(typ)
        yield typ
        for feld in typ.model_fields.values():
            yield from _modelle(feld.annotation, gesehen)


def test_geheim_klingende_modellfelder_sind_geheimnisse():
    """Strukturtest: Jedes Feld eines Abschnittsmodells, dessen Name nach Geheimnis
    klingt, ist eines (der Export macht es zum Platzhalter) oder steht in
    ``_KEIN_GEHEIMNIS`` — ein neues Feld wie ``session_minuten`` fiele sonst im
    Rundlauf als Platzhalter aus."""
    treffer = set()
    for punktname in MODELL.values():
        for modell in _modelle(objekt(punktname), set()):
            for name, feld in modell.model_fields.items():
                for n in {name, feld.alias or name}:
                    if _GEHEIMER_NAME.search(n):
                        treffer.add(f"{modell.__name__}.{n}")
    ausgenommen = {
        "AuthEinstellungen.passwort_mindestlaenge",
        "ServerEinstellungen.cookie_sicher",
        "EricEinstellungen.pin_datei",  # ein Pfad (Prüfung P4c sicher-2: „pin“)
        "MahnEinstellungen.zugang_tage",  # Zugang einer Mahnung, kein Zugangsdatum
    }
    assert (
        treffer
        == {
            "EmailPostfach.passwort",
            "LlmEinstellungen.api_key",
            "SmtpKonfiguration.passwort",
        }
        | ausgenommen
    )
    assert {t.rpartition(".")[2] for t in ausgenommen} == _KEIN_GEHEIMNIS


# Prüfung P4c sicher-2: auch deutsche und kurze Namen für Zugangsdaten
GEHEIME_NAMEN = (
    "zugang",
    "Zugangsdaten",
    "X-Zugang",
    "pin",
    "PIN",
    "x_pin",
    "pass",
    "db_pass",
    "sig",
    "x-sig",
    "schluessel",
    "Schlüssel",
    "api_schluessel",
    "privater_schlüssel",
    "verschluesselungs_schluessel",
    "bu_schluessel_token",
)
# fachliche Schlüssel und Namen, die nur ähnlich klingen — sie bleiben Werte (der
# Rundlauf echter Buchhaltungswerte bräche sonst)
FACHLICHE_NAMEN = (
    "bu_schluessel",
    "BU-Schlüssel",
    "steuerschluessel",
    "Steuerschlüssel",
    "steuer_schluessel",
    "buchungsschluessel",
    "buchungs_schluessel",
    "kontenschluessel",
    "konten_schluessel",
    "Konto-Schlüssel",
    "kostenstellen_schluessel",
    "ust_schluessel",
    "verschluesselung",
    "verschluesselungs_parameter_version",
    "pin_datei",
    "zugang_tage",
    "spin",
    "pinguin",
    "passiv",
    "kompass",
    "signatur",
    "ermaessigte_artikel",
    "eingang",
)


def test_geheime_und_fachliche_namen():
    """Strukturtest (Prüfung P4c sicher-2): ``zugang``, ``pin``, ``pass``, ``sig``
    (als Wort) und ``schlüssel`` klingen nach Geheimnis — fachliche Schlüssel
    (Steuer-, BU-, Buchungs-, Kontenschlüssel) und die Ausnahmen in
    ``_KEIN_GEHEIMNIS`` nicht. Dieselbe Heuristik gilt im Anhang der
    Verfahrensdokumentation (``geschwaerzt``)."""
    assert [n for n in GEHEIME_NAMEN if not klingt_geheim(n)] == []
    assert [n for n in FACHLICHE_NAMEN if klingt_geheim(n)] == []
    assert {
        "passwort_mindestlaenge",
        "cookie_sicher",
        "pin_datei",
        "zugang_tage",
    } == _KEIN_GEHEIMNIS
    assert geschwaerzt({n: "w" for n in GEHEIME_NAMEN}) == dict.fromkeys(
        GEHEIME_NAMEN, "***"
    )
    assert geschwaerzt({n: "w" for n in FACHLICHE_NAMEN}) == dict.fromkeys(
        FACHLICHE_NAMEN, "w"
    )


def test_nur_reine_platzhalter_bleiben():
    """Prüfung P4c sicher-2 (a): Unter einem Schlüssel, der nach Geheimnis klingt,
    bleibt nur ein reiner Platzhalter (``${VAR}``, ``{zugang}``, höchstens mit festem
    Präfix wie „Bearer “) — Klartext neben ``${VAR}`` ist ein Geheimnis."""
    werte = {
        "api_token": "abc-${X}",
        "passwort": "hunter2-${X}",
        "x_token": "${X}",
        "Authorization": "Bearer {zugang}",
        "X-Api-Key": "Bearer ${X}",
        "cookie": "sid=${X}",
        "secret": "${X}\n",
    }
    assert geschwaerzt(werte) == {
        "api_token": "***",
        "passwort": "***",
        "x_token": "${X}",
        "Authorization": "Bearer {zugang}",
        "X-Api-Key": "Bearer ${X}",
        "cookie": "sid=${X}",
        "secret": "***",
    }


TEILPLATZHALTER = """versand:
  absender: "Muster <r@muster.example>"
  smtp: {host: smtp.muster.example, benutzer: r, passwort: "hunter2 ${ACCOUNTI_SUFFIX}"}
llm:
  api_key: "sk-live-1234${X}"
aufgaben:
  benachrichtigung:
    kanaele: [webhook]
    webhook: {url: "https://hooks.slack.com/services/T000/B000/GEHEIMPFAD?x=${Y}"}
belegkanaele:
  connectoren:
    - name: portal
      typ: json
      basis_url: "https://api.portal.example/v1?access_token=TOK-GEHEIM&code=AZCODE&s=1"
      kopfzeilen:
        Authorization: "Bearer {zugang}"
        X-Token: "${PORTAL_TOKEN}"
        X-Zugang: "HDRGEHEIM"
      liste: {pfad: /docs, parameter: {sig: s-geheim, seite: "1"}}
eigenes:
  api_token: "abc-geheim-${X}"
  zugangsdaten: {benutzer: jan, kennung: K-4711}
  pass: klartextpass
  pin: "9876"
  schluessel: abcdef
  sig: s-geheim
  db_pass: dbpass
  api_schluessel: API-SCHL
  bu_schluessel: 9
  steuerschluessel: 19
  buchungs_schluessel: 40
  konten_schluessel: K1
  verschluesselung: ssl
  zugang_tage: 3
  pin_datei: /etc/pin.enc
"""


def test_teilplatzhalter_und_deutsche_namen_nie_im_export(u):
    """Prüfung P4c sicher-2: Klartext neben ``${VAR}`` in einem Geheimfeld oder unter
    einem Schlüssel, der nach Geheimnis klingt, wird Platzhalter; ebenso Werte unter
    ``zugang``, ``pin``, ``pass``, ``sig``, ``schlüssel`` und ``code=`` einer Adresse.
    Fachliche Schlüssel (BU-, Steuer-, Buchungs-, Kontenschlüssel) bleiben."""
    u.schreibe(TEILPLATZHALTER)
    export = u.export()
    for geheim in (
        "hunter2",
        "sk-live",
        "GEHEIMPFAD",
        "TOK-GEHEIM",
        "AZCODE",
        "HDRGEHEIM",
        "s-geheim",
        "abc-geheim",
        "K-4711",
        "klartextpass",
        "9876",
        "abcdef",
        "dbpass",
        "API-SCHL",
    ):
        assert geheim not in export, geheim
    daten = yaml.safe_load(export)
    v = "ACCOUNTI_GEHEIMNIS_"
    assert daten["versand"]["smtp"]["passwort"] == f"${{{v}VERSAND_SMTP_PASSWORT}}"
    assert daten["llm"]["api_key"] == f"${{{v}LLM_API_KEY}}"
    assert daten["aufgaben"]["benachrichtigung"]["webhook"]["url"] == (
        f"${{{v}AUFGABEN_BENACHRICHTIGUNG_WEBHOOK_URL}}"
    )
    for feld in ("VERSAND_SMTP_PASSWORT", "LLM_API_KEY"):
        assert "Klartext, nicht exportiert" in zeile_mit(export, f"{v}{feld}")
    (connector,) = daten["belegkanaele"]["connectoren"]
    assert connector["basis_url"] == (
        "https://api.portal.example/v1?access_token=***&code=***&s=1"
    )
    assert connector["kopfzeilen"]["Authorization"] == "Bearer {zugang}"
    assert connector["kopfzeilen"]["X-Token"] == "${PORTAL_TOKEN}"
    assert connector["kopfzeilen"]["X-Zugang"].startswith(f"${{{v}")
    assert connector["liste"]["parameter"]["sig"].startswith(f"${{{v}")
    assert connector["liste"]["parameter"]["seite"] == "1"
    eigenes = daten["eigenes"]
    for name in ("api_token", "pass", "pin", "schluessel", "sig", "db_pass"):
        assert eigenes[name] == f"${{{v}EIGENES_{name.upper()}}}", name
    assert eigenes["api_schluessel"] == f"${{{v}EIGENES_API_SCHLUESSEL}}"
    assert set(eigenes["zugangsdaten"].values()) == {
        f"${{{v}EIGENES_ZUGANGSDATEN_BENUTZER}}",
        f"${{{v}EIGENES_ZUGANGSDATEN_KENNUNG}}",
    }
    fachlich = {
        "bu_schluessel": 9,
        "steuerschluessel": 19,
        "buchungs_schluessel": 40,
        "konten_schluessel": "K1",
        "verschluesselung": "ssl",
        "zugang_tage": 3,
        "pin_datei": "/etc/pin.enc",
    }
    assert {k: eigenes[k] for k in fachlich} == fachlich


ADRESSEN = """database:
  url: "postgresql+psycopg://u:Sup3rPw@h/db"
gesellschaften:
  systemdatenbank: "postgresql+psycopg://sys:SysPw9@h:5432/system"
  eintraege:
    a:
      name: A
      datenbank: "postgresql+psycopg://a:${PG_PASS_A}@h/a"
      archiv: archiv/a
      konfiguration: config/a.yaml
    b:
      name: B
      datenbank: "postgresql+psycopg://b:Mit@AtPw7/x@h/b"
      archiv: archiv/b
      konfiguration: config/b.yaml
    c:
      name: C
      datenbank: "postgresql+psycopg://c@h/c?sslmode=require&password=QueryPw5"
      archiv: archiv/c
      konfiguration: config/c.yaml
    d:
      name: D
      datenbank: "${ACCOUNTI_DB_D}"
      archiv: archiv/d
      konfiguration: config/d.yaml
"""


def test_datenbank_passwort_geschwaerzt(u):
    """N12: Passwörter in Datenbank-Adressen (``database``, Systemdatenbank, Einträge
    der Registry) stehen als ``***`` — auch mit ``@`` im Passwort und als
    ``password=`` der Abfrage; ein ``${VAR}`` der Datei bleibt stehen."""
    u.schreibe(ADRESSEN)
    export = u.export()
    for wert in ("Sup3rPw", "SysPw9", "AtPw7", "QueryPw5"):
        assert wert not in export, wert
    daten = yaml.safe_load(export)
    assert daten["database"]["url"] == "postgresql+psycopg://u:***@h/db"
    g = daten["gesellschaften"]
    assert g["systemdatenbank"] == "postgresql+psycopg://sys:***@h:5432/system"
    eintraege = g["eintraege"]
    assert eintraege["a"]["datenbank"] == "postgresql+psycopg://a:${PG_PASS_A}@h/a"
    assert eintraege["b"]["datenbank"] == "postgresql+psycopg://b:***@h/b"
    assert eintraege["c"]["datenbank"] == (
        "postgresql+psycopg://c@h/c?sslmode=require&password=***"
    )
    assert eintraege["d"]["datenbank"] == "${ACCOUNTI_DB_D}"
    assert eintraege["a"]["archiv"] == "archiv/a"
    for feld in (
        "database.url",
        "gesellschaften.systemdatenbank",
        "gesellschaften.eintraege.b.datenbank",
        "gesellschaften.eintraege.c.datenbank",
    ):
        assert "Passwort ergänzen oder ${VAR}" in zeile_mit(export, f"# {feld}:")
    for feld in ("eintraege.a.", "eintraege.d."):
        assert not [z for z in kommentare(export) if feld in z]


# Prüfung P4c verhalten-2/sicher-3: Texte und Adressen ohne Passwort bleiben, wie sie
# sind — ein Port oder Doppelpunkt vor einem „@“ hinter dem ersten Pfadabschnitt bzw.
# in Abfrage oder Fragment hinter einem Pfad ist kein Passwort; ohne Pfad und mit „@“
# im ersten Pfadabschnitt siehe ``GESCHWAERZT`` (Grenzen, tests-doku-n1/-m2)
UNVERAENDERT = (
    "Bitte zahlen Sie {summe} bis {frist}. Fragen (siehe https://firma.example): "
    "buchhaltung@firma.example",
    "Online zahlen: https://pay.firma.example. Kontakt: buchhaltung@firma.example",
    # Gegenprüfung der Behebung, code-n3: ein Text, der mit einer Adresse beginnt
    # (als Adresse gelesen: Benutzer „pay.firma.example — Fragen“, Passwort
    # „ buchhaltung“); im Text bleibt auch die Abfrage
    "https://pay.firma.example — Fragen: buchhaltung@firma.example",
    "https://firma.example/zahlen Kontakt: info@firma.example",
    "https://pay.firma.example/?code=4711 — der Zahlcode steht auf der Rechnung",
    "https://chat.example:8443/hooks/abc?user=me@example.com",
    "https://dav.example:8443/cal/user@example.com",
    "imap://h.example:993/INBOX#a@b",
    "Portal https://firma.example:8443 — Kontakt: info@firma.example",
    "postgresql://host:5432/db?application_name=a@b",
    "postgresql://h:5432/db",
    "sqlite:///pfad/a.db",
    "postgresql://u@h/db?passwort_hinweis=x",
    # Nachprüfung P4c, code-m2: eine zweite Adresse („ https://…“) in den
    # vermeintlichen Zugangsdaten — ein Satz, keine Adresse mit Passwort
    "https://a.example und https://b.example: Fragen an x@y.example",
    # Nachprüfung der Nachbesserung (Runde 3), r3-n1: der erste Doppelpunkt steht in
    # einer Zahl (Uhrzeit, Telefon, „Ref:4711“), Leerraum davor, und dahinter folgt
    # nach einem weiteren Wort ein Satz („…, Fragen: a@…“) — ein Text
    "https://pay.firma.example — Hotline 08:00–18:00, Fragen: zahlung@firma.example",
    "https://firma.example — Öffnungszeiten 08:00–16:00 — Kontakt: info@firma.example",
    "https://firma.example — Tel. 089:1234, Fragen: info@firma.example",
    "https://firma.example Ref:4711, Fragen: info@firma.example",
    # r3-n2: die weitere Adresse beginnt im Benutzer — der Doppelpunkt nach dem
    # Benutzer beendet ihr Schema, auch ohne Leerraum direkt davor
    "https://a.example —https://b.example: Fragen an x@y.example",
)
# (Adresse, geschwärzt) — das Passwort der Zugangsdaten und Abfrageparameter mit
# Passwort-Bedeutung (Schlüssel %-dekodiert, ohne Groß-/Kleinschreibung)
GESCHWAERZT = (
    ("postgresql+psycopg://u:pw@h/db", "postgresql+psycopg://u:***@h/db"),
    ("postgresql://u:p@ss/w@h:5/db", "postgresql://u:***@h:5/db"),
    ("postgresql://u:p@ss@h/db", "postgresql://u:***@h/db"),
    ("postgresql://u:pa?ss#x@h/db", "postgresql://u:***@h/db"),
    ("postgresql://u:2024#Sommer@h/db", "postgresql://u:***@h/db"),
    ("postgresql://u:aB3/xY+z==@h:5432/db", "postgresql://u:***@h:5432/db"),
    ("postgresql://u:pw@[::1]:5432/db", "postgresql://u:***@[::1]:5432/db"),
    ("redis://:pw@h:6379/0", "redis://:***@h:6379/0"),
    (
        "postgresql://u@h/db?password=geheim&x=1",
        "postgresql://u@h/db?password=***&x=1",
    ),
    (
        "postgresql://u:geheim@h/db?sslpassword=keygeheim&password=x",
        "postgresql://u:***@h/db?sslpassword=***&password=***",
    ),
    ("postgresql://h/db?pass%77ord=geheim", "postgresql://h/db?pass%77ord=***"),
    ("postgresql://u@h/db?PassWord=geheim", "postgresql://u@h/db?PassWord=***"),
    (
        "postgresql:///db?host=/tmp&user=u&passwd=geheim&pwd=g2",
        "postgresql:///db?host=/tmp&user=u&passwd=***&pwd=***",
    ),
    # ein „@“ hinter den Zugangsdaten in Abfrage oder Fragment bleibt
    (
        "https://u:pw@chat.example/hooks?user=me@example.com",
        "https://u:***@chat.example/hooks?user=me@example.com",
    ),
    (
        "postgresql://u:pw@h/db?application_name=a@b",
        "postgresql://u:***@h/db?application_name=a@b",
    ),
    ("imap://u:pw@h.example:993/INBOX#a@b", "imap://u:***@h.example:993/INBOX#a@b"),
    # im Freitext nur „schema://benutzer:passwort@“, nie darüber hinaus
    (
        "Server postgresql://u:geheim@h/db — Fragen: it@firma.example",
        "Server postgresql://u:***@h/db — Fragen: it@firma.example",
    ),
    ("(https://jan:geheim@h.example)", "(https://jan:***@h.example)"),
    # Gegenprüfung der Behebung, code-n1: Leerraum in Benutzer oder Passwort einer
    # Adresse (SQLAlchemy nimmt ihn an) und an den Enden des Werts — die ganze
    # Adresse; ein Satz dahinter („Fragen: …“) bleibt
    ("postgresql://u:Ge heim1@h/db", "postgresql://u:***@h/db"),
    ("postgresql://u:Ge\theim1@h/db", "postgresql://u:***@h/db"),
    ("postgresql://mein user:Geheim1@h/db", "postgresql://mein user:***@h/db"),
    ("postgresql://u:Ge@heim1@h/db\n", "postgresql://u:***@h/db\n"),
    ("postgresql://u:Ge@heim 1@h/db", "postgresql://u:***@h/db"),
    ("postgresql://u: geheim@h/db", "postgresql://u:***@h/db"),
    (" postgresql://u:Ge heim1@h/db", " postgresql://u:***@h/db"),
    (
        "postgresql+psycopg://buchhaltung:Mein Sicheres Kennwort@db.example:5432/a",
        "postgresql+psycopg://buchhaltung:***@db.example:5432/a",
    ),
    (
        "https://u:pw@h.example — Fragen: buchhaltung@firma.example",
        "https://u:***@h.example — Fragen: buchhaltung@firma.example",
    ),
    # Nachprüfung P4c, code-m2 (Rückschritt gegenüber main): (A) Leerraum im
    # Benutzer und „: “ bzw. „ :“ im Passwort — kein Satz, solange der Leerraum nicht
    # am Trenner steht; (B) jede weitere Adresse hinter der ersten; (C) „#“ und „?“
    # im Passwort einer Adresse im Freitext
    (
        "postgresql+psycopg://mein user:Kennwort: Sommer@h/db",
        "postgresql+psycopg://mein user:***@h/db",
    ),
    ("postgresql://mein\tuser:a :b@h/db", "postgresql://mein\tuser:***@h/db"),
    (
        "https://u:pw@h.example/a und https://v:pw2@k.example/b",
        "https://u:***@h.example/a und https://v:***@k.example/b",
    ),
    (
        "Text mit https://u:2024#Sommer@h.example/x drin",
        "Text mit https://u:***@h.example/x drin",
    ),
    ("Bitte https://u:pw?x@h.example/x", "Bitte https://u:***@h.example/x"),
    # Nachprüfung der Nachbesserung (Runde 3), r3-n2: „ schema://“ im Passwort macht
    # keinen Satz — eine weitere Adresse nur, wenn der Doppelpunkt nach dem Benutzer
    # ihr Schema beendet
    ("postgresql://u:Gx71 https://x@h/db", "postgresql://u:***@h/db"),
    ("postgresql://u://Ge heim@h/db", "postgresql://u:***@h/db"),
    # code-m2 (Rest, Runde 3): Leerraum nur am Ende des Benutzers („u :pw“) ist kein
    # Leerraum im Benutzer — kein Satz, wie auf main geschwärzt
    ("postgresql://u :Gx71@h/db", "postgresql://u :***@h/db"),
    ("imap://u\t:Gx71@mail.example", "imap://u\t:***@mail.example"),
    (
        "postgresql://mein user:Ge heim imap://x@h/db",
        "postgresql://mein user:***@h/db",
    ),
    # im Zweifel die Adresse (fail-closed): eher zu viel geschwärzt als ein Teil
    # des Passworts stehen gelassen
    ("https://u:p w@h.example/x — Fragen: a@b.example", "https://u:***@b.example"),
    # r3-n1: ein Satz hinter einer Zahl am Trenner nur ohne „@“ davor — und ohne
    # Zahl („Ge heim: x“) oder ohne „Wort: “ dahinter („Tel. 089:1234, Mail a@…“, wie
    # auf main) bleibt es die Adresse
    ("postgresql://mein user:Ge heim: x@h/db", "postgresql://mein user:***@h/db"),
    ("postgresql://mein user:2024: Sommer@h/db", "postgresql://mein user:***@h/db"),
    ("postgresql://u:2024 Sommer: x@h/db", "postgresql://u:***@h/db"),
    (
        "postgresql://mein user:4711@h/db — Fragen: a@b.example",
        "postgresql://mein user:***@b.example",
    ),
    (
        "https://firma.example — Tel. 089:1234, Mail a@b.example",
        "https://firma.example — Tel. 089:***@b.example",
    ),
    # Grenze (Gegenprüfung der Behebung, tests-doku-n1): ohne Pfad ist
    # „rechner:port?…@“ nicht von „benutzer:4711?…@rechner“ (Passwort mit „?“) zu
    # unterscheiden — wie ``rechner_der_adresse`` als Passwort gelesen
    (
        "https://chat.example:8443?user=me@example.com",
        "https://chat.example:***@example.com",
    ),
    ("imap://h.example:993#a@b", "imap://h.example:***@b"),
    (
        "postgresql://db.example:5432?application_name=a@b",
        "postgresql://db.example:***@b",
    ),
    # Grenze (Nachprüfung der Nachbesserung, tests-doku-m2): ein „@“ mit Text davor
    # im ersten Pfadabschnitt beendet Zugangsdaten — „rechner:8443/user@…“ ist nicht
    # von „benutzer:8443/pw@rechner“ (Passwort mit „/“) zu unterscheiden; eine
    # DAV-Adresse ohne Passwort wird so geschwärzt (fail-closed, wie
    # ``rechner_der_adresse``). Ab dem zweiten Pfadabschnitt bleibt sie
    # (``UNVERAENDERT``)
    (
        "https://dav.example:8443/user@example.com/cal",
        "https://dav.example:***@example.com/cal",
    ),
    ("https://rechner:8443/a@b", "https://rechner:***@b"),
)


@pytest.mark.parametrize(
    "adresse",
    [
        *UNVERAENDERT,
        "https://u@h.example/a?x=1",
        "postgresql://u:@h/db",
        "postgresql://u@h/db?password=",
    ],
)
def test_ohne_passwort_laesst_texte_ohne_passwort(adresse):
    """Prüfung P4c verhalten-2/sicher-3: Ein Port oder Doppelpunkt vor einem späteren
    „@“ (Freitext mit Adresse und E-Mail; „@“ hinter dem ersten Pfadabschnitt bzw. in
    Abfrage oder Fragment hinter einem Pfad) ist kein Passwort — der Wert bleibt, wie
    er ist (vorher bis zum letzten „@“ geschwärzt: anderer Rechner, verstümmelter
    Mahntext). Ohne Pfad gilt „rechner:port?…@“ als Passwort, ebenso „rechner:port/…@“
    mit dem „@“ im ersten Pfadabschnitt (``GESCHWAERZT``, Grenzen)."""
    assert ohne_passwort(adresse) == adresse
    assert ohne_passwort(adresse, platzhalter=True) == adresse
    assert ohne_zugang(adresse) == adresse
    assert geschwaerzt(adresse) == adresse


@pytest.mark.parametrize(("adresse", "erwartet"), GESCHWAERZT)
def test_ohne_passwort(adresse, erwartet):
    """``ohne_passwort`` schwärzt das Passwort der Zugangsdaten — auch mit
    unkodiertem ``@``, ``?``, ``#`` oder ``/`` darin (Lesart wie
    ``rechner_der_adresse``) — und Abfrageparameter mit Passwort-Bedeutung
    (``password``, ``sslpassword``, …; Schlüssel %-dekodiert, ohne Groß-/
    Kleinschreibung); in Freitext nur „schema://benutzer:passwort@“. Der Export
    schwärzt dasselbe."""
    assert ohne_passwort(adresse) == erwartet
    assert ohne_zugang(adresse) == erwartet
    assert geschwaerzt(adresse) == erwartet


def test_rundlauf_texte_und_adressen_ohne_passwort(u):
    """Prüfung P4c verhalten-2/sicher-3: Mahntexte (Datenbank) und Adressen ohne
    Passwort gehen unverändert in den Export und kommen mit ``quelle: datei`` gleich
    zurück — ohne den Hinweis „Passwort als *** geschwärzt“. Passwörter in Adressen
    (auch ``sslpassword=``, ``pass%77ord=``) stehen als ``***``, mit Hinweis."""
    from accounti.mahnwesen.konfiguration import lade_mahnwesen

    eigenes = "".join(f"  t{i}: {json.dumps(t)}\n" for i, t in enumerate(UNVERAENDERT))
    eigenes += "".join(
        f"  g{i}: {json.dumps(a)}\n" for i, (a, _) in enumerate(GESCHWAERZT)
    )
    u.schreibe(
        MANDANT
        + 'database:\n  url: "postgresql://host:5432/db?application_name=a@b"\n'
        + "eigenes:\n"
        + eigenes
    )
    u.setze(
        "mahnwesen.stufen",
        [
            {"name": f"Stufe {i}", "ab_tagen": 5 + 10 * i, "text": text}
            for i, text in enumerate(UNVERAENDERT)
        ],
    )
    export = u.export()
    daten = yaml.safe_load(export)
    assert daten["eigenes"] == {
        **{f"t{i}": t for i, t in enumerate(UNVERAENDERT)},
        **{f"g{i}": e for i, (_, e) in enumerate(GESCHWAERZT)},
    }
    assert daten["database"]["url"] == "postgresql://host:5432/db?application_name=a@b"
    for geheim in ("geheim", "keygeheim", "aB3/xY", "Sommer", "heim1", "heim 1"):
        assert geheim not in export.replace("***", ""), geheim
    hinweise = [z for z in kommentare(export) if "Passwort als *** geschwärzt" in z]
    assert sorted(z.split(":")[0] for z in hinweise) == sorted(
        f"# eigenes.g{i}" for i in range(len(GESCHWAERZT))
    )
    datei = u.ordner / "export.yaml"
    datei.write_text("einstellungen:\n  quelle: datei\n" + export, "utf-8")
    with mit_quelle(DatenbankQuelle(u.url)):
        vorher = [s.text for s in lade_mahnwesen(u.konfig).stufen]
        nachher = [s.text for s in lade_mahnwesen(datei).stufen]
        assert lies_abschnitt(datei, "database") == lies_abschnitt(u.konfig, "database")
    assert vorher == nachher == list(UNVERAENDERT)


def test_ohne_passwort_platzhalter():
    """Nur mit ``platzhalter`` bleibt ein Passwort, das nur ``${VAR}`` ist — in den
    Zugangsdaten, in der Abfrage und im Freitext."""
    for adresse in (
        "postgresql://u:${PW}@h/db",
        "postgresql://u@h/db?password=${PW}",
        "Adresse postgresql://u:${PW}@h/db",
    ):
        assert "${PW}" not in ohne_passwort(adresse)
        assert "***" in ohne_passwort(adresse)
        assert ohne_passwort(adresse, platzhalter=True) == adresse
    assert ohne_passwort("postgresql://u:x${PW}@h/db", platzhalter=True) == (
        "postgresql://u:***@h/db"
    )


# ---------------------------------------------------------------------------
# YAML, Reihenfolge, Herkunft
# ---------------------------------------------------------------------------

MIT_ANKERN = (
    MANDANT
    + """aufgaben:
  rollen:
    buchhaltung: &team [jan, erika]
    pruefung: *team
  fristen: &fristen {standard: 7}
pruefung:
  regeln:
    dublette: {fenster_tage: 7}
eigenes:
  a: &geteilt {x: 1}
  b: *geteilt
"""
)


def test_export_ist_gueltiges_yaml_ohne_anker(u):
    """Anker und Aliase der Datei (geteilte Objekte) werden ausgeschrieben — der
    Export ist gültiges YAML, das ``parse_text`` (keine Anker) annimmt, mit denselben
    Abschnitten wie der Leser."""
    u.schreibe(MIT_ANKERN)
    u.setze("mandant.rechnung.zahlungsziel_tage", 21)
    export = u.export()
    marken = [
        t
        for t in yaml.scan(export, Loader=yaml.SafeLoader)
        if isinstance(t, yaml.AnchorToken | yaml.AliasToken)
    ]
    assert marken == []
    daten = parse_text(export, grenze=len(export.encode()) + 1)
    with mit_quelle(DatenbankQuelle(u.url)):
        for name in ("mandant", "aufgaben", "pruefung"):
            assert daten[name] == lies_abschnitt(u.konfig, name), name
    assert daten["aufgaben"]["rollen"]["pruefung"] == ["jan", "erika"]
    assert daten["mandant"]["rechnung"]["zahlungsziel_tage"] == 21
    assert daten["eigenes"] == {"a": {"x": 1}, "b": {"x": 1}}


def test_anker_auf_sich_selbst_abgewiesen(u):
    """Ein Anker, der auf sich selbst verweist, lässt sich nicht ausschreiben: eine
    Meldung ohne Werte statt Endlosschleife oder Traceback."""
    u.schreibe(MANDANT + "eigenes: &s {geheim: Selbst-4711, kind: *s}\n")
    with pytest.raises(KonfigurationError, match="eigenes: ein Anker") as fehler:
        u.export()
    assert "Selbst-4711" not in str(fehler.value)


def test_festgelegt_aus_der_datei(u):
    """Ein festgelegter Abschnitt kommt aus der Datei (die Version ruht), einer ohne
    Abschnitt in der Datei fehlt im Export (ein leerer wäre für den Lader ein
    anderer)."""
    u.schreibe(MANDANT)
    u.setze("mandant.rechnung.zahlungsziel_tage", 21)
    u.setze("zahlung.vorlauf_tage", 5)
    u.schreibe("einstellungen: {festgelegt: [mandant, zahlung]}\n" + MANDANT)
    export = u.export()
    daten = yaml.safe_load(export)
    assert list(daten) == ["einstellungen", "mandant"]
    assert daten["mandant"]["rechnung"] == {"zahlungsziel_tage": 14}  # die Datei
    assert "dort festgelegt" in zeile_mit(export, "# mandant:")
    assert not [z for z in kommentare(export) if z.startswith("# zahlung")]


def test_steuerzeichen_im_wert_als_escape(u):
    """Steuer- und Bidi-Zeichen in Werten (Datei bzw. Version) stehen als Escape in
    doppelten Anführungszeichen — der Export steuert kein Terminal, gelesen ergibt er
    denselben Wert."""
    u.schreibe(
        MANDANT.replace("Muster GmbH", '"Muster\\u202e GmbH\\e[2J"')
        + 'aufgaben:\n  ich: "jan\\x9b31m"\n  bidi: "rechts\\u202elinks"\n'
        + '  umbruch: "a\\u2028b\\u2029c\\x85d"\n'
    )
    u.setze("mandant.rechnung.zahlungsziel_tage", 21)
    export = u.export()
    assert not STEUERZEICHEN.search(export)
    assert "\u2028" not in export and "\u2029" not in export
    daten = yaml.safe_load(export)
    assert daten["mandant"]["name"] == "Muster\u202e GmbH\x1b[2J"
    assert daten["aufgaben"] == {
        "ich": "jan\x9b31m",
        "bidi": "rechts\u202elinks",
        "umbruch": "a\u2028b\u2029c\x85d",
    }


def _vorlage_abschnitte() -> list[str]:
    """Abschnitte der Beispielkonfiguration in ihrer Reihenfolge — auch die
    auskommentierten (``# einstellungen:``, ``# gesellschaften:``)."""
    muster = re.compile(r"^(?:# )?([a-z_]+):(?:\s|$)")
    return [
        t[1]
        for z in VORLAGE.read_text(encoding="utf-8").splitlines()
        if (t := muster.match(z))
    ]


def test_reihenfolge_wie_die_beispielkonfiguration(u):
    """Die Abschnitte stehen wie in ``config/accounti.example.yaml``, danach weitere
    des Inventars und unbekannte der Datei (in ihrer Reihenfolge)."""
    assert list(REIHENFOLGE) == _vorlage_abschnitte()
    assert set(REIHENFOLGE) <= set(ABSCHNITTE)
    u.schreibe(
        "zweites: {y: 2}\n"
        + "versand: {absender: a@b.example}\n"
        + "erstes: {x: 1}\n"
        + "bwa: {}\n"
        + MANDANT
        + "server: {port: 8400}\n"
        + "database: {url: 'sqlite:///a.db'}\n"
    )
    u.setze("elster.bundesland", "BE")
    daten = yaml.safe_load(u.export())
    assert list(daten) == [
        "database",
        "mandant",
        "elster",
        "versand",
        "server",
        "bwa",
        "zweites",
        "erstes",
    ]


def test_kopf_nennt_die_grenzen_der_datei(u):
    """Prüfung P4c fach-2: Der Kopf des Exports sagt, was mit ``quelle: datei``
    entfällt — kein Versionsverlauf, keine Sperren abgeschlossener Zeiträume (A46),
    keine Meldepflicht; ein gesperrter Periodenwert in der Datei ändert sich
    rückwirkend. Schaltet eine Version ``elster.vier_augen`` ein, kann die Datei es
    nicht abschalten — nur dann (Gegenprüfung der Behebung, tests-doku-n2: ohne
    Version gilt die Datei)."""
    u.schreibe(MANDANT)
    kopf = u.export().split("\n\n", 1)[0]
    assert all(z.startswith("#") for z in kopf.splitlines())
    text = " ".join(z.removeprefix("#").strip() for z in kopf.splitlines())
    assert (
        "Für Abschnitte aus der Datei gibt es keinen Versionsverlauf, keine Sperren "
        "abgeschlossener Zeiträume (A46) und keine Meldepflicht — wer dort gesperrte "
        "Periodenwerte ändert, ändert sie rückwirkend."
    ) in text
    assert (
        "Schaltet eine Version der Datenbank elster.vier_augen ein, kann die Datei es "
        "nicht abschalten."
    ) in text
    assert "nur einschalten" not in text


def test_herkunft_als_kommentar(u):
    """Je Abschnitt eine Kommentarzeile mit der Herkunft (Skizze 7) direkt über ihm;
    eine Person aus der Datenbank mit Zeilenumbruch oder Steuerzeichen bleibt eine
    maskierte Zeile — kein eingeschleuster Schlüssel. Der Kopf erklärt
    ``einstellungen: {quelle: datei}``; ``einrichtung`` (nur Datenbank) steht nur
    als Hinweis."""
    u.schreibe(
        MANDANT + "elster: {bundesland: BY}\nserver: {port: 8400}\nalt: {x: 1}\n"
    )
    u.setze("elster.bundesland", "BE", person="jan", jetzt=JETZT)
    u.setze("zahlung.vorlauf_tage", 5, person="eve\u2028evil: 1\nboese: 2\x1b[2J\u202e")
    u.setze("einrichtung.ausgeblendet", ["bank"], person="jan")
    export = u.export()
    zeilen = export.splitlines()
    assert "# elster: Datenbank, Version 1 vom 21.10.2026, jan" in zeilen
    i = zeilen.index("# elster: Datenbank, Version 1 vom 21.10.2026, jan")
    assert zeilen[i + 1] == "elster:"
    assert (
        f"# mandant: Datei {u.konfig} (noch keine Version in der Datenbank)" in zeilen
    )
    assert f"# server: Datei {u.konfig} (Betriebsabschnitt)" in zeilen
    assert f"# alt: Datei {u.konfig} (unbekannter Abschnitt, übernommen)" in zeilen
    zahlung = zeile_mit(export, "# zahlung: Datenbank, Version 1 vom")
    assert "\\u2028evil: 1\\nboese: 2\\x1b[2J\\u202e" in zahlung
    assert not STEUERZEICHEN.search(export) and "\u2028" not in export
    daten = yaml.safe_load(export)
    assert "evil" not in daten and "boese" not in daten
    assert "einrichtung" not in daten
    assert "nur in der Datenbank" in zeile_mit(export, "# einrichtung:")
    assert "quelle: datei" in "\n".join(kommentare(export)[:12])
    # jede Kommentarzeile ist eine Zeile (kein Umbruch, den YAML als Zeile liest)
    assert all("\u2028" not in z and "\x85" not in z for z in kommentare(export))


# ---------------------------------------------------------------------------
# CLI: accounti einstellungen export [--ziel DATEI] [--ueberschreiben]
# ---------------------------------------------------------------------------


def test_cli_export_auf_stdout(u):
    """Ohne ``--ziel`` auf stdout — nur das YAML, Meldungen gehen nach stderr."""
    u.schreibe(MANDANT)
    u.setze("mandant.rechnung.zahlungsziel_tage", 21)
    r = u.run("einstellungen", "export")
    assert r.exit_code == 0, r.output
    assert r.stderr == ""
    assert r.stdout == u.export()
    assert yaml.safe_load(r.stdout)["mandant"]["rechnung"]["zahlungsziel_tage"] == 21
    assert sorted(p.name for p in u.ordner.iterdir()) == ["a.db", "accounti.yaml"]


def test_ziel_wird_nicht_ueberschrieben(u):
    """Mit ``--ziel`` eine neue Datei (nur für den Eigentümer lesbar); eine vorhandene
    bleibt ohne ``--ueberschreiben`` unberührt (Exit 1), mit ihm wird sie ersetzt."""
    u.schreibe(MANDANT)
    ziel = u.ordner / "stand.yaml"
    r = u.run("einstellungen", "export", "--ziel", str(ziel))
    assert r.exit_code == 0, r.output
    assert ziel.read_text(encoding="utf-8") == u.export()
    assert stat.S_IMODE(ziel.stat().st_mode) == 0o600
    assert "exportiert" in r.stdout and str(ziel) in " ".join(r.stdout.split())
    ziel.write_text("alt\n", encoding="utf-8")
    r = u.run("einstellungen", "export", "--ziel", str(ziel))
    assert r.exit_code == 1, r.output
    meldung = " ".join(r.stderr.split())
    assert f"{ziel} gibt es schon" in meldung and "--ueberschreiben" in meldung
    assert ziel.read_text(encoding="utf-8") == "alt\n"
    ziel.chmod(0o644)
    r = u.run("einstellungen", "export", "--ziel", str(ziel), "--ueberschreiben")
    assert r.exit_code == 0, r.output
    assert ziel.read_text(encoding="utf-8") == u.export()
    assert stat.S_IMODE(ziel.stat().st_mode) == 0o600
    assert sorted(p.name for p in u.ordner.iterdir()) == [
        "a.db",
        "accounti.yaml",
        "stand.yaml",
    ]


def test_ueberschreiben_mit_eigener_zwischendatei(u):
    """``--ueberschreiben`` schreibt über eine neue Zwischendatei mit eigenem Namen —
    eine liegengebliebene (gleicher Prozess, gleicher Name) stört nicht und bleibt
    unberührt; danach liegt keine neue daneben."""
    u.schreibe(MANDANT)
    ziel = u.ordner / "stand.yaml"
    ziel.write_text("alt\n", encoding="utf-8")
    alt = u.ordner / f".stand.yaml.{os.getpid()}.tmp"
    alt.write_text("liegengeblieben\n", encoding="utf-8")
    r = u.run("einstellungen", "export", "--ziel", str(ziel), "--ueberschreiben")
    assert r.exit_code == 0, r.output
    assert ziel.read_text(encoding="utf-8") == u.export()
    assert alt.read_text(encoding="utf-8") == "liegengeblieben\n"
    assert sorted(p.name for p in u.ordner.iterdir()) == sorted(
        ["a.db", "accounti.yaml", "stand.yaml", alt.name]
    )


def test_cli_export_fehlerwege(u):
    """Fehler mit Meldung (stderr) und Exit 1, nie mit Traceback und nie mit einem
    Wert der Datei."""
    u.schreibe(MANDANT)
    befehl = ("einstellungen", "export")
    faelle = [
        (["--ueberschreiben"], "--ueberschreiben nur mit --ziel"),
        (["--ziel", str(u.ordner / "fehlt" / "x.yaml")], "nicht schreibbar"),
        (["--ziel", str(u.ordner), "--ueberschreiben"], "nicht schreibbar"),
    ]
    for zusatz, text in faelle:
        r = u.run(*befehl, *zusatz)
        assert r.exit_code == 1, (zusatz, r.output)
        assert isinstance(r.exception, SystemExit), (zusatz, r.exception)
        assert text in " ".join(r.stderr.split()), (zusatz, r.output)
        assert r.stdout == "", zusatz
    assert not (u.ordner / "fehlt").exists()
    assert not [p for p in u.ordner.iterdir() if p.name.endswith(".tmp")]
    u.schreibe(MANDANT + "versand:\n  smtp: {passwort: 'Kaputt-4711'\n")
    r = u.run(*befehl)
    assert r.exit_code == 1, r.output
    assert isinstance(r.exception, SystemExit), r.exception
    assert "kein gültiges YAML" in r.stderr and "Zeile" in r.stderr
    assert "Kaputt-4711" not in r.output and r.stdout == ""


def test_cli_export_hilfe():
    r = runner.invoke(
        app, ["einstellungen", "export", "--help"], env={"COLUMNS": "250"}
    )
    assert r.exit_code == 0, r.output
    hilfe = click.unstyle(r.output)
    assert "--ziel" in hilfe and "--ueberschreiben" in hilfe
    r = runner.invoke(app, ["einstellungen", "--help"], env={"COLUMNS": "250"})
    assert "export" in click.unstyle(r.output)


def test_cli_export_mit_gesellschaft(tmp_path, monkeypatch):
    """Mit Registry exportiert ``-g b`` den Stand von b (Datenbank und Konfiguration
    von b); die Konfiguration einer anderen Gesellschaft wird abgewiesen (D5)."""
    from tests.gesellschaft_hilfe import zwei_gesellschaften

    g = zwei_gesellschaften(tmp_path)
    monkeypatch.setenv("ACCOUNTI_KONFIG", str(g.registry))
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
    r = runner.invoke(app, ["-g", "b", "einstellungen", "export"])
    assert r.exit_code == 0, r.output
    daten = yaml.safe_load(r.stdout)
    assert daten["mandant"]["name"] == "Beta Rahmen KG"
    assert daten["mandant"]["rechnung"]["zahlungsziel_tage"] == 30
    r = runner.invoke(app, ["-g", "a", "einstellungen", "export"])
    assert r.exit_code == 0, r.output
    daten = yaml.safe_load(r.stdout)
    assert daten["mandant"]["name"] == "Alpha Papier GmbH"
    assert "rechnung" not in daten["mandant"]
    r = runner.invoke(
        app, ["-g", "a", "einstellungen", "export", "--config", str(g.config["b"])]
    )
    assert r.exit_code == 1, r.output
    assert r.stdout == ""
