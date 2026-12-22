"""``/freigaben`` für unterwegs (Spec 10c A126, AK101, A125; Plan P2, Schritt 13,
D8–D10, D14, D22): Lauf-Karten mit Angaben und zugeklappten Zahlungen, USt-VA-Karten
mit Werten (höchstens zwei, Vorrang ``?zeitraum=``), weitere als Zeilen, „Anderer
Zeitraum …“ zum Wählen, „Freigegeben, noch nicht übermittelt“, Dauerfrist als
Hinweis; der Werte-Hash (gesehener Inhalt) ergibt 409 ohne verbrauchten Code bzw.
nach dem Code mit verbrauchtem.
"""

from __future__ import annotations

import asyncio
import json
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from markupsafe import escape
from sqlalchemy import text as sql
from typer.testing import CliRunner

from accounti import i18n
from accounti.api.app import erstelle_app
from accounti.api.dienste import Dienste, einzelne_gesellschaft
from accounti.cli import app as cli
from accounti.db import session_factory
from accounti.db.repo_elster import lade_freigaben
from accounti.db.repository import speichere_buchung
from accounti.models.auth import Rolle
from accounti.models.elster import Meldeart
from tests.api_hilfe import (
    BASIS,
    Uhr,
    Webwelt,
    csrf,
    freigabe_hash,
    webwelt,
    werte_hash,
)
from tests.auth_hilfe import SCHLUESSEL, billige_hashes
from tests.gesellschaft_hilfe import zahlungslauf
from tests.meldestand_hilfe import T0, frei, gemeldet
from tests.test_cli_ustva import buchung, umgebung

T = datetime(2026, 10, 20, 9, 0)
ZAHLLAST_AUGUST = "2.145,18"  # tests/test_cli_ustva.py, handgerechnet


@pytest.fixture(autouse=True)
def _billig(monkeypatch):
    billige_hashes(monkeypatch)


# ---------------------------------------------------------------------------
# Welten: USt-VA (Galerie Muster, August gebucht) und Zahlungslauf (webwelt)
# ---------------------------------------------------------------------------


@dataclass
class Uwelt:
    web: Webwelt
    url: str
    konfig: str

    def mit(self, tun: Callable[[Any], Any]) -> Any:
        engine, fabrik = session_factory(self.url)
        try:
            with fabrik() as s:
                ergebnis = tun(s)
                s.commit()
                return ergebnis
        finally:
            engine.dispose()

    def gemeldet(self, zeitraum: str, art: Meldeart = Meldeart.USTVA) -> None:
        """Eine echte Abgabe: der Meldeweg über accounti ist aktiv (D6b)."""
        self.mit(lambda s: gemeldet(s, zeitraum, art=art))

    def buchen(self, netto: str = "100.00") -> None:
        """Eine Spätbuchung im August (Inland 19 %): die Werte ändern sich."""
        steuer = str((Decimal(netto) * Decimal("0.19")).quantize(Decimal("0.01")))
        self.mit(
            lambda s: speichere_buchung(s, buchung("1200", "8400", netto, 3, steuer))
        )

    def konfiguration(self, zeilen: str) -> None:
        """Zeilen im Abschnitt ``elster`` (der letzte der Konfiguration)."""
        with open(self.konfig, "a", encoding="utf-8") as datei:
            datei.write(zeilen)

    def angemeldet(self, name: str):  # noqa: ANN201
        return self.web.angemeldet(name)

    def freigaben(self, zeitraum: str) -> list:
        return self.mit(lambda s: list(lade_freigaben(s, Meldeart.USTVA, zeitraum)))


@pytest.fixture
def uwelt(tmp_path):
    url, konfig = umgebung(tmp_path)
    uhr = Uhr(T)
    g = einzelne_gesellschaft(url, str(tmp_path / "archiv"), konfig)
    dienste = Dienste(url, {g.kuerzel: g}, schluessel=lambda: SCHLUESSEL, uhr=uhr)
    web = Webwelt(None, dienste, uhr)  # type: ignore[arg-type]
    for name, rolle in (
        ("chef", Rolle.FREIGEBER),
        ("vize", Rolle.FREIGEBER),
        ("eva", Rolle.BUCHHALTER),
        ("bea", Rolle.BETRACHTER),
    ):
        web.person(name, rolle, gesellschaft="standard")
    return Uwelt(web, url, konfig)


@pytest.fixture
def lwelt(tmp_path):
    """Zwei Gesellschaften, in A der Zahlungslauf 1 (angelegt von eva, 111,00 €)."""
    (tmp_path / "l").mkdir()
    w = webwelt(tmp_path / "l", Uhr(T))
    w.person("freigeber", Rolle.FREIGEBER)
    w.person("zweite", Rolle.FREIGEBER)
    w.person("jan", Rolle.BUCHHALTER)
    w.person("bea", Rolle.BETRACHTER)
    zahlungslauf(w.umgebung, "a")
    return w


def _main(html: str) -> str:
    return html[html.index("<main") : html.index("</main>")]


def _karte(html: str, anker: str) -> str:
    """Die Karte (``section.karte``) bzw. Zeile mit ``id=anker`` bis zu ihrem Ende."""
    i = html.index(f'id="{anker}"')
    ende = "</section>" if html[:i].endswith('<section class="karte" ') else "</li>"
    return html[i : html.index(ende, i)]


def _karten_ids(html: str) -> list[str]:
    """USt-VA-Karten mit Werten im Abschnitt „Umsatzsteuer-Voranmeldung“."""
    teil = _abschnitt(html, "ustva-titel")
    return re.findall(r'<section class="karte" id="(ustva-[^"]+)"', teil)


def _zeilen_ids(html: str) -> list[str]:
    teil = _abschnitt(html, "ustva-titel")
    return re.findall(r'<li id="(ustva-[^"]+)"', teil)


def _abschnitt(html: str, titel_id: str) -> str:
    """Der Abschnitt mit der Überschrift ``titel_id`` bis zum nächsten Abschnitt."""
    i = html.index(f'aria-labelledby="{titel_id}"')
    naechster = html.find('<section class="abschnitt"', i)
    return html[i : naechster if naechster != -1 else len(html)]


def _angaben(karte: str) -> dict[str, str]:
    return {
        dt: re.sub(r"<[^>]+>", "", dd)
        for dt, dd in re.findall(r"<dt>([^<]+)</dt><dd>(.*?)</dd>", karte)
    }


def _zaehler(html: str) -> int | None:
    treffer = re.search(
        r'<a class="nav-eintrag" href="/freigaben"[^>]*>.*?'
        r'<span class="zaehler[^"]*">(\d+)<',
        html,
        re.S,
    )
    return int(treffer.group(1)) if treffer else None


def _hash_auf_karte(karte: str) -> str | None:
    treffer = re.search(r'name="werte_hash" value="([0-9a-f]{64})"', karte)
    return treffer.group(1) if treffer else None


def _ustva(w: Uwelt, name: str, zeitraum: str, **felder: str):  # noqa: ANN202
    """POST /freigaben/ustva mit dem Werte-Hash der Seite und frischem Code."""
    client = w.angemeldet(name)
    daten = {
        "csrf": csrf(client, "/freigaben"),
        "zeitraum": zeitraum,
        "werte_hash": werte_hash(client, zeitraum) or "",
        "einmalcode": w.web.code(name),
    }
    daten.update(felder)
    w.web.uhr.weiter(30)  # jeder Code nur einmal
    return client, client.post("/freigaben/ustva", data=daten)


def _zaehle(monkeypatch, modul: Any, name: str) -> list[int]:
    aufrufe: list[int] = []
    original = getattr(modul, name)

    def gezaehlt(*args: Any, **kwargs: Any) -> Any:
        aufrufe.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(modul, name, gezaehlt)
    return aufrufe


# ---------------------------------------------------------------------------
# Zahlungslauf
# ---------------------------------------------------------------------------


def test_lauf_karte_mit_angaben_und_aufklapper(lwelt):
    """D22: Kopf mit Nummer und Summe, Angaben, Zahlungen im zugeklappten Aufklapper,
    danach Prüfsumme, Codefeld und „Zahlungslauf freigeben“ (AK101)."""
    html = _main(lwelt.angemeldet("freigeber").get("/freigaben").text)
    karte = _karte(html, "lauf-1")
    assert karte.startswith(
        'id="lauf-1"><div class="karte-kopf"><h3 class="karte-titel">Zahlungslauf 1'
        "</h3>"
    )
    assert '<span class="betrag-wert">111,00\xa0€</span>' in karte.split("</div>")[0]
    angaben = _angaben(karte)
    assert angaben["Zahlungen"] == "1" and angaben["Angelegt von"] == "eva"
    assert angaben["Stand"] == "offen"
    assert re.fullmatch(r"\d\d\.\d\d\.\d{4}", angaben["Ausführung"])
    auf = karte.index('<details class="aufklapper aufklapper-karte">')
    details = karte[auf : karte.index("</details>")]
    assert "<summary>Zahlungen ansehen" in details
    assert "A-RE-1" in details and "Alpha Papier GmbH" in details
    nach = karte[karte.index("</details>") :]
    assert '<p class="neben">Freigegeben wird genau dieser Stand (Prüfsumme ' in nach
    assert 'name="einmalcode"' in nach
    assert (
        '<button type="submit" class="knopf knopf-primaer">Zahlungslauf freigeben'
        "</button>" in nach
    )


def test_vier_augen_wartet_auf_zweite_person_mit_namen(lwelt, uwelt):
    """D10, A125: Lauf und USt-VA nennen, wer schon freigegeben hat; die zweite Person
    hat das Formular."""
    pfad = lwelt.umgebung.config["a"]
    text = pfad.read_text(encoding="utf-8")
    pfad.write_text(text.replace("zahlung:\n", "zahlung:\n  vier_augen: true\n"))
    erster = lwelt.angemeldet("freigeber")
    daten = {
        "csrf": csrf(erster),
        "einmalcode": lwelt.personen["freigeber"].codes.pop(),
        "freigabe_hash": freigabe_hash(erster, 1),
    }
    assert erster.post("/freigaben/zahlungslauf/1", data=daten).status_code == 200
    html = _main(lwelt.angemeldet("zweite").get("/freigaben").text)
    karte = _karte(html, "lauf-1")
    assert _angaben(karte)["Stand"] == (
        "wartet auf eine zweite Person (freigegeben von freigeber)"
    )
    assert ">Zahlungslauf freigeben</button>" in karte

    uwelt.konfiguration("  vier_augen: true\n")
    uwelt.gemeldet("2026-07")
    _, r = _ustva(uwelt, "chef", "2026-08")
    assert r.status_code == 200, r.text
    html = _main(uwelt.angemeldet("vize").get("/freigaben").text)
    karte = _karte(html, "ustva-2026-08")
    assert _angaben(karte)["Stand"] == (
        "wartet auf eine zweite Person (freigegeben von chef)"
    )
    assert ">Voranmeldung freigeben</button>" in karte


def test_wer_schon_freigab_sieht_kein_formular(lwelt, uwelt):
    pfad = lwelt.umgebung.config["a"]
    text = pfad.read_text(encoding="utf-8")
    pfad.write_text(text.replace("zahlung:\n", "zahlung:\n  vier_augen: true\n"))
    erster = lwelt.angemeldet("freigeber")
    daten = {
        "csrf": csrf(erster),
        "einmalcode": lwelt.personen["freigeber"].codes.pop(),
        "freigabe_hash": freigabe_hash(erster, 1),
    }
    assert erster.post("/freigaben/zahlungslauf/1", data=daten).status_code == 200
    karte = _karte(_main(erster.get("/freigaben").text), "lauf-1")
    assert "<form" not in karte and 'name="einmalcode"' not in karte

    uwelt.konfiguration("  vier_augen: true\n")
    uwelt.gemeldet("2026-07")
    chef, r = _ustva(uwelt, "chef", "2026-08")
    assert r.status_code == 200, r.text
    karte = _karte(_main(chef.get("/freigaben").text), "ustva-2026-08")
    assert "<form" not in karte and _hash_auf_karte(karte) is None
    assert "wartet auf eine zweite Person (freigegeben von chef)" in karte


# ---------------------------------------------------------------------------
# USt-VA: Karten, Zeilen, Vorrang (D22, T2)
# ---------------------------------------------------------------------------


def test_ustva_karten_aus_der_fristenliste(uwelt):
    """D6: vorbereitete und „1 von 2“-Zeiträume aus der Fristenliste; kein
    übermittelter (Juli), kein laufender (Oktober)."""
    uwelt.konfiguration("  vier_augen: true\n")
    uwelt.gemeldet("2026-07")
    uwelt.mit(lambda s: frei(s, "2026-09", "vize", vermerk=True))
    html = _main(uwelt.angemeldet("chef").get("/freigaben").text)
    assert _karten_ids(html) == ["ustva-2026-08", "ustva-2026-09"]
    assert _zeilen_ids(html) == []
    assert 'id="ustva-2026-07"' not in html and 'id="ustva-2026-10"' not in html
    august = _karte(html, "ustva-2026-08")
    assert _angaben(august)["Stand"] == "vorbereitet"
    assert "Umsatzsteuer-Voranmeldung August 2026" in august
    assert f"{ZAHLLAST_AUGUST}\xa0€" in august  # Kopf: Zahllast (Kz 83)
    assert "überfällig seit 40 Tagen" in _angaben(august)["Frist"]
    september = _karte(html, "ustva-2026-09")
    assert _angaben(september)["Stand"] == (
        "wartet auf eine zweite Person (freigegeben von vize)"
    )


def test_hoechstens_zwei_karten_mit_werten_rest_als_zeilen(uwelt, monkeypatch):
    """T2: vier bereite Zeiträume — zwei Karten mit Werten (zwei Vorbereitungen), zwei
    Zeilen mit Link ``?zeitraum=``; Einträge = 4 = Zähler (D14)."""
    from accounti.elster import ustva

    uwelt.gemeldet("2026-05")
    aufrufe = _zaehle(monkeypatch, ustva, "bereite_vor")
    seite = uwelt.angemeldet("chef").get("/freigaben").text
    html = _main(seite)
    assert len(aufrufe) == 2
    assert _karten_ids(html) == ["ustva-2026-06", "ustva-2026-07"]
    assert _zeilen_ids(html) == ["ustva-2026-08", "ustva-2026-09"]
    zeile = _karte(html, "ustva-2026-08")
    assert 'href="/freigaben?zeitraum=2026-08#ustva-2026-08"' in zeile
    assert "Ansehen und freigeben" in zeile
    assert _zaehler(seite) == 4


def test_zeile_nennt_die_zahllast_laut_freigabe(uwelt):
    """Gesamtprüfung GA-6 (A16, D5): Der dritte bereite Zeitraum ist „1 von 2“ — seine
    Zeile nennt dieselbe Zahllast „laut Freigabe vom …“ wie die Übersicht, die auf
    diese Zeile verlinkt; ohne Freigabe steht kein Betrag da."""
    uwelt.konfiguration("  vier_augen: true\n")
    uwelt.gemeldet("2026-06")
    uwelt.mit(lambda s: frei(s, "2026-09", "vize", vermerk=True, zahllast="1987.65"))
    chef = uwelt.angemeldet("chef")
    start = _main(chef.get("/").text)
    assert 'href="/freigaben#ustva-2026-09"' in start and "1.987,65\xa0€" in start
    html = _main(chef.get("/freigaben").text)
    assert _zeilen_ids(html) == ["ustva-2026-09"]
    zeile = _karte(html, "ustva-2026-09")
    assert "Zahllast laut Freigabe vom 05.10.2026: 1.987,65\xa0€" in zeile
    html = _main(chef.get("/freigaben?zeitraum=2026-09").text)
    assert _zeilen_ids(html) == ["ustva-2026-08"]
    assert "laut Freigabe" not in _karte(html, "ustva-2026-08")


def test_zeitraum_parameter_hat_vorrang(uwelt):
    uwelt.gemeldet("2026-05")
    html = _main(uwelt.angemeldet("chef").get("/freigaben?zeitraum=2026-09").text)
    assert _karten_ids(html) == ["ustva-2026-09", "ustva-2026-06"]
    assert _zeilen_ids(html) == ["ustva-2026-07", "ustva-2026-08"]
    assert '<option value="2026-09" selected>' in html


def test_ustva_karte_werte_gleich_cli_json(uwelt):
    """T10: Kennziffern, Befunde und Werte-Hash der Karte gleich ``accounti ustva
    --json`` zum Stichtag der Web-Uhr.

    Umgestellt (Prüfung D, D-1): Die Befunde der Prüfregeln stehen im nachgeladenen
    Teil der Karte; Karte und Teil zusammen zeigen alle Befunde der CLI."""
    uwelt.gemeldet("2026-07")
    chef = uwelt.angemeldet("chef")
    html = _main(chef.get("/freigaben").text)
    karte = _karte(html, "ustva-2026-08")
    nachgeladen = chef.get(
        "/freigaben/ustva/2026-08/pruefregeln", headers={"HX-Request": "true"}
    ).text
    r = CliRunner().invoke(
        cli,
        [
            "ustva",
            "--stichtag",
            "2026-10-20",
            "--period",
            "2026-08",
            "--json",
            "--db",
            uwelt.url,
            "--config",
            uwelt.konfig,
        ],
    )
    assert r.exit_code == 0, r.output
    daten = json.loads(r.output)
    assert _hash_auf_karte(karte) == daten["werte_hash"]
    assert f'<code class="werte-hash">{daten["werte_hash"]}</code>' in karte
    for kz, wert in daten["kennziffern"].items():
        zeile = re.search(
            rf'data-label="Kz">{kz}</td>.*?data-label="Wert" class="zahl">([^<]+)</td>',
            karte,
            re.S,
        )
        assert zeile is not None, kz
        assert zeile.group(1) == i18n.betrag(Decimal(wert)), kz
    assert daten["befunde"]
    assert any(b["regel"] == "pruefung" for b in daten["befunde"])
    for b in daten["befunde"]:
        assert str(escape(b["text"])) in karte + nachgeladen, b


def test_pruefregel_warnung_auf_karte_und_in_cli_json(uwelt, monkeypatch):
    """T3, B22: ein Fehler einer Prüfregel ist auf der Karte und in der CLI eine
    Warnung; das Formular bleibt.

    Umgestellt (Prüfung D, D-1): Die Befunde der Prüfregeln lädt die Karte nach
    (``/freigaben/ustva/{zeitraum}/pruefregeln``, Block ``befunde``) — die Warnung
    steht im nachgeladenen Teil der Karte."""
    from accounti.models.pruefung import Schwere
    from accounti.pruefung import regeln

    def bericht(_k: object) -> SimpleNamespace:
        befund = SimpleNamespace(
            regel="beleg_fehlt", schwere=Schwere.FEHLER, text="Beleg fehlt zu Test"
        )
        return SimpleNamespace(befunde=[befund])

    monkeypatch.setattr(regeln, "fuehre_regeln_aus", bericht)
    uwelt.gemeldet("2026-07")
    chef = uwelt.angemeldet("chef")
    karte = _karte(_main(chef.get("/freigaben").text), "ustva-2026-08")
    satz = "Prüfbefund beleg_fehlt: Beleg fehlt zu Test"
    assert ">Voranmeldung freigeben</button>" in karte
    assert 'hx-get="/freigaben/ustva/2026-08/pruefregeln"' in karte
    teil = chef.get(
        "/freigaben/ustva/2026-08/pruefregeln", headers={"HX-Request": "true"}
    ).text
    # umgestellt (Plan P2, Schritt 14): Befunde der Fachschicht mit lang="de" (A112)
    assert f'<strong>Achtung:</strong> <span lang="de">{satz}</span>' in teil
    r = CliRunner().invoke(
        cli,
        [
            "ustva",
            "--stichtag",
            "2026-10-20",
            "--period",
            "2026-08",
            "--json",
            "--db",
            uwelt.url,
            "--config",
            uwelt.konfig,
        ],
    )
    befunde = json.loads(r.output)["befunde"]
    assert {"regel": "pruefung", "schweregrad": "warnung", "text": satz} in befunde
    assert json.loads(r.output)["freigabe_gesperrt"] is False


def test_freigegeben_nicht_uebermittelt_abschnitt(uwelt):
    """T4, F5: freigegeben, noch nicht übermittelt — eigener Abschnitt mit Zahllast
    „laut Freigabe vom …“, Personen und Befehl; nicht gezählt."""
    uwelt.gemeldet("2026-07")
    chef, r = _ustva(uwelt, "chef", "2026-08")
    assert r.status_code == 200, r.text
    seite = chef.get("/freigaben").text
    html = _main(seite)
    assert _karten_ids(html) == ["ustva-2026-09"]
    teil = _abschnitt(html, "freigegeben-titel")
    assert "Freigegeben, noch nicht übermittelt" in teil
    karte = _karte(teil, "ustva-2026-08")
    angaben = _angaben(karte)
    assert angaben["Zahllast laut Freigabe vom 20.10.2026"] == (
        f"{ZAHLLAST_AUGUST}\xa0€"
    )
    assert angaben["Freigegeben von"] == "chef"
    assert "<code>accounti ustva uebermitteln --period 2026-08</code>" in karte
    assert "Werte geändert" not in karte and "<form" not in karte
    assert _zaehler(seite) == 1


def test_sperrender_befund_nach_der_freigabe_statt_des_befehls(uwelt):
    """Gesamtprüfung FA-3: Nach der Freigabe kommt eine Erlösbuchung ohne
    Steuerschlüssel hinzu. Die Werte bleiben gleich, die Abgabe ist gesperrt — die
    Karte nennt den Befund statt des Befehls zum Übermitteln."""
    uwelt.gemeldet("2026-07")
    chef, r = _ustva(uwelt, "chef", "2026-08")
    assert r.status_code == 200, r.text
    befehl = "accounti ustva uebermitteln --period 2026-08"
    karte = _karte(_main(chef.get("/freigaben").text), "ustva-2026-08")
    assert befehl in karte and "Abgabe gesperrt" not in karte

    uwelt.mit(lambda s: speichere_buchung(s, buchung("1200", "8199", "500.00")))
    for adresse in ("/freigaben", "/freigaben?zeitraum=2026-08"):
        teil = _abschnitt(_main(chef.get(adresse).text), "freigegeben-titel")
        karte = _karte(teil, "ustva-2026-08")
        assert "Werte geändert" not in karte, adresse
        assert (
            "<strong>Achtung:</strong> Abgabe gesperrt — erst klären, dann übermitteln"
            in karte
        ), adresse
        assert re.search(
            r'<strong>Fehler:</strong> <span lang="de">[^<]*ohne Steuerschlüssel', karte
        ), adresse
        assert befehl not in karte and "<form" not in karte, adresse


def test_werte_geaendert_nach_freigabe_neu_freigeben(uwelt):
    """T4: nach der Freigabe eine Buchung — „Werte geändert — neu freigeben“ mit
    Formular; die neue Freigabe gilt."""
    uwelt.gemeldet("2026-07")
    chef, r = _ustva(uwelt, "chef", "2026-08")
    assert r.status_code == 200, r.text
    alt = uwelt.freigaben("2026-08")[0].inhalt_hash
    uwelt.buchen()
    teil = _abschnitt(_main(chef.get("/freigaben").text), "freigegeben-titel")
    karte = _karte(teil, "ustva-2026-08")
    assert "<strong>Achtung:</strong> Werte geändert — neu freigeben" in karte
    neu = _hash_auf_karte(karte)
    assert neu is not None and neu != alt
    _, r = _ustva(uwelt, "chef", "2026-08", werte_hash=neu)
    assert r.status_code == 200, r.text
    karte = _karte(_main(chef.get("/freigaben").text), "ustva-2026-08")
    assert "Werte geändert" not in karte


def test_eine_von_zwei_mit_geaenderten_werten_zeigt_erste_zahllast(uwelt):
    """F5, AK10: „1 von 2“ mit anderen Werten — die Zahl der Übersicht steht als „laut
    Freigabe vom … von …“ neben der Zahllast jetzt."""
    uwelt.konfiguration("  vier_augen: true\n")
    uwelt.gemeldet("2026-07")
    uwelt.mit(lambda s: frei(s, "2026-08", "vize", vermerk=True, zahllast="1987.65"))
    karte = _karte(
        _main(uwelt.angemeldet("chef").get("/freigaben").text), "ustva-2026-08"
    )
    assert f"{ZAHLLAST_AUGUST}\xa0€" in karte.split("</div>")[0]
    assert "laut Freigabe vom 05.10.2026 von vize: Zahllast 1.987,65\xa0€" in karte


def test_schalter_an_alte_freigabe_ohne_vermerk_bereit(uwelt):
    """T1, F4: Nach dem Einschalten zählt die alte Freigabe ohne Vermerk nicht — die
    Karte ist vorbereitet, mit Formular."""
    uwelt.konfiguration("  vier_augen: true\n")
    uwelt.gemeldet("2026-07")
    uwelt.mit(lambda s: frei(s, "2026-08", "vize"))
    karte = _karte(
        _main(uwelt.angemeldet("chef").get("/freigaben").text), "ustva-2026-08"
    )
    assert _angaben(karte)["Stand"] == "vorbereitet"
    assert ">Voranmeldung freigeben</button>" in karte


def test_ohne_meldeweg_keine_karte(uwelt):
    """D6b: noch nie über accounti gemeldet — keine Karte, keine Zeile; die Wahl
    „Anderer Zeitraum …“ bleibt."""
    seite = uwelt.angemeldet("chef").get("/freigaben").text
    html = _main(seite)
    assert _karten_ids(html) == [] and _zeilen_ids(html) == []
    assert "Keine Voranmeldung wartet auf Freigabe." in html
    assert "<summary>Anderer Zeitraum …" in html


def test_anderer_zeitraum_per_auswahl(uwelt):
    """D22: Auswahl der Voranmeldungszeiträume der letzten 24 Monate (wählen statt
    tippen); ``?zeitraum=`` zeigt ihn als erste Karte; ungültig 422 mit Fehlerliste."""
    uwelt.gemeldet("2026-07")
    chef = uwelt.angemeldet("chef")
    html = _main(chef.get("/freigaben").text)
    optionen = re.findall(r'<option value="([^"]+)"', html)
    assert len(optionen) == 24
    assert optionen[0] == "2026-10" and optionen[-1] == "2024-11"
    # umgestellt (Gesamtprüfung GA-7): die Karten der Voranmeldung stehen mit einem
    # Zahlungslauf unter ihm — das Formular springt zu ihrem Abschnitt und sagt es
    assert '<form method="get" action="/freigaben#ustva-titel"' in html
    assert 'id="ustva-titel"' in html
    assert (
        "die letzten 24 Monate; die Werte stehen danach als erste Karte im Abschnitt "
        "Umsatzsteuer-Voranmeldung" in html
    )
    html = _main(chef.get("/freigaben?zeitraum=2026-07").text)
    assert _karten_ids(html)[0] == "ustva-2026-07"
    for falsch in ("2026-13", "quatsch", "2024-10", "２０２６-09", "2026-Q3"):
        r = chef.get("/freigaben", params={"zeitraum": falsch})
        assert r.status_code == 422, falsch
        main = _main(r.text)
        assert 'class="hinweis hinweis-fehler fehlerliste"' in main, falsch
        assert '<a href="#zeitraum">' in main
        assert '<select id="zeitraum"' in main and 'aria-invalid="true"' in main
        assert '<details class="aufklapper aufklapper-linie" open>' in main


def _ohne_aufklapper(karte: str) -> str:
    """Was auf der Karte steht, ohne einen Aufklapper zu öffnen."""
    return re.sub(r"<details.*?</details>", "", karte, flags=re.S)


def test_betrag_im_kartenkopf_ist_beschriftet(uwelt):
    """Gesamtprüfung GA-5 (A126): Der Kopf der Karte sagt, was der Betrag ist —
    „Zahllast (Kz 83)“, bei Vorsteuerüberhang „Überschuss (Kz 83)“, ohne einen
    Aufklapper zu öffnen. Eine Nullmeldung ist kein Überschuss (N-6)."""

    def kopf(zeitraum: str = "2026-08") -> str:
        html = _main(uwelt.angemeldet("chef").get("/freigaben").text)
        karte = _karte(html, f"ustva-{zeitraum}")
        kopf = re.sub(r"<[^>]+>", " ", karte.split(">", 1)[1].split("</div>")[0])
        return " ".join(kopf.split())

    uwelt.gemeldet("2026-07")
    titel = "Umsatzsteuer-Voranmeldung August 2026"
    assert kopf() == f"{titel} Zahllast (Kz 83) {ZAHLLAST_AUGUST} €"
    assert kopf("2026-09") == (
        "Umsatzsteuer-Voranmeldung September 2026 Zahllast (Kz 83) 0,00 €"
    )
    uwelt.mit(
        lambda s: speichere_buchung(
            s, buchung("4930", "70001", "50000.00", 9, "9500.00")
        )
    )
    assert kopf() == f"{titel} Überschuss (Kz 83) −7.354,82 €"


def test_schon_uebermittelt_nennt_die_berichtigung(uwelt):
    """Gesamtprüfung GA-4: Ein schon übermittelter Zeitraum über „Anderer Zeitraum …“
    sagt vor dem Formular, dass eine Freigabe eine berichtigte Voranmeldung erzeugt,
    und ob sich die Zahllast geändert hat; der Knopf und die Karte danach nennen die
    Berichtigung."""
    hinweis = (
        "Dieser Zeitraum ist schon übermittelt — eine Freigabe erzeugt eine "
        "berichtigte Voranmeldung (Kz 10)."
    )
    gleich = "Eine Änderung der Zahllast liegt nicht vor."
    knopf = ">Berichtigte Voranmeldung freigeben</button>"
    uwelt.gemeldet("2026-07")
    chef = uwelt.angemeldet("chef")
    karte = _ohne_aufklapper(
        _karte(_main(chef.get("/freigaben").text), "ustva-2026-08")
    )
    assert hinweis not in karte and ">Voranmeldung freigeben</button>" in karte

    _, r = _ustva(uwelt, "chef", "2026-08")
    assert r.status_code == 200, r.text

    def abgeben(s: Any) -> None:
        freigabe = lade_freigaben(s, Meldeart.USTVA, "2026-08")[0]
        nach_der_freigabe = int((freigabe.zeitpunkt - T0).total_seconds() // 60) + 1
        gemeldet(s, "2026-08", freigabe, nach_der_freigabe)

    uwelt.mit(abgeben)
    adresse = "/freigaben?zeitraum=2026-08"
    karte = _ohne_aufklapper(_karte(_main(chef.get(adresse).text), "ustva-2026-08"))
    assert _angaben(karte)["Stand"] == "übermittelt"
    assert f"{hinweis} {gleich}" in karte
    assert knopf in karte and karte.index(hinweis) < karte.index("<form")
    # ohne Freigaberecht kein Formular, also auch kein Hinweis auf die Freigabe
    lesend = _main(uwelt.angemeldet("bea").get(adresse).text)
    assert hinweis not in _karte(lesend, "ustva-2026-08")

    # Werte geändert: die Warnung ``abgegeben_abweichend`` statt „keine Änderung“
    uwelt.buchen()
    karte = _ohne_aufklapper(_karte(_main(chef.get(adresse).text), "ustva-2026-08"))
    assert hinweis in karte and gleich not in karte and knopf in karte

    uwelt.web.uhr.weiter(300)
    _, r = _ustva(
        uwelt, "chef", "2026-08", werte_hash=werte_hash(chef, "2026-08") or ""
    )
    assert r.status_code == 200, r.text
    teil = _abschnitt(_main(chef.get("/freigaben").text), "freigegeben-titel")
    assert (
        '<h3 class="karte-titel">Berichtigung der Umsatzsteuer-Voranmeldung August 2026'
        in _karte(teil, "ustva-2026-08")
    )


def test_befund_fehler_sperrt_formular(uwelt):
    """T3: der laufende Monat über ``?zeitraum=`` — Befund ``zeitraum_laufend`` als
    Fehler, kein Formular."""
    uwelt.gemeldet("2026-07")
    html = _main(uwelt.angemeldet("chef").get("/freigaben?zeitraum=2026-10").text)
    karte = _karte(html, "ustva-2026-10")
    # umgestellt (Plan P2, Schritt 14): Befunde der Fachschicht mit lang="de" (A112)
    befund = '<span lang="de">Zeitraum 2026-10 ist noch nicht abgelaufen'
    assert f"<strong>Fehler:</strong> {befund}" in karte
    assert "<form" not in karte and _hash_auf_karte(karte) is None


def test_dauerfrist_nur_anzeige_mit_befehl(uwelt):
    """D5: Die Dauerfristverlängerung beantragt nur die CLI — ein Hinweis mit Befehl,
    kein Formular."""
    uwelt.web.uhr.jetzt = datetime(2027, 1, 15, 9, 0)
    uwelt.konfiguration("  dauerfristverlaengerung: {2026: true, 2027: true}\n")
    uwelt.gemeldet("2026", Meldeart.DAUERFRIST)
    html = _main(uwelt.angemeldet("chef").get("/freigaben").text)
    teil = _abschnitt(html, "hinweise-titel")
    zeile = _karte(teil, "dauerfrist-2027")
    assert "Dauerfristverlängerung 2027" in zeile
    assert "<code>accounti ustva dauerfrist --jahr 2027 --freigeben</code>" in zeile
    assert "<form" not in zeile


# ---------------------------------------------------------------------------
# Rechte, Zähler, leer
# ---------------------------------------------------------------------------


def test_betrachter_und_buchhalter_nur_lesbar(uwelt, lwelt):
    """D22: ohne Freigaberecht lesbar, mit Hinweis auf das Recht; kein Codefeld."""
    uwelt.gemeldet("2026-07")
    for name in ("bea", "eva"):
        html = _main(uwelt.angemeldet(name).get("/freigaben").text)
        karte = _karte(html, "ustva-2026-08")
        assert 'class="hinweis hinweis-info"' in karte, name
        assert "„Steuermeldungen freigeben“" in karte, name
        assert 'name="einmalcode"' not in html and '<form method="post"' not in html
    for name in ("bea", "jan"):
        html = _main(lwelt.angemeldet(name).get("/freigaben").text)
        karte = _karte(html, "lauf-1")
        assert "„Zahlungsläufe freigeben“" in karte, name
        assert 'name="einmalcode"' not in karte, name


def test_anzahl_eintraege_gleich_zaehler(lwelt):
    """D14: Karten plus Zeilen der wartenden Abschnitte = Zahl der Navigation."""
    engine, fabrik = session_factory(lwelt.umgebung.db["a"])
    with fabrik() as s:
        gemeldet(s, "2026-08")
        s.commit()
    engine.dispose()
    seite = lwelt.angemeldet("freigeber").get("/freigaben").text
    html = _main(seite)
    eintraege = re.findall(r'id="(lauf-\d+|ustva-[0-9Q-]+|dauerfrist-\d+)"', html)
    assert eintraege == ["lauf-1", "ustva-2026-09"]
    assert _zaehler(seite) == len(eintraege)


def test_leer(tmp_path):
    """AK54: ohne Lauf und ohne Meldeweg je ein Satz mit Link."""
    w = webwelt(tmp_path, Uhr(T))
    w.person("freigeber", Rolle.FREIGEBER)
    html = _main(w.angemeldet("freigeber").get("/freigaben").text)
    assert "Kein Zahlungslauf wartet auf Freigabe." in html
    assert 'href="/hilfe/freigaben#zahlungslauf"' in html
    assert "Keine Voranmeldung wartet auf Freigabe." in html
    assert '<a class="leer-aktion" href="/steuern/fristen">' in html


# ---------------------------------------------------------------------------
# POST /freigaben/ustva: gesehener Inhalt (D9), Proben (D8), Gleichlauf
# ---------------------------------------------------------------------------


def test_werte_geaendert_409_ohne_freigabe_und_ohne_codeverbrauch(uwelt):
    """T15: eine Buchung zwischen Anzeige und Absenden — 409 „Inzwischen geändert“,
    keine Freigabe, der Wiederherstellungscode bleibt unverbraucht."""
    uwelt.gemeldet("2026-07")
    chef = uwelt.angemeldet("chef")
    gesehen = werte_hash(chef, "2026-08")
    uwelt.buchen()
    code = uwelt.web.personen["chef"].codes.pop()
    daten = {
        "csrf": csrf(chef),
        "zeitraum": "2026-08",
        "werte_hash": gesehen,
        "einmalcode": code,
    }
    r = chef.post("/freigaben/ustva", data=daten)
    assert r.status_code == 409 and "<h1>Inzwischen geändert</h1>" in r.text
    assert "seit der Anzeige geändert" in r.text
    assert uwelt.freigaben("2026-08") == []
    daten["werte_hash"] = werte_hash(chef, "2026-08")
    r = chef.post("/freigaben/ustva", data=daten)
    assert r.status_code == 200, r.text  # derselbe Code gilt noch
    assert len(uwelt.freigaben("2026-08")) == 1


def _zurueck(html: str) -> str:
    treffer = re.search(r'<a href="([^"]+)">Zurück</a>', html)
    assert treffer is not None, html
    return treffer.group(1)


def test_zurueck_fuehrt_auf_die_karte_des_zeitraums(uwelt):
    """Gesamtprüfung N-4 (GA-7): Hilfe und Handbuch sagen „nach „Zurück“ stehen die
    neuen Werte da“ — auch für einen über „Anderer Zeitraum …“ gewählten Zeitraum, der
    ohne Wahl nicht auf ``/freigaben`` steht. Ebenso nach einem falschen Code; ein
    unverständlicher Zeitraum führt auf ``/freigaben``."""
    uwelt.gemeldet("2026-07")
    uwelt.gemeldet("2026-08")
    chef = uwelt.angemeldet("chef")
    assert 'id="ustva-2026-08"' not in chef.get("/freigaben").text
    seite = chef.get("/freigaben?zeitraum=2026-08").text
    gesehen = _hash_auf_karte(_karte(_main(seite), "ustva-2026-08"))
    assert gesehen is not None
    daten = {
        "csrf": csrf(chef, "/freigaben"),
        "zeitraum": "2026-08",
        "werte_hash": gesehen,
        "einmalcode": "falsch",
    }
    r = chef.post("/freigaben/ustva", data=daten)
    assert r.status_code == 403
    assert _zurueck(r.text) == "/freigaben?zeitraum=2026-08#ustva-2026-08"

    uwelt.buchen()
    r = chef.post("/freigaben/ustva", data=daten)
    assert r.status_code == 409 and "Inzwischen geändert" in r.text
    assert _zurueck(r.text) == "/freigaben?zeitraum=2026-08#ustva-2026-08"
    neu = _hash_auf_karte(
        _karte(_main(chef.get(_zurueck(r.text)).text), "ustva-2026-08")
    )
    assert neu is not None and neu != gesehen

    r = chef.post("/freigaben/ustva", data={**daten, "zeitraum": '"><b>2026-08'})
    assert r.status_code == 422 and _zurueck(r.text) == "/freigaben"


def test_ohne_werte_hash_409(uwelt):
    """D22: ``werte_hash`` ist Pflicht — ohne ihn 409 vor dem Code."""
    uwelt.gemeldet("2026-07")
    _, r = _ustva(uwelt, "chef", "2026-08", werte_hash="")
    assert r.status_code == 409 and "Inzwischen geändert" in r.text
    assert uwelt.freigaben("2026-08") == []


def test_werte_geaendert_nach_code_409_code_verbraucht(uwelt, monkeypatch):
    """D9, T15: Ändert eine Buchung die Werte zwischen Probe und Schreiben (nach dem
    Code), gilt 409 mit verbrauchtem Code — fail-closed, keine Freigabe."""
    from accounti.api.seiten import freigaben

    original = freigaben.bestaetige_einmalcode

    def mit_buchung(*args: Any, **kwargs: Any) -> Any:
        ergebnis = original(*args, **kwargs)
        uwelt.buchen("50.00")
        return ergebnis

    monkeypatch.setattr(freigaben, "bestaetige_einmalcode", mit_buchung)
    uwelt.gemeldet("2026-07")
    chef = uwelt.angemeldet("chef")
    code = uwelt.web.personen["chef"].codes.pop()
    daten = {
        "csrf": csrf(chef),
        "zeitraum": "2026-08",
        "werte_hash": werte_hash(chef, "2026-08"),
        "einmalcode": code,
    }
    r = chef.post("/freigaben/ustva", data=daten)
    assert r.status_code == 409 and "<h1>Inzwischen geändert</h1>" in r.text
    assert "neu laden und mit neuem Code freigeben" in r.text
    assert uwelt.freigaben("2026-08") == []
    monkeypatch.setattr(freigaben, "bestaetige_einmalcode", original)
    daten["werte_hash"] = werte_hash(chef, "2026-08")
    r = chef.post("/freigaben/ustva", data=daten)
    assert r.status_code == 403 and "Einmalcode" in r.text  # verbraucht


def test_post_proben_ohne_pruefregeln_schreiben_mit(uwelt, monkeypatch):
    """D8, T2: Die Proben vor dem Code laufen ohne Prüfregeln, das Schreiben mit — je
    erfolgreichem POST genau ein Aufruf; die Freigabe speichert die Hinweise der CLI."""
    from accounti.elster import ustva
    from accounti.elster.ustva import lade_vorbereitung
    from accounti.steuer.plausibilitaet import Schweregrad
    from accounti.steuer.zeitraum import Zeitraum

    uwelt.gemeldet("2026-07")
    chef = uwelt.angemeldet("chef")
    gesehen = werte_hash(chef, "2026-08")
    aufrufe = _zaehle(monkeypatch, ustva, "pruef_befunde")
    daten = {
        "csrf": csrf(chef),
        "zeitraum": "2026-08",
        "werte_hash": gesehen,
        "einmalcode": uwelt.web.code("chef"),
    }
    aufrufe.clear()
    r = chef.post("/freigaben/ustva", data=daten)
    assert r.status_code == 200, r.text
    assert len(aufrufe) == 1
    (f,) = uwelt.freigaben("2026-08")
    v = uwelt.mit(
        lambda s: lade_vorbereitung(
            s, Zeitraum.lies("2026-08"), uwelt.konfig, heute=T.date()
        )
    )
    erwartet = [
        f"{b.schweregrad.value}: {b.text}"
        for b in v.befunde
        if b.schweregrad is not Schweregrad.FEHLER
    ]
    assert json.loads(f.hinweise) == erwartet
    assert not any("hier nicht gelaufen" in h for h in erwartet)


def test_gleichlauf_ustva_freigabe_browser_und_cli(uwelt, tmp_path):
    """AK62-Muster: dieselbe Freigabe (Art, Zeitraum, Inhalts-Hash, Werte) über den
    Browser und ``accounti ustva freigeben``."""
    uwelt.gemeldet("2026-07")
    _, r = _ustva(uwelt, "chef", "2026-08")
    assert r.status_code == 200, r.text
    (web,) = uwelt.freigaben("2026-08")
    (tmp_path / "cli").mkdir()
    url, konfig = umgebung(tmp_path / "cli")
    ergebnis = CliRunner().invoke(
        cli,
        [
            "ustva",
            "freigeben",
            "--von",
            "chef",
            "--period",
            "2026-08",
            "--db",
            url,
            "--config",
            konfig,
        ],
    )
    assert ergebnis.exit_code == 0, ergebnis.output
    engine, fabrik = session_factory(url)
    with fabrik() as s:
        (cli_f,) = lade_freigaben(s, Meldeart.USTVA, "2026-08")
    engine.dispose()
    for feld in ("art", "zeitraum", "inhalt_hash", "werte", "freigegeben_von"):
        assert getattr(web, feld) == getattr(cli_f, feld), feld


# ---------------------------------------------------------------------------
# Prüfung des Abschnitts C (C-1 bis C-5)
# ---------------------------------------------------------------------------


def _lwelt_gemeldet(w: Webwelt, zeitraum: str) -> None:
    engine, fabrik = session_factory(w.umgebung.db["a"])
    with fabrik() as s:
        gemeldet(s, zeitraum)
        s.commit()
    engine.dispose()


def test_konfiguration_kaputt_lauf_bleibt_ustva_faellt_weg(lwelt, caplog):
    """C-1 (W76): Eine ungültige Fachkonfiguration (``KonfigurationError``) nimmt nur
    den USt-VA-Teil weg — fail-closed, ohne Karten, Zeilen und Formulare, mit einer
    Meldezeile ohne Ursache (die Ursache ins Protokoll). Die Lauf-Karte bleibt mit
    Formular und lässt sich im Browser freigeben; 200 statt 500."""
    _lwelt_gemeldet(lwelt, "2026-06")
    pfad = lwelt.umgebung.config["a"]
    with open(pfad, "a", encoding="utf-8") as datei:
        datei.write("ustid_pruefung:\n  max_alter_tage: kaputt4711\n")
    client = lwelt.angemeldet("freigeber")
    for adresse in ("/freigaben", "/freigaben?zeitraum=2026-07"):
        r = client.get(adresse)
        assert r.status_code == 200, (adresse, r.text)
        html = _main(r.text)
        karte = _karte(html, "lauf-1")
        assert ">Zahlungslauf freigeben</button>" in karte
        assert 'name="freigabe_hash"' in karte
        teil = _abschnitt(html, "ustva-titel")
        assert _karten_ids(html) == [] and _zeilen_ids(html) == []
        assert 'action="/freigaben/ustva"' not in html and "werte_hash" not in html
        assert 'class="hinweis hinweis-fehler"' in teil
        assert "Einstellungen nicht lesbar" in teil
        assert "Keine Voranmeldung wartet auf Freigabe." not in teil
        assert "kaputt4711" not in r.text and "max_alter_tage" not in r.text
    assert "KonfigurationError" in caplog.text
    daten = {
        "csrf": csrf(client),
        "einmalcode": lwelt.personen["freigeber"].codes.pop(),
        "freigabe_hash": freigabe_hash(client, 1),
    }
    r = client.post("/freigaben/zahlungslauf/1", data=daten)
    assert r.status_code == 200, r.text
    assert "Zahlungslauf 1 freigegeben von freigeber" in r.text


def test_alter_bereiter_zeitraum_zeilenlink_fuehrt_auf_die_freigabe(uwelt):
    """C-2 (W77, A16, D22): Jede Zeile führt auf ihre Freigabe — auch ein bereiter
    Zeitraum älter als 24 Monate (außerhalb der Auswahl) und ein freigegebener mit
    „Werte ansehen“. Die Auswahl zeigt weiter nur die 24 Monate; ein alter Zeitraum
    ohne Eintrag bleibt 422."""
    uwelt.gemeldet("2024-05")
    uwelt.mit(lambda s: frei(s, "2024-06", "vize"))
    chef = uwelt.angemeldet("chef")
    html = _main(chef.get("/freigaben").text)
    optionen = re.findall(r'<option value="([^"]+)"', html)
    assert len(optionen) == 24 and optionen[-1] == "2024-11"
    links = re.findall(r'href="/freigaben\?zeitraum=([0-9Q-]+)#ustva-\1"', html)
    alt = [z for z in links if z not in optionen]
    assert alt == ["2024-09", "2024-10", "2024-06"], links
    for zeitraum in alt:
        r = chef.get(f"/freigaben?zeitraum={zeitraum}")
        assert r.status_code == 200, (zeitraum, r.text)
        karte = _karte(_main(r.text), f"ustva-{zeitraum}")
        assert "Diesen Zeitraum gibt es hier nicht" not in r.text, zeitraum
        assert '<code class="werte-hash">' in karte, zeitraum
        if zeitraum != "2024-06":  # freigegeben: Werte ohne Formular
            assert ">Voranmeldung freigeben</button>" in karte, zeitraum
    for falsch in ("2024-05", "2024-04"):  # übermittelt bzw. vor dem Meldeweg
        assert chef.get(f"/freigaben?zeitraum={falsch}").status_code == 422, falsch


def _reihenfolge(html: str) -> list[str]:
    muster = r'<section class="abschnitt" aria-labelledby="([a-z]+)-titel"'
    return re.findall(muster, html)


def test_ohne_lauf_steht_ustva_zuerst(uwelt, lwelt):
    """C-3 (W78, A126, AK101): Ohne Zahlungslauf, aber mit USt-VA-Einträgen steht der
    Abschnitt USt-VA vor dem Leerzustand der Läufe — sonst schöbe der Leerblock Codefeld
    und Knopf der ersten Karte bei 390 × 844 aus dem ersten Bildschirm. Mit Lauf und
    ganz ohne Einträge bleibt die Reihenfolge des Plans (D22)."""
    uwelt.gemeldet("2026-07")
    html = _main(uwelt.angemeldet("chef").get("/freigaben").text)
    assert _reihenfolge(html) == ["ustva", "laeufe"]
    assert _karten_ids(html) == ["ustva-2026-08", "ustva-2026-09"]
    teil = _abschnitt(html, "laeufe-titel")
    assert "Kein Zahlungslauf wartet auf Freigabe." in teil
    assert 'href="/hilfe/freigaben#zahlungslauf"' in teil  # AK54: Satz mit Link
    _lwelt_gemeldet(lwelt, "2026-08")
    html = _main(lwelt.angemeldet("freigeber").get("/freigaben").text)
    assert _reihenfolge(html) == ["laeufe", "ustva"]
    assert _karten_ids(html) == ["ustva-2026-09"]


def test_lauf_freigabe_mit_der_uhr_der_dienste(lwelt):
    """C-4 (D23): Die Lauf-Freigabe prüft den Ausführungstag gegen die Uhr der
    Dienste, nicht gegen ``date.today()``: Steht die Uhr nach dem Ausführungstag, ist
    der Tag vergangen — 409, keine Freigabe, der Code bleibt unverbraucht."""
    from datetime import timedelta

    from accounti.db.repo_zahlung import lade_lauf
    from accounti.models.zahlung import LaufStatus

    engine, fabrik = session_factory(lwelt.umgebung.db["a"])
    try:
        with fabrik() as s:
            ausfuehrung = lade_lauf(s, 1).ausfuehrung
        lwelt.uhr.jetzt = datetime.combine(
            ausfuehrung + timedelta(days=1), datetime.min.time()
        ).replace(hour=9)
        client = lwelt.angemeldet("freigeber")
        code = lwelt.personen["freigeber"].codes.pop()
        daten = {
            "csrf": csrf(client),
            "einmalcode": code,
            "freigabe_hash": freigabe_hash(client, 1),
        }
        r = client.post("/freigaben/zahlungslauf/1", data=daten)
        assert r.status_code == 409, r.text
        assert "Vergangenheit" in r.text
        with fabrik() as s:
            assert lade_lauf(s, 1).status is LaufStatus.ENTWURF
        lwelt.uhr.jetzt = datetime.combine(ausfuehrung, datetime.min.time())
        daten["csrf"] = csrf(client)
        r = client.post("/freigaben/zahlungslauf/1", data=daten)
        assert r.status_code == 200, r.text  # derselbe Code gilt noch
    finally:
        engine.dispose()


def test_freigegebene_auf_der_seite_ohne_pruefregeln(uwelt, monkeypatch):
    """C-5 (D22, W68): Die freigegebene Karte zeigt ihre Werte ohne Prüfregeln.

    Umgestellt (Prüfung D, D-1): ``GET /freigaben`` ruft ``pruef_befunde`` gar nicht
    mehr — auch nicht für die bereite oder eine über ``?zeitraum=`` gewählte Karte;
    deren Befunde der Prüfregeln kommen nachgeladen."""
    from accounti.elster import ustva

    uwelt.gemeldet("2026-07")
    chef, r = _ustva(uwelt, "chef", "2026-08")
    assert r.status_code == 200, r.text
    aufrufe = _zaehle(monkeypatch, ustva, "pruef_befunde")
    html = _main(chef.get("/freigaben").text)
    assert _karten_ids(html) == ["ustva-2026-09"]
    teil = _abschnitt(html, "freigegeben-titel")
    assert '<code class="werte-hash">' in _karte(teil, "ustva-2026-08")
    assert "/pruefregeln" not in _karte(teil, "ustva-2026-08")  # Befunde: keine
    chef.get("/freigaben?zeitraum=2026-08")
    assert aufrufe == []


def test_pruefregeln_nachgeladen_nicht_beim_oeffnen(uwelt, monkeypatch):
    """Prüfung D, D-1 (Q25, N2): ``GET /freigaben`` lässt die Prüfregeln (Baustein 7)
    nicht laufen — Werte, Befunde der Voranmeldung, Codefeld und Knopf stehen
    sofort. Die Befunde der Prüfregeln lädt je Karte ein eigener Abruf nach
    (htmx ``load``, ``role="status"``); ohne JavaScript führt ein Link auf dieselbe
    Adresse, die dann eine ganze Seite mit Rückweg liefert. Der Hinweis „hier nicht
    gelaufen“ steht nicht auf der Karte."""
    from accounti.elster import ustva

    uwelt.gemeldet("2026-07")
    aufrufe = _zaehle(monkeypatch, ustva, "pruef_befunde")
    chef = uwelt.angemeldet("chef")
    karte = _karte(_main(chef.get("/freigaben").text), "ustva-2026-08")
    assert aufrufe == []
    adresse = "/freigaben/ustva/2026-08/pruefregeln"
    assert re.search(
        rf'<div class="nachladen" id="pruefregeln-2026-08" role="status" '
        rf'hx-get="{adresse}" hx-trigger="load" '
        rf'hx-sync="closest .seite:queue all" hx-swap="innerHTML">',
        karte,
    ), karte
    # zwei Karten laden nacheinander, nicht zugleich (Gesamtprüfung SI-2, GA-3)
    html = _main(chef.get("/freigaben").text)
    assert _karten_ids(html) == ["ustva-2026-08", "ustva-2026-09"]
    assert html.count('hx-sync="closest .seite:queue all"') == 2
    assert f'<a href="{adresse}">Befunde der Prüfregeln ansehen</a>' in karte
    assert "hier nicht gelaufen" not in karte
    assert ">Voranmeldung freigeben</button>" in karte

    teil = chef.get(adresse, headers={"HX-Request": "true"})
    assert teil.status_code == 200 and "<html" not in teil.text
    assert len(aufrufe) == 1
    assert "Prüfbefund steuerschluessel_konto" in teil.text  # Befund der Welt

    seite = chef.get(adresse)
    assert seite.status_code == 200 and "<html" in seite.text
    main = _main(seite.text)
    assert "<h1>Prüfregeln: Umsatzsteuer-Voranmeldung August 2026</h1>" in main
    assert "Prüfbefund steuerschluessel_konto" in main
    assert 'href="/freigaben?zeitraum=2026-08#ustva-2026-08"' in main

    # ohne Befund sagt der Teil es ausdrücklich (sonst sähe er aus wie nicht geladen)
    from accounti.pruefung import regeln

    monkeypatch.setattr(
        regeln, "fuehre_regeln_aus", lambda _k: SimpleNamespace(befunde=[])
    )
    teil = chef.get(adresse, headers={"HX-Request": "true"}).text
    assert "Prüfregeln ohne Befund im Zeitraum" in teil

    # Rechte wie die Seite (``LESEN``); ein unbekannter Zeitraum ist 422
    assert uwelt.angemeldet("bea").get(adresse).status_code == 200
    falsch = chef.get("/freigaben/ustva/2026-13/pruefregeln")
    assert falsch.status_code == 422
    assert "Diesen Zeitraum gibt es nicht" in falsch.text


def test_pruefregeln_nicht_geladen_steht_auf_der_karte(uwelt):
    """Gesamtprüfung N-1: Scheitert das Nachladen, muss es die Karte selbst sagen — den
    gemeinsamen ``#netzhinweis`` blendete der Abruf der nächsten Karte sofort wieder
    aus. Die Meldung steht verborgen in jeder Karte, ``accounti.js`` zeigt sie (das
    Verhalten im Browser: ``--ablaeufe`` der Browserprobe, „Prüfregeln nicht
    geladen“)."""
    from tests.design_hilfe import STATISCH

    uwelt.gemeldet("2026-07")
    html = _main(uwelt.angemeldet("chef").get("/freigaben").text)
    for zeitraum in ("2026-08", "2026-09"):
        karte = _karte(html, f"ustva-{zeitraum}")
        adresse = f"/freigaben/ustva/{zeitraum}/pruefregeln"
        assert re.search(
            r'<div data-nicht-geladen hidden><p class="meldezeile meldezeile-warn">.*?'
            r"<strong>Achtung:</strong> Befunde der Prüfregeln nicht geladen\. "
            rf'<a href="{adresse}">Befunde der Prüfregeln ansehen</a>',
            karte,
            re.S,
        ), karte
    skript = (STATISCH / "accounti.js").read_text(encoding="utf-8")
    for teil in ('".nachladen"', '"[data-nicht-geladen]"', "!nachladend(e)"):
        assert teil in skript, teil


def test_pruefregeln_nachgeladen_konfiguration_kaputt(uwelt, monkeypatch, caplog):
    """D-1 wie C-1 (W76): Ist die Fachkonfiguration ungültig, zeigt der nachgeladene
    Teil die Meldezeile „Einstellungen nicht lesbar“ — die Ursache nur als Typname im
    Protokoll."""
    from accounti import konfiguration
    from accounti.konfiguration import KonfigurationError

    def kaputt(_pfad: object) -> object:
        raise KonfigurationError("geheim: max_alter_tage kaputt")

    monkeypatch.setattr(konfiguration, "lade_buchhaltung", kaputt)
    r = uwelt.angemeldet("chef").get(
        "/freigaben/ustva/2026-08/pruefregeln", headers={"HX-Request": "true"}
    )
    assert r.status_code == 200
    assert "Einstellungen nicht lesbar — accounti einstellungen pruefen" in r.text
    assert "geheim" not in r.text and "geheim" not in caplog.text
    assert "KonfigurationError" in caplog.text


def _nachladen(client, zeitraum: str = "2026-08"):  # noqa: ANN001, ANN202
    return client.get(
        f"/freigaben/ustva/{zeitraum}/pruefregeln", headers={"HX-Request": "true"}
    )


def test_pruefregel_wirft_sperrt_nicht(uwelt, monkeypatch, caplog):
    """Gesamtprüfung FA-2, SI-3 (B22, D8): Wirft eine Prüfregel irgendeine Ausnahme,
    bleibt die Voranmeldung freigebbar — eine Warnung mit dem Typnamen auf der Karte
    und in den Hinweisen der Freigabe, die Meldung der Ausnahme nirgends. Vorher 500
    beim Nachladen und beim POST, mit verbrauchtem Code."""
    from accounti.pruefung import regeln

    def wirft(_k: object) -> object:
        raise PermissionError("geheim /pfad/zum/archiv")

    monkeypatch.setattr(regeln, "fuehre_regeln_aus", wirft)
    uwelt.gemeldet("2026-07")
    satz = "Prüfregeln (Baustein 7) nicht gelaufen (PermissionError)"
    r = _nachladen(uwelt.angemeldet("bea"))
    assert r.status_code == 200, r.text
    assert satz in r.text and "geheim" not in r.text
    _, r = _ustva(uwelt, "chef", "2026-08")
    assert r.status_code == 200, r.text
    (f,) = uwelt.freigaben("2026-08")
    assert f"warnung: {satz}" in "\n".join(json.loads(f.hinweise))
    assert "geheim" not in f.hinweise
    assert "PermissionError" in caplog.text and "geheim" not in caplog.text


@pytest.mark.parametrize("art", ["datenbank", "einstellungen", "quelle"])
def test_pruefregeln_datenbankfehler_bleibt_ein_fehler(uwelt, monkeypatch, art):
    """FA-2, SI-3: Ein Fehler der Datenbank (Sitzung unbrauchbar, gesperrt: 503) oder
    nicht lesbare Einstellungen (fail-closed) werden nicht zur Warnung."""
    from sqlalchemy.exc import OperationalError

    from accounti.einstellungen.leser import (
        EinstellungenNichtLesbar,
        EinstellungsquelleFehlt,
    )
    from accounti.pruefung import regeln

    fehler = {
        "datenbank": OperationalError("SELECT", {}, Exception("database is locked")),
        "einstellungen": EinstellungenNichtLesbar("nicht lesbar"),
        "quelle": EinstellungsquelleFehlt("kein Stand gebunden"),
    }[art]

    def wirft(_k: object) -> object:
        raise fehler

    monkeypatch.setattr(regeln, "fuehre_regeln_aus", wirft)
    r = _nachladen(uwelt.angemeldet("bea"))
    assert r.status_code == (503 if art == "datenbank" else 500)
    assert "nicht gelaufen" not in r.text


@pytest.mark.parametrize("art", ["abschnitt", "datei"])
def test_pruefregeln_abschnitt_pruefung_ungueltig_ohne_ursache(uwelt, caplog, art):
    """Gesamtprüfung FA-4, SI-6, ohne Attrappe: Ein ungültiger Abschnitt ``pruefung``
    bzw. eine fehlende Kontenrahmen-Datei zeigt weder im nachgeladenen Teil noch in
    den gespeicherten Hinweisen Serverpfad, Feld oder Ursache — nur den festen Text
    mit Verweis; der Typname steht im Protokoll."""
    inhalt = {
        "abschnitt": "  kleinbetrag_grenze: geheimwert4711\n",
        "datei": "  kontenrahmen_datei: /srv/geheim4711/skr.yaml\n",
    }[art]
    uwelt.konfiguration(f"pruefung:\n{inhalt}")
    uwelt.gemeldet("2026-07")
    satz = (
        "Prüfregeln (Baustein 7) nicht gelaufen: Einstellungen ungültig — accounti "
        "einstellungen pruefen, sonst accounti pruefen"
    )
    verraeter = (uwelt.konfig, "kleinbetrag_grenze", "kontenrahmen", "4711")
    r = _nachladen(uwelt.angemeldet("bea"))
    assert r.status_code == 200, r.text
    assert satz in r.text
    assert not [v for v in verraeter if v in r.text]
    _, r = _ustva(uwelt, "chef", "2026-08")
    assert r.status_code == 200, r.text
    (f,) = uwelt.freigaben("2026-08")
    assert f"warnung: {satz}" in json.loads(f.hinweise)
    assert not [v for v in verraeter if v in f.hinweise]
    assert "KonfigurationError" in caplog.text and "4711" not in caplog.text


def _prueflauf_langsam(monkeypatch) -> tuple[threading.Event, dict[str, int]]:  # noqa: ANN001
    """``pruef_befunde`` wartet auf das Ereignis; dazu Zähler."""
    from accounti.elster import ustva

    weiter = threading.Event()
    sperre = threading.Lock()
    zahl = {"aufrufe": 0, "laufend": 0, "hoechstens": 0}

    def langsam(*_a: Any, **_kw: Any) -> list[Any]:
        with sperre:
            zahl["aufrufe"] += 1
            zahl["laufend"] += 1
            zahl["hoechstens"] = max(zahl["hoechstens"], zahl["laufend"])
        weiter.wait(20)
        with sperre:
            zahl["laufend"] -= 1
        return []

    monkeypatch.setattr(ustva, "pruef_befunde", langsam)
    return weiter, zahl


async def _bis(bedingung: Callable[[], bool], sekunden: float = 10) -> None:
    ende = time.monotonic() + sekunden
    while not bedingung() and time.monotonic() < ende:
        await asyncio.sleep(0.02)


ABRUF = "/freigaben/ustva/2026-08/pruefregeln"


def test_pruefregeln_hoechstens_zwei_gleichzeitig(uwelt, monkeypatch):
    """Gesamtprüfung SI-2: Höchstens zwei nachgeladene Prüfläufe rechnen zugleich, die
    übrigen warten im Event-Loop — auch mit mehr Abrufen als Plätzen im gemeinsamen
    Threadpool (40) antwortet jede andere Seite. Am Ende sind alle da."""
    weiter, zahl = _prueflauf_langsam(monkeypatch)
    app = erstelle_app(uwelt.web.dienste)
    kopf = {
        "Cookie": "; ".join(
            f"{c.name}={c.value}" for c in uwelt.angemeldet("bea").cookies.jar
        ),
        "HX-Request": "true",
    }

    async def ablauf() -> tuple[int, list[int]]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url=BASIS, headers=kopf
        ) as c:
            abrufe = [asyncio.create_task(c.get(ABRUF)) for _ in range(45)]
            try:
                await _bis(lambda: zahl["laufend"] >= 2)
                konto = await asyncio.wait_for(c.get("/konto"), 10)
            finally:
                weiter.set()
            return konto.status_code, [
                r.status_code for r in await asyncio.gather(*abrufe)
            ]

    konto, status = asyncio.run(ablauf())
    assert konto == 200
    assert status == [200] * 45
    assert zahl == {"aufrufe": 45, "laufend": 0, "hoechstens": 2}


def test_pruefregeln_verlassene_seite_rechnet_nicht(uwelt, monkeypatch):
    """SI-2: Hat der Browser die Verbindung geschlossen, während sein Abruf auf einen
    Platz wartete, läuft der Prüflauf nicht mehr — verlassene und neu geladene Seiten
    verbrauchen keine Rechenzeit; der Platz wird frei."""
    weiter, zahl = _prueflauf_langsam(monkeypatch)
    app = erstelle_app(uwelt.web.dienste)
    kopf = {
        "Cookie": "; ".join(
            f"{c.name}={c.value}" for c in uwelt.angemeldet("bea").cookies.jar
        ),
        "HX-Request": "true",
    }

    async def huelle(scope: Any, receive: Any, send: Any) -> None:
        async def getrennt() -> dict[str, str]:
            return {"type": "http.disconnect"}  # so meldet es uvicorn

        verlassen = (b"x-verlassen", b"1") in scope["headers"]
        await app(scope, getrennt if verlassen else receive, send)

    async def ablauf() -> int:
        transport = httpx.ASGITransport(app=huelle)
        async with httpx.AsyncClient(
            transport=transport, base_url=BASIS, headers=kopf
        ) as c:
            laufend = [asyncio.create_task(c.get(ABRUF)) for _ in range(2)]
            await _bis(lambda: zahl["laufend"] == 2)
            verlassen = [
                asyncio.create_task(c.get(ABRUF, headers={"X-Verlassen": "1"}))
                for _ in range(5)
            ]
            danach = asyncio.create_task(c.get(ABRUF))
            await asyncio.sleep(0.3)
            weiter.set()
            await asyncio.gather(*laufend, *verlassen)
            return (await danach).status_code

    assert asyncio.run(ablauf()) == 200
    assert zahl["aufrufe"] == 3


def test_uebersicht_eine_zahlung_in_der_einzahl(lwelt):
    """C-6 (W79): Der Lauf mit einer Zahlung heißt auf ``/`` „1 Zahlung“ bzw.
    „1 payment“, nicht „1 Zahlungen“."""
    html = _main(lwelt.angemeldet("freigeber").get("/").text)
    assert "1 Zahlung · Ausführung" in html and "1 Zahlungen" not in html
    with lwelt.system() as s:
        s.execute(
            sql("UPDATE auth_benutzer SET sprache = 'en' WHERE name = 'freigeber'")
        )
        s.commit()
    html = _main(lwelt.angemeldet("freigeber").get("/").text)
    assert "1 payment · execution" in html and "1 payments" not in html


def test_angaben_der_karten_bleiben_paare_auf_dem_handy(lwelt, uwelt):
    """N1/AK101 (Schritt 17): Mit grobem Zeiger lag „Zahlungslauf freigeben“ bei
    390 × 844 px 6 px unter der unteren Leiste, weil die Angaben unter 40rem
    untereinander stehen (dt über dd, 240 px für vier Zeilen). Auf den Karten von
    /freigaben bleiben sie Paare (dt | dd): die Werte sind kurz (Datum, Zahl, Name,
    Stand)."""
    from tests.design_hilfe import css, selektoren, stilregeln

    lauf = _karte(_main(lwelt.angemeldet("freigeber").get("/freigaben").text), "lauf-1")
    assert '<dl class="angaben angaben-paare">' in lauf
    uwelt.gemeldet("2026-07")  # Meldeweg über accounti (D6b)
    seite = uwelt.angemeldet("chef").get("/freigaben").text
    ustva = _karte(_main(seite), "ustva-2026-08")
    assert '<dl class="angaben angaben-paare">' in ustva
    schmal = {}
    for s in stilregeln(css()):
        if "not all and (min-width: 40rem)" in " ".join(s.medien):
            for selektor in selektoren(s.regel.kopf):
                schmal.setdefault(selektor, {}).update(dict(s.regel.deklarationen))
    assert schmal[".angaben-paare"]["grid-template-columns"].startswith("fit-content(")
    assert schmal[".angaben-paare"]["gap"] != "0"
    assert schmal[".angaben-paare dd"]["margin-bottom"] == "0"
