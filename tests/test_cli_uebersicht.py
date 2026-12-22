"""``accounti uebersicht`` (Baustein 10c P2, A20, AK14; Plan D30, T11, F9).

Dieselben Inhalte wie die Fachfunktion ``lade_uebersicht`` (Gleichlauf); die anderen
Gesellschaften über denselben Weg wie das Web (``api.geruest.zaehle_andere``).
"""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

import click
import pytest
from typer.testing import CliRunner

import accounti.api.seiten as seiten
from accounti.api.registry import (
    endpunkte,
    navigation,
    registrierte_ziele,
    routermodule,
)
from accounti.cli import app
from accounti.einstellungen.leser import EinstellungenNichtLesbar
from accounti.models.auth import Rolle
from accounti.uebersicht import (
    Systemlage,
    Uebersichtseinstellungen,
    als_dict,
    lade_uebersicht,
)
from tests.gesellschaft_hilfe import zahlungslauf, zwei_gesellschaften
from tests.meldestand_hilfe import frei, gemeldet
from tests.uebersicht_hilfe import (
    ALLE,
    HEUTE,
    Welt,
    buchung_zur_pruefung,
    lauf,
    url,
    welt_fixture,  # noqa: F401
)

runner = CliRunner()


@pytest.fixture(autouse=True)
def umgebung(monkeypatch, tmp_path):
    """Typer färbt unter GITHUB_ACTIONS; keine Registry und kein Benutzer von außen."""
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("ACCOUNTI_KONFIG", str(tmp_path / "accounti.yaml"))
    monkeypatch.setenv("ACCOUNTI_BENUTZER", "anna")
    for name in (
        "ACCOUNTI_DB",
        "ACCOUNTI_ARCHIV",
        "ACCOUNTI_GESELLSCHAFT",
        "ACCOUNTI_SYSTEM_DB",
        "ACCOUNTI_SCHLUESSEL",
    ):
        monkeypatch.delenv(name, raising=False)


def uebersicht(db: str, konfig: Path, *args: str) -> click.testing.Result:
    return runner.invoke(
        app,
        ["uebersicht", *args, "--db", db, "--config", str(konfig)],
        env={"COLUMNS": "200"},
    )


def als_json(ergebnis) -> dict:
    assert ergebnis.exit_code == 0, ergebnis.output
    return json.loads(ergebnis.output)


def text(ergebnis) -> str:
    assert ergebnis.exit_code == 0, ergebnis.output
    return " ".join(click.unstyle(ergebnis.output).replace("│", " ").split())


def _ziele() -> frozenset[str]:
    module = routermodule(seiten)
    return registrierte_ziele(navigation(module), endpunkte(module))


def test_json_aufbau_und_zahlen(welt: Welt, tmp_path):
    """AK14: dieselben Karten und Zahlen wie die Fachfunktion (Seite)."""
    buchung_zur_pruefung(welt)
    lauf(welt, person="bert")
    d = als_json(
        uebersicht(url(tmp_path), welt.pfad, "--json", "--stichtag", "2026-11-20")
    )
    assert d["heute"] == "2026-11-20"
    assert d["karten"]["pruefen"]["anzahl"] == {
        "wert": 1,
        "ziel": "/pruefen",
        "betrag": False,
    }
    assert d["karten"]["freigabe"]["anzahl"]["wert"] == 1
    assert d["andere_gesellschaften"] == []
    assert d["lage"]["einstellungen_lesbar"] is True
    assert d["lage"]["system"] == {
        "gesperrte": False,
        "schluessel_fehlt": True,
        "abweichungen": [],
    }
    with welt.fabrik() as s:
        seite = als_dict(
            lade_uebersicht(
                s,
                ALLE,
                HEUTE,
                Uebersichtseinstellungen(welt.pfad),
                person="anna",
                ziele=_ziele(),
                system=Systemlage(
                    gesperrte=False, schluessel_fehlt=True, abweichungen=()
                ),
                jetzt=datetime(2026, 11, 20, 9, 0),
            )
        )
    for schluessel in ("karten", "reihenfolge", "erledigt", "naechste_frist"):
        assert d[schluessel] == seite[schluessel], schluessel


def test_rolle_betrachter_ohne_hauptaktionen(welt: Welt, tmp_path):
    buchung_zur_pruefung(welt)
    lauf(welt)
    d = als_json(
        uebersicht(url(tmp_path), welt.pfad, "--json", "--rolle", "betrachter")
    )
    assert "freigabe" not in d["karten"] and "freigabe" not in d["erledigt"]
    assert "einrichtung" not in d["karten"] and "einrichtung" not in d["erledigt"]
    assert all(
        k["hauptaktion"] is None or k["hauptaktion"]["art"] == "link"
        for k in d["karten"].values()
    )
    d = als_json(
        uebersicht(
            url(tmp_path),
            welt.pfad,
            "--json",
            "--rolle",
            "betrachter",
            "--rolle",
            "freigeber",
        )
    )
    assert d["karten"]["freigabe"]["hauptaktion"]["art"] == "primaer"
    r = uebersicht(url(tmp_path), welt.pfad, "--rolle", "chef")
    assert r.exit_code == 2
    assert "betrachter" in click.unstyle(r.output)


def test_person_und_stichtag(welt: Welt, tmp_path):
    nr = lauf(welt, person="bert")

    def eintrag(*args: str) -> dict:
        d = als_json(uebersicht(url(tmp_path), welt.pfad, "--json", *args))
        (e,) = d["karten"]["freigabe"]["eintraege"]
        assert e["werte"]["nr"] == nr
        return e

    assert eintrag("--stichtag", "2026-10-20")["stand"] is None  # anna
    e = eintrag("--stichtag", "2026-10-20", "--person", "bert")
    assert e["stand"] == "angelegt von Ihnen – freigeben muss eine andere Person"
    assert e["stufe"] == "heute"
    assert eintrag("--stichtag", "2026-10-25")["stufe"] == "ueberfaellig"
    r = uebersicht(url(tmp_path), welt.pfad, "--stichtag", "20.10.2026")
    assert r.exit_code == 2


def _registry(tmp_path: Path, monkeypatch):
    u = zwei_gesellschaften(tmp_path)
    monkeypatch.setenv("ACCOUNTI_KONFIG", str(u.registry))
    monkeypatch.setenv("ACCOUNTI_GESELLSCHAFT", "a")
    return u


def test_andere_gesellschaften_aus_der_registry(tmp_path, monkeypatch):
    u = _registry(tmp_path, monkeypatch)
    monkeypatch.setenv("ACCOUNTI_GESELLSCHAFT", "b")
    zahlungslauf(u, "b")  # Lauf 1 der Gesellschaft b im Entwurf
    monkeypatch.setenv("ACCOUNTI_GESELLSCHAFT", "a")
    d = als_json(uebersicht(u.db["a"], u.config["a"], "--json"))
    assert d["andere_gesellschaften"] == [
        {
            "kuerzel": "b",
            "name": "Beta Rahmen KG",
            "pruefen": 0,
            "freigaben": 1,
            "erreichbar": True,
        }
    ]
    ausgabe = text(uebersicht(u.db["a"], u.config["a"]))
    assert "In anderen Gesellschaften" in ausgabe
    assert "Beta Rahmen KG: 1 Freigaben" in ausgabe


def test_andere_zaehlen_ustva_mit_eigenen_einstellungen(tmp_path, monkeypatch):
    """Plan P2, D14, D30: Auch die CLI zählt bei anderen Gesellschaften die bereite
    USt-VA — mit den Einstellungen **der** Gesellschaft (b monatlich: 10/2026 ist am
    20.11. vorbereitet), wie das Web."""
    from accounti.db import session_factory
    from tests.meldestand_hilfe import frei, gemeldet

    u = _registry(tmp_path, monkeypatch)
    engine, fabrik = session_factory(u.db["b"])
    with fabrik() as s:
        gemeldet(s, "2026-09", frei(s, "2026-09", "anna"))
        s.commit()
    engine.dispose()
    d = als_json(
        uebersicht(u.db["a"], u.config["a"], "--json", "--stichtag", "2026-11-20")
    )
    (b,) = d["andere_gesellschaften"]
    assert (b["kuerzel"], b["freigaben"], b["erreichbar"]) == ("b", 1, True)


def test_andere_haengender_freigaben_zaehler_ist_nicht_nichts_offen(
    tmp_path, monkeypatch
):
    """Prüfung B, B2 (D15): Läuft der Freigaben-Zähler von b in die Frist (D14), fehlt
    seine Zahl — Prüfen 0 allein heißt dann nicht „nichts offen“ (dort wartet die USt-VA
    10/2026 auf Freigabe)."""
    import threading

    from accounti.api import dienste, lesezugriff
    from accounti.db import session_factory
    from accounti.einstellungen import leser
    from tests.meldestand_hilfe import frei, gemeldet

    u = _registry(tmp_path, monkeypatch)
    engine, fabrik = session_factory(u.db["b"])
    with fabrik() as s:
        gemeldet(s, "2026-09", frei(s, "2026-09", "anna"))
        s.commit()
    engine.dispose()
    haengt = threading.Event()

    class Haengend(leser.DatenbankQuelle):
        """Nur die Zählquellen (kurze Wartezeit) hängen."""

        def schnappschuss(self, stichtag=None):  # noqa: ANN001, ANN201
            if self._wartezeit is not None:
                haengt.wait(10)
            return super().schnappschuss(stichtag)

    # die CLI nimmt die Zählquelle der Dienste (``neue_zaehlquelle``, SI-7)
    monkeypatch.setattr(dienste, "DatenbankQuelle", Haengend)
    monkeypatch.setattr(lesezugriff, "FRIST", 0.5)
    try:
        d = als_json(
            uebersicht(u.db["a"], u.config["a"], "--json", "--stichtag", "2026-11-20")
        )
        ausgabe = text(uebersicht(u.db["a"], u.config["a"], "--stichtag", "2026-11-20"))
    finally:
        haengt.set()
    (b,) = d["andere_gesellschaften"]
    assert (b["pruefen"], b["freigaben"], b["erreichbar"]) == (0, None, True)
    assert "nichts offen" not in ausgabe
    assert "Beta Rahmen KG: Zahlen unvollständig" in ausgabe


def test_andere_zaehlquelle_wartet_kurz(tmp_path, monkeypatch):
    """Prüfung B, B5 (D14, T5): Die Einstellungen-Quelle der Zähler anderer
    Gesellschaften wartet auf eine gesperrte SQLite-Datei nur kurz
    (``ZAEHLER_QUELLE_WARTEN``), nicht die 30 s der CLI."""
    import sqlite3
    import time

    import accounti.api.geruest as geruest
    from accounti.api.dienste import ZAEHLER_QUELLE_ANWEISUNG, ZAEHLER_QUELLE_WARTEN

    u = _registry(tmp_path, monkeypatch)
    echt = geruest.zaehle_andere
    quellen = []

    async def merke(lesezugriff, punkte, gesellschaften, rechte_je, kontext_fuer):  # noqa: ANN001, ANN202
        gesellschaften = list(gesellschaften)
        quellen.extend(kontext_fuer(g).quelle for g in gesellschaften)
        return await echt(lesezugriff, punkte, gesellschaften, rechte_je, kontext_fuer)

    monkeypatch.setattr(geruest, "zaehle_andere", merke)
    als_json(uebersicht(u.db["a"], u.config["a"], "--json"))
    (quelle,) = quellen
    # unter PostgreSQL auch ein Zeitlimit je Anweisung (Gesamtprüfung SI-7)
    assert quelle._anweisungsfrist == ZAEHLER_QUELLE_ANWEISUNG
    sperre = sqlite3.connect(tmp_path / "b.db", isolation_level=None)
    sperre.execute("BEGIN EXCLUSIVE")
    try:
        beginn = time.monotonic()
        ergebnis = quelle.schnappschuss()
        dauer = time.monotonic() - beginn
    finally:
        sperre.rollback()
        sperre.close()
    assert ergebnis.fehler and "locked" in ergebnis.fehler, ergebnis.fehler
    assert dauer < ZAEHLER_QUELLE_WARTEN + 1, dauer


def test_andere_fehlende_datei_bleibt_fehlend(tmp_path, monkeypatch):
    """T11: die fehlende SQLite-Datei einer anderen Gesellschaft entsteht nicht."""
    u = _registry(tmp_path, monkeypatch)
    datei = tmp_path / "b.db"
    datei.unlink()
    d = als_json(uebersicht(u.db["a"], u.config["a"], "--json"))
    assert d["andere_gesellschaften"] == [
        {
            "kuerzel": "b",
            "name": "Beta Rahmen KG",
            "pruefen": None,
            "freigaben": None,
            "erreichbar": False,
        }
    ]
    assert not datei.exists()
    assert "Beta Rahmen KG: nicht erreichbar" in text(
        uebersicht(u.db["a"], u.config["a"])
    )


def test_andere_ohne_rolle_nicht(tmp_path, monkeypatch):
    """F9: mit Systemdatenbank nur Gesellschaften mit Rolle der Person; ohne gilt
    ``--rolle`` für alle (``test_andere_gesellschaften_aus_der_registry``)."""
    from tests.auth_hilfe import billige_hashes, lege_person_an, systemdatenbank

    u = _registry(tmp_path, monkeypatch)
    billige_hashes(monkeypatch)
    with systemdatenbank(tmp_path) as s:
        lege_person_an(s, "anna", Rolle.BUCHHALTER, gesellschaft="a", mit_2fa=False)
        lege_person_an(s, "bea", Rolle.FREIGEBER, gesellschaft="b", mit_2fa=False)
    d = als_json(uebersicht(u.db["a"], u.config["a"], "--json", "--person", "anna"))
    assert d["andere_gesellschaften"] == []
    d = als_json(uebersicht(u.db["a"], u.config["a"], "--json", "--person", "bea"))
    assert [g["kuerzel"] for g in d["andere_gesellschaften"]] == ["b"]
    # Prüfung B, B5: eine unbekannte Person bekommt keine (nicht die Rechte von --rolle)
    d = als_json(uebersicht(u.db["a"], u.config["a"], "--json", "--person", "niemand"))
    assert d["andere_gesellschaften"] == []


def test_einstellungen_nicht_lesbar_exit_0(welt: Welt, tmp_path, monkeypatch):
    """D21a: die Teilansicht mit ``lage.einstellungen_lesbar=false``, Exit 0."""

    def kaputt(self, was, funktion):
        raise EinstellungenNichtLesbar("Datenbank der Einstellungen nicht lesbar")

    monkeypatch.setattr(Uebersichtseinstellungen, "_lies", kaputt)
    buchung_zur_pruefung(welt)
    d = als_json(uebersicht(url(tmp_path), welt.pfad, "--json"))
    assert d["lage"]["einstellungen_lesbar"] is False
    assert "pruefen" in d["karten"] and "fristen" not in d["erledigt"]
    assert d["alles_erledigt"] is False
    ausgabe = text(uebersicht(url(tmp_path), welt.pfad))
    assert "Einstellungen nicht lesbar — accounti einstellungen pruefen" in ausgabe


def test_text_ausgabe_nennt_ziele(welt: Welt, tmp_path):
    buchung_zur_pruefung(welt)
    nr = lauf(welt, person="bert")
    ausgabe = text(uebersicht(url(tmp_path), welt.pfad, "--stichtag", "2026-11-20"))
    assert "Heute zu tun" in ausgabe
    assert "Prüfen" in ausgabe and "→ /pruefen" in ausgabe
    assert "Prüfen starten" in ausgabe
    assert "Zahlungslauf " + str(nr) in ausgabe
    assert "1 Zahlung · Ausführung" in ausgabe  # Einzahl (Prüfung C, C-6)
    assert f"250,00 € → /freigaben#lauf-{nr}" in ausgabe
    assert "überfällig" in ausgabe
    # umgestellt (Plan P2, Schritt 9): /steuern/fristen und /aufgaben sind registriert,
    # ihre Karten stehen jetzt (erledigt) in der Zeile
    assert "Erledigt: Fristen, Aufgaben & Rückfragen, Prüfhinweise" in ausgabe
    assert "ACCOUNTI_SCHLUESSEL fehlt" in ausgabe  # Einrichtung & Betrieb
    assert date(2026, 11, 20).strftime("%d.%m.%Y") in ausgabe


def _abschnitt(ausgabe: str, titel: str) -> list[str]:
    """Die Zeilen einer Karte in der Textausgabe (bis zur Hauptaktion)."""
    zeilen = [z.strip() for z in click.unstyle(ausgabe).splitlines()]
    beginn = next(i for i, z in enumerate(zeilen) if z.split(" (")[0].startswith(titel))
    ende = next(i for i, z in enumerate(zeilen) if i > beginn and not z.startswith("•"))
    return zeilen[beginn + 1 : ende]


def test_berichtigung_nach_der_frist_mit_stand(welt: Welt, tmp_path):
    """Gesamtprüfung FA-1, GA-1: wie die Startseite „Frist war am …“ und der Stand der
    Berichtigung, nie negative Tage."""

    def geschichte(s) -> None:  # noqa: ANN001
        gemeldet(s, "2026-08", frei(s, "2026-08", "anna"))
        frei(s, "2026-08", "anna", 60, zahllast="1300.00")

    welt.mit(geschichte)
    e = uebersicht(url(tmp_path), welt.pfad, "--stichtag", "2026-10-20")
    assert e.exit_code == 0, e.output
    zeile = next(z for z in _abschnitt(e.output, "Fristen") if "10.09.2026" in z)
    assert "Frist war am 10.09.2026" in zeile
    assert (
        "übermittelt · Berichtigung freigegeben, noch nicht übermittelt "
        "— → /freigaben#ustva-2026-08" in zeile
    )
    assert "in -" not in text(e)


def test_fristen_text_nennt_den_zeitraum(welt: Welt, tmp_path):
    """Gesamtprüfung FA-5, GA-8: Die Textausgabe nennt in „Fristen“ den Zeitraum wie die
    Startseite — am Ende der Dauerfrist sind zwei Voranmeldungen am selben Tag fällig,
    und eine überfällige OSS-Meldung stünde sonst ohne jede Angabe da."""
    welt.konfiguration(
        "elster:\n  dauerfristverlaengerung: {2026: true, 2027: false}\n"
        "mandant:\n  oss: true\n"
    )
    welt.mit(lambda s: gemeldet(s, "2026-11", frei(s, "2026-11", "anna")))
    e = uebersicht(url(tmp_path), welt.pfad, "--stichtag", "2027-02-05")
    assert e.exit_code == 0, e.output
    zeilen = "\n".join(_abschnitt(e.output, "Fristen"))
    assert "• OSS-Steuererklärung 2026-Q4 — überfällig seit" in zeilen
    for zeitraum in ("2026-12", "2027-01"):
        assert (
            f"• Umsatzsteuer-Voranmeldung {zeitraum} — fällig am 10.02.2027" in zeilen
        )
