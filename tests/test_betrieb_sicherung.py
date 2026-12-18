"""Verschlüsselte Sicherung von Datenbank und Belegarchiv (Spec 4.6, Akzeptanz 7)."""

import secrets
import tempfile
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import inspect, select, text

from accounti.belege.archiv import BelegArchiv
from accounti.belege.kanaele import RohBeleg
from accounti.belege.pipeline import nimm_auf
from accounti.betrieb.sicherung import (
    AUSGELASSEN,
    SicherungError,
    dekodiere,
    erstelle,
    kodiere,
    pruefe,
    stelle_wieder_her,
)
from accounti.betrieb.verschluesselung import (
    ManipuliertError,
    SicherungsschluesselError,
)
from accounti.db import Base, init_db, session_factory
from accounti.db.repository import lade_ustid_pruefungen, speichere_buchung
from accounti.kontakte.ustid import pruefe_protokoll
from accounti.models import Buchungssatz, BuchungStatus
from accounti.models.auth import Rolle, TokenRecht
from tests.auth_hilfe import billige_hashes, lege_person_an
from tests.pdf_hilfe import pdf_mit_text
from tests.pg_hilfe import mit_postgresql
from tests.test_ustid_protokoll import bestaetige
from tests.zahlung_hilfe import kreditor, posten, speichere

SCHLUESSEL = secrets.token_bytes(32)


@pytest.fixture(autouse=True)
def _billig(monkeypatch):
    billige_hashes(monkeypatch)


def url(pfad: Path) -> str:
    return f"sqlite:///{pfad.as_posix()}"


def befuelle(tmp_path: Path) -> tuple[str, Path]:
    """Gesellschaft mit Belegen im Archiv, Buchungen, Posten, Protokollen, Benutzern."""
    db = url(tmp_path / "quelle.db")
    archiv = tmp_path / "archiv-quelle"
    engine, fabrik = session_factory(db)
    init_db(engine)
    m = kreditor()
    speichere(fabrik, [m], [posten(m, "RE-1", "1190.00")])
    with fabrik() as s:
        belegarchiv = BelegArchiv(archiv)
        for i in range(3):
            nimm_auf(
                s,
                belegarchiv,
                RohBeleg(
                    dateiname=f"rechnung-{i}.pdf",
                    inhalt=pdf_mit_text(f"Rechnung {i} über 119,00 EUR"),
                    kanal="ordner",
                    herkunft="test",
                ),
            )
        for netto in ("100.00", "0.01", "12345678.99"):
            speichere_buchung(
                s,
                Buchungssatz(
                    datum=date(2026, 9, 30),
                    soll_konto="4930",
                    haben_konto="1200",
                    betrag_netto=Decimal(netto),
                    steuer_schluessel=9,
                    steuer_betrag=Decimal("19.00"),
                    buchungstext="Bürobedarf äöü ß",
                    status=BuchungStatus.GEPRUEFT,
                    confidence=0.875,
                ),
            )
        bestaetige(s, jetzt=datetime(2026, 8, 3, 9, 0))
        bestaetige(s, jetzt=datetime(2026, 8, 4, 9, 0))
        s.commit()
        person = lege_person_an(s, "chef", Rolle.FREIGEBER)
        from accounti.auth.dienst import oeffne_sitzung
        from accounti.auth.einstellungen import AuthEinstellungen
        from accounti.auth.token import lege_api_token_an

        oeffne_sitzung(s, person.benutzer, "standard", AuthEinstellungen())
        lege_api_token_an(s, "erp", "standard", [TokenRecht.OPOS_LESEN], "chef")
        s.commit()
    engine.dispose()
    return db, archiv


def tabelleninhalt(db: str) -> dict[str, list[tuple]]:
    engine, _ = session_factory(db)
    inhalt = {}
    with engine.connect() as v:
        vorhanden = set(inspect(v).get_table_names())
        for t in Base.metadata.sorted_tables:
            if t.name in vorhanden:
                spalten = list(t.primary_key.columns) or list(t.columns)
                inhalt[t.name] = [
                    tuple(z) for z in v.execute(select(t).order_by(*spalten))
                ]
    engine.dispose()
    return inhalt


def dateien(archiv: Path) -> dict[str, bytes]:
    return {
        p.relative_to(archiv).as_posix(): p.read_bytes()
        for p in archiv.rglob("*")
        if p.is_file()
    }


def test_akzeptanz_7_wiederherstellung_in_leere_umgebung(tmp_path):
    db, archiv = befuelle(tmp_path)
    ziel = tmp_path / "sicherung" / "2026-10-20.accounti"
    e = erstelle(db, archiv, ziel, SCHLUESSEL, gesellschaft="standard")
    assert e.tabellen["buchungssaetze"] == 3 and e.tabellen["belege"] == 4
    assert e.dateien == 3  # drei Belege mit Datei, einer aus den Posten ohne
    assert ziel.stat().st_mode & 0o777 == 0o600
    roh = ziel.read_bytes()
    assert "Bürobedarf".encode() not in roh and b"%PDF" not in roh  # verschlüsselt

    neu_db, neu_archiv = url(tmp_path / "neu.db"), tmp_path / "neu" / "archiv"
    w = stelle_wieder_her(ziel, neu_db, neu_archiv, SCHLUESSEL)
    assert w.tabellen == e.tabellen

    vorher, nachher = tabelleninhalt(db), tabelleninhalt(neu_db)
    for name in vorher:
        if name in AUSGELASSEN:
            assert nachher[name] == []
        else:
            assert nachher[name] == vorher[name], name
    assert len(vorher["auth_sitzungen"]) == 1  # gesichert wurde sie nicht
    # Buchungen und Belege vollständig — samt Archivdateien, bytegleich
    assert len(nachher["buchungssaetze"]) == 3 and len(nachher["belege"]) == 4
    assert dateien(neu_archiv) == dateien(archiv)
    beleg_hashes = {
        z.datei_hash
        for z in nachher_zeilen(neu_db, "belege")
        if z.dateiname.startswith("rechnung-")
    }
    assert len(beleg_hashes) == 3
    assert all(BelegArchiv(neu_archiv).enthaelt(h) for h in beleg_hashes)
    # Hash-Kette des USt-IdNr.-Protokolls bleibt gültig
    engine, fabrik = session_factory(neu_db)
    with fabrik() as s:
        assert pruefe_protokoll(lade_ustid_pruefungen(s)) == []
        # Decimal und Umlaute unverändert
        werte = (
            s.execute(text("SELECT buchungstext FROM buchungssaetze")).scalars().all()
        )
        assert set(werte) == {"Bürobedarf äöü ß"}
    engine.dispose()


def nachher_zeilen(db, tabelle):
    engine, _ = session_factory(db)
    with engine.connect() as v:
        zeilen = list(v.execute(text(f"SELECT * FROM {tabelle}")))
    engine.dispose()
    return zeilen


def test_pruefen_ohne_zu_schreiben(tmp_path):
    db, archiv = befuelle(tmp_path)
    ziel = tmp_path / "s.accounti"
    erstelle(db, archiv, ziel, SCHLUESSEL)
    e = pruefe(ziel, SCHLUESSEL)
    assert e.tabellen["buchungssaetze"] == 3 and e.dateien == 3
    assert e.manifest["datenbank"] == "sqlite"


def test_nur_in_leere_umgebung(tmp_path):
    db, archiv = befuelle(tmp_path)
    ziel = tmp_path / "s.accounti"
    erstelle(db, archiv, ziel, SCHLUESSEL)
    with pytest.raises(SicherungError, match="Datenbank ist nicht leer"):
        stelle_wieder_her(ziel, db, tmp_path / "leer", SCHLUESSEL)
    with pytest.raises(SicherungError, match="Belegarchiv .* nicht leer"):
        stelle_wieder_her(ziel, url(tmp_path / "neu.db"), archiv, SCHLUESSEL)
    assert not (tmp_path / "leer").exists()


def test_sicherung_wird_nie_ueberschrieben(tmp_path):
    db, archiv = befuelle(tmp_path)
    ziel = tmp_path / "s.accounti"
    erstelle(db, archiv, ziel, SCHLUESSEL)
    with pytest.raises(SicherungError, match="gibt es schon"):
        erstelle(db, archiv, ziel, SCHLUESSEL)


def test_falscher_schluessel_laesst_alles_leer(tmp_path):
    db, archiv = befuelle(tmp_path)
    ziel = tmp_path / "s.accounti"
    erstelle(db, archiv, ziel, SCHLUESSEL)
    neu_db, neu_archiv = url(tmp_path / "neu.db"), tmp_path / "neu-archiv"
    with pytest.raises(SicherungsschluesselError):
        stelle_wieder_her(ziel, neu_db, neu_archiv, secrets.token_bytes(32))
    assert all(z == [] for z in tabelleninhalt(neu_db).values())
    assert not neu_archiv.exists()
    assert not list(tmp_path.glob(".neu-archiv-*"))


def test_veraenderte_sicherung_wird_zurueckgerollt(tmp_path):
    db, archiv = befuelle(tmp_path)
    ziel = tmp_path / "s.accounti"
    erstelle(db, archiv, ziel, SCHLUESSEL)
    roh = bytearray(ziel.read_bytes())
    roh[-100] ^= 0x01  # im letzten Stück (Archiv, Manifest)
    kaputt = tmp_path / "kaputt.accounti"
    kaputt.write_bytes(bytes(roh))
    neu_db, neu_archiv = url(tmp_path / "neu.db"), tmp_path / "neu-archiv"
    with pytest.raises((ManipuliertError, SicherungsschluesselError)):
        stelle_wieder_her(kaputt, neu_db, neu_archiv, SCHLUESSEL)
    assert all(z == [] for z in tabelleninhalt(neu_db).values())
    assert not neu_archiv.exists()
    abgeschnitten = tmp_path / "halb.accounti"
    abgeschnitten.write_bytes(ziel.read_bytes()[: len(roh) // 2])
    with pytest.raises((ManipuliertError, SicherungsschluesselError)):
        pruefe(abgeschnitten, SCHLUESSEL)


def test_ohne_archiv(tmp_path):
    db, archiv = befuelle(tmp_path)
    ziel = tmp_path / "s.accounti"
    e = erstelle(db, None, ziel, SCHLUESSEL)
    assert e.dateien == 0 and not e.manifest["mit_archiv"]
    with pytest.raises(SicherungError, match="kein Belegarchiv"):
        stelle_wieder_her(ziel, url(tmp_path / "x.db"), tmp_path / "x", SCHLUESSEL)
    w = stelle_wieder_her(ziel, url(tmp_path / "y.db"), None, SCHLUESSEL)
    assert w.tabellen["belege"] == 4


def test_fremde_datei_im_archiv(tmp_path):
    db, archiv = befuelle(tmp_path)
    (archiv / "notiz.txt").write_text("privat", encoding="utf-8")
    with pytest.raises(SicherungError, match="Fremde Datei"):
        erstelle(db, archiv, tmp_path / "s.accounti", SCHLUESSEL)
    assert not (tmp_path / "s.accounti").exists()
    assert not list(tmp_path.glob(".s.accounti.*"))


def baue_sicherung(ziel, eintraege: dict[str, bytes]) -> None:
    """Eine von Hand gebaute, gültig verschlüsselte Sicherung (für Fehlerfälle)."""
    import hashlib
    import io
    import json
    import tarfile

    from accounti.betrieb.verschluesselung import VerschluesselnderSchreiber

    tabellen = {
        name.removeprefix("datenbank/").removesuffix(".jsonl"): {
            "zeilen": inhalt.count(b"\n"),
            "sha256": hashlib.sha256(inhalt).hexdigest(),
        }
        for name, inhalt in eintraege.items()
        if name.startswith("datenbank/")
    }
    manifest = {"format": 1, "tabellen": tabellen, "dateien": {}, "mit_archiv": False}
    eintraege = {**eintraege, "manifest.json": json.dumps(manifest).encode()}
    with open(ziel, "wb") as datei:
        w = VerschluesselnderSchreiber(datei, SCHLUESSEL)
        with tarfile.open(fileobj=w, mode="w|") as tar:
            for name, inhalt in eintraege.items():
                info = tarfile.TarInfo(name)
                info.size = len(inhalt)
                tar.addfile(info, io.BytesIO(inhalt))
        w.close()


def test_unpassende_zeilen_werden_abgelehnt(tmp_path):
    ziel = tmp_path / "hand.sicherung"
    baue_sicherung(ziel, {"datenbank/kontakte.jsonl": b'{"id": "x", "unbekannt": 1}\n'})
    neu = url(tmp_path / "neu.db")
    with pytest.raises(SicherungError, match="lehnt die Sicherung ab"):
        stelle_wieder_her(ziel, neu, None, SCHLUESSEL)
    assert all(z == [] for z in tabelleninhalt(neu).values())


@pytest.mark.parametrize(
    "name",
    [
        "archiv/../../etc/passwd",
        "archiv/ab/cd/../../x",
        "datenbank/../x.jsonl",
        "fremd.txt",
    ],
)
def test_fremde_eintraege_werden_abgelehnt(tmp_path, name):
    ziel = tmp_path / "hand.sicherung"
    baue_sicherung(ziel, {name: b"inhalt"})
    with pytest.raises((ManipuliertError, SicherungError)):
        stelle_wieder_her(
            ziel, url(tmp_path / "neu.db"), tmp_path / "archiv", SCHLUESSEL
        )
    assert not (tmp_path / "archiv").exists()
    assert not (tmp_path.parent / "etc").exists()


@pytest.mark.parametrize(
    "wert",
    [
        None,
        True,
        7,
        0.875,
        "äöü",
        Decimal("12345678.99"),
        date(2026, 10, 20),
        datetime(2026, 10, 20, 9, 30, 1, 123),
        time(23, 59),
        b"\x00\xff",
        uuid4(),
        {"a": [1, {"$": "kein Typ"}]},
        ["opos:lesen"],
    ],
)
def test_typgetreu(wert):
    assert dekodiere(kodiere(wert)) == wert


# ---------------------------------------------------------------------------
# Befunde der gegnerischen Prüfung
# ---------------------------------------------------------------------------


def _schreibt_zwischen_zwei_tabellen(monkeypatch, fabrik) -> list:
    """Nachdem ``kontakte`` gelesen ist, legt die laufende App (eigene Verbindung,
    eigener Thread) Kontakt und Posten an — so wie ``app`` oder ``lauf`` während
    ``docker compose exec app accounti sicherung erstellen``."""
    import threading

    from accounti.betrieb import sicherung

    original = sicherung._zeilen
    schreiber: list[threading.Thread] = []

    def zeilen(verbindung, tabelle):
        yield from original(verbindung, tabelle)
        if tabelle.name == "kontakte" and not schreiber:

            def schreibe() -> None:
                neu = kreditor("Beta Rahmen KG", "70002")
                speichere(fabrik, [neu], [posten(neu, "RE-2", "20.00")])

            t = threading.Thread(target=schreibe)
            t.start()
            schreiber.append(t)
            t.join(timeout=1.0)  # ohne Schnappschuss ist der Schreiber hier fertig

    monkeypatch.setattr(sicherung, "_zeilen", zeilen)
    return schreiber


def _mit_fremdschluesseln(monkeypatch) -> None:
    """Wiederherstellen in SQLite mit Fremdschlüsselprüfung — wie PostgreSQL."""
    from sqlalchemy import event

    from accounti.betrieb import sicherung

    echt = sicherung.session_factory

    def mit_fk(u):
        e, f = echt(u)
        if e.dialect.name == "sqlite":
            event.listen(e, "connect", lambda c, _: c.execute("PRAGMA foreign_keys=ON"))
        return e, f

    monkeypatch.setattr(sicherung, "session_factory", mit_fk)


def _schnappschuss_probe(monkeypatch, tmp_path, quelle: str, ziel_db: str) -> None:
    engine, fabrik = session_factory(quelle)
    init_db(engine)
    k = kreditor("Alpha Papier GmbH", "70001")
    speichere(fabrik, [k], [posten(k, "RE-1", "10.00")])
    schreiber = _schreibt_zwischen_zwei_tabellen(monkeypatch, fabrik)
    ziel = tmp_path / "s.sicherung"
    e = erstelle(quelle, None, ziel, SCHLUESSEL)
    for t in schreiber:
        t.join(timeout=30)
    assert schreiber and not schreiber[0].is_alive()
    # ein Stand über alle Tabellen: Kontakte und Posten passen zusammen
    assert e.tabellen["kontakte"] == e.tabellen["offene_posten"]
    with engine.connect() as v:  # der Schreiber hat trotzdem geschrieben
        assert v.execute(text("SELECT count(*) FROM kontakte")).scalar() == 2
    engine.dispose()
    _mit_fremdschluesseln(monkeypatch)
    w = stelle_wieder_her(ziel, ziel_db, None, SCHLUESSEL)
    assert w.tabellen["offene_posten"] == e.tabellen["offene_posten"]


def test_sicherung_ist_ein_schnappschuss_ueber_alle_tabellen(tmp_path, monkeypatch):
    """Befund A-H1/B-H2: eine Lese-Transaktion über alle Tabellen (SQLite)."""
    _schnappschuss_probe(
        monkeypatch, tmp_path, url(tmp_path / "a.db"), url(tmp_path / "leer.db")
    )


def test_sqlite_wird_ueber_die_backup_api_gelesen(tmp_path, monkeypatch):
    """Ein ausdrückliches ``BEGIN`` hielte Schreiber (ohne WAL) bis zum Ende der
    Sicherung auf — „database is locked“ nach 5 s. Gelesen wird aus einer Kopie
    (Backup-API), geschrieben in die Datei selbst: sogar im selben Thread."""
    from accounti.betrieb import sicherung

    db = url(tmp_path / "a.db")
    engine, fabrik = session_factory(db)
    init_db(engine)
    engine.dispose()
    k = kreditor("Alpha Papier GmbH", "70001")
    speichere(fabrik, [k], [posten(k, "RE-1", "10.00")])
    original = sicherung._zeilen

    def zeilen(verbindung, tabelle):
        yield from original(verbindung, tabelle)
        if tabelle.name == "kontakte":
            neu = kreditor("Beta Rahmen KG", "70002")
            speichere(fabrik, [neu], [posten(neu, "RE-2", "20.00")])

    monkeypatch.setattr(sicherung, "_zeilen", zeilen)
    e = erstelle(db, None, tmp_path / "s.sicherung", SCHLUESSEL)
    assert e.tabellen["kontakte"] == e.tabellen["offene_posten"] == 1
    assert not list(Path(tempfile.gettempdir()).glob(".accounti-sicherung-*"))


@mit_postgresql
def test_sicherung_ist_ein_schnappschuss_postgresql(
    tmp_path, monkeypatch, pg_datenbank
):
    """Dasselbe unter PostgreSQL (REPEATABLE READ READ ONLY), zurück in PostgreSQL."""
    _schnappschuss_probe(monkeypatch, tmp_path, pg_datenbank(), pg_datenbank())


@mit_postgresql
def test_lesetransaktion_postgresql_ist_repeatable_read_read_only(pg_datenbank):
    from accounti.betrieb.sicherung import lesetransaktion

    db = pg_datenbank()
    engine, _ = session_factory(db)
    with engine.connect() as roh, lesetransaktion(roh) as v:
        stufe = v.execute(text("SHOW transaction_isolation")).scalar()
        nur_lesen = v.execute(text("SHOW transaction_read_only")).scalar()
    engine.dispose()
    assert (stufe, nur_lesen) == ("repeatable read", "on")


def test_archiv_fehlt_obwohl_belege_darauf_verweisen(tmp_path):
    """Befund B-M1: falscher Archivpfad → Fehler statt einer Sicherung ohne Belege."""
    db, archiv = befuelle(tmp_path)
    for falsch in (tmp_path / "gibt-es-nicht", tmp_path / "leer"):
        if falsch.name == "leer":
            falsch.mkdir()
        with pytest.raises(SicherungError, match="4 Belege verweisen"):
            erstelle(db, falsch, tmp_path / "s.sicherung", SCHLUESSEL)
        assert not (tmp_path / "s.sicherung").exists()
    # fehlt nur ein Teil, nennt das Manifest die fehlenden Dateien (nur Hashes)
    weg = sorted(p for p in archiv.rglob("*") if p.is_file())[0]
    weg.chmod(0o644)
    weg.unlink()
    e = erstelle(db, archiv, tmp_path / "s.sicherung", SCHLUESSEL)
    fehlend = e.manifest["fehlende_archivdateien"]
    assert weg.name[:64] in fehlend
    assert len(fehlend) == 2  # dazu der Beleg aus den Posten (ohne Datei)
    assert e.fehlende == 2
    assert pruefe(tmp_path / "s.sicherung", SCHLUESSEL).fehlende == 2


def test_ungewoehnliche_endung_blockiert_die_sicherung_nicht(tmp_path):
    """Befund B-M2: ``<hash>. shell`` aus dem Ordnerkanal (ältere Ablage)."""
    db, archiv = befuelle(tmp_path)
    inhalt = b"Quittung Tankstelle"
    import hashlib

    wert = hashlib.sha256(inhalt).hexdigest()
    alt = archiv / wert[:2] / wert[2:4] / f"{wert}. shell"
    alt.parent.mkdir(parents=True, exist_ok=True)
    alt.write_bytes(inhalt)
    ziel = tmp_path / "s.sicherung"
    e = erstelle(db, archiv, ziel, SCHLUESSEL)
    assert e.dateien == 4
    neu_archiv = tmp_path / "neu-archiv"
    stelle_wieder_her(ziel, url(tmp_path / "neu.db"), neu_archiv, SCHLUESSEL)
    assert (neu_archiv / wert[:2] / wert[2:4] / f"{wert}. shell").read_bytes() == inhalt


def test_archiv_endung_wird_beim_ablegen_bereinigt(tmp_path):
    a = BelegArchiv(tmp_path)
    for endung, erwartet in [
        (". Shell", ".shell"),
        (".PDF", ".pdf"),
        (".tar.gz", ".gz"),
        (".ä ö", ""),
        (".sehr-lange-endung-ohne-sinn", ""),
        ("", ""),
    ]:
        inhalt = f"Inhalt {endung!r}".encode()
        h = a.ablegen(inhalt, endung)
        assert a.pfad(h).name == f"{h}{erwartet}", endung


def test_archiv_wird_vor_dem_festschreiben_an_seinen_platz_gelegt(
    tmp_path, monkeypatch
):
    """Befund A-N5/B-N1: scheitert das Umbenennen des Archivs, bleibt auch die
    Datenbank leer — ein zweiter Versuch geht danach."""
    import os

    db, archiv = befuelle(tmp_path)
    ziel = tmp_path / "s.sicherung"
    erstelle(db, archiv, ziel, SCHLUESSEL)
    neu_db, neu_archiv = url(tmp_path / "neu.db"), tmp_path / "neu-archiv"
    echt = os.replace

    def scheitert(quelle, ziel_pfad, *a, **kw):
        if Path(ziel_pfad) == neu_archiv:
            raise OSError("Platte voll")
        return echt(quelle, ziel_pfad, *a, **kw)

    monkeypatch.setattr(os, "replace", scheitert)
    with pytest.raises(OSError, match="Platte voll"):
        stelle_wieder_her(ziel, neu_db, neu_archiv, SCHLUESSEL)
    assert all(z == [] for z in tabelleninhalt(neu_db).values())
    assert not list(tmp_path.glob(".neu-archiv-*"))
    monkeypatch.setattr(os, "replace", echt)
    w = stelle_wieder_her(ziel, neu_db, neu_archiv, SCHLUESSEL)
    assert w.dateien == 3 and dateien(neu_archiv) == dateien(archiv)


def test_scheitert_das_festschreiben_kommt_das_archiv_wieder_weg(tmp_path, monkeypatch):
    from sqlalchemy.engine import Connection

    db, archiv = befuelle(tmp_path)
    ziel = tmp_path / "s.sicherung"
    erstelle(db, archiv, ziel, SCHLUESSEL)
    neu_db, neu_archiv = url(tmp_path / "neu.db"), tmp_path / "neu-archiv"

    def commit(self):
        raise RuntimeError("Verbindung weg")

    monkeypatch.setattr(Connection, "commit", commit)
    with pytest.raises(RuntimeError, match="Verbindung weg"):
        stelle_wieder_her(ziel, neu_db, neu_archiv, SCHLUESSEL)
    monkeypatch.undo()
    assert all(z == [] for z in tabelleninhalt(neu_db).values())
    assert not neu_archiv.exists() or not any(neu_archiv.iterdir())


def test_gesellschaft_im_manifest_muss_zum_ziel_passen(tmp_path):
    """Befund B-N3: eine Sicherung von a landet nicht versehentlich in b."""
    db, archiv = befuelle(tmp_path)
    ziel = tmp_path / "s.sicherung"
    erstelle(db, archiv, ziel, SCHLUESSEL, gesellschaft="a")
    neu_db, neu_archiv = url(tmp_path / "neu.db"), tmp_path / "neu-archiv"
    with pytest.raises(SicherungError, match="Gesellschaft a.*nicht b"):
        stelle_wieder_her(ziel, neu_db, neu_archiv, SCHLUESSEL, gesellschaft="b")
    assert all(z == [] for z in tabelleninhalt(neu_db).values())
    assert not neu_archiv.exists()
    w = stelle_wieder_her(
        ziel, neu_db, neu_archiv, SCHLUESSEL, gesellschaft="b", fremde=True
    )
    assert w.tabellen["belege"] == 4


def test_sicherung_der_systemdatenbank(tmp_path):
    """Befund B-M9: eigene Art „system“ — nur als solche zurückzuspielen."""
    db, _ = befuelle(tmp_path)
    ziel = tmp_path / "system.sicherung"
    e = erstelle(db, None, ziel, SCHLUESSEL, system=True)
    assert e.manifest["inhalt"] == "system" and e.manifest["gesellschaft"] is None
    with pytest.raises(SicherungError, match="Systemdatenbank"):
        stelle_wieder_her(ziel, url(tmp_path / "x.db"), None, SCHLUESSEL)
    w = stelle_wieder_her(ziel, url(tmp_path / "y.db"), None, SCHLUESSEL, system=True)
    assert w.tabellen["auth_benutzer"] == 1
    gesellschaft = tmp_path / "g.sicherung"
    erstelle(db, None, gesellschaft, SCHLUESSEL, gesellschaft="standard")
    with pytest.raises(SicherungError, match="keine Sicherung der Systemdatenbank"):
        stelle_wieder_her(
            gesellschaft, url(tmp_path / "z.db"), None, SCHLUESSEL, system=True
        )


# ---------------------------------------------------------------------------
# Nachprüfung Runde 2
# ---------------------------------------------------------------------------


def test_fehlende_oder_fremde_sqlite_datei_wird_nicht_gesichert(tmp_path):
    """NEU-M2 = R2-N6: Cron aus einem anderen Arbeitsverzeichnis (``--db``
    relativ) oder ein Tippfehler — kein „Gesichert: 0 Tabellen“, keine neue Datei."""
    import sqlite3

    fehlt = tmp_path / "tippfehler.db"
    with pytest.raises(SicherungError, match="gibt es nicht"):
        erstelle(url(fehlt), None, tmp_path / "s1.sicherung", SCHLUESSEL)
    assert not fehlt.exists() and not (tmp_path / "s1.sicherung").exists()
    fremd = tmp_path / "fremd.db"
    with sqlite3.connect(fremd) as v:
        v.execute("CREATE TABLE notizen (text TEXT)")
    with pytest.raises(SicherungError, match="keine Tabellen von accounti"):
        erstelle(url(fremd), None, tmp_path / "s2.sicherung", SCHLUESSEL)
    assert not (tmp_path / "s2.sicherung").exists()


def test_zwischenkopie_liegt_neben_der_datenbank(tmp_path, monkeypatch):
    """R2-N5, Runde 3 (N-R3-4): die Kopie der SQLite-Datei nicht im Temporärordner
    (im Container ein tmpfs im Speicher) und nicht im Sicherungsordner (oft ein
    entferntes Laufwerk), sondern neben der Datenbank — und hinterher weg."""
    from accounti.betrieb import sicherung

    db, archiv = befuelle(tmp_path)
    ziel = tmp_path / "sicherungen" / "s.sicherung"
    gesehen: dict[str, list[str]] = {}
    original = sicherung._zeilen

    def zeilen(verbindung, tabelle):
        if not gesehen:
            for ort, ordner in (("datenbank", tmp_path), ("ziel", ziel.parent)):
                gesehen[ort] = [p.name for p in ordner.glob(".accounti-sicherung-*")]
        yield from original(verbindung, tabelle)

    def verboten() -> str:
        raise AssertionError("Temporärordner benutzt")

    monkeypatch.setattr(sicherung, "_zeilen", zeilen)
    monkeypatch.setattr(tempfile, "gettempdir", verboten)
    erstelle(db, archiv, ziel, SCHLUESSEL)
    assert len(gesehen["datenbank"]) == 1 and gesehen["ziel"] == []
    assert [p.name for p in ziel.parent.iterdir()] == ["s.sicherung"]
    assert not list(tmp_path.glob(".accounti-sicherung-*"))


# ---------------------------------------------------------------------------
# Verzahnung mit Baustein 7: Journal, Korrekturen, Monatssperre
# ---------------------------------------------------------------------------


def _mit_journal(db: str) -> str:
    """Buchungen mit Freigabe, Storno, Korrektur, Export-Eintrag und einem
    festgeschriebenen Monat — gibt den Kopf des Journals zurück."""
    from accounti.pruefung.journal import pruefe_journal, schreibe
    from accounti.pruefung.perioden import schliesse
    from accounti.pruefung.storno import freigeben, korrigiere, storniere

    engine, fabrik = session_factory(db)
    init_db(engine)
    with fabrik() as s:
        ids = []
        for tag, netto in ((date(2026, 8, 3), "100.00"), (date(2026, 9, 1), "0.01")):
            b = Buchungssatz(
                datum=tag,
                soll_konto="4930",
                haben_konto="1200",
                betrag_netto=Decimal(netto),
                steuer_schluessel=9,
                steuer_betrag=Decimal("19.00"),
                buchungstext="Bürobedarf",
                status=BuchungStatus.ZUR_PRUEFUNG,
                confidence=0.5,
            )
            speichere_buchung(s, b)
            ids.append(str(b.id))
        s.flush()
        for i in ids:
            freigeben(s, i, "chef")
        storniere(s, ids[0], grund="doppelt", von="chef")
        korrigiere(s, ids[1], "4940", "1200", steuer=9, von="chef", grund="Konto")
        schreibe(s, "export", "export", "datev", nachher={"anzahl": 3})
        s.commit()
        schliesse(s, "2026-08", "chef", trotzdem=True)
        s.commit()
        p = pruefe_journal(s)
        assert p.in_ordnung, [b.text for b in p.befunde]
    engine.dispose()
    return f"{p.kopf_nr}:{p.kopf_hash}"


def _baustein_7_rundlauf(tmp_path: Path, quelle: str, ziel_db: str) -> None:
    from accounti.db.tabellen import UnveraenderbarError
    from accounti.db.tabellen_abschluss import JahrGesperrtError
    from accounti.db.tabellen_pruefung import BuchungssatzRow
    from accounti.pruefung.journal import pruefe_journal

    kopf = _mit_journal(quelle)
    ziel = tmp_path / "b7.accounti"
    e = erstelle(quelle, None, ziel, SCHLUESSEL)
    assert e.tabellen["journal"] >= 10
    assert e.tabellen["buchungskorrekturen"] == 2
    assert e.tabellen["periodenabschluesse"] == 1
    w = stelle_wieder_her(ziel, ziel_db, None, SCHLUESSEL)
    assert w.tabellen == e.tabellen
    vorher, nachher = tabelleninhalt(quelle), tabelleninhalt(ziel_db)
    for name in ("journal", "buchungskorrekturen", "periodenabschluesse"):
        assert nachher[name] == vorher[name], name
    engine, fabrik = session_factory(ziel_db)
    with fabrik() as s:
        # Kette, Verlauf und Bestand passen — auch gegen den notierten Kopf
        p = pruefe_journal(s, kopf=kopf)
        assert p.in_ordnung, [b.text for b in p.befunde]
        # die Sperren wirken nach der Wiederherstellung weiter
        alt = s.execute(
            select(BuchungssatzRow).where(
                BuchungssatzRow.datum == date(2026, 8, 3),
                BuchungssatzRow.storno_von.is_(None),
            )
        ).scalar_one()
        alt.buchungstext = "geändert"
        with pytest.raises((JahrGesperrtError, UnveraenderbarError)):
            s.flush()
        s.rollback()
    if engine.dialect.name == "sqlite":
        with engine.connect() as v:
            trigger = set(
                v.execute(
                    text("SELECT name FROM sqlite_master WHERE type = 'trigger'")
                ).scalars()
            )
            assert {
                "journal_kein_update",
                "journal_kein_delete",
                "buchungskorrekturen_kein_update",
                "buchungskorrekturen_kein_delete",
            } <= trigger
            for sql in (
                "UPDATE journal SET person = 'x'",
                "DELETE FROM buchungskorrekturen",
            ):
                with pytest.raises(Exception, match="unveränderbar"):
                    v.execute(text(sql))
                v.rollback()
    engine.dispose()


def test_journal_und_korrekturen_im_rundlauf(tmp_path):
    """Die Wiederherstellung schreibt per Core auf der Verbindung — an den
    ORM-Sperren vorbei, und die Trigger nehmen Einfügen an. Danach ist das Journal
    in Ordnung, und Trigger wie Sperren wirken weiter."""
    _baustein_7_rundlauf(
        tmp_path, url(tmp_path / "quelle.db"), url(tmp_path / "ziel.db")
    )


@mit_postgresql
def test_journal_und_korrekturen_im_rundlauf_postgresql(tmp_path, pg_datenbank):
    _baustein_7_rundlauf(tmp_path, pg_datenbank(), pg_datenbank())


# ---------------------------------------------------------------------------
# Baustein 10b: Kontierungsgründe (nur anfügen) und gelernte Regeln (Journal)
# ---------------------------------------------------------------------------


def _kontierung_rundlauf(tmp_path: Path, quelle: str, ziel_db: str) -> None:
    from accounti.db.repo_kontierung import speichere_kontierungsgrund
    from accounti.db.tabellen import UnveraenderbarError
    from accounti.db.tabellen_kontierung import KontierungsgrundRow
    from accounti.klassifikation.lernen import deaktiviere, lerne_regex
    from accounti.pruefung.journal import pruefe_journal

    engine, fabrik = session_factory(quelle)
    init_db(engine)
    with fabrik() as s:
        b = Buchungssatz(
            datum=date(2026, 9, 30),
            soll_konto="4980",
            haben_konto="1200",
            betrag_netto=Decimal("50.00"),
            buchungstext="Bürobedarf",
            status=BuchungStatus.ZUR_PRUEFUNG,
            confidence=0.62,
        )
        speichere_buchung(s, b)
        speichere_kontierungsgrund(s, b.id, quelle="llm", begruendung="Bürobedarf äöü")
        lerne_regex(s, "telekom", "telekom", "4920", "1200", 9, "jan")
        aus = lerne_regex(s, "aral", "aral", "4530", "1200", 9, "jan")
        deaktiviere(s, aus.id, "eva", "Privatwagen")
        s.commit()
        assert pruefe_journal(s).in_ordnung
    engine.dispose()
    ziel = tmp_path / "10b.accounti"
    e = erstelle(quelle, None, ziel, SCHLUESSEL)
    assert e.tabellen["kontierungsgruende"] == 1
    assert e.tabellen["kontierungsregeln"] == 2
    w = stelle_wieder_her(ziel, ziel_db, None, SCHLUESSEL)
    assert w.tabellen == e.tabellen
    vorher, nachher = tabelleninhalt(quelle), tabelleninhalt(ziel_db)
    for name in ("kontierungsgruende", "kontierungsregeln", "journal"):
        assert nachher[name] == vorher[name], name
    engine, fabrik = session_factory(ziel_db)
    with fabrik() as s:
        p = pruefe_journal(s)
        assert p.in_ordnung, [x.text for x in p.befunde]
        zeile = s.execute(select(KontierungsgrundRow)).scalar_one()
        zeile.begruendung = "geändert"
        with pytest.raises(UnveraenderbarError):
            s.flush()
        s.rollback()
    if engine.dialect.name == "sqlite":
        with engine.connect() as v:
            with pytest.raises(Exception, match="unveränderbar"):
                v.execute(text("UPDATE kontierungsgruende SET begruendung = 'x'"))
            v.rollback()
    engine.dispose()


def test_kontierung_im_rundlauf(tmp_path):
    """Die Nur-anfügen-Trigger stehen dem Zurückspielen nicht im Weg und wirken
    danach; gelernte Regeln und Journal passen zusammen."""
    _kontierung_rundlauf(
        tmp_path, url(tmp_path / "quelle.db"), url(tmp_path / "ziel.db")
    )


@mit_postgresql
def test_kontierung_im_rundlauf_postgresql(tmp_path, pg_datenbank):
    _kontierung_rundlauf(tmp_path, pg_datenbank(), pg_datenbank())


def _vorlieben_in(db: str) -> list[tuple]:
    engine, _ = session_factory(db)
    with engine.connect() as v:
        zeilen = v.execute(
            text(
                "SELECT name, sprache, darstellung, fachansicht, betraege_verbergen, "
                "tastenkuerzel FROM auth_benutzer ORDER BY name"
            )
        ).all()
        vermerk = v.execute(text("SELECT version_num FROM alembic_version")).all()
    engine.dispose()
    return [tuple(z) for z in zeilen] + [tuple(z[0] for z in vermerk)]


def test_rundlauf_mit_vorlieben(tmp_path):
    """Baustein 10c P1: Die Vorlieben kommen generisch über die Metadaten mit; eine
    Sicherung von vor der Migration (ohne die Spalten) lässt sich einspielen — das Ziel
    legt ``init_db`` nach dem neuen Code an, vermerkt ``SCHEMA_STAND``, und die Zeilen
    bekommen die Standardwerte."""
    from accounti.auth.dienst import Vorlieben, setze_vorlieben
    from accounti.db import SCHEMA_STAND
    from tests.test_migration_web import VOR, alembic, ok

    db = url(tmp_path / "system.db")
    engine, fabrik = session_factory(db)
    init_db(engine)
    with fabrik() as s:
        jan = lege_person_an(s, "jan", Rolle.BUCHHALTER)
        setze_vorlieben(
            s,
            jan.benutzer.id,
            Vorlieben(
                sprache="en",
                darstellung="dunkel",
                fachansicht=True,
                tastenkuerzel=False,
            ),
        )
        s.commit()
    engine.dispose()
    ziel = tmp_path / "neu.accounti"
    erstelle(db, None, ziel, SCHLUESSEL, system=True)
    neu = url(tmp_path / "zurueck.db")
    stelle_wieder_her(ziel, neu, None, SCHLUESSEL, system=True)
    assert _vorlieben_in(neu) == [
        ("jan", "en", "dunkel", 1, 0, 0),
        (SCHEMA_STAND,),
    ]

    alt = tmp_path / "alt.db"
    ok(alembic(alt, "upgrade", VOR))
    import sqlite3

    with sqlite3.connect(alt) as v:
        v.execute(
            "INSERT INTO auth_benutzer (id, name, passwort_hash, totp_aktiv, "
            "fehlversuche, cli_fehlversuche, aktiv, angelegt_am, sprache) VALUES "
            f"('{uuid4()}', 'leo', 'h', 0, 0, 0, 1, '2026-10-01 09:00:00', 'de')"
        )
    alt_ziel = tmp_path / "alt.accounti"
    erstelle(url(alt), None, alt_ziel, SCHLUESSEL, system=True)
    aus_alt = url(tmp_path / "aus-alt.db")
    stelle_wieder_her(alt_ziel, aus_alt, None, SCHLUESSEL, system=True)
    assert _vorlieben_in(aus_alt) == [
        ("leo", "de", "auto", 0, 0, 1),
        (SCHEMA_STAND,),
    ]


# ---------------------------------------------------------------------------
# Baustein 10c P4b: Einstellungsversionen, Anträge, Geheimnisse (A52, AK35)
# ---------------------------------------------------------------------------


def _einstellungen_rundlauf(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, quelle: str, ziel_db: str
) -> None:
    from accounti.bank.tresor import neuer_schluessel
    from accounti.db.repo_einstellungen import (
        lade_antraege,
        lade_versionen,
        pruefe_kette,
    )
    from accounti.einstellungen.dienst import (
        bestaetige_antrag,
        lehne_antrag_ab,
        setze_feld,
        setze_geheimnis,
        verfalle_antraege,
    )
    from accounti.einstellungen.leser import (
        DatenbankQuelle,
        GeheimnisError,
        geheimnis,
        mit_quelle,
    )
    from accounti.pruefung.journal import pruefe_journal
    from tests.auth_hilfe import setze_schluessel
    from tests.test_einstellungen_antraege import (
        ANNA,
        BERT,
        MANDANT,
        ZAHLUNG,
        mit_benutzern,
    )

    tresor = setze_schluessel(monkeypatch)
    pfad = tmp_path / "accounti.yaml"
    pfad.write_text(MANDANT + ZAHLUNG, encoding="utf-8")
    engine, fabrik = session_factory(quelle)
    init_db(engine)
    jetzt = datetime.now()

    def setze(ziel: str, wert: object, am: datetime = jetzt) -> int | None:
        with mit_quelle(DatenbankQuelle(quelle)), fabrik() as s:
            ergebnis = setze_feld(
                s,
                pfad,
                ziel,
                wert,
                person="anna",
                grund="Probe",
                quelle="cli",
                bestaetigung=ANNA,
                berechtigte=mit_benutzern,
                jetzt=am,
            )
            s.commit()
        return ergebnis.antrag

    # Prüfung P4b tests-11: auch entschiedene Anträge (bestätigt, abgelehnt,
    # abgelaufen) gehen durch den Rundlauf, nicht nur ein offener
    setze("mandant.rechnung.zahlungsziel_tage", 21)
    bestaetigt = setze("zahlung.vier_augen", False)  # Lockerung: Antrag
    assert bestaetigt is not None
    with mit_quelle(DatenbankQuelle(quelle)), fabrik() as s:
        bestaetige_antrag(
            s,
            pfad,
            bestaetigt,
            person="bert",
            bestaetigung=BERT,
            berechtigte=mit_benutzern,
            jetzt=jetzt,
        )
        s.commit()
    assert setze("zahlung.vier_augen", True) is None  # anschalten: K1
    abgelehnt = setze("zahlung.hoechstbetrag", 9000)
    assert abgelehnt is not None
    with fabrik() as s:
        lehne_antrag_ab(
            s,
            abgelehnt,
            person="bert",
            grund="nicht nötig",
            bestaetigung=BERT,
            berechtigte=mit_benutzern,
            jetzt=jetzt,
        )
        s.commit()
    abgelaufen = setze("zahlung.hoechstbetrag", 5000, jetzt - timedelta(days=8))
    with fabrik() as s:
        assert verfalle_antraege(s, jetzt=jetzt) == [abgelaufen]
        s.commit()
    assert setze("zahlung.vier_augen", False) is not None  # bleibt offen
    with fabrik() as s:
        setze_geheimnis(
            s,
            "standard",
            "llm.api_key",
            "sk-probe-4711",
            person="anna",
            schluessel=tresor,
        )
        s.commit()
    engine.dispose()
    ziel = tmp_path / "p4b.accounti"
    e = erstelle(quelle, None, ziel, SCHLUESSEL)
    assert e.tabellen["einstellungen"] == 3  # mandant v1, zahlung v1 und v2
    assert e.tabellen["einstellungsantraege"] == 4
    assert e.tabellen["geheimnisse"] == 1
    roh = ziel.read_bytes()
    assert b"sk-probe-4711" not in roh and b"Muster GmbH" not in roh
    w = stelle_wieder_her(ziel, ziel_db, None, SCHLUESSEL)
    assert w.tabellen == e.tabellen
    vorher, nachher = tabelleninhalt(quelle), tabelleninhalt(ziel_db)
    for name in ("einstellungen", "einstellungsantraege", "geheimnisse", "journal"):
        assert nachher[name] == vorher[name], name
    engine, fabrik = session_factory(ziel_db)
    with fabrik() as s:
        assert pruefe_kette(s) == []
        p = pruefe_journal(s)
        assert p.in_ordnung, [x.text for x in p.befunde]
        assert [v.version for v in lade_versionen(s, "mandant")] == [1]
        antraege = lade_antraege(s)
        assert [(a.status, a.entschieden_von) for a in antraege] == [
            ("bestaetigt", "bert"),
            ("abgelehnt", "bert"),
            ("abgelaufen", None),
            ("offen", None),
        ]
        assert antraege[0].versionen == {"zahlung": 1}
        assert antraege[1].entscheidungsgrund == "nicht nötig"
        (version,) = [v for v in lade_versionen(s, "zahlung") if v.version == 1]
        assert version.antrag_id == bestaetigt
    engine.dispose()
    with mit_quelle(DatenbankQuelle(ziel_db)):
        assert geheimnis("llm.api_key") == "sk-probe-4711"
        anderer = {"ACCOUNTI_SCHLUESSEL": neuer_schluessel()}
        with pytest.raises(GeheimnisError, match="nicht entschlüsseln") as fehler:
            geheimnis("llm.api_key", anderer)
        assert "sk-probe" not in str(fehler.value)


def test_einstellungen_antraege_geheimnisse_im_rundlauf(tmp_path, monkeypatch):
    """AK35: Versionen, Anträge und Geheimnisse kommen vollständig zurück; die Kette
    ist gültig, das Geheimnis mit demselben Schlüssel lesbar, mit anderem nicht."""
    _einstellungen_rundlauf(
        tmp_path, monkeypatch, url(tmp_path / "quelle.db"), url(tmp_path / "ziel.db")
    )


@mit_postgresql
def test_einstellungen_antraege_geheimnisse_im_rundlauf_postgresql(
    tmp_path, monkeypatch, pg_datenbank
):
    """Die Trigger (nur anfügen, Status nur aus „offen“) blockieren das Einspielen
    nicht."""
    _einstellungen_rundlauf(tmp_path, monkeypatch, pg_datenbank(), pg_datenbank())
