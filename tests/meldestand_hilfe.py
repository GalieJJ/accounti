"""Freigaben und Übermittlungsprotokoll für die Tests von Meldestand und Fristenliste
(Plan P2, Schritt 2): über ``speichere`` bzw. ``speichere_uebermittlung``."""

from __future__ import annotations

import itertools
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from accounti.db.repo_elster import speichere_uebermittlung
from accounti.elster.freigabe import inhalt, speichere
from accounti.models.elster import Freigabe, Meldeart, Modus, Uebermittlung

T0 = datetime(2026, 10, 5, 9, 0)
_NR = itertools.count(1)


def daten(
    zeitraum: str, zahllast: str = "1200.00", art: Meldeart = Meldeart.USTVA
) -> dict[str, Any]:
    return inhalt(art, zeitraum, {81: "10000", 83: zahllast})


def frei(
    s: Session,
    zeitraum: str,
    von: str,
    minute: int = 0,
    *,
    vermerk: bool = False,
    zahllast: str = "1200.00",
    art: Meldeart = Meldeart.USTVA,
) -> Freigabe:
    """Eine Freigabe; ``vermerk``: unter dem Vier-Augen-Prinzip (A125)."""
    return speichere(
        s,
        art,
        daten(zeitraum, zahllast, art),
        von,
        (),
        T0 + timedelta(minutes=minute),
        vier_augen=vermerk,
    )


def gemeldet(
    s: Session,
    zeitraum: str,
    freigabe: Freigabe | None = None,
    minute: int = 30,
    *,
    modus: Modus = Modus.ECHT,
    erfolgreich: bool = True,
    art: Meldeart = Meldeart.USTVA,
) -> Uebermittlung:
    """Ein Eintrag im Übermittlungsprotokoll (standardmäßig eine echte Abgabe)."""
    nr = next(_NR)
    u = Uebermittlung(
        nr=nr,
        zeitpunkt=T0 + timedelta(minutes=minute),
        art=art,
        zeitraum=zeitraum,
        modus=modus,
        weg="eric",
        freigabe_id=freigabe.id if freigabe is not None else None,
        datensatz="<datensatz-xml/>",
        datensatz_hash="h",
        erfolgreich=erfolgreich,
        ergebnis="",
        pruefbericht="{}",
        aufbewahren_bis=date(2037, 12, 31),
        hash=f"hash-{nr}",
    )
    speichere_uebermittlung(s, u)
    return u
