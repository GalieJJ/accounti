"""Inhalt der Hilfe (Spec 10c A8, AK47, AK57; Plan P1 Schritte 9 und 10) — als Daten,
gerendert von ``vorlagen/hilfe/`` und der Tastenhilfe der Arbeitsfläche.

- ``Hilfethema``: alle Bereiche der Navigation, dazu Anmeldung und Konto. Ein Thema ohne
  Eintrag in ``HILFE`` hat (noch) keine Seite: ``/hilfe/<thema>`` antwortet mit 404,
  ``fehlende_hilfe`` meldet den Bereich, sobald er eine Seite hat — jedes Paket, das
  einen Bereich einträgt, schreibt seine Hilfe mit.
- ``BEGRIFFE``: Anhang B der Spec (klare Sprache, Fachbegriff, Bedeutung).
- ``TASTEN_PRUEFEN``: die eine Quelle der Tasten der Prüfseite (Tastenhilfe, Hilfeseite,
  Test gegen ``statisch/pruefen.js``; P3 ändert die Bedeutungen hier).

Alle Texte laufen durch ``N_()`` (Katalog ``i18n/en.yaml``; ein „%“ steht als „%%“, weil
``_()`` in den Vorlagen formatiert); keine Daten einer
Gesellschaft, keine Links auf fremde Server.
"""

from __future__ import annotations

import enum
from collections.abc import Sequence
from dataclasses import dataclass

from accounti.api.registry import Bereich, Navigationspunkt
from accounti.i18n import N_

TASTEN_PRUEFEN: tuple[tuple[str, str], ...] = (
    ("j", N_("nächster Eintrag")),
    ("k", N_("voriger Eintrag")),
    ("f", N_("freigeben")),
    ("e", N_("korrigieren (Fokus auf Soll)")),
    ("r", N_("Regel daraus machen (an/aus)")),
    ("z", N_("zurückstellen (Fokus auf die Rückfrage)")),
    ("b", N_("Beleg in neuem Tab")),
    ("?", N_("diese Hilfe")),
)


class Hilfethema(str, enum.Enum):
    """Alle Bereiche (gleiche Werte wie ``registry.Bereich``) und zwei Seiten ohne
    Bereich."""

    UEBERSICHT = "uebersicht"
    PRUEFEN = "pruefen"
    BELEGE = "belege"
    BANK = "bank"
    RECHNUNGEN = "rechnungen"
    STEUERN = "steuern"
    AUSWERTUNGEN = "auswertungen"
    FREIGABEN = "freigaben"
    AUFGABEN = "aufgaben"
    EINSTELLUNGEN = "einstellungen"
    ANMELDUNG = "anmeldung"
    KONTO = "konto"


@dataclass(frozen=True)
class Abschnitt:
    id: str  # Sprungziel (/hilfe/freigaben#zahlungslauf)
    titel: str
    absaetze: tuple[str, ...]


@dataclass(frozen=True)
class Hilfe:
    titel: str
    einleitung: str
    anleitung: tuple[str, ...]
    abschnitte: tuple[Abschnitt, ...] = ()
    tasten: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class Begriff:
    """Eine Zeile aus Anhang B: so heißt es in accounti, so in der Fachsprache."""

    klar: str
    fach: str
    erklaerung: str


HILFE: dict[Hilfethema, Hilfe] = {
    Hilfethema.UEBERSICHT: Hilfe(
        N_("Übersicht"),
        N_(
            "Die Übersicht zeigt, was in der aktiven Gesellschaft jetzt zu tun ist: je "
            "Thema eine Karte, die dringendsten zuerst. Jede Zahl führt auf genau die "
            "Liste dahinter."
        ),
        (
            N_(
                "Oben steht die aktive Gesellschaft mit Kennfarbe und Kürzel. "
                "Gewechselt wird über ihren Namen oder unter „Mehr“."
            ),
            N_(
                "Die Zahlen in der Navigation zählen offene Vorschläge (Prüfen), "
                "Zahlungsläufe und Umsatzsteuer-Voranmeldungen, die auf eine Freigabe "
                "warten (Freigaben), und aktive Aufgaben (Aufgaben)."
            ),
            N_(
                "Welche Karten und Knöpfe erscheinen, hängt von Ihrer Rolle ab: Wer "
                "nur lesen darf, sieht die Zahlen ohne Knöpfe."
            ),
        ),
        (
            Abschnitt(
                "karten",
                N_("Karten und Dringlichkeit"),
                (
                    N_(
                        "Karten mit überfälligen Einträgen stehen zuerst (rot), dann "
                        "heute fällige (gelb), dann in den nächsten 7 Tagen fällige, "
                        "dann die übrigen; bei gleicher Dringlichkeit in der "
                        "Reihenfolge Prüfen, Wartet auf Freigabe, "
                        "Fristen, Aufgaben, Bank, Prüfhinweise und — nur für die "
                        "Verwaltung — Einrichtung & Betrieb."
                    ),
                    N_(
                        "Karten ohne offene Einträge stehen in der Zeile „Erledigt“; "
                        "dort nennt „Fristen“ auch die nächste Steuerfrist. Ist nichts "
                        "offen, steht „Alles erledigt“ mit dem letzten Bankabruf und "
                        "der nächsten Steuerfrist da."
                    ),
                ),
            ),
            Abschnitt(
                "andere-gesellschaften",
                N_("In anderen Gesellschaften"),
                (
                    N_(
                        "Haben Sie Rollen in weiteren Gesellschaften, nennt die "
                        "Übersicht dort die offenen Prüfungen und Freigaben. Ein Klick "
                        "auf eine Zahl wechselt die Gesellschaft und öffnet die Liste; "
                        "ein Klick auf den Namen öffnet ihre Übersicht."
                    ),
                    N_(
                        "„nichts offen“ steht nur, wenn jede Zahl da und null ist. "
                        "„Zahlen unvollständig“: Eine Zahl kam nicht rechtzeitig. "
                        "„nicht erreichbar“: Die Datenbank der Gesellschaft antwortet "
                        "nicht."
                    ),
                ),
            ),
            Abschnitt(
                "betraege",
                N_("Beträge verbergen"),
                (
                    N_(
                        "Der Schalter „Beträge verbergen“ zeigt statt der Beträge auf "
                        "der Übersicht nur •••, etwa wenn jemand mitliest. Die Wahl "
                        "gilt auf jedem Gerät; ändern lässt sie sich auch unter „Mein "
                        "Konto“."
                    ),
                    N_(
                        "Verborgen werden die Beträge der Karten und Kennzahlen. "
                        "Freitexte wie der Titel einer Aufgabe bleiben, wie sie sind, "
                        "auch wenn darin ein Betrag steht. Die Freigaben zeigen ihre "
                        "Beträge immer, denn freigegeben wird, was zu sehen ist."
                    ),
                ),
            ),
            Abschnitt(
                "jahresabschluss",
                N_("Jahresabschluss vorbereiten"),
                (
                    N_(
                        "Der Prüfhinweis „Jahresabschluss vorbereiten“ erscheint ab "
                        "dem letzten Monat des Wirtschaftsjahres. Er endet, sobald das "
                        "Jahr gesperrt ist, längstens sechs Monate nach dem Ende des "
                        "Wirtschaftsjahres."
                    ),
                ),
            ),
            Abschnitt(
                "einstellungen",
                N_("Einstellungen nicht lesbar"),
                (
                    N_(
                        "Kann accounti die Einstellungen der Gesellschaft nicht lesen, "
                        "zeigt die Übersicht oben „Einstellungen nicht lesbar“ und nur "
                        "die Karten, die ohne Einstellungen auskommen. Die Ursache "
                        "nennt accounti einstellungen pruefen."
                    ),
                    N_(
                        "Sind die Einstellungen ganz unlesbar, öffnen Fristen, "
                        "Aufgaben und Freigaben nicht; sie zeigen lieber nichts als "
                        "etwas Falsches. Ist nur ein Wert ungültig, fehlen dort nur "
                        "die betroffenen Teile: Auf „Freigaben“ fehlen die "
                        "Voranmeldungen, die Zahlungsläufe bleiben."
                    ),
                ),
            ),
        ),
    ),
    Hilfethema.PRUEFEN: Hilfe(
        N_("Prüfen"),
        N_(
            "Unter „Prüfen“ stehen Buchungsvorschläge, die accounti nicht sicher genug "
            "selbst buchen wollte."
        ),
        (
            N_("Einen Eintrag öffnen: links der Beleg, rechts der Vorschlag."),
            N_(
                "Passt der Vorschlag, freigeben. Sonst Konto und Steuer korrigieren — "
                "auf Wunsch lernt accounti daraus eine Regel."
            ),
            N_(
                "Ist etwas unklar, den Eintrag mit einer Rückfrage zurückstellen; er "
                "steht dann unter „Zurückgestellt“."
            ),
            N_(
                "Gelernte Regeln stehen unter „Gelernte Regeln“ und lassen sich "
                "abschalten."
            ),
        ),
        (
            Abschnitt(
                "vorschlaege",
                N_("Woher die Vorschläge kommen"),
                (
                    N_(
                        "accounti kontiert neue Umsätze und Belege selbst. Wo es nicht "
                        "sicher genug ist, bucht es nicht, sondern legt hier einen "
                        "Vorschlag ab."
                    ),
                    N_("Neue Umsätze holt accounti bank abrufen von der Bank."),
                ),
            ),
            Abschnitt(
                "regeln",
                N_("Wie accounti Regeln lernt"),
                (
                    N_(
                        "Beim Korrigieren eines Vorschlags „Regel daraus machen“ "
                        "wählen: accounti kontiert künftige Umsätze mit diesem Muster "
                        "dann selbst so."
                    ),
                    N_(
                        "Gelernte Regeln lassen sich nicht bearbeiten, nur "
                        "deaktivieren und neu lernen."
                    ),
                ),
            ),
        ),
        tasten=TASTEN_PRUEFEN,
    ),
    Hilfethema.FREIGABEN: Hilfe(
        N_("Freigaben"),
        N_(
            "Hier gibt eine berechtigte Person Zahlungsläufe und die "
            "Umsatzsteuer-Voranmeldung frei — immer mit einem frischen Code aus der "
            "Authenticator-App."
        ),
        (
            N_("Den Lauf prüfen: Empfänger, Beträge und Summe."),
            N_(
                "Den Code aus der Authenticator-App eingeben und freigeben. Hat sich "
                "der Lauf inzwischen geändert, lehnt accounti ab; nach „Zurück“ "
                "steht der neue Stand da."
            ),
            N_("Ohne Freigaberecht ist die Seite nur zum Lesen da."),
        ),
        (
            Abschnitt(
                "zahlungslauf",
                N_("So entsteht ein Zahlungslauf"),
                (
                    N_(
                        "Zahlungsläufe legt die Buchhaltung in der Kommandozeile an: "
                        "accounti zahlung vorschlag zeigt die fälligen Rechnungen, "
                        "accounti zahlung anlegen macht daraus einen Lauf im Entwurf."
                    ),
                    N_("Danach steht der Lauf hier zur Freigabe."),
                ),
            ),
            Abschnitt(
                "ustva",
                N_("Umsatzsteuer-Voranmeldung freigeben"),
                (
                    N_(
                        "Jede Voranmeldung, die auf eine Freigabe wartet, steht als "
                        "Karte da; höchstens zwei zeigen ihre Werte mit Codefeld, "
                        "weitere stehen als Zeile mit Link. Über „Anderer Zeitraum …“ "
                        "lässt sich jeder Zeitraum der letzten 24 Monate wählen; "
                        "ältere wartende Zeiträume öffnen sich über ihre Zeile."
                    ),
                    N_(
                        "Freigegeben werden genau die Werte, die auf der Karte stehen: "
                        "Ändern sie sich zwischen Anzeige und Freigabe, etwa durch "
                        "eine neue Buchung, lehnt accounti ab; nach „Zurück“ stehen "
                        "die neuen Werte da. Das betrifft die Werte, nicht die "
                        "Befunde: Eine Warnung, die erst danach entsteht, steht "
                        "trotzdem bei der Freigabe."
                    ),
                    N_(
                        "Ohne Zahlungslauf steht die Umsatzsteuer-Voranmeldung oben, "
                        "damit Codefeld und Knopf auch auf dem Handy im ersten Bild "
                        "liegen."
                    ),
                    N_(
                        "Die Befunde der Prüfregeln lädt jede Karte getrennt nach, "
                        "denn bei vielen Buchungen brauchen sie länger; Werte, "
                        "Codefeld und Knopf stehen sofort da. Die Prüfregeln sperren "
                        "die Freigabe nicht; ihre Befunde speichert accounti mit der "
                        "Freigabe. Ohne JavaScript führt der Link „Befunde der "
                        "Prüfregeln ansehen“ zu ihnen."
                    ),
                ),
            ),
            Abschnitt(
                "vier-augen",
                N_("Vier-Augen-Prinzip: 1 von 2"),
                (
                    N_(
                        "Verlangt die Gesellschaft zwei Personen, steht nach der "
                        "ersten Freigabe auf der Karte „wartet auf eine zweite Person "
                        "(freigegeben von …)“ und in der Fristenliste „1 von 2 "
                        "Freigaben“. Freigeben muss dann eine andere Person."
                    ),
                    N_(
                        "Wird das Vier-Augen-Prinzip eingeschaltet, zählen nur "
                        "Freigaben mit Vermerk: Eine ältere Freigabe von vorher reicht "
                        "nicht mehr, der Zeitraum ist wieder freizugeben."
                    ),
                ),
            ),
            Abschnitt(
                "freigegeben",
                N_("Freigegeben, noch nicht übermittelt"),
                (
                    N_(
                        "Freigegebene Voranmeldungen stehen in diesem Abschnitt mit "
                        "dem Befehl zum Übermitteln; übermittelt wird in der "
                        "Kommandozeile."
                    ),
                    N_(
                        "Haben sich die Werte seit der Freigabe geändert, steht dort "
                        "„Werte geändert — neu freigeben“. Die Zahl in der Navigation "
                        "zählt solche Voranmeldungen nicht mit; sie nennt nur, was "
                        "noch nicht freigegeben ist."
                    ),
                    N_(
                        "Sperrt inzwischen ein Fehler die Abgabe, etwa eine Buchung "
                        "ohne Steuerschlüssel, nennt die Karte ihn statt des Befehls. "
                        "Steht auf der Karte nur „Werte ansehen“, zeigt sie das erst "
                        "nach dem Öffnen."
                    ),
                ),
            ),
            Abschnitt(
                "dauerfrist",
                N_("Dauerfristverlängerung"),
                (
                    N_(
                        "Den Antrag auf Dauerfristverlängerung mit Sondervorauszahlung "
                        "zeigt die Seite als Hinweis; freigegeben und übermittelt wird "
                        "er in der Kommandozeile mit accounti ustva dauerfrist."
                    ),
                ),
            ),
            Abschnitt(
                "konflikt",
                N_("„Inzwischen geändert“"),
                (
                    N_(
                        "Merkt accounti die Änderung schon vor dem Code, bleibt der "
                        "Code unverbraucht: Seite neu laden, die neuen Werte prüfen "
                        "und erneut freigeben."
                    ),
                    N_(
                        "Ändern sich die Werte erst, während der Code geprüft wird, "
                        "ist der Code verbraucht und es entsteht keine Freigabe. Dann "
                        "die Seite neu laden und mit einem neuen Code freigeben."
                    ),
                ),
            ),
            Abschnitt(
                "einstellungen",
                N_("Einstellungen nicht lesbar"),
                (
                    N_(
                        "Ist ein Wert der Konfiguration ungültig, fehlt nur der "
                        "Abschnitt Umsatzsteuer-Voranmeldung mit dem Hinweis "
                        "„Einstellungen nicht lesbar“; Zahlungsläufe bleiben "
                        "freigebbar. Sind die Einstellungen ganz unlesbar, öffnet die "
                        "Seite nicht. Die Ursache nennt accounti einstellungen "
                        "pruefen."
                    ),
                ),
            ),
        ),
    ),
    Hilfethema.STEUERN: Hilfe(
        N_("Steuern"),
        N_(
            "Hier stehen die Steuerfristen der nächsten zwölf Monate und alle "
            "überfälligen, je mit ihrem Stand — Umsatzsteuer-Voranmeldung, "
            "Dauerfristverlängerung, Zusammenfassende Meldung und OSS."
        ),
        (
            N_("Die Liste zeigt je Frist Art, Zeitraum, Datum und Stand."),
            N_(
                "Wartet eine Voranmeldung auf Freigabe, führt der Stand zu den "
                "Freigaben."
            ),
        ),
        (
            Abschnitt(
                "fristen",
                N_("Wie Steuerfristen entstehen"),
                (
                    N_(
                        "accounti berechnet die Fristen aus den Einstellungen der "
                        "Gesellschaft: Voranmeldungszeitraum, Dauerfristverlängerung "
                        "und Bundesland."
                    ),
                    N_(
                        "Fällt ein Fristende auf einen Samstag, Sonntag oder Feiertag, "
                        "gilt der nächste Werktag (§ 108 Abs. 3 AO); die Liste nennt "
                        "dann das gesetzliche Datum und den Grund."
                    ),
                    N_(
                        "Werte je Jahr gelten fort: Steht die Dauerfristverlängerung "
                        "nur für 2026 in den Einstellungen, gilt sie auch 2027 und "
                        "danach, bis ein anderer Wert eingetragen ist."
                    ),
                    N_(
                        "Wer vierteljährlich meldet, beantragt die "
                        "Dauerfristverlängerung ohne Sondervorauszahlung; diesen "
                        "Antrag zeigt die Liste nicht."
                    ),
                    N_(
                        "In der Kommandozeile zeigt accounti fristen --monate 12 "
                        "dieselbe Liste, mit --json maschinenlesbar."
                    ),
                ),
            ),
            Abschnitt(
                "stand",
                N_("Was der Stand bedeutet"),
                (
                    N_(
                        "offen: Der Zeitraum läuft noch. vorbereitet: Der Zeitraum ist "
                        "vorbei, aber noch nicht freigegeben. 1 von 2 Freigaben: Die "
                        "zweite Person fehlt noch. freigegeben: Es fehlt nur noch die "
                        "Übermittlung. übermittelt: an ELSTER gesendet; eine neue "
                        "Freigabe danach steht als Berichtigung."
                    ),
                    N_(
                        "Zusammenfassende Meldung und OSS gibt die Gesellschaft im "
                        "BZSt-Portal ab; accounti sieht diese Abgabe nicht und zeigt "
                        "nach dem Zeitraum „Abgabe im BZSt-Portal“."
                    ),
                ),
            ),
            Abschnitt(
                "meldeweg",
                N_("Ab wann „überfällig“ gilt"),
                (
                    N_(
                        "Stand und „überfällig“ zeigt accounti für eine Meldeart erst "
                        "ab der ersten Freigabe oder Übermittlung über accounti, und "
                        "nur für Zeiträume ab dieser ersten. Meldet die Gesellschaft "
                        "über Steuerberatung oder Mein ELSTER, bleiben die Fristen "
                        "neutral."
                    ),
                    N_(
                        "Zusammenfassende Meldung und OSS gelten bis sieben Tage nach "
                        "der Frist als überfällig und fallen danach aus der Liste."
                    ),
                ),
            ),
            Abschnitt(
                "zm-oss",
                N_("Zusammenfassende Meldung und OSS"),
                (
                    N_(
                        "Die Zusammenfassende Meldung erscheint nur, wenn ihr Zeitraum "
                        "eingetragen ist (elster.zm_zeitraum: monat oder quartal). "
                        "Tragen Sie ihn nur ein, wenn innergemeinschaftliche Umsätze "
                        "anfallen: Eine Nullmeldung gibt es nicht, und accounti prüft "
                        "die Umsätze dafür nicht."
                    ),
                    N_(
                        "Die OSS-Steuererklärung erscheint für die Quartale, in denen "
                        "die Gesellschaft am OSS-Verfahren teilnimmt."
                    ),
                ),
            ),
            Abschnitt(
                "sprache",
                N_("Englische Oberfläche"),
                (
                    N_(
                        "Auf Englisch stehen Fristarten und Wochentage englisch da; "
                        "die Namen der Feiertage und Fachbegriffe wie USt-VA und "
                        "ELSTER bleiben deutsch."
                    ),
                ),
            ),
        ),
    ),
    Hilfethema.AUFGABEN: Hilfe(
        N_("Aufgaben"),
        N_(
            "Hier stehen die offenen Aufgaben und Rückfragen der Gesellschaft — "
            "fehlende Belege, Rückfragen und Erinnerungen."
        ),
        (
            N_("Die Zahl in der Navigation nennt alle aktiven Aufgaben."),
            N_(
                "Eine Aufgabe ist aktiv, solange sie offen ist, bearbeitet wird oder "
                "wartet."
            ),
            N_(
                "Eine Aufgabe öffnen: Dort können Sie sie sich zuweisen, kommentieren "
                "und als erledigt melden."
            ),
        ),
        (
            Abschnitt(
                "aufgaben",
                N_("Wie Aufgaben entstehen"),
                (
                    N_(
                        "accounti legt Aufgaben selbst an, etwa wenn ein Beleg fehlt "
                        "oder eine Rückfrage offen ist; in der Kommandozeile auch "
                        "accounti aufgaben."
                    ),
                ),
            ),
            Abschnitt(
                "filter",
                N_("Filter"),
                (
                    N_(
                        "an mich: Ihnen persönlich zugewiesen. an meine Rolle: einer "
                        "Rolle zugewiesen, die Ihnen in den Einstellungen der Aufgaben "
                        "zugeordnet ist (aufgaben.rollen) — nicht die Rolle Ihrer "
                        "Anmeldung. unzugewiesen: niemandem zugewiesen. überfällig: "
                        "Fälligkeit vor heute. alle: alle aktiven Aufgaben."
                    ),
                    N_(
                        "Dieselben Filter hat die Kommandozeile: accounti aufgaben "
                        "liste --filter an-mich (mit --json maschinenlesbar). "
                        "Erledigte Aufgaben zeigt nur die Kommandozeile."
                    ),
                ),
            ),
            Abschnitt(
                "rechte",
                N_("Wer was darf"),
                (
                    N_(
                        "Wer nur lesen darf, sieht die Aufgaben ohne Knöpfe. Jede "
                        "andere Rolle kann eine Aufgabe übernehmen („Mir zuweisen“), "
                        "kommentieren und erledigen."
                    ),
                    N_(
                        "Eine Aufgabe „Beleg fehlt“ erledigt nur, wer buchen oder "
                        "Buchungen freigeben darf, und nur mit Begründung: Sie erklärt "
                        "den Umsatz für belegfrei."
                    ),
                ),
            ),
        ),
    ),
    Hilfethema.ANMELDUNG: Hilfe(
        N_("Anmeldung"),
        N_(
            "Zur Anmeldung gehören Benutzername, Passwort und ein Code aus der "
            "Authenticator-App."
        ),
        (
            N_(
                "Benutzername und Passwort eingeben — ein Passwortmanager darf beides "
                "einfügen."
            ),
            N_(
                "Den sechsstelligen Code aus der Authenticator-App eingeben. Ohne die "
                "App geht einer der Wiederherstellungscodes; jeder gilt nur einmal."
            ),
            N_(
                "Nach mehreren Fehlversuchen sperrt accounti die Anmeldung für kurze "
                "Zeit. Die Meldung sagt nie, was falsch war."
            ),
        ),
    ),
    Hilfethema.KONTO: Hilfe(
        N_("Mein Konto"),
        N_(
            "Unter „Mein Konto“ stellen Sie ein, wie accounti für Sie aussieht. Die "
            "Einstellungen gelten auf jedem Gerät."
        ),
        (
            N_("Sprache: automatisch folgt dem Browser, sonst Deutsch oder Englisch."),
            N_("Darstellung: automatisch folgt dem Gerät, sonst hell oder dunkel."),
            N_(
                "Die Fachansicht zeigt Konten, Soll und Haben und Steuerschlüssel; "
                "„Beträge verbergen“ blendet Beträge auf der Übersicht aus."
            ),
            N_(
                "Tastenkürzel gelten auf der Prüfseite; abschalten lassen sie sich "
                "hier oder in der Tastenhilfe."
            ),
        ),
    ),
}

BEGRIFFE: tuple[Begriff, ...] = (
    Begriff(
        N_("→ Betriebsbedarf (4980)"),
        N_("Soll 4980 / Haben 1200"),
        N_(
            "Das Konto, auf das ein Betrag gebucht wird; die Bankseite zeigt die "
            "Fachansicht."
        ),
    ),
    Begriff(
        N_("mit 19 %% Vorsteuer"),
        N_("Steuerschlüssel 9"),
        N_("Welche Steuer in einem Betrag steckt."),
    ),
    Begriff(
        N_("Sicherheit: mittel"),
        N_("Confidence 62 %%"),
        N_("Wie sicher accounti bei einem Vorschlag ist: niedrig, mittel oder hoch."),
    ),
    Begriff(
        N_("Vorschlag der KI"),
        N_("KI-Vorschlag (LLM) · Modell …"),
        N_("Ein Sprachmodell hat das Konto vorgeschlagen."),
    ),
    Begriff(
        N_("nach Ihrer Regel „X“"),
        N_("Regelwerk · Regel X"),
        N_("Eine gelernte oder eingetragene Regel hat das Konto bestimmt."),
    ),
    Begriff(
        N_("wie bisher bei diesem Lieferanten/Kunden"),
        N_("Kontakt"),
        N_("accounti bucht wie bei früheren Rechnungen desselben Kontakts."),
    ),
    Begriff(
        N_("Passt – freigeben"),
        N_("Freigeben"),
        N_("Der Vorschlag stimmt und wird gebucht."),
    ),
    Begriff(
        N_("Anderes Konto …"),
        N_("Korrigieren"),
        N_("Konto oder Steuer ändern, bevor gebucht wird."),
    ),
    Begriff(
        N_("Später klären …"),
        N_("Zurückstellen mit Rückfrage"),
        N_("Den Eintrag mit einer Frage beiseitelegen."),
    ),
    Begriff(
        N_("Künftig immer so?"),
        N_("Regel daraus machen · Muster (Text, nur ganze Wörter) · Suchen in"),
        N_("Aus einer Korrektur eine Regel für künftige Umsätze lernen."),
    ),
    Begriff(
        N_("Ausgaben / Einnahmen"),
        N_("Zahlungsrichtung"),
        N_("Ob Geld abgeht oder eingeht."),
    ),
    Begriff(
        N_("Empfänger / Absender"),
        N_("Gegenpartei"),
        N_("Wer Geld bekommt (Ausgabe) oder schickt (Einnahme)."),
    ),
    Begriff(
        N_("Verlauf"),
        N_("Buchung und Journal"),
        N_("Jede Änderung an einer Buchung, unveränderbar aufgezeichnet."),
    ),
    Begriff(
        N_("Code aus Ihrer Authenticator-App"),
        N_("Einmalcode"),
        N_("Der sechsstellige Code für die Anmeldung und für Freigaben."),
    ),
    Begriff(
        N_("Umsatzsteuer-Voranmeldung"),
        N_("USt-VA"),
        N_("Die regelmäßige Meldung der Umsatzsteuer an das Finanzamt."),
    ),
    Begriff(
        N_("offene Rechnungen"),
        N_("OPOS / offene Posten"),
        N_(
            "Rechnungen, die noch nicht bezahlt sind: Forderungen und "
            "Verbindlichkeiten."
        ),
    ),
    Begriff(
        N_("Buchung berichtigen (Storno)"),
        N_("Storno"),
        N_(
            "Eine freigegebene Buchung wird nicht geändert, sondern mit einer "
            "Gegenbuchung berichtigt."
        ),
    ),
)


def fehlende_hilfe(punkte: Sequence[Navigationspunkt]) -> list[Bereich]:
    """Bereiche mit einer Seite in der Registry, aber ohne Eintrag in ``HILFE``."""
    mit_seite = {p.bereich for p in punkte}
    return [b for b in Bereich if b in mit_seite and Hilfethema(b.value) not in HILFE]
