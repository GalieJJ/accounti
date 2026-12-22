"""Export der Einstellungen — der Rückweg aus der Datenbank in die Datei (Baustein 10c
P4c, Schritt 14; Spec A50, AK32, AK33; Plan N12, G-N5).

``exportiere`` schreibt den wirksamen Stand aller Abschnitte als YAML, in der
Reihenfolge der Beispielkonfiguration (``REIHENFOLGE``), danach weitere Abschnitte des
Inventars und unbekannte der Datei (unverändert übernommen). Zusammen mit
``einstellungen: {quelle: datei}`` ergibt die Datei dieselben wirksamen Werte
(Rundlauf, AK33).

Nie im Export (AK32, N12): ein Geheimnis der Datenbank, Klartext in einem Geheimfeld
oder unter einem Schlüssel, der nach Geheimnis klingt — auch Klartext neben einem
``${VAR}``; durch geht nur ein reiner Platzhalter (stattdessen
``${ACCOUNTI_GEHEIMNIS_<NAME>}`` mit Hinweis) —, ein Passwort in einer Adresse
(``***``; ein ``${VAR}`` der Datei bleibt), die ELSTER-PIN (nur ein Hinweis auf
``accounti elster pin``). ``einrichtung`` steht nur in der Datenbank und bleibt dort.

Der Kopf sagt, was mit ``quelle: datei`` entfällt (Prüfung P4c fach-2): Für Abschnitte
aus der Datei gibt es keinen Versionsverlauf, keine Sperren abgeschlossener Zeiträume
(A46, ``dienst.pruefe_sperren`` prüft nur beim Schreiben einer Version) und keine
Meldepflicht; ein gesperrter Periodenwert in der Datei ändert sich rückwirkend.

Je Abschnitt steht über ihm eine Kommentarzeile mit der Herkunft (Skizze 7: „elster:
Datenbank, Version 4 vom 21.10.2026, jan“), darunter die Hinweise. Kommentare sind
je eine Zeile und maskiert (``anzeige.maskiere``, dazu die YAML-Zeilenumbrüche
U+2028/U+2029): Eine Person oder ein Pfad mit Zeilenumbruch schleust keinen Schlüssel
ein. Werte mit Steuer- oder Bidi-Zeichen stehen als Escape in doppelten
Anführungszeichen; Anker und Aliase gibt es nicht (geteilte Objekte ausgeschrieben).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy.orm import Session

from accounti.anzeige import STEUERZEICHEN, maskiere
from accounti.betrieb.kontext import ohne_passwort
from accounti.db.repo_einstellungen import lade_geheimnisse
from accounti.einstellungen.inventar import ABSCHNITTE, GEHEIMFELDER
from accounti.einstellungen.leser import (
    FEHLT,
    KonfigurationError,
    aktuelles_kuerzel,
    herkunft_roh,
    lies_abschnitt,
    lies_datei,
    wert_an,
)
from accounti.einstellungen.pruefung import Herkunft

# Abschnitte wie in ``config/accounti.example.yaml`` (auch die dort auskommentierten
# ``einstellungen`` und ``gesellschaften``; Strukturtest)
REIHENFOLGE: tuple[str, ...] = (
    "database",
    "einstellungen",
    "mandant",
    "datev",
    "integrationen",
    "llm",
    "import",
    "bank",
    "buchhaltung",
    "ustid_pruefung",
    "belegkanaele",
    "elster",
    "anlagen",
    "abschluss",
    "kasse",
    "zahlung",
    "mahnwesen",
    "aufgaben",
    "pruefung",
    "versand",
    "server",
    "auth",
    "gesellschaften",
)

PIN = "elster.pin"
_VARIABLE = re.compile(r"\$\{[A-Za-z_][A-Za-z0-9_]*\}")
# Platzhalter, die keinen Wert tragen: der ganze Text ist ``${VAR}`` oder ``{zugang}``
# (Connector), höchstens mit festem Präfix wie „Bearer “ (wie ``json_http``)
_NUR_PLATZHALTER = re.compile(
    r"(?:[A-Za-z][A-Za-z0-9_.-]*[ =])?(?:\$\{[A-Za-z_][A-Za-z0-9_]*\}|\{zugang\})"
)
# Schlüssel, deren Wert ein Geheimnis sein kann (wie ``json_http``, dazu deutsch und
# kurz: ``zugang``, ``pin``, ``pass``, ``sig``, ``schlüssel`` — Prüfung P4c
# sicher-2) — auch in unbekannten Abschnitten und in allem darunter; der
# Abschnittsname selbst zählt nicht (``auth`` ist ein Betriebsabschnitt)
_GEHEIMER_NAME = re.compile(
    r"authoriz|(?<![a-z])auth(?![a-z])|token|key|secret|passw|pwd|cookie|session"
    r"|credential|signature|kennwort|geheim"
    r"|(?<![a-z])zugang|(?<![a-z])(?:pin|pass|sig)(?![a-z])"
    r"|(?<![a-zäöüß])schl(?:ue|ü)ssel(?![a-zäöüß])",
    re.I,
)
# … außer fachlichen Schlüsseln (Steuer-, BU-, Buchungs-, Kontenschlüssel) — ihr Wert
# ist ein Buchhaltungswert (Strukturtest ``FACHLICHE_NAMEN``)
_FACHLICHER_SCHLUESSEL = re.compile(
    r"(?<![a-zäöüß])(?:bu|steuer|ust|buchungs?|kont(?:en|o)|kosten(?:stellen)?)"
    r"[\s_.-]?schl(?:ue|ü)ssel",
    re.I,
)
# … und Einstellungen, die nur so heißen
_KEIN_GEHEIMNIS = frozenset(
    {"passwort_mindestlaenge", "cookie_sicher", "pin_datei", "zugang_tage"}
)
# Abfrageparameter einer Adresse, die ein Geheimnis tragen (zu denen mit
# Passwort-Bedeutung, ``kontext.PASSWORT_ABFRAGE``) — dekodiert, ohne Groß-/
# Kleinschreibung
_GEHEIME_ABFRAGE = frozenset(
    {
        "token",
        "access_token",
        "api_key",
        "apikey",
        "key",
        "secret",
        "client_secret",
        "sig",
        "signature",
        "auth",
        "code",
    }
)
# Zeichen, die in einem Kommentar eine Zeile beenden oder die YAML nicht liest —
# Surrogate und Nicht-Zeichen macht ``maskiere`` nicht sichtbar (U+2028/U+2029 seit
# P4c sicher-4 schon; hier bleiben sie als zweite Sicherung)
_NICHT_IM_KOMMENTAR = re.compile("[\u2028\u2029\ud800-\udfff\ufffe\uffff]")
# Zeichen, die ein Wert nur als Escape in doppelten Anführungszeichen trägt
_NUR_ALS_ESCAPE = re.compile(f"{STEUERZEICHEN.pattern}|[\x85\u2028\u2029\ufeff]")
_BIDI = re.compile("[\u202a-\u202e\u2066-\u2069]")

HINWEIS_GEHEIMNIS = "Wert als Umgebungsvariable {var} bereitstellen"
HINWEIS_PASSWORT = "Passwort ergänzen oder ${VAR}"


def klingt_geheim(name: str) -> bool:
    """Klingt der Schlüssel ``name`` nach einem Geheimnis (Token, Passwort, Zugang,
    PIN, …)? Ein fachlicher Schlüssel (``bu_schluessel``) nicht."""
    if name in _KEIN_GEHEIMNIS:
        return False
    return bool(_GEHEIMER_NAME.search(_FACHLICHER_SCHLUESSEL.sub("", name)))


def ohne_zugang(adresse: str) -> str:
    """``adresse`` ohne Passwort (N12) und ohne geheime Abfrageparameter (``***``);
    ein ``${VAR}`` der Datei bleibt. Nur das Passwort der Zugangsdaten und die
    Parameter einer Adresse — ein Freitext mit Adresse und E-Mail bleibt, wie er ist
    (``ohne_passwort``; Prüfung P4c verhalten-2)."""
    return ohne_passwort(adresse, platzhalter=True, abfrage=_GEHEIME_ABFRAGE)


def geschwaerzt(wert: Any, *, geheim: bool = False) -> Any:
    """``wert`` zum Zeigen außerhalb des Exports (Anhang der Verfahrensdokumentation):
    unter Schlüsseln, die nach Geheimnis klingen, und mit ``geheim`` jeder Wert als
    ``***``; Adressen ohne Zugangsdaten — wie der Export, ohne Platzhalter und
    Hinweise. Eine neue Struktur; ``wert`` bleibt unverändert."""
    if isinstance(wert, Mapping):
        return {
            k: geschwaerzt(v, geheim=geheim or klingt_geheim(str(k)))
            for k, v in wert.items()
        }
    if isinstance(wert, list):
        return [geschwaerzt(v, geheim=geheim) for v in wert]
    if geheim and _ist_wert(wert) and not _platzhalter(wert):
        return "***"
    if isinstance(wert, str) and "://" in wert:
        return ohne_zugang(wert)
    return wert


def geschwaerzt_im_feld(feld: str, wert: Any) -> Any:
    """``wert`` des Felds ``feld`` (Punktpfad im Abschnitt) zum Zeigen: wie
    ``geschwaerzt`` — klingt ein Teil des Pfads nach Geheimnis, wird jeder Wert darin
    ``***``. Für den Anhang der Verfahrensdokumentation und ``einstellungen verlauf``
    (eine Heuristik für beide)."""
    geheim = any(klingt_geheim(teil) for teil in feld.split("."))
    return geschwaerzt(wert, geheim=geheim)


def _einzeilig(text: str) -> str:
    """``text`` für eine Kommentarzeile: jedes Steuerzeichen, jeder Zeilenumbruch
    (auch U+2028/U+2029, die YAML als Umbruch liest) als sichtbares Escape."""
    text = maskiere(text)
    return _NICHT_IM_KOMMENTAR.sub(lambda t: f"\\u{ord(t.group()):04x}", text)


def _kommentar(text: str) -> str:
    return f"# {_einzeilig(text)}"


class _Ausgabe(yaml.SafeDumper):
    """Ohne Anker und Aliase: Ein Objekt, das die Datei mehrfach nutzt, steht an
    jeder Stelle ausgeschrieben (``parse_text`` nimmt keine Anker an)."""

    def ignore_aliases(self, data: Any) -> bool:
        return True


def _text(dumper: yaml.SafeDumper, wert: str) -> yaml.ScalarNode:
    """Ein Text mit Steuer-, Bidi- oder Umbruchzeichen in doppelten Anführungszeichen —
    nur dort gibt es Escapes (PyYAML schreibt Bidi-Zeichen sonst roh, U+2028 sogar in
    einfachen Anführungszeichen)."""
    stil = '"' if _NUR_ALS_ESCAPE.search(wert) else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", wert, style=stil)


_Ausgabe.add_representer(str, _text)


def _yaml(name: Any, daten: Any) -> str:
    try:
        text: str = yaml.dump(
            {name: daten},
            Dumper=_Ausgabe,
            allow_unicode=True,
            sort_keys=False,
            default_flow_style=False,
            width=10_000,
        )
    except yaml.YAMLError as fehler:
        msg = f"Abschnitt {name}: nicht als YAML darstellbar ({type(fehler).__name__})"
        raise KonfigurationError(msg) from fehler
    # Bidi-Zeichen stehen jetzt nur in doppelten Anführungszeichen (``_text``): dort
    # ist ``\uXXXX`` dasselbe Zeichen
    text = _BIDI.sub(lambda t: f"\\u{ord(t.group()):04X}", text)
    if STEUERZEICHEN.search(text) or _NICHT_IM_KOMMENTAR.search(text):
        msg = f"Abschnitt {name}: Steuerzeichen ließen sich nicht maskieren"
        raise KonfigurationError(msg)
    return text


class _Abschnitt:
    """Ein Abschnitt auf dem Weg in den Export: Hinweise (je eine Kommentarzeile) und
    die Namen der Umgebungsvariablen (eindeutig über den ganzen Export)."""

    def __init__(self, name: str, variablen: set[str]) -> None:
        self.name = name
        self.hinweise: list[str] = []
        self.variablen = variablen

    def variable(self, weg: tuple[str, ...]) -> str:
        """``${ACCOUNTI_GEHEIMNIS_<WEG>}`` — Großbuchstaben, Ziffern, ``_``."""
        roh = re.sub(r"[^A-Z0-9]+", "_", "_".join(weg).upper()).strip("_")
        name = f"ACCOUNTI_GEHEIMNIS_{roh}"
        kandidat, n = name, 1
        while kandidat in self.variablen:
            n += 1
            kandidat = f"{name}_{n}"
        self.variablen.add(kandidat)
        return kandidat

    def hinweis(self, weg: tuple[str, ...], text: str) -> None:
        self.hinweise.append(f"{'.'.join(weg)}: {text}")

    def platzhalter(self, weg: tuple[str, ...], grund: str) -> str:
        var = self.variable(weg)
        self.hinweis(weg, f"{grund} — {HINWEIS_GEHEIMNIS.format(var=var)}")
        return f"${{{var}}}"

    # -- alle Blätter: Adressen, Schlüssel, die nach Geheimnis klingen ----------------

    def bereinige(self, wert: Any, weg: tuple[str, ...], geheim: bool = False) -> Any:
        """``wert`` als neue Struktur (ein geteiltes Objekt der Datei wird je Stelle
        bereinigt): Geheimes wird Platzhalter, Adressen ohne Passwort."""
        return self._bereinige(wert, weg, geheim, set())

    def _bereinige(
        self, wert: Any, weg: tuple[str, ...], geheim: bool, offen: set[int]
    ) -> Any:
        if isinstance(wert, dict | list):
            if id(wert) in offen:
                msg = (
                    f"Abschnitt {self.name}: ein Anker der Datei verweist auf sich "
                    "selbst — so nicht exportierbar"
                )
                raise KonfigurationError(msg)
            offen = offen | {id(wert)}
        if isinstance(wert, dict):
            neu: dict[Any, Any] = {}
            for schluessel, kind in wert.items():
                name = str(schluessel)
                kind_geheim = geheim or klingt_geheim(name)
                neu[schluessel] = self._bereinige(
                    kind, (*weg, name), kind_geheim, offen
                )
            return neu
        if isinstance(wert, list):
            return [
                self._bereinige(kind, (*weg, _glied(kind, i)), geheim, offen)
                for i, kind in enumerate(wert)
            ]
        if geheim and _ist_wert(wert) and not _platzhalter(wert):
            return self.platzhalter(weg, "Geheimnis, nicht exportiert")
        if isinstance(wert, str) and "://" in wert:
            return self._adresse(wert, weg)
        return wert

    def _adresse(self, wert: str, weg: tuple[str, ...]) -> str:
        """Eine Adresse ohne Passwort (N12) und ohne geheime Abfrageparameter; ein
        ``${VAR}`` der Datei bleibt."""
        neu = ohne_zugang(wert)
        if neu != wert:
            self.hinweis(weg, f"Passwort als *** geschwärzt — {HINWEIS_PASSWORT}")
        return neu


def _glied(wert: Any, index: int) -> str:
    """Name eines Listenglieds im Weg: sein ``name`` (Postfach, Connector), sonst die
    Stelle."""
    if isinstance(wert, Mapping) and isinstance(wert.get("name"), str):
        return str(wert["name"])
    return str(index)


def _ist_wert(wert: Any) -> bool:
    """Ein Wert, der ein Geheimnis sein kann — nicht leer, kein Wahrheitswert."""
    return wert is not None and wert != "" and not isinstance(wert, bool)


def _platzhalter(wert: Any) -> bool:
    """Ein reiner Platzhalter der Datei statt eines Werts: der ganze Text ist
    ``${VAR}`` oder ``{zugang}``, höchstens mit festem Präfix wie „Bearer “ (wie
    ``json_http``). Klartext neben einem ``${VAR}`` („hunter2-${X}“) ist keiner — der
    Leser setzt die Variable mitten in den Text, der Klartext ist Teil des Geheimnisses
    (Prüfung P4c sicher-2)."""
    return isinstance(wert, str) and bool(_NUR_PLATZHALTER.fullmatch(wert))


def _nur_variable(wert: Any) -> bool:
    """Der ganze Wert eines Geheimfelds ist ``${VAR}`` (ohne Präfix)."""
    return isinstance(wert, str) and bool(_VARIABLE.fullmatch(wert))


def _setze(daten: dict[str, Any], weg: tuple[str, ...], wert: str) -> bool:
    """``wert`` an ``weg`` — fehlende Ebenen (oder ``null``) als Zuordnung; eine andere
    Ebene bleibt unberührt (``False``)."""
    knoten = daten
    for teil in weg[:-1]:
        kind = knoten.get(teil)
        if kind is None:
            kind = knoten[teil] = {}
        if not isinstance(kind, dict):
            return False
        knoten = kind
    knoten[weg[-1]] = wert
    return True


def _geheimfelder(
    a: _Abschnitt, daten: dict[str, Any] | None, gesetzt: set[str]
) -> None:
    """Die Geheimfelder des Abschnitts (D8): ein ``${VAR}`` der Datei bleibt, sonst
    steht ein Geheimnis der Datenbank bzw. Klartext als
    ``${ACCOUNTI_GEHEIMNIS_<NAME>}`` da; die PIN nur als Hinweis."""
    for feld in GEHEIMFELDER:
        kopf, _, rest = feld.partition(".")
        if kopf != a.name:
            continue
        weg = tuple(rest.split("."))
        if feld == PIN:
            if daten is not None and "pin" in daten:
                del daten["pin"]
            elif feld not in gesetzt:
                continue
            a.hinweis(
                (kopf, *weg),
                "nicht exportiert — als PIN-Datei: elster.eric.pin_datei setzen, dann "
                "accounti elster pin; oder accounti einstellungen geheimnis setzen "
                "elster.pin",
            )
            continue
        wert = FEHLT if daten is None else wert_an(daten, weg)
        if _nur_variable(wert):
            continue  # die Datei nennt die Variable (sie geht dem Geheimnis vor)
        if wert is not FEHLT and _ist_wert(wert):
            grund = "Klartext, nicht exportiert"
        elif feld in gesetzt:
            grund = "Geheimnis der Datenbank, nicht exportiert"
        else:
            continue
        var = a.variable((kopf, *weg))
        text = f"{grund} — {HINWEIS_GEHEIMNIS.format(var=var)}"
        if wert is FEHLT or not _ist_wert(wert):
            text += " (oder die Zeile löschen: dann gilt das Geheimnis der Datenbank)"
        if daten is None or not _setze(daten, weg, f"${{{var}}}"):
            text += f" (als {feld}: ${{{var}}})"
        a.hinweis((kopf, *weg), text)


def _herkunft(pfad: Path, name: str) -> tuple[str, str]:
    """(Herkunftszeile ohne Werte, Art) — Text wie ``pruefung.herkunft``, ohne den
    Vergleich mit der Datei (der lädt die Modelle)."""
    roh = herkunft_roh(pfad, name)
    h = Herkunft(
        name,
        roh.art,
        version=roh.version,
        erstellt_am=roh.erstellt_am,
        person=roh.person,
        datei=str(pfad),
    )
    return h.text(), roh.art


def _kopf(pfad: Path) -> list[str]:
    return [
        _kommentar("accounti einstellungen export — die wirksamen Einstellungen"),
        _kommentar(f"Konfiguration {pfad}, Gesellschaft {aktuelles_kuerzel()}"),
        "# Werte aus den Versionen der Datenbank und aus der Datei; Geheimnisse",
        "# nur als ${…} (Hinweis je Feld), Passwörter in Adressen als ***.",
        "# Damit nur diese Datei gilt (die Versionen der Datenbank ruhen), den",
        "# Abschnitt einstellungen so setzen:",
        "#   einstellungen: {quelle: datei}",
        "# Für Abschnitte aus der Datei gibt es keinen Versionsverlauf, keine Sperren",
        "# abgeschlossener Zeiträume (A46) und keine Meldepflicht — wer dort gesperrte",
        "# Periodenwerte ändert, ändert sie rückwirkend. Schaltet eine Version der",
        "# Datenbank elster.vier_augen ein, kann die Datei es nicht abschalten.",
        "",
    ]


def exportiere(s: Session, pfad: Path) -> str:
    """Die wirksamen Einstellungen für ``pfad`` als YAML mit Kommentaren — ohne
    Geheimnisse und Passwörter (AK32, N12). ``KonfigurationError``, wenn die Datei nicht
    lesbar ist oder sich ein Abschnitt nicht darstellen lässt (die Meldung nennt
    Abschnitte, nie Werte)."""
    pfad = Path(pfad)
    datei = lies_datei(pfad)
    gesetzt = {g.name for g in lade_geheimnisse(s)}
    bekannt = list(REIHENFOLGE) + [n for n in ABSCHNITTE if n not in REIHENFOLGE]
    variablen: set[str] = set()
    zeilen = _kopf(pfad)

    def abschnitt(name: Any, herkunft: str, daten: Any, da: bool = True) -> None:
        a = _Abschnitt(str(name), variablen)
        if name in ABSCHNITTE:
            _geheimfelder(a, daten if da else None, gesetzt)
        teil = _yaml(name, a.bereinige(daten, (str(name),))) if da else None
        if teil is None and not a.hinweise:
            return
        zeilen.append(_kommentar(herkunft))
        zeilen.extend(_kommentar(h) for h in a.hinweise)
        if teil is not None:
            zeilen.append(teil.rstrip("\n"))
        zeilen.append("")

    try:
        for name in bekannt:
            herkunft, art = _herkunft(pfad, name)
            if ABSCHNITTE[name].ziel == "nur_db":
                if art == "datenbank":
                    zeilen.append(
                        _kommentar(
                            f"{herkunft} — nur in der Datenbank (Einrichtung der "
                            "Oberfläche), nicht exportiert"
                        )
                    )
                    zeilen.append("")
                continue
            # Datei, festgelegt, Betrieb: nur, was die Datei hat (ein leerer Abschnitt
            # wäre für die Lader ein anderer als ein fehlender)
            da = art == "datenbank" or datei.get(name) is not None
            abschnitt(name, herkunft, lies_abschnitt(pfad, name), da)
        for name, daten in datei.items():
            if name not in ABSCHNITTE:
                herkunft = f"{name}: Datei {pfad} (unbekannter Abschnitt, übernommen)"
                abschnitt(name, herkunft, daten)
    except RecursionError:
        msg = f"{pfad}: zu tief verschachtelt — so nicht exportierbar"
        raise KonfigurationError(msg) from None
    return "\n".join(zeilen).rstrip("\n") + "\n"
