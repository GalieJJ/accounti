"""Bindung der Einstellungen im Web (Baustein 10c P4, Schritt 3; D4, D5, G-N1).

Die Middleware ``Einstellungsstand`` legt je Anfrage einen neuen, ungebundenen Stand an;
``angemeldet`` (Sitzung) und ``api_zugang`` (Token) binden ihn an die Gesellschaft —
streng: Ohne Bindung oder mit einer anderen Konfiguration liest keine Anfrage einen
Datenbank-Abschnitt (500), Betriebsabschnitte gehen immer.
"""

from __future__ import annotations

import logging
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from starlette.concurrency import run_in_threadpool

from accounti.api.app import erstelle_app
from accounti.api.einstellungsstand import Einstellungsstand
from accounti.api.rest import ZugangDep
from accounti.api.sicherheit import Sicherheit
from accounti.api.sitzung import AngemeldetDep
from accounti.db import session_factory
from accounti.db.repo_einstellungen import fuege_version_an
from accounti.einstellungen.leser import (
    DatenbankQuelle,
    EinstellungsquelleFehlt,
    aktueller_stand,
    lies_abschnitt,
)
from accounti.konfiguration import lade_buchhaltung
from accounti.models.auth import Rolle, TokenRecht
from tests.api_hilfe import BASIS, csrf, webwelt, werte_hash
from tests.auth_hilfe import billige_hashes


@pytest.fixture(autouse=True)
def _billig(monkeypatch):
    billige_hashes(monkeypatch)


@pytest.fixture
def welt(tmp_path):
    w = webwelt(tmp_path)
    w.person("eva", Rolle.BUCHHALTER, gesellschaft="a")
    w.rolle("eva", "b", Rolle.BUCHHALTER)
    return w


def version(url: str, abschnitt: str, daten: dict) -> None:
    engine, fabrik = session_factory(url)
    try:
        with fabrik() as s:
            fuege_version_an(
                s, abschnitt, daten, person="erika", grund="Probe", quelle="cli"
            )
            s.commit()
    finally:
        engine.dispose()


def _client(welt, *routen) -> TestClient:  # noqa: ANN001
    app = erstelle_app(welt.dienste)
    for pfad, funktion in routen:
        app.get(pfad)(funktion)
    return TestClient(app, base_url=BASIS)


def _angemeldet(welt, client: TestClient, name: str = "eva") -> TestClient:  # noqa: ANN001
    antwort = welt.anmelden(client, name)
    assert antwort.status_code == 303, antwort.text
    return client


def test_sicherheit_ist_die_aeusserste_middleware(welt, caplog):
    """G-N1: Sicherheit außen (500-Seite, Kopfzeilen), ``Einstellungsstand`` innen."""

    def boese() -> None:
        raise EinstellungsquelleFehlt("Probe")

    app = erstelle_app(welt.dienste)
    assert app.user_middleware[0].cls is Sicherheit
    assert app.user_middleware[1].cls is Einstellungsstand
    app.get("/test/boese")(boese)
    client = TestClient(app, base_url=BASIS)
    with caplog.at_level(logging.ERROR, logger="accounti"):
        r = client.get("/test/boese")
    assert r.status_code == 500
    assert "content-security-policy" in r.headers
    assert "EinstellungsquelleFehlt" in caplog.text
    assert "Probe" not in r.text


def test_ungebunden_fail_closed(welt, caplog):
    """D5: Eine Route ohne Anmeldung liest einen Datenbank-Abschnitt → 500."""
    from accounti.elster.konfiguration import lade_elster

    pfad = welt.umgebung.config["a"]

    def ohne_anmeldung() -> dict[str, str]:
        return {"zeitraum": lade_elster(pfad).voranmeldungszeitraum_fuer(2026)}

    client = _client(welt, ("/test/ungebunden", ohne_anmeldung))
    with caplog.at_level(logging.ERROR, logger="accounti"):
        r = client.get("/test/ungebunden")
    assert r.status_code == 500
    assert "EinstellungsquelleFehlt" in caplog.text


def test_betriebsabschnitte_ohne_bindung(welt):
    from accounti.auth.einstellungen import lade_auth

    pfad = welt.umgebung.registry

    def betrieb() -> dict[str, object]:
        return {
            "auth": lade_auth(pfad).passwort_mindestlaenge,
            "gesellschaften": sorted(
                lies_abschnitt(pfad, "gesellschaften")["eintraege"]
            ),
            "gebunden": aktueller_stand().gebunden,  # type: ignore[union-attr]
        }

    r = _client(welt, ("/test/betrieb", betrieb)).get("/test/betrieb")
    assert r.status_code == 200, r.text
    assert r.json()["gesellschaften"] == ["a", "b"] and r.json()["gebunden"] is False


def test_schnappschuss_je_anfrage(welt):
    """A54: In einer Anfrage ein Stand — die nächste Anfrage sieht die neue Version."""
    db = welt.umgebung.db["a"]
    version(db, "buchhaltung", {"kontenrahmen": "SKR03", "bank_konto": "1800"})

    def zweimal(a: AngemeldetDep) -> dict[str, str]:
        vorher = lade_buchhaltung(a.gesellschaft.konfiguration).bank_konto
        version(db, "buchhaltung", {"kontenrahmen": "SKR03", "bank_konto": "1210"})
        nachher = lade_buchhaltung(a.gesellschaft.konfiguration).bank_konto
        return {"vorher": vorher, "nachher": nachher}

    client = _angemeldet(welt, _client(welt, ("/test/zweimal", zweimal)))
    assert client.get("/test/zweimal").json() == {"vorher": "1800", "nachher": "1800"}
    assert client.get("/test/zweimal").json()["vorher"] == "1210"


def test_gesellschaften_getrennt(welt):
    """Sitzung in a, Version nur in b: a liest seine Datei, nach dem Wechsel nach b
    gilt die Version von b."""
    version(welt.umgebung.db["b"], "buchhaltung", {"bank_konto": "1810"})

    async def bank(a: AngemeldetDep) -> dict[str, str]:
        # auch im Threadpool (kopierter Kontext) derselbe gebundene Stand
        konto = await run_in_threadpool(
            lambda: lade_buchhaltung(a.gesellschaft.konfiguration).bank_konto
        )
        return {"gesellschaft": a.gesellschaft.kuerzel, "konto": konto}

    client = _angemeldet(welt, _client(welt, ("/test/bank", bank)))
    assert client.get("/test/bank").json() == {"gesellschaft": "a", "konto": "1200"}
    r = client.post(
        "/gesellschaft",
        data={"csrf": csrf(client), "kuerzel": "b"},
        follow_redirects=False,
    )
    assert r.status_code == 303, r.text
    assert client.get("/test/bank").json() == {"gesellschaft": "b", "konto": "1810"}


def test_anderer_pfad_fail_closed(welt, caplog):
    """D5: Angemeldet in a, die Route liest die Konfiguration von b → 500."""
    andere = welt.umgebung.config["b"]

    def fremd(a: AngemeldetDep) -> dict[str, str]:
        return {"rahmen": lade_buchhaltung(andere).kontenrahmen}

    client = _angemeldet(welt, _client(welt, ("/test/fremd", fremd)))
    with caplog.at_level(logging.ERROR, logger="accounti"):
        r = client.get("/test/fremd")
    assert r.status_code == 500
    assert "EinstellungsquelleFehlt" in caplog.text


def test_rest_token_bindet_seine_gesellschaft(welt, monkeypatch):
    """``POST /api/v1/laeufe/bank`` mit ``buchhaltung.bank_konto`` aus der Version der
    Gesellschaft des Tokens (Pilot ``lade_buchhaltung``)."""
    import accounti.bank.lauf as lauf

    version(
        welt.umgebung.db["b"],
        "buchhaltung",
        {"kontenrahmen": "SKR04", "bank_konto": "1810"},
    )
    gesehen: list[tuple[str, str]] = []

    def bank_lauf(s, engine, buchhaltung, **_):  # noqa: ANN001, ANN003, ANN202
        gesehen.append((buchhaltung.kontenrahmen, buchhaltung.bank_konto))
        raise RuntimeError("nur bis hierher")

    monkeypatch.setattr(lauf, "bank_lauf", bank_lauf)
    for kuerzel in ("a", "b"):
        token = welt.token(kuerzel, TokenRecht.LAEUFE_STARTEN, name=f"erp-{kuerzel}")
        welt.client().post(
            "/api/v1/laeufe/bank", headers={"Authorization": f"Bearer {token}"}
        )
    assert gesehen == [("SKR03", "1200"), ("SKR04", "1810")]

    def ich(zugang: ZugangDep) -> dict[str, object]:
        stand = aktueller_stand()
        assert stand is not None
        return {"gebunden": stand.gebunden, "kuerzel": stand.kuerzel}

    token = welt.token("b", TokenRecht.LAEUFE_STARTEN, name="erp-ich")
    r = _client(welt, ("/api/v1/test/ich", ich)).get(
        "/api/v1/test/ich", headers={"Authorization": f"Bearer {token}"}
    )
    assert r.json() == {"gebunden": True, "kuerzel": "b"}


def test_dienste_quelle_je_datenbank_der_gesellschaft(welt):
    """Eine Quelle je Datenbank — mit eigener Engine statt der aus ``Dienste._fabrik``
    (ohne ``init_db``, Prüfung sicher-3; tests/test_bindung_web.py)."""
    q = welt.dienste.quelle("b")
    assert isinstance(q, DatenbankQuelle)
    assert q is welt.dienste.quelle("b")
    version(welt.umgebung.db["b"], "kasse", {"konto": "1610"})
    assert q.schnappschuss().versionen["kasse"].daten == {"konto": "1610"}


def test_datenbank_wert_wirkt_in_freigaben(tmp_path):
    """AK78: ``elster.voranmeldungszeitraum: quartal`` nur als Version — die
    USt-VA-Freigabe für 2026-Q3 im Browser ist kein Fachfehler mehr."""
    from accounti.api.dienste import Dienste, einzelne_gesellschaft
    from tests import test_cli_ustva as ustva
    from tests.api_hilfe import Uhr, Webwelt
    from tests.auth_hilfe import SCHLUESSEL

    url, konfig = ustva.umgebung(tmp_path)
    uhr = Uhr(datetime(2026, 10, 20, 9, 0))
    g = einzelne_gesellschaft(url, str(tmp_path / "archiv"), konfig)
    dienste = Dienste(url, {g.kuerzel: g}, schluessel=lambda: SCHLUESSEL, uhr=uhr)
    welt = Webwelt(None, dienste, uhr)  # type: ignore[arg-type]
    welt.person("chef", Rolle.FREIGEBER, gesellschaft="standard")
    chef = welt.angemeldet("chef")

    def freigeben(gesehen: str) -> object:
        daten = {
            "csrf": csrf(chef),
            "zeitraum": "2026-Q3",
            "werte_hash": gesehen,
            "einmalcode": welt.code("chef"),
        }
        antwort = chef.post("/freigaben/ustva", data=daten)
        welt.uhr.weiter(30)
        return antwort

    def hash_q3() -> str:
        """Werte-Hash von 2026-Q3 aus der Fachschicht: Monatszahler haben keine
        Karte für ein Quartal (umgestellt, Plan P2, Schritt 13, D9)."""
        from accounti.db import session_factory
        from accounti.elster.freigabe import inhalt_hash, ustva_inhalt
        from accounti.elster.ustva import lade_vorbereitung
        from accounti.steuer.zeitraum import Zeitraum

        engine, fabrik = session_factory(url)
        with fabrik() as s:
            v = lade_vorbereitung(
                s,
                Zeitraum.lies("2026-Q3"),
                konfig,
                heute=uhr().date(),
                pruefregeln=False,
            )
        engine.dispose()
        return inhalt_hash(ustva_inhalt(v))

    # monatlich: 2026-Q3 steht nicht zur Wahl (422) und ist ein Fachfehler (409)
    assert chef.get("/freigaben", params={"zeitraum": "2026-Q3"}).status_code == 422
    r = freigeben(hash_q3())
    assert r.status_code == 409 and "kein Voranmeldungszeitraum" in r.text, r.text
    version(
        url,
        "elster",
        {
            "bundesland": "BY",
            "finanzamt": {"name": "Finanzamt München"},
            "voranmeldungszeitraum": "quartal",
        },
    )
    # die Version wirkt auch auf der Seite: 2026-Q3 hat eine Karte mit Werten
    gesehen = werte_hash(chef, "2026-Q3")
    assert gesehen == hash_q3()
    r = freigeben(gesehen)
    assert r.status_code == 200, r.text
    assert "2026-Q3 freigegeben von chef" in r.text


def test_rechte_haengen_nicht_an_der_bindung(welt):
    """Die Bindung ändert keine Rechte: ohne Anmeldung weiter zur Anmeldung."""
    r = welt.client().get("/freigaben", follow_redirects=False)
    assert r.status_code == 303 and "/anmelden" in r.headers["location"]


def test_name_ohne_registry_beim_start_aus_der_datenbank(tmp_path, monkeypatch):
    """D21 (Schritt 4, G-M3): Ohne Registry kommt der Name der Gesellschaft beim Start
    aus ``mandant.name`` ihrer Datenbank; ohne Datei und Version bleibt das Kürzel. Mit
    Registry bleibt der Name der Registry."""
    from accounti.api.dienste import dienste_aus_kontext, einzelne_gesellschaft
    from accounti.betrieb.kontext import bestimme_kontext
    from accounti.db import init_db
    from tests.gesellschaft_hilfe import zwei_gesellschaften

    url = f"sqlite:///{tmp_path / 'x.db'}"
    engine, _ = session_factory(url)
    init_db(engine)
    engine.dispose()
    konfig = tmp_path / "x.yaml"
    konfig.write_text("mandant:\n  name: Datei GmbH\n", encoding="utf-8")
    archiv = str(tmp_path / "archiv")
    assert einzelne_gesellschaft(url, archiv, str(konfig)).name == "Datei GmbH"
    version(url, "mandant", {"name": "Datenbank GmbH"})
    assert einzelne_gesellschaft(url, archiv, str(konfig)).name == "Datenbank GmbH"
    fehlt = str(tmp_path / "fehlt.yaml")
    leer = f"sqlite:///{tmp_path / 'leer.db'}"
    assert einzelne_gesellschaft(leer, archiv, fehlt).name == "standard"
    assert einzelne_gesellschaft(url, archiv, fehlt).name == "Datenbank GmbH"
    (tmp_path / "reg").mkdir()
    u = zwei_gesellschaften(tmp_path / "reg")
    version(u.db["b"], "mandant", {"name": "Anderer Name KG"})
    monkeypatch.setenv("ACCOUNTI_KONFIG", str(u.registry))
    dienste = dienste_aus_kontext(bestimme_kontext(None), url, archiv, str(konfig))
    try:
        assert dienste.gesellschaften["b"].name == "Beta Rahmen KG"
    finally:
        dienste.schliesse()


def test_serve_meldet_abweichung_ohne_werte(tmp_path, monkeypatch, caplog):
    """A43, D23 (aus Schritt 3 hierher, G-M3): ``serve`` nennt beim Start je
    Gesellschaft Anzahl und Namen der abweichenden Abschnitte — nie Werte (A116); dazu
    geänderte Standards (D6)."""
    from typer.testing import CliRunner

    from accounti.api import server
    from accounti.cli import app
    from accounti.einstellungen import pruefung
    from accounti.einstellungen.dienst import Bestaetigung, setze_feld
    from accounti.einstellungen.leser import DatenbankQuelle, mit_quelle
    from tests.gesellschaft_hilfe import zwei_gesellschaften

    u = zwei_gesellschaften(tmp_path)
    engine, fabrik = session_factory(u.db["a"])
    for ziel, wert in (
        ("mandant.bank.iban", "DE89370400440532013000"),
        ("mandant.rechnung.zahlungsziel_tage", 21),
    ):
        quelle = DatenbankQuelle(u.db["a"])
        with mit_quelle(quelle, u.config["a"]), fabrik() as s:
            setze_feld(
                s,
                u.config["a"],
                ziel,
                wert,
                person="erika",
                grund="Probe",
                quelle="cli",
                bestaetigung=Bestaetigung(k2=True, verfahren="ohne_benutzer"),
                berechtigte=lambda recht: None,
            )
            s.commit()
    engine.dispose()
    gestartet: list[object] = []
    monkeypatch.setattr(server, "starte", lambda *a: gestartet.append(a))
    for name in ("ACCOUNTI_DB", "ACCOUNTI_GESELLSCHAFT", "ACCOUNTI_SYSTEM_DB"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ACCOUNTI_KONFIG", str(u.registry))
    caplog.set_level(logging.DEBUG)
    r = CliRunner().invoke(app, ["serve"])
    assert r.exit_code == 0, r.output
    assert gestartet
    assert (
        "Einstellungen a: 1 Abschnitt weicht von der Datei ab (mandant) — es gilt die "
        "Datenbank; Einzelheiten: accounti einstellungen pruefen"
    ) in " ".join(r.output.split())
    assert "Einstellungen b:" not in r.output
    assert "Standards" not in r.output
    for wert in ("DE89370400440532013000", "21", "erika"):
        assert wert not in r.output and wert not in caplog.text
    jetzt = pruefung.standards()
    jetzt["kasse"]["konto"] = "9999"
    monkeypatch.setattr(pruefung, "standards", lambda: jetzt)
    r = CliRunner().invoke(app, ["serve"])
    assert r.exit_code == 0, r.output
    assert (
        "Einstellungen a: Standards seit dem letzten Festhalten geändert (kasse) — "
        "accounti db upgrade ausführen"
    ) in " ".join(r.output.split())
    assert "9999" not in r.output


def _serve_mit_registry(u, monkeypatch):  # noqa: ANN001, ANN202
    from typer.testing import CliRunner

    from accounti.api import server
    from accounti.cli import app

    gestartet: list[object] = []
    monkeypatch.setattr(server, "starte", lambda *a: gestartet.append(a))
    for name in ("ACCOUNTI_DB", "ACCOUNTI_GESELLSCHAFT", "ACCOUNTI_SYSTEM_DB"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ACCOUNTI_KONFIG", str(u.registry))
    return CliRunner().invoke(app, ["serve"]), gestartet


@pytest.mark.parametrize("fall", ["verzeichnis_fehlt", "keine_datenbank"])
def test_serve_startet_mit_unlesbarer_gesellschaft(tmp_path, monkeypatch, caplog, fall):
    """Prüfung P4b verhalten-2 (Plan Schritt 13): Ist die Datenbank einer Gesellschaft
    nicht lesbar (Volume nicht eingehängt, halb kopierte Datei), meldet die
    Startmeldung „nicht prüfbar“ — der Server startet trotzdem für alle
    Gesellschaften; die Meldung nennt weder Pfad noch Ursache."""
    from tests.gesellschaft_hilfe import zwei_gesellschaften

    u = zwei_gesellschaften(tmp_path)
    if fall == "verzeichnis_fehlt":
        weg = tmp_path / "volume-4711" / "b.db"
        text = u.registry.read_text(encoding="utf-8")
        u.registry.write_text(
            text.replace(f"'{u.db['b']}'", f"'sqlite:///{weg.as_posix()}'"),
            encoding="utf-8",
        )
    else:
        (tmp_path / "b.db").write_bytes(b"kein sqlite 4711 " * 512)
    caplog.set_level(logging.DEBUG)
    r, gestartet = _serve_mit_registry(u, monkeypatch)
    assert r.exit_code == 0, r.output
    assert gestartet
    ausgabe = " ".join(r.output.split())
    assert "Einstellungen b: nicht prüfbar — accounti einstellungen pruefen" in ausgabe
    assert "Einstellungen a:" not in ausgabe
    assert "accounti auf http://" in ausgabe
    for verraten in ("4711", "not a database", "nicht lesen", str(tmp_path)):
        assert verraten not in r.output and verraten not in caplog.text
    assert not (tmp_path / "volume-4711").exists()


@pytest.mark.parametrize(
    "fehler",
    [
        "EinstellungenNichtLesbar",
        "EinstellungsquelleFehlt",
        "OperationalError",
        "OSError",
        "KonfigurationError",
    ],
)
def test_einstellungsstand_nicht_pruefbar_ohne_ursache(tmp_path, monkeypatch, fehler):
    """Prüfung P4b verhalten-2: Jeder Lesefehler je Gesellschaft — aus dem
    Schnappschuss, ohne Bindung, aus SQLAlchemy (PostgreSQL kurz weg) oder dem
    Dateisystem — wird zu „nicht prüfbar“; die nächste Gesellschaft wird weiter
    geprüft, die Ursache (z. B. eine URL mit Kennwort) steht nicht in der Zeile."""
    from sqlalchemy.exc import OperationalError

    from accounti.api import server
    from accounti.api.dienste import dienste_aus_kontext
    from accounti.betrieb.kontext import bestimme_kontext
    from accounti.einstellungen import pruefung
    from accounti.einstellungen.dienst import halte_standards_fest
    from accounti.einstellungen.leser import EinstellungenNichtLesbar
    from accounti.konfiguration import KonfigurationError
    from tests.gesellschaft_hilfe import zwei_gesellschaften

    geheim = "postgresql://ich:kennwort-4711@db/b"
    ausnahme = {
        "EinstellungenNichtLesbar": EinstellungenNichtLesbar(geheim),
        "EinstellungsquelleFehlt": EinstellungsquelleFehlt(geheim),
        "OperationalError": OperationalError(geheim, {}, Exception(geheim)),
        "OSError": OSError(5, geheim),
        "KonfigurationError": KonfigurationError(geheim),
    }[fehler]
    u = zwei_gesellschaften(tmp_path)
    version(u.db["b"], "mandant", {"name": "Anderer Name KG"})
    engine, fabrik = session_factory(u.db["b"])
    with fabrik() as s:
        halte_standards_fest(s)
        s.commit()
    engine.dispose()
    echt = pruefung.standards_geaendert

    def standards_geaendert(s):  # noqa: ANN001, ANN202
        if str(s.get_bind().url).endswith("a.db"):
            raise ausnahme
        return echt(s)

    monkeypatch.setattr(pruefung, "standards_geaendert", standards_geaendert)
    monkeypatch.setenv("ACCOUNTI_KONFIG", str(u.registry))
    dienste = dienste_aus_kontext(bestimme_kontext(None), "", "", "")
    try:
        zeilen = server.einstellungsstand(dienste)
    finally:
        dienste.schliesse()
    assert zeilen == [
        "Einstellungen a: nicht prüfbar — accounti einstellungen pruefen",
        "Einstellungen b: 1 Abschnitt weicht von der Datei ab (mandant) — es gilt die "
        "Datenbank; Einzelheiten: accounti einstellungen pruefen",
    ]
    assert "4711" not in " ".join(zeilen)
