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


def rohwert(
    werte: Mapping[str, Any], modell: type[BaseModel], feld: str, fehlt: Any = None
) -> Any:
    """Der Rohwert des Modellfelds ``feld`` in ``werte`` so, wie ``modell`` ihn liest:
    unter dem Datei-Schlüssel (Alias), sonst — nimmt das Modell den Feldnamen an
    (``populate_by_name``) — unter dem Feldnamen; stehen beide da, gewinnt der Alias
    (wie bei Pydantic); ``fehlt``, wenn keiner dasteht. Für nachsichtige Leser, die
    das Modell nicht bauen (``lade_oss`` …): Sie lesen sonst einen anderen Wert als
    das Modell (Prüfung P4b sicher-2)."""
    alias = modell.model_fields[feld].alias or feld
    if alias in werte:
        return werte[alias]
    konfig = modell.model_config
    if feld in werte and (
        konfig.get("validate_by_name") or konfig.get("populate_by_name")
    ):
        return werte[feld]
    return fehlt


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
    """Buchungen überhaupt; Jahre und Quartale mit Freigabe bzw. Echt-Übermittlung
    (USt-VA je Monat oder Quartal, Dauerfrist nur das Jahr — A46: „freigegebene oder
    übermittelte Meldung“, Prüfung P4b fach-4); Quartale mit festgeschriebenem Monat;
    Wirtschaftsjahre mit Jahresabschluss (auch wieder geöffnet)."""
    from sqlalchemy import select

    from accounti.db.repo_elster import lade_freigaben, lade_uebermittlungen
    from accounti.db.tabellen import BuchungssatzRow
    from accounti.db.tabellen_abschluss import AbschlussRow
    from accounti.db.tabellen_pruefung import PeriodenabschlussRow
    from accounti.models.elster import Modus

    g = _Sperrgruende()

    def meldung(zeitraum: str, grund: str) -> None:
        g.jahre.setdefault(int(zeitraum[:4]), []).append(grund)
        if _QUARTAL.match(zeitraum):
            g.quartale.setdefault(zeitraum, []).append(grund)
        elif re.match(r"^\d{4}-\d{2}$", zeitraum):  # Monat einer USt-VA
            tag = date(int(zeitraum[:4]), int(zeitraum[5:]), 1)
            g.quartale.setdefault(quartal_von(tag), []).append(grund)

    for f in lade_freigaben(session):
        meldung(f.zeitraum, f"{f.art.value} {f.zeitraum} freigegeben")
    for u in lade_uebermittlungen(session, modus=Modus.ECHT):
        if u.erfolgreich:
            meldung(u.zeitraum, f"{u.art.value} {u.zeitraum} übermittelt")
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


_UNLESBAR = object()  # weder Lader noch Rohwert lassen sich deuten (P4b fach-1)


def _rohangaben(werte: Mapping[str, Any], *schluessel: str) -> Any:
    """Was unter ``schluessel`` in ``werte`` steht (Normalform) — verglichen, wenn
    sich ein Wert nicht deuten lässt; ohne Normalform nie gleich (fail-closed)."""
    from accounti.einstellungen.leser import normalform

    try:
        return normalform({k: werte[k] for k in schluessel if k in werte})
    except TypeError:
        return object()


def _periodenwert_roh(
    werte: Mapping[str, Any], modell: type[BaseModel], feld: str, art: Art, typ: Any
) -> Any:
    """Der Periodenwert im Rohfeld ``feld`` von ``modell``, geprüft wie im Modell —
    ohne die übrigen Felder des Abschnitts und ohne Nachbarabschnitte (Prüfung P4b
    fach-1); ``ValueError``, wenn er sich nicht deuten lässt."""
    roh = rohwert(werte, modell, feld, fehlt=_UNLESBAR)
    if roh is _UNLESBAR:
        return modell.model_fields[feld].get_default(call_default_factory=True)
    return pruefe(art, typ)(roh)


def _kontenrahmen_roh(
    buchhaltung: Mapping[str, Any], mandant: Mapping[str, Any]
) -> Any:
    """Der Kontenrahmen wie ``lade_buchhaltung`` ihn liest (``buchhaltung``, sonst
    ``mandant.kontenrahmen``), ohne die übrigen Felder — ``ValueError``, wenn er sich
    nicht deuten lässt oder beide sich widersprechen."""
    from accounti.konfiguration import Buchhaltung

    werte = {
        Buchhaltung.model_validate({"kontenrahmen": w}).kontenrahmen
        for w in (buchhaltung.get("kontenrahmen"), mandant.get("kontenrahmen"))
        if w is not None
    }
    if len(werte) > 1:
        raise ValueError("buchhaltung.kontenrahmen und mandant.kontenrahmen")
    return werte.pop() if werte else Buchhaltung.model_fields["kontenrahmen"].default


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
    * ``mandant.oss`` für ein Quartal mit festgeschriebenem Monat, freigegebener oder
      übermittelter USt-VA darin oder im Jahresabschluss;
    * ``abschluss.gewinnermittlung`` für ein Wirtschaftsjahr mit Jahresabschluss.

    Fail-closed (Prüfung P4b fach-1): Scheitert ein Lader auf einer Seite — der
    Abschnitt oder ein Nachbar, den er mitliest, ist ungültig, oder ein ``${…}`` lässt
    sich nicht auflösen —, gilt der Rohwert des Felds, geprüft wie im Modell. Lässt
    auch der sich nicht deuten, ist jede Änderung der Rohangaben für einen gesperrten
    Zeitraum gesperrt („nicht prüfbar“). Ist ``datev.wirtschaftsjahr_beginn`` nicht
    lesbar, sperrt ein Jahresabschluss jeden Monat, in dem sein Wirtschaftsjahr laufen
    könnte (nicht still das Kalenderjahr)."""
    from pathlib import Path

    from accounti.abschluss.konfiguration import (
        AbschlussEinstellungen,
        lade_abschluss,
        lade_wirtschaftsjahr_beginn,
        wirtschaftsjahr,
    )
    from accounti.einstellungen.fehler import GesperrtError
    from accounti.einstellungen.leser import (
        lies_abschnitt,
        pruefmodus,
        ueberlagert,
    )
    from accounti.elster.konfiguration import (
        ElsterEinstellungen,
        lade_elster,
        lade_oss,
    )
    from accounti.konfiguration import lade_buchhaltung

    pfad = Path(pfad)
    g = _sperrgruende(session)

    def versuch(*lader: Callable[[], Any]) -> Any:
        """Der Wert des ersten Lesers, der gelingt — sonst ``_UNLESBAR``."""
        for lies in lader:
            try:
                return lies()
            except ValueError:  # KonfigurationError, ValidationError, Periodenwert
                continue
        return _UNLESBAR

    # ein Jahresabschluss sperrt auch die Kalenderjahre und Quartale seines WJ
    with pruefmodus(), ueberlagert(alt):
        beginn = versuch(lambda: lade_wirtschaftsjahr_beginn(pfad))
    for jahr, liste in g.wj.items():
        if beginn is _UNLESBAR:  # jedes WJ, das im Jahr ``jahr`` endet
            von, bis = date(jahr - 1, 2, 1), date(jahr, 12, 31)
            liste = [
                f"{grund}, datev.wirtschaftsjahr_beginn nicht lesbar" for grund in liste
            ]
        else:
            w = wirtschaftsjahr(jahr, beginn)
            von, bis = w.von, w.bis
        monat = date(von.year, von.month, 1)
        while monat <= bis:
            g.jahre.setdefault(monat.year, []).extend(liste)
            g.quartale.setdefault(quartal_von(monat), []).extend(liste)
            naechster = monat.month % 12 + 1
            monat = date(monat.year + (naechster == 1), naechster, 1)

    def wirksam(
        ueberlagerung: Mapping[str, Mapping[str, Any]],
    ) -> dict[str, tuple[Any, Any]]:
        """Feld bzw. ``Feld@Zeitraum`` → (wirksamer Wert, Rohangaben)."""
        with pruefmodus(), ueberlagert(ueberlagerung):
            roh = {
                a: lies_abschnitt(pfad, a)
                for a in ("mandant", "buchhaltung", "datev", "elster", "abschluss")
            }
            elster = versuch(lambda: lade_elster(pfad))
            abschluss = versuch(lambda: lade_abschluss(pfad))

            def periodenwert(
                geladen: Any, abschnitt: str, modell: Any, feld: str, art: Art, typ: Any
            ) -> tuple[Any, Any]:
                """Der Periodenwert aus dem Ergebnis des Laders, sonst roh."""
                wert = (
                    getattr(geladen, feld)
                    if geladen is not _UNLESBAR
                    else versuch(
                        lambda: _periodenwert_roh(
                            roh[abschnitt], modell, feld, art, typ
                        )
                    )
                )
                alias = modell.model_fields[feld].alias or feld
                return wert, _rohangaben(roh[abschnitt], alias, feld)

            def je_zeitraum(
                paar: tuple[Any, Any], zeitraum: Schluessel
            ) -> tuple[Any, Any]:
                wert, angaben = paar
                return (
                    _UNLESBAR if wert is _UNLESBAR else wert_fuer(wert, zeitraum)
                ), angaben

            werte: dict[str, tuple[Any, Any]] = {
                "buchhaltung.kontenrahmen": (
                    versuch(
                        lambda: lade_buchhaltung(pfad).kontenrahmen,
                        lambda: _kontenrahmen_roh(roh["buchhaltung"], roh["mandant"]),
                    ),
                    [
                        _rohangaben(roh["buchhaltung"], "kontenrahmen"),
                        _rohangaben(roh["mandant"], "kontenrahmen"),
                    ],
                ),
                "datev.wirtschaftsjahr_beginn": (
                    versuch(lambda: lade_wirtschaftsjahr_beginn(pfad)),
                    _rohangaben(roh["datev"], "wirtschaftsjahr_beginn"),
                ),
            }
            vaz = periodenwert(
                elster,
                "elster",
                ElsterEinstellungen,
                "voranmeldungszeitraum_roh",
                "jahr",
                Voranmeldungszeitraum,
            )
            dauerfrist = periodenwert(
                elster, "elster", ElsterEinstellungen, "dauerfrist_roh", "jahr", bool
            )
            for jahr in g.jahre:
                werte[f"elster.voranmeldungszeitraum@{jahr}"] = je_zeitraum(vaz, jahr)
                werte[f"elster.dauerfristverlaengerung@{jahr}"] = je_zeitraum(
                    dauerfrist, jahr
                )
            oss = _rohangaben(roh["mandant"], "oss", "oss_roh")
            for q in g.quartale:
                j, n = _ordnung(q)
                beginn_q = date(j, 3 * n - 2, 1)
                werte[f"mandant.oss@{q}"] = (
                    versuch(lambda tag=beginn_q: lade_oss(pfad, tag)),  # type: ignore[misc]
                    oss,
                )
            gewinn = periodenwert(
                abschluss,
                "abschluss",
                AbschlussEinstellungen,
                "gewinnermittlung_roh",
                "wirtschaftsjahr",
                Gewinnermittlung,
            )
            for jahr in g.wj:
                werte[f"abschluss.gewinnermittlung@{jahr}"] = je_zeitraum(gewinn, jahr)
        return werte

    vorher, nachher = wirksam(alt), wirksam(neu)
    gesperrt: list[Any] = []
    for schluessel, (wert, angaben) in nachher.items():
        alt_wert, alt_angaben = vorher.get(schluessel, (_UNLESBAR, object()))
        unlesbar = wert is _UNLESBAR or alt_wert is _UNLESBAR
        if (angaben == alt_angaben) if unlesbar else (wert == alt_wert):
            continue
        feld, _, zeitraum = schluessel.partition("@")
        if not zeitraum:
            gruende = ["es gibt schon Buchungen"] if g.buchungen else []
        elif feld == "mandant.oss":
            gruende = g.quartale.get(zeitraum, [])
        elif feld == "abschluss.gewinnermittlung":
            gruende = g.wj.get(int(zeitraum), [])
        else:
            gruende = g.jahre.get(int(zeitraum), [])
        if not gruende:
            continue
        grund = _kurz(gruende)
        if unlesbar:
            seite = "der bisherige" if alt_wert is _UNLESBAR else "der neue"
            grund += (
                f"; nicht prüfbar – {seite} Wert lässt sich nicht lesen, zuerst "
                f"Abschnitt {feld.partition('.')[0]} reparieren (accounti "
                "einstellungen pruefen)"
            )
        gesperrt.append(GesperrtError(feld, zeitraum or None, grund))
    return gesperrt
