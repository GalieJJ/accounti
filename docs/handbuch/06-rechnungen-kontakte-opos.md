# 6 Rechnungen, Kontakte, offene Posten

Dieses Kapitel beschreibt, wie accounti Kunden und Lieferanten führt, eigene Rechnungen als
E-Rechnung schreibt und ausstellt und wie aus Rechnungen **offene Posten** werden, die
Zahlungen, Gutschriften und Guthaben ausgleichen. Ein offener Posten (OPOS) ist eine
gebuchte Rechnung, die noch nicht ganz bezahlt ist — als **Forderung** gegenüber einem
Kunden oder als **Verbindlichkeit** gegenüber einem Lieferanten.

Wozu: Rechnungen müssen die Pflichtangaben des § 14 Abs. 4 UStG tragen, lückenlos nummeriert
sein und im Inland zwischen Unternehmen zunehmend als E-Rechnung (EN 16931) ausgetauscht
werden. Offene Posten zeigen, wer noch zahlen muss, und sind Grundlage für Zahlungsläufe
([Kapitel 7](07-zahlungen-und-mahnwesen.md)), Mahnwesen und den Nachweis der Forderungen und
Verbindlichkeiten im Abschluss ([Kapitel 9](09-abschluss-und-gobd.md)).

## Wo wird was bedient?

| Funktion | CLI | Browser |
|----------|-----|---------|
| Kontakte anzeigen, bestätigen, bearbeiten | `accounti kontakte …` | — |
| USt-IdNr. beim BZSt bestätigen, Protokoll | `accounti kontakte pruefe-ustid`, `ustid-protokoll` | — |
| Ausgangsrechnung schreiben, ausstellen, senden | `accounti rechnung …` | — |
| Rechnungen auf Personenkonten buchen | `accounti opos verbuchen` | — |
| Offene Posten anzeigen | `accounti opos liste`, `opos staffel` | Übersicht (`/`): Kennzahl „Offene Posten“ und Liste „Fällige offene Posten“ (nur lesen) |
| Zahlungen zuordnen, Vorschläge entscheiden, verrechnen | `accounti opos zuordnen`, `vorschlaege`, `bestaetigen`, `ablehnen`, `verrechnen` | — |
| Offene Posten für Fremdsysteme | — | REST-API `GET /api/v1/offene-posten` ([Kapitel 10](10-integrationen.md)) |

Eine eigene Seite für Rechnungen, Kontakte oder die OPOS-Zuordnung gibt es im Browser nicht.
OPOS-Auswertungen im Browser sind **geplant** (Baustein 10b, Teil 2), ebenso die Karte
„Forderungen“ in der Übersicht (Baustein 10c, P2, erscheint erst mit 10b-2); siehe
[Bauplan](../bauplan.md).

## Überblick: der Weg einer Rechnung

**Ausgangsrechnung** (an Kunden):

1. Entwurf anlegen und Positionen erfassen (`rechnung neu`, `rechnung position`).
2. Vorschau prüfen (`rechnung zeigen`).
3. Ausstellen: Nummer vergeben, XRechnung und ZUGFeRD-PDF erzeugen, prüfen, archivieren
   (`rechnung ausstellen`).
4. Versenden per E-Mail (`rechnung senden`) oder die Dateien aus `rechnungen/` selbst
   weitergeben.
5. Auf das Debitorenkonto buchen; der offene Posten entsteht (`opos verbuchen`).
6. Zahlungseingang zuordnen (`import bank` bzw. `bank abrufen`, dann `opos zuordnen`), bei
   Verzug mahnen ([Kapitel 7](07-zahlungen-und-mahnwesen.md#mahnwesen)).

**Eingangsrechnung** (von Lieferanten):

1. Beleg einliefern und erkennen lassen ([Kapitel 3](03-belege.md)).
2. Auf das Kreditorenkonto buchen; der offene Posten entsteht (`opos verbuchen`). Neue
   Lieferanten legt accounti dabei an und legt sie zur Prüfung vor.
3. Lieferanten prüfen und bestätigen (`kontakte bestaetigen`), Buchungen prüfen
   ([Kapitel 5](05-pruefen-und-freigeben.md)).
4. Bezahlen über einen Zahlungslauf ([Kapitel 7](07-zahlungen-und-mahnwesen.md)) oder
   Zahlung zuordnen (`opos zuordnen`).

## Kontakte (Debitoren und Kreditoren)

**Wo:** CLI (`accounti kontakte …`).

Ein **Debitor** ist ein Kunde, ein **Kreditor** ein Lieferant. Jeder Kontakt bekommt ein
eigenes **Personenkonto**, damit offene Posten je Kunde und Lieferant geführt werden
(Kontokorrent, § 238 HGB). Die Nummernkreise stehen in der Konfiguration:

| Schlüssel (`buchhaltung`) | Standard | Bedeutung |
|---------------------------|----------|-----------|
| `debitoren_von`, `debitoren_bis` | 10000–69999 | Kreis der Debitorenkonten (SKR03 und SKR04) |
| `kreditoren_von`, `kreditoren_bis` | 70000–99999 | Kreis der Kreditorenkonten |
| `standard_zahlungsziel_tage` | 14 | Fälligkeit, wenn weder Rechnung noch Kontakt ein Ziel nennen |
| `standard_aufwand` | 4900 | Aufwandskonto, wenn weder Kontakt noch Regelwerk eines kennen (→ Prüfung) |

### Wie Kontakte entstehen

Kontakte legt niemand von Hand an. `accounti opos verbuchen` sucht zu jeder Rechnung den
passenden Kontakt — in dieser Reihenfolge über **IBAN**, **USt-IdNr.** und **Namen** — und
legt ihn an, wenn es keinen gibt. Der Name wird dafür vereinheitlicht (Rechtsform,
Satzzeichen, Umlaute, Groß/Klein), damit es einen Kontakt je Firma gibt und nicht einen je
Schreibweise. Ein Treffer darf dem Beleg nicht widersprechen:

- Eine andere USt-IdNr. ist ein anderes Unternehmen, auch bei gleicher IBAN (Factoring,
  Inkasso) oder gleichem Namen. Die Zusammenfassende Meldung geht je USt-IdNr.
  (§ 18a Abs. 7 Nr. 1 UStG).
- Nennt der Beleg ein anderes Land, zählt ein Namenstreffer nicht.
- Bei Kunden aus eigenen Rechnungen reicht der Name allein nicht: Zusammengeführt wird nur
  bei gleicher PLZ oder E-Mail-Adresse (zwei Privatkunden „Max Müller“ bleiben zwei
  Debitoren).
- Gleiche IBAN, aber anderer Name: Die Buchung geht zur Prüfung.

Kunden aus eigenen Ausgangsrechnungen gelten als geprüft. Lieferanten aus Eingangsrechnungen
haben den Status `pruefung`, bis ein Mensch sie bestätigt; solange zahlt accounti sie nicht
([Kapitel 7](07-zahlungen-und-mahnwesen.md#prüfungen-vor-der-freigabe)).

### Kontakte anzeigen, bestätigen, ändern

1. Neue Lieferanten anzeigen:

   ```bash
   accounti kontakte liste --status pruefung
   ```

   Ausgabe aus einem Probelauf (ohne `--status`):

   ```
                                          Kontakte
   ┏━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━┳━━━━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━┓
   ┃ Konto ┃ Name                   ┃ Ort          ┃ USt-IdNr.   ┃ Sachkonto ┃ Status   ┃
   ┡━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━╇━━━━━━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━┩
   │ 10000 │ Kunde GmbH             │ 10115 Berlin │ —           │ —         │ geprueft │
   │ 70000 │ Bürobedarf Müller GmbH │              │ DE111111111 │ —         │ pruefung │
   └───────┴────────────────────────┴──────────────┴─────────────┴───────────┴──────────┘
   ```

2. Stammdaten und offene Posten eines Kontakts ansehen (Personenkonto oder Anfang der ID):

   ```bash
   accounti kontakte zeigen 10000
   ```

   ```
   Kunde GmbH (10000)
     Status             geprueft
     Anschrift          Kundenstraße 8, 10115 Berlin, DE
     USt-IdNr.          —
     Steuernummer       —
     IBAN               —
     E-Mail             rechnung@kunde.example
     Sachkonto          —
     Zahlungsziel       —
     Offene Posten      1 · 1.185,20 €
   ```

3. Lieferanten nach Prüfung bestätigen:

   ```bash
   accounti kontakte bestaetigen 70000
   ```

   ```
   Bestätigt: Bürobedarf Müller GmbH (70000)
   ```

4. Stammdaten ergänzen oder ändern:

   ```bash
   accounti kontakte bearbeiten 70000 --sachkonto 4930 --plz 80331 --ort München \
     --strasse "Lindwurmstraße 1"
   ```

   ```
   Geändert: Bürobedarf Müller GmbH — ort, plz, sachkonto, strasse
   ```

Optionen von `kontakte liste` und `kontakte bearbeiten`:

| Option | Befehl | Bedeutung |
|--------|--------|-----------|
| `--typ kreditor\|debitor` | `liste` | nur Lieferanten bzw. Kunden |
| `--status geprueft\|pruefung` | `liste` | nur bestätigte bzw. zu prüfende Kontakte |
| `--name` | `bearbeiten` | Name |
| `--sachkonto` | `bearbeiten` | Vorschlag für Buchungen (z. B. Aufwandskonto eines Lieferanten) |
| `--zahlungsziel` | `bearbeiten` | Zahlungsziel in Tagen — gilt, wenn die Rechnung keine Fälligkeit nennt |
| `--skonto-prozent`, `--skonto-tage` | `bearbeiten` | Skonto des Kontakts, wenn die Rechnung keines nennt |
| `--ust-id`, `--steuernummer` | `bearbeiten` | Steuerangaben |
| `--iban` | `bearbeiten` | Bankverbindung — maßgeblich für Zahlungsläufe ([Kapitel 7](07-zahlungen-und-mahnwesen.md#iban-abweichung-klären)) |
| `--email`, `--strasse`, `--plz`, `--ort` | `bearbeiten` | Anschrift und E-Mail |
| `--land` | `bearbeiten` | Ländercode nach ISO 3166 (z. B. `AT`); bestimmt u. a. Kz 46/47 bei § 13b UStG |

Die Fälligkeit eines offenen Postens kommt zuerst aus der Rechnung, dann aus dem
Zahlungsziel des Kontakts, zuletzt aus `buchhaltung.standard_zahlungsziel_tage`; für Skonto
gilt dasselbe.

## USt-IdNr. beim BZSt bestätigen

**Wo:** CLI. Rechtsgrundlage: § 18e UStG, § 6a Abs. 1 Nr. 4 UStG.

Eine steuerfreie **innergemeinschaftliche Lieferung** (ig. Lieferung, Lieferung an ein
Unternehmen in einem anderen EU-Staat) und **Reverse Charge** bei Leistungen an
EU-Unternehmen setzen eine gültige USt-IdNr. des Abnehmers voraus — und im Streitfall den
Nachweis, dass sie geprüft wurde. accounti fragt dafür beim Bundeszentralamt für Steuern
(BZSt) über die eVatR-REST-Schnittstelle an und hält jede Abfrage mit der Rohantwort in einem
Protokoll fest, das nur wachsen kann (Hash-Kette, unter SQLite zusätzlich per Trigger
gesperrt).

1. Sicherstellen, dass die eigene USt-IdNr. in `mandant.ust_id` steht — sie ist Teil jeder
   Anfrage.
2. Beim Kontakt Name, Ort (und möglichst Straße, PLZ) und USt-IdNr. pflegen
   (`kontakte bearbeiten`).
3. Qualifiziert bestätigen lassen:

   ```bash
   accounti kontakte pruefe-ustid 10001
   ```

   Ohne Name und Anschrift nur die Gültigkeit (`--einfach`). Eine einfache Bestätigung
   reicht für die Steuerfreiheit **nicht**.
4. Protokoll ansehen und auf Unverändertheit prüfen, auf Wunsch als CSV ablegen:

   ```bash
   accounti kontakte ustid-protokoll
   accounti kontakte ustid-protokoll ATU12345678 --csv ustid.csv
   ```

   Ausgabe bei leerem Protokoll aus dem Probelauf:

   ```
   Keine Einträge.
   Protokoll vollständig und unverändert — 0 Einträge, Hash-Kette geprüft
   ```

Wie accounti das Ergebnis bewertet:

| Ergebnis | Bedeutung für die Steuerfreiheit |
|----------|----------------------------------|
| gültig, qualifiziert bestätigt (Name und Ort stimmen) | reicht; abweichende Straße oder PLZ erscheinen als Hinweis |
| gültig, aber nur einfach bestätigt | reicht nicht — qualifiziert nachfragen |
| gültig, aber Name oder Ort stimmen nicht | reicht nicht — Stammdaten klären |
| gültig mit Besonderheit (`evatr-2008`) | reicht nicht — Rückfrage beim BZSt |
| nicht gültig | keine ig. Lieferung, kein Reverse Charge |

Im Vergleich der Antwort steht je Feld „stimmt“, „stimmt nicht“, „nicht angefragt“ oder
„nicht mitgeteilt“.

**Automatisch beim Ausstellen:** `rechnung ausstellen` fragt bei einer Rechnung mit
Steuerkategorie K (ig. Lieferung) oder AE (Reverse Charge) selbst beim BZSt an, wenn keine
qualifizierte Bestätigung aus den letzten `ustid_pruefung.max_alter_tage` Tagen vorliegt.
Ist die Nummer ungültig oder stimmen Name oder Ort nicht, wird die Rechnung nicht
ausgestellt. Die Voranmeldung meldet solche Umsätze als Fehler
([Kapitel 8](08-steuern.md#plausibilisierung)).

| Schlüssel (`ustid_pruefung`) | Standard | Bedeutung |
|------------------------------|----------|-----------|
| `max_alter_tage` | 30 | so lange vor dem Rechnungsdatum gilt eine Bestätigung |
| `timeout_sekunden` | 60 | Wartezeit je Anfrage (Rückfragen beim Mitgliedstaat dauern) |
| `url` | eVatR-Adresse des BZSt | nur für Tests ändern; alternativ `ACCOUNTI_EVATR_URL` |

## Ausgangsrechnungen

**Wo:** CLI (`accounti rechnung …`). Rechtsgrundlage: §§ 14, 14a UStG, § 33 UStDV.

accounti schreibt jede Ausgangsrechnung als **E-Rechnung**: ein XML nach EN 16931 (bei
vollständigen Kundendaten als **XRechnung**) und daraus ein **ZUGFeRD-PDF** (PDF/A-3 mit
eingebettetem XML), das Menschen lesen und Programme auswerten können. Seit 2025 müssen
Unternehmen im Inland E-Rechnungen empfangen können; die Pflicht zum Ausstellen gilt mit
Übergangsfristen (§ 14 UStG in der Fassung ab 01.01.2025, § 27 Abs. 38 UStG) — welche Fristen
für das eigene Unternehmen gelten, mit dem Steuerberater klären.

### Vorbereitung

1. Firmendaten in `mandant` vollständig eintragen — Name, Anschrift, USt-IdNr. oder
   Steuernummer, E-Mail (BT-34), Ansprechperson, Bankverbindung
   ([Kapitel 2 › Firmendaten](02-einrichtung.md#firmendaten-mandant)).
2. Nummernformat und Zahlungsziel festlegen (`mandant.rechnung`, siehe
   [Nummernkreise](#nummernkreise)).
3. Prüfwerkzeuge installieren — das KoSIT-Prüftool (prüft die XRechnung) und Mustang/veraPDF
   (prüft das ZUGFeRD-PDF). Beide brauchen Java:

   ```bash
   scripts/pruefwerkzeuge_installieren.sh
   ```

   Ohne sie lehnt `rechnung ausstellen` ab (siehe [Häufige Fehler](#häufige-fehler)).
4. Für den Versand per E-Mail den Abschnitt `versand` einrichten
   ([Rechnung senden](#rechnung-senden)).

### Rechnung schreiben und ausstellen

1. Entwurf anlegen:

   ```bash
   accounti rechnung neu --name "Kunde GmbH" --strasse "Kundenstraße 8" --plz 10115 \
     --ort Berlin --email rechnung@kunde.example --leistungsdatum 2026-09-30
   ```

   ```
   Entwurf ef24fec5 angelegt für Kunde GmbH
   Positionen: accounti rechnung position ef24fec5 --text .. --preis ..
   ```

2. Positionen hinzufügen (die Entwurfs-ID genügt mit ihrem Anfang). Den Steuersatz wählt
   accounti selbst aus dem Steuerfall:

   ```bash
   accounti rechnung position ef24fec5 --text "Beratung" --preis 120 --menge 8 --einheit HUR
   accounti rechnung position ef24fec5 --text "Fachbuch" --preis 40 --ermaessigt
   ```

   ```
   Position 1: Beratung — 960.00 EUR netto
   Position 2: Fachbuch — 40.00 EUR netto
   ```

3. Vorschau mit Steuer und Summen prüfen:

   ```bash
   accounti rechnung zeigen ef24fec5
   ```

   ```
   ENTWURF an Kunde GmbH (entwurf)
   ┏━━━━━┳━━━━━━━━━━━━━┳━━━━━━━┳━━━━━━━━┳━━━━━━━━┓
   ┃ Pos ┃ Bezeichnung ┃ Menge ┃  Netto ┃ Steuer ┃
   ┡━━━━━╇━━━━━━━━━━━━━╇━━━━━━━╇━━━━━━━━╇━━━━━━━━┩
   │ 1   │ Beratung    │ 8 HUR │ 960.00 │ S 19 % │
   │ 2   │ Fachbuch    │ 1 C62 │  40.00 │ S 7 %  │
   └─────┴─────────────┴───────┴────────┴────────┘
     S 19 %: Basis 960.00, Steuer 182.40
     S 7 %: Basis 40.00, Steuer 2.80
     Netto 1000.00 · Steuer 185.20 · Brutto 1185.20 EUR
   ```

   `zeigen` nennt auch fachliche Befunde (z. B. fehlende Pflichtangaben) und weist auf eine
   unvollständige Anschrift über 250 € hin.

4. Ausstellen:

   ```bash
   accounti rechnung ausstellen ef24fec5
   ```

   Dabei geschieht in einem Schritt:
   - Rechnungsdatum festlegen (heute oder `--datum`; nie in der Zukunft, nie in einem
     festgeschriebenen Monat),
   - nächste freie Nummer vergeben,
   - XML erzeugen und wie eine eingehende Rechnung fachlich prüfen,
   - XRechnung mit dem KoSIT-Prüftool, PDF mit Mustang/veraPDF prüfen,
   - XML und PDF unveränderbar im Belegarchiv ablegen (Aufbewahrung 8 Jahre nach
     § 147 Abs. 1 Nr. 4, Abs. 3 AO und § 14b UStG, siehe
     [Kapitel 12](12-betrieb-und-sicherheit.md)) und nach `rechnungen/` schreiben,
   - einen Beleg „Ausgangsrechnung“ anlegen.

   Scheitert eine Prüfung, wird nichts gespeichert und die Nummer bleibt frei.

   Ausgabe aus einem Probelauf (dort ohne installierte Prüfwerkzeuge, daher mit
   `--ohne-formale-pruefung` und `--datum 2026-10-01`):

   ```
   Rechnung 2026-0001 ausgestellt — 1185.20 EUR brutto → rechnungen/2026-0001.pdf (ZUGFeRD), .xml
   (XRechnung)
   Ohne formale Prüfung ausgestellt.
   ```

5. Liste der Entwürfe und Rechnungen:

   ```bash
   accounti rechnung liste
   ```

   ```
                        Ausgangsrechnungen
   ┏━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━━━━━┓
   ┃ ID       ┃ Nummer    ┃ Kunde      ┃   Netto ┃ Status      ┃
   ┡━━━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━━━━━┩
   │ ef24fec5 │ 2026-0001 │ Kunde GmbH │ 1000.00 │ ausgestellt │
   └──────────┴───────────┴────────────┴─────────┴─────────────┘
   ```

   Nach erfolgreichem Versand steht dort „versendet“.

6. Rechnung auf das Debitorenkonto buchen: [Rechnungen verbuchen](#rechnungen-verbuchen).

Optionen von `rechnung neu`:

| Option | Bedeutung |
|--------|-----------|
| `--name` | Name des Kunden (Pflicht, außer mit `--korrektur-zu`) |
| `--strasse`, `--plz`, `--ort` | Anschrift; über 250 € brutto Pflicht (§ 14 Abs. 4 Satz 1 Nr. 1 UStG) |
| `--land` | Ländercode ISO 3166-1, Standard `DE` |
| `--ust-id` | USt-IdNr. des Kunden — entscheidet bei EU-Kunden über ig. Lieferung bzw. Reverse Charge |
| `--email` | elektronische Adresse des Käufers (BT-49), für die XRechnung nötig |
| `--leitweg-id` | Leitweg-ID bzw. Käuferreferenz (öffentliche Auftraggeber) |
| `--privat` | Kunde ist Verbraucher |
| `--leistungsdatum` | Tag der Leistung, `JJJJ-MM-TT` |
| `--bestellnummer` | Bestellnummer des Kunden |
| `--notiz` | Freitext auf der Rechnung |
| `--skonto-prozent`, `--skonto-tage` | Skonto, nur zusammen; Satz größer 0 und kleiner 100 |
| `--korrektur-zu`, `--korrektur-art` | Gutschrift bzw. Rechnungskorrektur, siehe [unten](#gutschrift-und-rechnungskorrektur) |

Optionen von `rechnung position`:

| Option | Bedeutung |
|--------|-----------|
| `--text` | Bezeichnung (Pflicht) |
| `--preis` | Einzelpreis netto (Pflicht) |
| `--menge` | Menge, Standard 1 |
| `--einheit` | Einheit nach UN/ECE Rec. 20, z. B. `C62` Stück (Standard), `HUR` Stunde |
| `--ermaessigt` | ermäßigter Steuersatz |
| `--leistung` | Dienstleistung — an EU-Unternehmen Reverse Charge |
| `--elektronisch` | Telekommunikations-, Rundfunk- oder elektronische Leistung (§ 3a Abs. 5 UStG): an EU-Privatkunden mit OSS im Wohnsitzland steuerbar |

Optionen von `rechnung ausstellen`:

| Option | Bedeutung |
|--------|-----------|
| `--datum` | Rechnungsdatum `JJJJ-MM-TT` (Standard: heute) |
| `--ausgabe` | Verzeichnis für XML und PDF (Standard `rechnungen`) |
| `--archiv` | Belegarchiv (Standard `archiv/belege`) |
| `--ohne-formale-pruefung` (auch `--ohne-kosit`) | ohne KoSIT- und Mustang-Prüfung ausstellen — nicht empfohlen |

### Steuerfall und Format

accounti bestimmt Steuerkategorie und Hinweistext aus Kunde und Position:

| Fall | Kategorie | Hinweis auf der Rechnung |
|------|-----------|--------------------------|
| Inland, EU-Privatkunde ohne OSS | S (Regelsatz 19 % oder ermäßigt 7 %) | — |
| EU-Privatkunde mit OSS (`mandant.oss`) bei Fernverkauf oder `--elektronisch` | S mit dem Satz des Bestimmungslands | — |
| EU-Unternehmen mit USt-IdNr., Dienstleistung (`--leistung`) | AE (Reverse Charge) | Steuerschuldnerschaft des Leistungsempfängers (§ 13b UStG) |
| EU-Unternehmen mit USt-IdNr., Lieferung | K (ig. Lieferung) | Steuerfreie innergemeinschaftliche Lieferung (§ 4 Nr. 1b UStG) |
| Drittland, Lieferung | G (Ausfuhr) | Steuerfreie Ausfuhrlieferung (§ 4 Nr. 1a UStG) |

Für K und AE braucht es die qualifizierte Bestätigung der USt-IdNr.
([oben](#ust-idnr-beim-bzst-bestätigen)). Dienstleistungen an Privatkunden sind im Inland
steuerbar; OSS gilt nur für Fernverkäufe und `--elektronisch`. Ob ein Fall wirklich so
liegt (etwa Ort der Leistung), mit dem Steuerberater abstimmen.

**Format:** Mit E-Mail, PLZ und Ort des Kunden entsteht eine XRechnung. Fehlt bei einem
Privatkunden (`--privat`) eine dieser Angaben, entsteht die Rechnung nach EN 16931 ohne
XRechnung-Regeln (im B2C gibt es keine E-Rechnungspflicht); das KoSIT-Prüftool ist dann
nicht anwendbar, Mustang prüft das PDF. Einem Unternehmen ohne diese Angaben stellt
accounti keine Rechnung aus. Über 250 € brutto verlangt accounti außerdem Straße (oder
Postfach), PLZ und Ort des Empfängers; bis 250 € genügt bei einem Privatkunden der Name
(Kleinbetragsrechnung, § 33 UStDV).

**Verbraucher und Verzug:** Mit `mahnwesen.hinweis_30_tage: true` tragen Rechnungen an
Verbraucher den Hinweis nach § 286 Abs. 3 BGB; erst dann kommt ein Verbraucher 30 Tage nach
Fälligkeit ohne Mahnung in Verzug ([Kapitel 7](07-zahlungen-und-mahnwesen.md#mahnwesen)).

### Rechnung senden

**Wo:** CLI. Versendet wird die archivierte Datei, jeder Versuch steht im Versandprotokoll
(sichtbar in `rechnung zeigen`).

```bash
accounti rechnung senden 2026-0001                      # ZUGFeRD-PDF an die E-Mail des Kunden
accounti rechnung senden 2026-0001 --format xrechnung   # nur das XML
accounti rechnung senden 2026-0001 --an buchhaltung@kunde.example
accounti rechnung senden 2026-0001 --eml probe.eml      # nur in eine Datei schreiben, nicht senden
```

Mit `--eml` lässt sich die Nachricht vorab ansehen. Kopfzeilen aus einem Probelauf:

```
From: Meine Firma GmbH <rechnung@meine-firma.example>
To: rechnung@kunde.example
Bcc: buchhaltung@meine-firma.example
Subject: Rechnung 2026-0001 von Meine Firma GmbH
Content-Disposition: attachment; filename="2026-0001.pdf"
```

| Schlüssel (`versand`) | Bedeutung |
|-----------------------|-----------|
| `absender` | z. B. `"Meine Firma GmbH <rechnung@meine-firma.example>"` |
| `bcc` | Kopie an sich selbst (optional) |
| `antwort_an` | abweichende Antwortadresse (optional) |
| `smtp.host`, `smtp.port` | SMTP-Server, Standardport 587 |
| `smtp.benutzer`, `smtp.passwort` | Zugang; Passwort als `${ACCOUNTI_SMTP_PASSWORT}` |
| `smtp.verschluesselung` | `starttls` (Standard), `ssl` oder `keine` |
| `betreff`, `text` | eigene Texte mit Platzhaltern `{nummer}` `{firma}` `{datum}` `{faellig}` `{brutto}` `{format}` |

Derselbe Abschnitt dient Mahnungen per E-Mail und Benachrichtigungen.

### Gutschrift und Rechnungskorrektur

**Wo:** CLI. Rechtsgrundlage: § 17 UStG (Änderung der Bemessungsgrundlage), § 31 Abs. 5 UStDV.

Eine ausgestellte Rechnung wird nie geändert. Eine Minderung (Mangel, Rabatt, Rückgabe)
oder Berichtigung entsteht als eigenes Dokument mit eigener Nummer und Bezug auf die
ursprüngliche Rechnung (BT-25, Datum BT-26):

| `--korrektur-art` | Typcode | Inhalt |
|-------------------|---------|--------|
| `gutschrift` (Standard) | 381 | Minderung als positiver Betrag ausgewiesen |
| `korrektur` | 384 | Rechnungskorrektur: Differenz mit Vorzeichen |

„Gutschrift“ meint hier die kaufmännische Gutschrift (Minderung), nicht die Abrechnung durch
den Leistungsempfänger nach § 14 Abs. 2 Satz 2 UStG.

1. Entwurf mit Bezug anlegen — ohne `--name` übernimmt er den Kunden der Rechnung;
   `--strasse`, `--plz`, `--ort`, `--email`, `--ust-id`, `--leitweg-id` ergänzen ihn:

   ```bash
   accounti rechnung neu --korrektur-zu 2026-0001
   ```

   ```
   Entwurf e6be7a30 angelegt für Kunde GmbH
   Gutschrift zu Rechnung 2026-0001 — Positionen mit dem geminderten bzw. geänderten Betrag
   Positionen: accounti rechnung position e6be7a30 --text .. --preis ..
   ```

2. Position mit dem Minderungsbetrag erfassen, prüfen, ausstellen:

   ```bash
   accounti rechnung position e6be7a30 --text "Minderung wegen Mangel" --preis 100
   accounti rechnung zeigen e6be7a30
   accounti rechnung ausstellen e6be7a30
   ```

   ```
   Rechnung 2026-0002 ausgestellt — -119.00 EUR brutto → rechnungen/2026-0002.pdf (ZUGFeRD), .xml
   (XRechnung)
   ```

3. Verbuchen — die Gutschrift wird mit der noch offenen Rechnung desselben Kunden
   verrechnet:

   ```bash
   accounti opos verbuchen
   ```

   ```
   2026-0002 → Debitor 10000 Kunde GmbH (erkannt über Bezug auf 2026-0001 (BT-25)) · -119,00 € fällig
   31.12.2026 · 1 Buchungen
     mit Rechnung 2026-0001 verrechnet: 119.00 € (Rest 2026-0001 1066.20 €) — accounti opos liste
   ```

Die Korrektur muss mindestens das Datum der ursprünglichen Rechnung tragen. Ein Entwurf
selbst wird nicht korrigiert, sondern direkt geändert (weitere Positionen).

### Nummernkreise

**Wo:** Datei oder `accounti einstellungen` (`mandant.rechnung.nummernformat`,
`mandant.kuerzel`).

Rechnungsnummern müssen einmalig sein (§ 14 Abs. 4 Satz 1 Nr. 4 UStG). accounti vergibt sie
**lückenlos je Kürzel und Jahr**:

- `nummernformat` enthält `{nummer}` (Pflicht) und optional `{jahr}`, z. B.
  `"{jahr}-{nummer:04d}"` (Standard, ergibt `2026-0001`) oder `"RE-{jahr}-{nummer:05d}"`.
  Andere Platzhalter sind nicht erlaubt.
- Mit `{jahr}` beginnt der Kreis jedes Jahr neu, ohne `{jahr}` zählt er jahresübergreifend
  weiter.
- Schlüssel des Kreises ist `mandant.kuerzel` (ohne Angabe der Firmenname); jede Gesellschaft
  hat ihren eigenen Kreis.
- Die Nummer entsteht erst beim Ausstellen. Scheitert das Ausstellen, wird zurückgerollt und
  die Nummer bleibt frei — so entstehen keine Lücken.
- Nach einem Wechsel des Formats überspringt accounti Nummern, die es schon gibt.

Ein ungültiges Format lehnt accounti beim Laden der Konfiguration ab, z. B. „braucht
{nummer} — sonst bekäme jede Rechnung dieselbe Nummer“.

### Eingehende E-Rechnung prüfen

`accounti rechnung pruefen DATEI [--kosit]` liest eine XRechnung oder ein ZUGFeRD-PDF und
prüft es, ohne es zu importieren. Einzelheiten zum Belegeingang:
[Kapitel 3](03-belege.md).

## Offene Posten

**Wo:** CLI (`accounti opos …`); lesen auch in der Übersicht im Browser und über die
REST-API.

### Rechnungen verbuchen

`accounti opos verbuchen` bucht alle erfassten, noch nicht gebuchten Rechnungen auf
Personenkonten und legt je Rechnung einen offenen Posten an:

- **Eingang:** Aufwand an Kreditor, Vorsteuer über den Steuerschlüssel.
- **Ausgang:** Debitor an Erlös, Erlöskonto nach Steuerkategorie im eingestellten
  Kontenrahmen.

```bash
accounti opos verbuchen
```

Ausgabe aus dem Probelauf (zuerst die Ausgangsrechnung, später eine Eingangsrechnung):

```
2026-0001 → Debitor 10000 Kunde GmbH (neu) · 1.185,20 € fällig 15.10.2026 · 2 Buchungen
  gebucht zum Leistungsdatum 30.09.2026 statt zum Rechnungsdatum 01.10.2026: die Umsatzsteuer
entsteht mit Ablauf des Voranmeldungszeitraums der Leistung (§ 13 Abs. 1 Nr. 1 Buchst. a UStG)
Nächster Schritt: Bankumsätze importieren und 'accounti opos zuordnen' vor 'accounti classify'
ausführen.
```

```
RE-2026-0042 → Kreditor 70000 Bürobedarf Müller GmbH (neu, zur Prüfung) · 172,50 € fällig 24.12.2026
· 2 Buchungen, 2 zur Prüfung
```

Buchungen „zur Prüfung“ entscheidet ein Mensch ([Kapitel 5](05-pruefen-und-freigeben.md));
solange sperren sie die Voranmeldung ihres Zeitraums.

**Buchungstag** — wann accounti bucht:

| Fall | Buchungstag | Grundlage |
|------|-------------|-----------|
| Eingangsrechnung | Belegdatum | § 15 Abs. 1 Nr. 1 UStG |
| § 13b-Teil, ig. Erwerb | Tag, an dem die Steuer des Empfängers entsteht (sonstige Leistung eines EU-Unternehmers: Leistungsmonat; sonst mit der Rechnung, spätestens Ende des Folgemonats) | § 13b Abs. 1, 2 UStG, § 13 Abs. 1 Nr. 6 UStG |
| Gutschrift des Lieferanten | ihr Belegdatum | § 17 Abs. 1 Satz 8 UStG |
| Ausgangsrechnung, Leistung in früherem Monat | Leistungsdatum | § 13 Abs. 1 Nr. 1 Buchst. a UStG |
| ig. Lieferung | Rechnungsmonat, spätestens Ende des Folgemonats der Lieferung | § 13 Abs. 1 Nr. 6 UStG |
| Gutschrift/Korrektur an Kunden | ihr Datum | § 17 Abs. 1 Satz 8 UStG |
| Eingangsrechnung erst im Folgejahr (Bilanzierung) | Aufwand im alten Jahr, Vorsteuer zunächst auf „Vorsteuer im Folgejahr abziehbar“ (SKR03 1548, SKR04 1434), Umbuchung im Eingangsmonat | § 15 Abs. 1 Nr. 1 UStG |

Fälligkeit und Skonto des offenen Postens bleiben beim Belegdatum.

**Festgeschriebener Monat:** Eine Ausgangsrechnung bucht accounti nie still später. Liegt ihr
umsatzsteuerlicher Monat in einem festgeschriebenen Zeitraum, nennt schon
`rechnung ausstellen` den Weg: Monat begründet öffnen (`accounti periode oeffnen JJJJ-MM
--grund …`, [Kapitel 9](09-abschluss-und-gobd.md)) und die Voranmeldung berichtigen. Für
Eingangsrechnungen, deren Monat gesperrt ist, wählt `--buchungsdatum` den Tag:

| `--buchungsdatum` | Buchungstag (nur für Rechnungen eines gesperrten Monats) |
|-------------------|------------------------------------------------------------|
| `beleg` (Standard) | Belegdatum — scheitert am gesperrten Monat |
| `eingang` | Tag der Erfassung in accounti |
| `offen` | erster offener Tag ab dem späteren von Beleg- und Eingangsdatum |
| `JJJJ-MM-TT` | fester Tag |

Bei Bilanzierung nie über den Jahreswechsel. Ist die Voranmeldung eines Zeitraums schon
übermittelt, weist `opos verbuchen` auf die Berichtigung hin (§ 153 Abs. 1 AO); bei einer
Minderung als Möglichkeit, nicht als Pflicht.

**Rechnungen ohne Umsatzsteuer** (§ 13b, ig. Lieferung an uns, § 19, § 4 UStG) erkennt
accounti am Hinweistext; bei § 13b schlägt es Steuerschlüssel 94, bei ig. Erwerb 19 vor —
immer zur Prüfung. Einzelheiten zu Gutschriften von Lieferanten und Korrekturbelegen im
[README](../../README.md#offene-posten).

### Offene Posten anzeigen

1. Liste zum Stichtag (Standard: heute):

   ```bash
   accounti opos liste
   accounti opos liste --richtung eingang --faellig
   accounti opos liste --stichtag 2026-12-31
   ```

   Ausgabe aus dem Probelauf:

   ```
                                  Offene Posten zum 17.12.2026
   ┏━━━━━━━━━━┳━━━━━━┳━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━━━┓
   ┃ Fällig   ┃ Tage ┃ Konto ┃ Kontakt                ┃ Beleg        ┃     Rest ┃ Skonto bis ┃
   ┡━━━━━━━━━━╇━━━━━━╇━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━━━┩
   │ 15.10.26 │   63 │ 10000 │ Kunde GmbH             │ 2026-0001    │ 1.185,20 │ —          │
   │ 24.12.26 │   -7 │ 70000 │ Bürobedarf Müller GmbH │ RE-2026-0042 │   172,50 │ 17.12.26   │
   └──────────┴──────┴───────┴────────────────────────┴──────────────┴──────────┴────────────┘
     2 Posten · Rest 1.357,70 €
   ```

   „Tage“ zählt die Tage seit Fälligkeit (negativ: noch nicht fällig).

2. Fälligkeitsstaffel (Altersstruktur) zum Stichtag:

   ```bash
   accounti opos staffel --stichtag 2026-12-17
   ```

   ```
           Fälligkeitsstaffel zum 17.12.2026
   ┏━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━┓
   ┃ Überfällig   ┃ Verbindlichkeiten ┃ Forderungen ┃
   ┡━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━┩
   │ nicht fällig │            172,50 │        0,00 │
   │ 1–30 Tage    │              0,00 │        0,00 │
   │ 31–60 Tage   │              0,00 │        0,00 │
   │ 61–90 Tage   │              0,00 │    1.185,20 │
   │ über 90 Tage │              0,00 │        0,00 │
   │ Summe        │            172,50 │    1.185,20 │
   └──────────────┴───────────────────┴─────────────┘
   ```

| Option (`opos liste`) | Bedeutung |
|-----------------------|-----------|
| `--richtung eingang\|ausgang` | nur Verbindlichkeiten bzw. Forderungen |
| `--faellig` | nur fällige Posten |
| `--stichtag JJJJ-MM-TT` | Stand zum Ende dieses Tages: Posten, die bis dahin gebucht waren, mit dem Rest nach Zahlungen und Verrechnungen bis dahin |

Die Liste zum Stichtag ist eine **Stichtagsliste** (Nachweis der Forderungen und
Verbindlichkeiten im Abschluss) und stimmt mit der Summen- und Saldenliste desselben Tags
überein: Saldo eines Personenkontos = Summe seiner offenen Posten (GoBD Rz. 58 ff.,
§ 239 Abs. 2 HGB). Abweichungen meldet die Abschlussprüfung
([Kapitel 9](09-abschluss-und-gobd.md)).

**Im Browser:** Die Übersicht (`/`) zeigt die Zahl und Summe aller offenen Posten und bis zu 20
fällige Posten (Fällig, Kontakt, Beleg, Rest). Bearbeiten lässt sich dort nichts.

### Zahlungen zuordnen

Bankumsätze gleichen offene Posten aus. `opos zuordnen` läuft **vor** `classify`, damit eine
Zahlung nicht zusätzlich als Aufwand oder Erlös gebucht wird
([Kapitel 4](04-bank-und-kontierung.md); `bank lauf` hält diese Reihenfolge ein).

accounti ordnet in drei Stufen zu, deterministisch vor unscharf:

| Stufe | Erkennt | Folge |
|-------|---------|-------|
| A Referenz | Belegnummer im Verwendungszweck | eindeutig: sofort ausgeglichen (voll, Skonto in der Frist, Teilzahlung) |
| B Exakt | genau ein Posten des Kontakts über genau diesen Betrag | sofort ausgeglichen |
| C Unscharf | Skonto ohne Referenz, Summe mehrerer Posten, Teilbetrag, Überzahlung, unbekannter Zahler | nur ein **Vorschlag** |

Vorgelegt wird auch jeder Treffer, bei dem der Zahler nicht der Kontakt des Postens ist, und
eine Nummer, die nur als Datum im Verwendungszweck steht.

1. Bankumsätze einlesen (`accounti import bank …` oder `accounti bank abrufen`,
   [Kapitel 4](04-bank-und-kontierung.md)).
2. Zuordnen:

   ```bash
   accounti opos zuordnen
   accounti opos zuordnen --period 2026-12        # nur ein Monat
   ```

   Ausgabe aus dem Probelauf (Zahlung mit Skonto und Rechnungsnummer im Verwendungszweck):

   ```
   17.12.2026 -169,05 € → RE-2026-0042 169,05 (Skonto 3,45) · Skonto
   1 ausgeglichen, 0 Vorschläge, 0 ohne passenden Posten (→ classify oder von Hand: accounti opos
   zuordnen --transaktion <ID> --posten <Nr>).
   ```

3. Vorschläge ansehen und entscheiden:

   ```bash
   accounti opos vorschlaege
   ```

   ```
                         Zuordnungsvorschläge
   ┏━━━━━━━━━━┳━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━┓
   ┃ ID       ┃ Datum      ┃ Betrag ┃ Posten           ┃ Stufe     ┃
   ┡━━━━━━━━━━╇━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━┩
   │ 7a106e53 │ 17.12.2026 │ 500,00 │ 2026-0001 500,00 │ teil 0.50 │
   └──────────┴────────────┴────────┴──────────────────┴───────────┘
     7a106e53  Kunde GmbH: Teilbetrag auf den ältesten offenen Posten — Teilzahlung
   ```

   ```bash
   accounti opos bestaetigen 7a106e53                       # buchen
   accounti opos bestaetigen <ID> --skonto RW-8890=53,55    # Skonto auf diesen Posten anerkennen
   accounti opos ablehnen <ID>                              # Zahlung geht zurück in die Kontierung
   ```

   ```
   Vorschlag 7a106e53 gebucht — 1 Buchungen
   ```

   `--skonto BELEGNR=BETRAG` ist wiederholbar und bucht das Skonto mit Korrektur der
   Umsatz- bzw. Vorsteuer.

4. Was übrig bleibt, von Hand zuordnen. Die ID des Umsatzes zeigt `accounti bank offen`:

   ```bash
   accounti opos zuordnen --transaktion 964eac0d --posten 2026-0001
   ```

   `--posten` ist wiederholbar: Gutschriften und Guthaben werden ganz genommen, der Betrag
   verteilt sich in der angegebenen Reihenfolge, ein Überschuss bleibt als Guthaben auf dem
   letzten Posten.

**Skonto:** Ein gezogenes Skonto bucht accounti auf das Skontokonto **und** korrigiert die
Umsatz- bzw. Vorsteuer anteilig (§ 17 Abs. 1 UStG). Es gilt noch, wenn die Bank bis zu
`buchhaltung.skonto_karenz_tage` (Standard 3) nach Fristende bucht. Die Skontokonten je
Steuersatz stehen in `buchhaltung.skonto_erhalten` und `skonto_gewaehrt` (bei SKR04
umstellen, [Kapitel 2](02-einrichtung.md#kontenrahmen-skr03-und-skr04)).

**Wer zuordnet:** Ohne eingerichtete Benutzer steht `--von`, `ACCOUNTI_BENUTZER` oder der
Anmeldename im Journal. Mit Benutzern verlangen `zuordnen --transaktion`, `bestaetigen`,
`ablehnen` und `verrechnen` das Recht, Buchungen freizugeben, und einen Einmalcode
([Kapitel 2](02-einrichtung.md#benutzer-rollen-und-zweiter-faktor)).

### Guthaben und Verrechnung

Ein **Guthaben** ist ein offener Posten mit negativem Rest: eine Gutschrift, eine
Rechnungskorrektur oder eine Überzahlung. Eine Überzahlung schließt den Posten nicht — sein
Rest wird negativ und steht als Guthaben des Kontakts in der Liste, so wie auf dem
Personenkonto.

Beispiel aus dem Probelauf: Der Kunde zahlt 600 € auf einen Rest von 566,20 €.

```
  964eac0d  Kunde GmbH: einziger offener Posten 2026-0001, Betrag übersteigt den Rest um 33.80 —
Überschuss bliebe als Guthaben — Restzahlung
```

Nach `opos bestaetigen`:

```
                            Offene Posten zum 17.12.2026
┏━━━━━━━━━━┳━━━━━━┳━━━━━━━┳━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━━━┓
┃ Fällig   ┃ Tage ┃ Konto ┃ Kontakt    ┃ Beleg                ┃   Rest ┃ Skonto bis ┃
┡━━━━━━━━━━╇━━━━━━╇━━━━━━━╇━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━━━┩
│ 15.10.26 │   63 │ 10000 │ Kunde GmbH │ 2026-0001 (Guthaben) │ -33,80 │ —          │
└──────────┴──────┴───────┴────────────┴──────────────────────┴────────┴────────────┘
```

Ein Guthaben wird entweder erstattet (Zahlung in Gegenrichtung, `opos zuordnen`) oder mit
einem anderen offenen Posten **desselben Kontakts und derselben Richtung** verrechnet. Die
Verrechnung bucht nichts — beide Posten stehen auf demselben Personenkonto, dessen Saldo
schon stimmt. Sie gleicht die Posten aus und hält den Vorgang im Journal fest:

```bash
accounti opos verrechnen 2026-0001 2026-0003 --grund "Guthaben aus Überzahlung"
```

```
2026-0001 gegen 2026-0003 33,80 € am 17.12.2026 · Rest 2026-0003 25,70 €, 2026-0001 0,00 €
```

| Option (`opos verrechnen`) | Bedeutung |
|----------------------------|-----------|
| `POSTEN …` | Belegnummern oder IDs: Gutschriften/Guthaben und die Posten, gegen die sie verrechnet werden |
| `--datum` | Tag der Verrechnung (Standard: heute); frühestens wenn beide Forderungen bestehen (§ 387 BGB) |
| `--grund` | Vermerk |
| `--von` | wer verrechnet |

Eine Gutschrift mit Bezug auf eine Rechnung (BT-25) verrechnet `opos verbuchen` selbst.
Solange ein Kunde ein Guthaben hat, mahnt accounti seine Rechnungen nicht, sondern verlangt
zuerst die Verrechnung ([Kapitel 7](07-zahlungen-und-mahnwesen.md#mahnwesen)).

## Grenzen

- **Keine Browser-Seiten** für Rechnungen, Kontakte, OPOS-Zuordnung und Verrechnung. Im
  Browser stehen nur die fälligen offenen Posten in der Übersicht. OPOS-Auswertungen im
  Browser sind **geplant** (10b, Teil 2).
- Kontakte entstehen nur über `opos verbuchen`; einen Kontakt von Hand anlegen, löschen oder
  zwei Kontakte zusammenführen kann accounti nicht.
- Im Entwurf einer Ausgangsrechnung lassen sich Positionen nur hinzufügen, nicht ändern
  oder löschen; einen Entwurf zu löschen bietet die CLI nicht an.
- Ausgangsrechnungen nur in Euro; keine Abschlags- oder Schlussrechnungen als eigener Typ.
- Nicht steuerbare Leistungen an Kunden im Drittland (Kategorie O, § 3a Abs. 2 bzw. Abs. 5
  UStG) stellt accounti noch nicht aus.
- `rechnung ausstellen` braucht KoSIT-Prüftool und Mustang (Java); ohne sie nur mit
  `--ohne-formale-pruefung`.
- Versand nur per E-Mail (SMTP), nicht über Portale (z. B. ZRE/OZG-RE der öffentlichen
  Hand) oder Peppol.
- Aufrechnung zwischen Forderung und Verbindlichkeit (zwei Personenkonten) bucht accounti
  nicht.
- Die USt-IdNr.-Prüfung braucht eine Verbindung zum BZSt; ohne sie stellt accounti keine
  K- oder AE-Rechnung ohne vorhandene Bestätigung aus.

## Häufige Fehler

| Meldung | Ursache und Abhilfe |
|---------|---------------------|
| `KoSIT-Prüftool und Mustang nicht installiert — die E-Rechnung kann nicht formal geprüft werden.` | `scripts/pruefwerkzeuge_installieren.sh` ausführen (Java nötig). Nur im Ausnahmefall `--ohne-formale-pruefung`. |
| `Nicht ausgestellt: USt-IdNr. … des Kunden nicht bestätigt: … Ohne qualifizierte Bestätigung des BZSt keine steuerfreie innergemeinschaftliche Lieferung` | Name, Ort und USt-IdNr. am Kunden prüfen (`rechnung neu --ust-id`, `kontakte bearbeiten`), `kontakte pruefe-ustid` wiederholen. |
| `Für die XRechnung fehlt: E-Mail des Kunden (elektronische Adresse, BT-49), …` | E-Mail, PLZ und Ort angeben (`rechnung neu --email … --plz … --ort …`); bei Verbrauchern `--privat`. |
| `Anschrift über 250 € unvollständig (§ 14 Abs. 4 Satz 1 Nr. 1 UStG): …` | Straße, PLZ und Ort ergänzen; beim Ausstellen lehnt accounti sonst ab. |
| `Rechnungsdatum … liegt in der Zukunft` / `in einen festgeschriebenen Zeitraum wird keine Rechnung ausgestellt` | `--datum` weglassen (heute) bzw. ein Datum in einem offenen Monat wählen. |
| `Rechnung … ist noch nicht ausgestellt — einen Entwurf ändert man direkt` | `--korrektur-zu` nur für ausgestellte Rechnungen; einen Entwurf um Positionen ergänzen. |
| `Umgebungsvariable ACCOUNTI_SMTP_PASSWORT ist nicht gesetzt` | Variable setzen — auch `rechnung senden --eml` liest den Abschnitt `versand` vollständig. |
| `Skonto: --skonto-prozent und --skonto-tage nur zusammen angeben` | beide Optionen angeben; Satz größer 0 und kleiner 100. |
| Lieferant mit Status `pruefung` wird nicht bezahlt | `kontakte bestaetigen KONTO` nach Prüfung der Stammdaten. |
| Zahlung bleibt „ohne passenden Posten“ | Rechnung schon verbucht? (`opos verbuchen`); sonst `opos zuordnen --transaktion ID --posten NR`. |
| Offene Posten passen nicht zur Saldenliste | `opos liste --stichtag` mit demselben Tag wie die Saldenliste vergleichen; Abschlussprüfungen in [Kapitel 9](09-abschluss-und-gobd.md). |
