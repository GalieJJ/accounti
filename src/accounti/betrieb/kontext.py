"""Aktive Gesellschaft — für die CLI ein Kontext je Aufruf.

``accounti --gesellschaft K …`` (oder ``ACCOUNTI_GESELLSCHAFT``) wählt eine
Gesellschaft aus der Registry. Der Typer-Callback in ``cli.py`` setzt damit über
``Context.default_map`` die Standardwerte von ``--db``, ``--archiv`` und ``--config``
**jedes** Befehls — die Optionen heißen in allen Befehlen gleich. Ausdrücklich
angegebene Optionen gewinnen. Ohne Gesellschaft gelten ``ACCOUNTI_DB``,
``ACCOUNTI_ARCHIV`` und ``ACCOUNTI_KONFIG``, sonst die bisherigen Standards.

Ist die globale Konfiguration kaputt (YAML-Syntax, Registry), laufen Befehle ohne
Gesellschaft weiter (``version``, ``--db``-Befehle); der Fehler steht im Kontext und
bricht ab, wo eine Gesellschaft oder eine Rechteprüfung gebraucht wird.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable, Mapping
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any

from accounti.betrieb.gesellschaften import (
    Gesellschaft,
    Gesellschaften,
    lade_gesellschaften,
)
from accounti.betrieb.protokoll import ende_der_zugangsdaten
from accounti.konfiguration import STANDARD_PFAD, KonfigurationError
from accounti.models.auth import STANDARD_GESELLSCHAFT

UMGEBUNG_GESELLSCHAFT = "ACCOUNTI_GESELLSCHAFT"
UMGEBUNG_DB = "ACCOUNTI_DB"
UMGEBUNG_ARCHIV = "ACCOUNTI_ARCHIV"
UMGEBUNG_KONFIG = "ACCOUNTI_KONFIG"
UMGEBUNG_SYSTEM_DB = "ACCOUNTI_SYSTEM_DB"

# Befehlsgruppen, die ohne gewählte Gesellschaft starten dürfen; wer darin doch eine
# braucht, ruft ``gesellschaft_noetig()`` (z.B. ``sicherung erstellen``)
OHNE_GESELLSCHAFT = frozenset(
    {"gesellschaft", "version", "serve", "benutzer", "token", "betrieb", "sicherung"}
)

_PARAMETER = {"db": "datenbank", "archiv": "archiv", "config": "konfiguration"}
STANDARD_REGELN = "config/regeln.yaml"


@dataclass(frozen=True)
class Kontext:
    globale_konfiguration: str
    registry: Gesellschaften
    gesellschaft: Gesellschaft | None = None
    standardwerte: dict[str, str] = field(default_factory=dict)
    # die globale Konfiguration ließ sich nicht lesen — Registry unbekannt
    fehler: str | None = None

    @property
    def kuerzel(self) -> str:
        return self.gesellschaft.kuerzel if self.gesellschaft else STANDARD_GESELLSCHAFT

    def pruefe(self) -> Kontext:
        """``KonfigurationError``, wenn die Registry unbekannt ist (fail-closed)."""
        if self.fehler is not None:
            raise KonfigurationError(self.fehler)
        return self

    @property
    def regeln(self) -> str:
        """Regeldatei der aktiven Gesellschaft, ohne Registry ``config/regeln.yaml``."""
        if self.gesellschaft is not None:
            return self.gesellschaft.regeln
        return STANDARD_REGELN

    def systemdatenbank(self, db: str) -> str:
        """Wo Benutzer und Token liegen; ohne Registry: die Datenbank ``db``."""
        if os.environ.get(UMGEBUNG_SYSTEM_DB):
            return os.environ[UMGEBUNG_SYSTEM_DB]
        if self.registry.eintraege:
            system = self.registry.system()
            if system:
                return system
        return db


_AKTUELL: ContextVar[Kontext | None] = ContextVar("accounti_kontext", default=None)


def globale_konfiguration() -> str:
    return os.environ.get(UMGEBUNG_KONFIG) or str(STANDARD_PFAD)


def aktueller_kontext() -> Kontext:
    """Kontext des laufenden Aufrufs — außerhalb der CLI aus der Umgebung."""
    kontext = _AKTUELL.get()
    if kontext is None:
        pfad = globale_konfiguration()
        kontext = Kontext(pfad, Gesellschaften(quelle=pfad))
    return kontext


def regeln_datei() -> str:
    """Regeldatei für ``classify``, ``bank lauf``, ``lerne`` … im aktuellen Aufruf."""
    return aktueller_kontext().regeln


def gesellschaft_noetig() -> Kontext:
    """Bei mehreren Gesellschaften ohne Wahl ein ``KonfigurationError``."""
    kontext = aktueller_kontext().pruefe()
    if kontext.gesellschaft is None and kontext.registry.mehrere:
        msg = "Mehrere Gesellschaften eingerichtet — --gesellschaft angeben"
        raise KonfigurationError(msg)
    return kontext


def setze_kontext(kontext: Kontext | None) -> Any:
    return _AKTUELL.set(kontext)


def ruecksetzen(token: Any) -> None:
    _AKTUELL.reset(token)


def _umgebungswerte() -> dict[str, str]:
    werte: dict[str, str] = {}
    for parameter, variable in (
        ("db", UMGEBUNG_DB),
        ("archiv", UMGEBUNG_ARCHIV),
        ("config", UMGEBUNG_KONFIG),
    ):
        if os.environ.get(variable):
            werte[parameter] = os.environ[variable]
    return werte


def kontext_ohne_registry(fehler: str) -> Kontext:
    """Die Registry ließ sich nicht lesen: nur Umgebung, Fehler gemerkt."""
    pfad = globale_konfiguration()
    return Kontext(pfad, Gesellschaften(quelle=pfad), None, _umgebungswerte(), fehler)


def bestimme_kontext(gesellschaft: str | None) -> Kontext:
    """Kontext aus Option/Umgebung und Registry — wirft ``KonfigurationError``."""
    pfad = globale_konfiguration()
    registry = lade_gesellschaften(pfad)
    werte = _umgebungswerte()
    kuerzel = gesellschaft or registry.standard
    if kuerzel is None:
        return Kontext(pfad, registry, None, werte)
    if not registry.eintraege:
        msg = (
            f"Keine Gesellschaften eingerichtet — Abschnitt 'gesellschaften' in {pfad} "
            f"(oder {UMGEBUNG_KONFIG})"
        )
        raise KonfigurationError(msg)
    g = registry.finde(kuerzel)
    for parameter, attribut in _PARAMETER.items():
        werte[parameter] = getattr(g, attribut)
    return Kontext(pfad, registry, g, werte)


def standardwerte_fuer(befehl: Any, werte: Mapping[str, str]) -> dict[str, Any]:
    """``default_map`` für einen Befehl: an jedem Befehl, der einen der Parameter
    hat, dessen Wert — über alle Ebenen der Gruppen.

    Click liest für einen Befehl ``default_map[parameter]`` und reicht seinen
    Unterbefehlen ``default_map[name]`` weiter — beides aus demselben Dict. Auch eine
    Gruppe mit eigenem Callback (``ustva``, ``pruefen``, ``journal``, ``nachfordern``)
    bekommt so ihre eigenen ``--db``/``--config`` (Befund Betrieb B1)."""
    karte: dict[str, Any] = {
        p.name: werte[p.name]
        for p in getattr(befehl, "params", []) or []
        if p.name in werte
    }
    unter: Mapping[str, Any] = getattr(befehl, "commands", {}) or {}
    for name, kind in unter.items():
        if name in karte:  # Parametername = Befehlsname: nicht eindeutig
            msg = f"Befehl {name!r} heißt wie ein Parameter seiner Gruppe"
            raise ValueError(msg)
        tiefer = standardwerte_fuer(kind, werte)
        if tiefer:
            karte[name] = tiefer
    return karte


# Abfrageparameter mit Passwort-Bedeutung (libpq nimmt ``password`` und
# ``sslpassword`` auch dort) — verglichen wird der %-dekodierte Schlüssel ohne
# Groß-/Kleinschreibung, wie SQLAlchemy ihn weitergibt (``pass%77ord``)
PASSWORT_ABFRAGE = frozenset({"password", "passwort", "passwd", "pwd", "sslpassword"})
_SCHEMA = re.compile(r"[A-Za-z][A-Za-z0-9+.\-]*://")
# in Freitext nur „schema://benutzer:passwort@“ — beide ohne Leerraum, /, ?, # und @
# (nie über die Zugangsdaten hinaus: „(siehe https://firma.example): a@firma.example“
# bleibt, Prüfung P4c verhalten-2)
_ZUGANG_IM_TEXT = re.compile(r"([A-Za-z][A-Za-z0-9+.\-]*://[^\s:/?#@]*:)([^\s/?#@]+)@")
_NUR_VARIABLE = re.compile(r"\$\{[A-Za-z_][A-Za-z0-9_]*\}")


def ohne_passwort(
    adresse: str, *, platzhalter: bool = False, abfrage: frozenset[str] = frozenset()
) -> str:
    """Adresse für Anzeigen und Export: Passwörter werden zu ``***`` — nur das
    Passwort der Zugangsdaten („schema://benutzer:PASSWORT@rechner“) und Parameter der
    Abfrage mit Passwort-Bedeutung (``PASSWORT_ABFRAGE`` und ``abfrage``). Alles andere
    bleibt, wie es ist (Prüfung P4c verhalten-2, sicher-3):

    - Ist der ganze Wert eine Adresse (Schema, kein Leerraum), enden die
      Zugangsdaten wie in ``protokoll.ende_der_zugangsdaten`` — ein Port oder
      Doppelpunkt vor einem „@“ in Pfad, Abfrage oder Fragment ist kein Passwort.
    - In einem Text mit Leerraum nur „schema://benutzer:passwort@“, beide ohne
      Leerraum, „/“, „?“, „#“, „@“; die Abfrage dort bleibt.

    Mit ``platzhalter`` bleibt ein Passwort, das nur ``${VAR}`` ist (Export: die
    Variable der Datei)."""

    def schwarz(wert: str) -> str:
        return wert if platzhalter and _NUR_VARIABLE.fullmatch(wert) else "***"

    schema = _SCHEMA.match(adresse)
    if schema is None or any(z.isspace() for z in adresse):
        return _ZUGANG_IM_TEXT.sub(lambda t: f"{t[1]}{schwarz(t[2])}@", adresse)
    vorn, rest = adresse[: schema.end()], adresse[schema.end() :]
    ende = ende_der_zugangsdaten(rest)
    if ende is not None:
        benutzer, doppelpunkt, passwort = rest[:ende].partition(":")
        if doppelpunkt and passwort:
            vorn += f"{benutzer}:{schwarz(passwort)}"
        else:
            vorn += rest[:ende]
        vorn, rest = vorn + "@", rest[ende + 1 :]
    return vorn + _ohne_geheime_abfrage(rest, PASSWORT_ABFRAGE | abfrage, schwarz)


def _ohne_geheime_abfrage(
    rest: str, schluessel: frozenset[str], schwarz: Callable[[str], str]
) -> str:
    """``rest`` (Rechner, Pfad, Abfrage, Fragment) mit ``schwarz(wert)`` für jeden
    nicht leeren Abfrageparameter, dessen dekodierter Schlüssel in ``schluessel``
    steht."""
    from urllib.parse import unquote_plus

    frage = rest.find("?")
    raute = rest.find("#")
    if frage < 0 or 0 <= raute < frage:
        return rest
    ende = raute if raute > frage else len(rest)
    teile = []
    for teil in rest[frage + 1 : ende].split("&"):
        name, gleich, wert = teil.partition("=")
        if gleich and wert and unquote_plus(name).casefold() in schluessel:
            teil = f"{name}={schwarz(wert)}"
        teile.append(teil)
    return rest[: frage + 1] + "&".join(teile) + rest[ende:]
