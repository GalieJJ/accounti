# Glossar

Fachbegriffe, wie accounti sie verwendet, von A bis Z. Wo die Oberfläche einen
einfacheren Ausdruck zeigt, steht er in Klammern („im Browser: …“). Die Rechtsangaben
nennen, wonach accounti sich richtet; sie ersetzen keine Steuerberatung.

[A](#a) · [B](#b) · [C](#c) · [D](#d) · [E](#e) · [F](#f) · [G](#g) · [H](#h) · [I](#i) ·
[J](#j) · [K](#k) · [L](#l) · [M](#m) · [N](#n) · [O](#o) · [P](#p) · [R](#r) · [S](#s) ·
[T](#t) · [U](#u) · [V](#v) · [W](#w) · [X](#x) · [Z](#z)

## A

**Abgabe im BZSt-Portal** — Stand einer Zusammenfassenden Meldung oder OSS-Meldung in der
Fristenliste: accounti gibt diese Meldungen nicht selbst ab, sie gehen über das Portal des
Bundeszentralamts für Steuern ([Kapitel 8](08-steuern.md#fristenliste-mit-stand)).

**Abgrenzung (ARAP/PRAP)** — Rechnungsabgrenzungsposten bei Bilanzierung (§ 250 HGB, § 5
Abs. 5 EStG): Eine Ausgabe (aktiv, ARAP) oder Einnahme (passiv, PRAP) vor dem Stichtag, die
Aufwand bzw. Ertrag nach dem Stichtag ist, z. B. eine Versicherung für November bis Oktober.
accounti schlägt Abgrenzungen nur bei `abschluss.gewinnermittlung: bilanz` vor
(`abschluss abgrenzungen`, [Kapitel 9](09-abschluss-und-gobd.md)).

**Abweichendes Wirtschaftsjahr** — siehe [Wirtschaftsjahr](#w).

**AfA (Absetzung für Abnutzung)** — Verteilung der Anschaffungskosten eines Anlageguts auf
die Nutzungsdauer (§ 7 EStG): linear, degressiv (nur in den gesetzlich erlaubten
Zeiträumen) oder als Sofortabschreibung. accounti rechnet monatsgenau und nimmt die
Nutzungsdauer aus der AfA-Tabelle (`anlagen tabelle`, [Kapitel 9](09-abschluss-und-gobd.md)).

**Anlage EÜR** — amtlicher Vordruck der [Einnahmenüberschussrechnung](#e);
`accounti abschluss euer` gibt ihn nach Zeilen und Kennzahlen aus.

**Anlagenspiegel** — Übersicht je Anlagegut: Anschaffungskosten, Zugänge, Abgänge, AfA,
Buchwert zu Beginn und Ende des Jahres (`anlagen spiegel`).

**Anlagegut** — Gegenstand, der dem Betrieb länger als ein Jahr dient (Maschine, Notebook,
Fahrzeug) und deshalb nicht sofort Aufwand ist, sondern über die [AfA](#a) verteilt wird.

**Antrag (Einstellungen)** — Eine Änderung, die eine Kontrolle lockert (z. B.
Vier-Augen-Prinzip aus), wird bei aktiver Kontrolle nicht sofort wirksam, sondern als Antrag
gespeichert; eine zweite Person mit dem Recht der Kontrolle bestätigt ihn innerhalb von
7 Tagen mit eigenem Einmalcode (`einstellungen antraege bestaetigen`,
[Kapitel 2](02-einrichtung.md#bestätigung-und-anträge)).

**API-Token** — Zugangsschlüssel für Fremdsysteme an der REST-API (`/api/v1`), mit
einzelnen Rechten wie `opos:lesen` oder `belege:schreiben`; accounti speichert nur einen
Hash (`accounti token …`, [Kapitel 10](10-integrationen.md)).

**Aufgabe** — etwas, das ein Mensch erledigen oder entscheiden muss: Beleg fehlt,
Kontierung prüfen, Kontakt prüfen, Bankfreigabe, Rückfrage. Aufgaben schließen sich selbst
(„hinfällig“), wenn ihr Anlass entfällt ([Kapitel 5](05-pruefen-und-freigeben.md)).

**Automatikkonto** — DATEV-Sachkonto mit fester Steuerfunktion (Kennzeichen AV/AM im
Kontenrahmen), z. B. „Erlöse 19 % USt“. Auf einem Automatikkonto rechnet DATEV die Steuer
selbst heraus; ein zusätzlicher Steuerschlüssel ist dort falsch. accounti lässt im
DATEV-Export auf Automatikkonten den passenden Schlüssel weg und prüft den Widerspruch mit
der Prüfregel `steuerschluessel_konto`. Siehe auch [Steuerschlüssel](#s).

## B

**Basiszinssatz** — von der Deutschen Bundesbank halbjährlich bekanntgegebener Zinssatz
(§ 247 BGB), Grundlage der [Verzugszinsen](#v). accounti führt ihn mit Gültigkeitszeitraum
(`mahnwesen basiszins`).

**Beleg** — Nachweis eines Geschäftsvorfalls: Rechnung, Quittung, Gutschrift, Vertrag,
Kontoauszug. Grundsatz der GoBD: keine Buchung ohne Beleg. accounti legt jedes Original
unverändert im Belegarchiv ab ([Kapitel 3](03-belege.md)).

**Belegabgleich** — Zuordnung eines Belegs (z. B. Quittung) zum passenden Kontoumsatz,
bevor kontiert wird: über Referenz, exakten Betrag oder als Vorschlag (`bank abgleich`).

**Belegfrei** — Umsatz, für den es keinen eigenen Beleg gibt und dessen Begründung per
Muster hinterlegt ist, z. B. Kontoführungsgebühren („der Kontoauszug ist der Beleg“;
`pruefung.belegfrei`).

**Belegnachforderung** — Aufgabe „Beleg fehlt“ zu einem Umsatz ohne Beleg, auf Wunsch mit
einer Anfrage an den Lieferanten als Entwurf (`nachfordern`).

**Bemessungsgrundlage** — der Nettobetrag, auf den die Umsatzsteuer berechnet wird (§ 10
UStG). In der Voranmeldung steht sie in eigenen [Kennziffern](#k).

**Bilanzierung** — Gewinnermittlung durch Betriebsvermögensvergleich (§ 4 Abs. 1, § 5
EStG), Pflicht u. a. für GmbH und UG; Gegenstück zur [EÜR](#e). Einstellung
`abschluss.gewinnermittlung: bilanz` ([Kapitel 2](02-einrichtung.md#gewinnermittlung-eür-oder-bilanz)).

**BU-Schlüssel** — siehe [Steuerschlüssel](#s).

**Buchungssatz** — die kleinste Einheit der Buchhaltung: Soll-Konto, Haben-Konto, Betrag,
Datum, Steuerschlüssel, Buchungstext, Belegbezug. Im Browser „Buchung“.

**BWA (Betriebswirtschaftliche Auswertung)** — monatliche Auswertung der Erlöse, Kosten
und Ergebnisse nach DATEV-Schema. Die BWA-Zuordnung je Konto liegt in der Kontendatei; die
Ausgabe über `accounti bwa` ist auf `main` noch nicht umgesetzt (**geplant**,
[Kapitel 1](01-einstieg.md#grenzen)).

**BZSt (Bundeszentralamt für Steuern)** — bestätigt USt-IdNrn. (eVatR) und nimmt die
[Zusammenfassende Meldung](#z) und die [OSS](#o)-Meldung entgegen.

## C

**CAMT** — XML-Format der Banken für Kontoumsätze (camt.052 Umsätze untertägig, camt.053
Tagesauszug, camt.054 Sammelbuchungen), Nachfolger von [MT940](#m).

**Confidence** — siehe [Sicherheit eines Vorschlags](#s).

## D

**DATEV** — Rechenzentrum und Softwareanbieter der Steuerberater; das DATEV-Format
(EXTF-Buchungsstapel, Stammdaten, Belegpaket) ist der übliche Weg, Buchhaltungsdaten an
die Steuerkanzlei zu übergeben ([Kapitel 10](10-integrationen.md)).

**Dauerfristverlängerung** — verschiebt die Frist der [USt-VA](#u) um einen Monat (§§ 46–48
UStDV). Wer monatlich anmeldet, leistet dafür eine [Sondervorauszahlung](#s)
(`ustva dauerfrist`, [Kapitel 8](08-steuern.md)).

**Debitor** — Kunde, also wer accounti-Nutzern Geld schuldet. Debitoren bekommen ein
eigenes [Personenkonto](#p) (Standard 10000–69999).

## E

**Einmalcode** — sechsstelliger Code aus der Authenticator-App ([TOTP](#t)), gültig genau
einmal. accounti verlangt ihn bei der Anmeldung und — in der CLI immer, im Browser mit
frischem Code — bei Freigaben von Zahlungsläufen und Steuermeldungen sowie bei Storno
freigegebener Buchungen. Im Browser: „Code aus Ihrer Authenticator-App“.

**Einnahmenüberschussrechnung (EÜR)** — vereinfachte Gewinnermittlung (§ 4 Abs. 3 EStG):
Betriebseinnahmen minus Betriebsausgaben, grundsätzlich nach Zahlungsfluss. Für
Freiberufler und kleine Gewerbetreibende ohne Buchführungspflicht.

**E-Rechnung** — Rechnung in einem strukturierten elektronischen Format nach EN 16931
(§ 14 UStG), in Deutschland vor allem [XRechnung](#x) und [ZUGFeRD](#z). Eine PDF allein
ist keine E-Rechnung.

**ELSTER** — Portal und Schnittstelle der Finanzverwaltung für Steuermeldungen. accounti
übermittelt die Voranmeldung über die Bibliothek ERiC ([Kapitel 8](08-steuern.md)).

**ERiC** — ELSTER Rich Client, die Programmbibliothek der Finanzverwaltung für die
Übermittlung; muss eigens beschafft und eingebunden werden (`elster.eric`).

**Eröffnungsbilanz, Eröffnungssaldo (EB)** — Anfangsbestand eines Bestandskontos zu Beginn
des Wirtschaftsjahrs; im ersten Jahr mit accounti von Hand (`abschluss eroeffnung`), danach
über den [Saldovortrag](#s).

**Export (Einstellungen)** — Der wirksame Stand aller Abschnitte als eine YAML
(`accounti einstellungen export`), Rückweg von der Datenbank zur Datei: mit
`einstellungen: {quelle: datei}` ergibt sie dieselben Werte. Geheimnisse stehen nur als
`${…}` darin ([Kapitel 2](02-einrichtung.md#export--der-rückweg-zur-datei)). Für Abschnitte
aus der Datei gibt es danach keinen Versionsverlauf und keine Sperren abgeschlossener
Zeiträume. Nicht zu verwechseln mit dem DATEV-Export (`export datev`).

## F

**Festlegung (Einstellungen)** — Ein Abschnitt, der in der Konfigurationsdatei unter
`einstellungen.quelle` bzw. `einstellungen.festgelegt` steht, kommt nur aus der Datei;
`einstellungen setzen` ändert ihn nicht
([Kapitel 2](02-einrichtung.md#abschnitte-in-der-datei-festlegen)).

**Festschreibung** — Ein Monat oder Jahr wird gesperrt; danach nimmt er keine Buchung
mehr an, Änderungen gehen nur noch als [Storno](#s) mit Neubuchung in einem offenen
Zeitraum. Grundlage ist die Unveränderbarkeit nach § 146 Abs. 4 AO und den GoBD. accounti:
`periode schliessen` (Monat), `abschluss vortrag` (Jahr); Aufheben nur mit Grund und Recht
„Steuermeldungen freigeben“ (`periode oeffnen`, `abschluss oeffnen`).

**FinTS** — deutsches Online-Banking-Verfahren (früher HBCI), über das accounti Umsätze
direkt bei der Bank abruft; braucht eine bei der Deutschen Kreditwirtschaft registrierte
Produkt-ID ([Kapitel 4](04-bank-und-kontierung.md)).

**Freigabe** — Bestätigung durch einen Menschen: ein Kontierungsvorschlag („Passt –
freigeben“), ein Zahlungslauf, eine Steuermeldung, AfA- oder Abschlussbuchungen. Nur
freigegebene Buchungen zählen in Salden und Auswertungen.

**Fristenkalender** — Termine für USt-VA, Sondervorauszahlung, ZM und OSS, verschoben auf
den nächsten Werktag nach § 108 Abs. 3 AO mit den Feiertagen des Bundeslands (`fristen`).

## G

**Gegenpartei** — wer bei einem Umsatz Geld bekommt oder schickt (im Browser „Empfänger /
Absender“).

**Geheimnis (Einstellungen)** — SMTP-Passwort, LLM-API-Schlüssel, Webhook-Adresse der
Benachrichtigung oder ELSTER-PIN, verschlüsselt in der Datenbank der Gesellschaft
(`einstellungen geheimnis setzen`, Wert nur über stdin); ein `${VARIABLE}` der Datei geht
vor ([Kapitel 2](02-einrichtung.md#geheimnisse-in-der-datenbank)).

**Geldtransit** — Zwischenkonto (SKR03 1360, SKR04 1460) für Geld, das zwischen eigenen
Konten unterwegs ist, z. B. Ausgleich der Kreditkarte oder Auszahlung eines Marktplatzes.

**Gesellschaft** — eine eigene Firma in accounti, mit eigener Datenbank, eigenem
Belegarchiv und eigener Konfiguration; Auswahl mit `-g` bzw. im Browser
([Kapitel 2](02-einrichtung.md#mehrere-gesellschaften)).

**Gewinnermittlung** — Art, den Gewinn zu ermitteln: [EÜR](#e) oder [Bilanzierung](#b).

**GoBD** — „Grundsätze zur ordnungsmäßigen Führung und Aufbewahrung von Büchern,
Aufzeichnungen und Unterlagen in elektronischer Form sowie zum Datenzugriff“, ein Schreiben
des Bundesfinanzministeriums. Kernforderungen: Vollständigkeit, Richtigkeit,
Zeitgerechtheit, Ordnung, Unveränderbarkeit, Nachvollziehbarkeit, eine
[Verfahrensdokumentation](#v) und der Datenzugriff der Finanzverwaltung. accounti
verweist an den jeweiligen Stellen auf die Randziffern (Rz.).

**GWG (geringwertiges Wirtschaftsgut)** — bewegliches Anlagegut bis zur GWG-Grenze (seit
2018 800 € netto, § 6 Abs. 2 EStG), das im Jahr der Anschaffung voll abgeschrieben werden
darf. accounti nimmt die Grenze, die am Anschaffungstag galt.

## H

**Haben** — rechte Seite eines Kontos bzw. Buchungssatzes. Erlöse, Verbindlichkeiten und
Abgänge vom Bankkonto stehen im Haben. Gegenstück: [Soll](#s).

**Hash-Kette** — Verfahren, bei dem jeder Eintrag einen Prüfwert des vorigen enthält;
wird ein alter Eintrag geändert, passt die Kette nicht mehr. accounti nutzt es für das
[Journal](#j), für Protokolle (`journal pruefen`) und für die Versionen der Einstellungen
(`einstellungen pruefen`).

## I

**Innergemeinschaftlicher Erwerb (ig. Erwerb)** — Kauf eines Unternehmens von einem
Unternehmen aus einem anderen EU-Land; die Umsatzsteuer schuldet der Käufer und zieht sie
zugleich als Vorsteuer ab (§ 1a UStG). Steuerschlüssel 19 (19 %) bzw. 18 (7 %),
Kennziffern 89/93 und 61.

**Innergemeinschaftliche Lieferung (ig. Lieferung)** — steuerfreie Lieferung an ein
Unternehmen in einem anderen EU-Land mit gültiger USt-IdNr. (§ 4 Nr. 1 Buchst. b, § 6a
UStG); Kennziffer 41, Meldung in der [ZM](#z). Setzt eine bestätigte [USt-IdNr.](#u)
voraus.

## J

**Journal** — unveränderbares, hash-verkettetes Protokoll jeder Buchung, Freigabe,
Korrektur, jedes Stornos, Exports, Belegs und Zahlungslaufs, jeweils mit der handelnden
Person (`journal`, `journal pruefen`, [Kapitel 9](09-abschluss-und-gobd.md)). Im Browser
„Verlauf“.

## K

**Kennziffer (Kz)** — Feldnummer im Vordruck der Umsatzsteuer-Voranmeldung. accounti
ermittelt sie aus Steuerschlüssel und Konto, z. B.:

| Kz | Inhalt |
|----|--------|
| 81 / 86 | steuerpflichtige Umsätze 19 % / 7 % (Bemessungsgrundlage) |
| 41 | innergemeinschaftliche Lieferungen |
| 43 | Ausfuhrlieferungen (steuerfrei) |
| 21 | nicht steuerbare sonstige Leistungen im übrigen EU-Gebiet |
| 45 | übrige nicht steuerbare Umsätze (auch OSS-Fernverkäufe) |
| 89 / 93 | innergemeinschaftliche Erwerbe 19 % / 7 % |
| 46 / 47 | § 13b: sonstige Leistungen eines EU-Unternehmers (Bemessungsgrundlage / Steuer) |
| 84 / 85 | § 13b: übrige Fälle (Bemessungsgrundlage / Steuer) |
| 66 | Vorsteuer aus Rechnungen |
| 61 | Vorsteuer aus innergemeinschaftlichem Erwerb |
| 67 | Vorsteuer aus § 13b |
| 39 | Sondervorauszahlung (Abzug in der Dezember-Anmeldung) |

**Kleinbetragsrechnung** — Rechnung bis 250 € brutto mit vereinfachten Pflichtangaben
(§ 33 UStDV); Grenze in `pruefung.kleinbetrag_grenze`.

**Kontenrahmen** — Verzeichnis aller Konten mit festen Nummern. accounti kennt die
DATEV-Kontenrahmen **SKR03** und **SKR04** (`buchhaltung.kontenrahmen`,
[Kapitel 2](02-einrichtung.md#kontenrahmen-skr03-und-skr04)).

**Kontierung** — Zuordnung eines Umsatzes oder Belegs zu Soll- und Haben-Konto und
Steuerschlüssel. accounti kontiert aus dem Beleg, über Regeln, aus der [Lernschleife](#l)
oder per KI.

**Kreditor** — Lieferant, also wem das Unternehmen Geld schuldet; eigenes
[Personenkonto](#p) (Standard 70000–99999).

## L

**Lernschleife** — Aus einer Korrektur entsteht auf Wunsch eine Regel („Künftig immer
so?“), die beim nächsten Lauf Vorrang hat; so fragt accounti mit der Zeit seltener
(`korrigiere --lernen`, `lerne`, `regeln`, [Kapitel 4](04-bank-und-kontierung.md)).

**Lieferschwelle** — EU-weite Grenze von 10.000 € für Fernverkäufe an Privatkunden in
anderen EU-Ländern (§ 3c Abs. 4 UStG); darüber gilt die Steuer des Bestimmungslands, meist
über [OSS](#o).

## M

**Mahnstufe** — Stufe im Mahnverfahren (z. B. Zahlungserinnerung, 1. Mahnung, 2. Mahnung)
mit eigener Frist, Gebühr und Verzugszinsen (`mahnwesen.stufen`,
[Kapitel 7](07-zahlungen-und-mahnwesen.md)).

**Mandant** — in der Sprache der Steuerberater das buchführende Unternehmen. In accounti
stehen dessen Firmendaten im Abschnitt `mandant`; die DATEV-Mandantennummer in
`datev.mandanten_nummer`.

**Meldepflichtige Änderung** — Änderung an Bankverbindung, IBAN des Finanzamts,
Auftraggeber, einer Kontrolle des Zahlungsverkehrs oder am [Vier-Augen-Prinzip](#v) für
Steuermeldungen (`elster.vier_augen`); die CLI zeigt sie an („Meldepflichtige Änderung: …“),
eine Benachrichtigung aller Verwalter und Freigeber ist **geplant** (P5).

**Meldestand** — wie weit eine Steuermeldung eines Zeitraums ist: offen, vorbereitet,
„1 von 2 Freigaben“, freigegeben, übermittelt oder „Abgabe im BZSt-Portal“; nach einer
Abgabe steht der Stand einer Berichtigung daneben („Berichtigung: …“)
(`accounti fristen --monate`, `/steuern/fristen`; im Browser: „Stand“).

**Meldeweg über accounti** — ab dem ersten Zeitraum, für den eine Meldeart über accounti
läuft (erste echte Übermittlung bzw. erste Freigabe), zählt accounti ihre Fristen als
überfällig; frühere Zeiträume gab der Betrieb anders ab.

**MT940** — älteres SWIFT-Format für Kontoauszüge, von vielen Banken noch angeboten;
accounti liest es und erzeugt es für den DATEV-Export der Kontoauszüge.

## N

**Nummernkreis** — fortlaufende, lückenlose Folge von Rechnungsnummern je Kürzel und Jahr
(§ 14 Abs. 4 Nr. 4 UStG verlangt eine einmalige Nummer); Lücken meldet eine Prüfregel.

## O

**OPOS (offene Posten)** — Rechnungen, die noch nicht oder nur teilweise bezahlt sind:
Forderungen gegenüber Debitoren und Verbindlichkeiten gegenüber Kreditoren (`opos`,
[Kapitel 6](06-rechnungen-kontakte-opos.md)). Im Browser „offene Rechnungen“.

**OSS (One-Stop-Shop)** — Verfahren, mit dem ein Unternehmen die Umsatzsteuer auf
Fernverkäufe und bestimmte Leistungen an Privatkunden in anderen EU-Ländern zentral beim
BZSt erklärt, statt sich in jedem Land zu registrieren (§ 18j UStG). Meldung je Quartal
(`marktplatz oss`); Teilnahme über `mandant.oss` ([Kapitel 8](08-steuern.md)).

## P

**Periodenwert** — Einstellung, die ab einem Zeitraum gilt, z. B.
`voranmeldungszeitraum: { 2026: monat, 2027: quartal }`
([Kapitel 2](02-einrichtung.md#steuerliche-grundwerte-und-periodenwerte)).

**Personenkonto** — eigenes Konto je Debitor oder Kreditor, damit offene Posten je
Geschäftspartner nachvollziehbar sind; im DATEV-Export eine Stelle länger als Sachkonten.

**Pflichtangaben** — Angaben, die eine Rechnung enthalten muss, damit der Empfänger die
Vorsteuer abziehen darf (§ 14 Abs. 4 UStG): u. a. Name und Anschrift beider Seiten,
Steuernummer oder USt-IdNr., Datum, Nummer, Leistung, Zeitpunkt, Entgelt, Steuersatz und
Steuerbetrag.

**Prüfregel** — automatische Prüfung auf Vollständigkeit, Richtigkeit, Zeitgerechtheit
und Ordnung mit Schweregrad Hinweis, Warnung oder Fehler (`accounti pruefen`,
[Kapitel 5](05-pruefen-und-freigeben.md)).

## R

**Rechenprobe** — Kontrolle, ob Netto, Steuer und Brutto eines Belegs zusammenpassen.

**Registry** — Abschnitt `gesellschaften` der globalen Konfiguration mit allen eigenen
Gesellschaften ([Kapitel 2](02-einrichtung.md#mehrere-gesellschaften)).

**Reverse Charge (§ 13b UStG)** — Umkehr der Steuerschuld: Nicht der Leistende, sondern der
unternehmerische Empfänger schuldet die Umsatzsteuer und zieht sie zugleich als Vorsteuer
ab, z. B. bei Leistungen ausländischer Unternehmer oder Bauleistungen. Die Rechnung trägt
keine Steuer, aber den Hinweis „Steuerschuldnerschaft des Leistungsempfängers“.
Steuerschlüssel 94 (19 %) bzw. 91 (7 %), Kennziffern 46/47 oder 84/85 und 67.

**Rolle** — Bündel von Rechten je Gesellschaft: `betrachter`, `buchhalter`, `freigeber`,
`verwalter` ([Kapitel 2](02-einrichtung.md#rollen)).

**Rückfrage** — Frage zu einem Beleg oder einer Buchung an eine Person, als Aufgabe
(„Später klären …“ im Browser, `aufgaben rueckfrage`).

## S

**Saldovortrag** — Übertrag der Schlussbestände der Bestandskonten als Eröffnungssalden
ins nächste Wirtschaftsjahr, verbunden mit der Jahressperre (`abschluss vortrag`).

**Sammelposten** — Wirtschaftsgüter über 250 € bis 1.000 € netto können in einem
jährlichen Sammelposten zusammengefasst und über fünf Jahre abgeschrieben werden (§ 6
Abs. 2a EStG); Wahlrecht statt [GWG](#g).

**SEPA-Datei** — Überweisungsauftrag im XML-Format `pain.001`, den accounti aus einem
freigegebenen Zahlungslauf erzeugt und der im Onlinebanking hochgeladen wird.

**Sicherheit eines Vorschlags (Confidence)** — Zahl zwischen 0 und 1 bzw. im Browser
„niedrig, mittel, hoch“: wie sicher accounti bei einer Kontierung ist. Ab
`llm.auto_buchen_schwelle` bucht accounti selbst, ab `llm.pruefung_schwelle` legt es zur
Prüfung vor, darunter ist von Hand zu kontieren.

**Skonto** — Preisnachlass bei Zahlung innerhalb einer Frist. Er mindert nachträglich das
Entgelt und damit Umsatzsteuer bzw. Vorsteuer (§ 17 UStG); accounti bucht die Korrektur
mit (`buchhaltung.skonto_erhalten`, `skonto_gewaehrt`).

**SKR03, SKR04** — siehe [Kontenrahmen](#k).

**Soll** — linke Seite eines Kontos bzw. Buchungssatzes. Aufwand, Forderungen und Zugänge
auf dem Bankkonto stehen im Soll. Ein Buchungssatz lautet „Soll an Haben“, z. B. „4980
an 1200“: Betriebsbedarf (Soll) bezahlt vom Bankkonto (Haben). Im Browser: „→ Betriebsbedarf
(4980)“.

**Sondervorauszahlung** — Vorauszahlung für die [Dauerfristverlängerung](#d) bei
monatlicher Abgabe: ein Elftel der Summe der Vorauszahlungen des Vorjahrs (§ 47 UStDV),
verrechnet in der Dezember-Anmeldung (Kz 39).

**Steuerschlüssel (BU-Schlüssel)** — DATEV-Kennzahl am Buchungssatz, die sagt, welche
Steuer im Betrag steckt und wie sie zu buchen ist. Die wichtigsten in accounti:

| Schlüssel | Bedeutung |
|-----------|-----------|
| 3 / 2 | Umsatzsteuer 19 % / 7 % |
| 9 / 8 | Vorsteuer 19 % / 7 % |
| 19 / 18 | innergemeinschaftlicher Erwerb 19 % / 7 % |
| 94 / 91 | § 13b (Reverse Charge) 19 % / 7 % |
| 40 | Aufhebung der Automatik (im DATEV-Export ohne Steuer auf einem Automatikkonto) |

Im Browser: „mit 19 % Vorsteuer“ statt „Steuerschlüssel 9“. Auf einem
[Automatikkonto](#a) entfällt der Schlüssel.

**Storno** — Aufhebung einer freigegebenen Buchung durch eine Gegenbuchung; das Original
bleibt sichtbar, Storno und Neubuchung verweisen aufeinander (Radierverbot, § 146 Abs. 4
AO). Im Browser „Buchung berichtigen (Storno)“.

**Summen- und Saldenliste (SuSa)** — Liste aller Konten mit Soll- und Habensummen und
Saldo zu einem Stichtag (`abschluss susa`).

**Systemdatenbank** — zentrale Datenbank für Benutzer, Rollen, Sitzungen und API-Token,
wenn mehrere Gesellschaften eingerichtet sind; ohne Registry ist es die Datenbank der
einen Gesellschaft.

## T

**TOTP (zweiter Faktor)** — zeitbasiertes Einmalpasswort nach RFC 6238: Eine
Authenticator-App erzeugt alle 30 Sekunden einen neuen [Einmalcode](#e). Einrichtung mit
`benutzer 2fa`; Ersatz bei verlorenem Gerät sind die zehn
[Wiederherstellungscodes](#w).

**Tresor-Schlüssel** — Schlüssel in `ACCOUNTI_SCHLUESSEL`, mit dem accounti Bankzugänge,
Postfach-Passwörter, die ELSTER-PIN, die Geheimnisse des zweiten Faktors und die
[Geheimnisse der Einstellungen](#g) (SMTP-Passwort, API-Schlüssel, Webhook-Adresse)
verschlüsselt (`bank schluessel`). Ohne ihn keine Anmeldung und kein Bankabruf.

## U

**Umsatz** — Bewegung auf einem Bank-, Kreditkarten- oder Zahlungsdienstkonto (in der CLI
auch „Transaktion“). Nicht zu verwechseln mit dem umsatzsteuerlichen Umsatz (Lieferung
oder Leistung, § 1 UStG).

**USt-IdNr. (Umsatzsteuer-Identifikationsnummer)** — EU-weite Nummer für den
Waren- und Dienstleistungsverkehr zwischen Unternehmen (§ 27a UStG). Für steuerfreie
ig. Lieferungen und Reverse Charge braucht es eine **qualifizierte Bestätigung** des BZSt
(Name und Anschrift geprüft, § 18e UStG; `kontakte pruefe-ustid`).

**USt-VA (Umsatzsteuer-Voranmeldung)** — monatliche oder vierteljährliche Meldung der
Umsatzsteuer an das Finanzamt, fällig am 10. Tag nach Ablauf des Zeitraums (§ 18 UStG);
accounti ermittelt die Kennziffern, prüft, lässt freigeben und übermittelt per ELSTER
(`ustva`, [Kapitel 8](08-steuern.md)).

## V

**Verfahrensdokumentation** — Beschreibung, wie die Buchführung organisiert ist: Abläufe,
Zuständigkeiten, Systeme, Kontrollen (GoBD Rz. 151 ff.). accounti erzeugt sie aus dem
eingerichteten System (`verfahrensdoku`), auch zu einem früheren Stichtag mit den Änderungen
der Einstellungen bis dahin (`--stichtag`,
[Kapitel 9](09-abschluss-und-gobd.md#zum-stichtag)); organisatorische Teile ergänzt das
Unternehmen selbst.

**Verwaltungsmodus** — **geplant** (P5): Nach einem Einmalcode darf eine Person zehn
Minuten lang weitere sicherheitsrelevante Einstellungen ändern.

**Verzugszinsen** — Zinsen ab Verzug (§ 288 BGB): 5 Prozentpunkte über dem
[Basiszinssatz](#b) gegenüber Verbrauchern, 9 Prozentpunkte im Geschäftsverkehr, dort
zusätzlich eine Pauschale von 40 € (§ 288 Abs. 5 BGB).

**Vier-Augen-Prinzip** — Eine Freigabe braucht zwei verschiedene Personen. In accounti
für Zahlungsläufe (`zahlung.vier_augen`) und für Steuermeldungen — USt-VA und
Dauerfristantrag, zwei Freigaben derselben Werte (`elster.vier_augen`,
[Kapitel 8](08-steuern.md#vier-augen-prinzip-für-steuermeldungen)) — schaltbar; aktiv lässt es
sich über einen [Antrag](#a) mit zweiter Person abschalten. Schaltet die Datenbank-Version
den Schalter für Steuermeldungen ein, kann eine Konfigurationsdatei ihn nicht abschalten.

**„1 von 2 Freigaben“** — Stand einer Voranmeldung unter dem [Vier-Augen-Prinzip](#v):
eine Person hat die Werte freigegeben, eine zweite fehlt. So steht es in der Fristenliste;
die Freigabeseite sagt „wartet auf eine zweite Person (freigegeben von …)“.

**Vorschlag** — Kontierung, die accounti selbst gefunden hat, mit Sicherheit und
Begründung (aus Beleg, Kontakt, Regel oder KI); wird erst mit der [Freigabe](#f) endgültig.

**Vorsteuer** — Umsatzsteuer, die ein Unternehmen in Eingangsrechnungen bezahlt und vom
Finanzamt zurückfordern darf (§ 15 UStG), wenn die Rechnung die [Pflichtangaben](#p)
enthält.

## W

**Wiederherstellungscode** — einer von zehn Ersatzcodes für den zweiten Faktor; jeder gilt
genau einmal. Neue Codes mit `benutzer codes` (die alten werden ungültig).

**Wirtschaftsjahr** — Zeitraum, für den der Gewinn ermittelt wird, in der Regel das
Kalenderjahr; abweichend nur in den Fällen des § 4a EStG. In accounti
`datev.wirtschaftsjahr_beginn`; `--jahr` meint das Kalenderjahr des Endes
([Kapitel 2](02-einrichtung.md#wirtschaftsjahr)).

## X

**XRechnung** — deutscher Standard der E-Rechnung (reines XML, Syntax UBL oder CII), bei
Rechnungen an öffentliche Auftraggeber vorgeschrieben und auch zwischen Unternehmen ein
zulässiges Format der E-Rechnung nach § 14 UStG. accounti liest und
erzeugt XRechnung und prüft sie mit dem KoSIT-Validator ([Kapitel 6](06-rechnungen-kontakte-opos.md)).

## Z

**Zahllast** — Umsatzsteuer abzüglich Vorsteuer eines Zeitraums, die an das Finanzamt zu
zahlen ist; accounti legt sie nach der Übermittlung als offenen Posten beim Finanzamt an.

**Zahlungslauf** — Sammlung von Überweisungen an Lieferanten, angelegt aus dem
Zahlungsvorschlag, geprüft, freigegeben und als [SEPA-Datei](#s) ausgegeben
([Kapitel 7](07-zahlungen-und-mahnwesen.md)).

**ZM (Zusammenfassende Meldung)** — Meldung der innergemeinschaftlichen Lieferungen und
sonstigen Leistungen je USt-IdNr. des Kunden an das BZSt (§ 18a UStG). accounti erstellt
eine Datei für den Import im Portal (`zm`).

**ZUGFeRD / Factur-X** — hybride E-Rechnung: eine PDF/A-3 mit eingebettetem XML nach EN 16931.
Lesbar für Menschen und Maschinen ([Kapitel 6](06-rechnungen-kontakte-opos.md)).

**Zweiter Faktor** — siehe [TOTP](#t).
