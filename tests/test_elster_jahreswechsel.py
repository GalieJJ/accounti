"""Voranmeldung 2027: Kz 09 entfällt, Daten für 2027 erst ab dem 01.01.2027 senden.

Quellen (ELSTER-Herstellerforum): Newsletter vom 07.05.2026 (Kz 09 ab dem
Anmeldungszeitraum 2027 nicht mehr angeboten), Antwort des ELSTER-Produktmanagements
vom 21.09.2026 („UStVA 2027: Anpassung zur Kz09, Jahreszahländerungen, weitere
Änderungen erfolgen nicht“) und Newsletter vom 30.11.2026 zu ERiC 45.2: Daten für den
Voranmeldungszeitraum 2027, die vor dem 01.01.2027 übermittelt werden, gelten als
nicht abgegeben.
"""

from datetime import date, datetime
from decimal import Decimal

import pytest

from accounti.elster.datensatz import (
    TESTMERKER,
    Absender,
    Kopf,
    dauerfrist_xml,
    lies_kennzahlen,
    mit_kz09,
    pruefe_datensatz,
    ustva_ns,
    ustva_xml,
)
from accounti.elster.uebermittlung import UebermittlungError
from accounti.elster.ustva import fuehre_aus, pruefe_sendejahr
from accounti.models.elster import Meldeart, Modus
from accounti.steuer.plausibilitaet import Schweregrad
from accounti.steuer.voranmeldung import UStVoranmeldung
from accounti.steuer.zeitraum import Zeitraum

D = Decimal
ABSENDER = Absender("Galerie Muster GmbH", "Kunstweg 1", "80331", "München")
STNR = "9181081508155"


def kopf(testmerker=TESTMERKER):
    return Kopf("12345", "accounti", "0.1.0", testmerker)


def va(zeitraum):
    v = UStVoranmeldung(zeitraum=zeitraum)
    v.addiere(81, D("1000"))
    return v


def xml_januar_2027(testmerker=TESTMERKER):
    return ustva_xml(
        va("2027-01"),
        Zeitraum.lies("2027-01"),
        STNR,
        ABSENDER,
        kopf(testmerker),
        date(2027, 2, 3),
    )


def test_kz09_nur_bis_2026():
    assert mit_kz09(2026)
    assert not mit_kz09(2027)
    assert not mit_kz09(2028)


def test_voranmeldung_2027_ohne_kz09():
    xml = xml_januar_2027()
    werte = lies_kennzahlen(xml)
    assert "Kz09" not in werte
    assert (werte["Jahr"], werte["Zeitraum"], werte["Kz81"]) == ("2027", "01", "1000")
    assert ustva_ns(2027) in xml and 'version="2027"' in xml
    # die Hersteller-ID bleibt im TransferHeader
    assert "<HerstellerID>12345</HerstellerID>" in xml
    assert pruefe_datensatz(xml, testfall=True) == []
    assert pruefe_datensatz(xml_januar_2027(testmerker=None), testfall=False) == []


def test_voranmeldung_2026_behaelt_kz09():
    xml = ustva_xml(
        va("2026-12"),
        Zeitraum.lies("2026-12"),
        STNR,
        ABSENDER,
        kopf(),
        date(2027, 1, 8),
    )
    assert lies_kennzahlen(xml)["Kz09"] == "12345"
    assert pruefe_datensatz(xml, testfall=True) == []


def test_kz09_im_datensatz_2027_ist_ein_fehler():
    xml = xml_januar_2027().replace(
        f"<Steuernummer>{STNR}</Steuernummer>",
        f"<Steuernummer>{STNR}</Steuernummer><Kz09>12345</Kz09>",
    )
    befunde = pruefe_datensatz(xml, testfall=True)
    assert [b.schweregrad for b in befunde] == [Schweregrad.FEHLER]
    assert "Kz09" in befunde[0].text and "2027" in befunde[0].text


def test_kz09_fehlt_2026_bleibt_ein_fehler():
    xml = ustva_xml(
        va("2026-12"), Zeitraum.lies("2026-12"), STNR, ABSENDER, kopf(),
        date(2027, 1, 8),
    ).replace("<Kz09>12345</Kz09>", "")  # fmt: skip
    befunde = pruefe_datensatz(xml, testfall=True)
    assert any("Kz09" in b.text for b in befunde)


@pytest.mark.parametrize(("jahr", "mit"), [(2026, True), (2027, False)])
def test_dauerfrist_kz09_je_jahr(jahr, mit):
    xml = dauerfrist_xml(
        jahr, STNR, ABSENDER, kopf(), D("4000.00"), berichtigt=False,
        erstellt=date(jahr, 1, 15),
    )  # fmt: skip
    werte = lies_kennzahlen(xml)
    assert ("Kz09" in werte) is mit
    assert werte["Kz38"] == "4000.00"
    assert pruefe_datensatz(xml, testfall=True) == []


@pytest.mark.parametrize("modus", [Modus.TESTFALL, Modus.ECHT])
def test_senden_fuer_2027_erst_ab_neujahr(modus):
    with pytest.raises(UebermittlungError, match=r"01\.01\.2027"):
        pruefe_sendejahr(2027, modus, datetime(2026, 12, 31, 23, 59))
    pruefe_sendejahr(2027, modus, datetime(2027, 1, 1, 0, 0))
    pruefe_sendejahr(2026, modus, datetime(2026, 12, 21, 9, 0))


def test_pruefen_fuer_2027_schon_vorher_erlaubt():
    """Der Testmodus (--test) sendet nichts; die Prüfung bleibt vorher möglich."""
    pruefe_sendejahr(2027, Modus.PRUEFUNG, datetime(2026, 12, 21, 9, 0))


def test_fuehre_aus_sperrt_vor_jahresbeginn():
    """Die Sperre greift vor dem Senden: kein Lauf, kein Protokolleintrag."""
    xml = dauerfrist_xml(
        2027, STNR, ABSENDER, kopf(), D("4000.00"), False, date(2026, 12, 21)
    )
    with pytest.raises(UebermittlungError, match="nicht abgegeben"):
        fuehre_aus(
            None,  # type: ignore[arg-type]  # vor jedem Zugriff abgebrochen
            art=Meldeart.DAUERFRIST,
            zeitraum="2027",
            xml=xml,
            jahr=2027,
            modus=Modus.TESTFALL,
            uebermittler=None,
            archiv=None,
            plausi=[],
            betrag=D("4000.00"),
            berichtigt=False,
            jetzt=datetime(2026, 12, 21, 9, 0),
        )


def test_dauerfrist_2027_ohne_sondervorauszahlung():
    """Quartalszahler 2027: ohne Kz 09 und Kz 38 bleiben Jahr und Steuernummer. Die
    Form ist nicht gegen das amtliche Schema 2027 geprüft (Handbuch, Kapitel 8)."""
    xml = dauerfrist_xml(2027, STNR, ABSENDER, kopf(), None, False, date(2027, 1, 15))
    assert lies_kennzahlen(xml) == {"Jahr": "2027", "Steuernummer": STNR}
    assert pruefe_datensatz(xml, testfall=True) == []


def test_heute_in_deutschland_ohne_zeitzonendaten(monkeypatch):
    from accounti.elster import ustva

    def ohne(_name):
        raise ustva.ZoneInfoNotFoundError("keine Zeitzonendaten")

    monkeypatch.setattr(ustva, "ZoneInfo", ohne)
    assert ustva._heute_in_deutschland() == date.today()


def test_cli_dauerfrist_kuenftiges_jahr_wird_nicht_gesendet(tmp_path, monkeypatch):
    """Über die CLI: Testfall für ein Jahr, das noch nicht begonnen hat — Exit 1, die
    Meldung, kein Protokolleintrag (2099, damit der Test nach 2027 stabil bleibt)."""
    from typer.testing import CliRunner

    from accounti.cli import app
    from accounti.db import session_factory
    from accounti.db.repo_elster import lade_uebermittlungen
    from tests.elster_hilfe import als_eric
    from tests.test_cli_ustva import KONFIG, text

    als_eric(monkeypatch)
    konfig = tmp_path / "accounti.yaml"
    konfig.write_text(
        KONFIG
        + "  dauerfristverlaengerung: true\n  uebermittler: attrappe\n"
        + "  hersteller_id: '12345'\n",
        encoding="utf-8",
    )
    url = f"sqlite:///{tmp_path / 'c.db'}"
    aufruf = [
        "ustva", "dauerfrist", "--jahr", "2099", "--db", url, "--config", str(konfig),
        "--summe-vorjahr", "39000", "--svz-vorjahr", "5000",
        "--archiv", str(tmp_path / "archiv"),
    ]  # fmt: skip
    ergebnis = CliRunner().invoke(app, [*aufruf, "--testfall"])
    assert ergebnis.exit_code == 1, ergebnis.output
    assert "erst ab dem 01.01.2099" in text(ergebnis)
    geprueft = CliRunner().invoke(app, [*aufruf, "--test"])
    assert geprueft.exit_code == 0, geprueft.output
    engine, make_session = session_factory(url)
    with make_session() as s:
        laeufe = lade_uebermittlungen(s)
    engine.dispose()
    assert [u.modus for u in laeufe] == [Modus.PRUEFUNG]
