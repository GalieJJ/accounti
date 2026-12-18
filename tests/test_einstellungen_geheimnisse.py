"""Geheimnisse (Baustein 10c P4b, Schritt 10; Spec E4, A48; Plan D8, D22; AK32).

Ein Geheimnis liegt nur als Chiffrat in der Datenbank (AES-GCM mit
``ACCOUNTI_SCHLUESSEL``, gebunden an ``<kürzel>:<name>``). Kein Modell, kein Journal,
kein Protokoll und keine Anzeige trägt den Klartext; gelesen wird er nur über
``leser.geheimnis`` an den vier Verbrauchsstellen — und nur, wenn das Modell keinen
Wert hat (``${VAR}`` aus der Datei geht vor, die PIN-Datei vor ``elster.pin``).
"""

from __future__ import annotations

import ast
import json
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path
from types import SimpleNamespace

import pytest

from accounti.aufgaben.benachrichtigung import _webhook_aus_konfiguration
from accounti.aufgaben.einstellungen import AufgabenEinstellungen
from accounti.bank.tresor import TresorError, neuer_schluessel
from accounti.db import init_db, session_factory
from accounti.db.repo_einstellungen import lade_geheimnisse
from accounti.einstellungen.dienst import entferne_geheimnis, setze_geheimnis
from accounti.einstellungen.fehler import Einstellungsfehler
from accounti.einstellungen.inventar import GEHEIMFELDER
from accounti.einstellungen.leser import (
    DatenbankQuelle,
    GeheimnisError,
    KonfigurationError,
    geheimnis,
    lies_abschnitt,
    mit_quelle,
)
from accounti.einstellungen.pruefung import serialisiere
from accounti.elster.eric import EricUebermittler
from accounti.elster.konfiguration import ElsterEinstellungen
from accounti.elster.pin import speichere_pin
from accounti.elster.uebermittlung import waehle_uebermittler
from accounti.erechnung.versand import SmtpVersand, lade_versand
from accounti.klassifikation import llm as llm_modul
from accounti.pruefung.journal import lade_journal, pruefe_journal

GEHEIM = "Sehr-Geheim-4711"
URL_GEHEIM = "https://hooks.example/T0/geheim-4711"
JETZT = datetime(2026, 12, 17, 10, 0)
SRC = Path(__file__).resolve().parents[1] / "src"
VERSAND = """versand:
  absender: "Muster <r@muster.example>"
  smtp:
    host: smtp.muster.example
    port: 587
    benutzer: r@muster.example
"""


@pytest.fixture
def schluessel(monkeypatch) -> str:
    wert = neuer_schluessel()
    monkeypatch.setenv("ACCOUNTI_SCHLUESSEL", wert)
    return wert


@pytest.fixture
def db(tmp_path) -> Iterator[SimpleNamespace]:
    url = f"sqlite:///{tmp_path / 'a.db'}"
    engine, fabrik = session_factory(url)
    init_db(engine)
    yield SimpleNamespace(url=url, fabrik=fabrik, datei=tmp_path / "a.db")
    engine.dispose()


def setze(db, name: str, wert: str, schluessel: str | None, kuerzel="standard"):  # noqa: ANN001, ANN201
    with db.fabrik() as s:
        info = setze_geheimnis(
            s, kuerzel, name, wert, person="erika", schluessel=schluessel, jetzt=JETZT
        )
        s.commit()
    return info


@contextmanager
def gebunden(db, kuerzel: str | None = None) -> Iterator[None]:  # noqa: ANN001
    with mit_quelle(DatenbankQuelle(db.url)) as stand:
        stand.kuerzel = kuerzel
        yield


class SmtpAttrappe:
    logins: list[tuple[str, str]] = []

    def __init__(self, *_: object, **__: object) -> None:
        pass

    def __enter__(self) -> SmtpAttrappe:
        return self

    def __exit__(self, *_: object) -> bool:
        return False

    def starttls(self, **_: object) -> None:
        pass

    def login(self, benutzer: str, passwort: str) -> None:
        SmtpAttrappe.logins.append((benutzer, passwort))

    def send_message(self, _: EmailMessage) -> None:
        pass


def _sende(pfad: Path) -> tuple[str, str]:
    SmtpAttrappe.logins = []
    SmtpVersand(lade_versand(pfad), smtp_klasse=SmtpAttrappe).sende(EmailMessage())
    (login,) = SmtpAttrappe.logins
    return login


def _eric(tmp_path: Path, **kw: object) -> ElsterEinstellungen:
    for name in ("libericapi.so", "elster.pfx"):
        (tmp_path / name).write_bytes(b"x")
    werte = {
        "bibliothek": str(tmp_path / "libericapi.so"),
        "zertifikat": str(tmp_path / "elster.pfx"),
        **kw,
    }
    return ElsterEinstellungen.model_validate({"eric": werte})


# --- Speichern ------------------------------------------------------------------


def test_nur_chiffrat_in_der_datenbank(db, schluessel):
    info = setze(db, "llm.api_key", GEHEIM, schluessel)
    assert (info.name, info.gesetzt_von) == ("llm.api_key", "erika")
    assert GEHEIM not in info.model_dump_json()
    assert GEHEIM.encode() not in db.datei.read_bytes()  # auch nicht in Seiten/WAL
    with gebunden(db):
        assert geheimnis("llm.api_key") == GEHEIM
        assert geheimnis("versand.smtp.passwort") is None  # nicht gesetzt


def test_nur_geheimfelder_mit_pruefung(db, schluessel):
    with db.fabrik() as s:
        with pytest.raises(Einstellungsfehler, match="kein Geheimfeld") as fehler:
            setze_geheimnis(s, "standard", "mandant.name", GEHEIM, person="erika",
                            schluessel=schluessel)  # fmt: skip
        assert GEHEIM not in str(fehler.value)
        with pytest.raises(Einstellungsfehler, match="leer"):
            setze_geheimnis(s, "standard", "llm.api_key", " ", person="erika",
                            schluessel=schluessel)  # fmt: skip
        url = "ftp://geheim-4711.example/x"
        with pytest.raises(Einstellungsfehler) as fehler:
            setze_geheimnis(s, "standard", "aufgaben.benachrichtigung.webhook.url",
                            url, person="erika", schluessel=schluessel)  # fmt: skip
        assert "geheim-4711" not in str(fehler.value)
    with db.fabrik() as s:
        assert lade_geheimnisse(s) == []


def test_journal_ohne_wert(db, schluessel):
    setze(db, "llm.api_key", "erster-Wert-0815", schluessel)
    setze(db, "llm.api_key", GEHEIM, schluessel)
    with db.fabrik() as s:
        with pytest.raises(Einstellungsfehler, match="Grund"):
            entferne_geheimnis(s, "llm.api_key", person="erika", grund=" ")
        entferne_geheimnis(s, "llm.api_key", person="jan", grund="Anbieter gewechselt")
        with pytest.raises(Einstellungsfehler, match="nicht gesetzt"):
            entferne_geheimnis(s, "llm.api_key", person="jan", grund="noch einmal")
        s.commit()
    with db.fabrik() as s:
        eintraege = [e for e in lade_journal(s) if e.objekt_typ == "geheimnis"]
        assert pruefe_journal(s).in_ordnung
        assert lade_geheimnisse(s) == []
    assert [(e.vorgang, e.objekt_id, e.person) for e in eintraege] == [
        ("geheimnis_gesetzt", "llm.api_key", "erika"),
        ("geheimnis_ersetzt", "llm.api_key", "erika"),
        ("geheimnis_entfernt", "llm.api_key", "jan"),
    ]
    assert eintraege[0].grund == "Geheimnis llm.api_key gesetzt"
    assert eintraege[1].grund == "Geheimnis llm.api_key ersetzt"
    assert "Anbieter gewechselt" in (eintraege[2].grund or "")
    text = json.dumps([e.model_dump(mode="json") for e in eintraege])
    for verboten in (GEHEIM, "erster-Wert-0815", "v1:"):
        assert verboten not in text
    with gebunden(db):
        assert geheimnis("llm.api_key") is None


def test_grund_beim_entfernen_ohne_steuerzeichen(db, schluessel):
    """Prüfung P4b sicher-1: Der Grund steht im Journal und in Anzeigen — ein
    Steuerzeichen darin wird abgewiesen, das Geheimnis bleibt."""
    setze(db, "llm.api_key", GEHEIM, schluessel)
    for grund in ("weg\x1b[2J", "weg\r", "weg‮"):
        with db.fabrik() as s, pytest.raises(Einstellungsfehler, match="Steuerzeichen"):
            entferne_geheimnis(s, "llm.api_key", person="jan", grund=grund)
    with db.fabrik() as s:
        assert [g.name for g in lade_geheimnisse(s)] == ["llm.api_key"]


def test_ohne_schluessel_meldung(db, monkeypatch):
    with db.fabrik() as s, pytest.raises(TresorError, match="ACCOUNTI_SCHLUESSEL"):
        setze_geheimnis(s, "standard", "llm.api_key", GEHEIM, person="erika",
                        schluessel=None)  # fmt: skip
    with db.fabrik() as s:
        assert lade_geheimnisse(s) == []
    setze(db, "llm.api_key", GEHEIM, neuer_schluessel())
    monkeypatch.delenv("ACCOUNTI_SCHLUESSEL", raising=False)
    with gebunden(db), pytest.raises(GeheimnisError, match="ACCOUNTI_SCHLUESSEL") as f:
        geheimnis("llm.api_key")
    assert GEHEIM not in str(f.value) and "llm.api_key" in str(f.value)
    assert isinstance(f.value, KonfigurationError)


def test_bezug_bindet_an_gesellschaft(db, schluessel):
    """Ein Chiffrat aus Gesellschaft a, in b eingespielt, bleibt verschlossen (D22);
    ohne Registry ist das Kürzel ``standard``."""
    setze(db, "llm.api_key", GEHEIM, schluessel, kuerzel="a")
    with gebunden(db, "a"):
        assert geheimnis("llm.api_key") == GEHEIM
    for anderes in ("b", None):
        with gebunden(db, anderes), pytest.raises(GeheimnisError, match="entschl"):
            geheimnis("llm.api_key")
    setze(db, "llm.api_key", GEHEIM, schluessel)  # neu gesetzt, ohne Registry
    with gebunden(db):
        assert geheimnis("llm.api_key") == GEHEIM
    monkeypatch_schluessel = neuer_schluessel()  # anderer Schlüssel
    with (
        pytest.MonkeyPatch.context() as mp,
        gebunden(db),
        pytest.raises(GeheimnisError, match="entschl"),
    ):
        mp.setenv("ACCOUNTI_SCHLUESSEL", monkeypatch_schluessel)
        geheimnis("llm.api_key")


# --- Verbrauchsstellen ------------------------------------------------------------


def test_versand_nutzt_geheimnis(db, schluessel, tmp_path):
    pfad = tmp_path / "accounti.yaml"
    pfad.write_text(VERSAND, encoding="utf-8")
    with gebunden(db):
        assert _sende(pfad) == ("r@muster.example", "")  # nichts gesetzt: wie bisher
    setze(db, "versand.smtp.passwort", GEHEIM, schluessel)
    with gebunden(db):
        assert _sende(pfad) == ("r@muster.example", GEHEIM)


def test_umgebungsvariable_geht_vor(db, schluessel, tmp_path, monkeypatch):
    """Vorrang (D8): der Wert im Modell (``${VAR}`` aus der Datei) vor dem Geheimnis."""
    setze(db, "versand.smtp.passwort", GEHEIM, schluessel)
    setze(db, "llm.api_key", GEHEIM, schluessel)
    pfad = tmp_path / "accounti.yaml"
    pfad.write_text(VERSAND + '    passwort: "${SMTP_PASS}"\n', encoding="utf-8")
    monkeypatch.setenv("SMTP_PASS", "aus-der-umgebung")
    with gebunden(db):
        assert _sende(pfad) == ("r@muster.example", "aus-der-umgebung")
        assert LlmProbe.schluessel(api_key="aus-dem-modell") == "aus-dem-modell"


class LlmProbe:
    @staticmethod
    def schluessel(api_key: str | None = None) -> str | None:
        gesehen: list[dict[str, object]] = []

        def completion(**kw: object) -> dict[str, object]:
            gesehen.append(kw)
            raise RuntimeError("kein Netz im Test")

        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(llm_modul, "completion", completion)
            engine = llm_modul.LLMEngine(model="anthropic/x", api_key=api_key)
            transaktion = SimpleNamespace(
                betrag=12, verwendungszweck="Miete", gegenkonto_name="Muster"
            )
            assert engine.klassifiziere(transaktion) is None  # type: ignore[arg-type]
        (aufruf,) = gesehen
        wert = aufruf.get("api_key")
        return str(wert) if wert is not None else None


def test_llm_nutzt_geheimnis(db, schluessel):
    with gebunden(db):
        assert LlmProbe.schluessel() is None  # litellm liest dann die Umgebung
    setze(db, "llm.api_key", GEHEIM, schluessel)
    with gebunden(db):
        assert LlmProbe.schluessel() == GEHEIM


def test_webhook_url_als_geheimnis(db, schluessel, tmp_path):
    """``webhook.url`` ist optional — sonst gilt das Geheimnis; fehlt beides, bleibt
    die Meldung „…webhook.url fehlt“."""
    pfad = tmp_path / "accounti.yaml"
    ohne = AufgabenEinstellungen.model_validate(
        {"benachrichtigung": {"kanaele": ["webhook"]}}
    )
    mit_timeout = AufgabenEinstellungen.model_validate(
        {
            "benachrichtigung": {
                "kanaele": ["webhook"],
                "webhook": {"timeout_sekunden": 3},
            }
        }
    )
    with gebunden(db), pytest.raises(KonfigurationError, match="webhook.url fehlt"):
        _webhook_aus_konfiguration(ohne, pfad)
    setze(db, "aufgaben.benachrichtigung.webhook.url", URL_GEHEIM, schluessel)
    with gebunden(db):
        kanal = _webhook_aus_konfiguration(ohne, pfad)
        assert kanal.url == URL_GEHEIM
        kanal = _webhook_aus_konfiguration(mit_timeout, pfad)
        assert (kanal.url, kanal.timeout) == (URL_GEHEIM, 3)
        eigene = AufgabenEinstellungen.model_validate(
            {
                "benachrichtigung": {
                    "kanaele": ["webhook"],
                    "webhook": {"url": "https://eigen.example/h"},
                }
            }
        )
        assert _webhook_aus_konfiguration(eigene, pfad).url == "https://eigen.example/h"


def test_pin_datei_geht_vor(db, schluessel, tmp_path):
    setze(db, "elster.pin", "222222", schluessel)
    speichere_pin(tmp_path / "pin.enc", "111111", schluessel)
    with gebunden(db):
        u, _ = waehle_uebermittler(_eric(tmp_path, pin_datei=str(tmp_path / "pin.enc")))
        assert isinstance(u, EricUebermittler) and u._pin == "111111"
        # gesetzt, aber die Datei fehlt: ein Fehler, kein stiller Wechsel
        u, grund = waehle_uebermittler(_eric(tmp_path, pin_datei=str(tmp_path / "weg")))
        assert u is None and "PIN" in grund and "222222" not in grund


def test_ohne_pin_datei_mit_geheimnis_gibt_es_einen_uebermittler(
    db, schluessel, tmp_path
):
    """Prüfbefund N5: ``pin_datei`` ist keine Pflicht mehr."""
    with gebunden(db):
        u, grund = waehle_uebermittler(_eric(tmp_path))
    assert u is None
    assert grund == (
        "ERiC nicht eingerichtet: elster.eric.pin_datei oder Geheimnis elster.pin fehlt"
    )
    setze(db, "elster.pin", "222222", schluessel)
    with gebunden(db):
        u, grund = waehle_uebermittler(_eric(tmp_path))
    assert isinstance(u, EricUebermittler) and u._pin == "222222"
    assert "222222" not in grund
    with gebunden(db, "andere"):  # bleibt verschlossen: Grund statt Ausnahme
        u, grund = waehle_uebermittler(_eric(tmp_path))
    assert u is None and "PIN" in grund and "elster.pin" in grund


# --- Nie im Klartext ----------------------------------------------------------------


def test_zeigen_und_export_ohne_wert(db, schluessel, tmp_path):
    """Modelle, Abschnitte und die Liste der Geheimnisse sehen den Wert nie (D8) —
    die Befehle ``zeigen``/``export`` (Schritt 12) bauen auf genau diesen Wegen auf."""
    pfad = tmp_path / "accounti.yaml"
    pfad.write_text(VERSAND, encoding="utf-8")
    setze(db, "versand.smtp.passwort", GEHEIM, schluessel)
    with gebunden(db):
        versand = lade_versand(pfad)
        assert versand.smtp.passwort is None
        texte = [
            json.dumps(serialisiere(versand)),
            json.dumps(lies_abschnitt(pfad, "versand")),
        ]
    with db.fabrik() as s:
        texte.append(
            json.dumps([g.model_dump(mode="json") for g in lade_geheimnisse(s)])
        )
    assert all(GEHEIM not in t and "v1:" not in t for t in texte)


def test_protokoll_ohne_wert(db, schluessel, tmp_path, caplog, monkeypatch):
    caplog.set_level(logging.DEBUG)
    pfad = tmp_path / "accounti.yaml"
    pfad.write_text(VERSAND, encoding="utf-8")
    for name in ("versand.smtp.passwort", "llm.api_key", "elster.pin"):
        setze(db, name, GEHEIM, schluessel)
    setze(db, "aufgaben.benachrichtigung.webhook.url", URL_GEHEIM, schluessel)
    meldungen: list[str] = []
    with gebunden(db):
        _sende(pfad)
        LlmProbe.schluessel()
        waehle_uebermittler(_eric(tmp_path))
        _webhook_aus_konfiguration(
            AufgabenEinstellungen.model_validate(
                {"benachrichtigung": {"kanaele": ["webhook"]}}
            ),
            pfad,
        )
    with gebunden(db, "andere"):
        for name in GEHEIMFELDER:
            with pytest.raises(GeheimnisError) as fehler:
                geheimnis(name)
            meldungen.append(str(fehler.value))
    monkeypatch.delenv("ACCOUNTI_SCHLUESSEL")
    with gebunden(db), pytest.raises(GeheimnisError) as fehler:
        geheimnis("llm.api_key")
    meldungen.append(str(fehler.value))
    with db.fabrik() as s:
        entferne_geheimnis(s, "llm.api_key", person="erika", grund="weg")
        s.commit()
    gesamt = caplog.text + "\n".join(meldungen)
    assert GEHEIM not in gesamt and "geheim-4711" not in gesamt


def _ruft_geheimnis(knoten: ast.AST, eigene: bool) -> bool:
    """Ruft ``knoten`` ``leser.geheimnis`` — als importierten Namen (``eigene``) oder
    über das Modul ``leser`` (nicht etwa ``JsonConnector.geheimnis``)?"""
    for k in ast.walk(knoten):
        if not isinstance(k, ast.Call):
            continue
        if eigene and isinstance(k.func, ast.Name) and k.func.id == "geheimnis":
            return True
        if (
            isinstance(k.func, ast.Attribute)
            and k.func.attr == "geheimnis"
            and isinstance(k.func.value, ast.Name)
            and k.func.value.id == "leser"
        ):
            return True
    return False


def test_gelesen_nur_an_den_verbrauchsstellen():
    """Strukturtest (D8): ``leser.geheimnis(…)`` ruft nur, wer in ``GEHEIMFELDER`` als
    Verbrauchsstelle steht (je Modul die oberste Funktion bzw. Klasse)."""
    rufer: set[str] = set()
    for datei in sorted((SRC / "accounti").rglob("*.py")):
        modul = ".".join(datei.relative_to(SRC).with_suffix("").parts)
        if modul == "accounti.einstellungen.leser":
            continue
        baum = ast.parse(datei.read_text(encoding="utf-8"))
        eigene = any(
            isinstance(k, ast.ImportFrom)
            and k.module == "accounti.einstellungen.leser"
            and any(a.name == "geheimnis" for a in k.names)
            for k in ast.walk(baum)
        )
        for knoten in baum.body:
            if isinstance(
                knoten, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef
            ) and _ruft_geheimnis(knoten, eigene):
                rufer.add(f"{modul}:{knoten.name}")
    assert rufer == {g.verbrauch for g in GEHEIMFELDER.values()}
