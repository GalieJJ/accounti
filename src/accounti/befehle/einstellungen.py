"""``accounti einstellungen`` — Einstellungen in der Datenbank (Baustein 10c P4b,
Spec A43, A48, A49; Plan Schritt 12, 13, D12, D13, D17).

Lesend: ``zeigen``, ``verlauf``, ``pruefen``, ``export`` (P4c), ``antraege``,
``geheimnis liste`` — ohne Rechteprüfung (10a: Wer die CLI aufrufen kann, kann die
Datenbank lesen).

Schreibend: ``setzen``, ``uebernehmen``, ``geheimnis setzen|entfernen`` brauchen mit
eingerichteten Benutzern ``VERWALTEN`` und **immer** den Einmalcode — in der CLI gibt
es keinen Verwaltungsmodus (E6, D12). ``antraege bestaetigen`` braucht das Recht der
Kontrolle und eine zweite Person; ``antraege ablehnen`` bestimmt das Recht aus Antrag
und Person (N7). Ein Fachfehler kommt vor der Code-Abfrage (Fachprobe, zurückgerollt):
Der Code bleibt dann unverbraucht. Ohne Benutzer läuft alles wie bisher; die Person
bei K3 ist dann der Anmeldename (D13).

Meldungen nennen Felder, nie Werte; Geheimnisse kommen nur über stdin bzw. eine
verdeckte Eingabe, nie als Argument (A48). Freitext aus der Datenbank (Grund, Person,
Antragsteller, Entscheidung) steht maskiert im Terminal (``anzeige.maskiere``, auch in
``--json``): Eine alte oder roh eingefügte Zeile steuert das Terminal nicht und
überschreibt keine Zeile davor (Prüfung P4b sicher-1).
"""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

import typer
from rich.console import Console
from rich.markup import escape

from accounti.anzeige import json_ohne_steuerzeichen, maskiere
from accounti.befehle import DB_OPTION, KONFIG_OPTION, console

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from accounti.einstellungen.dienst import Berechtigte, Bestaetigung
    from accounti.models.auth import Recht
    from accounti.models.einstellungen import Antrag, Ergebnis

NAME = "einstellungen"
befehl = typer.Typer(
    help="Einstellungen in der Datenbank: zeigen, setzen, Verlauf, Anträge, "
    "Geheimnisse.",
    no_args_is_help=True,
)
geheimnis_befehl = typer.Typer(
    help="Geheimnisse (SMTP-Passwort, API-Schlüssel, Webhook-Adresse, ELSTER-PIN) — "
    "nur verschlüsselt, Wert nur über stdin.",
    no_args_is_help=True,
)
befehl.add_typer(geheimnis_befehl, name="geheimnis")
antraege_befehl = typer.Typer(
    help="Anträge (K3): Lockerungen einer aktiven Kontrolle, bestätigt von einer "
    "zweiten Person."
)
befehl.add_typer(antraege_befehl, name="antraege")

GRUND_OPTION = typer.Option(
    ..., "--grund", help="Grund der Änderung (Pflicht, steht im Journal)"
)
JSON_OPTION = typer.Option(False, "--json", help="Maschinenlesbar")
DATEI_OPTION = typer.Option(
    None, "--datei", help="ganzer Abschnitt aus einer YAML-Datei (höchstens 64 KB)"
)
ABSCHNITTE_ARGUMENT = typer.Argument(
    None, help="Abschnitte (ohne: alle der Datei, außer festgelegten)"
)
ZIEL_OPTION = typer.Option(
    None, "--ziel", help="in diese Datei (neu, nur für den Eigentümer lesbar)"
)
GRENZE = 64 * 1024  # Bytes für --datei und ein Geheimnis (wie leser.parse_text)


def _fehler(text: str, *, err: bool = False) -> typer.Exit:
    """Meldung in Rot, Exit 1 — mit ``err`` auf stderr (``export``: stdout trägt das
    YAML)."""
    ziel = Console(stderr=True) if err else console
    ziel.print(f"[red]{escape(maskiere(text, zeilen=True))}[/red]", soft_wrap=True)
    return typer.Exit(1)


def _zeile(text: str) -> None:
    console.print(maskiere(text, zeilen=True), soft_wrap=True)


def _echo(text: str) -> None:
    """Eine Zeile mit Freitext aus der Datenbank — jedes Steuerzeichen sichtbar
    maskiert, auch Zeilenumbruch (die Zeile bleibt eine)."""
    typer.echo(maskiere(text))


def _json_aus(text: str) -> None:
    typer.echo(json_ohne_steuerzeichen(text))


@contextmanager
def _sitzung(db: str, *, err: bool = False) -> Iterator[Session]:
    """Sitzung für einen Befehl der Gruppe. Lässt sich die Konfiguration nicht lesen
    (YAML, ``einstellungen.quelle``/``festgelegt``), endet er mit der Meldung (Exit 1)
    wie ``setzen`` — nie mit Traceback (Prüfung P4b tests-doku-n1); mit ``err`` auf
    stderr."""
    from accounti.db import init_db, session_factory
    from accounti.konfiguration import KonfigurationError

    engine, fabrik = session_factory(db)
    init_db(engine)
    try:
        with fabrik() as s:
            yield s
    except KonfigurationError as fehler:
        raise _fehler(str(fehler), err=err) from fehler
    finally:
        engine.dispose()


# ---------------------------------------------------------------------------
# Wer handelt (D12, D13)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _Handelnd:
    """Person für Dienst und Journal, ihre Bestätigung und die Zählung der
    Berechtigten; ``geprueft``: der per Code bestätigte Benutzername."""

    person: str
    bestaetigung: Bestaetigung
    berechtigte: Berechtigte
    geprueft: str | None


def _zaehle_berechtigte(db: str) -> Berechtigte:
    """Aktive Benutzer je Recht in der Gesellschaft (``None``: keine eingerichtet) —
    vorab gezählt; die Systemsitzung ist zu, bevor der Dienst die Schreibsperre holt
    (ohne Registry ist sie dieselbe SQLite-Datei). ``AuthError`` bzw.
    ``KonfigurationError``, wenn die Benutzerverwaltung nicht lesbar ist."""
    from accounti.auth.cli import gesellschaft_fuer_rechte, systemsitzung
    from accounti.auth.dienst import berechtigte
    from accounti.models.auth import Recht

    kuerzel = gesellschaft_fuer_rechte()
    with systemsitzung(db) as s:
        zaehle = berechtigte(s, kuerzel)
        zahlen = {r: zaehle(r) for r in Recht}
    return zahlen.__getitem__


SYSTEM_NICHT_LESBAR = (
    "Systemdatenbank nicht lesbar — Vier-Augen-Empfehlung nicht geprüft"
)


def _sqlite_fehlt(url: str) -> bool:
    """Eine SQLite-Datei, die es (noch) nicht gibt — ``init_db`` legte sie an."""
    from sqlalchemy.engine import make_url

    adresse = make_url(url)
    datei = adresse.database
    if adresse.get_backend_name() != "sqlite" or not datei or datei == ":memory:":
        return False
    return not datei.startswith("file:") and not Path(datei).exists()


def _berechtigte_zur_pruefung(db: str) -> tuple[Berechtigte | None, bool]:
    """Für ``pruefen`` (Empfehlung „Vier-Augen für Steuermeldungen“, A125): die
    Zählung und ob die Systemdatenbank nicht lesbar war. Bricht nie ab — ``pruefen``
    ist die Diagnose, auch wenn die Systemdatenbank ungültig oder unerreichbar ist
    (Prüfung P4c verhalten-3; Meldung ohne Adresse, die ein Passwort tragen kann).
    Eine eigene Systemdatenbank, deren SQLite-Datei fehlt, legt ``pruefen`` nicht an.
    Die Benutzerverwaltung selbst (``AuthError``, ``KonfigurationError``) prüft
    ``pruefen`` nicht: dann ohne Empfehlung und ohne Hinweis."""
    from sqlalchemy.exc import SQLAlchemyError

    from accounti.auth.fehler import AuthError
    from accounti.betrieb.kontext import aktueller_kontext
    from accounti.konfiguration import KonfigurationError

    try:
        system = aktueller_kontext().pruefe().systemdatenbank(db)
        if system != db and _sqlite_fehlt(system):
            return None, True
        return _zaehle_berechtigte(db), False
    except (AuthError, KonfigurationError):
        return None, False
    except (SQLAlchemyError, OSError, ValueError, ImportError):
        # ungültige Adresse oder Port, fehlender Treiber, nicht erreichbar
        return None, True


def _berechtigte(db: str) -> Berechtigte:
    """``_zaehle_berechtigte`` — scheitert sie, endet der Befehl mit der Meldung."""
    from accounti.auth.fehler import AuthError
    from accounti.konfiguration import KonfigurationError

    try:
        return _zaehle_berechtigte(db)
    except (AuthError, KonfigurationError) as fehler:
        raise _fehler(str(fehler)) from fehler


def _handelnd(
    db: str,
    config: str,
    recht: Recht,
    probe: Callable[[_Handelnd], None] | None = None,
) -> _Handelnd:
    """Rechteprüfung wie 10a: mit Benutzern ``recht`` und Einmalcode, vorher die
    Fachprobe ``probe`` (ein Fachfehler kostet den Code nicht). Ohne Benutzer: die
    Person wie bisher, Bestätigung „ohne Benutzer“."""
    from accounti.auth.cli import (
        befehlsrecht_oder_ende,
        gesellschaft_fuer_rechte,
        systemsitzung,
    )
    from accounti.auth.dienst import rechte_in
    from accounti.einstellungen.dienst import Bestaetigung
    from accounti.pruefung.person import aktuelle_person

    berechtigte = _berechtigte(db)
    person = aktuelle_person()
    vorab = None
    if probe is not None:
        # die Probe läuft nur mit Benutzern, nach der Rechteprüfung: das Recht ist da
        zur_probe = _Handelnd(
            person,
            Bestaetigung(k2=True, verfahren="einmalcode", rechte=frozenset({recht})),
            berechtigte,
            person,
        )

        def vorab() -> None:
            probe(zur_probe)

    benutzer = befehlsrecht_oder_ende(db, config, recht, person, vorab=vorab)
    if benutzer is None:
        return _Handelnd(
            person, Bestaetigung(k2=True, verfahren="ohne_benutzer"), berechtigte, None
        )
    with systemsitzung(db) as s:
        rechte = frozenset(rechte_in(s, benutzer.id, gesellschaft_fuer_rechte()))
    return _Handelnd(
        benutzer.name,
        Bestaetigung(k2=True, verfahren="einmalcode", rechte=rechte),
        berechtigte,
        benutzer.name,
    )


Aktion = Callable[["Session", _Handelnd], Any]


def _fuehre_aus(db: str, aktion: Aktion, h: _Handelnd, *, probe: bool = False) -> Any:
    """``aktion`` in einer Sitzung — committet, bei ``probe`` zurückgerollt. Ein
    Fachfehler wird zur Meldung mit Exit 1; ein verfallener Antrag behält seinen neuen
    Status (committet)."""
    from accounti.bank.tresor import TresorError
    from accounti.einstellungen.fehler import AntragVerfallenError, BestaetigungNoetig
    from accounti.konfiguration import KonfigurationError
    from accounti.pruefung.person import geprueft_als

    with geprueft_als(h.geprueft), _sitzung(db) as s:
        try:
            ergebnis = aktion(s, h)
        except AntragVerfallenError as fehler:
            s.commit()  # abgelaufen bzw. veraltet bleibt so (Journal)
            raise _fehler(str(fehler)) from fehler
        except BestaetigungNoetig as fehler:
            # in der CLI bestätigt immer der Einmalcode (D12) — hierher kommt nur,
            # wer ohne Bestätigung speichern wollte
            s.rollback()
            raise _fehler(
                f"{fehler} — mit eingerichteten Benutzern fragt accounti nach dem "
                "Code (ACCOUNTI_EINMALCODE)"
            ) from fehler
        except (KonfigurationError, TresorError) as fehler:
            s.rollback()
            raise _fehler(str(fehler)) from fehler
        if probe:
            s.rollback()
        else:
            s.commit()
        return ergebnis


def _schreibe(db: str, config: str, recht: Recht, aktion: Aktion) -> Any:
    """Fachprobe, Rechteprüfung mit Einmalcode, dann ``aktion`` (committet)."""
    h = _handelnd(
        db, config, recht, probe=lambda p: _fuehre_aus(db, aktion, p, probe=True)
    )
    return _fuehre_aus(db, aktion, h)


def _gib_aus(ergebnis: Ergebnis, json_ausgabe: bool, db: str) -> None:
    from accounti.db.repo_einstellungen import lade_antrag

    if json_ausgabe:
        _json_aus(ergebnis.model_dump_json())
        return
    for hinweis in ergebnis.hinweise:
        _zeile(f"[yellow]{escape(hinweis)}[/yellow]")
    for abschnitt, version in ergebnis.versionen.items():
        _zeile(f"[green]{escape(abschnitt)}: Version {version} gespeichert[/green]")
        if abschnitt in ergebnis.unvollstaendig:  # M5: nur Feldnamen (verhalten-5)
            fehlen = ", ".join(ergebnis.unvollstaendig[abschnitt])
            _zeile(
                f"[yellow]{escape(abschnitt)}: Version {version} ist unvollständig, "
                f"es fehlen: {escape(fehlen)}[/yellow]"
            )
    if ergebnis.antrag is not None:
        with _sitzung(db) as s:
            antrag = lade_antrag(s, ergebnis.antrag)
        wer = _recht_text(antrag) if antrag is not None else "eine zweite Person"
        _zeile(
            f"[yellow]Antrag {ergebnis.antrag} angelegt[/yellow] — bestätigen: "
            f"accounti einstellungen antraege bestaetigen {ergebnis.antrag} "
            f"({escape(wer)})"
        )
    if ergebnis.meldepflichtig:
        # nur die Angabe — benachrichtigt wird erst mit P5 (A60)
        _zeile(
            "Meldepflichtige Änderung: " + escape(", ".join(ergebnis.meldepflichtig))
        )


# ---------------------------------------------------------------------------
# Lesen: zeigen, verlauf
# ---------------------------------------------------------------------------


def _pruefe_abschnitt(name: str, config: str) -> None:
    from accounti.einstellungen.inventar import ABSCHNITTE

    if name not in ABSCHNITTE:
        raise _fehler(f"{name}: unbekannter Abschnitt")
    if ABSCHNITTE[name].ziel == "datei":
        raise _fehler(
            f"{name}: Betriebsabschnitt — steht nur in der Datei {config} bzw. in der "
            "Umgebung"
        )


def _yaml(daten: Any) -> str:
    import yaml

    from accounti.einstellungen.pruefung import serialisiere

    text: str = yaml.safe_dump(
        serialisiere(daten),
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
    )
    return text


@befehl.command("zeigen")
def zeigen(
    abschnitt: str | None = typer.Argument(
        None, help="Abschnitt (ohne: alle aus Datei oder Datenbank)"
    ),
    herkunft: bool = typer.Option(
        False, "--herkunft", help="Je Abschnitt eine Zeile, woher er kommt"
    ),
    json_ausgabe: bool = JSON_OPTION,
    db: str = DB_OPTION,
    config: str = KONFIG_OPTION,
) -> None:
    """Die wirksamen Einstellungen — Geheimnisse nur als Markierung."""
    from accounti.einstellungen import pruefung
    from accounti.einstellungen.dienst import wirksam
    from accounti.einstellungen.inventar import ABSCHNITTE

    if abschnitt is not None:
        _pruefe_abschnitt(abschnitt, config)
        namen = [abschnitt]
    else:
        namen = [n for n, i in ABSCHNITTE.items() if i.ziel != "datei"]
    ausgabe: dict[str, dict[str, Any]] = {}
    with _sitzung(db) as s:
        for name in namen:
            h = pruefung.herkunft(config, name)
            if abschnitt is None and h.art == "standard":
                continue
            ausgabe[name] = {"daten": wirksam(s, config, name), "herkunft": h}
    if json_ausgabe:
        _json_aus(
            json.dumps(
                {
                    name: {
                        "daten": pruefung.serialisiere(teil["daten"]),
                        "herkunft": pruefung.serialisiere(teil["herkunft"]),
                    }
                    for name, teil in ausgabe.items()
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return
    for name, teil in ausgabe.items():
        if herkunft:
            _echo(f"# {teil['herkunft'].text()}")  # mit der Person der Version
        typer.echo(_yaml({name: teil["daten"]}), nl=False)


def _wert(wert: Any, feld: str) -> str:
    """Ein Wert in ``verlauf`` — wie im Anhang der Verfahrensdokumentation ohne
    Zugangsdaten (``export.geschwaerzt_im_feld``)."""
    from accounti.einstellungen.export import geschwaerzt_im_feld
    from accounti.einstellungen.leser import normalform

    if wert is None:
        return "—"
    return json.dumps(normalform(geschwaerzt_im_feld(feld, wert)), ensure_ascii=False)


@befehl.command("verlauf")
def verlauf(
    abschnitt: str = typer.Argument(help="Abschnitt, z. B. mandant"),
    json_ausgabe: bool = JSON_OPTION,
    db: str = DB_OPTION,
    config: str = KONFIG_OPTION,
) -> None:
    """Versionen eines Abschnitts: Feld alt → neu, Person, Grund (ohne Geheimnisse:
    Werte unter Schlüsseln, die nach Geheimnis klingen, und Passwörter in Adressen als
    ***, wie im Anhang der Verfahrensdokumentation)."""
    from accounti.einstellungen.export import geschwaerzt_im_feld
    from accounti.einstellungen.verlauf import verlauf as lade_verlauf

    _pruefe_abschnitt(abschnitt, config)
    with _sitzung(db) as s:
        versionen = lade_verlauf(s, abschnitt)
    if json_ausgabe:
        ausgabe = [v.model_dump(mode="json") for v in versionen]
        for version in ausgabe:
            for a in version["aenderungen"]:
                for seite in ("alt", "neu"):
                    a[seite] = geschwaerzt_im_feld(a["feld"], a[seite])
        _json_aus(json.dumps(ausgabe, ensure_ascii=False, indent=2))
        return
    if not versionen:
        _zeile(
            f"{escape(abschnitt)}: noch keine Version — es gilt die Datei bzw. der "
            "Standard"
        )
        return
    for v in versionen:
        antrag = f", Antrag {v.antrag_id}" if v.antrag_id else ""
        _echo(
            f"{v.abschnitt} Version {v.version} vom {v.erstellt_am:%d.%m.%Y %H:%M}, "
            f"{v.person} ({v.quelle}{antrag}) — {v.grund}"
        )
        for a in v.aenderungen:
            _echo(f"  {a.feld}: {_wert(a.alt, a.feld)} → {_wert(a.neu, a.feld)}")


_STUFE = {
    "fehler": "[red]Fehler[/red]",
    "warnung": "[yellow]Warnung[/yellow]",
    "hinweis": "Hinweis",
}


@befehl.command("pruefen")
def pruefen(
    json_ausgabe: bool = JSON_OPTION,
    db: str = DB_OPTION,
    config: str = KONFIG_OPTION,
) -> None:
    """Datei, Datenbank und Standards prüfen — Fehler (Exit 1), Warnungen, Hinweise;
    ohne Werte."""
    import dataclasses

    from accounti.betrieb.kontext import aktueller_kontext
    from accounti.einstellungen.pruefung import Befund, pruefe_alles

    kontext = aktueller_kontext()
    registry = kontext.gesellschaft.name if kontext.gesellschaft else None
    # nur für die Empfehlung „Vier-Augen für Steuermeldungen“ (A125)
    berechtigte, nicht_lesbar = _berechtigte_zur_pruefung(db)
    with _sitzung(db) as s:
        befunde = pruefe_alles(
            s,
            config,
            name_der_registry=registry,
            kuerzel=kontext.kuerzel,
            berechtigte=berechtigte,
        )
    if nicht_lesbar:
        befunde.append(Befund("hinweis", "elster", SYSTEM_NICHT_LESBAR))
    fehler = sum(b.stufe == "fehler" for b in befunde)
    if json_ausgabe:
        _json_aus(
            json.dumps(
                [dataclasses.asdict(b) for b in befunde], ensure_ascii=False, indent=2
            )
        )
    else:
        for b in befunde:
            _zeile(f"{_STUFE[b.stufe]} {escape(b.abschnitt)}: {escape(b.text)}")
        warnungen = sum(b.stufe == "warnung" for b in befunde)
        _zeile(
            f"{fehler} Fehler, {warnungen} Warnung(en), "
            f"{len(befunde) - fehler - warnungen} Hinweis(e)"
        )
    if fehler:
        raise typer.Exit(1)


@befehl.command("export")
def export(
    ziel: Path | None = ZIEL_OPTION,
    ueberschreiben: bool = typer.Option(
        False, "--ueberschreiben", help="eine vorhandene Datei --ziel ersetzen"
    ),
    db: str = DB_OPTION,
    config: str = KONFIG_OPTION,
) -> None:
    """Die wirksamen Einstellungen als YAML — der Rückweg zur Datei (mit
    einstellungen: {quelle: datei}). Geheimnisse nur als ${…}, Passwörter in Adressen
    als ***; ohne --ziel auf stdout."""
    from accounti.einstellungen.export import exportiere

    if ueberschreiben and ziel is None:
        raise _fehler("--ueberschreiben nur mit --ziel", err=True)
    with _sitzung(db, err=True) as s:
        text = exportiere(s, Path(config))
    if ziel is None:
        typer.echo(text, nl=False)
        return
    try:
        _schreibe_export(ziel, text.encode("utf-8"), ersetzen=ueberschreiben)
    except FileExistsError as fehler:
        raise _fehler(
            f"{ziel} gibt es schon — ersetzen mit --ueberschreiben", err=True
        ) from fehler
    except OSError as fehler:
        grund = fehler.strerror or type(fehler).__name__
        raise _fehler(f"{ziel}: nicht schreibbar ({grund})", err=True) from fehler
    _zeile(
        f"Einstellungen exportiert nach {escape(str(ziel))} — Geheimnisse nur als "
        "${…} (Hinweise in der Datei)"
    )


def _schreibe_export(ziel: Path, daten: bytes, *, ersetzen: bool) -> None:
    """``daten`` in eine neue Datei (``0600``, folgt keinem Link; ``FileExistsError``,
    wenn es ``ziel`` gibt); mit ``ersetzen`` über eine neue Zwischendatei daneben
    (eigener Name, ``0600``) und ``os.replace`` — eine halb geschriebene bleibt nie
    zurück."""
    import tempfile

    if ersetzen:
        fd, name = tempfile.mkstemp(
            prefix=f".{ziel.name}.", suffix=".tmp", dir=ziel.parent
        )
        neu = Path(name)
    else:
        neu = ziel
        fd = os.open(neu, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as datei:
            datei.write(daten)
        if ersetzen:
            os.replace(neu, ziel)
    except BaseException:
        neu.unlink(missing_ok=True)
        raise


# ---------------------------------------------------------------------------
# Schreiben: setzen, uebernehmen
# ---------------------------------------------------------------------------


def _lies_teil(datei: Path, abschnitt: str) -> dict[str, Any]:
    """``--datei``: der Abschnitt mit seinem Namen als oberstem Schlüssel (wie in der
    Konfiguration) oder nur sein Inhalt — ohne Anker und Aliase, höchstens 64 KB."""
    from accounti.einstellungen.leser import parse_text
    from accounti.konfiguration import KonfigurationError

    try:
        roh = datei.read_bytes()
    except OSError as fehler:
        raise _fehler(f"{datei}: nicht lesbar ({fehler.strerror})") from fehler
    if len(roh) > GRENZE:
        raise _fehler(f"{datei}: größer als 64 KB")
    try:
        daten = parse_text(roh.decode("utf-8"), grenze=GRENZE)
    except UnicodeDecodeError as fehler:
        raise _fehler(f"{datei}: kein UTF-8") from fehler
    except KonfigurationError as fehler:
        raise _fehler(f"{datei}: {fehler}") from fehler
    if isinstance(daten, dict) and list(daten) == [abschnitt]:
        daten = daten[abschnitt]
    if not isinstance(daten, dict):
        raise _fehler(f"{datei}: eine Zuordnung (Abschnitt {abschnitt}) erwartet")
    return daten


def _ohne_datei(config: str) -> bool:
    """Fehlt die Konfigurationsdatei? Sie gilt dann als leer (D25) — eine erste Version
    entsteht nur aus der Änderung und gilt vor jeder Datei (E5), auch der richtigen:
    Ein vertipptes ``--config`` soll das nicht still tun (Prüfung P4b verhalten-5).
    Eine vorhandene, aber nicht lesbare Datei meldet der Dienst selbst."""
    from accounti.einstellungen.leser import datei_vorhanden
    from accounti.konfiguration import KonfigurationError

    try:
        return not datei_vorhanden(config)
    except KonfigurationError:
        return False


@befehl.command("setzen")
def setzen(
    ziel: str = typer.Argument(
        help="ABSCHNITT.FELD (z. B. mandant.rechnung.zahlungsziel_tage) bzw. "
        "ABSCHNITT mit --datei"
    ),
    wert: str | None = typer.Argument(
        None,
        help="Wert als YAML-Skalar — Text bleibt Text, wo das Modell Text erwartet",
    ),
    ab: str | None = typer.Option(
        None, "--ab", help="ab Zeitraum, nur Periodenfelder (2027, 2027-Q1)"
    ),
    datei: Path | None = DATEI_OPTION,
    grund: str = GRUND_OPTION,
    json_ausgabe: bool = JSON_OPTION,
    db: str = DB_OPTION,
    config: str = KONFIG_OPTION,
) -> None:
    """Ein Feld bzw. einen ganzen Abschnitt setzen — neue Version oder, wenn eine
    aktive Kontrolle gelockert wird, ein Antrag."""
    from accounti.einstellungen import dienst
    from accounti.einstellungen.fehler import Einstellungsfehler
    from accounti.einstellungen.inventar import PERIODENFELDER
    from accounti.einstellungen.pruefung import wert_aus_text
    from accounti.models.auth import Recht

    if datei is not None:
        if wert is not None or ab is not None or "." in ziel:
            raise _fehler("--datei setzt einen ganzen Abschnitt: nur ABSCHNITT angeben")
        daten = _lies_teil(datei, ziel)

        def aktion(s: Session, h: _Handelnd) -> Ergebnis:
            return dienst.setze_abschnitt(s, config, ziel, daten, **_kw(h, grund))

    else:
        if wert is None:
            raise _fehler(
                "WERT fehlt — ein Feld mit Wert, Listen und Zuordnungen über "
                "setzen ABSCHNITT --datei TEIL.yaml"
            )
        try:
            neu = wert_aus_text(ziel, wert)
        except Einstellungsfehler as fehler:
            raise _fehler(str(fehler)) from fehler

        def aktion(s: Session, h: _Handelnd) -> Ergebnis:
            if ab is not None:
                return dienst.setze_periodenwert(
                    s, config, ziel, ab, neu, **_kw(h, grund)
                )
            return dienst.setze_feld(s, config, ziel, neu, **_kw(h, grund))

    ergebnis: Ergebnis = _schreibe(db, config, Recht.VERWALTEN, aktion)
    if 1 in ergebnis.versionen.values() and _ohne_datei(config):
        ergebnis.hinweise.insert(
            0,
            f"Konfigurationsdatei {config} nicht gefunden — die erste Version "
            "entsteht ohne Datei",
        )
    gespeichert = ergebnis.versionen or ergebnis.antrag is not None
    if datei is None and ab is None and ziel in PERIODENFELDER and gespeichert:
        # E3: ein Einzelwert gilt immer — auch für Zeiträume, die außerhalb von
        # accounti gemeldet und darum nicht gesperrt sind (Prüfung P4b fach-7)
        ergebnis.hinweise.append(
            f"{ziel}: gilt für alle Zeiträume; für einen Wechsel ab einem Zeitraum "
            "--ab angeben"
        )
    _gib_aus(ergebnis, json_ausgabe, db)


def _kw(h: _Handelnd, grund: str) -> dict[str, Any]:
    return {
        "person": h.person,
        "grund": grund,
        "quelle": "cli",
        "bestaetigung": h.bestaetigung,
        "berechtigte": h.berechtigte,
    }


@befehl.command("uebernehmen")
def uebernehmen(
    abschnitte: list[str] | None = ABSCHNITTE_ARGUMENT,
    aus_datei: bool = typer.Option(
        False, "--aus-datei", help="den Stand der Datei als neue Version übernehmen"
    ),
    grund: str = GRUND_OPTION,
    json_ausgabe: bool = JSON_OPTION,
    db: str = DB_OPTION,
    config: str = KONFIG_OPTION,
) -> None:
    """Den Stand der Datei als neue Version übernehmen (A43)."""
    from accounti.einstellungen import dienst
    from accounti.models.auth import Recht

    if not aus_datei:
        raise _fehler("Quelle fehlt — einstellungen uebernehmen --aus-datei …")
    if _ohne_datei(config):  # vor dem Code: nichts, was sich übernehmen ließe
        raise _fehler(
            f"Konfigurationsdatei {config} nicht gefunden — nichts zu übernehmen"
        )

    def aktion(s: Session, h: _Handelnd) -> Ergebnis:
        return dienst.uebernehme_aus_datei(
            s,
            config,
            list(abschnitte) if abschnitte else None,
            person=h.person,
            grund=grund,
            bestaetigung=h.bestaetigung,
            berechtigte=h.berechtigte,
        )

    _gib_aus(_schreibe(db, config, Recht.VERWALTEN, aktion), json_ausgabe, db)


# ---------------------------------------------------------------------------
# Anträge (K3, D11, D12, N7, N14)
# ---------------------------------------------------------------------------


def _aenderungen(s: Session, config: str, antrag: Antrag) -> list[str]:
    """Die Änderung des Antrags als „abschnitt.feld: alt → neu“ — alt ist die
    Basisversion (ohne: der Stand der Datei), ohne Geheimfelder; Werte geschwärzt
    wie in ``verlauf``."""
    from accounti.db.repo_einstellungen import lade_version
    from accounti.einstellungen.leser import datei_abschnitt, zum_speichern
    from accounti.einstellungen.pruefung import flach
    from accounti.einstellungen.verlauf import _geheim

    zeilen = []
    for a in antrag.aenderungen:
        abschnitt = a["abschnitt"]
        if a["basis"]:
            version = lade_version(s, abschnitt, a["basis"])
            alt = version.daten if version is not None else {}
        else:
            alt = zum_speichern(abschnitt, datei_abschnitt(config, abschnitt) or {})
        vorher, nachher = flach(alt), flach(a["daten"])
        for feld in sorted(set(vorher) | set(nachher)):
            if vorher.get(feld) == nachher.get(feld) or _geheim(abschnitt, feld):
                continue
            zeilen.append(
                f"{abschnitt}.{feld}: {_wert(vorher.get(feld), feld)} → "
                f"{_wert(nachher.get(feld), feld)}"
            )
    return zeilen


def _antrag_geschwaerzt(antrag: Antrag) -> dict[str, Any]:
    """Der Antrag für ``antraege --json`` — die Daten seiner Änderungen geschwärzt wie
    in ``verlauf`` (geheim klingende Schlüssel, Passwörter in Adressen)."""
    from accounti.einstellungen.export import geschwaerzt

    daten = antrag.model_dump(mode="json")
    daten["aenderungen"] = [
        {**a, "daten": geschwaerzt(a.get("daten"))} for a in daten["aenderungen"]
    ]
    return daten


def _recht_text(antrag: Antrag) -> str:
    """„eine zweite Person mit Recht „…““ — das Recht aus der Kontrolle des Antrags,
    nicht aus der Spalte ``recht`` (Prüfung P4b sicher-3); passt die Spalte nicht
    dazu oder ist die Kontrolle unbekannt, steht es dabei."""
    from accounti.einstellungen.stufen import KONTROLLEN
    from accounti.models.auth import RECHT_TEXT

    recht = KONTROLLEN.get(antrag.kontrolle)
    if recht is None:
        return "eine zweite Person — Kontrolle unbekannt, nicht bestätigbar"
    text = f"eine zweite Person mit Recht „{RECHT_TEXT[recht]}“"
    if antrag.recht != recht.value:
        text += " — das Recht des Antrags passt nicht dazu, nicht bestätigbar"
    return text


def _zeige_antrag(s: Session, config: str, antrag: Antrag) -> None:
    """Der Antrag, wie ihn die zweite Person vor dem Code sieht — jede Zeile maskiert;
    der Grund (Freitext der antragstellenden Person) steht **vor** der Änderung, so
    kann er sie auch nicht überschreiben (Prüfung P4b sicher-1)."""
    _echo(
        f"Antrag {antrag.id} · {antrag.status} · von {antrag.antragsteller} am "
        f"{antrag.erstellt_am:%d.%m.%Y %H:%M} · gültig bis "
        f"{antrag.gueltig_bis:%d.%m.%Y %H:%M}"
    )
    _echo(
        f"  lockert {antrag.kontrolle} ({', '.join(antrag.felder)}) — bestätigt durch "
        f"{_recht_text(antrag)}"
    )
    _echo(f"  Grund: {antrag.grund}")
    for zeile in _aenderungen(s, config, antrag):
        _echo(f"  {zeile}")
    _echo(f"  Hash: {antrag.inhalt_hash[:12]}")
    if antrag.status != "offen" and antrag.entschieden_von:
        _echo(f"  entschieden von {antrag.entschieden_von}")


@antraege_befehl.callback(invoke_without_command=True)
def antraege(
    ctx: typer.Context,
    alle: bool = typer.Option(False, "--alle", help="auch entschiedene Anträge"),
    json_ausgabe: bool = JSON_OPTION,
    db: str = DB_OPTION,
    config: str = KONFIG_OPTION,
) -> None:
    """Offene Anträge mit ihrer Änderung (Feld alt → neu) und dem Anfang des Hashs."""
    if ctx.invoked_subcommand is not None:
        return
    from accounti.db.repo_einstellungen import lade_antraege
    from accounti.einstellungen.dienst import verfalle_antraege

    with _sitzung(db) as s:
        verfalle_antraege(s)  # abgelaufen bzw. veraltet kennzeichnen (Journal)
        s.commit()
        liste = lade_antraege(s, None if alle else "offen")
        if json_ausgabe:
            _json_aus(
                json.dumps(
                    [
                        {
                            **_antrag_geschwaerzt(a),
                            "aenderung": _aenderungen(s, config, a),
                        }
                        for a in liste
                    ],
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return
        if not liste:
            _zeile("keine offenen Anträge" if not alle else "keine Anträge")
            return
        for a in liste:
            _zeige_antrag(s, config, a)


def _antrag_oder_ende(db: str, config: str, nr: int, zeigen: bool) -> Antrag:
    from accounti.db.repo_einstellungen import lade_antrag

    with _sitzung(db) as s:
        antrag = lade_antrag(s, nr)
        if antrag is None:
            raise _fehler(f"Antrag {nr} gibt es nicht")
        if zeigen:
            _zeige_antrag(s, config, antrag)
    return antrag


@antraege_befehl.command("bestaetigen")
def bestaetigen(
    nr: int = typer.Argument(help="Nummer des Antrags"),
    db: str = DB_OPTION,
    config: str = KONFIG_OPTION,
) -> None:
    """Einen Antrag bestätigen — eine zweite Person mit dem Recht der Kontrolle und
    eigenem Code; Änderung und Hash stehen vor der Code-Abfrage da."""
    from accounti.einstellungen.dienst import bestaetige_antrag, recht_zum_bestaetigen
    from accounti.einstellungen.fehler import AntragError

    antrag = _antrag_oder_ende(db, config, nr, zeigen=True)
    angezeigt = antrag.inhalt_hash  # der Dienst vergleicht ihn (N14)
    try:  # aus der Kontrolle, nicht aus der Spalte (sicher-3)
        recht = recht_zum_bestaetigen(antrag)
    except AntragError as fehler:
        raise _fehler(str(fehler)) from fehler

    def aktion(s: Session, h: _Handelnd) -> Ergebnis:
        return bestaetige_antrag(
            s,
            config,
            nr,
            person=h.person,
            bestaetigung=h.bestaetigung,
            berechtigte=h.berechtigte,
            inhalt_hash=angezeigt,
        )

    ergebnis = _schreibe(db, config, recht, aktion)
    _zeile(f"[green]Antrag {nr} bestätigt[/green]")
    # die Versionen tragen den Antrag; ein neuer ist er nicht (Probe P4c)
    _gib_aus(ergebnis.model_copy(update={"antrag": None}), False, db)


@antraege_befehl.command("ablehnen")
def ablehnen(
    nr: int = typer.Argument(help="Nummer des Antrags"),
    grund: str = typer.Option(..., "--grund", help="Grund der Ablehnung (Pflicht)"),
    db: str = DB_OPTION,
    config: str = KONFIG_OPTION,
) -> None:
    """Einen Antrag ablehnen bzw. den eigenen zurückziehen (N7)."""
    from accounti.einstellungen.dienst import lehne_antrag_ab, recht_zum_ablehnen
    from accounti.pruefung.person import aktuelle_person

    antrag = _antrag_oder_ende(db, config, nr, zeigen=False)
    recht = recht_zum_ablehnen(antrag, aktuelle_person())

    def aktion(s: Session, h: _Handelnd) -> Antrag:
        return lehne_antrag_ab(
            s,
            nr,
            person=h.person,
            grund=grund,
            bestaetigung=h.bestaetigung,
            berechtigte=h.berechtigte,
        )

    entschieden: Antrag = _schreibe(db, config, recht, aktion)
    wie = (
        "zurückgezogen"
        if entschieden.entschieden_von == entschieden.antragsteller
        else "abgelehnt"
    )
    _zeile(f"Antrag {nr} {wie}")


# ---------------------------------------------------------------------------
# Geheimnisse (A48, D8, D22)
# ---------------------------------------------------------------------------


def _geheimfeld_oder_ende(name: str) -> None:
    from accounti.einstellungen.inventar import GEHEIMFELDER

    if name not in GEHEIMFELDER:
        raise _fehler(
            f"{name}: kein Geheimnis — möglich sind {', '.join(sorted(GEHEIMFELDER))}"
        )


def _ist_terminal() -> bool:
    return sys.stdin.isatty()


def _lies_geheimnis() -> str:
    """Aus stdin (ohne Terminal; genau ein abschließender Zeilenumbruch fällt weg),
    sonst verdeckt mit Wiederholung."""
    if not _ist_terminal():
        text = sys.stdin.read(GRENZE + 1)
        if len(text) > GRENZE:
            raise _fehler("Wert länger als 64 KB")
        if text.endswith("\r\n"):
            return text[:-2]
        return text.removesuffix("\n")
    wert: str = typer.prompt(
        "Wert (verdeckt)", hide_input=True, confirmation_prompt=True, err=True
    )
    return wert


@geheimnis_befehl.command("setzen")
def geheimnis_setzen(
    name: str = typer.Argument(help="z. B. versand.smtp.passwort, llm.api_key"),
    db: str = DB_OPTION,
    config: str = KONFIG_OPTION,
) -> None:
    """Ein Geheimnis setzen bzw. ersetzen — der Wert kommt aus stdin (bzw. verdeckt
    vom Terminal), nie als Argument; gespeichert nur verschlüsselt."""
    from accounti.bank.tresor import UMGEBUNG
    from accounti.betrieb.kontext import aktueller_kontext
    from accounti.db.repo_einstellungen import lade_geheimnisse
    from accounti.einstellungen.dienst import setze_geheimnis
    from accounti.models.auth import Recht
    from accounti.models.einstellungen import GeheimnisInfo

    _geheimfeld_oder_ende(name)
    wert = _lies_geheimnis()
    kuerzel = aktueller_kontext().kuerzel
    ersetzt: list[bool] = []

    def aktion(s: Session, h: _Handelnd) -> GeheimnisInfo:
        ersetzt[:] = [any(g.name == name for g in lade_geheimnisse(s))]
        return setze_geheimnis(
            s, kuerzel, name, wert, person=h.person, schluessel=os.environ.get(UMGEBUNG)
        )

    _schreibe(db, config, Recht.VERWALTEN, aktion)
    _zeile(f"[green]Geheimnis {name} {'ersetzt' if ersetzt[0] else 'gesetzt'}[/green]")


@geheimnis_befehl.command("entfernen")
def geheimnis_entfernen(
    name: str = typer.Argument(help="z. B. versand.smtp.passwort"),
    grund: str = GRUND_OPTION,
    db: str = DB_OPTION,
    config: str = KONFIG_OPTION,
) -> None:
    """Ein Geheimnis entfernen — danach gilt nur noch der Wert der Datei."""
    from accounti.einstellungen.dienst import entferne_geheimnis
    from accounti.models.auth import Recht

    _geheimfeld_oder_ende(name)

    def aktion(s: Session, h: _Handelnd) -> None:
        entferne_geheimnis(s, name, person=h.person, grund=grund)

    _schreibe(db, config, Recht.VERWALTEN, aktion)
    _zeile(f"Geheimnis {name} entfernt")


@geheimnis_befehl.command("liste")
def geheimnis_liste(
    db: str = DB_OPTION,
    config: str = KONFIG_OPTION,
) -> None:
    """Je Geheimnis, woher es kommt — nie der Wert."""
    from accounti.einstellungen.dienst import geheimnisstand

    with _sitzung(db) as s:
        stand = geheimnisstand(s, config)
    for name, marke in stand.items():
        _echo(f"{name}: {marke}")  # mit der Person, die es gesetzt hat
