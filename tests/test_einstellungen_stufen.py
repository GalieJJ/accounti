"""Bestätigungsstufen der Einstellungen (Baustein 10c P4b, Schritt 9; Spec E6, A59,
Anhang A, Plan D26).

K1 frei, K2 Einmalcode (ab P5 auch Verwaltungsmodus), K3 Antrag für eine Lockerung —
aber nur, solange die Kontrolle im alten wirksamen Stand an ist. Die Tabellen hier
sind Anhang A der Spec (mit der Ergänzung D26): ein Feld mehr oder weniger in
``stufen.py`` macht den Test rot.
"""

from __future__ import annotations

import typing
from decimal import Decimal
from typing import Any

import pytest
from pydantic import BaseModel

from accounti.einstellungen import stufen
from accounti.einstellungen.inventar import MODELL
from accounti.einstellungen.leser import FEHLT
from accounti.einstellungen.pruefung import aufloesen, modell
from accounti.einstellungen.stufen import Bewertung, stufe
from accounti.models.auth import Recht

# Anhang A, Spalte „Stufe K2/K3“ — je Abschnitt die K2-Felder (Datei-Schlüssel;
# ``[]`` jedes Listenelement über ``name``, ``*`` jeder Schlüssel einer Zuordnung)
ANHANG_A_K2: dict[str, set[str]] = {
    "mandant": {"ust_id", "steuernummer", "bank.iban", "oss", "rechtsform"},
    "buchhaltung": {"kontenrahmen", "bank_konto", "skonto_erhalten", "skonto_gewaehrt"},
    "datev": {"wirtschaftsjahr_beginn"},
    "abschluss": {"gewinnermittlung", "ergebnis_konto"},
    "anlagen": {"konten"},
    "elster": {
        "voranmeldungszeitraum",
        "dauerfristverlaengerung",
        "sondervorauszahlung",
        "steuernummer",
        "bundesland",
        "kennziffern_konten",
        "steuerrelevante_konten",
        "uebermittler",
        "hersteller_id",
        "vier_augen",  # einschalten (A125); ausschalten bei „an“ ist K3
    },
    "bank": {"kreditkarte.geldtransit_konto"},
    "zahlung": {"auftraggeber", "einzelbuchung"},
    "belegkanaele": {"email[].passwort"},
    "integrationen": {
        "erloes_inland",
        "erloes_ig_lieferung",
        "erloes_ausfuhr",
        "erloes_unbekannt",
        "bu_inland",
        "marktplaetze.*.bu_gebuehren",
        "marktplaetze.*.bu_werbung",
        "marktplaetze.*.ust_gebuehren",
        "marktplaetze.*.ust_werbung",
        "oss_erloes_konten",
        "oss_erloes_ermaessigt",
        "oss_ust_konto",
        "oss_ust_konten",
    },
    "llm": {"auto_buchen_schwelle", "pruefung_schwelle", "api_key"},
    "pruefung": {"abgeschaltet", "schwere", "belegfrei"},
    "versand": {"smtp.passwort"},
}
# Ergänzung von Anhang A (D26, entschieden): Ziel eines Zugangs
ZIEL_HOST_K2: dict[str, set[str]] = {
    "versand": {"smtp.host", "smtp.port", "smtp.verschluesselung"},
    "belegkanaele": {
        "email[].host",
        "email[].port",
        "email[].verschluesselung",
        "connectoren[].basis_url",
        "connectoren[].erlaubte_hosts",
        "connectoren[].kopfzeilen",
    },
    "llm": {"provider", "model"},
}
# Ergänzung von Anhang A (Prüfung P4b fach-2, fach-5): Empfänger der Steuerzahlungen
# (der Kreditor „Finanzamt“ entsteht aus Name und IBAN) und Felder, die Steuersatz
# bzw. Lieferschwelle entscheiden
STEUER_K2: dict[str, set[str]] = {
    "elster": {"finanzamt"},
    "integrationen": {"ermaessigte_artikel", "eu_fernverkaeufe_sonstige"},
}
# Anhang A, „K3 (solange … an ist)“: (Feld, Vergleicher, Kontrolle)
ANHANG_A_K3 = {
    ("zahlung.vier_augen", "aus", "zahlung.vier_augen"),
    ("zahlung.ersteller_darf_freigeben", "an", "zahlung.vier_augen"),
    ("zahlung.freigeber", "erweitern_oder_leeren", "zahlung.vier_augen"),
    ("zahlung.hoechstbetrag", "anheben_oder_entfernen", "zahlung.vier_augen"),
    ("zahlung.hoechstbetrag_zahlung", "anheben_oder_entfernen", "zahlung.vier_augen"),
    ("elster.vier_augen", "aus", "elster.vier_augen"),
    ("llm.auto_buchen_schwelle", "senken", "elster.vier_augen"),
    ("pruefung.abgeschaltet", "erweitern", "elster.vier_augen"),
}
AN = {"zahlung.vier_augen": True, "elster.vier_augen": True}
AUS = {"zahlung.vier_augen": False, "elster.vier_augen": False}


def _k2_muster() -> set[str]:
    return {
        f"{abschnitt}.{feld}"
        for tabelle in (ANHANG_A_K2, ZIEL_HOST_K2, STEUER_K2)
        for abschnitt, felder in tabelle.items()
        for feld in felder
    }


def _mit_wert(feld: str, wert: Any) -> dict[str, Any]:
    """Ein Abschnitt (ohne Kopf), der an ``feld`` ``wert`` trägt — ``[]`` als ein
    Element namens ``p``, ``*`` als Schlüssel ``amazon``."""
    teile = feld.split(".")
    knoten: Any = wert
    for teil in reversed(teile):
        if teil == "*":
            knoten = {"amazon": knoten}
        elif teil.endswith("[]"):
            element = knoten if isinstance(knoten, dict) else {}
            knoten = {teil[:-2]: [{"name": "p", **element}]}
        else:
            knoten = {teil: knoten}
    return knoten


# ---------------------------------------------------------------------------
# K2
# ---------------------------------------------------------------------------


def test_stufen_wie_anhang_a():
    """Die Daten sind Anhang A samt D26 — nicht mehr, nicht weniger."""
    assert _k2_muster() == stufen.K2_FELDER
    assert {(r.feld, r.vergleicher, r.kontrolle) for r in stufen.LOCKERUNGEN} == (
        ANHANG_A_K3
    )
    assert stufen.KONTROLLEN == {
        "zahlung.vier_augen": Recht.ZAHLUNG_FREIGEBEN,
        "elster.vier_augen": Recht.STEUER_FREIGEBEN,
    }
    # Kein Aussperren (A125, R13): einschalten nur mit zwei Berechtigten
    assert stufen.NUR_MIT_ZWEITER_PERSON == {
        "elster.vier_augen": Recht.STEUER_FREIGEBEN
    }


@pytest.mark.parametrize("muster", sorted(_k2_muster()))
def test_jedes_k2_feld_ist_k2(muster):
    abschnitt, _, feld = muster.partition(".")
    blatt = feld.replace("[]", "").replace(".*", "").split(".")[-1]
    alt, neu = _mit_wert(feld, "a"), _mit_wert(feld, "b")
    bewertung = stufe(abschnitt, alt, neu, AUS)
    assert bewertung.stufe == "K2", muster
    (geaendert,) = bewertung.k2
    assert geaendert.startswith(abschnitt + ".") and geaendert.endswith(blatt)
    assert stufe(abschnitt, alt, alt, AUS).stufe == "K1"  # nichts geändert


@pytest.mark.parametrize(
    ("feld", "alt", "neu"),
    [
        ("mandant.name", "A GmbH", "B GmbH"),
        ("mandant.kennfarbe", 1, 2),
        ("mandant.rechnung.zahlungsziel_tage", 14, 21),
        ("mandant.bank.bic", "COBADEFFXXX", "DEUTDEFFXXX"),
        ("buchhaltung.standard_zahlungsziel_tage", 14, 30),
        ("zahlung.vorlauf_tage", 3, 5),
        ("zahlung.skonto_ziehen", True, False),
        ("kasse.konto", "1000", "1001"),
        ("mahnwesen.stufen", [1], [1, 2]),
        ("aufgaben.benachrichtigung.kanaele", [], ["email"]),
        ("integrationen.geldtransit_konto", "1360", "1361"),
        ("versand.betreff", "a", "b"),
        ("versand.smtp.benutzer", "a", "b"),
        ("versand.smtp.timeout", 30, 60),
        ("belegkanaele.email[].benutzer", "a", "b"),
        ("belegkanaele.email[].ordner", "INBOX", "Rechnungen"),
        ("belegkanaele.connectoren[].timeout_sekunden", 30, 60),
        ("llm.pruefung_schwelle_alt", 1, 2),  # kein Feld, also nicht K2
    ],
)
def test_alles_andere_ist_k1(feld, alt, neu):
    abschnitt, _, rest = feld.partition(".")
    bewertung = stufe(abschnitt, _mit_wert(rest, alt), _mit_wert(rest, neu), AN)
    assert bewertung == Bewertung(), feld


@pytest.mark.parametrize(
    "muster",
    sorted(f"{a}.{f}" for a, felder in ZIEL_HOST_K2.items() for f in felder),
)
def test_ziel_host_ist_k2(muster):
    """D26: Wer Host, Port oder Verschlüsselung eines Zugangs ändert, lenkt das
    gespeicherte Geheimnis an einen anderen Server — K2, nicht K1. ``benutzer``
    bleibt K1 (siehe ``test_alles_andere_ist_k1``)."""
    abschnitt, _, feld = muster.partition(".")
    bewertung = stufe(abschnitt, _mit_wert(feld, "a"), _mit_wert(feld, "b"), AUS)
    assert bewertung.stufe == "K2"


@pytest.mark.parametrize(
    ("feld", "alt", "neu"),
    [
        ("elster.finanzamt.iban", "DE02120300000000202051", "DE89370400440532013000"),
        ("elster.finanzamt.name", "Finanzamt Mitte", "Finanzamt Fremd"),
        ("integrationen.ermaessigte_artikel", [], ["SKU-19"]),
        ("integrationen.eu_fernverkaeufe_sonstige", {}, {"2026": "0"}),
    ],
)
def test_steuerzahlung_und_steuersatz_sind_k2(feld, alt, neu):
    """Prüfung P4b fach-2/fach-5 (Ergänzung von Anhang A): Name und IBAN des
    Finanzamts ergeben den Kreditor der Zahllast; ermäßigte Artikel und sonstige
    EU-Fernverkäufe entscheiden Steuersatz bzw. Lieferschwelle — ohne Code nicht."""
    abschnitt, _, rest = feld.partition(".")
    bewertung = stufe(abschnitt, _mit_wert(rest, alt), _mit_wert(rest, neu), AUS)
    assert bewertung.stufe == "K2", feld
    assert bewertung.k2 and all(p.startswith(feld) for p in bewertung.k2)


def _ibanfelder(praefix: str, typ: Any) -> set[str]:
    """Pfade (Datei-Schlüssel) aller Felder ``iban`` unter ``typ`` — ``[]`` für
    Listenelemente, ``*`` für Werte einer Zuordnung."""
    gefunden: set[str] = set()
    for kandidat in (typ, *typing.get_args(typ)):
        if isinstance(kandidat, type) and issubclass(kandidat, BaseModel):
            for name, f in kandidat.model_fields.items():
                pfad = f"{praefix}.{f.alias or name}"
                if (f.alias or name) == "iban":
                    gefunden.add(pfad)
                gefunden |= _ibanfelder(pfad, f.annotation)
        elif typing.get_origin(kandidat) in (list, dict):
            zusatz = "[]" if typing.get_origin(kandidat) is list else ".*"
            gefunden |= _ibanfelder(praefix + zusatz, _innen(kandidat))
    return gefunden


def test_jede_iban_ist_meldepflichtig_und_k2():
    """Prüfung P4b fach-2: Jede IBAN der Einstellungen ist ein Zahlungsziel — sie
    steht unter einem meldepflichtigen Feld (A60) und ist K2 (ohne Code nicht
    änderbar). Eine neue IBAN in einem Modell macht den Test rot."""
    from accounti.einstellungen.inventar import MELDEPFLICHTIG

    alle = {
        iban
        for abschnitt, punktname in MODELL.items()
        if "[" not in abschnitt
        for iban in _ibanfelder(abschnitt, aufloesen(punktname))
    }
    assert alle == {
        "mandant.bank.iban",
        "elster.finanzamt.iban",
        "zahlung.auftraggeber.iban",
    }
    for iban in sorted(alle):
        assert any(iban == m or iban.startswith(f"{m}.") for m in MELDEPFLICHTIG), iban
        abschnitt, _, rest = iban.partition(".")
        alt = _mit_wert(rest, "DE02120300000000202051")
        neu = _mit_wert(rest, "DE89370400440532013000")
        assert stufe(abschnitt, alt, neu, AUS).stufe == "K2", iban


def test_k2_nennt_das_listenelement():
    alt = {"email": [{"name": "rechnungen", "host": "imap.a", "benutzer": "x"}]}
    neu = {"email": [{"name": "rechnungen", "host": "imap.b", "benutzer": "y"}]}
    bewertung = stufe("belegkanaele", alt, neu, AUS)
    assert bewertung.k2 == ("belegkanaele.email[rechnungen].host",)


@pytest.mark.parametrize(
    ("alt", "neu"),
    [
        ([], [{"name": "neu", "host": "imap.fremd"}]),  # neues Postfach
        ([{"name": "alt", "host": "imap.a"}], []),  # Postfach entfernt
        (
            [{"name": "alt", "host": "imap.a"}],
            [{"name": "alt", "host": "imap.a"}, {"name": "neu", "host": "imap.b"}],
        ),
    ],
)
def test_neues_oder_entferntes_postfach_ist_k2(alt, neu):
    """Ein neues Element bringt ein neues Ziel mit — das ganze Element zählt."""
    assert stufe("belegkanaele", {"email": alt}, {"email": neu}, AUS).stufe == "K2"


def test_ganzer_unterabschnitt_neu_ist_k2():
    """``mandant.bank`` fehlte und kommt mit IBAN: der Teilbaum über dem K2-Feld."""
    neu = {"bank": {"iban": "DE89370400440532013000"}}
    assert stufe("mandant", {"bank": None}, neu, AUS).k2 == ("mandant.bank",)
    assert stufe("mandant", {}, neu, AUS).stufe == "K2"


# ---------------------------------------------------------------------------
# K3
# ---------------------------------------------------------------------------

LOCKERUNG = [
    # (Feld, alt, neu, lockert)
    ("zahlung.vier_augen", True, False, True),
    ("zahlung.ersteller_darf_freigeben", False, True, True),
    ("zahlung.ersteller_darf_freigeben", True, False, False),
    ("zahlung.freigeber", ["anna"], ["anna", "bert"], True),
    ("zahlung.freigeber", ["anna"], ["bert"], True),  # getauscht: bert ist neu
    ("zahlung.freigeber", ["anna"], [], True),  # leer = alle
    ("zahlung.freigeber", ["anna", "bert"], ["anna"], False),
    ("zahlung.freigeber", [], ["anna"], False),
    ("zahlung.hoechstbetrag", Decimal("1000"), Decimal("2000"), True),
    ("zahlung.hoechstbetrag", Decimal("1000"), None, True),  # entfernt
    ("zahlung.hoechstbetrag", Decimal("2000"), Decimal("1000"), False),
    ("zahlung.hoechstbetrag", None, Decimal("1000"), False),
    ("zahlung.hoechstbetrag_zahlung", Decimal("500"), Decimal("501"), True),
    ("zahlung.hoechstbetrag_zahlung", Decimal("500"), None, True),
    ("zahlung.hoechstbetrag_zahlung", Decimal("500"), Decimal("499"), False),
    ("elster.vier_augen", True, False, True),
    ("llm.auto_buchen_schwelle", 0.95, 0.9, True),
    ("llm.auto_buchen_schwelle", 0.9, 0.95, False),
    ("pruefung.abgeschaltet", [], ["op_alter"], True),
    ("pruefung.abgeschaltet", ["a"], ["b"], True),
    ("pruefung.abgeschaltet", ["op_alter"], [], False),  # leer = keine abgeschaltet
]


@pytest.mark.parametrize(("feld", "alt", "neu", "lockert"), LOCKERUNG)
def test_lockerung_ist_k3_solange_die_kontrolle_an_ist(feld, alt, neu, lockert):
    abschnitt, _, rest = feld.partition(".")
    a, n = {rest: alt}, {rest: neu}
    bewertung = stufe(abschnitt, a, n, AN)
    if lockert:
        assert bewertung.stufe == "K3", feld
        assert bewertung.k3 == (feld,)
        (kontrolle,) = bewertung.kontrollen
        assert bewertung.recht is stufen.KONTROLLEN[kontrolle]
    else:
        assert bewertung.stufe != "K3" and not bewertung.kontrollen, feld


@pytest.mark.parametrize(("feld", "alt", "neu", "lockert"), LOCKERUNG)
def test_k3_nur_solange_kontrolle_an(feld, alt, neu, lockert):
    """Ist die Kontrolle im alten Stand aus, ist dieselbe Änderung K1 bzw. K2 (je
    nachdem, ob das Feld ein K2-Feld ist)."""
    abschnitt, _, rest = feld.partition(".")
    bewertung = stufe(abschnitt, {rest: alt}, {rest: neu}, AUS)
    erwartet = "K2" if feld in stufen.K2_FELDER else "K1"
    assert bewertung.stufe == erwartet and not bewertung.k3, feld


def test_kontrolle_der_anderen_regel_zaehlt_nicht():
    """Die Schwelle hängt an ``elster.vier_augen``, nicht an ``zahlung.vier_augen``."""
    nur_zahlung = {"zahlung.vier_augen": True, "elster.vier_augen": False}
    bewertung = stufe(
        "llm",
        {"auto_buchen_schwelle": 0.95},
        {"auto_buchen_schwelle": 0.5},
        nur_zahlung,
    )
    assert bewertung.stufe == "K2"
    nur_elster = {"zahlung.vier_augen": False, "elster.vier_augen": True}
    bewertung = stufe(
        "zahlung", {"vier_augen": True}, {"vier_augen": False}, nur_elster
    )
    assert bewertung.stufe == "K1"


def test_hoechste_stufe_gewinnt():
    alt = {"vorlauf_tage": 3, "einzelbuchung": True, "vier_augen": True}
    k1 = stufe("zahlung", alt, {**alt, "vorlauf_tage": 5}, AN)
    k2 = stufe("zahlung", alt, {**alt, "vorlauf_tage": 5, "einzelbuchung": False}, AN)
    k3 = stufe(
        "zahlung",
        alt,
        {**alt, "vorlauf_tage": 5, "einzelbuchung": False, "vier_augen": False},
        AN,
    )
    assert (k1.stufe, k2.stufe, k3.stufe) == ("K1", "K2", "K3")
    assert k2.k2 == ("zahlung.einzelbuchung",)
    assert k3.k2 == ("zahlung.einzelbuchung",) and k3.k3 == ("zahlung.vier_augen",)
    # über Abschnitte hinweg: die höchste Stufe und alles, was sie begründet
    llm = stufe("llm", {"provider": "a"}, {"provider": "b"}, AN)
    zusammen = k1 | llm | k3
    assert zusammen.stufe == "K3"
    assert set(zusammen.k2) == {"zahlung.einzelbuchung", "llm.provider"}
    assert zusammen.k3 == ("zahlung.vier_augen",)
    assert zusammen.recht is Recht.ZAHLUNG_FREIGEBEN
    assert (Bewertung() | k1).stufe == "K1"


def test_zwei_kontrollen_haben_kein_eines_recht():
    zahlung = stufe("zahlung", {"vier_augen": True}, {"vier_augen": False}, AN)
    llm = stufe(
        "llm", {"auto_buchen_schwelle": 0.95}, {"auto_buchen_schwelle": 0.5}, AN
    )
    zusammen = zahlung | llm
    assert zusammen.kontrollen == {"zahlung.vier_augen", "elster.vier_augen"}
    assert zusammen.recht is None


# ---------------------------------------------------------------------------
# Rohwerte (der Lader scheitert): fail-closed
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("feld", "alt", "neu"),
    [
        ("zahlung.vier_augen", True, "vielleicht"),
        ("zahlung.vier_augen", True, FEHLT),  # Standard aus
        ("zahlung.hoechstbetrag", "1000", "viel"),
        ("zahlung.hoechstbetrag", 1000, FEHLT),  # Standard: ohne Grenze
        ("zahlung.hoechstbetrag", "1000", "1000.5"),
        ("zahlung.freigeber", ["anna"], "anna, bert"),
        ("zahlung.ersteller_darf_freigeben", FEHLT, "ja bitte"),
        ("llm.auto_buchen_schwelle", 0.99, FEHLT),  # Standard 0,95 ist niedriger
    ],
)
def test_rohwerte_unklar_ist_lockerung(feld, alt, neu):
    """Ohne gültiges Modell (der Lader scheitert) vergleicht die Stufe die
    Rohwerte: Was sich nicht deuten lässt, gilt als Lockerung; ein fehlender Wert ist
    der Standard des Modells."""
    abschnitt, _, rest = feld.partition(".")
    a = {} if alt is FEHLT else {rest: alt}
    n = {} if neu is FEHLT else {rest: neu}
    assert stufe(abschnitt, a, n, AN, typisiert=False).stufe == "K3", feld


@pytest.mark.parametrize(
    ("feld", "alt", "neu"),
    [
        ("zahlung.hoechstbetrag", "2000", 1000),
        ("zahlung.vier_augen", "false", True),
        ("zahlung.ersteller_darf_freigeben", "true", FEHLT),
        ("llm.auto_buchen_schwelle", 0.9, FEHLT),
    ],
)
def test_rohwerte_klar_verschaerft_keine_lockerung(feld, alt, neu):
    abschnitt, _, rest = feld.partition(".")
    a = {} if alt is FEHLT else {rest: alt}
    n = {} if neu is FEHLT else {rest: neu}
    assert stufe(abschnitt, a, n, AN, typisiert=False).stufe != "K3", feld


@pytest.mark.parametrize(
    ("abschnitt", "alt", "neu", "erwartet"),
    [
        ("mandant", {}, {"oss_roh": True}, ("K2", ("mandant.oss",))),
        ("mandant", {"oss": False}, {"oss_roh": True}, ("K2", ("mandant.oss",))),
        ("mandant", {"oss_roh": False}, {"oss_roh": True}, ("K2", ("mandant.oss",))),
        # stehen beide da, gilt der Alias (wie beim Lesen): keine Änderung
        ("mandant", {"oss": False}, {"oss": False, "oss_roh": True}, ("K1", ())),
        (
            "elster",
            {"voranmeldungszeitraum": "monat"},
            {"voranmeldungszeitraum_roh": "quartal"},
            ("K2", ("elster.voranmeldungszeitraum",)),
        ),
        (
            "abschluss",
            {},
            {"gewinnermittlung_roh": "bilanz"},
            ("K2", ("abschluss.gewinnermittlung",)),
        ),
    ],
)
def test_rohvergleich_kennt_den_feldnamen(abschnitt, alt, neu, erwartet):
    """Prüfung P4b sicher-4: Im Rohvergleich (der Lader scheitert) stehen die
    Schlüssel vor dem Abgleich mit den K2-Feldern unter dem Datei-Schlüssel — unter
    dem Feldnamen (``oss_roh``, ``populate_by_name``) wäre ein K2-Feld sonst K1."""
    bewertung = stufe(abschnitt, alt, neu, AUS, typisiert=False)
    assert (bewertung.stufe, bewertung.k2) == erwartet


@pytest.mark.parametrize(
    ("werte", "typisiert", "an"),
    [
        ({"vier_augen": True}, True, True),
        ({"vier_augen": False}, True, False),
        ({"vier_augen": "true"}, False, True),
        ({"vier_augen": "nein danke"}, False, True),  # unklar: an (fail-closed)
        ({}, False, False),  # Standard aus
    ],
)
def test_kontrolle_an(werte, typisiert, an):
    assert stufen.kontrolle_an("zahlung.vier_augen", werte, typisiert=typisiert) is an


@pytest.mark.parametrize(
    ("werte", "an"),
    [
        ({"oss_roh": True}, True),
        ({"oss": False, "oss_roh": True}, False),  # der Alias gewinnt
        ({"oss": True, "oss_roh": False}, True),
    ],
)
def test_kontrolle_an_liest_rohwerte_wie_das_modell(werte, an):
    """Prüfung P4b sicher-4: Eine Kontrolle mit Alias (heute keine — ``mandant.oss``
    steht hier für ein künftiges Feld) liest Rohwerte auch unter dem Feldnamen."""
    assert stufen.kontrolle_an("mandant.oss", werte, typisiert=False) is an


def test_kontrolle_ohne_feld_im_modell_ist_aus():
    """Kennt das Modell eine Kontrolle nicht (so stand ``elster.vier_augen`` bis P4c in
    ``NOCH_OHNE_FELD``), ist sie nie an — auch wenn die Datei den unbekannten
    Schlüssel schon führt."""
    for typisiert in (True, False):
        assert not stufen.kontrolle_an(
            "elster.gibt_es_nicht", {"gibt_es_nicht": True}, typisiert=typisiert
        )


@pytest.mark.parametrize(
    ("werte", "typisiert", "an"),
    [
        ({"vier_augen": True}, True, True),
        ({"vier_augen": False}, True, False),
        ({"vier_augen": "true"}, False, True),
        ({"vier_augen": "nein danke"}, False, True),  # unklar: an (fail-closed)
        ({}, False, False),  # Standard aus (A125)
    ],
)
def test_elster_vier_augen_ist_eine_kontrolle(werte, typisiert, an):
    """Seit P4c (A125, Schritt 11) kennt das Modell den Schalter — die Lockerungen an
    ihm (ausschalten, Schwelle senken, Prüfregeln abschalten) sind K3."""
    assert stufen.NOCH_OHNE_FELD == {}
    assert stufen.kontrolle_an("elster.vier_augen", werte, typisiert=typisiert) is an


# ---------------------------------------------------------------------------
# Struktur: jedes Feld gibt es im Modell
# ---------------------------------------------------------------------------


def _feldtyp(typ: Any, teil: str) -> Any:
    """Typ des Felds ``teil`` (Datei-Schlüssel) unter ``typ`` — ``None`` ohne."""
    for kandidat in (typ, *typing.get_args(typ)):
        if isinstance(kandidat, type) and issubclass(kandidat, BaseModel):
            for name, f in kandidat.model_fields.items():
                if teil in (name, f.alias):
                    return f.annotation
    return None


def _innen(typ: Any) -> Any:
    """Element- bzw. Werttyp einer Liste oder Zuordnung (Optional ausgepackt)."""
    for kandidat in (typ, *typing.get_args(typ)):
        argumente = typing.get_args(kandidat)
        if typing.get_origin(kandidat) in (list, dict) and argumente:
            return argumente[-1]
    return None


def _gibt_es(feld: str) -> bool:
    abschnitt, _, rest = feld.partition(".")
    typ: Any = modell(abschnitt)
    for teil in rest.split("."):
        if typ is None:
            return False
        if teil == "*":
            typ = _innen(typ)
            continue
        liste = teil.endswith("[]")
        typ = _feldtyp(typ, teil.removesuffix("[]"))
        if liste:
            typ = _innen(typ)
            if teil == "connectoren[]":  # die Felder prüft der Typ des Connectors
                typ = aufloesen(MODELL["belegkanaele.connectoren[json]"])
    return typ is not None


def test_jedes_feld_gibt_es_im_modell():
    felder = set(stufen.K2_FELDER) | {r.feld for r in stufen.LOCKERUNGEN}
    felder |= set(stufen.KONTROLLEN) | set(stufen.NUR_MIT_ZWEITER_PERSON)
    fehlend = {f for f in felder if not _gibt_es(f)}
    assert fehlend == set(stufen.NOCH_OHNE_FELD)
    assert all(grund.strip() for grund in stufen.NOCH_OHNE_FELD.values())
