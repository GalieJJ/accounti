"""Ablauf der Umsatzsteuer-Voranmeldung: vorbereiten → freigeben → übermitteln.

Vorbereiten heißt: Kennziffern aus den Buchungen ermitteln (``steuer.kennziffern``)
und plausibilisieren (``steuer.plausibilitaet``) — mit den Daten aus der Datenbank
(Kontakte, offene Posten, USt-IdNr.-Protokoll) und der Konfiguration.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from accounti import __version__
from accounti.anzeige import betrag_de
from accounti.belege.archiv import BelegArchiv
from accounti.db.repo_elster import (
    lade_beleg_kontakte,
    lade_beleg_partner,
    lade_belegeingang,
    lade_freigaben,
    lade_uebermittlungen,
)
from accounti.db.repository import (
    lade_bankkonten,
    lade_buchungen,
    lade_kontakte,
    lade_posten,
)
from accounti.einstellungen.leser import (
    EinstellungenNichtLesbar,
    EinstellungsquelleFehlt,
)
from accounti.elster.datensatz import (
    TEST_HERSTELLER_ID,
    TESTMERKER,
    Absender,
    Kopf,
    datenart_version,
    pruefe_datensatz,
    ustva_xml,
)
from accounti.elster.freigabe import FreigabeError, offene_freigabe, ustva_inhalt
from accounti.elster.konfiguration import (
    ElsterEinstellungen,
    KonfigurationError,
    bereiche,
    lade_elster,
    lade_mandant,
    lade_oss,
)
from accounti.elster.protokoll import neuer_eintrag, protokolliere
from accounti.elster.steuernummer import SteuernummerError, elster_steuernummer
from accounti.elster.uebermittlung import Ergebnis, Uebermittler, UebermittlungError
from accounti.konfiguration import Buchhaltung, lade_buchhaltung, lade_ustid_pruefung
from accounti.kontakte.ustid import Bewertung, aktuelle_bestaetigung
from accounti.models import Buchungssatz, Kontakt
from accounti.models.elster import Meldeart, Modus, Uebermittlung
from accounti.steuer.kennziffern import Ermittlung, Kontenplan, ermittle
from accounti.steuer.plausibilitaet import (
    Befund,
    Schwellen,
    Schweregrad,
    freigabe_gesperrt,
    offene_befunde,
    plausibilisiere,
    ustid_befunde,
)
from accounti.steuer.voranmeldung import UStVoranmeldung
from accounti.steuer.zeitraum import Zeitraum
from accounti.steuer.zusammenfassende_meldung import (
    ZusammenfassendeMeldung,
    erstelle_zm,
)

LOG = logging.getLogger("accounti.elster")

# „accounti einstellungen pruefen“ nennt ungültige Werte, aber keine fehlende oder
# defekte Kontenrahmen-Datei — die nennt „accounti pruefen“ (Gesamtprüfung P2, N-3)
PRUEFREGELN_EINSTELLUNGEN = (
    "Prüfregeln (Baustein 7) nicht gelaufen: Einstellungen ungültig — accounti "
    "einstellungen pruefen, sonst accounti pruefen"
)


def kontenplan(
    buchhaltung: Buchhaltung,
    einstellungen: ElsterEinstellungen,
    bank_sachkonten: set[str] | None = None,
) -> Kontenplan:
    return Kontenplan(
        kontenrahmen=buchhaltung.kontenrahmen.upper(),
        debitoren=(buchhaltung.debitoren_von, buchhaltung.debitoren_bis),
        kreditoren=(buchhaltung.kreditoren_von, buchhaltung.kreditoren_bis),
        geldkonten=frozenset({buchhaltung.bank_konto, *(bank_sachkonten or set())}),
        steuerrelevant=bereiche(einstellungen.steuerrelevante_konten),
        kennziffern_konten=dict(einstellungen.kennziffern_konten),
        ohne_kennziffer=frozenset(einstellungen.konten_ohne_kennziffer),
    )


@dataclass
class Vorbereitung:
    zeitraum: Zeitraum
    ermittlung: Ermittlung
    befunde: list[Befund]

    @property
    def voranmeldung(self) -> UStVoranmeldung:
        return self.ermittlung.voranmeldung

    @property
    def gesperrt(self) -> bool:
        return freigabe_gesperrt(self.befunde)

    @property
    def fehler(self) -> list[Befund]:
        return [b for b in self.befunde if b.schweregrad is Schweregrad.FEHLER]


def _zeitraum_befunde(
    zeitraum: Zeitraum,
    einst: ElsterEinstellungen,
    heute: date | None = None,
    test: bool = False,
) -> list[Befund]:
    befunde = []
    # Periodenwert (Baustein 10c P4): der Zeitraum des Kalenderjahres der Meldung
    erwartet = einst.voranmeldungszeitraum_fuer(zeitraum.jahr)
    if zeitraum.art != erwartet:
        text = (
            f"{zeitraum} ist kein Voranmeldungszeitraum: elster.voranmeldungszeitraum "
            f"ist {zeitraum.jahr} „{erwartet}“"
        )
        befunde.append(Befund("zeitraum", Schweregrad.FEHLER, text))
    heute = heute or date.today()
    if zeitraum.bis >= heute:
        # § 18 Abs. 1 S. 1 UStG: abzugeben nach Ablauf des Voranmeldungszeitraums —
        # vorher fehlen Buchungen; im Testmodus nur ein Hinweis auf vorläufige Werte
        text = (
            f"Zeitraum {zeitraum} ist noch nicht abgelaufen (endet am "
            f"{zeitraum.bis:%d.%m.%Y}) — abgegeben wird nach seinem Ablauf "
            "(§ 18 Abs. 1 UStG), die Werte sind vorläufig"
        )
        schwere = Schweregrad.WARNUNG if test else Schweregrad.FEHLER
        befunde.append(Befund("zeitraum_laufend", schwere, text))
    return befunde


def abgabe_befunde(session: Session, e: Ermittlung) -> list[Befund]:
    """``abgegeben_abweichend``: Die zuletzt abgegebene Voranmeldung des Zeitraums
    passt nicht mehr zu den Buchungen (Korrektur oder Storno danach) — eine
    berichtigte Anmeldung ist abzugeben, wenn die Zahllast steigt (§ 153 Abs. 1 AO,
    § 18 Abs. 1 UStG), sonst möglich."""
    zeitraum = str(e.zeitraum)
    abgaben = [
        u
        for u in lade_uebermittlungen(session, Meldeart.USTVA, zeitraum, Modus.ECHT)
        if u.erfolgreich
    ]
    if not abgaben:
        return []
    letzte = abgaben[-1]
    alt: dict[int, Decimal] | None = None
    if letzte.freigabe_id is not None:
        for f in lade_freigaben(session, Meldeart.USTVA, zeitraum):
            if f.id == letzte.freigabe_id:
                alt = {int(k): Decimal(v) for k, v in json.loads(f.werte).items()}
    jetzt = e.voranmeldung.formularwerte()
    if alt is None:  # Abgabe ohne gespeicherte Werte: nur die Zahllast vergleichen
        alt = {83: letzte.betrag} if letzte.betrag is not None else {}
        jetzt = {83: jetzt[83]}
    alt.pop(10, None)
    jetzt.pop(10, None)
    geaendert = [
        kz
        for kz in sorted(set(alt) | set(jetzt))
        if alt.get(kz, Decimal(0)) != jetzt.get(kz, Decimal(0))
    ]
    if not geaendert:
        return []
    freigeben = f"accounti ustva freigeben --period {zeitraum}; Kz 10"
    # § 153 Abs. 1 Nr. 1 AO verlangt die Berichtigung, wenn die Erklärung zu einer
    # Verkürzung führen kann — nur, wenn die Zahllast steigt; sonst ist sie möglich
    # (wie die Hinweise der Verbuchung, Nachprüfung 6 E, merge)
    if jetzt.get(83, Decimal(0)) > alt.get(83, Decimal(0)):
        weiter = (
            f"berichtigte Voranmeldung freigeben und abgeben ({freigeben}) — Pflicht "
            "nach § 153 Abs. 1 AO, die Zahllast steigt"
        )
    else:
        weiter = (
            f"eine berichtigte Voranmeldung stellt das richtig ({freigeben}), sonst "
            "die Jahreserklärung — keine Pflicht nach § 153 Abs. 1 AO, die Zahllast "
            "steigt nicht"
        )
    text = (
        f"Die Voranmeldung {zeitraum} ist am {letzte.zeitpunkt:%d.%m.%Y} abgegeben "
        f"(Kz 83 {betrag_de(alt.get(83))} €), die Buchungen ergeben inzwischen "
        f"Kz 83 {betrag_de(jetzt.get(83))} € (geändert: Kz "
        f"{', '.join(str(kz) for kz in geaendert)}) — {weiter}"
    )
    return [Befund("abgegeben_abweichend", Schweregrad.WARNUNG, text)]


def marktplatz_befunde(session: Session, zeitraum: Zeitraum) -> list[Befund]:
    """Offene Fehler-Befunde von Marktplatz-Abrechnungen des Zeitraums — z.B. eine
    Auszahlung, die eine Regel schon als Erlös gebucht hat (Erlös doppelt) — und die
    Warnung „vielleicht gebucht“ (``auszahlung.warnt_voranmeldung``) als Warnung; den
    Hinweis „vielleicht gebucht“ (mit ``bank_stichworte``) als Hinweis, nicht
    sperrend (``auszahlung.hinweis_voranmeldung``, Nachprüfung 7 E, N2).

    Maßgeblich ist der Zeitraum der Abrechnung; eine schon gebuchte Auszahlung
    (``auszahlung_anderweitig_gebucht``) zählt dagegen im Zeitraum der Bankbuchung —
    nur dort steht der doppelte Erlös (``auszahlung.bankdaten``; nennt der Befund
    mehrere Umsätze, weil nicht zu entscheiden ist, welcher die Auszahlung ist, in
    jedem ihrer Zeiträume)."""
    from accounti.db.repo_integrationen import lade_abrechnungen
    from accounti.integrationen.auszahlung import (
        bankdaten,
        hinweis_voranmeldung,
        warnt_voranmeldung,
    )
    from accounti.integrationen.buchung import ANZEIGE

    befunde = []
    for a in lade_abrechnungen(session):
        im_zeitraum = not (a.bis < zeitraum.von or a.von > zeitraum.bis)
        for b in a.offene_befunde:
            if warnt_voranmeldung(b):
                schwere, was, tun = Schweregrad.WARNUNG, "Befund", "klären"
            elif hinweis_voranmeldung(b):
                schwere, was, tun = Schweregrad.HINWEIS, "Hinweis", "prüfen"
            else:
                continue
            tage = bankdaten(b)
            if not (
                any(zeitraum.von <= tag <= zeitraum.bis for tag in tage)
                if tage
                else im_zeitraum
            ):
                continue
            markt = ANZEIGE.get(a.marktplatz, a.marktplatz)
            text = (
                f"Marktplatz {markt} {a.nummer} ({a.von:%d.%m.}–{a.bis:%d.%m.%Y}) hat "
                f"einen offenen {was} {b.code}: {b.text} — vor der Abgabe {tun} "
                "(accounti marktplatz zeigen …)"
            )
            befunde.append(Befund("marktplatz", schwere, text))
    return befunde


def pruef_befunde(
    session: Session,
    zeitraum: Zeitraum,
    buchhaltung: Buchhaltung,
    konfiguration: str | Path,
    heute: date | None = None,
) -> list[Befund]:
    """Prüfregeln aus Baustein 7 über den Zeitraum: ihre Fehler als Warnung (gesehen
    haben, nicht sperren — die Voranmeldung sperrt nur, was ihre Werte betrifft), der
    Rest als ein Hinweis mit der Zahl. Stichtag der Regeln ist ``heute`` (die Uhr des
    Aufrufers, P2 T10), sonst das Tagesdatum.

    Auch eine Regel, die abbricht, sperrt nicht (B22; Gesamtprüfung P2, FA-2, SI-3):
    Jede Ausnahme wird eine Warnung mit ihrem Typnamen, ohne Meldung; ungültige
    Einstellungen ergeben überall denselben festen Text (FA-4, SI-6). Weiter fliegen
    nur Fehler der Datenbank (die Sitzung kann unbrauchbar sein; gesperrt: 503) und
    nicht lesbare Einstellungen (fail-closed)."""
    from accounti.konfiguration import lade_eigene_firma
    from accounti.models.pruefung import Schwere
    from accounti.pruefung.einstellungen import lade_pruefung
    from accounti.pruefung.regeln import Kontext as PruefKontext
    from accounti.pruefung.regeln import PruefungError, fuehre_regeln_aus

    try:
        einstellungen = lade_pruefung(konfiguration)
        ordner = Path(einstellungen.archiv)
        k = PruefKontext(
            session,
            einstellungen,
            buchhaltung,
            heute or date.today(),
            zeitraum.von,
            zeitraum.bis,
            firma=lade_eigene_firma(konfiguration),
            archiv=BelegArchiv(ordner) if ordner.is_dir() else None,
        )
        bericht = fuehre_regeln_aus(k)
    except PruefungError as fehler:
        text = f"Prüfregeln (Baustein 7) nicht gelaufen: {fehler}"
        return [Befund("pruefung", Schweregrad.WARNUNG, text)]
    except KonfigurationError as fehler:
        # nennt Serverpfad und Feld: nie in Karte, Hinweise oder JSON (FA-4, SI-6)
        LOG.warning("Prüfregeln nicht gelaufen (%s)", type(fehler).__name__)
        return [Befund("pruefung", Schweregrad.WARNUNG, PRUEFREGELN_EINSTELLUNGEN)]
    except (SQLAlchemyError, EinstellungenNichtLesbar, EinstellungsquelleFehlt):
        raise
    except Exception as fehler:  # noqa: BLE001 - die Prüfregeln sperren nie (B22)
        LOG.warning("Prüfregeln nicht gelaufen (%s)", type(fehler).__name__)
        text = f"Prüfregeln (Baustein 7) nicht gelaufen ({type(fehler).__name__})"
        return [Befund("pruefung", Schweregrad.WARNUNG, text)]
    befunde = [
        Befund("pruefung", Schweregrad.WARNUNG, f"Prüfbefund {b.regel}: {b.text}")
        for b in bericht.befunde
        if b.schwere is Schwere.FEHLER
    ]
    rest = sum(1 for b in bericht.befunde if b.schwere is not Schwere.FEHLER)
    if rest:
        text = (
            f"{rest} weitere Prüfbefunde (Warnung, Hinweis) im Zeitraum — accounti "
            f"pruefen --period {zeitraum}"
        )
        befunde.append(Befund("pruefung", Schweregrad.HINWEIS, text))
    return befunde


class _Daten:
    """Einmal geladen, mehrfach ermittelt (Zeitraum, Vorperiode, Vorjahr)."""

    def __init__(
        self,
        session: Session,
        buchhaltung: Buchhaltung,
        einstellungen: ElsterEinstellungen,
    ) -> None:
        self.buchungen: list[Buchungssatz] = lade_buchungen(session)
        self.kontakte: list[Kontakt] = lade_kontakte(session)
        # Kontakt am Beleg (z. B. direkt über die Bank bezahlt), der offene Posten
        # geht vor
        self.beleg_kontakte = lade_beleg_kontakte(session)
        self.beleg_kontakte.update(
            {p.beleg_id: p.kontakt_id for p in lade_posten(session)}
        )
        # Abnehmer laut Rechnung: ZM und USt-IdNr.-Prüfung je Rechnung, nicht je Kontakt
        self.beleg_partner = lade_beleg_partner(session)
        self.belegeingang = lade_belegeingang(session)
        bank = {k.sachkonto for k in lade_bankkonten(session)}
        self.plan = kontenplan(buchhaltung, einstellungen, bank)

    def ermittle(self, zeitraum: Zeitraum) -> Ermittlung:
        return ermittle(
            self.buchungen,
            zeitraum,
            self.plan,
            self.kontakte,
            self.beleg_kontakte,
            self.beleg_partner,
        )

    def vergleich(self, zeitraum: Zeitraum) -> UStVoranmeldung | None:
        e = self.ermittle(zeitraum)
        return e.voranmeldung if e.zugeordnet else None


def bereite_vor(
    session: Session,
    zeitraum: Zeitraum,
    *,
    buchhaltung: Buchhaltung,
    einstellungen: ElsterEinstellungen,
    ustid_max_alter_tage: int = 30,
    oss_aktiv: bool = False,
    konfiguration: str | Path | None = None,
    test: bool = False,
    heute: date | None = None,
    daten: _Daten | None = None,
) -> Vorbereitung:
    """Kennziffern und Befunde eines Voranmeldungszeitraums.

    Wurde der Zeitraum schon einmal erfolgreich abgegeben, ist die neue Anmeldung eine
    berichtigte (Kz 10) — sie tritt neben die alte; weichen die Buchungen von der
    abgegebenen ab, sagt es ``abgegeben_abweichend``. Mit ``konfiguration`` laufen
    die Prüfregeln aus Baustein 7 über den Zeitraum mit. ``test``: ein noch nicht
    abgelaufener Zeitraum ist nur eine Warnung (Testmodus). ``daten``: einmal geladene
    Grunddaten für mehrere Zeiträume (``vorbereitungen``), sonst frisch geladen.
    """
    if daten is None:
        daten = _Daten(session, buchhaltung, einstellungen)
    e = daten.ermittle(zeitraum)
    e.voranmeldung.berichtigt = abgegeben(session, Meldeart.USTVA, str(zeitraum))
    svz_befunde = _sondervorauszahlung(session, e, einstellungen)

    def bestaetigung(ust_id: str | None, stichtag: date) -> Bewertung:
        return aktuelle_bestaetigung(session, ust_id, stichtag, ustid_max_alter_tage)

    befunde = _zeitraum_befunde(zeitraum, einstellungen, heute, test) + svz_befunde
    weitere = abgabe_befunde(session, e) + marktplatz_befunde(session, zeitraum)
    if konfiguration is not None:
        weitere += pruef_befunde(session, zeitraum, buchhaltung, konfiguration, heute)
    else:
        weitere.append(
            Befund(
                "pruefung",
                Schweregrad.HINWEIS,
                "Prüfregeln (Baustein 7) hier nicht gelaufen — accounti pruefen "
                f"--period {zeitraum}",
            )
        )
    befunde += plausibilisiere(
        e,
        bestaetigung=bestaetigung,
        plan=daten.plan,
        kontakte=daten.kontakte,
        vorperiode=daten.vergleich(zeitraum.vorperiode()),
        vorjahr=daten.vergleich(zeitraum.vorjahr()),
        oss_aktiv=oss_aktiv,
        belegeingang=daten.belegeingang,
        schwellen=Schwellen(
            abweichung_prozent=einstellungen.abweichung_prozent,
            abweichung_mindestens=einstellungen.abweichung_mindestens,
        ),
        weitere=weitere,
    )
    rang = {Schweregrad.FEHLER: 0, Schweregrad.WARNUNG: 1, Schweregrad.HINWEIS: 2}
    return Vorbereitung(zeitraum, e, sorted(befunde, key=lambda b: rang[b.schweregrad]))


@dataclass(frozen=True)
class _Grundlage:
    """Die Konfiguration einer Vorbereitung — für alle Zeiträume dieselbe."""

    buchhaltung: Buchhaltung
    einstellungen: ElsterEinstellungen
    ustid_max_alter_tage: int

    @classmethod
    def lade(cls, pfad: str | Path) -> _Grundlage:
        return cls(
            lade_buchhaltung(pfad),
            lade_elster(pfad),
            lade_ustid_pruefung(pfad).max_alter_tage,
        )


def _vorbereite(
    session: Session,
    zeitraum: Zeitraum,
    pfad: str | Path,
    grundlage: _Grundlage,
    *,
    test: bool,
    heute: date | None,
    pruefregeln: bool,
    daten: _Daten | None = None,
) -> Vorbereitung:
    return bereite_vor(
        session,
        zeitraum,
        buchhaltung=grundlage.buchhaltung,
        einstellungen=grundlage.einstellungen,
        ustid_max_alter_tage=grundlage.ustid_max_alter_tage,
        oss_aktiv=lade_oss(pfad, zeitraum.von),  # OSS im Quartal des Zeitraums
        konfiguration=str(pfad) if pruefregeln else None,
        test=test,
        heute=heute,
        daten=daten,
    )


def lade_vorbereitung(
    session: Session,
    zeitraum: Zeitraum,
    pfad: str | Path,
    *,
    test: bool = False,
    heute: date | None = None,
    pruefregeln: bool = True,
) -> Vorbereitung:
    """Die eine Vorbereitung für CLI und Browser (P2 D8): Buchhaltung, Elster,
    USt-IdNr.-Prüfung und OSS des Quartals aus ``pfad``; mit ``pruefregeln`` laufen
    die Prüfregeln (Baustein 7) mit — ihre Fehler werden Warnungen und sperren nie
    (B22), daher ändert ``pruefregeln=False`` weder Werte noch Sperre. ``heute`` gilt
    bis in die Prüfregeln (T10)."""
    return _vorbereite(
        session,
        zeitraum,
        pfad,
        _Grundlage.lade(pfad),
        test=test,
        heute=heute,
        pruefregeln=pruefregeln,
    )


def vorbereitungen(
    session: Session,
    zeitraeume: Sequence[Zeitraum],
    pfad: str | Path,
    *,
    heute: date,
    pruefregeln: bool = True,
    ohne_pruefregeln: Collection[Zeitraum] = (),
) -> dict[Zeitraum, Vorbereitung]:
    """Wie ``lade_vorbereitung`` für mehrere Zeiträume — Konfiguration und
    Grunddaten (alle Buchungen, Kontakte, Posten) einmal geladen (P2 T2).
    ``ohne_pruefregeln``: Zeiträume, für die die Prüfregeln nicht laufen (auf
    ``/freigaben`` die schon freigegebenen, D22)."""
    grundlage = _Grundlage.lade(pfad)
    daten = _Daten(session, grundlage.buchhaltung, grundlage.einstellungen)
    return {
        z: _vorbereite(
            session,
            z,
            pfad,
            grundlage,
            test=False,
            heute=heute,
            pruefregeln=pruefregeln and z not in ohne_pruefregeln,
            daten=daten,
        )
        for z in zeitraeume
    }


def letzte_betraege(session: Session, art: Meldeart) -> dict[str, Decimal]:
    """Je Zeitraum der Betrag der zuletzt erfolgreich abgegebenen Anmeldung."""
    werte: dict[str, Decimal] = {}
    for u in lade_uebermittlungen(session, art, modus=Modus.ECHT):
        if u.erfolgreich and u.betrag is not None:
            werte[u.zeitraum] = u.betrag
    return werte


def festgesetzte_svz(
    session: Session, jahr: int, einstellungen: ElsterEinstellungen
) -> Decimal | None:
    """Sondervorauszahlung eines Jahres — die eine Quelle für Kz 39 im Dezember und
    für die Berechnung des Folgejahres: ``elster.sondervorauszahlung`` für genau
    dieses Jahr (festgesetzt, z. B. abweichend vom Finanzamt), sonst die zuletzt
    abgegebene Anmeldung im Protokoll."""
    if jahr in einstellungen.sondervorauszahlung:
        return einstellungen.sondervorauszahlung[jahr]
    return letzte_betraege(session, Meldeart.DAUERFRIST).get(str(jahr))


def _sondervorauszahlung(
    session: Session, e: Ermittlung, einstellungen: ElsterEinstellungen
) -> list[Befund]:
    """Kz 39 in der letzten Voranmeldung des Jahres (Monatszahler mit DFV)."""
    z = e.zeitraum
    if not (
        einstellungen.dauerfrist_fuer(z.jahr)
        and einstellungen.voranmeldungszeitraum_fuer(z.jahr) == "monat"
        and z.monat == 12
    ):
        return []
    svz = festgesetzte_svz(session, z.jahr, einstellungen)
    if svz is None:
        text = (
            f"Sondervorauszahlung {z.jahr} unbekannt — Kz 39 fehlt "
            f"(elster.sondervorauszahlung: {{{z.jahr}: …}} oder accounti ustva "
            "dauerfrist)"
        )
        return [Befund("sondervorauszahlung", Schweregrad.WARNUNG, text)]
    befunde = []
    angemeldet = letzte_betraege(session, Meldeart.DAUERFRIST).get(str(z.jahr))
    if angemeldet is not None and angemeldet != svz:
        text = (
            f"Sondervorauszahlung {z.jahr}: elster.sondervorauszahlung "
            f"{betrag_de(svz)} € weicht von der angemeldeten {betrag_de(angemeldet)} € "
            "ab — Kz 39 nimmt die Konfiguration (Festsetzung des Finanzamts?)"
        )
        befunde.append(Befund("sondervorauszahlung", Schweregrad.WARNUNG, text))
    if svz:
        e.voranmeldung.addiere(39, svz)
    return befunde


def abgegeben(session: Session, art: Meldeart, zeitraum: str) -> bool:
    """Gibt es für den Zeitraum schon eine erfolgreiche echte Abgabe?"""
    return any(
        u.erfolgreich for u in lade_uebermittlungen(session, art, zeitraum, Modus.ECHT)
    )


ATTRAPPE = "attrappe"


def hat_testlauf(session: Session, art: Meldeart, weg: str) -> bool:
    """Gab es für diese Meldeart schon einen erfolgreichen Prüf- oder Testfall-Lauf
    über denselben Weg (z. B. ERiC)? Spec 5: Testmodus ist der Default beim ersten
    Lauf eines Betriebs."""
    return any(
        u.erfolgreich and u.weg == weg and u.modus in (Modus.PRUEFUNG, Modus.TESTFALL)
        for u in lade_uebermittlungen(session, art)
    )


def pruefe_weg(modus: Modus, uebermittler: Uebermittler | None) -> None:
    """Darf dieser Lauf so stattfinden? Sonst ``UebermittlungError``.

    - Ohne Übermittler gibt es nur den Testmodus (interne Prüfung).
    - Die Attrappe gibt nie etwas ab — ein „echter“ Lauf über sie stünde sonst als
      Abgabe im unveränderbaren Protokoll (Berichtigung, Zahllast, Sondervorauszahlung
      bauen darauf auf).
    """
    if modus is Modus.PRUEFUNG:
        return
    if uebermittler is None:
        raise UebermittlungError("Kein Übermittler: ERiC ist nicht eingerichtet")
    if modus is Modus.ECHT and uebermittler.weg == ATTRAPPE:
        msg = (
            "Die Attrappe gibt nichts ab — echte Abgabe nur über ERiC; Probeläufe mit "
            "--test oder --testfall"
        )
        raise UebermittlungError(msg)


def _heute_in_deutschland() -> date:
    try:
        return datetime.now(ZoneInfo("Europe/Berlin")).date()
    except ZoneInfoNotFoundError:  # ohne Zeitzonendaten: Ortszeit des Servers
        return date.today()


def pruefe_sendejahr(jahr: int, modus: Modus, jetzt: datetime | None = None) -> None:
    """Daten eines Jahres gehen erst ab dem 1. Januar dieses Jahres an ELSTER.

    ELSTER gibt die Datenartversion eines neuen Anmeldungsjahres erst zum 01.01. frei;
    vorher übermittelte Daten (auch eine Dauerfristverlängerung) werden nicht
    verarbeitet und gelten als nicht abgegeben (ELSTER-Newsletter zu ERiC 45.2 vom
    30.11.2026). Der Testmodus sendet nichts und bleibt möglich. Ohne ``jetzt`` zählt
    der Kalendertag in Deutschland, nicht die Zeitzone des Servers (oft UTC).
    """
    if modus is Modus.PRUEFUNG:
        return
    heute = jetzt.date() if jetzt is not None else _heute_in_deutschland()
    beginn = date(jahr, 1, 1)
    if heute < beginn:
        msg = (
            f"Daten für {jahr} nimmt ELSTER erst ab dem {beginn:%d.%m.%Y} an — vorher "
            "übermittelt gelten sie als nicht abgegeben; bis dahin nur --test"
        )
        raise UebermittlungError(msg)


def pruefe_testlauf(
    session: Session, art: Meldeart, uebermittler: Uebermittler
) -> None:
    if not hat_testlauf(session, art, uebermittler.weg):
        msg = (
            f"Erster Lauf über {uebermittler.weg}: erst im Testmodus prüfen "
            "(--test oder --testfall) — danach wird abgegeben"
        )
        raise UebermittlungError(msg)


@dataclass(frozen=True)
class Kontext:
    """Was der Datensatz über Absender und Software wissen muss."""

    steuernummer: str  # 13-stellig, ELSTER-Format
    absender: Absender
    hersteller_id: str | None  # eigene; ohne sie nur der Testmodus
    produkt_name: str = "accounti"
    produkt_version: str = __version__


def kopf_fuer(kontext: Kontext, modus: Modus) -> Kopf:
    if modus is not Modus.PRUEFUNG and not kontext.hersteller_id:
        msg = (
            "Eigene Hersteller-ID fehlt (elster.hersteller_id) — ELSTER nimmt ohne sie "
            "weder Test- noch Echtfälle an"
        )
        raise UebermittlungError(msg)
    return Kopf(
        hersteller_id=kontext.hersteller_id or TEST_HERSTELLER_ID,
        produkt_name=kontext.produkt_name,
        produkt_version=kontext.produkt_version,
        testmerker=None if modus is Modus.ECHT else TESTMERKER,
    )


def _bericht(
    intern: list[Befund], plausi: list[Befund], ergebnis: Ergebnis | None
) -> str:
    def liste(befunde: list[Befund]) -> list[str]:
        return [f"{b.schweregrad.value}: {b.text}" for b in befunde]

    return json.dumps(
        {
            "intern": liste(intern),
            "plausibilisierung": liste(plausi),
            "eric": ergebnis.pruefbericht if ergebnis else None,
            "hinweise": list(ergebnis.hinweise) if ergebnis else [],
        },
        ensure_ascii=False,
        indent=1,
    )


def _sicher(
    aufruf: Callable[[str, str], Ergebnis], xml: str, jahr: int, *, gesendet: bool
) -> Ergebnis:
    """Ein unerwarteter Fehler des Übermittlers wird ein gescheiterter Lauf im
    Protokoll — beim Senden mit dem Hinweis, dass die Abgabe ungewiss ist."""
    try:
        return aufruf(xml, datenart_version(jahr))
    except Exception as fehler:  # nichts darf am Protokoll vorbeigehen
        grund = f"{type(fehler).__name__}: {fehler}"
        if gesendet:
            grund = (
                f"Abgabe ungewiss ({grund}) — vor einem neuen Versuch in Mein ELSTER "
                "prüfen, ob die Anmeldung angekommen ist"
            )
        return Ergebnis(False, fehler=grund)


def fuehre_aus(
    session: Session,
    *,
    art: Meldeart,
    zeitraum: str,
    xml: str,
    jahr: int,
    modus: Modus,
    uebermittler: Uebermittler | None,
    archiv: BelegArchiv | None,
    plausi: list[Befund],
    betrag: Decimal | None,
    berichtigt: bool,
    freigabe_id: UUID | None = None,
    freigegeben_von: str | None = None,
    jetzt: datetime | None = None,
) -> Uebermittlung:
    """Interne Prüfung, dann prüfen (Testmodus) oder senden — und protokollieren."""
    pruefe_sendejahr(jahr, modus, jetzt)
    intern = pruefe_datensatz(xml, testfall=modus is not Modus.ECHT)
    fehler_intern = [b for b in intern if b.schweregrad is Schweregrad.FEHLER]
    ergebnis: Ergebnis | None = None
    weg = uebermittler.weg if uebermittler is not None else "intern"
    if fehler_intern:
        erfolgreich = False
        text = "interne Prüfung: " + "; ".join(b.text for b in fehler_intern)
        weg = "intern"
    elif modus is Modus.PRUEFUNG:
        if uebermittler is not None:
            ergebnis = _sicher(uebermittler.pruefe, xml, jahr, gesendet=False)
        erfolgreich = ergebnis is None or ergebnis.erfolgreich
        text = "Datensatz geprüft — nichts abgegeben"
    else:
        assert uebermittler is not None
        ergebnis = _sicher(uebermittler.sende, xml, jahr, gesendet=True)
        erfolgreich = ergebnis.erfolgreich
        text = (
            "Testfall übermittelt — ELSTER löscht ihn sofort"
            if modus is Modus.TESTFALL
            else "übermittelt"
        )
    if ergebnis is not None and not ergebnis.erfolgreich:
        text = f"gescheitert: {ergebnis.fehler}"
    eintrag = neuer_eintrag(
        archiv,
        art=art,
        zeitraum=zeitraum,
        modus=modus,
        weg=weg,
        datensatz=xml,
        erfolgreich=erfolgreich,
        ergebnis=text,
        pruefbericht=_bericht(intern, plausi, ergebnis),
        zeitpunkt=jetzt,
        berichtigt=berichtigt,
        freigabe_id=freigabe_id,
        freigegeben_von=freigegeben_von,
        ticket=ergebnis.ticket if ergebnis else None,
        server_antwort=ergebnis.server_antwort if ergebnis else None,
        pdf=ergebnis.pdf if ergebnis else None,
        betrag=betrag,
    )
    return protokolliere(session, eintrag)


def uebermittle(
    session: Session,
    v: Vorbereitung,
    *,
    modus: Modus,
    kontext: Kontext,
    uebermittler: Uebermittler | None,
    archiv: BelegArchiv | None,
    vier_augen: bool,
    jetzt: datetime | None = None,
) -> Uebermittlung:
    """Voranmeldung prüfen (Testmodus), als Testfall senden oder abgeben.

    Abgegeben wird nur mit einer passenden, unverbrauchten Freigabe und ohne
    Fehler-Befund — auch einer, der erst nach der Freigabe entstanden ist, ohne die
    Werte zu ändern (z. B. eine Buchung ohne Steuerschlüssel) —, nie über die
    Attrappe und erst nach einem erfolgreichen Testlauf über denselben Weg. Jeder Lauf
    landet im Protokoll; der Aufrufer schreibt sofort fest.
    """
    freigabe = None
    pruefe_weg(modus, uebermittler)
    if modus is Modus.ECHT:
        assert uebermittler is not None
        if v.gesperrt:
            fehler = "; ".join(b.text for b in v.fehler)
            raise UebermittlungError(f"Abgabe gesperrt: {fehler}")
        try:
            freigabe = offene_freigabe(
                session,
                Meldeart.USTVA,
                str(v.zeitraum),
                ustva_inhalt(v),
                vier_augen=vier_augen,
            )
        except FreigabeError as fehler:
            raise UebermittlungError(str(fehler)) from fehler
        pruefe_testlauf(session, Meldeart.USTVA, uebermittler)
    kopf = kopf_fuer(kontext, modus)
    xml = ustva_xml(
        v.voranmeldung,
        v.zeitraum,
        kontext.steuernummer,
        kontext.absender,
        kopf,
        (jetzt or datetime.now()).date(),
    )
    return fuehre_aus(
        session,
        art=Meldeart.USTVA,
        zeitraum=str(v.zeitraum),
        xml=xml,
        jahr=v.zeitraum.jahr,
        modus=modus,
        uebermittler=uebermittler,
        archiv=archiv,
        plausi=v.befunde,
        betrag=v.voranmeldung.kz83,
        berichtigt=v.voranmeldung.berichtigt,
        freigabe_id=freigabe.id if freigabe else None,
        freigegeben_von=freigabe.freigegeben_von if freigabe else None,
        jetzt=jetzt,
    )


def kontext_aus(pfad: str | Path, einstellungen: ElsterEinstellungen) -> Kontext:
    """Absender und Steuernummer aus den Abschnitten ``mandant`` und ``elster``."""
    mandant = lade_mandant(pfad)
    fehlt = [f for f in ("name", "strasse", "plz", "ort") if f not in mandant]
    if fehlt:
        felder = ", ".join(
            f"mandant.{f}" if f == "name" else f"mandant.anschrift.{f}" for f in fehlt
        )
        raise KonfigurationError(f"{pfad}: für den Datensatz fehlt {felder}")
    nummer = einstellungen.steuernummer or mandant.get("steuernummer")
    if not nummer:
        msg = f"{pfad}: Steuernummer fehlt (elster.steuernummer, mandant.steuernummer)"
        raise KonfigurationError(msg)
    try:
        steuernummer = elster_steuernummer(nummer, einstellungen.bundesland)
    except SteuernummerError as fehler:
        raise KonfigurationError(f"{pfad}: {fehler}") from fehler
    absender = Absender(
        mandant["name"], mandant["strasse"], mandant["plz"], mandant["ort"]
    )
    return Kontext(
        steuernummer=steuernummer,
        absender=absender,
        hersteller_id=einstellungen.hersteller_id,
        produkt_name=einstellungen.produkt_name,
    )


def bereite_zm_vor(
    session: Session,
    zeitraum: Zeitraum,
    *,
    buchhaltung: Buchhaltung,
    einstellungen: ElsterEinstellungen,
    ustid_max_alter_tage: int = 30,
) -> tuple[ZusammenfassendeMeldung, list[Befund]]:
    """Zusammenfassende Meldung eines Monats oder Quartals und ihre Befunde."""
    daten = _Daten(session, buchhaltung, einstellungen)
    e = daten.ermittle(zeitraum)

    def bestaetigung(ust_id: str | None, stichtag: date) -> Bewertung:
        return aktuelle_bestaetigung(session, ust_id, stichtag, ustid_max_alter_tage)

    befunde = offene_befunde(e) + ustid_befunde(e, bestaetigung)
    return erstelle_zm(e), befunde
