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
    ],
)
def test_doku_nennt_was_die_seiten_zeigen(datei, falsch, richtig):
    """GA-7: Stand der Karte, Meldestand, 409 und „Beträge verbergen“."""
    text = _text(datei)
    assert falsch not in text
    assert richtig in text
