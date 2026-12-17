# 4 Bank und Kontierung

Dieses Kapitel beschreibt, wie Bankumsätze nach accounti kommen (Datei-Import, eingerichtete
Konten mit Datei-Provider oder FinTS, Kreditkarten), wie sie mit Belegen zusammengeführt
werden und wie accounti sie **kontiert**, also Soll-Konto, Haben-Konto und Steuerschlüssel
wählt: aus dem Beleg, über Regeln oder mit Hilfe eines Sprachmodells (KI). Am Ende steht die
**Lernschleife**: Aus Korrekturen werden Regeln, die künftige Umsätze selbst buchen.

**Wo:** Alles in der **CLI**. Im **Browser** stehen die Ergebnisse — Vorschläge zur Prüfung,
gelernte Regeln — unter „Prüfen“ (`/pruefen`, `/pruefen/regeln`;
[Kapitel 5](05-pruefen-und-freigeben.md)). Bankkonten, Kreditkarten und Kontierungsregeln im
Browser verwalten ist **geplant** (Baustein 10c, Paket P5); die Dialoge mit der Bank
(FinTS-Einrichtung, TAN) bleiben auch dann in der CLI.

Weiterführend: [README › Bankanbindung](../../README.md#fints-und-kreditkarten),
[Plan Bank → Kontierung](../plans/2026-06-02-mvp-bank-auto-kontierung.md),
[Belegabgleich](../plans/2026-10-23-bankanbindung-paket-1-belegabgleich.md),
[Provider](../plans/2026-10-24-bankanbindung-paket-2-provider.md),
[FinTS und Kreditkarte](../plans/2026-10-25-bankanbindung-paket-3-fints-kreditkarte.md),
[Oberfläche 10b (Lernschleife)](../plans/2026-10-27-web-oberflaeche.md).

## Überblick: die Bankkette

```
Umsätze holen      import bank DATEI   |  bank abrufen (eingerichtete Konten)
  → Kreditkarten   Sammelbelastung gegen Abrechnung (kreditkarte abgleich)
  → Marktplätze    Auszahlungen gegen Abrechnungen (Kapitel 10)
  → offene Posten  Zahlung ↔ Rechnung (opos zuordnen, Kapitel 6)
  → Belegabgleich  Zahlung ↔ Quittung/sonstiger Beleg (bank abgleich)
  → Kontierung     aus dem Beleg, sonst Regeln, sonst KI (classify)
  → Prüfschlange   unsichere Vorschläge (review, Kapitel 5)
```

`accounti bank lauf` führt die ganze Kette in dieser Reihenfolge aus; die Einzelbefehle
stehen für Handarbeit und Fehlersuche zur Verfügung. Jeder Schritt nimmt nur Offenes —
zweimal laufen lassen bucht nichts doppelt.

**Laufsperre:** Je Datenbank läuft höchstens ein Schritt der Bankkette zugleich
(`bank lauf`, `bank abrufen`, `fints freigeben`, `kreditkarte abgleich`, `opos zuordnen`,
`bank abgleich`, `classify`), über CLI, Docker-Dienst `lauf` und REST-API hinweg. Ein zweiter
Aufruf wartet nicht, sondern endet mit Meldung und Exit-Code 1
([Betrieb › REST-API](../betrieb.md#rest-api)).

## Bankumsätze per Datei importieren

**Wo:** CLI. Der einfachste Weg: Kontoauszug im Online-Banking als CSV, MT940 oder CAMT
herunterladen und einlesen.

1. Verfügbare Formate ansehen:

   ```bash
   accounti import banken
   ```

   ```
   Verfügbare Bankformate:
     • camt
     • commerzbank
     • dkb
     • ing
     • mt940
     • sparkasse
     • volksbank
     • auto (automatische Erkennung)
   ```

2. Datei importieren — das Format erkennt accounti an Spaltenüberschriften bzw. Inhalt:

   ```bash
   accounti import bank auszug-april.csv
   accounti import bank auszug-april.csv --format sparkasse
   accounti import bank camt053.xml --konto DE12345678901234567890
   ```

3. Doppelte Umsätze überspringt accounti. Beispiel, dieselbe Datei zweimal:

   ```
   8 Transaktionen importiert.
   0 Transaktionen importiert, 8 Dubletten übersprungen.
   ```

| Option | Standard | Bedeutung |
|--------|----------|-----------|
| `--format` | `auto` | Bankformat aus `import banken`; `auto` erkennt CSV-Profile an den Spalten, MT940 und CAMT am Inhalt |
| `--konto` | — | eingerichtetes Bankkonto (IBAN, [unten](#bankkonten-einrichten)): Umsätze bekommen dessen Sachkonto; bei MT940/CAMT nur Auszüge dieses Kontos, ein Saldo, der nicht aufgeht, ist ein Fehler |
| `--db` | `sqlite:///accounti.db` | Datenbank |

**Formate:** Die CSV-Profile `commerzbank`, `dkb`, `ing`, `sparkasse` und `volksbank` sind
eingebaut. **MT940** (SWIFT-Format) und **CAMT** (ISO 20022, camt.052/053/054) bringen Konto,
Salden und eine Referenz der Bank mit — sie sind die genaueren Formate, wenn die Bank sie
anbietet. Eine andere Bank-CSV lässt sich als eigenes Profil in `config/banken.yaml`
beschreiben (Liste von Profilen mit `name`, `delimiter`, `encoding`, `datum_spalte`,
`datum_format`, `verwendungszweck_spalte`, `gegenkonto_spalte`, `gegenkonto_iban_spalte`,
`waehrung_spalte`, `betrag_modus` `signed`/`soll_haben`, `betrag_spalte`, `soll_spalte`,
`haben_spalte`, `dezimal`, `erkennungs_spalten`); `import banken` zeigt es dann mit an.

**Dubletten bei Bankumsätzen:** Der Schlüssel besteht aus Konto, Datum, Betrag,
Verwendungszweck und Gegenpartei, dazu der laufenden Nummer gleicher Umsätze im selben
Auszug — zwei echte Parkgebühren über 5 € am selben Tag bleiben zwei, derselbe Umsatz aus
Tages- und Monatsauszug bleibt einer. Liefert die Bank eine Referenz (CAMT, MT940), ist sie
der Unterscheider.

## Bankkonten einrichten

Ein **eingerichtetes Bankkonto** hat eine IBAN, eine Bezeichnung, ein eigenes Sachkonto im
Kontenrahmen und einen **Provider** — den Weg, auf dem accounti seine Umsätze holt:

| Provider | Einrichten mit | Quelle |
|----------|----------------|--------|
| `datei` | `bank verbinde` | Ordner mit Kontoauszugsdateien (CSV, MT940, CAMT) |
| `fints` | `fints einrichten` | direkt bei der Bank (FinTS 3.0, PIN/TAN) |
| `abrechnung` | `kreditkarte einrichten` | PDF-Kreditkartenabrechnung aus den Belegen |

Zugangsdaten (PIN, Kennung, Tokens) liegen verschlüsselt im **Tresor** (AES-GCM). Den
Schlüssel erzeugt `accounti bank schluessel`; er gehört in die Umgebungsvariable
`ACCOUNTI_SCHLUESSEL` und in den Passwortmanager — ohne ihn sind gespeicherte Zugänge nicht
mehr lesbar ([Kapitel 2](02-einrichtung.md#benutzer-rollen-und-zweiter-faktor)).

### Datei-Provider (ohne Bankverbindung)

1. Konto einrichten; `--feld` setzt Einstellungen des Providers (`ordner`, für CSV `format`):

   ```bash
   accounti bank verbinde --iban DE12345678901234567890 --bezeichnung "Giro Sparkasse" \
     --sachkonto 1200 --feld ordner=/daten/auszuege/giro --feld format=sparkasse
   ```

   ```
   Eingerichtet: Giro Sparkasse DE12345678901234567890 (datei, Sachkonto 1200)
   Nächster Schritt: accounti bank abrufen
   ```

2. Kontoauszüge in den Ordner legen (Download aus dem Online-Banking).
3. Abrufen — jeder Abruf liest alle Dateien des Ordners; was schon da ist, fängt der
   Dublettenschutz ab:

   ```bash
   accounti bank abrufen
   ```

   ```
   Giro Sparkasse DE12345678901234567890 — 8 neu, 0 schon vorhanden
   ```

4. Stand ansehen:

   ```bash
   accounti bank konten
   ```

   Die Spalte „Zustand“ zeigt `bereit`, `freigabe_noetig` (die Bank verlangt eine TAN),
   `zugang_abgelehnt` (PIN falsch oder gesperrt — wird nicht wiederholt) oder `fehler`.

Das Sachkonto (`--sachkonto`, Standard `1200`) ist ein Finanzkonto des Kontenrahmens:
SKR03 `1200` ff., SKR04 `1800` ff. — bei SKR04 also ausdrücklich angeben. Ein zweites Girokonto bekommt ein eigenes Sachkonto
(SKR03 z. B. `1210`). Den Kontenrahmen mit dem Steuerberater abstimmen.

### FinTS (Abruf direkt bei der Bank)

**FinTS** ist das Online-Banking-Protokoll der deutschen Kreditwirtschaft. Mit ihm holt
accounti Umsätze direkt bei der Bank, ohne Drittanbieter. Voraussetzungen:

- Zusatzpaket `accounti[fints]` (im Docker-Abbild nicht enthalten).
- Eine **Produkt-ID**, die jede Installation selbst bei der Deutschen Kreditwirtschaft
  registriert (Dauer erfahrungsgemäß 10–15 Werktage, Adresse im
  [README](../../README.md#fints-und-kreditkarten)). Sie steht in
  `ACCOUNTI_FINTS_PRODUKT_ID`, in `bank.fints.produkt_id` oder am Konto (`--produkt-id`) —
  nie im Repository.
- Bankleitzahl, FinTS-Adresse der Bank (PIN/TAN, https), Online-Banking-Kennung und PIN.

Ablauf:

1. Zugang einrichten — fragt Kennung, PIN und TAN-Verfahren ab und holt die erste Freigabe:

   ```bash
   accounti fints einrichten --iban DE12… --bezeichnung "Giro Sparkasse" \
     --blz 12345678 --server https://fints.example-bank.de/fints30
   ```

   Weitere Optionen: `--sachkonto` (Standard `1200`), `--kunden-id`, `--produkt-id`,
   `--format auto|camt|mt940` (Standard `auto`, CAMT bevorzugt).

2. Danach ruft `bank abrufen` bzw. der geplante `bank lauf` **ohne Rückfrage** ab. Die
   Ausnahme von der starken Kundenauthentifizierung (bis zu 180 Tage) bindet die Bank an
   die gespeicherte, verschlüsselte Sitzung; der erste Abruf ohne Stand reicht
   `bank.fints.erster_abruf_tage` (Standard 90) zurück.
3. Verlangt die Bank eine neue Freigabe, steht das Konto auf `freigabe_noetig`; der Cron
   lässt es liegen. Freigeben (TAN eingeben oder in der App bestätigen) und abrufen:

   ```bash
   accounti fints freigeben
   ```

4. Lehnt die Bank die Anmeldung ab (`zugang_abgelehnt`), mit neuer PIN erneuern:

   ```bash
   accounti fints zugang --konto DE12…
   ```

5. Das Format der Umsätze bleibt nach dem ersten Abruf fest; wechseln nur ausdrücklich
   (`accounti fints format camt --konto DE12…`), weil MT940 und CAMT für denselben Umsatz
   verschiedene Dublettenschlüssel ergeben.

Einstellungen in `bank.fints`: `produkt_id`, `produkt_version` (höchstens 5 Zeichen),
`erster_abruf_tage`, `freigabe_wartezeit_sekunden` (Standard 300), `freigabe_intervall_sekunden`
(3), `zeitlimit_sekunden` (120 je Anfrage).

### Kreditkarten

Eine Kreditkarte ist in accounti ein **eigenes Konto mit eigenem Sachkonto**
(z. B. SKR03 `1730`, SKR04 `3610` „Kreditkartenabrechnung“ — mit dem Steuerberater
abstimmen). Ihre Einzelumsätze werden einzeln kontiert; die monatliche **Sammelbelastung**
auf dem Girokonto muss centgenau der Summe der Abrechnung entsprechen.

1. Karte einrichten:

   ```bash
   accounti kreditkarte einrichten --girokonto DE12345678901234567890 \
     --kennung VISA1234 --bezeichnung "Visa Firmenkarte" --sachkonto 1730 --endziffern 1234
   ```

   ```
   Eingerichtet: Visa Firmenkarte VISA1234 (abrechnung, Sachkonto 1730) — Sammelbelastung von
   DE12345678901234567890, Endziffern 1234
   Sammelbelastung direkt an 1730
   Nächster Schritt: accounti belege import <abrechnung.pdf>, dann accounti kreditkarte uebernehmen <BELEG>
   ```

   | Option | Bedeutung |
   |--------|-----------|
   | `--girokonto` | IBAN des Kontos mit der Sammelbelastung (Pflicht) |
   | `--kennung` | Name des Kartenkontos, z. B. `VISA1234` — **keine** Kartennummer |
   | `--sachkonto` | eigenes Sachkonto der Karte |
   | `--provider` | `abrechnung` (PDF über die Belege, Standard) oder `datei` |
   | `--feld` | Einstellung des Providers, z. B. `ordner=./karte` |
   | `--endziffern`, `--muster` | woran die Sammelbelastung im Girokonto erkannt wird |
   | `--abrechnungstag` | Stichtag der Monatsabrechnung (Karten mit Abruf, 1–31) |
   | `--konto` | vorhandenes Bankkonto als Karte nutzen |

2. **PDF-Abrechnung:** als Beleg einliefern ([Kapitel 3](03-belege.md)) und übernehmen —
   accounti zerlegt sie in Einzelumsätze:

   ```bash
   accounti belege import abrechnung-maerz.pdf
   accounti kreditkarte uebernehmen 77be33f6
   ```

   ```
   Übernommen: 12 Umsätze (12 neu, 0 schon vorhanden), Summe -698,65 € zum 31.03.2026
   ```

   **Karte mit Abruf** (`--provider datei`): Umsätze kommen über `bank abrufen`; die
   Abrechnung bildet `accounti kreditkarte abrechnen --karte VISA1234 --stichtag 31.03.2026`.

3. Sammelbelastung abgleichen (macht auch `bank lauf`):

   ```bash
   accounti kreditkarte abgleich
   accounti kreditkarte liste
   ```

4. Falsche Zuordnung lösen: `accounti kreditkarte loesen ABRECHNUNG`; bei „mehrdeutig“ einen
   Kandidaten abtrennen mit `--belastung UMSATZ`.

So bucht accounti: Weicht die Sammelbelastung von der Summe ab, ist das ein **Befund** — die
volle Belastung geht zur Prüfung, nie ein Rundungsposten über die Differenz. PDF-Karten:
„Kreditkarte an Bank“. Karten mit Abruf: beide Seiten über Geldtransit (SKR03 `1360`, SKR04
`1460`, Schlüssel `bank.kreditkarte.geldtransit_konto`). Weitere Schlüssel:
`belastung_fenster_tage` (30), `belastung_muster`, `belastung_ausnahme`, `ausgleich_muster`.

## Belegabgleich

Zu jedem Bankumsatz gehört ein Beleg. **Rechnungen** laufen über offene Posten
(`opos zuordnen`, [Kapitel 6](06-rechnungen-kontakte-opos.md)); **Quittungen und sonstige
Belege**, die direkt gegen die Bank gebucht werden, ordnet `bank abgleich` zu — **vor**
`classify`, denn mit Beleg bucht accounti aus dem Beleg statt aus dem Verwendungszweck.

**Wo:** CLI.

Drei Stufen, streng vor großzügig — ein falscher Abgleich begründet eine falsche Vorsteuer:

| Stufe | Merkmal | Ergebnis |
|-------|---------|----------|
| Referenz | Belegnummer im Verwendungszweck, Betrag exakt | automatisch, wenn auf beiden Seiten einzig |
| exakt | Betrag exakt, 0–7 Tage nach dem Beleg, Gegenpartei passt | automatisch, wenn auf beiden Seiten einzig |
| unscharf | Betrag ohne Namenstreffer, Rundung, Trinkgeld | nur Vorschlag |

1. Abgleichen (optional nur ein Monat mit `--period JJJJ-MM`):

   ```bash
   accounti bank abgleich
   ```

   ```
   ✓ 13.03.2026 -75,83 € Tankstelle Nord GmbH & Co. KG · TANKSTELLE NORD KIEL 12.03. ↔ Tankstelle Nord GmbH & Co. KG 4711
   (12.03.2026, 75,83 €) (exakt)
   1 abgeglichen, 0 Vorschläge, 3 ohne passenden Beleg.
   Nächster Schritt: accounti classify (kontiert aus dem Beleg)
   ```

2. Vorschläge ansehen und entscheiden (mit Benutzern: Recht **buchen** und Einmalcode):

   ```bash
   accounti bank vorschlaege
   accounti bank bestaetigen VORSCHLAG
   accounti bank ablehnen VORSCHLAG # das Paar wird nicht wieder vorgeschlagen
   ```

3. Was noch fehlt:

   ```bash
   accounti bank offen
   ```

   ```
   Umsätze ohne Beleg (8)
     7c0c4fac 05.04.2026 780,25 € eBay Sarl · EBAY MANAGED PAYMENTS AUSZAHLUNG offen
     6b089a75 08.04.2026 -156,78 € Staples Deutschland GmbH · BUROMATERIAL RECHNUNG 2026-0088 offen
     …
   Belege ohne Umsatz (1)
     Tankstelle Nord GmbH & Co. KG 4711 (12.03.2026, 75,83 €)
   Rechnungen ohne Zahlung stehen in 'accounti opos liste'.
   ```

   Fehlende Belege fordert `accounti nachfordern` an
   ([Kapitel 3](03-belege.md#belegnachforderung)).

## Kontierung (`classify`)

**Kontieren** heißt: für einen Bankumsatz Soll-Konto, Haben-Konto und Steuerschlüssel
festlegen. `classify` kontiert alle **offenen** Umsätze — schon gebuchte, offenen Posten
zugeordnete, mit offenem Abgleich-Vorschlag und von einer Marktplatz-Abrechnung erwartete
Umsätze bleiben unberührt.

```bash
accounti classify            # mit KI-Stufe, wenn eingerichtet
accounti classify --no-llm   # nur Beleg und Regeln
```

Beispielausgabe:

```
5 kontiert (davon 0 mit Beleg), 3 offen.
3 Marktplatz-Umsatz/-Umsätze (amazon, ebay, paypal) offen gelassen: Erlöse und Gebühren stehen in
der Abrechnung — accounti marktplatz import <marktplatz> <datei>, dann gleicht accounti die
Auszahlung ab (Bank an Verrechnungskonto). Ohne Marktplatz-Import:
integrationen.marktplaetze.<name>.bank_stichworte: []
```

### Woher ein Vorschlag kommt

In dieser Reihenfolge — die erste Quelle, die etwas liefert, gewinnt:

1. **Beleg:** Ist dem Umsatz ein Beleg zugeordnet, bucht accounti je Steuersatz genau, wie es
   auf dem Beleg steht. Das Sachkonto kommt vom Kontakt (Lieferant), sonst aus den Regeln
   (auf Beleg- und Umsatzdaten), sonst `buchhaltung.standard_aufwand` (zur Prüfung).
   Weicht der gezahlte Betrag ab (Trinkgeld, Rundung), wird die Differenz eine eigene
   Buchung ohne Steuer zur Prüfung.
2. **Gelernte Regeln** (Datenbank, neueste zuerst; aus der Regeldatei übernommene dahinter).
3. **Regeldatei** der Gesellschaft (`config/regeln.yaml`), erste passende Regel.
4. **Standardregeln** des Kontenrahmens (eingebaut).
5. **KI** (nur mit `--llm` bzw. bei `classify` standardmäßig).
6. **Gegenrichtung:** Passt das Muster einer Regel, aber nicht die Zahlungsrichtung
   (z. B. eine Erstattung auf eine Ausgaberegel), schlägt accounti die Gegenbuchung vor —
   immer zur Prüfung.

Passt nichts, bleibt der Umsatz offen („offen“ in der Ausgabe).

### Automatisch buchen oder zur Prüfung

Jeder Vorschlag hat eine **Sicherheit** (Confidence, 0–1) und eine **Begründung** (z. B.
„Regel 'miete' greift auf Feld 'beide'“). accounti bucht **automatisch** (Status `auto`),
wenn die Sicherheit mindestens `llm.auto_buchen_schwelle` (Standard 0,95) beträgt und nichts
dagegen spricht; sonst legt es den Vorschlag **zur Prüfung** vor (Status `pruefung`,
[Kapitel 5](05-pruefen-und-freigeben.md)). Immer zur Prüfung gehen:

- Treffer von Regeln mit `pruefen: true` (z. B. Miete, § 13b-Leistungen) und gelernte Regeln
  bei `buchhaltung.gelernte_regeln: pruefen`;
- Vorschläge, deren Bankkonto auf der falschen Seite steht (siehe
  [Zahlungsrichtung](#zahlungsrichtung)), oder ohne Bankkonto auf einer Seite;
- Gegenbuchungen und Belegbuchungen mit Abweichung.

Nie automatisch entsteht eine Buchung mit **demselben Konto im Soll und im Haben** (etwa eine
Regel „1210 an 1200“ auf einem Umsatz des Kontos 1210): Der Umsatz bleibt offen, die Ausgabe
nennt ihn — sonst fiele die Bewegung aus den Büchern (§ 239 Abs. 2 HGB, § 146 Abs. 1 AO).

Auch eine automatische Buchung ist ein **Vorschlag ohne menschliche Prüfung**. Sie zählt in
accounti als freigegeben (eine Korrektur ist dann ein Storno), lässt sich aber mit
`accounti bestaetige` ausdrücklich als geprüft bestätigen
([Kapitel 5](05-pruefen-und-freigeben.md#freigeben)).

### Zahlungsrichtung

Jeder Umsatz hat eine Richtung: **Ausgabe** (Betrag negativ, Geld geht ab) oder **Einnahme**
(Betrag positiv). Für jede Quelle gilt eine Schranke: Das Bankkonto muss auf der Seite stehen,
die das Vorzeichen verlangt — bei Einnahmen im **Soll**, bei Ausgaben im **Haben**:

| Umsatz | Konvention |
|--------|-----------|
| Ausgabe | Soll = Aufwandskonto, Haben = Bank (z. B. `4920 an 1200`) |
| Einnahme | Soll = Bank, Haben = Erlöskonto (z. B. `1200 an 8400`) |

Steht die Bank auf der falschen Seite, tauscht accounti Soll und Haben (Gegenbuchung) und legt
den Vorschlag zur Prüfung vor: Eine Erstattung mindert dann Aufwand und Vorsteuer, statt sie
zu verdoppeln (§ 17 Abs. 1 Satz 2 UStG). Als Bankseite zählen das Bankkonto der Buchhaltung
(`buchhaltung.bank_konto`) und das Sachkonto des Umsatzes (zweites Girokonto, Kreditkarte,
PayPal, Kasse).

Regeln können auf eine Richtung beschränkt werden (`richtung: ausgabe` bzw. `einnahme`);
gelernte Regeln gelten immer nur in der Richtung des Umsatzes, aus dem sie entstanden.

### KI-Kontierung (LLM)

Ein **Sprachmodell** (Large Language Model, LLM) schlägt eine Kontierung vor, wenn keine Regel
greift. Eingerichtet wird es im Abschnitt `llm` ([Kapitel 2](02-einrichtung.md#ki-kontierung-llm)):

| Schlüssel | Standard | Wirkung |
|-----------|----------|---------|
| `provider` | `anthropic` | `anthropic`, `openai` oder `ollama` (lokal) |
| `model` | `claude-sonnet-4-20250514` | Modell des Anbieters |
| `api_key` | — | als `${VARIABLE}` oder als Geheimnis `llm.api_key` (`accounti einstellungen geheimnis setzen llm.api_key`, [Kapitel 2](02-einrichtung.md#geheimnisse-in-der-datenbank)); fehlt beides, liest die Bibliothek den Schlüssel selbst aus der Umgebung |
| `auto_buchen_schwelle` | 0,95 | ab dieser Sicherheit automatisch buchen — gilt für **alle** Quellen (Regeln, Beleg, KI, `opos verbuchen`) |
| `pruefung_schwelle` | 0,70 | wird geprüft (höchstens `auto_buchen_schwelle`), **wirkt aber noch nicht** auf die Kontierung |

- `classify` nutzt die KI standardmäßig (`--llm`), `bank lauf` nur mit `--llm`; der geplante
  Lauf (`betrieb lauf`, REST `POST /api/v1/laeufe/bank`) läuft **ohne** KI.
- An den Anbieter gehen **Betrag, Verwendungszweck und Name der Gegenpartei**; IBANs und
  Ziffernfolgen ab sechs Stellen werden vorher ersetzt. Wer keine Umsatzdaten nach außen
  geben will, nutzt `ollama` (lokales Modell) oder `--no-llm`.
- Liefert die KI eine Sicherheit ab `auto_buchen_schwelle`, bucht accounti auch ihren
  Vorschlag automatisch. Wer KI-Vorschläge immer sehen will, setzt die Schwelle hoch
  (z. B. 1,0) — das gilt dann aber auch für Regeln mit geringerer `confidence`.
- Die Vorgabe an das Modell nennt SKR03. Bei SKR04 fängt die Bankseiten-Schranke falsche
  Bankkonten ab (Vorschlag zur Prüfung); die Sachkonten sind trotzdem genau zu prüfen.

## Regeln

Regeln ordnen einem Umsatz anhand eines Musters im Text Konten und Steuerschlüssel zu. Es gibt
drei Quellen mit festem **Vorrang**:

| Vorrang | Quelle | Wo | Pflege |
|---------|--------|----|--------|
| 1 | **gelernte Regeln** | Datenbank der Gesellschaft | `korrigiere --lernen`, `lerne`, Browser „Regel daraus machen“; abschalten mit `regeln deaktivieren` |
| 2 | **Regeldatei** | `config/regeln.yaml` (mit Registry: `regeln:` der Gesellschaft, sonst `regeln.yaml` neben ihrer Konfiguration) | Betreiber, Texteditor |
| 3 | **Standardregeln** | eingebaut, je Kontenrahmen | — |

Innerhalb der Regeldatei gilt: **Die erste passende Regel gewinnt.** Gelernte Regeln stehen
vor der Datei, damit eine Korrektur auch dann wirkt, wenn eine Regel der Datei vorher falsch
getroffen hat.

### Regeldatei

**Wo:** Datei. accounti schreibt die Datei nicht; sie wird vor jedem Lauf geprüft, ein Fehler
hält `classify` und `bank lauf` mit Meldung (Datei und Regelname) an.

```yaml
- name: telekommunikation
  muster: '(telekom|t-mobile|vodafone|\bo2\b|telefonica|telefónica|congstar|sipgate|easybell|drillisch|freenet)'
  feld: beide
  richtung: ausgabe
  soll_konto: '4920'
  haben_konto: '1200'
  steuer_schluessel: 9
  buchungstext: 'Telefon/Internet'
```

| Feld | Pflicht | Werte |
|------|---------|-------|
| `name` | ja | eindeutiger Name |
| `muster` | ja | regulärer Ausdruck, Groß-/Kleinschreibung egal, nicht leer |
| `soll_konto`, `haben_konto` | ja | 4 bis 9 Ziffern **in Anführungszeichen** (`'0420'` — ohne liest YAML eine führende Null als Oktalzahl) |
| `feld` | nein | `verwendungszweck`, `gegenkonto_name`, `gegenkonto_iban` oder `beide` (Verwendungszweck und Name) |
| `richtung` | nein | `ausgabe`, `einnahme` oder `beide` |
| `steuer_schluessel` | nein | `3` USt 19 %, `2` USt 7 %, `9` Vorsteuer 19 %, `8` Vorsteuer 7 %, `19`/`18` ig. Erwerb, `94`/`91` § 13b, `1` umsatzsteuerfrei; `null` = ohne Steuerautomatik |
| `buchungstext` | nein | Text der Buchung (sonst Anfang des Verwendungszwecks) |
| `pruefen` | nein | `true`: Treffer immer zur Prüfung |
| `confidence` | nein | 0–1, Standard 1 (= automatisch ab `auto_buchen_schwelle`) |

Ein unbekannter Schlüssel (`prüfen` statt `pruefen`, `kommentar:`) ist ein Fehler; Kommentare
gehören hinter `#`.

Die mitgelieferte `config/regeln.yaml` ist **für SKR03** geschrieben (Gehalt,
Sozialversicherung, Telekommunikation, Porto, Bürobedarf, Tankstelle, Reisekosten,
Versicherung, Energie, Miete, Beratung, Bankgebühren, Rundfunkbeitrag, Marktplatz- und
Zahlungsdienst-Eingänge u. a.). Bewusst konservativ: Miete (steuerfrei nach § 4 Nr. 12 UStG,
Vorsteuer nur bei Option nach § 9 UStG) und EU-Digitalleistungen (§ 13b UStG) ohne
Steuerschlüssel und zur Prüfung. **Bei SKR04 die Datei anpassen** — sonst landen ihre
Vorschläge wegen des fremden Bankkontos in der Prüfung, und die Sachkonten passen nicht. Die
Regeln mit dem Steuerberater abstimmen.

### Standardregeln je Kontenrahmen

Eingebaut, greifen nach Datei und gelernten Regeln. Konten nach `buchhaltung.kontenrahmen`,
Bank nach `buchhaltung.bank_konto`:

| Regel | trifft | SKR03 | SKR04 | Prüfung |
|-------|--------|-------|-------|---------|
| `amazon_auszahlung` | Einnahme von „Amazon Payments/Marketplace/EU“ | Bank an `1360` Geldtransit | Bank an `1460` | immer |
| `paypal_auszahlung` | Einnahme „PayPal … Gutschrift“ | Bank an `1360` | Bank an `1460` | immer |
| `aws_hosting` | Ausgabe „Amazon Web Services“/„AWS“ | `4900` an Bank | `6300` an Bank | immer (§ 13b prüfen) |
| `miete` | Ausgabe „Miete“, „Mietvertrag“, „Grundstück“ | `4210` an Bank | `6310` an Bank | immer |
| `versicherung` | Ausgabe „Versicherung“, „Haftpflicht“, „Berufsgenossenschaft“ | `4360` an Bank | `6400` an Bank | automatisch |

Für einen anderen Kontenrahmen gibt es keine Standardregeln — lieber offen als auf fremden
Konten gebucht. Marktplatz-Auszahlungen sind Geldbewegungen, kein Entgelt; die Erlöse bucht
die Abrechnung ([Kapitel 10](10-integrationen.md)).

### Gelernte Regeln (Lernschleife)

Aus einer Korrektur wird auf Wunsch eine Regel in der Datenbank. Sie bucht künftige Umsätze
mit diesem Muster selbst — deshalb braucht Lernen ein eigenes Recht
(**Regeln lernen**, Rollen `buchhalter`; zusätzlich **buchen**).

**Aus einer Korrektur lernen** — CLI oder Browser (Prüfen → Eintrag → Korrigieren mit „Regel
daraus machen“, Taste `r`; [Kapitel 5](05-pruefen-und-freigeben.md#korrigieren)):

```bash
accounti korrigiere 90b1fed9 --soll 4210 --haben 1200 --lernen
```

```
Korrigiert: 90b1fed9 → Soll 4210 / Haben 1200
Regel gelernt: gelernt_vermieter_immobilien — Muster 'Vermieter Immobilien' (ausgabe), Vorrang vor der Regeldatei
```

- Das **Muster** ist der Name der Gegenpartei ohne Rechtsform (sonst das erste Wort des
  Verwendungszwecks), als ganzes Wort; mit `--muster TEXT` ein eigenes Text-Muster.
- Die Regel gilt nur in der **Zahlungsrichtung** des Umsatzes.
- Vor dem Speichern sieht accounti nach, was die Regel in den letzten 24 Monaten träfe.
  Träfe sie **andere Gegenparteien** oder jeden Kauf über einen **Zahlungsdienst** (PayPal,
  Kreditkarte), oder hat der Umsatz keinen Namen der Gegenpartei, wird sie nur mit
  `--trotz-warnung` gespeichert — besser das Muster mit `--muster` genauer fassen.
- Wechselt die Korrektur das Bankkonto oder ist sie eine Umbuchung zwischen eigenen
  Geldkonten, entsteht keine Regel.
- Bei einer **Belegbuchung** (ohne Umsatz) merkt sich accounti stattdessen das Sachkonto am
  Kontakt.
- Lernen geht nur aus Kontierungsvorschlägen eines Umsatzes — nicht aus Kreditkarten-,
  Anlagen-, Marktplatz- oder OPOS-Buchungen.

**Regel direkt anlegen** (regulärer Ausdruck, für Betreiber):

```bash
accounti lerne --name bueromaterial_staples --muster 'staples' \
  --soll 4930 --haben 1200 --steuer 9 --richtung ausgabe
```

| Option | Pflicht | Bedeutung |
|--------|---------|-----------|
| `--name` | ja | Regel-Name |
| `--muster` | ja | regulärer Ausdruck, höchstens 200 Zeichen |
| `--soll`, `--haben` | ja | Konten |
| `--steuer` | nein | Steuerschlüssel |
| `--feld` | nein | `verwendungszweck`, `gegenkonto_name` oder `beide` (Standard) |
| `--richtung` | nein | `ausgabe` oder `einnahme`; ohne Angabe beide |
| `--von` | nein | handelnde Person (ohne Benutzerverwaltung) |

**Wirkung steuern** mit `buchhaltung.gelernte_regeln`:

| Wert | Wirkung |
|------|---------|
| `automatisch` (Standard) | gelernte Regeln buchen wie jede Regel |
| `pruefen` | Treffer gelernter Regeln immer zur Prüfung |
| `aus` | gelernte Regeln greifen nicht (gespeichert werden sie trotzdem) |

Vorsicht bei Fällen, die die Datei bewusst zur Prüfung schickt (Miete, § 13b): Eine gelernte
Regel hat Vorrang und bucht künftig **automatisch**. Solche Korrekturen ohne `--lernen`
durchführen oder die Regel danach deaktivieren.

### Regeln verwalten

**Wo:** CLI; im Browser unter Prüfen → „Gelernte Regeln“ (`/pruefen/regeln`) ansehen und
deaktivieren.

```bash
accounti regeln liste            # aktive, im Vorrang: neueste zuerst
accounti regeln liste --alle     # auch deaktivierte
accounti regeln deaktivieren gelernt_vermieter_immobilien --grund "Miete bleibt zur Prüfung"
```

```
┏━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━┳━━━━━━┳━━━━━━━┳━━━━┳━━━━━━━━━┳━━━━━━━━━━━━━━━━━━┳━━━━━━━┓
┃ ID       ┃ Name              ┃ Muster            ┃ Richtung ┃ Soll ┃ Haben ┃ St ┃ Treffer ┃ Angelegt         ┃ Stand ┃
┡━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━╇━━━━━━━╇━━━━╇━━━━━━━━━╇━━━━━━━━━━━━━━━━━━╇━━━━━━━┩
│ e578ecb4 │ bueromaterial_st… │ /staples/         │ ausgabe  │ 4930 │ 1200  │ 9  │       0 │ 17.12.2026 erika │ aktiv │
│ 5a059ad9 │ gelernt_vermiete… │ Vermieter         │ ausgabe  │ 4210 │ 1200  │ —  │       0 │ 17.12.2026 erika │ aktiv │
│          │                   │ Immobilien        │          │      │       │    │         │                  │       │
└──────────┴───────────────────┴───────────────────┴──────────┴──────┴───────┴────┴─────────┴──────────────────┴───────┘
```

- Gelernte Regeln werden **nicht bearbeitet**, sondern deaktiviert und neu gelernt. Beides
  steht im Journal. Eine deaktivierte Regel greift ab dem nächsten Lauf nicht mehr; schon
  gebuchte Umsätze bleiben, wie sie sind.
- Deaktivieren braucht das Recht **Regeln lernen** (Rollen `buchhalter` und `verwalter`) und
  einen Grund.

**Alte Lernregeln aus der Datei übernehmen:** Vor Baustein 10b schrieb `accounti lerne` in
die Regeldatei (Einträge `gelernt_*` am Dateiende). `regeln uebernehmen` holt sie in die
Datenbank, damit sie Vorrang bekommen:

```bash
accounti regeln uebernehmen --probe            # nur zeigen
accounti regeln uebernehmen                    # gelernt_*-Einträge
accounti regeln uebernehmen --name meine_regel # zusätzlich gewählte Einträge
```

Die Datei bleibt unverändert; übernommene Einträge erst nach allen Läufen von Hand löschen.
Einträge mit `pruefen`/`confidence` und Umbuchungen bleiben in der Datei.

## Der geplante Lauf (`bank lauf`)

**Wo:** CLI, Docker-Dienst `lauf` (`betrieb lauf`, Standard stündlich), REST
`POST /api/v1/laeufe/bank`.

```bash
accounti bank lauf
```

Reihenfolge: abrufen → Kreditkarten abgleichen → Marktplatz-Auszahlungen abgleichen → offene
Posten zuordnen → Belege abgleichen → kontieren. Beispielausgabe:

```
Giro Sparkasse DE12345678901234567890 — 0 neu, 8 schon vorhanden
Offene Posten: 0 ausgeglichen, 0 vorgeschlagen · Belege: 0 abgeglichen, 0 vorgeschlagen · Kontierung: 5
kontiert (davon 0 mit Beleg), 3 offen
```

- Ohne `--llm` kontiert der Lauf nur aus Belegen und Regeln.
- Konten mit `freigabe_noetig` oder `zugang_abgelehnt` werden übersprungen, die anderen
  laufen weiter.
- Mit Benutzerverwaltung ist der Lauf an keine Rolle gebunden; im Journal steht die Person
  mit „(ungeprüft)“ ([Kapitel 5](05-pruefen-und-freigeben.md#rollen-und-einmalcode)).
- Einrichtung im Betrieb: [Kapitel 12](12-betrieb-und-sicherheit.md),
  [Betrieb › Schnellstart](../betrieb.md#schnellstart-mit-docker-compose).

## Befehle im Überblick

| Befehl | Zweck | Rolle (mit Benutzern) |
|--------|-------|-----------------------|
| `import banken`, `import bank DATEI` | Formate, Datei-Import | — |
| `bank schluessel` | Tresor-Schlüssel erzeugen | — |
| `bank verbinde`, `bank konten`, `bank abrufen` | Konten mit Datei-Provider, Stand, Abruf | — |
| `fints einrichten\|freigeben\|zugang\|format` | FinTS | — |
| `kreditkarte einrichten\|uebernehmen\|abrechnen\|abgleich\|loesen\|liste` | Kreditkarten | — |
| `bank abgleich`, `bank vorschlaege`, `bank offen` | Belegabgleich | — |
| `bank bestaetigen\|ablehnen` | Abgleich-Vorschlag entscheiden | buchen + Einmalcode |
| `classify [--no-llm]` | kontieren | — (im Journal „ungeprüft“) |
| `bank lauf [--llm]` | ganze Kette | — (im Journal „ungeprüft“) |
| `lerne …` | Regel anlegen | buchen + Regeln lernen, Einmalcode |
| `regeln liste [--alle]` | gelernte Regeln | — |
| `regeln deaktivieren NAME --grund …` | Regel abschalten | Regeln lernen + Einmalcode |
| `regeln uebernehmen [--probe] [--name …]` | alte Dateiregeln übernehmen | buchen + Regeln lernen, Einmalcode |

## Grenzen

- **Browser:** keine Seiten für Bankkonten, Import, Abruf, Abgleich oder Regeldatei.
  Bankkonten, Kreditkarten, Kontierungsregeln („Regel anlegen“ ohne Korrektur, Regeldatei
  lesend) und KI-Einstellungen im Browser sind **geplant** (P5); FinTS-Einrichtung und
  TAN-Freigabe bleiben auch dann in der CLI (die Seite zeigt den Befehl).
- **PSD2** (Kontozugriff über einen Drittdienst) ist nicht umgesetzt; nur Datei und FinTS.
- **FinTS** braucht eine eigene Produkt-ID der Deutschen Kreditwirtschaft und das
  Zusatzpaket; beides fehlt im Docker-Abbild.
- **`pruefung_schwelle`** wird gelesen und geprüft, steuert aber noch nichts; unter
  `auto_buchen_schwelle` geht jeder Vorschlag zur Prüfung.
- **`import.standard_bank`** und **`import.duplikat_check`** haben keine Wirkung: Das Format
  erkennt `--format auto` selbst, Dubletten prüft accounti immer.
- **KI-Vorgabe** ist auf SKR03 ausgerichtet; bei SKR04 KI-Vorschläge besonders prüfen.
- **Regeldatei** gibt es nur in SKR03; bei SKR04 selbst anpassen.
- Gelernte Regeln lassen sich nicht bearbeiten, nur deaktivieren und neu lernen.
- Vorschläge in Gruppen freigeben (Massenfreigabe) ist **geplant** (P3,
  [Kapitel 5](05-pruefen-und-freigeben.md#grenzen)).

## Häufige Fehler

| Meldung | Ursache | Abhilfe |
|---------|---------|---------|
| `… Dubletten übersprungen.` | Umsätze schon vorhanden | kein Fehler — der Dublettenschutz greift |
| Format nicht erkannt / Spalte fehlt | CSV einer nicht eingebauten Bank oder geändertes Layout | `--format` angeben oder eigenes Profil in `config/banken.yaml` |
| Saldo geht nicht auf (MT940/CAMT mit `--konto`) | Auszug unvollständig oder anderes Konto | richtige Datei bzw. IBAN prüfen |
| `Missing option '--iban'` u. Ä. | Pflichtoption fehlt | `--help` des Befehls |
| Konto steht auf `freigabe_noetig` | Bank verlangt TAN (SCA) | `accounti fints freigeben` |
| Konto steht auf `zugang_abgelehnt` | PIN falsch oder gesperrt | `accounti fints zugang --konto IBAN` |
| Abruf scheitert mit Hinweis auf Produkt-ID | keine Produkt-ID gesetzt | `ACCOUNTI_FINTS_PRODUKT_ID` bzw. `bank.fints.produkt_id` |
| Zugänge nicht lesbar | `ACCOUNTI_SCHLUESSEL` fehlt oder falsch | Schlüssel aus dem Passwortmanager in die Umgebung |
| Lauf endet sofort mit Meldung, dass schon ein Lauf läuft | Laufsperre (anderer `bank lauf`, `classify`, Dienst `lauf`) | warten und erneut starten |
| `… Marktplatz-Umsatz/-Umsätze … offen gelassen` | Auszahlungen von Amazon, eBay, PayPal o. Ä. warten auf die Abrechnung | `accounti marktplatz import …` ([Kapitel 10](10-integrationen.md)) oder `bank_stichworte: []` |
| Hinweis „… ergäbe 1210 an 1210“ | Regel/Beleg ergäbe Soll = Haben (Umbuchung zwischen eigenen Konten) | Regel anpassen; Umsatz von Hand kontieren |
| Fehler der Regeldatei mit Regelname | ungültiger Wert, unbekannter Schlüssel, Konto ohne Anführungszeichen | Datei korrigieren — Feldtabelle oben |
| `--feld: eines von …` / `--richtung: ausgabe oder einnahme` | Tippfehler bei `lerne` | erlaubte Werte nutzen |
| `Regel nicht gespeichert: … das Muster genauer fassen …` | Muster träfe andere Gegenparteien oder einen Zahlungsdienst | `--muster` genauer oder bewusst `--trotz-warnung` |
| `Die Korrektur wechselt das Bankkonto … daraus wird keine Regel gelernt` | Korrektur auf ein anderes eingerichtetes Bankkonto | ohne `--lernen` korrigieren |
| `Für diese Buchung wird keine Regel angeboten (Herkunft …)` | Buchung stammt nicht aus einem Kontierungsvorschlag | ohne `--lernen` korrigieren |
| Vorschläge mit SKR04 alle zur Prüfung, „kein Bankkonto auf einer Seite“ | Regeldatei mit SKR03-Konten (`1200`) | `config/regeln.yaml` auf SKR04 umstellen |
