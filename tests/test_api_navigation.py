"""Navigation der Oberfläche (Spec 10c A1, A2, AK44; Plan P1, Schritt 6): Bereiche je
Rolle aus der Registry, Zähler über den Lesezugriff — nur für ganze Seiten."""

from __future__ import annotations

import re
from datetime import date

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import OperationalError

from accounti.api.geruest import Geruest
from accounti.api.registry import Bereich, Navigationspunkt
from accounti.api.sitzung import AngemeldetDep
from accounti.i18n import N_
from accounti.models import BuchungStatus
from accounti.models.auth import Recht, Rolle
from tests.api_hilfe import webwelt
from tests.auth_hilfe import billige_hashes
from tests.gesellschaft_hilfe import zahlungslauf
from tests.pruefen_hilfe import queuewelt

# Stub-Seiten für Bereiche, die es vor P3/P5/10b-2 noch nicht gibt (B3) —
# umgestellt (Plan P2, Schritt 9): Steuern ist jetzt der echte Punkt /steuern/fristen
STUBS = [
    Navigationspunkt(
        N_("Belege"), "/belege", Bereich.BELEGE, "file-text", reihenfolge=20
    ),
    Navigationspunkt(
        N_("Auswertungen"), "/auswertungen", Bereich.AUSWERTUNGEN, "chart-column"
    ),
    Navigationspunkt(
        N_("Einstellungen"),
        "/einstellungen",
        Bereich.EINSTELLUNGEN,
        "settings",
        Recht.VERWALTEN,
    ),
]
OHNE_FREIGABE = [
    "/",
    "/pruefen",
    "/belege",
    "/steuern/fristen",
    "/auswertungen",
    "/aufgaben",
]
MIT_FREIGABE = [*OHNE_FREIGABE[:-1], "/freigaben", "/aufgaben"]


@pytest.fixture(autouse=True)
def _billig(monkeypatch):
    billige_hashes(monkeypatch)


@pytest.fixture
def welt(tmp_path):
    w = webwelt(tmp_path)
    for rolle in Rolle:
        w.person(rolle.value, rolle)
    return w


def _geruest(client, pfad: str = "/") -> Geruest:  # noqa: ANN001
    r = client.get(pfad)
    assert r.status_code == 200, r.text
    g = r.context["geruest"]
    assert isinstance(g, Geruest)
    return g


def _mit_stubs(welt, rolle: str):  # noqa: ANN001, ANN202
    client = welt.client()
    client.app.state.navigation = [*client.app.state.navigation, *STUBS]
    welt.anmelden(client, rolle)
    return client


@pytest.mark.parametrize(
    ("rolle", "erwartet", "einstellungen"),
    [
        ("betrachter", OHNE_FREIGABE, False),
        ("buchhalter", OHNE_FREIGABE, False),
        ("freigeber", MIT_FREIGABE, False),
        ("verwalter", OHNE_FREIGABE, True),
    ],
)
def test_bereiche_je_rolle_in_reihenfolge(welt, rolle, erwartet, einstellungen):
    g = _geruest(_mit_stubs(welt, rolle))
    assert [e.pfad for e in g.bereiche] == erwartet
    assert (g.einstellungen is not None) is einstellungen


def test_einstellungen_abgesetzt_nur_mit_verwalten(welt):
    g = _geruest(_mit_stubs(welt, "verwalter"))
    assert g.einstellungen is not None and g.einstellungen.pfad == "/einstellungen"
    assert g.einstellungen.symbol == "settings"
    assert "/einstellungen" not in [e.pfad for e in g.bereiche]
    assert _geruest(_mit_stubs(welt, "freigeber")).einstellungen is None


def test_freigaben_nur_mit_freigaberecht_seite_aber_lesbar(welt):
    for rolle in ("betrachter", "buchhalter", "verwalter"):
        client = welt.angemeldet(rolle)
        assert "/freigaben" not in [e.pfad for e in _geruest(client).bereiche]
        assert client.get("/freigaben").status_code == 200
    freigeber = _geruest(welt.angemeldet("freigeber"))
    (eintrag,) = [e for e in freigeber.bereiche if e.pfad == "/freigaben"]
    assert eintrag.symbol == "shield-check"


def test_bereich_ohne_seite_entfaellt(welt):
    g = _geruest(_mit_stubs(welt, "freigeber"))
    titel = [e.titel for e in g.bereiche]
    assert "Bank & Zahlungen" not in titel and len(titel) == len(set(titel))
    # ohne Stubs: nur die Bereiche mit Seite aus 10a/10b und P2 (umgestellt, Plan P2
    # Schritt 9, T14)
    assert [e.pfad for e in _geruest(welt.angemeldet("freigeber")).bereiche] == [
        "/",
        "/pruefen",
        "/steuern/fristen",
        "/freigaben",
        "/aufgaben",
    ]


def test_ein_eintrag_je_bereich_mit_kleinster_reihenfolge(welt):
    client = welt.client()
    client.app.state.navigation = [
        *client.app.state.navigation,
        Navigationspunkt(
            N_("Regeln"), "/pruefen/regeln", Bereich.PRUEFEN, "check", reihenfolge=90
        ),
    ]
    welt.anmelden(client, "buchhalter")
    g = _geruest(client, "/pruefen/regeln")
    assert [e.pfad for e in g.bereiche if e.titel in ("Prüfen", "Regeln")] == [
        "/pruefen"
    ]
    (aktiv,) = [e for e in g.bereiche if e.aktiv]
    assert aktiv.pfad == "/pruefen"


def test_symbol_muss_im_sprite_stehen():
    with pytest.raises(ValueError, match="gibt-es-nicht"):
        Navigationspunkt("X", "/x", Bereich.BANK, "gibt-es-nicht")


def test_recht_als_menge_eines_genuegt():
    p = Navigationspunkt(
        "F",
        "/f",
        Bereich.FREIGABEN,
        "shield-check",
        frozenset({Recht.ZAHLUNG_FREIGEBEN, Recht.STEUER_FREIGEBEN}),
    )
    assert p.erlaubt(frozenset({Recht.LESEN, Recht.STEUER_FREIGEBEN}))
    assert not p.erlaubt(frozenset({Recht.LESEN, Recht.BUCHUNG_FREIGEBEN}))


def test_untere_leiste_und_aktiver_bereich(welt):
    g = _geruest(welt.angemeldet("freigeber"), "/pruefen")
    assert [e.pfad for e in g.unten] == ["/", "/pruefen", "/freigaben", "/menue"]
    assert [e.pfad for e in g.unten if e.aktiv] == ["/pruefen"]
    assert [e.pfad for e in g.bereiche if e.aktiv] == ["/pruefen"]
    start = _geruest(welt.angemeldet("buchhalter"), "/")
    assert [e.pfad for e in start.bereiche if e.aktiv] == ["/"]


# --- Zähler ---------------------------------------------------------------------


@pytest.fixture
def qw(tmp_path):
    q = queuewelt(tmp_path)
    q.buchung()
    q.buchung(datum=date(2026, 10, 2))
    q.buchung(status=BuchungStatus.GEPRUEFT)
    zahlungslauf(q.web.umgebung, "a")
    return q


def test_zaehler_im_geruest(qw):
    fritz = _geruest(qw.web.angemeldet("fritz"))
    zahlen = {e.pfad: (e.zaehler, e.betont) for e in fritz.bereiche}
    assert zahlen == {
        "/": (None, False),
        "/pruefen": (2, True),
        "/steuern/fristen": (None, False),  # ohne Zähler (A128)
        "/freigaben": (1, False),
        "/aufgaben": (0, False),  # umgestellt (Plan P2, Schritt 9)
    }
    unten = {e.pfad: e.zaehler for e in fritz.unten}
    assert unten["/pruefen"] == 2 and unten["/freigaben"] == 1
    # Gesellschaft b: eigene Datenbank, eigene Zahl
    jan = qw.web.angemeldet("jan")
    jan.post("/gesellschaft", data={"csrf": _csrf(jan), "kuerzel": "b"})
    assert {e.pfad: e.zaehler for e in _geruest(jan).bereiche}["/pruefen"] == 0


def _csrf(client) -> str:  # noqa: ANN001
    from tests.api_hilfe import csrf

    return csrf(client)


def _mit_zaehler(welt, name: str, zaehler):  # noqa: ANN001, ANN202
    client = welt.client()
    client.app.state.navigation = [
        p
        if p.pfad != "/pruefen"
        else Navigationspunkt(
            p.titel, p.pfad, p.bereich, p.symbol, p.recht, p.reihenfolge, zaehler
        )
        for p in client.app.state.navigation
    ]
    welt.anmelden(client, name)
    return client


def test_zaehler_nicht_fuer_fragmente(qw):
    aufrufe: list[int] = []

    def zaehler(s):  # noqa: ANN001, ANN202
        aufrufe.append(1)
        return 5

    client = _mit_zaehler(qw.web, "jan", zaehler)
    vorschlag = qw.buchung(datum=date(2026, 10, 3))
    r = client.get(f"/pruefen/{vorschlag.id}", headers={"HX-Request": "true"})
    assert r.status_code == 200 and "<html" not in r.text
    assert aufrufe == []
    client.get(f"/pruefen/{vorschlag.id}")
    assert aufrufe == [1]


@pytest.mark.parametrize(
    ("fehler", "freigaben", "aufgaben"),
    [
        (RuntimeError("geheim-4711"), 1, 0),
        (OperationalError("SELECT …", {}, Exception("no such table: x")), 1, 0),
        # umgestellt (Gesamtprüfung P2, SI-7): Eine gesperrte Datenbank hielte jeden
        # weiteren Zähler genauso auf — die übrigen entfallen
        (OperationalError("SELECT …", {}, Exception("database is locked")), None, None),
    ],
)
def test_zaehler_fehler_laesst_nur_den_zaehler_weg(
    qw, fehler, freigaben, aufgaben, caplog
):
    def zaehler(s):  # noqa: ANN001, ANN202
        raise fehler

    client = _mit_zaehler(qw.web, "fritz", zaehler)
    r = client.get("/")
    assert r.status_code == 200
    zahlen = {e.pfad: e.zaehler for e in r.context["geruest"].bereiche}
    assert zahlen == {
        "/": None,
        "/pruefen": None,
        "/steuern/fristen": None,
        "/freigaben": freigaben,
        "/aufgaben": aufgaben,
    }
    assert type(fehler).__name__ in caplog.text
    assert "geheim-4711" not in caplog.text and "database is locked" not in caplog.text
    assert "SELECT" not in caplog.text


def test_keine_zaehler_auf_fehlerseiten(welt):
    aufrufe: list[int] = []

    def zaehler(s):  # noqa: ANN001, ANN202
        aufrufe.append(1)
        return 5

    client = _mit_zaehler(welt, "buchhalter", zaehler)

    @client.app.get("/probe/fehler/{art}")
    async def probe(a: AngemeldetDep, art: str, zahl: int = 0) -> None:
        if art == "404":
            raise HTTPException(404)
        raise OperationalError("SELECT …", {}, Exception("database is locked"))

    assert client.get("/probe/fehler/404").status_code == 404
    assert client.get("/probe/fehler/422?zahl=abc").status_code == 422
    assert client.get("/probe/fehler/503").status_code == 503
    assert client.get("/gibt/es/nicht").status_code == 404
    assert aufrufe == []
    assert client.get("/").status_code == 200
    assert aufrufe == [1]


# --- /menue (Plan P1, Schritt 8) ---------------------------------------------------


def _gruppen(html: str) -> list[tuple[str, str]]:
    """(Etikett, Inhalt der Gruppenliste) je Abschnitt von /menue."""
    inhalt = html[html.index('<main id="inhalt"') : html.index("</main>")]
    return [
        (m.group(1).strip(), m.group(2))
        for m in re.finditer(
            r'<h2 class="etikett"[^>]*>(.*?)</h2>\s*'
            r'<ul class="gruppenliste[^"]*">(.*?)</ul>',
            inhalt,
            re.S,
        )
    ]


def test_menue_ohne_js(qw):
    qw.web.rolle("fritz", "b", Rolle.BETRACHTER)
    html = qw.web.angemeldet("fritz").get("/menue").text
    (_, bereiche), (_, gesellschaften), (_, konto) = _gruppen(html)
    assert re.findall(r'<a href="([^"]+)"', bereiche) == [
        "/",
        "/pruefen",
        "/steuern/fristen",
        "/freigaben",
        "/aufgaben",
    ]  # umgestellt (Plan P2, Schritt 9)
    assert ">2<" in bereiche and ">1<" in bereiche  # Zähler Prüfen, Freigaben
    assert 'aria-current="page"' not in bereiche  # /menue ist kein Bereich
    assert gesellschaften.count('action="/gesellschaft"') == 1  # die andere
    assert (
        'name="csrf"' in gesellschaften and 'name="kuerzel" value="b"' in gesellschaften
    )
    assert "aktiv" in gesellschaften
    assert 'id="konto"' in html
    assert 'href="/konto"' in konto and "Hilfe" in konto
    assert 'action="/abmelden"' in konto and "Abmelden" in konto
    assert "<script" not in html[html.index("<body") :]


def test_menue_einstellungen_und_freigaben_nur_mit_recht(welt):
    stub = Navigationspunkt(
        N_("Einstellungen"),
        "/einstellungen",
        Bereich.EINSTELLUNGEN,
        "settings",
        Recht.VERWALTEN,
    )
    for name, freigaben, einstellungen in (
        ("verwalter", False, True),
        ("freigeber", True, False),
        ("buchhalter", False, False),
    ):
        client = welt.client()
        client.app.state.navigation = [*client.app.state.navigation, stub]
        welt.anmelden(client, name)
        (_, bereiche), *_ = _gruppen(client.get("/menue").text)
        assert ('href="/freigaben"' in bereiche) is freigaben, name
        assert ('href="/einstellungen"' in bereiche) is einstellungen, name


def test_menue_fragment_mit_hx_request(welt):
    client = welt.angemeldet("buchhalter")
    teil = client.get("/menue", headers={"HX-Request": "true"})
    assert teil.status_code == 200 and "<html" not in teil.text
    assert 'id="konto"' in teil.text and 'class="kopfleiste' not in teil.text
    assert "<html" in client.get("/menue").text


def test_menue_gruppen_wie_leinwand(qw):
    qw.web.rolle("fritz", "b", Rolle.BETRACHTER)
    html = qw.web.angemeldet("fritz").get("/menue").text
    etiketten = [e for e, _ in _gruppen(html)]
    assert etiketten[0] == "Bereiche" and etiketten[1] == "Gesellschaft"
    assert etiketten[2].startswith("Mein Konto") and "fritz" in etiketten[2]
    (_, _), (_, gesellschaften), _ = _gruppen(html)
    marke = r'class="marke marke-[1-6] marke-klein"[^>]*>.*?>([A-Z0-9]{2})<'
    marken = re.findall(marke, gesellschaften)
    assert marken == ["AP", "BR"]
    assert "chevron-right" in html


# --- P2: Steuern, Aufgaben, Freigaben-Zähler mit USt-VA (Plan P2, Schritt 9) -------


@pytest.mark.parametrize("rolle", [r.value for r in Rolle])
def test_ak44_steuern_und_aufgaben_je_rolle(welt, rolle):
    """A1/Skizze 8: … Steuern, …, Freigaben, Aufgaben; Aufgaben nicht unten (A4)."""
    g = _geruest(welt.angemeldet(rolle))
    pfade = [e.pfad for e in g.bereiche]
    assert pfade[-1] == "/aufgaben" and "/steuern/fristen" in pfade
    assert pfade.index("/pruefen") < pfade.index("/steuern/fristen")
    symbole = {e.pfad: e.symbol for e in g.bereiche}
    assert symbole["/steuern/fristen"] == "calendar"
    assert symbole["/aufgaben"] == "clipboard-check"
    unten = [e.pfad for e in g.unten]
    assert "/aufgaben" not in unten and "/steuern/fristen" not in unten
    for pfad in ("/steuern/fristen", "/aufgaben"):
        assert welt.angemeldet(rolle).get(pfad).status_code == 200, pfad
    aktiv = _geruest(welt.angemeldet(rolle), "/aufgaben")
    assert [e.pfad for e in aktiv.bereiche if e.aktiv] == ["/aufgaben"]


def test_aufgaben_auf_menue_in_der_gruppe_bereiche(welt):
    (etikett, bereiche), *_ = _gruppen(welt.angemeldet("betrachter").get("/menue").text)
    assert etikett == "Bereiche"
    assert 'href="/aufgaben"' in bereiche and 'href="/steuern/fristen"' in bereiche


def _db(welt, kuerzel: str = "a"):  # noqa: ANN001, ANN202
    from accounti.db import session_factory

    return session_factory(welt.umgebung.db[kuerzel])


def _mit_db(welt, funktion, kuerzel: str = "a") -> None:  # noqa: ANN001
    engine, fabrik = _db(welt, kuerzel)
    try:
        with fabrik() as s:
            funktion(s)
            s.commit()
    finally:
        engine.dispose()


def _gemeldet_bis(zeitraum: str):  # noqa: ANN202
    """Meldeweg über accounti ab ``zeitraum`` (Untergrenze), dort übermittelt."""
    from tests.meldestand_hilfe import frei, gemeldet

    return lambda s: gemeldet(s, zeitraum, frei(s, zeitraum, "anna"))


def _version(welt, abschnitt: str, daten: dict, kuerzel: str = "a") -> None:  # noqa: ANN001
    from accounti.db.repo_einstellungen import fuege_version_an

    _mit_db(
        welt,
        lambda s: fuege_version_an(
            s, abschnitt, daten, person="erika", grund="Probe", quelle="cli"
        ),
        kuerzel,
    )


def _zahlen(client, pfad: str = "/") -> dict[str, int | None]:  # noqa: ANN001
    return {e.pfad: e.zaehler for e in _geruest(client, pfad).bereiche}


def test_freigaben_zaehler_mit_ustva(welt):
    """D14: Ein Lauf im Entwurf und ein vorbereiteter Zeitraum (09/2026, fällig am
    10.10.) ergeben 2 — so viele Einträge wie die Karte „Wartet auf Freigabe“."""
    zahlungslauf(welt.umgebung, "a")
    _mit_db(welt, _gemeldet_bis("2026-08"))
    assert _zahlen(welt.angemeldet("freigeber"))["/freigaben"] == 2
    from accounti.einstellungen.leser import DatenbankQuelle, mit_quelle
    from accounti.uebersicht import Kartenart, Uebersichtseinstellungen, lade_uebersicht

    konfig = str(welt.umgebung.config["a"])
    engine, fabrik = _db(welt)
    try:
        with mit_quelle(DatenbankQuelle(welt.umgebung.db["a"]), konfig), fabrik() as s:
            u = lade_uebersicht(
                s,
                frozenset(Recht),
                welt.uhr().date(),
                Uebersichtseinstellungen(konfig),
                person="freigeber",
                ziele=frozenset({"/freigaben"}),
            )
    finally:
        engine.dispose()
    (karte,) = [k for k in u.karten if k.art is Kartenart.FREIGABE]
    assert karte.anzahl is not None and karte.anzahl.wert == 2


def test_zaehler_fuer_liest_einstellungen_der_gesellschaft(welt):
    """Der Periodenwert kommt aus der Datenbank-Version (quartal), nicht aus der Datei
    (monatlich): ab 08/2026 gemeldet ist dann nur Q3 (fällig 10.10.) vorbereitet; mit
    der Datei wären es 09/2026 und weitere."""
    _version(welt, "elster", {"voranmeldungszeitraum": "quartal"})
    _mit_db(welt, _gemeldet_bis("2026-Q2"))
    assert _zahlen(welt.angemeldet("freigeber"))["/freigaben"] == 1


def _mit_zaehler_fuer(welt, name: str, zaehler_fuer):  # noqa: ANN001, ANN202
    from dataclasses import replace

    client = welt.client()
    client.app.state.navigation = [
        p if p.pfad != "/freigaben" else replace(p, zaehler_fuer=zaehler_fuer)
        for p in client.app.state.navigation
    ]
    welt.anmelden(client, name)
    return client


def test_zaehler_fuer_fehler_laesst_nur_den_zaehler_weg(welt, caplog):
    def zaehler_fuer(kontext):  # noqa: ANN001, ANN202
        def zaehler(s):  # noqa: ANN001, ANN202
            raise RuntimeError("geheim-4711")

        return zaehler

    zahlen = _zahlen(_mit_zaehler_fuer(welt, "freigeber", zaehler_fuer))
    assert zahlen["/freigaben"] is None
    assert zahlen["/pruefen"] == 0 and zahlen["/aufgaben"] == 0
    assert "RuntimeError" in caplog.text and "geheim-4711" not in caplog.text


class _HaengendeQuelle:
    """Eine Quelle, deren Schnappschuss hängt (gesperrte Datenbank, T5)."""

    def __init__(self, echte, frei) -> None:  # noqa: ANN001
        self.echte, self.frei = echte, frei
        self.schluessel = echte.schluessel

    def schnappschuss(self, stichtag=None):  # noqa: ANN001, ANN201
        self.frei.wait(10)
        return self.echte.schnappschuss(stichtag)


def test_haengender_schnappschuss_laesst_nur_freigaben_weg(welt, monkeypatch):
    """T5: Hängt der Schnappschuss der Zählquelle länger als die Frist, fehlt nur die
    Freigaben-Zahl; Prüfen und Aufgaben sind da, die Gesellschaft ist erreichbar."""
    import threading
    import time

    from accounti.api import lesezugriff

    _mit_db(welt, _gemeldet_bis("2026-08"))
    frei = threading.Event()
    echte = welt.dienste.zaehlquelle
    monkeypatch.setattr(
        welt.dienste,
        "zaehlquelle",
        lambda kuerzel: _HaengendeQuelle(echte(kuerzel), frei),
    )
    monkeypatch.setattr(lesezugriff, "FRIST", 0.5)
    client = welt.angemeldet("freigeber")
    try:
        beginn = time.monotonic()
        zahlen = _zahlen(client)
        r = client.get("/gesellschaft")
        dauer = time.monotonic() - beginn
    finally:
        frei.set()
    assert zahlen["/freigaben"] is None
    assert zahlen["/pruefen"] == 0 and zahlen["/aufgaben"] == 0
    assert "nicht erreichbar" not in r.text and "0 zu prüfen" in r.text
    assert dauer < 3


def test_zaehler_ohne_mit_quelle_liest_nicht_still_die_datei(welt, caplog):
    """T5: Ein Zähler, der Einstellungen ohne ``mit_quelle`` liest, scheitert im Thread
    des Lesezugriffs (``EinstellungsquelleFehlt``) — nur seine Zahl fehlt, statt still
    die Datei zu nehmen."""
    from accounti.elster.konfiguration import lade_elster

    konfig = str(welt.umgebung.config["a"])
    client = _mit_zaehler(
        welt, "buchhalter", lambda s: len(lade_elster(konfig).voranmeldungszeitraum)
    )
    zahlen = _zahlen(client)
    assert zahlen["/pruefen"] is None and zahlen["/aufgaben"] == 0
    assert "EinstellungsquelleFehlt" in caplog.text


def test_zaehler_mit_kontext_zuletzt():
    from accounti.api.geruest import zaehlfunktionen
    from accounti.api.registry import Zaehlkontext

    def zaehler(s):  # noqa: ANN001, ANN202
        return 1

    punkte = [
        Navigationspunkt(
            N_("F"),
            "/f",
            Bereich.FREIGABEN,
            "shield-check",
            zaehler=zaehler,
            zaehler_fuer=lambda k: zaehler,
        ),
        Navigationspunkt(N_("A"), "/a", Bereich.AUFGABEN, "check", zaehler=zaehler),
        Navigationspunkt(N_("P"), "/p", Bereich.PRUEFEN, "check", zaehler=zaehler),
    ]
    ohne = zaehlfunktionen(punkte, {Recht.LESEN})
    assert list(ohne) == ["pruefen", "freigaben", "aufgaben"]
    kontext = Zaehlkontext("k.yaml", object(), date(2026, 10, 20))  # type: ignore[arg-type]
    mit = zaehlfunktionen(punkte, {Recht.LESEN}, kontext)
    assert list(mit) == ["pruefen", "aufgaben", "freigaben"]


def test_schalter_an_alte_freigabe_zaehlt(welt):
    """T1: Mit eingeschaltetem Vier-Augen-Prinzip wartet eine alte Freigabe ohne Vermerk
    auf eine zweite Person — der Zähler zählt sie wie die Karte; ausgeschaltet ist sie
    freigegeben und zählt nicht."""
    from tests.meldestand_hilfe import frei

    _mit_db(welt, _gemeldet_bis("2026-08"))
    _mit_db(welt, lambda s: frei(s, "2026-09", "anna"))
    assert _zahlen(welt.angemeldet("freigeber"))["/freigaben"] == 0
    pfad = welt.umgebung.config["a"]
    pfad.write_text(
        pfad.read_text(encoding="utf-8") + "elster:\n  vier_augen: true\n",
        encoding="utf-8",
    )
    assert _zahlen(welt.angemeldet("freigeber"))["/freigaben"] == 1


def test_aufgaben_zaehler_alle_aktiven(welt):
    from accounti.aufgaben.erzeugung import melde_aufgabe
    from accounti.models.aufgaben import AufgabenStatus, Objekt

    def anlegen(s) -> None:  # noqa: ANN001
        for i in range(3):
            melde_aufgabe(s, "sonstiges", Objekt("notiz", f"n{i}"), f"Aufgabe {i}")

    _mit_db(welt, anlegen)

    def erledigen(s) -> None:  # noqa: ANN001
        from sqlalchemy import text

        s.execute(
            text("UPDATE aufgaben SET status = :st WHERE nr = 1"),
            {"st": AufgabenStatus.ERLEDIGT.value},
        )

    _mit_db(welt, erledigen)
    assert _zahlen(welt.angemeldet("betrachter"))["/aufgaben"] == 2


def test_freigaben_zaehler_ohne_meldeweg_liest_keine_einstellungen(welt, monkeypatch):
    """Leistung (D14): Ohne Meldegeschichte gibt es keine bereite USt-VA — der Zähler
    nimmt dann keinen Schnappschuss der Einstellungen (keine Wartezeit, kein Lesen)."""

    class Verboten:
        schluessel = "verboten"

        def schnappschuss(self, stichtag=None):  # noqa: ANN001, ANN201
            raise AssertionError("Schnappschuss ohne Meldeweg")

    zahlungslauf(welt.umgebung, "a")
    monkeypatch.setattr(welt.dienste, "zaehlquelle", lambda kuerzel: Verboten())
    assert _zahlen(welt.angemeldet("freigeber"))["/freigaben"] == 1


def test_zaehlkontext_nur_wenn_gezaehlt_wird(welt, monkeypatch):
    """Prüfung B, B1: Den Kontext der Zähler (``Dienste.zaehlquelle``) bildet das
    Gerüst nur, wenn es zählt — nicht für Fragmente und Fehlerseiten, und nicht ein
    zweites Mal, wenn die Seite die Gesellschaften schon gezählt hat."""
    welt.rolle("freigeber", "b", Rolle.FREIGEBER)
    echte = welt.dienste.zaehlquelle
    aufrufe: list[str] = []

    def zaehlquelle(kuerzel: str):  # noqa: ANN202
        aufrufe.append(kuerzel)
        return echte(kuerzel)

    monkeypatch.setattr(welt.dienste, "zaehlquelle", zaehlquelle)
    client = welt.angemeldet("freigeber")
    assert client.get("/konto", headers={"HX-Request": "true"}).status_code == 200
    assert client.get("/gibt/es/nicht").status_code == 404
    assert aufrufe == []
    assert client.get("/konto").status_code == 200
    assert aufrufe == ["a"]
    aufrufe.clear()
    assert client.get("/gesellschaft").status_code == 200
    assert sorted(aufrufe) == ["a", "b"]  # je Gesellschaft einmal, das Gerüst nicht


def test_zaehlquelle_wartet_kurz_und_eigen(welt):
    """Prüfung B, B5 (D14, T5): Die Zählquelle wartet auf eine gesperrte SQLite-Datei
    nur ``ZAEHLER_QUELLE_WARTEN`` — kürzer als die Quelle der Anfragen — und ist eine
    eigene, behaltene Quelle je Datenbank."""
    import sqlite3
    import time

    from accounti.api.dienste import QUELLE_WARTEN, ZAEHLER_QUELLE_WARTEN

    assert ZAEHLER_QUELLE_WARTEN < QUELLE_WARTEN
    quelle = welt.dienste.zaehlquelle("a")
    assert welt.dienste.zaehlquelle("a") is quelle
    assert quelle is not welt.dienste.quelle("a")
    datei = welt.umgebung.db["a"].removeprefix("sqlite:///")
    sperre = sqlite3.connect(datei, isolation_level=None)
    sperre.execute("BEGIN EXCLUSIVE")
    try:
        beginn = time.monotonic()
        ergebnis = quelle.schnappschuss()
        dauer = time.monotonic() - beginn
    finally:
        sperre.rollback()
        sperre.close()
    assert ergebnis.fehler and "locked" in ergebnis.fehler, ergebnis.fehler
    assert dauer < ZAEHLER_QUELLE_WARTEN + 1, dauer


def test_schliesse_gibt_alle_quellen_frei(welt, monkeypatch):
    """Prüfung B, B5: ``Dienste.schliesse`` gibt die Quellen der Anfragen **und** die
    Zählquellen frei (ihre behaltenen Engines)."""
    from accounti.einstellungen.leser import DatenbankQuelle

    geschlossen: list[object] = []
    echt = DatenbankQuelle.schliesse

    def merke(self) -> None:  # noqa: ANN001
        geschlossen.append(self)
        echt(self)

    monkeypatch.setattr(DatenbankQuelle, "schliesse", merke)
    quellen = [
        welt.dienste.quelle("a"),
        welt.dienste.zaehlquelle("a"),
        welt.dienste.zaehlquelle("b"),
    ]
    welt.dienste.schliesse()
    assert all(any(q is g for g in geschlossen) for q in quellen), geschlossen
    assert welt.dienste.zaehlquelle("a") is not quellen[1]  # danach eine neue


def test_registrierte_ziele_nur_navigation_und_get():
    """Prüfung B, B5 (D3, A16): Ziele der Übersicht sind die Pfade der Navigation und
    der GET-Endpunkte — ein reiner POST-Pfad ist kein Ziel (ein Link darauf liefe ins
    Leere)."""
    from accounti.api.registry import Endpunkt, registrierte_ziele

    punkte = [Navigationspunkt(N_("A"), "/a", Bereich.AUFGABEN, "check")]
    endpunkte = [
        Endpunkt("GET", "/liste", "m"),
        Endpunkt("POST", "/liste", "m"),
        Endpunkt("POST", "/nur-post", "m"),
        Endpunkt("GET", "/aufgaben/{nr}", "m"),
    ]
    assert registrierte_ziele(punkte, endpunkte) == {"/a", "/liste", "/aufgaben/{nr}"}
