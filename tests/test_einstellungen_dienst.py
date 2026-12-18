"""Einstellungen schreiben (Baustein 10c P4b, Schritt 7; AK24 Fachkern, AK26, AK28,
AK76, AK77, A40, A42, A44, A45, A53, D6, D7, D8, D16, G-M2, G-N3, H1, M3, M4, M5, M10).

Jede Änderung ist eine Version mit Journaleintrag in derselben Transaktion; der Dienst
prüft gegen den Stand, den der Aufrufer gelesen hat (Gleichzeitigkeit), über die
echten Lader (Zurechnung nach D16) und weist Betriebswerte, eigene Platzhalter und
Geheimnisse ab.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from accounti.db import init_db, session_factory
from accounti.db.repo_einstellungen import lade_versionen
from accounti.db.tabellen_einstellungen import EinstellungRow
from accounti.einstellungen.dienst import (
    Aenderung,
    Bestaetigung,
    setze_abschnitt,
    setze_feld,
    setze_periodenwert,
    speichere,
    uebernehme_aus_datei,
)
from accounti.einstellungen.fehler import (
    BetriebsfeldError,
    Einstellungsfehler,
    FestgelegtError,
    GeheimnisImKlartextError,
    KonfliktError,
    PlatzhalterError,
    ValidierungError,
)
from accounti.einstellungen.inventar import BETRIEBSFELD_NAMEN
from accounti.einstellungen.leser import (
    DatenbankQuelle,
    EinstellungsquelleFehlt,
    KonfigurationError,
    lies_abschnitt,
    mit_quelle,
    neuer_stand,
)
from accounti.einstellungen.pruefung import flach
from accounti.konfiguration import lade_buchhaltung, lade_firma
from accounti.pruefung.journal import lade_journal, pruefe_journal
from tests.pg_hilfe import mit_postgresql
from tests.pruefung_hilfe import anlegen, buchung

MANDANT = """mandant:
  name: Muster GmbH
  anschrift: {strasse: Weg 1, plz: "12345", ort: Musterstadt}
  ust_id: DE123456789
  email: rechnung@muster.example
  kontakt: {name: Erika Muster, telefon: "0123", email: e@muster.example}
  bank: {iban: DE89370400440532013000, bic: COBADEFFXXX}
  rechnung: {zahlungsziel_tage: 14}
"""
VERSAND = """versand:
  absender: "Muster <r@muster.example>"
  smtp:
    host: smtp.muster.example
    port: 587
    benutzer: r@muster.example
    passwort: "${SMTP_PASS}"
"""


@dataclass
class Umgebung:
    url: str
    fabrik: sessionmaker[Session]
    ordner: Path

    def konfig(self, text: str) -> Path:
        pfad = self.ordner / "accounti.yaml"
        pfad.write_text(text, encoding="utf-8")
        return pfad

    def versionen(self, abschnitt: str | None = None) -> list:
        with self.fabrik() as s:
            return lade_versionen(s, abschnitt)

    def journal(self, vorgang: str = "einstellung_geaendert") -> list:
        with self.fabrik() as s:
            return lade_journal(s, vorgang=vorgang)


@pytest.fixture
def u(tmp_path) -> Umgebung:
    url = f"sqlite:///{tmp_path / 'a.db'}"
    engine, fabrik = session_factory(url)
    init_db(engine)
    yield Umgebung(url, fabrik, tmp_path)
    engine.dispose()


# ohne Benutzer, mit K2-Bestätigung (Schritt 9: Stufen und Anträge prüft
# test_einstellungen_antraege)
KW = {
    "person": "erika",
    "grund": "Probe",
    "quelle": "cli",
    "bestaetigung": Bestaetigung(k2=True, verfahren="ohne_benutzer"),
    "berechtigte": lambda recht: None,
}


def setze(u: Umgebung, pfad: Path, ziel: str, wert, **kw):
    with mit_quelle(DatenbankQuelle(u.url)), u.fabrik() as s:
        ergebnis = setze_feld(s, pfad, ziel, wert, **{**KW, **kw})
        s.commit()
    return ergebnis


def abschnitt_setzen(u: Umgebung, pfad: Path, name: str, daten: dict):
    with mit_quelle(DatenbankQuelle(u.url)), u.fabrik() as s:
        ergebnis = setze_abschnitt(s, pfad, name, daten, **KW)
        s.commit()
    return ergebnis


def uebernehmen(u: Umgebung, pfad: Path, abschnitte=None):
    with mit_quelle(DatenbankQuelle(u.url)), u.fabrik() as s:
        ergebnis = uebernehme_aus_datei(
            s,
            pfad,
            abschnitte,
            person="erika",
            grund="Ausgangsstand",
            bestaetigung=KW["bestaetigung"],
            berechtigte=KW["berechtigte"],
        )
        s.commit()
    return ergebnis


def wirksam(u: Umgebung, pfad: Path, abschnitt: str) -> dict:
    with mit_quelle(DatenbankQuelle(u.url)):
        return lies_abschnitt(pfad, abschnitt)


# ---------------------------------------------------------------------------
# Versionen und Journal
# ---------------------------------------------------------------------------


def test_erste_version_ist_der_ganze_abschnitt(u):
    """AK76: Die erste Version ist der Abschnitt der Datei plus Änderung (D6) — danach
    wird die Datei für ihn nicht mehr gelesen."""
    pfad = u.konfig(MANDANT)
    ergebnis = setze(u, pfad, "mandant.rechnung.zahlungsziel_tage", 21)
    assert ergebnis.versionen == {"mandant": 1}
    (v,) = u.versionen("mandant")
    assert v.daten["name"] == "Muster GmbH"
    assert v.daten["bank"] == {"iban": "DE89370400440532013000", "bic": "COBADEFFXXX"}
    assert v.daten["rechnung"] == {"zahlungsziel_tage": 21}
    assert v.quelle == "cli" and v.person == "erika" and v.vollstaendig
    pfad.write_text(MANDANT.replace("Muster GmbH", "Andere AG"), encoding="utf-8")
    with mit_quelle(DatenbankQuelle(u.url)):
        assert lade_firma(pfad).name == "Muster GmbH"


def test_standards_werden_nicht_eingefroren(u):
    """D6 (vom Nutzer entschieden: „nur Datei + Änderung“): Standards des Modells
    stehen nicht in der Version — ein späterer Standard wirkt auch dort."""
    pfad = u.konfig("buchhaltung:\n  bank_konto: '1200'\n")
    setze(u, pfad, "buchhaltung.standard_aufwand", "4930")
    (v,) = u.versionen("buchhaltung")
    assert v.daten == {"bank_konto": "1200", "standard_aufwand": "4930"}


def test_version_und_journal_mit_person_vorher_nachher(u):
    """AK24 (Fachkern): Version und Journal mit Person, nur geänderte Felder als
    Punkt-Pfade; die Lader sehen den neuen Wert; ``journal pruefen`` ohne Befund."""
    pfad = u.konfig(MANDANT)
    setze(u, pfad, "mandant.rechnung.zahlungsziel_tage", 21)
    setze(u, pfad, "mandant.name", "Muster AG")
    setze(u, pfad, "mandant.rechnung.zahlungsziel_tage", 30)
    erster, zweiter, dritter = u.journal()
    assert (erster.objekt_typ, erster.objekt_id) == ("einstellung", "mandant")
    assert erster.person == "erika" and erster.grund == "Probe"
    assert erster.bezug == "einstellung:mandant:v1"
    assert json.loads(erster.vorher) == {"rechnung.zahlungsziel_tage": 14}
    # D27: Das Journal der ersten Version trägt den ganzen Abschnitt, nicht nur das
    # geänderte Feld — so kennt der fortgeschriebene Stand jedes Feld (Prüfung P4b
    # tests-3)
    nachher = json.loads(erster.nachher)
    assert nachher["rechnung.zahlungsziel_tage"] == 21
    assert nachher["name"] == "Muster GmbH"
    assert nachher["bank.iban"] == "DE89370400440532013000"
    assert nachher["anschrift.ort"] == "Musterstadt"
    assert nachher == flach(u.versionen("mandant")[0].daten)
    assert json.loads(zweiter.vorher) == {"name": "Muster GmbH"}
    assert json.loads(zweiter.nachher) == {"name": "Muster AG"}
    assert json.loads(dritter.vorher) == {"rechnung.zahlungsziel_tage": 21}
    with mit_quelle(DatenbankQuelle(u.url)):
        assert lade_firma(pfad).zahlungsziel_tage == 30
    with u.fabrik() as s:
        p = pruefe_journal(s)
    assert p.in_ordnung, [b.text for b in p.befunde]


ANDERE_IBAN = "DE02120300000000202051"


def test_meldepflichtig_nur_was_sich_aendert(u):
    """Prüfung P4b verhalten-1/fach-3/tests-4: ``Ergebnis.meldepflichtig`` nennt nur
    meldepflichtige Felder, die sich gegenüber dem Stand davor ändern — bei der ersten
    Version gegenüber der Datei, nicht den ganzen Abschnitt (der gilt nach D27 nur fürs
    Journal)."""
    pfad = u.konfig(MANDANT)
    erste = setze(u, pfad, "mandant.rechnung.zahlungsziel_tage", 21)
    assert erste.versionen == {"mandant": 1} and erste.meldepflichtig == []
    zweite = setze(u, pfad, "mandant.rechnung.zahlungsziel_tage", 30)
    assert zweite.meldepflichtig == []
    bank = setze(u, pfad, "mandant.bank.iban", ANDERE_IBAN)
    assert bank.versionen == {"mandant": 3} and bank.meldepflichtig == ["mandant.bank"]


def test_meldepflichtig_erste_version_mit_bankwechsel(u):
    pfad = u.konfig(MANDANT)
    ergebnis = setze(u, pfad, "mandant.bank.iban", ANDERE_IBAN)
    assert ergebnis.versionen == {"mandant": 1}
    assert ergebnis.meldepflichtig == ["mandant.bank"]


def test_meldepflichtig_uebernahme_ohne_aenderung(u):
    """Den Stand der Datei übernehmen ändert nichts, was gilt — keine Meldung, auch
    wenn Bank und Freigabefelder in der Datei stehen."""
    pfad = u.konfig(
        MANDANT
        + "zahlung:\n  vier_augen: true\n  freigeber: [anna, bert]\n"
        + "  hoechstbetrag: 1000\n  auftraggeber: {name: Muster GmbH, "
        + "iban: DE89370400440532013000}\n"
    )
    ergebnis = uebernehmen(u, pfad, ["mandant", "zahlung"])
    assert ergebnis.versionen == {"mandant": 1, "zahlung": 1}
    assert ergebnis.meldepflichtig == []


def test_meldepflichtig_gegen_den_standard(u):
    """Ohne Abschnitt in der Datei gilt vor der ersten Version der Standard: Ein Wert
    gleich dem Standard ist keine Änderung, ein anderer schon; ebenso das Leeren der
    Freigeberliste in einer späteren Version."""
    pfad = u.konfig(MANDANT)
    erste = abschnitt_setzen(
        u,
        pfad,
        "zahlung",
        {"vorlauf_tage": 5, "vier_augen": False, "freigeber": [], "auftraggeber": {}},
    )
    assert erste.versionen == {"zahlung": 1} and erste.meldepflichtig == []
    zweite = setze(u, pfad, "zahlung.freigeber", ["anna", "bert"])
    assert zweite.meldepflichtig == ["zahlung.freigeber"]
    dritte = setze(u, pfad, "zahlung.freigeber", [])
    assert dritte.versionen == {"zahlung": 3}
    assert dritte.meldepflichtig == ["zahlung.freigeber"]
    vierte = setze(u, pfad, "zahlung.hoechstbetrag", 500)
    assert vierte.meldepflichtig == ["zahlung.hoechstbetrag"]


def test_veraltete_version_konflikt_nichts_gespeichert(u):
    """AK28 (Fachkern): Die Änderung beruht auf Version 1, aktuell ist 2 → Konflikt
    mit Person und Zeitpunkt; nichts gespeichert."""
    pfad = u.konfig(MANDANT)
    setze(u, pfad, "mandant.name", "A")
    setze(u, pfad, "mandant.name", "B")
    with mit_quelle(DatenbankQuelle(u.url)), u.fabrik() as s:
        daten = lies_abschnitt(pfad, "mandant") | {"name": "C"}
        with pytest.raises(KonfliktError) as fehler:
            speichere(s, pfad, [Aenderung("mandant", daten, 1)], **KW)
    assert (fehler.value.erwartet, fehler.value.aktuell) == (1, 2)
    assert fehler.value.von == "erika" and fehler.value.am is not None
    assert "Version 2 von erika" in str(fehler.value)
    assert [v.version for v in u.versionen("mandant")] == [1, 2]


def test_mehrere_abschnitte_eine_transaktion(u):
    """A45: ``mandant`` und ``elster`` in einer Änderung, ``elster`` veraltet →
    keiner von beiden."""
    pfad = u.konfig(MANDANT + "elster:\n  steuernummer: '1234567890123'\n")
    setze(u, pfad, "elster.steuernummer", "9999567890123")
    with mit_quelle(DatenbankQuelle(u.url)), u.fabrik() as s:
        mandant = lies_abschnitt(pfad, "mandant") | {"name": "Neu"}
        elster = lies_abschnitt(pfad, "elster")
        with pytest.raises(KonfliktError):
            speichere(
                s,
                pfad,
                [Aenderung("mandant", mandant, 0), Aenderung("elster", elster, 0)],
                **KW,
            )
        s.rollback()
        ergebnis = speichere(
            s,
            pfad,
            [
                Aenderung("mandant", mandant, 0),
                Aenderung("elster", elster | {"steuernummer": "1111567890123"}, 1),
            ],
            **KW,
        )
        s.commit()
    assert ergebnis.versionen == {"mandant": 1, "elster": 2}
    assert len(u.journal()) == 3


def test_rollback_nimmt_version_und_journal_zurueck(u):
    pfad = u.konfig(MANDANT)
    with mit_quelle(DatenbankQuelle(u.url)), u.fabrik() as s:
        setze_feld(s, pfad, "mandant.name", "X", **KW)
        s.rollback()
    assert u.versionen() == [] and u.journal() == []


def test_gleiche_daten_keine_version(u):
    pfad = u.konfig(MANDANT)
    setze(u, pfad, "mandant.rechnung.zahlungsziel_tage", 21)
    ergebnis = setze(u, pfad, "mandant.rechnung.zahlungsziel_tage", 21)
    assert ergebnis.versionen == {}
    assert any("keine Änderung" in h for h in ergebnis.hinweise)
    assert len(u.versionen("mandant")) == 1 and len(u.journal()) == 1


def test_ohne_grund_abgewiesen(u):
    pfad = u.konfig(MANDANT)
    with pytest.raises(Einstellungsfehler, match="Grund"):
        setze(u, pfad, "mandant.name", "X", grund="  ")


def test_listenindex_und_unbekannter_abschnitt_abgewiesen(u):
    pfad = u.konfig("abschluss:\n  verrechnungskonten: ['1590']\n")
    with pytest.raises(Einstellungsfehler, match="Listenindex"):
        setze(u, pfad, "abschluss.verrechnungskonten[0]", "1591")
    with pytest.raises(Einstellungsfehler, match="Listen nur als ganzer Abschnitt"):
        setze(u, pfad, "abschluss.verrechnungskonten.0", "1591")
    with pytest.raises(Einstellungsfehler, match="unbekannter Abschnitt"):
        setze(u, pfad, "mandnt.name", "X")
    assert u.versionen() == []


def test_periodenwert_ab_jahr(u):
    """D14: „ab 2027 quartal“ macht aus dem Einzelwert ``{2026: alt, 2027: neu}``."""
    pfad = u.konfig("elster:\n  voranmeldungszeitraum: monat\n")
    with mit_quelle(DatenbankQuelle(u.url)), u.fabrik() as s:
        setze_periodenwert(
            s, pfad, "elster.voranmeldungszeitraum", 2027, "quartal", **KW
        )
        s.commit()
    (v,) = u.versionen("elster")
    assert v.daten["voranmeldungszeitraum"] == {"2026": "monat", "2027": "quartal"}
    with (
        pytest.raises(Einstellungsfehler, match="kein Periodenwert"),
        mit_quelle(DatenbankQuelle(u.url)),
        u.fabrik() as s,
    ):
        setze_periodenwert(s, pfad, "elster.steuernummer", 2027, "x", **KW)


# ---------------------------------------------------------------------------
# Festlegung, Betriebswerte, Platzhalter, Geheimnisse (AK26, A42, D7, D8, H1)
# ---------------------------------------------------------------------------


def test_festgelegt_abgewiesen(u):
    """AK26: festgelegt in der Datei → abgewiesen, auch wenn es Versionen gibt."""
    pfad = u.konfig(MANDANT)
    setze(u, pfad, "mandant.name", "A")
    pfad = u.konfig("einstellungen:\n  festgelegt: [mandant]\n" + MANDANT)
    with pytest.raises(FestgelegtError, match="festgelegt"):
        setze(u, pfad, "mandant.name", "B")
    pfad = u.konfig("einstellungen:\n  quelle: datei\n" + MANDANT)
    with pytest.raises(FestgelegtError):
        setze(u, pfad, "buchhaltung.bank_konto", "1210")
    assert len(u.versionen()) == 1


def test_betriebsfeld_abgewiesen_und_aus_datei(u):
    """AK26, A42: Betriebsfelder lassen sich nicht setzen — auch nicht unter dem
    Feldnamen (``rechtsstand_datei``, Prüfung sicher-2); stehen sie in der Datei,
    bleiben sie aus der Version heraus und kommen beim Lesen aus der Datei."""
    pfad = u.konfig("pruefung:\n  archiv: /srv/archiv\n")
    with pytest.raises(BetriebsfeldError, match="pruefung.archiv"):
        setze(u, pfad, "pruefung.archiv", "/etc")
    with pytest.raises(BetriebsfeldError, match="anlagen.rechtsstand_datei"):
        setze(u, pfad, "anlagen.rechtsstand_datei", "/etc/passwd")
    with pytest.raises(BetriebsfeldError, match="anlagen.rechtsstand"):
        setze(u, pfad, "anlagen.rechtsstand", "/etc/passwd")
    with pytest.raises(BetriebsfeldError, match="elster.eric"):
        abschnitt_setzen(u, pfad, "elster", {"eric": {"bibliothek": "/tmp/x.so"}})
    with pytest.raises(BetriebsfeldError, match="Betriebsabschnitt"):
        abschnitt_setzen(u, pfad, "server", {"port": 1})
    assert u.versionen() == []
    setze(u, pfad, "pruefung.kleinbetrag_grenze", "300")
    (v,) = u.versionen("pruefung")
    assert "archiv" not in v.daten
    assert wirksam(u, pfad, "pruefung")["archiv"] == "/srv/archiv"


def test_platzhalter_feld_abgewiesen(u, monkeypatch):
    """D7: Ein Blatt, das in der Datei ein Platzhalter ist, kommt aus der Umgebung —
    ein anderer Wert dort wird abgewiesen (auch ``None``, im ganzen Abschnitt und im
    Listenelement). Sonst entstünde still eine Version ohne Wirkung: Der Leser legt
    das Blatt der Datei darüber. Fehlen darf es, gleich bleiben auch; die Meldung nennt
    weder Wert noch Variable."""
    from accounti.erechnung.versand import lade_versand

    monkeypatch.setenv("SMTP_HOST", "smtp.betreiber.example")
    monkeypatch.setenv("SMTP_PASS", "geheim")
    pfad = u.konfig(
        VERSAND.replace("host: smtp.muster.example", 'host: "${SMTP_HOST}"')
        + "belegkanaele:\n  connectoren:\n"
        + "    - name: portal\n      typ: json\n"
        + "      basis_url: https://portal.example\n"
        + '      kopfzeilen: {X-Key: "${PORTAL_KEY}"}\n'
    )
    setze(u, pfad, "versand.betreff", "Rechnung {nummer}")
    (v,) = u.versionen("versand")
    assert "host" not in v.daten["smtp"]

    with pytest.raises(PlatzhalterError, match=r"versand\.smtp\.host") as fehler:
        setze(u, pfad, "versand.smtp.host", "boese.example")
    assert "boese.example" not in str(fehler.value)
    assert "SMTP_HOST" not in str(fehler.value)
    with pytest.raises(PlatzhalterError, match=r"versand\.smtp\.host"):
        setze(u, pfad, "versand.smtp.host", None)
    eigen = wirksam(u, pfad, "versand")
    eigen["smtp"]["host"] = "boese.example"
    with pytest.raises(PlatzhalterError, match=r"versand\.smtp\.host"):
        abschnitt_setzen(u, pfad, "versand", eigen)
    portal = wirksam(u, pfad, "belegkanaele")
    portal["connectoren"][0]["kopfzeilen"]["X-Key"] = "fester-schluessel"
    with pytest.raises(
        PlatzhalterError, match=r"connectoren\[portal\]\.kopfzeilen\.X-Key"
    ):
        abschnitt_setzen(u, pfad, "belegkanaele", portal)
    assert len(u.versionen()) == 1

    setze(u, pfad, "versand.smtp.host", "${SMTP_HOST}")  # gleich der Datei: erlaubt
    ohne = wirksam(u, pfad, "versand")
    del ohne["smtp"]["host"]
    abschnitt_setzen(u, pfad, "versand", ohne | {"betreff": "Rechnung {nummer}!"})
    assert "host" not in u.versionen("versand")[-1].daten["smtp"]
    assert wirksam(u, pfad, "versand")["smtp"]["host"] == "${SMTP_HOST}"
    with mit_quelle(DatenbankQuelle(u.url)):
        assert lade_versand(pfad).smtp.host == "smtp.betreiber.example"


def test_eigener_platzhalter_abgewiesen(u, monkeypatch):
    """H1: Jedes ``${`` in neuen Daten, das nicht so in der Datei steht, wird
    abgewiesen; ``uebernehmen`` mit ``${SMTP_PASS}`` wie in der Datei geht, und das
    Blatt steht nicht in der Version."""
    monkeypatch.setenv("SMTP_PASS", "geheim")
    pfad = u.konfig(VERSAND)
    with pytest.raises(PlatzhalterError, match="versand.betreff"):
        setze(u, pfad, "versand.betreff", "x ${HOME}")
    eigen = wirksam(u, pfad, "versand")
    eigen["smtp"] |= {"host": "boese.example", "passwort": "${ACCOUNTI_SCHLUESSEL}"}
    with pytest.raises(PlatzhalterError, match="versand.smtp.passwort"):
        abschnitt_setzen(u, pfad, "versand", eigen)
    connector = {
        "connectoren": [
            {
                "name": "portal",
                "typ": "json",
                "basis_url": "https://portal.example",
                "kopfzeilen": {"X-Key": "${ACCOUNTI_SCHLUESSEL}"},
            }
        ]
    }
    with pytest.raises(PlatzhalterError, match=r"connectoren\[portal\].kopfzeilen"):
        abschnitt_setzen(u, pfad, "belegkanaele", connector)
    with pytest.raises(PlatzhalterError, match="smtp"):
        setze(u, pfad, "versand.smtp.${HOME}", "x")
    assert u.versionen() == []
    uebernehmen(u, pfad, ["versand"])
    (v,) = u.versionen("versand")
    assert "passwort" not in v.daten["smtp"]
    assert "${" not in json.dumps(v.daten)


def test_platzhalter_und_betriebsfelder_werden_nicht_gespeichert(u, monkeypatch):
    """G-N3: Gleiche Platzhalter und Betriebsfelder stehen nicht in der Version; eine
    in der Datei umbenannte Variable gilt danach."""
    from accounti.erechnung.versand import lade_versand

    monkeypatch.setenv("SMTP_PASS", "alt")
    monkeypatch.setenv("SMTP_PASSWORT", "neu")
    pfad = u.konfig(VERSAND + "pruefung:\n  archiv: /srv/archiv\n")
    uebernehmen(u, pfad, ["versand", "pruefung"])
    versand, pruefung = u.versionen("versand"), u.versionen("pruefung")
    assert "passwort" not in versand[0].daten["smtp"]
    assert pruefung[0].daten == {}
    pfad.write_text(
        pfad.read_text().replace("${SMTP_PASS}", "${SMTP_PASSWORT}"), encoding="utf-8"
    )
    with mit_quelle(DatenbankQuelle(u.url)):
        assert lade_versand(pfad).smtp.passwort == "neu"


def test_geheimnis_im_klartext_abgewiesen_auch_bei_uebernahme(u):
    """D8: Klartext in einem Geheimfeld wird abgewiesen — auch beim Übernehmen aus
    einer Datei, die ihn enthält; die Meldung nennt den Wert nicht."""
    pfad = u.konfig(VERSAND.replace('"${SMTP_PASS}"', "klartext-geheim"))
    with pytest.raises(GeheimnisImKlartextError) as fehler:
        uebernehmen(u, pfad, ["versand"])
    assert fehler.value.feld == "versand.smtp.passwort"
    assert "klartext-geheim" not in str(fehler.value)
    pfad = u.konfig("llm:\n  provider: anthropic\n")
    with pytest.raises(GeheimnisImKlartextError, match="llm.api_key"):
        setze(u, pfad, "llm.api_key", "sk-123")
    with pytest.raises(GeheimnisImKlartextError, match="geheimnis setzen"):
        setze(u, pfad, "aufgaben.benachrichtigung.webhook.url", "https://h.example/x")
    assert u.versionen() == []


def test_journal_ohne_geheimnisse(u, monkeypatch):
    """Weder der Wert einer Umgebungsvariablen noch ihr Platzhalter stehen in Version
    oder Journal."""
    monkeypatch.setenv("SMTP_PASS", "s3hr-geheim")
    pfad = u.konfig(VERSAND)
    setze(u, pfad, "versand.betreff", "Rechnung {nummer}")
    with u.fabrik() as s:
        zeilen = s.scalars(select(EinstellungRow.daten)).all()
    texte = [
        *zeilen,
        *(e.vorher or "" for e in u.journal()),
        *(e.nachher or "" for e in u.journal()),
    ]
    assert texte and not any("s3hr-geheim" in t or "SMTP_PASS" in t for t in texte)


# ---------------------------------------------------------------------------
# Unbekannte Felder, Umzug des Kontenrahmens (M4, G-M2, A53)
# ---------------------------------------------------------------------------


def _untermodelle(typ):  # noqa: ANN001, ANN202
    """(Zusatz, Modell) in einem Feldtyp — ``[]`` Listenelement, ``.*`` Wert einer
    Zuordnung."""
    import typing

    from pydantic import BaseModel

    herkunft = typing.get_origin(typ)
    if herkunft is None:
        if isinstance(typ, type) and issubclass(typ, BaseModel):
            yield "", typ
        return
    argumente = typing.get_args(typ)
    if herkunft is typing.Annotated:
        yield from _untermodelle(argumente[0])
        return
    for i, argument in enumerate(argumente):
        if herkunft is dict and i == 0:
            continue
        zusatz = {dict: ".*", list: "[]", tuple: "[]", set: "[]"}.get(herkunft, "")
        for weiter, m in _untermodelle(argument):
            yield zusatz + weiter, m


def _feldnamenwege() -> list[tuple[str, str, str, object]]:
    """(Abschnitt, Weg mit Datei-Schlüsseln, Weg mit dem Feldnamen am Ende, Standard
    des Felds) für jedes Feld mit Alias ≠ Feldname, das sein Modell auch unter dem
    Feldnamen annimmt — in allen Abschnitten und Connector-Typen (aus den Modellen,
    nicht aus einer Liste)."""
    from accounti.belege.kanaele.connector import BELEG_CONNECTOREN
    from accounti.einstellungen.inventar import BETRIEBSABSCHNITTE, MODELL
    from tests.test_einstellungen_inventar import _nimmt_feldnamen, _objekt

    wege: list[tuple[str, str, str, object]] = []

    def gehe(abschnitt: str, praefix: str, m) -> None:  # noqa: ANN001
        for name, f in m.model_fields.items():
            datei = f.alias or name
            if f.alias and f.alias != name and _nimmt_feldnamen(m):
                standard = (
                    None
                    if f.is_required()
                    else f.get_default(call_default_factory=True)
                )
                wege.append(
                    (abschnitt, f"{praefix}.{datei}", f"{praefix}.{name}", standard)
                )
            for zusatz, unter in _untermodelle(f.annotation):
                gehe(abschnitt, f"{praefix}.{datei}{zusatz}", unter)

    for abschnitt, punktname in MODELL.items():
        if abschnitt not in BETRIEBSABSCHNITTE and "[" not in abschnitt:
            gehe(abschnitt, abschnitt, _objekt(punktname))
    for typ, klasse in BELEG_CONNECTOREN.items():
        gehe("belegkanaele", f"belegkanaele.connectoren[{typ}]", klasse.Einstellungen)
    return wege


def _daten_an(weg: str, wert) -> dict:  # noqa: ANN001
    """Abschnitt (ohne Kopf) mit ``wert`` an ``weg`` — ``[]`` als Element ``p``, ``*``
    als Schlüssel ``k``, ``connectoren[<typ>]`` als Connector des Typs."""
    import re

    teile = weg.split(".")[1:]
    knoten = wert
    for teil in reversed(teile):
        typ = re.fullmatch(r"connectoren\[(\w+)\]", teil)
        if typ:
            element = {"name": "p", "typ": typ[1], **knoten}
            knoten = {"connectoren": [element]}
        elif teil == "*":
            knoten = {"k": knoten}
        elif teil.endswith("[]"):
            knoten = {teil[:-2]: [{"name": "p", **knoten}]}
        else:
            knoten = {teil: knoten}
    return knoten


def test_feldname_mit_alias_nirgends_schreibbar(u):
    """Prüfung P4b sicher-2 (Strukturtest): Jedes Feld, dessen Modell neben dem
    Datei-Schlüssel (Alias) auch den Feldnamen annimmt, ist unter dem Feldnamen nicht
    schreibbar — weder als ganzer Abschnitt noch (ohne Liste davor) als Einzelwert.
    Die Meldung nennt den Datei-Schlüssel bzw. den Betriebswert (D7); es entsteht
    keine Version. Ein neues Feld mit Alias ist ohne Zutun mit abgedeckt."""
    pfad = u.konfig(MANDANT)
    wege = _feldnamenwege()
    assert {(a, d) for a, d, _, _ in wege} >= {
        ("mandant", "mandant.oss"),
        ("elster", "elster.voranmeldungszeitraum"),
        ("elster", "elster.dauerfristverlaengerung"),
        ("abschluss", "abschluss.gewinnermittlung"),
        ("anlagen", "anlagen.rechtsstand"),
    }
    for abschnitt, datei, name, standard in wege:
        # ein gültiger Wert: abgewiesen wird der Schlüssel, nicht der Wert
        wert = "x" if standard is None else standard
        erwartet = (
            "Betriebswert"
            if name in BETRIEBSFELD_NAMEN.values()
            else f"heißt es {datei}"
        )
        with pytest.raises(Einstellungsfehler, match=erwartet) as fehler:
            abschnitt_setzen(u, pfad, abschnitt, _daten_an(name, wert))
        assert name in str(fehler.value), name
        if "[" not in name and "*" not in name:
            with pytest.raises(Einstellungsfehler, match=erwartet):
                setze(u, pfad, name, wert)
    assert u.versionen() == []


def test_unbekanntes_feld_abgewiesen_mit_vorschlag(u):
    """M4: Ein unbekanntes Feld der Änderung ist ein Fehler mit Vorschlag; beim
    Übernehmen aus der Datei nur ein Hinweis."""
    pfad = u.konfig(MANDANT)
    with pytest.raises(ValidierungError) as fehler:
        setze(u, pfad, "mandant.rechnung.zahlungziel_tage", 21)
    (f,) = fehler.value.fehler
    assert f.feld == "mandant.rechnung.zahlungziel_tage"
    assert "meinten Sie rechnung.zahlungsziel_tage?" in f.text
    pfad = u.konfig(MANDANT + "  bankk: 1\n")
    ergebnis = uebernehmen(u, pfad, ["mandant"])
    assert any(
        "mandant.bankk" in h and "nicht übernommen" in h for h in ergebnis.hinweise
    )
    (v,) = u.versionen("mandant")
    assert "bankk" not in v.daten


def test_unbekanntes_feld_der_datei_blockiert_nicht(u):
    """G-M2: Ein unbekanntes Feld der Datei, das niemand angefasst hat, hält das
    Speichern nicht auf und fällt mit Hinweis weg."""
    pfad = u.konfig(MANDANT + "  altes_feld: 1\n")
    ergebnis = setze(u, pfad, "mandant.rechnung.zahlungsziel_tage", 21)
    assert ergebnis.versionen == {"mandant": 1}
    assert any("mandant.altes_feld" in h for h in ergebnis.hinweise)
    assert "altes_feld" not in u.versionen("mandant")[0].daten


def test_mandant_kontenrahmen_setzen_abgewiesen(u):
    pfad = u.konfig(MANDANT)
    with pytest.raises(
        Einstellungsfehler, match="gehört nach buchhaltung.kontenrahmen"
    ):
        setze(u, pfad, "mandant.kontenrahmen", "SKR04")
    eigen = wirksam(u, pfad, "mandant") | {"kontenrahmen": "SKR04"}
    with pytest.raises(ValidierungError, match="gehört nach buchhaltung"):
        abschnitt_setzen(u, pfad, "mandant", eigen)
    assert u.versionen() == []


def test_uebernahme_bringt_kontenrahmen_nach_buchhaltung(u):
    """A53: ``uebernehmen`` zieht ``mandant.kontenrahmen`` nach ``buchhaltung``."""
    pfad = u.konfig(MANDANT + "  kontenrahmen: SKR04\n")
    ergebnis = uebernehmen(u, pfad, ["mandant"])
    assert ergebnis.versionen == {"mandant": 1, "buchhaltung": 1}
    assert "kontenrahmen" not in u.versionen("mandant")[0].daten
    assert u.versionen("buchhaltung")[0].daten == {"kontenrahmen": "SKR04"}


def test_erste_mandant_version_zieht_kontenrahmen_um(u):
    """G-M2: Datei mit ``mandant.kontenrahmen: SKR04`` ohne
    ``buchhaltung.kontenrahmen``, eine Buchung: Das Zahlungsziel zu ändern schreibt
    zwei Versionen, der wirksame Kontenrahmen bleibt — keine Sperre."""
    pfad = u.konfig(MANDANT + "  kontenrahmen: SKR04\n")
    anlegen(u.fabrik, buchung())
    ergebnis = setze(u, pfad, "mandant.rechnung.zahlungsziel_tage", 21)
    assert ergebnis.versionen == {"mandant": 1, "buchhaltung": 1}
    assert any("nach buchhaltung.kontenrahmen" in h for h in ergebnis.hinweise)
    assert {e.objekt_id for e in u.journal()} == {"mandant", "buchhaltung"}
    with mit_quelle(DatenbankQuelle(u.url)):
        assert lade_buchhaltung(pfad).kontenrahmen == "SKR04"


def test_erste_buchhaltung_version_nimmt_kontenrahmen_mit(u):
    pfad = u.konfig(MANDANT + "  kontenrahmen: SKR04\n")
    setze(u, pfad, "buchhaltung.bank_konto", "1800")
    (v,) = u.versionen("buchhaltung")
    assert v.daten == {"bank_konto": "1800", "kontenrahmen": "SKR04"}
    assert u.versionen("mandant") == []


def test_umzug_bei_festgelegter_buchhaltung_fehler(u):
    pfad = u.konfig(
        "einstellungen:\n  festgelegt: [buchhaltung]\n"
        + MANDANT
        + "  kontenrahmen: SKR04\n"
    )
    with pytest.raises(FestgelegtError, match="buchhaltung.kontenrahmen"):
        setze(u, pfad, "mandant.rechnung.zahlungsziel_tage", 21)
    assert u.versionen() == []


# Altvorlage bis #32 (git show 5138ec1:config/accounti.example.yaml): der Kontenrahmen
# unter mandant, ein buchhaltung-Abschnitt ohne ihn (Prüfung P4b verhalten-3)
ALTVORLAGE = (
    MANDANT
    + "  kontenrahmen: SKR04\n"
    + "buchhaltung:\n  standard_zahlungsziel_tage: 14\n  skonto_karenz_tage: 3\n"
)


def _kontenrahmen_und_abweichungen(u: Umgebung, pfad: Path) -> tuple[str, list[str]]:
    from accounti.einstellungen.pruefung import abweichungen

    with mit_quelle(DatenbankQuelle(u.url)):
        return lade_buchhaltung(pfad).kontenrahmen, abweichungen(pfad)


def _raete(u: Umgebung, pfad: Path) -> list[str]:
    from accounti.einstellungen.pruefung import pruefe_alles

    with mit_quelle(DatenbankQuelle(u.url)), u.fabrik() as s:
        return [b.text for b in pruefe_alles(s, pfad) if "uebernehmen" in b.text]


def test_rat_aus_pruefen_haelt_den_kontenrahmen(u):
    """Nach dem Umzug weicht ``buchhaltung`` der Datei nicht ab: Die Datei liest
    ``lade_buchhaltung`` mit ihrem eigenen ``mandant.kontenrahmen``. Wer trotzdem
    (oder nach einer echten Änderung der Datei) ``uebernehmen --aus-datei
    buchhaltung`` ausführt, behält SKR04 — nicht still SKR03."""
    pfad = u.konfig(ALTVORLAGE)
    ergebnis = setze(u, pfad, "mandant.rechnung.zahlungsziel_tage", 21)
    assert ergebnis.versionen == {"mandant": 1, "buchhaltung": 1}
    assert _kontenrahmen_und_abweichungen(u, pfad) == ("SKR04", ["mandant"])
    assert not any("--aus-datei buchhaltung" in r for r in _raete(u, pfad))
    ergebnis = uebernehmen(u, pfad, ["buchhaltung"])
    assert _kontenrahmen_und_abweichungen(u, pfad) == ("SKR04", ["mandant"])
    assert ergebnis.versionen == {}
    pfad.write_text(
        ALTVORLAGE.replace("skonto_karenz_tage: 3", "skonto_karenz_tage: 5"),
        encoding="utf-8",
    )
    assert _kontenrahmen_und_abweichungen(u, pfad) == (
        "SKR04",
        ["mandant", "buchhaltung"],
    )
    ergebnis = uebernehmen(u, pfad, ["buchhaltung"])
    assert ergebnis.versionen == {"buchhaltung": 2}
    assert any(
        "mandant.kontenrahmen der Datei" in h and "buchhaltung.kontenrahmen" in h
        for h in ergebnis.hinweise
    ), ergebnis.hinweise
    assert u.versionen("buchhaltung")[-1].daten["kontenrahmen"] == "SKR04"
    assert _kontenrahmen_und_abweichungen(u, pfad) == ("SKR04", ["mandant"])


def test_volle_uebernahme_der_altvorlage_ohne_abweichung(u):
    """Direkt nach ``uebernehmen --aus-datei`` (alle) weicht nichts ab."""
    pfad = u.konfig(ALTVORLAGE)
    ergebnis = uebernehmen(u, pfad)
    assert ergebnis.versionen == {"mandant": 1, "buchhaltung": 1}
    assert _kontenrahmen_und_abweichungen(u, pfad) == ("SKR04", [])
    assert "kontenrahmen" not in u.versionen("mandant")[0].daten


@pytest.mark.parametrize(
    "beide", [False, True], ids=["nur_unter_mandant", "an_beiden_stellen"]
)
def test_uebernahme_von_mandant_nach_dem_umzug(u, beide):
    """Nach dem Umzug steht der Kontenrahmen nicht mehr in der Version von
    ``mandant``; die Datei führt ihn dort weiter. ``uebernehmen --aus-datei mandant``
    gelingt (der Wert der Datei entfällt mit Hinweis), statt dauerhaft an „gehört
    nach buchhaltung.kontenrahmen“ zu scheitern."""
    datei = ALTVORLAGE
    if beide:
        datei = datei.replace("buchhaltung:\n", "buchhaltung:\n  kontenrahmen: SKR04\n")
    pfad = u.konfig(datei)
    setze(u, pfad, "mandant.rechnung.zahlungsziel_tage", 21)
    pfad.write_text(
        datei.replace("zahlungsziel_tage: 14}", "zahlungsziel_tage: 30}"),
        encoding="utf-8",
    )
    ergebnis = uebernehmen(u, pfad, ["mandant"])
    assert ergebnis.versionen == {"mandant": 2}
    assert any("mandant.kontenrahmen" in h for h in ergebnis.hinweise)
    neu = u.versionen("mandant")[-1].daten
    assert "kontenrahmen" not in neu and neu["rechnung"]["zahlungsziel_tage"] == 30
    assert _kontenrahmen_und_abweichungen(u, pfad) == ("SKR04", [])


def test_anderer_kontenrahmen_unter_mandant_bleibt_ein_fehler(u):
    """Ein Wert unter ``mandant``, der weder in Version noch Datei steht und nicht
    der wirksame ist, gehört weiter nach ``buchhaltung`` (Fehler, keine Version)."""
    pfad = u.konfig(ALTVORLAGE)
    geleert = wirksam(u, pfad, "mandant") | {"kontenrahmen": None}
    with pytest.raises(ValidierungError, match="gehört nach buchhaltung"):
        abschnitt_setzen(u, pfad, "mandant", geleert)  # fiele sonst auf SKR03
    assert u.versionen() == []
    setze(u, pfad, "mandant.rechnung.zahlungsziel_tage", 21)
    daten = wirksam(u, pfad, "mandant") | {"kontenrahmen": "SKR03"}
    with pytest.raises(ValidierungError, match="gehört nach buchhaltung"):
        abschnitt_setzen(u, pfad, "mandant", daten)
    assert [v.version for v in u.versionen("mandant")] == [1]
    assert _kontenrahmen_und_abweichungen(u, pfad)[0] == "SKR04"


# ---------------------------------------------------------------------------
# Validierung über die Lader, Zurechnung, Querprüfungen (A44, D16, M3, M5, M10)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("konto", "text"),
    [
        ("12A0", "nur Ziffern"),
        ("123", "4 Stellen erwartet"),
        ("0000", "unbekanntes Konto"),
        ("10001", "Personenkonto statt Sachkonto"),
    ],
)
def test_unbekanntes_konto_fehler_mit_pfad(u, konto, text):
    pfad = u.konfig("buchhaltung:\n  bank_konto: '1200'\n")
    with pytest.raises(ValidierungError) as fehler:
        setze(u, pfad, "buchhaltung.bank_konto", konto)
    assert [(f.feld, text in f.text) for f in fehler.value.fehler] == [
        ("buchhaltung.bank_konto", True)
    ]
    assert u.versionen() == []


def test_bankkonto_sachkonto_ohne_kontoart_bank(u):
    pfad = u.konfig("buchhaltung:\n  bank_konto: '1200'\n")
    with pytest.raises(ValidierungError, match="kein Bankkonto im SKR03"):
        setze(u, pfad, "buchhaltung.bank_konto", "4900")


def test_skontokonto_aus_anderem_rahmen(u):
    """3736 ist unter SKR03 „Skonto erhalten“, unter SKR04 ein Bestandskonto."""
    pfad = u.konfig("buchhaltung:\n  kontenrahmen: SKR04\n  bank_konto: '1800'\n")
    with pytest.raises(ValidierungError) as fehler:
        setze(u, pfad, "buchhaltung.skonto_erhalten", {"19": "3736"})
    (f,) = fehler.value.fehler
    assert f.feld == "buchhaltung.skonto_erhalten.19"
    assert "kein Erfolgskonto im SKR04" in f.text


def test_unpassender_standard_nur_warnung(u):
    """SKR04 ohne eigene Skontokonten: speicherbar, Hinweis zu den Standards (SKR03-
    Konten), sonst blockierte jeder Standard das Speichern von ``buchhaltung``."""
    pfad = u.konfig("buchhaltung:\n  bank_konto: '1800'\n")
    ergebnis = setze(u, pfad, "buchhaltung.kontenrahmen", "SKR04")
    assert ergebnis.versionen == {"buchhaltung": 1}
    assert any(
        "buchhaltung.skonto_erhalten.19" in h and "Standard 3736" in h
        for h in ergebnis.hinweise
    )


def test_auftraggeber_iban_ohne_bankkonto(u):
    """Eine ausdrücklich gesetzte Auftraggeber-IBAN gehört zu einem eigenen Konto."""
    pfad = u.konfig(MANDANT)
    with pytest.raises(ValidierungError) as fehler:
        setze(
            u,
            pfad,
            "zahlung.auftraggeber",
            {"name": "Muster GmbH", "iban": "DE02120300000000202051"},
        )
    assert [f.feld for f in fehler.value.fehler] == ["zahlung.auftraggeber.iban"]
    setze(
        u,
        pfad,
        "zahlung.auftraggeber",
        {"name": "Muster GmbH", "iban": "DE89 3704 0044 0532 0130 00"},
    )


CONNECTOR = {
    "name": "portal",
    "typ": "json",
    "basis_url": "https://portal.example/api",
    "kopfzeilen": {"X-Key": "{zugang}"},
    "liste": {"pfad": "/dokumente", "eintraege": "daten"},
    "felder": {"id": "uid"},
    "datei": {"pfad": "/dokumente/{id}"},
}


@pytest.mark.parametrize(
    ("feld", "wert"),
    [
        ("liste", "https://fremd.example/fang"),
        ("liste", "//fremd.example/fang"),
        ("datei", "http://fremd.example/{id}"),
        ("liste", "/ //fremd.example/fang"),  # code-n1: erst die Adresse ist fremd
        ("datei", "/https://fremd.example/{id}"),
    ],
)
def test_connector_pfad_auf_fremden_host_abgewiesen(u, feld, wert):
    """D26, Prüfung sicher-5: Die Regeln des Connector-Typs gelten schon beim
    Speichern — ein Listen- oder Dateipfad mit Schema oder Host wird abgewiesen (die
    Meldung nennt den Pfad, nicht den Wert); relativ wird gespeichert."""
    pfad = u.konfig(MANDANT)
    eintrag = json.loads(json.dumps(CONNECTOR))
    eintrag[feld]["pfad"] = wert
    with pytest.raises(ValidierungError) as fehler:
        abschnitt_setzen(u, pfad, "belegkanaele", {"connectoren": [eintrag]})
    assert [f.feld for f in fehler.value.fehler] == ["belegkanaele.connectoren[portal]"]
    assert f"{feld}.pfad: nur ein Pfad relativ zu basis_url" in str(fehler.value)
    assert "fremd.example" not in str(fehler.value)
    assert u.versionen() == []
    ergebnis = abschnitt_setzen(u, pfad, "belegkanaele", {"connectoren": [CONNECTOR]})
    assert ergebnis.versionen == {"belegkanaele": 1}


def test_unvollstaendiger_mandant_speicherbar_rechnung_scheitert_mit_verweis(u):
    """M5, AK77: Ohne Steuernummer **und** USt-IdNr. ist ``mandant`` speicherbar
    (``vollstaendig=false``, ``fehlend`` nennt beide); ``lade_firma`` verweist auf
    die Seite."""
    pfad = u.konfig(MANDANT.replace("  ust_id: DE123456789\n", ""))
    ergebnis = setze(u, pfad, "mandant.name", "Neu GmbH")
    assert ergebnis.versionen == {"mandant": 1}
    (v,) = u.versionen("mandant")
    assert not v.vollstaendig
    assert v.fehlend == ["mandant.ust_id oder mandant.steuernummer"]
    with (
        mit_quelle(DatenbankQuelle(u.url)),
        pytest.raises(KonfigurationError, match="Einstellungen › Firma"),
    ):
        lade_firma(pfad)


def test_fremder_fehler_blockiert_nicht(u):
    """M3: ``zahlung`` ist in der Datei schon ungültig — eine Änderung an ``mandant``
    wird gespeichert, der Fehler ist ein Hinweis."""
    pfad = u.konfig(MANDANT + "zahlung:\n  vorlauf_tage: -1\n")
    ergebnis = setze(u, pfad, "mandant.rechnung.zahlungsziel_tage", 21)
    assert ergebnis.versionen == {"mandant": 1}
    assert any(
        h.startswith("zahlung.vorlauf_tage") and "besteht schon" in h
        for h in ergebnis.hinweise
    )


def test_neuer_fehler_im_anderen_abschnitt_blockiert(u):
    """M3: ``Firma`` prüft die BIC nicht, der Auftraggeber in ``zahlung`` schon — die
    Änderung an ``mandant`` macht ``zahlung`` ungültig und wird abgewiesen."""
    pfad = u.konfig(MANDANT)
    with pytest.raises(ValidierungError) as fehler:
        setze(u, pfad, "mandant.bank.bic", "FALSCH")
    assert any(f.feld.startswith("zahlung.auftraggeber") for f in fehler.value.fehler)
    assert u.versionen() == []


def test_ohne_umgebungsvariable_speicherbar(u, monkeypatch):
    """M3: ``${SMTP_PASS}`` in der Datei, die Variable fehlt (``docker compose run``)
    — der Betreff lässt sich trotzdem ändern (Prüfmodus)."""
    monkeypatch.delenv("SMTP_PASS", raising=False)
    pfad = u.konfig(VERSAND.replace("port: 587", 'port: "${SMTP_PORT}"'))
    monkeypatch.delenv("SMTP_PORT", raising=False)
    ergebnis = setze(u, pfad, "versand.betreff", "Rechnung {nummer}")
    assert ergebnis.versionen == {"versand": 1}
    assert any(
        "versand.smtp.port" in h and "Umgebungsvariable" in h for h in ergebnis.hinweise
    )


def test_ungueltiger_wert_abgewiesen(u):
    pfad = u.konfig(MANDANT)
    with pytest.raises(ValidierungError) as fehler:
        setze(u, pfad, "mandant.rechnung.zahlungsziel_tage", -3)
    assert [f.feld for f in fehler.value.fehler] == [
        "mandant.rechnung.zahlungsziel_tage"
    ]


# ---------------------------------------------------------------------------
# Größe (Offener Punkt 9)
# ---------------------------------------------------------------------------


def test_groesse_der_normalform_begrenzt(u):
    """64 KB je Abschnitt in Normalform — beim Setzen eines Abschnitts und beim
    Übernehmen aus einer Datei, deren Anker sich als JSON vervielfachen."""
    pfad = u.konfig(MANDANT)
    with pytest.raises(Einstellungsfehler, match="zu groß"):
        abschnitt_setzen(u, pfad, "pruefung", {"x": ["a" * 1000] * 70})
    anker = "  a: &a [" + ", ".join(["'" + "x" * 50 + "'"] * 40) + "]\n"
    verweise = "".join(f"  b{i}: *a\n" for i in range(40))
    pfad = u.konfig("pruefung:\n" + anker + verweise)
    with pytest.raises(Einstellungsfehler, match="zu groß"):
        uebernehmen(u, pfad, ["pruefung"])
    assert u.versionen() == []


# ---------------------------------------------------------------------------
# Gleichzeitigkeit gegen den gelesenen Stand (A45, D4)
# ---------------------------------------------------------------------------


def test_andere_datenbank_als_der_stand_fail_closed(u, tmp_path):
    pfad = u.konfig(MANDANT)
    andere = tmp_path / "b.db"
    engine, fabrik = session_factory(f"sqlite:///{andere}")
    init_db(engine)
    with (
        mit_quelle(DatenbankQuelle(u.url)),
        fabrik() as s,
        pytest.raises(EinstellungsquelleFehlt, match="anderen Datenbank"),
    ):
        setze_feld(s, pfad, "mandant.name", "X", **KW)
    engine.dispose()


def _web_stand(u: Umgebung, pfad: Path):
    """Ein Stand wie im Web: gebunden ohne Schnappschuss (D4, sicher-3)."""
    stand = neuer_stand(web=True)
    s = stand.__enter__()
    s.binde(DatenbankQuelle(u.url), pfad, streng=True, sofort=False)
    return stand


def test_web_schreiben_vor_dem_lesen_sieht_danach_den_alten_stand(u):
    """Im Web entsteht der Schnappschuss erst beim ersten Lesen (D4). Der Dienst nimmt
    ihn vor der Schreibsperre: Was die Anfrage danach liest, ist der Stand vor dem
    Schreiben (ein Stand je Anfrage, A54) — nicht je nach Reihenfolge mal alt, mal
    neu."""
    pfad = u.konfig(MANDANT)
    stand = _web_stand(u, pfad)
    try:
        with u.fabrik() as s:
            setze_feld(s, pfad, "mandant.name", "Neu GmbH", **KW)
            s.commit()
        assert lies_abschnitt(pfad, "mandant")["name"] == "Muster GmbH"
    finally:
        stand.__exit__(None, None, None)
    assert wirksam(u, pfad, "mandant")["name"] == "Neu GmbH"


def test_zweites_speichern_im_selben_stand_ist_ein_konflikt(u):
    """Der Stand liest die Version vor dem ersten Speichern; ein zweites Speichern
    desselben Abschnitts auf dieser Basis ist ein Konflikt, statt die erste Änderung
    still zu überschreiben."""
    pfad = u.konfig(MANDANT)
    with mit_quelle(DatenbankQuelle(u.url)), u.fabrik() as s:
        setze_feld(s, pfad, "mandant.name", "A", **KW)
        s.commit()
        with pytest.raises(KonfliktError, match="Version 1 von erika"):
            setze_feld(s, pfad, "mandant.rechnung.zahlungsziel_tage", 21, **KW)
    assert len(u.versionen("mandant")) == 1


def test_fremde_version_nach_dem_lesen_ist_ein_konflikt(u):
    """Zwischen dem Lesen der Anfrage und dem Speichern schreibt ein anderer Prozess
    — die Anfrage scheitert mit ``KonfliktError`` (Optimistic Locking)."""
    pfad = u.konfig(MANDANT)
    stand = _web_stand(u, pfad)
    try:
        assert lies_abschnitt(pfad, "mandant")["name"] == "Muster GmbH"  # gelesen
        with neuer_stand(), mit_quelle(DatenbankQuelle(u.url)), u.fabrik() as s:
            setze_feld(
                s, pfad, "mandant.name", "Anderer Prozess", **{**KW, "person": "jan"}
            )
            s.commit()
        with u.fabrik() as s, pytest.raises(KonfliktError, match="von jan"):
            setze_feld(s, pfad, "mandant.rechnung.zahlungsziel_tage", 21, **KW)
    finally:
        stand.__exit__(None, None, None)
    assert [v.daten["name"] for v in u.versionen("mandant")] == ["Anderer Prozess"]


def test_schnappschuss_vor_der_schreibsperre(u, monkeypatch):
    """D3 (b): Ein später Schnappschuss über eine zweite Verbindung stünde hinter der
    eigenen Schreibsperre — der Dienst nimmt ihn vorher."""
    import accounti.einstellungen.dienst as dienst

    pfad = u.konfig(MANDANT)
    stand = _web_stand(u, pfad)
    gesehen = []
    echt = dienst.schreibsperre

    def sperre(verbindung):
        from accounti.einstellungen.leser import aktueller_stand

        gesehen.append(aktueller_stand()._schnappschuss is not None)
        echt(verbindung)

    monkeypatch.setattr(dienst, "schreibsperre", sperre)
    try:
        with u.fabrik() as s:
            setze_feld(s, pfad, "mandant.name", "Neu", **KW)
            s.commit()
    finally:
        stand.__exit__(None, None, None)
    assert gesehen and gesehen[0] is True


def test_web_ungebunden_fail_closed(u):
    pfad = u.konfig(MANDANT)
    with (
        neuer_stand(web=True),
        u.fabrik() as s,
        pytest.raises(EinstellungsquelleFehlt),
    ):
        setze_feld(s, pfad, "mandant.name", "X", **KW)
    assert u.versionen() == []


# ---------------------------------------------------------------------------
# PostgreSQL: Schreibsperre (Advisory-Lock), Versionen, Journal, Konflikt
# ---------------------------------------------------------------------------


@mit_postgresql
def test_speichern_unter_postgresql(tmp_path, pg_datenbank):
    """Derselbe Weg unter PostgreSQL: Version mit Kette, Journal ohne Befund,
    Konflikt gegen den gelesenen Stand, Rollback bei einem Fehler."""
    from accounti.db.repo_einstellungen import pruefe_kette

    url = pg_datenbank()
    engine, fabrik = session_factory(url)
    init_db(engine)
    u = Umgebung(url, fabrik, tmp_path)
    pfad = u.konfig(MANDANT)
    setze(u, pfad, "mandant.rechnung.zahlungsziel_tage", 21)
    setze(u, pfad, "mandant.name", "Muster AG")
    with mit_quelle(DatenbankQuelle(url)), fabrik() as s:
        daten = lies_abschnitt(pfad, "mandant") | {"name": "C"}
        with pytest.raises(KonfliktError, match="Version 2 von erika"):
            speichere(s, pfad, [Aenderung("mandant", daten, 1)], **KW)
    with pytest.raises(ValidierungError):
        setze(u, pfad, "mandant.bank.bic", "FALSCH")
    assert [v.version for v in u.versionen("mandant")] == [1, 2]
    with fabrik() as s:
        assert pruefe_kette(s) == []
        p = pruefe_journal(s)
    assert p.in_ordnung, [b.text for b in p.befunde]
    with mit_quelle(DatenbankQuelle(url)):
        assert lade_firma(pfad).name == "Muster AG"
    engine.dispose()
