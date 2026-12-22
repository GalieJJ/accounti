"""Abschnittsleser der Einstellungen (Baustein 10c, Paket P4) — ohne Importe aus
Fachmodulen.

``lies_abschnitt(pfad, name)`` liefert den wirksamen Abschnitt als Zuordnung; die Lader
prüfen ihn wie bisher mit ihrem Modell. Vorrang (Spec E2, Plan D7):

1. Betriebsabschnitt (``server``, ``auth``, ``gesellschaften``, ``einstellungen``,
   ``database``) → Datei.
2. ``einstellungen.quelle: datei`` bzw. der Abschnitt in ``einstellungen.festgelegt`` →
   Datei.
3. Version im Schnappschuss (bzw. ``ueberlagert``) → ihre Daten. Betriebsfelder und
   Blätter mit ``${`` der Version entfallen; darüber kommen Betriebsfelder und
   Platzhalterblätter der Datei (Umgebung schlägt alles, feldweise). Listen von
   Zuordnungen werden über ``name`` zugeordnet.
4. Abschnitt der Datei — eine fehlende Datei ist ``{}`` (D25).
5. ``{}``: der Lader nimmt seine Standards.

Ein ``nur_db``-Abschnitt (``einrichtung``) liest nie die Datei.

**Stand** (``ContextVar``): Je CLI-Befehl bzw. Web-Anfrage einer (A54). Er heftet jede
Datei beim ersten Lesen an und hält einen Schnappschuss der Datenbank, genommen in einer
kurzen Lesetransaktion — in der CLI beim Binden (D3, N10), im Web beim ersten Lesen
eines Datenbank-Abschnitts (D4; die Bindung öffnet die Datenbank nicht, Prüfung
sicher-3). Ohne Stand (Unit-Tests, Werkzeuge) gilt nur die Datei. Im Web liest ein
ungebundener Stand keinen Datenbank-Abschnitt (``EinstellungsquelleFehlt``, D5), ebenso
nicht aus einer anderen Konfiguration als der der gebundenen Gesellschaft; in der CLI
gilt die Datenbank des Befehls auch für eine andere ``--config`` (E5), nur nicht für
die Konfiguration einer anderen Gesellschaft der Registry. Ist die Datenbank nicht
lesbar, scheitert das erste Lesen eines Datenbank-Abschnitts mit
``EinstellungenNichtLesbar`` statt still die Datei zu nehmen.

**Caches** je Prozess: geparste Dateien je Inhalts-Hash (M7), Versionen je
(Datenbank, Abschnitt, Zeilen-Hash) (G-N7) — beide unter einer Sperre (Threadpool).
"""

from __future__ import annotations

import copy
import enum
import hashlib
import json
import math
import os
import re
import threading
from collections import OrderedDict
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path, PurePath
from typing import TYPE_CHECKING, Any, Literal, Protocol

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from accounti.einstellungen.inventar import (
    ABSCHNITTE,
    BETRIEBSFELD_NAMEN,
    BETRIEBSFELDER,
    info,
)

if TYPE_CHECKING:
    from sqlalchemy import URL, Connection, Engine


class KonfigurationError(ValueError):
    """Die Konfiguration fehlt oder ist unvollständig."""


class EinstellungsquelleFehlt(RuntimeError):  # noqa: N818 — Name wie im Plan (D5)
    """Ein Datenbank-Abschnitt ohne passend gebundenen Stand gelesen (fail-closed)."""


class EinstellungenNichtLesbar(RuntimeError):  # noqa: N818 — Name wie im Plan
    """Die Datenbank der Einstellungen ließ sich nicht lesen (fail-closed)."""


# ---------------------------------------------------------------------------
# Normalform (D9)
# ---------------------------------------------------------------------------


def normalform(wert: Any) -> Any:
    """``wert`` in JSON-Typen: Datum als ISO-Text, ``Decimal`` als Text, Schlüssel als
    Text, Tupel als Listen. In dieser Form werden Versionen gespeichert, gehasht,
    verglichen und ins Journal geschrieben; ein Typ ohne Normalform ist ein
    ``TypeError``."""
    if isinstance(wert, enum.Enum):  # vor str: (str, Enum) als sein Wert
        return normalform(wert.value)
    if isinstance(wert, Mapping):
        return {str(k): normalform(v) for k, v in wert.items()}
    if isinstance(wert, list | tuple):
        return [normalform(v) for v in wert]
    if wert is None or isinstance(wert, bool | int | str):
        return wert
    if isinstance(wert, float):
        if not math.isfinite(wert):
            msg = f"Zahl {wert!r} hat keine Normalform"
            raise TypeError(msg)
        return wert
    if isinstance(wert, datetime | date):
        return wert.isoformat()
    if isinstance(wert, Decimal):
        return str(wert)
    if isinstance(wert, PurePath):
        return str(wert)
    if isinstance(wert, set | frozenset):
        return sorted(normalform(v) for v in wert)
    msg = f"{type(wert).__name__} hat keine Normalform"
    raise TypeError(msg)


def _json(wert: Any) -> str:
    return json.dumps(wert, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def abschnitt_hash(daten: Mapping[str, Any] | None) -> str | None:
    """Hash eines Abschnitts in Normalform (``datei_hash``, D9) — ``None`` ohne ihn."""
    if daten is None:
        return None
    return hashlib.sha256(_json(normalform(daten)).encode()).hexdigest()


# ---------------------------------------------------------------------------
# Text und Datei
# ---------------------------------------------------------------------------


TIEFE = 32  # Ebenen in einer Eingabe; die Einstellungen selbst brauchen keine zehn

_AUF = (
    yaml.BlockMappingStartToken,
    yaml.BlockSequenceStartToken,
    yaml.FlowMappingStartToken,
    yaml.FlowSequenceStartToken,
)
_ZU = (yaml.BlockEndToken, yaml.FlowMappingEndToken, yaml.FlowSequenceEndToken)


def parse_text(text: str, *, grenze: int = 64 * 1024) -> Any:
    """YAML aus einer Eingabe (``--datei``, ``WERT``, später die Experten-Ansicht):
    höchstens ``grenze`` Bytes und ``TIEFE`` Ebenen (64 KB erlaubten sonst Tausende,
    und PyYAML baut rekursiv: RecursionError statt Meldung), ohne Anker und Aliase
    (keine Vervielfachung beim Speichern als JSON); ein Fehler nennt Zeile und
    Spalte. Der Scanner arbeitet ohne Rekursion — er prüft vor dem Aufbau."""
    groesse = len(text.encode("utf-8"))
    if groesse > grenze:
        msg = f"zu groß ({groesse} Bytes, höchstens {grenze})"
        raise KonfigurationError(msg)
    tiefe = 0
    try:
        for token in yaml.scan(text, Loader=yaml.SafeLoader):
            stelle = token.start_mark
            ort = f"Zeile {stelle.line + 1}, Spalte {stelle.column + 1}"
            if isinstance(token, yaml.AnchorToken | yaml.AliasToken):
                msg = f"{ort}: Anker und Aliase (&, *) sind nicht erlaubt"
                raise KonfigurationError(msg)
            if isinstance(token, _AUF):
                tiefe += 1
                if tiefe > TIEFE:
                    msg = f"{ort}: zu tief verschachtelt (höchstens {TIEFE} Ebenen)"
                    raise KonfigurationError(msg)
            elif isinstance(token, _ZU):
                tiefe -= 1
        return yaml.safe_load(text)
    except yaml.YAMLError as fehler:
        wo, grund = _yaml_fehler(fehler)
        msg = f"{f'{wo}: ' if wo else ''}kein gültiges YAML ({grund})"
        raise KonfigurationError(msg) from fehler
    except RecursionError:  # Rückfall: die Ebenen oben zählen nicht jede Form
        msg = "zu tief verschachtelt"
        raise KonfigurationError(msg) from None


def _yaml_fehler(fehler: yaml.YAMLError) -> tuple[str | None, str]:
    """(„Zeile z, Spalte s“, Problem) — nie die Meldung von PyYAML selbst: Die zeigt
    einen Ausschnitt der Zeile, und dort kann ein Passwort stehen (Prüfung
    verhalten-5)."""
    stelle = getattr(fehler, "problem_mark", None)
    wo = f"Zeile {stelle.line + 1}, Spalte {stelle.column + 1}" if stelle else None
    problem = getattr(fehler, "problem", None) or type(fehler).__name__
    # auch das Problem zitiert Werte („the tag '!…'“, „undefined alias '…'“)
    return wo, re.sub(r"'[^']*'", "'…'", problem)


_GEPARST: OrderedDict[str, dict[str, Any]] = OrderedDict()
_GEPARST_GRENZE = 64  # Dateiinhalte je Prozess
_SPERRE = threading.Lock()


def _pfadschluessel(pfad: str | Path) -> str:
    return str(Path(pfad).expanduser().resolve())


def _lies_datei(pfad: Path) -> tuple[str | None, dict[str, Any]]:
    """(Inhalts-Hash, geparste Datei) — fehlt die Datei: ``(None, {})`` (D25). Die
    Datei wird jedes Mal gelesen (klein); gecacht ist nur das Parsen, Schlüssel ist der
    SHA-256 des Inhalts (M7)."""
    try:
        inhalt = pfad.read_bytes()
    except (FileNotFoundError, IsADirectoryError, NotADirectoryError):
        return None, {}
    except OSError as fehler:
        msg = f"{pfad}: nicht lesbar ({fehler.strerror or fehler})"
        raise KonfigurationError(msg) from fehler
    schluessel = hashlib.sha256(inhalt).hexdigest()
    with _SPERRE:
        if schluessel in _GEPARST:
            _GEPARST.move_to_end(schluessel)
            return schluessel, _GEPARST[schluessel]
    try:
        text = inhalt.decode("utf-8")
    except UnicodeDecodeError as fehler:
        raise KonfigurationError(f"{pfad}: keine UTF-8-Datei ({fehler})") from fehler
    try:
        daten: Any = yaml.safe_load(text) or {}
    except yaml.YAMLError as fehler:
        wo, grund = _yaml_fehler(fehler)
        msg = f"{pfad}: kein gültiges YAML ({f'{wo}: ' if wo else ''}{grund})"
        raise KonfigurationError(msg) from fehler
    geparst: dict[str, Any] = daten if isinstance(daten, dict) else {}
    with _SPERRE:
        _GEPARST[schluessel] = geparst
        while len(_GEPARST) > _GEPARST_GRENZE:
            _GEPARST.popitem(last=False)
    return schluessel, geparst


def _angeheftet(stand: Stand | None, pfad: Path) -> tuple[str | None, dict[str, Any]]:
    """(Inhalts-Hash, Datei), wie der Stand sie sieht (beim ersten Lesen angeheftet)."""
    if stand is None:
        return _lies_datei(pfad)
    schluessel = _pfadschluessel(pfad)
    if schluessel not in stand.dateien:
        stand.dateien[schluessel] = _lies_datei(pfad)
    return stand.dateien[schluessel]


def _datei(stand: Stand | None, pfad: Path) -> dict[str, Any]:
    """Die Datei, wie der Stand sie sieht. Nur lesen — nach außen geht immer eine
    Kopie."""
    return _angeheftet(stand, pfad)[1]


def lies_datei(pfad: str | Path) -> dict[str, Any]:
    """Die ganze Datei (Registry, Export) — eine Kopie; fehlt sie: ``{}``."""
    return copy.deepcopy(_datei(_STAND.get(), Path(pfad)))


def datei_vorhanden(pfad: str | Path) -> bool:
    """Gibt es die Datei (wie der Stand sie sieht)? Nur für den Wortlaut der Meldung
    ohne Quelle („fehlt — Vorlage kopieren“ statt „Abschnitt fehlt“, D25) — die Lader
    fragen nicht selbst nach der Datei."""
    return _angeheftet(_STAND.get(), Path(pfad))[0] is not None


def _abschnitt_der_datei(
    datei: Mapping[str, Any], pfad: Path, name: str
) -> dict[str, Any] | None:
    wert = datei.get(name)
    if wert is None:
        return None
    if not isinstance(wert, dict):
        msg = f"{pfad}: Abschnitt '{name}' muss eine Zuordnung sein"
        raise KonfigurationError(msg)
    return wert


_DATENBANK_ABSCHNITTE = frozenset(n for n, i in ABSCHNITTE.items() if i.ziel == "db")


class EinstellungsQuelle(BaseModel):
    """Datei-Abschnitt ``einstellungen`` (Spec E2): ``quelle: datei`` legt alle
    Abschnitte in der Datei fest, ``festgelegt`` nur die genannten."""

    model_config = ConfigDict(extra="forbid")

    quelle: Literal["datenbank", "datei"] = "datenbank"
    festgelegt: list[str] = Field(default_factory=list)

    @field_validator("festgelegt")
    @classmethod
    def _bekannt(cls, wert: list[str]) -> list[str]:
        unbekannt = sorted(n for n in wert if n not in _DATENBANK_ABSCHNITTE)
        if unbekannt:
            msg = (
                f"unbekannter Abschnitt {', '.join(unbekannt)} "
                f"(möglich: {', '.join(sorted(_DATENBANK_ABSCHNITTE))})"
            )
            raise ValueError(msg)
        return wert


def _festlegung(datei: Mapping[str, Any], pfad: Path) -> tuple[bool, frozenset[str]]:
    """(``einstellungen.quelle: datei``?, ``einstellungen.festgelegt``) der Datei."""
    abschnitt = _abschnitt_der_datei(datei, pfad, "einstellungen") or {}
    try:
        quelle = EinstellungsQuelle.model_validate(abschnitt)
    except ValidationError as fehler:
        teile = []
        for f in fehler.errors():
            feld = ".".join(str(x) for x in f["loc"][:1])
            wert = f" {f['input']!r}" if feld == "quelle" else ""
            grund = str(f["msg"]).removeprefix("Value error, ")
            teile.append(f"einstellungen.{feld}{wert}: {grund}")
        raise KonfigurationError(f"{pfad}: {'; '.join(teile)}") from fehler
    return quelle.quelle == "datei", frozenset(quelle.festgelegt)


# ---------------------------------------------------------------------------
# Datenbank: Quelle und Schnappschuss
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Zeile:
    """Die wirksame Version eines Abschnitts im Schnappschuss."""

    abschnitt: str
    version: int
    hash: str
    daten: dict[str, Any]
    erstellt_am: datetime | None
    person: str
    datei_hash: str | None


@dataclass(frozen=True)
class Schnappschuss:
    versionen: Mapping[str, Zeile] = field(default_factory=dict)
    chiffrate: Mapping[str, str] = field(default_factory=dict)
    fehler: str | None = None  # die Datenbank ließ sich nicht lesen


LEER = Schnappschuss()


class Quelle(Protocol):
    @property
    def schluessel(self) -> str: ...

    def schnappschuss(self, stichtag: datetime | None = None) -> Schnappschuss: ...


# Versionen je (Datenbank, Abschnitt, Zeilen-Hash) — eine unter derselben URL neu
# angelegte Datenbank hat andere Hashes (G-N7)
_ZEILEN: OrderedDict[tuple[str, str, str], Zeile] = OrderedDict()
_ZEILEN_GRENZE = 4096

_NEUESTE = (
    "SELECT e.abschnitt, e.version, e.hash FROM einstellungen e WHERE e.version = "
    "(SELECT max(v.version) FROM einstellungen v WHERE v.abschnitt = e.abschnitt{bis})"
)
_ZEILE = (
    "SELECT abschnitt, version, hash, daten, erstellt_am, person, datei_hash "
    "FROM einstellungen WHERE hash = :hash"
)


def _sqlite_datei(url: str) -> Path | None:
    """Die Datei einer SQLite-URL (``None`` für andere Datenbanken, ``:memory:`` und
    eine ungültige URL — auch mit ungültigem Port, dann ``ValueError``)."""
    from sqlalchemy.engine import make_url
    from sqlalchemy.exc import ArgumentError

    try:
        adresse = make_url(url)
    except (ArgumentError, ValueError):
        return None
    if adresse.get_backend_name() != "sqlite":
        return None
    datenbank = adresse.database or ""
    if datenbank in ("", ":memory:") or datenbank.startswith("file:"):
        return None
    return Path(datenbank)


def _url_schluessel(url: str) -> str:
    from sqlalchemy.engine import make_url
    from sqlalchemy.exc import ArgumentError

    datei = _sqlite_datei(url)
    if datei is not None:
        return f"sqlite:{_pfadschluessel(datei)}"
    try:
        return make_url(url).render_as_string(hide_password=True)
    except (ArgumentError, ValueError):  # der Schnappschuss meldet den Fehler
        return "ungueltig:" + hashlib.sha256(url.encode()).hexdigest()


def datenbank_schluessel(url: str) -> str:
    """Schlüssel einer Datenbank wie ``Quelle.schluessel`` (gleiche Datei, gleicher
    Server) — ohne Passwort."""
    return _url_schluessel(url)


def _fehlertext(fehler: BaseException) -> str:
    ursache = getattr(fehler, "orig", None) or fehler
    zeile = (str(ursache).strip().splitlines() or [""])[0]
    return f"{type(ursache).__name__}: {zeile}"[:300]


def pg_nur_lesend(adresse: URL, anweisung_ms: int) -> str:
    """``options`` einer PostgreSQL-Verbindung der Zähler: jede Anweisung höchstens
    ``anweisung_ms``, nur lesend — hinter den ``options`` der Adresse, die
    ``connect_args`` sonst ersetzte (z. B. ``search_path``)."""
    eigene = adresse.query.get("options", ())
    teile = [eigene] if isinstance(eigene, str) else list(eigene)
    teile += [
        f"-c statement_timeout={anweisung_ms}",
        "-c default_transaction_read_only=on",
    ]
    return " ".join(teile)


class DatenbankQuelle:
    """Einstellungen aus einer Datenbank — über eine URL oder eine vorhandene Engine.

    Über die URL eine eigene Engine je Schnappschuss, ohne Pool (CLI); mit
    ``behalten`` eine Engine für alle Schnappschüsse, angelegt beim ersten (Web,
    ``Dienste.quelle``: ohne ``init_db``, ohne Sperre über einem Verbindungsaufbau;
    ``schliesse`` gibt sie frei). ``wartezeit``: Sekunden für eine gesperrte
    SQLite-Datei bzw. den Verbindungsaufbau zu PostgreSQL (ohne: 30 s für SQLite).
    ``anweisungsfrist``: unter PostgreSQL höchstens so viele Sekunden je Anweisung, nur
    lesend — für die Zähler (P2 D14, SI-7), sonst wartete eine Sperre unbegrenzt.
    Legt keine SQLite-Datei an; ohne Tabelle ``einstellungen`` (Schema vor P4) ist sie
    leer; ist die Datenbank nicht lesbar, steht der Fehler im Schnappschuss."""

    def __init__(
        self,
        url: str | None = None,
        *,
        engine: Engine | None = None,
        wartezeit: float | None = None,
        anweisungsfrist: float | None = None,
        behalten: bool = False,
    ) -> None:
        if (url is None) == (engine is None):
            msg = "DatenbankQuelle braucht genau eines: url oder engine"
            raise ValueError(msg)
        self._url = url
        self._engine = engine
        self._wartezeit = wartezeit
        self._anweisungsfrist = anweisungsfrist
        self._behalten = behalten
        self._eigene: Engine | None = None
        self._sperre = threading.Lock()
        if engine is not None:
            url = engine.url.render_as_string(hide_password=False)
        assert url is not None
        self._schluessel = _url_schluessel(url)

    @property
    def schluessel(self) -> str:
        return self._schluessel

    def __repr__(self) -> str:
        return f"DatenbankQuelle({self._schluessel})"

    def schnappschuss(self, stichtag: datetime | None = None) -> Schnappschuss:
        from sqlalchemy.exc import SQLAlchemyError

        try:
            if self._engine is not None:
                with self._engine.connect() as verbindung:
                    return self._lies(verbindung, stichtag)
            assert self._url is not None
            datei = _sqlite_datei(self._url)
            if datei is not None and not datei.exists():
                if not datei.parent.is_dir():  # z. B. Volume nicht eingehängt
                    return Schnappschuss(fehler=f"Verzeichnis fehlt: {datei.parent}")
                return LEER  # noch keine Versionen; keine neue Datei anlegen
            engine = self._engine_der_url(self._url)
            try:
                with engine.connect() as verbindung:
                    return self._lies(verbindung, stichtag)
            finally:
                if not self._behalten:
                    engine.dispose()
        except (SQLAlchemyError, ImportError, OSError, ValueError) as fehler:
            # ValueError: ungültige URL (Port) — wie eine nicht lesbare Datenbank
            return Schnappschuss(fehler=_fehlertext(fehler))

    def schliesse(self) -> None:
        """Die behaltene Engine freigeben (``Dienste.schliesse``)."""
        with self._sperre:
            engine, self._eigene = self._eigene, None
        if engine is not None:
            engine.dispose()

    def _engine_der_url(self, url: str) -> Engine:
        if not self._behalten:
            return self._neue_engine(url, pool=False)
        with self._sperre:  # create_engine verbindet noch nicht
            if self._eigene is None:
                self._eigene = self._neue_engine(url, pool=True)
            return self._eigene

    def _neue_engine(self, url: str, *, pool: bool) -> Engine:
        """SQLite immer ohne Pool (keine offenen Dateien zwischen zwei Schnappschüssen),
        sonst mit ``pool`` ein Pool, der tote Verbindungen vor dem Gebrauch erkennt."""
        from sqlalchemy import create_engine
        from sqlalchemy.engine import make_url
        from sqlalchemy.pool import NullPool

        adresse = make_url(url)
        wartezeit, frist = self._wartezeit, self._anweisungsfrist
        verbinden: dict[str, Any] = {}
        zusatz: dict[str, Any] = {"poolclass": NullPool}
        if adresse.get_backend_name() == "sqlite":
            verbinden["timeout"] = 30 if wartezeit is None else wartezeit
        else:
            if adresse.get_driver_name() in ("psycopg", "psycopg2"):
                if wartezeit is not None:
                    verbinden["connect_timeout"] = max(1, math.ceil(wartezeit))
                if frist is not None:
                    verbinden["options"] = pg_nur_lesend(adresse, int(frist * 1000))
            if pool:
                zusatz = {"pool_pre_ping": True}
        return create_engine(
            adresse, hide_parameters=True, connect_args=verbinden, **zusatz
        )

    def _lies(self, verbindung: Connection, stichtag: datetime | None) -> Schnappschuss:
        """Eine kurze Lesetransaktion: neueste Version je Abschnitt (bis ``stichtag``),
        Zeilen nur, wo der Prozess-Cache den Hash nicht kennt, dazu die Chiffrate."""
        from sqlalchemy import DateTime, bindparam, inspect, text

        pruefer = inspect(verbindung)
        versionen: dict[str, Zeile] = {}
        if pruefer.has_table("einstellungen"):
            if stichtag is None:
                abfrage = text(_NEUESTE.format(bis=""))
            else:
                abfrage = text(
                    _NEUESTE.format(bis=" AND v.erstellt_am <= :bis")
                ).bindparams(bindparam("bis", stichtag, type_=DateTime))
            for abschnitt, _, zeilen_hash in verbindung.execute(abfrage):
                schluessel = (self._schluessel, abschnitt, zeilen_hash)
                with _SPERRE:
                    zeile = _ZEILEN.get(schluessel)
                if zeile is None:
                    roh = (
                        verbindung.execute(
                            text(_ZEILE).columns(erstellt_am=DateTime),
                            {"hash": zeilen_hash},
                        )
                        .mappings()
                        .one()
                    )
                    zeile = Zeile(
                        abschnitt=roh["abschnitt"],
                        version=int(roh["version"]),
                        hash=roh["hash"],
                        daten=json.loads(roh["daten"]),
                        erstellt_am=roh["erstellt_am"],
                        person=roh["person"],
                        datei_hash=roh["datei_hash"],
                    )
                    with _SPERRE:
                        _ZEILEN[schluessel] = zeile
                        while len(_ZEILEN) > _ZEILEN_GRENZE:
                            _ZEILEN.popitem(last=False)
                versionen[abschnitt] = zeile
        chiffrate: dict[str, str] = {}
        if pruefer.has_table("geheimnisse"):
            for name, chiffrat in verbindung.execute(
                text("SELECT name, chiffrat FROM geheimnisse")
            ):
                chiffrate[name] = chiffrat
        return Schnappschuss(versionen=versionen, chiffrate=chiffrate)


# ---------------------------------------------------------------------------
# Stand
# ---------------------------------------------------------------------------


@dataclass(eq=False)
class Stand:
    """Was ein CLI-Befehl bzw. eine Web-Anfrage liest — veränderlich, damit eine
    Bindung im Threadpool (kopierter Kontext) auch den Endpunkt erreicht (D4).

    ``ersatz``: Quelle für einen Befehl, der bis zum ersten Lesen nicht gebunden ist
    (CLI: Standarddatenbank, D3). ``fremde_pfade``: Konfigurationen anderer
    Gesellschaften der Registry (CLI, D5)."""

    web: bool = False
    stichtag: datetime | None = None
    ersatz: Callable[[], Quelle] | None = None
    fremde_pfade: frozenset[str] = frozenset()
    quelle: Quelle | None = None
    konfiguration: str | None = None  # aufgelöster Pfad der gebundenen Gesellschaft
    streng: bool = False
    kuerzel: str | None = None
    dateien: dict[str, tuple[str | None, dict[str, Any]]] = field(default_factory=dict)
    ueberlagerung: dict[str, dict[str, Any]] = field(default_factory=dict)
    _schnappschuss: Schnappschuss | None = None
    _basis: Stand | None = None
    _sperre: threading.Lock = field(default_factory=threading.Lock, repr=False)

    @property
    def gebunden(self) -> bool:
        return self._wurzel().quelle is not None

    @property
    def quellschluessel(self) -> str | None:
        """Schlüssel der gebundenen Datenbank (``None`` ungebunden)."""
        quelle = self._wurzel().quelle
        return quelle.schluessel if quelle is not None else None

    def _wurzel(self) -> Stand:
        return self._basis._wurzel() if self._basis is not None else self

    def binde(
        self,
        quelle: Quelle,
        konfiguration: str | Path | None = None,
        *,
        streng: bool = False,
        kuerzel: str | None = None,
        sofort: bool = True,
    ) -> None:
        """An ``quelle`` binden und **sofort** den Schnappschuss nehmen (D3) — vor dem
        Rumpf des Befehls, also vor seiner eigenen Schreibsperre; dieselbe Quelle noch
        einmal ändert nichts (ein Stand je Befehl). Ohne ``sofort`` (Web, D4) entsteht
        der Schnappschuss beim ersten Lesen eines Datenbank-Abschnitts: Die Bindung
        jeder angemeldeten Anfrage öffnet die Datenbank nicht — eine nicht erreichbare
        hält ``/gesellschaft``, Wechsel und Abmelden nicht auf (Prüfung sicher-3)."""
        ziel = self._wurzel()
        pfad = _pfadschluessel(konfiguration) if konfiguration is not None else None
        if (
            ziel.quelle is not None
            and ziel.quelle.schluessel == quelle.schluessel
            and (pfad is None or pfad == ziel.konfiguration)
        ):
            return
        ziel.quelle = quelle
        ziel.konfiguration = pfad
        ziel.streng = streng
        ziel.kuerzel = kuerzel
        ziel._schnappschuss = quelle.schnappschuss(ziel.stichtag) if sofort else None

    def schnappschuss(self) -> Schnappschuss:
        ziel = self._wurzel()
        if ziel._schnappschuss is None and ziel.quelle is not None:
            # gebunden ohne sofort (Web): einmal je Stand, beim ersten Lesen
            with ziel._sperre:
                if ziel._schnappschuss is None:
                    ziel._schnappschuss = ziel.quelle.schnappschuss(ziel.stichtag)
        if ziel._schnappschuss is None:
            if ziel.ersatz is not None:
                ziel.binde(ziel.ersatz(), kuerzel=ziel.kuerzel)
            elif ziel.web:
                msg = "Die Anfrage ist an keine Gesellschaft gebunden"
                raise EinstellungsquelleFehlt(msg)
            else:
                return LEER  # Werkzeug ohne Quelle: nur die Datei
        assert ziel._schnappschuss is not None
        if ziel._schnappschuss.fehler is not None:
            msg = (
                "Die Einstellungen in der Datenbank ließen sich nicht lesen "
                f"({ziel._schnappschuss.fehler}) — es gilt nicht still die Datei"
            )
            raise EinstellungenNichtLesbar(msg)
        return ziel._schnappschuss

    def pruefe_pfad(self, pfad: Path, name: str) -> None:
        """Gehört ``pfad`` zum gebundenen Stand? Sonst ``EinstellungsquelleFehlt``."""
        ziel = self._wurzel()
        schluessel = _pfadschluessel(pfad)
        if ziel.konfiguration is not None and schluessel == ziel.konfiguration:
            return
        if ziel.streng:
            msg = (
                f"Einstellungen '{name}' aus einer Konfiguration, die nicht zur "
                "gebundenen Gesellschaft gehört"
            )
            raise EinstellungsquelleFehlt(msg)
        if schluessel in ziel.fremde_pfade:
            # CLI: --config einer anderen Gesellschaft als der gewählten (-g)
            wem = f" — nicht der Gesellschaft {ziel.kuerzel}" if ziel.kuerzel else ""
            msg = (
                f"Einstellungen '{name}' aus der Konfiguration einer anderen "
                f"Gesellschaft{wem} (--config und --gesellschaft passend wählen)"
            )
            raise EinstellungsquelleFehlt(msg)

    def abgeleitet(self, ueberlagerung: dict[str, dict[str, Any]]) -> Stand:
        """Derselbe Stand mit Abschnitten, die als Versionen wirken (ueberlagert)."""
        return replace(
            self, ueberlagerung={**self.ueberlagerung, **ueberlagerung}, _basis=self
        )


_STAND: ContextVar[Stand | None] = ContextVar(
    "accounti_einstellungsstand", default=None
)
_PRUEFMODUS: ContextVar[bool] = ContextVar("accounti_pruefmodus", default=False)


def aktueller_stand() -> Stand | None:
    return _STAND.get()


def setze_stand(stand: Stand | None) -> Any:
    """Für Middleware und Callback: Token zum Zurücksetzen (``ruecksetzen``)."""
    return _STAND.set(stand)


def ruecksetzen(token: Any) -> None:
    _STAND.reset(token)


@contextmanager
def neuer_stand(
    *,
    web: bool = False,
    ersatz: Callable[[], Quelle] | None = None,
    fremde_pfade: frozenset[str] = frozenset(),
) -> Iterator[Stand]:
    """Ein neuer, ungebundener Stand für den Block (CLI-Befehl, Web-Anfrage)."""
    stand = Stand(web=web, ersatz=ersatz, fremde_pfade=fremde_pfade)
    token = _STAND.set(stand)
    try:
        yield stand
    finally:
        _STAND.reset(token)


@contextmanager
def mit_quelle(
    quelle: Quelle | None,
    konfiguration: str | Path | None = None,
    stichtag: datetime | None = None,
) -> Iterator[Stand]:
    """Ein eigener Stand für den Block, an ``quelle`` gebunden (``None``: nur die
    Datei) — für Lesen über Gesellschaften hinweg und zum Stichtag. Mit
    ``konfiguration`` gilt er nur für diese Datei (streng)."""
    stand = Stand(stichtag=stichtag)
    if quelle is not None:
        stand.binde(quelle, konfiguration, streng=konfiguration is not None)
    token = _STAND.set(stand)
    try:
        yield stand
    finally:
        _STAND.reset(token)


@contextmanager
def zum_stichtag(quelle: Quelle, stichtag: datetime) -> Iterator[Stand]:
    """Ein eigener Stand für den Block: ``quelle`` mit den Versionen bis ``stichtag``
    (Verfahrensdokumentation, A51, N2) — mit den Grenzen des umgebenden Stands
    (Konfiguration der gebundenen Gesellschaft, fremde Konfigurationen, Kürzel, schon
    angeheftete Dateien), damit der Stichtag keinen Schutz des Befehls aufhebt (D5)."""
    basis = _STAND.get()
    wurzel = basis._wurzel() if basis is not None else None
    stand = Stand(stichtag=stichtag)
    if wurzel is not None:
        stand.web = wurzel.web
        stand.fremde_pfade = wurzel.fremde_pfade
        stand.dateien = wurzel.dateien
    stand.binde(
        quelle,
        wurzel.konfiguration if wurzel is not None else None,
        streng=wurzel.streng if wurzel is not None else False,
        kuerzel=wurzel.kuerzel if wurzel is not None else None,
    )
    token = _STAND.set(stand)
    try:
        yield stand
    finally:
        _STAND.reset(token)


@contextmanager
def ueberlagert(abschnitte: Mapping[str, Mapping[str, Any]]) -> Iterator[None]:
    """Im Block wirken ``abschnitte`` wie Versionen (mit Betriebs- und
    Platzhalterfeldern der Datei darüber) — für die Validierung über die Lader."""
    basis = _STAND.get() or Stand()
    neu = basis.abgeleitet({k: copy.deepcopy(dict(v)) for k, v in abschnitte.items()})
    token = _STAND.set(neu)
    try:
        yield
    finally:
        _STAND.reset(token)


class _FesteQuelle:
    """Eine Quelle mit einem schon gelesenen Schnappschuss (``mit_schnappschuss``)."""

    def __init__(self, schluessel: str, schnappschuss: Schnappschuss) -> None:
        self._schluessel = schluessel
        self._schnappschuss = schnappschuss

    @property
    def schluessel(self) -> str:
        return self._schluessel

    def schnappschuss(self, stichtag: datetime | None = None) -> Schnappschuss:
        return self._schnappschuss


@contextmanager
def mit_schnappschuss(
    schnappschuss: Schnappschuss, schluessel: str = "fest"
) -> Iterator[Stand]:
    """Im Block gilt ``schnappschuss`` statt des Schnappschusses des Stands — für das
    Schreiben (P4b): Der Dienst liest die Versionen in seiner Transaktion unter der
    Schreibsperre und prüft gegen genau diesen Stand, ohne zweite Verbindung (D3 b).
    Dateien, Bindung an die Konfiguration und Ausnahmen (D5) bleiben die des Stands."""
    basis = _STAND.get()
    stand = Stand(
        web=basis.web if basis else False,
        fremde_pfade=basis._wurzel().fremde_pfade if basis else frozenset(),
        dateien=basis._wurzel().dateien if basis else {},
    )
    wurzel = basis._wurzel() if basis else None
    stand.quelle = _FesteQuelle(schluessel, schnappschuss)
    stand._schnappschuss = schnappschuss
    if wurzel is not None:
        stand.konfiguration = wurzel.konfiguration
        stand.streng = wurzel.streng
        stand.kuerzel = wurzel.kuerzel
    token = _STAND.set(stand)
    try:
        yield stand
    finally:
        _STAND.reset(token)


@contextmanager
def pruefmodus() -> Iterator[None]:
    """Im Block bleibt ein fehlender ``${VAR}`` als Text stehen (D16)."""
    token = _PRUEFMODUS.set(True)
    try:
        yield
    finally:
        _PRUEFMODUS.reset(token)


def im_pruefmodus() -> bool:
    return _PRUEFMODUS.get()


class _HatQuelle(Protocol):
    def quelle(self, kuerzel: str) -> Quelle: ...


class _Gesellschaft(Protocol):
    @property
    def kuerzel(self) -> str: ...

    @property
    def konfiguration(self) -> str: ...


def binde_gesellschaft(stand: Stand, dienste: _HatQuelle, g: _Gesellschaft) -> None:
    """Web: den Stand der Anfrage an die Gesellschaft binden (streng, D4, D5) — ohne
    die Datenbank zu öffnen; der Schnappschuss entsteht beim ersten Lesen eines
    Datenbank-Abschnitts, ein Fehler dabei steht in ihm (fail-closed beim Lesen)."""
    stand.binde(
        dienste.quelle(g.kuerzel),
        g.konfiguration,
        streng=True,
        kuerzel=g.kuerzel,
        sofort=False,
    )


# ---------------------------------------------------------------------------
# Wirksamer Abschnitt
# ---------------------------------------------------------------------------

Segment = str | tuple[str, str]  # Schlüssel bzw. ("name", Wert) in einer Liste
Pfad = tuple[Segment, ...]


def _benannt(liste: list[Any]) -> bool:
    return bool(liste) and all(
        isinstance(e, dict) and isinstance(e.get("name"), str) for e in liste
    )


def _hat_platzhalter(wert: Any) -> bool:
    if isinstance(wert, str):
        return "${" in wert
    if isinstance(wert, dict):
        return any(_hat_platzhalter(k) or _hat_platzhalter(v) for k, v in wert.items())
    if isinstance(wert, list):
        return any(_hat_platzhalter(v) for v in wert)
    return False


def _platzhalterblaetter(knoten: Any, pfad: Pfad = ()) -> Iterator[tuple[Pfad, Any]]:
    """Blätter mit ``${`` (auch ein Schlüssel mit ``${`` samt Wert); Listen von
    Zuordnungen über ``name``, andere Listen als ein Blatt."""
    if isinstance(knoten, dict):
        for schluessel, wert in knoten.items():
            if _hat_platzhalter(schluessel):
                yield (*pfad, str(schluessel)), wert
            else:
                yield from _platzhalterblaetter(wert, (*pfad, str(schluessel)))
    elif isinstance(knoten, list) and _benannt(knoten):
        for element in knoten:
            yield from _platzhalterblaetter(element, (*pfad, ("name", element["name"])))
    elif _hat_platzhalter(knoten):
        yield pfad, knoten


def _ohne_platzhalter(knoten: Any) -> Any:
    """``knoten`` ohne jedes Blatt mit ``${`` (D7: nie aus der Datenbank)."""
    if isinstance(knoten, list) and _benannt(knoten):
        return [_ohne_platzhalter(e) for e in knoten]
    if not isinstance(knoten, dict):
        return knoten
    neu: dict[str, Any] = {}
    for schluessel, wert in knoten.items():
        if _hat_platzhalter(schluessel):
            continue
        if isinstance(wert, dict) or (isinstance(wert, list) and _benannt(wert)):
            neu[schluessel] = _ohne_platzhalter(wert)
        elif not _hat_platzhalter(wert):
            neu[schluessel] = wert
    return neu


def _muster(abschnitt: str) -> list[tuple[str, ...]]:
    """Betriebsfelder des Abschnitts als Segmente (``[]`` für Listenelemente) — auch
    unter dem Feldnamen, wo das Modell ihn neben dem Alias annimmt
    (``BETRIEBSFELD_NAMEN``, Prüfung sicher-2)."""
    muster = []
    for eintrag in sorted(BETRIEBSFELDER | set(BETRIEBSFELD_NAMEN.values())):
        kopf, _, rest = eintrag.partition(".")
        if kopf != abschnitt:
            continue
        segmente: list[str] = []
        for teil in rest.split("."):
            if teil.endswith("[]"):
                segmente += [teil[:-2], "[]"]
            else:
                segmente.append(teil)
        muster.append(tuple(segmente))
    return muster


def _betriebsblaetter(
    knoten: Any, muster: tuple[str, ...], pfad: Pfad = ()
) -> Iterator[tuple[Pfad, Any]]:
    """Konkrete Pfade und Werte zu einem Betriebsfeld-Muster in ``knoten``."""
    if not muster:
        yield pfad, knoten
        return
    kopf, rest = muster[0], muster[1:]
    if kopf == "[]":
        if isinstance(knoten, list):
            for element in knoten:
                if isinstance(element, dict) and isinstance(element.get("name"), str):
                    weiter = (*pfad, ("name", element["name"]))
                    yield from _betriebsblaetter(element, rest, weiter)
        return
    if isinstance(knoten, dict) and kopf in knoten:
        yield from _betriebsblaetter(knoten[kopf], rest, (*pfad, kopf))


def _ohne_betrieb(knoten: Any, muster: tuple[str, ...]) -> None:
    """Das Betriebsfeld-Muster aus ``knoten`` entfernen (an Ort und Stelle)."""
    kopf, rest = muster[0], muster[1:]
    if kopf == "[]":
        if isinstance(knoten, list):
            for element in knoten:
                if isinstance(element, dict) and rest:
                    _ohne_betrieb(element, rest)
        return
    if not isinstance(knoten, dict) or kopf not in knoten:
        return
    if not rest:
        del knoten[kopf]
    else:
        _ohne_betrieb(knoten[kopf], rest)


def _setze(knoten: dict[str, Any], pfad: Pfad, wert: Any) -> None:
    """``wert`` an ``pfad`` setzen; Zwischenstufen entstehen als Zuordnung, ein
    Listenelement nur, wenn es den ``name`` schon gibt."""
    aktuell: Any = knoten
    for i, segment in enumerate(pfad):
        letztes = i == len(pfad) - 1
        if isinstance(segment, tuple):
            if not isinstance(aktuell, list):
                return
            treffer = [
                e
                for e in aktuell
                if isinstance(e, dict) and e.get("name") == segment[1]
            ]
            if not treffer:
                return
            if letztes:  # pragma: no cover — ein Blatt ist nie ein ganzes Element
                return
            aktuell = treffer[0]
            continue
        if not isinstance(aktuell, dict):
            return
        if letztes:
            aktuell[segment] = copy.deepcopy(wert)
            return
        naechster = pfad[i + 1]
        if segment not in aktuell or not isinstance(
            aktuell[segment], list if isinstance(naechster, tuple) else dict
        ):
            if isinstance(naechster, tuple):
                return
            aktuell[segment] = {}
        aktuell = aktuell[segment]


def _mit_datei(
    version: Mapping[str, Any], datei: Mapping[str, Any], abschnitt: str
) -> dict[str, Any]:
    """Die Daten einer Version mit den Werten, die immer aus der Datei kommen (D7):
    ohne ``${`` und ohne Betriebsfelder der Version, darüber Betriebsfelder und
    Platzhalterblätter der Datei."""
    daten: dict[str, Any] = _ohne_platzhalter(copy.deepcopy(dict(version)))
    muster = _muster(abschnitt)
    for m in muster:
        _ohne_betrieb(daten, m)
    for m in muster:
        for pfad, wert in _betriebsblaetter(datei, m):
            _setze(daten, pfad, wert)
    for pfad, wert in _platzhalterblaetter(datei):
        _setze(daten, pfad, wert)
    return daten


Art = Literal["datenbank", "datei", "standard", "festgelegt", "betrieb"]


@dataclass(frozen=True)
class HerkunftRoh:
    """Woher ein Abschnitt kommt (D23; ``abweichend`` bestimmt ``pruefung.herkunft``).

    ``datei_hash``: Hash des Datei-Abschnitts jetzt; ``version_datei_hash``: der beim
    Schreiben der Version (beides ``None`` ohne Abschnitt in der Datei)."""

    art: Art
    version: int | None = None
    erstellt_am: datetime | None = None
    person: str | None = None
    datei_hash: str | None = None
    version_datei_hash: str | None = None


def _ueberlagerte_zeile(stand: Stand, name: str) -> Zeile | None:
    daten = stand.ueberlagerung.get(name)
    if daten is None:
        return None
    return Zeile(name, 0, "", daten, None, "", None)


def _wirksam(
    pfad: str | Path, name: str
) -> tuple[dict[str, Any], Art, Zeile | None, dict[str, Any] | None]:
    """(wirksame Daten — nur lesen, Art, Version, Abschnitt der Datei)."""
    pfad = Path(pfad)
    stand = _STAND.get()
    abschnitt = info(name)
    datei = _datei(stand, pfad)
    eigen = _abschnitt_der_datei(datei, pfad, name)
    if abschnitt.ziel == "datei":
        return eigen or {}, "betrieb", None, eigen
    if stand is not None:
        stand.pruefe_pfad(pfad, name)
        if not stand.gebunden and stand.web and name not in stand.ueberlagerung:
            stand.schnappschuss()  # ungebunden im Web: EinstellungsquelleFehlt
    if abschnitt.ziel == "db":
        nur_datei, festgelegt = _festlegung(datei, pfad)
        if nur_datei or name in festgelegt:
            return eigen or {}, "festgelegt", None, eigen
    zeile = None
    if stand is not None:
        zeile = _ueberlagerte_zeile(stand, name) or stand.schnappschuss().versionen.get(
            name
        )
    if zeile is not None:
        return _mit_datei(zeile.daten, eigen or {}, name), "datenbank", zeile, eigen
    if abschnitt.ziel == "nur_db" or eigen is None:
        return {}, "standard", None, eigen
    return eigen, "datei", None, eigen


def lies_abschnitt(pfad: str | Path, name: str) -> dict[str, Any]:
    """Der wirksame Abschnitt (eine Kopie): ohne Geheimnisse der Datenbank, ohne
    ``${…}`` aus der Datenbank; eine fehlende Datei ist ``{}`` (D25)."""
    return copy.deepcopy(_wirksam(pfad, name)[0])


def datenbank_version(name: str) -> dict[str, Any] | None:
    """Daten der jüngsten Version von ``name`` im Schnappschuss des Stands (eine
    Kopie) — auch wenn eine Datei den Abschnitt festlegt (``einstellungen.quelle:
    datei``, ``festgelegt``); ``None`` ohne Stand bzw. ohne Version. Für Kontrollen, die
    eine Konfiguration nur verschärfen darf (``elster.vier_augen``, Prüfung P4c
    sicher-1). Ist die Datenbank nicht lesbar: ``EinstellungenNichtLesbar``."""
    stand = _STAND.get()
    if stand is None:
        return None
    zeile = stand.schnappschuss().versionen.get(name)
    return copy.deepcopy(zeile.daten) if zeile is not None else None


def quelle_vorhanden(pfad: str | Path, name: str) -> bool:
    """Gibt es den Abschnitt in der Datei oder als Version bzw. Überlagerung? Sonst
    melden Lader wie bisher „Vorlage kopieren“ (D25)."""
    _, art, _, eigen = _wirksam(pfad, name)
    return art == "datenbank" or eigen is not None


def herkunft_roh(pfad: str | Path, name: str) -> HerkunftRoh:
    _, art, zeile, eigen = _wirksam(pfad, name)
    datei_hash = abschnitt_hash(eigen)
    if zeile is None:
        return HerkunftRoh(art, datei_hash=datei_hash)
    return HerkunftRoh(
        art,
        version=zeile.version,
        erstellt_am=zeile.erstellt_am,
        person=zeile.person,
        datei_hash=datei_hash,
        version_datei_hash=zeile.datei_hash,
    )


# ---------------------------------------------------------------------------
# Für das Schreiben (P4b): Datei-Abschnitt, Festlegung, Betriebs- und
# Platzhalterblätter
# ---------------------------------------------------------------------------

FEHLT = object()  # kein Wert an diesem Pfad


def datei_abschnitt(pfad: str | Path, name: str) -> dict[str, Any] | None:
    """Der Abschnitt der Datei, wie der Stand sie sieht (eine Kopie; ``None`` ohne)."""
    pfad = Path(pfad)
    eigen = _abschnitt_der_datei(_datei(_STAND.get(), pfad), pfad, name)
    return copy.deepcopy(eigen)


def festlegung(pfad: str | Path) -> tuple[bool, frozenset[str]]:
    """(``einstellungen.quelle: datei``?, ``einstellungen.festgelegt``) der Datei, wie
    der Stand sie sieht — ``KonfigurationError``, wenn der Abschnitt ungültig ist."""
    pfad = Path(pfad)
    return _festlegung(_datei(_STAND.get(), pfad), pfad)


def festgelegt(pfad: str | Path, name: str) -> bool:
    """Ist der Abschnitt in der Datei festgelegt (``quelle: datei`` bzw.
    ``festgelegt``)?"""
    nur_datei, liste = festlegung(pfad)
    return nur_datei or name in liste


def gespeichert(pfad: str | Path, name: str) -> tuple[dict[str, Any], int]:
    """(Abschnitt, Version) wie der Stand ihn gespeichert sieht — auch bei Festlegung:
    die Version mit den Werten der Datei darüber (D7), ohne Version der Abschnitt der
    Datei (D6) und Version 0. Basis für ``setze_feld`` & Co.: Die Version ist die,
    gegen die der Dienst prüft (Gleichzeitigkeit, A45)."""
    pfad = Path(pfad)
    stand = _STAND.get()
    eigen = _abschnitt_der_datei(_datei(stand, pfad), pfad, name)
    zeile = None
    if stand is not None and info(name).ziel != "datei":
        stand.pruefe_pfad(pfad, name)
        zeile = _ueberlagerte_zeile(stand, name) or stand.schnappschuss().versionen.get(
            name
        )
    if zeile is not None:
        return _mit_datei(zeile.daten, eigen or {}, name), zeile.version
    if info(name).ziel == "nur_db":
        return {}, 0
    return copy.deepcopy(eigen or {}), 0


def pfadtext(abschnitt: str, pfad: Pfad) -> str:
    """``belegkanaele.email[rechnungen].host`` — Listenelemente mit ihrem Namen."""
    teile = [abschnitt]
    for segment in pfad:
        if isinstance(segment, tuple):
            teile[-1] += f"[{segment[1]}]"
        else:
            teile.append(segment)
    return ".".join(teile)


def wert_an(knoten: Any, pfad: Pfad) -> Any:
    """Der Wert an ``pfad`` (``FEHLT`` ohne)."""
    aktuell = knoten
    for segment in pfad:
        if isinstance(segment, tuple):
            if not isinstance(aktuell, list):
                return FEHLT
            treffer = [
                e
                for e in aktuell
                if isinstance(e, dict) and e.get("name") == segment[1]
            ]
            if not treffer:
                return FEHLT
            aktuell = treffer[0]
        elif isinstance(aktuell, dict) and segment in aktuell:
            aktuell = aktuell[segment]
        else:
            return FEHLT
    return aktuell


def platzhalterblaetter(daten: Mapping[str, Any]) -> list[tuple[Pfad, Any]]:
    """Jedes Blatt mit ``${`` (auch ein Schlüssel samt Wert, ein Listenelement)."""
    return list(_platzhalterblaetter(dict(daten)))


def betriebsblaetter(
    abschnitt: str, daten: Mapping[str, Any]
) -> list[tuple[Pfad, Any]]:
    """Betriebsfelder in ``daten`` — unter Alias und Feldname
    (``BETRIEBSFELD_NAMEN``, Prüfung sicher-2)."""
    return [
        (pfad, wert)
        for m in _muster(abschnitt)
        for pfad, wert in _betriebsblaetter(dict(daten), m)
    ]


def zum_speichern(abschnitt: str, daten: Mapping[str, Any]) -> dict[str, Any]:
    """``daten`` ohne Platzhalterblätter und Betriebsfelder — beides legt der Leser
    ohnehin aus der Datei darüber (D7, G-N3); eine Kopie."""
    neu: dict[str, Any] = _ohne_platzhalter(copy.deepcopy(dict(daten)))
    for m in _muster(abschnitt):
        _ohne_betrieb(neu, m)
    return neu


# ---------------------------------------------------------------------------
# Geheimnisse (D8, D22)
# ---------------------------------------------------------------------------

# Kürzel ohne Registry (D22; wie ``models.auth.STANDARD_GESELLSCHAFT``)
OHNE_REGISTRY = "standard"


class GeheimnisError(KonfigurationError):
    """Ein gesetztes Geheimnis bleibt verschlossen — Schlüssel fehlt, anderer Schlüssel
    oder Chiffrat einer anderen Gesellschaft (D22). Die Meldung nennt nur den Namen."""


def aktuelles_kuerzel() -> str:
    """Kürzel der Gesellschaft des Stands — Bezug der Geheimnisse (D22); ohne Registry
    bzw. ohne Stand ``standard``."""
    stand = _STAND.get()
    return (stand._wurzel().kuerzel if stand is not None else None) or OHNE_REGISTRY


def geheimnis(name: str, umgebung: Mapping[str, str] | None = None) -> str | None:
    """Klartext des Geheimnisses ``name`` aus dem Schnappschuss des Stands — nur für
    die vier Verbrauchsstellen (``inventar.GEHEIMFELDER``, Strukturtest) und nur, wenn
    das Modell keinen Wert hat (D8). ``None``: nicht gesetzt (oder kein Stand).

    Entschlüsselt mit ``ACCOUNTI_SCHLUESSEL`` (aus ``umgebung``, sonst der Umgebung
    des Prozesses), gebunden an ``<kürzel>:<name>`` (ohne Registry ``standard``)."""
    from accounti.bank.tresor import UMGEBUNG, TresorError, entschluessele

    stand = _STAND.get()
    if stand is None:
        return None
    chiffrat = stand.schnappschuss().chiffrate.get(name)
    if chiffrat is None:
        return None
    schluessel = (os.environ if umgebung is None else umgebung).get(UMGEBUNG)
    if not schluessel:
        msg = (
            f"Geheimnis {name} ist gesetzt, aber {UMGEBUNG} fehlt — ohne ihn bleibt es "
            "verschlossen"
        )
        raise GeheimnisError(msg)
    try:
        return entschluessele(chiffrat, schluessel, f"{aktuelles_kuerzel()}:{name}")[
            "wert"
        ]
    except (TresorError, KeyError, ValueError):
        msg = (
            f"Geheimnis {name} lässt sich nicht entschlüsseln (anderer Schlüssel oder "
            "Chiffrat einer anderen Gesellschaft) — neu setzen: accounti einstellungen "
            f"geheimnis setzen {name}"
        )
        raise GeheimnisError(msg) from None
