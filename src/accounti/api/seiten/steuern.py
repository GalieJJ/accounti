"""Bereich „Steuern“ (Spec 10c A1, A120; Plan P2, D11/D12): ``/steuern/fristen``.

Schritt 9 legt den Punkt der Navigation (ohne Zähler, A128) und die Seite mit ihrem
Leerzustand an; die Fristenliste selbst folgt in Schritt 10. Mit ``HX-Request`` nur der
Inhalt."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse

from accounti.api.registry import Bereich, Navigationspunkt
from accounti.api.sitzung import Angemeldet, erfordert
from accounti.api.vorlagen import seite
from accounti.i18n import N_
from accounti.models.auth import Recht

router = APIRouter()

NAVIGATION = [
    Navigationspunkt(
        N_("Steuern"), "/steuern/fristen", Bereich.STEUERN, "calendar", Recht.LESEN
    )
]


@router.get("/steuern/fristen", response_class=HTMLResponse)
async def fristen(
    request: Request, a: Annotated[Angemeldet, Depends(erfordert(Recht.LESEN))]
) -> HTMLResponse:
    return await seite(
        request, "steuern_fristen.html", {"titel": N_("Fristen")}, teil="inhalt"
    )
