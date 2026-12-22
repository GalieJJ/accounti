# 9 Abschluss und GoBD

Dieses Kapitel beschreibt alles, was eine Buchhaltung **abschließt** und nachprüfbar macht:
Anlagen und Abschreibung (AfA), Kassenbuch, Festschreibung von Monaten, das Journal, die
Verfahrensdokumentation, den Jahresabschluss bis zum Saldovortrag und die Übergabe an den
Steuerberater im DATEV-Format.

Grundlage sind die **GoBD** (Grundsätze zur ordnungsmäßigen Führung und Aufbewahrung von
Büchern, Aufzeichnungen und Unterlagen in elektronischer Form sowie zum Datenzugriff, BMF),
§§ 145–147 AO und §§ 238 ff. HGB: Buchungen sind unveränderbar (§ 146 Abs. 4 AO), jede
Änderung ist nachvollziehbar und einer Person zugeordnet, das Verfahren ist dokumentiert.
accounti setzt das technisch um; ob der Abschluss steuerlich richtig ist, verantwortet das
Unternehmen — Abschlussbuchungen, Nutzungsdauern und Abgrenzungen mit dem Steuerberater
abstimmen.

**Wo:** fast alles in der **CLI**. Im **Browser** zeigt die Buchungsansicht
(`/buchungen/<ID>`) Storno-Kette und Journal einer Buchung. Summen- und Saldenliste und
Auswertungen im Browser sind **geplant** (Baustein 10b Teil 2); Anlagenverzeichnis und
Journal im Browser gibt es nur als noch nicht freigegebenen Entwurf (Pakete P8–P16, siehe
[Kapitel 11](11-weboberflaeche.md#geplant)); Periodenabschluss und Jahresabschluss bleiben
in der CLI.

## Überblick: der Weg zum Jahresabschluss

1. Laufend: Belege und Umsätze prüfen und freigeben ([Kapitel 5](05-pruefen-und-freigeben.md)),
   Anlagegüter anlegen ([Anlagen](#anlagen-und-afa)), Bargeschäfte ins Kassenbuch
   ([Kassenbuch](#kassenbuch)).
2. Monatlich: Monat prüfen und festschreiben ([Periodenabschluss](#periodenabschluss)),
   Voranmeldung abgeben ([Kapitel 8](08-steuern.md)), DATEV-Stapel an den Steuerberater
   ([DATEV-Übergabe](#datev-übergabe)).
3. Zum Jahresende: Bank-Saldo erfassen, Abschlussbuchungen vorschlagen lassen und freigeben,
   Abschluss prüfen, Summen- und Saldenliste und EÜR erzeugen
   ([Jahresabschluss](#jahresabschluss)).
4. Abschließen: Saldovortrag ins Folgejahr; das Jahr ist danach gesperrt.
5. Jederzeit: Journal prüfen und den Kopf notieren ([Journal](#journal)),
   Verfahrensdokumentation neu erzeugen, wenn sich die Einrichtung ändert
   ([Verfahrensdokumentation](#verfahrensdokumentation)).

Was mit eingerichteten Benutzern welche Rolle braucht, steht in
[Rechte und Einmalcode](#rechte-und-einmalcode) am Ende des Kapitels.

## Wirtschaftsjahr und `--jahr`

Das **Wirtschaftsjahr** (Geschäftsjahr) steht in `datev.wirtschaftsjahr_beginn` (nur Tag und
Monat, z. B. `"01-01"` oder `"07-01"`; Einrichtung in
[Kapitel 2](02-einrichtung.md#wirtschaftsjahr)). Ein vom Kalenderjahr abweichendes
Wirtschaftsjahr ist nach § 4a EStG nur in bestimmten Fällen zulässig — mit dem
Steuerberater klären.

**Konvention:** `--jahr` bezeichnet bei allen `abschluss`-Befehlen das Wirtschaftsjahr über
das **Kalenderjahr seines Endes**.

| Beginn | `--jahr 2026` bedeutet |
|--------|------------------------|
| `01-01` | 01.01.2026–31.12.2026 |
| `07-01` | 01.07.2025–30.06.2026 |

Besonderheiten beim abweichenden Wirtschaftsjahr:

- `abschluss vortrag` lehnt ab (die Jahressperre gilt noch je Kalenderjahr). Die
  Eröffnungssalden **jedes** folgenden Wirtschaftsjahres je Bestandskonto mit
  `abschluss eroeffnung --jahr <Folgejahr>` erfassen — sonst meldet `abschluss pruefen`
  Bank, Kasse und Anlagen als Fehler.
- Der AfA-Lauf `anlagen afa --jahr` rechnet je Kalenderjahresabschnitt;
  `abschluss buchen --jahr` bucht beide Abschnitte eines Wirtschaftsjahres
  ([README › Anlagen und Jahresabschluss](../../README.md#anlagen-und-jahresabschluss)).
- Die EÜR nimmt den Vordruck des Jahres, in dem das Wirtschaftsjahr **beginnt** (Anlage EÜR
  2025 für 2025/2026, also für `--jahr 2026`).

## Anlagen und AfA

**Wo:** CLI (`accounti anlagen …`). Eine Anlagenansicht im Browser ist **geplant**
(Zeichenfläche „Anlagen“ der Design-Leinwand, noch nicht freigegeben).

Ein **Anlagegut** ist ein Wirtschaftsgut, das länger als ein Jahr im Betrieb bleibt
(Fahrzeug, Computer, Möbel). Seine Anschaffungskosten werden über die Nutzungsdauer
verteilt abgeschrieben — die **AfA** (Absetzung für Abnutzung, § 7 EStG). accounti führt
das Anlagenverzeichnis, schlägt Nutzungsdauer und AfA-Art vor, bucht die AfA als
Vorschlag und erstellt den Anlagenspiegel.

### Anlagegut anlegen

1. Nutzungsdauern ansehen — die hinterlegte AfA-Tabelle mit Fundstelle:

   ```bash
   accounti anlagen tabelle
   ```

2. Anlagegut anlegen — aus einem Beleg, aus einer Bankbuchung ohne Beleg oder mit allen
   Angaben von Hand:

   ```bash
   accounti anlagen anlegen --beleg RE-4711 --typ notebook
   accounti anlagen anlegen --buchung 3f2a9c1e --typ notebook
   accounti anlagen anlegen --bezeichnung "Transporter" --datum 2026-03-15 \
     --kosten 36000 --typ lkw --art linear
   ```

   Ausgabe aus einem Probelauf:

   ```text
   Angelegt: Nr. 1 Transporter — 36.000,00 am 15.03.2026, Konto 0350, linear, 9 Jahre
   Nutzungsdauer 9 Jahre laut AfA-Tabelle AV 4.2.3 — Vorschlag, änderbar
   ```

3. Den AfA-Plan bis zum Ende prüfen:

   ```bash
   accounti anlagen plan 1
   ```

   Der Plan zeigt je Jahr Monate, AfA, kumulierte AfA, Restbuchwert und den Rechenweg
   (im Beispiel `linear: 36.000,00 × 10/108 Monate` für 2026).

| Option von `anlagen anlegen` | Bedeutung |
|------------------------------|-----------|
| `--bezeichnung`, `--datum`, `--kosten` | Bezeichnung, Anschaffungsdatum, Anschaffungskosten netto |
| `--typ` | Schlüssel der AfA-Tabelle (z. B. `pkw`, `lkw`, `notebook`, `computer`, `bueromoebel`; Liste: `anlagen tabelle`) |
| `--nutzungsdauer` | Jahre, Vorrang vor `--typ` |
| `--art` | `linear`, `degressiv`, `gwg`, `sammelposten`, `digital`, `e_fahrzeug`, `keine` |
| `--konto`, `--afa-konto` | Anlagekonto (z. B. `0420`) und abweichendes AfA-Konto |
| `--beleg` | Belegnummer oder Beleg-ID des Zugangs |
| `--buchung` | Zugangsbuchung (Anfang der ID), z. B. Bankumsatz ohne Beleg |
| `--umbuchen` | Umbuchung vorschlagen, wenn der Beleg als Aufwand gebucht ist |
| `--immateriell` | immaterielles Wirtschaftsgut (z. B. Software) |
| `--kein-wechsel` | bei degressiver AfA nicht zur linearen wechseln |
| `--von` | wer bucht (ohne eingerichtete Benutzer) |

**AfA-Arten:** linear, degressiv (mit Wechsel zur linearen, wenn diese höher ist),
geringwertige Wirtschaftsgüter (**GWG**, Sofortabschreibung, § 6 Abs. 2 EStG),
Sammelposten (§ 6 Abs. 2a EStG), digitale Wirtschaftsgüter und Elektrofahrzeuge mit ihren
Sonderregeln. Grenzbeträge (GWG, Sammelposten, Zeitfenster der degressiven AfA) gelten
**ab dem Anschaffungstag** — ein Zugang aus 2015 rechnet mit anderen Grenzen als einer aus
2026. Eigene Grenzbeträge oder Nutzungsdauern lassen sich über `anlagen.rechtsstand`
ergänzen (Vorlage: [`config/accounti.example.yaml`](../../config/accounti.example.yaml)).

**Konten:** Die AfA-, GWG-, Sammelposten- und Abgangskonten stehen im Abschnitt
`anlagen.konten`; Kfz-Konten (`anlagen.kfz_konten`) schreiben auf `afa_kfz` ab, immaterielle
(`anlagen.immaterielle_konten`) auf `afa_immateriell`. Bei SKR04 den Block anpassen oder
löschen ([Kapitel 2](02-einrichtung.md#kontenrahmen-skr03-und-skr04)).

### Ändern

```bash
accounti anlagen aendern 1 --kosten 600 --grund "Tippfehler"
```

Ändert sich der AfA-Plan, ist `--grund` Pflicht (steht im Journal). Schon gebuchte AfA
rechnet accounti neu und legt die Differenz als **Korrektur-Vorschlag** an — gebuchte AfA
wird nie überschrieben. Weitere Optionen: `--bezeichnung`, `--datum`, `--nutzungsdauer`,
`--art`, `--konto`, `--afa-konto`, `--buchung` (Zugangsbuchung verknüpfen).

### AfA buchen und freigeben

```bash
accounti anlagen afa --jahr 2026               # bis Dezember
accounti anlagen afa --jahr 2026 --bis-monat 9 # monatlich bzw. bis September
accounti anlagen freigeben --jahr 2026
```

Der AfA-Lauf bucht nur die **noch fehlende** AfA und lässt sich beliebig oft wiederholen
(idempotent). Die Buchungen sind Vorschläge; erst `anlagen freigeben` (oder die Freigabe in
der Prüfung) macht sie wirksam. Ausgabe aus dem Probelauf:

```text
  Transporter (Nr. 1): 3.333,33 (linear: 36.000,00 × 10/108 Monate)
d1a1d51f 4832 an 0350 3.333,33 — AfA 2026 Transporter (Nr. 1)
1 Buchung(en) über 3.333,33 zur Prüfung — freigeben: accounti anlagen freigeben --jahr 2026
```

### Abgang

```bash
accounti anlagen abgang 1 --datum 2026-11-30 --erloes 500 --gegenkonto 1200
accounti anlagen abgang 1 --art verschrottung --datum 2026-11-30
accounti anlagen abgang 1 --zuruecknehmen --grund "Datum vertippt"
```

Ein Abgang bucht die AfA bis zum Abgangsmonat, den Restbuchwert und den Erlös — alles als
Vorschläge. `--art` ist `verkauf` (Standard), `entnahme` oder `verschrottung`; `--ohne-ust`
bucht den Erlös ohne Umsatzsteuer. Solange die Buchungen Vorschläge sind, nimmt
`--zuruecknehmen` mit `--grund` den Abgang zurück; danach scheidet er das Anlagegut
endgültig aus.

### Anlagenspiegel und offene Zugänge

```bash
accounti anlagen liste --jahr 2026                    # Restbuchwert zum 31.12.
accounti anlagen spiegel --jahr 2026 --csv anlagenspiegel.csv
accounti anlagen vorschlaege --jahr 2026              # Buchungen auf Anlagekonten ohne Anlagegut
```

Der **Anlagenspiegel** zeigt je Anlagekonto Anschaffungskosten (Anfang, Zugang, Abgang,
Ende), Abschreibungen (kumuliert, des Jahres, auf Abgänge) und Restbuchwerte.
`anlagen vorschlaege` findet Buchungen auf Anlagekonten (`anlagen.anlagekonten`), zu denen
es noch kein Anlagegut gibt — daraus mit `anlagen anlegen --buchung …` eines machen.

## Kassenbuch

**Wo:** CLI (`accounti kasse …`). Bedienung Schritt für Schritt mit Beispielausgaben:
[Kapitel 7 › Kassenbuch](07-zahlungen-und-mahnwesen.md#kassenbuch).

Wer bar kassiert oder zahlt, führt ein **Kassenbuch**: jeder Vorgang einzeln, Kasseneinnahmen
und -ausgaben täglich festgehalten (§ 146 Abs. 1 AO). accounti vergibt laufende Nummern,
lehnt jeden Eintrag ab, der den Bestand ins Minus brächte, und berichtigt nur per Storno
(Gegeneintrag, das Original bleibt stehen). Für den Abschluss zählt der Saldo des
Kassenkontos (`kasse.konto`, SKR03 `1000`, SKR04 `1600`); den Eröffnungswert erfasst
`abschluss eroeffnung` bzw. der Saldovortrag. accounti ist **kein** Kassensystem mit
zertifizierter technischer Sicherheitseinrichtung (TSE, § 146a AO)
([Bauplan › Nicht-Ziele](../bauplan.md#nicht-ziele)).

## Periodenabschluss

**Wo:** CLI (`accounti periode …`). Im Browser **geplant**.

Ein **festgeschriebener** Monat nimmt keine Buchung mehr an; Korrekturen laufen dann nur
noch als Storno in einem offenen Monat. Das entspricht der Festschreibung nach GoBD
(Unveränderbarkeit, § 146 Abs. 4 AO) und gehört vor die Abgabe der Voranmeldung bzw. die
Übergabe an den Steuerberater.

1. Monat prüfen ([Kapitel 5](05-pruefen-und-freigeben.md): `accounti pruefen --period 2026-08`).
2. Festschreiben:

   ```bash
   accounti periode schliessen 2026-08
   ```

   Ausgabe aus dem Probelauf (anderer Monat):

   ```text
   2026-01 festgeschrieben von eva — Korrekturen nur noch per Storno in einem offenen Monat
   ```

   Gibt es noch ungebuchte Umsätze im Monat, lehnt accounti ab; `--trotzdem` schließt
   dennoch. `periode schliessen` läuft nie neben einem Buchungslauf derselben Datenbank
   (Laufsperre, sonst Exit 1).

3. Übersicht:

   ```bash
   accounti periode liste
   ```

   zeigt festgeschriebene und wieder geöffnete Monate mit Person, Datum und Grund sowie
   gesperrte Geschäftsjahre.

4. Wieder öffnen — nur mit Grund, protokolliert:

   ```bash
   accounti periode oeffnen 2026-08 --grund "Rechnung nachgereicht"
   ```

   Das Öffnen ist eine eigene Freigabe (Rolle `freigeber`): Wer bucht, hebt keine
   Festschreibung auf (Funktionstrennung, GoBD Rz. 100–102). accounti nennt beim Öffnen
   schon freigegebene oder abgegebene Voranmeldungen des Zeitraums — meist folgt eine
   berichtigte Voranmeldung ([Kapitel 8](08-steuern.md)).

Eine Eingangsrechnung zu einem festgeschriebenen Monat bucht
`opos verbuchen --buchungsdatum` in einen offenen Monat
([Kapitel 6](06-rechnungen-kontakte-opos.md)); Marktplatz-Abrechnungen entsprechend
`marktplatz import --buchungsdatum` ([Kapitel 10](10-integrationen.md#marktplätze)).

## Journal

**Wo:** CLI (`accounti journal …`); im Browser zeigt `/buchungen/<ID>` das Journal einer
Buchung.

Das **Journal** verzeichnet jede Buchung, Änderung, Freigabe, jeden Storno, jede
Festschreibung und jeden Export mit Zeitpunkt, Person und Grund. Die Einträge sind
**hash-verkettet**: Jeder Eintrag enthält einen Prüfwert über seinen Vorgänger, sodass ein
nachträglich verändertes oder entferntes Glied auffällt.

```bash
accounti journal --von 2026-08-01 --bis 2026-08-31
accounti journal --objekt 3fa2c1 --vorgang buchung_storniert
accounti journal zeige 42                  # ein Eintrag mit Vorher/Nachher
accounti buchung zeige 3fa2c1              # Buchung mit Storno-Kette und Journal
```

```
                                            Journal (13 Einträge)
┏━━━━┳━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Nr ┃ Zeitpunkt           ┃ Person ┃ Vorgang             ┃ Objekt           ┃ Grund                         ┃
┡━━━━╇━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 6  │ 17.12.2026 15:55:09 │ erika  │ buchung_freigegeben │ buchung 9747554e │                               │
│ 7  │ 17.12.2026 15:55:17 │ erika  │ buchung_korrigiert  │ buchung 7f32b3aa │ Reverse Charge, Rechnung AWS  │
│    │                     │        │                     │                  │ EMEA                          │
│ 9  │ 17.12.2026 15:55:41 │ erika  │ storno_gebucht      │ buchung 97a07478 │ Porto statt Telefon           │
│ 10 │ 17.12.2026 15:55:42 │ erika  │ buchung_storniert   │ buchung 2e81cce8 │ Porto statt Telefon           │
│ 11 │ 17.12.2026 15:55:42 │ erika  │ buchung_angelegt    │ buchung a1a59316 │ Porto statt Telefon           │
└────┴─────────────────────┴────────┴─────────────────────┴──────────────────┴───────────────────────────────┘
```

(Ausgabe aus einem Probelauf, Auszug. Er lief ohne Benutzerverwaltung, daher steht der Name
ohne den Zusatz „(ungeprüft)“, siehe
[Kapitel 5 › Kennzeichnung „(ungeprüft)“](05-pruefen-und-freigeben.md#kennzeichnung-ungeprüft).)

Häufige Vorgänge: `buchung_angelegt`, `buchung_freigegeben`, `buchung_korrigiert`,
`storno_gebucht`, `buchung_storniert`, `buchung_exportiert`, `beleg_importiert`,
`beleg_freigegeben`, `regel_gelernt`, `regel_deaktiviert`, `regel_uebernommen`,
`periode_geschlossen`, `periode_geoeffnet`, `jahr_abgeschlossen`, `jahr_geoeffnet`,
`zahlungslauf_angelegt`.

### Journal prüfen

```bash
accounti journal pruefen
accounti journal pruefen --kopf 4:5350e6c6
```

Die Prüfung prüft die Verkettung und gleicht den Bestand (Buchungen, Belege, Sperren) mit
dem Journal ab; jeder Befund endet mit Exit 1. Ausgabe aus dem Probelauf:

```text
Journal in Ordnung: 4 Einträge, Kette geschlossen, Bestand stimmt mit dem Journal überein.
Kopf zum Notieren: 4:5350e6c6b0a8193c — beim nächsten Mal mit --kopf prüfen, ob davor etwas verschwunden ist.
```

Den **Kopf** (`NR:HASH`) außerhalb von accounti notieren (Betriebsprotokoll, Ausdruck).
Beim nächsten Mal mit `--kopf` geprüft, fällt auch auf, wenn das Ende der Kette
abgeschnitten wurde. Empfehlung: nach jedem Monatsabschluss und nach jeder
Wiederherstellung einer Sicherung ([Kapitel 12](12-betrieb-und-sicherheit.md)).

### Bestand übernehmen (nur nach einem Upgrade)

```bash
accounti journal uebernehmen
```

Einmal nach dem Update einer Datenbank aus der Zeit vor dem Journal (Baustein 7), **bevor**
accounti selbst wieder schreibt: trägt ältere Buchungen, Belege und Sperren als Bestand ein.
Steht schon ein regulärer Eintrag im Journal, lehnt der Befehl ab. Ablauf:
[Betrieb › Upgrades](../betrieb.md#upgrades).

## Verfahrensdokumentation

**Wo:** CLI.

Die GoBD verlangen eine **Verfahrensdokumentation** (Rz. 151 ff.): Beschreibung, wie
Belege, Buchungen und Aufbewahrung im Unternehmen ablaufen. accounti erzeugt den
technischen Teil aus dem eingerichteten System — Kanäle, Konten, Regeln, Rollen,
Freigabewege, Prüfregeln, Festschreibung, Export.

```bash
accounti verfahrensdoku --ausgabe verfahrensdoku.md --pdf verfahrensdoku.pdf
```

Ausgabe aus dem Probelauf:

```text
Verfahrensdokumentation: …/vd.md (Fassung e11f7aed1f3fca8c, im Journal vermerkt)
Abschnitte ohne Angabe (z.B. Datensicherung) ergänzt der Betrieb.
```

Gliederung: 1 Allgemeine Beschreibung, 2 Anwenderdokumentation (Belegeingang, Bankumsätze,
Kontierung, Freigabe/Korrektur/Storno, Prüfregeln, Festschreibung und Abschluss, Steuer
und Export), 3 Technische Systemdokumentation, 4 Betriebsdokumentation, Änderungshistorie,
Anhang „Änderungen der Einstellungen“. Jede erzeugte Fassung steht mit ihrem Prüfwert und
ihrem Stichtag im Journal; die Änderungshistorie nennt beides. Unter der Software nennt das
Dokument je Abschnitt der Einstellungen die Quelle („mandant: Datenbank v2 vom 21.12.2026
(erika) · buchhaltung: Standard · …“), bei der Freigabe stehen das Vier-Augen-Prinzip für
Zahlungsläufe und für Steuermeldungen (`elster.vier_augen`, ja/nein). Jeder Freitext aus
Konfiguration, Datenbank und Aufruf — Namen und Gründe, Postfach, Webhook und Connector,
Bankkonten, Regeln, KI-Modell, Eskalation, Pfade, Fehlertexte — steht maskiert:
Zeilenumbruch, Steuer- und Bidi-Zeichen als Escape (`\n`, `\x1b`, `\u202e`), sodass kein Wert
eine eigene Zeile oder im PDF eine Überschrift beginnt.

1. Nach jeder Änderung der Einrichtung neu erzeugen.
2. Die Abschnitte ergänzen, die nur der Betrieb kennt (Datensicherung, Zuständigkeiten,
   internes Kontrollsystem, Belegablage auf Papier).
3. Fassungen aufbewahren (10 Jahre, § 147 AO).

### Zum Stichtag

Für eine Außenprüfung zählt, wie das Verfahren **damals** eingerichtet war (GoBD Rz. 151 ff.,
Rz. 154: Änderungen nachvollziehbar). `--stichtag` beschreibt die Einstellungen, wie sie am Ende
dieses Tages galten (Standard: heute):

```bash
accounti verfahrensdoku --stichtag 2026-06-30 --ausgabe vd-2026-06-30.md
```

- Die Einstellungen kommen aus den Versionen der Datenbank bis zum Stichtag; ein Abschnitt
  ohne Version bis dahin steht so, wie ihn die Datei heute hat. Ebenso ein Abschnitt, den die
  Datei heute festlegt (`einstellungen.quelle: datei` bzw. `festgelegt`) — seit wann, hält
  accounti nicht fest. Lag für ihn zum Stichtag eine Version vor, sagt das die Quelle je
  Abschnitt („mandant: heute in der Datei festgelegt — zum Stichtag lag Datenbank-Version 1
  vor (siehe Anhang)“), und der Kopf nennt ihn.
- Der **Anhang „Änderungen der Einstellungen“** listet jede Änderung bis zum Stichtag: Datum,
  Abschnitt mit Version, Feld, alt → neu, Person, Grund, Quelle (`cli`, `antrag`, …) und
  Antrag. Geänderte Standards des Programms (nach einem Update) stehen als „Standard
  (Programmstand)“, der erste festgehaltene Stand der Standards als eine Zeile darunter.
  Geheimnisse stehen nie darin, Zugangsdaten in Adressen und Werte unter Schlüsseln, die nach
  Geheimnis klingen, als `***`; Namen und Gründe mit Steuerzeichen erscheinen maskiert.
- Liegt der Stichtag vor heute, sagt der Kopf des Dokuments, was nach **heutigem** Stand
  beschrieben ist: Benutzer, Rollen, Mengen, Bankkonten, gelernte Regeln, Festschreibungen
  und Journal sowie Abschnitte aus der Datei und die Regeldatei (sie haben keinen eigenen
  Verlauf).
- Einen nachvollziehbaren Ausgangsstand hält `accounti einstellungen uebernehmen --aus-datei
  --grund "Ausgangsstand"` fest — ab dann kennt der Verlauf jeden Wert.

Ausschnitt aus dem Probelauf (Stichtag gestern, die Umfirmierung erst heute):

```text
# Verfahrensdokumentation — Galerie Probe GmbH
> **Stichtag 20.12.2026, erzeugt am 21.12.2026:** Einstellungen zum Stichtag; Benutzer, Rollen und Mengenangaben nach heutigem Stand der Datenbank — …
- **Einstellungen (Quelle je Abschnitt):** mandant: Datei · buchhaltung: Standard · …
```

und zum heutigen Tag im Anhang:

```text
| 21.12.2026 12:34 | mandant v2 | name | "Galerie Probe GmbH" → "Galerie Probe Neu GmbH" | erika | Umfirmierung | cli | — |
| 21.12.2026 12:35 | elster v3 | vier_augen | true → false | anna | Urlaub | antrag | Antrag 1 |
```

Ein Stichtag in der Zukunft endet mit Exit 1 („Stichtag … liegt in der Zukunft — die
Verfahrensdokumentation beschreibt einen Stand, der schon gilt …“), ohne Datei. Den Verlauf
eines Abschnitts zeigt auch `accounti einstellungen verlauf ABSCHNITT`
([Kapitel 2](02-einrichtung.md#verlauf-und-sperren)).

## Jahresabschluss

**Wo:** CLI (`accounti abschluss …`). Summen- und Saldenliste, BWA und Kontenblätter im
Browser sind **geplant** (Baustein 10b, Teil 2).

accounti unterstützt die **Einnahmenüberschussrechnung** (EÜR, § 4 Abs. 3 EStG) vollständig
bis zur Anlage EÜR. Bei **Bilanzierung** liefert es Prüfungen, Summen- und Saldenliste,
Rechnungsabgrenzung und Saldovortrag; Bilanz und GuV nach HGB, Rückstellungen und die
elektronische Übermittlung (E-Bilanz, EÜR an ELSTER) fehlen noch
([Bauplan, Baustein 12](../bauplan.md)).

### Schritte

1. **Eröffnungssalden** (nur im ersten Jahr in accounti, beim abweichenden Wirtschaftsjahr
   jedes Jahr, und im ersten Jahr nach einem Wechsel der Gewinnermittlung) je Bestandskonto:

   ```bash
   accounti abschluss eroeffnung --jahr 2026 --konto 1200 --saldo 5000
   ```

   Soll positiv, Haben negativ. In allen anderen Jahren kommen die Eröffnungswerte aus dem
   Saldovortrag.

2. **Saldo laut Kontoauszug** zum Stichtag je eingerichtetem Bankkonto erfassen — die
   Grundlage der Bank-Abstimmung:

   ```bash
   accounti abschluss saldo --konto DE12… --stichtag 2026-12-31 --saldo 12345,67
   ```

3. **Abschlussbuchungen vorschlagen** — AfA des Jahres (derselbe Lauf wie `anlagen afa`)
   und Abgrenzungsvorschläge:

   ```bash
   accounti abschluss buchen --jahr 2026
   ```

4. **Abgrenzungen entscheiden** (nur bei Bilanzierung, siehe unten) und AfA freigeben:

   ```bash
   accounti abschluss abgrenzungen --jahr 2026
   accounti abschluss bestaetigen 3
   accounti abschluss ablehnen 4
   accounti anlagen freigeben --jahr 2026
   ```

5. **Prüfen** — Fehler blockieren den Saldovortrag:

   ```bash
   accounti abschluss pruefen --jahr 2026
   ```

6. **Auswerten:**

   ```bash
   accounti abschluss susa --jahr 2026 --csv susa-2026.csv
   accounti abschluss euer --jahr 2026 --csv euer-2026.csv
   ```

7. **DATEV-Übergabe** an den Steuerberater ([DATEV-Übergabe](#datev-übergabe)).
8. **Saldovortrag** — trägt die Bestandskonten ins Folgejahr vor und sperrt das Jahr:

   ```bash
   accounti abschluss vortrag --jahr 2026 --von "E. Muster"
   ```

### Abschlussprüfungen

`abschluss pruefen` führt benannte Prüfungen aus, die nie Daten ändern. Ein Befund der
Schwere **Fehler** verhindert den Saldovortrag, eine **Warnung** nicht.

| Prüfung | prüft |
|---------|-------|
| `unfreigegeben` | Buchungen des Wirtschaftsjahres, die noch Vorschläge sind |
| `ungebucht` | Umsätze des Wirtschaftsjahres ohne Buchung |
| `bank` | Bankkonten gegen den erfassten Saldo laut Kontoauszug; jedes bebuchte Bankkonto braucht ein eingerichtetes Bankkonto |
| `kasse` | Kassenkonto gegen den Bestand laut Kassenbuch |
| `anlagen` | AfA bis zum Stichtag gebucht; Anlagekonten = Restbuchwerte laut Verzeichnis |
| `abgrenzungen` | noch nicht entschiedene Abgrenzungsvorschläge |
| `verrechnungskonten` | `abschluss.verrechnungskonten` und Marktplatz-Verrechnungskonten zum Stichtag ausgeglichen (Warnung) |
| `vortragskonten` | Eröffnungsbilanz ausgeglichen (Summe der Saldenvortragskonten = 0) |
| `wechsel_gewinnermittlung` | Warnung vor einem Wechsel EÜR ↔ Bilanz |
| `euer_personenkonten` | EÜR: Personenkonten mit Saldo zum Stichtag — Erlöse bzw. Aufwand stehen schon in der EÜR, obwohl nicht zu- oder abgeflossen (§ 11 EStG; Warnung) |
| `euer_zuordnung` | EÜR: Konten ohne Zeile der Anlage EÜR und Konten mit Hinweis (Warnung) |
| `personenkonten` | Saldo jedes Personenkontos = Summe seiner offenen Posten |
| `protokoll` | Hash-Kette des Abschlussprotokolls (Warnung) |

Beispiel aus einem Probelauf — ein Anlagegut wurde angelegt, die Anschaffung aber nie
gebucht:

```text
FEHLER anlagen: Anlagekonto 0350: Saldo -3.333,33 € ≠ Restbuchwert laut Anlagenverzeichnis 32.666,67 €
Abschluss 2026 (01.01.2026–31.12.2026) gesperrt — Fehler beheben.
```

### Summen- und Saldenliste, EÜR

- `abschluss susa --jahr J [--bis STICHTAG] [--csv DATEI]` — Summen- und Saldenliste
  (**SuSa**: je Konto Eröffnungswert, Soll, Haben, Saldo), nur aus freigegebenen Buchungen,
  mit dem Ergebnis der Erfolgskonten.
- `abschluss euer --jahr J [--csv DATEI]` — Einnahmenüberschussrechnung nach Zeilen und
  Kennzahlen der Anlage EÜR, mit Gewinn, Abgleich zum Ergebnis der SuSa, Entnahmen und
  Einlagen sowie der Fundstelle des Vordrucks. Konten ohne EÜR-Zeile meldet
  `abschluss pruefen`; eigene Zuordnungen über `abschluss.kontenzuordnung`.

Gezählt wird nur, was **freigegeben** ist: Abschlussbuchungen sind immer Vorschläge, bis
jemand sie freigibt.

### Rechnungsabgrenzung

**Rechnungsabgrenzungsposten** (ARAP/PRAP, § 5 Abs. 5 EStG, § 250 HGB) verteilen Ausgaben
und Einnahmen, deren Leistungszeitraum über den Stichtag reicht (z. B. eine
Jahresversicherung vom 01.12.2026 bis 30.11.2027), auf die richtigen Jahre. accounti schlägt
sie **nur bei Bilanzierung** vor (`abschluss.gewinnermittlung: bilanz`) — die EÜR folgt dem
Zufluss-/Abflussprinzip (§ 11 EStG).

- accounti erkennt den Zeitraum an Text wie „01.12.2026 – 30.11.2027“ oder
  „01/2027–12/2027“ in Buchungstext, Belegnummer, Belegpositionen oder Verwendungszweck.
- Steht der Zeitraum nicht im Text, schlägt ihn `abschluss abgrenzen` ausdrücklich vor
  (`--von`/`--bis` sind hier der **Leistungszeitraum**, nicht die Person):

  ```bash
  accounti abschluss abgrenzen 3f2a9c1e --von 2026-11-01 --bis 2027-10-31
  ```

- `abschluss bestaetigen NR` bucht Abgrenzung (Ende des Wirtschaftsjahres) und Auflösung(en)
  (Beginn der Folgejahre) zusammen, damit die Umkehrung nicht vergessen wird.
  `abschluss ablehnen NR` bucht nichts; der Vorschlag kommt nicht wieder.
- `abschluss.rap_verzicht_bis_gwg: true` verzichtet auf Abgrenzungen bis zur GWG-Grenze
  (§ 5 Abs. 5 Satz 2 EStG) — einheitlich für alle.

### Saldovortrag und Wiederöffnen

`abschluss vortrag --jahr J --von NAME` geht nur ohne Fehler-Befund. Er bucht die
Eröffnungswerte des Folgejahres (EB-Werte am ersten Tag, auch in einen festgeschriebenen
Januar) und **sperrt** das Jahr. Probelauf mit Fehler-Befund:

```text
FEHLER anlagen: Anlagekonto 0350: Saldo -3.333,33 € ≠ Restbuchwert laut Anlagenverzeichnis 32.666,67 €
Saldovortrag 2026 nicht möglich — erst die Fehler beheben (accounti abschluss pruefen --jahr 2026)
```

Ein gesperrtes Jahr öffnet nur, wer einen Grund nennt (Rolle `freigeber`); danach erneut
vortragen:

```bash
accounti abschluss oeffnen --jahr 2026 --grund "Nachbuchung Beleg 4711" --von "E. Muster"
```

**Wechsel der Gewinnermittlung** (z. B. `{2026: euer, 2027: bilanz}`): Über den Wechsel trägt
`abschluss vortrag` nicht vor; `abschluss pruefen` warnt vorab. Übergangsbilanz und
Übergangsgewinn (R 4.6 EStR) mit dem Steuerberater erstellen und die Eröffnungssalden des
ersten Jahres mit `abschluss eroeffnung` erfassen
([Betrieb › Mehrere Gesellschaften](../betrieb.md#mehrere-gesellschaften)).

## DATEV-Übergabe

**Wo:** CLI (`accounti export datev`, `accounti datev …`).

**DATEV** ist die Software der meisten Steuerkanzleien. accounti übergibt dorthin im
DATEV-Format (EXTF): Buchungsstapel, Stammdaten der Debitoren und Kreditoren, Belege mit
Beleglink und Kontoauszüge. Berater- und Mandantennummer stehen in `datev.berater_nummer`
und `datev.mandanten_nummer` (oder je Aufruf `--berater`/`--mandant`), die Kontenlänge in
`mandant.sachkonten_laenge` (4–8). Welche Dateien die Kanzlei braucht und wie sie sie
einliest, mit ihr abstimmen.

| Befehl | erzeugt |
|--------|---------|
| `export datev` | Buchungsstapel (`EXTF_Buchungsstapel_…csv`) |
| `datev belege` | Belegpaket (`document.xml` im ZIP) und Buchungsstapel mit Beleglink |
| `datev stammdaten` | Debitoren und Kreditoren (Kategorie 16, Version 5) |
| `datev kontoauszuege` | Kontoauszüge: lückenlos nummeriert, MT940 und Saldenverlauf (CSV) |

### Buchungsstapel

```bash
accounti export datev --period 2026-08 --output ./export
```

- Exportiert werden nur **freigegebene**, noch nicht exportierte Buchungen; sie gelten
  danach als „exportiert“ (Vermerk und Journaleintrag).
- Ohne `--period`: alle noch nicht exportierten Buchungen, solange sie in **einem**
  Wirtschaftsjahr liegen (sonst Abbruch — ein Stapel gehört zu genau einem
  Wirtschaftsjahr).
- `--erneut` exportiert schon exportierte Buchungen noch einmal, `--alle` auch ungeprüfte
  (Vorschläge; sie gelten danach als übergeben).
- Ein weiterer Export desselben Zeitraums schreibt eine neue Datei (`…_2.csv`), nie unter
  dem Namen eines früheren Stapels.

Probelauf, zweimal hintereinander:

```text
Export: …/export/EXTF_Buchungsstapel_20261201_20261231.csv (1 Buchungen)
1 als exportiert vermerkt
```

```text
Keine Buchungen zu exportieren (2026-12) — 1 schon exportiert (erneut: --erneut).
```

### Belege mit Beleglink

```bash
accounti datev belege --period 2026-08 --ausgabe ./export/belege-08.zip
```

Schreibt das Belegpaket (für DATEV Belegtransfer — **nicht entpacken**) und einen
Buchungsstapel mit Beleglink. Beide zusammen importieren. `--archiv` nennt das
Belegarchiv, `--alle` nimmt ungeprüfte Buchungen mit.

### Stammdaten

```bash
accounti datev stammdaten --ausgabe ./export
accounti datev stammdaten --period 2026-08   # nur Personenkonten mit Buchungen im Monat
```

### Kontoauszüge

```bash
accounti datev kontoauszuege --period 2026-08 --anfangssaldo 1.234,56   # erstes Mal
accounti datev kontoauszuege --period 2026-09 --kontrollsaldo 2.345,67
accounti datev kontoauszuege --period 2026-09 --konto 1210              # z. B. PayPal
```

Fehlende Auszüge bis zum Monat werden erzeugt und **festgeschrieben**. Beim ersten Auszug
eines Kontos `--anfangssaldo` (Saldo laut Bank zu Monatsbeginn) und bei Bedarf `--ab`
(erster Monat) angeben. Weicht der Saldo von `--kontrollsaldo` (laut Bank zum Monatsende)
ab, entsteht kein Auszug. Ohne `--konto` gilt `buchhaltung.bank_konto`;
`--kontobezeichnung` füllt das MT940-Feld `:25:`, wenn kein Bankkonto eingerichtet ist.

## Rechte und Einmalcode

Ohne eingerichtete Benutzer prüft accounti keine Rollen; `--von` nennt dann die Person. Mit
Benutzern verlangen diese Befehle Rolle **und** den Einmalcode der handelnden Person
(`ACCOUNTI_BENUTZER` bzw. Anmeldename; Einzelheiten in
[Kapitel 2](02-einrichtung.md#benutzer-rollen-und-zweiter-faktor) und
[Betrieb](../betrieb.md#benutzer-rollen-anmeldung)):

| Recht (Rollen) | Befehle in diesem Kapitel |
|----------------|---------------------------|
| buchen (`buchhalter`) | `anlagen anlegen\|aendern\|afa\|abgang`, `kasse anfangsbestand\|buchen\|storno`, `abschluss eroeffnung\|saldo\|buchen\|abgrenzen` |
| Buchungen freigeben (`buchhalter`, `freigeber`) | `anlagen freigeben`, `abschluss bestaetigen\|ablehnen\|vortrag`, `periode schliessen`, `export datev`, `datev belege\|kontoauszuege` |
| Steuermeldungen freigeben (`freigeber`) | `periode oeffnen`, `abschluss oeffnen` |
| verwalten (`verwalter`) | `journal uebernehmen` |

Nur lesen bzw. nicht an eine Rolle gebunden: `anlagen tabelle|liste|plan|spiegel|vorschlaege`,
`kasse liste|bestand`, `periode liste`, `journal`, `journal zeige|pruefen`,
`abschluss pruefen|susa|euer|abgrenzungen`, `datev stammdaten`, `verfahrensdoku`.

## Grenzen

- Bilanz und GuV nach HGB, Rückstellungen und die elektronische Übermittlung von E-Bilanz
  und Anlage EÜR fehlen; die EÜR geht als Zahlenwerk an den Steuerberater bzw. von Hand
  ins ELSTER-Portal.
- Beim abweichenden Wirtschaftsjahr gibt es keinen Saldovortrag und keine Jahressperre;
  Eröffnungssalden kommen über `abschluss eroeffnung`.
- Kein Saldovortrag über einen Wechsel der Gewinnermittlung; die Übergangsrechnung ist
  Sache des Steuerberaters.
- Der DATEV-Export kennt keine Generalumkehr; Korrekturen gehen als Storno-Buchungen in den
  nächsten Stapel.
- Stammdaten werden nicht historisiert: Der Stand eines Kontakts zu einem früheren Datum
  lässt sich nicht abrufen.
- Das Kassenbuch ist kein Kassensystem mit TSE.
- Anlagen, Periodenabschluss, SuSa, Kontenblätter und EÜR im Browser sind geplant, auf
  `main` nur in der CLI.
- Die Verfahrensdokumentation zum Stichtag kennt den früheren Stand nur für Einstellungen in
  der Datenbank; Benutzer, Rollen, die Datei und die Regeldatei beschreibt sie nach heutigem
  Stand (der Kopf des Dokuments sagt es) — auch einen Abschnitt, den die Datei heute
  festlegt, wenn zum Stichtag eine Version vorlag (gekennzeichnet).
- In der Markdown-Fassung der Verfahrensdokumentation bleiben Markdown- und HTML-Zeichen aus
  Freitexten stehen (nur Zeilenumbruch, Steuer- und Bidi-Zeichen werden maskiert); ob ein
  Betrachter daraus Links oder HTML macht, hängt vom Werkzeug ab. Das PDF setzt sie als Text.

## Häufige Fehler

| Meldung | Ursache und Abhilfe |
|---------|--------------------|
| `FEHLER anlagen: Anlagekonto … Saldo … ≠ Restbuchwert laut Anlagenverzeichnis …` | Zugang nicht gebucht oder AfA nicht freigegeben. Zugangsbuchung erfassen bzw. mit `anlagen anlegen --buchung` verknüpfen, `anlagen afa` und `anlagen freigeben` laufen lassen. |
| `Saldovortrag … nicht möglich — erst die Fehler beheben` | `abschluss pruefen --jahr J` zeigt die Fehler; erst beheben, dann erneut vortragen. |
| `Keine Buchungen zu exportieren (…) — … schon exportiert (erneut: --erneut)` | Der Monat ist schon übergeben. Für einen Ersatzstapel `--erneut`; ungeprüfte Buchungen erst freigeben. |
| `export datev` ohne `--period` bricht ab | Die offenen Buchungen reichen über zwei Wirtschaftsjahre: je Monat mit `--period` exportieren. |
| `export datev`, `datev belege`, `datev stammdaten` brechen wegen der Kontenlänge ab | `mandant.sachkonten_laenge` ist keine ganze Zahl von 4 bis 8 ([Betrieb › Upgrades](../betrieb.md#upgrades)). |
| Buchung abgelehnt, Monat festgeschrieben | Im offenen Monat per Storno korrigieren oder den Monat mit `periode oeffnen … --grund` öffnen (Rolle `freigeber`). |
| `periode schliessen` lehnt wegen ungebuchter Umsätze ab | Umsätze erst kontieren und freigeben; nur bewusst mit `--trotzdem`. |
| `periode schliessen` endet mit Exit 1, ein Lauf läuft | Laufsperre: Ein `bank lauf` oder `classify` bucht gerade in derselben Datenbank — warten und wiederholen. |
| `journal pruefen` meldet „ohne Eintrag“ nach einem Update | `journal uebernehmen` fehlt ([Betrieb › Upgrades](../betrieb.md#upgrades)). |
| `Stichtag … liegt in der Zukunft — …` | `verfahrensdoku --stichtag` höchstens heute. |
| `--stichtag: '…' ist kein Datum (JJJJ-MM-TT oder TT.MM.JJJJ)` | Datum als `2026-06-30` oder `30.06.2026`. |
| `kasse buchen` abgelehnt | Der Bestand würde negativ: fehlende Einnahme oder Einlage zuerst erfassen. |
| `abschluss pruefen` meldet Bank, Kasse und Anlagen beim abweichenden Wirtschaftsjahr | Eröffnungssalden des Jahres fehlen: `abschluss eroeffnung --jahr <Jahr>` je Bestandskonto. |
