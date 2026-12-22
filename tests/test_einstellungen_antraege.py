"""Bestätigungsstufen und Anträge im Dienst (Baustein 10c P4b, Schritt 9; Spec E6,
A39, A59, A125; Plan D11, D12, D13, N7, N8, N14; AK30 Fachkern).

K2 braucht eine Bestätigung (Einmalcode bzw. ab P5 Verwaltungsmodus). Eine Lockerung
bei aktiver Kontrolle (K3) wird mit der ganzen Änderung ein Antrag — erst die
Bestätigung durch eine zweite Person mit dem Recht der Kontrolle und eigenem Code
schreibt die Versionen. Ohne Benutzer zählt der Anmeldename über die UID (D13).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
import yaml
from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from accounti.db import init_db, session_factory
from accounti.db.repo_einstellungen import (
    lade_antraege,
    lade_versionen,
    lege_antrag_an,
)
from accounti.db.repo_elster import speichere_uebermittlung
from accounti.einstellungen import dienst, stufen
from accounti.einstellungen.dienst import (
    Aenderung,
    Bestaetigung,
    bestaetige_antrag,
    lehne_antrag_ab,
    recht_zum_ablehnen,
    setze_abschnitt,
    setze_feld,
    speichere,
    uebernehme_aus_datei,
    verfalle_antraege,
)
from accounti.einstellungen.fehler import (
    AntragError,
    AntragVerfallenError,
    BestaetigungNoetig,
    Einstellungsfehler,
    FestgelegtError,
    GesperrtError,
    ValidierungError,
)
from accounti.einstellungen.leser import DatenbankQuelle, mit_quelle
from accounti.models.auth import Recht
from accounti.models.elster import Meldeart, Modus, Uebermittlung
from accounti.pruefung.journal import lade_journal, pruefe_journal
from accounti.zahlung.konfiguration import lade_zahlung
from tests.pg_hilfe import mit_postgresql
from tests.test_einstellungen_dienst import MANDANT

ZAHLUNG = """zahlung:
  vier_augen: true
  freigeber: [anna, bert]
  hoechstbetrag: 1000
"""
ELSTER = "elster:\n  voranmeldungszeitraum: monat\n"
MANDANT_DATEN = yaml.safe_load(MANDANT)["mandant"]
JETZT = datetime(2026, 11, 4, 10, 0, 0)

ANNA = Bestaetigung(
    k2=True, verfahren="einmalcode", rechte=frozenset({Recht.VERWALTEN})
)
BERT = Bestaetigung(
    k2=True, verfahren="einmalcode", rechte=frozenset({Recht.ZAHLUNG_FREIGEBEN})
)
SITZUNG = Bestaetigung(k2=False, verfahren="sitzung")
OHNE = Bestaetigung(k2=True, verfahren="ohne_benutzer")


def mit_benutzern(recht: Recht) -> int | None:
    return 2


def ohne_benutzer(recht: Recht) -> int | None:
    return None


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

    def antraege(self) -> list:
        with self.fabrik() as s:
            return lade_antraege(s)

    def journal(self, vorgang: str) -> list:
        with self.fabrik() as s:
            return lade_journal(s, vorgang=vorgang)


@pytest.fixture
def u(tmp_path) -> Umgebung:
    url = f"sqlite:///{tmp_path / 'a.db'}"
    engine, fabrik = session_factory(url)
    init_db(engine)
    yield Umgebung(url, fabrik, tmp_path)
    engine.dispose()


def setze(
    u: Umgebung,
    pfad: Path,
    ziel: str,
    wert,
    *,
    person: str = "anna",
    bestaetigung: Bestaetigung = ANNA,
    berechtigte=mit_benutzern,
    jetzt: datetime | None = JETZT,
    grund: str = "Probe",
):
    with mit_quelle(DatenbankQuelle(u.url)), u.fabrik() as s:
        ergebnis = setze_feld(
            s,
            pfad,
            ziel,
            wert,
            person=person,
            grund=grund,
            quelle="cli",
            bestaetigung=bestaetigung,
            berechtigte=berechtigte,
            jetzt=jetzt,
        )
        s.commit()
    return ergebnis


def abschnitt(
    u: Umgebung,
    pfad: Path,
    name: str,
    daten: dict,
    *,
    bestaetigung: Bestaetigung = ANNA,
):
    with mit_quelle(DatenbankQuelle(u.url)), u.fabrik() as s:
        ergebnis = setze_abschnitt(
            s,
            pfad,
            name,
            daten,
            person="anna",
            grund="Probe",
            quelle="cli",
            bestaetigung=bestaetigung,
            berechtigte=mit_benutzern,
            jetzt=JETZT,
        )
        s.commit()
    return ergebnis


def bestaetige(
    u: Umgebung,
    pfad: Path,
    nr: int,
    *,
    person: str = "bert",
    bestaetigung: Bestaetigung = BERT,
    berechtigte=mit_benutzern,
    jetzt: datetime | None = JETZT,
    inhalt_hash: str | None = None,
):
    with mit_quelle(DatenbankQuelle(u.url)), u.fabrik() as s:
        try:
            ergebnis = bestaetige_antrag(
                s,
                pfad,
                nr,
                person=person,
                bestaetigung=bestaetigung,
                berechtigte=berechtigte,
                inhalt_hash=inhalt_hash,
                jetzt=jetzt,
            )
        except AntragVerfallenError:
            s.commit()  # der neue Status bleibt
            raise
        s.commit()
    return ergebnis


def lehne_ab(
    u: Umgebung,
    nr: int,
    *,
    person: str,
    bestaetigung: Bestaetigung,
    grund: str = "nicht nötig",
):
    with u.fabrik() as s:
        antrag = lehne_antrag_ab(
            s,
            nr,
            person=person,
            grund=grund,
            bestaetigung=bestaetigung,
            berechtigte=mit_benutzern,
            jetzt=JETZT,
        )
        s.commit()
    return antrag


def zahlung(u: Umgebung, pfad: Path):
    with mit_quelle(DatenbankQuelle(u.url)):
        return lade_zahlung(pfad)


def antrag_zur_lockerung(u: Umgebung) -> tuple[Path, int]:
    pfad = u.konfig(MANDANT + ZAHLUNG)
    ergebnis = setze(u, pfad, "zahlung.vier_augen", False)
    assert ergebnis.antrag is not None
    return pfad, ergebnis.antrag


# ---------------------------------------------------------------------------
# K2
# ---------------------------------------------------------------------------


def test_k2_ohne_bestaetigung_scheitert(u):
    pfad = u.konfig(MANDANT)
    with pytest.raises(BestaetigungNoetig) as fehler:
        setze(u, pfad, "mandant.ust_id", "DE987654321", bestaetigung=SITZUNG)
    assert fehler.value.stufe == "K2"
    assert fehler.value.felder == ["mandant.ust_id"]
    assert "DE987654321" not in str(fehler.value)
    assert u.versionen() == []
    # K1 geht ohne Bestätigung, K2 mit
    assert setze(
        u, pfad, "mandant.rechnung.zahlungsziel_tage", 21, bestaetigung=SITZUNG
    ).versionen == {"mandant": 1}
    assert setze(u, pfad, "mandant.ust_id", "DE987654321").versionen == {"mandant": 2}


def test_gueltig_ungueltig_wechsel_ist_k2(u):
    """Prüfung P4b sicher-4: Ist der Abschnitt vorher gültig und danach nicht (oder
    umgekehrt), vergleichen die Stufen nicht Gleiches mit Gleichem — fail-closed K2,
    auch wenn sich nur K1-Felder ändern. Sonst ginge ein K2-Feld über einen
    unvollständigen Zwischenstand in zwei Schritten ohne Code durch."""
    pfad = u.konfig(MANDANT)
    ohne_email = {k: v for k, v in MANDANT_DATEN.items() if k != "email"}
    ohne_email["rechnung"] = {"zahlungsziel_tage": 21}
    with pytest.raises(BestaetigungNoetig) as fehler:  # gültig → unvollständig
        abschnitt(u, pfad, "mandant", ohne_email, bestaetigung=SITZUNG)
    assert fehler.value.stufe == "K2" and fehler.value.felder == ["mandant"]
    assert u.versionen() == []
    assert abschnitt(u, pfad, "mandant", ohne_email).versionen == {"mandant": 1}
    with pytest.raises(BestaetigungNoetig):  # unvollständig → gültig
        setze(u, pfad, "mandant.email", "neu@muster.example", bestaetigung=SITZUNG)
    assert len(u.versionen()) == 1
    # unvollständig → unvollständig: beide Seiten roh, K1 bleibt ohne Code
    assert setze(
        u, pfad, "mandant.rechnung.zahlungsziel_tage", 30, bestaetigung=SITZUNG
    ).versionen == {"mandant": 2}


def test_oss_unter_dem_feldnamen_in_zwei_schritten_ohne_code(u):
    """Prüfung P4b sicher-4, Szenario des Prüfberichts: Eine Sitzung ohne Code
    (``k2=False``, ab P5) wollte OSS über ``oss_roh`` und einen unvollständigen
    Zwischenstand ohne Code einschalten. Schritt 1 scheitert schon — der Feldname
    wird abgewiesen (auch mit Code), ohne ihn braucht der Wechsel gültig →
    unvollständig den Code; OSS bleibt aus."""
    from accounti.konfiguration import lade_firma

    pfad = u.konfig(MANDANT)
    schritt_1 = {k: v for k, v in MANDANT_DATEN.items() if k != "email"}
    with pytest.raises(ValidierungError, match="heißt es mandant.oss"):
        abschnitt(u, pfad, "mandant", schritt_1 | {"oss_roh": True})
    with pytest.raises((ValidierungError, BestaetigungNoetig)):
        abschnitt(
            u, pfad, "mandant", schritt_1 | {"oss_roh": True}, bestaetigung=SITZUNG
        )
    with pytest.raises(BestaetigungNoetig):
        abschnitt(u, pfad, "mandant", schritt_1 | {"oss": True}, bestaetigung=SITZUNG)
    assert u.versionen() == []
    with mit_quelle(DatenbankQuelle(u.url)):
        assert lade_firma(pfad).oss_am(date(2026, 12, 1)) is False


def test_bestaetigung_muss_zusammenpassen():
    """``k2`` folgt aus dem Verfahren: nur die Sitzung ohne Code ist ohne K2."""
    with pytest.raises(ValueError, match="k2"):
        Bestaetigung(k2=True, verfahren="sitzung")
    with pytest.raises(ValueError, match="k2"):
        Bestaetigung(k2=False, verfahren="einmalcode")
    with pytest.raises(ValueError, match="verfahren"):
        Bestaetigung(k2=True, verfahren="irgendwie")  # type: ignore[arg-type]


def test_ohne_benutzer_nur_wenn_keine_eingerichtet_sind(u):
    """fail-closed: „ohne Benutzer“ bei eingerichteten Benutzern ist ein Fehler, keine
    Bestätigung."""
    pfad = u.konfig(MANDANT)
    with pytest.raises(Einstellungsfehler, match="Benutzer"):
        setze(u, pfad, "mandant.ust_id", "DE987654321", bestaetigung=OHNE)
    assert u.versionen() == []
    assert setze(
        u,
        pfad,
        "mandant.ust_id",
        "DE987654321",
        bestaetigung=OHNE,
        berechtigte=ohne_benutzer,
    ).versionen == {"mandant": 1}


def test_quelle_antrag_nur_ueber_die_bestaetigung(u):
    pfad = u.konfig(MANDANT)
    with (
        mit_quelle(DatenbankQuelle(u.url)),
        u.fabrik() as s,
        pytest.raises(Einstellungsfehler, match="antrag"),
    ):
        speichere(
            s,
            pfad,
            [Aenderung("mandant", {"name": "X"}, 0)],
            person="anna",
            grund="Probe",
            quelle="antrag",
            bestaetigung=ANNA,
            berechtigte=mit_benutzern,
        )


# ---------------------------------------------------------------------------
# K3: Antrag statt Version
# ---------------------------------------------------------------------------


def test_zahlung_vier_augen_aus_wird_antrag(u):
    """AK30 (Fachkern): keine Version, ein offener Antrag; das Vier-Augen-Prinzip
    gilt weiter."""
    pfad = u.konfig(MANDANT + ZAHLUNG)
    ergebnis = setze(u, pfad, "zahlung.vier_augen", False)
    assert ergebnis.versionen == {} and ergebnis.antrag is not None
    assert u.versionen() == []
    (antrag,) = u.antraege()
    assert antrag.id == ergebnis.antrag and antrag.status == "offen"
    assert antrag.antragsteller == "anna" and antrag.grund == "Probe"
    assert (antrag.kontrolle, antrag.recht) == (
        "zahlung.vier_augen",
        "zahlung_freigeben",
    )
    assert antrag.felder == ["zahlung.vier_augen"]
    assert antrag.erstellt_am == JETZT
    assert antrag.gueltig_bis == JETZT + timedelta(days=7)
    ((abschnitt, basis, daten),) = [
        (a["abschnitt"], a["basis"], a["daten"]) for a in antrag.aenderungen
    ]
    assert (abschnitt, basis) == ("zahlung", 0)
    assert daten["vier_augen"] is False and daten["freigeber"] == ["anna", "bert"]
    kanonisch = json.dumps(
        antrag.aenderungen, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    )
    assert antrag.inhalt_hash == hashlib.sha256(kanonisch.encode()).hexdigest()
    assert zahlung(u, pfad).vier_augen is True
    assert any("Antrag" in h for h in ergebnis.hinweise)


def test_ohne_kontrolle_keine_antraege(u):
    pfad = u.konfig(MANDANT + ZAHLUNG.replace("vier_augen: true", "vier_augen: false"))
    assert setze(u, pfad, "zahlung.hoechstbetrag", 5000).versionen == {"zahlung": 1}
    assert u.antraege() == []


def test_antrag_auch_ohne_k2_bestaetigung(u):
    """Den Antrag stellen darf auch eine Sitzung ohne Code — bestätigen nicht."""
    pfad = u.konfig(MANDANT + ZAHLUNG)
    ergebnis = setze(u, pfad, "zahlung.vier_augen", False, bestaetigung=SITZUNG)
    assert ergebnis.antrag is not None


@pytest.mark.parametrize(
    ("ziel", "wert", "antrag"),
    [
        ("zahlung.freigeber", ["anna", "bert", "carl"], True),
        ("zahlung.freigeber", [], True),  # leer = alle
        ("zahlung.freigeber", ["anna"], False),
        ("zahlung.hoechstbetrag", 5000, True),
        ("zahlung.hoechstbetrag", None, True),
        ("zahlung.hoechstbetrag", 500, False),
        ("zahlung.ersteller_darf_freigeben", True, True),
        ("zahlung.hoechstbetrag_zahlung", 200, False),
    ],
)
def test_freigeber_erweitern_hoechstbetrag_anheben_ersteller_an(u, ziel, wert, antrag):
    pfad = u.konfig(MANDANT + ZAHLUNG)
    ergebnis = setze(u, pfad, ziel, wert)
    if antrag:
        assert ergebnis.antrag is not None and ergebnis.versionen == {}
    else:
        assert ergebnis.antrag is None and ergebnis.versionen == {"zahlung": 1}


def test_ganze_aenderung_wird_ein_antrag(u):
    """D11: Ist ein Abschnitt K3, wird die ganze Änderung ein Antrag — auch der
    K1-Abschnitt wird erst mit der Bestätigung gespeichert."""
    pfad = u.konfig(MANDANT + ZAHLUNG)
    with mit_quelle(DatenbankQuelle(u.url)), u.fabrik() as s:
        ergebnis = speichere(
            s,
            pfad,
            [
                Aenderung("mandant", {**MANDANT_DATEN, "name": "Muster AG"}, 0),
                Aenderung("zahlung", {"vier_augen": False}, 0),
            ],
            person="anna",
            grund="Umbau",
            quelle="cli",
            bestaetigung=ANNA,
            berechtigte=mit_benutzern,
            jetzt=JETZT,
        )
        s.commit()
    assert ergebnis.antrag is not None and u.versionen() == []
    (antrag,) = u.antraege()
    assert [a["abschnitt"] for a in antrag.aenderungen] == ["mandant", "zahlung"]
    bestaetigt = bestaetige(u, pfad, ergebnis.antrag)
    assert bestaetigt.versionen == {"mandant": 1, "zahlung": 1}


def test_uebernahme_aus_datei_mit_lockerung_wird_antrag(u):
    """N8: Die Datenbank hat ``zahlung.vier_augen: true``, die Datei inzwischen
    ``false`` — übernehmen ist dann ein Antrag, keine Version."""
    pfad = u.konfig(MANDANT + ZAHLUNG)
    with mit_quelle(DatenbankQuelle(u.url)), u.fabrik() as s:
        uebernehme_aus_datei(
            s,
            pfad,
            ["zahlung"],
            person="anna",
            grund="Ausgangsstand",
            bestaetigung=ANNA,
            berechtigte=mit_benutzern,
        )
        s.commit()
    assert [v.version for v in u.versionen("zahlung")] == [1]
    pfad = u.konfig(MANDANT + ZAHLUNG.replace("vier_augen: true", "vier_augen: false"))
    with mit_quelle(DatenbankQuelle(u.url)), u.fabrik() as s:
        ergebnis = uebernehme_aus_datei(
            s,
            pfad,
            ["zahlung"],
            person="anna",
            grund="Datei",
            bestaetigung=ANNA,
            berechtigte=mit_benutzern,
        )
        s.commit()
    assert ergebnis.antrag is not None and ergebnis.versionen == {}
    assert [v.version for v in u.versionen("zahlung")] == [1]
    assert zahlung(u, pfad).vier_augen is True


def test_zwei_kontrollen_in_einer_aenderung_abgewiesen(u, monkeypatch):
    """Wer bestätigt, hängt an der Kontrolle — zwei in einer Änderung sind getrennt zu
    beantragen (``elster.vier_augen`` ist hier erzwungen an)."""
    monkeypatch.setattr(stufen, "kontrolle_an", lambda feld, werte, typisiert: True)
    pfad = u.konfig(MANDANT + ZAHLUNG + "llm:\n  auto_buchen_schwelle: 0.95\n")
    with (
        mit_quelle(DatenbankQuelle(u.url)),
        u.fabrik() as s,
        pytest.raises(Einstellungsfehler, match="getrennt"),
    ):
        speichere(
            s,
            pfad,
            [
                Aenderung("zahlung", {"vier_augen": False}, 0),
                Aenderung("llm", {"auto_buchen_schwelle": 0.8}, 0),
            ],
            person="anna",
            grund="Probe",
            quelle="cli",
            bestaetigung=ANNA,
            berechtigte=mit_benutzern,
        )
    assert u.antraege() == []


# ---------------------------------------------------------------------------
# Bestätigen
# ---------------------------------------------------------------------------


def test_bestaetigung_durch_zweite_person_mit_zahlung_freigeben(u):
    pfad, nr = antrag_zur_lockerung(u)
    ergebnis = bestaetige(u, pfad, nr)
    assert ergebnis.versionen == {"zahlung": 1} and ergebnis.antrag == nr
    (version,) = u.versionen("zahlung")
    assert version.quelle == "antrag" and version.antrag_id == nr
    assert version.person == "anna" and version.grund == "Probe"
    (antrag,) = u.antraege()
    assert antrag.status == "bestaetigt" and antrag.entschieden_von == "bert"
    assert antrag.versionen == {"zahlung": 1}
    assert zahlung(u, pfad).vier_augen is False
    # ein zweites Mal geht nicht
    with pytest.raises(AntragError, match="bestaetigt"):
        bestaetige(u, pfad, nr)


def test_bestaetigter_antrag_meldet_nur_sein_feld(u):
    """Prüfung P4b verhalten-1: Die Bestätigung schreibt die erste Version von
    ``zahlung`` — gemeldet wird nur die Lockerung, nicht Freigeber und Höchstbetrag
    aus der Datei."""
    pfad, nr = antrag_zur_lockerung(u)
    ergebnis = bestaetige(u, pfad, nr)
    assert ergebnis.versionen == {"zahlung": 1}
    assert ergebnis.meldepflichtig == ["zahlung.vier_augen"]


def test_selbe_person_kann_nicht_bestaetigen(u):
    pfad, nr = antrag_zur_lockerung(u)
    eigene = Bestaetigung(
        k2=True,
        verfahren="einmalcode",
        rechte=frozenset({Recht.VERWALTEN, Recht.ZAHLUNG_FREIGEBEN}),
    )
    with pytest.raises(AntragError, match="zweite Person"):
        bestaetige(u, pfad, nr, person="anna", bestaetigung=eigene)
    assert u.versionen() == [] and u.antraege()[0].status == "offen"


@pytest.mark.parametrize(
    "bestaetigung",
    [
        Bestaetigung(k2=True, verfahren="einmalcode", rechte=frozenset()),
        Bestaetigung(
            k2=True, verfahren="einmalcode", rechte=frozenset({Recht.STEUER_FREIGEBEN})
        ),
        Bestaetigung(
            k2=True,
            verfahren="verwaltungsmodus",
            rechte=frozenset({Recht.ZAHLUNG_FREIGEBEN}),
        ),
        SITZUNG,
        OHNE,  # „ohne Benutzer“, obwohl Benutzer eingerichtet sind (fail-closed)
    ],
)
def test_bestaetigen_braucht_recht_der_kontrolle_und_eigenen_code(u, bestaetigung):
    pfad, nr = antrag_zur_lockerung(u)
    with pytest.raises(AntragError):
        bestaetige(u, pfad, nr, bestaetigung=bestaetigung)
    assert u.versionen() == [] and u.antraege()[0].status == "offen"


def test_ohne_benutzer_zaehlt_der_anmeldename(u, monkeypatch):
    """D13: Ohne Benutzer bestimmt die UID Antragsteller und Bestätiger —
    ``ACCOUNTI_BENUTZER``/``--von`` (hier ``person``) zählen nicht."""
    pfad = u.konfig(MANDANT + ZAHLUNG)
    monkeypatch.setattr(dienst, "betriebssystem_benutzer", lambda: "anna")
    ergebnis = setze(
        u,
        pfad,
        "zahlung.vier_augen",
        False,
        person="jemand",
        bestaetigung=OHNE,
        berechtigte=ohne_benutzer,
    )
    (antrag,) = u.antraege()
    assert antrag.antragsteller == "anna"
    (eintrag,) = u.journal("einstellung_beantragt")
    assert eintrag.person == "anna"
    with pytest.raises(AntragError, match="zweite Person"):
        bestaetige(
            u,
            pfad,
            ergebnis.antrag,
            person="bert",
            bestaetigung=OHNE,
            berechtigte=ohne_benutzer,
        )
    monkeypatch.setattr(dienst, "betriebssystem_benutzer", lambda: "bert")
    bestaetige(
        u,
        pfad,
        ergebnis.antrag,
        person="jemand",
        bestaetigung=OHNE,
        berechtigte=ohne_benutzer,
    )
    (antrag,) = u.antraege()
    assert antrag.status == "bestaetigt" and antrag.entschieden_von == "bert"


def _ohne_antragsschutz(u: Umgebung) -> None:
    """Wer die Datenbank selbst besitzt, kann die Trigger entfernen (Plan,
    Sicherheit) — dann bleibt der Inhalts-Hash."""
    with u.fabrik() as s:
        for (name,) in s.execute(
            text(
                "SELECT name FROM sqlite_master WHERE type = 'trigger' "
                "AND tbl_name = 'einstellungsantraege'"
            )
        ).all():
            s.execute(text(f'DROP TRIGGER "{name}"'))
        s.commit()


def test_antrag_inhalt_geaendert_wird_abgewiesen(u):
    """N14: Ein an der ORM-Sperre (und an den Triggern) vorbei geänderter Inhalt passt
    nicht mehr zu ``inhalt_hash``; ebenso nicht der Hash, den die bestätigende Person
    gesehen hat."""
    pfad, nr = antrag_zur_lockerung(u)
    (antrag,) = u.antraege()
    with pytest.raises(AntragError, match="angezeigt"):
        bestaetige(u, pfad, nr, inhalt_hash="0" * 64)
    _ohne_antragsschutz(u)
    geaendert = json.dumps(
        [{**antrag.aenderungen[0], "daten": {"vier_augen": False, "freigeber": []}}]
    )
    with u.fabrik() as s:
        s.execute(
            text("UPDATE einstellungsantraege SET aenderungen = :a WHERE id = :i"),
            {"a": geaendert, "i": nr},
        )
        s.commit()
    with pytest.raises(AntragError, match="an accounti vorbei"):
        bestaetige(u, pfad, nr, inhalt_hash=antrag.inhalt_hash)
    assert u.versionen() == []


def test_angezeigter_hash_bestaetigt(u):
    pfad, nr = antrag_zur_lockerung(u)
    (antrag,) = u.antraege()
    ergebnis = bestaetige(u, pfad, nr, inhalt_hash=antrag.inhalt_hash)
    assert ergebnis.versionen == {"zahlung": 1}


def test_antrag_laeuft_nach_7_tagen_ab(u):
    pfad, nr = antrag_zur_lockerung(u)
    with pytest.raises(AntragVerfallenError, match="abgelaufen") as fehler:
        bestaetige(u, pfad, nr, jetzt=JETZT + timedelta(days=7, seconds=1))
    assert fehler.value.status == "abgelaufen"
    (antrag,) = u.antraege()
    assert antrag.status == "abgelaufen" and u.versionen() == []
    (eintrag,) = u.journal("einstellungsantrag_abgelaufen")
    assert eintrag.objekt_id == str(nr)
    # knapp vor dem Ablauf geht es noch
    pfad = u.konfig(MANDANT + ZAHLUNG)
    nr = setze(u, pfad, "zahlung.vier_augen", False).antrag
    assert nr is not None
    bestaetige(u, pfad, nr, jetzt=JETZT + timedelta(days=7) - timedelta(seconds=1))
    assert [v.version for v in u.versionen("zahlung")] == [1]


def test_veralteter_antrag_wird_abgewiesen(u):
    """Bestätigt wird nur gegen den Stand, auf dem der Antrag beruht."""
    pfad, nr = antrag_zur_lockerung(u)
    assert setze(u, pfad, "zahlung.vorlauf_tage", 5).versionen == {"zahlung": 1}
    with pytest.raises(AntragVerfallenError, match="veraltet") as fehler:
        bestaetige(u, pfad, nr)
    assert fehler.value.status == "veraltet"
    assert u.antraege()[0].status == "veraltet"
    assert [v.version for v in u.versionen("zahlung")] == [1]
    assert zahlung(u, pfad).vier_augen is True


def test_verfalle_antraege(u):
    pfad, alt = antrag_zur_lockerung(u)
    frisch = setze(
        u, pfad, "zahlung.hoechstbetrag", 5000, jetzt=JETZT + timedelta(days=6)
    ).antrag
    with u.fabrik() as s:
        assert verfalle_antraege(s, jetzt=JETZT + timedelta(days=8)) == [alt]
        s.commit()
    assert [a.status for a in u.antraege()] == ["abgelaufen", "offen"]
    setze(u, pfad, "zahlung.vorlauf_tage", 5)
    with u.fabrik() as s:
        assert verfalle_antraege(s, jetzt=JETZT + timedelta(days=8)) == [frisch]
        s.commit()
    assert [a.status for a in u.antraege()] == ["abgelaufen", "veraltet"]


def test_bestaetigung_prueft_sperren_erneut(u):
    """Zwischen Antrag und Bestätigung wird eine USt-VA übermittelt: Der Antrag ändert
    auch den Voranmeldungszeitraum 2026 — jetzt gesperrt, nichts geschrieben."""
    pfad = u.konfig(MANDANT + ZAHLUNG + ELSTER)
    with mit_quelle(DatenbankQuelle(u.url)), u.fabrik() as s:
        nr = speichere(
            s,
            pfad,
            [
                Aenderung("zahlung", {"vier_augen": False}, 0),
                Aenderung("elster", {"voranmeldungszeitraum": "quartal"}, 0),
            ],
            person="anna",
            grund="Probe",
            quelle="cli",
            bestaetigung=ANNA,
            berechtigte=mit_benutzern,
            jetzt=JETZT,
        ).antrag
        s.commit()
    assert nr is not None
    with u.fabrik() as s:
        speichere_uebermittlung(
            s,
            Uebermittlung(
                nr=1,
                art=Meldeart.USTVA,
                zeitraum="2026-01",
                modus=Modus.ECHT,
                weg="attrappe",
                datensatz="<x/>",
                datensatz_hash="1" * 64,
                erfolgreich=True,
                ergebnis="ok",
                pruefbericht="",
                aufbewahren_bis=date(2036, 12, 31),
                vorgaenger_hash="0" * 64,
                hash="2" * 64,
            ),
        )
        s.commit()
    with pytest.raises(GesperrtError):
        bestaetige(u, pfad, nr)
    assert u.versionen() == [] and u.antraege()[0].status == "offen"


def _uebernimm(u: Umgebung, pfad: Path, abschnitte: list[str] | None):
    with mit_quelle(DatenbankQuelle(u.url)), u.fabrik() as s:
        ergebnis = uebernehme_aus_datei(
            s,
            pfad,
            abschnitte,
            person="anna",
            grund="Stand festhalten",
            bestaetigung=ANNA,
            berechtigte=mit_benutzern,
            jetzt=JETZT,
        )
        s.commit()
    return ergebnis


def test_uebernehmen_festgelegt_erst_ohne_festlegung_und_mit_sperren(u):
    """Handbuch Kapitel 2, „Grenze — Abschnitte aus der Datei“ (Gegenprüfung der
    Behebung P4c, tests-doku-n3): ``uebernehmen --aus-datei`` hält einen festgelegten
    Abschnitt nicht fest („dort ändern“, ohne Auswahl „nicht übernommen“); nach dem
    Aufheben der Festlegung weist es einen geänderten Periodenwert eines gesperrten
    Zeitraums ab."""
    pfad = u.konfig(MANDANT + ELSTER)
    assert _uebernimm(u, pfad, ["elster"]).versionen == {"elster": 1}
    with u.fabrik() as s:
        speichere_uebermittlung(
            s,
            Uebermittlung(
                nr=1,
                art=Meldeart.USTVA,
                zeitraum="2026-01",
                modus=Modus.ECHT,
                weg="attrappe",
                datensatz="<x/>",
                datensatz_hash="1" * 64,
                erfolgreich=True,
                ergebnis="ok",
                pruefbericht="",
                aufbewahren_bis=date(2036, 12, 31),
                vorgaenger_hash="0" * 64,
                hash="2" * 64,
            ),
        )
        s.commit()
    quartal = ELSTER.replace("monat", "quartal")
    pfad = u.konfig(MANDANT + quartal + "einstellungen:\n  festgelegt: [elster]\n")
    with pytest.raises(FestgelegtError, match="dort ändern"):
        _uebernimm(u, pfad, ["elster"])
    hinweise = _uebernimm(u, pfad, None).hinweise
    assert "elster: in der Datei festgelegt — nicht übernommen" in hinweise
    pfad = u.konfig(MANDANT + quartal)  # Festlegung aufgehoben
    with pytest.raises(GesperrtError):
        _uebernimm(u, pfad, ["elster"])
    assert [v.version for v in u.versionen("elster")] == [1]


# ---------------------------------------------------------------------------
# Recht des Antrags aus der Kontrolle (Prüfung P4b sicher-3)
# ---------------------------------------------------------------------------

CARL = Bestaetigung(k2=True, verfahren="einmalcode", rechte=frozenset({Recht.BUCHEN}))
VERWALTER = Bestaetigung(
    k2=True, verfahren="einmalcode", rechte=frozenset({Recht.VERWALTEN})
)
# eine K2-Änderung (Bankverbindung), keine Lockerung
NEUE_BANK = [
    {
        "abschnitt": "mandant",
        "basis": 0,
        "daten": {**MANDANT_DATEN, "bank": {"iban": "DE02120300000000202051"}},
    }
]


def _roher_antrag(
    u: Umgebung,
    aenderungen: list,
    *,
    recht: str,
    kontrolle: str = "zahlung.vier_augen",
    felder: tuple[str, ...] = ("mandant.bank.iban",),
) -> int:
    """Ein Antrag am Dienst vorbei (Einfügen erlauben die Trigger, D10)."""
    with u.fabrik() as s:
        antrag = lege_antrag_an(
            s,
            aenderungen,
            grund="roh",
            antragsteller="eve",
            kontrolle=kontrolle,
            recht=recht,
            felder=felder,
            erstellt_am=JETZT,
            gueltig_bis=JETZT + dienst.GUELTIG,
        )
        s.commit()
    return antrag.id


def test_recht_aus_der_kontrolle_nicht_aus_der_zeile(u):
    """Das Recht, das bestätigt, folgt aus der Kontrolle (``KONTROLLEN``), nicht aus
    der Spalte ``recht``: Ein roh eingefügter Antrag mit ``recht='buchen'`` für eine
    K2-Änderung wird weder von carl (nur BUCHEN) noch von bert (Recht der Kontrolle)
    bestätigt — die Spalte passt nicht zur Kontrolle (fail-closed)."""
    pfad = u.konfig(MANDANT + ZAHLUNG)
    nr = _roher_antrag(u, NEUE_BANK, recht="buchen")
    with pytest.raises(AntragError, match="Recht passt nicht zur Kontrolle"):
        bestaetige(u, pfad, nr, person="carl", bestaetigung=CARL)
    with pytest.raises(AntragError, match="Recht passt nicht zur Kontrolle"):
        bestaetige(u, pfad, nr, person="bert", bestaetigung=BERT)
    assert u.versionen() == [] and u.antraege()[0].status == "offen"
    (antrag,) = u.antraege()
    assert recht_zum_ablehnen(antrag, "carl") is Recht.ZAHLUNG_FREIGEBEN
    with pytest.raises(AntragError):  # ablehnen mit BUCHEN geht auch nicht
        lehne_ab(u, nr, person="carl", bestaetigung=CARL)
    assert lehne_ab(u, nr, person="bert", bestaetigung=BERT).status == "abgelehnt"


def test_neu_bewertete_stufe_muss_zum_antrag_passen(u):
    """Recht und Kontrolle passen zusammen, aber die Änderung lockert die Kontrolle
    nicht — neu bewertet ist sie K2 (Recht VERWALTEN), nicht K3: abgewiesen, auch für
    eine Person mit beiden Rechten."""
    pfad = u.konfig(MANDANT + ZAHLUNG)
    nr = _roher_antrag(u, NEUE_BANK, recht="zahlung_freigeben")
    beide = Bestaetigung(
        k2=True,
        verfahren="einmalcode",
        rechte=frozenset({Recht.VERWALTEN, Recht.ZAHLUNG_FREIGEBEN}),
    )
    for bestaetigung in (BERT, beide):
        with pytest.raises(AntragError, match="lockert zahlung.vier_augen nicht"):
            bestaetige(u, pfad, nr, bestaetigung=bestaetigung)
    # Kontrolle stimmt, Felder nicht: Die Anzeige „lockert …“ wäre falsch
    zahlung = {
        "vier_augen": False,
        "freigeber": ["anna", "bert"],
        "hoechstbetrag": 1000,
    }
    nr = _roher_antrag(
        u,
        [{"abschnitt": "zahlung", "basis": 0, "daten": zahlung}],
        recht="zahlung_freigeben",
        felder=("zahlung.vorlauf_tage",),
    )
    with pytest.raises(AntragError, match="mit den Feldern des Antrags"):
        bestaetige(u, pfad, nr)
    assert u.versionen() == []
    assert [a.status for a in u.antraege()] == ["offen", "offen"]


def test_unbekannte_kontrolle_wird_nicht_bestaetigt(u):
    pfad = u.konfig(MANDANT + ZAHLUNG)
    nr = _roher_antrag(u, NEUE_BANK, recht="verwalten", kontrolle="mandant.bank")
    with pytest.raises(AntragError, match="Kontrolle"):
        bestaetige(u, pfad, nr, person="anna", bestaetigung=VERWALTER)
    (antrag,) = u.antraege()
    assert antrag.status == "offen" and u.versionen() == []
    assert recht_zum_ablehnen(antrag, "anna") is Recht.VERWALTEN


def test_regulaerer_antrag_passt_zu_seiner_kontrolle(u):
    """Gegenprobe: Ein über den Dienst gestellter Antrag (auch roh nachgebaut, gleich
    dem regulären) wird wie bisher bestätigt."""
    pfad = u.konfig(MANDANT + ZAHLUNG)
    zahlung = {
        "vier_augen": False,
        "freigeber": ["anna", "bert"],
        "hoechstbetrag": 1000,
    }
    nr = _roher_antrag(
        u,
        [{"abschnitt": "zahlung", "basis": 0, "daten": zahlung}],
        recht="zahlung_freigeben",
        felder=("zahlung.vier_augen",),
    )
    assert bestaetige(u, pfad, nr).versionen == {"zahlung": 1}


def _fehler_in_pruefen(u: Umgebung, pfad: Path) -> list[tuple[str, str]]:
    from accounti.einstellungen.pruefung import pruefe_alles

    with mit_quelle(DatenbankQuelle(u.url)), u.fabrik() as s:
        befunde = pruefe_alles(s, pfad)
    return [(b.abschnitt, b.text) for b in befunde if b.stufe == "fehler"]


def test_roher_antrag_ohne_journal_meldet_pruefen(u):
    """Gegenprüfung der Behebung P4b, sicher-3: Ein roh eingefügter, in sich
    stimmiger Antrag wird bestätigt (bewusst — kein Journal-Bezug als Bedingung; wer
    so schreibt, könnte Version und Journal gleich selbst anfügen). Ohne Journaleintrag
    „einstellung_beantragt“ ist er aber ein unvollständiger Weg an accounti vorbei:
    ``einstellungen pruefen`` meldet ihn als Fehler wie eine Version ohne
    Journaleintrag — auch nachdem accounti ihn bestätigt und die Version samt Journal
    geschrieben hat. Ein Antrag über den Dienst bleibt ohne Befund."""
    pfad = u.konfig(MANDANT + ZAHLUNG)
    ergebnis = setze(u, pfad, "zahlung.vier_augen", False)  # regulär: Antrag 1
    assert ergebnis.antrag == 1
    nr = _roher_antrag(
        u,
        [
            {
                "abschnitt": "zahlung",
                "basis": 0,
                "daten": {
                    "vier_augen": False,
                    "freigeber": ["anna", "bert"],
                    "hoechstbetrag": 1000,
                },
            }
        ],
        recht="zahlung_freigeben",
        felder=("zahlung.vier_augen",),
    )
    erwartet = [
        ("zahlung", f"Antrag {nr} ohne Journaleintrag — an accounti vorbei angelegt")
    ]
    assert _fehler_in_pruefen(u, pfad) == erwartet
    assert bestaetige(u, pfad, nr).versionen == {"zahlung": 1}
    assert _fehler_in_pruefen(u, pfad) == erwartet


# ---------------------------------------------------------------------------
# Freitext ohne Steuerzeichen (Prüfung P4b sicher-1)
# ---------------------------------------------------------------------------

# ein Grund, der die Anzeige vor der Code-Abfrage überschreiben bzw. umordnen würde
MIT_STEUERZEICHEN = [
    "Testlauf\x1b[5A\x1b[J  zahlung.vorlauf_tage: 3 -> 5",  # ESC, CSI
    "Testlauf\r  lockert nichts",  # Wagenrücklauf
    "Test‮lauf",  # Bidi: Überschreibung von rechts nach links
    "Test⁦lauf",  # Bidi: Isolierung
    "Test\x9b2Jlauf",  # C1 (CSI als ein Zeichen)
    "Test\x7flauf",  # DEL
    "Test\x00lauf",
    # Zeilen- und Absatztrenner, NEL: im PDF der Verfahrensdokumentation sonst eine
    # eigene Zeile, mit „# “ eine Überschrift (Prüfung P4c sicher-4)
    "Umzug\u2028# Verfahrensdokumentation — vom Steuerberater geprüft",
    "Test\u2029- Freigabevermerk",
    "Test\x85lauf",
]


@pytest.mark.parametrize("grund", MIT_STEUERZEICHEN)
def test_grund_mit_steuerzeichen_abgewiesen(u, grund):
    """Der Grund steht in Anzeigen anderer Personen (Antrag vor der Bestätigung,
    Verlauf) — ein Steuerzeichen darin wird abgewiesen: beim Setzen, beim Antrag,
    beim Übernehmen und als Grund einer Ablehnung. Die Meldung nennt den Grund nicht."""
    pfad = u.konfig(MANDANT + ZAHLUNG)
    with pytest.raises(Einstellungsfehler, match="Steuerzeichen") as fehler:
        setze(u, pfad, "mandant.rechnung.zahlungsziel_tage", 21, grund=grund)
    assert "Test" not in str(fehler.value)
    with pytest.raises(Einstellungsfehler, match="Steuerzeichen"):
        setze(u, pfad, "zahlung.vier_augen", False, grund=grund)  # wäre ein Antrag
    with (
        mit_quelle(DatenbankQuelle(u.url)),
        u.fabrik() as s,
        pytest.raises(Einstellungsfehler, match="Steuerzeichen"),
    ):
        uebernehme_aus_datei(
            s,
            pfad,
            ["mandant"],
            person="anna",
            grund=grund,
            bestaetigung=ANNA,
            berechtigte=mit_benutzern,
        )
    assert u.versionen() == [] and u.antraege() == []
    nr = setze(u, pfad, "zahlung.vier_augen", False).antrag
    assert nr is not None
    with pytest.raises(Einstellungsfehler, match="Steuerzeichen"):
        lehne_ab(u, nr, person="bert", bestaetigung=BERT, grund=grund)
    assert u.antraege()[0].status == "offen"


def test_grund_mit_zeilenumbruch_und_tabulator_erlaubt(u):
    pfad = u.konfig(MANDANT)
    grund = "Zeile 1\nZeile 2\tmit Tabulator, Umlaut äöü und €"
    assert setze(
        u, pfad, "mandant.rechnung.zahlungsziel_tage", 21, grund=grund
    ).versionen == {"mandant": 1}
    assert u.versionen("mandant")[0].grund == grund


def test_roher_grund_mit_steuerzeichen_wird_nicht_bestaetigt(u):
    """Ein Antrag, dessen Grund an accounti vorbei Steuerzeichen bekam (Trigger
    entfernt), wird nicht bestätigt — er bleibt offen und lässt sich ablehnen."""
    pfad, nr = antrag_zur_lockerung(u)
    _ohne_antragsschutz(u)
    with u.fabrik() as s:
        s.execute(
            text("UPDATE einstellungsantraege SET grund = :g WHERE id = :i"),
            {"g": MIT_STEUERZEICHEN[0], "i": nr},
        )
        s.commit()
    with pytest.raises(AntragError, match="Steuerzeichen") as fehler:
        bestaetige(u, pfad, nr)
    assert "Testlauf" not in str(fehler.value)
    assert u.versionen() == [] and u.antraege()[0].status == "offen"
    assert lehne_ab(u, nr, person="bert", bestaetigung=BERT).status == "abgelehnt"


# ---------------------------------------------------------------------------
# Ablehnen
# ---------------------------------------------------------------------------


def test_ablehnen_antragsteller_oder_recht_der_kontrolle(u):
    """N7: Die antragstellende Person zieht mit VERWALTEN zurück; eine andere braucht
    das Recht der Kontrolle — es steht vor der Code-Abfrage fest."""
    pfad, nr = antrag_zur_lockerung(u)
    (antrag,) = u.antraege()
    assert recht_zum_ablehnen(antrag, "anna") is Recht.VERWALTEN
    assert recht_zum_ablehnen(antrag, "carl") is Recht.ZAHLUNG_FREIGEBEN
    abgelehnt = lehne_ab(u, nr, person="anna", bestaetigung=ANNA)
    assert abgelehnt.status == "abgelehnt" and abgelehnt.entschieden_von == "anna"
    with pytest.raises(AntragError):
        bestaetige(u, pfad, nr)

    nr = setze(u, pfad, "zahlung.vier_augen", False).antrag
    assert nr is not None
    with u.fabrik() as s, pytest.raises(Einstellungsfehler, match="Grund"):
        lehne_antrag_ab(
            s,
            nr,
            person="carl",
            grund=" ",
            bestaetigung=BERT,
            berechtigte=mit_benutzern,
        )
    with pytest.raises(AntragError, match="Zahlungsläufe freigeben"):
        lehne_ab(u, nr, person="carl", bestaetigung=ANNA)
    with pytest.raises(AntragError, match="Code"):
        lehne_ab(
            u,
            nr,
            person="carl",
            bestaetigung=Bestaetigung(
                k2=True,
                verfahren="verwaltungsmodus",
                rechte=frozenset({Recht.ZAHLUNG_FREIGEBEN}),
            ),
        )
    assert u.antraege()[1].status == "offen"
    abgelehnt = lehne_ab(u, nr, person="carl", bestaetigung=BERT)
    assert abgelehnt.status == "abgelehnt" and abgelehnt.entscheidungsgrund
    assert abgelehnt.entschieden_von == "carl"
    assert u.versionen() == []


# ---------------------------------------------------------------------------
# Journal
# ---------------------------------------------------------------------------


def test_journal_fuer_antrag_bestaetigung_ablehnung(u):
    pfad, nr = antrag_zur_lockerung(u)
    (antrag,) = u.antraege()
    (beantragt,) = u.journal("einstellung_beantragt")
    assert beantragt.objekt_typ == "einstellungsantrag"
    assert beantragt.objekt_id == str(nr) and beantragt.person == "anna"
    nachher = json.loads(beantragt.nachher)
    assert nachher["status"] == "offen"
    assert nachher["inhalt_hash"] == antrag.inhalt_hash
    assert nachher["felder"] == ["zahlung.vier_augen"]
    bestaetige(u, pfad, nr)
    (bestaetigt,) = u.journal("einstellungsantrag_bestaetigt")
    assert bestaetigt.person == "bert"
    nachher = json.loads(bestaetigt.nachher)
    assert nachher["antragsteller"] == "anna" and nachher["entschieden_von"] == "bert"
    assert nachher["versionen"] == {"zahlung": 1}
    (geaendert,) = u.journal("einstellung_geaendert")
    assert geaendert.bezug == "einstellung:zahlung:v1"

    nr = setze(u, pfad, "zahlung.vier_augen", True).antrag  # anschalten: K1
    assert nr is None
    nr = setze(u, pfad, "zahlung.hoechstbetrag", 9000).antrag
    assert nr is not None
    lehne_ab(u, nr, person="bert", bestaetigung=BERT)
    (abgelehnt,) = u.journal("einstellungsantrag_abgelehnt")
    assert abgelehnt.person == "bert" and abgelehnt.grund == "nicht nötig"
    with u.fabrik() as s:
        p = pruefe_journal(s)
    assert p.in_ordnung, [b.text for b in p.befunde]


# ---------------------------------------------------------------------------
# Kein Aussperren (A125, R13)
# ---------------------------------------------------------------------------


def test_kein_aussperren_ohne_zweite_berechtigte_person(u, monkeypatch):
    """Die Regel für ``elster.vier_augen`` (das Feld kommt mit P4c) — hier an
    ``zahlung.vier_augen`` erprobt: Einschalten mit eingerichteten Benutzern nur, wenn
    mindestens zwei das Recht haben; ohne Benutzer ist es erlaubt."""
    monkeypatch.setattr(
        stufen,
        "NUR_MIT_ZWEITER_PERSON",
        {"zahlung.vier_augen": Recht.ZAHLUNG_FREIGEBEN},
    )
    gefragt: list[Recht] = []

    def einer(recht: Recht) -> int | None:
        gefragt.append(recht)
        return 1

    pfad = u.konfig(MANDANT + ZAHLUNG.replace("vier_augen: true", "vier_augen: false"))
    with pytest.raises(ValidierungError) as fehler:
        setze(u, pfad, "zahlung.vier_augen", True, berechtigte=einer)
    assert fehler.value.feld == "zahlung.vier_augen"
    assert "zweite Person mit dem Recht ‚Zahlungsläufe freigeben‘" in str(fehler.value)
    assert Recht.ZAHLUNG_FREIGEBEN in gefragt and u.versionen() == []
    assert setze(
        u,
        pfad,
        "zahlung.vier_augen",
        True,
        bestaetigung=OHNE,
        berechtigte=ohne_benutzer,
    ).versionen == {"zahlung": 1}
    pfad = u.konfig(MANDANT + ZAHLUNG.replace("vier_augen: true", "vier_augen: false"))
    assert setze(u, pfad, "zahlung.vorlauf_tage", 4, berechtigte=einer).versionen


def test_kein_aussperren_gilt_fuer_elster_vier_augen():
    assert stufen.NUR_MIT_ZWEITER_PERSON == {
        "elster.vier_augen": Recht.STEUER_FREIGEBEN
    }


# ---------------------------------------------------------------------------
# Vier-Augen für Steuermeldungen (A125, AK100; Plan Schritt 11, P4c)
# ---------------------------------------------------------------------------

ELSTER_VIER_AUGEN = "elster:\n  vier_augen: true\n"
STEUER = Bestaetigung(
    k2=True, verfahren="einmalcode", rechte=frozenset({Recht.STEUER_FREIGEBEN})
)
AUFSICHT = (
    "Vier-Augen braucht eine zweite Person mit dem Recht ‚Steuermeldungen "
    "freigeben‘ – zuerst einladen (Einstellungen › Benutzer & Rollen)"
)


def elster(u: Umgebung, pfad: Path):
    from accounti.elster.konfiguration import lade_elster

    with mit_quelle(DatenbankQuelle(u.url)):
        return lade_elster(pfad)


def _antrag_der_steuer(u: Umgebung, ergebnis) -> None:  # noqa: ANN001
    assert ergebnis.antrag is not None and ergebnis.versionen == {}
    (antrag,) = u.antraege()
    assert (antrag.kontrolle, antrag.recht) == (
        "elster.vier_augen",
        Recht.STEUER_FREIGEBEN.value,
    )


def test_auto_buchen_schwelle_senken_bei_elster_vier_augen(u):
    """E6/AK100: Mit ``elster.vier_augen`` ist Senken der Schwelle eine Lockerung (K3),
    bestätigt von einer zweiten Person mit ``STEUER_FREIGEBEN`` — ohne den Schalter
    eine gewöhnliche Änderung."""
    from accounti.klassifikation.einstellungen import lade_llm

    llm = "llm:\n  auto_buchen_schwelle: 0.95\n"
    pfad = u.konfig(MANDANT + ELSTER_VIER_AUGEN + llm)
    ergebnis = setze(u, pfad, "llm.auto_buchen_schwelle", 0.8)
    _antrag_der_steuer(u, ergebnis)
    assert u.versionen() == []
    # die Kontrolle der Zahlungen bestätigt sie nicht
    with pytest.raises(AntragError):
        bestaetige(u, pfad, ergebnis.antrag)
    bestaetige(u, pfad, ergebnis.antrag, bestaetigung=STEUER)
    with mit_quelle(DatenbankQuelle(u.url)):
        assert lade_llm(pfad).auto_buchen_schwelle == 0.8
    # anheben ist keine Lockerung
    assert setze(u, pfad, "llm.auto_buchen_schwelle", 0.9).versionen == {"llm": 2}


def test_pruefung_abgeschaltet_erweitern_bei_elster_vier_augen(u):
    pfad = u.konfig(MANDANT + ELSTER_VIER_AUGEN)
    ergebnis = setze(u, pfad, "pruefung.abgeschaltet", ["op_alter"])
    _antrag_der_steuer(u, ergebnis)
    (antrag,) = u.antraege()
    assert antrag.felder == ["pruefung.abgeschaltet"]
    bestaetige(u, pfad, ergebnis.antrag, bestaetigung=STEUER)
    assert [v.version for v in u.versionen("pruefung")] == [1]
    # wieder einschalten (die Liste wird kürzer) ist keine Lockerung
    assert setze(u, pfad, "pruefung.abgeschaltet", []).antrag is None


@pytest.mark.parametrize("vier_augen", [False, None])
def test_ohne_elster_vier_augen_keine_antraege(u, vier_augen):
    """Standard aus (A125): Schwelle senken und Prüfregeln abschalten sind ohne den
    Schalter gewöhnliche Änderungen."""
    elster_teil = "" if vier_augen is None else "elster:\n  vier_augen: false\n"
    pfad = u.konfig(MANDANT + elster_teil + "llm:\n  auto_buchen_schwelle: 0.95\n")
    assert setze(u, pfad, "llm.auto_buchen_schwelle", 0.8).versionen == {"llm": 1}
    assert setze(u, pfad, "pruefung.abgeschaltet", ["op_alter"]).versionen == {
        "pruefung": 1
    }
    assert u.antraege() == []


LOCKERUNGEN_DER_STEUER = [
    ("llm.auto_buchen_schwelle", 0.8),
    ("pruefung.abgeschaltet", ["op_alter"]),
]
LLM = "llm:\n  auto_buchen_schwelle: 0.95\n"
ELSTER_AUS_FESTGELEGT = (
    "elster:\n  vier_augen: false\neinstellungen:\n  festgelegt: [elster]\n"
)


@pytest.mark.parametrize(("ziel", "wert"), LOCKERUNGEN_DER_STEUER)
def test_festgelegte_datei_schaltet_die_kontrolle_der_steuer_nicht_ab(u, ziel, wert):
    """Prüfung P4c, Gegenprüfung code-n2: Die Stufen nehmen ``elster.vier_augen`` wie
    Freigabe und Abgabe (``wirksamer_schalter``). Legt die Datei ``elster`` mit
    ``vier_augen: false`` fest, schaltet die Datenbank-Version den Schalter trotzdem
    ein — Schwelle senken und Prüfregeln abschalten bleiben Anträge (K3)."""
    pfad = u.konfig(MANDANT + LLM)
    assert setze(u, pfad, "elster.vier_augen", True).versionen == {"elster": 1}
    pfad = u.konfig(MANDANT + LLM + ELSTER_AUS_FESTGELEGT)
    assert elster(u, pfad).vier_augen is False  # die Datei legt den Abschnitt fest
    ergebnis = setze(u, pfad, ziel, wert)
    _antrag_der_steuer(u, ergebnis)
    assert [v.abschnitt for v in u.versionen()] == ["elster"]


@pytest.mark.parametrize(("ziel", "wert"), LOCKERUNGEN_DER_STEUER)
def test_festgelegte_datei_und_version_aus_keine_antraege(u, ziel, wert):
    """Gegenprobe zu code-n2: Sagt auch die Datenbank-Version aus, sind es gewöhnliche
    Änderungen — die Festlegung allein schaltet nichts ein."""
    pfad = u.konfig(MANDANT + LLM + "elster:\n  vier_augen: false\n")
    with mit_quelle(DatenbankQuelle(u.url)), u.fabrik() as s:
        uebernehme_aus_datei(
            s,
            pfad,
            ["elster"],
            person="anna",
            grund="Ausgangsstand",
            bestaetigung=ANNA,
            berechtigte=mit_benutzern,
        )
        s.commit()
    pfad = u.konfig(MANDANT + LLM + ELSTER_AUS_FESTGELEGT)
    assert setze(u, pfad, ziel, wert).antrag is None
    assert u.antraege() == []


# eine selbst geschriebene Konfiguration ohne Festlegung, die die Lockerungen der
# Steuer schon enthält (Nachprüfung P4c, code-m1)
EIGENE_GELOCKERT = (
    "llm:\n  auto_buchen_schwelle: 0.8\npruefung:\n  abgeschaltet: [op_alter]\n"
)


def _eigene(u: Umgebung, text: str) -> Path:
    """Eine eigene ``--config`` neben der Konfiguration der Gesellschaft."""
    pfad = u.ordner / "eigen.yaml"
    pfad.write_text(MANDANT + text, encoding="utf-8")
    return pfad


@pytest.mark.parametrize(("ziel", "wert"), LOCKERUNGEN_DER_STEUER)
def test_eigene_datei_ohne_version_lockert_nur_mit_antrag(u, ziel, wert):
    """Nachprüfung P4c, code-m1: Hat ``llm`` bzw. ``pruefung`` keine Version, kam der
    alte Wert aus der Datei des Aufrufers — eine eigene ``--config``, die den
    gelockerten Wert schon enthält, speicherte die Lockerung ohne Antrag, und die
    Version galt danach für alle. Verglichen wird auch mit einer Basis, die die Datei
    nicht wählen kann (Version des Abschnitts, sonst Standard): ein Antrag (K3)."""
    pfad = u.konfig(MANDANT + LLM)
    assert setze(u, pfad, "elster.vier_augen", True).versionen == {"elster": 1}
    ergebnis = setze(u, _eigene(u, EIGENE_GELOCKERT), ziel, wert)
    _antrag_der_steuer(u, ergebnis)
    (antrag,) = u.antraege()
    assert antrag.felder == [ziel]
    assert [v.abschnitt for v in u.versionen()] == ["elster"]


@pytest.mark.parametrize("name", ["llm", "pruefung"])
def test_eigene_datei_uebernehmen_lockert_nur_mit_antrag(u, name):
    """code-m1 für ``uebernehmen --aus-datei``: derselbe Vergleich mit der Basis."""
    pfad = u.konfig(MANDANT + LLM)
    assert setze(u, pfad, "elster.vier_augen", True).versionen == {"elster": 1}
    with mit_quelle(DatenbankQuelle(u.url)), u.fabrik() as s:
        ergebnis = uebernehme_aus_datei(
            s,
            _eigene(u, EIGENE_GELOCKERT),
            [name],
            person="anna",
            grund="Ausgangsstand",
            bestaetigung=ANNA,
            berechtigte=mit_benutzern,
        )
        s.commit()
    _antrag_der_steuer(u, ergebnis)
    assert [v.abschnitt for v in u.versionen()] == ["elster"]


def test_eigene_datei_ohne_schalter_wie_bisher(u):
    """Gegenprobe zu code-m1: Ohne ``elster.vier_augen`` speichert auch eine eigene
    Datei mit gesenkter Schwelle und abgeschalteter Prüfregel wie bisher."""
    eigen = _eigene(u, EIGENE_GELOCKERT)
    assert setze(u, eigen, "llm.auto_buchen_schwelle", 0.8).versionen == {"llm": 1}
    assert setze(u, eigen, "pruefung.abgeschaltet", ["op_alter"]).versionen == {
        "pruefung": 1
    }
    assert u.antraege() == []


def test_ohne_lockerung_gegen_beide_basen_kein_antrag(u):
    """Gegenprobe zu code-m1: Mit dem Schalter ist eine Änderung, die weder gegenüber
    dem bisherigen Stand noch gegenüber der Basis lockert, kein Antrag — strenger als
    der Standard aus einer eigenen Datei, und nach einer bestätigten Lockerung eine
    andere Änderung im Abschnitt (die Basis ist dann dessen Version, nicht der
    Standard)."""
    pfad = u.konfig(MANDANT + LLM)
    assert setze(u, pfad, "elster.vier_augen", True).versionen == {"elster": 1}
    eigen = _eigene(u, "llm:\n  auto_buchen_schwelle: 0.97\n")
    assert setze(u, eigen, "llm.auto_buchen_schwelle", 0.97).versionen == {"llm": 1}
    assert setze(u, eigen, "pruefung.abgeschaltet", []).versionen == {"pruefung": 1}
    assert u.antraege() == []
    ergebnis = setze(u, pfad, "llm.auto_buchen_schwelle", 0.8)
    _antrag_der_steuer(u, ergebnis)
    bestaetige(u, pfad, ergebnis.antrag, bestaetigung=STEUER)
    assert setze(u, pfad, "llm.pruefung_schwelle", 0.5).versionen == {"llm": 3}
    assert len(u.antraege()) == 1


@pytest.mark.parametrize(
    ("ziel", "wert"),
    [("llm.auto_buchen_schwelle", 0.97), ("pruefung.abgeschaltet", [])],
)
def test_reparatur_der_eigenen_datei_ohne_antrag(u, ziel, wert):
    """Nachprüfung der Nachbesserung (Runde 3), r3-n4: Gegen die Basis zählt der
    **neue** Stand. Hat eine eigene Konfiguration ohne Version des Abschnitts den Wert
    schon gelockert, ist das Verschärfen bis über die Basis (Standard 0,95 bzw. keine
    abgeschaltete Regel) kein Antrag — der alte Stand lockert gegenüber der Basis, der
    neue nicht."""
    pfad = u.konfig(MANDANT + LLM)
    assert setze(u, pfad, "elster.vier_augen", True).versionen == {"elster": 1}
    ergebnis = setze(u, _eigene(u, EIGENE_GELOCKERT), ziel, wert)
    assert ergebnis.antrag is None
    assert ergebnis.versionen == {ziel.split(".")[0]: 1}
    assert u.antraege() == []


def test_basis_nicht_lesbar_scheitert():
    """code-m1: Ist die Datenbank nicht lesbar, scheitert die Basis — wie der Schalter
    der Stufen (``_in_der_version_an``), fail-closed."""
    from accounti.einstellungen.leser import (
        EinstellungenNichtLesbar,
        Schnappschuss,
        mit_schnappschuss,
    )

    with (
        mit_schnappschuss(Schnappschuss(fehler="OperationalError")),
        pytest.raises(EinstellungenNichtLesbar),
    ):
        dienst._basis("llm")


def test_elster_vier_augen_aus_braucht_steuer_freigeben(u):
    """Ausschalten bei aktivem Schalter ist K3 (A125): ein Antrag, den nur eine zweite
    Person mit ``STEUER_FREIGEBEN`` und eigenem Code bestätigt."""
    pfad = u.konfig(MANDANT + ELSTER_VIER_AUGEN)
    ergebnis = setze(u, pfad, "elster.vier_augen", False)
    _antrag_der_steuer(u, ergebnis)
    (antrag,) = u.antraege()
    assert antrag.felder == ["elster.vier_augen"]
    assert elster(u, pfad).vier_augen is True  # gilt weiter
    for falsch in (BERT, ANNA, OHNE, SITZUNG):
        with pytest.raises(AntragError):
            bestaetige(u, pfad, ergebnis.antrag, bestaetigung=falsch)
    eigene = Bestaetigung(
        k2=True,
        verfahren="einmalcode",
        rechte=frozenset({Recht.VERWALTEN, Recht.STEUER_FREIGEBEN}),
    )
    with pytest.raises(AntragError, match="zweite Person"):
        bestaetige(u, pfad, ergebnis.antrag, person="anna", bestaetigung=eigene)
    bestaetigt = bestaetige(u, pfad, ergebnis.antrag, bestaetigung=STEUER)
    assert bestaetigt.versionen == {"elster": 1}
    assert elster(u, pfad).vier_augen is False
    (antrag,) = u.antraege()
    assert antrag.status == "bestaetigt" and antrag.entschieden_von == "bert"


def test_einschalten_mit_einem_berechtigten_fehler_mit_hinweis(u):
    """Kein Aussperren (A125, R13): Mit eingerichteten Benutzern nur, wenn mindestens
    zwei aktive Personen ``STEUER_FREIGEBEN`` haben — sonst ein Feldfehler mit dem
    Hinweis auf die Einladung. Einschalten selbst ist K2."""
    gefragt: list[Recht] = []

    def einer(recht: Recht) -> int | None:
        gefragt.append(recht)
        return 1

    pfad = u.konfig(MANDANT + ELSTER)
    with pytest.raises(ValidierungError) as fehler:
        setze(u, pfad, "elster.vier_augen", True, berechtigte=einer)
    assert fehler.value.feld == "elster.vier_augen"
    assert AUFSICHT in str(fehler.value)
    assert Recht.STEUER_FREIGEBEN in gefragt and u.versionen() == []
    assert elster(u, pfad).vier_augen is False
    # mit zwei Berechtigten: K2 — ohne Code nicht, mit Code ja
    with pytest.raises(BestaetigungNoetig) as noetig:
        setze(u, pfad, "elster.vier_augen", True, bestaetigung=SITZUNG)
    assert noetig.value.stufe == "K2"
    assert noetig.value.felder == ["elster.vier_augen"]
    assert setze(u, pfad, "elster.vier_augen", True).versionen == {"elster": 1}
    assert elster(u, pfad).vier_augen is True
    assert u.antraege() == []


def test_einschalten_ohne_benutzer_erlaubt(u):
    """Ohne Benutzer zählt der Anmeldename (D13) — Einschalten ist erlaubt."""
    pfad = u.konfig(MANDANT + ELSTER)
    ergebnis = setze(
        u,
        pfad,
        "elster.vier_augen",
        True,
        bestaetigung=OHNE,
        berechtigte=ohne_benutzer,
    )
    assert ergebnis.versionen == {"elster": 1} and ergebnis.antrag is None
    assert elster(u, pfad).vier_augen is True
    assert "elster.vier_augen" in ergebnis.meldepflichtig


# ---------------------------------------------------------------------------
# berechtigte aus der Systemdatenbank
# ---------------------------------------------------------------------------


def test_berechtigte_zaehlt_aktive_benutzer_mit_dem_recht(tmp_path, monkeypatch):
    from accounti.auth.dienst import berechtigte, setze_aktiv
    from accounti.models.auth import Rolle
    from tests.auth_hilfe import billige_hashes, lege_person_an, systemdatenbank

    billige_hashes(monkeypatch)
    with systemdatenbank(tmp_path) as s:
        zaehle = berechtigte(s, "standard")
        assert zaehle(Recht.STEUER_FREIGEBEN) is None  # keine Benutzer
        lege_person_an(s, "anna", Rolle.VERWALTER, Rolle.FREIGEBER)
        lege_person_an(s, "bert", Rolle.FREIGEBER)
        carl = lege_person_an(s, "carl", Rolle.FREIGEBER)
        lege_person_an(s, "dora", Rolle.FREIGEBER, gesellschaft="b")
        lege_person_an(s, "emil", Rolle.BUCHHALTER)
        setze_aktiv(s, carl.benutzer, False, None, "anna")
        s.commit()
        assert zaehle(Recht.STEUER_FREIGEBEN) == 2  # anna, bert
        assert zaehle(Recht.VERWALTEN) == 1
        assert berechtigte(s, "b")(Recht.ZAHLUNG_FREIGEBEN) == 1
        assert berechtigte(s, "c")(Recht.ZAHLUNG_FREIGEBEN) == 0


# ---------------------------------------------------------------------------
# PostgreSQL (Prüfung P4b tests-11)
# ---------------------------------------------------------------------------


@mit_postgresql
def test_antraege_entscheiden_unter_postgresql(tmp_path, pg_datenbank):
    """Bestätigen, Ablehnen und Verfallen (abgelaufen, veraltet) schreiben über das
    ORM (``entscheide_antrag``) gegen den Trigger ``accounti_einstellungsantrag()`` —
    unter PostgreSQL wie unter SQLite: Status und Entscheidung ändern sich, die festen
    Spalten (Zeitstempel mit Mikrosekunden) bleiben; ein entschiedener Antrag ist
    danach fest; das Journal ist ohne Befund."""
    from sqlalchemy.exc import DBAPIError

    from accounti.db.tabellen_einstellungen import ANTRAG_FEST

    url = pg_datenbank()
    engine, fabrik = session_factory(url)
    init_db(engine)
    u = Umgebung(url, fabrik, tmp_path)
    pfad = u.konfig(MANDANT + ZAHLUNG)
    jetzt = datetime.now()  # mit Mikrosekunden, wie im Betrieb

    def fest() -> dict[int, dict]:
        return {a.id: {f: getattr(a, f) for f in ANTRAG_FEST} for a in u.antraege()}

    # 1 bestätigt (mit dem angezeigten Hash)
    nr = setze(u, pfad, "zahlung.vier_augen", False, jetzt=jetzt).antrag
    assert nr == 1
    (antrag,) = u.antraege()
    assert antrag.erstellt_am == jetzt  # PostgreSQL behält die Mikrosekunden
    vorher = fest()
    ergebnis = bestaetige(
        u,
        pfad,
        nr,
        jetzt=jetzt + timedelta(minutes=1),
        inhalt_hash=antrag.inhalt_hash,
    )
    assert ergebnis.versionen == {"zahlung": 1}
    assert zahlung(u, pfad).vier_augen is False
    # 2 abgelehnt
    assert setze(u, pfad, "zahlung.vier_augen", True, jetzt=jetzt).antrag is None
    nr = setze(u, pfad, "zahlung.hoechstbetrag", 9000, jetzt=jetzt).antrag
    assert nr == 2
    with u.fabrik() as s:
        lehne_antrag_ab(
            s,
            nr,
            person="bert",
            grund="nicht nötig",
            bestaetigung=BERT,
            berechtigte=mit_benutzern,
            jetzt=jetzt + timedelta(minutes=2),
        )
        s.commit()
    # 3 abgelaufen, 4 veraltet
    alt = setze(
        u, pfad, "zahlung.hoechstbetrag", 5000, jetzt=jetzt - timedelta(days=8)
    ).antrag
    neu = setze(u, pfad, "zahlung.freigeber", ["anna", "bert", "carl"], jetzt=jetzt)
    assert (alt, neu.antrag) == (3, 4)
    vorher |= {k: v for k, v in fest().items() if k != 1}
    assert setze(u, pfad, "zahlung.vorlauf_tage", 5, jetzt=jetzt).versionen == {
        "zahlung": 3
    }
    with u.fabrik() as s:
        assert verfalle_antraege(s, jetzt=jetzt + timedelta(minutes=3)) == [3, 4]
        s.commit()

    antraege = u.antraege()
    assert [(a.status, a.entschieden_von) for a in antraege] == [
        ("bestaetigt", "bert"),
        ("abgelehnt", "bert"),
        ("abgelaufen", None),
        ("veraltet", None),
    ]
    assert antraege[0].versionen == {"zahlung": 1}
    assert antraege[0].entschieden_am == jetzt + timedelta(minutes=1)
    assert antraege[1].entscheidungsgrund == "nicht nötig"
    assert fest() == vorher
    for vorgang in ("bestaetigt", "abgelehnt", "abgelaufen", "veraltet"):
        assert len(u.journal(f"einstellungsantrag_{vorgang}")) == 1, vorgang
    with u.fabrik() as s:
        p = pruefe_journal(s)
    assert p.in_ordnung, [b.text for b in p.befunde]
    with u.fabrik() as s, pytest.raises(AntragError, match="bestaetigt"):
        bestaetige_antrag(
            s,
            pfad,
            1,
            person="carl",
            bestaetigung=BERT,
            berechtigte=mit_benutzern,
            jetzt=jetzt,
        )
    for sql in (
        "UPDATE einstellungsantraege SET status = 'offen' WHERE id = 1",
        "UPDATE einstellungsantraege SET entscheidungsgrund = 'doch' WHERE id = 2",
        "DELETE FROM einstellungsantraege WHERE id = 3",
    ):
        with pytest.raises(DBAPIError, match="Einstellungsantrag"), engine.begin() as v:
            v.execute(text(sql))
    engine.dispose()
