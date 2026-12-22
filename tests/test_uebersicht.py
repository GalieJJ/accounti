"""Übersicht „Heute zu tun“ (Baustein 10c P2, A12–A20, AK9–AK14; Plan D1–D6a, D11a,
D16–D21a).

Testdaten über die Fachfunktionen (Buchungen, Läufe, Freigaben, Aufgaben, Bankkonten),
``heute`` und ``jetzt`` fest. Die Einstellungen kommen aus einer Datei je Test.
"""

from __future__ import annotations

import dataclasses
import json
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import event
from sqlalchemy.orm import Session

from accounti.aufgaben.liste import Filter, liste
from accounti.aufgaben.prueflaeufe import PRUEFLAEUFE
from accounti.buchung.pruefschlange import anzahl_offen
from accounti.db.repo_abschluss import setze_jahresabschluss
from accounti.einstellungen.leser import EinstellungenNichtLesbar
from accounti.models import KontoZustand
from accounti.models.abschluss import Jahresabschluss
from accounti.models.auth import ROLLEN_RECHTE, Recht, Rolle
from accounti.models.elster import Meldeart
from accounti.steuer.fristen import fristenkalender
from accounti.uebersicht import (
    Hauptaktion,
    Karte,
    Kartenart,
    Kennzahl,
    Stufe,
    Systemlage,
    Uebersicht,
    Uebersichtseinstellungen,
    Zahl,
    als_dict,
    ziel_registriert,
)
from accounti.uebersicht import karten as kartenmodul
from accounti.uebersicht.system import lade_systemlage
from accounti.zahlung.freigabe import freigeben
from tests.meldestand_hilfe import T0, frei, gemeldet
from tests.uebersicht_hilfe import (
    HEUTE,
    ZIELE,
    E,
    Welt,
    aufgabe,
    bankkonto,
    beleg_zur_pruefung,
    buchung_zur_pruefung,
    lauf,
    welt_fixture,  # noqa: F401
)
from tests.zahlung_hilfe import STICHTAG


def karte(u: Uebersicht, art: Kartenart) -> Karte:
    (gefunden,) = [k for k in u.karten if k.art is art]
    return gefunden


def arten(u: Uebersicht) -> list[Kartenart]:
    return [k.art for k in u.karten]


def alle_karten_offen(w: Welt) -> Systemlage:
    """Jede Karte mit P2-Quelle hat einen offenen Eintrag (heute 20.11.2026)."""
    buchung_zur_pruefung(w)
    lauf(w, person="bert")
    w.mit(lambda s: gemeldet(s, "2026-09", frei(s, "2026-09", "anna")))
    aufgabe(w, "Rückruf Steuerbüro", zustaendig="anna")
    aufgabe(w, "Beleg fehlt – Amazon", art="beleg_fehlt", typ="transaktion")
    bankkonto(w, letzter_abruf=datetime(2026, 11, 10, 8, 0))
    return Systemlage(gesperrte=False, schluessel_fehlt=True, abweichungen=())


# ---------------------------------------------------------------------------
# Rollen und Hauptaktionen (AK9, D2a)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("rolle", list(Rolle))
def test_ak9_karten_je_rolle(welt, rolle):
    system = alle_karten_offen(welt)
    rechte = ROLLEN_RECHTE[rolle]
    u = welt.lade(rechte=rechte, system=system)
    sichtbar = set(arten(u)) | set(u.erledigt)
    aktionen = {k.art: k.hauptaktion for k in u.karten}
    if rolle is Rolle.BETRACHTER:
        assert all(a is None or a.art == "link" for a in aktionen.values())
        assert aktionen[Kartenart.FRISTEN] == Hauptaktion(
            "Alle Fristen", "/steuern/fristen", "link"
        )
    if rolle is Rolle.FREIGEBER:
        assert aktionen[Kartenart.FREIGABE] == Hauptaktion(
            "Freigaben ansehen", "/freigaben", "primaer"
        )
        # ohne BUCHEN, mit BUCHUNG_FREIGEBEN (Prüfung B, B5; Plan Z. 243, AK9)
        assert aktionen[Kartenart.PRUEFEN] == Hauptaktion(
            "Prüfen starten", "/pruefen", "primaer"
        )
    if rolle is Rolle.BUCHHALTER:
        assert aktionen[Kartenart.PRUEFEN] == Hauptaktion(
            "Prüfen starten", "/pruefen", "primaer"
        )
    if rolle is Rolle.VERWALTER:
        assert Kartenart.EINRICHTUNG in arten(u)
        assert aktionen[Kartenart.PRUEFEN] is None  # ohne BUCHEN/BUCHUNG_FREIGEBEN
    # keine Karte ohne ihr Recht (A15)
    darf_freigeben = bool(rechte & {Recht.ZAHLUNG_FREIGEBEN, Recht.STEUER_FREIGEBEN})
    assert (Kartenart.FREIGABE in sichtbar) is darf_freigeben
    assert (Kartenart.EINRICHTUNG in sichtbar) is (Recht.VERWALTEN in rechte)
    assert {Kartenart.PRUEFEN, Kartenart.FRISTEN, Kartenart.AUFGABEN} <= sichtbar


def test_hauptaktionen_je_karte(welt):
    """Tabelle D2a (F7): Knöpfe für Aktionen, Links für Listen, sonst keine."""
    u = welt.lade(system=alle_karten_offen(welt))
    assert {k.art: k.hauptaktion for k in u.karten} == {
        Kartenart.PRUEFEN: Hauptaktion("Prüfen starten", "/pruefen", "primaer"),
        Kartenart.FREIGABE: Hauptaktion("Freigaben ansehen", "/freigaben", "primaer"),
        Kartenart.FRISTEN: Hauptaktion("Alle Fristen", "/steuern/fristen", "link"),
        Kartenart.AUFGABEN: Hauptaktion("Alle Aufgaben", "/aufgaben", "link"),
        Kartenart.BANK: None,
        Kartenart.PRUEFHINWEISE: None,
        Kartenart.EINRICHTUNG: None,
    }


# ---------------------------------------------------------------------------
# Dringlichkeit und Erledigt (A14, D2, D6a)
# ---------------------------------------------------------------------------


def _vier_stufen(w: Welt) -> date:
    """ZM 10/2026 überfällig, Lauf heute, Aufgabe in drei Tagen, Prüfen, Bank."""
    heute = date(2026, 11, 27)
    w.konfiguration("elster:\n  zm_zeitraum: monat\n")
    lauf(w, ausfuehrung=heute)
    aufgabe(w, "Rückruf", zustaendig="anna", faellig=heute + timedelta(days=3))
    buchung_zur_pruefung(w)
    bankkonto(w, letzter_abruf=datetime(2026, 11, 1, 8, 0))
    return heute


def test_dringlichkeit_stufen_und_reihenfolge_a13(welt):
    heute = _vier_stufen(welt)
    u = welt.lade(heute=heute)
    assert [(k.art, k.stufe) for k in u.karten] == [
        (Kartenart.FRISTEN, Stufe.UEBERFAELLIG),
        (Kartenart.FREIGABE, Stufe.HEUTE),
        (Kartenart.AUFGABEN, Stufe.BALD),
        (Kartenart.PRUEFEN, Stufe.UEBRIG),
        (Kartenart.BANK, Stufe.UEBRIG),
    ]


def test_warnung_rueckt_nicht_vor(welt):
    """Bank warnt, bleibt aber hinter Prüfen (gleiche Stufe, Tabelle A13)."""
    buchung_zur_pruefung(welt)
    bankkonto(welt, zustand=KontoZustand.FEHLER, letzter_abruf=datetime(2026, 11, 20))
    u = welt.lade()
    assert arten(u) == [Kartenart.PRUEFEN, Kartenart.BANK]
    bank = karte(u, Kartenart.BANK)
    assert bank.warnung == "Achtung" and bank.stufe is Stufe.UEBRIG
    assert karte(u, Kartenart.PRUEFEN).warnung is None


def test_erledigt_nur_vorhandene_und_erlaubte_karten(welt):
    u = welt.lade(rechte=ROLLEN_RECHTE[Rolle.BETRACHTER])
    # ohne Bankkonto keine Bank-Karte; Freigabe und Einrichtung ohne Recht
    assert u.erledigt == (
        Kartenart.PRUEFEN,
        Kartenart.FRISTEN,
        Kartenart.AUFGABEN,
        Kartenart.PRUEFHINWEISE,
    )
    u = welt.lade(ziele=frozenset({"/", "/pruefen", "/freigaben"}))
    assert u.erledigt == (
        Kartenart.PRUEFEN,
        Kartenart.FREIGABE,
        Kartenart.EINRICHTUNG,
    )
    assert u.karten == () and u.alles_erledigt


def test_alles_erledigt_mit_letztem_bankabruf_und_naechster_frist(welt):
    bankkonto(welt, "Hausbank", letzter_abruf=datetime(2026, 11, 19, 7, 30))
    bankkonto(welt, "Tagesgeld", letzter_abruf=datetime(2026, 11, 20, 6, 15))
    u = welt.lade()
    assert u.karten == () and u.alles_erledigt
    assert u.letzter_bankabruf == datetime(2026, 11, 20, 6, 15)
    assert Kartenart.BANK in u.erledigt
    assert u.naechste_frist is not None
    assert (u.naechste_frist.frist.art, u.naechste_frist.frist.zeitraum) == (
        "UStVA",
        "2026-11",
    )


def test_fristen_karte_ohne_baldige_frist_ist_erledigt(welt):
    """F1: Die nächste Frist liegt 20 Tage voraus — „Fristen“ steht unter Erledigt,
    ``naechste_frist`` trägt sie (Zeile „nächste: …“)."""
    u = welt.lade()
    assert Kartenart.FRISTEN in u.erledigt
    assert Kartenart.FRISTEN not in arten(u)
    assert u.naechste_frist is not None
    assert (u.naechste_frist.frist.faellig_am - HEUTE).days == 20


# ---------------------------------------------------------------------------
# Fristen-Karte (D6a, AK11)
# ---------------------------------------------------------------------------


def _zeilen(k: Karte) -> list[tuple[Any, ...]]:
    return [(e.werte["art"], e.werte["zeitraum"], e.faellig_am) for e in k.eintraege]


def test_ak11_naechste_ustva_frist_mit_dauerfrist_und_periodenwert(welt):
    """Q3/2026 freigegeben, nicht übermittelt (überfällig, offen); danach Q4/2026
    mit Dauerfrist und 01/2027 monatlich ohne — beide am 10.02.2027, wie
    ``fristenkalender`` sie rechnet."""
    welt.konfiguration(
        "elster:\n"
        "  voranmeldungszeitraum: {2026: quartal, 2027: monat}\n"
        "  dauerfristverlaengerung: {2026: true, 2027: false}\n"
    )
    welt.mit(lambda s: frei(s, "2026-Q3", "anna"))
    k = karte(welt.lade(), Kartenart.FRISTEN)
    q4 = next(
        f
        for f in fristenkalender(2026, voranmeldungszeitraum="quartal", dauerfrist=True)
        if f.art == "UStVA" and f.zeitraum == "2026-Q4"
    )
    assert q4.faellig_am == date(2027, 2, 10)
    assert _zeilen(k) == [
        ("UStVA", "2026-Q3", date(2026, 11, 10)),
        ("UStVA", "2026-Q4", q4.faellig_am),
        ("UStVA", "2027-01", date(2027, 2, 10)),
    ]
    assert k.stufe is Stufe.UEBERFAELLIG
    assert [e.stufe for e in k.eintraege] == [
        Stufe.UEBERFAELLIG,
        Stufe.UEBRIG,
        Stufe.UEBRIG,
    ]
    assert k.eintraege[0].ziel == "/freigaben#ustva-2026-Q3"
    assert k.eintraege[1].ziel == "/steuern/fristen"


def test_ak11_ustva_auch_hinter_zm_und_oss(welt):
    """F1: am 01.12.2026 (Quartal, Dauerfrist, ZM monatlich, OSS) ist die ZM 10/2026
    überfällig (offen); aufgefüllt mit ZM 11 (28.12.) und ZM 12 (25.01.2027) — die
    USt-VA Q4 (10.02.2027) kommt als vierte Zeile dazu."""
    welt.konfiguration(
        "mandant:\n  name: X\n  oss: {2026-Q1: true}\n"
        "elster:\n"
        "  voranmeldungszeitraum: quartal\n"
        "  dauerfristverlaengerung: true\n"
        "  zm_zeitraum: monat\n"
    )
    k = karte(welt.lade(heute=date(2026, 12, 1)), Kartenart.FRISTEN)
    assert [(a, f) for a, _, f in _zeilen(k)] == [
        ("ZM", date(2026, 11, 25)),
        ("ZM", date(2026, 12, 28)),
        ("ZM", date(2027, 1, 25)),
        ("UStVA", date(2027, 2, 10)),
    ]
    assert k.eintraege[3].werte["zeitraum"] == "2026-Q4"


def test_ak11_ueberfaellige_frist_oben_mit_wort(welt):
    welt.mit(lambda s: gemeldet(s, "2026-09", frei(s, "2026-09", "anna")))
    u = welt.lade(rechte=ROLLEN_RECHTE[Rolle.BUCHHALTER])  # ohne „Wartet auf Freigabe“
    assert arten(u)[0] is Kartenart.FRISTEN
    erste = karte(u, Kartenart.FRISTEN).eintraege[0]
    assert (erste.werte["zeitraum"], erste.stufe) == ("2026-10", Stufe.UEBERFAELLIG)
    assert "überfällig" in (erste.neben or "")
    assert erste.werte["tage"] == 10


def test_ohne_meldeweg_keine_freigabe_karte_und_keine_stufe(welt):
    """D6b, F3: ohne Freigabe oder Übermittlung keine USt-VA in „Wartet auf
    Freigabe“, keine Stufe, nichts in der Begrüßung — auch zwei Tage vor der Frist."""
    u = welt.lade(heute=date(2026, 12, 8))
    assert Kartenart.FREIGABE in u.erledigt
    assert Kartenart.FRISTEN in u.erledigt
    assert u.dringend == ((), ())
    assert u.naechste_frist is not None
    assert u.naechste_frist.frist.zeitraum == "2026-11"


def test_schalter_an_alte_freigabe_ohne_vermerk_wartet(welt):
    """T1, F4: Vier-Augen an, die alte Freigabe ohne Vermerk zählt nicht — der
    Zeitraum wartet als „vorbereitet“."""
    welt.konfiguration("elster:\n  vier_augen: true\n")
    welt.mit(lambda s: frei(s, "2026-10", "anna"))
    k = karte(welt.lade(), Kartenart.FREIGABE)
    (e,) = k.eintraege
    assert e.werte["zeitraum"] == "2026-10"
    assert e.stand == "vorbereitet"


# ---------------------------------------------------------------------------
# Bank (D19, AK12)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("alter", "zustand", "warnt"),
    [
        (timedelta(days=3, minutes=1), KontoZustand.BEREIT, True),
        (timedelta(days=3), KontoZustand.BEREIT, False),
        (timedelta(hours=1), KontoZustand.FEHLER, True),
        (timedelta(hours=1), KontoZustand.ZUGANG_ABGELEHNT, True),
        (timedelta(hours=1), KontoZustand.FREIGABE_NOETIG, True),
    ],
)
def test_ak12_bank_warnung_drei_tage_fehler_freigabe(welt, alter, zustand, warnt):
    jetzt = datetime(2026, 11, 20, 9, 0)
    bankkonto(welt, letzter_abruf=jetzt - alter, zustand=zustand)
    u = welt.lade(jetzt=jetzt)
    if warnt:
        bank = karte(u, Kartenart.BANK)
        assert bank.warnung == "Achtung"
        (e,) = bank.eintraege
        assert e.titel == "Hausbank" and e.werte["warnung"]
        assert e.zahl is None and e.ziel is None
    else:
        assert Kartenart.BANK in u.erledigt


def test_bank_noch_nie_abgerufen_ohne_warnung(welt):
    """F22: ohne ``letzter_abruf`` keine Warnung — „noch nie abgerufen“."""
    bankkonto(welt, "Kasse")
    u = welt.lade()
    assert Kartenart.BANK in u.erledigt and u.letzter_bankabruf is None
    bankkonto(welt, "Hausbank", zustand=KontoZustand.FEHLER)
    kasse, hausbank = karte(welt.lade(), Kartenart.BANK).eintraege
    assert kasse.neben == "noch nie abgerufen" and kasse.werte["warnung"] is None
    assert hausbank.werte["warnung"]


# ---------------------------------------------------------------------------
# Ziele (A16, AK10)
# ---------------------------------------------------------------------------


def _testkarten(monkeypatch):
    """Zahlungen, Forderungen und Kennzahlen mit Test-Ladefunktionen (10b-2)."""

    def zahlungen(lage):
        return Karte(
            Kartenart.ZAHLUNGEN,
            "Zahlungen",
            Zahl(2, "/auswertungen"),
            (),
            Stufe.UEBRIG,
            None,
            None,
        )

    def forderungen(lage):
        return Karte(
            Kartenart.FORDERUNGEN,
            "Forderungen",
            Zahl(Decimal("10.00"), "/auswertungen", betrag=True),
            (),
            Stufe.UEBRIG,
            None,
            None,
        )

    lader = {Kartenart.ZAHLUNGEN: zahlungen, Kartenart.FORDERUNGEN: forderungen}
    monkeypatch.setattr(
        kartenmodul,
        "KARTEN",
        tuple(
            dataclasses.replace(q, lade=lader[q.art]) if q.art in lader else q
            for q in kartenmodul.KARTEN
        ),
    )
    monkeypatch.setattr(
        kartenmodul,
        "KENNZAHLEN",
        lambda lage: (Kennzahl("Bank", Decimal("1234.56"), "/auswertungen"),),
    )


def test_ak10_ohne_ziel_keine_karte(welt, monkeypatch):
    _testkarten(monkeypatch)
    u = welt.lade()
    weg = {Kartenart.ZAHLUNGEN, Kartenart.FORDERUNGEN}
    assert not weg & (set(arten(u)) | set(u.erledigt))
    assert u.kennzahlen is None
    u = welt.lade(ziele=ZIELE | {"/auswertungen"})
    assert weg <= set(arten(u))
    assert u.kennzahlen == (Kennzahl("Bank", Decimal("1234.56"), "/auswertungen"),)
    # Beleg-Teilzahl nur mit /belege
    beleg_zur_pruefung(welt)
    assert Kartenart.PRUEFEN in welt.lade().erledigt
    k = karte(welt.lade(ziele=ZIELE | {"/belege"}), Kartenart.PRUEFEN)
    (e,) = k.eintraege
    assert e.zahl == Zahl(1, "/belege?status=pruefung")


def test_ak10_jede_zahl_hat_ziel(welt):
    system = alle_karten_offen(welt)
    beleg_zur_pruefung(welt)
    ziele = ZIELE | {"/belege"}
    u = welt.lade(system=system, ziele=ziele)
    zahlen = []
    for k in u.karten:
        if k.anzahl is not None:
            zahlen.append(k.anzahl)
        for e in k.eintraege:
            if e.zahl is not None:
                zahlen.append(e.zahl)
            if e.ziel is not None:
                assert ziel_registriert(e.ziel, ziele), e.ziel
    assert len(zahlen) >= 8
    assert all(ziel_registriert(z.ziel, ziele) for z in zahlen)
    freigabe = karte(u, Kartenart.FREIGABE)
    assert freigabe.anzahl == Zahl(len(freigabe.eintraege), "/freigaben")
    with welt.fabrik() as s:
        assert karte(u, Kartenart.PRUEFEN).anzahl == Zahl(anzahl_offen(s), "/pruefen")


def test_ziel_registriert_ohne_query_und_mit_vorlage():
    ziele = frozenset({"/freigaben", "/aufgaben/{nr}", "/pruefen/{buchung_id:uuid}"})
    assert ziel_registriert("/freigaben#lauf-1", ziele)
    assert ziel_registriert("/aufgaben/12?x=1", ziele)
    assert ziel_registriert(f"/pruefen/{uuid4()}", ziele)
    assert not ziel_registriert("/aufgaben", ziele)
    assert not ziel_registriert("/aufgaben/1/kommentar", ziele)
    assert not ziel_registriert("/freigaben/x", ziele)


# ---------------------------------------------------------------------------
# Wartet auf Freigabe (D5, D10, A125)
# ---------------------------------------------------------------------------


def test_wartet_auf_freigabe_lauf_und_ustva_und_dauerfrist(welt):
    welt.konfiguration("elster:\n  dauerfristverlaengerung: {2026: true}\n")
    nr = lauf(welt, person="bert")
    welt.mit(lambda s: gemeldet(s, "2026-11", frei(s, "2026-11", "anna")))
    welt.mit(lambda s: gemeldet(s, "2026", art=Meldeart.DAUERFRIST))
    k = karte(welt.lade(heute=date(2027, 1, 15)), Kartenart.FREIGABE)
    assert k.anzahl == Zahl(3, "/freigaben")
    # Läufe zuerst, dann die Meldungen in der Reihenfolge der Fristenliste
    lauf_e, dauerfrist, ustva = k.eintraege
    assert (lauf_e.titel, lauf_e.werte["nr"]) == ("Zahlungslauf %(nr)s", nr)
    assert lauf_e.zahl == Zahl(Decimal("250.00"), f"/freigaben#lauf-{nr}", betrag=True)
    assert lauf_e.werte["anzahl"] == 1 and lauf_e.faellig_am == STICHTAG
    assert lauf_e.stufe is Stufe.UEBERFAELLIG
    assert ustva.werte["zeitraum"] == "2026-12"
    assert ustva.ziel == "/freigaben#ustva-2026-12"
    assert ustva.zahl is None  # ohne Freigabe keine Zahllast (A19)
    assert dauerfrist.ziel == "/freigaben#dauerfrist-2027"
    assert "accounti ustva dauerfrist --jahr %(zeitraum)s --freigeben" in (
        dauerfrist.neben or ""
    )
    assert dauerfrist.werte["zeitraum"] == "2027"


def test_zweite_person_mit_namen_lauf_und_ustva(welt):
    welt.konfiguration("elster:\n  vier_augen: true\nzahlung:\n  vier_augen: true\n")
    nr = lauf(welt, person="anna")
    welt.mit(lambda s: frei(s, "2026-10", "erika", vermerk=True))
    (lauf_e, ustva) = karte(welt.lade(), Kartenart.FREIGABE).eintraege
    assert lauf_e.stand == "angelegt von Ihnen – freigeben muss eine andere Person"
    assert ustva.stand == "wartet auf eine zweite Person (freigegeben von %(personen)s)"
    assert ustva.werte["personen"] == "erika"
    vier = E.model_copy(update={"vier_augen": True})
    welt.mit(lambda s: freigeben(s, nr, "erika", vier, heute=STICHTAG))
    (lauf_e, _) = karte(welt.lade(), Kartenart.FREIGABE).eintraege
    assert (
        lauf_e.stand == "wartet auf eine zweite Person (freigegeben von %(personen)s)"
    )
    assert lauf_e.werte["personen"] == "erika"
    (lauf_e, _) = karte(welt.lade(person="carl"), Kartenart.FREIGABE).eintraege
    assert (
        lauf_e.stand == "wartet auf eine zweite Person (freigegeben von %(personen)s)"
    )


def test_zahllast_nur_aus_freigabe_mit_datum(welt, monkeypatch):
    """F5: Zahllast nur aus einer Freigabe, mit „laut Freigabe vom …“; ohne Freigabe
    keine Zahl — und ``bereite_vor`` läuft nicht."""

    def teuer(*a, **kw):
        raise AssertionError("bereite_vor in der Übersicht")

    monkeypatch.setattr("accounti.elster.ustva.bereite_vor", teuer)
    welt.konfiguration("elster:\n  vier_augen: true\n")
    welt.mit(lambda s: gemeldet(s, "2026-08", frei(s, "2026-08", "anna")))
    welt.mit(lambda s: frei(s, "2026-09", "erika", vermerk=True, zahllast="980.00"))
    sept, okt = karte(welt.lade(), Kartenart.FREIGABE).eintraege
    assert sept.werte["zeitraum"] == "2026-09"
    assert sept.zahl == Zahl(Decimal("980.00"), "/freigaben#ustva-2026-09", betrag=True)
    assert sept.neben == "Zahllast laut Freigabe vom %(freigabe_am)s"
    assert sept.werte["freigabe_am"] == T0.date()
    assert okt.werte["zeitraum"] == "2026-10"
    assert okt.zahl is None and "Zahllast" not in (okt.neben or "")


def test_berichtigung_eine_von_zwei_wartet(welt):
    """F15: eine Berichtigung im Stand „1 von 2“ wartet auf Freigabe."""
    welt.konfiguration("elster:\n  vier_augen: true\n")

    def geschichte(s: Session) -> None:
        frei(s, "2026-09", "anna", vermerk=True)
        zweite = frei(s, "2026-09", "bert", 1, vermerk=True)
        gemeldet(s, "2026-09", zweite)
        frei(s, "2026-09", "carl", 60, vermerk=True, zahllast="1300.00")
        frei(s, "2026-10", "anna", 61, vermerk=True)
        gemeldet(s, "2026-10", frei(s, "2026-10", "bert", 62, vermerk=True), 70)

    welt.mit(geschichte)
    (e,) = karte(welt.lade(), Kartenart.FREIGABE).eintraege
    assert e.werte["zeitraum"] == "2026-09"
    assert e.titel == "Berichtigung der Umsatzsteuer-Voranmeldung %(zeitraum)s"
    assert e.werte["personen"] == "carl"


@pytest.mark.parametrize("stand", ["eine_von_zwei", "freigegeben"])
def test_fristen_karte_nennt_berichtigung_und_vergangene_frist(welt, stand):
    """Gesamtprüfung FA-1, GA-1: Eine laufende Berichtigung nach Fristablauf steht mit
    „Frist war am …“ (nie „in -41 Tagen“) und ihrem Stand auf der Karte „Fristen“ —
    freigegeben, aber nicht übermittelt, nennt sie sonst keine Karte (D5, D22)."""
    vier = stand == "eine_von_zwei"
    if vier:
        welt.konfiguration("elster:\n  vier_augen: true\n")

    def geschichte(s: Session) -> None:
        frei(s, "2026-08", "anna", vermerk=vier)
        zweite = frei(s, "2026-08", "bert", 1, vermerk=vier)
        gemeldet(s, "2026-08", zweite)
        frei(s, "2026-08", "carl", 60, vermerk=vier, zahllast="1300.00")

    welt.mit(geschichte)
    u = welt.lade(heute=date(2026, 10, 1))
    e = karte(u, Kartenart.FRISTEN).eintraege[0]
    assert (e.werte["zeitraum"], e.werte["berichtigung"]) == ("2026-08", stand)
    assert e.neben == "Frist war am %(faellig_am)s"
    assert e.werte["faellig_am"] == date(2026, 9, 10) and "tage" not in e.werte
    assert (
        e.stand
        == {
            "eine_von_zwei": "übermittelt · Berichtigung 1 von 2",
            "freigegeben": "übermittelt · Berichtigung freigegeben, noch nicht "
            "übermittelt",
        }[stand]
    )
    assert e.ziel == "/freigaben#ustva-2026-08"
    # freigegeben wartet nicht auf Freigabe (D5): dann nennt nur „Fristen“ sie
    freigabe = [
        x.werte["zeitraum"]
        for k in u.karten
        if k.art is Kartenart.FREIGABE
        for x in k.eintraege
    ]
    assert ("2026-08" in freigabe) is vier


@pytest.mark.parametrize(
    ("heute", "neben", "tage"),
    [
        (date(2026, 11, 8), "fällig am %(faellig_am)s, in %(tage)s Tagen", 2),
        (date(2026, 11, 9), "fällig am %(faellig_am)s, in %(tage)s Tag", 1),
        (date(2026, 11, 10), "heute fällig", None),
        (date(2026, 11, 11), "Frist war am %(faellig_am)s", None),
    ],
)
def test_fristen_karte_berichtigung_vor_und_nach_der_frist(welt, heute, neben, tage):
    """FA-1: der Berichtigungsstand auch vor der Frist; am Fristtag nie „in 0
    Tagen“, danach nie negative Tage."""

    def geschichte(s: Session) -> None:
        gemeldet(s, "2026-10", frei(s, "2026-10", "anna"))
        frei(s, "2026-10", "carl", 60, zahllast="1300.00")

    welt.mit(geschichte)
    eintraege = karte(welt.lade(heute=heute), Kartenart.FRISTEN).eintraege
    (e,) = [e for e in eintraege if e.werte["zeitraum"] == "2026-10"]
    assert (e.neben, e.werte.get("tage")) == (neben, tage)
    assert e.stand is not None and "Berichtigung freigegeben" in e.stand


# ---------------------------------------------------------------------------
# Aufgaben & Rückfragen (D11a)
# ---------------------------------------------------------------------------


def test_aufgaben_karte_vier_filter_und_drei_rueckfragen(welt):
    welt.konfiguration("aufgaben:\n  rollen:\n    buchhaltung: [anna]\n")
    u = welt.lade()
    assert Kartenart.AUFGABEN in u.erledigt
    aufgabe(welt, "Anruf", zustaendig="anna")
    aufgabe(welt, "Mahnung prüfen", rolle="buchhaltung")
    aufgabe(welt, "alt", zustaendig="bert", faellig=HEUTE - timedelta(days=2))
    for i in range(4):
        aufgabe(
            welt,
            f"Frage {i}",
            art="rueckfrage",
            typ="beleg",
            zustaendig="anna" if i % 2 else None,
            rolle=None if i % 2 else "buchhaltung",
            erstellt=datetime(2026, 11, 10 + i, 8, 0),
        )
    aufgabe(welt, "Frage an Bert", art="rueckfrage", typ="beleg", zustaendig="bert")
    k = karte(welt.lade(), Kartenart.AUFGABEN)
    assert k.anzahl is None  # keine Gesamtzahl (A16)
    filterzeilen = [e for e in k.eintraege if e.zahl is not None]
    assert [e.zahl.ziel for e in filterzeilen if e.zahl] == [
        "/aufgaben?filter=an-mich",
        "/aufgaben?filter=an-meine-rolle",
        "/aufgaben?filter=ueberfaellig",
    ]  # „unzugewiesen“ ist 0 und entfällt
    from accounti.aufgaben.einstellungen import lade_aufgaben_einstellungen
    from accounti.db.repo_aufgaben import lade_aufgaben

    with welt.fabrik() as s:
        alle = lade_aufgaben(s)
    einstellungen = lade_aufgaben_einstellungen(welt.pfad)
    for e in filterzeilen:
        f = Filter(e.werte["filter"])
        assert e.zahl == Zahl(
            len(liste(alle, f, "anna", einstellungen, HEUTE)), e.zahl.ziel
        )
    rueckfragen = [e for e in k.eintraege if e.zahl is None]
    assert [e.titel for e in rueckfragen] == ["Frage 3", "Frage 2", "Frage 1"]
    assert all(
        e.ziel is not None and e.ziel.startswith("/aufgaben/") for e in rueckfragen
    )


def test_rueckfrage_nur_offen_ist_neu(welt):
    """Prüfung B, B5 (D11a „offen und jung“): Eine Rückfrage in Arbeit oder wartend
    steht nicht mehr als „neue Rückfrage“ auf der Karte."""
    from sqlalchemy import text

    from accounti.models.aufgaben import AufgabenStatus

    aufgabe(welt, "Anruf", zustaendig="anna")
    nummern = {
        status: aufgabe(
            welt,
            f"Frage {status.value}",
            art="rueckfrage",
            typ="beleg",
            zustaendig="anna",
            erstellt=datetime(2026, 11, 10 + i, 8, 0),
        )
        for i, status in enumerate(
            [AufgabenStatus.OFFEN, AufgabenStatus.IN_ARBEIT, AufgabenStatus.WARTET]
        )
    }
    for status, nr in nummern.items():
        welt.mit(
            lambda s, status=status, nr=nr: s.execute(
                text("UPDATE aufgaben SET status = :st WHERE nr = :nr"),
                {"st": status.value, "nr": nr},
            )
        )
    k = karte(welt.lade(), Kartenart.AUFGABEN)
    neu = [e.titel for e in k.eintraege if e.neben == "neue Rückfrage"]
    assert neu == ["Frage offen"]


def test_stufe_bald_bis_einschliesslich_sieben_tage(welt):
    """Prüfung B, B5 (A14): „bald“ heißt in höchstens sieben Tagen — heute + 7 ist
    bald, heute + 8 nicht mehr; auch auf der Karte."""
    from accounti.uebersicht import BALD_TAGE, stufe_zum

    assert BALD_TAGE == 7
    assert stufe_zum(HEUTE - timedelta(days=1), HEUTE) is Stufe.UEBERFAELLIG
    assert stufe_zum(HEUTE, HEUTE) is Stufe.HEUTE
    assert stufe_zum(HEUTE + timedelta(days=7), HEUTE) is Stufe.BALD
    assert stufe_zum(HEUTE + timedelta(days=8), HEUTE) is Stufe.UEBRIG
    assert stufe_zum(None, HEUTE) is Stufe.UEBRIG
    aufgabe(welt, "in acht Tagen", zustaendig="anna", faellig=HEUTE + timedelta(8))
    assert karte(welt.lade(), Kartenart.AUFGABEN).stufe is Stufe.UEBRIG
    aufgabe(welt, "in sieben Tagen", zustaendig="anna", faellig=HEUTE + timedelta(7))
    assert karte(welt.lade(), Kartenart.AUFGABEN).stufe is Stufe.BALD


def test_aufgaben_stufe_aus_fruehester_faelligkeit(welt):
    aufgabe(welt, "später", zustaendig="anna", faellig=HEUTE + timedelta(days=5))
    aufgabe(welt, "bald", zustaendig="anna", faellig=HEUTE + timedelta(days=2))
    aufgabe(welt, "fremd", zustaendig="bert", faellig=HEUTE)  # in keinem Filter
    assert karte(welt.lade(), Kartenart.AUFGABEN).stufe is Stufe.BALD
    aufgabe(welt, "heute", faellig=HEUTE)  # unzugewiesen
    assert karte(welt.lade(), Kartenart.AUFGABEN).stufe is Stufe.HEUTE
    aufgabe(welt, "alt", zustaendig="bert", faellig=HEUTE - timedelta(days=1))
    assert karte(welt.lade(), Kartenart.AUFGABEN).stufe is Stufe.UEBERFAELLIG


# ---------------------------------------------------------------------------
# Prüfhinweise und Jahresabschluss (D20, F12)
# ---------------------------------------------------------------------------


def test_pruefhinweise_nach_art_und_jahresabschluss(welt):
    aufgabe(welt, "Beleg fehlt 1", art="beleg_fehlt", typ="transaktion")
    aufgabe(welt, "Beleg fehlt 2", art="beleg_fehlt", typ="transaktion")
    aufgabe(welt, "Kontierung", art="kontierung_pruefen", typ="buchung")
    k = karte(welt.lade(heute=date(2026, 12, 5)), Kartenart.PRUEFHINWEISE)
    assert [(e.titel, e.zahl) for e in k.eintraege if e.zahl] == [
        (
            PRUEFLAEUFE["kontierung_pruefen"].beschreibung,
            Zahl(1, "/aufgaben?filter=alle&art=kontierung_pruefen"),
        ),
        (
            PRUEFLAEUFE["beleg_fehlt"].beschreibung,
            Zahl(2, "/aufgaben?filter=alle&art=beleg_fehlt"),
        ),
    ]
    hinweis = k.eintraege[-1]
    assert hinweis.ziel == "/hilfe/uebersicht#jahresabschluss"
    assert hinweis.werte == {"jahr": 2026} and hinweis.stufe is Stufe.UEBRIG


def _jahresabschluss(w: Welt, heute: date) -> int | None:
    u = w.lade(heute=heute)
    if Kartenart.PRUEFHINWEISE in u.erledigt:
        return None
    (e,) = karte(u, Kartenart.PRUEFHINWEISE).eintraege
    return int(e.werte["jahr"])


def test_jahresabschluss_ab_letztem_monat_bis_sperre(welt):
    assert _jahresabschluss(welt, date(2026, 11, 30)) is None
    assert _jahresabschluss(welt, date(2026, 12, 1)) == 2026
    assert _jahresabschluss(welt, date(2027, 1, 15)) == 2026
    assert _jahresabschluss(welt, date(2027, 6, 30)) == 2026
    assert _jahresabschluss(welt, date(2027, 7, 1)) is None  # sechs Monate vorbei
    welt.mit(
        lambda s: setze_jahresabschluss(
            s,
            Jahresabschluss(
                jahr=2026,
                gesperrt=True,
                gewinnermittlung="euer",
                ergebnis=Decimal("0"),
                abgeschlossen_am=datetime(2027, 1, 10),
                von="anna",
            ),
        )
    )
    assert _jahresabschluss(welt, date(2027, 1, 15)) is None


def test_jahresabschluss_abweichendes_wj(welt):
    welt.konfiguration("datev:\n  wirtschaftsjahr_beginn: '07-01'\n")
    assert _jahresabschluss(welt, date(2027, 5, 31)) is None
    assert _jahresabschluss(welt, date(2027, 6, 1)) == 2027
    assert _jahresabschluss(welt, date(2026, 12, 31)) == 2026  # WJ bis 30.06.2026
    assert _jahresabschluss(welt, date(2027, 1, 5)) is None


# ---------------------------------------------------------------------------
# Einrichtung & Betrieb (D18)
# ---------------------------------------------------------------------------


def test_einrichtung_nur_mit_verwalten_und_befehlshinweis(welt):
    lage = Systemlage(gesperrte=True, schluessel_fehlt=True, abweichungen=("elster",))
    k = karte(
        welt.lade(rechte=ROLLEN_RECHTE[Rolle.VERWALTER], system=lage),
        Kartenart.EINRICHTUNG,
    )
    text = " | ".join(k.meldungen)
    for befehl in (
        "accounti bank schluessel",
        "accounti benutzer entsperren NAME",
        "accounti einstellungen pruefen",
    ):
        assert befehl in text
    assert "elster" not in text  # nur ein Hinweis, keine Abschnittsnamen nötig
    assert k.anzahl is None and k.eintraege == () and k.warnung == "Achtung"
    u = welt.lade(rechte=ROLLEN_RECHTE[Rolle.BUCHHALTER], system=lage)
    assert Kartenart.EINRICHTUNG not in set(arten(u)) | set(u.erledigt)
    ruhig = Systemlage(gesperrte=False, schluessel_fehlt=False, abweichungen=())
    u = welt.lade(rechte=ROLLEN_RECHTE[Rolle.VERWALTER], system=ruhig)
    assert Kartenart.EINRICHTUNG in u.erledigt


def test_schluessel_fehlt_ohne_bankkonto(welt, monkeypatch):
    """F13: der fehlende Schlüssel genügt — auch ohne Bankkonto."""
    monkeypatch.delenv("ACCOUNTI_SCHLUESSEL", raising=False)
    lage = lade_systemlage(None, "standard", datetime(2026, 11, 20, 9), None)
    assert lage == Systemlage(gesperrte=False, schluessel_fehlt=True, abweichungen=())
    k = karte(welt.lade(system=lage), Kartenart.EINRICHTUNG)
    assert "accounti bank schluessel" in k.meldungen[0]
    from tests.auth_hilfe import setze_schluessel

    setze_schluessel(monkeypatch)
    lage = lade_systemlage(None, "standard", datetime(2026, 11, 20, 9), None)
    assert lage.schluessel_fehlt is False


@pytest.mark.parametrize(
    ("zustand", "befehl"),
    [
        (KontoZustand.FREIGABE_NOETIG, "accounti bank abrufen"),
        (KontoZustand.ZUGANG_ABGELEHNT, "accounti bank verbinde"),
    ],
)
def test_freigabe_noetig_in_einrichtung_mit_bank_abrufen(welt, zustand, befehl):
    bankkonto(welt, zustand=zustand, letzter_abruf=datetime(2026, 11, 20, 8))
    ruhig = Systemlage(gesperrte=False, schluessel_fehlt=False, abweichungen=())
    u = welt.lade(system=ruhig)
    (meldung,) = karte(u, Kartenart.EINRICHTUNG).meldungen
    assert befehl in meldung
    assert karte(u, Kartenart.BANK).warnung == "Achtung"


def test_gesperrte_ohne_namen(tmp_path, monkeypatch):
    """T17: ``gibt_gesperrte`` ist eine Abfrage und liefert nur ein ``bool``."""
    from accounti.auth.dienst import sperre
    from accounti.db.repo_auth import gibt_gesperrte, speichere_benutzer
    from tests.auth_hilfe import billige_hashes, lege_person_an, systemdatenbank

    billige_hashes(monkeypatch)
    jetzt = datetime(2026, 11, 20, 9, 0)
    with systemdatenbank(tmp_path) as s:
        bert = lege_person_an(s, "bert", Rolle.BUCHHALTER, mit_2fa=False).benutzer
        carl = lege_person_an(
            s, "carl", Rolle.BUCHHALTER, gesellschaft="b", mit_2fa=False
        ).benutzer
        assert gibt_gesperrte(s, "standard", jetzt) is False
        sperre(s, bert, jetzt + timedelta(minutes=15), jetzt, "test")
        speichere_benutzer(
            s, carl.model_copy(update={"cli_gesperrt_bis": jetzt + timedelta(hours=1)})
        )
        s.commit()
        anweisungen = []
        event.listen(
            s.get_bind(),
            "before_cursor_execute",
            lambda *a: anweisungen.append(a[2]),
        )
        assert gibt_gesperrte(s, "standard", jetzt) is True
        assert len(anweisungen) == 1
        assert gibt_gesperrte(s, "b", jetzt) is True  # nur die CLI gesperrt
        assert gibt_gesperrte(s, "c", jetzt) is False  # ohne Rolle dort
        assert gibt_gesperrte(s, "standard", jetzt + timedelta(minutes=16)) is False
        lage = lade_systemlage(s, "standard", jetzt, None, schluessel=lambda: "x")
    assert lage.gesperrte is True
    assert "bert" not in repr(lage)


# ---------------------------------------------------------------------------
# Einstellungen nicht lesbar (D21a), Begrüßung (D17), Leistung (A19), JSON
# ---------------------------------------------------------------------------


class NichtLesbar(Uebersichtseinstellungen):
    def _lies(self, was, funktion):
        raise EinstellungenNichtLesbar("Datenbank der Einstellungen nicht lesbar")


def test_einstellungen_nicht_lesbar_teilansicht(welt):
    # ohne offene Karten: kein „Alles erledigt“, die ausgefallenen nicht unter Erledigt
    leer = welt.lade(einstellungen=NichtLesbar(welt.pfad))
    assert leer.karten == () and not leer.alles_erledigt
    assert leer.erledigt == (Kartenart.PRUEFEN, Kartenart.EINRICHTUNG)
    system = alle_karten_offen(welt)
    u = welt.lade(system=system, einstellungen=NichtLesbar(welt.pfad))
    assert u.einstellungen_lesbar is False
    assert set(arten(u)) == {
        Kartenart.PRUEFEN,
        Kartenart.BANK,
        Kartenart.PRUEFHINWEISE,
        Kartenart.EINRICHTUNG,
    }
    weg = {Kartenart.FREIGABE, Kartenart.FRISTEN, Kartenart.AUFGABEN}
    assert not weg & set(u.erledigt)
    assert u.naechste_frist is None
    # Prüfhinweise ohne den Jahresabschluss-Hinweis, nur die Zahlen
    assert all(e.zahl for e in karte(u, Kartenart.PRUEFHINWEISE).eintraege)


def test_begruessung_nur_ueberfaellig_und_heute(welt):
    """F18: nur Stufen überfällig und heute — „bald“ (Aufgaben) nicht."""
    heute = _vier_stufen(welt)
    assert welt.lade(heute=heute).dringend == (
        (Kartenart.FRISTEN,),
        (Kartenart.FREIGABE,),
    )


def test_keine_teure_rechnung(welt, monkeypatch):
    """A19: keine Voranmeldung, keine Salden, keine Prüfläufe beim Laden."""

    def teuer(*a, **kw):
        raise AssertionError("teure Rechnung in der Übersicht")

    for name in (
        "accounti.elster.ustva.bereite_vor",
        "accounti.abschluss.salden.summen_und_salden",
        "accounti.aufgaben.prueflaeufe.fuehre_prueflaeufe_aus",
    ):
        monkeypatch.setattr(name, teuer)
    system = alle_karten_offen(welt)
    u = welt.lade(system=system)
    assert len(u.karten) == 7


def test_als_dict_stabil(welt):
    system = alle_karten_offen(welt)
    u = welt.lade(system=system)
    d = json.loads(json.dumps(als_dict(u)))
    assert set(d) == {
        "heute",
        "lage",
        "karten",
        "reihenfolge",
        "erledigt",
        "alles_erledigt",
        "letzter_bankabruf",
        "naechste_frist",
        "kennzahlen",
        "dringend",
    }
    assert d["heute"] == "2026-11-20"
    assert d["lage"] == {"einstellungen_lesbar": True}
    assert d["reihenfolge"] == list(d["karten"]) == [k.art.value for k in u.karten]
    assert d["reihenfolge"][:2] == ["freigabe", "fristen"]  # beide überfällig
    freigabe = d["karten"]["freigabe"]
    assert set(freigabe) == {
        "titel",
        "anzahl",
        "stufe",
        "warnung",
        "hauptaktion",
        "eintraege",
        "meldungen",
    }
    assert freigabe["anzahl"] == {"wert": 2, "ziel": "/freigaben", "betrag": False}
    assert freigabe["hauptaktion"] == {
        "text": "Freigaben ansehen",
        "ziel": "/freigaben",
        "art": "primaer",
    }
    lauf_e = next(e for e in freigabe["eintraege"] if "nr" in e["werte"])
    assert lauf_e["zahl"]["wert"] == "250.00" and lauf_e["zahl"]["betrag"] is True
    assert lauf_e["faellig_am"] == "2026-10-20"
    assert lauf_e["stufe"] == "ueberfaellig"
    assert set(lauf_e) == {
        "titel",
        "neben",
        "stand",
        "werte",
        "zahl",
        "stufe",
        "faellig_am",
        "ziel",
    }
    assert d["karten"]["bank"]["eintraege"][0]["werte"]["letzter_abruf"] == (
        "2026-11-10T08:00:00"
    )
    assert d["letzter_bankabruf"] == "2026-11-10T08:00:00"
    assert d["naechste_frist"]["faellig_am"] == "2026-12-10"
    assert d["kennzahlen"] is None and d["alles_erledigt"] is False
    assert d["dringend"] == {"ueberfaellig": ["freigabe", "fristen"], "heute": []}


def test_stufe_der_fristenliste_ist_die_der_uebersicht():
    from accounti.steuer import fristenliste

    assert fristenliste.Stufe is Stufe


def test_einzahl_bei_einer_zahlung_und_einem_tag(welt):
    """C-6 (W79): eine Zahlung bzw. ein Tag in der Einzahl — die Fachschicht wählt die
    msgid nach der Zahl (wie „älteste seit %(tage)s Tag“), Deutsch und Englisch
    unterscheiden beide nur 1 und den Rest."""
    lauf(welt, person="bert")
    lauf_e = karte(welt.lade(), Kartenart.FREIGABE).eintraege[0]
    assert lauf_e.werte["anzahl"] == 1
    assert lauf_e.neben == "%(anzahl)s Zahlung · Ausführung %(ausfuehrung)s"
    welt.mit(lambda s: gemeldet(s, "2026-09", frei(s, "2026-09", "anna")))
    buchhalter = ROLLEN_RECHTE[Rolle.BUCHHALTER]
    for heute, tage, neben in (
        (date(2026, 11, 11), 1, "überfällig seit %(tage)s Tag"),
        (date(2026, 11, 12), 2, "überfällig seit %(tage)s Tagen"),
        (date(2026, 11, 9), 1, "fällig am %(faellig_am)s, in %(tage)s Tag"),
        (date(2026, 11, 8), 2, "fällig am %(faellig_am)s, in %(tage)s Tagen"),
    ):
        u = welt.lade(heute=heute, rechte=buchhalter)
        erste = karte(u, Kartenart.FRISTEN).eintraege[0]
        assert erste.werte["zeitraum"] == "2026-10", heute
        assert (erste.werte["tage"], erste.neben) == (tage, neben), heute
