"""Verfahrensdokumentation (Spec 4.6, Akzeptanz 7): beschreibt den eingerichteten
Stand — eine Änderung an Konfiguration oder System schlägt sich im Dokument nieder."""

import json
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from pypdf import PdfReader
from typer.testing import CliRunner

from accounti.cli import app
from accounti.db import init_db, session_factory
from accounti.db.repository import speichere_bankkonto
from accounti.models import Bankkonto
from accounti.pruefung.journal import lade_journal
from accounti.pruefung.perioden import schliesse
from accounti.pruefung.verfahrensdoku import als_pdf, erzeuge, fassung, vermerke
from tests.pg_hilfe import mit_postgresql
from tests.pruefung_hilfe import db_url

KONFIG = """
mandant:
  name: Galerie Muster GmbH
  ust_id: DE999999999
  anschrift: {{strasse: Beispielweg 3, plz: "24103", ort: Kiel}}
buchhaltung:
  kontenrahmen: SKR03
belegkanaele:
  email:
    - name: rechnungen
      host: imap.galerie.example
      benutzer: rechnungen@galerie.example
      passwort: "${{ACCOUNTI_IMAP_PASSWORT}}"
{zusatz_postfach}
pruefung:
  abgeschaltet: [{abgeschaltet}]
  regeln:
    umsatz_ohne_beleg: {{ab_betrag: {ab_betrag}}}
  belegfrei:
    - {{name: kontofuehrung, muster: "kontoführung", begruendung: "Bankentgelt"}}
aufgaben:
  rollen:
    buchhaltung: [jan, erika]
zahlung:
  vier_augen: {vier_augen}
"""


def _konfig(pfad: Path, **kw: object) -> Path:
    werte = {
        "zusatz_postfach": "",
        "abgeschaltet": "op_alter",
        "ab_betrag": 5,
        "vier_augen": "true",
    }
    werte.update(kw)
    pfad.write_text(KONFIG.format(**werte), encoding="utf-8")
    return pfad


def _fabrik(tmp_path):
    engine, fabrik = session_factory(db_url(tmp_path))
    init_db(engine)
    return engine, fabrik


def test_akzeptanz_7_beschreibt_den_eingerichteten_stand(tmp_path, monkeypatch):
    from tests.auth_hilfe import billige_hashes

    billige_hashes(monkeypatch)
    engine, fabrik = _fabrik(tmp_path)
    config = _konfig(tmp_path / "accounti.yaml")
    with fabrik() as s:
        speichere_bankkonto(
            s,
            Bankkonto(
                iban="DE89370400440532013000",
                bezeichnung="Giro Sparkasse",
                sachkonto="1200",
            ),
        )
        schliesse(s, "2026-08", "erika")
        s.commit()
        erste = erzeuge(s, config, db_url="sqlite:///x.db", stand=date(2026, 10, 21))
    for erwartet in (
        "# Verfahrensdokumentation — Galerie Muster GmbH",
        "Stand: 21.10.2026",
        "rechnungen",
        "imap.galerie.example",
        "Giro Sparkasse",
        "DE89370400440532013000",
        "| op_alter | ordnung | warnung | abgeschaltet |",
        "ab_betrag=5",
        "kontofuehrung",
        "Vier-Augen-Prinzip ja",
        "| buchhaltung | jan, erika |",
        "2026-08 | festgeschrieben",
        # Befund N-M4: die Ausnahme der Festschreibung steht im Verfahren
        "Eröffnungsbuchungen (EB-Werte) des Saldovortrags",
        "nur neu angelegt, nur am 01.01.",
        "ab Confidence 0.95",
        # alle Wege, auf denen accounti ohne Freigabe bucht (Status auto)
        "accounti opos verbuchen",
        "Belegabgleich",
        "Zahlungsausgleich",
        "Kreditkartenabgleich",
        "Marktplatz-Abrechnungen und -Auszahlungen",
        "Zahllast",
        "Kontenrahmen:** SKR03",
        "## 4 Betriebsdokumentation",
        # Stand mit Baustein 10a (Befund M-4 der Schlussprüfung)
        "Benutzer und Rechte: keine Benutzer eingerichtet",
        "accounti sicherung erstellen",
        "verschlüsselt",
        "accounti betrieb lauf",
        "Laufsperre",
        # N-3: Gewinnermittlung ohne Angabe und vollständige EB-Form
        "Einnahmenüberschussrechnung (Standard, nicht ausdrücklich angegeben",
        "die andere ein Bestandskonto, kein Storno",
    ):
        assert erwartet in erste, erwartet
    assert "${ACCOUNTI_IMAP_PASSWORT}" not in erste  # keine Geheimnisse

    # Konfiguration und System ändern sich — das Dokument zieht nach
    _konfig(
        config,
        zusatz_postfach=(
            "    - name: eingang2\n      host: imap.zwei.example\n"
            "      benutzer: zwei@galerie.example\n"
        ),
        abgeschaltet="",
        ab_betrag=10,
        vier_augen="false",
    )
    from accounti.models.auth import Rolle
    from tests.auth_hilfe import lege_person_an

    with fabrik() as s:
        speichere_bankkonto(
            s, Bankkonto(iban="DE02120300000000202051", bezeichnung="Kreditkarte")
        )
        s.commit()
        lege_person_an(s, "eva", Rolle.BUCHHALTER)
        lege_person_an(s, "chef", Rolle.FREIGEBER, Rolle.VERWALTER, mit_2fa=False)
        zweite = erzeuge(s, config, db_url="sqlite:///x.db", stand=date(2026, 10, 21))
    for erwartet in (
        "eingang2",
        "imap.zwei.example",
        "Kreditkarte",
        "| op_alter | ordnung | warnung | aktiv |",
        "ab_betrag=10",
        "Vier-Augen-Prinzip nein",
        # Benutzer, Rollen, Rechte, Einmalcode und Freigabewege aus der
        # Systemdatenbank
        "Benutzer und Rechte: 2 Benutzer",
        "| eva | buchhalter (standard) | ja | ja |",
        "| chef | freigeber (standard), verwalter (standard) | nein | ja |",
        "buchhalter: lesen, buchen und korrigieren",
        "Einmalcode",
        "(ungeprüft)",
        "periode oeffnen",
        "journal uebernehmen",
    ):
        assert erwartet in zweite, erwartet
    assert "keine Benutzer eingerichtet" not in zweite
    assert "ab_betrag=5" not in zweite and fassung(erste) != fassung(zweite)
    engine.dispose()


def test_fassungen_im_journal_und_historie(tmp_path):
    engine, fabrik = _fabrik(tmp_path)
    config = _konfig(tmp_path / "accounti.yaml")
    with fabrik() as s:
        erste = erzeuge(s, config)
        e = vermerke(s, erste, "verfahrensdoku.md")
        s.commit()
        assert e is not None and e.bezug == fassung(erste)
        zweite = erzeuge(s, config)
        (eintrag,) = lade_journal(s, vorgang="verfahrensdoku_erstellt")
    assert "Änderungshistorie" in zweite and fassung(erste)[:16] in zweite
    assert eintrag.nr == e.nr
    engine.dispose()


def test_kontierung_nennt_richtung_pruefung_und_marktplatz(tmp_path, monkeypatch):
    """Gesamttest Kontierung (Eingang B07/B15, Betrieb B3, Steuer B2): Die
    Verfahrensdokumentation beschreibt, was unabhängig von der Confidence zur
    Prüfung geht, welche Standardregeln im Kontenrahmen gelten und dass classify
    Marktplatz-Auszahlungen bis zum Abgleich offen lässt."""
    monkeypatch.chdir(tmp_path)  # config/regeln.yaml der Gesellschaft
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "regeln.yaml").write_text(
        "- {name: miete, muster: miete, richtung: ausgabe, soll_konto: '6310',\n"
        "   haben_konto: '1800', steuer_schluessel: null, pruefen: true}\n",
        encoding="utf-8",
    )
    config = tmp_path / "accounti.yaml"
    config.write_text(
        "mandant: {name: X}\nbuchhaltung: {kontenrahmen: SKR04, bank_konto: '1800'}\n",
        encoding="utf-8",
    )
    engine, fabrik = _fabrik(tmp_path)
    with fabrik() as s:
        text = erzeuge(s, config)
    for erwartet in (
        "0 gelernte Regeln",
        "1 eigenen Regeln",
        "5 Standardregeln im Kontenrahmen SKR04",
        "| Regel | Muster | Feld | Richtung | Soll | Haben | Schlüssel | Prüfen |",
        "| miete | miete | verwendungszweck | ausgabe | 6310 | 1800 | — | ja |",
        "unabhängig von der Confidence",
        "Gegenbuchung",
        "Bankkonto auf der falschen oder auf keiner Seite",
        "Marktplatz-Auszahlungen",
    ):
        assert erwartet in text, erwartet
    engine.dispose()


def test_fehlerhafte_regeldatei_steht_im_dokument(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "regeln.yaml").write_text(
        "- {name: kaputt, muster: x, soll_konto: '4900', haben_konto: '1200',\n"
        "   richtung: rueckwaerts}\n",
        encoding="utf-8",
    )
    engine, fabrik = _fabrik(tmp_path)
    with fabrik() as s:
        text = erzeuge(s, _konfig(tmp_path / "accounti.yaml"))
    assert "Regeldatei fehlerhaft" in text and "kaputt" in text
    engine.dispose()


def test_fehlerhafte_konfiguration_steht_im_dokument(tmp_path):
    engine, fabrik = _fabrik(tmp_path)
    config = tmp_path / "accounti.yaml"
    config.write_text("mandant: {name: X}\npruefung: {abgeschaltet: 5}\n", "utf-8")
    with fabrik() as s:
        text = erzeuge(s, config)
    assert "Konfiguration pruefung fehlerhaft" in text
    engine.dispose()


def test_pdf(tmp_path):
    engine, fabrik = _fabrik(tmp_path)
    with fabrik() as s:
        text = erzeuge(s, _konfig(tmp_path / "accounti.yaml"))
    pdf = als_pdf(text, tmp_path / "doku.pdf")
    assert pdf.read_bytes().startswith(b"%PDF")
    inhalt = "".join(seite.extract_text() for seite in PdfReader(pdf).pages)
    assert "Verfahrensdokumentation" in inhalt and "Galerie Muster GmbH" in inhalt
    engine.dispose()


def _pdf_stuecke(pdf: Path) -> list[tuple[str, float]]:
    """(Text, Schriftgröße) je Textstück des PDF — Überschriften haben 10 bis 15 pt,
    Text 9 pt, Tabellen 8 pt."""
    stuecke: list[tuple[str, float]] = []

    def merke(text, _cm, _tm, _schrift, groesse):
        if text.strip():
            stuecke.append((text, groesse))

    for seite in PdfReader(pdf).pages:
        seite.extract_text(visitor_text=merke)
    return stuecke


# Zeichen, an denen ``str.splitlines`` trennt, ``\n`` ausgenommen
TRENNER_AUSSER_ZEILENUMBRUCH = "\r\x0b\x0c\x1c\x1d\x1e\x85\u2028\u2029"


@pytest.mark.parametrize("trenner", TRENNER_AUSSER_ZEILENUMBRUCH)
def test_pdf_trennt_zeilen_nur_am_zeilenumbruch(tmp_path, trenner):
    """Prüfung P4c sicher-4: Das PDF hat den Aufbau des Markdowns (dessen SHA-256 im
    Journal steht) — ein Trenner wie U+2028 in einer Zeile beginnt keine eigene
    Zeile, „# …“ dahinter wird keine Überschrift, „- …“ keine Aufzählung."""
    zeile = (
        f"| 01.03.2026 | mandant v1 | name | x | root | Umzug{trenner}# Geprüft "
        f"vom Steuerberater{trenner}- Freigabevermerk | cli | — |"
    )
    markdown = f"# Verfahrensdokumentation — Galerie\n\n{zeile}\n"
    pdf = als_pdf(markdown, tmp_path / "doku.pdf")
    stuecke = _pdf_stuecke(pdf)
    gross = [text for text, groesse in stuecke if groesse > 9]
    assert gross == ["Verfahrensdokumentation — Galerie"]
    tabelle = " ".join(text for text, groesse in stuecke if groesse == 8)
    assert "Geprüft vom Steuerberater" in tabelle and "Freigabevermerk" in tabelle
    assert "•" not in tabelle


def test_grund_mit_zeilentrenner_bleibt_eine_zeile(tmp_path):
    """Prüfung P4c sicher-4 (Szenario der Prüfer): Ein Grund mit U+2028 aus einer
    alten bzw. roh eingefügten Version steht als Escape im Markdown und im PDF in
    seiner Tabellenzeile — keine eingeschleuste Überschrift, keine Aufzählung."""
    engine, fabrik = _fabrik(tmp_path)
    config = _konfig(tmp_path / "accounti.yaml")
    grund = (
        "Umzug\u2028# Verfahrensdokumentation — vom Steuerberater geprüft und "
        "freigegeben\u2028- Freigabevermerk: ok"
    )
    _version(fabrik, "mandant", {"name": "Probe AG"}, ALT, person="root", grund=grund)
    with fabrik() as s:
        text = erzeuge(s, config)
    engine.dispose()
    assert "\u2028" not in text
    assert "Umzug\\u2028# Verfahrensdokumentation — vom Steuerberater" in text
    stuecke = _pdf_stuecke(als_pdf(text, tmp_path / "doku.pdf"))
    for teil, groesse in stuecke:
        assert "Steuerberater" not in teil or groesse == 8, (teil, groesse)
        assert not teil.startswith("• Freigabevermerk"), teil


# Nachprüfung P4c, code-m3: ein Freitext mit Zeilenumbruch und „# …“, ESC, U+202E und
# U+2028 — an jeder Stelle, an der die Verfahrensdokumentation Text aus Datei,
# Datenbank oder Aufruf übernimmt
BOESE = "Böse\n# Eingeschleust \x1b(31m) \u202e \u2028 Ende"
SICHTBAR = "Böse\\n# Eingeschleust \\x1b(31m) \\u202e \\u2028 Ende"
# wo nur ASCII gilt (Ordner eines Postfachs)
BOESE_ASCII = "Boese\n# Eingeschleust \x1b(31m) Ende"
SICHTBAR_ASCII = "Boese\\n# Eingeschleust \\x1b(31m) Ende"


def _ersetze(config: Path, alt: str, neu: str) -> None:
    text = config.read_text("utf-8")
    assert alt in text, alt
    config.write_text(text.replace(alt, neu, 1), "utf-8")


def _in_konfig(alt: str, neu: str, wert: str = BOESE):
    """Stelle in der Konfiguration: ``alt`` wird ``neu`` (``{b}``: ``wert`` als
    YAML-Skalar)."""

    def stelle(tmp_path, fabrik, monkeypatch):  # noqa: ANN001, ANN202, ARG001
        config = _konfig(tmp_path / "accounti.yaml")
        _ersetze(config, alt, neu.replace("{b}", json.dumps(wert)))
        return config, {}

    return stelle


def _regeldatei(zeile: str):
    def stelle(tmp_path, fabrik, monkeypatch):  # noqa: ANN001, ANN202, ARG001
        (tmp_path / "config").mkdir()
        (tmp_path / "config" / "regeln.yaml").write_text(
            zeile.replace("{b}", json.dumps(BOESE)), encoding="utf-8"
        )
        return _konfig(tmp_path / "accounti.yaml"), {}

    return stelle


def _bankkonto(**felder: str):
    def stelle(tmp_path, fabrik, monkeypatch):  # noqa: ANN001, ANN202, ARG001
        werte = {"iban": "DE89370400440532013000", "bezeichnung": "Giro"} | felder
        with fabrik() as s:
            speichere_bankkonto(s, Bankkonto(**werte))
            s.commit()
        return _konfig(tmp_path / "accounti.yaml"), {}

    return stelle


def _gelernte_regel(tmp_path, fabrik, monkeypatch):  # noqa: ANN001, ANN202, ARG001
    from accounti.klassifikation.lernen import lerne_regex

    with fabrik() as s:
        lerne_regex(s, BOESE, BOESE, "4920", "1200", 9, "jan")
        s.commit()
    return _konfig(tmp_path / "accounti.yaml"), {}


def _archiv(tmp_path, fabrik, monkeypatch):  # noqa: ANN001, ANN202, ARG001
    return _konfig(tmp_path / "accounti.yaml"), {"archiv": tmp_path / BOESE}


def _konfigurationsdatei(tmp_path, fabrik, monkeypatch):  # noqa: ANN001, ANN202, ARG001
    return _konfig(tmp_path / f"{BOESE}.yaml"), {}


def _pfad_der_regeldatei(tmp_path, fabrik, monkeypatch):  # noqa: ANN001, ANN202
    monkeypatch.setattr(
        "accounti.betrieb.kontext.regeln_datei", lambda: str(tmp_path / BOESE)
    )
    return _konfig(tmp_path / "accounti.yaml"), {}


EMAIL = '      passwort: "${ACCOUNTI_IMAP_PASSWORT}"\n'
FREITEXT_STELLEN = {
    "eskalation_an": _in_konfig(
        "    buchhaltung: [jan, erika]\n",
        "    buchhaltung: [jan, erika]\n  erinnerung:\n    eskalation_an: {b}\n",
    ),
    "llm_modell": _in_konfig("zahlung:", "llm:\n  model: {b}\nzahlung:"),
    "postfach_host": _in_konfig("host: imap.galerie.example", "host: {b}"),
    "postfach_benutzer": _in_konfig(
        "benutzer: rechnungen@galerie.example", "benutzer: {b}"
    ),
    "postfach_ordner": _in_konfig(
        EMAIL, EMAIL + "      ordner: {b}\n", wert=BOESE_ASCII
    ),
    "webhook_host": _in_konfig(EMAIL, EMAIL + "  webhook:\n    host: {b}\n"),
    "connector_typ": _in_konfig(
        EMAIL,
        EMAIL + "  connectoren:\n    - name: portal\n      typ: {b}\n"
        "      basis_url: https://portal.example/api\n",
    ),
    "belegfrei_name": _in_konfig("name: kontofuehrung", "name: {b}"),
    "belegfrei_muster": _in_konfig('muster: "kontoführung"', "muster: {b}"),
    "belegfrei_begruendung": _in_konfig(
        'begruendung: "Bankentgelt"', "begruendung: {b}"
    ),
    "regel_name": _regeldatei(
        '- {name: {b}, muster: "ALPHA", soll_konto: "1200", haben_konto: "8400"}\n'
    ),
    "regel_muster": _regeldatei(
        '- {name: alpha, muster: {b}, soll_konto: "1200", haben_konto: "8400"}\n'
    ),
    "regeldatei_fehlerhaft": _regeldatei(
        '- {name: alpha, muster: "A", soll_konto: "1200", haben_konto: "8400", '
        "richtung: {b}}\n"
    ),
    "regeldatei_pfad": _pfad_der_regeldatei,
    "bankkonto_bezeichnung": _bankkonto(bezeichnung=BOESE),
    "bankkonto_provider": _bankkonto(provider=BOESE),
    "gelernte_regel": _gelernte_regel,
    "archiv": _archiv,
    "konfigurationsdatei": _konfigurationsdatei,
}


@pytest.mark.parametrize("stelle", sorted(FREITEXT_STELLEN))
def test_freitext_bleibt_an_jeder_stelle_eine_zeile(tmp_path, monkeypatch, stelle):
    """Nachprüfung P4c, code-m3 (gleiche Klasse wie sicher-4): ``eskalation_an`` ging
    roh ins Dokument — ein Zeilenumbruch begann eine eigene Zeile „# …“, die das PDF
    als Überschrift setzte; das Modell und andere Freitexte nur über ``_zelle`` (ESC,
    U+202E, U+2028 roh). Jede Stelle mit Text aus Datei, Datenbank oder Aufruf läuft
    über ``maskiere``: keine eingeschleuste Zeile, die Zeichen sichtbar, im PDF keine
    zusätzliche Überschrift."""
    monkeypatch.chdir(tmp_path)
    engine, fabrik = _fabrik(tmp_path)
    config, kw = FREITEXT_STELLEN[stelle](tmp_path, fabrik, monkeypatch)
    with fabrik() as s:
        text = erzeuge(s, config, **kw)
    engine.dispose()
    for zeichen in ("\x1b", "\u202e", "\u2028"):
        assert zeichen not in text, (stelle, repr(zeichen))
    assert "\n# Eingeschleust" not in text
    zeilen = [z for z in text.split("\n") if "Eingeschleust" in z]
    assert zeilen, f"{stelle} steht nicht im Dokument"
    sichtbar = SICHTBAR_ASCII if stelle == "postfach_ordner" else SICHTBAR
    for zeile in zeilen:
        assert sichtbar in zeile, (stelle, zeile)
    stuecke = _pdf_stuecke(als_pdf(text, tmp_path / "doku.pdf"))
    for teil, groesse in stuecke:
        assert not (teil.startswith("Eingeschleust") and groesse > 9), (stelle, teil)


def test_cli(tmp_path):
    engine, fabrik = _fabrik(tmp_path)
    config = _konfig(tmp_path / "accounti.yaml")
    ausgabe, pdf = tmp_path / "vd.md", tmp_path / "vd.pdf"
    r = CliRunner().invoke(
        app,
        [
            "verfahrensdoku",
            "--ausgabe",
            str(ausgabe),
            "--pdf",
            str(pdf),
            "--db",
            db_url(tmp_path),
            "--config",
            str(config),
        ],
    )
    assert r.exit_code == 0, r.output
    assert ausgabe.read_text("utf-8").startswith("# Verfahrensdokumentation")
    assert pdf.is_file()
    with fabrik() as s:
        (e,) = lade_journal(s, vorgang="verfahrensdoku_erstellt")
    assert e.bezug == fassung(ausgabe.read_text("utf-8"))
    engine.dispose()


@pytest.mark.parametrize(
    ("gewinnermittlung", "erwartet"),
    [("euer", "auch im Folgejahr"), ("bilanz", "desselben Geschäftsjahres")],
)
def test_buchungsdatum_nach_gewinnermittlung(tmp_path, gewinnermittlung, erwartet):
    """Befund N-12: Bei EÜR darf die spätere Eingangsrechnung ins Folgejahr."""
    engine, fabrik = _fabrik(tmp_path)
    config = _konfig(tmp_path / "accounti.yaml")
    config.write_text(
        config.read_text(encoding="utf-8")
        + f"abschluss:\n  gewinnermittlung: {gewinnermittlung}\n",
        encoding="utf-8",
    )
    with fabrik() as s:
        text = erzeuge(s, config, stand=date(2026, 10, 21))
    assert erwartet in " ".join(text.split())
    engine.dispose()


def test_benutzer_bei_falscher_systemdatenbank_und_je_gesellschaft(
    tmp_path, monkeypatch
):
    """Abschlussprüfung N-C: Zeigt die Systemdatenbank ins Leere, steht in der Doku
    nicht „keine Benutzer“, wenn die Datenbank zu einer Benutzerverwaltung gehört —
    und es entsteht keine leere SQLite-Datei. Die Benutzerliste zeigt nur die
    Rollen der aktiven Gesellschaft."""
    from datetime import datetime

    from accounti.db.repo_auth import setze_merker_einmal
    from accounti.models.auth import Rolle
    from tests.auth_hilfe import billige_hashes, lege_person_an

    billige_hashes(monkeypatch)
    engine, fabrik = _fabrik(tmp_path)
    config = _konfig(tmp_path / "accounti.yaml")
    fehlt = tmp_path / "gibt-es-nicht.db"
    with fabrik() as s:
        setze_merker_einmal(
            s,
            "benutzerverwaltung",
            '{"gesellschaft": "a", "system": "x"}',
            datetime.now(),
        )
        s.commit()
        text = erzeuge(s, config, system_db=f"sqlite:///{fehlt}", gesellschaft="a")
    assert "keine Benutzer eingerichtet" not in text
    assert "nicht lesbar" in text and "ACCOUNTI_SYSTEM_DB" in text
    assert not fehlt.exists()

    system = tmp_path / "system.db"
    s_engine, s_fabrik = session_factory(f"sqlite:///{system}")
    init_db(s_engine)
    with s_fabrik() as s:
        lege_person_an(s, "eva", Rolle.BUCHHALTER, gesellschaft="a")
        lege_person_an(s, "bob", Rolle.FREIGEBER, gesellschaft="b")
    s_engine.dispose()
    with fabrik() as s:
        text = erzeuge(s, config, system_db=f"sqlite:///{system}", gesellschaft="a")
    engine.dispose()
    assert "| eva | buchhalter (a) |" in text
    assert "bob" not in text


def test_gelernte_regeln_in_der_verfahrensdoku(tmp_path, monkeypatch):
    """Baustein 10b: Regeldatei der Gesellschaft, gelernte Regeln aus der Datenbank
    (aktiv, deaktiviert, Richtung, wer und wann) und der Schalter."""
    from accounti.klassifikation.lernen import deaktiviere, lerne_regex
    from accounti.models.kontierung import Richtung

    monkeypatch.chdir(tmp_path)
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "regeln.yaml").write_text(
        "- name: miete\n  muster: miete\n  soll_konto: '4210'\n  haben_konto: '1200'\n",
        encoding="utf-8",
    )
    engine, fabrik = _fabrik(tmp_path)
    config = tmp_path / "accounti.yaml"
    config.write_text("buchhaltung:\n  gelernte_regeln: pruefen\n", encoding="utf-8")
    with fabrik() as s:
        lerne_regex(
            s, "telekom", "telekom", "4920", "1200", 9, "jan", richtung=Richtung.AUSGABE
        )
        alt = lerne_regex(s, "aral", "aral", "4530", "1200", 9, "eva")
        deaktiviere(s, alt.id, "chef", "Privatwagen")
        s.commit()
        text = erzeuge(s, config, db_url="sqlite:///x.db", stand=date(2026, 10, 21))
    engine.dispose()
    assert "1 gelernte Regeln" in text and "1 eigenen Regeln" in text
    assert "gelernte_regeln: **pruefen**" in text
    assert "| telekom | /telekom/ | ausgabe | 4920 | 1200 | 9 | jan, " in text
    assert "deaktiviert (chef: Privatwagen)" in text
    assert "Kontierungsregeln lernen" in text  # Recht in der Rechtetabelle


def test_verfahrensdoku_nennt_regeln_ohne_richtung(tmp_path, monkeypatch):
    """Nachbesserung M3: Die Verfahrensdoku behauptet nicht mehr pauschal, gelernte
    Regeln gälten nur in ihrer Zahlungsrichtung — ``accounti lerne`` ohne
    ``--richtung`` gilt für Ein- und Ausgänge, und die Doku zählt solche Regeln."""
    from accounti.klassifikation.lernen import lerne_regex

    monkeypatch.chdir(tmp_path)
    engine, fabrik = _fabrik(tmp_path)
    with fabrik() as s:
        lerne_regex(s, "telekom", "telekom", "4920", "1200", 9, "jan")
        s.commit()
        text = erzeuge(
            s,
            tmp_path / "fehlt.yaml",
            db_url="sqlite:///x.db",
            stand=date(2026, 10, 21),
        )
    engine.dispose()
    assert "nur in der Zahlungsrichtung ihres Quellumsatzes" not in text
    assert "„beide“" in text and "aktiv sind 1 solche Regeln" in text
    assert "| telekom | /telekom/ | beide |" in text


def test_belegeingang_beschreibt_kanaele_und_dateipruefung_wie_sie_sind(tmp_path):
    """Gesamttest B03: Ordner → belege abholen (geprüft), Upload → belege import
    (Handimport, ungeprüft) — vorher vertauscht und „Prüfung je Kanal“ behauptet."""
    engine, fabrik = _fabrik(tmp_path)
    with fabrik() as s:
        text = erzeuge(s, _konfig(tmp_path / "accounti.yaml"), stand=date(2026, 10, 21))
    engine.dispose()
    zeile = next(z for z in text.splitlines() if z.startswith("| ordner"))
    assert "belege abholen --kanal ordner" in zeile
    zeile = next(z for z in text.splitlines() if z.startswith("| upload"))
    assert "belege import" in zeile
    assert "Dateiprüfung für E-Mail, Webhook, Connector und Ordner" in text
    assert "Handimport einzelner Dateien (accounti belege import) prüft" in text


def test_regelmuster_feld_und_aufbewahrung(tmp_path, monkeypatch):
    """Gesamttest Abschluss B10: das Muster stand als ``re.compile(…)`` im Dokument,
    das Feld fehlte; die Aufbewahrung nannte 10 Jahre ab Ende des Eingangsjahres —
    im Widerspruch zu ``betrieb aufbewahrung``."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "regeln.yaml").write_text(
        '- {name: alpha, muster: "ALPHA", feld: beide, soll_konto: "1200", '
        'haben_konto: "8400", steuer_schluessel: 3}\n',
        encoding="utf-8",
    )
    engine, fabrik = _fabrik(tmp_path)
    with fabrik() as s:
        text = erzeuge(s, _konfig(tmp_path / "accounti.yaml"))
    engine.dispose()
    kopf = "| Regel | Muster | Feld | Richtung | Soll | Haben | Schlüssel | Prüfen |"
    assert kopf in text
    assert "| alpha | ALPHA | beide | beide | 1200 | 8400 | 3 | nein |" in text
    assert "re.compile" not in text
    assert "Ende des Eingangsjahres" not in text
    assert "Aufbewahrung der Buchungsbelege 8 Jahre" in text
    assert "Rechnungen 8 Jahre (§ 14b Abs. 1 UStG)" in text
    assert "ab Schluss des Kalenderjahres des Belegdatums" in text
    assert "Bücher und Aufzeichnungen 10 Jahre" in text


def test_regelmuster_mit_senkrechtem_strich(tmp_path, monkeypatch):
    """Nachprüfung F, N6: ``|`` im Muster wurde in der Tabelle zu ``/`` — die
    dokumentierte Regel war eine andere als die angewandte (GoBD Rz. 151 ff.)."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "regeln.yaml").write_text(
        '- {name: porto, muster: "PORTO|BRIEFMARKE", feld: verwendungszweck, '
        'soll_konto: "4910", haben_konto: "1200"}\n',
        encoding="utf-8",
    )
    engine, fabrik = _fabrik(tmp_path)
    with fabrik() as s:
        text = erzeuge(s, _konfig(tmp_path / "accounti.yaml"))
    engine.dispose()
    zeile = "| porto | PORTO\\|BRIEFMARKE | verwendungszweck | beide | 4910 | 1200 |"
    assert zeile in text
    assert "PORTO/BRIEFMARKE" not in text
    pdf = als_pdf(text, tmp_path / "doku.pdf")
    inhalt = "".join(seite.extract_text() for seite in PdfReader(pdf).pages)
    assert "PORTO|BRIEFMARKE" in inhalt and "PORTO\\|" not in inhalt


def test_connector_adresse_ohne_zugangsdaten(tmp_path):
    """g5w-konten N1 (Runde 6): die Verfahrensdokumentation nannte netloc der
    ``basis_url`` — samt Benutzer und Passwort, wenn die Adresse sie trägt."""
    zusatz = (
        "  connectoren:\n    - name: portal\n      typ: json\n"
        "      basis_url: https://jan:sehr-geheim@portal.example:8443/api\n"
    )
    engine, fabrik = _fabrik(tmp_path)
    with fabrik() as s:
        text = erzeuge(
            s,
            _konfig(tmp_path / "accounti.yaml", zusatz_postfach=zusatz),
            stand=date(2026, 10, 21),
        )
    engine.dispose()
    zeile = next(z for z in text.splitlines() if z.startswith("| connector"))
    assert "portal.example:8443" in zeile
    assert "sehr-geheim" not in text and "jan:" not in zeile


@pytest.mark.parametrize(
    ("basis", "erwartet", "darf_nicht"),
    [
        ("https://alarm:Kassel#2026@portal.example/api", "json: portal.example |",
         "Kassel"),
        ("https://alarm:Wint3r?Sonne@portal.example/api", "json: portal.example |",
         "Wint3r"),
        ("https://alarm:1234#abc@portal.example:8443/api", "portal.example:8443",
         "1234"),
        # Runde 8 (g7w B7-2, B7-1)
        ("https://alarm:4711/Sonne@portal.example/api", "json: portal.example |",
         "4711"),
        ("https://portal.example?konto=rechnung@firma.example",
         "json: portal.example |", "firma.example"),
        ("https://bücher.example/api", "json: bücher.example |",
         "basis_url fehlerhaft"),
        # Folgepaket F (g8w B8-4): „@“ im Passwort vor „#“ — nicht eindeutig
        ("https://alarm:Qz7@Lm#x@portal.example/api",
         "json: (Adresse nicht eindeutig", "Qz7"),
    ],
    ids=["raute", "fragezeichen", "ziffern", "schraegstrich", "abfrage", "idn",
         "mehrdeutig"],
)  # fmt: skip
def test_connector_adresse_mit_unkodiertem_passwort(
    tmp_path, basis, erwartet, darf_nicht
):
    """g6w B-2 (Runde 7): „netloc.rpartition('@')“ nannte bei unkodiertem # oder ? im
    Passwort Benutzer und Passwortanfang („json: alarm:Kassel“)."""
    zusatz = (
        "  connectoren:\n    - name: portal\n      typ: json\n"
        f'      basis_url: "{basis}"\n'
    )
    engine, fabrik = _fabrik(tmp_path)
    with fabrik() as s:
        text = erzeuge(
            s,
            _konfig(tmp_path / "accounti.yaml", zusatz_postfach=zusatz),
            stand=date(2026, 10, 21),
        )
    engine.dispose()
    zeile = next(z for z in text.splitlines() if z.startswith("| connector"))
    assert erwartet in zeile, zeile
    assert darf_nicht not in text and "alarm" not in zeile


def test_connector_mit_ungueltiger_adresse_bricht_nicht_ab(tmp_path):
    """g6w B-4 (Runde 7): „https://[::1/api“ (Tippfehler) endete mit ValueError aus
    urlsplit, es entstand kein Dokument. Jetzt steht der Fehler im Dokument."""
    zusatz = (
        "  connectoren:\n    - name: portal\n      typ: json\n"
        '      basis_url: "https://[::1/api"\n'
    )
    engine, fabrik = _fabrik(tmp_path)
    with fabrik() as s:
        text = erzeuge(
            s,
            _konfig(tmp_path / "accounti.yaml", zusatz_postfach=zusatz),
            stand=date(2026, 10, 21),
        )
    engine.dispose()
    zeile = next(z for z in text.splitlines() if z.startswith("| connector"))
    assert "(Adresse fehlerhaft)" in zeile
    assert (
        "**Konfiguration belegkanaele.connectoren[portal].basis_url fehlerhaft:**"
        in text
    )
    assert "## 3" in text  # das Dokument geht weiter


def test_doku_liest_mandant_aus_der_datenbank(tmp_path):
    """G-M3 (Schritt 4): Hat ``mandant`` eine Version, nennen Kopf und Abschnitt 1 deren
    Namen — nicht den der Datei."""
    from accounti.db.repo_einstellungen import fuege_version_an
    from accounti.einstellungen.leser import DatenbankQuelle, mit_quelle

    konfig = _konfig(tmp_path / "accounti.yaml")
    engine, fabrik = _fabrik(tmp_path)
    with fabrik() as s:
        fuege_version_an(
            s,
            "mandant",
            {"name": "Galerie Datenbank KG", "ust_id": "DE999999999"},
            person="erika",
            grund="Probe",
            quelle="cli",
        )
        s.commit()
    with fabrik() as s, mit_quelle(DatenbankQuelle(db_url(tmp_path)), konfig):
        text = erzeuge(s, konfig, db_url=db_url(tmp_path))
    engine.dispose()
    assert "# Verfahrensdokumentation — Galerie Datenbank KG" in text
    assert "- **Unternehmen:** Galerie Datenbank KG" in text
    assert "Galerie Muster GmbH" not in text


# --- Zum Stichtag (Baustein 10c P4c, Schritt 15: A51, AK34, N2, D6, G-M4) -----------

ALT = datetime(2026, 3, 1, 10, 0)
NEU = datetime(2026, 6, 1, 10, 0)
ANHANG = "## Anhang: Änderungen der Einstellungen"
GEMISCHT = (
    "Einstellungen zum Stichtag; Benutzer, Rollen und Mengenangaben nach heutigem "
    "Stand der Datenbank"
)
QUELLEN = "- **Einstellungen (Quelle je Abschnitt):**"


def _version(fabrik, abschnitt, daten, am, **kw):
    """Eine Version mit festem Zeitpunkt — roh, wie sie in der Datenbank steht."""
    from accounti.db.repo_einstellungen import fuege_version_an

    werte = {"person": "jan", "grund": "Probe", "quelle": "cli"} | kw
    with fabrik() as s:
        fuege_version_an(s, abschnitt, daten, jetzt=am, **werte)
        s.commit()


def _zwei_versionen(tmp_path):
    """``mandant`` in der Datei „Galerie Muster GmbH“, Version 1 (01.03.2026) „Galerie
    Alt KG“, Version 2 (01.06.2026) „Galerie Neu KG“."""
    engine, fabrik = _fabrik(tmp_path)
    config = _konfig(tmp_path / "accounti.yaml")
    _version(
        fabrik,
        "mandant",
        {"name": "Galerie Alt KG", "ust_id": "DE999999999"},
        ALT,
        grund="Umfirmierung",
    )
    _version(
        fabrik,
        "mandant",
        {"name": "Galerie Neu KG", "ust_id": "DE999999999"},
        NEU,
        person="erika",
        grund="Gesellschafterwechsel",
        antrag_id=7,
    )
    return engine, fabrik, config


def _anhang(text: str) -> str:
    assert ANHANG in text
    return text.split(ANHANG, 1)[1]


def _zeile(text: str, anfang: str) -> str:
    return next(z for z in text.splitlines() if z.startswith(anfang))


def test_stichtag_vor_aenderung_alter_wert(tmp_path):
    """AK34: Zum Stichtag zwischen zwei Versionen gilt die ältere — in Kopf und
    Abschnitt 1; die spätere Version steht weder dort noch im Anhang."""
    engine, fabrik, config = _zwei_versionen(tmp_path)
    with fabrik() as s:
        text = erzeuge(s, config, db_url=db_url(tmp_path), stand=date(2026, 4, 15))
    engine.dispose()
    assert "# Verfahrensdokumentation — Galerie Alt KG" in text
    assert "- **Unternehmen:** Galerie Alt KG" in text
    assert "Stand: 15.04.2026" in text
    assert "Galerie Neu KG" not in text and "Galerie Muster GmbH" not in text
    anhang = _anhang(text)
    assert (
        '| 01.03.2026 10:00 | mandant v1 | name | — → "Galerie Alt KG" | jan | '
        "Umfirmierung | cli | — |"
    ) in anhang
    assert "Gesellschafterwechsel" not in anhang and "mandant v2" not in anhang


def test_stichtag_nach_aenderung_neuer_wert(tmp_path):
    """AK34: Zum Stichtag nach der Änderung gilt die neue Version; der Anhang nennt
    beide Versionen — je geändertes Feld alt → neu, Person, Grund, Quelle, Antrag."""
    engine, fabrik, config = _zwei_versionen(tmp_path)
    with fabrik() as s:
        text = erzeuge(s, config, db_url=db_url(tmp_path), stand=date(2026, 7, 1))
    engine.dispose()
    assert "# Verfahrensdokumentation — Galerie Neu KG" in text
    assert "- **Unternehmen:** Galerie Neu KG" in text
    anhang = _anhang(text)
    kopf = "| Datum | Abschnitt | Feld | alt → neu | Person | Grund | Quelle | Antrag |"
    assert kopf in anhang
    assert '| mandant v1 | ust_id | — → "DE999999999" | jan |' in anhang
    assert (
        '| 01.06.2026 10:00 | mandant v2 | name | "Galerie Alt KG" → "Galerie Neu KG" '
        "| erika | Gesellschafterwechsel | cli | Antrag 7 |"
    ) in anhang
    # unverändert in Version 2: keine Zeile; alt vor neu (zeitlich)
    assert anhang.count("| mandant v2 |") == 1
    assert anhang.index("mandant v1") < anhang.index("mandant v2")


def test_stichtag_vor_der_ersten_version_gilt_die_datei(tmp_path):
    """Grenzen: Vor der ersten Version gilt die Datei — mit ihrem heutigen Stand, sie
    hat keinen eigenen Verlauf; das sagt der Anhang."""
    engine, fabrik, config = _zwei_versionen(tmp_path)
    with fabrik() as s:
        text = erzeuge(s, config, stand=date(2026, 2, 1))
    engine.dispose()
    assert "# Verfahrensdokumentation — Galerie Muster GmbH" in text
    assert "Galerie Alt KG" not in text and "Galerie Neu KG" not in text
    assert "mandant: Datei" in _zeile(text, QUELLEN)
    anhang = " ".join(_anhang(text).split())
    assert "_(keine)_" in anhang
    assert "die Datei hat keinen eigenen Verlauf" in anhang
    assert 'accounti einstellungen uebernehmen --aus-datei --grund "Ausgangsstand"' in (
        anhang
    )


def test_anhang_aenderungen_ohne_geheimnisse(tmp_path):
    """AK34: Vor und nach der Änderung mit Anhang — ohne Geheimnisse (Geheimfelder,
    Passwörter in Adressen, Werte unter Schlüsseln, die nach Geheimnis klingen)."""
    engine, fabrik = _fabrik(tmp_path)
    config = _konfig(tmp_path / "accounti.yaml")
    _version(
        fabrik,
        "versand",
        {
            "smtp": {
                "host": "smtp.galerie.example",
                "passwort": "Smtp-Geheim-1",  # Geheimfeld: fällt heraus
                "zugang_token": "Pfad-Geheim",  # Schlüssel klingt nach Geheimnis
            }
        },
        ALT,
    )
    _version(
        fabrik,
        "aufgaben",
        {"benachrichtigung": {"webhook": {"url": "https://hooks.example/Hook-Geheim"}}},
        ALT,
    )
    _version(
        fabrik,
        "belegkanaele",
        {
            "connectoren": [
                {
                    "name": "portal",
                    "typ": "json",
                    "basis_url": "https://jan:Url-Geheim@portal.example/api"
                    "?token=Token-Geheim",
                    "kopfzeilen": {"Authorization": "Bearer Kopf-Geheim"},
                }
            ]
        },
        NEU,
    )
    with fabrik() as s:
        vorher = erzeuge(s, config, stand=date(2026, 4, 15))
        nachher = erzeuge(s, config, stand=date(2026, 7, 1))
    engine.dispose()
    for text in (vorher, nachher):
        anhang = _anhang(text)
        assert "| versand v1 | smtp.host | — → " in anhang
        for geheim in ("Smtp-Geheim", "Hook-Geheim", "Url-Geheim", "Token-Geheim"):
            assert geheim not in text, geheim
        assert "Kopf-Geheim" not in text and "Pfad-Geheim" not in text
        assert '| versand v1 | smtp.zugang_token | — → "***" |' in anhang
        assert "smtp.passwort" not in anhang and "webhook.url" not in anhang
    assert "belegkanaele" not in _anhang(vorher)
    anhang = _anhang(nachher)
    assert "| belegkanaele v1 | connectoren |" in anhang
    assert "portal.example" in anhang and "***" in anhang


def test_anhang_laesst_texte_ohne_passwort(tmp_path):
    """Prüfung P4c verhalten-2/sicher-3: Im Anhang stehen Mahntexte und Adressen
    ohne Passwort unverändert (vorher bis zum letzten „@“ als *** — ein anderer
    Kundentext als der eingestellte); Passwörter in Adressen als ***."""
    from tests.test_einstellungen_export import GESCHWAERZT, UNVERAENDERT

    engine, fabrik = _fabrik(tmp_path)
    config = _konfig(tmp_path / "accounti.yaml")
    texte = [*UNVERAENDERT, *(a for a, _ in GESCHWAERZT)]
    stufen = [
        {"name": f"s{i}", "ab_tagen": 5 + i, "text": t} for i, t in enumerate(texte)
    ]
    _version(fabrik, "mahnwesen", {"stufen": stufen}, ALT)
    with fabrik() as s:
        text = erzeuge(s, config)
    engine.dispose()
    zeile = _zeile(_anhang(text), "| 01.03.2026 10:00 | mahnwesen v1 | stufen |")
    # wie die Zelle sie zeigt (JSON: ein Zeilenumbruch als \n, nicht als Umbruch)
    for t in UNVERAENDERT:
        assert json.dumps(t, ensure_ascii=False) in zeile, t
    for _, erwartet in GESCHWAERZT:
        assert json.dumps(erwartet, ensure_ascii=False) in zeile, erwartet
    for geheim in ("geheim", "keygeheim", "aB3/xY", "Sommer", "heim1", "heim 1"):
        assert geheim not in text, geheim


def test_anhang_schwaerzt_deutsche_namen_und_code(tmp_path):
    """Prüfung P4c sicher-2: Der Anhang schwärzt wie der Export — Werte unter
    ``zugang``, ``sig``, ``pin``, ``schlüssel`` und ``code=`` einer Adresse; ein
    fachlicher Schlüssel (BU-Schlüssel) bleibt ein Wert."""
    engine, fabrik = _fabrik(tmp_path)
    config = _konfig(tmp_path / "accounti.yaml")
    _version(
        fabrik,
        "belegkanaele",
        {
            "connectoren": [
                {
                    "name": "portal",
                    "typ": "json",
                    "basis_url": "https://api.portal.example/v1"
                    "?access_token=TOK-GEHEIM&code=AZCODE&s=1",
                    "kopfzeilen": {"X-Zugang": "HDRGEHEIM"},
                    "liste": {"pfad": "/docs", "parameter": {"sig": "SIG-GEHEIM"}},
                }
            ]
        },
        ALT,
    )
    _version(
        fabrik,
        "buchhaltung",
        {"eigen": {"pin": "9876", "api_schluessel": "SCHL-GEHEIM", "bu_schluessel": 9}},
        ALT,
    )
    with fabrik() as s:
        text = erzeuge(s, config)
    engine.dispose()
    for geheim in ("TOK-GEHEIM", "AZCODE", "HDRGEHEIM", "SIG-GEHEIM", "9876"):
        assert geheim not in text, geheim
    assert "SCHL-GEHEIM" not in text
    anhang = _anhang(text)
    assert "access_token=***&code=***&s=1" in anhang
    assert '"X-Zugang": "***"' in anhang and '"sig": "***"' in anhang
    assert "| buchhaltung v1 | eigen.bu_schluessel | — → 9 |" in anhang
    assert '| buchhaltung v1 | eigen.pin | — → "***" |' in anhang


def test_anhang_maskiert_freitext(tmp_path):
    """Person, Grund und Werte stehen ohne Steuer- und Bidi-Zeichen im Dokument
    (sichtbar als Escape, wie die CLI seit P4b); ``|`` bricht die Tabelle nicht.
    Auch die Kopfdaten des Unternehmens aus der Datei (Prüfung P4c tests-3)."""
    engine, fabrik = _fabrik(tmp_path)
    config = _konfig(tmp_path / "accounti.yaml")
    kopf = (
        'mandant:\n  name: "Galerie\u202eKG"\n  ust_id: "DE\u202e999"\n'
        '  steuernummer: "12/\u202e345"\n'
        '  anschrift: {strasse: "Weg\u202e3", plz: "24\u202e103", ort: "Ki\u202eel"}\n'
    )
    rest = config.read_text("utf-8").split("\nbuchhaltung:", 1)[1]
    config.write_text(f"{kopf}buchhaltung:{rest}", encoding="utf-8")
    _version(
        fabrik,
        "zahlung",
        {"vier_augen": True, "freigeber": ["chef\u202eX"]},
        ALT,
        person="eva\u202eX",
        grund="Zeile1\nZeile2 | \x1b[31mrot",
    )
    with fabrik() as s:
        schliesse(s, "2026-08", "erika\u202eX")  # Person in der Tabelle der Perioden
        s.commit()
        text = erzeuge(s, config)
    engine.dispose()
    assert "\u202e" not in text and "\x1b" not in text  # nirgends im Dokument
    assert "# Verfahrensdokumentation — Galerie\\u202eKG" in text
    assert "- **Unternehmen:** Galerie\\u202eKG" in text
    assert "- **Anschrift:** Weg\\u202e3, 24\\u202e103 Ki\\u202eel" in text
    assert "- **USt-IdNr.:** DE\\u202e999 · **Steuernummer:** 12/\\u202e345" in text
    assert "freigeben dürfen chef\\u202eX" in text
    assert "erika\\u202eX" in _zeile(text, "| 2026-08 |")
    anhang = _anhang(text)
    assert "eva\\u202eX" in anhang and "chef\\u202eX" in anhang
    assert "Zeile1\\nZeile2 \\| \\x1b[31mrot" in anhang
    assert "\u202e" not in _zeile(text, QUELLEN)
    assert "zahlung: Datenbank v1 vom 01.03.2026 (eva\\u202eX)" in _zeile(text, QUELLEN)


def test_maskiert_freitext_an_allen_stellen(tmp_path, monkeypatch):
    """Prüfung P4c tests-2: Jede Stelle mit Freitext zeigt Bidi-Zeichen als Escape —
    Titel (Name aus einer Version), Rollen und Personen (2.4), gelernte Regel (wer
    angelegt bzw. deaktiviert hat, Grund), Grund und Person einer wieder geöffneten
    Periode (2.6), Person der Änderungshistorie (4) und Person und Grund einer
    Änderung der Standards (Anhang)."""
    from accounti.einstellungen.dienst import VORGANG_STANDARDS
    from accounti.klassifikation.lernen import deaktiviere, lerne_regex
    from accounti.pruefung.journal import schreibe
    from accounti.pruefung.perioden import oeffne

    monkeypatch.chdir(tmp_path)
    engine, fabrik = _fabrik(tmp_path)
    config = _konfig(tmp_path / "accounti.yaml")
    config.write_text(
        config.read_text("utf-8").replace(
            "buchhaltung: [jan, erika]", '"buch\u202ehaltung": ["j\u202ean", erika]'
        ),
        encoding="utf-8",
    )
    _version(fabrik, "mandant", {"name": "Galerie\u202eDB"}, ALT)
    with fabrik() as s:
        lerne_regex(s, "telekom", "telekom", "4920", "1200", 9, "jan\u202eR")
        alt = lerne_regex(s, "aral", "aral", "4530", "1200", 9, "eva")
        deaktiviere(s, alt.id, "chef\u202eD", "Privat\u202eG")
        schliesse(s, "2026-08", "erika")
        s.commit()
        oeffne(s, "2026-08", "erika\u202eO", "Grund\u202eP")
        historie = schreibe(
            s,
            "verfahrensdoku_erstellt",
            "verfahrensdoku",
            "0123456789abcdef",
            nachher={"datei": "vd.md"},
            bezug="0123456789abcdef" * 4,
            person="pruef\u202eH",
        )
        for vorher, nachher in ((None, 0.95), (0.95, 0.9)):  # Ausgang, Änderung
            schreibe(
                s,
                VORGANG_STANDARDS,
                "einstellungsstandard",
                "llm",
                vorher={"auto_buchen_schwelle": vorher},
                nachher={"auto_buchen_schwelle": nachher},
                grund="Programm\u202eS",
                person="accounti\u202eS",
            )
        s.commit()
        text = erzeuge(s, config)
    engine.dispose()
    assert historie is not None
    assert "\u202e" not in text  # nirgends im Dokument
    assert "# Verfahrensdokumentation — Galerie\\u202eDB" in text
    assert "| buch\\u202ehaltung | j\\u202ean, erika |" in text
    assert "| telekom | /telekom/ | beide | 4920 | 1200 | 9 | jan\\u202eR, " in text
    assert "deaktiviert (chef\\u202eD: Privat\\u202eG)" in text
    periode = _zeile(text, "| 2026-08 |")
    assert "erika\\u202eO" in periode and periode.endswith("| Grund\\u202eP |")
    assert "pruef\\u202eH" in _zeile(text, f"| {historie.nr} |")
    assert (
        "| llm | auto_buchen_schwelle | 0.95 → 0.9 | accounti\\u202eS | "
        "Programm\\u202eS | Standard (Programmstand) | — |"
    ) in _anhang(text)


def test_anhang_maskiert_feldnamen(tmp_path, monkeypatch):
    """Prüfung P4c verhalten-4: Auch der Feldname im Anhang ist Freitext — ein
    Rollenname (Schlüssel, den der Dienst frei annimmt) mit Bidi- und Escape-Zeichen
    steht als Escape da, wie in der Tabelle 2.4; ebenso die Felder der Standards."""
    import accounti.einstellungen.dienst as dienst
    from accounti.einstellungen.dienst import Bestaetigung, setze_feld
    from accounti.einstellungen.leser import DatenbankQuelle, mit_quelle

    def standards(wert: int) -> None:
        monkeypatch.setattr(
            dienst, "standards", lambda: {"llm": {"neu\u202eY\x1b[2J": wert}}
        )

    engine, fabrik = _fabrik(tmp_path)
    config = _konfig(tmp_path / "accounti.yaml")
    standards(1)  # Ausgangsstand, beim Setzen festgehalten
    with mit_quelle(DatenbankQuelle(db_url(tmp_path))), fabrik() as s:
        setze_feld(
            s,
            config,
            "aufgaben.rollen",
            {"chef\u202eX\x1b[2J": ["eva"]},
            grund="Probe",
            quelle="cli",
            bestaetigung=Bestaetigung(k2=True, verfahren="ohne_benutzer"),
            berechtigte=lambda recht: None,
            person="jan",
        )
        s.commit()
    standards(2)  # ein Feld der Standards ändert sich
    with fabrik() as s:
        dienst.halte_standards_fest(s)
        s.commit()
    with fabrik() as s:
        text = erzeuge(s, config)
    engine.dispose()
    assert "\u202e" not in text and "\x1b" not in text  # nirgends im Dokument
    assert "| chef\\u202eX\\x1b[2J | eva |" in text  # Tabelle 2.4
    anhang = _anhang(text)
    assert '| aufgaben v1 | rollen.chef\\u202eX\\x1b[2J | — → ["eva"] | jan |' in anhang
    assert "| llm | neu\\u202eY\\x1b[2J | 1 → 2 | accounti |" in anhang


def test_anhang_nennt_standardaenderung(tmp_path, monkeypatch):
    """D6, G-M4: Geänderte Standards des Programms (``einstellung_standards``) stehen
    im Anhang als „Standard (Programmstand)“ — ein Eintrag vor dem Stichtag erscheint,
    zum Stichtag davor nicht. Der Ausgangsstand ist eine Zeile, keine Tabelle."""
    import accounti.einstellungen.dienst as dienst

    engine, fabrik = _fabrik(tmp_path)
    config = _konfig(tmp_path / "accounti.yaml")
    _version(fabrik, "mandant", {"name": "Galerie Alt KG"}, ALT)
    for schwelle in (0.95, 0.9):
        monkeypatch.setattr(
            dienst,
            "standards",
            lambda w=schwelle: {
                "llm": {"auto_buchen_schwelle": w, "modell": "m"},
                "kasse": {"konto": "1000"},
            },
        )
        with fabrik() as s:
            dienst.halte_standards_fest(s)
            s.commit()
    heute = date.today()
    with fabrik() as s:
        jetzt = erzeuge(s, config, stand=heute)
        gestern = erzeuge(s, config, stand=heute - timedelta(days=1))
    engine.dispose()
    anhang = _anhang(jetzt)
    assert (
        "| llm | auto_buchen_schwelle | 0.95 → 0.9 | accounti | Programmstand | "
        "Standard (Programmstand) | — |"
    ) in anhang
    assert "| llm | modell |" not in anhang and "| kasse |" not in anhang
    ausgang = _zeile(anhang.lstrip("\n"), "Ausgangsstand der Standards")
    assert f"{heute:%d.%m.%Y}: kasse, llm" in ausgang
    anhang = _anhang(gestern)
    assert "| Standard (Programmstand) |" not in anhang
    assert "Ausgangsstand der Standards" not in anhang
    assert "mandant v1" in anhang


def test_quelle_je_abschnitt(tmp_path):
    """Die Zeile „Einstellungen: Quelle je Abschnitt“ nennt zum Stichtag Datenbank
    (Version, Datum, Person), Datei, Festlegung oder Standard — eine Festlegung trotz
    Version bis zum Stichtag mit dieser Version (Prüfung P4c fach-3)."""
    engine, fabrik, config = _zwei_versionen(tmp_path)
    with config.open("a", encoding="utf-8") as datei:
        datei.write("einstellungen:\n  festgelegt: [zahlung, pruefung]\n")
    _version(fabrik, "zahlung", {"vier_augen": False}, ALT)
    with fabrik() as s:
        nachher = _zeile(erzeuge(s, config, stand=date(2026, 7, 1)), QUELLEN)
        text = erzeuge(s, config, stand=date(2026, 4, 15))
        vorher = _zeile(text, QUELLEN)
    engine.dispose()
    # der Kopf nennt nur festgelegte Abschnitte, nicht die aus der Datenbank
    kopf = " ".join(text.split("## 1 ")[0].split())
    assert (
        "obwohl zum Stichtag eine Datenbank-Version vorlag: zahlung (Version 1) —"
        in (kopf)
    )
    assert "mandant: Datenbank v2 vom 01.06.2026 (erika)" in nachher
    assert "mandant: Datenbank v1 vom 01.03.2026 (jan)" in vorher
    for zeile in (vorher, nachher):
        assert "buchhaltung: Datei" in zeile
        assert "pruefung: Datei, festgelegt" in zeile
        assert (
            "zahlung: heute in der Datei festgelegt — zum Stichtag lag "
            "Datenbank-Version 1 vor (siehe Anhang)"
        ) in zeile
        assert "kasse: Standard" in zeile
        assert "database" not in zeile and "einrichtung" not in zeile


def test_stichtag_kennzeichnet_heute_festgelegte_abschnitte(tmp_path):
    """Prüfung P4c fach-3: Legt die Datei einen Abschnitt heute fest, zeigt die
    Verfahrensdokumentation zum Stichtag deren heutigen Stand (seit wann festgelegt
    ist, weiß accounti nicht) — lag zum Stichtag eine Version vor, sagt das die Quelle
    je Abschnitt, und der Kopf nennt den Fall; der Anhang widerspricht nicht."""
    engine, fabrik = _fabrik(tmp_path)
    config = _konfig(tmp_path / "accounti.yaml")
    config.write_text(
        config.read_text("utf-8").replace("Galerie Muster GmbH", "Galerie Datei GmbH")
        + "einstellungen:\n  quelle: datei\n",
        encoding="utf-8",
    )
    _version(fabrik, "mandant", {"name": "Galerie Alt KG"}, ALT, grund="Umfirmierung")
    _version(fabrik, "elster", {"voranmeldungszeitraum": "monat"}, NEU)
    with fabrik() as s:
        damals = erzeuge(s, config, stand=date(2026, 4, 15))
        davor = erzeuge(s, config, stand=date(2026, 2, 1))
    engine.dispose()
    # Werte wie heute (die Datei), aber gekennzeichnet
    assert "# Verfahrensdokumentation — Galerie Datei GmbH" in damals
    quellen = _zeile(damals, QUELLEN)
    assert (
        "mandant: heute in der Datei festgelegt — zum Stichtag lag Datenbank-Version "
        "1 vor (siehe Anhang)"
    ) in quellen
    assert "buchhaltung: Datei, festgelegt" in quellen  # ohne Version: wie bisher
    assert "elster: Datei, festgelegt" in quellen  # Version erst nach dem Stichtag
    kopf = " ".join(damals.split("## 1 ")[0].split())
    assert GEMISCHT in kopf
    assert (
        "auch für Abschnitte, die die Datei heute festlegt, obwohl zum Stichtag eine "
        "Datenbank-Version vorlag: mandant (Version 1)"
    ) in kopf
    anhang = " ".join(_anhang(damals).split())
    assert '| 01.03.2026 10:00 | mandant v1 | name | — → "Galerie Alt KG" |' in anhang
    assert (
        "Legt die Datei heute einen Abschnitt fest (einstellungen.quelle: datei bzw. "
        "einstellungen.festgelegt), zeigt dieses Dokument für ihn den heutigen Stand "
        "der Datei"
    ) in anhang
    # vor der ersten Version: nichts übergangen, kein Hinweis
    assert "mandant: Datei, festgelegt" in _zeile(davor, QUELLEN)
    assert "obwohl zum Stichtag" not in " ".join(davor.split())


def test_stichtag_ohne_db_url_aus_der_sitzung(tmp_path):
    """N2: Ohne ``db_url`` und ohne Stand des Aufrufers liest ``erzeuge`` die
    Versionen der Datenbank der Sitzung — zum Stichtag."""
    engine, fabrik, config = _zwei_versionen(tmp_path)
    with fabrik() as s:
        damals = erzeuge(s, config, stand=date(2026, 4, 15))
        heute = erzeuge(s, config)
    engine.dispose()
    assert "- **Unternehmen:** Galerie Alt KG" in damals
    assert "- **Unternehmen:** Galerie Neu KG" in heute


@pytest.mark.parametrize(
    "angabe", [None, "postgresql+psycopg://jan:Db-Geheim-4711@db.example:5432/x"]
)
def test_datenbanksystem_aus_der_sitzung(tmp_path, angabe):
    """Das Datenbanksystem (und der SQLite-Trigger des Journals) kommt aus der
    gebundenen Engine — die Quelle der Versionen ist die Sitzung, nicht ``db_url``;
    ohne Angabe also nicht „unbekannt“, mit einer anderen Angabe nicht deren System.
    Nie Adresse oder Passwort."""
    engine, fabrik = _fabrik(tmp_path)
    config = _konfig(tmp_path / "accounti.yaml")
    with fabrik() as s:
        text = erzeuge(s, config, db_url=angabe)
    engine.dispose()
    software = _zeile(text, "- **Software:**")
    assert software.endswith("Datenbank sqlite"), software
    assert "ORM-Sperre, SQLite-Trigger" in _zeile(text, "- **Journal:**")
    for geheim in ("Db-Geheim", "db.example", "jan:", "postgresql"):
        assert geheim not in text, geheim


@pytest.mark.parametrize("dialekt", ["postgresql", "mysql"])
def test_sqlite_trigger_nur_unter_sqlite(tmp_path, monkeypatch, dialekt):
    """Nachprüfung der Nachbesserung (Runde 3), pg-test: Lokal läuft kein
    PostgreSQL — damit der Zweig auch hier geprüft ist, täuscht dieser Test das
    Datenbanksystem der Sitzung vor (``_Doku.dialekt``): „Datenbank …“ mit dessen
    Namen, im Journal nur die ORM-Sperre. Der echte Lauf ist
    ``test_datenbanksystem_postgresql`` (PostgreSQL-Strecke der CI)."""
    from accounti.pruefung import verfahrensdoku

    monkeypatch.setattr(verfahrensdoku._Doku, "dialekt", property(lambda self: dialekt))
    engine, fabrik = _fabrik(tmp_path)
    config = _konfig(tmp_path / "accounti.yaml")
    with fabrik() as s:
        text = erzeuge(s, config)
    engine.dispose()
    assert _zeile(text, "- **Software:**").endswith(f"Datenbank {dialekt}")
    journal = _zeile(text, "- **Journal:**")
    assert "(ORM-Sperre)" in journal and "SQLite" not in journal, journal


@mit_postgresql
def test_datenbanksystem_postgresql(tmp_path, pg_datenbank):
    """Nachprüfung P4c: dasselbe unter PostgreSQL — „Datenbank postgresql“, im Journal
    kein SQLite-Trigger (nur die ORM-Sperre), mit und ohne Angabe der Adresse; nie
    Adresse, Benutzer oder Passwort."""
    from sqlalchemy import make_url

    url = pg_datenbank()
    engine, fabrik = session_factory(url)
    init_db(engine)
    config = _konfig(tmp_path / "accounti.yaml")
    teile = make_url(url)
    for angabe in (None, url):
        with fabrik() as s:
            text = erzeuge(s, config, db_url=angabe)
        software = _zeile(text, "- **Software:**")
        assert software.endswith("Datenbank postgresql"), software
        journal = _zeile(text, "- **Journal:**")
        assert "(ORM-Sperre)" in journal and "SQLite" not in journal, journal
        geheim = [url, f"{teile.host}:", str(teile.database), f"{teile.username}:"]
        if teile.password:
            geheim += [f":{teile.password}@", str(teile.password)]
        for wert in geheim:
            assert wert not in text, "Adresse oder Zugangsdaten im Dokument"
    engine.dispose()


def test_stichtag_gilt_auch_unter_dem_stand_des_befehls(tmp_path):
    """Die CLI bindet den Stand des Befehls an die Datenbank (ohne Stichtag) — der
    Stichtag gilt trotzdem; die Grenzen des Befehls bleiben (D5: die Konfiguration
    einer anderen Gesellschaft ist gesperrt)."""
    from accounti.einstellungen.leser import (
        DatenbankQuelle,
        EinstellungsquelleFehlt,
        neuer_stand,
    )

    engine, fabrik, config = _zwei_versionen(tmp_path)
    fremd = _konfig(tmp_path / "b.yaml")
    with neuer_stand(fremde_pfade=frozenset({str(fremd.resolve())})) as stand:
        stand.binde(DatenbankQuelle(db_url(tmp_path)), kuerzel="a")
        with fabrik() as s:
            text = erzeuge(s, config, db_url=db_url(tmp_path), stand=date(2026, 4, 15))
            with pytest.raises(EinstellungsquelleFehlt, match="anderen Gesellschaft"):
                erzeuge(s, fremd, stand=date(2026, 4, 15))
    engine.dispose()
    assert "- **Unternehmen:** Galerie Alt KG" in text


def test_kopf_kennzeichnet_gemischten_stand(tmp_path):
    """N2: Liegt der Stichtag vor heute, sagt der Kopf, was zum Stichtag gilt und was
    nach heutigem Stand — sonst mischte das Dokument unbemerkt zwei Stände."""
    engine, fabrik = _fabrik(tmp_path)
    config = _konfig(tmp_path / "accounti.yaml")
    with fabrik() as s:
        frueher = erzeuge(s, config, stand=date.today() - timedelta(days=1))
        heute = erzeuge(s, config)
    engine.dispose()
    kopf = " ".join(frueher.split(ANHANG)[0].split("## 1 ")[0].split())
    assert GEMISCHT in kopf
    assert "Konfigurationsdatei" in kopf  # auch sie zeigt den heutigen Stand
    assert GEMISCHT not in " ".join(heute.split())


def test_vier_augen_zeilen(tmp_path):
    """AK100: Neben der Zeile der Zahlungsläufe steht die der Steuermeldungen — zum
    Stichtag (Version von ``elster.vier_augen`` am 01.06.2026)."""
    engine, fabrik = _fabrik(tmp_path)
    config = _konfig(tmp_path / "accounti.yaml")
    _version(fabrik, "elster", {"vier_augen": True}, NEU)
    with fabrik() as s:
        vorher = erzeuge(s, config, stand=date(2026, 4, 15))
        nachher = erzeuge(s, config, stand=date(2026, 7, 1))
    engine.dispose()
    steuer = "Steuermeldungen (Umsatzsteuer-Voranmeldung, Dauerfristantrag): "
    for text, ja_nein in ((vorher, "nein"), (nachher, "ja")):
        zeilen = text.splitlines()
        zahlung = zeilen.index(_zeile(text, "Zahlungsläufe: Vier-Augen-Prinzip ja"))
        assert zeilen[zahlung + 2].startswith(f"{steuer}Vier-Augen-Prinzip {ja_nein}")
    assert "zwei Freigaben derselben Werte von zwei Personen" in nachher
    assert "Steuermeldungen freigeben" in nachher


def test_stichtag_in_der_zukunft_abgewiesen(tmp_path):
    """Ein Stichtag nach heute beschriebe einen Stand, den es noch nicht gibt —
    abgewiesen statt eines Dokuments mit heutigen Werten unter künftigem Datum."""
    engine, fabrik = _fabrik(tmp_path)
    config = _konfig(tmp_path / "accounti.yaml")
    with fabrik() as s, pytest.raises(ValueError, match="liegt in der Zukunft"):
        erzeuge(s, config, stand=date.today() + timedelta(days=1))
    engine.dispose()


def test_stichtag_vor_jeder_buchung(tmp_path):
    """Ein Stichtag vor der ersten Buchung und Version: ein Dokument mit den Werten der
    Datei (Periodenwerte für das Jahr des Stichtags), Kopf mit dem gemischten Stand,
    Anhang ohne Einträge."""
    from accounti.db.repository import speichere_buchung
    from tests.pruefung_hilfe import buchung

    engine, fabrik = _fabrik(tmp_path)
    config = _konfig(tmp_path / "accounti.yaml")
    with config.open("a", encoding="utf-8") as datei:
        datei.write("elster:\n  voranmeldungszeitraum: {2026: quartal, 2027: monat}\n")
    _version(fabrik, "mandant", {"name": "Galerie Alt KG"}, ALT)
    with fabrik() as s:
        speichere_buchung(s, buchung(tag=date(2026, 8, 3)))
        s.commit()
        text = erzeuge(s, config, stand=date(2020, 1, 1))
    engine.dispose()
    assert "Stand: 01.01.2020" in text
    assert GEMISCHT in " ".join(text.split())
    assert "- **Unternehmen:** Galerie Muster GmbH" in text
    assert "Umsatzsteuer-Voranmeldung:** vierteljährlich" in text  # frühester Wert
    assert "_(keine)_" in _anhang(text)


def test_cli_stichtag(tmp_path):
    """``accounti verfahrensdoku --stichtag``: Dokument zum Stichtag, Fassung mit
    Stichtag im Journal und in der Änderungshistorie; ungültig oder in der Zukunft:
    Exit 1 ohne Dokument und ohne Journaleintrag."""
    import json

    import click

    engine, fabrik, config = _zwei_versionen(tmp_path)
    ausgabe = tmp_path / "vd.md"
    basis = ["verfahrensdoku", "--ausgabe", str(ausgabe), "--db", db_url(tmp_path)]
    basis += ["--config", str(config)]
    runner = CliRunner()
    r = runner.invoke(app, [*basis, "--stichtag", "2026-04-15"])
    assert r.exit_code == 0, r.output
    erste = ausgabe.read_text("utf-8")
    assert "Stand: 15.04.2026" in erste and "Galerie Alt KG" in erste
    with fabrik() as s:
        (e,) = lade_journal(s, vorgang="verfahrensdoku_erstellt")
    assert e.bezug == fassung(erste)
    assert json.loads(e.nachher or "{}")["stichtag"] == "2026-04-15"
    ausgabe.unlink()
    for falsch, meldung in (
        ("morgen", "kein Datum"),
        ((date.today() + timedelta(days=1)).isoformat(), "liegt in der Zukunft"),
    ):
        r = runner.invoke(app, [*basis, "--stichtag", falsch])
        assert r.exit_code == 1, r.output
        assert meldung in " ".join(r.output.split())
        assert "Traceback" not in r.output and not ausgabe.exists()
    r = runner.invoke(app, basis)  # Standard heute
    assert r.exit_code == 0, r.output
    zweite = ausgabe.read_text("utf-8")
    assert f"Stand: {date.today():%d.%m.%Y}" in zweite and "Galerie Neu KG" in zweite
    assert GEMISCHT not in " ".join(zweite.split())
    zeile = _zeile(zweite, f"| {e.nr} |")
    assert "15.04.2026" in zeile and fassung(erste)[:16] in zeile
    with fabrik() as s:
        assert len(lade_journal(s, vorgang="verfahrensdoku_erstellt")) == 2
    engine.dispose()
    hilfe = runner.invoke(app, ["verfahrensdoku", "--help"])
    assert "--stichtag" in click.unstyle(hilfe.output)
