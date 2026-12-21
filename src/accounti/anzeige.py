"""Deutsche Darstellung von Beträgen und Daten für Konsole, PDF und E-Mail — und
Freitext ohne Steuerzeichen fürs Terminal."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

# Zeichen, die ein Terminal steuern oder die Anzeige umordnen (Prüfung P4b sicher-1):
# C0 außer Tabulator und Zeilenumbruch (ESC leitet CSI-Folgen ein, ``\r`` springt an
# den Zeilenanfang), DEL, C1 (``\x9b`` ist CSI in einem Zeichen, ``\x85`` NEL), die
# Zeilen- und Absatztrenner U+2028/U+2029 (``str.splitlines``, YAML und manche
# Betrachter beginnen dort eine Zeile; Prüfung P4c sicher-4) und die
# Bidi-Steuerzeichen für Einbettung, Überschreibung und Isolierung
_STEUERND = "\x00-\x08\x0b-\x1f\x7f-\x9f\u2028\u2029‪-‮⁦-⁩"
STEUERZEICHEN = re.compile(f"[{_STEUERND}]")
_STEUERZEICHEN_UND_UMBRUCH = re.compile(f"[\t\n{_STEUERND}]")


def betrag_de(wert: Decimal | None) -> str:
    """``Decimal('1234.5')`` → ``1.234,50``; ``None`` → ``—``."""
    if wert is None:
        return "—"
    text = f"{wert.quantize(Decimal('0.01')):,.2f}"
    return text.replace(",", "§").replace(".", ",").replace("§", ".")


def datum_de(wert: date | None) -> str:
    return f"{wert:%d.%m.%Y}" if wert else "—"


def steuerzeichen(text: str) -> str | None:
    """Das erste Steuerzeichen in ``text`` als ``U+001B`` (nie der Text selbst) —
    ``None``, wenn keines darin steht. Tabulator und Zeilenumbruch sind erlaubt."""
    treffer = STEUERZEICHEN.search(text)
    return f"U+{ord(treffer.group()):04X}" if treffer else None


def _sichtbar(treffer: re.Match[str]) -> str:
    return treffer.group().encode("unicode_escape").decode("ascii")


def maskiere(text: str, *, zeilen: bool = False) -> str:
    """``text`` gefahrlos fürs Terminal: jedes Steuerzeichen als sichtbares Escape
    (``\\x1b``, ``\\u202e``) — für Freitext aus der Datenbank, der in einer Zeile
    steht, auch Tabulator und Zeilenumbruch; mit ``zeilen`` bleiben die stehen
    (Meldungen über mehrere Zeilen)."""
    muster = STEUERZEICHEN if zeilen else _STEUERZEICHEN_UND_UMBRUCH
    return muster.sub(_sichtbar, text)


def json_ohne_steuerzeichen(text: str) -> str:
    """JSON-Text (``ensure_ascii=False``) mit jedem Steuerzeichen als ``\\uXXXX`` —
    gleicher Inhalt, aber nichts, was ein Terminal steuert (``json.dumps`` maskiert
    nur C0)."""
    return STEUERZEICHEN.sub(lambda t: f"\\u{ord(t.group()):04x}", text)
