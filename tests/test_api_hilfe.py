"""Hilfe je Bereich (Spec 10c A8, AK47, AK57; Plan P1, Schritt 10)."""

from __future__ import annotations

import html
import re
from pathlib import Path

import pytest
from sqlalchemy.exc import OperationalError

from accounti.api import seiten
from accounti.api.registry import Bereich, Navigationspunkt, navigation, routermodule
from accounti.i18n import N_
from accounti.models.auth import Recht, Rolle
from tests.api_hilfe import webwelt
from tests.auth_hilfe import billige_hashes

HX = {"HX-Request": "true"}
SPEC = (
    Path(__file__).resolve().parents[1]
    / "docs/specs/2026-10-26-oberflaeche-einrichtung.md"
)


@pytest.fixture(autouse=True)
def _billig(monkeypatch):
    billige_hashes(monkeypatch)


@pytest.fixture
def welt(tmp_path):
    w = webwelt(tmp_path)
    w.person("jan", Rolle.BUCHHALTER)
    return w


def _text(seite: str) -> str:
    inhalt = seite[seite.index('<main id="inhalt"') : seite.index("</main>")]
    return html.unescape(re.sub(r"<[^>]+>", " ", inhalt))


def test_jeder_bereich_hat_eine_hilfeseite(welt):
    from accounti.api.hilfe_inhalt import HILFE, Hilfethema

    bereiche = {p.bereich for p in navigation(routermodule(seiten))}
    # umgestellt (Plan P2, Schritt 9): Steuern und Aufgaben sind Bereiche mit Seite
    assert bereiche == {
        Bereich.UEBERSICHT,
        Bereich.PRUEFEN,
        Bereich.STEUERN,
        Bereich.FREIGABEN,
        Bereich.AUFGABEN,
    }
    client = welt.client()
    for bereich in bereiche:
        assert Hilfethema(bereich.value) in HILFE, bereich
        r = client.get(f"/hilfe/{bereich.value}")
        assert r.status_code == 200, bereich
        assert r.text.count("<h1") == 1
    for thema in ("anmeldung", "konto"):
        assert client.get(f"/hilfe/{thema}").status_code == 200, thema


def test_fehlende_hilfe_wird_gemeldet():
    from accounti.api.hilfe_inhalt import fehlende_hilfe

    stubs = [
        Navigationspunkt(N_("Belege"), "/belege", Bereich.BELEGE, "file-text"),
        # umgestellt (Plan P2, Schritt 9): Steuern hat jetzt Seite und Hilfe
        Navigationspunkt(N_("Bank & Zahlungen"), "/bank", Bereich.BANK, "landmark"),
        Navigationspunkt(
            N_("Auswertungen"), "/a", Bereich.AUSWERTUNGEN, "chart-column"
        ),
        Navigationspunkt(
            N_("Einstellungen"),
            "/e",
            Bereich.EINSTELLUNGEN,
            "settings",
            Recht.VERWALTEN,
        ),
    ]
    punkte = [*navigation(routermodule(seiten)), *stubs]
    assert fehlende_hilfe(punkte) == [
        Bereich.BELEGE,
        Bereich.BANK,
        Bereich.AUSWERTUNGEN,
        Bereich.EINSTELLUNGEN,
    ]
    assert fehlende_hilfe(navigation(routermodule(seiten))) == []


def test_ohne_anmeldung_ohne_daten_der_gesellschaft(welt):
    client = welt.client()
    for pfad in ("/hilfe", "/hilfe/pruefen", "/hilfe/anmeldung", "/hilfe/freigaben"):
        r = client.get(pfad)
        assert r.status_code == 200, pfad
        assert '<body class="schlicht"' in r.text, pfad
        assert 'class="seitenleiste"' not in r.text
        assert "Alpha Papier" not in r.text and "Beta Rahmen" not in r.text
        assert "A-RE-1" not in r.text


def test_angemeldet_mit_geruest(welt):
    r = welt.angemeldet("jan").get("/hilfe/pruefen")
    assert r.status_code == 200
    assert '<nav class="seitenleiste"' in r.text and 'data-gesellschaft="a"' in r.text
    assert "<title>Hilfe: Prüfen · Alpha Papier GmbH · accounti</title>" in r.text
    assert '<a class="kopf-hilfe" href="/hilfe">' in r.text  # Hilfe kein Bereich


def test_keine_links_auf_fremde_hosts(welt):
    from accounti.api.hilfe_inhalt import HILFE

    client = welt.angemeldet("jan")
    for pfad in ["/hilfe", *(f"/hilfe/{t.value}" for t in HILFE)]:
        seite = client.get(pfad).text
        for ziel in re.findall(r'(?:href|src|action)="([^"]*)"', seite):
            assert ziel.startswith(("/", "#")) and not ziel.startswith("//"), (
                pfad,
                ziel,
            )


def _anhang_b() -> list[str]:
    text = SPEC.read_text(encoding="utf-8")
    teil = text[text.index("## Anhang B") : text.index("## Anhang C")]
    zeilen = [z for z in teil.splitlines() if z.startswith("| ")][1:]
    return [z.split("|")[1].strip() for z in zeilen]


def test_begriffe_aus_anhang_b(welt):
    """AK57: jeder Begriff aus Anhang B steht auf /hilfe — klare Sprache, Fachbegriff,
    Erklärung, in beiden Sprachen."""
    from accounti.api.hilfe_inhalt import BEGRIFFE

    zeilen = _anhang_b()
    assert len(zeilen) == 17
    # „%“ steht in den msgids als „%%“ (Newstyle-gettext formatiert)
    assert [b.fach.replace("%%", "%") for b in BEGRIFFE] == zeilen
    client = welt.client()
    seite = _text(client.get("/hilfe").text)
    englisch = _text(client.get("/hilfe", headers={"Accept-Language": "en"}).text)
    for b in BEGRIFFE:
        for teil in (b.klar, b.fach, b.erklaerung):
            text = " ".join(teil.replace("%%", "%").split())
            assert text in " ".join(seite.split()), teil
    assert "Looks right – approve" in englisch and "Passt – freigeben" not in englisch


def test_tasten_aus_einer_quelle(welt):
    from accounti.api.hilfe_inhalt import HILFE, TASTEN_PRUEFEN, Hilfethema

    assert HILFE[Hilfethema.PRUEFEN].tasten == TASTEN_PRUEFEN
    seite = welt.client().get("/hilfe/pruefen").text
    for taste, text in TASTEN_PRUEFEN:
        assert f"<kbd>{taste}</kbd>" in seite and text in html.unescape(seite), taste


def test_unbekanntes_thema_404(welt):
    client = welt.client()
    for pfad in ("/hilfe/xyz", "/hilfe/belege", "/hilfe/EINSTELLUNGEN", "/hilfe/%00"):
        assert client.get(pfad).status_code == 404, pfad
    assert welt.angemeldet("jan").get("/hilfe/belege").status_code == 404


def test_abschnitt_zahlungslauf(welt):
    seite = welt.client().get("/hilfe/freigaben").text
    abschnitt = re.search(r'<section id="zahlungslauf".*?</section>', seite, re.S)
    assert abschnitt and "accounti zahlung vorschlag" in abschnitt.group(0)


def test_hilfe_fragment_mit_hx_request(welt):
    client = welt.angemeldet("jan")
    for pfad in ("/hilfe", "/hilfe/pruefen"):
        teil = client.get(pfad, headers=HX)
        assert teil.status_code == 200 and "<html" not in teil.text, pfad
        assert "<h1>" in teil.text
        assert "<html" in client.get(pfad).text


def test_hilfe_bei_gesperrter_systemdatenbank_schlicht(welt, monkeypatch, caplog):
    from accounti.api import sitzung

    client = welt.angemeldet("jan")

    def gesperrt(*_a, **_k):  # noqa: ANN002, ANN003, ANN202
        raise OperationalError(
            "UPDATE auth_sitzungen …", {}, Exception("database is locked")
        )

    monkeypatch.setattr(sitzung, "_lade", gesperrt)
    r = client.get("/hilfe/pruefen")
    assert r.status_code == 200 and '<body class="schlicht"' in r.text
    assert "OperationalError" in caplog.text
    assert "database is locked" not in caplog.text and "UPDATE" not in caplog.text


def test_hilfe_link_im_kopf_je_bereich(welt):
    client = welt.angemeldet("jan")
    for pfad, ziel in (
        ("/", "/hilfe/uebersicht"),
        ("/pruefen", "/hilfe/pruefen"),
        ("/pruefen/regeln", "/hilfe/pruefen"),
        ("/konto", "/hilfe/konto"),
        ("/menue", "/hilfe"),
    ):
        assert f'<a class="kopf-hilfe" href="{ziel}">' in client.get(pfad).text, pfad
    anmelden = welt.client().get("/anmelden").text
    assert '<a class="kopf-hilfe" href="/hilfe/anmeldung">' in anmelden


# ---------------------------------------------------------------------------
# Plan P2, Schritt 14 (AK47, AK57, A112, A119): Hilfe zu Übersicht, Steuern,
# Aufgaben und Freigaben
# ---------------------------------------------------------------------------


def _abschnitte(seite: str) -> dict[str, str]:
    """Abschnitt-ID → Text des Abschnitts (ohne Tags) einer Hilfeseite."""
    return {
        m.group(1): " ".join(html.unescape(re.sub(r"<[^>]+>", " ", m.group(2))).split())
        for m in re.finditer(r'<section id="([^"]+)"[^>]*>(.*?)</section>', seite, re.S)
    }


def test_hilfe_uebersicht_neu(welt):
    """Die Hilfe zur Übersicht beschreibt die neue Seite (D2, D6a, D15, D16, D20,
    D21a, F20); den Abschnitt zu den offenen Posten (10a) gibt es nicht mehr."""
    teile = _abschnitte(welt.client().get("/hilfe/uebersicht").text)
    assert list(teile) == [
        "karten",
        "andere-gesellschaften",
        "betraege",
        "jahresabschluss",
        "einstellungen",
    ]
    assert "überfällig" in teile["karten"] and "Erledigt" in teile["karten"]
    assert "nächste Steuerfrist" in teile["karten"]
    assert "nichts offen" in teile["andere-gesellschaften"]
    assert "Zahlen unvollständig" in teile["andere-gesellschaften"]
    assert "Freitexte" in teile["betraege"]
    assert "sechs Monate" in teile["jahresabschluss"]
    assert "gesperrt" in teile["jahresabschluss"]
    assert "accounti einstellungen pruefen" in teile["einstellungen"]


def test_hilfe_uebersicht_einstellungen_unlesbar_oder_ungueltig(welt):
    """Prüfung D, D-5: Die Übersicht zählt auch einen ungültigen Wert
    (``KonfigurationError``) als „nicht lesbar“; ``/freigaben`` öffnet dann aber mit
    den Zahlungsläufen und lässt nur die Voranmeldungen weg (W76). Die Hilfe
    unterscheidet beides, statt absolut zu sagen, Freigaben öffneten nicht — auch auf
    Englisch."""
    teil = _abschnitte(welt.client().get("/hilfe/uebersicht").text)["einstellungen"]
    assert "Sind die Einstellungen ganz unlesbar" in teil
    assert "Ist nur ein Wert ungültig" in teil
    assert "Zahlungsläufe bleiben" in teil
    assert "Freigaben öffnen in diesem Fall nicht" not in teil
    englisch = (
        welt.client().get("/hilfe/uebersicht", headers={"Accept-Language": "en"}).text
    )
    teil_en = _abschnitte(englisch)["einstellungen"]
    assert "If only one value is invalid" in teil_en
    assert "payment runs remain" in teil_en


def test_hilfe_steuern_und_aufgaben_abschnitte(welt):
    """Steuern: Fristenliste, Stand, Meldeweg (D6b), ZM/OSS im Portal, § 108 Abs. 3
    AO, Periodenwerte (F6), ZM-Zeitraum (F16), Dauerfrist-Antrag (F17), Sprache
    (F19). Aufgaben: Filter, „an meine Rolle“, Rechte, „Beleg fehlt“ (D11, D12)."""
    client = welt.client()
    steuern = _abschnitte(client.get("/hilfe/steuern").text)
    assert list(steuern) == ["fristen", "stand", "meldeweg", "zm-oss", "sprache"]
    assert "§ 108 Abs. 3 AO" in steuern["fristen"]
    assert "accounti fristen --monate 12" in steuern["fristen"]
    assert "2027" in steuern["fristen"]  # Periodenwerte gelten fort (F6)
    assert "vierteljährlich" in steuern["fristen"]  # Dauerfrist-Antrag (F17)
    for wort in ("vorbereitet", "1 von 2", "freigegeben", "übermittelt", "BZSt"):
        assert wort in steuern["stand"], wort
    assert "ersten Freigabe" in steuern["meldeweg"]
    assert "überfällig" in steuern["meldeweg"]
    assert "elster.zm_zeitraum" in steuern["zm-oss"]
    assert "Nullmeldung" in steuern["zm-oss"]
    assert "Feiertage" in steuern["sprache"]
    aufgaben = _abschnitte(client.get("/hilfe/aufgaben").text)
    assert list(aufgaben) == ["aufgaben", "filter", "rechte"]
    assert "aufgaben.rollen" in aufgaben["filter"]
    assert "überfällig" in aufgaben["filter"] and "unzugewiesen" in aufgaben["filter"]
    assert "accounti aufgaben liste --filter" in aufgaben["filter"]
    assert "Beleg fehlt" in aufgaben["rechte"] and "Begründung" in aufgaben["rechte"]


def test_hilfe_freigaben_ergaenzt(welt):
    """Freigaben: USt-VA-Karten, gesehener Inhalt, „1 von 2“, Dauerfrist per CLI,
    „Freigegeben, noch nicht übermittelt“, Vier-Augen nach dem Einschalten (T1), 409
    nach dem Code (T15), Befunde (F21), ungültige Konfiguration (W76), Reihenfolge
    (W77, W78). ``#zahlungslauf`` bleibt."""
    teile = _abschnitte(welt.client().get("/hilfe/freigaben").text)
    assert list(teile) == [
        "zahlungslauf",
        "ustva",
        "vier-augen",
        "freigegeben",
        "dauerfrist",
        "konflikt",
        "einstellungen",
    ]
    assert "höchstens zwei" in teile["ustva"] and "24 Monate" in teile["ustva"]
    assert "genau die Werte" in teile["ustva"]
    assert "Befunde" in teile["ustva"]  # gesehen deckt die Werte, nicht die Befunde
    assert "ohne zahlungslauf" in teile["ustva"].lower()  # W78
    assert "1 von 2" in teile["vier-augen"] and "Vermerk" in teile["vier-augen"]
    assert "Werte geändert" in teile["freigegeben"]
    assert "accounti ustva dauerfrist" in teile["dauerfrist"]
    assert "verbraucht" in teile["konflikt"]
    assert "Zahlungsläufe" in teile["einstellungen"]


def test_hilfe_nennt_was_die_seiten_zeigen(welt):
    """Gesamtprüfung GA-7: Nach einer Änderung (409) zeigt accounti nur eine Meldung,
    die neuen Werte stehen erst nach „Zurück“; auf der Karte steht „wartet auf eine
    zweite Person“, „1 von 2 Freigaben“ nur in der Fristenliste; Karten mit einer
    Frist in den nächsten 7 Tagen kommen vor den übrigen (Stufe ``BALD``)."""
    client = welt.client()
    seite = client.get("/hilfe/freigaben").text
    ustva = _abschnitte(seite)["ustva"]
    assert "zeigt die neuen Werte" not in ustva
    assert "nach „Zurück“ stehen die neuen Werte da" in ustva
    assert "zeigt accounti ihn neu an" not in seite
    assert "nach „Zurück“ steht der neue Stand da" in seite
    vier_augen = _abschnitte(seite)["vier-augen"]
    assert "auf der Karte „wartet auf eine zweite Person" in vier_augen
    assert "in der Fristenliste „1 von 2 Freigaben“" in vier_augen
    karten = _abschnitte(client.get("/hilfe/uebersicht").text)["karten"]
    assert "dann in den nächsten 7 Tagen fällige" in karten
    englisch = client.get("/hilfe/uebersicht", headers={"Accept-Language": "en"}).text
    assert "due in the next 7 days" in _abschnitte(englisch)["karten"]


def _sprungziele() -> set[str]:
    """Jeder Link ``/hilfe/<thema>#<abschnitt>`` in Vorlagen und Code der Seiten."""
    quelle = Path(__file__).resolve().parents[1] / "src" / "accounti"
    ziele: set[str] = set()
    for datei in [*quelle.rglob("*.html"), *quelle.rglob("*.py")]:
        ziele |= set(
            re.findall(r"/hilfe/[a-z]+#[a-z-]+", datei.read_text(encoding="utf-8"))
        )
    return ziele


def test_sprungziele_der_hilfe_gibt_es():
    """Jedes Sprungziel in die Hilfe (Leerzustände, Prüfhinweis Jahresabschluss)
    zeigt auf einen vorhandenen Abschnitt."""
    from accounti.api.hilfe_inhalt import HILFE, Hilfethema

    ziele = _sprungziele()
    assert "/hilfe/uebersicht#jahresabschluss" in ziele
    assert len(ziele) >= 6
    for ziel in sorted(ziele):
        thema, anker = ziel.removeprefix("/hilfe/").split("#")
        abschnitte = {a.id for a in HILFE[Hilfethema(thema)].abschnitte}
        assert anker in abschnitte, ziel


def test_jede_p2_seite_verlinkt_ihre_hilfe(tmp_path):
    """Kopf-Link je P2-Seite auf ihr Hilfethema; die Hilfe auf Englisch ohne
    deutsche Texte der Oberfläche."""
    from tests.test_api_sprache import EN, _p2_welt, _text_ohne_deutsche_teile

    w, nr = _p2_welt(tmp_path)
    client = w.angemeldet("alle")
    for pfad, thema in (
        ("/", "uebersicht"),
        ("/steuern/fristen", "steuern"),
        ("/aufgaben", "aufgaben"),
        (f"/aufgaben/{nr}", "aufgaben"),
        ("/freigaben", "freigaben"),
    ):
        seite = client.get(pfad).text
        assert f'<a class="kopf-hilfe" href="/hilfe/{thema}">' in seite, pfad
        englisch = client.get(f"/hilfe/{thema}", headers=EN).text
        text = _text_ohne_deutsche_teile(
            englisch[englisch.index('<main id="inhalt"') : englisch.index("</main>")]
        )
        for deutsch in ("Übersicht", "Steuerfrist", "Aufgabe", "Freigabe", "fällig"):
            assert deutsch not in text, (thema, deutsch)
