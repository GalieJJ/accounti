"""Testdaten der Übersicht (Plan P2, Schritt 7) — über die Fachfunktionen, für
``tests/test_uebersicht.py`` und ``tests/test_cli_uebersicht.py``."""

from __future__ import annotations

import itertools
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session, sessionmaker

from accounti.aufgaben.erzeugung import melde_aufgabe
from accounti.db import init_db, session_factory
from accounti.db.repository import (
    speichere_bankkonto,
    speichere_beleg,
    speichere_buchung,
)
from accounti.models import Bankkonto, BelegStatus, KontoZustand
from accounti.models.aufgaben import Objekt
from accounti.models.auth import Recht
from accounti.uebersicht import (
    Systemlage,
    Uebersicht,
    Uebersichtseinstellungen,
    lade_uebersicht,
)
from accounti.zahlung.freigabe import lege_an
from accounti.zahlung.konfiguration import Auftraggeber, ZahlungEinstellungen
from accounti.zahlung.vorschlag import lade_vorschlag
from tests import pruefung_hilfe
from tests.zahlung_hilfe import IBAN_EIGEN, STICHTAG, kreditor, posten, speichere

HEUTE = date(2026, 11, 20)
ALLE = frozenset(Recht)
ZIELE = frozenset(
    {
        "/",
        "/pruefen",
        "/pruefen/{buchung_id:uuid}",
        "/freigaben",
        "/steuern/fristen",
        "/aufgaben",
        "/aufgaben/{nr}",
        "/hilfe",
        "/hilfe/{thema}",
    }
)
E = ZahlungEinstellungen(
    auftraggeber=Auftraggeber(name="Galerie Muster GmbH", iban=IBAN_EIGEN)
)
_NR = itertools.count(1)


@dataclass
class Welt:
    fabrik: sessionmaker[Session]
    pfad: Path

    def konfiguration(self, text: str) -> None:
        self.pfad.write_text(text, encoding="utf-8")

    def mit(self, funktion: Callable[[Session], Any]) -> Any:
        with self.fabrik() as s:
            ergebnis = funktion(s)
            s.commit()
        return ergebnis

    def lade(
        self,
        *,
        rechte: frozenset[Recht] = ALLE,
        heute: date = HEUTE,
        jetzt: datetime | None = None,
        ziele: frozenset[str] = ZIELE,
        person: str = "anna",
        system: Systemlage | None = None,
        einstellungen: Uebersichtseinstellungen | None = None,
    ) -> Uebersicht:
        with self.fabrik() as s:
            return lade_uebersicht(
                s,
                rechte,
                heute,
                einstellungen or Uebersichtseinstellungen(self.pfad),
                person=person,
                ziele=ziele,
                system=system,
                jetzt=jetzt or datetime.combine(heute, time(9, 0)),
            )


@pytest.fixture(name="welt")
def welt_fixture(tmp_path: Path) -> Any:
    """Leere Datenbank und leere Konfiguration (Import im Test: ``# noqa: F401``)."""
    engine, fabrik = session_factory(url(tmp_path))
    init_db(engine)
    pfad = tmp_path / "accounti.yaml"
    pfad.write_text("", encoding="utf-8")
    yield Welt(fabrik, pfad)
    engine.dispose()


def url(tmp_path: Path) -> str:
    return f"sqlite:///{(tmp_path / 'u.db').as_posix()}"


# ---------------------------------------------------------------------------
# Testdaten über die Fachfunktionen
# ---------------------------------------------------------------------------


def buchung_zur_pruefung(w: Welt, tag: date = date(2026, 11, 2)) -> None:
    w.mit(lambda s: speichere_buchung(s, pruefung_hilfe.buchung(tag=tag)))


def beleg_zur_pruefung(w: Welt) -> None:
    b = pruefung_hilfe.beleg(
        status=BelegStatus.ZUR_PRUEFUNG, datei_hash=uuid4().hex * 2
    )
    w.mit(lambda s: speichere_beleg(s, b))


def lauf(w: Welt, person: str = "anna", ausfuehrung: date | None = None) -> int:
    """Ein Zahlungslauf im Entwurf über einen fälligen Posten (250,00 €)."""
    nr = next(_NR)
    m = kreditor(f"Lieferant {nr}", f"7{nr:04d}")
    speichere(w.fabrik, [m], [posten(m, f"RE-{nr}", "250.00", faellig=STICHTAG)])

    def anlegen(s: Session) -> int:
        neu = lege_an(s, lade_vorschlag(s, STICHTAG, E), E, person, ausfuehrung)
        return neu.nr

    return int(w.mit(anlegen))


def aufgabe(
    w: Welt,
    titel: str,
    *,
    art: str = "sonstiges",
    faellig: date | None = None,
    zustaendig: str | None = None,
    rolle: str | None = None,
    erstellt: datetime | None = None,
    typ: str = "notiz",
) -> int:
    def anlegen(s: Session) -> int:
        m = melde_aufgabe(
            s,
            art,
            Objekt(typ, uuid4()),
            titel,
            faellig_am=faellig or HEUTE + timedelta(days=30),
            zustaendig=zustaendig,
            rolle=rolle,
            jetzt=erstellt or datetime(2026, 11, 1, 8, 0),
        )
        return m.aufgabe.nr

    return int(w.mit(anlegen))


def bankkonto(
    w: Welt,
    bezeichnung: str = "Hausbank",
    *,
    letzter_abruf: datetime | None = None,
    zustand: KontoZustand = KontoZustand.BEREIT,
) -> None:
    k = Bankkonto(
        iban=f"DE{next(_NR):020d}",
        bezeichnung=bezeichnung,
        letzter_abruf=letzter_abruf,
        abrufstand=letzter_abruf.date() if letzter_abruf else None,
        zustand=zustand,
    )
    w.mit(lambda s: speichere_bankkonto(s, k))
