"""Berechtigungen als Matrix: jede Rolle gegen jeden Endpunkt (Spec 6, Akzeptanz 3).

Jeder Endpunkt der App muss hier stehen — ein neuer Endpunkt ohne Eintrag lässt
``test_jeder_endpunkt_steht_in_der_matrix`` scheitern.
"""

from datetime import date

import pytest
from sqlalchemy import text

from accounti.api.app import erstelle_app
from accounti.db import session_factory
from accounti.models.auth import Recht, Rolle, TokenRecht, rechte_der_rollen
from tests.api_hilfe import csrf, freigabe_hash, webwelt
from tests.auth_hilfe import billige_hashes
from tests.gesellschaft_hilfe import zahlungslauf
from tests.pdf_hilfe import pdf_mit_text

OFFEN = "offen"  # ohne Anmeldung
ANGEMELDET = "angemeldet"  # jede Rolle


class EinesVon(frozenset):  # type: ignore[type-arg]
    """Eines dieser Rechte genügt (Zurückstellen: buchen oder Buchungen freigeben)."""


# Seiten: (Methode, Pfad) → nötiges Recht
SEITEN: dict[tuple[str, str], object] = {
    ("GET", "/anmelden"): OFFEN,
    ("POST", "/anmelden"): OFFEN,
    ("POST", "/abmelden"): ANGEMELDET,
    ("POST", "/gesellschaft"): ANGEMELDET,
    ("GET", "/"): Recht.LESEN,
    ("GET", "/freigaben"): Recht.LESEN,
    ("GET", "/freigaben/ustva/{zeitraum}/pruefregeln"): Recht.LESEN,  # Prüfung D, D-1
    ("POST", "/freigaben/zahlungslauf/{nr}"): Recht.ZAHLUNG_FREIGEBEN,
    ("POST", "/freigaben/ustva"): Recht.STEUER_FREIGEBEN,
    ("POST", "/einstellungen/sprache"): ANGEMELDET,
    # Baustein 10b: Prüfen, Buchungen, Belege
    ("GET", "/pruefen"): Recht.LESEN,
    ("GET", "/pruefen/regeln"): Recht.LESEN,
    ("GET", "/pruefen/{buchung_id:uuid}"): Recht.LESEN,
    ("POST", "/pruefen/{buchung_id:uuid}/freigeben"): Recht.BUCHUNG_FREIGEBEN,
    ("POST", "/pruefen/{buchung_id:uuid}/korrigieren"): Recht.BUCHEN,
    ("POST", "/pruefen/{buchung_id:uuid}/regelvorschau"): Recht.REGELN_LERNEN,
    ("POST", "/pruefen/{buchung_id:uuid}/zurueckstellen"): EinesVon(
        {Recht.BUCHEN, Recht.BUCHUNG_FREIGEBEN}
    ),
    ("POST", "/pruefen/regeln/{regel_id:uuid}/deaktivieren"): Recht.REGELN_LERNEN,
    ("GET", "/buchungen/{buchung_id:uuid}"): Recht.LESEN,
    ("POST", "/buchungen/{buchung_id:uuid}/korrigieren"): Recht.BUCHEN,
    ("POST", "/buchungen/{buchung_id:uuid}/stornieren"): Recht.BUCHEN,
    ("GET", "/belege/{beleg_id:uuid}"): Recht.LESEN,
    ("GET", "/belege/{beleg_id:uuid}/datei"): Recht.LESEN,
    ("GET", "/belege/{beleg_id:uuid}/seite/{n}.png"): Recht.LESEN,
    ("GET", "/belege/{beleg_id:uuid}/download"): Recht.LESEN,
    # Baustein 10c P1: Musterseite
    ("GET", "/muster"): Recht.LESEN,
    ("GET", "/muster/beispiel"): Recht.LESEN,
    # Schritt 8: „Mehr“ und Gesellschaft wechseln
    ("GET", "/menue"): ANGEMELDET,
    ("GET", "/gesellschaft"): ANGEMELDET,
    # Schritt 9: Mein Konto (der alte Sprachpfad antwortet mit 308)
    ("GET", "/konto"): ANGEMELDET,
    ("POST", "/konto/vorlieben"): ANGEMELDET,
    # Schritt 10: Hilfe (ohne Anmeldung, ohne Daten der Gesellschaft)
    ("GET", "/hilfe"): OFFEN,
    ("GET", "/hilfe/{thema}"): OFFEN,
    # Baustein 10c P2 (Schritt 9): Steuern und Aufgaben
    ("GET", "/steuern/fristen"): Recht.LESEN,
    ("GET", "/aufgaben"): Recht.LESEN,
    # Schritt 11: Detail und Aktionen der Aufgaben — jede Rolle außer betrachter (D12)
    ("GET", "/aufgaben/{nr}"): Recht.LESEN,
    ("POST", "/aufgaben/{nr}/erledigen"): EinesVon(frozenset(Recht) - {Recht.LESEN}),
    ("POST", "/aufgaben/{nr}/zuweisen"): EinesVon(frozenset(Recht) - {Recht.LESEN}),
    ("POST", "/aufgaben/{nr}/kommentieren"): EinesVon(frozenset(Recht) - {Recht.LESEN}),
}
# Endpunkte mit frischem Einmalcode — nur für sie zieht ``anfrage()`` einen der zehn
# Wiederherstellungscodes der Person (sonst gingen sie bei vielen Endpunkten aus)
MIT_EINMALCODE = {
    "/freigaben/zahlungslauf/{nr}",
    "/freigaben/ustva",
    "/buchungen/{buchung_id:uuid}/korrigieren",
    "/buchungen/{buchung_id:uuid}/stornieren",
}
# REST: (Methode, Pfad) → nötiges Token-Recht (None: jedes gültige Token)
REST: dict[tuple[str, str], TokenRecht | None] = {
    ("GET", "/api/v1/ich"): None,
    ("GET", "/api/v1/offene-posten"): TokenRecht.OPOS_LESEN,
    ("GET", "/api/v1/buchungen"): TokenRecht.BUCHUNGEN_LESEN,
    ("POST", "/api/v1/belege"): TokenRecht.BELEGE_SCHREIBEN,
    ("POST", "/api/v1/laeufe/bank"): TokenRecht.LAEUFE_STARTEN,
    ("POST", "/api/v1/laeufe/aufgaben"): TokenRecht.LAEUFE_STARTEN,
}
FREIGABEN = {Recht.BUCHUNG_FREIGEBEN, Recht.ZAHLUNG_FREIGEBEN, Recht.STEUER_FREIGEBEN}


@pytest.fixture(autouse=True)
def _billig(monkeypatch):
    billige_hashes(monkeypatch)


@pytest.fixture
def welt(tmp_path):
    w = webwelt(tmp_path)
    for rolle in Rolle:
        w.person(rolle.value, rolle)
    zahlungslauf(w.umgebung, "a")
    w.daten = fachdaten(w, tmp_path)  # type: ignore[attr-defined]
    return w


def fachdaten(w, tmp_path) -> dict[str, str]:  # noqa: ANN001
    """Vorschlag mit Umsatz und LLM-Grund, freigegebene Buchung, Belege (PDF, TIFF),
    gelernte Regel — damit jeder Endpunkt etwas zu tun hat."""
    from accounti.db.repo_kontierung import speichere_kontierungsgrund
    from accounti.klassifikation.lernen import lerne_regex
    from accounti.models import BuchungStatus
    from tests.pruefen_hilfe import Queuewelt, pdf, tiff

    qw = Queuewelt(w, tmp_path)
    tx = qw.umsatz()
    vorschlag = qw.buchung(transaktion_id=tx.id)
    frei = qw.buchung(status=BuchungStatus.GEPRUEFT, datum=date(2026, 10, 2))
    beleg = qw.beleg(pdf())
    bild = qw.beleg(tiff((4, 4)), ".tif", belegnummer="SCAN-1")
    with qw.fabrik()() as s:
        speichere_kontierungsgrund(s, vorschlag.id, quelle="llm", begruendung="x")
        regel = lerne_regex(s, "telekom", "telekom", "4920", "1200", 9, "t")
        aufgabe_nr_1(s)
        s.commit()
    return {
        "vorschlag": str(vorschlag.id),
        "frei": str(frei.id),
        "beleg": str(beleg.id),
        "bild": str(bild.id),
        "regel": str(regel.id),
    }


def aufgabe_nr_1(s) -> None:  # noqa: ANN001
    """Aktive Aufgabe Nr. 1 der Art ``rueckfrage`` (ohne Begründungspflicht) — damit
    die Aufgaben-Routen mehr als 404 prüfen (Plan P2, Schritt 9, T7)."""
    from accounti.aufgaben.erzeugung import RUECKFRAGE, melde_aufgabe
    from accounti.models.aufgaben import Objekt

    meldung = melde_aufgabe(
        s, RUECKFRAGE, Objekt("notiz", "matrix"), "Rückfrage zur Rechte-Matrix"
    )
    assert meldung.aufgabe is not None and meldung.aufgabe.nr == 1


def stand_in(welt, buchung_id: str) -> str:  # noqa: ANN001
    from accounti.buchung.pruefschlange import stand

    engine, fabrik = session_factory(welt.umgebung.db["a"])
    with fabrik() as s:
        wert = stand(s, buchung_id)
    engine.dispose()
    return wert


def aufgabe_version(welt) -> int:
    """Version der Aufgabe Nr. 1 — die erste erlaubte Anfrage schreibt wirklich und
    scheitert nicht schon an der Version (Plan P2, Schritt 11)."""
    from accounti.db.repo_aufgaben import lade_aufgabe

    engine, fabrik = session_factory(welt.umgebung.db["a"])
    with fabrik() as s:
        version = lade_aufgabe(s, 1).version
    engine.dispose()
    return version


def laufstatus(welt) -> str:
    engine, fabrik = session_factory(welt.umgebung.db["a"])
    with fabrik() as s:
        status = s.execute(
            text("SELECT status FROM zahlungslaeufe WHERE nr = 1")
        ).scalar()
    engine.dispose()
    return str(status)


def test_jeder_endpunkt_steht_in_der_matrix(welt):
    app = erstelle_app(welt.dienste)
    vorhanden = {(e.methode, e.pfad) for e in app.state.endpunkte}
    vorhanden.discard(("GET", "/gesund"))
    assert vorhanden == set(SEITEN) | set(REST)


def anfrage(welt, client, rolle, methode, pfad, kopf=None):
    """Anfrage mit gültigem CSRF-Token und frischem Wiederherstellungscode (``kopf``:
    zusätzliche Kopfzeilen, etwa ``HX-Request``)."""
    person = welt.personen[rolle.value]
    daten = {"csrf": csrf(client)}
    if pfad in MIT_EINMALCODE:
        daten["einmalcode"] = person.codes.pop()
    if pfad == "/freigaben/zahlungslauf/{nr}":
        inhalt = freigabe_hash(client, 1)
        if inhalt is not None:  # nur wer freigeben darf, sieht das Formular
            daten["freigabe_hash"] = inhalt
    if pfad == "/freigaben/ustva":
        daten["zeitraum"] = "2026-09"
        # umgestellt (Plan P2, Schritt 13): ein fremder Werte-Hash — wer freigeben
        # darf, bekommt 409 „Inzwischen geändert“ vor dem Code (D9)
        daten["werte_hash"] = "0" * 64
    if pfad == "/gesellschaft":
        daten["kuerzel"] = "a"
    if pfad == "/einstellungen/sprache":
        daten["sprache"] = ""
    d = welt.daten
    ziel = d["vorschlag"] if pfad.startswith("/pruefen/{buchung_id") else d["frei"]
    if "{buchung_id:uuid}" in pfad and methode == "POST":
        daten.update(
            stand=stand_in(welt, ziel),
            soll="4930",
            haben="1200",
            steuer="9",
            text="Wofür?",
            grund="Prüfung der Rechte",
            muster="Bürobedarf",
        )
    if pfad.endswith("/deaktivieren"):
        daten["grund"] = "Prüfung der Rechte"
    if pfad.startswith("/aufgaben/{nr}/"):
        daten.update(text="Prüfung der Rechte", version=str(aufgabe_version(welt)))
    beleg = d["bild"] if "/seite/" in pfad else d["beleg"]
    pfad = (
        pfad.replace("{nr}", "1")
        .replace("{buchung_id:uuid}", ziel)
        .replace("{beleg_id:uuid}", beleg)
        .replace("{regel_id:uuid}", d["regel"])
        .replace("{n:int}", "1")
        .replace("{n}", "1")
        .replace("{thema}", "pruefen")
        .replace("{zeitraum}", "2026-09")
    )
    if methode == "GET":
        return client.get(pfad, headers=kopf, follow_redirects=False)
    return client.post(pfad, data=daten, headers=kopf, follow_redirects=False)


@pytest.mark.parametrize("rolle", list(Rolle))
def test_jede_rolle_gegen_jeden_endpunkt(welt, rolle):
    client = welt.angemeldet(rolle.value)
    rechte = rechte_der_rollen([rolle])
    for (methode, pfad), recht in sorted(
        SEITEN.items(), key=lambda x: x[0][1] == "/abmelden"
    ):
        if recht == OFFEN:
            continue
        r = anfrage(welt, client, rolle, methode, pfad)
        if isinstance(recht, EinesVon):
            erlaubt = bool(recht & rechte)
        else:
            erlaubt = recht == ANGEMELDET or recht in rechte
        if erlaubt:
            assert r.status_code not in (401, 403), (rolle, pfad, r.status_code, r.text)
        else:
            assert r.status_code == 403, (rolle, pfad, r.status_code)


def test_akzeptanz_3_betrachter_nichts_buchhalter_kein_zahlungslauf(welt):
    betrachter = welt.angemeldet("betrachter")
    for (methode, pfad), recht in SEITEN.items():
        if recht in FREIGABEN:
            r = anfrage(welt, betrachter, Rolle.BETRACHTER, methode, pfad)
            assert r.status_code == 403, pfad
    buchhalter = welt.angemeldet("buchhalter")
    r = anfrage(
        welt, buchhalter, Rolle.BUCHHALTER, "POST", "/freigaben/zahlungslauf/{nr}"
    )
    assert r.status_code == 403
    assert laufstatus(welt) == "entwurf"
    # ohne Einmalcode auch der Freigeber nicht
    freigeber = welt.angemeldet("freigeber")
    r = freigeber.post(
        "/freigaben/zahlungslauf/1",
        data={
            "csrf": csrf(freigeber),
            "einmalcode": "000000",
            "freigabe_hash": freigabe_hash(freigeber, 1),
        },
    )
    assert r.status_code == 403 and "Einmalcode" in r.text
    assert laufstatus(welt) == "entwurf"
    r = anfrage(
        welt, freigeber, Rolle.FREIGEBER, "POST", "/freigaben/zahlungslauf/{nr}"
    )
    assert r.status_code == 200, r.text
    assert "freigegeben von freigeber" in r.text
    assert laufstatus(welt) == "freigegeben"


def test_vier_augen_im_browser(welt):
    pfad = welt.umgebung.config["a"]
    pfad.write_text(
        pfad.read_text(encoding="utf-8").replace(
            "zahlung:\n", "zahlung:\n  vier_augen: true\n"
        ),
        encoding="utf-8",
    )
    welt.person("zweite", Rolle.FREIGEBER)
    erster = welt.angemeldet("freigeber")
    r = anfrage(welt, erster, Rolle.FREIGEBER, "POST", "/freigaben/zahlungslauf/{nr}")
    assert "zweite Person" in r.text and laufstatus(welt) == "entwurf"
    r = anfrage(welt, erster, Rolle.FREIGEBER, "POST", "/freigaben/zahlungslauf/{nr}")
    assert r.status_code == 409 and laufstatus(welt) == "entwurf"
    zweiter = welt.angemeldet("zweite")
    daten = {
        "csrf": csrf(zweiter),
        "einmalcode": welt.personen["zweite"].codes.pop(),
        "freigabe_hash": freigabe_hash(zweiter, 1),
    }
    r = zweiter.post("/freigaben/zahlungslauf/1", data=daten)
    assert r.status_code == 200 and laufstatus(welt) == "freigegeben"


def rest_anfrage(client, methode, pfad, token):
    kopf = {"Authorization": f"Bearer {token}"}
    if methode == "GET":
        return client.get(pfad, headers=kopf)
    if pfad.endswith("/belege"):
        kopf["X-Dateiname"] = "rechnung.pdf"
        kopf["Content-Type"] = "application/pdf"
        return client.post(pfad, headers=kopf, content=pdf_mit_text("Rechnung 1"))
    return client.post(pfad, headers=kopf)


@pytest.mark.parametrize("recht", list(TokenRecht))
def test_jedes_token_recht_gegen_jeden_rest_endpunkt(welt, recht):
    client = welt.client()
    token = welt.token("a", recht, name=f"t-{recht.name.lower()}")
    for (methode, pfad), noetig in REST.items():
        r = rest_anfrage(client, methode, pfad, token)
        if noetig is None or noetig == recht:
            assert r.status_code == 200, (recht, pfad, r.status_code, r.text)
        else:
            assert r.status_code == 403, (recht, pfad, r.status_code)
            assert 'error="insufficient_scope"' in r.headers["www-authenticate"]


def test_sitzung_oeffnet_die_rest_api_nicht(welt):
    client = welt.angemeldet("verwalter")
    for methode, pfad in REST:
        r = client.request(methode, pfad)
        assert r.status_code == 401, pfad


def test_ustva_freigabe_im_browser(tmp_path):
    from datetime import datetime

    from accounti.api.dienste import Dienste, einzelne_gesellschaft
    from accounti.db.repo_elster import lade_freigaben
    from accounti.models.elster import Meldeart
    from tests import test_cli_ustva as ustva
    from tests.api_hilfe import Uhr, Webwelt, werte_hash
    from tests.auth_hilfe import SCHLUESSEL

    url, konfig = ustva.umgebung(tmp_path)
    uhr = Uhr(datetime(2026, 10, 20, 9, 0))
    g = einzelne_gesellschaft(url, str(tmp_path / "archiv"), konfig)
    dienste = Dienste(url, {g.kuerzel: g}, schluessel=lambda: SCHLUESSEL, uhr=uhr)
    welt = Webwelt(None, dienste, uhr)
    welt.person("chef", Rolle.FREIGEBER, gesellschaft="standard")
    welt.person("eva", Rolle.BUCHHALTER, gesellschaft="standard")
    eva = welt.angemeldet("eva")
    r = eva.post("/freigaben/ustva", data={"csrf": csrf(eva), "zeitraum": "2026-08"})
    assert r.status_code == 403
    chef = welt.angemeldet("chef")
    r = chef.post(
        "/freigaben/ustva",
        data={
            "csrf": csrf(chef),
            "zeitraum": "2026-08",
            "werte_hash": werte_hash(chef, "2026-08"),  # umgestellt (P2, S. 13)
            "einmalcode": welt.code("chef"),
        },
    )
    assert r.status_code == 200, r.text
    assert "freigegeben von chef" in r.text and "2.145,18" in r.text
    engine, fabrik = session_factory(url)
    with fabrik() as s:
        freigaben = lade_freigaben(s, Meldeart.USTVA, "2026-08")
    engine.dispose()
    assert [f.freigegeben_von for f in freigaben] == ["chef"]


def test_freigabe_gilt_nur_fuer_den_angezeigten_inhalt(welt):
    """Befund B-M11: Die Seite zeigt Empfänger, IBAN und Betrag und schickt den
    Freigabe-Hash mit; ändert sich der Entwurf bis zum Klick, gibt es 409."""
    freigeber = welt.angemeldet("freigeber")
    seite = freigeber.get("/freigaben").text
    assert "Alpha Papier GmbH" in seite and "DE89 3704 0044 0532 0130 00" in seite
    assert "A-RE-1" in seite and "111,00" in seite
    gesehen = freigabe_hash(freigeber, 1)
    assert gesehen is not None
    engine, fabrik = session_factory(welt.umgebung.db["a"])
    with fabrik() as s:  # jemand ändert den Entwurf zwischen Anzeige und Klick
        s.execute(text("UPDATE zahlungen SET verwendungszweck = 'RE A-RE-1 NEU'"))
        s.commit()
    engine.dispose()
    person = welt.personen["freigeber"]
    for inhalt in (gesehen, None):
        daten = {"csrf": csrf(freigeber), "einmalcode": person.codes.pop()}
        if inhalt:
            daten["freigabe_hash"] = inhalt
        r = freigeber.post("/freigaben/zahlungslauf/1", data=daten)
        assert r.status_code == 409, r.text
        assert "geändert" in r.text
        assert laufstatus(welt) == "entwurf"
    neu = freigabe_hash(freigeber, 1)
    assert neu != gesehen
    assert "RE A-RE-1 NEU" in freigeber.get("/freigaben").text
    daten = {
        "csrf": csrf(freigeber),
        "einmalcode": person.codes.pop(),
        "freigabe_hash": neu,
    }
    r = freigeber.post("/freigaben/zahlungslauf/1", data=daten)
    assert r.status_code == 200, r.text
    assert laufstatus(welt) == "freigegeben"


def test_wer_den_lauf_anlegt_gibt_ihn_im_browser_nicht_frei(welt):
    """Befund B-M10: Ersteller ≠ Freigeber (``zahlung.ersteller_darf_freigeben``)."""
    welt.person("eva", Rolle.FREIGEBER)  # eva hat den Lauf angelegt
    eva = welt.angemeldet("eva")
    # umgestellt (Plan P2, Schritt 13, D10): eva sieht den Stand statt des Formulars;
    # den Hash zeigt die Seite einer anderen Person — der Server bleibt die Grenze
    seite = eva.get("/freigaben").text
    assert freigabe_hash(eva, 1) is None
    assert "angelegt von Ihnen – freigeben muss eine andere Person" in seite
    daten = {
        "csrf": csrf(eva),
        "einmalcode": welt.personen["eva"].codes.pop(),
        "freigabe_hash": freigabe_hash(welt.angemeldet("freigeber"), 1),
    }
    r = eva.post("/freigaben/zahlungslauf/1", data=daten)
    assert r.status_code == 409, r.text
    assert "angelegt" in r.text and laufstatus(welt) == "entwurf"


def test_ersteller_darf_freigeben_im_browser_mit_der_serverkonfiguration(welt):
    """Ein-Personen-Betrieb: ``zahlung.ersteller_darf_freigeben: true`` in der
    Konfiguration der Gesellschaft (die ``accounti serve`` kennt) gilt im Browser."""
    pfad = welt.umgebung.config["a"]
    pfad.write_text(
        pfad.read_text(encoding="utf-8").replace(
            "zahlung:\n", "zahlung:\n  ersteller_darf_freigeben: true\n"
        ),
        encoding="utf-8",
    )
    welt.person("eva", Rolle.FREIGEBER)  # eva hat den Lauf angelegt
    eva = welt.angemeldet("eva")
    daten = {
        "csrf": csrf(eva),
        "einmalcode": welt.personen["eva"].codes.pop(),
        "freigabe_hash": freigabe_hash(eva, 1),
    }
    r = eva.post("/freigaben/zahlungslauf/1", data=daten)
    assert r.status_code == 200, r.text
    assert laufstatus(welt) == "freigegeben"


def bindung_setzen(url: str) -> None:
    """Gesellschafts-Datenbank an die Benutzerverwaltung gebunden (Merker), wie nach
    der ersten Rechteprüfung — ab dann kennzeichnet das Journal ungeprüfte Personen."""
    from datetime import datetime

    from accounti.db.repo_auth import setze_merker_einmal

    engine, fabrik = session_factory(url)
    with fabrik() as s:
        setze_merker_einmal(
            s,
            "benutzerverwaltung",
            '{"gesellschaft": "a", "system": "x"}',
            datetime.now(),
        )
        s.commit()
    engine.dispose()


def test_freigabe_im_browser_steht_geprueft_im_journal(welt):
    """Abschlussprüfung M-A: Der angemeldete Freigeber (mit frischem Einmalcode) steht
    ohne „(ungeprüft)“ im Journal — auch in einer gebundenen Datenbank."""
    url = welt.umgebung.db["a"]
    bindung_setzen(url)
    freigeber = welt.angemeldet("freigeber")
    r = anfrage(
        welt, freigeber, Rolle.FREIGEBER, "POST", "/freigaben/zahlungslauf/{nr}"
    )
    assert r.status_code == 200, r.text
    engine, fabrik = session_factory(url)
    with fabrik() as s:
        personen = set(
            s.execute(
                text("SELECT person FROM journal WHERE vorgang LIKE 'zahlungslauf_%'")
            ).scalars()
        )
    engine.dispose()
    assert "freigeber" in personen and not any("ungeprüft" in p for p in personen)
