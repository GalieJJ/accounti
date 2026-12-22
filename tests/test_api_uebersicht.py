"""Übersicht „Heute zu tun“ im Browser: ``GET /`` (Spec 10c A12–A21, AK9–AK12, AK14,
AK63; Plan P2, Schritt 12, D2, D2a, D3, D15–D17, D21a).

Die Seite zeigt dieselbe Fachfunktion wie ``accounti uebersicht`` (``lade_uebersicht``):
Karten nach Dringlichkeit, die Zeile „Erledigt“ oder „Alles erledigt“, „In anderen
Gesellschaften“ und den Schalter „Beträge verbergen“. Die Welt steht am 20.11.2026
(wie ``tests/uebersicht_hilfe.HEUTE``); Testdaten über die Fachfunktionen in der
Datenbank der Gesellschaft a.
"""

from __future__ import annotations

import ast
import itertools
import json
import re
from datetime import date, datetime
from decimal import Decimal
from html import unescape
from pathlib import Path

import click
import pytest
from sqlalchemy import select
from sqlalchemy import text as sql
from typer.testing import CliRunner

from accounti.db import session_factory
from accounti.i18n import betrag
from accounti.models import KontoZustand
from accounti.models.auth import ROLLEN_RECHTE, Rolle
from accounti.uebersicht import TITEL, Kartenart, Uebersichtseinstellungen
from accounti.uebersicht import lade_uebersicht as lade_fachlich
from tests.api_hilfe import Uhr, Webwelt, csrf, webwelt
from tests.auth_hilfe import billige_hashes
from tests.meldestand_hilfe import T0, frei, gemeldet
from tests.pg_hilfe import mit_postgresql, pg_datenbank  # noqa: F401
from tests.test_api_bestand_design import Baum, text
from tests.uebersicht_hilfe import (
    Welt,
    aufgabe,
    bankkonto,
    buchung_zur_pruefung,
    lauf,
)

HX = {"HX-Request": "true"}
HEUTE = date(2026, 11, 20)
QUELLE = Path(__file__).resolve().parents[1] / "src" / "accounti"


def _welt(
    pfad: Path,
    jetzt: datetime = datetime(2026, 11, 20, 9, 0),
    db: dict[str, str] | None = None,
) -> Webwelt:
    pfad.mkdir()
    return webwelt(pfad, Uhr(jetzt), db=db)


def _personen(w: Webwelt) -> Webwelt:
    w.person("jan", Rolle.BUCHHALTER)
    w.person("eva", Rolle.FREIGEBER)
    w.person("bea", Rolle.BETRACHTER)
    w.person("vera", Rolle.VERWALTER)
    w.person("alle", *Rolle)
    with w.system() as s:
        s.execute(
            sql(
                "UPDATE auth_benutzer SET anzeigename = 'Jan Hansen' WHERE name = 'jan'"
            )
        )
        s.commit()
    return w


@pytest.fixture
def welt(tmp_path, monkeypatch):
    billige_hashes(monkeypatch)
    return _personen(_welt(tmp_path / "web"))


@pytest.fixture
def daten(welt, monkeypatch):
    """Datenbank der Gesellschaft a für die Hilfen aus ``tests/uebersicht_hilfe``
    (Kreditorkonten ab 70100 — 70001 und 70009 tragen die Gesellschaften a und b)."""
    from tests import uebersicht_hilfe

    monkeypatch.setattr(uebersicht_hilfe, "_NR", itertools.count(100))
    engine, fabrik = session_factory(welt.umgebung.db["a"])
    yield Welt(fabrik, Path(welt.umgebung.config["a"]))
    engine.dispose()


def _konfiguration(w: Webwelt, zusatz: str) -> None:
    with open(w.umgebung.config["a"], "a", encoding="utf-8") as datei:
        datei.write(zusatz)


def _alle_karten_offen(d: Welt) -> None:
    """Jede Karte mit P2-Quelle hat einen offenen Eintrag (wie im Fachtest)."""
    buchung_zur_pruefung(d)
    lauf(d, person="bert")
    d.mit(lambda s: gemeldet(s, "2026-09", frei(s, "2026-09", "anna")))
    aufgabe(d, "Rückruf Steuerbüro", zustaendig="jan")
    aufgabe(d, "Beleg fehlt – Amazon", art="beleg_fehlt", typ="transaktion")
    bankkonto(d, letzter_abruf=datetime(2026, 11, 10, 8, 0))
    bankkonto(d, "Tagesgeld", zustand=KontoZustand.FREIGABE_NOETIG)


def _main(html: str) -> str:
    return html[html.index("<main") : html.index("</main>")]


def _heute(baum: Baum) -> object | None:
    """Der Abschnitt „Heute zu tun“."""
    return next(
        (
            e
            for e in baum.alle("section")
            if e.attrs.get("aria-labelledby") == "heute-titel"
        ),
        None,
    )


def _karten(html: str) -> list[tuple[str, str | None]]:
    """(Titel, Anzahl) je Karte unter „Heute zu tun“, in der Reihenfolge der Seite."""
    baum = Baum(_main(html))
    heute = _heute(baum)
    if heute is None:
        return []
    karten = []
    for h in baum.elemente:
        if "karte-titel" not in h.klassen or heute not in h.eltern:
            continue
        zahl = [
            e for e in baum.elemente if h in e.eltern and "karte-anzahl" in e.klassen
        ]
        titel, anzahl = text(h), text(zahl[0]) if zahl else None
        if anzahl:
            titel = titel[: -len(anzahl)].strip()
        karten.append((titel, anzahl))
    return karten


def _in_karten(e, heute) -> bool:  # noqa: ANN001
    return heute in e.eltern or any("aufklapper" in v.klassen for v in e.eltern)


def _knoepfe(html: str) -> list[str]:
    """Texte der Knöpfe (``.knopf``) in den Karten."""
    baum = Baum(_main(html))
    heute = _heute(baum)
    return [
        text(e)
        for e in baum.elemente
        if "knopf" in e.klassen
        and heute in e.eltern
        and any("karte" in v.klassen for v in e.eltern)
    ]


def _zahllinks(html: str) -> list[tuple[str, str]]:
    """(Text, Ziel) jedes Links mit einer Zahl oder einem Betrag in den Karten und im
    Kennzahlenblock (A16)."""
    baum = Baum(_main(html))
    heute = _heute(baum)
    return [
        (text(e), e.attrs["href"])
        for e in baum.alle("a")
        if re.fullmatch(r"[\d.,\s€−-]+|•••.*", text(e)) and _in_karten(e, heute)
    ]


def _erledigt(html: str) -> str | None:
    treffer = re.search(r"<strong>Erledigt:</strong> (.*?)</span></p>", _main(html))
    if treffer is None:
        return None
    return " ".join(unescape(re.sub(r"<[^>]+>", "", treffer.group(1))).split())


# ---------------------------------------------------------------------------
# Rollen und Hauptaktionen (AK9, D2a)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("person", "rolle"),
    [
        ("bea", Rolle.BETRACHTER),
        ("jan", Rolle.BUCHHALTER),
        ("eva", Rolle.FREIGEBER),
        ("vera", Rolle.VERWALTER),
    ],
)
def test_ak9_rollen_matrix_auf_der_seite(welt, daten, person, rolle):
    """AK9: je Rolle dieselben Karten wie die Fachfunktion, in derselben Reihenfolge;
    Knöpfe nur für Aktionen mit Recht, der betrachter sieht keinen."""
    _alle_karten_offen(daten)
    html = welt.angemeldet(person).get("/").text
    with daten.fabrik() as s:
        u = lade_fachlich(
            s,
            ROLLEN_RECHTE[rolle],
            HEUTE,
            Uebersichtseinstellungen(daten.pfad),
            person=person,
            ziele=_ziele(),
            system=None,
            jetzt=datetime(2026, 11, 20, 9, 0),
        )
    assert [t for t, _ in _karten(html)] == [TITEL[k.art] for k in u.karten]
    knoepfe = [
        k.hauptaktion.text
        for k in u.karten
        if k.hauptaktion is not None and k.hauptaktion.art != "link"
    ]
    assert _knoepfe(html) == knoepfe
    if rolle is Rolle.BETRACHTER:
        assert knoepfe == [] and "Alle Fristen" in html
    if rolle is Rolle.FREIGEBER:
        assert set(knoepfe) == {"Freigaben ansehen", "Prüfen starten"}
    titel = {t for t, _ in _karten(html)}
    assert ("Wartet auf Freigabe" in titel) is (rolle is Rolle.FREIGEBER)
    assert ("Einrichtung & Betrieb" in titel) is (rolle is Rolle.VERWALTER)


def test_hauptaktion_link_und_knopf(welt, daten):
    """D2a, F7: Fristen und Aufgaben öffnen ihre Liste mit ``a.karte-aktion``, „Wartet
    auf Freigabe“ und „Prüfen“ tragen einen Knopf; der betrachter hat keinen."""
    _konfiguration(welt, "elster:\n  zm_zeitraum: monat\n")
    _alle_karten_offen(daten)
    welt.uhr.jetzt = datetime(2026, 11, 27, 9, 0)  # ZM 10/2026 überfällig
    html = _main(welt.angemeldet("alle").get("/").text)
    assert '<a class="karte-aktion" href="/steuern/fristen">Alle Fristen</a>' in html
    assert '<a class="karte-aktion" href="/aufgaben">Alle Aufgaben</a>' in html
    baum = Baum(html)
    knoepfe = {text(e): e for e in baum.elemente if "knopf" in e.klassen}
    assert knoepfe["Freigaben ansehen"].attrs["href"] == "/freigaben"
    assert "knopf-primaer" in knoepfe["Prüfen starten"].klassen
    assert _knoepfe(welt.angemeldet("bea").get("/").text) == []


# ---------------------------------------------------------------------------
# Jede Zahl ist ein Link (A16, AK10)
# ---------------------------------------------------------------------------


def _ziele() -> frozenset[str]:
    import accounti.api.seiten as seiten
    from accounti.api.registry import (
        endpunkte,
        navigation,
        registrierte_ziele,
        routermodule,
    )

    module = routermodule(seiten)
    return registrierte_ziele(navigation(module), endpunkte(module))


def _eintraege(client, ziel: str) -> int:  # noqa: ANN001
    """Einträge der Liste hinter einem Link (die Seite ohne Anker)."""
    html = _main(client.get(ziel.split("#", 1)[0]).text)
    if ziel.startswith(("/pruefen", "/aufgaben")):
        baum = Baum(html)
        return len([e for e in baum.alle("tr") if e.in_tag("tbody") is not None])
    if ziel.startswith("/freigaben"):
        # umgestellt (Schritt 13, D14): Karten und Zeilen bis „Freigegeben, noch
        # nicht übermittelt“ (zählt nicht)
        wartend = html.split('aria-labelledby="freigegeben-titel"', 1)[0]
        return len(
            re.findall(r'id="(?:lauf-\d+|ustva-[0-9Q-]+|dauerfrist-\d+)"', wartend)
        )
    raise AssertionError(ziel)


def test_ak10_jede_zahl_ist_link_mit_gleicher_liste(welt, daten):
    """AK10: jede Zahl der Karten führt auf eine Liste mit genau so vielen Einträgen:
    Prüfen, Aufgaben je Filter, Prüfhinweise je Art, Freigaben. Jeder Betrag steht im
    Ziel seines Links noch einmal — auch der dritte bereite Zeitraum, der auf
    ``/freigaben`` nur eine Zeile ist (Gesamtprüfung GA-6, D5)."""
    buchung_zur_pruefung(daten)
    buchung_zur_pruefung(daten, date(2026, 11, 5))
    lauf(daten, person="bert")
    aufgabe(daten, "Rückruf", zustaendig="alle", faellig=date(2026, 11, 18))
    aufgabe(daten, "Telefonat", rolle="buchhaltung")
    aufgabe(daten, "Offen für alle")
    aufgabe(daten, "Beleg fehlt – Amazon", art="beleg_fehlt", typ="transaktion")
    _konfiguration(welt, "aufgaben:\n  rollen:\n    buchhaltung: [alle]\n")
    _konfiguration(welt, "elster:\n  vier_augen: true\n")
    daten.mit(lambda s: gemeldet(s, "2026-07"))  # bereit: August, September und
    daten.mit(lambda s: frei(s, "2026-10", "anna", vermerk=True, zahllast="1987.65"))
    client = welt.angemeldet("alle")
    links = _zahllinks(client.get("/").text)
    assert len(links) >= 6, links
    ziele = {ziel for _, ziel in links}
    assert {"/pruefen", "/freigaben"} <= {z.split("#")[0] for z in ziele}
    assert "/aufgaben?filter=alle&art=beleg_fehlt" in ziele
    for zahl, ziel in links:
        if "," in zahl:  # Betrag: dieselbe Zahl im Element mit dem Anker des Ziels
            adresse, anker = ziel.split("#")
            baum = Baum(_main(client.get(adresse).text))
            am_ziel = [e for e in baum.elemente if e.attrs.get("id") == anker]
            assert len(am_ziel) == 1 and zahl in text(am_ziel[0]), (zahl, ziel)
            continue
        assert _eintraege(client, ziel) == int(zahl), (zahl, ziel)
    betraege = [ziel for zahl, ziel in links if "," in zahl]
    assert {"/freigaben#lauf-1", "/freigaben#ustva-2026-10"} <= set(betraege)


def _testkarten(monkeypatch):  # noqa: ANN001, ANN202
    from tests.test_uebersicht import _testkarten as karten

    karten(monkeypatch)


def _mit_auswertungen(welt, name: str):  # noqa: ANN001, ANN202
    from tests.test_api_navigation import STUBS

    client = welt.client()
    client.app.state.navigation = [*client.app.state.navigation, *STUBS]
    welt.anmelden(client, name)
    return client


def test_ak10_ohne_auswertungen_fehlen_karten_mit_test_registry_erscheinen_sie(
    welt, monkeypatch
):
    """D3: Zahlungen, Forderungen und Kennzahlen gibt es nur mit ``/auswertungen`` in
    der Registry; dann führt jede ihrer Zahlen dorthin."""
    _testkarten(monkeypatch)
    ohne = welt.angemeldet("alle").get("/").text
    titel = [t for t, _ in _karten(ohne)]
    assert "Zahlungen" not in titel and "Forderungen" not in titel
    assert "Kennzahlen" not in _main(ohne)
    mit = _mit_auswertungen(welt, "alle").get("/").text
    titel = [t for t, _ in _karten(mit)]
    assert "Zahlungen" in titel and "Forderungen" in titel
    assert "Kennzahlen" in _main(mit)
    links = _zahllinks(mit)
    assert ("2", "/auswertungen") in links
    assert ("10,00 €", "/auswertungen") in links  # text(): Leerraum normalisiert
    assert ("1.234,56 €", "/auswertungen") in links


# ---------------------------------------------------------------------------
# Reihenfolge, Erledigt, Alles erledigt (AK63, D2, D6a)
# ---------------------------------------------------------------------------


def test_ak63_reihenfolge_erledigt_und_alles_erledigt(welt, daten):
    """AK63: überfällige ZM vor Prüfen, „Aufgaben“ in der Erledigt-Zeile, die Begrüßung
    nennt das Dringende; danach alles erledigt: „Alles erledigt“ mit dem letzten
    Bankabruf und der nächsten Steuerfrist."""
    _konfiguration(welt, "elster:\n  zm_zeitraum: monat\n")
    buchung_zur_pruefung(daten)
    bankkonto(daten, letzter_abruf=datetime(2026, 11, 27, 6, 15))
    welt.uhr.jetzt = datetime(2026, 11, 27, 9, 0)
    client = welt.angemeldet("jan")
    html = client.get("/").text
    titel = [t for t, _ in _karten(html)]
    assert titel[:2] == ["Fristen", "Prüfen"], titel
    erledigt = _erledigt(html)
    assert erledigt is not None and "Aufgaben & Rückfragen" in erledigt.split(" · ")
    assert "Bank" in erledigt.split(" · ")
    assert "Überfällig: Fristen." in _main(html)
    assert "überfällig seit 2 Tagen" in _main(html)  # ZM 10/2026 am 25.11.
    assert "Alles erledigt" not in html
    # alles erledigen: keine ZM mehr, die Buchung geprüft
    text_ = Path(welt.umgebung.config["a"]).read_text(encoding="utf-8")
    Path(welt.umgebung.config["a"]).write_text(
        text_.replace("  zm_zeitraum: monat\n", "  vier_augen: false\n"),
        encoding="utf-8",
    )
    from accounti.db.tabellen import BuchungssatzRow

    def pruefen(s) -> None:  # noqa: ANN001 - einzeln über die Sitzung (Journal)
        for zeile in s.scalars(select(BuchungssatzRow)):
            zeile.status = "geprueft"

    daten.mit(pruefen)
    html = client.get("/").text
    assert _karten(html) == []
    main = _main(html)
    assert "Alles erledigt" in main
    assert "Letzter Bankabruf: 27.11.2026 06:15" in main
    assert re.search(
        r'<a class="leer-aktion" href="/steuern/fristen">Nächste Steuerfrist: '
        r"USt-VA November 2026 am 10\.12\.2026</a>",
        main,
    ), main
    assert _erledigt(html) is None  # „Alles erledigt“ statt der Erledigt-Zeile


def test_fristen_in_der_erledigt_zeile_mit_naechster_frist(welt, daten):
    """D6a: Ohne offene Frist steht „Fristen“ unter Erledigt mit dem Zusatz „nächste:
    … am …“ als Link auf die Fristenliste."""
    buchung_zur_pruefung(daten)
    html = welt.angemeldet("jan").get("/").text
    assert [t for t, _ in _karten(html)] == ["Prüfen"]
    assert re.search(
        r'Fristen \(<a href="/steuern/fristen">nächste: USt-VA November 2026 am '
        r"10\.12\.2026</a>\)",
        _main(html),
    ), _main(html)


def _umgebung_ohne_registry(monkeypatch) -> None:  # noqa: ANN001
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("ACCOUNTI_BENUTZER", "niemand")
    for name in (
        "ACCOUNTI_KONFIG",
        "ACCOUNTI_DB",
        "ACCOUNTI_ARCHIV",
        "ACCOUNTI_GESELLSCHAFT",
        "ACCOUNTI_SYSTEM_DB",
        "ACCOUNTI_SCHLUESSEL",
    ):
        monkeypatch.delenv(name, raising=False)


def test_ak63_andere_gesellschaften_mit_und_ohne_rolle(welt):
    """A17, D15: „In anderen Gesellschaften“ nennt die übrigen Gesellschaften mit Rolle
    und ihre Zahlen — als Knöpfe des Wechsels; ohne weitere Gesellschaft fehlt die
    Zeile."""
    from tests.gesellschaft_hilfe import zahlungslauf

    welt.rolle("eva", "b", Rolle.FREIGEBER)
    zahlungslauf(welt.umgebung, "b")
    engine, fabrik = session_factory(welt.umgebung.db["b"])
    buchung_zur_pruefung(Welt(fabrik, Path(welt.umgebung.config["b"])))
    engine.dispose()
    html = _main(welt.angemeldet("eva").get("/").text)
    assert "In anderen Gesellschaften" in html
    zeile = html[html.index("In anderen Gesellschaften") :]
    baum = Baum(zeile)
    knoepfe = {
        text(e): e.attrs.get("value")
        for e in baum.alle("button")
        if e.attrs.get("name") == "weiter"
    }
    assert knoepfe == {
        "Beta Rahmen KG": "/",
        "1 zu prüfen": "/pruefen",
        "1 Freigabe": "/freigaben",
    }, knoepfe
    assert 'name="kuerzel" value="b"' in zeile
    assert "Alpha Papier GmbH" not in zeile  # die aktive steht nicht in der Zeile
    assert "In anderen Gesellschaften" not in welt.angemeldet("bea").get("/").text


def test_andere_gesellschaft_nichts_offen(welt):
    welt.rolle("eva", "b", Rolle.FREIGEBER)
    html = _main(welt.angemeldet("eva").get("/").text)
    zeile = html[html.index("In anderen Gesellschaften") :]
    assert "nichts offen" in zeile
    assert "zu prüfen" not in zeile


# ---------------------------------------------------------------------------
# Beträge verbergen (A18, D16, T16)
# ---------------------------------------------------------------------------


def _verbergen(client, wert: str = "an"):  # noqa: ANN001, ANN202
    return client.post(
        "/konto/vorlieben",
        data={"csrf": csrf(client), "betraege_verbergen": wert, "weiter": "/"},
        follow_redirects=False,
    )


def test_ak63_betraege_verborgen(welt, daten, monkeypatch):
    """T16: Mit „Beträge verbergen“ steht kein Betrag der Testdaten in der Antwort von
    ``GET /`` — nicht in Text, nicht in Attributen, auch nicht im Fragment; dafür
    „•••“. Läufe, Zahllast aus der Freigabe, Forderungen und Kennzahlen."""
    _testkarten(monkeypatch)
    _konfiguration(welt, "elster:\n  vier_augen: true\n")
    lauf(daten, person="bert")
    daten.mit(lambda s: frei(s, "2026-10", "anna", vermerk=True, zahllast="1987.65"))
    from accounti.db.repo_zahlung import lade_laeufe

    with daten.fabrik() as s:
        summe = sum((x.summe for x in lade_laeufe(s)), Decimal(0))
    betraege = [betrag(w) for w in (summe, Decimal("1987.65"), Decimal("10.00"))]
    betraege.append(betrag(Decimal("1234.56")))
    client = _mit_auswertungen(welt, "alle")
    sichtbar = client.get("/").text
    for wert in betraege:
        assert wert in sichtbar, wert
    assert "•••" not in sichtbar
    assert _verbergen(client).status_code == 303
    for kopf in ({}, HX):
        r = client.get("/", headers=kopf)
        assert r.status_code == 200
        for wert in betraege:
            assert wert not in r.text, (wert, kopf)
        assert "•••" in r.text
    # die Datenklasse behält die Zahl, die Seite /freigaben zeigt sie (A18)
    assert betrag(summe) in client.get("/freigaben").text


def test_schalter_betraege_verbergen_post_und_zurueck(welt, daten):
    """B10: Der Schalter ist ein Formular auf ``/konto/vorlieben`` mit nur
    ``betraege_verbergen`` und ``weiter=/``; andere Vorlieben bleiben."""
    lauf(daten, person="bert")
    client = welt.angemeldet("eva")
    html = _main(client.get("/").text)
    form = re.search(
        r'<form method="post" action="/konto/vorlieben"[^>]*>(.*?)</form>', html, re.S
    )
    assert form, html
    felder = dict(re.findall(r'name="([a-z_]+)" value="([^"]*)"', form.group(1)))
    assert felder.keys() == {"csrf", "weiter", "betraege_verbergen"}
    assert felder["weiter"] == "/" and felder["betraege_verbergen"] == "an"
    assert "Beträge verbergen" in form.group(1)
    vorher = _vorlieben(welt, "eva")
    r = _verbergen(client)
    assert (r.status_code, r.headers["location"]) == (303, "/")
    nachher = _vorlieben(welt, "eva")
    assert nachher == {**vorher, "betraege_verbergen": True}
    html = _main(client.get("/").text)
    assert "Beträge zeigen" in html and 'name="betraege_verbergen" value="aus"' in html
    _verbergen(client, "aus")
    assert _vorlieben(welt, "eva") == vorher


def _vorlieben(welt, name: str) -> dict:  # noqa: ANN001
    from accounti.db.repo_auth import lade_benutzer

    with welt.system() as s:
        b = lade_benutzer(s, name)
    assert b is not None
    return {
        "sprache": b.sprache,
        "darstellung": b.darstellung,
        "fachansicht": b.fachansicht,
        "tastenkuerzel": b.tastenkuerzel,
        "betraege_verbergen": b.betraege_verbergen,
    }


def test_zahllast_laut_freigabe_auf_der_karte(welt, daten):
    """F5, AK10: Die Zahllast kommt aus der Freigabe und trägt „laut Freigabe vom …“ —
    auch nach einer Spätbuchung dieselbe Zahl (die Seite rechnet nichts nach)."""
    _konfiguration(welt, "elster:\n  vier_augen: true\n")
    daten.mit(lambda s: frei(s, "2026-10", "anna", vermerk=True, zahllast="1987.65"))
    client = welt.angemeldet("eva")
    vorher = _main(client.get("/").text)
    assert "1.987,65" in vorher
    assert f"Zahllast laut Freigabe vom {T0:%d.%m.%Y}" in vorher
    buchung_zur_pruefung(daten, date(2026, 10, 15))  # Spätbuchung im Oktober
    nachher = _main(client.get("/").text)
    assert "1.987,65" in nachher
    assert f"Zahllast laut Freigabe vom {T0:%d.%m.%Y}" in nachher
    assert 'href="/freigaben#ustva-2026-10"' in nachher
    # Schritt 13 (F5, AK10): auf /freigaben steht dieselbe Zahl „laut Freigabe vom
    # … von …“ neben der Zahllast jetzt — die Zahl der Übersicht ist vergleichbar
    seite = _main(client.get("/freigaben").text)
    karte = seite[seite.index('id="ustva-2026-10"') :]
    karte = karte[: karte.index("</section>")]
    assert f"laut Freigabe vom {T0:%d.%m.%Y} von anna: Zahllast 1.987,65\xa0€" in karte


def test_berichtigung_nach_der_frist_auf_der_startseite(welt, daten):
    """Gesamtprüfung FA-1, GA-1: Eine freigegebene, noch nicht übermittelte
    Berichtigung ist auf der Startseite erkennbar — „Frist war am …“ statt „in -71
    Tagen“, deutsch wie englisch."""

    def geschichte(s) -> None:  # noqa: ANN001
        gemeldet(s, "2026-08", frei(s, "2026-08", "anna"))
        frei(s, "2026-08", "anna", 60, zahllast="1300.00")

    daten.mit(geschichte)
    html = " ".join(
        re.sub(r"<[^>]+>", " ", _main(welt.angemeldet("alle").get("/").text)).split()
    )
    assert (
        "USt-VA August 2026 Frist war am 10.09.2026 · übermittelt · Berichtigung "
        "freigegeben, noch nicht übermittelt" in html
    ), html
    assert "in -" not in html
    with welt.system() as s:
        s.execute(sql("UPDATE auth_benutzer SET sprache = 'en' WHERE name = 'alle'"))
        s.commit()
    html = _main(welt.angemeldet("alle").get("/").text)
    assert "transmitted · correction approved, not yet transmitted" in html
    assert "Berichtigung" not in html and "Frist war" not in html
    assert "in -" not in html


# ---------------------------------------------------------------------------
# Einstellungen nicht lesbar (D21a, T9), Einrichtung ohne Namen (T17)
# ---------------------------------------------------------------------------


def _einstellungen_unlesbar(w: Webwelt) -> None:
    from accounti.db.repo_einstellungen import fuege_version_an

    engine, fabrik = session_factory(w.umgebung.db["a"])
    try:
        with fabrik() as s:
            fuege_version_an(
                s,
                "aufgaben",
                {"rollen": {}},
                person="erika",
                grund="Probe",
                quelle="cli",
            )
            s.commit()
            # „nur anfügen“ schützt die Versionen — für den Test der Schutz weg
            s.execute(sql("DROP TRIGGER einstellungen_kein_update"))
            s.execute(sql("UPDATE einstellungen SET daten = 'kein json 4711'"))
            s.commit()
    finally:
        engine.dispose()


def test_einstellungen_nicht_lesbar_seite_200_mit_meldezeile(welt, daten, caplog):
    """D21a: Die Startseite bleibt mit 200 und einer Meldezeile ohne Ursache; Prüfen
    bleibt, kein „Alles erledigt“; ``/freigaben`` bleibt fail-closed (500)."""
    buchung_zur_pruefung(daten)
    _einstellungen_unlesbar(welt)
    client = welt.angemeldet("alle")
    r = client.get("/")
    assert r.status_code == 200, r.text
    main = _main(r.text)
    assert "Einstellungen nicht lesbar" in main
    assert "accounti einstellungen pruefen" in main
    assert "4711" not in r.text and "json" not in main.lower()
    titel = [t for t, _ in _karten(r.text)]
    assert "Prüfen" in titel
    assert not {"Fristen", "Wartet auf Freigabe", "Aufgaben & Rückfragen"} & set(titel)
    assert "Alles erledigt" not in main
    # die anderen Seiten bleiben fail-closed (/freigaben liest seit Schritt 13 die
    # Fristwerte)
    assert client.get("/aufgaben").status_code == 500
    assert client.get("/steuern/fristen").status_code == 500
    assert client.get("/freigaben").status_code == 500


def test_kein_benutzername_gesperrter_im_html(welt):
    """T17: „Einrichtung & Betrieb“ meldet gesperrte Benutzer ohne Namen und Zahl."""
    welt.person("sperr-marke", Rolle.BUCHHALTER)
    with welt.system() as s:
        s.execute(
            sql(
                "UPDATE auth_benutzer SET gesperrt_bis = '2027-01-01 00:00:00.000000' "
                "WHERE name = 'sperr-marke'"
            )
        )
        s.commit()
    html = welt.angemeldet("vera").get("/").text
    assert "Einrichtung &amp; Betrieb" in html
    assert "accounti benutzer entsperren NAME" in html
    assert "sperr-marke" not in html
    assert "Benutzer gesperrt" not in welt.angemeldet("jan").get("/").text


# ---------------------------------------------------------------------------
# Wechsel mit „weiter“ (D15)
# ---------------------------------------------------------------------------


def test_wechsel_mit_weiter_fuehrt_auf_die_liste(welt):
    welt.rolle("jan", "b", Rolle.BUCHHALTER)
    client = welt.angemeldet("jan")
    r = client.post(
        "/gesellschaft",
        data={"csrf": csrf(client), "kuerzel": "b", "weiter": "/pruefen"},
        follow_redirects=False,
    )
    assert (r.status_code, r.headers["location"]) == (303, "/pruefen")
    assert 'data-gesellschaft="b"' in client.get("/pruefen").text


@pytest.mark.parametrize(
    "weiter", ["https://boese.example/", "//boese.example/x", "", "pruefen", "/\\x"]
)
def test_wechsel_weiter_nur_sicheres_ziel(welt, weiter):
    welt.rolle("jan", "b", Rolle.BUCHHALTER)
    client = welt.angemeldet("jan")
    r = client.post(
        "/gesellschaft",
        data={"csrf": csrf(client), "kuerzel": "b", "weiter": weiter},
        follow_redirects=False,
    )
    assert (r.status_code, r.headers["location"]) == (303, "/")


# ---------------------------------------------------------------------------
# Begrüßung, Uhr, Fragment (D17, D23, D24)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("stunde", "gruss"),
    [(9, "Guten Morgen"), (10, "Guten Morgen"), (14, "Guten Tag"), (20, "Guten Abend")],
)
def test_begruessung_nach_tageszeit_und_datum(welt, stunde, gruss):
    """D17: Tageszeit aus der Uhr der Dienste, Vorname aus dem Anzeigenamen, ohne ihn
    „Hallo“; das Datum lang."""
    welt.uhr.jetzt = datetime(2026, 11, 20, stunde, 58)  # je Anmeldung + 30 s
    jan = welt.angemeldet("jan")
    bea = welt.angemeldet("bea")
    assert welt.uhr.jetzt.hour == stunde
    html = _main(jan.get("/").text)
    assert f'<h1 class="begruessung">{gruss}, Jan</h1>' in html
    assert '<time datetime="2026-11-20">Freitag, 20. November 2026</time>' in html
    assert '<h1 class="begruessung">Hallo</h1>' in _main(bea.get("/").text)


def test_uhr_der_dienste_statt_date_today(welt):
    """B3, D23: Datum, Fristen und Begrüßung rechnen mit ``dienste.uhr()``."""
    welt.uhr.jetzt = datetime(2027, 3, 2, 19, 0)
    client = welt.angemeldet("jan")
    html = _main(client.get("/").text)
    assert '<time datetime="2027-03-02">Dienstag, 2. März 2027</time>' in html
    assert "Guten Abend, Jan" in html
    assert "nächste: USt-VA Februar 2027 am 10.03.2027" in html


def test_fragment_mit_hx_request(welt):
    client = welt.angemeldet("jan")
    voll = client.get("/").text
    teil = client.get("/", headers=HX)
    assert teil.status_code == 200
    assert "<html" in voll and "<html" not in teil.text
    assert '<h1 class="begruessung">' in teil.text
    assert "Heute zu tun" in teil.text or "Alles erledigt" in teil.text


# ---------------------------------------------------------------------------
# Gleichlauf mit der CLI (AK14) und Texte (D28)
# ---------------------------------------------------------------------------


def test_ak14_cli_json_gleich_seite(welt, daten, monkeypatch):
    """AK14: dieselbe Person und Rolle über ``accounti uebersicht --json``: jede Zahl
    mit Ziel steht als Link auf der Seite, die Reihenfolge der Karten ist gleich."""
    from accounti.cli import app

    _konfiguration(welt, "aufgaben:\n  rollen:\n    buchhaltung: [jan]\n")
    buchung_zur_pruefung(daten)
    aufgabe(daten, "Rückruf", zustaendig="jan", faellig=date(2026, 11, 18))
    aufgabe(daten, "Telefonat", rolle="buchhaltung")
    aufgabe(daten, "Offen für alle")
    aufgabe(daten, "Beleg fehlt – Amazon", art="beleg_fehlt", typ="transaktion")
    html = welt.angemeldet("jan").get("/").text
    _umgebung_ohne_registry(monkeypatch)
    r = CliRunner().invoke(
        app,
        [
            "uebersicht",
            "--json",
            "--rolle",
            "buchhalter",
            "--person",
            "jan",
            "--stichtag",
            "2026-11-20",
            "--db",
            welt.umgebung.db["a"],
            "--config",
            str(welt.umgebung.config["a"]),
        ],
    )
    assert r.exit_code == 0, click.unstyle(r.output)
    d = json.loads(r.output)
    assert [t for t, _ in _karten(html)] == [
        TITEL[Kartenart(a)] for a in d["reihenfolge"]
    ]
    zahlen = set()
    for karte in d["karten"].values():
        for z in [karte["anzahl"], *(e["zahl"] for e in karte["eintraege"])]:
            if z is not None:
                zahlen.add((str(z["wert"]), z["ziel"]))
    seite = set(_zahllinks(html))
    assert zahlen == seite
    assert len(zahlen) >= 5


def test_kartentexte_vollstaendig():
    """D28: Jede msgid der Karten (``uebersicht``) steht in ``KARTENTEXTE`` der Seite —
    so prüft der Katalog sie, und Freitext (Aufgabentitel, Konten) bleibt Freitext."""
    from accounti.api.seiten.start import KARTENTEXTE

    gefunden = set()
    for datei in sorted((QUELLE / "uebersicht").glob("*.py")):
        for knoten in ast.walk(ast.parse(datei.read_text(encoding="utf-8"))):
            if (
                isinstance(knoten, ast.Call)
                and getattr(knoten.func, "id", None) == "N_"
                and isinstance(knoten.args[0], ast.Constant)
            ):
                gefunden.add(knoten.args[0].value)
    assert len(gefunden) > 40
    assert gefunden <= KARTENTEXTE, sorted(gefunden - KARTENTEXTE)


def test_englisch_karten_und_freitext(welt, daten):
    """D28: Karten, Stand und Zeilen auf Englisch; Aufgabentitel bleiben, wie sie
    sind (Freitext), auch mit einem Prozentzeichen."""
    with welt.system() as s:
        s.execute(sql("UPDATE auth_benutzer SET sprache = 'en' WHERE name = 'alle'"))
        s.commit()
    _alle_karten_offen(daten)
    aufgabe(daten, "Skonto 2% prüfen", art="rueckfrage", zustaendig="alle")
    html = _main(welt.angemeldet("alle").get("/").text)
    for deutsch in (
        "Heute zu tun",
        "Wartet auf Freigabe",
        "Buchungen zur Prüfung",
        "Prüfen starten",
        "Alle Aufgaben",
        "Erledigt:",
        "an mich",
    ):
        assert deutsch not in html, deutsch
    assert "Skonto 2% prüfen" in html  # Rückfrage: Titel als Freitext
    assert "To do today" in html and "Awaiting approval" in html


def test_ohne_offenes_und_ohne_kennzahlen_kein_schalter(welt, daten):
    """D16: Ohne Betrag auf der Seite fehlt der Schalter — bei „Alles erledigt“ und
    ebenso bei Karten nur mit Anzahlen (Prüfen); mit einem Betrag ist er da."""
    client = welt.angemeldet("jan")
    assert "/konto/vorlieben" not in _main(client.get("/").text)
    buchung_zur_pruefung(daten)
    html = client.get("/").text
    assert _karten(html) == [("Prüfen", None)]  # die Zahl als Kennzahl
    assert "/konto/vorlieben" not in _main(html)
    lauf(daten)
    html = _main(welt.angemeldet("eva").get("/").text)
    assert "250,00" in html and "Beträge verbergen" in html


@mit_postgresql
def test_alle_karten_unter_postgresql(tmp_path, monkeypatch, pg_datenbank):  # noqa: F811
    """Gesamtprüfung SI-5: Mit der Gesellschaft auf PostgreSQL zeigt ``/`` dieselben
    Karten mit denselben Zahlen wie unter SQLite; ``/freigaben`` und
    ``/steuern/fristen`` öffnen. Eine Laufnummer über 32 Bit ist 404 (SI-4)."""
    from tests import uebersicht_hilfe

    billige_hashes(monkeypatch)
    karten = {}
    for name, db in (("sqlite", None), ("pg", {"a": pg_datenbank()})):
        w = _personen(_welt(tmp_path / name, db=db))
        monkeypatch.setattr(uebersicht_hilfe, "_NR", itertools.count(100))
        engine, fabrik = session_factory(w.umgebung.db["a"])
        try:
            _alle_karten_offen(Welt(fabrik, Path(w.umgebung.config["a"])))
        finally:
            engine.dispose()
        client = w.angemeldet("alle")
        html = client.get("/").text
        karten[name] = (_karten(html), _zahllinks(html), _erledigt(html))
        for pfad in ("/freigaben", "/steuern/fristen", "/aufgaben"):
            assert client.get(pfad).status_code == 200, (name, pfad)
        r = client.post(
            "/freigaben/zahlungslauf/3000000000",
            data={"csrf": csrf(client, "/freigaben"), "freigabe_hash": "0" * 64},
        )
        assert r.status_code == 404, name
    assert len(karten["pg"][0]) >= 5
    assert karten["pg"] == karten["sqlite"]
