"""Meldestand eines Zeitraums nur aus der Datenbank (Baustein 10c P2, D7).

Übersicht, Fristenliste, ``/freigaben`` und der Freigaben-Zähler zeigen, wie weit eine
Meldung ist — ohne die Voranmeldung zu rechnen (A19). Je Meldeart lädt
``lade_geschichte`` Freigaben und Protokoll mit zwei Abfragen (ohne Datensatz-XML, T6);
``meldestand`` rechnet daraus rein, mit denselben Regeln wie ``offene_freigabe``:

- Eine erfolgreiche echte Übermittlung des Zeitraums: ``UEBERMITTELT``. Danach gegebene,
  unverbrauchte Freigaben sind eine Berichtigung (``berichtigung``, F15).
- Sonst gilt die jüngste unverbrauchte Freigabe; gezählt werden die Personen mit ihrem
  Werte-Hash. Mit dem (wirksamen) Vier-Augen-Schalter nur Freigaben mit Vermerk, zwei
  Personen nötig; ohne ihn eine Person — trägt die jüngste Freigabe aber den Vermerk,
  braucht sie trotzdem eine zweite (zweite Linie, P4c sicher-1).

„Freigegeben“ heißt: Eine vollständige Freigabe liegt vor. Ob die Werte noch stimmen,
prüfen erst ``/freigaben`` und ``ustva uebermitteln`` (``offene_freigabe``).
"""

from __future__ import annotations

import enum
import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from functools import cached_property

from sqlalchemy.orm import Session

from accounti.db.repo_elster import lade_freigaben, lade_uebermittlungen_kurz
from accounti.elster.freigabe import _mit_vermerk, _unverbrauchte
from accounti.models.elster import Freigabe, Meldeart, Modus, UebermittlungKurz
from accounti.steuer.zeitraum import Zeitraum, ZeitraumError

__all__ = [
    "Meldegeschichte",
    "Meldestand",
    "MeldestandInfo",
    "UebermittlungKurz",
    "lade_geschichte",
    "meldestand",
]


class Meldestand(str, enum.Enum):
    OFFEN = "offen"  # der Zeitraum läuft noch (bzw. ohne Meldeweg über accounti)
    VORBEREITET = "vorbereitet"  # abgelaufen, keine zählende Freigabe
    EINE_VON_ZWEI = "eine_von_zwei"  # „1 von 2 Freigaben“ (A125)
    FREIGEGEBEN = "freigegeben"
    UEBERMITTELT = "uebermittelt"
    IM_PORTAL = "im_portal"  # ZM und OSS: Abgabe im BZSt-Portal


@dataclass(frozen=True)
class Meldegeschichte:
    """Freigaben und Protokoll einer Meldeart, je einmal geladen."""

    art: Meldeart
    freigaben: tuple[Freigabe, ...]
    uebermittlungen: tuple[UebermittlungKurz, ...]

    @property
    def aktiv(self) -> bool:
        """Meldeweg über accounti (D6b): eine Freigabe oder eine echte Übermittlung,
        erfolgreich oder nicht; Prüf- und Testfall-Läufe zählen nicht."""
        return bool(self._zeitraeume)

    def erster_zeitraum(self) -> str | None:
        """Untergrenze für „überfällig“ (D6): der früheste Zeitraum mit Freigabe oder
        echter Übermittlung."""
        if not self._zeitraeume:
            return None
        return min(self._zeitraeume, key=lambda z: (self._zeitraeume[z].von, z))

    @cached_property
    def _zeitraeume(self) -> dict[str, Zeitraum]:
        texte = [f.zeitraum for f in self.freigaben] + [
            u.zeitraum for u in self.uebermittlungen if u.modus is Modus.ECHT
        ]
        gelesen: dict[str, Zeitraum] = {}
        for text in texte:
            try:
                gelesen[text] = Zeitraum.lies(text)
            except ZeitraumError:  # schreibt accounti nicht; zählt nicht als Grenze
                continue
        return gelesen

    @cached_property
    def _je_zeitraum(
        self,
    ) -> dict[str, tuple[list[Freigabe], list[UebermittlungKurz]]]:
        je: dict[str, tuple[list[Freigabe], list[UebermittlungKurz]]] = {}
        for f in sorted(self.freigaben, key=lambda f: f.zeitpunkt):
            je.setdefault(f.zeitraum, ([], []))[0].append(f)
        for u in self.uebermittlungen:
            if u.modus is Modus.ECHT:
                je.setdefault(u.zeitraum, ([], []))[1].append(u)
        return je


@dataclass(frozen=True)
class MeldestandInfo:
    """``personen``, ``zahllast`` (Kz 83), ``freigabe_am`` und ``freigabe_hash``
    gehören zur zählenden Freigabe — bei ``UEBERMITTELT`` zu der der Berichtigung,
    sonst leer."""

    stand: Meldestand
    personen: tuple[str, ...]
    zahllast: Decimal | None
    freigabe_am: datetime | None
    freigabe_hash: str | None
    berichtigung: Meldestand | None


def lade_geschichte(session: Session, art: Meldeart) -> Meldegeschichte:
    """Zwei Abfragen je Meldeart (T6): Freigaben und das Protokoll ohne Datensatz."""
    return Meldegeschichte(
        art,
        tuple(lade_freigaben(session, art)),
        tuple(lade_uebermittlungen_kurz(session, art)),
    )


def meldestand(
    geschichte: Meldegeschichte, zeitraum: str, *, vier_augen: bool
) -> MeldestandInfo:
    """Stand des Zeitraums; ``vier_augen`` ist der **wirksame** Schalter
    (``wirksamer_schalter``), ohne Standardwert (T1)."""
    freigaben, echte = geschichte._je_zeitraum.get(zeitraum, ([], []))
    offen = _unverbrauchte(freigaben, echte)
    abgaben = [u.zeitpunkt for u in echte if u.erfolgreich]
    if abgaben:
        letzte = max(abgaben)
        danach = [f for f in offen if f.zeitpunkt > letzte]
        stand, zaehlend = _zaehle(danach, vier_augen)
        if stand is Meldestand.VORBEREITET:
            return MeldestandInfo(Meldestand.UEBERMITTELT, (), None, None, None, None)
        return _info(Meldestand.UEBERMITTELT, zaehlend, berichtigung=stand)
    stand, zaehlend = _zaehle(offen, vier_augen)
    return _info(stand, zaehlend, berichtigung=None)


def _zaehle(
    offen: Sequence[Freigabe], vier_augen: bool
) -> tuple[Meldestand, list[Freigabe]]:
    """Wie ``offene_freigabe`` mit den Werten der jüngsten Freigabe als Soll."""
    if not offen:
        return Meldestand.VORBEREITET, []
    soll = offen[-1].inhalt_hash
    gleiche = [f for f in offen if f.inhalt_hash == soll]
    zwei = vier_augen or _mit_vermerk(gleiche[-1])  # zweite Linie
    zaehlend = [f for f in gleiche if not zwei or _mit_vermerk(f)]
    personen = dict.fromkeys(f.freigegeben_von for f in zaehlend)
    if not personen:
        return Meldestand.VORBEREITET, []
    if len(personen) >= (2 if zwei else 1):
        return Meldestand.FREIGEGEBEN, zaehlend
    return Meldestand.EINE_VON_ZWEI, zaehlend


def _info(
    stand: Meldestand, zaehlend: Sequence[Freigabe], *, berichtigung: Meldestand | None
) -> MeldestandInfo:
    if not zaehlend:
        return MeldestandInfo(stand, (), None, None, None, berichtigung)
    juengste = zaehlend[-1]
    return MeldestandInfo(
        stand=stand,
        personen=tuple(dict.fromkeys(f.freigegeben_von for f in zaehlend)),
        zahllast=_zahllast(juengste),
        freigabe_am=juengste.zeitpunkt,
        freigabe_hash=juengste.inhalt_hash,
        berichtigung=berichtigung,
    )


def _zahllast(f: Freigabe) -> Decimal | None:
    """Kz 83 aus den freigegebenen Werten (bei der Dauerfrist keine)."""
    try:
        werte = json.loads(f.werte)
        return Decimal(str(werte["83"])) if isinstance(werte, dict) else None
    except (ValueError, KeyError, InvalidOperation):
        return None
