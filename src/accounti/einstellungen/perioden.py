"""Periodenwerte „ab Zeitraum → Wert“ (Baustein 10c P4, Spec E3, Plan D14).

Ein Feld, das vom Zeitraum abhängt (``inventar.PERIODENFELDER``), ist ein Einzelwert
(gilt immer) oder eine Zuordnung ab Zeitraum → Wert: ``{2026: monat, 2027: quartal}``
für Jahre und Wirtschaftsjahre (benannt nach dem Kalenderjahr ihres Endes, Paket F),
``{"2026-Q1": false, "2027-Q1": true}`` für Quartale (OSS). Es gilt der Eintrag mit dem
größten Schlüssel ≤ Zeitraum, der früheste auch für alle früheren Zeiträume.

Im Modell heißt das Rohfeld ``<name>_roh`` (Alias = Dateiname, ``populate_by_name``),
damit jeder alte Zugriff an mypy scheitert; gelesen wird nur über ``…_fuer(zeitraum)``
bzw. ``…_am(datum)`` (``tests/test_einstellungen_perioden.py``).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date
from typing import Annotated, Any, Literal, Self, TypeVar

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    TypeAdapter,
    ValidationError,
)

T = TypeVar("T")
Art = Literal["jahr", "quartal", "wirtschaftsjahr"]
Schluessel = int | str
_QUARTAL = re.compile(r"^(\d{4})-Q([1-4])$")
_JAHR = re.compile(r"^\d{4}$")
_JAHRE = range(1900, 3000)  # Jahre der Schlüssel — als Zahl, als Text und in JJJJ-Qn
_HINWEIS = {
    "jahr": "ein Jahr (z. B. 2027)",
    "wirtschaftsjahr": "ein Wirtschaftsjahr, benannt nach dem Jahr seines Endes "
    "(z. B. 2027)",
    "quartal": 'ein Quartal (z. B. "2027-Q1")',
}


def quartal_von(tag: date) -> str:
    """``"JJJJ-Qn"`` des Tages."""
    return f"{tag.year}-Q{(tag.month - 1) // 3 + 1}"


def schluessel_fuer(
    art: Art, zeitraum: date | int | str, *, beginn: date | None = None
) -> Schluessel:
    """Der Schlüssel, mit dem ein Verbraucher fragt: Jahr, ``"JJJJ-Qn"`` bzw. das
    Wirtschaftsjahr eines Tages (``beginn``: Beginn des WJ, nur Tag und Monat)."""
    if art == "quartal":
        if isinstance(zeitraum, date):
            return quartal_von(zeitraum)
        if isinstance(zeitraum, str) and _QUARTAL.match(zeitraum):
            return zeitraum
    elif isinstance(zeitraum, date):
        if art == "wirtschaftsjahr":
            from accounti.abschluss.konfiguration import wirtschaftsjahr_zum

            return wirtschaftsjahr_zum(zeitraum, beginn).jahr
        return zeitraum.year
    elif isinstance(zeitraum, int) and not isinstance(zeitraum, bool):
        return zeitraum
    msg = f"{zeitraum!r}: {_HINWEIS[art]}"
    raise ValueError(msg)


def _ordnung(schluessel: Schluessel) -> tuple[int, int]:
    if isinstance(schluessel, str):
        treffer = _QUARTAL.match(schluessel)
        if treffer is None:
            msg = f"{schluessel!r}: kein Quartal"
            raise ValueError(msg)
        return int(treffer[1]), int(treffer[2])
    return schluessel, 0


def _vorgaenger(schluessel: Schluessel) -> Schluessel:
    if isinstance(schluessel, str):
        jahr, quartal = _ordnung(schluessel)
        return f"{jahr - 1}-Q4" if quartal == 1 else f"{jahr}-Q{quartal - 1}"
    return schluessel - 1


def wert_fuer(feldwert: T | Mapping[Any, T], zeitraum: Schluessel) -> T:
    """Der Wert für ``zeitraum``: ein Einzelwert immer, sonst der Eintrag mit dem
    größten Schlüssel ≤ Zeitraum, vor dem frühesten der früheste."""
    if not isinstance(feldwert, Mapping):
        return feldwert
    eintraege: list[tuple[Any, T]] = sorted(
        feldwert.items(), key=lambda e: _ordnung(e[0])
    )
    ziel = _ordnung(zeitraum)
    passend = [w for k, w in eintraege if _ordnung(k) <= ziel]
    return passend[-1] if passend else eintraege[0][1]


def setze_ab(
    feldwert: T | Mapping[Any, T], ab: Schluessel, wert: T
) -> dict[Schluessel, T]:
    """„ab ``ab``: ``wert``“ — alle früheren Zeiträume behalten ihren Wert. Aus einem
    Einzelwert ``alt`` wird ``{ab−1: alt, ab: wert}``."""
    vorher = _vorgaenger(ab)
    if not isinstance(feldwert, Mapping):
        return {vorher: feldwert, ab: wert}
    neu: dict[Schluessel, T] = dict(feldwert)
    if not any(_ordnung(k) < _ordnung(ab) for k in neu):
        neu[vorher] = wert_fuer(feldwert, vorher)
    neu[ab] = wert
    return dict(sorted(neu.items(), key=lambda e: _ordnung(e[0])))


def _schluessel(art: Art, roh: object) -> Schluessel:
    """Ein Schlüssel aus Datei oder Datenbank (JSON: Text) in seiner Form — das Jahr
    1900–2999 auch als Text und in ``JJJJ-Qn`` (Prüfung steuer-4: „0207“ schaltete
    sonst still alle früheren Jahre um, „3027“ wirkte nie)."""
    if art == "quartal":
        treffer = _QUARTAL.match(roh.strip()) if isinstance(roh, str) else None
        if treffer is not None and int(treffer[1]) in _JAHRE:
            return treffer[0]
    elif isinstance(roh, int) and not isinstance(roh, bool):
        if roh in _JAHRE:
            return roh
    elif isinstance(roh, str) and _JAHR.match(roh.strip()) and int(roh) in _JAHRE:
        return int(roh)
    msg = f"Schlüssel {roh!r}: {_HINWEIS[art]}, Jahre 1900–2999"
    raise ValueError(msg)


def pruefe(art: Art, typ: Any) -> Callable[[Any], Any]:
    """Prüfung eines Periodenwerts (``BeforeValidator``): ein Wert vom Typ ``typ``
    oder eine nicht leere Zuordnung Schlüssel → Wert — mit einer Meldung, die
    Schlüssel und Grund nennt (statt der Meldungen jedes Zweigs der Union)."""
    adapter: TypeAdapter[Any] = TypeAdapter(typ)

    def einzeln(wert: Any, wo: str = "") -> Any:
        try:
            return adapter.validate_python(wert)
        except ValidationError as fehler:
            grund = "; ".join(str(f["msg"]) for f in fehler.errors())
            raise ValueError(f"{wo}{grund}") from fehler

    def pruefe_wert(wert: Any) -> Any:
        if not isinstance(wert, Mapping):
            return einzeln(wert)
        if not wert:
            msg = f"leere Zuordnung — {_HINWEIS[art]} → Wert, mindestens ein Eintrag"
            raise ValueError(msg)
        neu: dict[Schluessel, Any] = {}
        for roh, eintrag in wert.items():
            schluessel = _schluessel(art, roh)
            if schluessel in neu:  # 2026 und "2026": sonst gewönne still der letzte
                msg = f"Schlüssel {roh!r}: doppelt ({schluessel} steht schon da)"
                raise ValueError(msg)
            neu[schluessel] = einzeln(eintrag, f"{schluessel}: ")
        return dict(sorted(neu.items(), key=lambda e: _ordnung(e[0])))

    return pruefe_wert


def rohwert(werte: Mapping[str, Any], modell: type[BaseModel], feld: str) -> Any:
    """Der Rohwert des Modellfelds ``feld`` in ``werte`` so, wie ``modell`` ihn liest:
    unter dem Datei-Schlüssel (Alias), sonst — nimmt das Modell den Feldnamen an
    (``populate_by_name``) — unter dem Feldnamen; stehen beide da, gewinnt der Alias
    (wie bei Pydantic); ``None``, wenn keiner dasteht. Für nachsichtige Leser, die
    das Modell nicht bauen (``lade_oss`` …): Sie lesen sonst einen anderen Wert als
    das Modell (Prüfung P4b sicher-2)."""
    alias = modell.model_fields[feld].alias or feld
    if alias in werte:
        return werte[alias]
    konfig = modell.model_config
    if konfig.get("validate_by_name") or konfig.get("populate_by_name"):
        return werte.get(feld)
    return None


class Periodenmodell(BaseModel):
    """Basis eines Modells mit Periodenwerten: Rohfelder auch über ihren Namen
    befüllbar (``populate_by_name``), und ``model_copy(update=…)`` nimmt auch den
    Dateinamen (Alias) — sonst landete ``update={"oss": True}`` still neben dem
    Rohfeld, und es bliebe beim alten Wert."""

    model_config = ConfigDict(populate_by_name=True)

    def model_copy(
        self, *, update: Mapping[str, Any] | None = None, deep: bool = False
    ) -> Self:
        if update:
            namen = {
                f.alias: name
                for name, f in type(self).model_fields.items()
                if f.alias is not None
            }
            update = {namen.get(k, k): v for k, v in update.items()}
        return super().model_copy(update=update, deep=deep)


# Typen der Rohfelder: Einzelwert oder Zuordnung ab Zeitraum → Wert
Voranmeldungszeitraum = Literal["monat", "quartal"]
Gewinnermittlung = Literal["euer", "bilanz"]
JahresVoranmeldung = Annotated[
    Voranmeldungszeitraum | dict[int, Voranmeldungszeitraum],
    BeforeValidator(pruefe("jahr", Voranmeldungszeitraum)),
]
JahresSchalter = Annotated[
    bool | dict[int, bool], BeforeValidator(pruefe("jahr", bool))
]
QuartalsSchalter = Annotated[
    bool | dict[str, bool], BeforeValidator(pruefe("quartal", bool))
]
WirtschaftsjahrGewinnermittlung = Annotated[
    Gewinnermittlung | dict[int, Gewinnermittlung],
    BeforeValidator(pruefe("wirtschaftsjahr", Gewinnermittlung)),
]


# ---------------------------------------------------------------------------
# Sperren (A46 Teil 2, D15): was schon auf einen Zeitraum gewirkt hat, bleibt
# ---------------------------------------------------------------------------


@dataclass
class _Sperrgruende:
    """Gesperrte Zeiträume mit Grund (je Zeitraum eine Liste)."""

    buchungen: bool = False
    jahre: dict[int, list[str]] = field(default_factory=dict)  # Kalenderjahre
    quartale: dict[str, list[str]] = field(default_factory=dict)  # „JJJJ-Qn“
    wj: dict[int, list[str]] = field(default_factory=dict)  # Wirtschaftsjahre


def _sperrgruende(session: Any) -> _Sperrgruende:
    """Buchungen überhaupt; Jahre mit Freigabe bzw. Echt-Übermittlung (USt-VA,
    Dauerfrist); Quartale mit festgeschriebenem Monat bzw. übermittelter USt-VA;
    Wirtschaftsjahre mit Jahresabschluss (auch wieder geöffnet)."""
    from sqlalchemy import select

    from accounti.db.repo_elster import lade_freigaben, lade_uebermittlungen
    from accounti.db.tabellen import BuchungssatzRow
    from accounti.db.tabellen_abschluss import AbschlussRow
    from accounti.db.tabellen_pruefung import PeriodenabschlussRow
    from accounti.models.elster import Modus

    g = _Sperrgruende()
    for f in lade_freigaben(session):
        g.jahre.setdefault(int(f.zeitraum[:4]), []).append(
            f"{f.art.value} {f.zeitraum} freigegeben"
        )
    for u in lade_uebermittlungen(session, modus=Modus.ECHT):
        if not u.erfolgreich:
            continue
        grund = f"{u.art.value} {u.zeitraum} übermittelt"
        g.jahre.setdefault(int(u.zeitraum[:4]), []).append(grund)
        if _QUARTAL.match(u.zeitraum):
            g.quartale.setdefault(u.zeitraum, []).append(grund)
        elif re.match(r"^\d{4}-\d{2}$", u.zeitraum):  # Monat einer USt-VA
            tag = date(int(u.zeitraum[:4]), int(u.zeitraum[5:]), 1)
            g.quartale.setdefault(quartal_von(tag), []).append(grund)
    for monat, gesperrt in session.execute(
        select(PeriodenabschlussRow.monat, PeriodenabschlussRow.gesperrt)
    ):
        if gesperrt:
            tag = date(int(monat[:4]), int(monat[5:7]), 1)
            g.quartale.setdefault(quartal_von(tag), []).append(
                f"Monat {monat} festgeschrieben"
            )
    for jahr, gesperrt in session.execute(
        select(AbschlussRow.jahr, AbschlussRow.gesperrt)
    ):
        g.wj.setdefault(jahr, []).append(
            f"Jahresabschluss {jahr}{' (gesperrt)' if gesperrt else ''}"
        )
    g.buchungen = (
        session.execute(select(BuchungssatzRow.id).limit(1)).first() is not None
    )
    return g


def _kurz(gruende: list[str]) -> str:
    """„UStVA 2026-01 bis 2026-08 übermittelt“ statt acht Einträgen."""
    gruppen: dict[tuple[str, str], list[str]] = {}
    einzeln: list[str] = []
    for grund in dict.fromkeys(gruende):
        teile = grund.split(" ")
        if len(teile) == 3 and teile[2] in ("freigegeben", "übermittelt"):
            gruppen.setdefault((teile[0], teile[2]), []).append(teile[1])
        else:
            einzeln.append(grund)
    texte = []
    for (art, was), zeitraeume in gruppen.items():
        z = sorted(zeitraeume)
        texte.append(f"{art} {z[0]}{f' bis {z[-1]}' if len(z) > 1 else ''} {was}")
    return "; ".join([*texte, *einzeln])


def pruefe_sperren(
    session: Any,
    pfad: Any,
    alt: Mapping[str, Mapping[str, Any]],
    neu: Mapping[str, Mapping[str, Any]],
) -> list[Any]:
    """``GesperrtError`` je Feld und Zeitraum, dessen **wirksamer** Wert sich zwischen
    den Überlagerungen ``alt`` und ``neu`` ändert (D15; ``alt`` meist ``{}``: der
    Stand jetzt). Verglichen werden die Ergebnisse der echten Lader — auch ein Wechsel
    des Kontenrahmens über ``mandant.kontenrahmen`` fällt darunter. Gesperrt sind:

    * ``buchhaltung.kontenrahmen`` und ``datev.wirtschaftsjahr_beginn``, sobald es
      eine Buchung gibt;
    * ``elster.voranmeldungszeitraum`` und ``elster.dauerfristverlaengerung`` für ein
      Jahr mit Freigabe oder erfolgreicher Echt-Übermittlung (USt-VA, Dauerfrist)
      oder mit Jahresabschluss;
    * ``mandant.oss`` für ein Quartal mit festgeschriebenem Monat, übermittelter
      USt-VA darin oder im Jahresabschluss;
    * ``abschluss.gewinnermittlung`` für ein Wirtschaftsjahr mit Jahresabschluss.

    Scheitert ein Lader (ungültiger Abschnitt), vergleicht die Sperre dieses Feld
    nicht — den Fehler meldet die Validierung."""
    from pathlib import Path

    from accounti.abschluss.konfiguration import (
        lade_abschluss,
        lade_wirtschaftsjahr_beginn,
        wirtschaftsjahr,
    )
    from accounti.einstellungen.fehler import GesperrtError
    from accounti.einstellungen.leser import (
        FEHLT,
        KonfigurationError,
        pruefmodus,
        ueberlagert,
    )
    from accounti.elster.konfiguration import lade_elster, lade_oss
    from accounti.konfiguration import lade_buchhaltung

    pfad = Path(pfad)
    g = _sperrgruende(session)

    def versuch(lader: Callable[[], Any]) -> Any:
        try:
            return lader()
        except KonfigurationError:
            return FEHLT

    # ein Jahresabschluss sperrt auch die Kalenderjahre und Quartale seines WJ
    with pruefmodus(), ueberlagert(alt):
        beginn = versuch(lambda: lade_wirtschaftsjahr_beginn(pfad))
    for jahr, liste in g.wj.items():
        w = wirtschaftsjahr(jahr, None if beginn is FEHLT else beginn)
        monat = date(w.von.year, w.von.month, 1)
        while monat <= w.bis:
            g.jahre.setdefault(monat.year, []).extend(liste)
            g.quartale.setdefault(quartal_von(monat), []).extend(liste)
            naechster = monat.month % 12 + 1
            monat = date(monat.year + (naechster == 1), naechster, 1)

    def wirksam(ueberlagerung: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
        with pruefmodus(), ueberlagert(ueberlagerung):
            elster = versuch(lambda: lade_elster(pfad))
            abschluss = versuch(lambda: lade_abschluss(pfad))
            werte: dict[str, Any] = {
                "buchhaltung.kontenrahmen": versuch(
                    lambda: lade_buchhaltung(pfad).kontenrahmen
                ),
                "datev.wirtschaftsjahr_beginn": versuch(
                    lambda: lade_wirtschaftsjahr_beginn(pfad)
                ),
            }
            for jahr in g.jahre:
                if elster is FEHLT:
                    break
                werte[f"elster.voranmeldungszeitraum@{jahr}"] = (
                    elster.voranmeldungszeitraum_fuer(jahr)
                )
                werte[f"elster.dauerfristverlaengerung@{jahr}"] = (
                    elster.dauerfrist_fuer(jahr)
                )
            for q in g.quartale:
                j, n = _ordnung(q)
                beginn_q = date(j, 3 * n - 2, 1)
                werte[f"mandant.oss@{q}"] = versuch(
                    lambda tag=beginn_q: lade_oss(pfad, tag)  # type: ignore[misc]
                )
            for jahr in g.wj:
                if abschluss is not FEHLT:
                    werte[f"abschluss.gewinnermittlung@{jahr}"] = (
                        abschluss.gewinnermittlung_fuer(jahr)
                    )
        return werte

    vorher, nachher = wirksam(alt), wirksam(neu)
    gesperrt: list[Any] = []
    for schluessel, wert in nachher.items():
        alt_wert = vorher.get(schluessel, FEHLT)
        if wert is FEHLT or alt_wert is FEHLT or wert == alt_wert:
            continue
        feld, _, zeitraum = schluessel.partition("@")
        if not zeitraum:
            if g.buchungen:
                gesperrt.append(GesperrtError(feld, None, "es gibt schon Buchungen"))
            continue
        if feld == "mandant.oss":
            liste = g.quartale.get(zeitraum, [])
        elif feld == "abschluss.gewinnermittlung":
            liste = g.wj.get(int(zeitraum), [])
        else:
            liste = g.jahre.get(int(zeitraum), [])
        if liste:
            gesperrt.append(GesperrtError(feld, zeitraum, _kurz(liste)))
    return gesperrt
