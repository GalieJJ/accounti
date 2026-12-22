"""Bestätigungsstufen der Einstellungen als Daten (Baustein 10c P4b, Schritt 9; Spec
E6, A59, Anhang A mit der Ergänzung D26).

* **K1** — frei.
* **K2** — Einmalcode (in der CLI immer, D12; ab P5 im Browser auch der
  Verwaltungsmodus): die Felder in ``K2_FELDER``.
* **K3** — Antrag, den eine zweite Person mit dem Recht der Kontrolle und eigenem Code
  bestätigt: eine Lockerung aus ``LOCKERUNGEN``, **solange die Kontrolle im alten
  wirksamen Stand an ist** (``kontrollen``). Wer eine Kontrolle abschwächen will,
  braucht die Kontrolle (E6).

``stufe(abschnitt, alt, neu, kontrollen)`` vergleicht den wirksamen Abschnitt vor und
nach der Änderung — in der Regel das Ergebnis des Hauptladers (``typisiert``: Werte
wie im Modell, Standards eingesetzt). Scheitert der Lader, kommen die Rohabschnitte
(``typisiert=False``): Ein Feldname, den das Modell neben dem Datei-Schlüssel annimmt
(``oss_roh``), steht dann vor dem Abgleich unter dem Datei-Schlüssel (``kanonisch``,
Prüfung P4b sicher-4); ein fehlender Wert ist der Standard des Modells, und was sich
nicht deuten lässt, gilt als Lockerung (fail-closed). Ist eine Seite typisiert und
die andere roh, entscheidet der Dienst (K2, fail-closed).

**Pfade** wie im Inventar: Datei-Schlüssel mit Punkt; eine Angabe deckt den ganzen
Teilbaum darunter, ``x[]`` jedes Element der Liste ``x`` (über ``name``), ``*`` jeden
Schlüssel einer Zuordnung. Ein geändertes, neues oder entferntes Element über einem
K2-Feld (ein neues Postfach, ``mandant.bank`` neu) zählt wie das Feld.

Die Lockerungen an ``elster.vier_augen`` (Schwelle senken, Prüfregeln abschalten,
ausschalten) greifen seit P4c (Schritt 11, A125): Seitdem kennt das Modell das Feld.
Eine Kontrolle, die das Modell (noch) nicht kennt, ist nie an (``kontrolle_an``,
``NOCH_OHNE_FELD``). Eine Kontrolle aus ``NUR_EINSCHALTBAR`` ist auch an, wenn sie
nur die Datenbank-Version einschaltet (der Dienst, Prüfung P4c code-n2); ihre
Lockerungen zählen auch gegenüber einer Basis, die die Datei nicht wählen kann
(``gegen_basis``: Datenbank-Version des Abschnitts, sonst Standard; Nachprüfung P4c
code-m1).
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any, Literal

from pydantic import TypeAdapter, ValidationError

from accounti.einstellungen.leser import FEHLT, Pfad, pfadtext, wert_an
from accounti.models.auth import Recht

Stufe = Literal["K1", "K2", "K3"]
_RANG: dict[Stufe, int] = {"K1": 1, "K2": 2, "K3": 3}

# Anhang A, Spalte „Stufe“ (K2) — und die Ergänzung D26: das Ziel eines Zugangs
# (Host, Port, Verschlüsselung, Connector-Adresse und -Kopfzeilen, LLM-Anbieter)
K2_FELDER: frozenset[str] = frozenset(
    {
        "mandant.ust_id",
        "mandant.steuernummer",
        "mandant.bank.iban",
        "mandant.oss",
        "mandant.rechtsform",
        "buchhaltung.kontenrahmen",
        "buchhaltung.bank_konto",
        "buchhaltung.skonto_erhalten",
        "buchhaltung.skonto_gewaehrt",
        "datev.wirtschaftsjahr_beginn",
        "abschluss.gewinnermittlung",
        "abschluss.ergebnis_konto",
        "anlagen.konten",
        "elster.voranmeldungszeitraum",
        "elster.dauerfristverlaengerung",
        "elster.sondervorauszahlung",
        "elster.steuernummer",
        "elster.bundesland",
        "elster.kennziffern_konten",
        "elster.steuerrelevante_konten",
        "elster.uebermittler",
        "elster.hersteller_id",
        "elster.vier_augen",  # einschalten (A125); ausschalten bei „an“ ist K3
        "bank.kreditkarte.geldtransit_konto",
        "zahlung.auftraggeber",
        "zahlung.einzelbuchung",
        "belegkanaele.email[].passwort",  # sonst aus dem Tresor (kanal_zugaenge)
        "integrationen.erloes_inland",
        "integrationen.erloes_ig_lieferung",
        "integrationen.erloes_ausfuhr",
        "integrationen.erloes_unbekannt",
        "integrationen.bu_inland",
        "integrationen.marktplaetze.*.bu_gebuehren",
        "integrationen.marktplaetze.*.bu_werbung",
        "integrationen.marktplaetze.*.ust_gebuehren",
        "integrationen.marktplaetze.*.ust_werbung",
        "integrationen.oss_erloes_konten",
        "integrationen.oss_erloes_ermaessigt",
        "integrationen.oss_ust_konto",
        "integrationen.oss_ust_konten",
        "llm.auto_buchen_schwelle",
        "llm.pruefung_schwelle",
        "llm.api_key",
        "pruefung.abgeschaltet",
        "pruefung.schwere",
        "pruefung.belegfrei",
        "versand.smtp.passwort",
        # D26 (Ergänzung von Anhang A): wohin ein gespeicherter Zugang geht
        "versand.smtp.host",
        "versand.smtp.port",
        "versand.smtp.verschluesselung",
        "belegkanaele.email[].host",
        "belegkanaele.email[].port",
        "belegkanaele.email[].verschluesselung",
        "belegkanaele.connectoren[].basis_url",
        "belegkanaele.connectoren[].erlaubte_hosts",
        "belegkanaele.connectoren[].kopfzeilen",
        "llm.provider",
        "llm.model",
        # Ergänzung von Anhang A (Prüfung P4b fach-2): Name und IBAN des Finanzamts
        # ergeben den Kreditor, an den der Zahlungslauf die Zahllast überweist
        "elster.finanzamt",
        # Ergänzung von Anhang A (Prüfung P4b fach-5): Steuersatz der Marktplatzerlöse
        # (7 % statt 19 %) und Lieferschwelle nach § 3c Abs. 4 UStG
        "integrationen.ermaessigte_artikel",
        "integrationen.eu_fernverkaeufe_sonstige",
    }
)

# Kontrolle → Recht, das ihre Lockerung bestätigt (E6)
KONTROLLEN: dict[str, Recht] = {
    "zahlung.vier_augen": Recht.ZAHLUNG_FREIGEBEN,
    "elster.vier_augen": Recht.STEUER_FREIGEBEN,
}

# Kontrollen, die eine Konfiguration nur einschalten kann (A125; Prüfung P4c sicher-1,
# Gegenprüfung code-n2): an, wenn der alte wirksame Stand ODER die jüngste
# Datenbank-Version sie einschaltet — auch wenn die Datei den Abschnitt festlegt; wie
# ``elster.freigabe.wirksamer_schalter`` für Freigabe und Abgabe
NUR_EINSCHALTBAR: frozenset[str] = frozenset({"elster.vier_augen"})

# Kein Aussperren (A125, R13): einschalten nur, wenn es mit eingerichteten Benutzern
# mindestens zwei aktive Personen mit dem Recht gibt
NUR_MIT_ZWEITER_PERSON: dict[str, Recht] = {
    "elster.vier_augen": Recht.STEUER_FREIGEBEN,
}

# Felder dieser Tabellen, die das Modell noch nicht kennt — je mit Grund (bis P4c
# stand hier ``elster.vier_augen``; heute keines)
NOCH_OHNE_FELD: dict[str, str] = {}

Vergleicher = Literal[
    "aus",
    "an",
    "senken",
    "anheben_oder_entfernen",
    "erweitern",
    "erweitern_oder_leeren",
]


@dataclass(frozen=True)
class Lockerung:
    """``feld`` lockert die Kontrolle ``kontrolle``, wenn ``vergleicher`` für (alt,
    neu) zutrifft:

    * ``aus`` — an → aus; ``an`` — aus → an;
    * ``senken`` — die Zahl wird kleiner;
    * ``anheben_oder_entfernen`` — die Zahl wird größer oder entfällt (``None``: ohne
      Grenze);
    * ``erweitern`` — die Liste bekommt ein neues Element (auch beim Tauschen);
    * ``erweitern_oder_leeren`` — ebenso, oder eine nicht leere Liste wird leer (leer
      heißt „alle“, ``zahlung.freigeber``)."""

    feld: str
    vergleicher: Vergleicher
    kontrolle: str


# Anhang A, „K3 (solange … an ist)“
LOCKERUNGEN: tuple[Lockerung, ...] = (
    Lockerung("zahlung.vier_augen", "aus", "zahlung.vier_augen"),
    Lockerung("zahlung.ersteller_darf_freigeben", "an", "zahlung.vier_augen"),
    Lockerung("zahlung.freigeber", "erweitern_oder_leeren", "zahlung.vier_augen"),
    Lockerung("zahlung.hoechstbetrag", "anheben_oder_entfernen", "zahlung.vier_augen"),
    Lockerung(
        "zahlung.hoechstbetrag_zahlung", "anheben_oder_entfernen", "zahlung.vier_augen"
    ),
    Lockerung("elster.vier_augen", "aus", "elster.vier_augen"),
    Lockerung("llm.auto_buchen_schwelle", "senken", "elster.vier_augen"),
    Lockerung("pruefung.abgeschaltet", "erweitern", "elster.vier_augen"),
)


@dataclass(frozen=True)
class Bewertung:
    """Die Stufe einer Änderung und was sie begründet: ``k2`` die geänderten
    K2-Felder (konkrete Pfade, Listenelemente mit Namen), ``k3`` die Lockerungen
    (Feld der Regel), ``kontrollen`` die gelockerten Kontrollen."""

    stufe: Stufe = "K1"
    k2: tuple[str, ...] = ()
    k3: tuple[str, ...] = ()
    kontrollen: frozenset[str] = field(default_factory=frozenset)

    @property
    def recht(self) -> Recht | None:
        """Das Recht, das den Antrag bestätigt — nur bei genau einer Kontrolle."""
        if len(self.kontrollen) != 1:
            return None
        (kontrolle,) = self.kontrollen
        return KONTROLLEN[kontrolle]

    def __or__(self, other: Bewertung) -> Bewertung:
        """Zusammen über Abschnitte: die höchste Stufe, alles, was sie begründet."""
        hoechste = max(self.stufe, other.stufe, key=_RANG.__getitem__)
        return Bewertung(
            hoechste,
            tuple(dict.fromkeys((*self.k2, *other.k2))),
            tuple(dict.fromkeys((*self.k3, *other.k3))),
            self.kontrollen | other.kontrollen,
        )


# ---------------------------------------------------------------------------
# Unterschiede und Muster
# ---------------------------------------------------------------------------


def _namensliste(wert: Any) -> bool:
    """Eine Liste von Zuordnungen mit eindeutigem ``name`` (auch leer)."""
    if not isinstance(wert, list):
        return False
    namen = [e.get("name") if isinstance(e, Mapping) else None for e in wert]
    return all(isinstance(n, str) for n in namen) and len(set(namen)) == len(namen)


def _gleich(alt: Any, neu: Any) -> bool:
    if alt is FEHLT or neu is FEHLT:
        return alt is neu
    # ``True == 1`` in Python — für eine Einstellung sind das zwei Werte
    return bool(alt == neu) and isinstance(alt, bool) == isinstance(neu, bool)


def _unterschiede(alt: Any, neu: Any, pfad: Pfad = ()) -> Iterator[Pfad]:
    """Pfade, an denen sich ``alt`` und ``neu`` unterscheiden — so tief wie beide
    Seiten Zuordnungen bzw. Namenslisten sind; sonst der Pfad als Ganzes."""
    if isinstance(alt, Mapping) and isinstance(neu, Mapping):
        for schluessel in sorted({*alt, *neu}, key=str):
            yield from _unterschiede(
                alt.get(schluessel, FEHLT),
                neu.get(schluessel, FEHLT),
                (*pfad, str(schluessel)),
            )
    elif _namensliste(alt) and _namensliste(neu):
        a = {e["name"]: e for e in alt}
        n = {e["name"]: e for e in neu}
        for name in sorted({*a, *n}):
            yield from _unterschiede(
                a.get(name, FEHLT), n.get(name, FEHLT), (*pfad, ("name", name))
            )
    elif not _gleich(alt, neu):
        yield pfad


def _segmente(muster: str) -> tuple[str, ...]:
    segmente: list[str] = []
    for teil in muster.split("."):
        if teil.endswith("[]"):
            segmente += [teil[:-2], "[]"]
        else:
            segmente.append(teil)
    return tuple(segmente)


def _muster(abschnitt: str) -> list[tuple[str, ...]]:
    kopf = f"{abschnitt}."
    return [
        _segmente(m.removeprefix(kopf)) for m in sorted(K2_FELDER) if m.startswith(kopf)
    ]


def _trifft(muster: tuple[str, ...], pfad: Pfad) -> bool:
    """Liegt ``pfad`` im Teilbaum des Musters oder darüber (ein ganzes Element bzw.
    eine ganze Zuordnung über dem Feld)?"""
    for m, segment in zip(muster, pfad, strict=False):
        if m == "[]":
            if not isinstance(segment, tuple):
                return False
        elif isinstance(segment, tuple) or (m != "*" and m != segment):
            return False
    return True


# ---------------------------------------------------------------------------
# Werte deuten
# ---------------------------------------------------------------------------

_UNKLAR = object()  # ein Rohwert, der sich nicht deuten lässt
_BOOL: TypeAdapter[bool] = TypeAdapter(bool)


def _bool(wert: Any) -> Any:
    if isinstance(wert, bool):
        return wert
    try:
        return _BOOL.validate_python(wert)
    except ValidationError:
        return _UNKLAR


def _zahl(wert: Any) -> Any:
    if wert is None:
        return None
    if isinstance(wert, bool):
        return _UNKLAR
    if isinstance(wert, float) and not math.isfinite(wert):
        return _UNKLAR
    if isinstance(wert, int | float | Decimal | str):
        try:
            zahl = Decimal(str(wert).strip())
        except InvalidOperation:
            return _UNKLAR
        return zahl if zahl.is_finite() else _UNKLAR
    return _UNKLAR


def _menge(wert: Any) -> Any:
    if isinstance(wert, list | tuple | set | frozenset) and all(
        isinstance(e, str | int) and not isinstance(e, bool) for e in wert
    ):
        return frozenset(str(e) for e in wert)
    return _UNKLAR


def _aus(alt: Any, neu: Any) -> bool:
    a, n = _bool(alt), _bool(neu)
    return a is not False and n is not True


def _an(alt: Any, neu: Any) -> bool:
    a, n = _bool(alt), _bool(neu)
    return n is not False and a is not True


def _senken(alt: Any, neu: Any) -> bool:
    a, n = _zahl(alt), _zahl(neu)
    if a is _UNKLAR or n is _UNKLAR or a is None or n is None:
        return True
    return bool(n < a)


def _anheben_oder_entfernen(alt: Any, neu: Any) -> bool:
    a, n = _zahl(alt), _zahl(neu)
    if a is _UNKLAR or n is _UNKLAR:
        return True
    if a is None:  # schon ohne Grenze
        return False
    return n is None or bool(n > a)


def _erweitern(alt: Any, neu: Any) -> bool:
    a, n = _menge(alt), _menge(neu)
    if a is _UNKLAR or n is _UNKLAR:
        return True
    return bool(n - a)


def _erweitern_oder_leeren(alt: Any, neu: Any) -> bool:
    a, n = _menge(alt), _menge(neu)
    if a is _UNKLAR or n is _UNKLAR:
        return True
    if not a:  # leer: schon alle
        return False
    return bool(n - a) or not n


_LOCKERT: dict[str, Callable[[Any, Any], bool]] = {
    "aus": _aus,
    "an": _an,
    "senken": _senken,
    "anheben_oder_entfernen": _anheben_oder_entfernen,
    "erweitern": _erweitern,
    "erweitern_oder_leeren": _erweitern_oder_leeren,
}


def _modellfeld(feld: str) -> Any:
    """Das Pydantic-Feld zu ``abschnitt.feld`` (Datei-Schlüssel) — ``None``, wenn das
    Modell es nicht kennt."""
    from accounti.einstellungen.pruefung import modell

    abschnitt, _, name = feld.partition(".")
    m = modell(abschnitt)
    if m is None:
        return None
    return next(
        (f for n, f in m.model_fields.items() if name in (n, f.alias)),
        None,
    )


def _standard(feld: str) -> Any:
    """Standard des Modellfelds (``FEHLT``, wenn das Modell das Feld nicht kennt)."""
    f = _modellfeld(feld)
    if f is None:
        return FEHLT
    return f.get_default(call_default_factory=True)


def _wert(werte: Mapping[str, Any], feld: str, typisiert: bool) -> Any:
    _, _, rest = feld.partition(".")
    wert = wert_an(werte, tuple(rest.split(".")))
    if wert is FEHLT and not typisiert:
        return _standard(feld)
    return wert


def _kanonisch(abschnitt: str, werte: Mapping[str, Any]) -> dict[str, Any]:
    """Rohwerte mit Datei-Schlüsseln statt Feldnamen (der Alias gewinnt)."""
    from accounti.einstellungen.pruefung import kanonisch

    return kanonisch(abschnitt, werte)


def kontrolle_an(feld: str, werte: Mapping[str, Any], *, typisiert: bool) -> bool:
    """Ist die Kontrolle ``feld`` in ``werte`` (der wirksame Abschnitt) an? Kennt das
    Modell das Feld nicht, ist sie aus (so ``elster.vier_augen`` vor P4c); ein Rohwert,
    der sich nicht deuten lässt, gilt als an (fail-closed)."""
    if _modellfeld(feld) is None:
        return False
    if not typisiert:
        werte = _kanonisch(feld.partition(".")[0], werte)
    wert = _wert(werte, feld, typisiert)
    if wert is FEHLT:
        return False
    return _bool(wert) is not False


# ---------------------------------------------------------------------------
# Die Stufe
# ---------------------------------------------------------------------------


def stufe(
    abschnitt: str,
    alt: Mapping[str, Any],
    neu: Mapping[str, Any],
    kontrollen: Mapping[str, bool],
    *,
    typisiert: bool = True,
) -> Bewertung:
    """Stufe der Änderung von ``alt`` nach ``neu`` (wirksamer Abschnitt, ohne Kopf).
    ``kontrollen``: Kontrolle → im **alten** wirksamen Stand an?"""
    if not typisiert:  # Rohwerte: Feldnamen unter den Datei-Schlüssel (sicher-4)
        alt, neu = _kanonisch(abschnitt, alt), _kanonisch(abschnitt, neu)
    geaendert = list(_unterschiede(dict(alt), dict(neu)))
    muster = _muster(abschnitt)
    k2 = tuple(
        pfadtext(abschnitt, p)
        for p in geaendert
        if p and any(_trifft(m, p) for m in muster)
    )
    k3, gelockert = _lockerungen(
        abschnitt,
        alt,
        neu,
        kontrollen,
        alt_typisiert=typisiert,
        neu_typisiert=typisiert,
    )
    hoechste: Stufe = "K3" if k3 else "K2" if k2 else "K1"
    return Bewertung(hoechste, k2, tuple(k3), frozenset(gelockert))


def _lockerungen(
    abschnitt: str,
    alt: Mapping[str, Any],
    neu: Mapping[str, Any],
    kontrollen: Mapping[str, bool],
    *,
    alt_typisiert: bool,
    neu_typisiert: bool,
) -> tuple[list[str], set[str]]:
    """Die Lockerungen aus ``LOCKERUNGEN`` von ``alt`` nach ``neu`` (Feld der Regel)
    und die gelockerten Kontrollen — nur Kontrollen, die ``kontrollen`` als an nennt;
    Rohwerte schon unter dem Datei-Schlüssel (``_kanonisch``)."""
    k3: list[str] = []
    gelockert: set[str] = set()
    for regel in LOCKERUNGEN:
        kopf = regel.feld.partition(".")[0]
        if kopf != abschnitt or not kontrollen.get(regel.kontrolle, False):
            continue
        a = _wert(alt, regel.feld, alt_typisiert)
        n = _wert(neu, regel.feld, neu_typisiert)
        if (a is FEHLT and n is FEHLT) or _gleich(a, n):
            continue
        if _LOCKERT[regel.vergleicher](a, n):
            k3.append(regel.feld)
            gelockert.add(regel.kontrolle)
    return k3, gelockert


def gegen_basis(
    abschnitt: str,
    basis: Mapping[str, Any],
    neu: Mapping[str, Any],
    kontrollen: Mapping[str, bool],
    *,
    typisiert: bool = True,
) -> Bewertung:
    """Lockerungen einer Kontrolle aus ``NUR_EINSCHALTBAR`` gegenüber einer Basis, die
    die Datei nicht wählen kann (Nachprüfung P4c, code-m1): ``basis`` sind Rohwerte —
    die Datenbank-Version des Abschnitts, ohne sie ``{}`` (je Feld der Standard des
    Modells); ``neu`` ist der wirksame Abschnitt nach der Änderung (``typisiert`` wie
    in ``stufe``). Sonst nähme der Vergleich mit dem alten wirksamen Stand den alten
    Wert aus der Datei des Aufrufers, solange der Abschnitt keine Version hat — eine
    eigene Konfiguration, die den gelockerten Wert schon enthält, speicherte ihn ohne
    Antrag. Nur K3 oder K1: K2 entscheidet der Vergleich mit dem alten Stand."""
    an = {k: v for k, v in kontrollen.items() if v and k in NUR_EINSCHALTBAR}
    if not typisiert:
        neu = _kanonisch(abschnitt, neu)
    k3, gelockert = _lockerungen(
        abschnitt,
        _kanonisch(abschnitt, basis),
        neu,
        an,
        alt_typisiert=False,
        neu_typisiert=typisiert,
    )
    if not k3:
        return Bewertung()
    return Bewertung("K3", (), tuple(k3), frozenset(gelockert))


__all__ = [
    "K2_FELDER",
    "KONTROLLEN",
    "LOCKERUNGEN",
    "NOCH_OHNE_FELD",
    "NUR_EINSCHALTBAR",
    "NUR_MIT_ZWEITER_PERSON",
    "Bewertung",
    "Lockerung",
    "Stufe",
    "gegen_basis",
    "kontrolle_an",
    "stufe",
]
