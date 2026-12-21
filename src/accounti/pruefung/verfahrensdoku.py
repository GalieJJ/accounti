"""Verfahrensdokumentation (Spec 4.6) — aus dem tatsächlichen Systemzustand erzeugt.

Gegliedert wie GoBD Rz. 151 ff.: allgemeine Beschreibung, Anwenderdokumentation,
technische Systemdokumentation, Betriebsdokumentation. Jeder Abschnitt liest, was
eingerichtet ist — Konfiguration (Belegkanäle, Bank, Prüfregeln, Aufgaben,
Zahlungsverkehr, ELSTER), Datenbank (Bankkonten, festgeschriebene Zeiträume, Bestand,
Journal) und die Standardwerte im Code (Auto-Buchen-Schwelle, LLM-Modelle) —, nie
einen Textbaustein. Geheimnisse (Passwörter, Tokens, Produkt-ID) erscheinen nur als
„eingerichtet“.

Jede erzeugte Fassung steht mit ihrem SHA-256 und ihrem Stichtag im Journal
(``verfahrensdoku_erstellt``) — so ist die Änderungshistorie nachvollziehbar (Rz. 154),
und die nächste Fassung listet ihre Vorgänger.

Zum Stichtag (Baustein 10c P4c, A51, N2): Die Einstellungen gelten mit den Versionen
der Datenbank bis zum Ende des Stichtags; der Anhang „Änderungen der Einstellungen“
nennt jede Version bis dahin (Feld alt → neu ohne Geheimnisse, Person, Grund, Quelle,
Antrag) und die geänderten Standards des Programms (D6, G-M4). Benutzer, Rollen,
Bestand, Journal und die Konfigurationsdatei haben keinen Verlauf — sie stehen nach
heutigem Stand, und der Kopf sagt das, wenn der Stichtag vor heute liegt.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import os
import re
import shutil
from collections.abc import Callable
from datetime import date, datetime, time
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, func, select
from sqlalchemy import inspect as sql_inspect
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from accounti import __version__
from accounti.anzeige import datum_de, maskiere
from accounti.betrieb.protokoll import rechner_der_adresse
from accounti.einstellungen.leser import lies_abschnitt
from accounti.konfiguration import STANDARD_PFAD, KonfigurationError
from accounti.models.pruefung import Journaleintrag

VORGANG = "verfahrensdoku_erstellt"


def _zelle(wert: object) -> str:
    """Tabellenzelle: ``|`` maskiert (``\\|``) statt ersetzt — ein Regelmuster
    ``A|B`` muss so dokumentiert sein, wie es gilt (GoBD Rz. 151 ff.)."""
    if wert is None:
        return "—"
    return str(wert).replace("|", "\\|").replace("\n", " ")


def _frei(wert: object) -> str:
    """Freitext aus Datenbank oder Datei (Person, Grund, Name, Wert) für das Dokument:
    Steuer- und Bidi-Zeichen sichtbar als Escape (``anzeige.maskiere``, wie die CLI seit
    P4b), ``|`` maskiert; ohne Wert ``—`` (wie ``_zelle``). Jeder Text aus Datei,
    Datenbank oder Aufruf — auch Pfade und Fehlertexte — läuft hierüber bzw. in
    Tabellen über ``maskiere`` (``_tabelle`` setzt ``_zelle``): Ein Zeilenumbruch
    beginnt sonst eine eigene Zeile „# …“, die das PDF als Überschrift setzt
    (Nachprüfung P4c, code-m3)."""
    return _zelle(None if wert is None else maskiere(str(wert)))


def _zellen(zeile: str) -> list[str]:
    """Zellen einer Markdown-Tabellenzeile; ``\\|`` ist ein Zeichen, kein Trenner."""
    teile = re.split(r"(?<!\\)\|", zeile.strip().removeprefix("|").removesuffix("|"))
    return [z.strip().replace("\\|", "|") for z in teile]


def _tabelle(kopf: list[str], zeilen: list[list[object]]) -> list[str]:
    if not zeilen:
        return ["_(keine)_", ""]
    return [
        "| " + " | ".join(kopf) + " |",
        "|" + "|".join("---" for _ in kopf) + "|",
        *("| " + " | ".join(_zelle(z) for z in zeile) + " |" for zeile in zeilen),
        "",
    ]


def _ja(wert: object) -> str:
    return "ja" if wert else "nein"


_ZEITRAUM = {"monat": "monatlich", "quartal": "vierteljährlich"}


def schwellen_text(werte: dict[str, Any]) -> str:
    """Schwellen einer Regel lesbar: ``ab_betrag=5, belegarten=eingangsrechnung``."""
    teile = []
    for k, v in werte.items():
        if isinstance(v, list):
            v = "/".join(str(x) for x in v)
        teile.append(f"{k}={v}")
    return ", ".join(teile)


class _Doku:
    def __init__(
        self,
        session: Session,
        config: Path,
        db_url: str | None,
        system_db: str | None = None,
        gesellschaft: str | None = None,
    ) -> None:
        self.s = session
        self.config = config
        self.db_url = db_url
        self.system_db = system_db
        self.gesellschaft = gesellschaft
        self.zeilen: list[str] = []
        # Stichtag: Periodenwerte gelten für seinen Zeitraum, Einstellungen mit den
        # Versionen bis zu seinem Ende (Baustein 10c P4)
        self.heute = date.today()
        self.stand = self.heute
        # Abschnitte, die die Datei heute festlegt, obwohl bis zum Stichtag Versionen
        # vorlagen → letzte Version bis dahin (Prüfung P4c fach-3; ``_uebergangen``)
        self.uebergangen: dict[str, int] = {}

    def __call__(self, *zeilen: str) -> None:
        self.zeilen.extend(zeilen)

    @property
    def dialekt(self) -> str:
        """Datenbanksystem der Sitzung (``sqlite``, ``postgresql``) — aus der
        gebundenen Engine wie die Versionen, nie aus ``db_url``; ohne Adresse."""
        return str(self.s.get_bind().dialect.name)

    @property
    def stichtag(self) -> datetime:
        """Ende des Stichtags — Versionen und Journal bis hierher zählen."""
        return datetime.combine(self.stand, time.max)

    def lade(self, lader: Callable[[Path], Any], name: str) -> Any:
        """Abschnitt laden; ein Fehler steht im Dokument, statt es abzubrechen."""
        try:
            return lader(self.config)
        except (KonfigurationError, ValueError) as fehler:
            self(f"> **Konfiguration {name} fehlerhaft:** {_frei(fehler)}", "")
            return None

    def abschnitt(self, name: str) -> dict[str, Any]:
        """Ein Abschnitt, wie er wirkt (Datenbank vor Datei, Baustein 10c P4) — kaputtes
        YAML ist ein ``KonfigurationError`` (die CLI meldet ihn, statt mit ParserError
        abzubrechen; Runde 7, g6w B-3)."""
        return lies_abschnitt(self.config, name)

    def anzahl(self, tabelle: Any) -> int:
        return int(
            self.s.execute(select(func.count()).select_from(tabelle)).scalar() or 0
        )


# --- 1 Allgemeine Beschreibung -----------------------------------------------------


def _allgemein(d: _Doku) -> None:
    from accounti.abschluss.konfiguration import (
        AbschlussEinstellungen,
        gewinnermittlung_angegeben,
        lade_abschluss,
    )
    from accounti.db.tabellen import (
        BelegRow,
        BuchungssatzRow,
        KontaktRow,
        TransaktionRow,
    )
    from accounti.elster.konfiguration import ElsterEinstellungen, lade_elster
    from accounti.konfiguration import lade_buchhaltung

    mandant = d.abschnitt("mandant")
    anschrift = mandant.get("anschrift") or {}
    d("## 1 Allgemeine Beschreibung", "")
    # Freitext aus Datei oder Version — wie der Titel über _frei (Prüfung P4c tests-3)
    d(
        f"- **Unternehmen:** {_frei(mandant.get('name') or 'nicht eingerichtet')}",
        f"- **Anschrift:** {_frei(anschrift.get('strasse'))}, "
        f"{_frei(anschrift.get('plz'))} {_frei(anschrift.get('ort'))}",
        f"- **USt-IdNr.:** {_frei(mandant.get('ust_id'))} · "
        f"**Steuernummer:** {_frei(mandant.get('steuernummer'))}",
    )
    buchhaltung = d.lade(lade_buchhaltung, "buchhaltung")
    if buchhaltung is not None:
        d(
            f"- **Kontenrahmen:** {_frei(buchhaltung.kontenrahmen)}; Debitoren "
            f"{buchhaltung.debitoren_von}–{buchhaltung.debitoren_bis}, Kreditoren "
            f"{buchhaltung.kreditoren_von}–{buchhaltung.kreditoren_bis}; Bank "
            f"{_frei(buchhaltung.bank_konto)}, Standardaufwand "
            f"{_frei(buchhaltung.standard_aufwand)}",
        )
    abschluss: AbschlussEinstellungen | None = d.lade(lade_abschluss, "abschluss")
    if abschluss is not None:
        wj = abschluss.wirtschaftsjahr_zum(d.stand).jahr  # WJ des Stichtags
        art = (
            "Einnahmenüberschussrechnung"
            if abschluss.gewinnermittlung_fuer(wj) == "euer"
            else "Bilanz"
        )
        if gewinnermittlung_angegeben(d.config, wj) is None:
            # wie 2.6: ohne Angabe schützt accounti den Jahreswechsel wie bei Bilanz
            art += (
                " (Standard, nicht ausdrücklich angegeben — ein Buchungsdatum im "
                "Folgejahr lehnt accounti deshalb ab)"
            )
        d(f"- **Gewinnermittlung:** {art}")
    elster: ElsterEinstellungen | None = d.lade(lade_elster, "elster")
    if elster is not None:
        jahr = d.stand.year
        d(
            "- **Umsatzsteuer-Voranmeldung:** "
            f"{_ZEITRAUM[elster.voranmeldungszeitraum_fuer(jahr)]}, "
            f"Dauerfristverlängerung {_ja(elster.dauerfrist_fuer(jahr))}",
        )
    zeitraum = d.s.execute(
        select(func.min(BuchungssatzRow.datum), func.max(BuchungssatzRow.datum))
    ).one()
    d(
        f"- **Software:** accounti {__version__} (Open Source, MIT), Datenbank "
        f"{d.dialekt}",
        f"- **Einstellungen (Quelle je Abschnitt):** {_quellen(d)}",
        f"- **Bestand:** {d.anzahl(BuchungssatzRow)} Buchungen "
        f"({datum_de(zeitraum[0])} bis {datum_de(zeitraum[1])}), "
        f"{d.anzahl(BelegRow)} Belege, {d.anzahl(TransaktionRow)} Bankumsätze, "
        f"{d.anzahl(KontaktRow)} Kontakte",
        "",
    )


def _uebergangen(d: _Doku) -> dict[str, int]:
    """Abschnitte, die die Datei heute festlegt (``einstellungen.quelle: datei`` bzw.
    ``festgelegt``), obwohl bis zum Stichtag Versionen in der Datenbank vorlagen —
    Abschnitt → letzte Version bis dahin. Das Dokument zeigt für sie den heutigen Stand
    der Datei (seit wann sie festlegt, hält accounti nicht fest) und kennzeichnet sie
    (Prüfung P4c fach-3)."""
    from accounti.db.repo_einstellungen import lade_versionen
    from accounti.einstellungen.inventar import ABSCHNITTE
    from accounti.einstellungen.leser import herkunft_roh

    if not sql_inspect(d.s.connection()).has_table("einstellungen"):
        return {}
    letzte: dict[str, int] = {}
    for v in lade_versionen(d.s, bis=d.stichtag):
        letzte[v.abschnitt] = max(letzte.get(v.abschnitt, 0), v.version)
    return {
        name: letzte[name]
        for name in ABSCHNITTE  # in der Reihenfolge der Quelle je Abschnitt
        if name in letzte and herkunft_roh(d.config, name).art == "festgelegt"
    }


def _quellen(d: _Doku) -> str:
    """Woher jeder Abschnitt der Einstellungen zum Stichtag kommt — Datenbank (Version,
    Datum, Person), Datei, dort festgelegt (mit der Version, die zum Stichtag vorlag),
    oder Standard; ohne Werte."""
    from accounti.einstellungen.inventar import ABSCHNITTE
    from accounti.einstellungen.leser import herkunft_roh

    teile = []
    for name, info in ABSCHNITTE.items():
        if info.ziel != "db":  # Betrieb nur aus der Datei, einrichtung (P7) nur DB
            continue
        roh = herkunft_roh(d.config, name)
        if roh.art == "datenbank":
            am = f" vom {datum_de(roh.erstellt_am.date())}" if roh.erstellt_am else ""
            wer = f" ({_frei(roh.person)})" if roh.person else ""
            teile.append(f"{name}: Datenbank v{roh.version}{am}{wer}")
        elif roh.art == "festgelegt" and name in d.uebergangen:
            teile.append(
                f"{name}: heute in der Datei festgelegt — zum Stichtag lag "
                f"Datenbank-Version {d.uebergangen[name]} vor (siehe Anhang)"
            )
        elif roh.art == "festgelegt":
            teile.append(f"{name}: Datei, festgelegt")
        elif roh.art == "datei":
            teile.append(f"{name}: Datei")
        else:
            teile.append(f"{name}: Standard")
    return " · ".join(teile) + " (Änderungen im Anhang)"


# --- 2 Anwenderdokumentation ------------------------------------------------------


def _belegeingang(d: _Doku) -> None:
    from accounti.belege.kanaele.einstellungen import lade_belegkanaele
    from accounti.belege.llm import LLMBelegEngine
    from accounti.betrieb.aufbewahrung import Unterlage, frist

    d("### 2.1 Belegeingang und Erkennung", "")
    kanaele = d.lade(lade_belegkanaele, "belegkanaele")
    d("Eingerichtete Kanäle (Ordner und Upload stehen immer zur Verfügung):", "")
    if kanaele is not None:
        zeilen: list[list[object]] = [
            ["ordner", "—", "accounti belege abholen --kanal ordner"],
            ["upload", "—", "accounti belege import (Handimport einzelner Dateien)"],
        ]
        for p in kanaele.email:
            zeilen.append(
                [
                    "email",
                    maskiere(p.name),
                    f"IMAP {maskiere(p.host)}:{p.port_oder_standard} "
                    f"({p.verschluesselung}), Benutzer {maskiere(p.benutzer)}, "
                    f"Ordner {maskiere(p.ordner)}, danach {p.nach_abholen}",
                ]
            )
        if "webhook" in d.abschnitt("belegkanaele"):
            w = kanaele.webhook
            zeilen.append(
                ["webhook", "—", f"{maskiere(w.host)}:{w.port}, Bearer-Token"]
            )
        fehlerhaft = []
        for c in kanaele.connectoren:
            basis = str(c.einstellungen().get("basis_url") or "")
            # Rechner und Port, ohne Benutzer und Passwort — auch mit unkodiertem #
            # oder ? im Passwort (Runde 6, g5w-konten N1; Runde 7, g6w B-2); eine
            # ungültige Adresse steht als Fehler im Dokument, statt es abzubrechen
            # (g6w B-4: „https://[::1/api“ endete mit ValueError)
            ziel = rechner_der_adresse(basis) if basis else ""
            if ziel is None:
                fehlerhaft.append(c.name)
                ziel = "(Adresse fehlerhaft)"
            rechner = ziel.partition("://")[2] if "://" in ziel else ziel
            zeilen.append(
                ["connector", maskiere(c.name), f"{maskiere(c.typ)}: {rechner}"]
            )
        d(*_tabelle(["Kanal", "Name", "Einstellung"], zeilen))
        for name in fehlerhaft:
            d(
                f"> **Konfiguration belegkanaele.connectoren[{_frei(name)}].basis_url "
                "fehlerhaft:** keine gültige Adresse (Schema, Rechner, Port)",
                "",
            )
        d(
            "Dateiprüfung für E-Mail, Webhook, Connector und Ordner: höchstens "
            f"{kanaele.max_groesse_mb} MB, Typen {', '.join(kanaele.dateitypen)} (Typ "
            "am Inhalt geprüft); abgelehnte Dateien werden gemeldet, im Ordner nach "
            "abgelehnt/ verschoben und nicht archiviert. Der Handimport einzelner "
            "Dateien (accounti belege import) prüft Typ und Größe nicht — die Datei "
            "wählt der Anwender selbst.",
            "",
        )
    llm = inspect.signature(LLMBelegEngine).parameters["model"].default
    beleg, rechnung, buch = (
        frist(u) for u in (Unterlage.BUCHUNGSBELEG, Unterlage.RECHNUNG, Unterlage.BUCH)
    )
    d(
        "Erkennung: strukturierte E-Rechnung (XRechnung, ZUGFeRD) vor Textebene, "
        "Textebene vor OCR. OCR lokal mit Tesseract "
        f"({'installiert' if shutil.which('tesseract') else 'nicht installiert'}). "
        f"Eine LLM-Stufe ({llm}) läuft nur auf ausdrücklichen Wunsch (--llm) und "
        "erhält den Belegtext maskiert (IBAN, USt-IdNr., Namen, Nummern).",
        "",
        "Archiv: Originaldateien unverändert, unter ihrem SHA-256 abgelegt, "
        "schreibgeschützt, ohne Löschpfad; Aufbewahrung der Buchungsbelege "
        f"{beleg.jahre} Jahre ({beleg.grundlage}), Rechnungen {rechnung.jahre} Jahre "
        f"({rechnung.grundlage}), jeweils ab Schluss des Kalenderjahres des "
        "Belegdatums, ohne Belegdatum des Eingangs (§ 147 Abs. 4 AO, § 14b Abs. 1 "
        f"Satz 3 UStG); Bücher und Aufzeichnungen {buch.jahre} Jahre ({buch.grundlage}"
        ", accounti betrieb aufbewahrung). Dubletten werden über Datei-Hash, "
        "Lieferant und Nummer, Betrag und Datum erkannt und verworfen bzw. zur "
        "Prüfung vorgelegt.",
        "",
    )


def _bank(d: _Doku) -> None:
    from accounti.bank.einstellungen import lade_bank_einstellungen
    from accounti.db.repository import lade_bankkonten

    d("### 2.2 Bankumsätze", "")
    konten = lade_bankkonten(d.s)
    d(
        *_tabelle(
            ["Bezeichnung", "IBAN", "Sachkonto", "Provider", "Abrufstand", "Zustand"],
            [
                [
                    maskiere(k.bezeichnung),
                    maskiere(k.iban),
                    maskiere(k.sachkonto),
                    maskiere(k.provider),
                    datum_de(k.abrufstand),
                    k.zustand.value,
                ]
                for k in konten
            ],
        )
    )
    bank = d.lade(lade_bank_einstellungen, "bank")
    if bank is not None:
        d(
            f"FinTS-Produktregistrierung eingerichtet: {_ja(bank.fints.produkt_id)}. "
            "Zugangsdaten liegen AES-GCM-verschlüsselt am Konto (Schlüssel aus "
            "ACCOUNTI_SCHLUESSEL). Ohne Live-Anbindung werden Kontoauszüge als Datei "
            "(CSV-Profile, MT940, CAMT) importiert; doppelte Umsätze verhindert ein "
            "Dublettenschlüssel.",
            "",
        )


def _kontierung(d: _Doku) -> None:
    from accounti.betrieb.kontext import regeln_datei as regeldatei_der_gesellschaft
    from accounti.db.repo_kontierung import lade_kontierungsregeln
    from accounti.klassifikation.einstellungen import LlmEinstellungen, lade_llm
    from accounti.klassifikation.engine import standard_regeln
    from accounti.klassifikation.llm import LLMEngine
    from accounti.klassifikation.regeln_loader import lade_regeln
    from accounti.konfiguration import Buchhaltung, lade_buchhaltung

    d("### 2.3 Kontierung", "")
    # wie classify: die Regeldatei der Gesellschaft (Registry regeln:), sonst
    # config/regeln.yaml im Arbeitsverzeichnis
    regeln_datei = Path(regeldatei_der_gesellschaft())
    try:
        eigene = lade_regeln(regeln_datei) if regeln_datei.is_file() else []
    except KonfigurationError as fehler:
        d(f"> **Regeldatei fehlerhaft:** {_frei(fehler)}", "")
        eigene = []
    try:
        buchhaltung = lade_buchhaltung(d.config)
    except (KonfigurationError, ValueError):
        buchhaltung = Buchhaltung()  # der Fehler steht schon in Abschnitt 1
    standard = standard_regeln(buchhaltung.kontenrahmen, buchhaltung.bank_konto)
    # Schwelle und Modell, wie sie wirken (llm, Baustein 10c P4) — ein Fehler im
    # Abschnitt steht im Dokument, dann gelten die Standards
    ki = d.lade(lade_llm, "llm") or LlmEinstellungen()
    schwelle = ki.auto_buchen_schwelle
    llm = inspect.signature(LLMEngine).parameters
    schalter = buchhaltung.gelernte_regeln
    verbindung = d.s.connection()
    gelernt = (
        lade_kontierungsregeln(d.s)
        if verbindung.dialect.has_table(verbindung, "kontierungsregeln")
        else []
    )
    aktiv = [r for r in gelernt if r.aktiv]
    ohne_richtung = sum(1 for r in aktiv if r.richtung is None)
    d(
        f"Reihenfolge: Beleg (Belegabgleich, offene Posten) → Regelwerk → LLM. "
        f"Regelwerk: {len(aktiv)} gelernte Regeln (Datenbank, neueste zuerst, aus "
        "der Regeldatei übernommene dahinter) vor "
        f"{len(eigene)} eigenen Regeln ({_frei(regeln_datei)}) vor "
        f"{len(standard)} Standardregeln im Kontenrahmen "
        f"{_frei(buchhaltung.kontenrahmen)} — "
        "ein Regelmodell für alle drei (Richtung, Gegenbuchung, Prüfkennzeichen). "
        "Gelernte Regeln entstehen aus einer Korrektur (Browser, accounti "
        "korrigiere --lernen), per accounti lerne oder "
        "als Übernahme alter Einträge der Regeldatei (accounti regeln uebernehmen) — "
        "nur mit den Rechten „buchen und korrigieren“ und „Kontierungsregeln "
        "lernen“. Jede gilt in der Richtung der Spalte „Richtung“: aus einer "
        "Korrektur in der Zahlungsrichtung des Quellumsatzes, bei einer Übernahme in "
        "der Richtung ihrer Bankseite; „beide“ (accounti lerne ohne --richtung, "
        "Übernahme ohne erkennbare Bankseite) gilt für Ein- und Ausgänge — aktiv "
        f"sind {ohne_richtung} solche Regeln. Gelernte Regeln werden nicht geändert, "
        "nur deaktiviert, und stehen im Journal. Schalter "
        f"buchhaltung.gelernte_regeln: **{schalter}** (automatisch: wie jede Regel; "
        "pruefen: nur Vorschlag zur Prüfung, auch bei Belegbuchungen; aus: nicht "
        "geladen).",
        "",
    )
    if gelernt:
        d(
            *_tabelle(
                [
                    "Regel",
                    "Muster",
                    "Richtung",
                    "Soll",
                    "Haben",
                    "Schlüssel",
                    "Angelegt",
                    "Stand",
                ],
                [
                    [
                        maskiere(r.name),
                        maskiere(r.muster if r.ist_text else f"/{r.muster}/"),
                        r.richtung.value if r.richtung else "beide",
                        maskiere(r.soll_konto),
                        maskiere(r.haben_konto),
                        r.steuer_schluessel,
                        f"{maskiere(r.angelegt_von)}, {datum_de(r.angelegt_am.date())}",
                        "aktiv"
                        if r.aktiv
                        else f"deaktiviert ({maskiere(r.deaktiviert_von or '')}: "
                        f"{maskiere(r.deaktiviert_grund or '—')})",
                    ]
                    for r in gelernt[:40]
                ],
            )
        )
    if eigene:
        d(
            *_tabelle(
                [
                    "Regel",
                    "Muster",
                    "Feld",
                    "Richtung",
                    "Soll",
                    "Haben",
                    "Schlüssel",
                    "Prüfen",
                ],
                [
                    [
                        maskiere(r.name),
                        maskiere(r.muster.pattern),
                        maskiere(r.feld),
                        maskiere(r.richtung or "beide"),
                        maskiere(r.soll_konto),
                        maskiere(r.haben_konto),
                        r.steuer_schluessel,
                        _ja(r.pruefen or r.confidence < schwelle),
                    ]
                    for r in eigene[:40]
                ],
            )
        )
    d(
        f"LLM-Stufe: Modell {_frei(ki.modell)}, Ergebnis nur ab Confidence "
        f"{llm['confidence_schwelle'].default}; Verwendungszweck und Name gehen "
        f"maskiert hinaus. **Automatisch gebucht** (Status auto) wird ab Confidence "
        f"{schwelle}; darunter geht die Buchung zur Prüfung. Dieselbe Schwelle gilt "
        "für das Sachkonto aus einer Regel bei der Buchung aus dem Beleg (classify, "
        "bank lauf) und bei accounti opos verbuchen (llm.auto_buchen_schwelle).",
        "",
        "Immer zur Prüfung, unabhängig von der Confidence: Treffer einer Regel mit "
        "`pruefen` (z. B. Miete, § 4 Nr. 12/§ 9 UStG; § 13b-Leistungen); ein Umsatz "
        "gegen die Richtung einer Regel (Erstattung auf eine Ausgaberegel) als "
        "Gegenbuchung mit getauschtem Soll/Haben (§ 17 Abs. 1 UStG); jeder Vorschlag "
        "— auch aus gelernten Regeln und dem LLM — mit dem Bankkonto auf der falschen "
        "oder auf keiner Seite. Marktplatz-Auszahlungen (Stichworte "
        "`integrationen.marktplaetze.<name>.bank_stichworte`, offene Auszahlungen "
        "importierter Abrechnungen) bucht die Kontierung nicht: Sie bleiben offen, "
        "bis der Abgleich mit der Abrechnung sie gegen das Verrechnungskonto bucht. "
        "Eine Buchung mit demselben Konto im Soll und im Haben entsteht nie "
        "automatisch — der Umsatz bleibt offen (meist eine Umbuchung zwischen eigenen "
        "Geldkonten, die auf beiden Kontoauszügen steht); aus einer solchen Umbuchung "
        "wird keine gelernte Regel, und die Prüfregel soll_gleich_haben meldet "
        "Altfälle.",
        "",
    )
    d(
        "Weitere Wege, auf denen accounti ohne menschliche Freigabe bucht (Status "
        "auto; sie gelten wie jede Freigabe und sind nur per Storno korrigierbar):",
        "",
        "- Eingangs- und Ausgangsrechnungen über accounti opos verbuchen — Sachkonto "
        "aus Kontakt oder Regel (ab der Schwelle oben), sonst zur Prüfung;",
        "- Belegabgleich: Bankumsatz mit passendem Beleg, Konten aus dem Beleg "
        "(classify);",
        "- Zahlungsausgleich offener Posten (opos zuordnen, bank lauf), auch Skonto;",
        "- Kreditkartenabgleich (Sammelabbuchung gegen Einzelbelastungen);",
        "- Marktplatz-Abrechnungen und -Auszahlungen (Amazon, eBay, PayPal …), "
        "Unklares zur Prüfung;",
        "- Zahllast der Umsatzsteuer-Voranmeldung bzw. Sondervorauszahlung nach "
        "erfolgreicher ELSTER-Übermittlung (an das Finanzamt als Kreditor).",
        "",
    )


def _freigabe(d: _Doku) -> None:
    from accounti.aufgaben.einstellungen import lade_aufgaben_einstellungen
    from accounti.elster.freigabe import wirksamer_schalter
    from accounti.elster.konfiguration import lade_elster
    from accounti.models.auth import RECHT_TEXT, Recht
    from accounti.zahlung.konfiguration import lade_zahlung

    d("### 2.4 Freigabe, Korrektur und Storno", "")
    d(
        "Ein Vorschlag (Status entwurf, pruefung) wird von einem Menschen freigegeben "
        "(accounti bestaetige) oder direkt korrigiert (accounti korrigiere). Ab der "
        "Freigabe (auto, geprueft, korrigiert, exportiert) ist eine Buchung "
        "unveränderbar: Korrekturen sind eine Stornobuchung (Soll/Haben getauscht) "
        "mit Neubuchung, beide verweisen aufeinander; die Datenbankschicht lehnt "
        "jede andere Änderung und jedes Löschen ab. Jede Freigabe, Korrektur, jedes "
        "Storno und jeder Export steht im Journal.",
        "",
    )
    aufgaben = d.lade(lade_aufgaben_einstellungen, "aufgaben")
    if aufgaben is not None:
        rollen: list[list[object]] = [
            [maskiere(r), maskiere(", ".join(w))]
            for r, w in sorted(aufgaben.rollen.items())
        ]
        d("Zuständigkeitsrollen der Aufgaben (Namen):", "")
        d(*_tabelle(["Rolle", "Personen"], rollen))
        d(
            f"Zuständigkeitsregeln: {len(aufgaben.zustaendigkeit)}; Erinnerungsstufen "
            f"{aufgaben.erinnerung.stufen} Tage nach Fälligkeit"
            + (
                f", Eskalation an {_frei(aufgaben.erinnerung.eskalation_an)}"
                if aufgaben.erinnerung.eskalation_an
                else ""
            )
            + ".",
            "",
        )
    zahlung = d.lade(lade_zahlung, "zahlung")
    if zahlung is not None:
        d(
            f"Zahlungsläufe: Vier-Augen-Prinzip {_ja(zahlung.vier_augen)}"
            + (
                f", freigeben dürfen {_frei(', '.join(zahlung.freigeber))}"
                if zahlung.freigeber
                else ""
            )
            + "; Freigabe als Zustand mit Freigabe-Hash, SEPA-Datei (pain.001) "
            "byte-gleich gespeichert.",
            "",
        )
    elster = d.lade(lade_elster, "elster")
    if elster is not None:
        recht = RECHT_TEXT[Recht.STEUER_FREIGEBEN]
        # wie Freigabe und Abgabe: die Konfiguration kann ihn nur einschalten
        vier_augen = wirksamer_schalter(elster.vier_augen).an
        d(
            "Steuermeldungen (Umsatzsteuer-Voranmeldung, Dauerfristantrag): "
            f"Vier-Augen-Prinzip {_ja(vier_augen)} — "
            + (
                "eine Abgabe braucht zwei Freigaben derselben Werte von zwei Personen "
                f"(mit Benutzern je mit dem Recht „{recht}“, per Einmalcode "
                "bestätigt; ohne Benutzer der Anmeldename am Rechner; --von zählt "
                "nicht als Person)"
                if vier_augen
                else "eine Freigabe durch einen Menschen genügt"
            )
            + "; eine erfolgreiche Abgabe verbraucht alle Freigaben derselben Werte "
            "bis zur genutzten (elster.vier_augen).",
            "",
        )
    _benutzer(d)


def _benutzerliste(d: _Doku) -> list[list[object]] | None:
    """Benutzer mit ihren Rollen in der aktiven Gesellschaft (sonst allen) aus der
    Systemdatenbank — ``None``: keine Benutzer oder Systemdatenbank nicht lesbar.
    Eine SQLite-Systemdatenbank, die es nicht gibt, wird nicht angelegt."""
    from sqlalchemy import make_url

    from accounti.db import session_factory
    from accounti.db.repo_auth import lade_alle_benutzer, rollen_von

    def lies(s: Session) -> list[list[object]] | None:
        if not sql_inspect(s.get_bind()).has_table("auth_benutzer"):
            return None
        alle = lade_alle_benutzer(s)
        zeilen: list[list[object]] = []
        for b in alle:
            rollen = [
                r
                for r in rollen_von(s, b.id)
                if d.gesellschaft is None or r.gesellschaft == d.gesellschaft
            ]
            if d.gesellschaft is not None and not rollen:
                continue  # Benutzer anderer Gesellschaften gehören nicht hierher
            text = sorted(f"{r.rolle.value} ({r.gesellschaft})" for r in rollen)
            zeilen.append(
                [
                    maskiere(b.name),
                    maskiere(", ".join(text)) or "—",
                    _ja(b.totp_aktiv),
                    _ja(b.aktiv),
                ]
            )
        return zeilen if alle else None

    if d.system_db is None or d.system_db == d.db_url:
        return lies(d.s)
    url = make_url(d.system_db)
    datei = url.database or ""
    if (
        url.get_backend_name() == "sqlite"
        and datei not in ("", ":memory:")
        and not datei.startswith("file:")
        and not Path(datei).is_file()
    ):
        return None
    engine, fabrik = session_factory(d.system_db)
    try:
        with fabrik() as s:
            return lies(s)
    except SQLAlchemyError:
        return None
    finally:
        engine.dispose()


def _benutzer(d: _Doku) -> None:
    from accounti.models.auth import FREIGABEWEGE, RECHT_TEXT, ROLLEN_RECHTE, Recht
    from accounti.pruefung.journal import benutzer_eingerichtet

    benutzer = _benutzerliste(d)
    if benutzer is None and not benutzer_eingerichtet(d.s.connection()):
        d(
            "Benutzer und Rechte: keine Benutzer eingerichtet — accounti prüft keine "
            "Rollen; die handelnde Person ist ein Freitext (--von, ACCOUNTI_BENUTZER, "
            "sonst der Anmeldename) und steht so im Journal.",
            "",
        )
        return
    if benutzer is None:  # gebunden, aber die Systemdatenbank fehlt oder ist leer
        d(
            "Benutzer und Rechte: Die Datenbank gehört zu einer Benutzerverwaltung "
            "(Bindung an eine Systemdatenbank), deren Benutzerliste hier nicht lesbar "
            "ist — ACCOUNTI_SYSTEM_DB bzw. gesellschaften.systemdatenbank prüfen. "
            "Rollen und Einmalcode gelten trotzdem:",
            "",
        )
    else:
        wo = f" in der Gesellschaft {d.gesellschaft}" if d.gesellschaft else ""
        d(
            f"Benutzer und Rechte: {len(benutzer)} Benutzer mit Rolle{wo} (Anmeldung "
            "mit Passwort und zweitem Faktor, Rollen je Gesellschaft):",
            "",
        )
        d(*_tabelle(["Benutzer", "Rollen", "zweiter Faktor", "aktiv"], benutzer))
    d(
        "Rechte je Rolle: "
        + " · ".join(
            f"{rolle.value}: "
            + ", ".join(RECHT_TEXT[r] for r in sorted(rechte, key=list(Recht).index))
            for rolle, rechte in ROLLEN_RECHTE.items()
        )
        + ". Die Rollen sind nicht hierarchisch — wer bucht, gibt keine Zahlungen "
        "frei und öffnet keinen festgeschriebenen Zeitraum.",
        "",
        "Jeder der folgenden Befehle verlangt in der CLI Rolle und Einmalcode (TOTP "
        "oder Wiederherstellungscode); im Browser verlangt jede Freigabe einen "
        "frischen Einmalcode. Im Journal, in geprueft_von und in den Protokollen "
        "steht der Benutzer; Personen, die keine Rechteprüfung bestätigt hat "
        "(Läufe, Importe), stehen als „(ungeprüft)“ im Journal, API-Token als "
        "„API-Token <Name>“.",
        "",
    )
    d(
        *_tabelle(
            ["Recht", "Befehle (accounti …)"],
            [
                [RECHT_TEXT[recht], ", ".join(befehle)]
                for recht, befehle in FREIGABEWEGE.items()
            ],
        )
    )


def _pruefung(d: _Doku) -> None:
    from accounti.aufgaben.prueflaeufe import PRUEFLAEUFE
    from accounti.pruefung.einstellungen import lade_pruefung
    from accounti.pruefung.regeln import PRUEFREGELN, _lade_regeln

    d("### 2.5 Prüfregeln und Nachforderung", "")
    e = d.lade(lade_pruefung, "pruefung")
    if e is None:
        return
    _lade_regeln()
    zeilen: list[list[object]] = []
    for name, r in sorted(
        PRUEFREGELN.items(), key=lambda x: (x[1].kategorie.value, x[0])
    ):
        try:
            p = r.Parameter.model_validate(e.regeln.get(name, {}))
            schwellen = schwellen_text(p.model_dump(mode="json"))
        except ValueError:
            schwellen = "fehlerhaft"
        zeilen.append(
            [
                name,
                r.kategorie.value,
                e.schwere.get(name, r.schwere).value,
                "abgeschaltet" if name in e.abgeschaltet else "aktiv",
                maskiere(schwellen) or "—",
            ]
        )
    d(*_tabelle(["Regel", "Kategorie", "Schwere", "Stand", "Schwellen"], zeilen))
    d(
        f"Kleinbetragsrechnung bis {e.kleinbetrag_grenze} € (§ 33 UStDV). "
        "Begründet belegfreie Umsätze:",
        "",
    )
    d(
        *_tabelle(
            ["Regel", "Muster", "Feld", "Begründung"],
            [
                [maskiere(r.name), maskiere(r.muster), r.feld, maskiere(r.begruendung)]
                for r in e.belegfrei
            ],
        )
    )
    d(
        "Fehlt ein Beleg, entsteht eine Aufgabe „Beleg fehlt“ (accounti nachfordern, "
        "Prüfläufe: " + ", ".join(sorted(PRUEFLAEUFE)) + "), die sich schließt, "
        "sobald der Beleg abgeglichen ist. Anfragen an Lieferanten verschickt "
        "accounti nur auf ausdrücklichen Befehl je Anfrage.",
        "",
    )


def _perioden(d: _Doku) -> None:
    from accounti.abschluss.konfiguration import (
        gewinnermittlung_angegeben,
        lade_wirtschaftsjahr_beginn,
        wirtschaftsjahr_zum,
    )

    try:
        wj = wirtschaftsjahr_zum(d.stand, lade_wirtschaftsjahr_beginn(d.config)).jahr
    except KonfigurationError:  # der Fehler steht schon in Abschnitt 1
        wj = d.stand.year
    ziel = (
        "— bei Einnahmenüberschussrechnung auch im Folgejahr, der Abfluss zählt —"
        if gewinnermittlung_angegeben(d.config, wj) == "euer"
        else "desselben Geschäftsjahres"
    )
    from accounti.db.repo_abschluss import lade_gesperrte_jahre
    from accounti.pruefung.perioden import lade_perioden

    d("### 2.6 Festschreibung und Abschluss", "")
    jahre = sorted(lade_gesperrte_jahre(d.s))
    perioden = lade_perioden(d.s)
    d(
        "Abgeschlossene Geschäftsjahre (Saldovortrag): "
        + (", ".join(str(j) for j in jahre) or "keine")
        + ".",
        "",
    )
    d(
        *_tabelle(
            ["Monat", "Stand", "geschlossen", "zuletzt geöffnet", "Grund"],
            [
                [
                    p.monat,
                    "festgeschrieben" if p.gesperrt else "offen",
                    f"{datum_de(p.geschlossen_am.date())} "
                    f"{maskiere(p.geschlossen_von)}",
                    f"{datum_de(p.geoeffnet_am.date())} "
                    f"{maskiere(p.geoeffnet_von or '')}"
                    if p.geoeffnet_am
                    else "—",
                    maskiere(p.grund) if p.grund else None,
                ]
                for p in perioden
            ],
        )
    )
    d(
        "Ein festgeschriebener Zeitraum nimmt keine Buchung an; geöffnet wird nur mit "
        "Begründung, protokolliert im Abschlussprotokoll und im Journal. Einzige "
        "Ausnahme: Eröffnungsbuchungen (EB-Werte) des Saldovortrags (accounti "
        "abschluss vortrag) und des ersten Eröffnungssaldos — nur neu angelegt, nur "
        "am 01.01., ohne Steuer, Belegnummer EB-JJJJ, eine Seite ein "
        "Saldenvortragskonto, die andere ein Bestandskonto, kein Storno. Sie "
        "tragen die Schlussbilanz des Vorjahres vor, ändern "
        "weder Verkehrszahlen noch Umsatzsteuer-Voranmeldung des Januars und stehen "
        "wie jede Buchung im Journal; die Sperre des Geschäftsjahres gilt für sie "
        "weiter. Eine Eingangsrechnung zu einem festgeschriebenen Monat wird mit "
        f"accounti opos verbuchen --buchungsdatum in einen offenen Monat {ziel} "
        "gebucht (Vorsteuer nach § 15 Abs. 1 Nr. 1 UStG).",
        "",
    )


def _steuer(d: _Doku) -> None:
    from accounti.elster.konfiguration import lade_elster

    d("### 2.7 Steuer und Export", "")
    elster = d.lade(lade_elster, "elster")
    if elster is not None:
        d(
            f"ELSTER: Übermittler {elster.uebermittler}, eigene Hersteller-ID "
            f"eingerichtet: {_ja(elster.hersteller_id)}; Abgabe nur nach Freigabe "
            "durch einen Menschen, Übermittlungsprotokoll nur anfügbar.",
            "",
        )
    d(
        "DATEV: Buchungsstapel (EXTF) nur aus freigegebenen Buchungen; exportierte "
        "Buchungen werden als exportiert vermerkt, der Export (Datei, SHA-256) steht "
        "im Journal.",
        "",
    )


# --- 3 Technische Systemdokumentation ----------------------------------------------


def _technik(d: _Doku) -> None:
    from accounti.pruefung.journal import lade_journal, pruefe_journal

    d("## 3 Technische Systemdokumentation", "")
    p = pruefe_journal(d.s)
    if p.vorhanden:
        stand = "in Ordnung" if p.in_ordnung else f"{len(p.befunde)} Befunde"
        d(
            f"- **Journal:** {p.anzahl} Einträge, Kopf Nr. {p.kopf_nr} "
            f"(SHA-256 {p.kopf_hash[:16]}…), Prüfung heute: {stand}. Nur anfügbar "
            "(ORM-Sperre"
            + (", SQLite-Trigger" if d.dialekt == "sqlite" else "")
            + "), jeder Eintrag per SHA-256 an seinen Vorgänger gekettet; "
            "accounti journal pruefen gleicht zusätzlich Buchungen, Belege und "
            "Sperren mit dem Journal ab.",
        )
        vorgaenge: dict[str, int] = {}
        for e in lade_journal(d.s):
            vorgaenge[e.vorgang] = vorgaenge.get(e.vorgang, 0) + 1
        d(
            "- **Vorgänge im Journal:** "
            + (
                ", ".join(f"{maskiere(k)} {v}" for k, v in sorted(vorgaenge.items()))
                or "keine"
            ),
        )
    else:
        d("- **Journal:** in dieser Datenbank nicht angelegt.")
    d(
        "- **Weitere Protokolle mit Hash-Kette:** USt-IdNr.-Bestätigungen, "
        "Abschlussprotokoll, Steuermeldungen, festgeschriebene Kontoauszüge; "
        "Zahlungslauf- und Aufgabenverlauf nur anfügbar.",
        f"- **Verschlüsselung:** Bank- und Kanalzugänge, Zertifikats-PIN mit AES-GCM; "
        "Schlüssel ACCOUNTI_SCHLUESSEL gesetzt: "
        f"{_ja(os.environ.get('ACCOUNTI_SCHLUESSEL'))}.",
        "- **Datenschutz:** LLM-Anfragen enthalten nur maskierte Daten; OCR lokal.",
        "",
    )


# --- 4 Betriebsdokumentation ----------------------------------------------------


def _betrieb(d: _Doku, archiv: Path | None, vorgaenger: list[Journaleintrag]) -> None:
    from accounti.db.tabellen import BelegRow

    d("## 4 Betriebsdokumentation", "")
    sicherungsschluessel = os.environ.get(
        "ACCOUNTI_SICHERUNG_SCHLUESSEL"
    ) or os.environ.get("ACCOUNTI_SCHLUESSEL")
    bis = d.s.execute(
        select(func.min(BelegRow.aufbewahren_bis), func.max(BelegRow.aufbewahren_bis))
    ).one()
    d(
        f"- **Belegarchiv:** {_frei(archiv) if archiv else 'nicht angegeben'}; "
        f"Aufbewahrungsfristen im Bestand {datum_de(bis[0])} bis {datum_de(bis[1])}.",
        "- **Datensicherung:** accounti sicherung erstellen sichert Datenbank und "
        "Belegarchiv in einer Datei, verschlüsselt (AES-256-GCM, Schlüssel "
        "ACCOUNTI_SICHERUNG_SCHLUESSEL bzw. ACCOUNTI_SCHLUESSEL, gesetzt: "
        f"{_ja(sicherungsschluessel)}); accounti sicherung pruefen prüft jede Datei "
        "gegen ihr Manifest, wiederhergestellt wird nur in eine leere Umgebung. "
        "Turnus, Aufbewahrungsort und Wiederherstellungstests legt der Betrieb fest "
        "und ergänzt sie hier.",
        "- **Geplante Läufe:** accounti betrieb lauf (im Docker-Setup der Dienst "
        "lauf) startet je Gesellschaft im Intervall accounti bank lauf und accounti "
        "aufgaben lauf; ohne ihn Cron/Timer des Betriebs. Laufsperre: je Datenbank "
        "läuft jede Art höchstens einmal zugleich — bank (bank lauf und seine "
        "Schritte, classify, opos zuordnen, bank abgleich, opos verbuchen, periode "
        "schliessen) und aufgaben (aufgaben lauf, nachfordern); ein zweiter Lauf "
        "wartet nicht, er endet mit einer Meldung.",
        "",
        "### Änderungshistorie dieser Dokumentation",
        "",
    )
    d(
        *_tabelle(
            ["Journal-Nr.", "Datum", "Stichtag", "Person", "Fassung (SHA-256)"],
            [
                [
                    e.nr,
                    datum_de(e.zeitpunkt.date()),
                    _stichtag_der_fassung(e),
                    maskiere(e.person),
                    maskiere((e.bezug or "")[:16]),
                ]
                for e in vorgaenger
            ],
        )
    )


def _stichtag_der_fassung(e: Journaleintrag) -> str:
    """Der Stichtag einer früheren Fassung (seit 10c P4c im Journal; davor „—“)."""
    try:
        wert = json.loads(e.nachher or "{}").get("stichtag")
        return datum_de(date.fromisoformat(wert)) if isinstance(wert, str) else "—"
    except (ValueError, AttributeError):
        return "—"


# --- Anhang: Änderungen der Einstellungen (A51, AK34, D6, G-M4) --------------------


def _wert(wert: object, feld: str) -> str:
    """Ein Wert des Anhangs: JSON in Normalform, ohne Zugangsdaten — Werte unter
    Schlüsseln, die nach Geheimnis klingen, als ``***``, Adressen ohne Passwort (wie
    ``einstellungen export``); Steuerzeichen sichtbar (``maskiere``)."""
    from accounti.einstellungen.export import geschwaerzt_im_feld
    from accounti.einstellungen.leser import normalform

    if wert is None:
        return "—"
    text = json.dumps(
        normalform(geschwaerzt_im_feld(feld, wert)), ensure_ascii=False, default=str
    )
    return maskiere(text)


def _anhang(d: _Doku) -> None:
    from accounti.einstellungen.dienst import VORGANG_STANDARDS
    from accounti.einstellungen.verlauf import verlauf
    from accounti.pruefung.journal import journal_vorhanden, lade_journal

    d("## Anhang: Änderungen der Einstellungen", "")
    d(
        f"Versionen der Einstellungen in der Datenbank bis zum Stichtag "
        f"{datum_de(d.stand)} — nur anfügend, mit Person, Grund und Hash-Kette je "
        "Abschnitt; je Version die geänderten Felder (Version 1: ihr ganzer Inhalt), "
        "ohne Geheimnisse (Werte unter Schlüsseln, die nach Geheimnis klingen, und "
        "Passwörter in Adressen als ***). Geänderte Standards des Programms (Journal "
        "einstellung_standards) stehen als „Standard (Programmstand)“. Vor der ersten "
        "Version eines Abschnitts galt die Konfigurationsdatei bzw. der Standard — "
        "die Datei hat keinen eigenen Verlauf, ihre Änderungen stehen nicht hier; "
        "einen nachvollziehbaren Ausgangsstand hält accounti einstellungen uebernehmen "
        '--aus-datei --grund "Ausgangsstand" fest. Legt die Datei heute einen '
        "Abschnitt fest (einstellungen.quelle: datei bzw. einstellungen.festgelegt), "
        "zeigt dieses Dokument für ihn den heutigen Stand der Datei, auch wenn hier "
        "Versionen bis zum Stichtag stehen — seit wann die Datei ihn festlegt, hält "
        "accounti nicht fest; die Quelle je Abschnitt (Abschnitt 1) kennzeichnet "
        "solche Abschnitte.",
        "",
    )
    zeilen: list[tuple[datetime, list[object]]] = []
    verbindung = d.s.connection()
    if sql_inspect(verbindung).has_table("einstellungen"):
        for v in verlauf(d.s, bis=d.stichtag):
            kopf: list[object] = [
                f"{v.erstellt_am:%d.%m.%Y %H:%M}",
                f"{v.abschnitt} v{v.version}",
            ]
            schluss: list[object] = [
                maskiere(v.person),
                maskiere(v.grund),
                maskiere(v.quelle),
                f"Antrag {v.antrag_id}" if v.antrag_id is not None else None,
            ]
            # der Feldname ist Freitext: Schlüssel wie Rollennamen nimmt der Dienst
            # frei an (Prüfung P4c verhalten-4)
            aenderungen = [
                [maskiere(a.feld), f"{_wert(a.alt, a.feld)} → {_wert(a.neu, a.feld)}"]
                for a in v.aenderungen
            ] or [["—", "keine Feldänderung (Geheimnisse stehen nicht hier)"]]
            for feld_und_wert in aenderungen:
                zeilen.append((v.erstellt_am, [*kopf, *feld_und_wert, *schluss]))
    ausgang: dict[date, list[str]] = {}
    if journal_vorhanden(verbindung):
        bekannt: set[str] = set()
        for e in lade_journal(d.s, bis=d.stand, vorgang=VORGANG_STANDARDS):
            if e.objekt_id not in bekannt:
                # der erste Eintrag eines Abschnitts hält seine Standards fest — kein
                # Wechsel; die Werte stehen im Journal
                bekannt.add(e.objekt_id)
                ausgang.setdefault(e.zeitpunkt.date(), []).append(e.objekt_id)
                continue
            vorher = json.loads(e.vorher or "{}")
            for feld, neu in sorted(json.loads(e.nachher or "{}").items()):
                zeilen.append(
                    (
                        e.zeitpunkt,
                        [
                            f"{e.zeitpunkt:%d.%m.%Y %H:%M}",
                            maskiere(e.objekt_id),
                            maskiere(feld),
                            f"{_wert(vorher.get(feld), feld)} → {_wert(neu, feld)}",
                            maskiere(e.person),
                            maskiere(e.grund or ""),
                            "Standard (Programmstand)",
                            None,
                        ],
                    )
                )
    zeilen.sort(key=lambda z: z[0])  # stabil: je Zeitpunkt Abschnitt, Version, Feld
    d(
        *_tabelle(
            [
                "Datum",
                "Abschnitt",
                "Feld",
                "alt → neu",
                "Person",
                "Grund",
                "Quelle",
                "Antrag",
            ],
            [z for _, z in zeilen],
        )
    )
    if ausgang:
        d(
            "Ausgangsstand der Standards festgehalten (Werte im Journal, Vorgang "
            "einstellung_standards): "
            + "; ".join(
                f"{datum_de(tag)}: {', '.join(sorted(map(maskiere, abschnitte)))}"
                for tag, abschnitte in sorted(ausgang.items())
            )
            + ".",
            "",
        )


def pruefe_stichtag(stand: date, heute: date | None = None) -> None:
    """Ein Stichtag nach heute beschriebe einen Stand, den es noch nicht gibt —
    ``ValueError`` statt eines Dokuments mit heutigen Werten unter künftigem Datum."""
    heute = heute or date.today()
    if stand > heute:
        msg = (
            f"Stichtag {datum_de(stand)} liegt in der Zukunft — die "
            "Verfahrensdokumentation beschreibt einen Stand, der schon gilt (höchstens "
            f"heute, {datum_de(heute)})"
        )
        raise ValueError(msg)


def erzeuge(
    session: Session,
    config: str | Path = STANDARD_PFAD,
    *,
    db_url: str | None = None,
    archiv: str | Path | None = None,
    stand: date | None = None,
    system_db: str | None = None,
    gesellschaft: str | None = None,
) -> str:
    """Die Verfahrensdokumentation als Markdown — aus dem Systemzustand.

    ``stand``: der Stichtag (Standard heute, nie nach heute — ``ValueError``). Die
    Einstellungen gelten mit den Versionen der Datenbank der Sitzung bis zum Ende des
    Stichtags, auch ohne ``db_url`` (N2) und unter dem Stand eines Befehls (dessen
    Grenzen bleiben, D5); das Datenbanksystem kommt ebenso aus der Sitzung.
    ``db_url``: Adresse der Sitzung — nur, um eine gleiche ``system_db`` zu erkennen.
    ``system_db``: Datenbank mit Benutzern und Rollen (Registry bzw.
    ``ACCOUNTI_SYSTEM_DB``); ohne Angabe die Datenbank der Sitzung.
    ``gesellschaft``: nur Benutzer mit Rollen in dieser Gesellschaft."""
    from accounti.einstellungen.leser import DatenbankQuelle, zum_stichtag

    d = _Doku(session, Path(config), db_url, system_db, gesellschaft)
    d.stand = stand or d.heute
    pruefe_stichtag(d.stand, d.heute)
    bindung = session.get_bind()
    engine = bindung if isinstance(bindung, Engine) else bindung.engine
    with zum_stichtag(DatenbankQuelle(engine=engine), d.stichtag):
        return _erzeuge(d, archiv)


def _erzeuge(d: _Doku, archiv: str | Path | None) -> str:
    from accounti.pruefung.journal import lade_journal

    name = d.abschnitt("mandant").get("name") or "nicht eingerichtet"
    d(
        f"# Verfahrensdokumentation — {_frei(name)}",
        "",
        f"Stand: {datum_de(d.stand)} · erzeugt von accounti {__version__} aus dem "
        f"eingerichteten System (Konfiguration {_frei(d.config)}). Gliederung nach "
        "GoBD Rz. 151 ff.; Abschnitte ohne Angabe bitte vom Betrieb ergänzen.",
        "",
    )
    d.uebergangen = _uebergangen(d)
    if d.stand < d.heute:
        uebergangen = ", ".join(
            f"{name} (Version {version})" for name, version in d.uebergangen.items()
        )
        d(
            f"> **Stichtag {datum_de(d.stand)}, erzeugt am {datum_de(d.heute)}:** "
            "Einstellungen zum Stichtag; Benutzer, Rollen und Mengenangaben nach "
            "heutigem Stand der Datenbank — ebenso Bankkonten, gelernte Regeln, "
            "Festschreibungen und Journal; Abschnitte aus der Konfigurationsdatei und "
            "die Regeldatei zeigen deren heutigen Stand (sie haben keinen eigenen "
            "Verlauf)."
            + (
                " Das gilt auch für Abschnitte, die die Datei heute festlegt, obwohl "
                f"zum Stichtag eine Datenbank-Version vorlag: {uebergangen} — seit "
                "wann die Datei sie festlegt, hält accounti nicht fest (Versionen im "
                "Anhang)."
                if uebergangen
                else ""
            ),
            "",
        )
    _allgemein(d)
    d("## 2 Anwenderdokumentation", "")
    for abschnitt in (
        _belegeingang,
        _bank,
        _kontierung,
        _freigabe,
        _pruefung,
        _perioden,
        _steuer,
    ):
        abschnitt(d)
    _technik(d)
    vorgaenger = lade_journal(d.s, vorgang=VORGANG)
    _betrieb(d, Path(archiv) if archiv else None, vorgaenger)
    _anhang(d)
    return "\n".join(d.zeilen).rstrip() + "\n"


def fassung(markdown: str) -> str:
    return hashlib.sha256(markdown.encode("utf-8")).hexdigest()


def vermerke(
    session: Session,
    markdown: str,
    datei: str | None,
    *,
    stichtag: date | None = None,
) -> Journaleintrag | None:
    """Die erzeugte Fassung ins Journal (Änderungshistorie, GoBD Rz. 154) — mit ihrem
    Stichtag (A51)."""
    from accounti.pruefung.journal import schreibe

    hash_ = fassung(markdown)
    nachher: dict[str, Any] = {
        "datei": datei,
        "sha256": hash_,
        "zeilen": markdown.count("\n"),
    }
    if stichtag is not None:
        nachher["stichtag"] = stichtag.isoformat()
    return schreibe(
        session,
        VORGANG,
        "verfahrensdoku",
        hash_[:16],
        nachher=nachher,
        bezug=hash_,
    )


def als_pdf(markdown: str, ziel: str | Path) -> Path:
    """Einfache PDF-Fassung (fpdf2, Liberation Sans wie E-Rechnung und Mahnung).

    Zeilen nur an ``\\n`` getrennt — wie das Markdown, dessen SHA-256 im Journal steht;
    ``str.splitlines`` trennte auch an U+2028, NEL oder ``\\r`` in einem Wert, und
    „# …“ dahinter würde eine Überschrift (Prüfung P4c sicher-4)."""
    from fpdf import FPDF

    schriften = Path(__file__).resolve().parent.parent / "erechnung" / "schriften"
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_font("Sans", "", str(schriften / "LiberationSans-Regular.ttf"))
    pdf.add_font("Sans", "B", str(schriften / "LiberationSans-Bold.ttf"))
    pdf.add_page()
    breite = pdf.w - pdf.l_margin - pdf.r_margin
    for zeile in markdown.removesuffix("\n").split("\n"):
        text = zeile.replace("**", "").replace("_(keine)_", "(keine)")
        if zeile.startswith("# "):
            pdf.set_font("Sans", "B", 15)
            pdf.multi_cell(breite, 8, text[2:])
        elif zeile.startswith("## "):
            pdf.set_font("Sans", "B", 12)
            pdf.ln(2)
            pdf.multi_cell(breite, 7, text[3:])
        elif zeile.startswith("### "):
            pdf.set_font("Sans", "B", 10)
            pdf.multi_cell(breite, 6, text[4:])
        elif zeile.startswith("|---") or zeile.startswith("|-"):
            continue
        elif zeile.startswith("|"):
            pdf.set_font("Sans", "", 8)
            zellen = _zellen(zeile)
            pdf.multi_cell(breite, 4.5, "  ·  ".join(zellen))
        elif zeile.startswith("- "):
            pdf.set_font("Sans", "", 9)
            pdf.multi_cell(breite, 5, "• " + text[2:])
        elif zeile.strip():
            pdf.set_font("Sans", "", 9)
            pdf.multi_cell(breite, 5, text.lstrip("> "))
        else:
            pdf.ln(2)
    ziel = Path(ziel)
    pdf.output(str(ziel))
    return ziel
