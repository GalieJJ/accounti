"""Bereich „Aufgaben“ (Spec 10c A10, NT A127; Plan P2, D11): ``/aufgaben``.

Der Zähler der Navigation zählt alle aktiven Aufgaben (offen, in Arbeit, wartet) per
``COUNT`` — die Liste ohne Filter; den Zähler je Person bringt A128 (P8). Schritt 9 legt
Punkt, Zähler und die Seite mit ihrem Leerzustand an; Filter, Detail und Aktionen folgen
in Schritt 11. Mit ``HX-Request`` nur der Inhalt."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from accounti.api.registry import Bereich, Navigationspunkt
from accounti.api.sitzung import Angemeldet, erfordert, gesellschaft_db
from accounti.api.vorlagen import seite
from accounti.db.repo_aufgaben import anzahl_aufgaben
from accounti.i18n import N_
from accounti.models.aufgaben import AKTIVE_STATUS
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


@router.get("/aufgaben", response_class=HTMLResponse)
async def aufgaben(
    request: Request,
    a: Annotated[Angemeldet, Depends(erfordert(Recht.LESEN))],
    s: Annotated[Session, Depends(gesellschaft_db)],
) -> HTMLResponse:
    anzahl = await run_in_threadpool(aktive_aufgaben, s)
    return await seite(
        request,
        "aufgaben.html",
        {"titel": N_("Aufgaben"), "anzahl": anzahl},
        teil="inhalt",
    )
