"""Einstellungen der Übersicht (Plan P2, D1, D21a; W18).

``Uebersichtseinstellungen`` liest die Abschnitte erst, wenn eine Karte sie braucht —
je Abschnitt einmal, im gebundenen Stand des Aufrufs (Web: der Anfrage, CLI: des
Befehls). Ist der Stand nicht lesbar, scheitert so nur die Karte, die ihn braucht
(``EinstellungenNichtLesbar``/``EinstellungsquelleFehlt``, D21a); die Fristwerte
hängen vom Fenster der Fristenliste ab, das erst die Geschichte der Datenbank kennt.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, Any, TypeVar, cast

if TYPE_CHECKING:
    from accounti.aufgaben.einstellungen import AufgabenEinstellungen
    from accounti.steuer.fristenliste import Fristwerte
    from accounti.zahlung.konfiguration import ZahlungEinstellungen

T = TypeVar("T")


class Uebersichtseinstellungen:
    """Aufgaben, Zahlung, Fristwerte und Beginn des Wirtschaftsjahres aus ``pfad``."""

    def __init__(self, pfad: str | Path) -> None:
        self.pfad = Path(pfad)
        self._gelesen: dict[object, Any] = {}

    def _lies(self, was: object, funktion: Callable[[], T]) -> T:
        """Einmal je ``was`` lesen; ein Fehler wird nicht gemerkt."""
        if was not in self._gelesen:
            self._gelesen[was] = funktion()
        return cast("T", self._gelesen[was])

    def aufgaben(self) -> AufgabenEinstellungen:
        from accounti.aufgaben.einstellungen import lade_aufgaben_einstellungen

        return self._lies("aufgaben", lambda: lade_aufgaben_einstellungen(self.pfad))

    def zahlung(self) -> ZahlungEinstellungen:
        from accounti.zahlung.konfiguration import lade_zahlung

        return self._lies("zahlung", lambda: lade_zahlung(self.pfad))

    def fristwerte(self, jahre: Iterable[int]) -> Fristwerte:
        from accounti.steuer.fristenliste import fristwerte

        auswahl = tuple(sorted(set(jahre)))
        return self._lies(
            ("fristwerte", auswahl), lambda: fristwerte(self.pfad, auswahl)
        )

    def wj_beginn(self) -> date | None:
        """``datev.wirtschaftsjahr_beginn`` (nur dieses Feld, Jahresabschluss D20)."""
        from accounti.abschluss.konfiguration import lade_wirtschaftsjahr_beginn

        return self._lies("wj_beginn", lambda: lade_wirtschaftsjahr_beginn(self.pfad))
