"""Freigabe durch einen Menschen — nie automatisch.

Eine Steuererklärung wird abgegeben, nicht ausgelöst. Die Freigabe hält fest, wer welche
Werte wann freigegeben hat, und hängt am Hash genau dieser Werte: Ändert sich danach
eine Buchung im Zeitraum, passt sie nicht mehr. Eine Freigabe trägt genau eine
erfolgreiche Abgabe; Fehler in der Plausibilisierung sperren sie.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy.orm import Session

from accounti.db.repo_elster import (
    lade_freigaben,
    lade_uebermittlungen,
    speichere_freigabe,
)
from accounti.models.elster import Freigabe, Meldeart, Modus
from accounti.steuer.plausibilitaet import Befund, Schweregrad

if TYPE_CHECKING:
    from accounti.elster.ustva import Vorbereitung


class FreigabeError(RuntimeError):
    """Die Freigabe ist so nicht möglich."""


def inhalt(art: Meldeart, zeitraum: str, werte: dict[int, Any]) -> dict[str, Any]:
    return {
        "art": art.value,
        "zeitraum": zeitraum,
        "werte": {str(kz): str(w) for kz, w in sorted(werte.items())},
    }


def inhalt_hash(daten: dict[str, Any]) -> str:
    roh = json.dumps(daten, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(roh.encode()).hexdigest()


def ustva_inhalt(v: Vorbereitung) -> dict[str, Any]:
    return inhalt(Meldeart.USTVA, str(v.zeitraum), v.voranmeldung.formularwerte())


def gib_frei(
    session: Session,
    v: Vorbereitung,
    von: str,
    jetzt: datetime | None = None,
    *,
    vier_augen: bool,
) -> Freigabe:
    """Gibt die Voranmeldung frei; Fehler-Befunde sperren die Freigabe."""
    return speichere(
        session,
        Meldeart.USTVA,
        ustva_inhalt(v),
        von,
        v.befunde,
        jetzt,
        vier_augen=vier_augen,
    )


def speichere(
    session: Session,
    art: Meldeart,
    daten: dict[str, Any],
    von: str,
    befunde: Sequence[Befund] = (),
    jetzt: datetime | None = None,
    *,
    vier_augen: bool,
) -> Freigabe:
    """Speichert die Freigabe genau dieser Werte."""
    if not von.strip():
        raise FreigabeError("Wer gibt frei? Name angeben (--von)")
    fehler = [b.text for b in befunde if b.schweregrad is Schweregrad.FEHLER]
    if fehler:
        raise FreigabeError(f"Freigabe gesperrt: {'; '.join(fehler)}")
    gesehen = [
        f"{b.schweregrad.value}: {b.text}"
        for b in befunde
        if b.schweregrad is not Schweregrad.FEHLER
    ]
    freigabe = Freigabe(
        zeitpunkt=jetzt or datetime.now(),
        art=art,
        zeitraum=daten["zeitraum"],
        inhalt_hash=inhalt_hash(daten),
        werte=json.dumps(daten["werte"], ensure_ascii=False),
        freigegeben_von=von.strip(),
        hinweise=json.dumps(gesehen, ensure_ascii=False),
    )
    speichere_freigabe(session, freigabe)
    return freigabe


@dataclass(frozen=True)
class FreigabeStand:
    """Unverbrauchte Freigaben genau dieser Werte, älteste zuerst (für die Abgabe und
    die Anzeige „1 von 2 Freigaben“, P2)."""

    vier_augen: bool
    freigaben: tuple[Freigabe, ...]
    andere_offen: bool  # unverbrauchte Freigaben anderer Werte

    @property
    def personen(self) -> tuple[str, ...]:
        """Wer freigegeben hat — jede Person einmal, in der Reihenfolge der Freigabe."""
        return tuple(dict.fromkeys(f.freigegeben_von for f in self.freigaben))

    @property
    def freigegeben(self) -> bool:
        return len(self.personen) >= (2 if self.vier_augen else 1)

    @property
    def fehlt_zweite(self) -> bool:
        """Vier-Augen-Prinzip: eine Person hat freigegeben, die zweite fehlt."""
        return self.vier_augen and len(self.personen) == 1


def stand_der_freigaben(
    session: Session,
    art: Meldeart,
    zeitraum: str,
    daten: dict[str, Any],
    *,
    vier_augen: bool,
) -> FreigabeStand:
    alle = lade_freigaben(session, art, zeitraum)
    verbraucht = {
        u.freigabe_id
        for u in lade_uebermittlungen(session, art, zeitraum, Modus.ECHT)
        if u.erfolgreich
    }
    soll = inhalt_hash(daten)
    offen = [f for f in alle if f.id not in verbraucht]
    return FreigabeStand(
        vier_augen=vier_augen,
        freigaben=tuple(f for f in offen if f.inhalt_hash == soll),
        andere_offen=any(f.inhalt_hash != soll for f in offen),
    )


def offene_freigabe(
    session: Session,
    art: Meldeart,
    zeitraum: str,
    daten: dict[str, Any],
    *,
    vier_augen: bool,
) -> Freigabe:
    """Unverbrauchte Freigabe genau dieser Werte — sonst ein klarer Fehler."""
    stand = stand_der_freigaben(session, art, zeitraum, daten, vier_augen=vier_augen)
    if stand.freigaben:
        return stand.freigaben[-1]
    if stand.andere_offen:
        msg = (
            f"Die Werte für {zeitraum} haben sich seit der Freigabe geändert — "
            "erneut prüfen und freigeben"
        )
    else:
        msg = f"{art.value} {zeitraum} ist nicht freigegeben (accounti ustva freigeben)"
    raise FreigabeError(msg)
