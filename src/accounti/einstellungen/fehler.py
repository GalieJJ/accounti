"""Fehler beim Schreiben von Einstellungen (Baustein 10c, Paket P4b).

Alle sind ``KonfigurationError`` (Routen und Befehle fangen ihn schon) und tragen
``feld`` (Punktpfad mit Abschnitt, sonst der Abschnitt) und ``meldung`` ohne
CLI-Optionen — die CLI ergänzt ihren Weg, P5 zeigt die Meldung am Feld. Meldungen
nennen Pfade, nie Werte: Ein Wert kann ein Passwort oder eine IBAN sein (A116).
Ohne Importe aus Fachmodulen (wie der Leser).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from accounti.einstellungen.leser import KonfigurationError


class Einstellungsfehler(KonfigurationError):  # noqa: N818 — Basis der Fehler
    """Basis: eine Änderung ließ sich nicht speichern; nichts wurde geschrieben."""

    def __init__(self, feld: str, meldung: str) -> None:
        super().__init__(f"{feld}: {meldung}" if feld else meldung)
        self.feld = feld
        self.meldung = meldung


class KonfliktError(Einstellungsfehler):
    """Die Version, auf der die Änderung beruht, ist nicht mehr die aktuelle (A45)."""

    def __init__(
        self,
        abschnitt: str,
        erwartet: int,
        aktuell: int,
        von: str | None = None,
        am: datetime | None = None,
    ) -> None:
        wer = f" von {von}" if von else ""
        wann = f" am {am:%d.%m.%Y %H:%M}" if am is not None else ""
        super().__init__(
            abschnitt,
            f"inzwischen geändert — Version {aktuell}{wer}{wann}, die Änderung beruht "
            f"auf Version {erwartet}; neu laden und noch einmal ändern",
        )
        self.abschnitt = abschnitt
        self.erwartet = erwartet
        self.aktuell = aktuell
        self.von = von
        self.am = am


class FestgelegtError(Einstellungsfehler):
    """Der Abschnitt ist in der Datei festgelegt (Spec E2, AK26)."""


class BetriebsfeldError(Einstellungsfehler):
    """Ein Betriebswert (Pfad, Host, Port …) kommt nur aus Datei oder Umgebung (A42)."""


class PlatzhalterError(Einstellungsfehler):
    """Ein ``${…}``, das nicht so in der Datei steht (D7, Prüfbefund H1), bzw. ein
    anderer Wert an einem Blatt, das in der Datei ein Platzhalter ist (D7)."""


class GeheimnisImKlartextError(Einstellungsfehler):
    """Ein Geheimnis gehört nicht in die Einstellungen (D8)."""


class GesperrtError(Einstellungsfehler):
    """Ein Wert wirkte schon auf einen abgeschlossenen Zeitraum (A46 Teil 2, D15)."""

    def __init__(self, feld: str, zeitraum: str | None, grund: str) -> None:
        fuer = f" für {zeitraum}" if zeitraum else ""
        super().__init__(feld, f"gesperrt{fuer} – {grund}")
        self.zeitraum = zeitraum
        self.grund = grund


@dataclass(frozen=True)
class Feldfehler:
    """Ein Befund der Validierung an einem Feld (``feld`` mit Abschnitt)."""

    feld: str
    text: str
    art: str = "fehler"  # Fehlerart (Pydantic) bzw. „fehler“, „unbekannt“, „konto“
    lader: str | None = None
    # Stelle im Abschnitt (Schlüssel bzw. ("name", Wert) eines Listenelements, sonst
    # der Index) — für unbekannte Felder, die der Dienst entfernt
    stelle: tuple[Any, ...] = ()
    # Art „feldname“: der Datei-Schlüssel (Alias, Punktpfad), unter dem das Feld steht
    ziel: str | None = None

    def __str__(self) -> str:
        return f"{self.feld}: {self.text}" if self.feld else self.text


class ValidierungError(Einstellungsfehler):
    """Die Änderung ergäbe einen ungültigen Stand (A44, D16)."""

    def __init__(self, fehler: list[Feldfehler]) -> None:
        super().__init__("", "; ".join(str(f) for f in fehler))
        self.feld = fehler[0].feld if fehler else ""
        self.fehler = fehler


class BestaetigungNoetig(Einstellungsfehler):
    """Die Änderung trifft Felder der Stufe ``stufe`` (K2: Einmalcode, ab P5 auch der
    Verwaltungsmodus; Spec E6, A59) — ohne diese Bestätigung wird nichts gespeichert.
    ``felder`` nennt die Pfade, nie Werte."""

    def __init__(self, stufe: str, felder: list[str]) -> None:
        super().__init__(
            felder[0] if felder else "",
            f"braucht eine Bestätigung mit Einmalcode ({stufe}: {', '.join(felder)})",
        )
        self.stufe = stufe
        self.felder = felder


class AntragError(Einstellungsfehler):
    """Ein Antrag (K3, D11) lässt sich so nicht bestätigen oder ablehnen."""

    def __init__(self, antrag: int | None, meldung: str) -> None:
        super().__init__("", f"Antrag {antrag}: {meldung}" if antrag else meldung)
        self.antrag = antrag


class AntragVerfallenError(AntragError):
    """Der Antrag ist abgelaufen (7 Tage) oder veraltet (eine Basisversion ist nicht
    mehr die aktuelle). Der neue Status ist geschrieben (``flush``) — der Aufrufer
    committet ihn, damit der Antrag nicht offen bleibt."""

    def __init__(self, antrag: int, status: str, meldung: str) -> None:
        super().__init__(antrag, meldung)
        self.status = status
