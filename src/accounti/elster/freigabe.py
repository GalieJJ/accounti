"""Freigabe durch einen Menschen — nie automatisch.

Eine Steuererklärung wird abgegeben, nicht ausgelöst. Die Freigabe hält fest, wer welche
Werte wann freigegeben hat, und hängt am Hash genau dieser Werte: Ändert sich danach
eine Buchung im Zeitraum, passt sie nicht mehr. Eine erfolgreiche Abgabe verbraucht die
genutzte Freigabe und alle früheren derselben Werte (D19, N15 — auch ohne
Vier-Augen-Prinzip: eine doppelte Freigabe gibt nicht zwei Abgaben frei); Fehler in der
Plausibilisierung sperren sie.

Mit ``elster.vier_augen`` (A125) braucht die Abgabe zwei Freigaben derselben Werte von
zwei Personen. Als Person zählt der per Einmalcode bestätigte Benutzer, ohne
eingerichtete Benutzer der Anmeldename am Rechner (``person_fuer_freigabe``) — nie
``--von``. Solche Freigaben tragen einen Vermerk (``VIER_AUGEN``); Freigaben ohne ihn
(vor dem Einschalten, ``--von`` frei gewählt) zählen dann nicht. Dieselbe Person gibt
dieselben Werte nicht zweimal frei. Keine Migration: Der Vermerk steht in den
Hinweisen der Freigabe.

Den Schalter kann eine Konfiguration nur einschalten (``wirksamer_schalter``: geladener
Stand ODER Datenbank-Version); eine Freigabe mit Vermerk trägt auch nach dem Abschalten
nur mit einer zweiten Person (``offene_freigabe``) — Prüfung P4c sicher-1.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from pydantic import TypeAdapter, ValidationError
from sqlalchemy.orm import Session

from accounti.db.repo_elster import (
    lade_freigaben,
    lade_uebermittlungen_kurz,
    speichere_freigabe,
)
from accounti.einstellungen.leser import (
    EinstellungenNichtLesbar,
    EinstellungsquelleFehlt,
    datenbank_version,
)
from accounti.models.elster import Freigabe, Meldeart, Modus, UebermittlungKurz
from accounti.steuer.plausibilitaet import Befund, Schweregrad
from accounti.zahlung.freigabe import betriebssystem_benutzer

if TYPE_CHECKING:
    from accounti.elster.ustva import Vorbereitung


class FreigabeError(RuntimeError):
    """Die Freigabe ist so nicht möglich."""


class InhaltGeaendertError(FreigabeError):
    """Die Werte sind nicht mehr die gesehenen (``gesehen``, A126) — nichts
    geschrieben."""


# Vermerk in den Hinweisen einer Freigabe mit Vier-Augen-Prinzip (A125). Gesehene
# Befunde stehen dort als „<schweregrad>: <text>“ — kein Befund beginnt so.
VIER_AUGEN = "vier_augen: "
ERSTE_FREIGABE = f"{VIER_AUGEN}erste Freigabe – eine zweite Person muss freigeben"
ZWEITE_PERSON = f"{VIER_AUGEN}zweite Person – Vier-Augen-Prinzip erfüllt"
ZWEITE_FEHLT = "eine zweite Person muss freigeben"
NUR_ERSTE = (
    f"erst eine Freigabe unter dem Vier-Augen-Prinzip — {ZWEITE_FEHLT}, oder nach dem "
    "Abschalten von elster.vier_augen neu freigeben"
)
_SPALTE = 100  # freigegeben_von: String(100)


SCHALTER_AUS_DATENBANK = (
    "Vier-Augen-Prinzip aus der Datenbank-Version (elster.vier_augen) — eine "
    "Konfiguration kann es nur einschalten"
)
SCHALTER_NICHT_LESBAR = (
    "Die Datenbank-Version von elster ist nicht lesbar — das Vier-Augen-Prinzip gilt "
    "als eingeschaltet"
)


@dataclass(frozen=True)
class Schalter:
    """``elster.vier_augen``, wie Freigabe und Abgabe ihn nehmen
    (``wirksamer_schalter``); ``hinweis``: warum er an ist, obwohl der geladene Wert
    aus ist (sonst leer)."""

    an: bool
    hinweis: str = ""


def _an(wert: Any) -> bool:
    """Ein Schalter aus einer Version: Was kein klares Aus ist, gilt als an."""
    try:
        return TypeAdapter(bool).validate_python(wert)
    except ValidationError:
        return True


def wirksamer_schalter(geladen: bool) -> Schalter:
    """``elster.vier_augen`` für Freigabe und Abgabe (A125; Prüfung P4c sicher-1):
    Eine Konfiguration kann den Schalter nur einschalten, nicht abschalten — wie
    ``auth.cli.streng``. ``uebermitteln`` prüft keine Rechte, ``--config`` wählt, wer
    den Befehl aufruft. An ist er, wenn ihn der geladene Stand (``geladen``: Version,
    Datei bzw. Umgebung) einschaltet ODER die jüngste Datenbank-Version des Abschnitts
    ``elster`` — auch wenn die Datei den Abschnitt festlegt (``einstellungen.quelle:
    datei``, ``festgelegt``). Ohne Stand oder ohne Version gilt ``geladen``; ist die
    Datenbank nicht lesbar, gilt er als an (fail-closed, ohne den Fehlertext)."""
    if geladen:
        return Schalter(True)
    try:
        version = datenbank_version("elster")
    except (EinstellungenNichtLesbar, EinstellungsquelleFehlt):
        return Schalter(True, SCHALTER_NICHT_LESBAR)
    if version is None or not _an(version.get("vier_augen", False)):
        return Schalter(False)
    return Schalter(True, SCHALTER_AUS_DATENBANK)


def person_fuer_freigabe(
    von: str | None, *, vier_augen: bool, benutzer: str | None
) -> str:
    """Wer freigibt (A125, D13): mit eingerichteten Benutzern, wen der Einmalcode
    bestätigt hat; sonst mit Vier-Augen-Prinzip der Anmeldename am Rechner (über die
    Benutzerkennung — ``--von`` zählt nicht, ein anderer Name ist ein Fehler wie bei
    ``zahlung.vier_augen``); ohne Schalter wie bisher ``--von``."""
    if benutzer is not None:
        return benutzer
    if not vier_augen:
        if von is None or not von.strip():
            raise FreigabeError("Wer gibt frei? Name angeben (--von)")
        return von
    angemeldet = betriebssystem_benutzer()
    if von is not None and von != angemeldet:
        msg = (
            "--von ist mit elster.vier_augen nicht erlaubt — es gibt frei, wer am "
            f"Rechner angemeldet ist ({angemeldet}). Die zweite Person meldet sich "
            "selbst an."
        )
        raise FreigabeError(msg)
    return angemeldet


def inhalt(art: Meldeart, zeitraum: str, werte: dict[int, Any]) -> dict[str, Any]:
    return {
        "art": art.value,
        "zeitraum": zeitraum,
        "werte": {str(kz): str(w) for kz, w in sorted(werte.items())},
    }


def inhalt_hash(daten: dict[str, Any]) -> str:
    roh = json.dumps(daten, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(roh.encode()).hexdigest()


def ustva_inhalt(v: Vorbereitung) -> dict[str, Any]:
    return inhalt(Meldeart.USTVA, str(v.zeitraum), v.voranmeldung.formularwerte())


def gib_frei(
    session: Session,
    v: Vorbereitung,
    von: str,
    jetzt: datetime | None = None,
    *,
    vier_augen: bool,
    gesehen: str | None = None,
) -> Freigabe:
    """Gibt die Voranmeldung frei; Fehler-Befunde sperren die Freigabe.

    ``gesehen``: der Werte-Hash, den die freigebende Person gesehen hat (``ustva
    --json``, die Karte im Browser). Weicht er von den Werten jetzt ab, folgt
    ``InhaltGeaendertError`` vor jedem Schreiben (A126, P2 D9)."""
    daten = ustva_inhalt(v)
    if gesehen is not None and inhalt_hash(daten) != gesehen:
        raise InhaltGeaendertError(
            f"Umsatzsteuer-Voranmeldung {v.zeitraum} hat sich seit der Anzeige "
            "geändert — bitte neu anzeigen (accounti ustva --period "
            f"{v.zeitraum}) und erneut prüfen"
        )
    return speichere(
        session,
        Meldeart.USTVA,
        daten,
        von,
        v.befunde,
        jetzt,
        vier_augen=vier_augen,
    )


def speichere(
    session: Session,
    art: Meldeart,
    daten: dict[str, Any],
    von: str,
    befunde: Sequence[Befund] = (),
    jetzt: datetime | None = None,
    *,
    vier_augen: bool,
) -> Freigabe:
    """Speichert die Freigabe genau dieser Werte — mit Vier-Augen-Prinzip nicht
    zweimal von derselben Person, solange ihre Freigabe offen ist."""
    if not von.strip():
        raise FreigabeError("Wer gibt frei? Name angeben (--von)")
    fehler = [b.text for b in befunde if b.schweregrad is Schweregrad.FEHLER]
    if fehler:
        raise FreigabeError(f"Freigabe gesperrt: {'; '.join(fehler)}")
    # die gesehenen Hinweise und Warnungen — nicht zu verwechseln mit dem gesehenen
    # Werte-Hash (``gib_frei(gesehen=)``)
    hinweise_gesehen = [
        f"{b.schweregrad.value}: {b.text}"
        for b in befunde
        if b.schweregrad is not Schweregrad.FEHLER
    ]
    if vier_augen:
        bisher = stand_der_freigaben(
            session, art, daten["zeitraum"], daten, vier_augen=True
        ).personen
        if von.strip() in bisher:
            raise FreigabeError(
                f"{von.strip()} hat bereits freigegeben — {ZWEITE_FEHLT}"
            )
        hinweise_gesehen.append(ZWEITE_PERSON if bisher else ERSTE_FREIGABE)
    freigabe = Freigabe(
        zeitpunkt=jetzt or datetime.now(),
        art=art,
        zeitraum=daten["zeitraum"],
        inhalt_hash=inhalt_hash(daten),
        werte=json.dumps(daten["werte"], ensure_ascii=False),
        freigegeben_von=von.strip(),
        hinweise=json.dumps(hinweise_gesehen, ensure_ascii=False),
    )
    speichere_freigabe(session, freigabe)
    return freigabe


@dataclass(frozen=True)
class FreigabeStand:
    """Unverbrauchte Freigaben genau dieser Werte, älteste zuerst (für die Abgabe und
    die Anzeige „1 von 2 Freigaben“, P2). Mit Vier-Augen-Prinzip nur die mit Vermerk
    (``VIER_AUGEN``)."""

    vier_augen: bool
    freigaben: tuple[Freigabe, ...]
    andere_offen: bool  # unverbrauchte Freigaben anderer Werte

    @property
    def personen(self) -> tuple[str, ...]:
        """Wer freigegeben hat — jede Person einmal, in der Reihenfolge der Freigabe."""
        return tuple(dict.fromkeys(f.freigegeben_von for f in self.freigaben))

    @property
    def freigegeben(self) -> bool:
        return len(self.personen) >= (2 if self.vier_augen else 1)

    @property
    def fehlt_zweite(self) -> bool:
        """Vier-Augen-Prinzip: eine Person hat freigegeben, die zweite fehlt."""
        return self.vier_augen and len(self.personen) == 1

    @property
    def von(self) -> str:
        """Für das Protokoll (``freigegeben_von``, höchstens 100 Zeichen): „A und B“,
        lange Namen gekürzt."""
        personen = self.personen
        if len(personen) < 2:
            return personen[0] if personen else ""
        trenner = len(" und ") + len(", ") * (len(personen) - 2)
        laenge = max(1, (_SPALTE - trenner) // len(personen))
        kurz = [p if len(p) <= laenge else f"{p[: laenge - 1]}…" for p in personen]
        return f"{', '.join(kurz[:-1])} und {kurz[-1]}"


def _mit_vermerk(f: Freigabe) -> bool:
    """Freigabe mit Vier-Augen-Prinzip — die Person ist bestätigt (A125)."""
    try:
        hinweise = json.loads(f.hinweise)
    except ValueError:
        return False
    return isinstance(hinweise, list) and any(
        isinstance(h, str) and h.startswith(VIER_AUGEN) for h in hinweise
    )


def unverbrauchte(session: Session, art: Meldeart, zeitraum: str) -> list[Freigabe]:
    """Freigaben, die noch keine Abgabe getragen haben (D19, N15): Eine erfolgreiche
    Abgabe im Echtmodus verbraucht die genutzte Freigabe und jede derselben Werte bis
    zu ihrem Zeitpunkt — mit und ohne Vier-Augen-Prinzip."""
    return _unverbrauchte(
        lade_freigaben(session, art, zeitraum),
        lade_uebermittlungen_kurz(session, art, zeitraum),
    )


def _unverbrauchte(
    freigaben: Sequence[Freigabe], echte: Sequence[UebermittlungKurz]
) -> list[Freigabe]:
    """``unverbrauchte`` ohne Datenbank — dieselbe Regel für Abgabe und Meldestand
    (Baustein 10c P2, D7). ``echte``: das Protokoll (zählt nur im Echtmodus); der Hash
    einer Freigabe enthält Art und Zeitraum."""
    alle = list(freigaben)
    nach_id = {f.id: f for f in alle}
    verbraucht: set[UUID] = set()
    for u in echte:
        if u.modus is not Modus.ECHT or not u.erfolgreich or u.freigabe_id is None:
            continue
        verbraucht.add(u.freigabe_id)
        genutzt = nach_id.get(u.freigabe_id)
        if genutzt is None:
            continue
        verbraucht |= {
            f.id
            for f in alle
            if f.inhalt_hash == genutzt.inhalt_hash and f.zeitpunkt <= genutzt.zeitpunkt
        }
    return [f for f in alle if f.id not in verbraucht]


def stand_der_freigaben(
    session: Session,
    art: Meldeart,
    zeitraum: str,
    daten: dict[str, Any],
    *,
    vier_augen: bool,
) -> FreigabeStand:
    """Wer genau diese Werte freigegeben hat, ohne dass eine Abgabe die Freigabe
    verbraucht hat."""
    soll = inhalt_hash(daten)
    offen = unverbrauchte(session, art, zeitraum)
    return FreigabeStand(
        vier_augen=vier_augen,
        freigaben=tuple(
            f
            for f in offen
            if f.inhalt_hash == soll and (not vier_augen or _mit_vermerk(f))
        ),
        andere_offen=any(f.inhalt_hash != soll for f in offen),
    )


def offene_freigabe(
    session: Session,
    art: Meldeart,
    zeitraum: str,
    daten: dict[str, Any],
    *,
    vier_augen: bool,
) -> Freigabe:
    """Unverbrauchte Freigabe genau dieser Werte — sonst ein klarer Fehler. Mit
    Vier-Augen-Prinzip die letzte von mindestens zwei Personen; ``freigegeben_von``
    nennt dann beide („A und B“).

    Zweite Linie (Prüfung P4c sicher-1): Ist die jüngste Freigabe unter dem
    Vier-Augen-Prinzip entstanden (Vermerk), trägt sie auch ohne Schalter nur mit
    einer zweiten Person — sonst schaltete ihn ab, wer abgibt. Nach dem Abschalten
    trägt eine neue Freigabe (ohne Vermerk, dann die jüngste)."""
    stand = stand_der_freigaben(session, art, zeitraum, daten, vier_augen=vier_augen)
    if stand.freigegeben and not vier_augen and _mit_vermerk(stand.freigaben[-1]):
        stand = stand_der_freigaben(session, art, zeitraum, daten, vier_augen=True)
        if not stand.freigegeben:
            # ohne Namen: die Meldung kann im Protokoll landen
            raise FreigabeError(f"{art.value} {zeitraum}: {NUR_ERSTE}")
    if stand.freigegeben:
        letzte = stand.freigaben[-1]
        if not stand.vier_augen:
            return letzte
        return letzte.model_copy(update={"freigegeben_von": stand.von})
    if stand.fehlt_zweite:
        # ohne Namen: die Meldung kann im Protokoll landen
        msg = (
            f"{art.value} {zeitraum}: erst eine Freigabe — {ZWEITE_FEHLT} "
            "(Vier-Augen-Prinzip, elster.vier_augen)"
        )
    elif stand.andere_offen:
        msg = (
            f"Die Werte für {zeitraum} haben sich seit der Freigabe geändert — "
            "erneut prüfen und freigeben"
        )
    else:
        msg = f"{art.value} {zeitraum} ist nicht freigegeben (accounti ustva freigeben)"
    raise FreigabeError(msg)
