"""Freitext ohne Steuerzeichen fürs Terminal (``accounti.anzeige``, Prüfung P4b
sicher-1)."""

from __future__ import annotations

import json

import pytest

from accounti.anzeige import json_ohne_steuerzeichen, maskiere, steuerzeichen


@pytest.mark.parametrize(
    ("text", "zeichen"),
    [
        ("a\x1b[2Jb", "U+001B"),
        ("a\rb", "U+000D"),
        ("a\x00b", "U+0000"),
        ("a\x7fb", "U+007F"),
        ("a\x85b", "U+0085"),
        ("a\x9bb", "U+009B"),
        ("a‪b", "U+202A"),
        ("a‮b", "U+202E"),
        ("a⁦b", "U+2066"),
        ("a⁩b", "U+2069"),
        # Zeilen- und Absatztrenner: ``str.splitlines`` und manche Betrachter
        # beginnen dort eine neue Zeile (Prüfung P4c sicher-4)
        ("a\u2028b", "U+2028"),
        ("a\u2029b", "U+2029"),
        ("Zeile\nmit\tTab, äöü ß €   ​  ", None),
    ],
)
def test_steuerzeichen(text, zeichen):
    assert steuerzeichen(text) == zeichen


def test_maskiere():
    assert maskiere("Grund\x1b[5A\r‮X\x9b") == "Grund\\x1b[5A\\r\\u202eX\\x9b"
    assert maskiere("Zeile 1\nZeile 2\tTab") == "Zeile 1\\nZeile 2\\tTab"
    assert maskiere("Zeile 1\nZeile 2\tTab", zeilen=True) == "Zeile 1\nZeile 2\tTab"
    assert maskiere("a\x1bb\n", zeilen=True) == "a\\x1bb\n"
    assert maskiere("Größe – „Text“ €") == "Größe – „Text“ €"
    # NEL, Zeilen- und Absatztrenner auch mit ``zeilen`` (kein Umbruch des Textes)
    for zeilen in (False, True):
        assert (
            maskiere("Umzug\u2028# Titel\u2029- Punkt\x85Ende", zeilen=zeilen)
            == "Umzug\\u2028# Titel\\u2029- Punkt\\x85Ende"
        )


def test_json_ohne_steuerzeichen_bleibt_gleicher_inhalt():
    daten = {"grund": "a\x1b\x7f\x9b‮⁦b äöü\u2028\u2029", "n": [1, "\n"]}
    text = json_ohne_steuerzeichen(json.dumps(daten, ensure_ascii=False))
    assert steuerzeichen(text) is None
    assert "\u2028" not in text and "\u2029" not in text
    assert "äöü" in text
    assert json.loads(text) == daten
