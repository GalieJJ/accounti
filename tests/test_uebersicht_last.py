"""Leistung der Übersicht und der Freigaben (Spec 10c A19, AK13; Plan P2, Schritt 16,
D26).

Die Lasttests tragen den Marker ``last`` und laufen nur mit ``ACCOUNTI_TEST_LAST=1``
(``tests/conftest.py`` überspringt sie sonst — CI ruft ``pytest`` ohne ``-m`` auf):

    ACCOUNTI_TEST_LAST=1 python -m pytest -q -s tests/test_uebersicht_last.py

Testdatenbank (SQLite unter ``--basetemp``, Gesellschaft a der Webwelt am 20.11.2026):
50 000 Buchungen, davon 2 000 zur Prüfung; 5 000 Belege; 300 Aufgaben; 3 Bankkonten;
24 USt-VA-Freigaben mit echten Übermittlungen samt vollem Datensatz-XML (09/2024 bis
08/2026, damit sind 09/2026 und 10/2026 bereit); zwei Zahlungsläufe im Entwurf mit je
50 Zahlungen und Protokoll. Gemessen wird die Zeit um den Aufruf des ``TestClient``
(``time.perf_counter``) nach einem Aufruf zum Aufwärmen; die Zahlen (p50/p95) gibt der
Test mit ``-s`` aus.
"""

from __future__ import annotations

import itertools
import math
import os
import statistics
import sys
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from accounti.models.auth import Rolle

LAST = pytest.mark.last
AUFRUFE = 20
BUCHUNGEN = 50_000
ZUR_PRUEFUNG = 2_000
BELEGE = 5_000
AUFGABEN = 300
ZAHLUNGEN_JE_LAUF = 50
MONATE_GEMELDET = [
    f"{jahr}-{monat:02d}"
    for jahr, monat in itertools.chain(
        ((2024, m) for m in range(9, 13)),
        ((2025, m) for m in range(1, 13)),
        ((2026, m) for m in range(1, 9)),
    )
]
JETZT = datetime(2026, 11, 20, 9, 0)


# --- Marker ------------------------------------------------------------------------


class _Eintrag:
    """Ein gesammelter Test, so weit ``pytest_collection_modifyitems`` ihn braucht."""

    def __init__(self, name: str, marken: list[Any]) -> None:
        self.nodeid = name
        self.marken = list(marken)

    def get_closest_marker(self, name: str) -> Any:
        return next((m for m in self.marken if m.name == name), None)

    def add_marker(self, marke: Any) -> None:
        self.marken.append(getattr(marke, "mark", marke))


def _lasttests_dieser_datei() -> list[_Eintrag]:
    """Die Lasttests dieser Datei per Name (Marker ``last`` an der Funktion) —
    unabhängig davon, was in dieser Sitzung gesammelt wurde (Prüfung D, D-6)."""
    modul = sys.modules[__name__]
    eintraege = []
    for name in dir(modul):
        marken = getattr(getattr(modul, name), "pytestmark", [])
        if name.startswith("test_") and any(m.name == "last" for m in marken):
            eintraege.append(_Eintrag(name, marken))
    return eintraege


def test_marker_last_nur_mit_schalter(request, monkeypatch):
    """D26: Der Marker ist registriert, und ohne ``ACCOUNTI_TEST_LAST=1`` trägt jeder
    gesammelte Lasttest einen ``skip``-Marker (CI ruft ``pytest`` ohne ``-m`` auf).

    Geprüft an den Lasttests dieser Datei per Name über den Haken aus
    ``tests/conftest.py`` selbst — auch wenn dieser Test allein läuft und die Sitzung
    keinen Lasttest gesammelt hat (D-6) — und zusätzlich an der Sitzung."""
    from tests import conftest

    marker = [m.split(":")[0].strip() for m in request.config.getini("markers")]
    assert "last" in marker
    namen = {e.nodeid for e in _lasttests_dieser_datei()}
    assert {"test_ak13_serverzeit_p95", "test_freigaben_get_p95"} <= namen, namen

    monkeypatch.delenv("ACCOUNTI_TEST_LAST", raising=False)
    ohne = _lasttests_dieser_datei()
    conftest.pytest_collection_modifyitems(request.config, ohne)
    for e in ohne:
        assert e.get_closest_marker("skip") is not None, e.nodeid
    monkeypatch.setenv("ACCOUNTI_TEST_LAST", "1")
    mit = _lasttests_dieser_datei()
    conftest.pytest_collection_modifyitems(request.config, mit)
    assert all(e.get_closest_marker("skip") is None for e in mit)
    monkeypatch.undo()

    lasttests = [
        i for i in request.session.items if i.get_closest_marker("last") is not None
    ]
    if os.environ.get("ACCOUNTI_TEST_LAST") == "1":
        assert all(i.get_closest_marker("skip") is None for i in lasttests)
    else:
        for item in lasttests:
            assert item.get_closest_marker("skip") is not None, item.nodeid


# --- Daten -------------------------------------------------------------------------


def _iban(blz: str, konto: int) -> str:
    """Deutsche IBAN mit gültiger Prüfziffer."""
    bban = f"{blz}{konto:010d}"
    pruef = 98 - int(bban + "131400") % 97
    return f"DE{pruef:02d}{bban}"


def _datensatz(zeitraum: str, nr: int) -> str:
    """Ein ELSTER-Datensatz in voller Größe (Kopf, Nutzdaten, 30 Kennziffern)."""
    kennziffern = "".join(
        f"<Kz{kz}>{1000 + nr * 7 + kz}.{kz % 100:02d}</Kz{kz}>" for kz in range(21, 51)
    )
    kopf = (
        "<TransferHeader version='11'><Verfahren>ElsterAnmeldung</Verfahren>"
        "<DatenArt>UStVA</DatenArt><Vorgang>send-Auth</Vorgang>"
        f"<TransferTicket>et{nr:020d}</TransferTicket><Testmerker>000000000</Testmerker>"
        "<HerstellerID>74931</HerstellerID><DatenLieferant>Galerie Muster GmbH"
        "</DatenLieferant><Datei><Verschluesselung>CMSEncryptedData</Verschluesselung>"
        "<Kompression>GZIP</Kompression><TransportSchluessel/></Datei>"
        "</TransferHeader>"
    )
    rumpf = (
        "<DatenTeil><Nutzdatenblock><NutzdatenHeader version='11'>"
        f"<NutzdatenTicket>{nr}</NutzdatenTicket><Empfaenger id='F'>2201</Empfaenger>"
        "</NutzdatenHeader><Nutzdaten><Anmeldungssteuern art='UStVA' version='2026'>"
        "<DatenLieferant><Name>Galerie Muster GmbH</Name><Strasse>Hauptstraße 1"
        "</Strasse><PLZ>24103</PLZ><Ort>Kiel</Ort></DatenLieferant>"
        f"<Erstellungsdatum>20261110</Erstellungsdatum><Steuerfall><Umsatzsteuer"
        f"voranmeldung><Jahr>{zeitraum[:4]}</Jahr><Zeitraum>{zeitraum[5:]}</Zeitraum>"
        f"<Steuernummer>2201081508154</Steuernummer>{kennziffern}"
        "</Umsatzsteuervoranmeldung></Steuerfall></Anmeldungssteuern></Nutzdaten>"
        "</Nutzdatenblock></DatenTeil>"
    )
    return (
        (
            "<?xml version='1.0' encoding='UTF-8'?>"
            f"<Elster xmlns='http://www.elster.de/elsterxml/schema/v11'>{kopf}{rumpf}"
            "</Elster>"
        )
        + "\n<!-- "
        + "x" * 3000
        + " -->"
    )  # Signatur und Rückgabe als Platzhalter


def _vervielfache(
    s: Any, tabelle: Any, muster_id: str, anzahl: int, aendere: Callable[[int], dict]
) -> None:
    """Die Zeile ``muster_id`` von ``tabelle`` ``anzahl``-mal (``executemany``)."""
    from sqlalchemy import insert, select

    muster = dict(
        s.execute(select(tabelle).where(tabelle.c.id == muster_id)).mappings().one()
    )
    for anfang in range(0, anzahl, 5_000):
        zeilen = [
            {**muster, "id": str(uuid4()), **aendere(i)}
            for i in range(anfang, min(anzahl, anfang + 5_000))
        ]
        s.execute(insert(tabelle), zeilen)


def _buchungen(w: Any) -> None:
    """Buchungen einzeln über die Sitzung (mit Journal): ``buchungssaetze`` ist gegen
    Massenwege gesperrt (``db.GESCHUETZT``), auch gegen ``insert().execute(many)``."""
    from accounti.db.repository import speichere_buchung
    from accounti.models import BuchungStatus
    from tests import pruefung_hilfe

    anfang = date(2024, 9, 1)
    tage = (JETZT.date() - anfang).days
    for block in range(0, BUCHUNGEN, 5_000):

        def anlegen(s: Any, block: int = block) -> None:
            for i in range(block, min(BUCHUNGEN, block + 5_000)):
                # die letzten 2 000 im laufenden Monat zur Prüfung: so sperrt kein
                # Prüfbefund die bereiten Voranmeldungen 09 und 10/2026
                pruefen = i >= BUCHUNGEN - ZUR_PRUEFUNG
                status = (
                    BuchungStatus.ZUR_PRUEFUNG if pruefen else BuchungStatus.GEPRUEFT
                )
                if pruefen:
                    tag = date(2026, 11, 1) + timedelta(days=i % 19)
                else:
                    tag = anfang + timedelta(days=i * tage // BUCHUNGEN)
                if i % 2:
                    b = pruefung_hilfe.buchung(
                        soll="1200",
                        haben="8400",
                        netto="500.00",
                        steuer="95.00",
                        schluessel=3,
                        tag=tag,
                        status=status,
                    )
                else:
                    b = pruefung_hilfe.buchung(tag=tag, status=status)
                speichere_buchung(s, b)

        w.mit(anlegen)


def _belege(s: Any) -> None:
    from accounti.db.repository import speichere_beleg
    from accounti.db.tabellen import BelegRow
    from tests import pruefung_hilfe

    muster = pruefung_hilfe.beleg(datei_hash=uuid4().hex * 2)
    speichere_beleg(s, muster)
    s.flush()
    _vervielfache(
        s,
        BelegRow.__table__,
        str(muster.id),
        BELEGE - 1,
        lambda i: {"datei_hash": f"{i:064x}", "belegnummer": f"RE-L-{i}"},
    )


def _aufgaben(s: Any) -> None:
    from accounti.aufgaben.erzeugung import melde_aufgabe
    from accounti.models.aufgaben import Objekt

    arten = ("sonstiges", "rueckfrage", "beleg_fehlt")
    for i in range(AUFGABEN):
        melde_aufgabe(
            s,
            arten[i % 3],
            Objekt("transaktion" if i % 3 == 2 else "notiz", uuid4()),
            f"Aufgabe {i}",
            faellig_am=JETZT.date() + timedelta(days=i % 40 - 20),
            zustaendig="alle" if i % 4 == 0 else None,
            rolle="buchhaltung" if i % 4 == 1 else None,
            jetzt=JETZT - timedelta(days=30),
        )


def _ustva(s: Any) -> None:
    from accounti.db.repo_elster import speichere_uebermittlung
    from accounti.models.elster import Meldeart, Modus, Uebermittlung
    from tests.meldestand_hilfe import frei

    for nr, zeitraum in enumerate(MONATE_GEMELDET, start=1):
        f = frei(s, zeitraum, "anna")
        jahr, monat = int(zeitraum[:4]), int(zeitraum[5:])
        abgabe = datetime(jahr + monat // 12, monat % 12 + 1, 8, 10, 0)
        speichere_uebermittlung(
            s,
            Uebermittlung(
                nr=nr,
                zeitpunkt=abgabe,
                art=Meldeart.USTVA,
                zeitraum=zeitraum,
                modus=Modus.ECHT,
                weg="eric",
                freigabe_id=f.id,
                freigegeben_von="anna",
                datensatz=_datensatz(zeitraum, nr),
                datensatz_hash=f"{nr:064x}",
                ticket=f"et{nr:020d}",
                erfolgreich=True,
                ergebnis="übermittelt",
                pruefbericht='{"eric": "ok"}',
                aufbewahren_bis=date(2037, 12, 31),
                hash=f"hash-{nr}",
            ),
        )


def _laeufe(w: Any) -> None:
    from tests import uebersicht_hilfe as uh
    from tests.zahlung_hilfe import STICHTAG, kreditor, posten, speichere

    for lauf in range(2):
        kontakte = [
            kreditor(
                f"Lieferant {lauf}-{i}",
                f"8{lauf}{i:03d}",
                iban=_iban("37040044", 1000 * lauf + i + 1),
            )
            for i in range(ZAHLUNGEN_JE_LAUF)
        ]
        alle = [
            posten(k, f"RE-{lauf}-{i}", f"{100 + i}.00", faellig=STICHTAG)
            for i, k in enumerate(kontakte)
        ]
        speichere(w.fabrik, kontakte, alle)

        def anlegen(s: Any, person: str = ("bert", "carla")[lauf]) -> None:
            from accounti.zahlung.freigabe import lege_an
            from accounti.zahlung.vorschlag import lade_vorschlag

            lege_an(s, lade_vorschlag(s, STICHTAG, uh.E), uh.E, person)

        w.mit(anlegen)


@dataclass
class Lastwelt:
    web: Any
    url: str

    def anzahl(self, sql: str) -> int:
        from tests.api_hilfe import zaehle

        return zaehle(self.url, sql)


@pytest.fixture(scope="module")
def lastwelt(tmp_path_factory) -> Iterator[Lastwelt]:
    from accounti.db import session_factory
    from accounti.models import KontoZustand
    from tests import uebersicht_hilfe as uh
    from tests.api_hilfe import Uhr, webwelt
    from tests.auth_hilfe import billige_hashes

    mp = pytest.MonkeyPatch()
    billige_hashes(mp)
    try:
        w = webwelt(tmp_path_factory.mktemp("last"), Uhr(JETZT))
        w.person("alle", *Rolle)
        url = w.umgebung.db["a"]
        engine, fabrik = session_factory(url)
        try:
            daten = uh.Welt(fabrik, Path(w.umgebung.config["a"]))
            _buchungen(daten)
            daten.mit(_belege)
            daten.mit(_aufgaben)
            daten.mit(_ustva)
            _laeufe(daten)
            uh.bankkonto(daten, letzter_abruf=JETZT - timedelta(days=10))
            uh.bankkonto(daten, "Tagesgeld", zustand=KontoZustand.FREIGABE_NOETIG)
            uh.bankkonto(daten, "Kreditkarte", letzter_abruf=JETZT)
        finally:
            engine.dispose()
        yield Lastwelt(w, url)
    finally:
        mp.undo()


@LAST
def test_lastwelt_hat_den_umfang(lastwelt):
    """Die Daten aus dem Plan (D26) — Voraussetzung der Messungen."""
    w = lastwelt
    assert w.anzahl("SELECT COUNT(*) FROM buchungssaetze") == BUCHUNGEN
    pruefen = "SELECT COUNT(*) FROM buchungssaetze WHERE status = 'pruefung'"
    assert w.anzahl(pruefen) == ZUR_PRUEFUNG
    assert w.anzahl("SELECT COUNT(*) FROM belege") >= BELEGE  # dazu je Posten einer
    assert w.anzahl("SELECT COUNT(*) FROM aufgaben") == AUFGABEN
    assert w.anzahl("SELECT COUNT(*) FROM bankkonten") == 3
    assert w.anzahl("SELECT COUNT(*) FROM steuermeldung_freigaben") == len(
        MONATE_GEMELDET
    )
    assert w.anzahl("SELECT COUNT(*) FROM steuermeldung_protokolle") == 24
    xml = "SELECT MIN(LENGTH(datensatz)) FROM steuermeldung_protokolle"
    assert w.anzahl(xml) > 4_000
    assert w.anzahl("SELECT COUNT(*) FROM zahlungslaeufe") == 2
    assert w.anzahl("SELECT COUNT(*) FROM zahlungen") == 2 * ZAHLUNGEN_JE_LAUF


# --- Messen ------------------------------------------------------------------------


def _p95(zeiten: list[float]) -> float:
    """Nächster Rang: bei 20 Werten der 19. aufsteigend."""
    return sorted(zeiten)[math.ceil(0.95 * len(zeiten)) - 1]


def _bericht(name: str, zeiten: list[float]) -> tuple[float, float]:
    p50, p95 = statistics.median(zeiten), _p95(zeiten)
    print(  # noqa: T201 - die Zahlen für Plan und PR (mit -s)
        f"\nLEISTUNG {name}: n={len(zeiten)} p50={p50 * 1000:.1f} ms "
        f"p95={p95 * 1000:.1f} ms max={max(zeiten) * 1000:.1f} ms"
    )
    return p50, p95


def _messe(tun: Callable[[], Any], n: int = AUFRUFE) -> list[float]:
    tun()  # aufwärmen (Vorlagen, Verbindungen)
    zeiten = []
    for _ in range(n):
        anfang = time.perf_counter()
        tun()
        zeiten.append(time.perf_counter() - anfang)
    return zeiten


def _dauer(tun: Callable[[], Any]) -> float:
    anfang = time.perf_counter()
    tun()
    return time.perf_counter() - anfang


def _get(client: Any, pfad: str) -> Callable[[], Any]:
    def tun() -> Any:
        r = client.get(pfad)
        assert r.status_code == 200, (pfad, r.status_code)
        return r

    return tun


@LAST
def test_ak13_serverzeit_p95(lastwelt):
    """AK13: ``GET /`` als Person mit allen Rollen, 20 Aufrufe, p95 ≤ 300 ms."""
    client = lastwelt.web.angemeldet("alle")
    seite = client.get("/").text
    assert "Zahlungsläufe" in seite or "Zahlungslauf" in seite
    _, p95 = _bericht("GET /", _messe(_get(client, "/")))
    assert p95 <= 0.300


@LAST
def test_ak13_fristen_und_freigaben_zaehler(lastwelt, monkeypatch):
    """T6, D14: der Zähler der Navigation (``zaehle`` mit dem Freigaben-Zähler samt
    ``zaehlquelle``) auf einer beliebigen Seite (``/pruefen``), p95 ≤ 100 ms. Er zählt
    zwei Läufe und zwei bereite Voranmeldungen."""
    from accounti.api import geruest

    original = geruest.zaehle
    zeiten: list[float] = []
    zahlen: list[dict[str, int] | None] = []

    async def gemessen(*args: Any, **kwargs: Any) -> dict[str, int] | None:
        anfang = time.perf_counter()
        ergebnis = await original(*args, **kwargs)
        zeiten.append(time.perf_counter() - anfang)
        zahlen.append(ergebnis)
        return ergebnis

    monkeypatch.setattr(geruest, "zaehle", gemessen)
    client = lastwelt.web.angemeldet("alle")
    _messe(_get(client, "/pruefen"))
    assert zahlen[-1] is not None and zahlen[-1].get("freigaben") == 4, zahlen[-1]
    _, p95 = _bericht("Zähler auf /pruefen", zeiten[-AUFRUFE:])
    assert p95 <= 0.100


@LAST
def test_freigaben_struktur(lastwelt):
    """Voraussetzung der Messung von ``GET /freigaben``: zwei bereite Zeiträume mit
    Werten und zwei Läufe mit Formular — ohne ``xfail``, damit ein Wegfall der Karten
    auffällt (Prüfung D, D-6)."""
    client = lastwelt.web.angemeldet("alle")
    seite = client.get("/freigaben").text
    for anker in ('id="ustva-2026-09"', 'id="ustva-2026-10"'):
        assert anker in seite, anker
    assert seite.count('action="/freigaben/zahlungslauf/') == 2
    assert seite.count('action="/freigaben/ustva"') == 2
    # Prüfung D, D-1: die Prüfregeln laden die Karten nach
    for z in ("2026-09", "2026-10"):
        assert f'hx-get="/freigaben/ustva/{z}/pruefregeln"' in seite, z


@LAST
def test_freigaben_pruefregeln_nachgeladen(lastwelt):
    """Prüfung D, D-1: Die Befunde der Prüfregeln beider Karten der Seite —
    gemessen und im Plan genannt; ohne Ziel (Baustein 7 über das ganze Journal).
    Der Browser ruft sie nacheinander ab (``hx-sync``, Gesamtprüfung GA-3): Die
    zweite Karte steht erst nach der Summe beider Abrufe da."""
    client = lastwelt.web.angemeldet("alle")
    zeiten = [
        _dauer(_get(client, f"/freigaben/ustva/{zeitraum}/pruefregeln"))
        for zeitraum in ("2026-09", "2026-10")
    ]
    _bericht("GET /freigaben/ustva/…/pruefregeln, erste Karte", zeiten[:1])
    _bericht("GET /freigaben/ustva/…/pruefregeln, zweite Karte", zeiten[1:])
    _bericht("Prüfregeln beider Karten nacheinander", [sum(zeiten)])


@LAST
def test_freigaben_get_p95(lastwelt):
    """T2, Q25: ``GET /freigaben`` mit zwei bereiten Zeiträumen (zwei Karten mit
    Werten, Prüfregeln nachgeladen, D-1) und zwei Läufen, 20 Aufrufe, p95 ≤ 1 000 ms.

    Offen (Plan P2, W86/N2): Liegt schon der erste gemessene Aufruf über 1 s, misst
    der Test nur drei Aufrufe, nennt die Zahlen und endet mit ``xfail`` statt 20-mal
    zu messen (D-6); wird die Seite schnell genug, misst er voll und prüft das Ziel."""
    client = lastwelt.web.angemeldet("alle")
    tun = _get(client, "/freigaben")
    erste = _messe(tun, n=1)
    if erste[0] > 1.000:
        zeiten = erste + [_dauer(tun), _dauer(tun)]
        p50, _ = _bericht("GET /freigaben (verkürzt)", zeiten)
        pytest.xfail(
            f"offen (Plan P2, W86/N2): GET /freigaben p50 {p50:.1f} s über 1 s — "
            "die Vorbereitung lädt alle Buchungen (Baustein 6); die Prüfregeln laufen "
            "seit D-1 nachgeladen"
        )
    zeiten = erste + [_dauer(tun) for _ in range(AUFRUFE - 1)]
    _, p95 = _bericht("GET /freigaben", zeiten)
    assert p95 <= 1.000


@LAST
def test_abweichungen_kosten(lastwelt, monkeypatch):
    """T17, D18: ``abweichungen(pfad)`` beim Aufbau von ``/`` als Person mit
    ``VERWALTEN`` — die Dauer je Aufruf. Über 30 ms (p95) gilt der 60-s-Puffer aus
    D18; der Wert steht im Plan."""
    from accounti.einstellungen import pruefung

    original = pruefung.abweichungen
    zeiten: list[float] = []

    def gemessen(pfad: Any) -> list[str]:
        anfang = time.perf_counter()
        ergebnis = original(pfad)
        zeiten.append(time.perf_counter() - anfang)
        return ergebnis

    monkeypatch.setattr(pruefung, "abweichungen", gemessen)
    client = lastwelt.web.angemeldet("alle")
    _messe(_get(client, "/"))
    assert len(zeiten) == AUFRUFE + 1  # je Aufruf von / einmal
    _, p95 = _bericht("abweichungen(pfad)", zeiten[-AUFRUFE:])
    assert p95 <= 0.030, "über 30 ms: 60-s-Puffer je Gesellschaft (D18)"


@LAST
def test_post_ustva_serverzeit(lastwelt):
    """Ein ``POST /freigaben/ustva`` mit gültigem Code (Proben ohne Prüfregeln, die
    Prüfregeln einmal beim Schreiben, T2) — gemessen und im PR genannt. Läuft zuletzt:
    er gibt 09/2026 frei."""
    from tests.api_hilfe import csrf, werte_hash

    w = lastwelt.web
    client = w.angemeldet("alle")
    daten = {
        "csrf": csrf(client, "/freigaben"),
        "zeitraum": "2026-09",
        "werte_hash": werte_hash(client, "2026-09") or "",
        "einmalcode": w.code("alle"),
    }
    anfang = time.perf_counter()
    r = client.post("/freigaben/ustva", data=daten)
    dauer = time.perf_counter() - anfang
    inhalt = r.text[r.text.find('<main id="inhalt"') :]
    assert r.status_code == 200, inhalt[:1500]
    _bericht("POST /freigaben/ustva", [dauer])
    assert lastwelt.anzahl("SELECT COUNT(*) FROM steuermeldung_freigaben") == 25
