"""Fristenliste mit Stand (Baustein 10c P2, D6, D6a, D6b; A120, AK11, AK64).

``heute`` ist fest; die Periodenwerte kommen über ``Fristwerte`` (je Jahr), die
Geschichte aus Freigaben und Protokoll der Datenbank.
"""

from datetime import date
from decimal import Decimal

import pytest

from accounti.db import init_db, session_factory
from accounti.models.elster import Meldeart, Modus
from accounti.steuer.fristen import faellige_fristen, fristenkalender
from accounti.steuer.fristenliste import (
    Fristwerte,
    Meldestand,
    Stufe,
    bereite_meldungen,
    freigegebene_meldungen,
    fristenliste,
    fristwerte,
    jahre_im_fenster,
    offene_fristen,
)
from tests.meldestand_hilfe import frei, gemeldet

JAHRE = range(2024, 2031)


@pytest.fixture
def s(tmp_path):
    engine, make_session = session_factory(
        f"sqlite:///{(tmp_path / 'fristen.db').as_posix()}"
    )
    init_db(engine)
    with make_session() as session:
        yield session
    engine.dispose()


def werte(
    vz="monat",
    dauerfrist=False,
    *,
    zm=None,
    oss=frozenset(),
    vier_augen=False,
    bundesland=None,
) -> Fristwerte:
    """Gleiche Werte für alle Jahre — oder je Jahr als Mapping."""

    def je_jahr(wert):
        return dict(wert) if isinstance(wert, dict) else dict.fromkeys(JAHRE, wert)

    return Fristwerte(
        voranmeldungszeitraum=je_jahr(vz),
        dauerfrist=je_jahr(dauerfrist),
        oss_quartale=je_jahr(frozenset(oss)),
        zm=zm,
        bundesland=bundesland,
        vier_augen=vier_augen,
    )


def ustva(liste):
    return {e.frist.zeitraum: e for e in liste if e.frist.art == "UStVA"}


def art_zeitraum(liste):
    return [(e.frist.art, e.frist.zeitraum) for e in liste]


def test_fenster_zwoelf_monate_ueber_die_jahresgrenze(s):
    heute = date(2026, 12, 1)
    liste = fristenliste(s, heute, werte())
    zeitraeume = [z for a, z in art_zeitraum(liste) if a == "UStVA"]
    assert zeitraeume == [f"2026-{m}" for m in ("11", "12")] + [
        f"2027-{m:02d}" for m in range(1, 11)
    ]
    assert all(heute <= e.frist.faellig_am < date(2027, 12, 1) for e in liste)
    assert jahre_im_fenster(heute, 12) == range(2025, 2028)
    kurz = fristenliste(s, heute, werte(), monate=2)
    assert [e.frist.zeitraum for e in kurz] == ["2026-11", "2026-12"]


def test_fenster_obergrenze_offen(s):
    """D6 (Prüfung A, F6): künftig heißt ``heute ≤ faellig_am < heute + 12 Monate`` —
    eine Frist genau zwölf Monate nach heute fehlt; ohne und mit Meldeweg, ZM ebenso."""
    heute = date(2026, 12, 10)
    ohne = ustva(fristenliste(s, heute, werte()))
    assert "2027-10" in ohne and "2027-11" not in ohne  # fällig 10.12.2027
    frei(s, "2026-10", "anna")
    mit = ustva(fristenliste(s, heute, werte()))
    assert mit["2027-10"].meldeweg
    assert "2027-11" not in mit
    zm = [
        e.frist.zeitraum
        for e in fristenliste(s, date(2026, 11, 25), werte(zm="monat"))
        if e.frist.art == "ZM"
    ]
    assert zm[0] == "2026-10"  # heute fällig
    assert "2027-09" in zm and "2027-10" not in zm  # fällig 25.11.2027


def test_ak64_dauerfrist_2026_und_quartal_2027(s):
    """AK64: Dezember 2026 mit Dauerfrist am 10.02.2027 (Mittwoch); das 1. Quartal
    2027 ohne Dauerfrist endet gesetzlich am 10.04.2027, einem Samstag — fällig am
    12.04.2027 (F6)."""
    w = werte(
        {j: "monat" if j <= 2026 else "quartal" for j in JAHRE},
        {j: j <= 2026 for j in JAHRE},
    )
    eintraege = ustva(fristenliste(s, date(2027, 1, 15), w))
    assert eintraege["2026-12"].frist.faellig_am == date(2027, 2, 10)
    q1 = eintraege["2027-Q1"].frist
    assert (q1.gesetzlich, q1.faellig_am) == (date(2027, 4, 10), date(2027, 4, 12))
    assert "2027-01" not in eintraege


def test_dauerfrist_traegt_fort_quartal(s, tmp_path):
    """F6, B23: Periodenwerte tragen fort — mit nur ``{2026: true}`` gilt die
    Dauerfrist auch 2027, Q1/2027 ist am 10.05.2027 fällig (Montag)."""
    datei = tmp_path / "accounti.yaml"
    datei.write_text(
        "elster:\n"
        "  voranmeldungszeitraum: {2026: monat, 2027: quartal}\n"
        "  dauerfristverlaengerung: {2026: true}\n",
        encoding="utf-8",
    )
    heute = date(2027, 1, 15)
    w = fristwerte(datei, jahre_im_fenster(heute, 12))
    assert w.dauerfrist[2027] is True and w.voranmeldungszeitraum[2027] == "quartal"
    eintraege = ustva(fristenliste(s, heute, w))
    assert eintraege["2027-Q1"].frist.faellig_am == date(2027, 5, 10)
    assert eintraege["2026-12"].frist.faellig_am == date(2027, 2, 10)


def test_fristwerte_ueberschreiben_alle_jahre(tmp_path):
    """Überschreibungen der CLI gelten für alle Jahre des Fensters (F23); ohne
    ``zm_zeitraum`` keine ZM; ``mandant.oss`` je Quartal."""
    datei = tmp_path / "accounti.yaml"
    datei.write_text(
        "mandant:\n  name: X\n  oss: {2026-Q1: false, 2026-Q3: true}\n"
        "elster:\n  voranmeldungszeitraum: {2026: monat, 2027: quartal}\n"
        "  bundesland: by\n  zm_zeitraum: quartal\n",
        encoding="utf-8",
    )
    w = fristwerte(datei, [2026, 2027])
    assert w.voranmeldungszeitraum == {2026: "monat", 2027: "quartal"}
    assert w.oss_quartale == {2026: frozenset({3, 4}), 2027: frozenset({1, 2, 3, 4})}
    assert (w.zm, w.bundesland, w.vier_augen) == ("quartal", "BY", False)
    w = fristwerte(
        datei,
        [2026, 2027],
        zm="monat",
        voranmeldungszeitraum="quartal",
        dauerfrist=True,
        oss=False,
        bundesland="nw",
    )
    assert w.voranmeldungszeitraum == {2026: "quartal", 2027: "quartal"}
    assert w.dauerfrist == {2026: True, 2027: True}
    assert w.oss_quartale == {2026: frozenset(), 2027: frozenset()}
    assert (w.zm, w.bundesland) == ("monat", "NW")
    assert fristwerte(datei, [2026], oss=True).oss_quartale == {
        2026: frozenset({1, 2, 3, 4})
    }
    with pytest.raises(ValueError, match="ZM"):
        fristwerte(datei, [2026], zm="woche")
    with pytest.raises(ValueError, match="Bundesland"):
        fristwerte(datei, [2026], bundesland="XX")


@pytest.mark.parametrize(
    "festlegung",
    ["einstellungen:\n  quelle: datei\n", "einstellungen:\n  festgelegt: [elster]\n"],
)
def test_fristwerte_wirksamer_schalter(tmp_path, s, festlegung):
    """T1, F4 (Prüfung A, F1): ``vier_augen`` ist der wirksame Schalter — die Datei legt
    ``elster`` fest und sagt aus, die jüngste Datenbank-Version sagt an. Eine Freigabe
    ohne Vermerk zählt dann nicht: „vorbereitet“, nicht „freigegeben“."""
    from accounti.einstellungen.leser import Schnappschuss, Zeile, mit_schnappschuss

    datei = tmp_path / "accounti.yaml"
    datei.write_text("elster:\n  vier_augen: false\n" + festlegung, encoding="utf-8")
    assert fristwerte(datei, [2026]).vier_augen is False
    zeile = Zeile("elster", 1, "h", {"vier_augen": True}, None, "chef", None)
    heute = date(2026, 11, 20)
    with mit_schnappschuss(Schnappschuss(versionen={"elster": zeile})):
        w = fristwerte(datei, jahre_im_fenster(heute, 12))
    assert w.vier_augen is True
    frei(s, "2026-10", "anna")
    eintrag = ustva(fristenliste(s, heute, w))["2026-10"]
    assert eintrag.stand is Meldestand.VORBEREITET
    assert eintrag in bereite_meldungen([eintrag])


def test_fehlendes_jahr_ist_ein_fehler(s):
    w = Fristwerte(
        {2026: "monat"}, {2026: False}, {2026: frozenset()}, None, None, False
    )
    with pytest.raises(ValueError, match="2025"):
        fristenliste(s, date(2026, 6, 1), w)


def test_ak11_naechste_ustva_mit_periodenwert(s):
    """AK11/D6a: am 01.12.2026 (Quartal, Dauerfrist, ZM monatlich, OSS) erst die ZM
    10/2026 (überfällig seit 25.11.), ZM 11/2026 am 28.12. (25./26.12. Feiertage,
    27.12. Sonntag), ZM 12/2026 am 25.01., OSS Q4 am 31.01.2027, dann die USt-VA Q4
    am 10.02.2027 — dasselbe Datum wie ``fristenkalender``."""
    heute = date(2026, 12, 1)
    liste = fristenliste(s, heute, werte("quartal", True, zm="monat", oss={1, 2, 3, 4}))
    assert art_zeitraum(liste)[:5] == [
        ("ZM", "2026-10"),
        ("ZM", "2026-11"),
        ("ZM", "2026-12"),
        ("OSS", "2026-Q4"),
        ("UStVA", "2026-Q4"),
    ]
    naechste = next(e for e in liste if e.frist.art == "UStVA")
    (kalender,) = [
        f
        for f in fristenkalender(2026, voranmeldungszeitraum="quartal", dauerfrist=True)
        if f.art == "UStVA" and f.zeitraum == "2026-Q4"
    ]
    assert naechste.frist == kalender
    assert naechste.frist.faellig_am == date(2027, 2, 10)
    assert liste[1].frist.faellig_am == date(2026, 12, 28)


def test_ueberfaellig_ab_erster_meldung(s):
    """D6: Überfällig erst ab dem ersten Zeitraum mit Freigabe oder echter Übermittlung;
    Fristen davor stehen nicht in der Liste."""
    frei(s, "2026-08", "anna")
    heute = date(2026, 11, 20)
    eintraege = ustva(fristenliste(s, heute, werte()))
    assert "2026-07" not in eintraege
    ueberfaellig = [z for z, e in eintraege.items() if e.stufe is Stufe.UEBERFAELLIG]
    assert ueberfaellig == ["2026-08", "2026-09", "2026-10"]
    assert eintraege["2026-08"].stand is Meldestand.FREIGEGEBEN
    assert eintraege["2026-09"].stand is Meldestand.VORBEREITET
    assert eintraege["2026-09"].frist.faellig_am == date(2026, 10, 12)
    assert eintraege["2026-09"].resttage == -39
    assert all(e.meldeweg for e in eintraege.values())


def test_fenster_beginnt_bei_untergrenze(s):
    """F14: Mit der Untergrenze erscheinen auch ältere überfällige Zeiträume."""
    frei(s, "2025-11", "anna")
    heute = date(2027, 3, 15)
    assert jahre_im_fenster(heute, 12, {Meldeart.USTVA: _geschichte(s)}) == range(
        2025, 2029
    )
    eintraege = ustva(fristenliste(s, heute, werte()))
    assert eintraege["2025-12"].stufe is Stufe.UEBERFAELLIG
    assert eintraege["2025-12"].stand is Meldestand.VORBEREITET
    assert eintraege["2025-11"].stand is Meldestand.FREIGEGEBEN
    assert "2025-10" not in eintraege


def test_vor_der_untergrenze_neutral_auch_kuenftig(s):
    """D6, D6b (Prüfung A, F2): Ein Zeitraum vor der Untergrenze hat keinen Stand über
    accounti — auch wenn seine Frist noch läuft (Dauerfrist). Er steht neutral da wie
    ohne Meldeweg: nicht „vorbereitet“, nicht „wartet auf Freigabe“, nicht offen; nach
    der Frist fehlt er wie jede Frist vor der Untergrenze."""
    frei(s, "2026-10", "anna")  # erste Freigabe: Oktober, Untergrenze 2026-10
    w = werte(dauerfrist=True)
    liste = fristenliste(s, date(2026, 11, 5), w)
    september = ustva(liste)["2026-09"]  # fällig 10.11.2026
    assert september.stand is Meldestand.OFFEN
    assert september.stufe is Stufe.UEBRIG
    assert (september.meldeweg, september.ziel) == (False, None)
    assert september.erste_person is None and september.zahllast is None
    assert september not in bereite_meldungen(liste)
    assert september not in offene_fristen(liste)
    oktober = ustva(liste)["2026-10"]  # ab der Untergrenze wie bisher
    assert oktober.meldeweg and oktober.stand is Meldestand.FREIGEGEBEN
    assert art_zeitraum(bereite_meldungen(liste)) == []
    assert art_zeitraum(offene_fristen(liste)) == [("UStVA", "2026-10")]
    nachher = ustva(fristenliste(s, date(2026, 11, 11), w))
    assert "2026-09" not in nachher


def _geschichte(s):
    from accounti.elster.meldestand import lade_geschichte

    return lade_geschichte(s, Meldeart.USTVA)


def test_ohne_meldeweg_neutral(s):
    """D6b, F3: Ohne Freigabe und echte Übermittlung nur künftige Fristen, Stand
    ``OFFEN``, ohne Stufe; nichts bereit, nichts offen."""
    heute = date(2026, 12, 5)
    liste = fristenliste(s, heute, werte())
    assert liste and all(e.frist.faellig_am >= heute for e in liste)
    assert {e.stand for e in liste} == {Meldestand.OFFEN}
    assert {e.stufe for e in liste} == {Stufe.UEBRIG}
    assert not any(e.meldeweg for e in liste)
    assert liste[0].frist.zeitraum == "2026-11"  # fällig am 10.12., in 5 Tagen
    assert liste[0].ziel is None
    assert bereite_meldungen(liste) == []
    assert offene_fristen(liste) == []


def test_pruef_und_testfall_machen_keinen_meldeweg(s):
    gemeldet(s, "2026-09", modus=Modus.PRUEFUNG)
    gemeldet(s, "2026-10", modus=Modus.TESTFALL)
    eintraege = ustva(fristenliste(s, date(2026, 11, 20), werte()))
    assert "2026-09" not in eintraege and "2026-10" not in eintraege
    assert not any(e.meldeweg for e in eintraege.values())


def test_schalter_an_alte_freigabe_ohne_vermerk_vorbereitet(s):
    """T1: Die Fristenliste reicht den wirksamen Schalter aus ``Fristwerte`` durch."""
    frei(s, "2026-10", "anna")
    heute = date(2026, 11, 20)
    an = ustva(fristenliste(s, heute, werte(vier_augen=True)))
    aus = ustva(fristenliste(s, heute, werte(vier_augen=False)))
    assert an["2026-10"].stand is Meldestand.VORBEREITET
    assert aus["2026-10"].stand is Meldestand.FREIGEGEBEN


def test_stand_offen_waehrend_des_zeitraums(s):
    frei(s, "2026-10", "anna")
    eintraege = ustva(fristenliste(s, date(2026, 11, 20), werte()))
    assert eintraege["2026-11"].stand is Meldestand.OFFEN
    assert eintraege["2026-12"].stand is Meldestand.OFFEN
    assert eintraege["2026-11"].ziel is None


def _vier_stufen(s):
    """Monatlich mit Dauerfrist, Vier-Augen-Prinzip, heute 05.11.2026."""
    frei(s, "2026-06", "anna", vermerk=True)
    juni = frei(s, "2026-06", "bert", 1, vermerk=True)
    gemeldet(s, "2026-06", juni)  # Untergrenze 2026-06, übermittelt
    frei(s, "2026-08", "anna", 2, vermerk=True)
    frei(s, "2026-09", "anna", 3, vermerk=True)
    frei(s, "2026-09", "bert", 4, vermerk=True)
    frei(s, "2026-10", "anna", 5, vermerk=True)
    zweite = frei(s, "2026-10", "bert", 6, vermerk=True)
    gemeldet(s, "2026-10", zweite, 40)
    return fristenliste(s, date(2026, 11, 5), werte(dauerfrist=True, vier_augen=True))


def test_stand_aus_meldestand(s):
    """vorbereitet, 1 von 2, freigegeben, übermittelt — und bereit sind nur
    vorbereitet und 1 von 2 (D5; freigegebene zählen nicht)."""
    liste = _vier_stufen(s)
    eintraege = ustva(liste)
    assert {z: e.stand for z, e in eintraege.items() if z < "2026-12"} == {
        "2026-07": Meldestand.VORBEREITET,
        "2026-08": Meldestand.EINE_VON_ZWEI,
        "2026-09": Meldestand.FREIGEGEBEN,
        "2026-10": Meldestand.UEBERMITTELT,
        "2026-11": Meldestand.OFFEN,
    }
    assert eintraege["2026-08"].erste_person == "anna"
    assert eintraege["2026-09"].erste_person is None
    assert eintraege["2026-09"].zahllast == Decimal("1200.00")
    assert eintraege["2026-09"].freigabe_am is not None
    assert eintraege["2026-07"].zahllast is None
    assert eintraege["2026-09"].stufe is Stufe.BALD  # fällig 10.11.
    assert eintraege["2026-10"].stufe is Stufe.UEBRIG
    assert eintraege["2026-07"].stufe is Stufe.UEBERFAELLIG
    assert "2026-06" not in eintraege  # übermittelt und abgelaufen
    bereit = [(e.frist.zeitraum, e.stand) for e in bereite_meldungen(liste)]
    assert bereit == [
        ("2026-07", Meldestand.VORBEREITET),
        ("2026-08", Meldestand.EINE_VON_ZWEI),
    ]


def test_sondervorauszahlung_mit_dauerfrist_protokoll(s):
    """Zeitraum der Sondervorauszahlung ist das Jahr; mit Meldeweg (Dauerfrist im
    Protokoll) ist sie ab dem 1. Januar vorbereitet und bereit (D5)."""
    gemeldet(s, "2026", art=Meldeart.DAUERFRIST)
    w = werte(dauerfrist=True)
    vorher = [
        e for e in fristenliste(s, date(2026, 12, 20), w) if e.frist.art != "UStVA"
    ]
    assert [(e.frist.zeitraum, e.stand) for e in vorher] == [("2027", Meldestand.OFFEN)]
    liste = fristenliste(s, date(2027, 1, 20), w)
    (svz,) = [e for e in liste if e.frist.art == "Sondervorauszahlung"]
    assert (svz.frist.zeitraum, svz.frist.faellig_am) == ("2027", date(2027, 2, 10))
    assert svz.stand is Meldestand.VORBEREITET and svz.meldeweg
    assert svz.ziel == "/freigaben#dauerfrist-2027"
    # gleiches Datum aus zwei Kalenderjahren: nach ``(faellig_am, art)`` (F6)
    assert [
        (e.frist.art, e.frist.zeitraum)
        for e in liste
        if e.frist.faellig_am == date(2027, 2, 10)
    ] == [("Sondervorauszahlung", "2027"), ("UStVA", "2026-12")]
    assert svz in bereite_meldungen(liste)
    frei(s, "2027", "anna", art=Meldeart.DAUERFRIST)
    (svz,) = [
        e
        for e in fristenliste(s, date(2027, 1, 20), w)
        if e.frist.art == "Sondervorauszahlung"
    ]
    assert svz.stand is Meldestand.FREIGEGEBEN


def test_zm_nur_mit_zm_zeitraum_und_im_portal(s):
    assert not [
        e for e in fristenliste(s, date(2026, 11, 20), werte()) if e.frist.art == "ZM"
    ]
    w = werte(zm="quartal")
    laeuft = [e for e in fristenliste(s, date(2026, 11, 20), w) if e.frist.art == "ZM"]
    assert laeuft[0].frist.zeitraum == "2026-Q4"
    assert laeuft[0].stand is Meldestand.OFFEN
    nachher = [e for e in fristenliste(s, date(2027, 1, 10), w) if e.frist.art == "ZM"]
    assert nachher[0].frist.zeitraum == "2026-Q4"
    assert nachher[0].stand is Meldestand.IM_PORTAL
    assert nachher[0].stufe is Stufe.UEBRIG  # fällig 25.01.2027
    assert not nachher[0].meldeweg and nachher[0].ziel is None


@pytest.mark.parametrize(
    ("art", "zeitraum", "heute", "drin"),
    [
        ("ZM", "2026-10", date(2026, 12, 2), True),  # fällig 25.11., 7 Tage
        ("ZM", "2026-10", date(2026, 12, 3), False),
        ("OSS", "2026-Q3", date(2026, 11, 7), True),  # fällig 31.10.
        ("OSS", "2026-Q3", date(2026, 11, 8), False),
    ],
)
def test_zm_und_oss_ueberfaellig_nur_sieben_tage(s, art, zeitraum, heute, drin):
    liste = fristenliste(s, heute, werte(zm="monat", oss={1, 2, 3, 4}))
    treffer = [e for e in liste if (e.frist.art, e.frist.zeitraum) == (art, zeitraum)]
    assert bool(treffer) is drin
    if drin:
        (e,) = treffer
        assert e.stufe is Stufe.UEBERFAELLIG and e.stand is Meldestand.IM_PORTAL
        assert e.resttage == -7
        assert e in offene_fristen(liste)


def test_oss_je_quartal_nach_periodenwert(s):
    w = werte(oss=frozenset())
    w = Fristwerte(
        w.voranmeldungszeitraum,
        w.dauerfrist,
        {**w.oss_quartale, 2026: frozenset({3, 4}), 2027: frozenset({1})},
        None,
        None,
        False,
    )
    oss = [e for e in fristenliste(s, date(2026, 6, 1), w) if e.frist.art == "OSS"]
    assert [(e.frist.zeitraum, e.frist.faellig_am) for e in oss] == [
        ("2026-Q3", date(2026, 10, 31)),
        ("2026-Q4", date(2027, 1, 31)),
        ("2027-Q1", date(2027, 4, 30)),
    ]


def test_sortierung_ueberfaellige_zuerst_dann_datum_und_art(s):
    """Überfällige zuerst, dann ``(faellig_am, art)`` — eine abgelaufene, übermittelte
    Frist mit laufender Berichtigung steht nach den überfälligen (W3)."""
    genutzt = frei(s, "2026-08", "anna")
    gemeldet(s, "2026-08", genutzt, 30)
    frei(s, "2026-08", "anna", 60, zahllast="1300.00")  # Berichtigung
    frei(s, "2026-09", "anna")
    liste = fristenliste(s, date(2026, 11, 20), werte(zm="monat"))
    assert art_zeitraum(liste)[:5] == [
        ("UStVA", "2026-09"),  # überfällig seit 12.10.
        ("UStVA", "2026-10"),  # überfällig seit 10.11.
        ("UStVA", "2026-08"),  # übermittelt 10.09., Berichtigung freigegeben
        ("ZM", "2026-10"),  # 25.11.
        ("UStVA", "2026-11"),  # 10.12.
    ]
    berichtigung = liste[2]
    assert berichtigung.stand is Meldestand.UEBERMITTELT
    assert berichtigung.berichtigung is Meldestand.FREIGEGEBEN
    assert berichtigung.stufe is Stufe.UEBRIG
    assert berichtigung.ziel == "/freigaben#ustva-2026-08"
    rest = liste[2:]
    assert [(e.frist.faellig_am, e.frist.art) for e in rest] == sorted(
        (e.frist.faellig_am, e.frist.art) for e in rest
    )


@pytest.mark.parametrize(
    ("heute", "stufe"),
    [
        (date(2026, 12, 2), Stufe.UEBRIG),  # 8 Tage
        (date(2026, 12, 3), Stufe.BALD),  # 7 Tage
        (date(2026, 12, 9), Stufe.BALD),
        (date(2026, 12, 10), Stufe.HEUTE),
        (date(2026, 12, 11), Stufe.UEBERFAELLIG),
    ],
)
def test_bald_ueber_faellige_fristen(s, heute, stufe):
    """Stufe ``BALD`` über ``faellige_fristen(…, vorlauf_tage=7)`` (A120)."""
    frei(s, "2026-10", "anna")
    eintraege = ustva(fristenliste(s, heute, werte()))
    e = eintraege["2026-11"]  # fällig 10.12.2026
    assert e.stufe is stufe
    bald = faellige_fristen([e.frist], heute, vorlauf_tage=7)
    assert (stufe in (Stufe.BALD, Stufe.HEUTE)) is bool(bald)


def test_ziel_nur_bei_vorbereitet_eine_von_zwei_freigegeben(s):
    liste = _vier_stufen(s)
    eintraege = ustva(liste)
    assert {z: e.ziel for z, e in eintraege.items() if z < "2027"} == {
        "2026-07": "/freigaben#ustva-2026-07",
        "2026-08": "/freigaben#ustva-2026-08",
        "2026-09": "/freigaben#ustva-2026-09",
        "2026-10": None,  # übermittelt
        "2026-11": None,  # läuft
        "2026-12": None,
    }
    assert all(e.ziel is None for e in liste if e.frist.art != "UStVA")


def test_offene_fristen_d6a(s):
    """F1: offen ist, was nicht übermittelt ist und Stufe ≤ BALD hat oder (mit
    Meldeweg) vorbereitet, 1 von 2 oder freigegeben ist — dazu eine laufende
    Berichtigung; ZM und OSS nur in der 7-Tage-Spanne."""
    _vier_stufen(s)
    frei(s, "2026-05", "anna", 7, vermerk=True)
    genutzt = frei(s, "2026-05", "bert", 8, vermerk=True)
    gemeldet(s, "2026-05", genutzt, 50)
    frei(s, "2026-05", "anna", 90, vermerk=True, zahllast="99.00")
    w = werte(dauerfrist=True, vier_augen=True, zm="monat")
    liste = fristenliste(s, date(2026, 11, 5), w)
    offen = art_zeitraum(offene_fristen(liste))
    assert offen == [
        ("UStVA", "2026-07"),  # überfällig, vorbereitet
        ("UStVA", "2026-08"),  # überfällig, 1 von 2
        ("UStVA", "2026-05"),  # übermittelt, Berichtigung 1 von 2
        ("UStVA", "2026-09"),  # freigegeben, in 5 Tagen
    ]
    assert ("ZM", "2026-10") not in offen  # fällig 25.11., nicht bald
    # D5, D14, A125 (Prüfung A, F3): die Berichtigung „1 von 2“ wartet auf Freigabe,
    # mit dem Namen der ersten Person
    bereit = bereite_meldungen(liste)
    assert art_zeitraum(bereit) == [
        ("UStVA", "2026-07"),
        ("UStVA", "2026-08"),
        ("UStVA", "2026-05"),
    ]
    mai = bereit[2]
    assert (mai.stand, mai.berichtigung, mai.erste_person) == (
        Meldestand.UEBERMITTELT,
        Meldestand.EINE_VON_ZWEI,
        "anna",
    )
    nah = fristenliste(s, date(2026, 11, 20), w)
    assert ("ZM", "2026-10") in art_zeitraum(offene_fristen(nah))
    assert ("UStVA", "2026-11") not in art_zeitraum(offene_fristen(nah))  # läuft


def test_freigegebene_meldungen_fuer_freigaben_seite(s):
    """D22: freigegeben, noch nicht übermittelt — auch als Berichtigung."""
    liste = _vier_stufen(s)
    assert [e.frist.zeitraum for e in freigegebene_meldungen(liste)] == ["2026-09"]
    frei(s, "2026-05", "anna", 7, vermerk=True)
    genutzt = frei(s, "2026-05", "bert", 8, vermerk=True)
    gemeldet(s, "2026-05", genutzt, 50)
    frei(s, "2026-05", "anna", 90, vermerk=True, zahllast="99.00")
    frei(s, "2026-05", "bert", 91, vermerk=True, zahllast="99.00")
    w = werte(dauerfrist=True, vier_augen=True)
    liste = fristenliste(s, date(2026, 11, 5), w)
    freigegeben = freigegebene_meldungen(liste)
    assert [e.frist.zeitraum for e in freigegeben] == ["2026-05", "2026-09"]
    assert freigegeben[0].zahllast == Decimal("99.00")
    assert all(e not in bereite_meldungen(liste) for e in freigegeben)
