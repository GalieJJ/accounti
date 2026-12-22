"""``accounti fristen`` — Fristen der Umsatzsteuer-Meldungen (Baustein 9).

Zwei Formen (Baustein 10c P2, A120):

- ``--jahr`` (Standard ohne die folgenden Optionen): der Fristenkalender eines Jahres
  wie bisher.
- ``--monate``, ``--ab`` oder ``--json``: die Fristen der nächsten Monate und alle
  überfälligen mit Stand aus Freigaben und Übermittlungsprotokoll
  (``steuer.fristenliste``).
"""

from __future__ import annotations

import json
from datetime import date
from typing import TYPE_CHECKING

import typer
from rich.markup import escape

from accounti.befehle import DB_OPTION, KONFIG_OPTION, console

if TYPE_CHECKING:
    from accounti.steuer.fristen import Frist
    from accounti.steuer.fristenliste import Fristeintrag

NAME = "fristen"
befehl = typer.Typer(help="Fristenkalender: UStVA, Sondervorauszahlung, ZM, OSS.")

_FUER_ALLE_JAHRE = " (mit --monate für alle Jahre des Fensters)"


@befehl.callback(invoke_without_command=True)
def fristen(
    jahr: int | None = typer.Option(
        None, "--jahr", help="Kalender eines Meldejahres (Standard: laufendes Jahr)"
    ),
    monate: int | None = typer.Option(
        None,
        "--monate",
        min=1,
        help="Fristen der nächsten N Monate mit Stand und überfälligen "
        "(Standard 12 mit --ab oder --json)",
    ),
    ab: str | None = typer.Option(
        None, "--ab", help="Stichtag JJJJ-MM-TT für --monate (Standard: heute)"
    ),
    als_json: bool = typer.Option(
        False, "--json", help="Maschinenlesbar (Fristen mit Stand, wie --monate)"
    ),
    quartal: bool | None = typer.Option(
        None,
        "--quartal/--monat",
        help="Voranmeldungszeitraum (sonst Konfiguration)" + _FUER_ALLE_JAHRE,
    ),
    dauerfrist: bool | None = typer.Option(
        None,
        "--dauerfrist/--ohne-dauerfrist",
        help="Dauerfristverlängerung" + _FUER_ALLE_JAHRE,
    ),
    zm: str | None = typer.Option(
        None,
        "--zm",
        help="ZM-Meldezeitraum: monat, quartal (sonst elster.zm_zeitraum)",
    ),
    oss: bool = typer.Option(
        False, "--oss", help="OSS-Fristen zeigen" + _FUER_ALLE_JAHRE
    ),
    bundesland: str | None = typer.Option(
        None, "--bundesland", help="Feiertage des Landes, z.B. BY"
    ),
    db: str = DB_OPTION,  # bindet den Stand der Einstellungen (Baustein 10c P4)
    config: str = KONFIG_OPTION,
) -> None:
    """Fristen — verschoben nach § 108 Abs. 3 AO."""
    if zm not in (None, "monat", "quartal"):
        console.print("[red]--zm erwartet monat oder quartal[/red]")
        raise typer.Exit(2)
    liste_gewaehlt = monate is not None or ab is not None or als_json
    if jahr is not None and liste_gewaehlt:
        console.print(
            "[red]--jahr zeigt den Kalender eines Jahres — nicht zusammen mit "
            "--monate, --ab oder --json[/red]"
        )
        raise typer.Exit(2)
    if liste_gewaehlt:
        _fristenliste(
            db,
            config,
            monate=monate or 12,
            heute=_stichtag(ab),
            als_json=als_json,
            quartal=quartal,
            dauerfrist=dauerfrist,
            zm=zm,
            oss=oss,
            bundesland=bundesland,
        )
        return
    _kalender(
        config,
        jahr=jahr if jahr is not None else date.today().year,
        quartal=quartal,
        dauerfrist=dauerfrist,
        zm=zm,
        oss=oss,
        bundesland=bundesland,
    )


def _stichtag(text: str | None) -> date:
    if text is None:
        return date.today()
    try:
        return date.fromisoformat(text)
    except ValueError as fehler:
        console.print(f"[red]--ab {escape(text)!r}: bitte als JJJJ-MM-TT angeben[/red]")
        raise typer.Exit(2) from fehler


def _kalender(
    config: str,
    *,
    jahr: int,
    quartal: bool | None,
    dauerfrist: bool | None,
    zm: str | None,
    oss: bool,
    bundesland: str | None,
) -> None:
    """Der Fristenkalender eines Jahres (wie vor P2)."""
    from rich.table import Table

    from accounti.anzeige import datum_de
    from accounti.elster.konfiguration import (
        BUNDESLAENDER,
        KonfigurationError,
        lade_elster,
        lade_oss,
    )
    from accounti.steuer.fristen import fristenkalender

    try:
        einstellungen = lade_elster(config)
        # mandant.oss je Quartal (Periodenwert, Baustein 10c P4)
        oss_quartale = frozenset(
            q for q in range(1, 5) if lade_oss(config, date(jahr, 3 * q - 2, 1))
        )
    except KonfigurationError as fehler:
        console.print(f"[red]{escape(str(fehler))}[/red]")
        raise typer.Exit(2) from fehler
    land = (bundesland or einstellungen.bundesland or "").upper() or None
    if land is not None and land not in BUNDESLAENDER:
        console.print(f"[red]Bundesland {escape(land)} unbekannt[/red]")
        raise typer.Exit(2)
    # Periodenwerte (Baustein 10c P4): die Werte dieses Jahres
    art = einstellungen.voranmeldungszeitraum_fuer(jahr)
    if zm is None:  # elster.zm_zeitraum wie in der Liste (Plan P2, Prüfung A, F5)
        zm = einstellungen.zm_zeitraum
    if quartal is not None:
        art = "quartal" if quartal else "monat"
    kalender = fristenkalender(
        jahr,
        voranmeldungszeitraum=art,
        dauerfrist=(
            einstellungen.dauerfrist_fuer(jahr) if dauerfrist is None else dauerfrist
        ),
        zm="quartal" if zm == "quartal" else "monat" if zm == "monat" else None,
        oss=oss or oss_quartale,
        bundesland=land,
    )
    feiertage = BUNDESLAENDER[land] if land else "bundeseinheitliche Feiertage"
    tabelle = Table(title=f"Fristenkalender {jahr} ({feiertage})")
    for spalte in ("Fällig am", "Meldung", "Zeitraum", "Hinweis"):
        tabelle.add_column(spalte, overflow="fold")
    heute = date.today()
    for f in kalender:
        stil = "dim" if f.faellig_am < heute else None
        tabelle.add_row(
            datum_de(f.faellig_am), f.art, f.zeitraum, _verschoben(f), style=stil
        )
    console.print(tabelle)
    _legende(kalender)


def _verschoben(f: Frist) -> str:
    from accounti.anzeige import datum_de

    return f"statt {datum_de(f.gesetzlich)} ({f.grund})" if f.verschoben else ""


def _legende(fristen: list[Frist]) -> None:
    namen = {f.art: f.bezeichnung for f in fristen}
    if namen:
        console.print(
            "[dim]" + " · ".join(f"{a} = {n}" for a, n in namen.items()) + "[/dim]"
        )
    console.print(
        "[dim]§ 108 Abs. 3 AO: Fristende an Samstag, Sonntag oder Feiertag → nächster "
        "Werktag; ZM mit den Feiertagen am Sitz des BZSt (NW); OSS unverschoben.[/dim]"
    )


def _fristenliste(
    db: str,
    config: str,
    *,
    monate: int,
    heute: date,
    als_json: bool,
    quartal: bool | None,
    dauerfrist: bool | None,
    zm: str | None,
    oss: bool,
    bundesland: str | None,
) -> None:
    """Fristen der nächsten ``monate`` Monate ab ``heute`` mit Stand (A120). Die
    Überschreibungen gelten für alle Jahre des Fensters (F23)."""
    from accounti.db import init_db, session_factory
    from accounti.elster.konfiguration import BUNDESLAENDER, KonfigurationError
    from accounti.steuer.fristenliste import (
        fristenliste,
        fristwerte,
        jahre_im_fenster,
        lade_meldegeschichten,
    )

    engine, make_session = session_factory(db)
    init_db(engine)
    try:
        with make_session() as s:
            geschichte = lade_meldegeschichten(s)
            try:
                werte = fristwerte(
                    config,
                    jahre_im_fenster(heute, monate, geschichte),
                    zm=zm,
                    voranmeldungszeitraum=(
                        None if quartal is None else "quartal" if quartal else "monat"
                    ),
                    dauerfrist=dauerfrist,
                    oss=True if oss else None,
                    bundesland=bundesland,
                )
            except (KonfigurationError, ValueError) as fehler:
                console.print(f"[red]{escape(str(fehler))}[/red]")
                raise typer.Exit(2) from fehler
            eintraege = fristenliste(
                s, heute, werte, monate=monate, geschichte=geschichte
            )
    finally:
        engine.dispose()
    if als_json:
        from accounti.anzeige import json_ohne_steuerzeichen

        typer.echo(
            json_ohne_steuerzeichen(
                json.dumps(
                    [_als_dict(e) for e in eintraege], ensure_ascii=False, indent=2
                )
            )
        )
        return
    land = werte.bundesland
    feiertage = BUNDESLAENDER[land] if land else "bundeseinheitliche Feiertage"
    _tabelle(eintraege, heute, monate, feiertage)


def _als_dict(e: Fristeintrag) -> dict[str, object]:
    f = e.frist
    return {
        "art": f.art,
        "bezeichnung": f.bezeichnung,
        "zeitraum": f.zeitraum,
        "faellig_am": f.faellig_am.isoformat(),
        "gesetzlich": f.gesetzlich.isoformat(),
        "grund": f.grund,
        "resttage": e.resttage,
        "stand": e.stand.value,
        "erste_person": e.erste_person,
        "berichtigung": e.berichtigung.value if e.berichtigung else None,
        "meldeweg": e.meldeweg,
    }


def _tabelle(
    eintraege: list[Fristeintrag], heute: date, monate: int, feiertage: str
) -> None:
    from rich.table import Table

    from accounti.anzeige import datum_de
    from accounti.steuer.fristenliste import MELDEARTEN, Stufe

    tabelle = Table(
        title=f"Fristen ab {datum_de(heute)} – {monate} Monate ({feiertage})"
    )
    for spalte in ("Fällig am", "Meldung", "Zeitraum", "Stand", "Hinweis"):
        tabelle.add_column(spalte, overflow="fold")
    for e in eintraege:
        hinweis = [_dringlichkeit(e), _verschoben(e.frist)]
        stil = {Stufe.UEBERFAELLIG: "red", Stufe.HEUTE: "yellow"}.get(e.stufe)
        tabelle.add_row(
            datum_de(e.frist.faellig_am),
            e.frist.art,
            e.frist.zeitraum,
            escape(_stand_text(e)),
            "; ".join(h for h in hinweis if h),
            style=stil,
        )
    console.print(tabelle)
    if not eintraege:
        console.print("Keine Fristen in diesem Zeitraum.")
    # Meldearten ganz ohne Meldeweg (D6b); ein Zeitraum vor der Untergrenze ist neutral,
    # die Meldeart hat aber einen Meldeweg
    arten = {e.frist.art for e in eintraege if e.frist.art in MELDEARTEN}
    ohne_meldeweg = sorted(arten - {e.frist.art for e in eintraege if e.meldeweg})
    if ohne_meldeweg:
        console.print(
            f"[dim]{', '.join(ohne_meldeweg)}: noch keine Freigabe oder Übermittlung "
            "über accounti — nur künftige Fristen, ohne Stand und ohne überfällige "
            "(eine Abgabe anderswo sieht accounti nicht).[/dim]"
        )
    _legende([e.frist for e in eintraege])


_STAND_TEXT = {
    "offen": "offen",
    "vorbereitet": "vorbereitet",
    "eine_von_zwei": "1 von 2",
    "freigegeben": "freigegeben",
    "uebermittelt": "übermittelt",
    "im_portal": "im BZSt-Portal",
}


def _stand_text(e: Fristeintrag) -> str:
    text = _STAND_TEXT[e.stand.value]
    if e.erste_person and e.berichtigung is None:
        text += f" ({e.erste_person})"
    if e.berichtigung is not None:
        text += f", Berichtigung {_STAND_TEXT[e.berichtigung.value]}"
        if e.erste_person:
            text += f" ({e.erste_person})"
    return text


def _dringlichkeit(e: Fristeintrag) -> str:
    from accounti.steuer.fristenliste import Stufe

    if e.stufe is Stufe.UEBERFAELLIG:
        tage = -e.resttage
        return f"überfällig seit {tage} Tag{'en' if tage != 1 else ''}"
    if e.stufe is Stufe.HEUTE:
        return "heute fällig"
    if e.stufe is Stufe.BALD:
        return f"in {e.resttage} Tag{'en' if e.resttage != 1 else ''}"
    return ""
