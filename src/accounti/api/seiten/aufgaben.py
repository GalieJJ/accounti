"""Bereich „Aufgaben“ (Spec 10c A10, NT A127; Plan P2, D11, D11b, D12): ``/aufgaben``
mit Filtern und ``/aufgaben/{nr}`` mit Angaben, Verlauf und den Aktionen Erledigen,
Mir zuweisen und Kommentieren.

- **Liste:** dieselbe Fachfunktion wie ``accounti aufgaben liste --filter … --json``
  (``aufgaben.liste``, AK62), für die angemeldete Person mit den Rollen aus
  ``aufgaben.rollen`` und dem Tag der Uhr. Filterpillen mit der Zahl ihrer Liste
  (``zaehle_filter``), optional ``?art=``. Freigaben bleiben eine eigene Seite: nur ein
  stiller Link mit der Zahl der Navigation, wenn die Navigation „Freigaben“ zeigt (LA1).
- **Detail:** Kopf „Nr. · Art“, Titel, Objekt (Buchung, Beleg und Zahlungslauf als
  Link, sonst Text aus ``beschreibe``), Zuständig, Fällig, Stand und der Verlauf.
- **Aktionen** (D12): jede Rolle außer ``betrachter``; „Beleg fehlt“ erledigen nur mit
  ``buchen`` oder ``buchung_freigeben`` (Belegprinzip). Prüfreihenfolge nach D11b:
  Recht (403), Nummer (404), Aufgabe (404), Version (409 „Inzwischen geändert“),
  Vorbedingungen (403/409/422), dann die Fachfunktion — im Namen der Person, mit der
  Uhr der Anwendung. Mit htmx das Detail als Fragment, sonst 303 auf das Detail.

Texte der Fachfunktionen (Titel, ``beschreibe``, Ereignisse im Verlauf) bleiben
deutsch wie in der CLI; die Arten übersetzt ``ART_TEXT``. Der Zähler der Navigation
zählt alle aktiven Aufgaben per ``COUNT`` (die Liste „alle“); den Zähler je Person
bringt A128 (P8). Mit ``HX-Request`` nur der Inhalt.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Annotated, Any
from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from accounti.api.formular import formular
from accounti.api.handeln import im_namen
from accounti.api.htmx import ist_htmx
from accounti.api.registry import Bereich, Navigationspunkt
from accounti.api.sitzung import (
    Angemeldet,
    AngemeldetDep,
    dienste_von,
    erfordert,
    gesellschaft_db,
    verweigert,
)
from accounti.api.vorlagen import Seitenfehler, seite
from accounti.aufgaben.liste import Filter
from accounti.db.repo_aufgaben import anzahl_aufgaben
from accounti.i18n import N_, Text
from accounti.models.aufgaben import AKTIVE_STATUS, Aufgabe, Objekt
from accounti.models.auth import Recht

router = APIRouter()


def aktive_aufgaben(s: Session) -> int:
    """Zähler der Navigation: alle aktiven Aufgaben (D11)."""
    return anzahl_aufgaben(s, status=AKTIVE_STATUS)


# nach Freigaben, nicht in der unteren Leiste (A4, A130), nicht abgesetzt (NT A127)
NAVIGATION = [
    Navigationspunkt(
        N_("Aufgaben"),
        "/aufgaben",
        Bereich.AUFGABEN,
        "clipboard-check",
        Recht.LESEN,
        zaehler=aktive_aufgaben,
    )
]

# Arten der Aufgaben (Prüfläufe und Rückfragen) → Text; unbekannte Arten zeigt die
# Seite wie die CLI als Kennung. Auch die Übersicht nimmt sie (D20).
ART_TEXT: dict[str, str] = {
    "kontierung_pruefen": N_("Kontierung prüfen"),
    "beleg_fehlt": N_("Beleg fehlt"),
    "beleg_pruefen": N_("Beleg prüfen"),
    "kontakt_pruefen": N_("Kontakt prüfen"),
    "bank_freigabe": N_("Bankabruf freigeben"),
    "rueckfrage": N_("Rückfrage"),
}
# Status → (Art der Pille, Wort) nach GD 3.3; „überfällig“ steht bei „Fällig“
STATUS_TEXT: dict[str, tuple[str, str]] = {
    "offen": ("neutral", N_("offen")),
    "in_arbeit": ("info", N_("in Arbeit")),
    "wartet": ("info", N_("wartet")),
    "erledigt": ("ok", N_("erledigt")),
    "hinfaellig": ("ok", N_("hinfällig")),
}
PRIORITAET_TEXT = {"niedrig": N_("Priorität niedrig"), "hoch": N_("Priorität hoch")}
VERLAUF_TEXT = {
    "ereignis": N_("Ereignis"),
    "kommentar": N_("Kommentar"),
    "rueckfrage": N_("Rückfrage"),
}
# Filterpillen in der Reihenfolge von A10 und der Satz der leeren Liste (AK54)
FILTER_TEXT: dict[Filter, str] = {
    Filter.AN_MICH: N_("An mich"),
    Filter.AN_MEINE_ROLLE: N_("An meine Rolle"),
    Filter.UNZUGEWIESEN: N_("Unzugewiesen"),
    Filter.ALLE: N_("Alle"),
    Filter.UEBERFAELLIG: N_("Überfällig"),
}
LEER_TEXT: dict[Filter, str] = {
    Filter.AN_MICH: N_("Keine Aufgaben an Sie."),
    Filter.AN_MEINE_ROLLE: N_("Keine Aufgaben an Ihre Rollen."),
    Filter.UNZUGEWIESEN: N_("Keine unzugewiesenen Aufgaben."),
    Filter.ALLE: N_("Keine offene Aufgabe."),
    Filter.UEBERFAELLIG: N_("Keine überfälligen Aufgaben."),
}
# Meldung nach einer Aktion (?erledigt= ohne htmx, sonst im Fragment)
ERLEDIGT = {
    "erledigt": N_("Aufgabe abgeschlossen."),
    "zugewiesen": N_("Aufgabe Ihnen zugewiesen."),
    "kommentiert": N_("Kommentar gespeichert."),
}

# Aktionen: jede Rolle außer betrachter (D12); „Beleg fehlt“ erledigen ist eine
# Buchungsentscheidung (Belegprinzip, T18)
HANDELN = tuple(r for r in Recht if r is not Recht.LESEN)
BELEGPRINZIP = (Recht.BUCHEN, Recht.BUCHUNG_FREIGEBEN)


def _darf(a: Angemeldet, rechte: tuple[Recht, ...]) -> bool:
    return any(a.darf(r) for r in rechte)


@dataclass(frozen=True)
class Eintrag:
    """Eine Aufgabe mit dem Text ihres Objekts und den Tagen bis zur Fälligkeit."""

    aufgabe: Aufgabe
    objekt: str
    tage: int | None  # < 0 überfällig, 0 heute; None ohne Fälligkeit

    @property
    def ueberfaellig(self) -> bool:
        return self.aufgabe.aktiv and self.tage is not None and self.tage < 0

    @property
    def heute(self) -> bool:
        return self.aufgabe.aktiv and self.tage == 0

    @property
    def zustaendig(self) -> str | Text:
        """Person, Rolle oder „unzugewiesen“ (A10; die CLI schreibt ``@rolle``)."""
        a = self.aufgabe
        if a.zustaendig is not None:
            return a.zustaendig
        if a.rolle is not None:
            return Text("Rolle %(rolle)s", rolle=a.rolle)
        return Text("unzugewiesen")


def _eintrag(s: Session, a: Aufgabe, heute: date) -> Eintrag:
    from accounti.aufgaben.objekte import beschreibe

    tage = (a.faellig_am - heute).days if a.faellig_am is not None else None
    return Eintrag(a, beschreibe(s, a.objekt), tage)


def _filter(wert: str | None) -> Filter:
    """Unbekannte Werte gelten als „alle“ (der Standard), ohne Fehler."""
    try:
        return Filter(wert or Filter.ALLE.value)
    except ValueError:
        return Filter.ALLE


def _listenpfad(f: Filter, art: str | None) -> str:
    abfrage = {"filter": f.value} | ({"art": art} if art else {})
    return "/aufgaben?" + urlencode(abfrage)


@router.get("/aufgaben", response_class=HTMLResponse)
async def aufgaben(
    request: Request,
    a: Annotated[Angemeldet, Depends(erfordert(Recht.LESEN))],
    s: Annotated[Session, Depends(gesellschaft_db)],
    filter_: Annotated[str | None, Query(alias="filter")] = None,
    art: str | None = None,
) -> HTMLResponse:
    from accounti.aufgaben.einstellungen import lade_aufgaben_einstellungen
    from accounti.aufgaben.liste import liste, zaehle_filter
    from accounti.db.repo_aufgaben import lade_aufgaben

    gewaehlt = _filter(filter_)
    art = (art or "").strip() or None
    heute = dienste_von(request).uhr().date()
    person = a.benutzer.name

    def lesen() -> tuple[list[Eintrag], dict[Filter, int]]:
        einstellungen = lade_aufgaben_einstellungen(a.gesellschaft.konfiguration)
        alle = lade_aufgaben(s, status=AKTIVE_STATUS)
        treffer = liste(alle, gewaehlt, person, einstellungen, heute, art=art)
        zahlen = zaehle_filter(alle, person, einstellungen, heute, art=art)
        return [_eintrag(s, x, heute) for x in treffer], zahlen

    eintraege, zahlen = await run_in_threadpool(lesen)
    return await seite(
        request,
        "aufgaben.html",
        {
            "titel": N_("Aufgaben"),
            "eintraege": eintraege,
            "gewaehlt": gewaehlt.value,
            "pillen": [
                (f.value, FILTER_TEXT[f], _listenpfad(f, art), zahlen[f])
                for f in Filter
            ],
            "leer_satz": LEER_TEXT[gewaehlt],
            "art": art,
            "ohne_art": _listenpfad(gewaehlt, None),
            "art_text": ART_TEXT,
            "status_text": STATUS_TEXT,
        },
        teil="inhalt",
    )


# --- Detail -------------------------------------------------------------------------


def _nummer(nr: str) -> int:
    """Nummer aus dem Pfad: nur ASCII-Ziffern in der Größe einer Datenbank-Ganzzahl,
    sonst 404; ein ID-Präfix nimmt die Route nicht (D11b, T8)."""
    from accounti.api.seiten.pruefen import ascii_zahl

    wert = ascii_zahl(nr)
    if wert is None:
        raise HTTPException(404, Text("Seite nicht gefunden"))
    return wert


def _lade(s: Session, nr: int) -> Aufgabe:
    from accounti.db.repo_aufgaben import lade_aufgabe

    try:
        return lade_aufgabe(s, nr)
    except ValueError as fehler:
        raise HTTPException(404, Text("Seite nicht gefunden")) from fehler


def objektlink(s: Session, objekt: Objekt) -> str | None:
    """Ziel des Objekts (D11): Buchung → Prüfen, Beleg → Beleg, Zahlungslauf →
    Freigaben; andere Objekte (und IDs, die keine sind) ohne Link — deren Seiten
    bringt A131 (P8)."""
    from accounti.db.repo_zahlung import laufnummer

    if objekt.typ in ("buchung", "beleg"):
        try:
            UUID(objekt.id)
        except ValueError:
            return None
        return ("/pruefen/" if objekt.typ == "buchung" else "/belege/") + objekt.id
    if objekt.typ == "zahlungslauf":
        nr = laufnummer(s, objekt.id)
        return f"/freigaben#lauf-{nr}" if nr is not None else None
    return None


def _detail(
    s: Session,
    a: Angemeldet,
    aufgabe: Aufgabe,
    heute: date,
    **werte: Any,
) -> dict[str, Any]:
    from accounti.aufgaben.erzeugung import BEGRUENDUNG_NOETIG
    from accounti.db.repo_aufgaben import lade_kommentare

    handeln = _darf(a, HANDELN)
    belegprinzip = aufgabe.art in BEGRUENDUNG_NOETIG
    return {
        "titel": aufgabe.titel,
        "e": _eintrag(s, aufgabe, heute),
        "objektlink": objektlink(s, aufgabe.objekt),
        "verlauf": lade_kommentare(s, aufgabe_id=aufgabe.id),
        "darf_erledigen": handeln
        and aufgabe.aktiv
        and (not belegprinzip or _darf(a, BELEGPRINZIP)),
        "darf_zuweisen": handeln
        and aufgabe.aktiv
        and aufgabe.zustaendig != a.benutzer.name,
        "darf_kommentieren": handeln,
        "begruendung_noetig": belegprinzip,
        "art_text": ART_TEXT,
        "status_text": STATUS_TEXT,
        "prioritaet_text": PRIORITAET_TEXT,
        "verlauf_text": VERLAUF_TEXT,
        "eingaben": {},
        "feldfehler": {},
        "fehlerform": None,
        "aktion_meldung": None,
        **werte,
    }


@router.get("/aufgaben/{nr}", response_class=HTMLResponse)
async def aufgabe(
    nr: str,
    request: Request,
    a: Annotated[Angemeldet, Depends(erfordert(Recht.LESEN))],
    s: Annotated[Session, Depends(gesellschaft_db)],
    erledigt: str | None = None,
) -> HTMLResponse:
    zahl = _nummer(nr)
    heute = dienste_von(request).uhr().date()
    meldung = ERLEDIGT.get(erledigt or "")
    werte = await run_in_threadpool(
        lambda: _detail(s, a, _lade(s, zahl), heute, aktion_meldung=meldung)
    )
    return await seite(request, "aufgabe.html", werte, teil="inhalt")


# --- Aktionen -----------------------------------------------------------------------


def _pruefe_version(aufgabe: Aufgabe, wert: str | None) -> None:
    """Zeigt die Seite noch den Stand der Aufgabe? Sonst 409, ohne Schreiben (D11b)."""
    from accounti.api.seiten.pruefen import ascii_zahl

    if ascii_zahl(wert) != aufgabe.version:
        raise _inzwischen_geaendert(aufgabe.nr)


def _inzwischen_geaendert(nr: int) -> Seitenfehler:
    msg = Text(
        "Aufgabe Nr. %(nr)s wurde seit der Anzeige geändert — bitte neu laden und "
        "erneut versuchen",
        nr=nr,
    )
    return Seitenfehler(409, msg, titel=N_("Inzwischen geändert"))


def _pruefe_aktiv(aufgabe: Aufgabe) -> None:
    if not aufgabe.aktiv:
        texte = {
            "erledigt": N_("Aufgabe Nr. %(nr)s ist schon erledigt."),
            "hinfaellig": N_("Aufgabe Nr. %(nr)s ist schon hinfällig."),
        }
        raise HTTPException(409, Text(texte[aufgabe.status.value], nr=aufgabe.nr))


# Vorbedingung einer Aktion: wirft 403/409 oder nennt die Fehler der Felder (422)
Vorbedingung = Callable[[Angemeldet, Aufgabe, dict[str, str]], dict[str, Text]]
# Fachfunktion: (Sitzung, Aufgabe, Person, Felder, jetzt). Erledigen und Zuweisen geben
# die geprüfte Aufgabe weiter, nicht ihre Nummer: Ändert sie jemand zwischen der Prüfung
# der Version und dem Schreiben, gibt es 409 (Gesamtprüfung SI-1)
Ausfuehrung = Callable[[Session, Aufgabe, str, dict[str, str], datetime], object]


def _vor_erledigen(
    a: Angemeldet, aufgabe: Aufgabe, felder: dict[str, str]
) -> dict[str, Text]:
    from accounti.aufgaben.erzeugung import BEGRUENDUNG_NOETIG

    belegprinzip = aufgabe.art in BEGRUENDUNG_NOETIG
    if belegprinzip and not _darf(a, BELEGPRINZIP):
        raise verweigert(a, *BELEGPRINZIP)
    _pruefe_aktiv(aufgabe)
    if belegprinzip and not (felder.get("text") or "").strip():
        return {
            "text": Text(
                "Bitte eine Begründung angeben — „Beleg fehlt“ wird nur mit "
                "Begründung erledigt (Belegprinzip)."
            )
        }
    return {}


def _vor_zuweisen(
    a: Angemeldet, aufgabe: Aufgabe, felder: dict[str, str]
) -> dict[str, Text]:
    _pruefe_aktiv(aufgabe)
    return {}


def _vor_kommentieren(
    a: Angemeldet, aufgabe: Aufgabe, felder: dict[str, str]
) -> dict[str, Text]:
    if not (felder.get("text") or "").strip():
        return {"text": Text("Bitte einen Kommentar eingeben.")}
    return {}


def _erledigen(
    s: Session, aufgabe: Aufgabe, person: str, felder: dict[str, str], jetzt: datetime
) -> object:
    from accounti.aufgaben.erzeugung import erledige

    text = (felder.get("text") or "").strip() or None
    return erledige(s, aufgabe, person, text=text, jetzt=jetzt)


def _zuweisen(
    s: Session, aufgabe: Aufgabe, person: str, felder: dict[str, str], jetzt: datetime
) -> object:
    from accounti.aufgaben.erzeugung import weise_zu

    # „Mir zuweisen“: immer die angemeldete Person — ein Feld „an“ zählt nicht (T18)
    return weise_zu(s, aufgabe, an=person, von=person, jetzt=jetzt)


def _kommentieren(
    s: Session, aufgabe: Aufgabe, person: str, felder: dict[str, str], jetzt: datetime
) -> object:
    from accounti.aufgaben.erzeugung import kommentiere

    return kommentiere(s, felder["text"], person, aufgabe=aufgabe.nr, jetzt=jetzt)


AKTIONEN: dict[str, tuple[str, Vorbedingung, Ausfuehrung]] = {
    "erledigen": ("erledigt", _vor_erledigen, _erledigen),
    "zuweisen": ("zugewiesen", _vor_zuweisen, _zuweisen),
    "kommentieren": ("kommentiert", _vor_kommentieren, _kommentieren),
}


async def _aktion(
    request: Request, a: Angemeldet, s: Session, nr_text: str, aktion: str
) -> Response:
    """Gemeinsamer Ablauf der drei Aktionen in der Reihenfolge von D11b."""
    from accounti.aufgaben.fehler import AufgabenError
    from accounti.db.repo_aufgaben import AufgabeVeraltetError

    if not _darf(a, HANDELN):
        raise verweigert(a, *HANDELN)
    nr = _nummer(nr_text)
    felder = await formular(request)
    jetzt = dienste_von(request).uhr()
    erledigt, vorbedingung, ausfuehren = AKTIONEN[aktion]

    def lauf() -> dict[str, Any] | None:
        aufgabe = _lade(s, nr)
        _pruefe_version(aufgabe, felder.get("version"))
        feldfehler = vorbedingung(a, aufgabe, felder)
        if feldfehler:
            return _detail(
                s,
                a,
                aufgabe,
                jetzt.date(),
                eingaben=felder,
                feldfehler=feldfehler,
                fehlerform=aktion,
            )
        with im_namen(a) as person:
            try:
                ausfuehren(s, aufgabe, person, felder, jetzt)
                s.commit()
            except AufgabenError as fehler:
                s.rollback()
                if isinstance(fehler.__cause__, AufgabeVeraltetError):
                    raise _inzwischen_geaendert(nr) from fehler
                raise HTTPException(409, str(fehler)) from fehler
        return None

    fehlerwerte = await run_in_threadpool(lauf)
    if fehlerwerte is not None:
        return await seite(
            request, "aufgabe.html", fehlerwerte, status=422, teil="inhalt"
        )
    if not ist_htmx(request):
        return RedirectResponse(f"/aufgaben/{nr}?erledigt={erledigt}", status_code=303)
    werte = await run_in_threadpool(
        lambda: _detail(
            s, a, _lade(s, nr), jetzt.date(), aktion_meldung=ERLEDIGT[erledigt]
        )
    )
    return await seite(request, "aufgabe.html", werte, teil="inhalt")


@router.post("/aufgaben/{nr}/erledigen", response_class=HTMLResponse)
async def erledigen(
    nr: str,
    request: Request,
    a: AngemeldetDep,
    s: Annotated[Session, Depends(gesellschaft_db)],
) -> Response:
    return await _aktion(request, a, s, nr, "erledigen")


@router.post("/aufgaben/{nr}/zuweisen", response_class=HTMLResponse)
async def zuweisen(
    nr: str,
    request: Request,
    a: AngemeldetDep,
    s: Annotated[Session, Depends(gesellschaft_db)],
) -> Response:
    return await _aktion(request, a, s, nr, "zuweisen")


@router.post("/aufgaben/{nr}/kommentieren", response_class=HTMLResponse)
async def kommentieren(
    nr: str,
    request: Request,
    a: AngemeldetDep,
    s: Annotated[Session, Depends(gesellschaft_db)],
) -> Response:
    return await _aktion(request, a, s, nr, "kommentieren")
