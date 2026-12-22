"""Gesellschaft wechseln — die Sitzung trägt die aktive Gesellschaft.

``GET /gesellschaft`` (Baustein 10c, Plan P1 Schritt 8) zeigt die Gesellschaften mit
Rolle samt Marke und Zählern (über den Lesezugriff, mit Frist; eine nicht erreichbare
steht als „nicht erreichbar“ da); gewechselt wird mit ``POST /gesellschaft``. Das
optionale Feld ``weiter`` (Plan P2, D15: die Zahlen in „In anderen Gesellschaften“)
führt nach dem Wechsel auf die Liste — nur relative Pfade (``sicheres_ziel``), sonst
``/``."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from starlette.concurrency import run_in_threadpool

from accounti.api.formular import formular
from accounti.api.geruest import gesellschaften_mit_zaehlern
from accounti.api.seiten.anmeldung import sicheres_ziel
from accounti.api.sitzung import AngemeldetDep, dienste_von
from accounti.api.vorlagen import Seitenfehler, seite
from accounti.auth.dienst import ereignis, wechsle_gesellschaft
from accounti.i18n import N_, Text

router = APIRouter()


@router.get("/gesellschaft", response_class=HTMLResponse)
async def liste(request: Request, a: AngemeldetDep) -> HTMLResponse:
    zeilen = await gesellschaften_mit_zaehlern(request, a)
    werte = {"titel": N_("Gesellschaft wechseln"), "zeilen": zeilen}
    return await seite(request, "gesellschaften.html", werte, teil="inhalt")


@router.post("/gesellschaft")
async def wechseln(request: Request, a: AngemeldetDep) -> Response:
    felder = await formular(request)
    kuerzel = felder.get("kuerzel", "")
    if kuerzel not in {g.kuerzel for g in a.gesellschaften}:
        raise Seitenfehler(
            403,
            Text("Kein Zugriff auf diese Gesellschaft"),
            titel=N_("Keine Berechtigung"),
        )
    dienste = dienste_von(request)

    def speichern() -> None:
        with dienste.system() as s:
            jetzt = dienste.uhr()
            wechsle_gesellschaft(s, a.sitzung, kuerzel, jetzt)
            ereignis(
                s,
                "gesellschaft_gewechselt",
                jetzt,
                a.benutzer.name,
                quelle="web",
                gesellschaft=kuerzel,
            )
            s.commit()

    await run_in_threadpool(speichern)
    return RedirectResponse(sicheres_ziel(felder.get("weiter")), status_code=303)
