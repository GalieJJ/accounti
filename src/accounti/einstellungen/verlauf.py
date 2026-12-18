"""Verlauf der Einstellungen (Baustein 10c, Paket P4b; Spec A49, A51).

Je Version die Felder, die sich gegenüber der vorigen Version desselben Abschnitts
geändert haben (Punktpfade wie im Journal, A40), mit Person, Grund und Quelle. Version 1
zeigt ihren ganzen Inhalt (alt ist leer). Geheimnisse stehen nie in einer Version (D8);
ein Geheimfeld fiele trotzdem heraus — der Verlauf ist Teil der Verfahrensdokumentation
und kann weitergegeben werden.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from accounti.db.repo_einstellungen import lade_versionen
from accounti.einstellungen.inventar import GEHEIMFELDER
from accounti.einstellungen.pruefung import flach
from accounti.models.einstellungen import Feldaenderung, Versionsdiff

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

_FEHLT = object()


def _geheim(abschnitt: str, feld: str) -> bool:
    voll = f"{abschnitt}.{feld}"
    return any(voll == g or voll.startswith(f"{g}.") for g in GEHEIMFELDER)


def _wert(wert: Any) -> Any:
    return None if wert is _FEHLT else wert


def verlauf(
    s: Session, abschnitt: str | None = None, *, bis: datetime | None = None
) -> list[Versionsdiff]:
    """Die Versionen (eines Abschnitts bzw. aller) bis ``bis`` als Feldänderungen
    alt → neu, nach Abschnitt und Nummer."""
    vorige: dict[str, dict[str, Any]] = {}
    ergebnis: list[Versionsdiff] = []
    for v in lade_versionen(s, abschnitt, bis):
        alt = vorige.get(v.abschnitt, {})
        neu = flach(v.daten)
        felder = sorted(set(alt) | set(neu))
        aenderungen = [
            Feldaenderung(
                feld=feld,
                alt=_wert(alt.get(feld, _FEHLT)),
                neu=_wert(neu.get(feld, _FEHLT)),
            )
            for feld in felder
            if alt.get(feld, _FEHLT) != neu.get(feld, _FEHLT)
            and not _geheim(v.abschnitt, feld)
        ]
        ergebnis.append(
            Versionsdiff(
                abschnitt=v.abschnitt,
                version=v.version,
                erstellt_am=v.erstellt_am,
                person=v.person,
                grund=v.grund,
                quelle=v.quelle,
                antrag_id=v.antrag_id,
                aenderungen=aenderungen,
            )
        )
        vorige[v.abschnitt] = neu
    return ergebnis
