"""Übersicht „Heute zu tun“ (Baustein 10c P2, A12–A20; Plan D1–D6a, D11a, D16–D21a).

Die Fachfunktion der Startseite und von ``accounti uebersicht`` (Gleichlauf, A20): je
Karte die offenen Einträge, jede Zahl mit ihrem Ziel (A16), sortiert nach
Dringlichkeit und Tabelle A13 (A14). Sie rechnet nichts Teures (A19): keine
Voranmeldung, keine Prüfregeln, keine Salden.

- ``lade_uebersicht(s, rechte, heute, einstellungen, *, person, ziele, system, jetzt)``
  — die Karten kommen aus ``karten.KARTEN``; eine Karte entsteht nur, wenn ihr Ziel in
  ``ziele`` registriert ist und die Person ihr Recht hat (A15, A16).
- Texte sind msgids (``%(name)s``-Platzhalter, Werte in ``Eintrag.werte``): die
  Oberfläche übersetzt, die CLI zeigt sie deutsch.
- Sind die Einstellungen nicht lesbar (D21a), fehlen nur die Karten, die sie brauchen;
  ``einstellungen_lesbar`` ist dann falsch und es gibt kein „Alles erledigt“.
"""

from __future__ import annotations

import enum
import re
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from functools import lru_cache
from typing import TYPE_CHECKING, Any, Literal

from accounti.i18n import N_

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from accounti.models.auth import Recht
    from accounti.steuer.fristenliste import Fristeintrag

BALD_TAGE = 7  # Stufe „bald“ (A14)


class Stufe(enum.IntEnum):
    """Dringlichkeit (A14): die Stufe einer Karte ist das Minimum ihrer Einträge."""

    UEBERFAELLIG = 0
    HEUTE = 1
    BALD = 2  # in höchstens sieben Tagen
    UEBRIG = 3


class Kartenart(str, enum.Enum):
    """Die Karten in der Reihenfolge der Tabelle A13."""

    PRUEFEN = "pruefen"
    FREIGABE = "freigabe"
    FRISTEN = "fristen"
    ZAHLUNGEN = "zahlungen"
    FORDERUNGEN = "forderungen"
    AUFGABEN = "aufgaben"
    BANK = "bank"
    PRUEFHINWEISE = "pruefhinweise"
    EINRICHTUNG = "einrichtung"


TITEL: dict[Kartenart, str] = {
    Kartenart.PRUEFEN: N_("Prüfen"),
    Kartenart.FREIGABE: N_("Wartet auf Freigabe"),
    Kartenart.FRISTEN: N_("Fristen"),
    Kartenart.ZAHLUNGEN: N_("Zahlungen"),
    Kartenart.FORDERUNGEN: N_("Forderungen"),
    Kartenart.AUFGABEN: N_("Aufgaben & Rückfragen"),
    Kartenart.BANK: N_("Bank"),
    Kartenart.PRUEFHINWEISE: N_("Prüfhinweise"),
    Kartenart.EINRICHTUNG: N_("Einrichtung & Betrieb"),
}


@dataclass(frozen=True)
class Zahl:
    """Eine Anzahl oder Summe — immer mit dem Ziel der Liste dahinter (A16)."""

    wert: int | Decimal
    ziel: str
    betrag: bool = False


@dataclass(frozen=True)
class Eintrag:
    """Eine Zeile einer Karte. ``titel``, ``neben`` und ``stand`` sind msgids oder
    Namen (Lauf, Konto, Aufgabe); ihre Platzhalter stehen in ``werte``."""

    titel: str
    neben: str | None
    werte: Mapping[str, object]
    zahl: Zahl | None
    stufe: Stufe
    faellig_am: date | None
    ziel: str | None
    stand: str | None = None  # Stand der Freigabe bzw. Frist (D5, D6a, D10)


@dataclass(frozen=True)
class Hauptaktion:
    """„link“ öffnet die Liste (Recht der Zielseite), „primaer“/„sekundaer“ ist ein
    Knopf für eine Aktion mit deren Recht (D2a)."""

    text: str
    ziel: str
    art: Literal["link", "primaer", "sekundaer"]


@dataclass(frozen=True)
class Karte:
    art: Kartenart
    titel: str
    anzahl: Zahl | None
    eintraege: tuple[Eintrag, ...]
    stufe: Stufe
    warnung: str | None
    hauptaktion: Hauptaktion | None
    meldungen: tuple[str, ...] = ()  # Einrichtung & Betrieb (Befehlshinweise)


@dataclass(frozen=True)
class Kennzahl:
    titel: str
    betrag: Decimal
    ziel: str


@dataclass(frozen=True)
class Uebersicht:
    heute: date
    karten: tuple[Karte, ...]  # nur mit offenen Einträgen, sortiert (D2)
    erledigt: tuple[Kartenart, ...]  # in der Reihenfolge von A13
    letzter_bankabruf: datetime | None
    kennzahlen: tuple[Kennzahl, ...] | None  # None: Ziel nicht registriert (10b-2)
    naechste_frist: Fristeintrag | None  # Erledigt-Zeile, „Alles erledigt“ (D6a)
    einstellungen_lesbar: bool = True  # False: D21a, Karten mit Einstellungen fehlen

    @property
    def alles_erledigt(self) -> bool:
        """Keine offene Karte — nicht, wenn Karten wegen der Einstellungen fehlen."""
        return self.einstellungen_lesbar and not self.karten

    @property
    def dringend(self) -> tuple[tuple[Kartenart, ...], tuple[Kartenart, ...]]:
        """Für den Satz der Begrüßung (D17, F18): Karten mit Stufe überfällig bzw.
        heute fällig, zusammen höchstens drei, überfällige zuerst."""
        ueberfaellig = [k.art for k in self.karten if k.stufe is Stufe.UEBERFAELLIG]
        heute = [k.art for k in self.karten if k.stufe is Stufe.HEUTE]
        ueberfaellig = ueberfaellig[:3]
        return tuple(ueberfaellig), tuple(heute[: 3 - len(ueberfaellig)])


def stufe_zum(tag: date | None, heute: date) -> Stufe:
    """Stufe eines Termins: davor überfällig, heute, in ≤ 7 Tagen bald (A14)."""
    if tag is None:
        return Stufe.UEBRIG
    if tag < heute:
        return Stufe.UEBERFAELLIG
    if tag == heute:
        return Stufe.HEUTE
    if tag <= heute + timedelta(days=BALD_TAGE):
        return Stufe.BALD
    return Stufe.UEBRIG


def ziel_registriert(ziel: str, ziele: Collection[str]) -> bool:
    """Liegt der Pfad von ``ziel`` (ohne Query und Anker) unter den registrierten
    GET-Pfaden? Vorlagen wie ``/aufgaben/{nr}`` gelten für ein Pfadstück (A16)."""
    pfad = ziel.split("#", 1)[0].split("?", 1)[0]
    if pfad in ziele:
        return True
    return any(_muster(z).fullmatch(pfad) for z in ziele if "{" in z)


@lru_cache(maxsize=256)
def _muster(vorlage: str) -> re.Pattern[str]:
    teile = re.split(r"(\{[^}]+\})", vorlage)
    return re.compile(
        "".join(
            (".+" if t.endswith(":path}") else "[^/]+")
            if t.startswith("{")
            else re.escape(t)
            for t in teile
        )
    )


def lade_uebersicht(
    s: Session,
    rechte: Collection[Recht],
    heute: date,
    einstellungen: Uebersichtseinstellungen,
    *,
    person: str,
    ziele: Collection[str],
    system: Systemlage | None = None,
    jetzt: datetime | None = None,
) -> Uebersicht:
    """Die Übersicht der Person (D1). ``ziele``: registrierte GET-Pfade
    (``api.registry.registrierte_ziele``); ``system``: Lage aus der
    Systemdatenbank (Einrichtung & Betrieb); ``jetzt`` für Bankabruf und Begrüßung."""
    from accounti.uebersicht.karten import lade

    return lade(
        s,
        frozenset(rechte),
        heute,
        einstellungen,
        person=person,
        ziele=frozenset(ziele),
        system=system,
        jetzt=jetzt or datetime.combine(heute, datetime.now().time()),
    )


def als_dict(u: Uebersicht) -> dict[str, Any]:
    """JSON der CLI (D30): Karten unter ihrer Art, in der Reihenfolge der Seite."""
    return {
        "heute": u.heute.isoformat(),
        "lage": {"einstellungen_lesbar": u.einstellungen_lesbar},
        "karten": {k.art.value: _karte(k) for k in u.karten},
        "reihenfolge": [k.art.value for k in u.karten],
        "erledigt": [a.value for a in u.erledigt],
        "alles_erledigt": u.alles_erledigt,
        "letzter_bankabruf": _json(u.letzter_bankabruf),
        "naechste_frist": _frist(u.naechste_frist),
        "kennzahlen": (
            None
            if u.kennzahlen is None
            else [
                {"titel": k.titel, "betrag": str(k.betrag), "ziel": k.ziel}
                for k in u.kennzahlen
            ]
        ),
        "dringend": {
            "ueberfaellig": [a.value for a in u.dringend[0]],
            "heute": [a.value for a in u.dringend[1]],
        },
    }


def _karte(k: Karte) -> dict[str, Any]:
    return {
        "titel": k.titel,
        "anzahl": _zahl(k.anzahl),
        "stufe": k.stufe.name.lower(),
        "warnung": k.warnung,
        "hauptaktion": (
            None
            if k.hauptaktion is None
            else {
                "text": k.hauptaktion.text,
                "ziel": k.hauptaktion.ziel,
                "art": k.hauptaktion.art,
            }
        ),
        "eintraege": [_eintrag(e) for e in k.eintraege],
        "meldungen": list(k.meldungen),
    }


def _eintrag(e: Eintrag) -> dict[str, Any]:
    return {
        "titel": e.titel,
        "neben": e.neben,
        "stand": e.stand,
        "werte": {name: _json(wert) for name, wert in e.werte.items()},
        "zahl": _zahl(e.zahl),
        "stufe": e.stufe.name.lower(),
        "faellig_am": _json(e.faellig_am),
        "ziel": e.ziel,
    }


def _zahl(z: Zahl | None) -> dict[str, Any] | None:
    if z is None:
        return None
    return {"wert": _json(z.wert), "ziel": z.ziel, "betrag": z.betrag}


def _frist(e: Fristeintrag | None) -> dict[str, Any] | None:
    if e is None:
        return None
    return {
        "art": e.frist.art,
        "zeitraum": e.frist.zeitraum,
        "faellig_am": e.frist.faellig_am.isoformat(),
        "stand": e.stand.value,
        "resttage": e.resttage,
    }


def _json(wert: object) -> object:
    if isinstance(wert, datetime | date):
        return wert.isoformat()
    if isinstance(wert, Decimal):
        return str(wert)
    if isinstance(wert, enum.Enum):
        return wert.value
    if wert is None or isinstance(wert, bool | int | float | str):
        return wert
    return str(wert)


# am Ende: einstellungen und system importieren nichts aus diesem Modul beim Laden
from accounti.uebersicht.einstellungen import Uebersichtseinstellungen  # noqa: E402
from accounti.uebersicht.system import Systemlage  # noqa: E402

__all__ = [
    "Eintrag",
    "Hauptaktion",
    "Karte",
    "Kartenart",
    "Kennzahl",
    "Stufe",
    "Systemlage",
    "Uebersicht",
    "Uebersichtseinstellungen",
    "Zahl",
    "als_dict",
    "lade_uebersicht",
    "stufe_zum",
    "ziel_registriert",
]
