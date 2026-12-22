"""Handbuch, CHANGELOG und Betriebsanleitung nennen die Oberfläche nach P2
(Gesamtprüfung GA-2, GA-7, GA-9)."""

from __future__ import annotations

from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parents[1]


def _text(name: str) -> str:
    """Der Text ohne Zeilenumbrüche (Suche über den Umbruch hinweg)."""
    return " ".join((WURZEL / name).read_text(encoding="utf-8").split())


@pytest.mark.parametrize(
    ("datei", "falsch", "richtig"),
    [
        (
            "docs/handbuch/08-steuern.md",
            "`vorbereitet` (Werte liegen vor)",
            "`vorbereitet` (Zeitraum abgelaufen, noch keine zählende Freigabe)",
        ),
        (
            "docs/handbuch/08-steuern.md",
            "Zeitraumwahl und dem Stand „1 von 2 Freigaben“",
            "Zeitraumwahl und dem Stand „wartet auf eine zweite Person“",
        ),
        (
            "docs/handbuch/11-weboberflaeche.md",
            "die Karte den Stand „1 von 2 Freigaben“",
            "die Karte den Stand „wartet auf eine zweite Person (freigegeben von …)“",
        ),
        (
            "docs/handbuch/11-weboberflaeche.md",
            "lehnt accounti ab (409) und zeigt ihn neu",
            "lehnt accounti ab (409); nach „Zurück“ steht der neue Stand da",
        ),
        (
            "docs/handbuch/11-weboberflaeche.md",
            "Lauf neu angezeigt (409)",
            "„Inzwischen geändert“ bei einer Freigabe (409)",
        ),
        (
            "docs/handbuch/11-weboberflaeche.md",
            "„Mein Konto“ → „Beträge verbergen“ blendet Beträge der Übersicht aus",
            "der Schalter auf der Übersicht oder „Mein Konto“",
        ),
        (
            "CHANGELOG.md",
            "Zahllast, Befunden und „1 von 2 Freigaben“",
            "Zahllast, Befunden und „wartet auf eine zweite Person“",
        ),
        (  # N-5: „danach“ bezog sich auf den übermittelten Zeitraum
            "docs/handbuch/11-weboberflaeche.md",
            "Sperrt danach ein Fehler die Abgabe",
            "„Werte geändert — neu freigeben“. Sperrt nach der Freigabe ein Fehler die "
            "Abgabe",
        ),
        (  # N-5: seit SI-7 entfallen bei gesperrter Datenbank auch die übrigen
            "CHANGELOG.md",
            "scheitert ein Zähler, fehlt nur seine Zahl (`zaehle`, D14). Der",
            "antwortet die Datenbank nicht (gesperrt, Zeitlimit), entfallen auch die "
            "übrigen",
        ),
    ],
)
def test_doku_nennt_was_die_seiten_zeigen(datei, falsch, richtig):
    """GA-7: Stand der Karte, Meldestand, 409 und „Beträge verbergen“; N-5."""
    text = _text(datei)
    assert falsch not in text
    assert richtig in text


@pytest.mark.parametrize(
    "falsch",
    [
        "Werte freigeben",
        "Fällige offene Posten",
        "Kennzahl „Offene Posten“",
        "Karte „Zahlungsläufe im Entwurf“",
        "zeigt die Zahl und Summe aller offenen Posten",
        "Zeitraum eingeben (`2026-09`",
    ],
)
def test_handbuch_ohne_die_oberflaeche_vor_p2(falsch):
    """GA-2: Kennzahlen und Posten der alten Übersicht und das alte Formular der
    Voranmeldung gibt es nicht mehr."""
    dateien = sorted((WURZEL / "docs" / "handbuch").glob("*.md"))
    assert dateien
    treffer = [d.name for d in dateien if falsch in _text(str(d.relative_to(WURZEL)))]
    assert treffer == []


def test_changelog_nennt_den_wegfall_der_alten_uebersicht():
    """GA-2, D21: Wer die offenen Posten bisher auf ``/`` sah, erfährt vom Wegfall und
    vom Ersatz."""
    text = _text("CHANGELOG.md")
    assert "Liste „Fällige offene Posten“ auf `/` entfallen" in text
    assert "`accounti opos liste`" in text


def test_betriebsanleitung_sagt_wie_tz_in_den_container_kommt():
    """GA-9: ``docker-compose.yml`` reicht nur aufgezählte Variablen durch; solange
    ``TZ`` nicht dazugehört (Q27), genügt ``.env`` nicht — das muss dastehen."""
    if "TZ:" in (WURZEL / "docker-compose.yml").read_text(encoding="utf-8"):
        return
    text = _text("docs/betrieb.md")
    absatz = text[text.index("**Zeitzone:**") : text.index("**Lasttest:**")]
    assert "genügt `.env` nicht" in absatz
    assert "`environment`" in absatz and "`TZ: Europe/Berlin`" in absatz
