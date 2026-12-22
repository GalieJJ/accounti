"""Systemlage für „Einrichtung & Betrieb“ (Plan P2, D18, T17).

Was nicht in der Datenbank der Gesellschaft liegt: gesperrte Benutzer (Systemdatenbank),
der Schlüssel des Tresors (Umgebung) und — nur mit ``VERWALTEN`` gerechnet — die
Abschnitte, deren Datei von der Datenbank abweicht. Keine Namen, keine Werte (T17,
A116).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

LOG = logging.getLogger("accounti.uebersicht")


@dataclass(frozen=True)
class Systemlage:
    gesperrte: bool  # gibt es gesperrte Benutzer mit Rolle in der Gesellschaft?
    schluessel_fehlt: bool  # ACCOUNTI_SCHLUESSEL fehlt oder ist ungültig
    abweichungen: tuple[str, ...] = ()  # Abschnitte: Datei weicht ab (nur Namen)


def lade_systemlage(
    system: Session | None,
    gesellschaft: str,
    jetzt: datetime,
    pfad: str | Path | None,
    *,
    schluessel: Callable[[], object] | None = None,
) -> Systemlage:
    """``system``: Sitzung der Systemdatenbank (ohne eingerichtete Benutzer ``None``);
    ``pfad``: Konfiguration für die Abweichung Datei ↔ Datenbank — nur mit
    ``VERWALTEN`` angeben (D18). Ist der Stand der Einstellungen nicht lesbar, fehlt
    nur diese Meldung."""
    from accounti.bank.tresor import TresorError, lade_schluessel

    gesperrte = False
    if system is not None:
        from accounti.db.repo_auth import gibt_gesperrte

        gesperrte = gibt_gesperrte(system, gesellschaft, jetzt)
    try:
        (schluessel or lade_schluessel)()
        schluessel_fehlt = False
    except TresorError:
        schluessel_fehlt = True
    return Systemlage(gesperrte, schluessel_fehlt, _abweichungen(pfad))


def _abweichungen(pfad: str | Path | None) -> tuple[str, ...]:
    if pfad is None:
        return ()
    from accounti.einstellungen.leser import (
        EinstellungenNichtLesbar,
        EinstellungsquelleFehlt,
        KonfigurationError,
    )
    from accounti.einstellungen.pruefung import abweichungen

    try:
        return tuple(abweichungen(pfad))
    except (
        EinstellungenNichtLesbar,
        EinstellungsquelleFehlt,
        KonfigurationError,
        OSError,
    ) as fehler:
        LOG.warning(
            "Abweichung der Einstellungen nicht prüfbar (%s)", type(fehler).__name__
        )
        return ()
