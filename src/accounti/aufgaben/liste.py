"""Aufgabenliste als Fachfunktion (Baustein 10c P2, D11; A10, AK62).

Dieselben Filter für ``accounti aufgaben liste --filter``, die Seite ``/aufgaben`` und
die Aufgaben-Karte der Übersicht. Jede Zahl der Karte ist die Länge einer dieser Listen
(``zaehle_filter``, A16).

- ``an-mich``: direkt zugewiesen (``zustaendig == person``).
- ``an-meine-rolle``: ohne Benutzer, mit einer Rolle der Person aus ``aufgaben.rollen``.
  Zusammen mit ``an-mich`` ist das ``ist_zustaendig`` (alte Option ``--zustaendig``).
- ``unzugewiesen``: die gemeinsame Liste.
- ``alle``: alle aktiven (Standard).
- ``ueberfaellig``: ``faellig_am < heute``, gleich wem.

Gezeigt werden nur aktive Aufgaben; erledigte und hinfällige zeigt allein die CLI mit
``--alle`` (Grenze, D11). Die Reihenfolge ist die der CLI seit Baustein 8: Fälligkeit
(ohne zuletzt), Priorität (hoch zuerst), Nr.
"""

from __future__ import annotations

import enum
from collections.abc import Iterable
from datetime import date
from typing import TYPE_CHECKING

from accounti.aufgaben.zustaendigkeit import rollen_von
from accounti.models.aufgaben import Aufgabe

if TYPE_CHECKING:
    from accounti.aufgaben.einstellungen import AufgabenEinstellungen

__all__ = ["Filter", "liste", "sortiert", "trifft", "zaehle_filter"]


class Filter(str, enum.Enum):
    """Reihenfolge der Filterpillen nach A10."""

    AN_MICH = "an-mich"
    AN_MEINE_ROLLE = "an-meine-rolle"
    UNZUGEWIESEN = "unzugewiesen"
    ALLE = "alle"
    UEBERFAELLIG = "ueberfaellig"


def trifft(
    aufgabe: Aufgabe,
    filter: Filter,
    person: str,
    rollen: set[str],
    heute: date,
) -> bool:
    """Ob ``aufgabe`` zum Filter passt — ohne Blick auf den Status (den prüft
    ``liste``; die CLI wendet ihn mit ``--alle`` auch auf erledigte an)."""
    if filter is Filter.AN_MICH:
        return aufgabe.zustaendig == person
    if filter is Filter.AN_MEINE_ROLLE:
        return aufgabe.zustaendig is None and aufgabe.rolle in rollen
    if filter is Filter.UNZUGEWIESEN:
        return aufgabe.unzugewiesen
    if filter is Filter.UEBERFAELLIG:
        return aufgabe.faellig_am is not None and aufgabe.faellig_am < heute
    return True


def sortiert(aufgaben: Iterable[Aufgabe]) -> list[Aufgabe]:
    return sorted(
        aufgaben, key=lambda a: (a.faellig_am or date.max, -a.prioritaet.rang, a.nr)
    )


def liste(
    aufgaben: Iterable[Aufgabe],
    filter: Filter,
    person: str,
    einstellungen: AufgabenEinstellungen,
    heute: date,
    *,
    art: str | None = None,
) -> list[Aufgabe]:
    """Die aktiven Aufgaben des Filters, sortiert; ``art`` schränkt jeden Filter ein."""
    rollen = rollen_von(einstellungen, person)
    return sortiert(
        a
        for a in aufgaben
        if a.aktiv
        and (art is None or a.art == art)
        and trifft(a, filter, person, rollen, heute)
    )


def zaehle_filter(
    aufgaben: Iterable[Aufgabe],
    person: str,
    einstellungen: AufgabenEinstellungen,
    heute: date,
    *,
    art: str | None = None,
) -> dict[Filter, int]:
    """Je Filter die Länge seiner Liste — in der Reihenfolge der Filterpillen."""
    alle = list(aufgaben)
    return {
        f: len(liste(alle, f, person, einstellungen, heute, art=art)) for f in Filter
    }
