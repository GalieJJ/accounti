# 3 Belege

Dieses Kapitel beschreibt den Weg eines Belegs durch accounti: wie er hereinkommt (Ordner,
Upload, E-Mail, Webhook, Connector, REST-API), wie accounti ihn liest (E-Rechnung,
Textebene, Texterkennung), wie Dubletten erkannt werden, wann ein Mensch prüfen muss und wie
ein Beleg freigegeben wird. Dazu kommen die Prüfung eingehender E-Rechnungen, die
Nachforderung fehlender Belege und das Belegarchiv mit seinen Aufbewahrungsfristen.

**Beleg** heißt hier jede Unterlage, die einen Geschäftsvorfall nachweist: Eingangs- und
Ausgangsrechnung, Quittung, Gutschrift, Kontoauszug, Kreditkartenabrechnung, Vertrag. Ohne
Beleg keine Buchung — das ist die **Belegfunktion** der GoBD (Grundsätze zur
ordnungsmäßigen Führung und Aufbewahrung von Büchern, Aufzeichnungen und Unterlagen in
elektronischer Form, BMF-Schreiben; Rz. 61 ff.).

**Wo:** Belegeingang, Erkennung und Freigabe heute in der **CLI**; Einliefern zusätzlich
über Webhook und REST-API. Im **Browser** lässt sich ein Beleg ansehen (Vorschau, Original
herunterladen) — aus der Prüfschlange heraus, Pfad `/belege/<ID>`. Belegliste und Hochladen
im Browser sind **geplant** (Baustein 10c, Paket P3: `/belege/hochladen`,
`/belege?status=pruefung`).

Weiterführend: [Plan Belegerfassung 1](../plans/2026-10-19-belegerfassung-paket-1.md),
[2](../plans/2026-10-19-belegerfassung-paket-2.md),
[3 (Kanäle)](../plans/2026-10-20-belegerfassung-paket-3-kanaele.md),
[E-Rechnung im Eingang](../plans/2026-10-19-erechnung-paket-1-eingang.md),
[Belegvollständigkeit](../plans/2026-10-26-belegvollstaendigkeit-gobd.md).

## Überblick: der Weg eines Belegs

```
Kanal (Ordner, Upload, E-Mail, Webhook, Connector, REST-API)
  → Dateiprüfung (Typ am Inhalt, Größe)          nicht bei „belege import“
  → Belegarchiv (Original unverändert, SHA-256)
  → Dublette? (identische Datei: verworfen)
  → Erkennung (E-Rechnung > Textebene > OCR, optional KI für Lücken)
  → Dublette? (Lieferant + Belegnummer, Lieferant + Betrag + Datum)
  → Status: erfasst  oder  pruefung (mit Grund)
  → belege freigeben (Mensch, nur bei „pruefung“ nötig)
  → Rechnungen: opos verbuchen (Kapitel 6) · Quittungen: bank abgleich, classify (Kapitel 4)
```

Jeder Eingang wird protokolliert, auch eine verworfene Dublette. Ein Fehler beim Lesen
bricht nichts ab: Der Beleg liegt dann mit dem Fehlertext in der Prüfung.

### Status eines Belegs

| Status | Bedeutung | nächster Schritt |
|--------|-----------|------------------|
| `eingegangen` | archiviert, noch nicht gelesen (z. B. mit `--ohne-erkennung` aufgenommen) | `accounti belege erkennen` |
| `pruefung` | gelesen, aber ein Mensch muss ran — der Grund steht bei „Prüfhinweise“ | Original ansehen, `accounti belege freigeben` |
| `erfasst` | vollständig gelesen bzw. freigegeben | Rechnung: `accounti opos verbuchen`; Quittung: `accounti bank abgleich` |

„Verbucht“ ist kein eigener Status: Ein erfasster Beleg gilt als verbucht, sobald eine
Buchung auf ihn verweist. Ab dann ändert accounti ihn nicht mehr (Storno statt Änderung,
[Kapitel 5](05-pruefen-und-freigeben.md#storno-statt-änderung)).

### Belegarten

`eingangsrechnung`, `ausgangsrechnung`, `quittung`, `kontoauszug`, `vertrag`, `sonstiges`
(dazu intern `unbekannt` für nicht gelesene Belege). Eine eigene Rechnung erkennt accounti
an der eigenen USt-IdNr. bzw. am eigenen Firmennamen (aus `mandant` der Konfiguration oder
`--eigene-ust-id`/`--eigene-firma`) als Ausgangsrechnung.

## Belegkanäle

Übersicht der Kanäle (Ausgabe von `accounti belege kanaele`):

| Kanal | Wo | Wie | Dateiprüfung |
|-------|----|-----|--------------|
| `upload` | CLI | `accounti belege import DATEI …` | nein (Handimport, auch Textdateien) |
| `ordner` | CLI | `accounti belege abholen --kanal ordner` | ja |
| `email` | CLI | `accounti belege abholen --kanal email` | ja |
| `connector` | CLI | `accounti belege abholen --kanal connector` | ja |
| `webhook` | HTTP | Dienst `accounti kanaele webhook starten`, `POST /belege` | ja |
| `api` | HTTP | REST-API `POST /api/v1/belege` mit API-Token ([Kapitel 10](10-integrationen.md)) | ja |

Die Dateiprüfung erkennt den Typ an der Signatur des Inhalts, nicht an der Endung.
Zugelassen sind PDF, XML, JPEG, PNG und TIFF bis zur eingestellten Größe:

| Schlüssel (`belegkanaele`) | Standard | Bedeutung |
|----------------------------|----------|-----------|
| `max_groesse_mb` | 25 | Größe je Datei |
| `dateitypen` | `[pdf, xml, jpeg, png, tiff]` | zugelassene Typen |
| `email` | — | Liste der IMAP-Postfächer (unten) |
| `webhook` | `host: 127.0.0.1`, `port: 8410`, `max_dateien: 10`, `max_anfrage_mb: 60` | Webhook-Dienst |
| `connectoren` | — | Liste der Belegportale (unten) |

Ohne den Abschnitt `belegkanaele` gibt es nur Ordner und Upload, und der Webhook lauscht nur
lokal. Alle Schlüssel mit Kommentar: [Beispielkonfiguration](../../config/accounti.example.yaml).

Gemeinsame Optionen der Befehle, die Belege lesen (`belege import`, `belege abholen`,
`belege erkennen`):

| Option | Standard | Bedeutung |
|--------|----------|-----------|
| `--archiv` | `archiv/belege` | Belegarchiv (mit `-g` das der Gesellschaft) |
| `--erkennen` / `--ohne-erkennung` | `--erkennen` | Belege gleich lesen oder nur archivieren (nicht bei `erkennen`) |
| `--llm` / `--no-llm` | `--no-llm` | KI-Stufe für Lücken, Text maskiert ([Erkennung](#erkennung)) |
| `--eigene-ust-id` | aus `mandant.ust_id` | eigene USt-IdNr. (erkennt Ausgangsrechnungen), mehrfach angebbar |
| `--eigene-firma` | aus `mandant.name` | eigener Firmenname |
| `--ocr-sprache` | `deu` | Sprache(n) für Tesseract, z. B. `deu+eng` |
| `--config`, `--db` | `config/accounti.yaml`, `sqlite:///accounti.db` | Konfiguration und Datenbank |

### Upload (Handimport)

**Wo:** CLI. Für einzelne Dateien, etwa einen Scan vom Schreibtisch.

1. Belege einlesen:

   ```bash
   accounti belege import rechnung.pdf quittung.jpg
   ```

2. Die Ausgabe nennt je Datei `neu`, `Dublette` oder `Verdacht` und das Ergebnis der
   Erkennung. Beispiel aus einem Probelauf mit den Dateien aus `examples/`:

   ```
   neu       quittung_tankstelle.txt — quittung · 75.83 EUR · erfasst
   neu       rechnung_unvollstaendig.txt — eingangsrechnung · 450.00 EUR · zur Prüfung: fehlt: Belegnummer,
   Belegdatum, Steuerausweis
   neu       rechnung_zwei_steuersaetze.txt — eingangsrechnung · 172.50 EUR · erfasst
   Dublette  xrechnung_cii.xml — Lieferant und Belegnummer RE-2026-0042 bekannt
   neu       sonstiges.txt — sonstiges · zur Prüfung: Belegart nicht erkannt
   ```

3. Weiter mit [Belege prüfen und freigeben](#belege-prüfen-und-freigeben).

`belege import` prüft Typ und Größe **nicht** und nimmt auch Textdateien an — gedacht für
Dateien, die ein Mensch bewusst auswählt. Fremde Einlieferungen laufen über die Kanäle mit
Dateiprüfung.

### Ordner

**Wo:** CLI. Ein Verzeichnis, in das Scanner, Netzlaufwerk oder ein Sync-Dienst Dateien
legt.

1. Ordner anlegen (Standard `eingang/belege`).
2. Einmal leeren:

   ```bash
   accounti belege abholen --kanal ordner --ordner eingang/belege
   ```

3. Verarbeitete Dateien wandern nach `verarbeitet/`, abgelehnte (falscher Typ, zu groß)
   nach `abgelehnt/` und werden als „Abgelehnt: …“ gemeldet — nie still verworfen und nie
   im Belegarchiv.

Regelmäßiges Abholen richtet der Betreiber selbst ein (Cron o. Ä.); der geplante Lauf
`betrieb lauf` holt **keine** Belege ab ([Grenzen](#grenzen)).

### E-Mail (IMAP-Postfach)

**Wo:** Datei oder `accounti einstellungen` (Postfach einrichten) und CLI (Zugang, Abholen).

1. Postfach in `belegkanaele.email` eintragen:

   ```yaml
   belegkanaele:
     email:
       - name: rechnungen
         host: "imap.meine-firma.example"
         port: 993
         verschluesselung: ssl        # ssl, starttls oder keine (nur localhost)
         benutzer: "rechnungen@meine-firma.example"
         passwort: "${ACCOUNTI_IMAP_PASSWORT}"
         ordner: INBOX
         nach_abholen: belassen       # belassen, gelesen oder verschieben (dann ziel_ordner)
   ```

   Weitere Schlüssel: `ab` (ältere Nachrichten nicht abholen), `ziel_ordner`, `ca_datei`
   (eigene Zertifizierungsstelle des Mailservers).

2. Passwort nicht in die Datei schreiben, sondern entweder als Umgebungsvariable
   (`${…}`) oder verschlüsselt im Tresor ablegen (braucht `ACCOUNTI_SCHLUESSEL`):

   ```bash
   accounti kanaele zugang email rechnungen
   ```

   Der Befehl fragt das Passwort verdeckt ab.

3. Abholen — alle Postfächer oder nur eines:

   ```bash
   accounti belege abholen --kanal email
   accounti belege abholen --kanal email --quelle rechnungen
   ```

4. Verarbeitete Nachrichten mit Absender ansehen — der Absender ist ein Hinweis auf den
   Lieferanten (Kreditor):

   ```bash
   accounti kanaele nachrichten --kanal email --anzahl 20
   ```

So verhält sich das Postfach:

- Geholt werden nur die **Anhänge**, byte-genau. Die E-Mail selbst ist Transportmittel und
  wird nicht archiviert.
- Der Ordner wird nur lesend geöffnet; das Laden setzt das Kennzeichen „gelesen“ nicht.
  Welche Nachricht schon verarbeitet ist, merkt sich accounti selbst.
- Als gelesen markiert oder verschoben (`nach_abholen`) wird eine Nachricht nur, wenn
  mindestens ein Beleg aufgenommen und kein Anhang abgelehnt wurde. Alles andere bleibt
  ungelesen im Posteingang, damit ein Mensch es sieht.

### Webhook

**Wo:** CLI (Token, Dienst) und HTTP. Für Fremdsysteme und Messenger, etwa einen
n8n-Ablauf oder einen Telegram-Bot, die Belege weiterreichen.

1. Token für das Fremdsystem erzeugen; der Klartext erscheint genau einmal:

   ```bash
   accounti kanaele webhook token n8n
   ```

   Die Ausgabe nennt einen Beispielaufruf:

   ```
   Token — jetzt sicher ablegen, gespeichert wird nur sein Hash:
   <TOKEN>
   Aufruf: curl -H 'Authorization: Bearer <TOKEN>' -F datei=@rechnung.pdf http://127.0.0.1:8410/belege
   ```

2. Dienst starten (Standard aus `belegkanaele.webhook.host`/`port`):

   ```bash
   accounti kanaele webhook starten
   ```

   Er nimmt `POST /belege` an (Rohdaten mit Kopfzeile `X-Dateiname`, `multipart/form-data`
   oder JSON mit Base64) und antwortet auf `GET /gesund`. TLS gehört in einen Reverse-Proxy
   davor ([Betrieb](../betrieb.md#reverse-proxy-mit-tls)).

3. Tokens verwalten:

   ```bash
   accounti kanaele webhook tokens          # Status und letzte Nutzung, ohne Klartext
   accounti kanaele webhook widerrufen n8n  # sofort sperren
   ```

Geprüft wird in dieser Reihenfolge, jeweils bevor etwas gespeichert wird: Token (401),
Größe der Anfrage (413), Form (400), Anzahl und Größe der Dateien (413), Typ am Inhalt (415).
Erst wenn alle Dateien einer Anfrage bestehen, gehen sie in die Pipeline.

Die REST-API bietet mit `POST /api/v1/belege` (Token-Recht `belege:schreiben`) denselben
Weg über den Server von `accounti serve` ([Betrieb › REST-API](../betrieb.md#rest-api),
[Kapitel 10](10-integrationen.md)).

### Connector (Belegportal)

**Wo:** Datei oder `accounti einstellungen` und CLI. Ein Connector holt Belege aus einem
Rechnungsportal über dessen API.
Mitgeliefert ist der generische Typ `json`, der ein typisches REST-Portal allein über die
Konfiguration beschreibt (Liste, Seitenweise, Download binär oder als Base64).

1. Connector in `belegkanaele.connectoren` beschreiben. Die Beispielkonfiguration enthält
   einen Eintrag nach der öffentlichen Doku von GetMyInvoices — **nicht gegen ein echtes
   Konto geprüft**.
2. API-Schlüssel verschlüsselt ablegen; in der Konfiguration steht dann `{zugang}`:

   ```bash
   accounti kanaele zugang connector getmyinvoices
   ```

3. Konfiguration prüfen lassen:

   ```bash
   accounti kanaele connectoren
   ```

   ```
   Connector-Typen:
     • json     Generisches REST-Portal: Liste und Download per JSON/HTTP
   Konfiguriert:
     • getmyinvoices (json): in Ordnung
   ```

4. Abholen:

   ```bash
   accounti belege abholen --kanal connector --quelle getmyinvoices
   ```

Sicherheitsregeln des `json`-Connectors: `https` ist Pflicht (`http` nur für localhost);
Zugangsdaten gehen nur an den Host von `basis_url`; `liste.pfad` und `datei.pfad` sind nur
Pfade relativ zu `basis_url` (ohne Schema und Host, nicht mit `//` beginnend) — geprüft beim
Speichern, in `einstellungen pruefen` und beim Abruf; Downloads von fremden Hosts nur aus
`erlaubte_hosts` und ohne Zugangsdaten; ein geheimer Wert ist nur `${VARIABLE}` oder
`{zugang}`. `basis_url`, `erlaubte_hosts` und `kopfzeilen` bestimmen, wohin der Zugang geht:
Im Browser verlangt ihre Änderung den Einmalcode (**geplant**, P5); wer das Ziel allein
bestimmen will, legt `belegkanaele` in der Datei fest
([Kapitel 2](02-einrichtung.md#abschnitte-in-der-datei-festlegen)). Hat die Liste mehr als
`max_seiten` Seiten, bricht der Lauf mit Meldung ab, statt Dokumente still liegen zu lassen.

## Erkennung

accounti liest einen Beleg in dieser Reihenfolge — die strukturierte Quelle gewinnt immer:

1. **E-Rechnung:** XRechnung (XML, Syntax UBL oder CII) oder ZUGFeRD/Factur-X (PDF mit
   eingebetteter XML). Die Daten kommen aus der XML, nicht aus der PDF-Ansicht.
2. **Textebene eines PDF:** bei digital erzeugten PDFs.
3. **Texterkennung (OCR)** mit Tesseract bei Scans und Bildern. Im Docker-Abbild ist
   Tesseract mit Deutsch enthalten ([Betrieb](../betrieb.md#was-im-abbild-steckt--und-was-nicht)).
4. **Regelwerk:** Belegart, Lieferant, USt-IdNr., Belegnummer, Datum, Leistungsdatum, IBAN,
   Netto/Steuer/Brutto je Steuersatz, Zahlungsziel, Skonto, Hinweise wie § 13b oder
   Kleinunternehmer.
5. **KI (optional, `--llm`):** füllt nur Lücken, das Regelwerk gewinnt immer. Der Text geht
   **maskiert** hinaus: IBAN, USt-IdNr., E-Mail, Telefon, Lieferant, Belegnummer und lange
   Ziffernfolgen werden ersetzt; Beträge, Daten und Steuersätze bleiben lesbar. Was die KI
   ergänzt hat, schickt den Beleg immer in die Prüfung („vom LLM ergänzt, bitte prüfen“).

Ein Beleg geht in die Prüfung, wenn einer dieser Gründe zutrifft (Text unter
„Prüfhinweise“):

| Prüfhinweis | Bedeutung | was tun |
|-------------|-----------|---------|
| `fehlt: Lieferant, Belegnummer, Belegdatum, Bruttobetrag, Steuerausweis` | Pflichtangabe nicht gelesen (bei Rechnungen) | Original ansehen; fehlt sie wirklich, Rechnung berichtigen lassen |
| `Belegart nicht erkannt` | weder Rechnung noch Quittung noch Auszug erkannt | mit `--belegart` freigeben |
| `Rechenprobe stimmt nicht …` | Netto + Steuer ≠ Brutto | Original prüfen, Freigabe nur mit `--grund` |
| `Vorzeichen gedreht …` | Gutschrift/Korrektur als Minderung übernommen | prüfen; ist es keine Korrektur: `--vorzeichen umkehren` |
| `Titel mehrdeutig …` | „Rechnung“ und „Gutschrift“ zugleich im Kopf | prüfen, ggf. `--vorzeichen umkehren` |
| `Belegtext gekürzt …` | sehr langer Text, nur Anfang und Ende gelesen | Angaben am Original prüfen |
| `vom LLM ergänzt …` | KI hat Felder gefüllt | Felder am Original prüfen |
| `Dublettenverdacht zu Beleg …` | ähnlicher Beleg vorhanden | [Dubletten](#dubletten) |
| `Erkennung fehlgeschlagen: …`, `Scan ohne Textebene, aber keine OCR-Engine aktiv` | Datei nicht lesbar | OCR installieren, dann `belege erkennen` |
| `Fehler BR-…`, `Hinweis …`, `Profil MINIMUM …` | Befund der E-Rechnungsprüfung | [E-Rechnung im Eingang](#e-rechnung-im-eingang-prüfen) |

Belege erneut lesen — etwa nachdem Tesseract installiert wurde:

```bash
accounti belege erkennen                 # alle mit Status eingegangen und pruefung
accounti belege erkennen --id 04abad31   # nur diesen, auch wenn schon erfasst (nicht verbucht)
```

## E-Rechnung im Eingang prüfen

Seit 01.01.2025 müssen inländische Unternehmen E-Rechnungen empfangen können (§ 14 Abs. 1
UStG in der Fassung des Wachstumschancengesetzes; Übergangsregeln für das Ausstellen bis
2027). Eine E-Rechnung ist eine Rechnung in einem strukturierten Format nach EN 16931 —
in Deutschland vor allem **XRechnung** (reine XML) und **ZUGFeRD/Factur-X** (PDF mit
eingebetteter XML). Ein gewöhnliches PDF ist keine E-Rechnung.

**Wo:** CLI. accounti prüft jede eingehende E-Rechnung automatisch bei der Erkennung. Eine
Datei lässt sich auch prüfen, **ohne** sie aufzunehmen:

```bash
accounti rechnung pruefen eingang/RE-2026-0044.xml
accounti rechnung pruefen eingang/RE-2026-0044.pdf --kosit
```

Beispiel aus einem Probelauf (Datei `examples/erechnung/fehler_rechenprobe_cii.xml`):

```
E-Rechnung (CII, Profil xrechnung)
  Nummer         RE-2026-0044
  Datum          2026-03-05
  Verkäufer      Bürobedarf Müller GmbH (DE123456789)
  Käufer         Galerie Muster GmbH
  Positionen     3
  Netto          150.00
  Steuer         23.50
  Brutto         173.50
  Zahlbetrag     173.50
                                        Befunde
┏━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Schwere ┃ Regel   ┃ Befund                                                          ┃
┡━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ fehler  │ BR-S-09 │ Steuer S 19 %: Steuerbetrag: ausgewiesen 20.00, berechnet 19.00 │
└─────────┴─────────┴─────────────────────────────────────────────────────────────────┘
```

Der Befehl endet mit Exit-Code 1, wenn ein Fehler-Befund vorliegt (oder KoSIT ablehnt).

Was geprüft wird:

- **fachlich (immer):** eine Auswahl der Geschäftsregeln aus EN 16931 (Pflichtangaben,
  Rechenregeln, Steuerkategorien), die XRechnung-Regeln BR-DE-3/4/15, § 14 UStG und die
  Plausibilität des Steuersatzes zum Land des Verkäufers. **Fehler** schicken den Beleg in
  die Prüfung, **Warnungen** stehen als Hinweis am Beleg.
- **formal (mit `--kosit`):** gegen XML-Schema und Schematron mit dem Prüftool der
  Koordinierungsstelle für IT-Standards (KoSIT). Das Prüftool braucht Java und wird mit
  `scripts/pruefwerkzeuge_installieren.sh` installiert; im Docker-Abbild ist es nicht
  enthalten.

Profile **MINIMUM** und **BASIC WL** von ZUGFeRD enthalten keine Positionen und keinen
Steuersatz je Leistung; sie gelten nicht als E-Rechnung nach § 14 UStG (BMF-Schreiben vom
15.10.2024). accounti übernimmt die Summen als Buchungshilfe und legt den Beleg immer zur
Prüfung vor: Pflichtangaben und Steuersatz in der PDF-Ansicht prüfen, dann freigeben.

Das Ausstellen eigener E-Rechnungen beschreibt [Kapitel 6](06-rechnungen-kontakte-opos.md).

## Dubletten

Derselbe Beleg kommt oft über mehrere Kanäle (Mail und Portal, Scan und PDF). accounti prüft
in drei Stufen, die sicherste gewinnt:

| Stufe | Merkmal | Ergebnis |
|-------|---------|----------|
| 1 | identische Datei (SHA-256) | **Dublette** — verworfen, verweist auf den vorhandenen Beleg |
| 2 | gleicher Lieferant (USt-IdNr., sonst Name) und gleiche Belegnummer, gleicher Betrag | **Dublette** |
| 2 | gleicher Lieferant und Belegnummer, **anderer** Betrag | **Verdacht** — Gutschrift oder berichtigte Rechnung? |
| 3 | gleicher Lieferant, gleicher Bruttobetrag, Belegdatum höchstens 3 Tage auseinander | **Verdacht** |

- Eine **Dublette** wird nicht als zweiter Beleg gespeichert; der Eingang steht trotzdem im
  Protokoll. Die Originaldatei liegt ohnehin nur einmal im Archiv.
- Ein **Verdacht** wird gespeichert und liegt mit „Dublettenverdacht zu Beleg …“ in der
  Prüfung. Ein Mensch entscheidet: Ist es dieselbe Rechnung, nicht freigeben (der Beleg
  bleibt in der Prüfung und wird nicht gebucht); ist es ein eigener Beleg (z. B. eine
  Gutschrift mit Bezug auf die Rechnungsnummer), mit Begründung freigeben.

Unabhängig davon meldet die Prüfregel `dublette` gebuchte Vorgänge mit gleichem Betrag und
Kontakt in einem engen Zeitfenster ([Kapitel 5](05-pruefen-und-freigeben.md#prüfregeln)).

## Belege prüfen und freigeben

**Wo:** CLI. Im Browser lässt sich das Original ansehen (`/belege/<ID>`, verlinkt aus der
Prüfschlange); Freigeben und Berichtigen gibt es dort nicht. Eine Liste der Belege zur
Prüfung mit „erneut erkennen“ ist **geplant** (P3).

1. Belege in der Prüfung auflisten:

   ```bash
   accounti belege liste --status pruefung
   ```

   Beispiel:

   ```
   ┏━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━━┓
   ┃ ID       ┃ Datei                          ┃ Art              ┃  Brutto ┃ Status   ┃
   ┡━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━━┩
   │ 04abad31 │ rechnung_unvollstaendig.txt    │ eingangsrechnung │  450.00 │ pruefung │
   │ 1e156cac │ sonstiges.txt                  │ sonstiges        │       — │ pruefung │
   │ 4d9a4488 │ minimum_cii.xml                │ eingangsrechnung │ 1190.00 │ pruefung │
   │ c93a6f94 │ fehler_rechenprobe_cii.xml     │ eingangsrechnung │  173.50 │ pruefung │
   └──────────┴────────────────────────────────┴──────────────────┴─────────┴──────────┘
   Prüfhinweise:
     04abad31  fehlt: Belegnummer, Belegdatum, Steuerausweis
     1e156cac  Belegart nicht erkannt
     …
   ```

   `--status` kennt `eingegangen`, `pruefung` und `erfasst`; ohne Angabe alle.

2. Das **Original** ansehen (Archiv bzw. Browser `/belege/<ID>`) und mit dem Prüfhinweis
   vergleichen.

3. Freigeben — mit den Berichtigungen, die nötig sind:

   ```bash
   accounti belege freigeben 1e156cac --belegart vertrag
   accounti belege freigeben 04abad31 --belegnummer 2026-117
   accounti belege freigeben c93a6f94 --grund "Steuer laut PDF-Ansicht 23,50 €, Lieferant informiert"
   ```

   Beispielausgabe:

   ```
   War zur Prüfung: fehlt: Belegnummer, Belegdatum, Steuerausweis
   Freigegeben: 04abad31 rechnung_unvollstaendig.txt — eingangsrechnung · 450.00 EUR · erfasst
   Nächster Schritt: accounti opos verbuchen
   ```

4. Rechnungen danach verbuchen (`accounti opos verbuchen`,
   [Kapitel 6](06-rechnungen-kontakte-opos.md)); Quittungen und sonstige Belege gleicht
   `bank abgleich` mit dem Bankumsatz ab ([Kapitel 4](04-bank-und-kontierung.md#belegabgleich)).

Optionen von `belege freigeben`:

| Option | Werte | Wirkung |
|--------|-------|---------|
| `--belegart` | `eingangsrechnung`, `ausgangsrechnung`, `quittung`, `kontoauszug`, `vertrag`, `sonstiges` | Belegart berichtigen (auch bei schon erfasstem, nicht verbuchtem Beleg) |
| `--steuer` | `13b`, `ig-erwerb`, `steuerfrei`, `ohne` | Steuerfall einer Rechnung **ohne** Steuerausweis: Steuerschuldnerschaft des Leistungsempfängers (§ 13b UStG), innergemeinschaftlicher Erwerb, steuerfrei (§ 4 UStG) bzw. Kleinunternehmer (§ 19 UStG); `ohne` hebt ein gelesenes Kennzeichen auf. Nur für Rechnungen, nur wenn Netto = Brutto |
| `--vorzeichen umkehren` | — | Beträge mit umgekehrtem Vorzeichen (Rechnung ↔ Gutschrift/Korrektur); nur mit `--grund` |
| `--belegnummer` | Text | Belegnummer nachtragen; eine gelesene ersetzen nur mit `--grund` |
| `--grund` | Text | Begründung, steht im Journal |
| `--von` | Name | handelnde Person ohne Benutzerverwaltung |

Regeln der Freigabe:

- **Grund ist Pflicht**, wenn der Beleg wegen Dublettenverdacht, Rechenprobe, gedrehtem
  Vorzeichen oder mehrdeutigem Titel in der Prüfung lag, und wenn die Freigabe das
  Vorzeichen umkehrt oder eine gelesene Belegnummer ersetzt (GoBD Rz. 58: Änderungen
  nachvollziehbar).
- Eine Rechnung ohne Lieferant oder ohne Betrag lässt sich nicht freigeben — die Rechnung
  beim Aussteller berichtigen lassen.
- Andere Beträge als das Vorzeichen ändert die Freigabe nicht. Falsch gelesene Beträge:
  Rechnung berichtigen lassen bzw. Beleg nach Klärung erneut einliefern.
- Ein schon **verbuchter** Beleg wird nicht mehr freigegeben oder berichtigt; dort gelten
  Korrektur und Storno der Buchung ([Kapitel 5](05-pruefen-und-freigeben.md)).
- Ein Beleg mit Status `eingegangen` muss erst gelesen werden (`belege erkennen`).
- Mit eingerichteten Benutzern braucht `belege freigeben` das Recht **buchen** (Rolle
  `buchhalter`) und den Einmalcode ([Kapitel 5](05-pruefen-und-freigeben.md#rollen-und-einmalcode)).

Achtung bei fehlenden Pflichtangaben: Die Freigabe macht den Beleg buchbar, ersetzt aber
keine Pflichtangabe. Für den Vorsteuerabzug braucht es eine Rechnung mit den Angaben nach
§ 14 Abs. 4 UStG (bis 250 € brutto die Kleinbetragsrechnung nach § 33 UStDV). Die Prüfregel
`pflichtangaben` meldet Lücken später ([Kapitel 5](05-pruefen-und-freigeben.md#prüfregeln)).
Im Zweifel mit dem Steuerberater abstimmen.

## Belegnachforderung

Fehlt zu einem Bankumsatz der Beleg, legt accounti eine Aufgabe „Beleg fehlt“ an und
entwirft auf Wunsch eine Anfrage an den Lieferanten. Nach GoBD Rz. 47 sind zehn Tage bis zur
Erfassung unbedenklich; danach wird es Zeit nachzufordern.

**Wo:** CLI. Die Aufgaben erscheinen auch in der Tagesübersicht per E-Mail oder Webhook
(`aufgaben erinnern`, [Kapitel 5](05-pruefen-und-freigeben.md#zurückstellen-rückfragen-und-aufgaben)).
Im Browser stehen die Aufgaben unter `/aufgaben` ([Kapitel 11](11-weboberflaeche.md#aufgaben)).

1. Fehlende Belege als Aufgaben anlegen — für einen Monat oder alles:

   ```bash
   accounti nachfordern --period 2026-04
   ```

   ```
   Beleg fehlt: 8 neu, 0 wieder offen, 8 offen, 0 hinfällig (Beleg eingetroffen oder belegfrei)
     #1 Beleg fehlt: 05.04.2026 780,25 € eBay Sarl
     #2 Beleg fehlt: 08.04.2026 -156,78 € Staples Deutschland GmbH
     #3 Beleg fehlt: 10.04.2026 -39,99 € Deutsche Telekom AG
     …
   ```

   Ein späterer Lauf schließt Aufgaben selbst als „hinfällig“, wenn der Beleg eingetroffen
   oder der Umsatz belegfrei ist.

2. Anfrage an den Lieferanten entwerfen (die Umsatz-ID zeigt `accounti bank offen`):

   ```bash
   accounti nachfordern anfrage b3240bfc --an rechnung@lieferant.example
   ```

   Ohne `--senden` wird **nichts** versendet; die Ausgabe zeigt Empfänger, Betreff und Text
   und endet mit „Entwurf — nichts gesendet. Senden: --senden (SMTP aus 'versand').“

3. Wirklich senden (eine Anfrage, SMTP aus dem Abschnitt `versand`; mit Benutzern Recht
   **buchen** und Einmalcode):

   ```bash
   accounti nachfordern anfrage b3240bfc --an rechnung@lieferant.example --senden
   ```

4. Trifft der Beleg ein: einliefern, abgleichen ([Kapitel 4](04-bank-und-kontierung.md#belegabgleich)).
   Gibt es keinen Beleg und braucht es keinen, die Aufgabe mit Begründung erledigen:
   `accounti aufgaben erledigen NR --text "…"`.

Einstellungen:

| Schlüssel | Bedeutung |
|-----------|-----------|
| `pruefung.nachforderung.betreff`, `.text`, `.antwort_an` | Vorlage der Anfrage; Platzhalter `{datum}`, `{betrag}`, `{verwendungszweck}`, `{gegenpartei}`, `{firma}`, `{antwort}` |
| `pruefung.belegfrei` | Umsätze ohne eigenen Beleg (z. B. Kontoführungsgebühren — der Kontoauszug ist der Beleg): `name`, `muster`, `feld`, `begruendung` |
| `aufgaben.fristen.beleg_fehlt` | Tage bis zur Fälligkeit ab Umsatzdatum (Beispielkonfiguration: 10) |
| `aufgaben.pruefung.beleg_fehlt_ab_betrag`, `beleg_fehlt_nach_tagen` | ab welchem Betrag bzw. nach wie vielen Tagen eine Aufgabe entsteht |
| `aufgaben.erinnerung` | Erinnerungsstufen, z. B. `beleg_fehlt: {stufen: [0, 7, 14]}` |

## Belegarchiv und Aufbewahrung

Jede Originaldatei liegt unverändert im **Belegarchiv**, bevor accounti sie liest:

- Ablage unter ihrem SHA-256-Hash (`archiv/belege/ab/cd/<hash>.<endung>`), schreibgeschützt,
  nie überschrieben. Dieselbe Datei liegt nur einmal dort.
- Es gibt bewusst **keinen Löschbefehl**. Aussondern nach Fristablauf ist ein eigener,
  protokollierter Vorgang und noch nicht umgesetzt.
- Mit `-g GESELLSCHAFT` hat jede Gesellschaft ihr eigenes Archiv; sonst gilt `--archiv` bzw.
  `ACCOUNTI_ARCHIV` (Standard `archiv/belege`).
- Das Archiv gehört in jede Sicherung (`accounti sicherung`,
  [Betrieb › Sicherung](../betrieb.md#sicherung-und-wiederherstellung)).

Aufbewahrungsfristen (§ 147 AO in der Fassung des BEG IV, § 14b UStG):

| Unterlage | Frist | Beginn |
|-----------|-------|--------|
| Buchungsbelege, Ein- und Ausgangsrechnungen | 8 Jahre | Schluss des Kalenderjahres des **Belegdatums**; ohne erkanntes Belegdatum ab Eingang |
| Bücher, Journal, Buchungen, Protokolle | 10 Jahre | Schluss des Jahres der letzten Eintragung |

accounti schreibt das Fristende an jeden Beleg (`aufbewahren_bis`). Ein gelesenes Belegdatum,
das mehr als ein Jahr vor dem Eingangsjahr liegt, gilt als möglicher Lesefehler und
verkürzt die Frist nicht. Die Frist läuft nicht ab, solange die Unterlagen für eine noch
offene Steuerfestsetzung von Bedeutung sind (§ 147 Abs. 3 Satz 5 AO). Was frühestens
ausgesondert werden **dürfte** (es wird nichts gelöscht):

```bash
accounti betrieb aufbewahrung --stichtag 2026-12-31
```

Einzelheiten, auch zu Kreditinstituten und Versicherungen (10 Jahre):
[Betrieb › Aufbewahrung und Löschkonzept](../betrieb.md#aufbewahrung-und-löschkonzept) und
[Kapitel 12](12-betrieb-und-sicherheit.md).

## Befehle im Überblick

| Befehl | Zweck | Rolle (mit Benutzern) |
|--------|-------|-----------------------|
| `belege kanaele` | verfügbare Kanäle | — |
| `belege import DATEI …` | Handimport | — (im Journal „ungeprüft“) |
| `belege abholen --kanal ordner\|email\|connector` | Kanal einmal leeren | — |
| `belege erkennen [--id ID]` | erneut lesen | — |
| `belege liste [--status …]` | Belege anzeigen | — |
| `belege freigeben ID [Optionen]` | aus der Prüfung freigeben, berichtigen | buchen + Einmalcode |
| `rechnung pruefen DATEI [--kosit]` | E-Rechnung prüfen, ohne Import | — |
| `kanaele zugang email\|connector NAME` | Passwort/API-Schlüssel verschlüsselt ablegen | — |
| `kanaele nachrichten` | verarbeitete Nachrichten mit Absender | — |
| `kanaele connectoren` | Connector-Typen und Prüfergebnis | — |
| `kanaele webhook token\|tokens\|widerrufen\|starten` | Webhook | — |
| `nachfordern [--period]` | Aufgaben „Beleg fehlt“ | — |
| `nachfordern anfrage UMSATZ [--senden]` | Anfrage an den Lieferanten | mit `--senden`: buchen + Einmalcode |

## Grenzen

- **Browser:** keine Belegliste, kein Hochladen, kein Freigeben im Browser — nur die
  Ansicht eines Belegs. Hochladen (auch per Handykamera) und die Liste der Belege zur Prüfung
  sind **geplant** (P3); Felder im Browser berichtigen ist auch dort nicht vorgesehen.
- **Kein automatisches Abholen:** Der geplante Lauf (`betrieb lauf`, Docker-Dienst `lauf`)
  führt `bank lauf` und `aufgaben lauf` aus, aber **nicht** `belege abholen`. Postfächer,
  Ordner und Connectoren holt ein eigener Cron-Eintrag ab. Der Webhook-Dienst ist im
  mitgelieferten `docker-compose.yml` nicht enthalten.
- **Beträge berichtigen:** `belege freigeben` ändert nur Belegart, Steuerfall, Belegnummer und
  Vorzeichen, keine Beträge, Daten oder Positionen.
- **Dubletten:** Ein Beleg mit Verdacht lässt sich nicht als „Dublette verwerfen“ markieren;
  er bleibt in der Prüfung, bis er freigegeben wird.
- **KI für Belege:** Die Option `--llm` nutzt ein fest eingestelltes Modell (Anthropic,
  Schlüssel aus der Umgebung) und **nicht** den Abschnitt `llm` der Konfiguration.
- **Connectoren:** nur der generische Typ `json`; das GetMyInvoices-Beispiel ist nicht gegen
  ein echtes Konto geprüft. Weitere Portale und JTL-Wawi stehen im [Bauplan](../bauplan.md).
- **KoSIT-Prüfung** braucht Java und das Prüftool (nicht im Docker-Abbild).
- **Aussondern** nach Fristablauf ist nicht umgesetzt; das Archiv wächst.

## Häufige Fehler

| Meldung | Ursache | Abhilfe |
|---------|---------|---------|
| `Datei nicht gefunden: …` | Pfad falsch (relativ zum aktuellen Ordner) | Pfad prüfen, ggf. absolut angeben |
| `Ordner nicht gefunden: eingang/belege` | Ordner-Kanal ohne angelegten Ordner | Ordner anlegen oder `--ordner` angeben |
| `Abgelehnt: …` (Ordner) | Typ nicht zugelassen oder zu groß | Datei prüfen; sie liegt in `abgelehnt/` |
| `Unbekannter Status '…'. Erlaubt: eingegangen, pruefung, erfasst` | Tippfehler bei `belege liste --status` | `pruefung` statt `zur_pruefung` |
| `Kein Beleg mit ID '…'` / `'…' ist mehrdeutig` | ID-Anfang falsch oder zu kurz | mehr Zeichen der ID aus `belege liste` |
| `Beleg … ist noch nicht gelesen — erst accounti belege erkennen` | Status `eingegangen` | `accounti belege erkennen` |
| `Freigabe nur mit --grund, weil …` | ernster Prüfhinweis, Vorzeichen oder Belegnummer geändert | Original prüfen, `--grund "…"` angeben |
| `Beleg …: Lieferant, Betrag fehlt — so lässt er sich nicht buchen` | Rechnung ohne Lieferant/Betrag | Rechnung beim Aussteller berichtigen lassen |
| `--steuer gilt nur für Rechnungen` | Steuerfall an Quittung o. Ä. | ohne `--steuer` freigeben |
| `… Netto … ≠ Brutto … — die Rechnung weist Steuer aus` | `--steuer 13b` usw. bei ausgewiesener Steuer | ohne `--steuer` freigeben; Rechnung ggf. berichtigen lassen (§ 14c UStG) |
| `Beleg … ist schon verbucht — die Buchungen korrigieren oder stornieren` | Beleg hat eine Buchung | `accounti korrigiere` bzw. `accounti buchung storniere` ([Kapitel 5](05-pruefen-und-freigeben.md)) |
| Eingangsrechnung erscheint als `ausgangsrechnung` | Lieferant trägt dieselbe USt-IdNr. bzw. denselben Namen wie `mandant` (oft: Beispielkonfiguration nicht angepasst) | `mandant.ust_id`/`name` prüfen; Beleg mit `belege erkennen --id …` neu lesen oder `--belegart eingangsrechnung` freigeben |
| `Scan ohne Textebene, aber keine OCR-Engine aktiv` | Tesseract fehlt | Tesseract mit Sprachpaket installieren, dann `belege erkennen` |
| `keine E-Rechnung (weder XRechnung noch ZUGFeRD)` | `rechnung pruefen` mit gewöhnlichem PDF | nur für E-Rechnungen; PDF über `belege import` aufnehmen |
| `KoSIT-Prüftool nicht gefunden in … (oder Java fehlt)` | `--kosit` ohne Prüftool | `scripts/pruefwerkzeuge_installieren.sh` oder ohne `--kosit` |
| Webhook antwortet 401/413/415 | Token falsch/widerrufen, zu groß, Typ nicht zugelassen | `kanaele webhook tokens`, Grenzen in `belegkanaele.webhook` |
