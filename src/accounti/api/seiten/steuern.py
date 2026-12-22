"""Bereich „Steuern“ (Spec 10c A1, A120; Plan P2, D6b, D13, D28): ``/steuern/fristen``.

Die Fristenliste der nächsten zwölf Monate und alle überfälligen, mit Stand — dieselbe
Fachfunktion wie ``accounti fristen --monate 12 --json`` (``steuer.fristenliste``,
AK64), mit den Fristwerten aus dem gebundenen Stand der Anfrage. Nur lesend (``LESEN``);
„vorbereitet“ und „1 von 2“ führen auf die Freigabe in ``/freigaben``. Mit
``HX-Request`` nur der Inhalt.

Texte (D28, F19): ``Frist.bezeichnung`` bleibt deutsch für die CLI; die Oberfläche
übersetzt die Arten über ``FRISTART_TEXT`` und Samstag/Sonntag über ``GRUND_TEXT``.
Feiertagsnamen bleiben deutsch (Grenze).
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from accounti.api.registry import Bereich, Navigationspunkt
from accounti.api.sitzung import Angemeldet, dienste_von, erfordert, gesellschaft_db
from accounti.api.vorlagen import seite
from accounti.i18n import N_
from accounti.models.auth import Recht

if TYPE_CHECKING:
    from accounti.steuer.fristenliste import Fristeintrag

router = APIRouter()

NAVIGATION = [
    Navigationspunkt(
        N_("Steuern"), "/steuern/fristen", Bereich.STEUERN, "calendar", Recht.LESEN
    )
]

# Art der Frist (``Frist.art``) → (Langform, Kurzform) für alle Arten aus
# ``fristenkalender`` (D28, GD O10); die Kurzform tragen die Karten der Übersicht
FRISTART_TEXT: dict[str, tuple[str, str]] = {
    "UStVA": (N_("Umsatzsteuer-Voranmeldung"), N_("USt-VA")),
    "Sondervorauszahlung": (
        N_("Dauerfristverlängerung/Sondervorauszahlung"),
        N_("Sondervorauszahlung"),
    ),
    "ZM": (N_("Zusammenfassende Meldung"), N_("ZM")),
    "OSS": (N_("OSS-Steuererklärung"), N_("OSS")),
}
# Grund einer Verschiebung aus ``kein_werktag``; Feiertagsnamen bleiben deutsch
GRUND_TEXT = {"Samstag": N_("Samstag"), "Sonntag": N_("Sonntag")}
# Meldestand → (Art der Pille, Wort); „1 von 2“ gibt es nur mit elster.vier_augen
STAND_TEXT: dict[str, tuple[str, str]] = {
    "offen": ("neutral", N_("offen")),
    "vorbereitet": ("info", N_("vorbereitet")),
    "eine_von_zwei": ("info", N_("1 von 2 Freigaben")),
    "freigegeben": ("ok", N_("freigegeben")),
    "uebermittelt": ("ok", N_("übermittelt")),
    "im_portal": ("neutral", N_("Abgabe im BZSt-Portal")),
}
# Meldeart ganz ohne Meldeweg über accounti (D6b, W13): die Zeile über der Tabelle
MELDEZEILE = {
    "UStVA": N_(
        "Umsatzsteuer-Voranmeldung noch nie über accounti freigegeben — Stand und "
        "‚überfällig‘ erscheinen ab der ersten Freigabe (Freigaben › Anderer Zeitraum "
        "… oder accounti ustva freigeben)."
    ),
    "Sondervorauszahlung": N_(
        "Dauerfristverlängerung noch nie über accounti freigegeben — Stand und "
        "‚überfällig‘ erscheinen ab der ersten Freigabe (accounti ustva dauerfrist "
        "--freigeben)."
    ),
}


def lade_fristen(s: Session, pfad: str | Path, heute: date) -> list[Fristeintrag]:
    """Die Fristenliste wie ``accounti fristen --monate 12`` — im Threadpool: Der
    Stand der Einstellungen ist an das Stand-Objekt gebunden
    (``api/einstellungsstand.py``)."""
    from accounti.steuer import fristenliste as liste
    from accounti.uebersicht.karten import MONATE

    geschichte = liste.lade_meldegeschichten(s)
    werte = liste.fristwerte(pfad, liste.jahre_im_fenster(heute, MONATE, geschichte))
    return liste.fristenliste(s, heute, werte, monate=MONATE, geschichte=geschichte)


def ohne_meldeweg(eintraege: list[Fristeintrag]) -> list[str]:
    """Meldearten (USt-VA, Sondervorauszahlung), bei denen **kein** Eintrag einen
    Meldeweg über accounti hat (W13) — ein Zeitraum vor der Untergrenze zählt nicht."""
    from accounti.steuer.fristenliste import MELDEARTEN

    arten = [art for art in MELDEARTEN if any(e.frist.art == art for e in eintraege)]
    return [
        art
        for art in arten
        if not any(e.meldeweg for e in eintraege if e.frist.art == art)
    ]


@router.get("/steuern/fristen", response_class=HTMLResponse)
async def fristen(
    request: Request,
    a: Annotated[Angemeldet, Depends(erfordert(Recht.LESEN))],
    s: Annotated[Session, Depends(gesellschaft_db)],
) -> HTMLResponse:
    heute = dienste_von(request).uhr().date()
    eintraege = await run_in_threadpool(
        lade_fristen, s, a.gesellschaft.konfiguration, heute
    )
    return await seite(
        request,
        "steuern_fristen.html",
        {
            "titel": N_("Fristen"),
            "eintraege": eintraege,
            "meldezeilen": [MELDEZEILE[art] for art in ohne_meldeweg(eintraege)],
            "fristart": FRISTART_TEXT,
            "grund_text": GRUND_TEXT,
            "stand_text": STAND_TEXT,
        },
        teil="inhalt",
    )
