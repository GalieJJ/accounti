"""Repository der Steuermeldungen: Freigaben und Übermittlungsprotokoll."""

from __future__ import annotations

from datetime import date
from uuid import UUID

from sqlalchemy.orm import Session

from accounti.db.tabellen import AusgangsrechnungRow, BelegRow
from accounti.db.tabellen_elster import (
    SteuermeldungFreigabeRow,
    SteuermeldungProtokollRow,
)
from accounti.models.elster import (
    Freigabe,
    Meldeart,
    Modus,
    Uebermittlung,
    UebermittlungKurz,
)
from accounti.steuer.kennziffern import Belegpartner


def speichere_freigabe(session: Session, f: Freigabe) -> None:
    werte = f.model_dump()
    werte.update(id=str(f.id), art=f.art.value)
    session.add(SteuermeldungFreigabeRow(**werte))
    session.flush()


def lade_freigaben(
    session: Session, art: Meldeart | None = None, zeitraum: str | None = None
) -> list[Freigabe]:
    query = session.query(SteuermeldungFreigabeRow).order_by(
        SteuermeldungFreigabeRow.zeitpunkt
    )
    if art is not None:
        query = query.filter(SteuermeldungFreigabeRow.art == art.value)
    if zeitraum is not None:
        query = query.filter(SteuermeldungFreigabeRow.zeitraum == zeitraum)
    return [
        Freigabe.model_validate({f: getattr(r, f) for f in Freigabe.model_fields})
        for r in query.all()
    ]


def _row_zu_uebermittlung(r: SteuermeldungProtokollRow) -> Uebermittlung:
    return Uebermittlung.model_validate(
        {feld: getattr(r, feld) for feld in Uebermittlung.model_fields}
    )


def speichere_uebermittlung(session: Session, u: Uebermittlung) -> None:
    werte = u.model_dump()
    werte.update(
        id=str(u.id),
        art=u.art.value,
        modus=u.modus.value,
        freigabe_id=str(u.freigabe_id) if u.freigabe_id else None,
    )
    session.add(SteuermeldungProtokollRow(**werte))
    session.flush()


def lade_uebermittlungen(
    session: Session,
    art: Meldeart | None = None,
    zeitraum: str | None = None,
    modus: Modus | None = None,
) -> list[Uebermittlung]:
    query = session.query(SteuermeldungProtokollRow).order_by(
        SteuermeldungProtokollRow.nr
    )
    if art is not None:
        query = query.filter(SteuermeldungProtokollRow.art == art.value)
    if zeitraum is not None:
        query = query.filter(SteuermeldungProtokollRow.zeitraum == zeitraum)
    if modus is not None:
        query = query.filter(SteuermeldungProtokollRow.modus == modus.value)
    return [_row_zu_uebermittlung(r) for r in query.all()]


def lade_uebermittlungen_kurz(
    session: Session, art: Meldeart, zeitraum: str | None = None
) -> list[UebermittlungKurz]:
    """Das Protokoll einer Meldeart ohne Datensatz-XML und Prüfbericht — eine Abfrage
    für Meldestand, Fristenliste und verbrauchte Freigaben (Baustein 10c P2, D7, T6)."""
    r = SteuermeldungProtokollRow
    query = (
        session.query(r.zeitraum, r.modus, r.erfolgreich, r.freigabe_id, r.zeitpunkt)
        .filter(r.art == art.value)
        .order_by(r.nr)
    )
    if zeitraum is not None:
        query = query.filter(r.zeitraum == zeitraum)
    return [
        UebermittlungKurz(
            zeitraum=z,
            modus=Modus(modus),
            erfolgreich=bool(erfolgreich),
            freigabe_id=UUID(freigabe) if freigabe else None,
            zeitpunkt=zeitpunkt,
        )
        for z, modus, erfolgreich, freigabe, zeitpunkt in query.all()
    ]


def letzte_uebermittlung(session: Session) -> Uebermittlung | None:
    r = (
        session.query(SteuermeldungProtokollRow)
        .order_by(SteuermeldungProtokollRow.nr.desc())
        .first()
    )
    return _row_zu_uebermittlung(r) if r is not None else None


def lade_beleg_partner(session: Session) -> dict[UUID, Belegpartner]:
    """Beleg → Abnehmer laut eigener Ausgangsrechnung (Name, USt-IdNr., Land)."""
    rows = (
        session.query(
            AusgangsrechnungRow.beleg_id,
            AusgangsrechnungRow.kunde_name,
            AusgangsrechnungRow.kunde_ust_id,
            AusgangsrechnungRow.kunde_land,
        )
        .filter(AusgangsrechnungRow.beleg_id.is_not(None))
        .all()
    )
    return {
        UUID(beleg): Belegpartner(name, ust_id, land)
        for beleg, name, ust_id, land in rows
    }


def lade_belegeingang(session: Session) -> dict[UUID, date]:
    """Beleg → Tag der Erfassung, für Eingangsrechnungen (§ 15 Abs. 1 Nr. 1 UStG)."""
    rows = (
        session.query(BelegRow.id, BelegRow.eingegangen_am)
        .filter(BelegRow.belegart == "eingangsrechnung")
        .all()
    )
    return {UUID(beleg): eingegangen.date() for beleg, eingegangen in rows}


def lade_beleg_kontakte(session: Session) -> dict[UUID, UUID]:
    """Beleg → Kontakt für alle Belege mit Kontakt (ohne Positionen zu laden)."""
    rows = (
        session.query(BelegRow.id, BelegRow.kontakt_id)
        .filter(BelegRow.kontakt_id.is_not(None))
        .all()
    )
    return {UUID(beleg): UUID(kontakt) for beleg, kontakt in rows}
