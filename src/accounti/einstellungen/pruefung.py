"""Prüfung von Einstellungen über die echten Lader (Baustein 10c, Paket P4b, D16).

* ``validiere`` führt jeden Lader, der einen geänderten Abschnitt liest (auch
  mittelbar, ``inventar.LADER``), zweimal aus — ohne und mit der Änderung, beide im
  Prüfmodus (ein fehlender ``${VAR}`` bleibt Text). Es gelten dieselben Modelle,
  Querbezüge und Fehlertexte wie beim Lesen (A44). **Zurechnung** (M3): In einem
  geänderten Abschnitt zählt jeder Fehler, in einem nicht geänderten nur einer, der
  erst mit der Änderung entsteht; schon vorhandene werden Hinweise. Fehler an einem
  Platzhalterblatt der Datei zählen nie (ohne Umgebungsvariable nicht prüfbar).
  Fehlerarten aus ``AbschnittInfo.unvollstaendig_erlaubt`` machen die Version
  unvollständig statt ungültig (M5).
* ``unbekannte_felder`` meldet Schlüssel, die das Modell nicht kennt (M4), und
  Feldnamen, die ein Modell mit ``populate_by_name`` neben dem Datei-Schlüssel (Alias)
  annimmt (Art „feldname“, Prüfung P4b sicher-2); ``kanonisch`` stellt sie unter den
  Datei-Schlüssel — wie das Modell liest: Steht der Alias da, gewinnt er.
* ``querpruefungen``: Form und Kontoart der Kontofelder (M10), die eigene IBAN des
  Auftraggebers und die Regeln je Connector-Typ (D26) — Fehler nur für gesetzte Werte,
  ein unpassender Standard ist ein Hinweis.
* ``standards`` hält fest, was die Lader ohne jede Angabe liefern (D6).
* ``herkunft`` sagt, woher ein Abschnitt kommt, und ob die Datei abweicht — verglichen
  werden die Modell-Ausgaben ohne Betriebs-, Platzhalter- und Geheimfelder (A43, D23).
* ``abweichungen`` nennt die abweichenden Abschnitte für die Startmeldung von
  ``serve``; ``pruefe_alles`` sammelt alle Befunde für ``einstellungen pruefen``
  (Fehler, Warnungen, Hinweise — ohne Werte).
* ``wert_aus_text`` liest den ``WERT`` der CLI (Text, wo das Modell Text erwartet, D17).
"""

from __future__ import annotations

import copy
import dataclasses
import difflib
import enum
import importlib
import os
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from functools import cache
from pathlib import Path
from types import UnionType
from typing import (
    TYPE_CHECKING,
    Annotated,
    Any,
    Literal,
    Union,
    get_args,
    get_origin,
)

from pydantic import BaseModel, ValidationError

from accounti.einstellungen.fehler import Einstellungsfehler, Feldfehler
from accounti.einstellungen.inventar import (
    ABSCHNITTE,
    BETRIEBSFELD_NAMEN,
    BETRIEBSFELDER,
    GEHEIMFELDER,
    KONTOFELDER,
    LADER,
    MODELL,
    UMZUG,
    info,
)
from accounti.einstellungen.leser import (
    FEHLT,
    Art,
    KonfigurationError,
    aktuelles_kuerzel,
    datei_abschnitt,
    festlegung,
    gespeichert,
    herkunft_roh,
    lies_abschnitt,
    lies_datei,
    mit_quelle,
    normalform,
    parse_text,
    pfadtext,
    platzhalterblaetter,
    pruefmodus,
    ueberlagert,
    zum_speichern,
)

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from accounti.models.auth import Recht

# ---------------------------------------------------------------------------
# Auflösen und Serialisieren
# ---------------------------------------------------------------------------


def aufloesen(punktname: str) -> Any:
    """Punktname → Objekt (auch eine Methode: ``…verfahrensdoku._Doku.abschnitt``)."""
    teile = punktname.split(".")
    for i in range(len(teile) - 1, 0, -1):
        try:
            ziel: Any = importlib.import_module(".".join(teile[:i]))
        except ModuleNotFoundError:
            continue
        for name in teile[i:]:
            ziel = getattr(ziel, name)
        return ziel
    msg = f"{punktname} lässt sich nicht auflösen"
    raise ImportError(msg)


_PYDANTIC_HINWEIS = re.compile(r"\n?\s*For further information visit \S+")


def serialisiere(wert: Any) -> Any:
    """Ergebnis eines Laders als JSON-Wert (D20; Golden-Test und ``standards``):
    Modell → ``model_dump(mode="json", by_alias=True)``, Dataclass → Felder (ein
    umbenanntes Rohfeld unter seinem Alias), Datum → ISO-Text, Fehler → Klasse und
    Meldung; ein unbekannter Typ ist ein ``TypeError``."""
    if isinstance(wert, BaseException):
        text = _PYDANTIC_HINWEIS.sub("", str(wert))
        return {"fehler": type(wert).__name__, "text": text}
    if isinstance(wert, BaseModel):
        return serialisiere(wert.model_dump(mode="json", by_alias=True))
    if dataclasses.is_dataclass(wert) and not isinstance(wert, type):
        return {
            f.metadata.get("alias", f.name): serialisiere(getattr(wert, f.name))
            for f in dataclasses.fields(wert)
        }
    if wert is None or isinstance(wert, bool | int | float | str):
        return wert
    if isinstance(wert, datetime | date):
        return wert.isoformat()
    if isinstance(wert, Decimal):
        return str(wert)
    if isinstance(wert, enum.Enum):
        return serialisiere(wert.value)
    if isinstance(wert, Path):
        return str(wert)
    if isinstance(wert, dict):
        return {str(k): serialisiere(v) for k, v in wert.items()}
    if isinstance(wert, list | tuple):
        return [serialisiere(v) for v in wert]
    if isinstance(wert, set | frozenset):
        return sorted(serialisiere(v) for v in wert)
    msg = f"kein Golden-Wert für {type(wert).__name__}"
    raise TypeError(msg)


def flach(daten: Mapping[str, Any], vor: str = "") -> dict[str, Any]:
    """Punkt-Pfade → Werte (Normalform); Listen und leere Zuordnungen sind Blätter —
    so stehen Änderungen im Journal (A40, D27)."""
    ergebnis: dict[str, Any] = {}
    for schluessel, wert in daten.items():
        pfad = f"{vor}{schluessel}"
        if isinstance(wert, Mapping) and wert:
            ergebnis.update(flach(wert, f"{pfad}."))
        else:
            ergebnis[pfad] = normalform(wert)
    return ergebnis


@cache
def modell(abschnitt: str) -> type[BaseModel] | None:
    """Das Modell des Abschnitts (``inventar.MODELL``) — ``None`` ohne eines."""
    name = MODELL.get(abschnitt)
    return aufloesen(name) if name is not None else None


@cache
def _abschnitt_der_modelle() -> dict[str, str]:
    """Klassenname des Modells → Abschnitt (die ``title`` eines ValidationError)."""
    return {
        aufloesen(name).__name__: abschnitt.split(".")[0]
        for abschnitt, name in MODELL.items()
    }


# ---------------------------------------------------------------------------
# Unbekannte Felder (M4)
# ---------------------------------------------------------------------------


def _modelle_in(typ: Any) -> list[type[BaseModel]]:
    """Modelle in einem Typ (``X | None``, ``list[X]`` …)."""
    if isinstance(typ, type) and issubclass(typ, BaseModel):
        return [typ]
    if get_origin(typ) in (Union, UnionType):
        return [m for a in get_args(typ) for m in _modelle_in(a)]
    return []


def _elementmodelle(typ: Any) -> tuple[str, list[type[BaseModel]]] | None:
    """(„list“ bzw. „dict“, Modelle der Elemente) — ``None`` für andere Typen."""
    vereinigung = get_origin(typ) in (Union, UnionType)
    for kandidat in [typ, *get_args(typ)] if vereinigung else [typ]:
        herkunft = get_origin(kandidat)
        if herkunft is list:
            return "list", _modelle_in(get_args(kandidat)[0])
        if herkunft is dict:
            return "dict", _modelle_in(get_args(kandidat)[1])
    return None


def _felder_von(m: type[BaseModel]) -> dict[str, Any]:
    """Schlüssel, die das Modell annimmt (Alias, mit ``populate_by_name`` auch der
    Feldname) → Typ."""
    namen: dict[str, Any] = {}
    nach_name = bool(m.model_config.get("populate_by_name"))
    for name, f in m.model_fields.items():
        if f.alias is not None:
            namen[f.alias] = f.annotation
            if nach_name:
                namen[name] = f.annotation
        else:
            namen[name] = f.annotation
    return namen


def _feldnamen(m: type[BaseModel]) -> dict[str, str]:
    """Feldname → Datei-Schlüssel (Alias) der Felder, die das Modell auch unter dem
    Feldnamen annimmt (``populate_by_name``) — in Datei und Einstellungen gilt nur der
    Datei-Schlüssel (Prüfung P4b sicher-2)."""
    konfig = m.model_config
    if not (konfig.get("validate_by_name") or konfig.get("populate_by_name")):
        return {}
    return {
        name: f.alias
        for name, f in m.model_fields.items()
        if f.alias is not None and f.alias != name
    }


def _unbekannt(
    m: type[BaseModel],
    daten: Mapping[str, Any],
    vor: str,
    stelle: tuple[Any, ...],
    abschnitt: str,
) -> list[Feldfehler]:
    if m.model_config.get("extra") == "allow":
        return []
    felder = _felder_von(m)
    feldnamen = _feldnamen(m)
    fehler: list[Feldfehler] = []
    for schluessel, wert in daten.items():
        pfad, hier = f"{vor}.{schluessel}", (*stelle, schluessel)
        if schluessel in feldnamen:
            ziel = f"{vor}.{feldnamen[schluessel]}"
            text = f"Feldname des Modells — in Datei und Einstellungen heißt es {ziel}"
            fehler.append(Feldfehler(pfad, text, "feldname", stelle=hier, ziel=ziel))
            continue
        if schluessel not in felder:
            text = "unbekanntes Feld"
            vorschlag = difflib.get_close_matches(str(schluessel), list(felder), n=1)
            if vorschlag:
                ziel = f"{vor}.{vorschlag[0]}".removeprefix(f"{abschnitt}.")
                text += f" — meinten Sie {ziel}?"
            fehler.append(Feldfehler(pfad, text, "unbekannt", stelle=hier))
            continue
        typ = felder[schluessel]
        if isinstance(wert, Mapping):
            for unter in _modelle_in(typ)[:1]:
                fehler += _unbekannt(unter, wert, pfad, hier, abschnitt)
        art = _elementmodelle(typ)
        if art is not None and art[1] and art[0] == "list" and isinstance(wert, list):
            for i, element in enumerate(wert):
                if isinstance(element, Mapping):
                    name = element.get("name")
                    segment = ("name", name) if isinstance(name, str) else i
                    text = f"{pfad}[{name if isinstance(name, str) else i}]"
                    fehler += _unbekannt(
                        art[1][0], element, text, (*hier, segment), abschnitt
                    )
        elif art is not None and art[1] and isinstance(wert, Mapping):
            for k, element in wert.items():
                if isinstance(element, Mapping):
                    fehler += _unbekannt(
                        art[1][0], element, f"{pfad}.{k}", (*hier, k), abschnitt
                    )
        if pfad == "belegkanaele.connectoren":
            fehler += _connectoren(wert)
    return fehler


def _connectoren(wert: Any) -> list[Feldfehler]:
    """Ein Connector nimmt die Felder seines Typs (``connectoren[<typ>]``)."""
    fehler: list[Feldfehler] = []
    for i, element in enumerate(wert if isinstance(wert, list) else []):
        if not isinstance(element, Mapping):
            continue
        m = modell(f"belegkanaele.connectoren[{element.get('typ')}]")
        if m is None:
            continue
        name = element.get("name")
        segment = ("name", name) if isinstance(name, str) else i
        rest = {k: v for k, v in element.items() if k not in ("name", "typ")}
        fehler += _unbekannt(
            m,
            rest,
            f"belegkanaele.connectoren[{name if isinstance(name, str) else i}]",
            ("connectoren", segment),
            "belegkanaele",
        )
    return fehler


def unbekannte_felder(abschnitt: str, daten: Mapping[str, Any]) -> list[Feldfehler]:
    """Schlüssel in ``daten``, die das Modell des Abschnitts nicht kennt — mit
    Vorschlag (``difflib``) — und Feldnamen statt Datei-Schlüssel (Art „feldname“,
    ``ziel``: der Datei-Schlüssel). Zuordnungen mit freien Schlüsseln sind offen."""
    m = modell(abschnitt)
    if m is None:
        return []
    return _unbekannt(m, daten, abschnitt, (), abschnitt)


def _knoten(daten: Any, stelle: tuple[Any, ...]) -> Any:
    """Der Knoten an ``stelle`` (Schlüssel, ``("name", Wert)``, Index) — ``None``,
    wenn es ihn nicht gibt."""
    for segment in stelle:
        if isinstance(segment, tuple):
            daten = next(
                (
                    e
                    for e in (daten if isinstance(daten, list) else [])
                    if isinstance(e, Mapping) and e.get("name") == segment[1]
                ),
                None,
            )
        elif isinstance(segment, int):
            ok = isinstance(daten, list) and segment < len(daten)
            daten = daten[segment] if ok else None
        else:
            daten = daten.get(segment) if isinstance(daten, Mapping) else None
        if daten is None:
            return None
    return daten


def unter_alias(
    daten: dict[str, Any], befunde: list[Feldfehler]
) -> list[tuple[Feldfehler, bool]]:
    """Stellt jeden Feldnamen aus ``befunde`` (Art „feldname“) in ``daten`` unter
    seinen Datei-Schlüssel — wie das Modell liest: Steht der Alias schon da, gewinnt
    er, und der Feldname fällt weg. Je Befund: übernommen (``True``) oder entfallen."""
    ergebnis: list[tuple[Feldfehler, bool]] = []
    for f in befunde:
        if f.art != "feldname" or f.ziel is None or not f.stelle:
            continue
        eltern = _knoten(daten, f.stelle[:-1])
        if not isinstance(eltern, dict) or f.stelle[-1] not in eltern:
            continue
        wert = eltern.pop(f.stelle[-1])
        alias = f.ziel.rsplit(".", 1)[-1]
        uebernommen = alias not in eltern
        if uebernommen:
            eltern[alias] = wert
        ergebnis.append((f, uebernommen))
    return ergebnis


def kanonisch(abschnitt: str, daten: Mapping[str, Any]) -> dict[str, Any]:
    """Eine Kopie von ``daten`` mit Datei-Schlüsseln statt Feldnamen (``unter_alias``)
    — so vergleichen die Stufen Rohabschnitte (Prüfung P4b sicher-4)."""
    neu = copy.deepcopy(dict(daten))
    unter_alias(neu, unbekannte_felder(abschnitt, neu))
    return neu


# ---------------------------------------------------------------------------
# Validierung über die Lader (D16)
# ---------------------------------------------------------------------------

# Lader aus inventar.LADER, die die Validierung nicht ausführt — je mit Grund
OHNE_PRUEFUNG: dict[str, str] = {
    "accounti.pruefung.verfahrensdoku._Doku.abschnitt": "liest nur Rohwerte für die "
    "Verfahrensdokumentation",
    "accounti.abschluss.konfiguration.gewinnermittlung_angegeben": "nachsichtig, "
    "einen ungültigen Wert meldet lade_abschluss",
    "accounti.auth.einstellungen.lade_auth": "Betriebsabschnitt",
    "accounti.api.einstellungen.lade_server": "Betriebsabschnitt",
    "accounti.betrieb.gesellschaften.lade_gesellschaften": "Betriebsabschnitt",
}
# Lader mit Zeitraum: gefragt wird mit heute (die Periodenwerte prüft das Modell)
_MIT_ZEITRAUM = frozenset({"accounti.elster.konfiguration.lade_oss"})


def prueflader() -> dict[str, Callable[[Path], Any]]:
    """Lader → Aufruf mit dem Pfad (``inventar.LADER`` ohne ``OHNE_PRUEFUNG``)."""
    lader: dict[str, Callable[[Path], Any]] = {}
    for name in LADER:
        if name in OHNE_PRUEFUNG:
            continue
        funktion: Callable[..., Any] = aufloesen(name)
        lader[name] = _heute(funktion) if name in _MIT_ZEITRAUM else funktion
    return lader


def _heute(funktion: Callable[[Path, date], Any]) -> Callable[[Path], Any]:
    return lambda pfad: funktion(pfad, date.today())


@dataclass
class Pruefergebnis:
    """``fehler`` verhindern das Speichern; ``fehlend`` je Abschnitt macht die Version
    unvollständig (``vollstaendig=false``)."""

    fehler: list[Feldfehler] = field(default_factory=list)
    hinweise: list[str] = field(default_factory=list)
    fehlend: dict[str, list[str]] = field(default_factory=dict)

    def vollstaendig(self, abschnitt: str) -> bool:
        return not self.fehlend.get(abschnitt)


def _abschnitt_von(feld: str) -> str:
    return re.split(r"[.\[]", feld, maxsplit=1)[0]


_ABSCHNITT_IM_TEXT = re.compile(
    r"(?<![\w.])("
    + "|".join(sorted(map(re.escape, ABSCHNITTE), key=len, reverse=True))
    + r")(?=\.\w|')"
)


def _feld(abschnitt: str, loc: tuple[Any, ...], roh: Any) -> str:
    """``loc`` eines Pydantic-Fehlers als Feldpfad; Listenelemente mit Namen."""
    pfad: list[Any] = []
    knoten = roh
    for teil in loc:
        if isinstance(teil, int) and isinstance(knoten, list) and teil < len(knoten):
            element = knoten[teil]
            name = element.get("name") if isinstance(element, Mapping) else None
            pfad.append(("name", name) if isinstance(name, str) else str(teil))
            knoten = element
        else:
            pfad.append(str(teil))
            knoten = knoten.get(teil) if isinstance(knoten, Mapping) else None
    return pfadtext(abschnitt, tuple(pfad))


def _fehler_des_laders(
    lader: str, fehler: Exception, pfad: Path, roh: Mapping[str, Any]
) -> list[Feldfehler]:
    """Ein Ladefehler als Feldfehler — aus dem ValidationError des Modells, sonst aus
    dem Text (ohne den Pfad der Datei)."""
    ursache = fehler.__cause__
    abschnitte = _abschnitt_der_modelle()
    if isinstance(ursache, ValidationError) and ursache.title in abschnitte:
        abschnitt = abschnitte[ursache.title]
        ergebnis = []
        for f in ursache.errors():
            stelle = _feld(abschnitt, tuple(f["loc"]), roh.get(abschnitt, {}))
            text = (
                "fehlt"
                if f["type"] == "missing"
                else str(f["msg"]).removeprefix("Value error, ")
            )
            felder = (f.get("ctx") or {}).get("felder")
            if f["type"] == "pflicht_fehlt" and isinstance(felder, list):
                stelle = " oder ".join(f"{abschnitt}.{n}" for n in felder)
            ergebnis.append(Feldfehler(stelle, text, str(f["type"]), lader))
        return ergebnis
    text = str(fehler).replace(f"{pfad}: ", "").replace(str(pfad), "<Datei>")
    treffer = _ABSCHNITT_IM_TEXT.search(text)
    abschnitt = treffer[1] if treffer else sorted(LADER.get(lader, {"?"}))[0]
    return [Feldfehler(abschnitt, text, "fehler", lader)]


def _lauf(
    lader: Mapping[str, Callable[[Path], Any]], pfad: Path, abschnitte: set[str]
) -> dict[str, list[Feldfehler]]:
    roh = {a: lies_abschnitt(pfad, a) for a in abschnitte}
    ergebnis: dict[str, list[Feldfehler]] = {}
    for name, funktion in lader.items():
        try:
            funktion(pfad)
        except KonfigurationError as fehler:
            ergebnis[name] = _fehler_des_laders(name, fehler, pfad, roh)
        else:
            ergebnis[name] = []
    return ergebnis


def _platzhalterstellen(pfad: Path, abschnitte: set[str]) -> list[str]:
    from accounti.einstellungen.leser import datei_abschnitt

    stellen = []
    for a in abschnitte:
        for stelle, _ in platzhalterblaetter(datei_abschnitt(pfad, a) or {}):
            stellen.append(pfadtext(a, stelle))
    return stellen


def validiere(
    s: Session | None, pfad: str | Path, abschnitte: Mapping[str, Mapping[str, Any]]
) -> Pruefergebnis:
    """Die Abschnitte (in der Form, die gespeichert würde) über alle Lader, die sie
    lesen — mit der Zurechnung aus D16. Unbekannte Felder prüft der Dienst vorher
    (Änderung gegen Basis, G-M2)."""
    pfad = Path(pfad)
    geaendert = set(abschnitte)
    alle = prueflader()
    lader = {n: f for n, f in alle.items() if LADER[n] & geaendert}
    gelesen = (
        set().union(*(LADER[n] for n in lader)) | geaendert if lader else geaendert
    )
    with pruefmodus():
        ohne = _lauf(lader, pfad, gelesen)
        with ueberlagert(abschnitte):
            mit = _lauf(lader, pfad, gelesen)
    platzhalter = _platzhalterstellen(pfad, gelesen)
    ergebnis = Pruefergebnis()
    gesehen: set[tuple[str, str]] = set()
    for name, liste in mit.items():
        vorher = {(f.feld, f.text) for f in ohne.get(name, [])}
        for f in liste:
            if (f.feld, f.text) in gesehen:
                continue
            gesehen.add((f.feld, f.text))
            abschnitt = _abschnitt_von(f.feld)
            if any(f.feld == p or f.feld.startswith(f"{p}.") for p in platzhalter):
                ergebnis.hinweise.append(
                    f"{f.feld}: nicht prüfbar ohne Umgebungsvariable ({f.text})"
                )
            elif abschnitt in geaendert:
                if f.art in info(abschnitt).unvollstaendig_erlaubt:
                    ergebnis.fehlend.setdefault(abschnitt, []).append(f.feld)
                else:
                    ergebnis.fehler.append(f)
            elif (f.feld, f.text) in vorher:
                ergebnis.hinweise.append(
                    f"{f} — besteht schon, betrifft diese Änderung nicht"
                )
            else:
                ergebnis.fehler.append(f)
    return ergebnis


# ---------------------------------------------------------------------------
# Querprüfungen (A44, D16)
# ---------------------------------------------------------------------------

# Hauptlader je Abschnitt: sein Ergebnis gilt als „wirksamer Abschnitt“ (Querprüfungen,
# Standards); mandant ohne Pflichtfelder liefert lade_firma nur einen Fehler
HAUPTLADER: dict[str, str] = {
    "mandant": "accounti.konfiguration.lade_firma",
    "buchhaltung": "accounti.konfiguration.lade_buchhaltung",
    "datev": "accounti.abschluss.konfiguration.lade_datev",
    "abschluss": "accounti.abschluss.konfiguration.lade_abschluss",
    "kasse": "accounti.abschluss.konfiguration.lade_kasse",
    "anlagen": "accounti.anlagen.konfiguration.lade_anlagen",
    "elster": "accounti.elster.konfiguration.lade_elster",
    "ustid_pruefung": "accounti.konfiguration.lade_ustid_pruefung",
    "bank": "accounti.bank.einstellungen.lade_bank_einstellungen",
    "import": "accounti.importers.einstellungen.lade_import",
    "zahlung": "accounti.zahlung.konfiguration.lade_zahlung",
    "mahnwesen": "accounti.mahnwesen.konfiguration.lade_mahnwesen",
    "belegkanaele": "accounti.belege.kanaele.einstellungen.lade_belegkanaele",
    "integrationen": "accounti.integrationen.einstellungen.lade_integrationen",
    "llm": "accounti.klassifikation.einstellungen.lade_llm",
    "pruefung": "accounti.pruefung.einstellungen.lade_pruefung",
    "aufgaben": "accounti.aufgaben.einstellungen.lade_aufgaben_einstellungen",
    "versand": "accounti.erechnung.versand.lade_versand",
    "einrichtung": "accounti.einstellungen.einrichtung.lade_einrichtung",
}


def _konten(knoten: Any, muster: list[str], pfad: str) -> list[tuple[str, Any]]:
    """Werte zu einem Kontofeld-Muster (``*``: jeder Wert, ``[]``: jedes Element)."""
    if not muster:
        return [(pfad, knoten)]
    kopf, rest = muster[0], muster[1:]
    if kopf == "*" and isinstance(knoten, Mapping):
        return [w for k, v in knoten.items() for w in _konten(v, rest, f"{pfad}.{k}")]
    if kopf.endswith("[]"):
        liste = knoten.get(kopf[:-2]) if isinstance(knoten, Mapping) else None
        return [
            w
            for i, v in enumerate(liste if isinstance(liste, list) else [])
            for w in _konten(v, rest, f"{pfad}.{kopf[:-2]}[{i}]")
        ]
    if isinstance(knoten, Mapping) and kopf in knoten:
        return _konten(knoten[kopf], rest, f"{pfad}.{kopf}")
    return []


def _gesetzt(roh: Mapping[str, Any], feld: str) -> bool:
    """Steht der Wert ausdrücklich da (neue Daten, Version oder Datei)?"""
    knoten: Any = roh
    for teil in re.split(r"\.|(?=\[)", feld.split(".", 1)[1]):
        if teil.startswith("["):
            index = int(teil[1:-1])
            if not isinstance(knoten, list) or index >= len(knoten):
                return False
            knoten = knoten[index]
        elif isinstance(knoten, Mapping) and teil in knoten:
            knoten = knoten[teil]
        else:
            return False
    return knoten is not None


def querpruefungen(
    s: Session | None, pfad: str | Path, abschnitte: Mapping[str, Mapping[str, Any]]
) -> Pruefergebnis:
    """Kontofelder (Form, Sachkontenlänge, Kontoart je Feld), die IBAN des
    Auftraggebers und die Connectoren nach ihrem Typ in den geänderten Abschnitten —
    unter der Überlagerung. Fehler für gesetzte Werte, Hinweise für unpassende
    Standards und für einen gespeicherten Auftraggeber, den erst eine Änderung an
    ``mandant`` ungültig macht (Prüfung P4b verhalten-4). Eingerichtete Bankkonten
    (``bank verbinde``) zählen nur mit Sitzung ``s``."""
    from accounti.abschluss.kontenrahmen import (
        Kontenart,
        KontenrahmenError,
        lade_kontenrahmen,
    )
    from accounti.konfiguration import lade_buchhaltung, pruefe_sachkonten_laenge

    pfad = Path(pfad)
    ergebnis = Pruefergebnis()
    eingerichtet: dict[str, str | None] = {}
    if s is not None:
        from accounti.db.repository import lade_bankkonten

        eingerichtet = {k.sachkonto: k.iban for k in lade_bankkonten(s)}
    nur_mandant = "mandant" in abschnitte and "zahlung" not in abschnitte
    auftraggeber_vorher: list[Feldfehler] = []
    if nur_mandant:
        with pruefmodus():
            auftraggeber_vorher = _auftraggeber(
                pfad, lies_abschnitt(pfad, "zahlung"), eingerichtet
            )
    with pruefmodus(), ueberlagert(abschnitte):
        if "aufgaben" in abschnitte:
            ergebnis.hinweise += _webhook_ohne_adresse(s, pfad)
        if nur_mandant and not auftraggeber_vorher:
            for f in _auftraggeber(pfad, lies_abschnitt(pfad, "zahlung"), eingerichtet):
                ergebnis.hinweise.append(
                    f"{f.feld}: nach dieser Änderung an mandant.bank {f.text} — "
                    "Auftraggeber anpassen (accounti einstellungen setzen "
                    "zahlung.auftraggeber …), sonst scheitert jede Änderung an zahlung"
                )
        try:
            kr = lade_kontenrahmen(lade_buchhaltung(pfad).kontenrahmen)
        except (KonfigurationError, KontenrahmenError):
            return ergebnis  # den Fehler meldet validiere
        try:
            laenge = pruefe_sachkonten_laenge(
                lies_abschnitt(pfad, "mandant").get("sachkonten_laenge")
            )
        except ValueError:
            laenge = 4
        for abschnitt in abschnitte:
            name = HAUPTLADER.get(abschnitt)
            try:
                wirksam = serialisiere(aufloesen(name)(pfad)) if name else None
            except KonfigurationError:
                continue
            if not isinstance(wirksam, Mapping):
                continue
            roh = lies_abschnitt(pfad, abschnitt)
            for muster, art in KONTOFELDER.items():
                kopf, _, rest = muster.partition(".")
                if kopf != abschnitt:
                    continue
                for feld, konto in _konten(wirksam, rest.split("."), abschnitt):
                    if not isinstance(konto, str):
                        continue
                    text = kr.form_fehler(konto, laenge)
                    if text is None and art == "bankkonto":
                        if not kr.ist_bankkonto(konto) and konto not in eingerichtet:
                            text = f"kein Bankkonto im {kr.name}"
                    elif text is None and art == "erfolgskonto":
                        kontoart = kr.art(konto, "bilanz")
                        if kontoart is not Kontenart.ERFOLG:
                            text = (
                                f"kein Erfolgskonto im {kr.name} "
                                f"(Kontoart {kontoart.value})"
                            )
                    if text is None:
                        continue
                    if _gesetzt(roh, feld):
                        ergebnis.fehler.append(Feldfehler(feld, text, "konto"))
                    else:
                        ergebnis.hinweise.append(
                            f"{feld}: Standard {konto} — {text} (würde als eigener "
                            "Wert abgewiesen)"
                        )
            if abschnitt == "zahlung":
                ergebnis.fehler += _auftraggeber(pfad, roh, eingerichtet)
            if abschnitt == "belegkanaele":
                ergebnis.fehler += _connector_regeln(roh)
    return ergebnis


_WEBHOOK = "aufgaben.benachrichtigung.webhook.url"


def _webhook_ohne_adresse(s: Session | None, pfad: Path) -> list[str]:
    """Kanal ``webhook`` an, aber weder ``aufgaben.benachrichtigung.webhook.url`` noch
    das Geheimnis dazu gesetzt (Prüfung P4b fach-8): Das Modell sieht Geheimnisse nie
    (D8), der Kanal scheitert erst beim Versand. Ein Hinweis (in ``pruefen`` eine
    Warnung), kein Fehler — ohne Werte. Ohne Sitzung (keine Geheimnisse sichtbar)
    nichts; scheitert der Lader, meldet das ``validiere``."""
    if s is None:
        return []
    from accounti.db.repo_einstellungen import lade_chiffrate

    try:
        wirksam = serialisiere(aufloesen(HAUPTLADER["aufgaben"])(pfad))
    except KonfigurationError:
        return []
    benachrichtigung = (
        wirksam.get("benachrichtigung") if isinstance(wirksam, Mapping) else None
    )
    if not isinstance(benachrichtigung, Mapping):
        return []
    if "webhook" not in (benachrichtigung.get("kanaele") or []):
        return []
    webhook = benachrichtigung.get("webhook")
    if isinstance(webhook, Mapping) and webhook.get("url"):
        return []
    if _WEBHOOK in lade_chiffrate(s):
        return []
    return [
        f"{_WEBHOOK}: Kanal webhook ist an, aber weder eine Adresse noch das "
        "Geheimnis dazu ist gesetzt — Erinnerungen kommen dort nicht an (accounti "
        f"einstellungen geheimnis setzen {_WEBHOOK})"
    ]


def _connector_regeln(roh: Mapping[str, Any]) -> list[Feldfehler]:
    """Jeder Connector nach den Regeln seines Typs (``connectoren[<typ>]``: https,
    keine Geheimnisse im Klartext, Pfade relativ zu ``basis_url`` — D26, Prüfung
    sicher-5). Der Lader des Abschnitts prüft nur Name und Typ; ohne diese Prüfung
    fiele ein Fehler erst beim Abruf auf. Die Meldung nennt Stellen, keine Werte."""
    fehler: list[Feldfehler] = []
    connectoren = roh.get("connectoren")
    for i, element in enumerate(connectoren if isinstance(connectoren, list) else []):
        if not isinstance(element, Mapping):
            continue
        m = modell(f"belegkanaele.connectoren[{element.get('typ')}]")
        if m is None:
            continue
        name = element.get("name")
        wo = f"belegkanaele.connectoren[{name if isinstance(name, str) else i}]"
        try:
            m.model_validate(
                {k: v for k, v in element.items() if k not in ("name", "typ")}
            )
        except ValidationError as ungueltig:
            for f in ungueltig.errors():
                stelle = ".".join(str(t) for t in f["loc"])
                text = (
                    "fehlt"
                    if f["type"] == "missing"
                    else str(f["msg"]).removeprefix("Value error, ")
                )
                feld = f"{wo}.{stelle}" if stelle else wo
                fehler.append(Feldfehler(feld, text, "connector"))
    return fehler


def _auftraggeber(
    pfad: Path, roh: Mapping[str, Any], eingerichtet: Mapping[str, str | None]
) -> list[Feldfehler]:
    """Eine ausdrücklich gesetzte ``zahlung.auftraggeber.iban`` gehört zu einem eigenen
    Bankkonto (``mandant.bank`` oder ein eingerichtetes Konto)."""
    auftraggeber = roh.get("auftraggeber")
    iban = auftraggeber.get("iban") if isinstance(auftraggeber, Mapping) else None
    if not isinstance(iban, str) or not iban.strip():
        return []

    def form(wert: object) -> str:
        return str(wert or "").replace(" ", "").upper()

    bank = lies_abschnitt(pfad, "mandant").get("bank")
    eigene = {form(bank.get("iban"))} if isinstance(bank, Mapping) else set()
    eigene |= {form(i) for i in eingerichtet.values() if i}
    if form(iban) in eigene:
        return []
    return [
        Feldfehler(
            "zahlung.auftraggeber.iban",
            "kein eigenes Bankkonto (mandant.bank oder accounti bank verbinde)",
            "konto",
        )
    ]


# ---------------------------------------------------------------------------
# Standards (D6): was die Lader ohne jede Angabe liefern
# ---------------------------------------------------------------------------


def _ohne_betrieb_und_geheimnis(
    abschnitt: str, werte: dict[str, Any]
) -> dict[str, Any]:
    weg = [
        e.partition(".")[2]
        for e in (*BETRIEBSFELDER, *BETRIEBSFELD_NAMEN.values(), *GEHEIMFELDER)
        if e.partition(".")[0] == abschnitt and "[]" not in e
    ]
    return {
        k: v
        for k, v in werte.items()
        if not any(k == w or k.startswith(f"{w}.") for w in weg)
    }


def _modellstandards(m: type[BaseModel]) -> dict[str, Any]:
    """Die Standards der Felder eines Modells (Pflichtfelder fehlen)."""
    werte: dict[str, Any] = {}
    for name, f in m.model_fields.items():
        if f.is_required():
            continue
        wert = f.get_default(call_default_factory=True)
        werte[f.alias or name] = serialisiere(wert)
    return werte


def _standard(abschnitt: str, pfad: Path) -> dict[str, Any]:
    name = HAUPTLADER[abschnitt]
    try:
        wert = serialisiere(aufloesen(name)(pfad))
    except KonfigurationError:
        m = modell(abschnitt)
        wert = _modellstandards(m) if m is not None else {}
    if not isinstance(wert, Mapping):
        wert = {"": wert}
    return _ohne_betrieb_und_geheimnis(abschnitt, flach(wert))


def _berechne_standards() -> dict[str, dict[str, Any]]:
    leer = Path(os.devnull)  # keine Datei: jeder Abschnitt fehlt
    ergebnis: dict[str, dict[str, Any]] = {}
    with mit_quelle(None):
        skr03 = {a: _standard(a, leer) for a in HAUPTLADER}
        with ueberlagert({"buchhaltung": {"kontenrahmen": "SKR04"}}):
            skr04 = {a: _standard(a, leer) for a in HAUPTLADER}
    for abschnitt, werte in skr03.items():
        anders = {
            f"SKR04:{k}": v
            for k, v in skr04[abschnitt].items()
            if werte.get(k, FEHLT) != v
        }
        ergebnis[abschnitt] = {**werte, **anders}
    return ergebnis


@cache
def _standards_einmal() -> dict[str, dict[str, Any]]:
    return _berechne_standards()


def standards() -> dict[str, dict[str, Any]]:
    """Je Abschnitt die Ergebnisse seines Hauptladers auf einem leeren Stand (ohne
    Datei, ohne Datenbank), als Punkt-Pfade in Normalform; mit ``SKR04:`` die Werte,
    die unter ``buchhaltung.kontenrahmen: SKR04`` anders sind (D6, G-M4). Ohne
    Betriebs- und Geheimfelder; liefert ein Lader ohne Angaben nur einen Fehler
    (``mandant``), gelten die Standards der Felder seines Modells."""
    return copy.deepcopy(_standards_einmal())


# ---------------------------------------------------------------------------
# Herkunft und Abweichung (A43, D23)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Herkunft:
    """Woher ein Abschnitt kommt (``leser.herkunft_roh``) — dazu, ob die Datei den
    Abschnitt hat (``datei``), normalisiert vom Stand der Datenbank abweicht
    (``abweichend``) und nach der letzten Version geändert wurde
    (``datei_geaendert``). Beides nur bei Art ``datenbank``."""

    abschnitt: str
    art: Art
    version: int | None = None
    erstellt_am: datetime | None = None
    person: str | None = None
    datei: str | None = None
    abweichend: bool = False
    datei_geaendert: bool = False

    def text(self) -> str:
        """Eine Zeile ohne Werte, z. B. „mandant: Datenbank, Version 4 vom
        21.10.2026, jan“ (Skizze 7)."""
        if self.art == "datenbank":
            am = f" vom {self.erstellt_am:%d.%m.%Y}" if self.erstellt_am else ""
            zeile = f"{self.abschnitt}: Datenbank, Version {self.version}{am}"
            zeile += f", {self.person}" if self.person else ""
            if self.abweichend:
                zeile += " — die Datei weicht ab, es gilt der Stand aus der Datenbank"
            return zeile
        if self.art == "datei":
            return (
                f"{self.abschnitt}: Datei {self.datei} (noch keine Version in der "
                "Datenbank)"
            )
        if self.art == "festgelegt":
            return (
                f"{self.abschnitt}: Datei {self.datei}, dort festgelegt "
                "(einstellungen) — Versionen der Datenbank gelten nicht"
            )
        if self.art == "betrieb":
            return f"{self.abschnitt}: Datei {self.datei} (Betriebsabschnitt)"
        return f"{self.abschnitt}: Standard (weder in der Datei noch in der Datenbank)"


def _vergleichsform(
    abschnitt: str, daten: Mapping[str, Any], pfad: Path
) -> dict[str, Any]:
    """``daten`` so, wie sie wirken: die Ausgabe des Hauptladers unter Überlagerung
    (sonst die Normalform), flach, ohne Betriebs-, Platzhalter- und Geheimfelder."""
    roh = zum_speichern(abschnitt, daten)
    name = HAUPTLADER.get(abschnitt)
    if name is not None:
        try:
            with pruefmodus(), ueberlagert({abschnitt: roh}):
                wert = serialisiere(aufloesen(name)(pfad))
        except KonfigurationError:
            wert = None
        if isinstance(wert, Mapping):
            return _ohne_betrieb_und_geheimnis(abschnitt, flach(wert))
    return _ohne_betrieb_und_geheimnis(abschnitt, flach(normalform(roh)))


def mit_umzug_der_datei(
    pfad: Path, abschnitt: str, daten: Mapping[str, Any]
) -> tuple[dict[str, Any], list[str]]:
    """Ein Abschnitt der Datei, wie er in der Datei wirkt — mit dem Umzug (G-M2, D16)
    auf der Seite der Datei: Fehlt ``buchhaltung.kontenrahmen``, gilt
    ``mandant.kontenrahmen`` **der Datei** (so liest ``lade_buchhaltung`` die Datei),
    nicht der Stand der Datenbank, aus dem der Umzug ihn schon entfernt hat (Prüfung
    P4b verhalten-3). Dazu die Hinweise."""
    neu = dict(daten)
    hinweise: list[str] = []
    for von, nach in UMZUG.items():
        quelle, _, feld = von.partition(".")
        ziel, _, ziel_feld = nach.partition(".")
        if abschnitt != ziel or neu.get(ziel_feld) is not None:
            continue
        wert = (datei_abschnitt(pfad, quelle) or {}).get(feld)
        if wert is None:
            continue
        neu[ziel_feld] = wert
        hinweise.append(f"{von} der Datei als {nach} übernommen")
    return neu, hinweise


def abweichend(pfad: str | Path, abschnitt: str) -> bool:
    """Weicht der Abschnitt der Datei normalisiert vom gespeicherten Stand ab (D23)?
    Ein Abschnitt, der in der Datei fehlt, weicht nicht ab; die Datei gilt mit ihrem
    eigenen ``mandant.kontenrahmen`` (``mit_umzug_der_datei``)."""
    pfad = Path(pfad)
    datei = datei_abschnitt(pfad, abschnitt)
    if datei is None:
        return False
    datei, _ = mit_umzug_der_datei(pfad, abschnitt, datei)
    gespeichert_, version = gespeichert(pfad, abschnitt)
    if version == 0:
        return False
    return _vergleichsform(abschnitt, datei, pfad) != _vergleichsform(
        abschnitt, gespeichert_, pfad
    )


def herkunft(pfad: str | Path, name: str) -> Herkunft:
    """Woher der Abschnitt ``name`` kommt (A43) — ohne Werte."""
    roh = herkunft_roh(pfad, name)
    if roh.art != "datenbank":
        aus_datei = roh.art in ("datei", "festgelegt", "betrieb")
        return Herkunft(name, roh.art, datei=str(pfad) if aus_datei else None)
    return Herkunft(
        name,
        roh.art,
        version=roh.version,
        erstellt_am=roh.erstellt_am,
        person=roh.person,
        datei=str(pfad) if roh.datei_hash is not None else None,
        abweichend=abweichend(pfad, name),
        datei_geaendert=roh.datei_hash is not None
        and roh.datei_hash != roh.version_datei_hash,
    )


def abweichungen(pfad: str | Path) -> list[str]:
    """Die Abschnitte, deren Datei normalisiert vom Stand der Datenbank abweicht — nur
    Namen, für die Startmeldung von ``serve`` (D23, A116)."""
    return [
        name
        for name, i in ABSCHNITTE.items()
        if i.ziel != "datei" and abweichend(pfad, name)
    ]


# ---------------------------------------------------------------------------
# Gesamtprüfung: einstellungen pruefen (A43, A53, A122, D6, D7, D16, D21, D22)
# ---------------------------------------------------------------------------

Stufe = Literal["fehler", "warnung", "hinweis"]


@dataclass(frozen=True)
class Befund:
    """Ein Befund von ``pruefe_alles`` — ``fehler`` machen ``einstellungen pruefen``
    rot. Der Text nennt Abschnitte und Felder, nie Werte (A116)."""

    stufe: Stufe
    abschnitt: str
    text: str


def _befunde_versionen(s: Session, pfad: Path) -> list[Befund]:
    """Hash-Kette, Journal je Version und Platzhalter in Versionen (Fehler, D7/H1);
    unvollständige Versionen (Warnung)."""
    from accounti.db.repo_einstellungen import lade_versionen, pruefe_kette
    from accounti.einstellungen.dienst import VORGANG
    from accounti.pruefung.journal import lade_journal

    befunde = [
        Befund("fehler", text.split(" ", 1)[0], text) for text in pruefe_kette(s)
    ]
    belegt = {e.bezug for e in lade_journal(s, vorgang=VORGANG)}
    neueste: dict[str, Any] = {}
    for v in lade_versionen(s):
        neueste[v.abschnitt] = v
        wo = f"Version {v.version}"
        if f"einstellung:{v.abschnitt}:v{v.version}" not in belegt:
            befunde.append(
                Befund(
                    "fehler",
                    v.abschnitt,
                    f"{wo} ohne Journaleintrag — an accounti vorbei geschrieben",
                )
            )
        # accounti speichert keine Platzhalter; einer gilt nur an einer Stelle, an der
        # die Datei selbst einen hat (dann aus der Datei, auch umbenannt, G-N3)
        erlaubt = {
            stelle
            for stelle, _ in platzhalterblaetter(
                datei_abschnitt(pfad, v.abschnitt) or {}
            )
        }
        for stelle, _ in platzhalterblaetter(v.daten):
            if stelle not in erlaubt:
                befunde.append(
                    Befund(
                        "fehler",
                        v.abschnitt,
                        f"{wo}: {pfadtext(v.abschnitt, stelle)} enthält einen "
                        "Platzhalter ${…} — accounti speichert keine, an accounti "
                        "vorbei geschrieben",
                    )
                )
    for abschnitt, v in neueste.items():
        if not v.vollstaendig:
            befunde.append(
                Befund(
                    "warnung",
                    abschnitt,
                    f"Version {v.version} ist unvollständig, es fehlen: "
                    + ", ".join(v.fehlend or ["?"]),
                )
            )
    return befunde


def _befunde_antraege(s: Session) -> list[Befund]:
    """Anträge ohne Journaleintrag „beantragt“ (Fehler): roh eingefügt, an accounti
    vorbei — wie eine Version ohne Journaleintrag. Bestätigt wird so ein Antrag
    trotzdem, wenn er in sich stimmig ist (kein Journal-Bezug als Bedingung: wer so
    schreibt, fügt Version und Journal ebenso selbst an); sichtbar bleibt er hier,
    auch nach der Bestätigung (Gegenprüfung P4b, sicher-3)."""
    from accounti.db.repo_einstellungen import lade_antraege
    from accounti.einstellungen.dienst import VORGANG_BEANTRAGT
    from accounti.pruefung.journal import lade_journal

    beantragt = {
        e.objekt_id
        for e in lade_journal(s, vorgang=VORGANG_BEANTRAGT)
        if e.objekt_typ == "einstellungsantrag"
    }
    return [
        Befund(
            "fehler",
            a.kontrolle.partition(".")[0],
            f"Antrag {a.id} ohne Journaleintrag — an accounti vorbei angelegt",
        )
        for a in lade_antraege(s)
        if str(a.id) not in beantragt
    ]


def _befunde_gueltigkeit(
    s: Session, pfad: Path, arten: Mapping[str, Herkunft]
) -> list[Befund]:
    """Alle Lader auf dem wirksamen Stand (Prüfmodus) und die Querprüfungen: ein
    Fehler in einer Version ist ein Fehler, einer in der Datei oder im Standard eine
    Warnung (D16). Fehlende Pflichtfelder einer unvollständigen Version meldet
    ``_befunde_versionen``; Stellen mit Platzhalter der Datei sind nicht prüfbar. Die
    Querprüfungen kennen die eingerichteten Bankkonten wie beim Speichern (Prüfung
    P4b verhalten-4)."""
    namen = [n for n, i in ABSCHNITTE.items() if i.ziel != "datei"]
    with pruefmodus():
        lauf = _lauf(prueflader(), pfad, set(namen))
    platzhalter = _platzhalterstellen(pfad, set(namen))
    quer = querpruefungen(
        s,
        pfad,
        {
            a: lies_abschnitt(pfad, a)
            for a in sorted(
                {m.partition(".")[0] for m in KONTOFELDER}
                | {"zahlung", "belegkanaele", "aufgaben"}
            )
            if arten[a].art != "standard"
        },
    )
    befunde: list[Befund] = []
    gesehen: set[tuple[str, str]] = set()
    for f in [*(f for liste in lauf.values() for f in liste), *quer.fehler]:
        if (f.feld, f.text) in gesehen:
            continue
        gesehen.add((f.feld, f.text))
        abschnitt = _abschnitt_von(f.feld)
        h = arten.get(abschnitt)
        if any(f.feld == p or f.feld.startswith(f"{p}.") for p in platzhalter):
            befunde.append(
                Befund(
                    "hinweis", abschnitt, f"{f} — nicht prüfbar ohne Umgebungsvariable"
                )
            )
        elif h is not None and h.art == "datenbank":
            if f.art in info(abschnitt).unvollstaendig_erlaubt:
                continue  # steht unter „unvollständig“
            befunde.append(Befund("fehler", abschnitt, f"{f} (Version {h.version})"))
        elif h is None or h.art == "standard":  # nicht eingerichtet
            befunde.append(Befund("hinweis", abschnitt, f"{f} (nicht eingerichtet)"))
        else:
            befunde.append(Befund("warnung", abschnitt, f"{f} (Datei)"))
    for text in quer.hinweise:  # unpassender Standard (D16)
        befunde.append(Befund("warnung", _abschnitt_von(text), text))
    return befunde


def _befunde_datei(
    s: Session, pfad: Path, arten: Mapping[str, Herkunft]
) -> list[Befund]:
    """Unbekannte Abschnitte und Felder der Datei, Festlegung trotz Versionen,
    Abweichung von der Datenbank (D23), Kontenrahmen unter ``mandant`` (N1, A53)."""
    from accounti.db.repo_einstellungen import neueste_versionen

    befunde: list[Befund] = []
    datei = lies_datei(pfad)
    for name in datei:
        if name not in ABSCHNITTE:
            befunde.append(Befund("warnung", name, "unbekannter Abschnitt der Datei"))
    for name, i in ABSCHNITTE.items():
        roh = datei_abschnitt(pfad, name)
        if roh and i.ziel != "datei":
            for f in unbekannte_felder(name, roh):
                if f.feld not in UMZUG:  # eigener Befund unten (N1)
                    befunde.append(Befund("warnung", name, f"{f} (Datei)"))
    versionen = neueste_versionen(s)
    for name, h in arten.items():
        if h.art == "festgelegt" and versionen.get(name):
            befunde.append(
                Befund(
                    "hinweis",
                    name,
                    f"in der Datei festgelegt — die {versionen[name]} Version(en) der "
                    "Datenbank werden nicht verwendet",
                )
            )
        if h.art == "datenbank" and h.abweichend:
            weg = (
                f"übernehmen: accounti einstellungen uebernehmen --aus-datei {name} "
                "--grund …"
            )
            if h.datei_geaendert:
                befunde.append(
                    Befund(
                        "warnung",
                        name,
                        f"die Datei wurde nach Version {h.version} geändert und weicht "
                        f"ab — es gilt die Datenbank; {weg}",
                    )
                )
            else:
                befunde.append(
                    Befund(
                        "hinweis",
                        name,
                        f"die Datei weicht ab — es gilt Version {h.version} der "
                        f"Datenbank; {weg}",
                    )
                )
    mandant = lies_abschnitt(pfad, "mandant")
    if mandant.get("kontenrahmen") and not lies_abschnitt(pfad, "buchhaltung").get(
        "kontenrahmen"
    ):
        befunde.append(
            Befund(
                "warnung",
                "mandant",
                "kontenrahmen steht nur unter mandant — er gehört nach "
                "buchhaltung.kontenrahmen (beim Übernehmen zieht er dorthin)",
            )
        )
    return befunde


def _befunde_fachlich(
    pfad: Path, arten: Mapping[str, Herkunft], name_der_registry: str | None
) -> list[Befund]:
    """Zwei Steuernummern (A122), Name der Registry (D21), ``llm`` wirkt (D18)."""
    befunde: list[Befund] = []
    mandant = lies_abschnitt(pfad, "mandant")
    eigene, elster = (
        str(mandant.get("steuernummer") or "").strip(),
        str(lies_abschnitt(pfad, "elster").get("steuernummer") or "").strip(),
    )
    if eigene and elster and eigene != elster:
        befunde.append(
            Befund(
                "warnung",
                "elster",
                "mandant.steuernummer und elster.steuernummer sind verschieden "
                "gesetzt — ELSTER nimmt elster.steuernummer; gepflegt wird "
                "mandant.steuernummer",
            )
        )
    name = str(mandant.get("name") or "").strip()
    if name_der_registry and name and name != name_der_registry.strip():
        befunde.append(
            Befund(
                "hinweis",
                "mandant",
                "Name in der Registry (gesellschaften[].name) und mandant.name sind "
                "verschieden — die Oberfläche zeigt den der Registry",
            )
        )
    if arten["llm"].art in ("datei", "festgelegt"):
        try:
            with pruefmodus():
                wirksam = flach(serialisiere(aufloesen(HAUPTLADER["llm"])(pfad)))
        except KonfigurationError:
            wirksam = {}
        standard = standards().get("llm", {})
        roh = flach(datei_abschnitt(pfad, "llm") or {})
        anders = sorted(
            k
            for k, v in wirksam.items()
            if k in roh and k in standard and v != standard[k]
        )
        if anders:
            befunde.append(
                Befund(
                    "hinweis",
                    "llm",
                    ", ".join(f"llm.{k}" for k in anders)
                    + " aus der Datei wirkt seit Baustein 10c — vorher galt immer der "
                    "Standard",
                )
            )
    return befunde


def standards_geaendert(s: Session) -> dict[str, list[str]]:
    """D6, G-M4: Abschnitt → Felder, deren Standard anders ist als zuletzt
    festgehalten (ein Update) — nur, wenn die Datenbank Versionen hat."""
    from accounti.db.repo_einstellungen import neueste_versionen
    from accounti.einstellungen.dienst import festgehaltene_standards

    if not neueste_versionen(s):
        return {}
    bisher = festgehaltene_standards(s)
    geaendert = {}
    for abschnitt, neu in sorted(standards().items()):
        alt = bisher.get(abschnitt, {})
        felder = sorted(k for k in set(alt) | set(neu) if alt.get(k) != neu.get(k))
        if felder:
            geaendert[abschnitt] = felder
    return geaendert


def _befunde_standards(s: Session) -> list[Befund]:
    return [
        Befund(
            "warnung",
            abschnitt,
            f"Standards seit dem letzten Festhalten geändert ({', '.join(felder)}) "
            "— nach dem Update accounti db upgrade ausführen",
        )
        for abschnitt, felder in standards_geaendert(s).items()
    ]


def _befunde_geheimnisse(s: Session, kuerzel: str) -> list[Befund]:
    """D22: Geheimnisse, die sich mit dem jetzigen Schlüssel nicht öffnen lassen."""
    from accounti.bank.tresor import UMGEBUNG, TresorError, entschluessele
    from accounti.db.repo_einstellungen import lade_chiffrate

    schluessel = os.environ.get(UMGEBUNG)
    befunde = []
    for name, chiffrat in sorted(lade_chiffrate(s).items()):
        abschnitt = name.split(".", 1)[0]
        if not schluessel:
            befunde.append(
                Befund(
                    "warnung",
                    abschnitt,
                    f"Geheimnis {name} ist gesetzt, aber {UMGEBUNG} fehlt — es bleibt "
                    "verschlossen",
                )
            )
            continue
        try:
            entschluessele(chiffrat, schluessel, f"{kuerzel}:{name}")["wert"]
        except (TresorError, KeyError, ValueError):
            befunde.append(
                Befund(
                    "warnung",
                    abschnitt,
                    f"Geheimnis {name} lässt sich nicht entschlüsseln (anderer "
                    "Schlüssel oder andere Gesellschaft) — neu setzen: accounti "
                    f"einstellungen geheimnis setzen {name}",
                )
            )
    return befunde


def _geladener_schalter(pfad: Path) -> bool | None:
    """``elster.vier_augen`` im geladenen Stand (Version, Datei bzw. Umgebung) —
    ``None``, wenn der Abschnitt ungültig ist (das meldet die Gültigkeitsprüfung)."""
    try:
        with pruefmodus():
            return bool(aufloesen(HAUPTLADER["elster"])(pfad).vier_augen)
    except KonfigurationError:
        return None


NUR_AUS_DER_KONFIGURATION = (
    "elster.vier_augen kommt nur aus der Konfiguration — ohne Registry oder ohne "
    "eingerichtete Benutzer kann eine eigene --config ihn übergehen; festhalten mit "
    "accounti einstellungen setzen elster.vier_augen true --grund …"
)
NUR_AUS_DER_KONFIGURATION_FESTGELEGT = (
    " (dafür elster vorübergehend aus einstellungen.festgelegt nehmen)"
)
NUR_AUS_DER_KONFIGURATION_QUELLE = (
    " (dafür einstellungen.quelle: datei vorübergehend aus der Datei nehmen — das "
    "gibt alle Abschnitte frei)"
)
NUR_AUS_DER_KONFIGURATION_QUELLE_UND_FESTGELEGT = (
    " (dafür einstellungen.quelle: datei und elster in einstellungen.festgelegt "
    "vorübergehend aus der Datei nehmen — das gibt alle Abschnitte frei)"
)


def _befunde_schalter(pfad: Path, arten: Mapping[str, Herkunft]) -> list[Befund]:
    """Hinweis (Nachprüfung P4c, Einordnung b): Schaltet nur der geladene Stand
    ``elster.vier_augen`` ein und keine Datenbank-Version, gilt er nur für diese
    Konfiguration — ohne Registry oder ohne eingerichtete Benutzer wählt, wer
    ``uebermitteln`` aufruft, mit ``--config`` eine andere. Eine Version hält ihn
    fest (``wirksamer_schalter``). Ist die Datenbank nicht lesbar, gilt er ohnehin
    als an — kein Hinweis, kein Abbruch. Ohne Werte. Legt die Datei ``elster`` fest,
    nennt der Hinweis den Weg je Art der Festlegung (``setzen`` weist den Abschnitt
    sonst ab; Runde 3, r3-n3): ``festgelegt: [elster]``, ``quelle: datei`` oder
    beides."""
    from accounti.elster.freigabe import wirksamer_schalter

    if not _geladener_schalter(pfad) or wirksamer_schalter(False).an:
        return []
    text = NUR_AUS_DER_KONFIGURATION
    if arten["elster"].art == "festgelegt":  # setzen weist den Abschnitt sonst ab
        nur_datei, liste = festlegung(pfad)
        if not nur_datei:
            text += NUR_AUS_DER_KONFIGURATION_FESTGELEGT
        elif "elster" in liste:
            text += NUR_AUS_DER_KONFIGURATION_QUELLE_UND_FESTGELEGT
        else:
            text += NUR_AUS_DER_KONFIGURATION_QUELLE
    return [Befund("hinweis", "elster", text)]


def _befunde_empfehlung(
    pfad: Path, berechtigte: Callable[[Recht], int | None] | None
) -> list[Befund]:
    """Empfehlung „Vier-Augen für Steuermeldungen“ (A125): Haben mindestens zwei
    aktive Benutzer ``STEUER_FREIGEBEN`` und ist der Schalter aus — ein Hinweis.
    accounti schaltet nie selbst ein; ohne Zählung keine Empfehlung. Der Schalter wie
    für Freigabe und Abgabe (``wirksamer_schalter``; Nachprüfung P4c, Einordnung a):
    Legt die Datei ``elster`` mit ``vier_augen: false`` fest und schaltet ihn eine
    Datenbank-Version ein, ist er an."""
    from accounti.elster.freigabe import wirksamer_schalter
    from accounti.models.auth import Recht

    if berechtigte is None:
        return []
    anzahl = berechtigte(Recht.STEUER_FREIGEBEN)
    if anzahl is None or anzahl < 2:
        return []
    geladen = _geladener_schalter(pfad)
    if geladen is None or wirksamer_schalter(geladen).an:
        return []
    return [
        Befund(
            "hinweis",
            "elster",
            "Vier-Augen für Steuermeldungen einschalten? Mindestens zwei Benutzer "
            "dürfen Steuermeldungen freigeben — mit elster.vier_augen geben zwei "
            "Personen jede USt-VA und jeden Dauerfristantrag frei (accounti "
            "einstellungen setzen elster.vier_augen true --grund …)",
        )
    ]


_REIHENFOLGE = {"fehler": 0, "warnung": 1, "hinweis": 2}


def pruefe_alles(
    s: Session,
    pfad: str | Path,
    *,
    name_der_registry: str | None = None,
    kuerzel: str | None = None,
    berechtigte: Callable[[Recht], int | None] | None = None,
) -> list[Befund]:
    """Alle Befunde zu Datei, Datenbank und Standards (Plan Schritt 13), Fehler zuerst.
    ``name_der_registry``: der Name der Gesellschaft in der Registry (D21);
    ``kuerzel``: Bezug der Geheimnisse (ohne: der des Stands, D22);
    ``berechtigte``: aktive Benutzer je Recht (``None`` als Ergebnis: keine
    eingerichtet) — für die Empfehlung „Vier-Augen für Steuermeldungen“ (A125, P4c)."""
    pfad = Path(pfad)
    try:
        arten = {
            n: herkunft(pfad, n) for n, i in ABSCHNITTE.items() if i.ziel != "datei"
        }
    except KonfigurationError as fehler:
        # Ohne lesbare Datei (YAML, einstellungen.quelle/festgelegt) ist offen, was
        # gilt — nichts weiter prüfbar; der Fehler nennt die Ursache, auf die auch
        # serve bei „nicht prüfbar“ verweist (Prüfung P4b tests-doku-n1)
        return [Befund("fehler", "datei", str(fehler))]
    befunde = [
        *_befunde_versionen(s, pfad),
        *_befunde_antraege(s),
        *_befunde_gueltigkeit(s, pfad, arten),
        *_befunde_datei(s, pfad, arten),
        *_befunde_fachlich(pfad, arten, name_der_registry),
        *_befunde_standards(s),
        *_befunde_geheimnisse(s, kuerzel or aktuelles_kuerzel()),
        *_befunde_empfehlung(pfad, berechtigte),
        *_befunde_schalter(pfad, arten),
    ]
    return sorted(befunde, key=lambda b: _REIHENFOLGE[b.stufe])


# ---------------------------------------------------------------------------
# WERT der CLI (D17)
# ---------------------------------------------------------------------------


def _ist_text(typ: Any) -> bool:
    if typ is str:
        return True
    if get_origin(typ) is Annotated:
        return _ist_text(get_args(typ)[0])
    if get_origin(typ) in (Union, UnionType):
        teile = [a for a in get_args(typ) if a is not type(None)]
        return bool(teile) and all(_ist_text(a) for a in teile)
    return False


def _feldtyp(abschnitt: str, teile: list[str]) -> Any:
    """Typ des Modellfelds an ``teile`` (Datei-Schlüssel bzw. Feldname) — ``None``,
    wenn das Modell die Stelle nicht kennt."""
    m: type[BaseModel] | None = modell(abschnitt)
    typ: Any = None
    for teil in teile:
        if m is None:
            return None
        felder = _felder_von(m)
        if teil not in felder:
            return None
        typ = felder[teil]
        modelle = _modelle_in(typ)
        m = modelle[0] if modelle else None
    return typ


def wert_aus_text(ziel: str, text: str) -> Any:
    """Der ``WERT`` von ``einstellungen setzen ZIEL WERT`` (D17): Erwartet das Modell
    an dieser Stelle Text, gilt der Text wörtlich (``1200``, ``0880``, ``no`` bleiben
    Text); sonst der YAML-Skalar. Listen und Zuordnungen gehen nur als ganzer Abschnitt
    (``--datei``)."""
    abschnitt, _, rest = ziel.partition(".")
    if rest and _ist_text(_feldtyp(abschnitt, rest.split("."))):
        return text
    try:
        wert = parse_text(text)
    except KonfigurationError as fehler:
        raise Einstellungsfehler(ziel, f"kein YAML-Wert ({fehler})") from None
    if isinstance(wert, dict | list):
        raise Einstellungsfehler(
            ziel,
            "Listen und Zuordnungen nur als ganzer Abschnitt "
            "(setzen ABSCHNITT --datei TEIL.yaml)",
        )
    return wert


__all__ = [
    "HAUPTLADER",
    "OHNE_PRUEFUNG",
    "Befund",
    "Herkunft",
    "Pruefergebnis",
    "abweichend",
    "abweichungen",
    "aufloesen",
    "flach",
    "herkunft",
    "kanonisch",
    "modell",
    "pruefe_alles",
    "prueflader",
    "querpruefungen",
    "serialisiere",
    "standards",
    "standards_geaendert",
    "unbekannte_felder",
    "unter_alias",
    "validiere",
    "wert_aus_text",
]
