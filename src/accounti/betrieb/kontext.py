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
# in Freitext nur „schema://benutzer:passwort@“ — der Benutzer ohne Leerraum, /, ?, #
# und @, das Passwort ohne Leerraum, / und @ (nie über die Zugangsdaten hinaus:
# „(siehe https://firma.example): a@firma.example“ bleibt, Prüfung P4c verhalten-2);
# „#“ und „?“ im Passwort wie in einer ganzen Adresse (Nachprüfung P4c, code-m2) —
# „rechner:8443?x=1@foo“ gilt deshalb auch im Text als Passwort (fail-closed)
_ZUGANG_IM_TEXT = re.compile(r"([A-Za-z][A-Za-z0-9+.\-]*://[^\s:/?#@]*:)([^\s/@]+)@")
_NUR_VARIABLE = re.compile(r"\$\{[A-Za-z_][A-Za-z0-9_]*\}")
# Leerraum neben einem Doppelpunkt („Fragen: …“) — so schreibt man Sätze, keine
# Zugangsdaten
_SATZ = re.compile(r"\s:|:\s")
# eine weitere Adresse, die im Benutzer beginnt: ihr Schema am Ende des Benutzers
# („https://a.example und https“ + „//b.example: …“, auch „—https“) — der Doppelpunkt
# nach dem Benutzer ist ihr eigener
_SCHEMA_AM_ENDE = re.compile(r"(?<![\w+.\-])[A-Za-z][A-Za-z0-9+.\-]*\Z")
# ein Satz-Doppelpunkt nach einem weiteren Wort („08:00–18:00, Fragen: …“) — nicht
# direkt hinter dem ersten Wort wie in „Kennwort: Sommer“
_SATZ_NACH_EINEM_WORT = re.compile(r"\s[^\s:]+(?:\s:|:\s)")


def _ganze_adresse(kern: str) -> int | None:
    """Ende von „schema://“, wenn ``kern`` (ohne Leerraum an den Enden) als Ganzes eine
    Adresse ist; ``None``: ein Text. Ohne Schema am Anfang ein Text, ohne Leerraum eine
    Adresse. Mit Leerraum (Gegenprüfung der Behebung P4c, code-n1/code-n3) eine
    Adresse, wenn ihre Zugangsdaten ein Passwort haben — Leerraum in Benutzer und
    Passwort nimmt SQLAlchemy an —, außer sie lesen sich wie ein Satz:

    - vorn eine Adresse mit Zugangsdaten ohne Leerraum, dahinter ein Satz (``_SATZ``:
      „https://u:pw@rechner — Fragen: a@firma.example“; geschwärzt wird dann im Text);
    - Leerraum im Benutzer und Leerraum direkt am Doppelpunkt zwischen Benutzer und
      Passwort („https://pay.example — Fragen: a@firma.example“; Grenze: so liest
      sich auch „mein user: geheim@rechner“). Leerraum nur am Ende des Benutzers
      („u :geheim@rechner“) ist kein Leerraum im Benutzer (Runde 3, code-m2);
    - Leerraum im Benutzer, und der Doppelpunkt nach dem Benutzer beendet das Schema
      einer weiteren Adresse („https://a.example und https://b.example: Fragen an
      x@y.example“; „ schema://“ erst im Passwort macht keinen Satz — Nachprüfung der
      Nachbesserung P4c, r3-n2: „u:Gx71 https://x@rechner“ ist eine Adresse);
    - Leerraum im Benutzer, der Doppelpunkt nach dem Benutzer steht in einer Zahl
      (Ziffer dahinter: Uhrzeit, Telefon, „Ref:4711“), und im Passwort ohne „@“ folgt
      nach einem weiteren Wort ein Satz-Doppelpunkt („https://pay.example — Hotline
      08:00–18:00, Fragen: a@firma.example“; Nachprüfung der Nachbesserung P4c,
      r3-n1).

    „: “ oder „ :“ im Passwort allein macht keinen Satz (Nachprüfung P4c, code-m2:
    „mein user:Kennwort: Sommer@rechner“ und „mein user:Ge heim: x@rechner“ sind
    Adressen). Im Zweifel die Adresse: dann wird eher zu viel geschwärzt als ein Teil
    des Passworts stehen gelassen („u: geheim@rechner“ ist eine Adresse;
    „https://firma.example — Tel. 089:1234, Mail a@b.example“ wird bis zum „@“
    geschwärzt)."""
    schema = _SCHEMA.match(kern)
    if schema is None:
        return None
    rest = kern[schema.end() :]
    if not any(z.isspace() for z in rest):
        return schema.end()
    ende = ende_der_zugangsdaten(rest)
    zugang = "" if ende is None else rest[:ende]
    benutzer, doppelpunkt, passwort = zugang.partition(":")
    if not (doppelpunkt and passwort):
        return None  # kein Passwort: ein Text, auch die Abfrage dort bleibt
    satz_dahinter = (
        _SATZ.search(zugang) is not None and _ZUGANG_IM_TEXT.match(kern) is not None
    )
    am_trenner = benutzer[-1:].isspace() or passwort[:1].isspace()
    # Leerraum nur am Ende („u :pw“) zählt nicht: das ist der Trenner
    leer_im_benutzer = any(z.isspace() for z in benutzer.rstrip())
    satz_hinter_zahl = (
        passwort[:1].isdigit()
        and "@" not in passwort
        and _SATZ_NACH_EINEM_WORT.search(passwort) is not None
    )
    if (
        satz_dahinter
        or (am_trenner and leer_im_benutzer)
        or (
            leer_im_benutzer
            and passwort.startswith("//")
            and _SCHEMA_AM_ENDE.search(benutzer) is not None
        )
        or (leer_im_benutzer and satz_hinter_zahl)
    ):
        return None
    return schema.end()


def ohne_passwort(
    adresse: str, *, platzhalter: bool = False, abfrage: frozenset[str] = frozenset()
) -> str:
    """Adresse für Anzeigen und Export: Passwörter werden zu ``***`` — nur das
    Passwort der Zugangsdaten („schema://benutzer:PASSWORT@rechner“) und Parameter der
    Abfrage mit Passwort-Bedeutung (``PASSWORT_ABFRAGE`` und ``abfrage``). Alles andere
    bleibt, wie es ist (Prüfung P4c verhalten-2, sicher-3):

    - Ist der ganze Wert eine Adresse (``_ganze_adresse``: Schema am Anfang, Leerraum
      höchstens an den Enden oder in Benutzer und Passwort), enden die Zugangsdaten
      wie in ``protokoll.ende_der_zugangsdaten`` — ein Port oder Doppelpunkt vor einem
      „@“ hinter dem ersten Pfadabschnitt bzw. in Abfrage oder Fragment hinter einem
      Pfad ist kein Passwort; ohne Pfad ist „rechner:port?…@“ bzw. „…#…@“ ein Passwort
      mit „?“ bzw. „#“, und mit einem „@“ im ersten Pfadabschnitt
      („rechner:8443/user@example.com/cal“) eines mit „/“ (wie
      ``rechner_der_adresse``, fail-closed; Nachprüfung P4c, tests-doku-m2). Hinter
      den Zugangsdaten gilt zusätzlich die Regel für Text — jede weitere Adresse dort
      wird geschwärzt (Nachprüfung P4c, code-m2).
    - In einem Text nur „schema://benutzer:passwort@“ — der Benutzer ohne Leerraum,
      „/“, „?“, „#“, „@“, das Passwort ohne Leerraum, „/“, „@“; die Abfrage dort
      bleibt. Grenze: Leerraum im Passwort einer Adresse mitten im Text („Bitte
      https://u:ge heim@h/x“) ist von einem Satz nicht zu unterscheiden.

    Mit ``platzhalter`` bleibt ein Passwort, das nur ``${VAR}`` ist (Export: die
    Variable der Datei)."""

    def schwarz(wert: str) -> str:
        return wert if platzhalter and _NUR_VARIABLE.fullmatch(wert) else "***"

    def im_text(text: str) -> str:
        return _ZUGANG_IM_TEXT.sub(lambda t: f"{t[1]}{schwarz(t[2])}@", text)

    kern = adresse.strip()
    anfang = _ganze_adresse(kern)
    if anfang is None:
        return im_text(adresse)
    links = adresse[: len(adresse) - len(adresse.lstrip())]
    rechts = adresse[len(adresse.rstrip()) :]
    vorn, rest = kern[:anfang], kern[anfang:]
    ende = ende_der_zugangsdaten(rest)
    if ende is not None:
        benutzer, doppelpunkt, passwort = rest[:ende].partition(":")
        if doppelpunkt and passwort:
            vorn += f"{benutzer}:{schwarz(passwort)}"
        else:
            vorn += rest[:ende]
        vorn, rest = vorn + "@", rest[ende + 1 :]
    # weitere Adressen hinter der ersten („…/a und https://v:pw2@k/b“, code-m2)
    geheim = _ohne_geheime_abfrage(im_text(rest), PASSWORT_ABFRAGE | abfrage, schwarz)
    return links + vorn + geheim + rechts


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
