# 5 Prüfen und Freigeben

accounti bucht selbst, was es sicher genug weiß, und legt alles andere einem Menschen vor.
Dieses Kapitel beschreibt die **Prüfschlange** (Vorschläge freigeben, korrigieren,
zurückstellen), den Grundsatz **Storno statt Änderung**, die Rollen und Einmalcodes, mit
denen Freigaben an eine Person gebunden sind, das **Journal**, das jeden Schritt
unveränderbar festhält, und die **Prüfregeln**, die den Bestand auf Vollständigkeit,
Richtigkeit, Zeitgerechtheit und Ordnung durchsehen.

Grundlage sind die GoBD (Grundsätze zur ordnungsmäßigen Führung und Aufbewahrung von Büchern,
Aufzeichnungen und Unterlagen in elektronischer Form, BMF-Schreiben), § 146 AO und § 239 HGB:
Eine Buchung darf nicht so verändert werden, dass der ursprüngliche Inhalt nicht mehr
feststellbar ist (§ 146 Abs. 4 AO, § 239 Abs. 3 HGB, GoBD Rz. 58 ff.).

**Wo:** **CLI** und **Browser**. Die Prüfschlange gibt es in beiden mit denselben
Fachfunktionen und derselben Reihenfolge: im Browser unter „Prüfen“ (`/pruefen`), in der CLI
mit `review`, `bestaetige`, `korrigiere`. Storno und Korrektur freigegebener Buchungen im
Browser auf der Buchungsseite (`/buchungen/<ID>`). Prüfregeln und Journal nur in der CLI.

Weiterführend: [Plan Belegvollständigkeit und GoBD](../plans/2026-10-26-belegvollstaendigkeit-gobd.md),
[Plan Oberfläche 10b](../plans/2026-10-27-web-oberflaeche.md),
[Plan Aufgaben und Rückfragen](../plans/2026-10-25-aufgaben-rueckfragen.md),
[Betrieb › Benutzer, Rollen, Anmeldung](../betrieb.md#benutzer-rollen-anmeldung).

## Status einer Buchung

| Status | Bedeutung | gilt als |
|--------|-----------|----------|
| `entwurf` | vom System vorgeschlagen | Vorschlag |
| `pruefung` | zur Prüfung vorgelegt (unsicher oder Regel mit „immer prüfen“) | Vorschlag |
| `auto` | automatisch gebucht (Sicherheit ab `llm.auto_buchen_schwelle`) | freigegeben |
| `geprueft` | von einem Menschen freigegeben | freigegeben |
| `korrigiert` | von einem Menschen korrigiert | freigegeben |
| `exportiert` | an DATEV übergeben | freigegeben |

**Vorschläge** dürfen direkt korrigiert werden. **Freigegebene** Buchungen — auch
automatisch gebuchte — ändert accounti nicht mehr; eine Korrektur ist dann ein **Storno mit
Neubuchung** ([unten](#storno-statt-änderung)). Andere Wege, eine freigegebene Buchung zu
ändern, lässt accounti nicht zu; was an accounti vorbei in der Datenbank geändert wird, fällt
bei `journal pruefen` auf.

## Die Prüfschlange

Die Prüfschlange enthält alle Buchungen mit Status `pruefung`, sortiert nach Datum, dann ID.
Zurückgestellte (mit offener Rückfrage) stehen in einer eigenen Ansicht.

### Im Browser

**Pfad:** Prüfen (`/pruefen`), Reiter „Offen“, „Zurückgestellt“
(`/pruefen?ansicht=zurueckgestellt`) und „Gelernte Regeln“ (`/pruefen/regeln`). Die Zahl am
Menüpunkt „Prüfen“ zählt die offenen Vorschläge ohne zurückgestellte.

1. Eintrag öffnen (`/pruefen/<ID>`): links der Beleg (PDF, Bild, E-Rechnung), rechts der
   Umsatz und der Vorschlag mit **Herkunft** (Regelwerk, KI-Vorschlag, Beleg, Kontakt,
   Standardkonto, offene Posten, Kreditkartenabgleich, Anlagen, Marktplatz, Korrektur,
   Storno) und **Begründung**.
2. Entscheiden:
   - **Freigeben** (Taste `f`) — der Vorschlag wird `geprueft`; der nächste Eintrag öffnet
     sich.
   - **Korrigieren** (Taste `e`) — Soll, Haben, Steuer, Grund; auf Wunsch **Regel daraus
     machen** (Taste `r`) mit Vorschau, was die Regel träfe
     ([Kapitel 4](04-bank-und-kontierung.md#gelernte-regeln-lernschleife)).
   - **Zurückstellen mit Rückfrage** (Taste `z`) — Text und optional ein Benutzer; die Rückfrage
     wird eine Aufgabe, der Eintrag wandert nach „Zurückgestellt“.
3. Weitere Tasten: `j`/`k` nächster/voriger Eintrag, `b` Beleg in neuem Tab, `?` Tastenhilfe.
   Tastenkürzel lassen sich unter „Mein Konto“ (`/konto`) abschalten
   ([Kapitel 11](11-weboberflaeche.md)).

Hinweise auf der Arbeitsfläche:

- **Prüfregel Steuerschlüssel und Konto:** passt der Steuerschlüssel nicht zum Sachkonto
  (z. B. Vorsteuer auf einer Privatentnahme, DATEV-Automatikkonto ohne Schlüssel), ist die
  Freigabe gesperrt, bis Konto oder Schlüssel korrigiert sind.
- **Monat festgeschrieben / Geschäftsjahr abgeschlossen:** im Browser keine Entscheidung
  möglich — in der CLI mit `--datum` in einem offenen Zeitraum korrigieren
  ([unten](#korrektur-in-abgeschlossenen-zeiträumen)).
- **Nicht mehr in der Prüfung:** Die Buchung wurde inzwischen freigegeben; Korrektur nur per
  Storno über „Zur Buchung“.
- Hat sich die Buchung geändert, seit sie angezeigt wurde (zweite Person, Doppelklick),
  lehnt accounti die Aktion mit einer Meldung ab (HTTP 409) — nichts wird über etwas
  Ungesehenes entschieden.

Rechte im Browser: Ansehen mit jeder Rolle; Freigeben mit dem Recht **Buchungen freigeben**
(`buchhalter`, `freigeber`); Korrigieren mit **buchen** (`buchhalter`), Regel daraus mit
**Regeln lernen**; Zurückstellen mit buchen oder Buchungen freigeben. Die Sitzung ist schon
mit zweitem Faktor angemeldet; ein weiterer Einmalcode ist in der Prüfschlange nicht nötig.

### In der CLI

1. Prüfschlange anzeigen:

   ```bash
   accounti review
   accounti review --zurueckgestellt
   ```

   Beispiel aus einem Probelauf:

   ```
   Status-Übersicht:
     auto         3
     pruefung     2
                                               Zur Prüfung
   ┏━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━┳━━━━━━━┳━━━━┳━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
   ┃ ID       ┃ Verwendungszweck            ┃ Soll ┃ Haben ┃ St ┃ Conf ┃ Begründung                   ┃
   ┡━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━╇━━━━━━━╇━━━━╇━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
   │ 9747554e │ MIETE BUERO APRIL 2026      │ 4210 │ 1200  │ —  │ 1.00 │ Regel 'miete' greift auf     │
   │          │                             │      │       │    │      │ Feld 'beide'                 │
   │ 7f32b3aa │ AMAZON WEB SERVICES AWS     │ 4900 │ 1200  │ —  │ 1.00 │ Regel                        │
   │          │ EMEA HOSTIN                 │      │       │    │      │ 'reverse_charge_eu_digital'  │
   │          │                             │      │       │    │      │ greift auf Feld 'beide'      │
   └──────────┴─────────────────────────────┴──────┴───────┴────┴──────┴──────────────────────────────┘
   ```

   „Conf“ ist die Sicherheit des Vorschlags. Eine Regel mit `pruefen: true` (hier Miete und
   § 13b) legt auch mit Sicherheit 1,00 vor.

2. Entscheiden — freigeben, korrigieren oder zurückstellen (Abschnitte unten).

Als ID genügt der Anfang, solange er eindeutig ist.

## Freigeben

**Wo:** Browser (Prüfen → Freigeben) und CLI.

```bash
accounti bestaetige 9747554e
```

```
Freigegeben: 9747554e → geprüft
```

- `bestaetige` gibt Vorschläge frei und bestätigt auch eine **automatisch gebuchte** Buchung
  ausdrücklich als geprüft (`auto` → `geprueft`). Ist sie schon geprüft, meldet der Befehl
  „Schon freigegeben“ und ändert nichts.
- Die Freigabe schließt offene Rückfragen und Aufgaben zur Buchung.
- Nicht freigegeben wird eine Buchung, deren Steuerschlüssel nicht zum Konto passt (Prüfregel
  `steuerschluessel_konto` mit Schwere Fehler), und eine mit demselben Konto im Soll und im
  Haben — erst korrigieren.
- Mit Benutzern: Recht **Buchungen freigeben** (`buchhalter`, `freigeber`) und Einmalcode.

## Korrigieren

**Wo:** Browser (Prüfen → Korrigieren; freigegebene Buchungen über `/buchungen/<ID>`) und
CLI.

```bash
accounti korrigiere 7f32b3aa --soll 4900 --haben 1200 --steuer 94 --grund "Reverse Charge, Rechnung AWS EMEA"
```

```
Korrigiert: 7f32b3aa → Soll 4900 / Haben 1200
```

| Option | Pflicht | Bedeutung |
|--------|---------|-----------|
| `--soll`, `--haben` | ja | korrigierte Konten (beide angeben, auch wenn eines gleich bleibt) |
| `--steuer` | bedingt | Steuerschlüssel (z. B. `9` Vorsteuer 19 %, `94` § 13b 19 %) — Pflicht (oder `--ohne-steuer`), wenn sich das Sachkonto einer Buchung mit Schlüssel ändert |
| `--ohne-steuer` | — | Steuerschlüssel entfernen; bei Buchungen mit Beleg nur mit `--grund` |
| `--grund` | bedingt | Begründung, steht im Journal; Pflicht bei Eingriffen in die Steuer einer Belegbuchung |
| `--datum` | bedingt | Datum für Storno und Neubuchung, wenn der Zeitraum abgeschlossen ist (nie vor dem Original) |
| `--lernen` | — | Korrektur als Regel merken ([Kapitel 4](04-bank-und-kontierung.md#gelernte-regeln-lernschleife)) |
| `--muster` | — | mit `--lernen`: eigenes Text-Muster statt des Namens der Gegenpartei |
| `--trotz-warnung` | — | mit `--lernen`: Regel auch speichern, wenn das Muster andere Gegenparteien oder einen Zahlungsdienst träfe |
| `--von` | — | handelnde Person ohne Benutzerverwaltung |

### Steuerschlüssel bei der Korrektur

Ändert sich das Sachkonto einer Buchung mit Steuerschlüssel, verlangt accounti eine
ausdrückliche Entscheidung über die Steuer — ein altes Vorsteuerkennzeichen soll nicht
unbemerkt auf ein neues Konto wandern:

```bash
accounti korrigiere 2e81cce8 --soll 4910 --haben 1200
```

```
Buchung 2e81cce8: Das Sachkonto ändert sich (4920 → 4910) — Steuerschlüssel 9 ausdrücklich bestätigen mit
--steuer 9 oder entfernen mit --ohne-steuer
```

Weitere Regeln, die accounti durchsetzt:

- `--steuer` und `--ohne-steuer` schließen sich aus; unbekannte Schlüssel werden abgelehnt.
- **Buchungen mit Beleg:** Die Steuer kommt aus dem Beleg. Korrigiert werden die Konten;
  § 13b bzw. ig. Erwerb (Schlüssel 94/91/19/18) oder das Entfernen der Vorsteuer nur mit
  Grund (z. B. „kein Vorsteuerabzug, Rechnung unvollständig“).
- **Ausgewiesene Umsatzsteuer** einer Ausgangsrechnung (Schlüssel 2, 3) entfernt
  `--ohne-steuer` nicht: Sie wird geschuldet, bis die Rechnung berichtigt ist (§ 14c Abs. 1
  UStG) — Berichtigung als neuen Beleg erfassen und verbuchen.
- Ein **DATEV-Automatikkonto** (Konto mit fester Steuerfunktion) braucht seinen Schlüssel.
- Die Prüfregel `steuerschluessel_konto` gilt auch hier: Passt der Schlüssel nicht zur Art
  des Kontos, lehnt accounti die Korrektur mit Meldung ab.

Steuerschlüssel und Konten mit dem Steuerberater abstimmen, wenn ein Fall unklar ist
(§ 13b, ig. Erwerb, Privatanteile).

## Storno statt Änderung

Ab der Freigabe (Status `auto`, `geprueft`, `korrigiert`, `exportiert`) ändert accounti eine
Buchung nicht mehr. Stattdessen:

- Die **Stornobuchung** tauscht Soll und Haben bei gleichem Betrag und gleichem
  Steuerschlüssel. So kehren sich Salden, Kennziffern der Voranmeldung, OSS und DATEV-Export
  von selbst um.
- Das **Original** bekommt den Vermerk „storniert durch …“, der Storno „Storno von …“ —
  **beide bleiben sichtbar**.
- Bei einer **Korrektur** folgt eine **Neubuchung**, die alles vom Original übernimmt
  (Umsatz, Beleg, Belegnummer, Datum, Text, Betrag) und nur ändert, was korrigiert wird.

### Freigegebene Buchung korrigieren

**Wo:** CLI (`korrigiere`, wie oben) oder Browser (Buchung `/buchungen/<ID>` →
Korrigieren, mit Einmalcode).

```bash
accounti korrigiere 2e81cce8 --soll 4910 --haben 1200 --steuer 9 --grund "Porto statt Telefon"
```

```
Storniert: 2e81cce8 durch Storno 97a07478; Neubuchung a1a59316 → Soll 4910 / Haben 1200
Die Buchung war freigegeben — Original, Storno und Neubuchung bleiben sichtbar (accounti buchung zeige
2e81cce8).
```

### Buchung stornieren (ohne Neubuchung)

**Wo:** CLI oder Browser (`/buchungen/<ID>` → Stornieren, mit Einmalcode). Für Buchungen,
die ersatzlos wegfallen — etwa eine doppelt erfasste Zahlung.

```bash
accounti buchung storniere 958f7860 --grund "Doppelt gebucht, Beitrag kam vom Privatkonto"
```

```
Storniert: 958f7860 durch Storno 029030fe (1200 an 4360) — beide bleiben sichtbar
```

| Option | Pflicht | Bedeutung |
|--------|---------|-----------|
| `--grund` | ja | Begründung, steht im Journal |
| `--datum` | bedingt | Storno-Datum, wenn der Zeitraum abgeschlossen ist (nie vor dem Original) |
| `--von` | — | handelnde Person ohne Benutzerverwaltung |

Ein **Vorschlag** wird nicht storniert, sondern direkt korrigiert. Eine Stornobuchung selbst
wird nicht korrigiert, eine schon stornierte Buchung nicht noch einmal — gegebenenfalls die
Neubuchung korrigieren.

Wird ein Beleg mit ausgewiesener Umsatzsteuer storniert, ohne dass eine Neubuchung oder
berichtigte Rechnung folgt, meldet die Prüfregel `beleg_ust_ohne_buchung` den Fall (§ 14c
UStG).

### Buchung ansehen

**Wo:** CLI oder Browser (`/buchungen/<ID>`: Buchung mit Storno-Kette und Journal).

```bash
accounti buchung zeige 2e81cce8
```

```
Buchung 2e81cce8 10.04.2026 4920 an 1200 33,61 € + Steuer 6,38 € (Schlüssel 9)
  Text       Telefon/Internet
  Status     auto
  Umsatz     cb845fac
  storniert durch 97a07478
  Korrektur  Original 2e81cce8 · Storno 97a07478 · Neubuchung a1a59316 · erika: Porto statt Telefon
Journal
      2 17.12.2026 15:54 buchung_angelegt       erika
     10 17.12.2026 15:55 buchung_storniert      erika Porto statt Telefon
```

### Korrektur in abgeschlossenen Zeiträumen

Ist der Monat festgeschrieben oder das Geschäftsjahr abgeschlossen
([Kapitel 9](09-abschluss-und-gobd.md)), bucht accounti nicht mehr in diesen Zeitraum.
Storno und Neubuchung brauchen dann `--datum` mit einem Tag in einem offenen Zeitraum (nie vor
dem Original); im Browser ist das Datum in diesem Fall Pflicht und nicht vorbelegt. Betrifft
die Korrektur eine schon abgegebene Umsatzsteuer-Voranmeldung, meldet die Prüfregel
`abgegeben_abweichend` das — eine berichtigte Voranmeldung kann nötig sein
([Kapitel 8](08-steuern.md)). Mit dem Steuerberater abstimmen.

## Zurückstellen, Rückfragen und Aufgaben

Ist etwas unklar (Rechnung fehlt, Privat oder betrieblich?), wird der Vorschlag mit einer
**Rückfrage** zurückgestellt. Die Rückfrage wird eine **Aufgabe**; die Buchung bleibt zur
Prüfung und steht in der Ansicht „Zurückgestellt“.

**Wo:** Browser (Prüfen → Zurückstellen mit Rückfrage) und CLI:

```bash
accounti aufgaben rueckfrage 729dd41e --typ buchung --text "AWS-Rechnung mit USt-IdNr. anfordern — § 13b?" --aufgabe
```

```
Rückfrage am Buchung 15.04.2026 4900 an 1200 89,50 € netto · EU-Digitalleistung (Reverse-Charge §13b prüfen) · pruefung
· Confidence 1,00 festgehalten.
Als Aufgabe #9 für gemeinsam.
```

Statt `--aufgabe` (gemeinsame Liste) gehen `--an BENUTZER` oder `--rolle ROLLE`. Ohne
`--typ buchung` gilt die Rückfrage einem Beleg.

Aufgaben im Überblick — im Browser unter `/aufgaben` ([Kapitel 11](11-weboberflaeche.md#aufgaben))
und in der CLI mit denselben Filtern:

```bash
accounti aufgaben liste                  # offene Aufgaben
accounti aufgaben liste --filter an-mich --person jan --json
accounti aufgaben liste --zustaendig ich --faellig
accounti aufgaben objekt buchung 729dd41e   # Rückfragen, Kommentare, Aufgaben zu einem Objekt
accounti aufgaben erledigen 9 --text "Rechnung liegt vor"
```

`--filter` nimmt `an-mich`, `an-meine-rolle` (Rollen aus `aufgaben.rollen`), `unzugewiesen`,
`alle` und `ueberfaellig` — dieselben Einträge wie die Filter im Browser.

**Rechte im Browser:** Lesen dürfen alle Rollen. Erledigen, „Mir zuweisen“ und Kommentieren
darf jede Rolle außer `betrachter`. Eine Aufgabe „Beleg fehlt“ ist eine Buchungsentscheidung:
Erledigen nur mit dem Recht zu buchen oder Buchungen freizugeben und nur mit Begründung
(Belegprinzip). Wer zuweist, weist sich selbst zu.

Woher Aufgaben kommen: Prüfläufe (`accounti aufgaben pruefen`) erzeugen sie aus vorhandenen
Daten — unsichere Kontierung unter `aufgaben.pruefung.kontierung_schwelle`, fehlende Belege
([Kapitel 3](03-belege.md#belegnachforderung)), Belege und Kontakte zur Prüfung,
Bankfreigaben. `accounti aufgaben erinnern` verschickt fällige Erinnerungen als
Tagesübersicht per E-Mail oder Webhook; `accounti aufgaben lauf` macht beides und läuft im
geplanten Lauf mit. Zuständigkeiten, Fristen und Erinnerungsstufen stehen im Abschnitt
`aufgaben` der [Beispielkonfiguration](../../config/accounti.example.yaml).

## Rollen und Einmalcode

**Ohne eingerichtete Benutzer** prüft accounti keine Rechte: Jede Person, die die CLI aufrufen
kann, darf alles; im Journal steht `--von`, sonst `ACCOUNTI_BENUTZER`, sonst der Anmeldename
auf dem Server — als freier Text.

**Mit eingerichteten Benutzern** ([Kapitel 2](02-einrichtung.md#benutzer-rollen-und-zweiter-faktor))
braucht jeder Befehl, der bucht, freigibt oder Regeln lernt, eine Rolle mit dem passenden
Recht **und** den **Einmalcode** der handelnden Person (TOTP aus der Authenticator-App oder
ein Wiederherstellungscode). Die Person ist `--von`, sonst `ACCOUNTI_BENUTZER`, sonst der
Anmeldename; sie muss ein eingerichteter Benutzer sein.

```bash
export ACCOUNTI_BENUTZER=erika
accounti bestaetige 9747554e
# Einmalcode für erika (App oder Wiederherstellungscode): ******
```

Für Skripte nimmt `ACCOUNTI_EINMALCODE` den Code für genau einen Befehl. accounti prüft erst
fachlich (zur Probe, zurückgerollt) und fragt dann nach dem Code — ein Fachfehler verbraucht
keinen Einmalcode.

Rechte der Befehle dieses und der vorigen Kapitel (vollständige Liste: `FREIGABEWEGE` in
`src/accounti/models/auth.py`, auch in der Verfahrensdokumentation und unter
[Betrieb](../betrieb.md#benutzer-rollen-anmeldung)):

| Recht | Rollen | Befehle |
|-------|--------|---------|
| buchen | `buchhalter` | `korrigiere`, `buchung storniere`, `belege freigeben`, `bank bestaetigen\|ablehnen`, `nachfordern anfrage --senden` |
| Buchungen freigeben | `buchhalter`, `freigeber` | `bestaetige`, `opos bestaetigen\|ablehnen\|verrechnen`, `periode schliessen`, `export datev` u. a. |
| Regeln lernen | `buchhalter`, `verwalter` | `lerne`, `korrigiere --lernen`, `regeln uebernehmen` (jeweils dazu buchen — der Verwalter allein darf keine Regel anlegen), `regeln deaktivieren` |
| verwalten | `verwalter` | `journal uebernehmen`, `benutzer …`, `token …` |

Im **Browser** ersetzt die Anmeldung mit Passwort und zweitem Faktor den Einmalcode für
Freigabe und Korrektur in der Prüfschlange. Storno und Korrektur **freigegebener** Buchungen
(`/buchungen/<ID>`) verlangen zusätzlich einen frischen Einmalcode, solange
`auth.einmalcode_bestaetigung: true` gilt (Standard) — wie Zahlungslauf und Voranmeldung.

### Kennzeichnung „(ungeprüft)“

Maschinelle Läufe und Importe sind an keine Rolle gebunden: `classify`, `bank lauf`,
`bank abgleich`, `opos verbuchen`, `opos zuordnen` (ohne `--transaktion`), `import`,
`belege import`, `aufgaben lauf`, `verfahrensdoku`. Sobald Benutzer eingerichtet sind, steht
die Person dieser Vorgänge im Journal mit dem Zusatz **„(ungeprüft)“** — der Name stammt aus
`ACCOUNTI_BENUTZER` bzw. dem Anmeldenamen und ist nicht durch Rolle und Einmalcode bestätigt.
Was ein API-Token anstößt, steht als „API-Token <Name>“. Geprüfte Personen (CLI mit
Einmalcode, Browser-Sitzung) stehen ohne Zusatz.

## Journal

Das **Journal** ist das unveränderbare Protokoll aller Buchungen und Änderungen: fortlaufend
nummeriert, nur anfügbar, jeder Eintrag per SHA-256 an seinen Vorgänger gekettet. Es hält
Person, Zeitpunkt, Vorgang, Objekt, Grund und den Stand vorher/nachher fest — jede Freigabe,
Korrektur und jeder Storno aus diesem Kapitel steht dort.

**Wo:** CLI; im Browser je Buchung auf `/buchungen/<ID>`.

```bash
accounti journal --objekt 2e81cce8                # alles zu einer Buchung
accounti journal zeige 10                         # ein Eintrag mit Vorher/Nachher
accounti journal pruefen                          # Kette und Bestand prüfen
```

Anzeige mit Filtern, Beispielausgabe, Prüfen mit notiertem Kopf und Übernahme des Bestands
nach einem Upgrade: [Kapitel 9 › Journal](09-abschluss-und-gobd.md#journal).

## Prüfregeln

`accounti pruefen` sieht den Bestand eines Zeitraums mit benannten Regeln durch. Ein Lauf
**ändert nichts** — er meldet Befunde mit Schweregrad `fehler`, `warnung` oder `hinweis`. Die
Kategorien folgen den Ordnungsvorschriften: Vollständigkeit, Richtigkeit, Zeitgerechtheit,
Ordnung (§ 146 Abs. 1 AO, GoBD Rz. 36 ff.).

**Wo:** CLI. Prüfbefunde im Browser sind **geplant**.

1. Regeln mit Schwere und Schwellen ansehen:

   ```bash
   accounti pruefen regeln
   ```

2. Prüfen — einen Monat, ein Jahr oder alles:

   ```bash
   accounti pruefen --period 2026-04
   accounti pruefen --period 2026 --regel pflichtangaben --regel rechenprobe
   accounti pruefen --period 2026-04 --stichtag 2026-05-20 --ocr
   ```

   Beispiel (gekürzt):

   ```
   ┃ warnung │ umsatz_ohne_beleg  │ 10.04.2026 │ -39,99    │ Deutsche Telekom AG           │ Zahlung ohne Beleg: … │
   ┃ hinweis │ buchung_verspaetet │ 08.04.2026 │ 131,75    │                               │ Buchung d812f934 …    │
   11 Befunde: 0 Fehler, 8 Warnungen, 3 Hinweise (22 Regeln)
   ```

3. Befunde abarbeiten — jeder nennt den nächsten Schritt (Beleg erfassen, nachfordern,
   korrigieren). Exit-Code 1, sobald ein Befund mit Schwere `fehler` vorliegt; so lässt sich
   der Lauf in Skripte einbinden.

| Option | Bedeutung |
|--------|-----------|
| `--period` | `JJJJ-MM` oder `JJJJ`; ohne Angabe alles |
| `--regel` | nur diese Regel(n), mehrfach angebbar |
| `--stichtag` | Stichtag für Fristen (Standard heute) |
| `--archiv` | Belegarchiv für die Pflichtangaben (sonst `pruefung.archiv`) |
| `--ocr` | Scans für die Pflichtangaben mit OCR lesen (langsam) |

### Die Regeln

| Regel | Kategorie | Schwere | prüft |
|-------|-----------|---------|-------|
| `umsatz_ohne_beleg` | Vollständigkeit | warnung | Bankumsatz ohne Beleg (ab Betrag, nach Tagen) |
| `beleg_ohne_zahlung` | Vollständigkeit | warnung | Rechnung nach Zahlungsziel ohne Zahlung, Quittung ohne Umsatz |
| `beleg_ust_ohne_buchung` | Vollständigkeit | warnung | ausgewiesene USt nach Storno nicht mehr gebucht (§ 14c UStG) |
| `kontoauszug_luecke` | Vollständigkeit | fehler | Lücken in Nummern, Zeit und Saldoverlauf der Kontoauszüge, Monate ohne Umsatz |
| `nummernkreis_luecke` | Vollständigkeit | warnung | Lücken und Doppel bei Ausgangsrechnungen und Kassenbuch |
| `pflichtangaben` | Richtigkeit | fehler | Pflichtangaben nach § 14 Abs. 4 UStG (Kleinbetrag: § 33 UStDV) |
| `rechenprobe` | Richtigkeit | fehler | Netto + Steuer = Brutto, Positionen, Steuer zum Satz |
| `adressat` | Richtigkeit | fehler | Rechnung nicht an die buchende Gesellschaft adressiert |
| `steuerschluessel_konto` | Richtigkeit | fehler | Steuerschlüssel passt nicht zum Sachkonto (Automatik, Kontoart) |
| `soll_gleich_haben` | Richtigkeit | fehler | dasselbe Konto im Soll und im Haben |
| `bankumsatz_ohne_bankkonto` | Richtigkeit | fehler | Buchung zu einem Bankumsatz ohne dessen Bankkonto |
| `ig_erwerb_ustid` | Richtigkeit | fehler | Vorsteuer aus ig. Erwerb ohne gültige USt-IdNr. des Lieferanten |
| `dublette` | Richtigkeit | warnung | gleicher Betrag, gleicher Kontakt, enges Zeitfenster |
| `steuersatz_land` | Richtigkeit | warnung | Steuersatz unplausibel zum Land des Kontakts |
| `beleg_unbearbeitet` | Zeitgerechtheit | warnung | Beleg länger als die Frist unbearbeitet (GoBD Rz. 47) |
| `buchung_in_gesperrter_periode` | Zeitgerechtheit | fehler | Buchung oder Vorschlag in abgeschlossener Periode |
| `buchung_verspaetet` | Zeitgerechtheit | hinweis | gebucht erst nach Ablauf des Folgemonats (GoBD Rz. 50, 52) |
| `buchung_ohne_beleg` | Ordnung | warnung | Buchung ohne Belegbezug und ohne Begründung der Belegfreiheit |
| `personenkonto_op` | Ordnung | warnung | Saldo eines Personenkontos weicht von seinen offenen Posten ab |
| `op_alter` | Ordnung | warnung | offene Posten mit unplausiblem Alter oder Rest |
| `periode_nicht_festgeschrieben` | Ordnung | hinweis | Monat nach Ablauf des Folgemonats nicht festgeschrieben |
| `abgegeben_abweichend` | Ordnung | warnung | Buchungen ändern eine schon abgegebene Voranmeldung |

### Einstellungen (`pruefung`)

| Schlüssel | Standard | Bedeutung |
|-----------|----------|-----------|
| `archiv` | `archiv/belege` | Originale für die Pflichtangaben |
| `kleinbetrag_grenze` | 250,00 | bis dahin gelten die Pflichtangaben der Kleinbetragsrechnung (§ 33 UStDV) |
| `eigene_namen` | `[]` | weitere Namen der Gesellschaft für die Regel `adressat` |
| `kontenrahmen_datei` | mitgelieferte SKR03-Datei | eigene Kontendatei für `steuerschluessel_konto` |
| `abgeschaltet` | `[]` | Regeln ausschalten, z. B. `[kontoauszug_luecke]` |
| `schwere` | `{}` | Schweregrad je Regel ändern, z. B. `{dublette: fehler}` |
| `regeln` | siehe unten | Schwellen je Regel |
| `belegfrei` | `[]` | Umsätze ohne eigenen Beleg, mit Begründung ([Kapitel 3](03-belege.md#belegnachforderung)) |
| `nachforderung` | `{}` | Vorlage der Anfrage beim Lieferanten |

Schwellen (`pruefung.regeln`), wie `accounti pruefen regeln` sie zeigt:
`umsatz_ohne_beleg: {ab_betrag: 0.00, nach_tagen: 0}`,
`beleg_ohne_zahlung: {karenz_tage: 0, quittung_tage: 30}`,
`beleg_unbearbeitet: {frist_tage: 10}`, `dublette: {fenster_tage: 7}`,
`op_alter: {max_tage: 365}`, `rechenprobe: {toleranz: 0.02, toleranz_buchung: 0.05}`,
`ig_erwerb_ustid: {max_alter_tage: 400}`, `kontoauszug_luecke: {monate_ohne_umsatz: true}`,
`nummernkreis_luecke: {max_anzeigen: 10}`, `buchung_verspaetet: {zusatz_tage: 0}`,
`pflichtangaben: {belegarten: eingangsrechnung}`.

Regeln abschalten oder herabstufen ist eine Entscheidung über die Ordnungsmäßigkeit — mit dem
Steuerberater abstimmen und in der Verfahrensdokumentation festhalten (`accounti
verfahrensdoku`, [Kapitel 9](09-abschluss-und-gobd.md)). Eigene Prüfregeln lassen sich als
Python-Modul registrieren ([Architektur](../architektur.md)).

## Befehle im Überblick

| Befehl | Zweck | Recht (mit Benutzern) |
|--------|-------|-----------------------|
| `review [--zurueckgestellt]` | Prüfschlange | — |
| `bestaetige ID` | freigeben | Buchungen freigeben + Einmalcode |
| `korrigiere ID --soll … --haben … [Optionen]` | korrigieren, nach Freigabe als Storno mit Neubuchung | buchen (+ Regeln lernen mit `--lernen`) + Einmalcode |
| `buchung storniere ID --grund …` | Storno ohne Neubuchung | buchen + Einmalcode |
| `buchung zeige ID` | Buchung mit Storno-Kette und Journal | — |
| `aufgaben rueckfrage ID --typ buchung --text …` | zurückstellen | — |
| `journal [--von --bis --objekt --vorgang]`, `journal zeige NR` | Journal lesen | — |
| `journal pruefen [--kopf NR:HASH]` | Kette und Bestand prüfen | — |
| `journal uebernehmen` | Altbestand eintragen (Upgrade) | verwalten + Einmalcode |
| `pruefen [--period …]`, `pruefen regeln` | Prüfregeln | — |

## Grenzen

- **Massenfreigabe** fehlt: Jede Buchung wird einzeln freigegeben. Gruppen gleichartiger
  Vorschläge mit „Alle freigeben“, eigene Auswahl per Kontrollkästchen und die neue Bedienung
  der Prüfschlange („Passt – freigeben“, Kontoauswahl mit Suche) sind **geplant** (P3); in der
  CLI dazu `review --gruppen` und `bestaetige --gruppe`.
- Die Prüfschlange zeigt nur Buchungen mit Status `pruefung`. Automatisch gebuchte (`auto`)
  erscheinen dort nicht; sie lassen sich in der CLI mit `bestaetige` bestätigen und über
  `/buchungen/<ID>` bzw. `korrigiere` per Storno korrigieren.
- `review` zeigt die erste Seite der Prüfschlange; die Gesamtzahl steht darunter.
- In festgeschriebenen Zeiträumen entscheidet der Browser nicht; Korrektur mit `--datum` in
  der CLI oder Zeitraum öffnen ([Kapitel 9](09-abschluss-und-gobd.md)).
- **Prüfbefunde** im Browser sind **geplant**; erledigte Aufgaben zeigt nur die CLI.
- **Generalumkehr** im DATEV-Export fehlt (Storno erscheint als Gegenbuchung,
  [Bauplan](../bauplan.md)).
- Ohne Benutzerverwaltung ist die Person im Journal frei gewählter Text; für eine belastbare
  Zuordnung Benutzer einrichten.

## Häufige Fehler

| Meldung | Ursache | Abhilfe |
|---------|---------|---------|
| `Das Sachkonto ändert sich (… → …) — Steuerschlüssel … ausdrücklich bestätigen mit --steuer … oder entfernen mit --ohne-steuer` | neues Sachkonto bei Buchung mit Schlüssel | `--steuer` oder `--ohne-steuer` angeben |
| `--steuer und --ohne-steuer schließen sich aus` | beides angegeben | eines weglassen |
| `--steuer …: Unbekannter Steuerschlüssel — bekannt sind …` | Tippfehler | Schlüssel aus der Liste |
| `Die Buchung hat einen Beleg — … nur, wer einen Grund nennt` | Steuer einer Belegbuchung geändert | `--grund "…"` angeben |
| `… lässt sich nicht durch Gegenbuchung stornieren … mit dem Steuerberater klären` | Sonderfall, bei dem sich die Steuer nicht aufhöbe | Steuerberater |
| `Buchung … ist noch ein Vorschlag (…) — direkt korrigieren statt stornieren` | `buchung storniere` auf einem Vorschlag | `accounti korrigiere` |
| `Buchung … ist selbst ein Storno …` / `… ist schon storniert …` | Storno korrigieren oder doppelt stornieren | die Neubuchung korrigieren |
| `Die Buchung liegt in einem abgeschlossenen Zeitraum … ein Datum in einem offenen Zeitraum angeben` | Monat festgeschrieben | `--datum JJJJ-MM-TT` |
| `Storno am … läge vor der Buchung …` | `--datum` zu früh | späteres Datum |
| `Die Korrektur ändert an Buchung … nichts` | gleiche Werte wie vorher | Werte prüfen |
| `… so nicht freigeben, erst Steuerschlüssel oder Konto korrigieren` | Prüfregel `steuerschluessel_konto` | `korrigiere` mit passendem Schlüssel/Konto |
| `Missing option '--grund'` | `buchung storniere` ohne Grund | `--grund "…"` |
| `Einmalcode falsch, schon benutzt oder Benutzer gesperrt` | Code abgelaufen, doppelt oder Konto gesperrt | neuen Code aus der App; Sperre: [Kapitel 2](02-einrichtung.md#anmeldung-und-sperren-abschnitt-auth) |
| `Mehrere Gesellschaften eingerichtet — --gesellschaft angeben` | Rechteprüfung ohne `-g` | `accounti -g KUERZEL …` |
| Browser: 409 „geändert“ | Buchung inzwischen von anderer Seite bearbeitet | Seite neu laden, erneut entscheiden |
| `journal pruefen` mit Exit 1 | Kette oder Bestand weicht ab (Eingriff an accounti vorbei, Wiederherstellung) | Befund lesen, Sicherung prüfen, Betreiber informieren ([Kapitel 12](12-betrieb-und-sicherheit.md)) |
| `pruefen`: `Belegarchiv … nicht gefunden — Pflichtangaben nur aus den gespeicherten Feldern` | `pruefung.archiv` bzw. `--archiv` zeigt ins Leere | Pfad setzen (mit `-g` automatisch) |
