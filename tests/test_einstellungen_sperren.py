"""Sperren (Baustein 10c P4b, Schritt 8; A46 Teil 2, AK31, D15).

Was schon auf einen abgeschlossenen Zeitraum gewirkt hat, lässt sich nicht mehr
rückwirkend ändern. Verglichen werden die wirksamen Werte der echten Lader vor und
nach der Änderung — je Zeitraum, nicht der Pfad.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from accounti.db import init_db, session_factory
from accounti.db.repo_einstellungen import lade_versionen
from accounti.db.repo_elster import speichere_freigabe, speichere_uebermittlung
from accounti.db.tabellen_abschluss import AbschlussRow
from accounti.einstellungen.dienst import (
    Bestaetigung,
    setze_abschnitt,
    setze_feld,
    setze_periodenwert,
)
from accounti.einstellungen.fehler import GesperrtError
from accounti.einstellungen.leser import DatenbankQuelle, lies_abschnitt, mit_quelle
from accounti.einstellungen.perioden import pruefe_sperren
from accounti.models.elster import Freigabe, Meldeart, Modus, Uebermittlung
from accounti.pruefung.perioden import schliesse
from tests.pruefung_hilfe import anlegen, buchung

# ohne Benutzer, mit K2-Bestätigung (Schritt 9: Stufen und Anträge prüft
# test_einstellungen_antraege)
KW = {
    "person": "erika",
    "grund": "Probe",
    "quelle": "cli",
    "bestaetigung": Bestaetigung(k2=True, verfahren="ohne_benutzer"),
    "berechtigte": lambda recht: None,
}


@pytest.fixture
def db(tmp_path):
    url = f"sqlite:///{tmp_path / 'a.db'}"
    engine, fabrik = session_factory(url)
    init_db(engine)
    yield url, fabrik
    engine.dispose()


def _konfig(tmp_path: Path, text: str) -> Path:
    pfad = tmp_path / "accounti.yaml"
    pfad.write_text(text, encoding="utf-8")
    return pfad


def _setze(db, pfad, ziel, wert, ab=None):
    url, fabrik = db
    with mit_quelle(DatenbankQuelle(url)), fabrik() as s:
        if ab is None:
            ergebnis = setze_feld(s, pfad, ziel, wert, **KW)
        else:
            ergebnis = setze_periodenwert(s, pfad, ziel, ab, wert, **KW)
        s.commit()
    return ergebnis


_NR = iter(range(1, 1000))


def _uebermittelt(fabrik, zeitraum: str, art=Meldeart.USTVA, erfolgreich=True):
    with fabrik() as s:
        speichere_uebermittlung(
            s,
            Uebermittlung(
                nr=next(_NR),
                art=art,
                zeitraum=zeitraum,
                modus=Modus.ECHT,
                weg="attrappe",
                datensatz="<x/>",
                datensatz_hash="1" * 64,
                erfolgreich=erfolgreich,
                ergebnis="ok",
                pruefbericht="",
                aufbewahren_bis=date(2036, 12, 31),
                vorgaenger_hash="0" * 64,
                hash=f"{zeitraum}".ljust(64, "2"),
            ),
        )
        s.commit()


def _versionen(fabrik):
    with fabrik() as s:
        return lade_versionen(s)


def test_voranmeldungszeitraum_2026_gesperrt_nach_uebermittlung(db, tmp_path):
    """AK31 (erster Punkt): USt-VA Januar bis August 2026 übermittelt → 2026 bleibt
    „monat“; die Meldung nennt Feld, Zeitraum und Grund."""
    url, fabrik = db
    pfad = _konfig(tmp_path, "elster:\n  voranmeldungszeitraum: monat\n")
    for monat in range(1, 9):
        _uebermittelt(fabrik, f"2026-{monat:02d}")
    _uebermittelt(fabrik, "2026-09", erfolgreich=False)
    with pytest.raises(GesperrtError) as fehler:
        _setze(db, pfad, "elster.voranmeldungszeitraum", "quartal")
    assert (fehler.value.feld, fehler.value.zeitraum) == (
        "elster.voranmeldungszeitraum",
        "2026",
    )
    assert str(fehler.value) == (
        "elster.voranmeldungszeitraum: gesperrt für 2026 – UStVA 2026-01 bis 2026-08 "
        "übermittelt"
    )
    assert _versionen(fabrik) == []


def test_ab_2027_noch_aenderbar(db, tmp_path):
    url, fabrik = db
    pfad = _konfig(tmp_path, "elster:\n  voranmeldungszeitraum: monat\n")
    _uebermittelt(fabrik, "2026-08")
    ergebnis = _setze(db, pfad, "elster.voranmeldungszeitraum", "quartal", ab=2027)
    assert ergebnis.versionen == {"elster": 1}


def test_freigabe_und_dauerfrist_sperren_das_jahr(db, tmp_path):
    """Schon eine Freigabe sperrt; ebenso ein übermittelter Dauerfristantrag die
    Dauerfristverlängerung seines Jahres."""
    url, fabrik = db
    pfad = _konfig(tmp_path, "elster:\n  voranmeldungszeitraum: monat\n")
    with fabrik() as s:
        speichere_freigabe(
            s,
            Freigabe(
                art=Meldeart.USTVA,
                zeitraum="2026-01",
                inhalt_hash="0" * 64,
                werte="{}",
                freigegeben_von="chef",
            ),
        )
        s.commit()
    with pytest.raises(GesperrtError, match="UStVA 2026-01 freigegeben"):
        _setze(db, pfad, "elster.voranmeldungszeitraum", "quartal")
    _uebermittelt(fabrik, "2025", art=Meldeart.DAUERFRIST)
    with mit_quelle(DatenbankQuelle(url)), fabrik() as s:
        gesperrt = pruefe_sperren(
            s, pfad, {}, {"elster": {"dauerfristverlaengerung": True}}
        )
    gruende = {(g.feld, g.zeitraum): g.grund for g in gesperrt}
    assert set(gruende) == {
        ("elster.dauerfristverlaengerung", "2025"),
        ("elster.dauerfristverlaengerung", "2026"),
    }
    assert gruende[("elster.dauerfristverlaengerung", "2025")] == (
        "Dauerfrist 2025 übermittelt"
    )


def test_kontenrahmen_gesperrt_nach_erster_buchung(db, tmp_path):
    """AK31 (zweiter Punkt)."""
    url, fabrik = db
    pfad = _konfig(tmp_path, "buchhaltung:\n  skonto_karenz_tage: 3\n")
    _setze(db, pfad, "buchhaltung.kontenrahmen", "SKR04")  # ohne Buchung: frei
    anlegen(fabrik, buchung())
    with pytest.raises(GesperrtError, match="es gibt schon Buchungen") as fehler:
        _setze(db, pfad, "buchhaltung.kontenrahmen", "SKR03")
    assert fehler.value.feld == "buchhaltung.kontenrahmen"
    _setze(db, pfad, "buchhaltung.skonto_karenz_tage", 5)  # anderes Feld geht


def test_kontenrahmen_ueber_mandant_fallback_gesperrt(db, tmp_path):
    """D15: Verglichen wird der wirksame Kontenrahmen — fiele ``mandant.kontenrahmen``
    (Rückfall aus Paket A) ohne Umzug weg, wechselte er von SKR04 auf SKR03."""
    url, fabrik = db
    pfad = _konfig(tmp_path, "mandant:\n  name: X\n  kontenrahmen: SKR04\n")
    anlegen(fabrik, buchung())
    with mit_quelle(DatenbankQuelle(url)), fabrik() as s:
        ohne = {
            k: v
            for k, v in lies_abschnitt(pfad, "mandant").items()
            if k != "kontenrahmen"
        }
        gesperrt = pruefe_sperren(s, pfad, {}, {"mandant": ohne})
        assert [g.feld for g in gesperrt] == ["buchhaltung.kontenrahmen"]
        assert (
            pruefe_sperren(s, pfad, {}, {"buchhaltung": {"kontenrahmen": "SKR04"}})
            == []
        )


def test_wirtschaftsjahr_gesperrt_nach_erster_buchung(db, tmp_path):
    url, fabrik = db
    pfad = _konfig(tmp_path, "datev:\n  berater_nummer: '1234'\n")
    anlegen(fabrik, buchung())
    with pytest.raises(GesperrtError) as fehler:
        _setze(db, pfad, "datev.wirtschaftsjahr_beginn", "07-01")
    assert fehler.value.feld == "datev.wirtschaftsjahr_beginn"
    _setze(db, pfad, "datev.berater_nummer", "5678")


def test_oss_quartal_mit_festgeschriebenem_monat(db, tmp_path):
    """``mandant.oss`` für ein Quartal mit festgeschriebenem Monat ist gesperrt, ab
    dem nächsten Quartal nicht."""
    url, fabrik = db
    pfad = _konfig(
        tmp_path,
        "mandant:\n  name: Muster GmbH\n  anschrift: {strasse: W 1, plz: '1', ort: O}\n"
        "  ust_id: DE123456789\n  email: r@m.example\n"
        "  kontakt: {name: E, telefon: '1', email: e@m.example}\n"
        "  bank: {iban: DE89370400440532013000}\n  oss: false\n",
    )
    with fabrik() as s:
        schliesse(s, "2026-08", "erika", trotzdem=True)
        s.commit()
    with pytest.raises(GesperrtError) as fehler:
        _setze(db, pfad, "mandant.oss", True)
    assert (fehler.value.feld, fehler.value.zeitraum) == ("mandant.oss", "2026-Q3")
    assert "Monat 2026-08 festgeschrieben" in fehler.value.grund
    ergebnis = _setze(db, pfad, "mandant.oss", True, ab="2026-Q4")
    assert ergebnis.versionen == {"mandant": 1}


def test_gewinnermittlung_wj_mit_abschluss(db, tmp_path):
    """Ein Jahresabschluss sperrt die Gewinnermittlung seines Wirtschaftsjahres — und
    die Steuerwerte seiner Kalenderjahre."""
    url, fabrik = db
    pfad = _konfig(tmp_path, "abschluss:\n  gewinnermittlung: euer\n")
    with fabrik() as s:
        s.add(
            AbschlussRow(
                jahr=2025,
                gesperrt=True,
                gewinnermittlung="euer",
                ergebnis=Decimal("0"),
                abgeschlossen_am=datetime(2026, 3, 1),
                von="erika",
            )
        )
        s.commit()
    with pytest.raises(GesperrtError) as fehler:
        _setze(db, pfad, "abschluss.gewinnermittlung", "bilanz")
    assert (fehler.value.feld, fehler.value.zeitraum) == (
        "abschluss.gewinnermittlung",
        "2025",
    )
    assert "Jahresabschluss 2025 (gesperrt)" in str(fehler.value)
    ergebnis = _setze(db, pfad, "abschluss.gewinnermittlung", "bilanz", ab=2026)
    assert ergebnis.versionen == {"abschluss": 1}
    with pytest.raises(GesperrtError, match="elster.voranmeldungszeitraum.*2025"):
        _setze(db, pfad, "elster.voranmeldungszeitraum", "quartal")


def test_ganzer_abschnitt_unterliegt_derselben_sperre(db, tmp_path):
    """Auch ``setze_abschnitt`` (``--datei``) läuft durch die Sperre."""
    url, fabrik = db
    pfad = _konfig(tmp_path, "elster:\n  voranmeldungszeitraum: monat\n")
    _uebermittelt(fabrik, "2026-Q1")
    with (
        mit_quelle(DatenbankQuelle(url)),
        fabrik() as s,
        pytest.raises(GesperrtError, match="UStVA 2026-Q1 übermittelt"),
    ):
        setze_abschnitt(s, pfad, "elster", {"voranmeldungszeitraum": "quartal"}, **KW)


# ---------------------------------------------------------------------------
# Feldname statt Datei-Schlüssel (Prüfung P4b sicher-2)
# ---------------------------------------------------------------------------

MANDANT_OHNE_OSS = (
    "mandant:\n  name: Muster GmbH\n  anschrift: {strasse: W 1, plz: '1', ort: O}\n"
    "  ust_id: DE123456789\n  email: r@m.example\n"
    "  kontakt: {name: E, telefon: '1', email: e@m.example}\n"
    "  bank: {iban: DE89370400440532013000}\n"
)


def _festgeschrieben(fabrik, monat: str = "2026-08") -> None:
    with fabrik() as s:
        schliesse(s, monat, "erika", trotzdem=True)
        s.commit()


def _oss(url, pfad, tag=date(2026, 8, 15)) -> tuple[bool, bool]:
    from accounti.elster.konfiguration import lade_oss
    from accounti.konfiguration import lade_firma

    with mit_quelle(DatenbankQuelle(url)):
        return lade_firma(pfad).oss_am(tag), lade_oss(pfad, tag)


@pytest.mark.parametrize(
    "datei",
    [MANDANT_OHNE_OSS, MANDANT_OHNE_OSS + "  oss: false\n"],
    ids=["ohne_oss", "oss_false"],
)
def test_oss_unter_dem_feldnamen_nicht_schreibbar(db, tmp_path, datei):
    """Prüfung P4b sicher-2: Monat 2026-08 ist festgeschrieben. ``oss_roh`` (der
    Feldname, den das Modell mit ``populate_by_name`` auch annimmt) umginge unter
    ``setzen`` und ``setzen ABSCHNITT --datei`` die Sperre — abgewiesen mit dem
    Datei-Schlüssel in der Meldung, es entsteht keine Version, OSS bleibt aus."""
    import yaml

    from accounti.einstellungen.fehler import ValidierungError

    url, fabrik = db
    pfad = _konfig(tmp_path, datei)
    _festgeschrieben(fabrik)
    with pytest.raises(ValidierungError) as fehler:
        _setze(db, pfad, "mandant.oss_roh", True)
    assert [f.feld for f in fehler.value.fehler] == ["mandant.oss_roh"]
    assert "mandant.oss" in fehler.value.fehler[0].text
    daten = yaml.safe_load(datei)["mandant"]
    daten.pop("oss", None)
    daten["oss_roh"] = True
    with (
        mit_quelle(DatenbankQuelle(url)),
        fabrik() as s,
        pytest.raises(ValidierungError, match=r"mandant\.oss_roh.*mandant\.oss"),
    ):
        setze_abschnitt(s, pfad, "mandant", daten, **KW)
    assert _versionen(fabrik) == []
    assert _oss(url, pfad) == (False, False)
    with pytest.raises(GesperrtError, match="2026-Q3"):  # Gegenprobe: der Alias
        _setze(db, pfad, "mandant.oss", True)


@pytest.mark.parametrize(
    ("zusatz", "oss", "hinweis"),
    [
        ("  oss_roh: true\n", True, "als mandant.oss übernommen"),
        ("  oss: false\n  oss_roh: true\n", False, "es gilt mandant.oss"),
    ],
    ids=["nur_feldname", "beide"],
)
def test_feldname_der_datei_beim_uebernehmen_unter_dem_alias(
    db, tmp_path, zusatz, oss, hinweis
):
    """Die Datei liest das Modell auch unter dem Feldnamen — beim Übernehmen steht
    der Wert danach unter dem Datei-Schlüssel (mit Hinweis), die Wirkung bleibt
    gleich, also auch bei festgeschriebenem Monat keine Sperre. Stehen beide da,
    gilt der Alias, der Feldname fällt mit Hinweis weg."""
    from accounti.einstellungen.dienst import uebernehme_aus_datei

    url, fabrik = db
    _festgeschrieben(fabrik)
    pfad = _konfig(tmp_path, MANDANT_OHNE_OSS + zusatz)
    assert _oss(url, pfad) == (oss, oss)
    with mit_quelle(DatenbankQuelle(url)), fabrik() as s:
        ergebnis = uebernehme_aus_datei(
            s,
            pfad,
            ["mandant"],
            person="erika",
            grund="Ausgangsstand",
            bestaetigung=KW["bestaetigung"],
            berechtigte=KW["berechtigte"],
        )
        s.commit()
    assert any(
        h.startswith("mandant.oss_roh: Feldname") and hinweis in h
        for h in ergebnis.hinweise
    ), ergebnis.hinweise
    (version,) = _versionen(fabrik)
    assert "oss_roh" not in version.daten and version.daten["oss"] is oss
    assert _oss(url, pfad) == (oss, oss)


def test_feldname_einer_alten_version_zaehlt_fuer_die_sperre(db, tmp_path):
    """Eine Version mit ``oss_roh`` (an accounti vorbei bzw. vor dieser Prüfung
    geschrieben) wirkt wie ``oss`` — ``oss: false`` darüber ändert das gesperrte
    Quartal und wird abgewiesen; ein anderes Feld setzen bringt den Wert unter den
    Datei-Schlüssel, ohne die Wirkung zu ändern."""
    import yaml

    from accounti.db.repo_einstellungen import fuege_version_an

    url, fabrik = db
    pfad = _konfig(tmp_path, MANDANT_OHNE_OSS + "  oss: false\n")
    daten = yaml.safe_load(MANDANT_OHNE_OSS)["mandant"] | {"oss_roh": True}
    with fabrik() as s:
        fuege_version_an(s, "mandant", daten, person="x", grund="roh", quelle="cli")
        s.commit()
    _festgeschrieben(fabrik)
    assert _oss(url, pfad) == (True, True)
    with pytest.raises(GesperrtError, match="2026-Q3"):
        _setze(db, pfad, "mandant.oss", False)
    ergebnis = _setze(db, pfad, "mandant.email", "neu@m.example")
    assert any("mandant.oss_roh" in h for h in ergebnis.hinweise)
    neu = _versionen(fabrik)[-1].daten
    assert "oss_roh" not in neu and neu["oss"] is True
    assert _oss(url, pfad) == (True, True)


# ---------------------------------------------------------------------------
# Fail-closed bei ungültigem Stand (Prüfung P4b fach-1): Scheitert ein Lader auf
# einer Seite, vergleicht die Sperre die Rohwerte des Felds; lassen die sich nicht
# deuten, ist die Änderung gesperrt („nicht prüfbar“)
# ---------------------------------------------------------------------------


def _acht_monate(fabrik) -> None:
    for monat in range(1, 9):
        _uebermittelt(fabrik, f"2026-{monat:02d}")


def _abschluss_2025(fabrik) -> None:
    with fabrik() as s:
        s.add(
            AbschlussRow(
                jahr=2025,
                gesperrt=True,
                gewinnermittlung="euer",
                ergebnis=Decimal("0"),
                abgeschlossen_am=datetime(2026, 3, 1),
                von="erika",
            )
        )
        s.commit()


def test_reparatur_des_alten_stands_umgeht_die_sperre_nicht(db, tmp_path):
    """Der alte Stand ist ungültig (``bundesland: XX``, etwa nach einem Update, das
    strenger prüft): ``lade_elster`` scheitert vorher, nicht nachher. Repariert die
    Änderung ihn und wechselt zugleich den Voranmeldungszeitraum, bleibt 2026
    gesperrt — die reine Reparatur geht."""
    url, fabrik = db
    pfad = _konfig(
        tmp_path, "elster:\n  voranmeldungszeitraum: monat\n  bundesland: XX\n"
    )
    _acht_monate(fabrik)
    with (
        mit_quelle(DatenbankQuelle(url)),
        fabrik() as s,
        pytest.raises(GesperrtError) as fehler,
    ):
        setze_abschnitt(
            s,
            pfad,
            "elster",
            {"voranmeldungszeitraum": "quartal", "bundesland": "BE"},
            **KW,
        )
    assert (fehler.value.feld, fehler.value.zeitraum) == (
        "elster.voranmeldungszeitraum",
        "2026",
    )
    assert "UStVA 2026-01 bis 2026-08 übermittelt" in fehler.value.grund
    assert "nicht prüfbar" not in fehler.value.grund  # verglichen: der Rohwert
    assert _versionen(fabrik) == []
    with mit_quelle(DatenbankQuelle(url)), fabrik() as s:
        ergebnis = setze_abschnitt(
            s,
            pfad,
            "elster",
            {"voranmeldungszeitraum": "monat", "bundesland": "BE"},
            **KW,
        )
        s.commit()
    assert ergebnis.versionen == {"elster": 1}


NACHBARN_KAPUTT = {
    "integrationen": "integrationen:\n  oss_erloes_konten: '8400'\n",
    "buchhaltung": "buchhaltung:\n  kreditoren_von: 1000000000\n",
}


@pytest.mark.parametrize("nachbar", sorted(NACHBARN_KAPUTT))
def test_kaputter_nachbarabschnitt_hebt_die_sperre_nicht_auf(db, tmp_path, nachbar):
    """``lade_elster`` liest auch ``integrationen`` und ``buchhaltung``: Ist einer
    davon in der Datei ungültig, scheitert der Lader vorher und nachher — die Sperre
    vergleicht dann den Rohwert. Ab 2027 bleibt frei."""
    url, fabrik = db
    pfad = _konfig(
        tmp_path,
        "elster:\n  voranmeldungszeitraum: monat\n" + NACHBARN_KAPUTT[nachbar],
    )
    _acht_monate(fabrik)
    with pytest.raises(GesperrtError) as fehler:
        _setze(db, pfad, "elster.voranmeldungszeitraum", "quartal")
    assert (fehler.value.feld, fehler.value.zeitraum) == (
        "elster.voranmeldungszeitraum",
        "2026",
    )
    assert "nicht prüfbar" not in fehler.value.grund
    assert _versionen(fabrik) == []
    ergebnis = _setze(db, pfad, "elster.voranmeldungszeitraum", "quartal", ab=2027)
    assert ergebnis.versionen == {"elster": 1}


@pytest.mark.parametrize("nachbar", sorted(NACHBARN_KAPUTT))
def test_gewinnermittlung_bei_kaputtem_nachbarabschnitt(db, tmp_path, nachbar):
    """``lade_abschluss`` liest ``buchhaltung`` und ``integrationen`` mit."""
    url, fabrik = db
    pfad = _konfig(
        tmp_path, "abschluss:\n  gewinnermittlung: euer\n" + NACHBARN_KAPUTT[nachbar]
    )
    _abschluss_2025(fabrik)
    with pytest.raises(GesperrtError) as fehler:
        _setze(db, pfad, "abschluss.gewinnermittlung", "bilanz")
    assert (fehler.value.feld, fehler.value.zeitraum) == (
        "abschluss.gewinnermittlung",
        "2025",
    )
    assert "nicht prüfbar" not in fehler.value.grund
    ergebnis = _setze(db, pfad, "abschluss.gewinnermittlung", "bilanz", ab=2026)
    assert ergebnis.versionen == {"abschluss": 1}


def test_platzhalter_ohne_variable_hebt_die_sperre_nicht_auf(db, tmp_path, monkeypatch):
    """Ein ``${…}`` ohne Umgebungsvariable in einem geprüften Feld (``hersteller_id``)
    lässt ``lade_elster`` im Prüfmodus scheitern — gesperrt bleibt es trotzdem."""
    monkeypatch.delenv("ACCOUNTI_PROBE_HERSTELLER", raising=False)
    url, fabrik = db
    pfad = _konfig(
        tmp_path,
        "elster:\n  voranmeldungszeitraum: monat\n"
        "  hersteller_id: ${ACCOUNTI_PROBE_HERSTELLER}\n",
    )
    _acht_monate(fabrik)
    with pytest.raises(GesperrtError, match="2026"):
        _setze(db, pfad, "elster.voranmeldungszeitraum", "quartal")
    assert _versionen(fabrik) == []


def test_kontenrahmen_nach_buchung_bei_reparatur_gesperrt(db, tmp_path):
    """``buchhaltung`` ist ungültig (zehnstelliger Kreditor), eine Buchung da: Ein
    ganzer Abschnitt, der repariert und den Kontenrahmen wechselt, ist gesperrt."""
    url, fabrik = db
    pfad = _konfig(
        tmp_path, "buchhaltung:\n  kontenrahmen: SKR03\n  kreditoren_von: 1000000000\n"
    )
    anlegen(fabrik, buchung())
    with (
        mit_quelle(DatenbankQuelle(url)),
        fabrik() as s,
        pytest.raises(GesperrtError, match="es gibt schon Buchungen") as fehler,
    ):
        setze_abschnitt(s, pfad, "buchhaltung", {"kontenrahmen": "SKR04"}, **KW)
    assert fehler.value.feld == "buchhaltung.kontenrahmen"
    assert "nicht prüfbar" not in fehler.value.grund
    with mit_quelle(DatenbankQuelle(url)), fabrik() as s:
        ergebnis = setze_abschnitt(
            s, pfad, "buchhaltung", {"kontenrahmen": "SKR03"}, **KW
        )
        s.commit()
    assert ergebnis.versionen == {"buchhaltung": 1}


def test_unlesbarer_eigener_wert_ist_nicht_pruefbar(db, tmp_path):
    """Lässt sich auch der Rohwert nicht deuten (``monatlich``), ist eine Änderung
    für einen gesperrten Zeitraum nicht prüfbar — gesperrt, mit Hinweis darauf.
    Bleibt der Rohwert gleich, ändert sich nichts."""
    url, fabrik = db
    pfad = _konfig(tmp_path, "elster:\n  voranmeldungszeitraum: monatlich\n")
    _acht_monate(fabrik)
    with pytest.raises(GesperrtError) as fehler:
        _setze(db, pfad, "elster.voranmeldungszeitraum", "quartal")
    assert (fehler.value.feld, fehler.value.zeitraum) == (
        "elster.voranmeldungszeitraum",
        "2026",
    )
    assert "nicht prüfbar" in fehler.value.grund
    assert "monatlich" not in str(fehler.value)  # keine Werte in der Meldung
    with mit_quelle(DatenbankQuelle(url)), fabrik() as s:
        gleich = {"voranmeldungszeitraum": "monatlich", "bundesland": "BE"}
        assert pruefe_sperren(s, pfad, {}, {"elster": gleich}) == []


def test_unlesbarer_wirtschaftsjahr_beginn_sperrt_jedes_moegliche_wj(db, tmp_path):
    """Ist ``datev.wirtschaftsjahr_beginn`` nicht lesbar, gilt nicht still das
    Kalenderjahr: Das Wirtschaftsjahr 2025 kann ab Februar 2024 laufen, also ist auch
    2024 gesperrt."""
    url, fabrik = db
    pfad = _konfig(
        tmp_path,
        "elster:\n  voranmeldungszeitraum: monat\n"
        "datev:\n  wirtschaftsjahr_beginn: '13-01'\n",
    )
    _abschluss_2025(fabrik)
    nur_2024 = {"voranmeldungszeitraum": {2024: "quartal", 2025: "monat"}}
    with mit_quelle(DatenbankQuelle(url)), fabrik() as s:
        gesperrt = pruefe_sperren(s, pfad, {}, {"elster": nur_2024})
    assert [(g.feld, g.zeitraum) for g in gesperrt] == [
        ("elster.voranmeldungszeitraum", "2024")
    ]
    assert "Jahresabschluss 2025" in gesperrt[0].grund


def test_rohwert_unter_dem_feldnamen_zaehlt(db, tmp_path):
    """Der Rohleser liest wie das Modell, auch den Feldnamen (sicher-2): Steht in der
    Datei ``voranmeldungszeitraum_roh: quartal`` und ist ``integrationen`` kaputt,
    wechselt ``monat`` 2026 — gesperrt, nicht still der Standard verglichen."""
    url, fabrik = db
    pfad = _konfig(
        tmp_path,
        "elster:\n  voranmeldungszeitraum_roh: quartal\n"
        + NACHBARN_KAPUTT["integrationen"],
    )
    _acht_monate(fabrik)
    with pytest.raises(GesperrtError) as fehler:
        _setze(db, pfad, "elster.voranmeldungszeitraum", "monat")
    assert (fehler.value.feld, fehler.value.zeitraum) == (
        "elster.voranmeldungszeitraum",
        "2026",
    )
    assert _versionen(fabrik) == []


# ---------------------------------------------------------------------------
# Freigaben sperren auch das Quartal (A46, Prüfung P4b fach-4)
# ---------------------------------------------------------------------------


def _freigegeben(fabrik, zeitraum: str, art=Meldeart.USTVA) -> None:
    with fabrik() as s:
        speichere_freigabe(
            s,
            Freigabe(
                art=art,
                zeitraum=zeitraum,
                inhalt_hash=zeitraum.ljust(64, "a"),
                werte="{}",
                freigegeben_von="chef",
            ),
        )
        s.commit()


@pytest.mark.parametrize(
    ("freigabe", "quartal"),
    [("2026-07", "2026-Q3"), ("2026-Q2", "2026-Q2")],
    ids=["monat", "quartal"],
)
def test_oss_quartal_mit_nur_freigegebener_ustva(db, tmp_path, freigabe, quartal):
    """A46 sperrt einen Zeitraum „mit freigegebener oder übermittelter Meldung“: Eine
    freigegebene, noch nicht übermittelte USt-VA sperrt ``mandant.oss`` für ihr
    Quartal wie eine Übermittlung — die anderen Quartale bleiben frei."""
    url, fabrik = db
    pfad = _konfig(tmp_path, MANDANT_OHNE_OSS + "  oss: false\n")
    _freigegeben(fabrik, freigabe)
    with pytest.raises(GesperrtError) as fehler:
        _setze(db, pfad, "mandant.oss", True)
    assert (fehler.value.feld, fehler.value.zeitraum) == ("mandant.oss", quartal)
    assert f"UStVA {freigabe} freigegeben" in fehler.value.grund
    assert _versionen(fabrik) == []
    ergebnis = _setze(db, pfad, "mandant.oss", True, ab="2026-Q4")
    assert ergebnis.versionen == {"mandant": 1}


def test_dauerfrist_freigabe_sperrt_kein_quartal(db, tmp_path):
    """Eine Freigabe für ein ganzes Jahr (Dauerfrist) sperrt das Jahr, kein Quartal —
    wie die Übermittlung."""
    url, fabrik = db
    pfad = _konfig(tmp_path, MANDANT_OHNE_OSS + "  oss: false\n")
    _freigegeben(fabrik, "2026", art=Meldeart.DAUERFRIST)
    ergebnis = _setze(db, pfad, "mandant.oss", True)
    assert ergebnis.versionen == {"mandant": 1}
