"""Aufbewahrungsfristen (§ 147 AO, § 14b UStG, BEG IV) und Bericht ohne Löschen."""

from datetime import date, datetime
from decimal import Decimal

import pytest

from accounti.betrieb.aufbewahrung import (
    Unterlage,
    aussonderbar_ab,
    bericht,
    frist,
    frist_ende,
)
from accounti.db import init_db, session_factory
from accounti.db.repository import speichere_beleg, speichere_buchung
from accounti.models import Beleg, Buchungssatz


@pytest.mark.parametrize(
    ("unterlage", "jahre"),
    [
        (Unterlage.BUCH, 10),
        (Unterlage.JAHRESABSCHLUSS, 10),
        (Unterlage.BUCHUNGSBELEG, 8),  # seit BEG IV
        (Unterlage.RECHNUNG, 8),  # § 14b UStG
        (Unterlage.HANDELSBRIEF, 6),
        (Unterlage.SONSTIGE, 6),
        (Unterlage.ORGANISATION, 10),  # Einstellungen (P4b)
    ],
)
def test_fristen(unterlage, jahre):
    assert frist(unterlage).jahre == jahre


def test_frist_beginnt_mit_dem_jahresende():
    # Beleg vom 2.1.2018 und vom 30.12.2018: gleiche Frist bis 31.12.2026
    assert frist_ende(Unterlage.BUCHUNGSBELEG, date(2018, 1, 2)) == date(2026, 12, 31)
    assert frist_ende(Unterlage.BUCHUNGSBELEG, date(2018, 12, 30)) == date(2026, 12, 31)
    assert aussonderbar_ab(Unterlage.BUCHUNGSBELEG, date(2018, 6, 1)) == date(
        2027, 1, 1
    )
    assert frist_ende(Unterlage.BUCH, date(2018, 6, 1)) == date(2028, 12, 31)


def test_institute_behalten_zehn_jahre():
    assert frist(Unterlage.BUCHUNGSBELEG, institut=True).jahre == 10
    assert "19a" in frist(Unterlage.BUCHUNGSBELEG, institut=True).grundlage
    assert frist_ende(Unterlage.BUCHUNGSBELEG, date(2018, 6, 1), True) == date(
        2028, 12, 31
    )


def test_bericht_zeigt_nur_was_abgelaufen_ist(tmp_path):
    engine, fabrik = session_factory(f"sqlite:///{tmp_path / 'a.db'}")
    init_db(engine)
    with fabrik() as s:
        for jahr in (2015, 2016, 2018, 2025):
            speichere_buchung(
                s,
                Buchungssatz(
                    datum=date(jahr, 6, 1),
                    soll_konto="4930",
                    haben_konto="1200",
                    betrag_netto=Decimal("1.00"),
                    buchungstext="x",
                ),
            )
            speichere_beleg(
                s,
                Beleg(
                    datei_hash=f"{jahr:064d}",
                    dateiname=f"{jahr}.pdf",
                    kanal="ordner",
                    herkunft="t",
                    eingegangen_am=datetime(jahr, 6, 1),
                    aufbewahren_bis=date(jahr + 10, 12, 31),
                ),
            )
        s.commit()
        zeilen = {z.bezeichnung: z for z in bericht(s, date(2026, 10, 20))}
        institut = {z.bezeichnung: z for z in bericht(s, date(2026, 10, 20), True)}
    engine.dispose()
    # Bücher 10 Jahre ab Schluss des Jahres der letzten Eintragung (§ 147 Abs. 4
    # AO) — für das Wirtschaftsjahr 2015 frühestens 2016 (Abschlussbuchungen):
    # am 20.10.2026 ist also noch nichts frei (Befund A-N4/B-M6)
    assert zeilen["Buchungen"].aussonderbar == 0
    assert zeilen["Buchungen"].gesamt == 4
    assert zeilen["Buchungen"].aeltester == date(2015, 6, 1)
    # Belege 8 Jahre: 2015, 2016 und 2018 (bis 31.12.2026? nein: 2018 + 8 = 2026)
    assert zeilen["Belege"].aussonderbar == 2  # 2015 und 2016
    assert institut["Belege"].aussonderbar == 1  # Institute: 10 Jahre
    # nichts wurde gelöscht
    assert zeilen["Belege"].gesamt == 4


def _buchungen(s, *tage):
    for tag in tage:
        speichere_buchung(
            s,
            Buchungssatz(
                datum=tag,
                soll_konto="4930",
                haben_konto="1200",
                betrag_netto=Decimal("1.00"),
                buchungstext="x",
            ),
        )
    s.commit()


def test_buecher_ab_dem_jahr_der_letzten_eintragung(tmp_path):
    """Befund A-N4/B-M6: Bücher je Wirtschaftsjahr, Beginn frühestens mit dem Schluss
    des Jahres nach dem Wirtschaftsjahresende (Abschlussbuchungen), später, wenn der
    Abschluss später festgeschrieben wurde."""
    from sqlalchemy import insert

    from accounti.db.tabellen_abschluss import AbschlussRow

    engine, fabrik = session_factory(f"sqlite:///{tmp_path / 'a.db'}")
    init_db(engine)
    with fabrik() as s:
        _buchungen(s, date(2014, 6, 1), date(2015, 6, 1), date(2015, 12, 31))
        s.execute(
            insert(AbschlussRow),
            [
                {
                    "jahr": 2014,
                    "gesperrt": True,
                    "gewinnermittlung": "euer",
                    "ergebnis": Decimal("0"),
                    "abgeschlossen_am": datetime(2015, 3, 1),
                    "von": "chef",
                },
                {  # Abschluss 2015 erst 2017 aufgestellt
                    "jahr": 2015,
                    "gesperrt": True,
                    "gewinnermittlung": "euer",
                    "ergebnis": Decimal("0"),
                    "abgeschlossen_am": datetime(2017, 3, 1),
                    "von": "chef",
                },
            ],
        )
        s.commit()

        def frei(tag):
            return {z.bezeichnung: z for z in bericht(s, tag)}["Buchungen"].aussonderbar

        assert frei(date(2025, 12, 31)) == 0  # 2014: Beginn 2015 → bis 31.12.2025
        assert frei(date(2026, 1, 1)) == 1
        assert frei(date(2027, 12, 31)) == 1  # 2015: Abschluss 2017 → bis 2027
        assert frei(date(2028, 1, 1)) == 3
    engine.dispose()


def test_buecher_mit_abweichendem_wirtschaftsjahr(tmp_path):
    engine, fabrik = session_factory(f"sqlite:///{tmp_path / 'a.db'}")
    init_db(engine)
    with fabrik() as s:
        # WJ 2014/15 (bis 30.06.2015) und WJ 2015/16 (bis 30.06.2016)
        _buchungen(s, date(2015, 3, 1), date(2015, 8, 1))

        def frei(tag):
            zeilen = bericht(s, tag, wirtschaftsjahr_beginn=date(2026, 7, 1))
            return {z.bezeichnung: z for z in zeilen}["Buchungen"].aussonderbar

        assert frei(date(2026, 12, 31)) == 0
        assert frei(date(2027, 1, 1)) == 1  # WJ 2014/15: Beginn 2016
        assert frei(date(2027, 12, 31)) == 1
        assert frei(date(2028, 1, 1)) == 2  # WJ 2015/16: Beginn 2017
    engine.dispose()


def test_wieder_geoeffnetes_geschaeftsjahr_laeuft_nicht_ab(tmp_path):
    """Nachprüfung N2: ein wieder geöffnetes Jahr kann noch bebucht werden — seine
    Bücher sind nicht aussonderbar, gleich wann es einmal abgeschlossen war."""
    from sqlalchemy import insert

    from accounti.db.tabellen_abschluss import AbschlussRow

    engine, fabrik = session_factory(f"sqlite:///{tmp_path / 'a.db'}")
    init_db(engine)
    with fabrik() as s:
        _buchungen(s, date(2015, 6, 1))
        s.execute(
            insert(AbschlussRow),
            [
                {
                    "jahr": 2015,
                    "gesperrt": False,  # abgeschlossen 2016, seitdem geöffnet
                    "gewinnermittlung": "euer",
                    "ergebnis": Decimal("0"),
                    "abgeschlossen_am": datetime(2016, 3, 1),
                    "von": "chef",
                }
            ],
        )
        s.commit()
        zeilen = {z.bezeichnung: z for z in bericht(s, date(2030, 1, 1))}
    engine.dispose()
    assert zeilen["Buchungen"].aussonderbar == 0


def test_vor_dem_beg_iv_gelten_fuer_belege_zehn_jahre(tmp_path):
    """Nachprüfung N3: Stichtag vor dem 01.01.2025 — altes Recht (10 Jahre)."""
    engine, fabrik = session_factory(f"sqlite:///{tmp_path / 'a.db'}")
    init_db(engine)
    with fabrik() as s:
        speichere_beleg(
            s,
            Beleg(
                datei_hash=f"{2015:064d}",
                dateiname="2015.pdf",
                kanal="ordner",
                herkunft="t",
                eingegangen_am=datetime(2015, 6, 1),
                aufbewahren_bis=date(2025, 12, 31),
            ),
        )
        s.commit()
        alt = {z.bezeichnung: z for z in bericht(s, date(2024, 6, 1))}["Belege"]
        neu = {z.bezeichnung: z for z in bericht(s, date(2025, 6, 1))}["Belege"]
    engine.dispose()
    assert (alt.frist.jahre, alt.aussonderbar) == (10, 0)
    assert (neu.frist.jahre, neu.aussonderbar) == (8, 1)


def _monat(s, monat, gesperrt, geschlossen, geoeffnet=None):
    from accounti.db.tabellen_pruefung import PeriodenabschlussRow

    s.add(
        PeriodenabschlussRow(
            monat=monat,
            gesperrt=gesperrt,
            geschlossen_am=geschlossen,
            geschlossen_von="chef",
            geoeffnet_am=geoeffnet,
            geoeffnet_von="chef" if geoeffnet else None,
            grund="Nachtrag" if geoeffnet else None,
        )
    )
    s.commit()


def test_journal_korrekturen_und_periodenabschluesse_im_bestand(tmp_path):
    """Verzahnung mit Baustein 7: Journal, Buchungskorrekturen und Monatsabschlüsse
    sind Bücher bzw. Aufzeichnungen (§ 147 Abs. 1 Nr. 1 AO, 10 Jahre)."""
    from accounti.db.repository import lade_buchungen
    from accounti.pruefung.storno import freigeben, storniere

    engine, fabrik = session_factory(f"sqlite:///{tmp_path / 'a.db'}")
    init_db(engine)
    with fabrik() as s:
        _buchungen(s, date(2026, 6, 1))
        (b,) = lade_buchungen(s)
        freigeben(s, str(b.id), "chef")
        storniere(s, str(b.id), grund="doppelt", von="chef")
        s.commit()
        _monat(s, "2026-07", True, datetime(2026, 8, 5))
        zeilen = {z.bezeichnung: z for z in bericht(s, date(2026, 10, 20))}
    engine.dispose()
    for name, anzahl in (
        ("Journal", 4),  # angelegt, freigegeben, Storno gebucht, storniert
        ("Buchungskorrekturen", 1),
        ("Periodenabschlüsse", 1),
    ):
        assert zeilen[name].frist.unterlage is Unterlage.BUCH, name
        assert zeilen[name].frist.jahre == 10, name
        assert zeilen[name].gesamt == anzahl, name
        assert zeilen[name].aussonderbar == 0, name


def test_monatsabschluss_ist_eine_spaete_eintragung(tmp_path):
    """Ein Monat des Wirtschaftsjahres 2015, erst 2017 festgeschrieben: die Frist
    der Bücher 2015 beginnt mit dem Schluss von 2017 (§ 147 Abs. 4 AO) — wie bei
    einem spät aufgestellten Jahresabschluss."""
    engine, fabrik = session_factory(f"sqlite:///{tmp_path / 'a.db'}")
    init_db(engine)
    with fabrik() as s:
        _buchungen(s, date(2015, 6, 1), date(2016, 6, 1))
        _monat(s, "2015-12", True, datetime(2017, 3, 1))
        _monat(s, "2016-01", True, datetime(2016, 2, 10))

        def frei(tag):
            return {z.bezeichnung: z for z in bericht(s, tag)}["Buchungen"].aussonderbar

        assert frei(date(2027, 12, 31)) == 0  # 2015: Monatsabschluss 2017 → bis 2027
        assert frei(date(2028, 1, 1)) == 2  # 2016: Beginn 2017 (Abschlussbuchungen)
    engine.dispose()


def test_wieder_geoeffneter_monat_laeuft_nicht_ab(tmp_path):
    """Ein wieder geöffneter Monat kann noch bebucht werden — wie ein wieder
    geöffnetes Jahr; ist das Jahr danach abgeschlossen, gilt dessen Abschluss."""
    from sqlalchemy import insert

    from accounti.db.tabellen_abschluss import AbschlussRow

    engine, fabrik = session_factory(f"sqlite:///{tmp_path / 'a.db'}")
    init_db(engine)
    with fabrik() as s:
        _buchungen(s, date(2015, 6, 1), date(2016, 6, 1))
        _monat(s, "2015-03", False, datetime(2015, 4, 2), datetime(2015, 5, 1))
        _monat(s, "2016-03", False, datetime(2016, 4, 2), datetime(2016, 5, 1))
        s.execute(
            insert(AbschlussRow),
            [
                {
                    "jahr": 2016,
                    "gesperrt": True,
                    "gewinnermittlung": "euer",
                    "ergebnis": Decimal("0"),
                    "abgeschlossen_am": datetime(2017, 3, 1),
                    "von": "chef",
                }
            ],
        )
        s.commit()
        zeilen = {z.bezeichnung: z for z in bericht(s, date(2030, 1, 1))}
    engine.dispose()
    assert zeilen["Buchungen"].aussonderbar == 1  # 2016 ja, 2015 (März offen) nicht


def test_kontierungstabellen_im_bericht(tmp_path):
    """Baustein 10b: Kontierungsgründe und gelernte Regeln sind Teil der Bücher bzw.
    des Verfahrens (10 Jahre)."""
    from accounti.db.repo_kontierung import speichere_kontierungsgrund
    from accounti.db.repository import lade_buchungen
    from accounti.klassifikation.lernen import lerne_regex

    engine, fabrik = session_factory(f"sqlite:///{tmp_path / 'a.db'}")
    init_db(engine)
    with fabrik() as s:
        _buchungen(s, date(2026, 6, 1))
        (b,) = lade_buchungen(s)
        speichere_kontierungsgrund(s, b.id, quelle="llm", begruendung="Strom")
        lerne_regex(s, "telekom", "telekom", "4920", "1200", 9, "jan")
        s.commit()
        zeilen = {z.bezeichnung: z for z in bericht(s, date(2026, 10, 20))}
    engine.dispose()
    for name in ("Kontierungsgründe", "Gelernte Kontierungsregeln"):
        assert zeilen[name].frist.unterlage is Unterlage.BUCH, name
        assert zeilen[name].frist.jahre == 10, name
        assert zeilen[name].gesamt == 1, name


def test_einstellungsversionen_als_organisationsunterlagen(tmp_path):
    """P4b (A52): Einstellungsversionen und Anträge sind Organisationsunterlagen
    (§ 147 Abs. 1 Nr. 1 AO, 10 Jahre) — sie werden nie ausgesondert, auch nicht nach
    Ablauf der Frist: Sie sind der Verlauf der Verfahrensdokumentation. Geheimnisse
    sind keine Unterlage."""
    from accounti.db.repo_einstellungen import (
        fuege_version_an,
        lege_antrag_an,
        speichere_geheimnis,
    )

    alt = datetime(2010, 3, 1)
    engine, fabrik = session_factory(f"sqlite:///{tmp_path / 'a.db'}")
    init_db(engine)
    with fabrik() as s:
        for tage in (14, 21):
            fuege_version_an(
                s,
                "mandant",
                {"rechnung": {"zahlungsziel_tage": tage}},
                person="jan",
                grund="Probe",
                quelle="cli",
                jetzt=alt,
            )
        lege_antrag_an(
            s,
            [{"abschnitt": "zahlung", "basis": 0, "daten": {}}],
            grund="Probe",
            antragsteller="jan",
            kontrolle="zahlung.vier_augen",
            recht="zahlung_freigeben",
            felder=["zahlung.vier_augen"],
            erstellt_am=alt,
            gueltig_bis=datetime(2010, 3, 8),
        )
        speichere_geheimnis(s, "llm.api_key", "x", am=alt, von="jan")
        s.commit()
        zeilen = {z.bezeichnung: z for z in bericht(s, date(2026, 10, 20))}
    engine.dispose()
    for name, anzahl in (("Einstellungsversionen", 2), ("Änderungsanträge", 1)):
        z = zeilen[name]
        assert z.frist.unterlage is Unterlage.ORGANISATION, name
        assert (z.frist.jahre, z.frist.grundlage) == (
            10,
            "§ 147 Abs. 1 Nr. 1, Abs. 3 AO",
        )
        assert (z.gesamt, z.aeltester) == (anzahl, date(2010, 3, 1)), name
        assert z.aussonderbar == 0, name  # 2010 + 10 Jahre — trotzdem nicht
        assert (
            z.hinweis == "wird nicht ausgesondert (Verlauf der Verfahrensdokumentation)"
        )
    assert zeilen["Buchungen"].hinweis is None
    assert not any("eheimnis" in name for name in zeilen)


def test_aufbewahrung_cli_zeigt_den_hinweis_statt_einer_zahl(tmp_path, monkeypatch):
    from typer.testing import CliRunner

    from accounti.cli import app
    from accounti.db.repo_einstellungen import fuege_version_an

    monkeypatch.setenv("ACCOUNTI_KONFIG", str(tmp_path / "fehlt.yaml"))
    for name in ("ACCOUNTI_DB", "ACCOUNTI_GESELLSCHAFT"):
        monkeypatch.delenv(name, raising=False)
    url = f"sqlite:///{tmp_path / 'a.db'}"
    engine, fabrik = session_factory(url)
    init_db(engine)
    with fabrik() as s:
        fuege_version_an(
            s,
            "mandant",
            {},
            person="jan",
            grund="g",
            quelle="cli",
            jetzt=datetime(2010, 3, 1),
        )
        s.commit()
    engine.dispose()
    konfig = tmp_path / "accounti.yaml"
    konfig.write_text("mandant: {name: Probe}\n", encoding="utf-8")
    r = CliRunner().invoke(
        app,
        [
            "betrieb",
            "aufbewahrung",
            "--stichtag",
            "2026-10-20",
            "--db",
            url,
            "--config",
            str(konfig),
        ],
        env={"COLUMNS": "250"},
    )
    assert r.exit_code == 0, r.output
    zeile = next(z for z in r.output.splitlines() if "Einstellungsversionen" in z)
    assert "wird nicht ausgesondert" in zeile
