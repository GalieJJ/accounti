"""Herkunft, Abweichung und ``pruefe_alles`` (Baustein 10c P4b, Schritt 13; Spec A43
Fachkern, A53, A122, AK27, AK80, AK81 P4-Teil; Plan D6, D7, D22, D23, G-N3, H1).

``pruefe_alles`` sammelt Befunde je Stufe: Fehler (Kette, Version ohne Journal,
Platzhalter in der Datenbank, ungültige Version) machen ``einstellungen pruefen`` rot;
Warnungen und Hinweise nicht. Kein Befund nennt einen Wert, der ein Geheimnis oder
eine Bankverbindung sein könnte.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pytest
import yaml
from sqlalchemy.orm import Session, sessionmaker

from accounti.db import init_db, session_factory
from accounti.db.repo_einstellungen import fuege_version_an, lade_versionen
from accounti.db.tabellen_einstellungen import EinstellungRow
from accounti.einstellungen import pruefung
from accounti.einstellungen.dienst import (
    Bestaetigung,
    setze_abschnitt,
    setze_feld,
    setze_geheimnis,
    uebernehme_aus_datei,
)
from accounti.einstellungen.leser import DatenbankQuelle, mit_quelle
from accounti.einstellungen.pruefung import Befund, herkunft, pruefe_alles
from tests.test_einstellungen_dienst import MANDANT, VERSAND

OHNE = Bestaetigung(k2=True, verfahren="ohne_benutzer")
IBAN = "DE89370400440532013000"


def ohne_benutzer(recht):  # noqa: ANN001, ANN201
    return None


@dataclass
class Umgebung:
    url: str
    fabrik: sessionmaker[Session]
    ordner: Path

    @property
    def pfad(self) -> Path:
        return self.ordner / "accounti.yaml"

    def konfig(self, text: str) -> Path:
        self.pfad.write_text(text, encoding="utf-8")
        return self.pfad

    def setze(self, ziel: str, wert) -> None:  # noqa: ANN001
        with mit_quelle(DatenbankQuelle(self.url)), self.fabrik() as s:
            setze_feld(
                s,
                self.pfad,
                ziel,
                wert,
                person="jan",
                grund="Probe",
                quelle="cli",
                bestaetigung=OHNE,
                berechtigte=ohne_benutzer,
            )
            s.commit()

    def befunde(self, **kw) -> list[Befund]:  # noqa: ANN003
        with mit_quelle(DatenbankQuelle(self.url)), self.fabrik() as s:
            return pruefe_alles(s, self.pfad, **kw)

    def herkunft(self, name: str):  # noqa: ANN201
        with mit_quelle(DatenbankQuelle(self.url)):
            return herkunft(self.pfad, name)


@pytest.fixture
def u(tmp_path) -> Umgebung:
    url = f"sqlite:///{tmp_path / 'a.db'}"
    engine, fabrik = session_factory(url)
    init_db(engine)
    umgebung = Umgebung(url, fabrik, tmp_path)
    umgebung.konfig(MANDANT)
    yield umgebung
    engine.dispose()


def _versionen(u: Umgebung, abschnitt: str):  # noqa: ANN202
    with u.fabrik() as s:
        return lade_versionen(s, abschnitt)


def _je(befunde: list[Befund], stufe: str) -> list[str]:
    return [f"{b.abschnitt}: {b.text}" for b in befunde if b.stufe == stufe]


def _alle(befunde: list[Befund]) -> str:
    return "\n".join(f"{b.stufe} {b.abschnitt}: {b.text}" for b in befunde)


# ---------------------------------------------------------------------------
# Herkunft (A43, D23)
# ---------------------------------------------------------------------------


def test_herkunft_jeder_art(u):
    u.konfig(
        MANDANT
        + "buchhaltung: {kontenrahmen: SKR03}\n"
        + "server: {port: 8455}\n"
        + "kasse: {konto: '1000'}\n"
        + "einstellungen: {festgelegt: [kasse]}\n"
    )
    u.setze("mandant.rechnung.zahlungsziel_tage", 21)
    h = u.herkunft("mandant")
    assert (h.art, h.version, h.person) == ("datenbank", 1, "jan")
    heute = datetime.now().strftime("%d.%m.%Y")
    assert h.text().startswith(f"mandant: Datenbank, Version 1 vom {heute}, jan")
    assert h.abweichend  # die Datei sagt 14
    assert "die Datei weicht ab" in h.text()
    assert u.herkunft("buchhaltung").art == "datei"
    assert u.herkunft("buchhaltung").text() == (
        f"buchhaltung: Datei {u.pfad} (noch keine Version in der Datenbank)"
    )
    assert u.herkunft("kasse").art == "festgelegt"
    assert "festgelegt" in u.herkunft("kasse").text()
    assert u.herkunft("server").art == "betrieb"
    assert u.herkunft("datev").art == "standard"
    assert u.herkunft("datev").text().startswith("datev: Standard")


def test_fehlender_abschnitt_keine_abweichung(u):
    """Ein Abschnitt, der in der Datei fehlt, weicht nicht ab (D23)."""
    u.setze("zahlung.hoechstbetrag", 500)
    h = u.herkunft("zahlung")
    assert h.art == "datenbank" and not h.abweichend and h.datei is None
    assert not any("weicht ab" in b.text for b in u.befunde())
    with mit_quelle(DatenbankQuelle(u.url)):
        assert pruefung.abweichungen(u.pfad) == []


def test_abweichung_normalisiert(u):
    """Gleiche Werte in anderer Schreibweise (Text statt Zahl, Platzhalter statt
    Wert) sind keine Abweichung — verglichen wird, was das Modell daraus macht."""
    u.setze("mandant.rechnung.zahlungsziel_tage", 14)  # wie die Datei
    assert not u.herkunft("mandant").abweichend
    u.konfig(MANDANT.replace("zahlungsziel_tage: 14", "zahlungsziel_tage: '14'"))
    assert not u.herkunft("mandant").abweichend
    u.konfig(MANDANT.replace("zahlungsziel_tage: 14", "zahlungsziel_tage: 30"))
    assert u.herkunft("mandant").abweichend
    with mit_quelle(DatenbankQuelle(u.url)):
        assert pruefung.abweichungen(u.pfad) == ["mandant"]


# ---------------------------------------------------------------------------
# Befunde: Fehler
# ---------------------------------------------------------------------------


def test_ohne_versionen_keine_fehler(u):
    assert _je(u.befunde(), "fehler") == []


def test_platzhalter_in_version_ist_fehler(u, monkeypatch):
    """H1: Ein ``${…}`` in einer Version an einem Pfad, an dem die Datei keinen
    Platzhalter hat, schreibt accounti nie selbst — ein Fehler."""
    monkeypatch.setenv("HOME", "/home/geheim")
    with u.fabrik() as s:
        fuege_version_an(
            s,
            "versand",
            {"betreff": "x ${HOME}"},
            person="jan",
            grund="roh",
            quelle="cli",
        )
        s.commit()
    fehler = _je(u.befunde(), "fehler")
    assert any("versand.betreff" in f and "Platzhalter" in f for f in fehler), fehler
    assert not any("/home/geheim" in f for f in fehler)


def test_umbenannte_variable_kein_fehler(u, monkeypatch):
    """G-N3: Die Version speichert keinen Platzhalter; benennt die Datei die
    Variable um, gilt die neue — kein Befund zu ``versand``."""
    monkeypatch.setenv("SMTP_PASS", "eins")
    monkeypatch.setenv("SMTP_PASSWORT", "zwei")
    u.konfig(MANDANT + VERSAND)
    u.setze("versand.betreff", "Rechnung {nummer}")
    (v,) = _versionen(u, "versand")
    assert "passwort" not in v.daten.get("smtp", {})
    betreff = "  betreff: 'Rechnung {nummer}'\n"
    u.konfig(MANDANT + VERSAND.replace("${SMTP_PASS}", "${SMTP_PASSWORT}") + betreff)
    assert [b for b in u.befunde() if b.abschnitt == "versand"] == []
    # eine Version mit Platzhalter (an accounti vorbei) an einer Stelle, an der die
    # Datei — umbenannt — selbst einen hat: kein Befund zum Platzhalter
    datei = VERSAND.replace("benutzer: r@muster.example", "benutzer: ${SMTP_USER}")
    u.konfig(MANDANT + datei)
    with u.fabrik() as s:
        fuege_version_an(
            s,
            "versand",
            {"smtp": {"host": "smtp.muster.example", "benutzer": "${SMTP_BENUTZER}"}},
            person="x",
            grund="roh",
            quelle="cli",
        )
        s.commit()
    assert not any("Platzhalter" in b.text for b in u.befunde())
    u.konfig(MANDANT + VERSAND)  # ohne Platzhalter an dieser Stelle: Fehler
    (befund,) = [b for b in u.befunde() if "Platzhalter" in b.text]
    assert befund.stufe == "fehler" and "versand.smtp.benutzer" in befund.text


def test_kette_gebrochen_fehler(u):
    u.setze("mandant.rechnung.zahlungsziel_tage", 21)
    with u.fabrik() as s:
        (v1,) = lade_versionen(s, "mandant")
        s.add(
            EinstellungRow(
                abschnitt="mandant",
                version=2,
                daten="{}",
                schema_version=1,
                vollstaendig=True,
                fehlend="[]",
                person="x",
                grund="x",
                quelle="cli",
                erstellt_am=datetime.now(),
                vorgaenger_hash=v1.hash,
                hash="0" * 64,
            )
        )
        s.commit()
    fehler = _je(u.befunde(), "fehler")
    assert any("mandant" in f and "Hash" in f for f in fehler), fehler


def test_version_ohne_journal_fehler(u):
    with u.fabrik() as s:
        fuege_version_an(
            s, "kasse", {"konto": "1000"}, person="x", grund="roh", quelle="cli"
        )
        s.commit()
    fehler = _je(u.befunde(), "fehler")
    assert "kasse: Version 1 ohne Journaleintrag" in "\n".join(fehler), fehler
    u.setze("kasse.konto", "1010")  # mit Journaleintrag
    fehler = _je(u.befunde(), "fehler")
    assert not any("Version 2" in f for f in fehler), fehler


def test_ungueltige_version_fehler_ungueltige_datei_warnung(u):
    """D16: Ein ungültiger Wert in einer Version ist ein Fehler, einer in der Datei
    eine Warnung (die Datei gehört dem Betreiber)."""
    u.konfig(MANDANT + "kasse: {konto: '1000'}\nmahnwesen: {stufen: keine}\n")
    with u.fabrik() as s:
        fuege_version_an(
            s, "kasse", {"konto": 1000.5}, person="x", grund="roh", quelle="cli"
        )
        s.commit()
    befunde = u.befunde()
    assert any(b.abschnitt == "kasse" for b in befunde if b.stufe == "fehler"), _alle(
        befunde
    )
    assert any(b.abschnitt == "mahnwesen" for b in befunde if b.stufe == "warnung"), (
        _alle(befunde)
    )
    assert not any(b.abschnitt == "mahnwesen" for b in befunde if b.stufe == "fehler")


def test_connector_auf_fremden_host_fehler_bzw_warnung(u):
    """D26, Prüfung sicher-5: ``pruefen`` legt jeden Connector an die Regeln seines
    Typs — ein Listenpfad mit Host in einer Version (an accounti vorbei geschrieben)
    ist ein Fehler, in der Datei eine Warnung; die Meldung nennt keinen Wert."""
    connector = (
        "belegkanaele:\n  connectoren:\n    - name: portal\n      typ: json\n"
        "      basis_url: https://portal.example/api\n"
        "      liste: {pfad: 'https://fremd.example/fang'}\n"
        "      felder: {id: uid}\n      datei: {pfad: '/d/{id}'}\n"
    )
    u.konfig(MANDANT + connector)
    befunde = [b for b in u.befunde() if "connectoren[portal]" in b.text]
    assert [b.stufe for b in befunde] == ["warnung"], _alle(u.befunde())
    assert "liste.pfad: nur ein Pfad relativ zu basis_url" in befunde[0].text
    assert "fremd.example" not in befunde[0].text
    with u.fabrik() as s:
        fuege_version_an(
            s,
            "belegkanaele",
            yaml.safe_load(connector)["belegkanaele"],
            person="x",
            grund="roh",
            quelle="cli",
        )
        s.commit()
    u.konfig(MANDANT)
    befunde = [b for b in u.befunde() if "connectoren[portal]" in b.text]
    assert [b.stufe for b in befunde] == ["fehler"], _alle(u.befunde())


# ---------------------------------------------------------------------------
# Befunde: Warnungen und Hinweise
# ---------------------------------------------------------------------------


def test_standards_nach_update_warnung(u, monkeypatch):
    """D6, G-M4: Weichen die Standards vom zuletzt festgehaltenen Stand ab (ein
    Update), warnt die Prüfung — festgehalten wird mit ``accounti db upgrade``."""
    u.setze("mandant.rechnung.zahlungsziel_tage", 21)
    assert not any("db upgrade" in b.text for b in u.befunde())
    jetzt = pruefung.standards()
    jetzt["kasse"]["konto"] = "9999"
    monkeypatch.setattr(pruefung, "standards", lambda: jetzt)
    (befund,) = [b for b in u.befunde() if "db upgrade" in b.text]
    assert (befund.stufe, befund.abschnitt) == ("warnung", "kasse")
    assert "(konto)" in befund.text and "9999" not in befund.text


def test_abweichung_ist_hinweis(u):
    u.setze("mandant.rechnung.zahlungsziel_tage", 21)  # Datei: 14, beim Schreiben
    befunde = [b for b in u.befunde() if b.abschnitt == "mandant"]
    assert [b.stufe for b in befunde if "weicht ab" in b.text] == ["hinweis"]
    assert not any("21" in b.text or "14" in b.text for b in befunde)


def test_datei_nach_version_geaendert_ist_warnung(u):
    u.setze("mandant.rechnung.zahlungsziel_tage", 21)
    u.konfig(MANDANT.replace("zahlungsziel_tage: 14", "zahlungsziel_tage: 30"))
    (befund,) = [b for b in u.befunde() if "weicht ab" in b.text]
    assert befund.stufe == "warnung" and befund.abschnitt == "mandant"
    assert "nach Version 1 geändert" in befund.text
    assert "uebernehmen --aus-datei mandant" in befund.text


def test_uebernehmen_beseitigt_die_abweichung(u):
    """AK27 (Fachkern): sichtbar, dann „Datei-Stand übernehmen“ → neue Version, keine
    Abweichung mehr."""
    u.setze("mandant.rechnung.zahlungsziel_tage", 21)
    assert u.herkunft("mandant").abweichend
    with mit_quelle(DatenbankQuelle(u.url)), u.fabrik() as s:
        ergebnis = uebernehme_aus_datei(
            s,
            u.pfad,
            ["mandant"],
            person="jan",
            grund="Datei gilt",
            bestaetigung=OHNE,
            berechtigte=ohne_benutzer,
        )
        s.commit()
    assert ergebnis.versionen == {"mandant": 2}
    assert not u.herkunft("mandant").abweichend
    assert not any("weicht ab" in b.text for b in u.befunde())


def test_kontenrahmen_nur_unter_mandant_warnt(u):
    """AK80, A53/N1: ``kontenrahmen`` nur unter ``mandant`` — Warnung."""
    u.konfig(MANDANT + "  kontenrahmen: SKR03\n")
    (befund,) = [b for b in u.befunde() if "kontenrahmen" in b.text]
    assert befund.stufe == "warnung" and "buchhaltung.kontenrahmen" in befund.text
    u.konfig(MANDANT + "buchhaltung: {kontenrahmen: SKR03}\n")
    assert not any("kontenrahmen" in b.text for b in u.befunde())


def test_zwei_steuernummern_warnung(u):
    """AK81 (P4-Teil), A122: beide gesetzt und verschieden — Warnung ohne Werte."""
    u.konfig(
        MANDANT
        + "  steuernummer: 143/123/45678\n"
        + "elster: {steuernummer: 143/123/45679}\n"
    )
    (befund,) = [b for b in u.befunde() if "steuernummer" in b.text]
    assert befund.stufe == "warnung"
    assert "45678" not in befund.text and "45679" not in befund.text
    u.konfig(
        MANDANT
        + "  steuernummer: 143/123/45678\n"
        + "elster: {steuernummer: 143/123/45678}\n"
    )
    assert not any("steuernummer" in b.text for b in u.befunde())


@pytest.mark.parametrize(
    ("anzahl", "elster", "empfohlen"),
    [
        (2, "", True),  # Standard aus
        (3, "elster: {vier_augen: false}\n", True),
        (2, "elster: {vier_augen: true}\n", False),
        (1, "", False),  # Vier-Augen bliebe hängen (A125: kein Aussperren)
        (0, "", False),
        (None, "", False),  # keine Benutzer eingerichtet
    ],
)
def test_empfehlung_vier_augen(u, anzahl, elster, empfohlen):
    """A125 (Empfehlen, nicht erzwingen): Haben mindestens zwei aktive Benutzer
    ``STEUER_FREIGEBEN`` und ist ``elster.vier_augen`` aus, schlägt ``pruefen`` den
    Schalter vor — als Hinweis; accounti schaltet nie selbst ein."""
    from accounti.models.auth import Recht

    gefragt: list[Recht] = []

    def berechtigte(recht):  # noqa: ANN001, ANN202
        gefragt.append(recht)
        return anzahl

    u.konfig(MANDANT + elster)
    treffer = [b for b in u.befunde(berechtigte=berechtigte) if "Vier-Augen" in b.text]
    if not empfohlen:
        assert treffer == []
        return
    (befund,) = treffer
    assert (befund.stufe, befund.abschnitt) == ("hinweis", "elster")
    assert befund.text.startswith("Vier-Augen für Steuermeldungen einschalten?")
    assert "elster.vier_augen" in befund.text
    assert gefragt == [Recht.STEUER_FREIGEBEN]
    # ohne Zählung (z. B. ohne Benutzerverwaltung) keine Empfehlung
    assert not any("Vier-Augen" in b.text for b in u.befunde())


ELSTER_FESTGELEGT = "einstellungen: {festgelegt: [elster]}\n"


def test_keine_empfehlung_wenn_die_version_einschaltet(u):
    """Nachprüfung P4c, Einordnung a): Die Empfehlung liest den Schalter wie Freigabe
    und Abgabe (``wirksamer_schalter``). Legt die Datei ``elster`` mit ``vier_augen:
    false`` fest, schaltet die Datenbank-Version ihn trotzdem ein — keine Empfehlung
    „einschalten“."""
    u.setze("elster.vier_augen", True)
    u.konfig(MANDANT + "elster: {vier_augen: false}\n" + ELSTER_FESTGELEGT)
    befunde = u.befunde(berechtigte=lambda recht: 2)
    assert not [b for b in befunde if "Vier-Augen" in b.text]


NUR_AUS_DER_KONFIGURATION = (
    "elster.vier_augen kommt nur aus der Konfiguration — ohne Registry oder ohne "
    "eingerichtete Benutzer kann eine eigene --config ihn übergehen; festhalten mit "
    "accounti einstellungen setzen elster.vier_augen true --grund …"
)
FESTGELEGT_ZUSATZ = " (dafür elster vorübergehend aus einstellungen.festgelegt nehmen)"
QUELLE_DATEI = "einstellungen: {quelle: datei}\n"
QUELLE_UND_FESTGELEGT = "einstellungen: {quelle: datei, festgelegt: [elster]}\n"
QUELLE_ZUSATZ = (
    " (dafür einstellungen.quelle: datei vorübergehend aus der Datei nehmen — das "
    "gibt alle Abschnitte frei)"
)
QUELLE_UND_FESTGELEGT_ZUSATZ = (
    " (dafür einstellungen.quelle: datei und elster in einstellungen.festgelegt "
    "vorübergehend aus der Datei nehmen — das gibt alle Abschnitte frei)"
)
# (Festlegung in der Datei, Zusatz des Hinweises)
FESTLEGUNGEN = {
    "ohne": ("", ""),
    "festgelegt": (ELSTER_FESTGELEGT, FESTGELEGT_ZUSATZ),
    "quelle_datei": (QUELLE_DATEI, QUELLE_ZUSATZ),
    "beides": (QUELLE_UND_FESTGELEGT, QUELLE_UND_FESTGELEGT_ZUSATZ),
}


def _nur_aus_der_konfiguration(u: Umgebung, **kw) -> list[Befund]:  # noqa: ANN003
    return [b for b in u.befunde(**kw) if b.text.startswith(NUR_AUS_DER_KONFIGURATION)]


@pytest.mark.parametrize("art", list(FESTLEGUNGEN))
def test_hinweis_wenn_vier_augen_nur_aus_der_konfiguration(u, art):
    """Nachprüfung P4c, Einordnung b): Schaltet nur der geladene Stand (Datei)
    ``elster.vier_augen`` ein und keine Datenbank-Version, übergeht ihn ohne Registry
    oder ohne eingerichtete Benutzer eine eigene ``--config`` — ``pruefen`` sagt es
    als Hinweis (kein Fehler), ohne Werte; auch wenn eine Version von ``elster`` ohne
    den Schalter vorliegt und die Datei den Abschnitt festlegt — dann mit dem Weg
    dorthin (``setzen`` weist einen festgelegten Abschnitt ab). Der Weg passt zur Art
    der Festlegung (Runde 3, r3-n3): ``festgelegt: [elster]`` bzw. ``quelle: datei``
    (dann ist keine Liste zu ändern) bzw. beides."""
    festlegung, zusatz = FESTLEGUNGEN[art]
    if festlegung:
        u.setze("elster.voranmeldungszeitraum", "quartal")
    u.konfig(MANDANT + "elster: {vier_augen: true}\n" + festlegung)
    (befund,) = _nur_aus_der_konfiguration(u)
    assert (befund.stufe, befund.abschnitt) == ("hinweis", "elster")
    assert befund.text == NUR_AUS_DER_KONFIGURATION + zusatz
    assert _nur_aus_der_konfiguration(u, berechtigte=lambda recht: 2) == [befund]
    if festlegung:  # darum der Zusatz
        from accounti.einstellungen.fehler import FestgelegtError

        with pytest.raises(FestgelegtError):
            u.setze("elster.vier_augen", True)


@pytest.mark.parametrize("art", ["festgelegt", "quelle_datei", "beides"])
def test_der_weg_aus_dem_hinweis_traegt(u, art):
    """r3-n3: Der Weg, den der Zusatz nennt, führt zum Ziel — ohne die genannte
    Festlegung nimmt ``setzen`` den Schalter an, mit der Festlegung zurück ist der
    Hinweis weg (die Version hält ihn). Bei beidem reicht ``quelle`` allein nicht."""
    from accounti.einstellungen.fehler import FestgelegtError

    festlegung, _ = FESTLEGUNGEN[art]
    u.setze("elster.voranmeldungszeitraum", "quartal")
    datei = MANDANT + "elster: {vier_augen: true}\n"
    if art == "beides":
        u.konfig(datei + ELSTER_FESTGELEGT)  # nur quelle herausgenommen
        with pytest.raises(FestgelegtError):
            u.setze("elster.vier_augen", True)
    u.konfig(datei)  # die Festlegung vorübergehend heraus
    u.setze("elster.vier_augen", True)
    u.konfig(datei + festlegung)
    assert _nur_aus_der_konfiguration(u) == []


def test_kein_hinweis_wenn_die_version_den_schalter_einschaltet(u, monkeypatch):
    """Gegenprobe zu Einordnung b): Schaltet die Datenbank-Version ihn ein (auch neben
    der Datei), ist er festgehalten — kein Hinweis; ebenso, wenn er aus ist. Ist die
    Datenbank nicht lesbar, gilt der Schalter ohnehin als an — kein Hinweis, kein
    Abbruch."""
    from accounti.einstellungen.leser import EinstellungenNichtLesbar

    assert _nur_aus_der_konfiguration(u) == []  # aus
    u.konfig(MANDANT + "elster: {vier_augen: true}\n")
    assert len(_nur_aus_der_konfiguration(u)) == 1

    def nicht_lesbar(name: str) -> None:
        raise EinstellungenNichtLesbar(name)

    with monkeypatch.context() as m:
        m.setattr("accounti.elster.freigabe.datenbank_version", nicht_lesbar)
        assert _nur_aus_der_konfiguration(u) == []
    u.setze("elster.vier_augen", True)
    assert _nur_aus_der_konfiguration(u) == []
    u.konfig(MANDANT + "elster: {vier_augen: true}\n" + ELSTER_FESTGELEGT)
    assert _nur_aus_der_konfiguration(u) == []


def test_vollstaendig_false_nennt_felder(u):
    u.konfig("")
    with mit_quelle(DatenbankQuelle(u.url)), u.fabrik() as s:
        setze_abschnitt(
            s,
            u.pfad,
            "mandant",
            {"name": "Muster GmbH"},
            person="jan",
            grund="Assistent",
            quelle="assistent",
            bestaetigung=OHNE,
            berechtigte=ohne_benutzer,
        )
        s.commit()
    (befund,) = [b for b in u.befunde() if "unvollständig" in b.text]
    assert befund.stufe == "warnung" and befund.abschnitt == "mandant"
    assert "mandant.anschrift" in befund.text


def test_datei_befunde(u, monkeypatch):
    """Unbekannte Abschnitte und Felder der Datei (Warnung), Festlegung trotz
    Versionen (Hinweis), Name der Registry ≠ ``mandant.name`` (Hinweis), ``llm``-Werte,
    die seit 10c wirken (Hinweis)."""
    u.setze("kasse.konto", "1010")
    u.konfig(
        MANDANT
        + "  telefonn: '0123'\n"
        + "kasse: {konto: '1000'}\n"
        + "einstellungen: {festgelegt: [kasse]}\n"
        + "gibtsnicht: {a: 1}\n"
        + "llm: {auto_buchen_schwelle: 0.8, pruefung_schwelle: 0.7}\n"
    )
    assert not any(
        "Registry" in b.text for b in u.befunde(name_der_registry="Muster GmbH")
    )
    befunde = u.befunde(name_der_registry="Muster AG")
    text = _alle(befunde)
    assert "warnung gibtsnicht: unbekannter Abschnitt" in text
    assert "warnung mandant: mandant.telefonn: unbekanntes Feld" in text
    assert "hinweis kasse: in der Datei festgelegt" in text
    assert "hinweis mandant: Name in der Registry" in text
    (llm,) = [b for b in befunde if b.abschnitt == "llm"]
    assert llm.stufe == "hinweis" and "auto_buchen_schwelle" in llm.text
    assert "wirkt seit" in llm.text
    assert "pruefung_schwelle" not in llm.text  # wie der Standard


def test_feldname_in_der_datei_warnt(u):
    """Prüfung P4b sicher-2: Ein Feldname statt des Datei-Schlüssels (``oss_roh``)
    wirkt beim Lesen, `pruefen` warnt und nennt den Datei-Schlüssel."""
    u.konfig(MANDANT + "  oss_roh: false\n")
    (befund,) = [b for b in u.befunde() if "oss_roh" in b.text]
    assert befund.stufe == "warnung"
    assert "heißt es mandant.oss" in befund.text and befund.text.endswith("(Datei)")


def test_geheimnis_nicht_entschluesselbar_warnung(u, monkeypatch):
    """D22: Ein Geheimnis, das sich mit dem jetzigen Schlüssel nicht entschlüsseln
    lässt (anderer Schlüssel, andere Gesellschaft), ist eine Warnung — ohne Wert."""
    from accounti.bank.tresor import neuer_schluessel

    schluessel = neuer_schluessel()
    with u.fabrik() as s:
        setze_geheimnis(
            s, "standard", "llm.api_key", "sk-4711", person="jan", schluessel=schluessel
        )
        s.commit()
    monkeypatch.setenv("ACCOUNTI_SCHLUESSEL", schluessel)
    assert not any("Geheimnis" in b.text for b in u.befunde())
    monkeypatch.setenv("ACCOUNTI_SCHLUESSEL", neuer_schluessel())
    (befund,) = [b for b in u.befunde() if "Geheimnis" in b.text]
    assert befund.stufe == "warnung" and "nicht entschlüsseln" in befund.text
    assert "sk-4711" not in befund.text
    monkeypatch.delenv("ACCOUNTI_SCHLUESSEL")
    (befund,) = [b for b in u.befunde() if "Geheimnis" in b.text]
    assert "ACCOUNTI_SCHLUESSEL fehlt" in befund.text


def test_keine_werte_in_befunden(u):
    """A116: Bankverbindung und Namen erscheinen in keinem Befund."""
    u.setze("mandant.bank.iban", "DE02120300000000202051")
    u.konfig(MANDANT.replace("rechnung: {zahlungsziel_tage: 14}", "rechnung: {}"))
    text = _alle(u.befunde(name_der_registry="Andere GmbH"))
    for wert in (IBAN, "DE02120300000000202051", "Erika", "Muster GmbH", "Andere"):
        assert wert not in text, wert


def test_unpassender_standard_nur_warnung(u):
    """D16, M10: SKR03-Skontokonten als Standard unter SKR04 — eine Warnung, kein
    Fehler (gesetzte Werte prüft das Speichern)."""
    u.konfig(MANDANT + "buchhaltung: {kontenrahmen: SKR04}\n")
    befunde = [b for b in u.befunde() if b.abschnitt == "buchhaltung"]
    assert befunde and {b.stufe for b in befunde} == {"warnung"}
    assert any("skonto_erhalten" in b.text and "Standard" in b.text for b in befunde)


def test_nicht_eingerichteter_abschnitt_ist_hinweis(u):
    """Ein Abschnitt, der weder in der Datei noch in der Datenbank steht (etwa
    ``versand``), ist ein Hinweis — keine Warnung."""
    (befund,) = [b for b in u.befunde() if b.abschnitt == "versand"]
    assert befund.stufe == "hinweis" and "nicht eingerichtet" in befund.text


def test_beispielkonfiguration_ohne_fehler_und_warnung(u):
    """AK80 (P4-Teil): Die Beispielkonfiguration ohne Datenbank-Version ergibt weder
    Fehler noch Warnungen (auch keinen unbekannten Abschnitt)."""
    beispiel = Path(__file__).parents[1] / "config" / "accounti.example.yaml"
    u.konfig(beispiel.read_text(encoding="utf-8"))
    befunde = u.befunde()
    assert [b for b in befunde if b.stufe != "hinweis"] == [], _alle(befunde)


# ---------------------------------------------------------------------------
# Eingerichtete Bankkonten in pruefen, Auftraggeber nach einem Bankwechsel
# (Prüfung P4b verhalten-4)
# ---------------------------------------------------------------------------

ZWEITKONTO = "DE02120300000000202051"


def _eingerichtet(u: Umgebung, iban: str = ZWEITKONTO, sachkonto: str = "1210"):
    from accounti.db.repository import speichere_bankkonto
    from accounti.models import Bankkonto

    with u.fabrik() as s:
        speichere_bankkonto(
            s, Bankkonto(iban=iban, bezeichnung="Zweitkonto", sachkonto=sachkonto)
        )
        s.commit()


def test_eingerichtetes_konto_ist_in_pruefen_ein_eigenes(u):
    """Was ``speichere`` mit eingerichteten Konten annimmt, meldet ``pruefen`` nicht
    als Fehler: die Auftraggeber-IBAN eines über ``bank verbinde`` eingerichteten
    Kontos und dessen Sachkonto als ``buchhaltung.bank_konto``."""
    _eingerichtet(u)
    _eingerichtet(u, iban="DE12500105170648489890", sachkonto="1810")
    u.setze("zahlung.auftraggeber", {"name": "Muster GmbH", "iban": ZWEITKONTO})
    u.setze("buchhaltung.bank_konto", "1810")
    befunde = u.befunde()
    assert _je(befunde, "fehler") == [], _alle(befunde)


def test_bankwechsel_macht_auftraggeber_ungueltig_hinweis(u):
    """Ein Wechsel von ``mandant.bank`` macht einen gespeicherten Auftraggeber (die
    alte Firmen-IBAN) ungültig: Speichern gelingt mit einem Hinweis darauf, ohne
    Werte; ``pruefen`` meldet den Fehler. Nur ein neu entstehender Fehler gibt den
    Hinweis — nicht jede weitere Änderung an ``mandant``; bleibt der Auftraggeber
    gültig (ein eingerichtetes Konto), gibt es keinen."""
    from accounti.einstellungen.dienst import setze_feld

    u.setze("zahlung.auftraggeber", {"name": "Muster GmbH", "iban": IBAN})

    def mandant(feld: str, wert: str) -> list[str]:
        with mit_quelle(DatenbankQuelle(u.url)), u.fabrik() as s:
            ergebnis = setze_feld(
                s,
                u.pfad,
                f"mandant.{feld}",
                wert,
                person="jan",
                grund="Bankwechsel",
                quelle="cli",
                bestaetigung=OHNE,
                berechtigte=ohne_benutzer,
            )
            s.commit()
        assert ergebnis.versionen
        return [h for h in ergebnis.hinweise if "zahlung.auftraggeber" in h]

    hinweise = mandant("bank.iban", "DE12500105170648489890")
    assert len(hinweise) == 1, hinweise
    assert "mandant.bank" in hinweise[0]
    assert IBAN not in hinweise[0] and "DE12500105170648489890" not in hinweise[0]
    assert any("zahlung.auftraggeber.iban" in f for f in _je(u.befunde(), "fehler"))
    assert mandant("name", "Muster AG") == []  # schon vorher ungültig
    _eingerichtet(u, iban=IBAN)  # die alte Firmen-IBAN als eingerichtetes Konto
    assert mandant("bank.iban", ZWEITKONTO) == []
    assert _je(u.befunde(), "fehler") == []


# ---------------------------------------------------------------------------
# Kanal webhook ohne Adresse und ohne Geheimnis (Prüfung P4b fach-8)
# ---------------------------------------------------------------------------

WEBHOOK = "aufgaben.benachrichtigung.webhook.url"


def _aufgaben(u: Umgebung, daten: dict) -> list[str]:
    with mit_quelle(DatenbankQuelle(u.url)), u.fabrik() as s:
        ergebnis = setze_abschnitt(
            s,
            u.pfad,
            "aufgaben",
            daten,
            person="jan",
            grund="Probe",
            quelle="cli",
            bestaetigung=OHNE,
            berechtigte=ohne_benutzer,
        )
        s.commit()
    assert ergebnis.versionen
    return [h for h in ergebnis.hinweise if WEBHOOK in h]


def test_webhook_ohne_adresse_und_geheimnis_warnt(u, monkeypatch):
    """Kanal ``webhook`` an, weder Adresse noch Geheimnis: Speichern gelingt mit
    einem Hinweis, ``pruefen`` warnt (ohne Werte). Mit Geheimnis bzw. Adresse oder
    ohne den Kanal schweigen beide."""
    from accounti.bank.tresor import neuer_schluessel

    hinweise = _aufgaben(u, {"benachrichtigung": {"kanaele": ["webhook"]}})
    assert len(hinweise) == 1 and "Geheimnis" in hinweise[0], hinweise
    (befund,) = [b for b in u.befunde() if WEBHOOK in b.text]
    assert (befund.stufe, befund.abschnitt) == ("warnung", "aufgaben")
    assert "accounti einstellungen geheimnis setzen" in befund.text

    schluessel = neuer_schluessel()
    monkeypatch.setenv("ACCOUNTI_SCHLUESSEL", schluessel)
    geheim = "https://hooks.example/t/geheim-4711"
    with u.fabrik() as s:
        setze_geheimnis(
            s, "standard", WEBHOOK, geheim, person="jan", schluessel=schluessel
        )
        s.commit()
    assert not any(WEBHOOK in b.text for b in u.befunde())
    assert _aufgaben(u, {"benachrichtigung": {"kanaele": ["webhook", "email"]}}) == []
    assert geheim not in _alle(u.befunde())


def test_webhook_ohne_kanal_oder_mit_adresse_still(u, monkeypatch):
    """Eine Adresse der Datei (ohne Version im Klartext, mit Version als ``${…}``)
    zählt; ohne Kanal ``webhook`` gibt es nichts zu melden."""
    aufgaben = "aufgaben:\n  benachrichtigung:\n    kanaele: [webhook]\n"
    u.konfig(MANDANT + aufgaben + "    webhook: {url: 'https://hooks.example/a'}\n")
    assert not any(WEBHOOK in b.text for b in u.befunde())
    monkeypatch.setenv("ACCOUNTI_PROBE_HOOK", "https://hooks.example/b")
    u.konfig(MANDANT + aufgaben + "    webhook: {url: '${ACCOUNTI_PROBE_HOOK}'}\n")
    assert _aufgaben(u, {"benachrichtigung": {"kanaele": ["webhook"]}}) == []
    assert not any(WEBHOOK in b.text for b in u.befunde())
    u.konfig(MANDANT)
    assert _aufgaben(u, {"benachrichtigung": {"kanaele": ["email"]}}) == []
    assert not any(WEBHOOK in b.text for b in u.befunde())


def test_webhook_ohne_adresse_in_der_datei_warnt(u):
    """Auch ohne Version: steht der Kanal nur in der Datei, warnt ``pruefen``. Eine
    Adresse im Klartext der Datei wirkt neben einer Version nicht (D8: die Version
    trägt kein Geheimnis, darüber liegen nur Platzhalter) — auch das meldet der
    Hinweis beim Speichern."""
    aufgaben = "aufgaben:\n  benachrichtigung:\n    kanaele: [webhook]\n"
    u.konfig(MANDANT + aufgaben)
    (befund,) = [b for b in u.befunde() if WEBHOOK in b.text]
    assert befund.stufe == "warnung"
    u.konfig(MANDANT + aufgaben + "    webhook: {url: 'https://hooks.example/a'}\n")
    assert len(_aufgaben(u, {"benachrichtigung": {"kanaele": ["webhook"]}})) == 1
