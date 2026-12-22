"""``accounti uebersicht`` — was heute zu tun ist, wie die Startseite (Baustein 10c P2,
A20, AK14; Plan D30).

Dieselbe Fachfunktion wie die Seite (``uebersicht.lade_uebersicht``) mit denselben
Zielen (Registry der Seiten). Die anderen Gesellschaften zählt derselbe Kern wie im Web
(``api.geruest.zaehle_andere``): nur lesend, mit Frist, eine fehlende SQLite-Datei
entsteht nicht (T11). Ihre Rechte kommen mit eingerichteten Benutzern je Gesellschaft
aus der Systemdatenbank (für ``--person``), sonst aus ``--rolle`` (F9).

``--json`` liefert ``uebersicht.als_dict`` mit ``lage.system`` und
``andere_gesellschaften``. Sind die Einstellungen nicht lesbar, fehlen die Karten, die
sie brauchen (``lage.einstellungen_lesbar``), Exit 0 (D21a).
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Sequence
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any, NoReturn

import typer
from rich.markup import escape

from accounti.befehle import DB_OPTION, KONFIG_OPTION, console

if TYPE_CHECKING:
    from accounti.api.geruest import AndereGesellschaft
    from accounti.api.registry import Navigationspunkt
    from accounti.betrieb.gesellschaften import Gesellschaft
    from accounti.models.auth import Recht
    from accounti.uebersicht import Karte, Uebersicht, Uebersichtseinstellungen, Zahl
    from accounti.uebersicht.system import Systemlage

NAME = "uebersicht"
befehl = typer.Typer(help="Übersicht: was heute zu tun ist (wie die Startseite).")

ROLLE_OPTION = typer.Option(
    [],
    "--rolle",
    help="Sicht einer Rolle: betrachter, buchhalter, freigeber, verwalter "
    "(mehrfach; Standard: alle)",
)

_PILLE = {0: "überfällig", 1: "heute fällig", 2: "bald fällig"}


def _ende(text: str) -> NoReturn:
    console.print(f"[red]{escape(text)}[/red]")
    raise typer.Exit(2)


@befehl.callback(invoke_without_command=True)
def uebersicht(
    als_json: bool = typer.Option(
        False, "--json", help="Maschinenlesbar — dieselben Zahlen wie die Seite"
    ),
    rolle: list[str] = ROLLE_OPTION,
    person: str | None = typer.Option(
        None,
        "--person",
        help="Für „an mich“ und den Stand der Freigaben (Standard: aufgaben.ich, "
        "ACCOUNTI_BENUTZER, Anmeldename)",
    ),
    stichtag: str | None = typer.Option(
        None, "--stichtag", help="Stichtag JJJJ-MM-TT (Standard: heute)"
    ),
    db: str = DB_OPTION,  # bindet den Stand der Einstellungen (Baustein 10c P4)
    config: str = KONFIG_OPTION,
) -> None:
    """Heute zu tun: Karten mit offenen Einträgen, Erledigt, andere Gesellschaften."""
    from accounti.uebersicht import Uebersichtseinstellungen, als_dict, lade_uebersicht

    rechte = _rechte(rolle)
    heute = _stichtag(stichtag)
    jetzt = datetime.combine(heute, datetime.now().time())
    einstellungen = Uebersichtseinstellungen(config)
    person = person or _person(einstellungen)
    lage, rechte_je = _systemlage(db, config, person, rechte, jetzt)
    ziele, punkte = _registry()

    from accounti.db import init_db, session_factory

    engine, fabrik = session_factory(db)
    init_db(engine)
    try:
        with fabrik() as s:
            u = lade_uebersicht(
                s,
                rechte,
                heute,
                einstellungen,
                person=person,
                ziele=ziele,
                system=lage,
                jetzt=jetzt,
            )
    finally:
        engine.dispose()
    andere = _andere(punkte, rechte_je, heute)
    if als_json:
        from accounti.anzeige import json_ohne_steuerzeichen

        daten = als_dict(u)
        daten["lage"]["system"] = {
            "gesperrte": lage.gesperrte,
            "schluessel_fehlt": lage.schluessel_fehlt,
            "abweichungen": list(lage.abweichungen),
        }
        daten["andere_gesellschaften"] = [
            {
                "kuerzel": a.gesellschaft.kuerzel,
                "name": a.gesellschaft.name,
                "pruefen": a.pruefen,
                "freigaben": a.freigaben,
                "erreichbar": a.erreichbar,
            }
            for a in andere
        ]
        typer.echo(
            json_ohne_steuerzeichen(json.dumps(daten, ensure_ascii=False, indent=2))
        )
        return
    _text(u, andere)


def _rechte(rollen: Sequence[str]) -> frozenset[Recht]:
    """Rechte der Rollen; ohne Angabe alle vier — wie die Server-Shell heute liest."""
    from accounti.models.auth import ROLLEN_RECHTE, Rolle

    gewaehlt = []
    for name in rollen:
        try:
            gewaehlt.append(Rolle(name.strip().lower()))
        except ValueError:
            erlaubt = ", ".join(r.value for r in Rolle)
            _ende(f"Rolle {name!r} unbekannt — erlaubt: {erlaubt}")
    rechte: set[Recht] = set()
    for r in gewaehlt or list(Rolle):
        rechte |= ROLLEN_RECHTE[r]
    return frozenset(rechte)


def _stichtag(text: str | None) -> date:
    if text is None:
        return date.today()
    try:
        return date.fromisoformat(text)
    except ValueError:
        _ende(f"--stichtag {text!r}: erwartet JJJJ-MM-TT")


def _person(einstellungen: Uebersichtseinstellungen) -> str:
    from accounti.aufgaben.zustaendigkeit import wer_bin_ich
    from accounti.auth.cli import aktueller_benutzername
    from accounti.uebersicht.karten import NICHT_LESBAR

    try:
        return wer_bin_ich(einstellungen.aufgaben())
    except NICHT_LESBAR:
        return aktueller_benutzername()  # die Karten melden „nicht lesbar“


def _systemlage(
    db: str, config: str, person: str, rechte: frozenset[Recht], jetzt: datetime
) -> tuple[Systemlage, dict[str, frozenset[Recht]]]:
    """Systemlage (D18) und die Rechte je anderer Gesellschaft (F9): mit eingerichteten
    Benutzern aus der Systemdatenbank für ``person``, sonst ``rechte`` für alle."""
    from accounti.auth.cli import systemsitzung
    from accounti.auth.dienst import rechte_in
    from accounti.betrieb.kontext import aktueller_kontext
    from accounti.db.repo_auth import anzahl_benutzer, lade_benutzer
    from accounti.konfiguration import KonfigurationError
    from accounti.models.auth import Recht
    from accounti.uebersicht.system import lade_systemlage

    kontext = aktueller_kontext()
    pfad = config if Recht.VERWALTEN in rechte else None
    try:
        with systemsitzung(db) as ss:
            if not anzahl_benutzer(ss):
                lage = lade_systemlage(None, kontext.kuerzel, jetzt, pfad)
                return lage, {g.kuerzel: rechte for g in _gesellschaften()}
            lage = lade_systemlage(ss, kontext.kuerzel, jetzt, pfad)
            benutzer = lade_benutzer(ss, person)
            if benutzer is None:
                return lage, {}
            return lage, {
                g.kuerzel: frozenset(rechte_in(ss, benutzer.id, g.kuerzel))
                for g in _gesellschaften()
            }
    except KonfigurationError as fehler:
        _ende(str(fehler))


def _gesellschaften() -> list[Gesellschaft]:
    """Die anderen Gesellschaften der Registry; eine mit fehlender Variable fehlt."""
    from accounti.betrieb.kontext import aktueller_kontext
    from accounti.konfiguration import KonfigurationError

    kontext = aktueller_kontext()
    gefunden = []
    for kuerzel in sorted(kontext.registry.eintraege):
        if kuerzel == kontext.kuerzel:
            continue
        try:
            gefunden.append(kontext.registry.finde(kuerzel))
        except KonfigurationError:
            continue
    return gefunden


def _registry() -> tuple[frozenset[str], list[Navigationspunkt]]:
    import accounti.api.seiten as seiten
    from accounti.api.registry import (
        endpunkte,
        navigation,
        registrierte_ziele,
        routermodule,
    )

    module = routermodule(seiten)
    punkte = navigation(module)
    return registrierte_ziele(punkte, endpunkte(module)), punkte


def _andere(
    punkte: Sequence[Navigationspunkt],
    rechte_je: dict[str, frozenset[Recht]],
    heute: date,
) -> list[AndereGesellschaft]:
    """Die Zähler der anderen Gesellschaften wie im Web (D30), auch die mit
    Einstellungen (D14): je Gesellschaft ihre Konfiguration und eine eigene Quelle mit
    kurzer Wartezeit (``ZAEHLER_QUELLE_WARTEN``)."""
    if not rechte_je:
        return []
    import asyncio

    from accounti.api.dienste import ZAEHLER_QUELLE_WARTEN
    from accounti.api.geruest import zaehle_andere
    from accounti.api.lesezugriff import Lesezugriff
    from accounti.api.registry import Zaehlkontext
    from accounti.einstellungen.leser import DatenbankQuelle

    def kontext(g: Gesellschaft) -> Zaehlkontext:
        quelle = DatenbankQuelle(g.datenbank, wartezeit=ZAEHLER_QUELLE_WARTEN)
        return Zaehlkontext(g.konfiguration, quelle, heute)

    lesezugriff = Lesezugriff()
    try:
        return asyncio.run(
            zaehle_andere(lesezugriff, punkte, _gesellschaften(), rechte_je, kontext)
        )
    finally:
        lesezugriff.schliesse()


# ---------------------------------------------------------------------------
# Textausgabe
# ---------------------------------------------------------------------------


def _anzeige(wert: object) -> str:
    from accounti.anzeige import datum_de

    if wert is None:
        return "—"
    if isinstance(wert, datetime):
        return f"{datum_de(wert.date())} {wert:%H:%M}"
    if isinstance(wert, date):
        return datum_de(wert)
    return str(wert)


def _fuelle(text: str | None, werte: Any) -> str:
    if not text:
        return ""
    if "%(" not in text:
        return text
    return text % {name: _anzeige(wert) for name, wert in werte.items()}


def _zahl(z: Zahl) -> str:
    from accounti.anzeige import betrag_de

    wert = f"{betrag_de(z.wert)} €" if isinstance(z.wert, Decimal) else str(z.wert)
    return f"{wert} → {z.ziel}"


def _karte_text(k: Karte) -> None:
    from accounti.uebersicht import Kartenart

    kopf = f"[bold]{escape(k.titel)}[/bold]"
    if k.anzahl is not None:
        kopf += f" ({escape(_zahl(k.anzahl))})"
    if k.stufe in _PILLE:
        kopf += f" [yellow]{_PILLE[k.stufe]}[/yellow]"
    if k.warnung:
        kopf += f" [red]{escape(k.warnung)}[/red]"
    console.print(kopf)
    for e in k.eintraege:
        titel = _fuelle(e.titel, e.werte)
        if k.art is Kartenart.FRISTEN:  # wie die Startseite mit Zeitraum (FA-5, GA-8)
            titel += f" {e.werte['zeitraum']}"
        teile = [titel]
        if e.neben:
            teile.append(_fuelle(e.neben, e.werte))
        if e.stand:
            teile.append(_fuelle(e.stand, e.werte))
        if e.zahl is not None:
            teile.append(_zahl(e.zahl))
        elif e.ziel is not None:
            teile.append(f"→ {e.ziel}")
        console.print("  • " + escape(" — ".join(t for t in teile if t)))
    for meldung in k.meldungen:
        console.print("  • " + escape(meldung))
    if k.hauptaktion is not None:
        a = k.hauptaktion
        console.print("  " + escape(f"[{a.text} → {a.ziel}]"))


def _text(u: Uebersicht, andere: Iterable[AndereGesellschaft]) -> None:
    from accounti.anzeige import datum_de
    from accounti.uebersicht import TITEL

    console.print(f"[bold]Übersicht — {datum_de(u.heute)}[/bold]")
    if not u.einstellungen_lesbar:
        console.print(
            "[red]Einstellungen nicht lesbar — accounti einstellungen pruefen[/red]"
        )
    ueberfaellig, heute = u.dringend
    satz = []
    if ueberfaellig:
        satz.append(f"Überfällig: {', '.join(TITEL[a] for a in ueberfaellig)}.")
    if heute:
        satz.append(f"Heute fällig: {', '.join(TITEL[a] for a in heute)}.")
    if satz:
        console.print(escape(" ".join(satz)))
    if u.alles_erledigt:
        zeile = "Alles erledigt"
        if u.letzter_bankabruf is not None:
            zeile += f" — letzter Bankabruf {_anzeige(u.letzter_bankabruf)}"
        console.print(f"[green]{escape(zeile)}[/green]")
    elif u.karten:
        console.print("[bold]Heute zu tun[/bold]")
    for k in u.karten:
        _karte_text(k)
    if u.erledigt:
        console.print(escape("Erledigt: " + ", ".join(TITEL[a] for a in u.erledigt)))
    if u.naechste_frist is not None:
        f = u.naechste_frist.frist
        console.print(
            escape(
                f"Nächste Steuerfrist: {f.bezeichnung} {f.zeitraum} am "
                f"{datum_de(f.faellig_am)} → /steuern/fristen"
            )
        )
    andere = list(andere)
    if andere:
        console.print("[bold]In anderen Gesellschaften[/bold]")
        for a in andere:
            console.print("  " + escape(f"{a.gesellschaft.name}: {_offen(a)}"))


def _offen(a: AndereGesellschaft) -> str:
    """Wie die Zeile im Web (D15): nur Zahlen über 0; „nichts offen“ nur, wenn jede
    Zahl da und 0 ist — fehlt eine (D14), steht „Zahlen unvollständig“ da (Prüfung
    B, B2)."""
    if not a.erreichbar:
        return "nicht erreichbar"
    if a.nichts_offen:
        return "nichts offen"
    teile = []
    if a.pruefen:
        teile.append(f"{a.pruefen} zu prüfen")
    if a.freigaben:
        teile.append(f"{a.freigaben} Freigaben")
    if not a.vollstaendig:
        teile.append("Zahlen unvollständig")
    return ", ".join(teile)
