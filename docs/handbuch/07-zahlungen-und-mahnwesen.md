# 7 Zahlungen und Mahnwesen

Dieses Kapitel beschreibt drei Abläufe rund ums Geld: Lieferantenrechnungen über einen
**Zahlungslauf** bezahlen, säumige Kunden über das **Mahnwesen** erinnern und Bargeschäfte im
**Kassenbuch** erfassen.

Wozu: Ein Zahlungslauf bündelt fällige Rechnungen, nutzt Skontofristen, prüft jede Zahlung
gegen Betrug und Doppelzahlung und erzeugt eine SEPA-Datei für das Onlinebanking — Geld
fließt erst, wenn ein Mensch freigegeben hat. Das Mahnwesen rechnet Verzug, Verzugszinsen
und Pauschale nach §§ 286, 288 BGB und schreibt die Mahnung. Das Kassenbuch hält Bareinnahmen
und -ausgaben täglich fest (§ 146 Abs. 1 Satz 2 AO).

Grundlage sind die offenen Posten aus [Kapitel 6](06-rechnungen-kontakte-opos.md).

## Wo wird was bedient?

| Funktion | CLI | Browser |
|----------|-----|---------|
| Zahlungsvorschlag, Lauf anlegen, prüfen, SEPA-Datei, Storno, Sperre | `accounti zahlung …` | — |
| Zahlungslauf freigeben | `accounti zahlung freigeben` | **Freigaben** (`/freigaben`), mit Einmalcode |
| Zahlungsläufe im Entwurf zählen | `accounti zahlung liste --status entwurf` | Übersicht (`/`): Karte „Wartet auf Freigabe“, Zähler an „Freigaben“ (beide mit Freigaberecht, samt Voranmeldungen) |
| Mahnlauf, Mahnschreiben, Versand, Mahnsperre | `accounti mahnwesen …` | — |
| Kassenbuch | `accounti kasse …` | — |

**Im Browser** (Baustein 10c, P2): Freigaben „unterwegs“ mit Karten, die vor der Freigabe die
Zahlungen zeigen ([Kapitel 11](11-weboberflaeche.md#zahlungslauf)). **Geplant:** die
Übersichtskarte „Zahlungen“ (fällige Verbindlichkeiten, auslaufendes
Skonto; erscheint erst mit 10b-2). Zahlungsvorschlag und Mahnwesen bleiben laut
[Bauplan](../bauplan.md) vorerst CLI.

## Zahlungsverkehr

**Wo:** CLI; Freigabe auch im Browser.

Ein Zahlungslauf durchläuft feste Zustände; jeder Übergang steht mit Person und Zeitpunkt im
Protokoll des Laufs, das nur wachsen kann:

```
entwurf ──freigeben──▶ freigegeben ──sepa──▶ eingereicht ──abgleichen──▶ ausgefuehrt
   │                       │                     │
   └───────────── stornieren (mit Grund) ────────┘──▶ storniert
```

| Zustand | Bedeutung |
|---------|-----------|
| `entwurf` | frei änderbar (Zahlungen entfernen) |
| `freigegeben` | unveränderbar; die SEPA-Datei darf erzeugt werden |
| `eingereicht` | SEPA-Datei erzeugt — ab jetzt kann Geld fließen |
| `ausgefuehrt` | alle Posten durch Bankumsätze ausgeglichen |
| `storniert` | verworfen, die Posten sind wieder frei |

### Einstellungen (`zahlung`)

**Wo:** Datei oder `accounti einstellungen`
([Kapitel 2](02-einrichtung.md#einstellungen-in-der-datenbank)). Der Abschnitt ist optional;
ohne ihn gelten die Standards. Änderungen an `vier_augen`, `ersteller_darf_freigeben`,
`freigeber`, den Höchstbeträgen und `auftraggeber` sind meldepflichtig; wer bei aktivem
`vier_augen` eine dieser Kontrollen lockert, stellt einen
[Antrag](02-einrichtung.md#bestätigung-und-anträge), den eine zweite Person mit dem Recht
„Zahlungsläufe freigeben“ bestätigt.

| Schlüssel | Standard | Bedeutung |
|-----------|----------|-----------|
| `vorlauf_tage` | 3 | Skontofristen und Fälligkeiten so weit voraus einplanen |
| `skonto_ziehen` | `true` | Skonto nutzen, solange die Frist läuft |
| `mindestbetrag`, `hoechstbetrag` | — | Vorschlag: kleinere bzw. größere Posten weglassen |
| `hoechstbetrag_zahlung` | — | Prüfung: größere Einzelzahlungen blockieren |
| `vier_augen` | `false` | zwei verschiedene Personen geben frei ([Vier-Augen-Prinzip](#vier-augen-prinzip-und-funktionstrennung)) |
| `freigeber` | — | nur diese Anmeldenamen dürfen freigeben |
| `ersteller_darf_freigeben` | `false` | nur im Browser: wer den Lauf angelegt hat, darf ihn freigeben (Ein-Personen-Betrieb) |
| `einzelbuchung` | `true` | Einzelbuchung auf dem Kontoauszug (`BtchBookg=false`) — wirkt nur mit Vereinbarung mit der Bank |
| `auftraggeber.name`, `.iban`, `.bic` | aus `mandant.name` und `mandant.bank` | eigenes Konto, von dem gezahlt wird |

### Zahlungslauf: Schritt für Schritt

1. **Vorschlag ansehen** — was ist zum Stichtag (geplanter Ausführungstag) zu zahlen und
   warum? Skontofristen haben Vorrang: Ein Posten mit Skonto kommt, sobald seine Skontofrist
   in den Planungshorizont fällt; alle anderen, wenn sie fällig sind. Früher als nötig wird
   nichts gezahlt.

   ```bash
   accounti zahlung vorschlag --stichtag 2026-12-17
   ```

   ```
   Zahlungsvorschlag zum 17.12.2026 (Horizont 3 Tage)
     1. RE-2026-0042 · Bürobedarf Müller GmbH (70000) · 169,05 € (Skonto 3,45 €)
        Skontofrist endet heute (17.12.2026): 2 % = 3,45 € sparen; netto fällig erst am 24.12.2026
   Summe 169,05 € · Skonto 3,45 € · 1 Posten
   ```

2. **Lauf anlegen** (Entwurf) — mit denselben Filtern wie der Vorschlag:

   ```bash
   accounti zahlung anlegen --stichtag 2026-12-17
   ```

   ```
   Zahlungslauf 1 angelegt (Entwurf): 1 Zahlungen über 169,05 € zum 17.12.2026
   Weiter: accounti zahlung pruefen 1 → freigeben 1 → sepa 1 --datei ueberweisung.xml
   ```

3. **Optional: Zahlungen herausnehmen** (nur im Entwurf; der Posten ist danach wieder frei):

   ```bash
   accounti zahlung entfernen 1 3        # Lauf 1, Zahlung 3
   ```

4. **Prüfen** — blockierend, Einzelheiten unter
   [Prüfungen vor der Freigabe](#prüfungen-vor-der-freigabe):

   ```bash
   accounti zahlung pruefen 1
   ```

   ```
   Lauf 1: keine Befunde — bereit zur Freigabe.
   ```

5. **Freigeben** — in der CLI oder im Browser ([unten](#freigabe-im-browser)). Die Freigabe
   prüft erneut und hält mit einem Prüfwert (Freigabe-Hash) fest, welchen Inhalt sie
   freigegeben hat.

   ```bash
   accounti zahlung freigeben 1
   ```

   ```
   Lauf 1 freigegeben von erika: 1 Zahlungen über 169,05 €. Weiter: accounti zahlung sepa 1 --datei ueberweisung.xml
   ```

6. **SEPA-Datei erzeugen** und im Onlinebanking hochladen. Format `pain.001.001.09` nach
   Anlage 3 des DFÜ-Abkommens der Deutschen Kreditwirtschaft:

   ```bash
   accounti zahlung sepa 1 --datei ueberweisung.xml
   ```

   ```
   SEPA-Datei geschrieben: ueberweisung.xml (pain.001.001.09, ACCOUNTI-1-20261217155607) — 1 Überweisungen über 169,05 € zum 17.12.2026.
   Lauf ist jetzt eingereicht. Datei im Onlinebanking hochladen; danach Kontoumsätze importieren, 'accounti opos zuordnen' und 'accounti zahlung abgleichen'.
   ```

   Ein zweiter Aufruf gibt dieselbe Datei byte-gleich wieder aus (gleiche `MsgId`) — die
   Bank weist ein doppeltes Hochladen ab. Nicht ein zweites Mal hochladen, wenn die Bank sie
   schon hat.

7. **Kontoumsätze einlesen und zuordnen**, sobald die Bank ausgeführt hat
   ([Kapitel 4](04-bank-und-kontierung.md), [Kapitel 6](06-rechnungen-kontakte-opos.md#zahlungen-zuordnen)):

   ```bash
   accounti import bank umsaetze.csv     # oder: accounti bank abrufen
   accounti opos zuordnen
   ```

   ```
   17.12.2026 -169,05 € → RE-2026-0042 169,05 (Skonto 3,45) · Skonto
   1 ausgeglichen, 0 Vorschläge, 0 ohne passenden Posten (…)
   ```

8. **Lauf abgleichen** — eingereichte Läufe werden „ausgeführt“, sobald alle ihre Posten
   ausgeglichen sind:

   ```bash
   accounti zahlung abgleichen
   ```

   ```
   Lauf 1 ausgeführt — alle Posten ausgeglichen.
   ```

Läufe und ihr Protokoll ansehen:

```bash
accounti zahlung liste [--status entwurf]
accounti zahlung zeigen 1
```

```
Zahlungslauf 1 · eingereicht · Ausführung 17.12.2026 · von Meine Firma GmbH (DE89 3704 0044 0532 0130 00)
  1. Bürobedarf Müller GmbH · DE02 1203 0000 0000 2020 51 · 169,05 € (Skonto 3,45 €)
     RE-2026-0042 vom 10.12.2026, abzgl. 3,45 EUR Skonto
Summe 169,05 € · 1 Zahlungen
SEPA-Datei ACCOUNTI-1-20261217155607 · SHA-256 4cf0946e…
Protokoll
   1. 17.12.2026 15:55 erika · angelegt · 1 Zahlungen über 169,05 € zum 17.12.2026, davon 3,45 € Skonto
   2. 17.12.2026 15:55 erika · freigabe · freigegeben: 1 Zahlungen über 169,05 € zum 17.12.2026 (Inhalt 69add696…)
   3. 17.12.2026 15:56 erika · eingereicht · SEPA-Datei ACCOUNTI-1-20261217155607 erzeugt (…)
```

(Hashwerte gekürzt.)

Optionen von `zahlung vorschlag` und `zahlung anlegen`:

| Option | Bedeutung |
|--------|-----------|
| `--stichtag JJJJ-MM-TT` | Ausführungstag (Standard: heute) |
| `--ausfuehrung JJJJ-MM-TT` | nur `anlegen`: abweichender Ausführungstag |
| `--vorlauf TAGE` | Planungshorizont statt `zahlung.vorlauf_tage` |
| `--ohne-skonto` | kein Skonto ziehen |
| `--min`, `--max` | Mindest- bzw. Höchstbetrag je Posten |
| `--kontakt KONTO` | nur diese Kreditoren |
| `--von NAME` | nur `anlegen`: wer handelt |

Skonto zählt nur auf einen unberührten Posten und nur, solange die Frist am Ausführungstag
läuft.

### Prüfungen vor der Freigabe

`zahlung pruefen`, `freigeben` und `sepa` prüfen jeden Lauf. **Jeder Befund sperrt den ganzen
Lauf** — hier bewegt ein Fehler unmittelbar Geld. Geprüft wird:

| Prüfung | Befund (Auszug) |
|---------|-----------------|
| Posten noch offen und unverändert | „Posten … ist bereits ausgeglichen“, „hat sich seit der Anlage geändert“ |
| Betrag und Skonto passen zum Rest, Skonto noch in der Frist am Ausführungstag | „Skonto … nur bis …, Ausführung erst am …“ |
| IBAN im Stammsatz vorhanden, Prüfziffer gültig, im SEPA-Raum | „… hat keine IBAN im Stammsatz“, „liegt nicht im SEPA-Raum“ |
| Empfänger außerhalb des EWR | gesperrt — dorthin verlangt SEPA zusätzlich BIC und Anschrift |
| **IBAN der Rechnung = IBAN im Stammsatz** | „IBAN-Abweichung: Rechnung … nennt …, im Stammsatz steht …“ ([klären](#iban-abweichung-klären)) |
| Rechnung in Euro | „Rechnung … lautet auf …“ |
| Höchstbetrag je Zahlung | „… über der Grenze je Zahlung von … (zahlung.hoechstbetrag_zahlung)“ |
| Empfängername im SEPA-Zeichensatz | „Empfängername … enthält keine Zeichen aus dem …“ |
| Lieferant bestätigt | „… ist noch zur Prüfung (automatisch angelegt)“ → `kontakte bestaetigen` |
| keine Zahlungssperre | „Zahlungssperre für …: Grund (Person)“ |
| keine Doppelzahlung | „steht zweimal in diesem Lauf“, „steht schon in Zahlungslauf … — nie zweimal überweisen“ |
| Auftraggeber | Name und IBAN gültig (`zahlung.auftraggeber` bzw. `mandant.bank`) |
| Ausführungstag | nicht in der Vergangenheit — sonst stornieren und neu anlegen |

Überwiesen wird nur an Empfänger im EWR (EU, Island, Liechtenstein, Norwegen).

### IBAN-Abweichung klären

Weicht die IBAN auf der Rechnung von der IBAN im Stammsatz des Lieferanten ab, stoppt der
Lauf. Genau so funktionieren gefälschte Rechnungen mit ausgetauschter Bankverbindung.

1. Beim Lieferanten über einen **bekannten** Weg nachfragen (Telefonnummer aus den eigenen
   Unterlagen, nicht von der Rechnung).
2. Ist die neue IBAN richtig: Stammsatz ändern, Lauf stornieren und neu anlegen:

   ```bash
   accounti kontakte bearbeiten 70003 --iban DE…
   ```

3. Ist die alte IBAN richtig: festhalten, dass an den Stammsatz gezahlt wird — mit Angabe,
   wer wann wie geklärt hat:

   ```bash
   accounti zahlung iban-klaeren 1 2 --grund "Rückruf bei Frau X am 17.12., alte IBAN gilt"
   ```

### Zahlungssperre

Einen Lieferanten vom Zahlungsverkehr ausnehmen, etwa bei einer Reklamation:

```bash
accounti zahlung sperre 70000 --grund "Reklamation"
accounti zahlung sperre 70000 --aufheben
```

```
Zahlungssperre für Bürobedarf Müller GmbH: Reklamation
Zahlungssperre für Bürobedarf Müller GmbH aufgehoben.
```

### Lauf stornieren

Ein freigegebener Lauf ist unveränderbar. Wer korrigieren will, storniert — aus `entwurf`,
`freigegeben` oder `eingereicht`, immer mit Grund:

```bash
accounti zahlung stornieren 1 --grund "doppelt angelegt"
```

Die Posten sind danach wieder frei. War die SEPA-Datei schon erzeugt, erinnert accounti
daran, den Auftrag bei der Bank zurückzurufen, falls er hochgeladen wurde — das kann accounti
nicht selbst.

### Vier-Augen-Prinzip und Funktionstrennung

Wer was darf, hängt davon ab, ob Benutzer eingerichtet sind
([Kapitel 2](02-einrichtung.md#benutzer-rollen-und-zweiter-faktor)):

| Lage | Wer handelt | Regel |
|------|-------------|-------|
| ohne Benutzer | `--von`, sonst `ACCOUNTI_BENUTZER`, sonst Anmeldename | keine Rollenprüfung; auch die anlegende Person kann freigeben |
| mit Benutzern, CLI | der Benutzer, mit Rolle und Einmalcode | `anlegen`, `entfernen`, `abgleichen`, `sperre`, `iban-klaeren`: Recht „buchen“; `freigeben`, `sepa`, `stornieren`: Rolle `freigeber`. **Wer den Lauf angelegt hat, gibt ihn nicht frei** — in der CLI immer |
| mit Benutzern, Browser | der angemeldete Benutzer, mit Einmalcode | wie CLI; nur hier erlaubt `zahlung.ersteller_darf_freigeben: true` die eigene Freigabe |
| `zahlung.vier_augen: true` | Anmeldename des **Betriebssystems** — `--von` und `ACCOUNTI_BENUTZER` zählen nicht | zwei verschiedene Personen müssen freigeben; die erste Freigabe meldet „Erste Freigabe von … — das Vier-Augen-Prinzip verlangt eine zweite Person“ |
| `zahlung.freigeber: [erika, jan]` | — | nur diese Namen dürfen freigeben |

Eine Freigabe gilt nur für den Inhalt, den sie gesehen hat: Ändert sich der Entwurf danach,
zählt sie nicht mehr. Das Vier-Augen-Prinzip ist so stark wie die Anmeldung am Rechner — wer
zwei Konten hat oder die Datenbank direkt ändert, umgeht es. Für Ein-Personen-Betriebe:
Rollen `buchhalter` und `freigeber` an dieselbe Person und im Browser
`zahlung.ersteller_darf_freigeben: true`.

### Freigabe im Browser

**Wo:** Browser, **Freigaben** (`/freigaben`). Der Menüpunkt erscheint nur mit dem Recht,
Zahlungsläufe oder Steuermeldungen freizugeben; lesen dürfen die Seite alle Angemeldeten. Ein
Zähler am Menüpunkt zeigt die Läufe im Entwurf.

1. Freigaben öffnen. Je Zahlungslauf im Entwurf steht eine Karte mit Summe, Ausführungstag,
   Zahl der Zahlungen, „Angelegt von“ und der Tabelle der Zahlungen (Empfänger, IBAN,
   Betrag, Verwendungszweck) — freigegeben wird genau dieser Inhalt.
2. Empfänger, IBAN und Beträge prüfen.
3. Den sechsstelligen Code aus der Authenticator-App eingeben (bei
   `auth.einmalcode_bestaetigung: true`, Standard) und **Freigeben** wählen.
4. Hat sich der Lauf seit dem Laden der Seite geändert, lehnt accounti ab („Zahlungslauf …
   hat sich seit der Anzeige geändert — bitte neu laden und erneut prüfen“); der Code wird
   dabei nicht verbraucht.

Die SEPA-Datei erzeugt danach die CLI (`accounti zahlung sepa`). Hilfe im Browser:
**Hilfe → Freigaben** (`/hilfe/freigaben`).

## Mahnwesen

**Wo:** CLI (`accounti mahnwesen …`). Rechtsgrundlage: §§ 286, 288, 247 BGB.
Mahngebühren sind Konfiguration, keine Rechtsberatung — Stufen, Gebühren und Texte mit dem
Steuerberater oder einer Rechtsberatung abstimmen.

### Grundbegriffe

- **Verzug** (§ 286 BGB) beginnt am frühesten dieser Tage:
  - am Tag nach Fälligkeit, wenn das Zahlungsziel vertraglich vereinbart ist
    (`zahlungsziel_vereinbart: true`, § 286 Abs. 2 Nr. 1 BGB),
  - nach Zugang der ersten versendeten Mahnung (Versand + `zugang_tage`), bei einer darin
    gesetzten Frist erst nach deren Ablauf (§ 286 Abs. 1 BGB),
  - 30 Tage nach Fälligkeit und Zugang der Rechnung (§ 286 Abs. 3 BGB) — bei Verbrauchern
    nur, wenn die Rechnung darauf hinweist (`hinweis_30_tage: true`).
- **Verzugszinsen** (§ 288 BGB): Basiszinssatz plus 5 Prozentpunkte, bei Geschäften ohne
  Verbraucher plus 9 Prozentpunkte; taggenau mit 365 Zinstagen, neu gerechnet an jedem
  Wechsel des Basiszinssatzes und jeder Teilzahlung.
- **Pauschale** (§ 288 Abs. 5 BGB): 40 € gegenüber Unternehmern; Mahngebühren werden darauf
  angerechnet (`pauschale_anrechnen: true`).
- **Mahngebühren** sind Verzugsschaden: verlangt nur für Mahnungen, die im Verzug
  hinausgehen. Die Mahnung, die den Verzug erst begründet, kostet nichts.
- **Unternehmer oder Verbraucher** entscheidet in dieser Reihenfolge: Einstufung am Kontakt
  (`mahnwesen kunde`) → Ausgangsrechnung aus accounti (Privatkunde, USt-IdNr. oder Leitweg-ID)
  → USt-IdNr. im Stammsatz → `unbekannt_als` (Standard `verbraucher`: lieber zu wenig Zinsen
  verlangen als eine unberechtigte Forderung stellen).

### Einstellungen (`mahnwesen`)

**Wo:** Datei oder `accounti einstellungen`. Ohne den Abschnitt gelten die Standards.

| Schlüssel | Standard | Bedeutung |
|-----------|----------|-----------|
| `karenztage` | 3 | so lange nach Fälligkeit wird nicht gemahnt |
| `mindestbetrag` | 10.00 | kleinere Reste nicht mahnen |
| `stufenabstand_tage` | 7 | Mindestabstand zum Versand der letzten Mahnung |
| `zahlungsfrist_tage` | 10 | neue Frist im Mahnschreiben |
| `entwurf_gueltig_tage` | 3 | so lange nach dem Mahndatum darf ein Entwurf noch versendet werden |
| `zahlungsziel_vereinbart` | `false` | `true`: Verzug ab Fälligkeit |
| `zugang_tage` | 3 | Versand → Zugang einer Mahnung |
| `hinweis_30_tage` | `false` | Verbraucherrechnungen tragen den Hinweis nach § 286 Abs. 3 BGB (wirkt beim Ausstellen, [Kapitel 6](06-rechnungen-kontakte-opos.md#steuerfall-und-format)) |
| `unbekannt_als` | `verbraucher` | Einstufung, wenn nichts anderes bekannt ist |
| `pauschale_b2b` | 40.00 | Pauschale nach § 288 Abs. 5 BGB |
| `pauschale_anrechnen` | `true` | Mahngebühren nur, soweit sie die Pauschale übersteigen |
| `stufen` | Zahlungserinnerung (ab 5 Tagen, 0 €), 1. Mahnung (14, 5 €, Zinsen), 2. Mahnung (28, 10 €, Zinsen) | je Stufe `name`, `ab_tagen`, `gebuehr`, `verzugszinsen`, optional `text` |
| `basiszinssaetze` | — | neue Basiszinssätze (`ab`, `satz`, optional `bis`) nach Bekanntgabe |

Ein eigener Brieftext je Stufe (`stufen[].text`) kennt die Platzhalter `{kunde}` `{nummer}`
`{datum}` `{faellig}` `{betrag}` `{summe}` `{frist}` `{firma}` `{stufe}`. Die Beträge stehen
immer aufgeschlüsselt darunter.

**Basiszinssatz:** accounti bringt die Tabelle der Bundesbank mit (Stand 20.10.2026, letzter
Zeitraum bis 31.12.2026). Für Tage ohne bekannten Satz rechnet accounti nicht still mit dem
alten weiter, sondern bricht ab — neue Sätze in `mahnwesen.basiszinssaetze` eintragen:

```yaml
mahnwesen:
  basiszinssaetze:
    - ab: 2027-01-01
      satz: 1.52        # Beispielwert — den bekanntgegebenen Satz eintragen
```

```bash
accounti mahnwesen basiszins
```

```
                Basiszinssatz nach § 247 BGB
┏━━━━━━━━━━━━┳━━━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━┓
┃  gültig ab ┃        bis ┃ Basiszins ┃ B2C (+5) ┃ B2B (+9) ┃
┡━━━━━━━━━━━━╇━━━━━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━┩
│ 01.07.2026 │ 31.12.2026 │    1,52 % │   6,52 % │  10,52 % │
│ 01.01.2026 │ 30.06.2026 │    1,27 % │   6,27 % │  10,27 % │
│ …          │            │           │          │          │
└────────────┴────────────┴───────────┴──────────┴──────────┘
Quelle: https://www.bundesbank.de/de/bundesbank/basiszinssatz-nach---247-bgb-607820 (Stand 20.10.2026); neue Sätze in mahnwesen.basiszinssaetze
```

### Welche Forderung wird wann gemahnt?

Eine Forderung ist mahnfähig, wenn sie mehr als `karenztage` überfällig ist und ihr Rest
mindestens `mindestbetrag` beträgt. Ihre **nächste Stufe** ist die nach der aktuellen
Mahnstufe am Posten — keine wird übersprungen. Sie greift, wenn

- die Tage seit Fälligkeit ihr `ab_tagen` erreichen,
- seit dem Versand der letzten Mahnung mindestens `stufenabstand_tage` vergangen sind und
- die Zahlungsfrist der letzten Mahnung abgelaufen ist.

Nicht gemahnt wird bei Mahnsperre, solange ein Entwurf offen ist, und wenn der Kunde ein
Guthaben hat — dann erst verrechnen ([Kapitel 6](06-rechnungen-kontakte-opos.md#guthaben-und-verrechnung)).

### Mahnlauf: Schritt für Schritt

1. **Kunden einstufen** (einmalig, wenn bekannt):

   ```bash
   accounti mahnwesen kunde 10000 --unternehmer     # B2B: + 9 Punkte, Pauschale
   accounti mahnwesen kunde 10001 --verbraucher     # B2C: + 5 Punkte
   accounti mahnwesen kunde 10001 --offen           # Einstufung entfernen
   ```

2. **Mahnlauf** zum Mahndatum (Standard: heute) — legt je fälliger Stufe eine Mahnung als
   Entwurf an:

   ```bash
   accounti mahnwesen lauf --stichtag 2026-12-17
   ```

   ```
   Mahnlauf zum 17.12.2026
   Mahnung 1 · Zahlungserinnerung · 2026-0001 · Kunde GmbH · 1.185,20 € offen · 1.185,20 €
        Unternehmer: als Unternehmer eingestuft (accounti mahnwesen kunde)
   Weiter: accounti mahnwesen zeigen <Nr> → versenden <Nr> --pdf mahnung.pdf (oder --text, --email)
   ```

   Die Rechnung war hier 63 Tage überfällig; trotzdem kommt zuerst die Zahlungserinnerung,
   weil keine Stufe übersprungen wird.

3. **Mahnschreiben ansehen:**

   ```bash
   accounti mahnwesen liste [--status entwurf]
   accounti mahnwesen zeigen 1
   ```

   ```
   Zahlungserinnerung — Rechnung 2026-0001 vom 01.10.2026

   Sehr geehrte Damen und Herren,

   sicher ist es Ihrer Aufmerksamkeit entgangen: Unsere Rechnung 2026-0001 vom
   01.10.2026 war am 15.10.2026 fällig, der Betrag von 1.185,20 € ist bei uns noch
   nicht eingegangen. Bitte überweisen Sie ihn bis zum 27.12.2026.
   …
   ```

4. **Versenden** — erst dann zählt die Mahnstufe am Posten hoch:

   ```bash
   accounti mahnwesen versenden 1 --pdf mahnung-1.pdf          # Brief als PDF
   accounti mahnwesen versenden 1 --text mahnung-1.txt
   accounti mahnwesen versenden 1 --email [--an adresse@kunde.example]
   accounti mahnwesen versenden 2 --pdf m2.pdf --am 2026-12-16  # Brief ging gestern zur Post
   ```

   ```
   Mahnung 1 versendet (mahnung-1.txt) — Posten 2026-0001 hat jetzt Mahnstufe 1.
   ```

   Das PDF entsteht einmal, geht unverändert in alle Kanäle und als Handelsbrief ins
   Belegarchiv (§ 257 HGB, `--archiv`). Erst laufen die lokalen Schritte, dann die E-Mail
   über den Abschnitt `versand` ([Kapitel 6](06-rechnungen-kontakte-opos.md#rechnung-senden));
   scheitert die E-Mail, bleibt die Mahnung ein Entwurf.

5. **Nächste Stufe:** Ein späterer Lauf legt die 1. Mahnung an — hier mit Verzugszinsen und
   Pauschale. Auszug aus `mahnwesen zeigen` im Probelauf (Mahndatum 29.12.2026):

   ```
   Rechnung 2026-0001 vom 01.10.2026, fällig am 15.10.2026               1.185,20 €
   Offener Rechnungsbetrag                                               1.185,20 €
     In Verzug seit 15.11.2026: 30 Tage nach Fälligkeit und Zugang der Rechnung (§ 286 Abs. 3 BGB)
   Verzugszinsen 10,52 % vom 15.11.2026 bis 29.12.2026 (45 Tage) auf 1.185,20 €         15,37 €
     (Basiszinssatz 1,52 % + 9 Prozentpunkte, § 288 Abs. 2 BGB)
   Pauschale nach § 288 Abs. 5 BGB                                          40,00 €
   Mahngebühren                                                              0,00 €
     (Mahngebühren von 5,00 € sind auf die Pauschale angerechnet, § 288 Abs. 5 Satz 3 BGB)
   Gesamtbetrag                                                          1.240,57 €
   ```

6. **Entwurf verwerfen**, z. B. weil inzwischen gezahlt wurde:

   ```bash
   accounti mahnwesen verwerfen 2
   ```

7. **Historie** eines Kunden:

   ```bash
   accounti mahnwesen historie 10000
   ```

   ```
   Mahnhistorie Kunde GmbH (10000)
     17.12.2026 · Mahnung 1 · Zahlungserinnerung · 2026-0001 · 1.185,20 € · versendet per text
     29.12.2026 · Mahnung 2 · 1. Mahnung · 2026-0001 · 1.240,57 € · verworfen
   ```

**Mahnsperre** — einen Kunden vom Mahnlauf ausnehmen (z. B. Ratenzahlung vereinbart):

```bash
accounti mahnwesen sperre 10000 --grund "Ratenzahlung vereinbart"
accounti mahnwesen sperre 10000 --aufheben
```

Der Mahnlauf nennt gesperrte und zurückgestellte Posten unter „Nicht gemahnt“:

```
Keine neuen Mahnungen.
Nicht gemahnt:
  2026-0001 · Kunde GmbH — Mahnsperre: Ratenzahlung vereinbart
```

Optionen von `mahnwesen versenden`:

| Option | Bedeutung |
|--------|-----------|
| `--pdf DATEI` | Mahnschreiben als PDF schreiben |
| `--text DATEI` | Mahnschreiben als Text schreiben |
| `--email` | per E-Mail über den Abschnitt `versand` |
| `--an ADRESSE` | E-Mail-Empfänger statt der Adresse des Kontakts |
| `--am JJJJ-MM-TT` | Versandtag (Standard: heute) — zählt für Zugang und Verzug |
| `--archiv` | Belegarchiv für die Mahn-PDFs (Standard `archiv/belege`) |

Mahnungen werden **nicht gebucht**: Zinsen, Pauschale und Gebühren stehen im Schreiben, aber
nicht als Forderung in der Buchhaltung. Ob und wann sie als Ertrag zu buchen sind, mit dem
Steuerberater abstimmen.

## Kassenbuch

**Wo:** CLI (`accounti kasse …`). Die GoBD-Seite (Unveränderbarkeit, Festschreibung,
Abschluss) beschreibt [Kapitel 9 › Kassenbuch](09-abschluss-und-gobd.md#kassenbuch).

Das Kassenbuch führt eine laufende Nummer und den Bestand; ein Eintrag, der den Bestand
negativ machen würde, wird abgelehnt (eine Kasse kann nicht unter null fallen). Fehler werden
nicht geändert, sondern storniert (Gegeneintrag, das Original bleibt stehen).

| Schlüssel | Standard | Bedeutung |
|-----------|----------|-----------|
| `kasse.konto` | `1000` (SKR03) | Kassenkonto; bei SKR04 `1600` |

1. Anfangsbestand eines leeren Kassenbuchs erfassen (ohne Buchung; den Eröffnungswert des
   Kassenkontos erfasst `abschluss eroeffnung` bzw. der Saldovortrag):

   ```bash
   accounti kasse anfangsbestand --betrag 500 --datum 2026-12-01
   ```

   ```
   Nr. 1 Anfangsbestand 500,00 € am 01.12.2026
   Den EB-Wert des Kassenkontos 1000 erfasst accounti abschluss eroeffnung (oder der Saldovortrag).
   ```

2. Bargeschäft erfassen — Einnahme positiv, Ausgabe negativ. Mit `--konto` wird sofort
   gebucht, sonst kontiert später `classify`:

   ```bash
   accounti kasse buchen --betrag -24.90 --text "Briefmarken" --datum 2026-12-02 --konto 4910 --steuer 0
   ```

   ```
   Nr. 2 02.12.2026 Briefmarken -24,90 € — Bestand 475,10 €
   ```

   Ein Eintrag, der ins Minus führt:

   ```
   Kassenbestand würde am 03.12.2026 auf −124,90 € fallen — abgelehnt
   ```

3. Kassenbuch ansehen:

   ```bash
   accounti kasse liste --jahr 2026 --monat 12
   ```

   ```
                           Kassenbuch 2026/12
   ┏━━━━┳━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━┓
   ┃ Nr ┃ Datum      ┃ Text                          ┃ Einnahme ┃ Ausgabe ┃ Bestand ┃
   ┡━━━━╇━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━┩
   │ 1  │ 01.12.2026 │ Anfangsbestand                │   500,00 │         │  500,00 │
   │ 2  │ 02.12.2026 │ Briefmarken                   │          │   24,90 │  475,10 │
   │ 3  │ 03.12.2026 │ Storno Nr. 2: falscher Betrag │    24,90 │         │  500,00 │
   └────┴────────────┴───────────────────────────────┴──────────┴─────────┴─────────┘
   ```

4. Stornieren (Datum nie vor dem Original):

   ```bash
   accounti kasse storno 2 --grund "falscher Betrag" --datum 2026-12-03
   ```

5. Kassensturz — gezählten Bestand mit dem Soll vergleichen:

   ```bash
   accounti kasse bestand --datum 2026-12-17 --gezaehlt 470
   ```

   ```
   Kassenbestand laut Kassenbuch 17.12.2026: 475,10 €
   Gezählt 470,00 € — Differenz -5,10 € (Kassendifferenz begründen und buchen)
   ```

| Option (`kasse buchen`) | Bedeutung |
|-------------------------|-----------|
| `--betrag` | Einnahme positiv, Ausgabe negativ, z. B. `-24.90` (Pflicht) |
| `--text` | Buchungstext (Pflicht) |
| `--datum` | Datum (Standard: heute) |
| `--beleg` | Belegnummer |
| `--konto` | Gegenkonto — dann sofort gebucht, sonst über `classify` |
| `--steuer` | Steuersatz, z. B. `19` |
| `--von` | wer erfasst (mit Benutzern: Recht „buchen“ und Einmalcode) |

## Grenzen

- **Zahlungen:** accounti überweist nicht selbst — die SEPA-Datei wird im Onlinebanking
  hochgeladen; ein Versand über FinTS oder EBICS gibt es nicht. Nur Überweisungen
  (`pain.001`), keine Lastschriften (`pain.008`), nur Euro, nur Empfänger im EWR.
- Zahlungsläufe gibt es nur für Verbindlichkeiten; Erstattungen an Kunden laufen nicht über
  den Zahlungsvorschlag.
- Einen hochgeladenen Auftrag bei der Bank zurückrufen kann accounti nicht.
- Das Vier-Augen-Prinzip mit `zahlung.vier_augen` ist so stark wie die Anmeldung am Rechner;
  in Docker zählt der Benutzer, unter dem der Befehl im Container läuft.
- Im Browser nur die Freigabe; Vorschlag, Anlage, SEPA-Datei und Abgleich laufen über die CLI.
- **Mahnwesen:** keine Browser-Seite; Mahnungen buchen keine Zinsen, Gebühren oder
  Pauschalen; kein gerichtliches Mahnverfahren und keine Übergabe an ein Inkasso. Rollen
  prüft das Mahnwesen nicht.
- Neue Basiszinssätze trägt accounti nicht selbst nach.
- **Kasse:** kein Anschluss an eine Registrierkasse mit TSE (§ 146a AO); die Differenz aus
  dem Kassensturz ist von Hand zu buchen. Keine Browser-Seite.

## Häufige Fehler

| Meldung | Ursache und Abhilfe |
|---------|---------------------|
| `IBAN-Abweichung: Rechnung … nennt …, im Stammsatz steht …` | über bekannten Weg klären, dann `kontakte bearbeiten … --iban` oder `zahlung iban-klaeren` ([oben](#iban-abweichung-klären)). |
| `… ist noch zur Prüfung (automatisch angelegt) — erst … freigeben` | Lieferant prüfen und `kontakte bestaetigen KONTO`. |
| `… hat keine IBAN im Stammsatz` | `kontakte bearbeiten KONTO --iban …`. |
| `Ausführungstag … liegt in der Vergangenheit — Lauf stornieren und neu anlegen` | `zahlung stornieren NR --grund …`, dann neu anlegen. |
| `Skonto … nur bis …, Ausführung erst am …` | Lauf stornieren und mit früherem Ausführungstag oder `--ohne-skonto` neu anlegen. |
| `… hat den Lauf … angelegt — freigeben muss eine andere Person` | eine zweite Person mit Rolle `freigeber` gibt frei; im Browser ggf. `zahlung.ersteller_darf_freigeben: true`. |
| `--von ist mit zahlung.vier_augen nicht erlaubt` | die zweite Person meldet sich selbst am Rechner an und ruft `zahlung freigeben` ohne `--von` auf. |
| `Lauf …: Übergang freigegeben → freigegeben ist nicht erlaubt` | Lauf ist schon freigegeben — weiter mit `zahlung sepa`. |
| `Datei unverändert erneut ausgegeben … nicht noch einmal hochladen` | Hinweis, kein Fehler: die SEPA-Datei existiert schon. |
| `Eingereichte Läufe: noch keiner ausgeführt` | erst Kontoumsätze importieren und `opos zuordnen`. |
| Mahnlauf: `Mahnung … ist noch ein Entwurf — erst versenden oder verwerfen` | offenen Entwurf versenden oder `mahnwesen verwerfen NR`. |
| Mahnlauf bricht ab, Basiszinssatz unbekannt | neuen Satz in `mahnwesen.basiszinssaetze` eintragen. |
| `Kassenbestand würde am … auf … fallen — abgelehnt` | fehlende Einnahme oder Einlage zuerst erfassen (Reihenfolge der Tage beachten). |
