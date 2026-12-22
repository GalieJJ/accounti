# accounti — Architektur

## Überblick

accounti ist als Pipeline aufgebaut: Daten fließen in eine Richtung von Import über Klassifikation und Buchung bis zum Export. Jede Stufe kann unabhängig getestet und erweitert werden.

```
Belege ──┐
         ├── Abgleich → Klassifikation → Buchung → Export/BWA/Steuer/Abschluss
Umsätze ─┘                    ↑                        │
                              └── Lernschleife ────────┘
```

Der Belegstrang und der Umsatzstrang laufen im Abgleich zusammen — bewusst **vor** der
Klassifikation, damit die Kontierung den Beleg bereits kennt.

Welche Module in welcher Reihenfolge entstehen, steht im [Bauplan](bauplan.md).

## Designprinzipien

1. **Regelwerk vor KI**: Deterministische Regeln sind schneller, billiger und nachvollziehbar. Das LLM kommt nur zum Einsatz, wenn keine Regel greift.

2. **Nachvollziehbarkeit**: Jede Buchung speichert ihre Herkunft — ob per Regel oder LLM, mit welcher Confidence, und welche Begründung die KI gegeben hat.

3. **Supervisor hat das letzte Wort**: Nichts wird exportiert ohne menschliche Freigabe (zumindest in den ersten Versionen). Automatische Buchungen sind opt-in.

4. **DATEV-Kompatibilität**: Der Export muss 1:1 in DATEV importierbar sein. Kein "fast richtig".

5. **Erweiterbar**: Neue Bankformate, ERP-Quellen und Kontenrahmen sollen ohne Kernänderungen hinzufügbar sein.

6. **Unveränderbarkeit**: Was freigegeben oder exportiert wurde, wird nicht mehr überschrieben. Korrekturen sind Stornos mit Neubuchung; beide bleiben sichtbar und verweisen aufeinander. Das Journal ist fortlaufend und append-only. Vor der Freigabe darf ein Vorschlag frei korrigiert werden — die Grenze ist die Freigabe, und sie steht im Journal.

7. **Belegbezug**: Jede Buchung zeigt auf ihren Beleg oder trägt eine Begründung, warum sie belegfrei ist. Eine Zahlung ohne Beleg ist kein Randfall, sondern ein Befund.

Prinzip 6 und 7 ergeben sich aus den GoBD und sind der Grund, warum die Prüfmechanik ein eigener Baustein ist und nicht nebenbei entsteht.

## Module

### `importers/`

Importer wandeln Rohdaten einer Quelle in `Transaktion`-Objekte um — sie kennen nur ihr Format, keine Buchhaltungslogik.

Bank-CSVs laufen **konfigurationsgetrieben** über `profil.py`: Ein `BankProfil` beschreibt Trennzeichen, Encoding, Datums-/Betragsformat und die Spalten-Zuordnung; der generische `ProfilImporter` parst damit jede unterstützte Bank — ohne bankspezifischen Code.

- `profil.py` — `BankProfil` + `ProfilImporter`, eingebaute Profile (sparkasse, ing, dkb, volksbank, commerzbank), Auto-Erkennung (`erkenne_profil`) und Laden eigener Profile aus `config/banken.yaml`.
- `sparkasse.py` — dünner Wrapper um das Sparkasse-Profil (Rückwärtskompatibilität).
- Registry `BANK_IMPORTERS` (Bankname → einsatzbereiter Importer); `import bank --format auto` erkennt die Bank an den Spaltenüberschriften.

Marktplätze (Baustein 11) haben eigene Importer, die eine *Abrechnung* mit Posten liefern statt
Transaktionen — `marktplatz.py` (gemeinsame Parser, Länderdatei, Registry
`MARKTPLATZ_IMPORTER`), `amazon.py`, `ebay.py`, `paypal.py`, `shopify.py`. Geplant: `jtl.py`.

Kontoauszüge in Bankformaten:

- `mt940.py` — SWIFT MT940 nach DK-Belegung (`:61:`, `:86:` mit ?00/?20–?29/?30–?34/?60–?63,
  SEPA-Schlüssel), Saldenprobe je Auszug. *(vorhanden)*
- `camt.py` — camt.052/053/054 (.02 und .08), nur gebuchte Einträge, Bankreferenz, Storno
  (`RvslInd`), DTD/Entities im Parser abgelehnt (auch UTF-16), Saldenprobe. *(vorhanden)*
- `kontoauszug.py` — gemeinsames `Auszug`-Modell, Formaterkennung am Inhalt, Kontozuordnung
  (IBAN oder BLZ/Kontonummer; ein Konto ohne IBAN nimmt keine Auszüge eines Bankkontos an),
  `AuszugImporter` mit Kontoprüfung für `import bank --konto`.
  Registry-Einträge `mt940` und `camt`; `--format auto` erkennt sie vor den CSV-Profilen.
  *(vorhanden)*

### `belege/` *(vorhanden — [Baustein 2](specs/2026-08-10-belegerfassung.md))*

Bringt Belege ins System und macht Daten daraus. Kanäle folgen demselben Registry-Muster wie die Bank-Importer: `ordner`, `email`, `upload`, `webhook`, `connector` — jeder liefert nur Rohdatei plus Herkunft, keiner kennt Buchhaltungslogik.

- `erkennung.py` — E-Rechnung, PDF mit Textebene oder Scan? Strukturierte Daten schlagen immer OCR — außer bei ZUGFeRD MINIMUM/BASIC WL (keine Rechnung nach § 14 Abs. 4 UStG): Der Beleg geht zur Prüfung, die Steuersätze kommen aus der PDF-Ansicht, wenn deren Steuerzeilen zu den XML-Summen passen. Klassifiziert die Belegart (Eingangs-/Ausgangsrechnung, Quittung, Kontoauszug, …). Als Steuerangabe zählt auch ein Hinweis statt des Steuerausweises. `BelegErkenner` verbindet Format, Text, Regelwerk und LLM und ist der `erkenner` der Pipeline. *(vorhanden; E-Rechnungen werden bis Baustein 3 nur erkannt)*
- `extraktion.py` — Regelwerk: Belegnummer, Daten, Lieferant, USt-IdNr., IBAN (mit Prüfziffer), Zahlungsziel, Skonto („ohne Abzug“ = 0 %), Steuerzeilen (auch 0 %, mit Vorzeichen), Summen, Rechenprobe (auch Vorzeichen einheitlich). Hinweistexte (§ 13b, ig. Lieferung, § 19, § 4 UStG) werden das `steuerkennzeichen` des Belegs (UNTDID 5305: AE, K, E); ein Korrekturbeleg mit positiven Beträgen wird negiert. Belegnummer ist die eigene Nummer, nicht der Bezug („zur Rechnung Nr. …“). Steht vor dem Korrekturtitel eine Zeile wie ein Rechnungstitel, ist der Titel mehrdeutig (Beträge wie gedruckt, zur Prüfung). Belegtexte sind Fremddaten: Leerraum und Länge werden vor allen Mustern begrenzt (`begrenze_text`: 20 Leerzeichen, eine Leerzeile, 100.000 Zeichen — sonst Anfang und Ende, zur Prüfung; auch im Prüflauf), die Muster sind linear (Titel: atomare Gruppen, possessive Wiederholung; sonst Ansatz nur am Anfang einer Folge, begrenzte Länge). *(vorhanden)*
- `freigabe.py` — `belege freigeben`: Beleg aus der Prüfung → erfasst, mit Belegart, Steuerfall, Belegnummer oder umgekehrtem Vorzeichen (`--vorzeichen umkehren`); bei Dublettenverdacht, Rechenprobe, Vorzeichen und mehrdeutigem Titel nur mit Grund; verbuchte Belege nie. Journal `beleg_freigegeben` nur aus diesem Weg (`pruefung.ereignisse.belegfreigabe`), das automatische Neulesen steht als `beleg_geaendert`. *(vorhanden)*
- `ocr/` — steckbar über `OCR_ENGINES`; `tesseract` lokal als Default, damit die Zusage „Daten bleiben auf deinem Server" hält. Fehlt Tesseract, geht der Beleg mit Hinweis in die Prüfung. *(vorhanden)*
- `llm.py` — zweite Stufe, nur mit `--llm`. Der Belegtext geht maskiert hinaus (IBAN, USt-IdNr., E-Mail, Telefon, Lieferant, Belegnummer); das LLM füllt nur Lücken, das Regelwerk gewinnt. *(vorhanden)*
- `positionen.py` — Positionssplit. Eine Rechnung kann mehrere Konten betreffen; eine Kreditkartenabrechnung ist eine Datei mit vielen Umsätzen. *(vorhanden: eine Position je Steuersatz, Kreditkartenumsätze einzeln)*
- `dubletten.py` — Datei-Hash, dann Lieferant + Rechnungsnummer (bei anderem Bruttobetrag nur Verdacht — Gutschrift oder berichtigte Rechnung), dann Betrag + Datum im engen Fenster. *(vorhanden)*
- `archiv.py` — Originaldatei unverändert, content-adressiert, mit Aufbewahrungsfrist. Kein Löschpfad. *(vorhanden)*
- `kanaele/` — `BELEG_KANAELE`-Registry: `ordner`, `upload`, `email`, `webhook`, `connector`. Alle liefern nur Rohdatei plus Herkunft; `pruefung.py` prüft für E-Mail, Webhook, Connector und Ordner Typ am Inhalt (PDF, XML ohne DTD, JPEG, PNG, TIFF) und Größe (abgelehnte Dateien im Ordner nach `abgelehnt/`); der Handimport `belege import` (`upload`) prüft nicht — die Datei wählt der Anwender. `email.py` holt Anhänge per IMAP (UID-Befehle, `BODY.PEEK[]`, Ordner nur lesend, TLS mit Zertifikatsprüfung), Absender als Hinweis; `gedaechtnis.py` merkt verarbeitete Nachrichten in `kanal_nachrichten` (Ordner + UIDVALIDITY + UID, Message-ID) erst, wenn alle Anhänge aufgenommen sind; gelesen markiert oder verschoben wird eine Nachricht nur, wenn nichts abgelehnt wurde. `connector.py` ist Basisklasse und Registry `BELEG_CONNECTOREN` für Belegportale, `json_http.py` der generische JSON/HTTP-Connector. Geheimnisse nur als `${VAR}` oder im Tresor (`zugaenge.py`, AES-GCM wie `bank/tresor.py`). Konfiguration: Abschnitt `belegkanaele` (`einstellungen.py`). *(vorhanden)*
- `webhook/` — FastAPI-Endpunkt `POST /belege` für Fremdsysteme und Messenger-Weiterleitungen: Bearer-Token (gespeichert nur als SHA-256), Rohdaten/multipart/JSON, Größe und Typ werden geprüft, bevor etwas gespeichert wird; Aufnahmen je Prozess serialisiert. Start mit `accounti kanaele webhook starten`, TLS über einen Reverse-Proxy. *(vorhanden)*
- `pipeline.py` — `nimm_auf`: archivieren, Dubletten prüfen, optionalen Erkenner aufrufen, `Beleg` und Eingangsprotokoll speichern. Ein Fehler im Erkenner schickt den Beleg in die Prüfung, statt die Pipeline abzubrechen. *(vorhanden)*

### `erechnung/` *(teilweise — [Baustein 3](specs/2026-08-10-erechnung.md))*

Liest und schreibt strukturierte Rechnungen. Alle Formate werden auf ein gemeinsames Zwischenmodell nach EN 16931 abgebildet; die restliche Anwendung kennt nur dieses Modell, nie ein konkretes Format.

- `modell.py` — Zwischenmodell `Rechnung` mit BT-Nummern als Kommentar; Profilerkennung aus BT-24 (MINIMUM, BASIC WL, BASIC, EN 16931, EXTENDED, XRechnung). *(vorhanden)*
- `parser/` — XRechnung (UBL Invoice/CreditNote, CII), ZUGFeRD/Factur-X (das XML holt `belege/erkennung.py` aus dem PDF). DTDs und Entities werden abgelehnt. *(vorhanden)*
- `validierung.py` — fachliche Prüfungen mit Befunden nach Schweregrad statt „gültig/ungültig": Auswahl der EN-16931-Geschäftsregeln (Pflichtangaben, Rechenregeln BR-CO-10…16, Steuerkategorien S/AE/E/Z/K/G/O), XRechnung BR-DE-3/4/15, § 14 UStG, Steuersatz zum Land über `steuer/`. Bewusst strenger als XRechnung: Ohne USt-IdNr. oder Steuernummer des Verkäufers gibt es keinen Vorsteuerabzug, also einen Fehler. Die formale Prüfung gegen XSD und Schematron folgt. *(vorhanden)*
- `abbildung.py` — Zwischenmodell → `Beleg`: jede Zeile und jeder Nachlass/Zuschlag eine Position; die Steuer je Satz entspricht exakt der Aufschlüsselung der Rechnung. Gutschriften (Typ 381) mit negativen Beträgen. *(vorhanden)*
- `erzeuger/aufbau.py` — Entwurf + Firmendaten → Zwischenmodell. Geschäftsvorfall, Satz und Steuerbetrag liefert `steuer/UStBerechner`; hier wird nur auf die EN-16931-Kategorien abgebildet (S, AE mit Reverse-Charge-Hinweis, K mit Lieferanschrift, G). Dienstleistungen ins Drittland (Kategorie O) sind noch nicht unterstützt. *(vorhanden)*
- `erzeuger/cii.py` — Zwischenmodell → XRechnung 3.0 in CII-Syntax, Elementreihenfolge nach Schema. Round-Trip: der eigene Parser liest exakt das Modell zurück. *(vorhanden)*
- `kosit.py` — formale Prüfung mit dem KoSIT-Validator (Java) und der XRechnung-Konfiguration; installiert per `scripts/pruefwerkzeuge_installieren.sh` nach `.kosit/` (oder `ACCOUNTI_KOSIT_DIR`). *(vorhanden)*
- `erzeuger/zugferd.py` — ZUGFeRD-PDF (Profil XRECHNUNG): lesbare Rechnung nach DIN 5008 als PDF/A-3b mit fpdf2, Liberation Sans eingebettet (`schriften/`, SIL OFL), XRechnung als Anhang `xrechnung.xml` (AFRelationship *Alternative*), XMP mit Factur-X-Erweiterung. *(vorhanden)*
- `mustang.py` — formale Prüfung des PDF mit Mustang (veraPDF für PDF/A-3b plus Prüfung des eingebetteten XML). Prüfwerkzeuge liegen in `.pruefwerkzeuge/` (oder `ACCOUNTI_PRUEFWERKZEUGE`). *(vorhanden)*
- `ausstellung.py` — vergibt die Nummer (`nummernkreise`, Hochzählen per `UPDATE` in der Transaktion), erzeugt XRechnung und ZUGFeRD-PDF, prüft fachlich und formal (KoSIT, Mustang), archiviert beide und legt den Beleg der Ausgangsrechnung an. Scheitert eine Prüfung, wird zurückgerollt und die Nummer bleibt frei. Ausgestellte Rechnungen sind unveränderlich. *(vorhanden)*
- `versand.py` — versendet die archivierte Datei (nie neu erzeugt) per SMTP; Versandweg als Schnittstelle, damit Peppol später andocken kann; jeder Versuch steht in `versandprotokolle`. Zugangsdaten aus dem Abschnitt `versand`, Passwort per `${UMGEBUNGSVARIABLE}`. *(vorhanden)*
- `erzeuger/` — Ausgangsrechnungen. Die Steuer kommt vollständig aus `steuer/`; es gibt keine zweite Steuerlogik im Rechnungsschreiber.

### `bank/` *(vorhanden — [Baustein 5](specs/2026-08-10-bankanbindung-live.md))*

Holt Kontoumsätze selbst ab und führt sie mit Belegen zusammen.

- `provider.py` — Registry wie bei den Importern: `fints` (Direktverbindung, Default), `psd2` (Aggregator, opt-in), `datei` (der bestehende Dateiimport hinter derselben Schnittstelle, `datei.py`). Damit bleibt accounti ohne jede Bankverbindung vollständig nutzbar. Verlangt die Bank eine Freigabe, meldet der Provider das als Zustand am Konto. *(vorhanden: Schnittstelle, `datei`, `fints`; `psd2` folgt)*
- `tresor.py` — Zugangsdaten mit AES-GCM verschlüsselt, Schlüssel aus `ACCOUNTI_SCHLUESSEL`, das Chiffrat an das Konto gebunden. *(vorhanden)*
- `dubletten.py` — Dublettenschlüssel aus Konto, Datum, Betrag, Verwendungszweck, Gegenpartei und laufender Nummer gleicher Umsätze; gilt für Abruf und `import bank`. *(vorhanden)*
- `lauf.py` — Abruf aller Konten (ab Stand minus 14 Tage) und der geplante Lauf: abrufen → Kreditkarten → Marktplatz-Auszahlungen (`integrationen.auszahlung`, vor jeder Regel) → offene Posten zuordnen → abgleichen → kontieren; idempotent. Umsätze tragen das Sachkonto ihres Bankkontos. *(vorhanden)*
- `abgleich.py` — Beleg ↔ Umsatz, dreistufig: Referenz, exakter Treffer, unscharfer Vorschlag. Bewusst streng — ein falscher Abgleich begründet eine falsche Vorsteuer und ist teurer als ein fehlender. Abgeglichen werden Quittungen und sonstige Belege; Rechnungen laufen über offene Posten. Automatisch nur, was auf beiden Seiten eindeutig ist; zwei gleiche Belege werden zwei Vorschläge. *(vorhanden)*
- `abgleichslauf.py` — Tabelle `belegabgleiche` (vorgeschlagen/bestätigt/abgelehnt), Bestätigen verwirft konkurrierende Vorschläge, Bericht „Umsätze ohne Beleg / Belege ohne Umsatz“. *(vorhanden)*
- Bankkonten (`Bankkonto` in `models/`, Tabelle `bankkonten`) — IBAN, Sachkonto, Provider, Einstellungen, verschlüsselter Zugang, Abrufstand, Zustand; Zugangsdaten nie in Logs, nie im LLM-Prompt. *(vorhanden)*
- `fints.py` — Provider `fints` über python-fints (FinTS 3.0, PIN/TAN). Produkt-ID der
  Installation (Konto-Einstellung → `ACCOUNTI_FINTS_PRODUKT_ID` → `bank.fints.produkt_id`), Konto
  über die IBAN aus HKSPA, Umsätze als camt.052 (HKCAZ) oder MT940 (HKKAZ, roh) durch die eigenen
  Parser; das Format bleibt nach dem ersten Abruf fest (Wechsel nur ausdrücklich, ohne
  Überlappung), nur https. PIN abgelehnt → `ZugangAbgelehntError`, Zustand `zugang_abgelehnt`. Die Sitzung (Kundensystem-ID, BPD/UPD, TAN-Verfahren) liegt verschlüsselt im Zugang,
  sonst verlöre die Bank die 180-Tage-Ausnahme. Freigaben: ohne Rückfrage `FreigabeNoetigError`
  (Zustand `freigabe_noetig`), mit Rückfrage TAN-Eingabe bzw. Statusabfrage für die App.
  `richte_fints_ein` wählt TAN-Verfahren und -Medium. *(vorhanden)*
- `einstellungen.py` — Abschnitt `bank` (`fints`, `kreditkarte`) mit Standardwerten. *(vorhanden)*
- `kreditkarte.py` — Kreditkarte = eigenes Bankkonto mit eigenem Sachkonto plus Tabelle
  `kreditkarten` (Girokonto, Muster, Endziffern, Abrechnungstag). Umsätze per Provider oder aus
  der PDF-Abrechnung (Positionssplit aus `belege/`, Provider `abrechnung`); Abrechnungen
  (`kreditkartenabrechnungen`, `kreditkartenumsaetze`) mit Summe der Einzelumsätze; die
  Sammelbelastung auf dem Girokonto wird centgenau dagegen geprüft — Abweichung = Befund und
  Buchung zur Prüfung, nie ein Rundungsposten; solche Zuordnungen sind vorläufig und werden bei
  jedem Lauf neu bewertet (exakter Treffer gewinnt auch über Läufe), spät gelieferte
  Kartenumsätze werden nachgetragen, alte PDF-Abrechnungen mit schon gebuchter Belastung nicht
  von selbst übernommen; „mehrdeutig“ entscheidet ein Mensch (`trenne_belastung`). Gebucht wird
  „Kreditkarte an Bank“ (PDF-Karten) bzw. über Geldtransit (Karten mit Abruf; der Ausgleich nur
  gegen eine gleich hohe, bestätigte Belastung automatisch). Läuft in `bank lauf` vor den offenen
  Posten.
  *(vorhanden)*
- `abrechnung.py` — Provider `abrechnung` für Konten, deren Umsätze aus übernommenen
  Abrechnungen kommen (PDF-Kreditkarten); liefert beim Abruf nichts. *(vorhanden)*
- `dubletten.py` — … mit Bankreferenz (camt `AcctSvcrRef`, MT940 `//Referenz`) besteht der
  Schlüssel aus Konto, Datum, Betrag und Referenz (ohne laufende Nummer und Zweck); ohne sie zählt
  die laufende Nummer je Auszug bzw. Datei (`Abruf.abschnitte`, Folgeseiten gehören dazu).
  *(vorhanden)*
- `lauf.py` — … Konten auf `freigabe_noetig` oder `zugang_abgelehnt` ruft ein Abruf ohne
  Rückfrage nicht ab. *(vorhanden)*
- `provider.py` — … Rückfrage für Freigaben (`BankProvider(freigabe=…)`, `Freigabeanfrage`);
  geänderte Zugänge (Sitzung, Tokens) gibt der Provider in `Abruf.zugang` bzw.
  `FreigabeNoetigError.zugang` zurück, `rufe_ab` verschlüsselt sie neu. *(vorhanden)*

### `integrationen/` *(teilweise — [Baustein 11](specs/2026-08-10-integrationen-export.md))*

Bucht Marktplatz-Abrechnungen. Eine Abrechnung hat genau einen Abgleichspunkt gegen die Bank
(Amazon: Settlement-ID, eBay/Shopify: Auszahlung, PayPal: Zeitraum der Datei — PayPal ist ein
eigenes Konto mit Guthaben).

- `lauf.py` — Bericht archivieren (Beleg, Kanal `marktplatz`), Dubletten über Datei-Hash,
  Nachträge zu bekannten Abrechnungen (Marktplatz, Nummer) über den Inhalt der Posten,
  PayPal-Zeilen als Umsätze auf dem PayPal-Konto, Lieferschwelle je Kalenderjahr, Buchen,
  Abgleichen.
- `buchung.py` — Summenprobe (Abweichung = Befund, keine Differenzbuchung); Erlös je Bestellung,
  Gebühren je Art, Erstattungen, Einbehalte gegen das Verrechnungskonto; Steuer je
  Bestimmungsland über `steuer.umsatzsteuer`; Lieferschwelle.
- `auszahlung.py` — Auszahlung ↔ Bankumsatz exakt (erst alle eindeutigen Treffer, dann
  Befunde), in Fremdwährung mit Stichwort innerhalb `auszahlung_toleranz_prozent`, sonst
  Befund; Buchung „Bank an Verrechnungskonto“ mit `transaktion_id`, eine Kursdifferenz auf
  `kursdifferenz_aufwand`/`_ertrag`. „Schon gebucht“ ist nur ein Umsatz, der keinem Posten
  zugeordnet und nicht bloß Geldbewegung ist; steht er schon auf dem Verrechnungskonto (nach
  der vorgeschlagenen Korrektur), wird er zugeordnet und nur die Kursdifferenz umgebucht.
  Nummer vor Betrag: ein Umsatz mit der Nummer einer anderen bekannten Abrechnung (gespeichert
  oder aus demselben Bericht) scheidet aus; nennt einer die eigene, zählen nur die eigenen —
  auch ein schon gebuchter geht dann jedem Treffer vor; ein offener mit einer anderen, noch
  unbekannten Nummer derselben Form wird nicht zugeordnet (`auszahlung_andere_nummer`,
  Warnung). Mehrere gebuchte ohne Nummer nennt der Befund alle (`bankdaten` liest die Tage für
  die Voranmeldung). Ein Lauf erledigt einen Befund über einen Umsatz, den er nicht mehr so
  findet; eine Geldbewegung auf einem anderen Konto ist `auszahlung_umgebucht` (Warnung);
  steht ein als Erlös gebuchter Umsatz mit der eigenen Nummer neben einer früheren Zuordnung
  ohne sie, ist das „schon gebucht“, offen oder umgebucht `auszahlung_zweifel` (ebenso, wenn
  der zugeordnete Umsatz die Nummer einer inzwischen bekannten anderen Abrechnung nennt).
  „Dieselbe Form“ (Regel 4) heißt gleiche Länge und dieselben zwei ersten Ziffern, nicht
  hinter einer Kunden-, Mandats-, Rechnungs-, Bestell- oder Referenzangabe; ein Umsatz, der
  einziger Kandidat zweier Abrechnungen ist, bleibt offen (mehrdeutig), außer er nennt die
  Nummer einer — deshalb gleicht auch der Import einer Abrechnung alle ab; eine Zuordnung ohne
  Nummer (PayPal: ohne Stichwort) ist ein Hinweis. Kandidaten sind nur Bankumsätze (keine
  Kasse, keine Kreditkarte) und — ohne die eigene Nummer — keiner mit dem Stichwort oder der
  Abrechnungsnummer eines anderen Marktplatzes (PayPal nur, wenn es den Betrag erwartet; ein
  Datum ist keine Nummer) und keine Zahlung eines opos-Postens (Belegnummer — nicht als Teil
  eines Datums, `opos.zuordnung.im_datum` —, Richtung und Betrag; mit Stichwort und Betrag der
  Auszahlung der Hinweis `auszahlung_rechnung`; ein gebuchter mit Stichwort nur, wenn opos ihn
  gebucht hat). Weitere Hinweise neben dem Hauptbefund stehen in `Abgleich.hinweise`.
  „Schon gebucht“ (Fehler mit korrigiere-Befehl) nur mit Stichwort oder Nummer; nur der
  exakte Betrag ist `auszahlung_vielleicht_gebucht` ohne Befehl (ohne `bank_stichworte` eine
  Warnung, die auch die Voranmeldung zeigt). Die Kursdifferenz eines vorgebuchten Umsatzes in
  einem abgeschlossenen Monat geht auf den ersten offenen Tag des Geschäftsjahres, sonst
  `auszahlung_gesperrt`. `ordne_zu` (`marktplatz zuordnen`) ordnet von Hand zu oder löst
  (Storno der Bankbuchung, Journal, Hinweis als Merkmal für den Abgleich; nicht bei offenem
  opos-Vorschlag, nicht vor dem Abrechnungszeitraum); `Abgleich.umsaetze` hält `bank lauf`
  davon ab, einen Umsatz mit Befund zu kontieren oder opos zu geben, `classify` ebenso
  (`umsaetze_ohne_abgleich`: Abgleich im zurückgerollten Sicherungspunkt). Die Regel steht
  vollständig im Docstring des Moduls.
- `oss.py` — Quartalsmeldung aus den gebuchten OSS-Erlösen über `steuer.oss`, Abgleich der
  gebuchten mit der gemeldeten OSS-Steuer.
- `einstellungen.py` — Abschnitt `integrationen` mit Standardwerten (SKR03); OSS-Erlöskonten je
  Land, OSS-Umsatzsteuerkonto und Kursdifferenzkonten folgen `buchhaltung.kontenrahmen`
  (SKR04: 4320–4327, 3817, 6880/4840); `elster.lade_elster` ergänzt eigene OSS-Erlöskonten als
  Kz 45 und nimmt die OSS-Umsatzsteuerkonten aus den Steuerkonten der Voranmeldung.
- Tabellen `marktplatz_abrechnungen`, `marktplatz_posten`, `marktplatz_befunde`.

### `klassifikation/`

Die Klassifikations-Engine entscheidet, welches Konto zu einer Transaktion gehört.

**Dreistufiger Ansatz:**

```
Transaktion
    │
    ▼
┌──────────┐  Match?   ┌─────────┐
│ Regelwerk │──── Ja ──▶│ Buchung │  (Confidence = 1.0)
└──────────┘            └─────────┘
    │ Nein
    ▼
┌──────────┐  Conf > 0.85   ┌─────────┐
│   LLM    │───── Ja ──────▶│ Buchung │  (Confidence = LLM-Score)
└──────────┘                 └─────────┘
    │ Conf < 0.85
    ▼
┌──────────────┐
│ Zur Prüfung  │  → Supervisor-Queue
└──────────────┘
```

**Stufe 3 — Lernschleife** (`lernen.py`): Aus der Korrektur eines Kontierungsvorschlags entsteht
auf Wunsch eine Regel (Text-Muster: der ganze Name der Gegenpartei ohne Rechtsform, sonst das
erste Wort des Verwendungszwecks; nur ganze Wörter, Zahlungsrichtung des Umsatzes, Konten der
Korrektur mit dem Finanzkonto auf seiner Seite, Schlüssel der Neubuchung), mit Vorschau der
Treffer und der verdrängten Regel; trifft das Muster andere Gegenparteien oder jeden Kauf über
einen Zahlungsdienst oder hat der Umsatz keinen Namen der Gegenpartei, speichert
`pruefschlange.korrigieren` sie nur mit Bestätigung. Eine Korrektur darf das Finanzkonto nur
gegen ein anderes eingerichtetes Bankkonto tauschen (`Bankkontowechsel`, mit Warnung, ohne
Regel). Gelernte Regeln — auch Regexe aus `accounti lerne` — liegen
je Gesellschaft in der Tabelle `kontierungsregeln` (im Journal, nur deaktivierbar) und gehen in
`lade_regelwerk` vor der Regeldatei und den Standardregeln — die erste passende Regel gewinnt.
`buchhaltung.gelernte_regeln` schaltet sie auf automatisch, vorlegen oder aus. Bei Belegbuchungen
lernt der Kontakt sein Sachkonto. Jede Kontierung speichert Quelle, Regel und Begründung in
`kontierungsgruende` (auch Kreditkarte, Anlagen, Marktplatz, offene Posten; nur anfügen).

### `buchung/`

Erzeugt vollständige Buchungssätze (Soll/Haben) aus Klassifikationsergebnissen. Berücksichtigt Steuerautomatik, Belegverknüpfung, Kostenstellen.

`kontierung.py` ist der Kontierungslauf (`classify`): Ein Umsatz mit bestätigtem Beleg wird über `mit_beleg.py` aus dem Beleg gebucht — je Steuersatz ein Buchungssatz, Vorsteuer aus dem Beleg, Sachkonto aus Kontakt oder Regelwerk auf die Belegdaten; der Buchungssatz trägt Transaktion und Beleg; zahlt der Umsatz mehr oder weniger als der Beleg (Trinkgeld, Rundung), wird die Differenz eine eigene Zeile ohne Steuerschlüssel zur Prüfung. Umsätze, die der Marktplatz-Abgleich erwartet (`marktplatz.py`: Stichwort eines Marktplatzes bei Zahlungseingang, offene Aus-/Einzahlung einer importierten Abrechnung), bleiben offen. Alle anderen Umsätze gehen durch Regelwerk und LLM. Eine Buchung mit demselben Konto im Soll und im Haben legt der Lauf nie an — gleich aus welcher Quelle (Beleg, Regel, Gegenbuchung, LLM): Der Umsatz bleibt offen, `Kontierungslauf.umbuchungen` nennt ihn (meist eine Umbuchung zwischen eigenen Geldkonten). Belegbuchung und OPOS nehmen kein Zahlungsmittel, Personenkonto und kein Sammelkonto der Forderungen und Verbindlichkeiten aus Lieferungen und Leistungen (`lul_konten`) als Sachkonto — andere Bestandskonten (Wertpapiere, Festgeld) schon; Ausgangsbelege buchen auf die Erlöskonten des Kontenrahmens (`konten.erloeskonten`, OSS je Bestimmungsland SKR03 8320–8327, SKR04 4320–4327). Eine Buchung mit Soll = Haben lehnen auch Korrektur, Kassenbuch und Freigabe ab. Ob eine Regel automatisch bucht, entscheidet überall dieselbe Schwelle `llm.auto_buchen_schwelle` (`KlassifikationsEngine.auto_buchen_schwelle`, Standard `mapper.AUTO_SCHWELLE` = 0,95): ohne Beleg, für das Sachkonto einer Belegbuchung (`kontiere_beleg`) und in `opos verbuchen`. *(vorhanden)*

Zweiter Pfad über Personenkonten (`opos/verbuchung.py`): Liegt ein erfasster Beleg vor, wird gegen Kreditor bzw. Debitor gebucht und ein offener Posten erzeugt; der Buchungssatz trägt dann `beleg_id` statt `transaktion_id`. Der bestehende Pfad (Bankbuchung ohne Beleg) bleibt — für Gebühren, Zinsen und Ähnliches ist er weiterhin richtig. *(vorhanden)*

### `kontakte/` *(vorhanden — [Baustein 4](specs/2026-08-10-kreditoren-debitoren-opos.md))*

Debitoren- und Kreditorenstammdaten mit Personenkontonummern aus den Nummernkreisen des Kontenrahmens (Abschnitt `buchhaltung`, Standard 10000–69999 / 70000–99999). `erkennung.py` findet Kontakte über IBAN, dann USt-IdNr., dann den normalisierten Namen (Rechtsform, Satzzeichen, Umlaut-Schreibweisen egal) — greift nichts, geht die Neuanlage zur Prüfung, statt still zu passieren. Ein Treffer darf dem Beleg nicht widersprechen: Eine andere USt-IdNr. ist ein anderes Unternehmen (auch bei gleicher IBAN oder gleichem Namen), ein anderes Land schließt einen Namenstreffer aus, Kunden aus eigenen Rechnungen brauchen dazu gleiche PLZ oder E-Mail; gleiche IBAN mit anderem Namen ist ein Treffer mit Widerspruch (Buchung zur Prüfung). `land_aus_kennung` leitet das Land aus USt-IdNr. bzw. IBAN ab. `dienst.py` legt an, vergibt das Personenkonto der Rolle und ergänzt fehlende Angaben, ohne vorhandene zu überschreiben. *(vorhanden)*

`ustid.py` führt die qualifizierte Bestätigungsabfrage beim BZSt durch (eVatR-REST-API `POST https://api.evatr.vies.bzst.de/app/v1/abfrage`; die XML-RPC-Schnittstelle ist seit 30.11.2025 abgeschaltet) und protokolliert sie revisionssicher: Tabelle `ustid_pruefungen` mit Rohanfrage und Rohantwort, laufender Nummer und SHA-256-Hash-Kette; Änderungen und Löschungen scheitern am ORM, unter SQLite zusätzlich an Triggern; `pruefe_protokoll()` findet Lücken und veränderte Einträge. Bestätigt ist eine Nummer erst mit `evatr-0000` aus einer qualifizierten Abfrage, bei der Name und Ort nicht abweichen; es zählt die jüngste aussagekräftige Antwort innerhalb von `ustid_pruefung.max_alter_tage`. Erst damit steht die in `steuer/umsatzsteuer.py` implementierte Regel „EU + B2B mit USt-ID → 0 %" auf einer belastbaren Grundlage: `erechnung/ausstellung.py` stellt K und AE ohne Bestätigung nicht aus, `opos/verbuchung.py` bucht solche Erlöse nur zur Prüfung. *(vorhanden)*

### `opos/` *(vorhanden — [Baustein 4](specs/2026-08-10-kreditoren-debitoren-opos.md))*

Offene Posten mit Fälligkeit, Skontofrist und Restbetrag. `verbuchung.py` macht aus einem erfassten Beleg die Buchungen je Steuersatz (Eingang: Sachkonto aus Kontakt-Vorschlag, Regelwerk oder Standard zur Prüfung, Steuerfall AE → Schlüssel 94, K → 19 zur Prüfung; Ausgang: Erlöskonto nach Steuerkategorie der E-Rechnung) und den Posten; jeder Beleg genau einmal, jeder in eigenem Savepoint. Eine Position ohne Satz wird brutto gebucht (`buchung/steuergruppe.py`, gemeinsam mit `buchung/mit_beleg.py`), eine Gutschrift mit getauschten Seiten; bei Bilanzierung und Eingang im Folgejahr geht die Vorsteuer auf 1548 (SKR04 1434) und wird zum ersten offenen Tag des Eingangsmonats umgebucht — nur der Abzug: eine Gutschrift mindert die Vorsteuer zum Belegdatum (§ 17 Abs. 1 S. 8 UStG), später gebucht zur Prüfung; der § 13b-/Erwerbsteil bucht zum Tag, an dem die Steuer des Empfängers entsteht (`steuer/leistungszeitpunkt.steuertag_empfaenger`: § 13b Abs. 1 Leistungsmonat, sonst Rechnung, spätestens Ende des Folgemonats; Gutschrift nur bei negativem Netto des Steuerfalls, eine Nachlasszeile nicht; bei EÜR nie ins Vorjahr; Hinweis bei übermittelter Voranmeldung). Eine Gutschrift mit Bezug (BT-25) bucht auf den Debitor der Rechnung, wenn der Käufer derselbe ist und keinen anderen Kontakt genauer trifft, und wird mit ihr verrechnet. `abstimmung.py` vergleicht den Saldo jedes Personenkontos mit der Summe seiner offenen Posten zum Stichtag — die Posten aus derselben Stichtagsliste wie `opos liste --stichtag` (`auswertung.stand_zum`, Zahlungen und Verrechnungen aus `postenbewegungen`, ein an mehreren Tagen gebuchter Beleg bis zur letzten Teilbuchung nur mit dem gebuchten Teil aus `belegbuchungen`; Prüfregel `personenkonto_op`, Abschlussprüfung `personenkonten`). `auswertung.py` liefert OPOS-Liste, Fälligkeitsstaffel und Summen je Kontakt. *(vorhanden)*

`zuordnung.py` ordnet Banktransaktionen dreistufig zu — Referenz (Belegnummer im Verwendungszweck), exakt (einziger Posten des Kontakts über den Betrag), unscharf (Skonto ohne Referenz, Sammelzahlung als Teilmengensumme, Teilbetrag, Betrag ohne Kontakt). Automatisch gebucht wird nur Eindeutiges; der Rest wird Vorschlag. Belegnummern zählen nur an Wortgrenzen und nicht, wenn ihre Ziffern nur als Datum im Zweck stehen („EREF+20260315…“, „vom 2026-03-15“ für 2026-0315, „RE 2026-03-15“ für RE-2026-0315 — ohne erkannten Zahler dann nur ein Vorschlag, neben einer echten Referenz gar nicht); nennt der Zweck nur Posten eines anderen Kontakts als des erkannten Zahlers, wird nichts automatisch gebucht. Als Guthaben zählen nur Posten der Zahlungsrichtung mit negativem Rest — keine Aufrechnung über zwei Personenkonten; in der Handzuordnung tilgt eine Gutschrift nur Posten desselben Kontakts. Posten mit negativem Rest (Gutschrift, Guthaben aus Überzahlung) nehmen teil: Erstattungen tilgen sie, Saldozahlungen verrechnen sie; `verrechnung.py` gleicht gegenläufige Posten desselben Kontakts ohne Buchung aus (Tabelle `verrechnungen`, Journal), `zahlungslauf.ordne_von_hand` ist die Handzuordnung. `ausgleich.py` bucht Zahlung und Skonto — das Skonto anteilig nach den Bruttoanteilen der Rechnung auf ihre Steuersätze verteilt, Netto und Steuer je Anteil aus `steuer/`, also immer mit Vorsteuer- bzw. Umsatzsteuerkorrektur; bei § 13b und ig. Erwerb (94/91, 19/18) zählt nur das Netto, und das Skonto bucht mit demselben Schlüssel (Steuer aus dem Netto). `zahlungslauf.py` verbindet beides, reserviert vorgeschlagene Posten und speichert jede Zuordnung in `zahlungszuordnungen`; `classify` kontiert nur noch Transaktionen ohne Buchung und ohne Zuordnung. *(vorhanden)* `zuordnung.py` ordnet Zahlungen dreistufig zu (Referenz, exakt, unscharf), `ausgleich.py` bucht den Ausgleich — bei gezogenem Skonto immer **mit** anteiliger Steuerkorrektur, nie als reine Betragsdifferenz.

### `zahlung/` und `mahnwesen/` *(vorhanden — [Baustein 6](specs/2026-08-10-zahlungsverkehr-mahnwesen.md))*

`zahlung/vorschlag.py` erzeugt aus offenen Verbindlichkeiten die Vorschlagsliste zum Stichtag:
Skontoposten, sobald ihre Skontofrist in den Planungshorizont (`zahlung.vorlauf_tage`) fällt, vor
fälligen Posten, mit Grund je Position; Gutschriften, gesperrte Kontakte und Posten aktiver Läufe
werden mit Grund ausgeschlossen. `zahlung/freigabe.py` führt den Zahlungslauf als Zustandsautomaten
(Entwurf → freigegeben → eingereicht → ausgeführt, Storno aus den ersten drei) mit Protokoll
(`zahlungslauf_protokoll`, nur anfügen), optionalem Vier-Augen-Prinzip und Freigabe-Hash; die
Zahlungen frieren Empfänger, IBAN, Betrag und Verwendungszweck ein und sind nach der Freigabe am
ORM gesperrt; ein eindeutiger Index auf `zahlungen.sperre` lässt einen Posten nie in zwei aktive
Läufe. `zahlung/pruefung.py` prüft blockierend — eine IBAN, die vom Stammsatz oder von der Rechnung
abweicht, stoppt den Lauf, bis der Stammsatz geändert oder die Abweichung mit Grund geklärt ist;
ebenso ein Posten, dem `opos zuordnen` schon einen Bankumsatz vorschlägt, und Empfänger außerhalb
des EWR (dort verlangt SEPA den BIC).
`zahlung/sepa.py` schreibt `pain.001.001.09` nach DK-TVS GBIC_5 (DFÜ-Abkommen Anlage 3), speichert
die Datei im Lauf und gibt sie nur noch byte-gleich aus. Ausgeglichen wird nie hier, sondern über
den Bankumsatz (`opos zuordnen`); `zahlung abgleichen` setzt danach „ausgeführt“. Die Einreichung
über den Bank-Provider fehlt noch — der Dateiweg funktioniert ohne jede Bankverbindung.

`mahnwesen/` liest Stufen aus dem Abschnitt `mahnwesen` (Karenz, Mindestbetrag, Stufenabstand,
Gebühr und Zinsen je Stufe), ermittelt je überfälligem Posten die nächste Stufe (keine wird
übersprungen, die nächste erst nach Ablauf der Frist der letzten), stuft Kunden als Unternehmer
oder Verbraucher ein (Kontakt → Ausgangsrechnung → USt-IdNr. → Standard Verbraucher), bestimmt
den Verzugsbeginn nach § 286 BGB (erste versendete Mahnung, vereinbartes Zahlungsziel,
30-Tage-Regel) und rechnet ab da Verzugszinsen nach § 288 BGB taggenau (act/365)
mit der Basiszinssatz-Tabelle aus `mahnwesen/basiszins.py` — jeder Satz mit Gültigkeitszeitraum,
Teilzahlungen aus den Zahlungszuordnungen zeitanteilig, die 40-€-Pauschale mit Anrechnung der
Mahngebühren; Gebühren verlangt eine Mahnung nur für Mahnungen im Verzug. Mahnungen sind Entwürfe, bis sie versendet werden (PDF mit fpdf2, Text oder E-Mail
über den Versandweg aus `erechnung/versand.py`); dann zählt die Mahnstufe am offenen Posten hoch,
das PDF liegt im Belegarchiv, und die versendeten Mahnungen sind die Historie.

### `pruefung/` *(vorhanden — [Baustein 7](specs/2026-08-10-belegvollstaendigkeit-gobd.md))*

Die Mechanik hinter den Prinzipien 6 und 7.

- `regeln/` — Registry `PRUEFREGELN` (`registriere_pruefregel`): Regel = `name`, `kategorie`,
  `schwere`, `beschreibung`, Pydantic-`Parameter` (Schwellen) und `pruefe(kontext, p)`;
  liest nur. `vollstaendigkeit.py` (Umsatz ohne Beleg über `offen_in_der_bank`, Rechnung ohne
  Zahlung, Nummernkreise, Kontoauszüge über `export/kontoauszuege.pruefe_auszuege` und
  Kontoauszugssalden), `richtigkeit.py` (Pflichtangaben, Rechenprobe, Steuerschlüssel ./.
  Sachkonto über die mitgelieferte `pruefung/skr03.yaml` — DATEV-Automatikkonten — und
  `steuer/kennziffern`, Steuersatz zum Land, Adressat, ig. Erwerb gegen das
  USt-IdNr.-Protokoll, Dubletten), `zeitgerechtheit.py`, `ordnung.py`. *(vorhanden)*
- `belegangaben.py` — liest Pflichtangaben aus dem archivierten Original (E-Rechnung,
  Textebene, OCR auf Wunsch). *(vorhanden)*
- `einstellungen.py` — Abschnitt `pruefung` (`lade_pruefung`). *(vorhanden)*
- `nachforderung.py` + `aufgaben_anbindung.py` — ersetzt den Prüflauf `beleg_fehlt` aus
  Baustein 8 durch den mit Schwellen und `belegfrei`-Mustern; Anfrage an den Lieferanten als
  Entwurf, Versand nur auf Befehl. *(vorhanden)*
- `journal.py` + `ereignisse.py` — Journal (`journal`, nur anfügen, SHA-256-Kette,
  SQLite-Trigger); Sitzungsereignisse `before_flush`/`after_flush` schreiben je Vorgang einen
  Eintrag (Buchungen, Belege, verworfene Dubletten, Zahlungslauf- und Abschlussprotokoll),
  `do_orm_execute` sperrt Massenänderungen; jede schreibende Transaktion hält ab dem ersten
  Flush mit Journal- oder Sperrbezug die Schreibsperre (`schreibsperre`). `pruefe_journal`
  prüft Kette, Anker, Übernahmen, Verlauf je Objekt und den Bestand (Buchungen, Belege,
  Verrechnungen, Sperren) aus einem Stand (`lesestand`: PostgreSQL-Schnappschuss, SQLite-Lesetransaktion).
  Person und Grund aus `person.journal_kontext` — mit Benutzern setzt ihn die Rechteprüfung
  der CLI (`befehle.handelnde_person`, geprüft), im Browser die Sitzung
  (`api/handeln.im_namen`), für API-Token die REST-API; jede andere
  Person kennzeichnet `fuege_an` als „(ungeprüft)“, sobald die Datenbank zu einer
  Benutzerverwaltung gehört. Erfasst sind auch die gelernten Kontierungsregeln
  (`kontierungsregeln`, mit Bestandsabgleich). *(vorhanden)*
- `storno.py` — Freigabe, Korrektur (Vorschlag direkt, freigegeben per Storno mit
  Neubuchung), Storno als Gegenbuchung, Export-Vermerk; die Sperre freigegebener Buchungen
  sitzt in `ereignisse.py`. Bei einer Belegbuchung bestimmt der Beleg die Richtung: Eine
  Korrektur, die die Seiten vertauscht (ein Konto wechselt die Seite, die aus den Konten
  bestimmte Sachseite — `kennziffern.sachseite_aus_konten` — oder die Seite des
  Erfolgskontos dreht, eine Kennziffer der Voranmeldung kehrt um —
  `kennziffern.kennziffern_der_buchung`, auch eine neue negative), lehnt `korrigiere` ab
  (§ 14c, § 17 UStG — Berichtigung als eigener Beleg) — gegen jeden früheren Stand der
  Korrekturkette (`fruehere_staende`: `buchungskorrekturen` und Journal; ein Altbestand
  zählt ab seinem Richtungswechsel), ohne bestimmte Seite gegen die der Rechnung (nicht bei
  Zahlung, Erstattung, Verrechnung, Skonto zur gebuchten Rechnung). Den Schlüssel, den der
  Beleg vorgibt (`schluessel_laut_beleg`), nimmt jede Korrektur an; auf einem Eingangsbeleg
  ist ein Umsatzsteuerschlüssel ein Fehlschlüssel (`eingangsbeleg` — ohne eindeutige
  Belegart entscheidet die Buchung: ein Erlös ist kein Eingang); ein Storno ohne Neubuchung, nach dem ausgewiesene USt
  eines Belegs je Satz nicht mehr wirksam gebucht ist (`ust_luecken`), warnt (Prüfregel
  `beleg_ust_ohne_buchung`). *(vorhanden)*
- `perioden.py` — Monatsabschluss (`periodenabschluesse`) neben der Jahressperre aus
  Baustein 12: gemeinsame Fehlerklasse (`PeriodeGesperrtError` ist ein `JahrGesperrtError`),
  gemeinsames Abschlussprotokoll, `sperre_am`. *(vorhanden)*
- `verfahrensdoku.py` — Verfahrensdokumentation aus Konfiguration, Datenbank, Systemdatenbank
  (Benutzer, Rollen, Freigabewege) und Code-Standards (GoBD Rz. 151 ff.), Markdown/PDF,
  Fassung mit Stichtag im Journal. Zu einem Stichtag (`--stichtag`, Standard heute) liest sie die
  Einstellungen der Datenbank der Sitzung bis zum Ende des Tages (`einstellungen.zum_stichtag`)
  und hängt die Änderungen der Einstellungen bis dahin an (`einstellungen.verlauf`, Journal
  `einstellung_standards`); Benutzer, Mengen und Datei-Abschnitte nach heutigem Stand — ein
  Abschnitt, den die Datei heute festlegt, obwohl zum Stichtag Versionen vorlagen, ist
  gekennzeichnet (`_uebergangen`). Datenbanksystem aus dem Dialekt der Sitzung; jeder Freitext
  aus Datei, Datenbank oder Aufruf (Namen, Gründe, Feldnamen, Kopfdaten, Postfach, Webhook,
  Connector, Bank, Regeln, Modell, Eskalation, Pfade, Fehlertexte) über `anzeige.maskiere`
  (`_frei` bzw. `_zelle(maskiere(…))`), das PDF trennt Zeilen nur am Zeilenumbruch.
  *(vorhanden)*

Befehle: `accounti pruefen`, `nachfordern`, `journal`, `buchung`, `periode`,
`verfahrensdoku`; `korrigiere`, `bestaetige`, `review` aus `cli.py` nutzen `storno.py`.
Tabellen in `db/tabellen_pruefung.py`, Migration `ddc9a184ddb4`.

### `aufgaben/` *(vorhanden — [Baustein 8](specs/2026-08-10-aufgaben-rueckfragen.md))*

Alles, was ein Mensch entscheiden muss, an einem Ort. Eine `Aufgabe` (`models/aufgaben.py`)
zeigt auf `Objekt(typ, id)` — Buchung, Beleg, Transaktion, offener Posten, Kontakt, Bankkonto
oder einen Typ, den ein anderer Baustein mitbringt (z.B. `frist`). Art und Objekttyp sind
freie Bezeichner; `objekte.py` beschreibt und löst die bekannten Typen auf
(`registriere_objekttyp`).

- `erzeugung.py` — die Schnittstelle für andere Bausteine: `melde_aufgabe` ist idempotent über
  den Schlüssel `art|objekt_typ|objekt_id` (eindeutiger Index, auch bei parallelen Läufen);
  ein zweiter Aufruf aktualisiert; ein Versionszähler verhindert, dass ein Lauf die Änderung
  eines Menschen überschreibt. `schliesse_wenn_erledigt` setzt `hinfaellig` (System),
  `erledige` setzt `erledigt` (Mensch) — erledigt bleibt erledigt, hinfällig öffnet sich wieder,
  wenn der Anlass zurückkehrt. Kommentare und Rückfragen hängen an Aufgabe und/oder Objekt;
  der Verlauf ist nur anfügbar. *(vorhanden)*
- `prueflaeufe.py` — Registry `PRUEFLAEUFE`: `kontierung_pruefen`, `beleg_fehlt` (über
  `bank/abgleichslauf.offen_in_der_bank`), `beleg_pruefen`, `kontakt_pruefen`, `bank_freigabe`.
  Prüfläufe lesen nur; `gleiche_ab` meldet die Anlässe und schließt Aufgaben ohne Anlass im
  geprüften Umfang. *(vorhanden)*
- `zustaendigkeit.py` — Regeln `wenn → an | rolle` aus `aufgaben.zustaendigkeit`; ohne Treffer
  unzugewiesen = gemeinsame Liste. *(vorhanden)*
- `erinnerung.py` — Stufen in Tagen nach Fälligkeit (Standard 0/3/7, je Art), die letzte
  eskaliert. *(vorhanden)*
- `benachrichtigung.py` — Tagesübersicht je Empfänger statt Einzelmeldungen, Kanal-Registry
  `KANAELE`: `email` (SMTP aus `versand`, `Auto-Submitted` nach RFC 3834), `webhook` (JSON mit
  `text`); Protokoll `aufgaben_benachrichtigungen`, höchstens eine Übersicht je Empfänger, Kanal
  und Tag, als gemeldet gilt nur Zugestelltes; der Webhook-Text ist gegen fremdes Markup
  entschärft. *(vorhanden)*
- `anbindung.py` — lädt `accounti.<baustein>.aufgaben_anbindung` aller Bausteine, bevor
  Prüfläufe, Objekttypen oder Kanäle gelesen werden. *(vorhanden)*

Intern gedacht: kein Portal für externe Nutzer.

### `steuer/`

Vollständiges Umsatzsteuer-Modul mit vier Komponenten:

- **`eu_steuersaetze.py`** — Datenbank aller 27 EU-Steuersätze + UK mit Verlauf: jeder Stand trägt `gueltig_ab`, `steuersatz_fuer_land(land, stichtag)` nimmt den Satz am Tag der Leistung (Normal, ermäßigt, super-ermäßigt, Parksatz, Währung, OSS-Fähigkeit, Quelle). Keine Konfigurationsdatei — eine Satzänderung ist ein neuer Stand in der Tabelle.

- **`umsatzsteuer.py`** — Kern-Engine für USt/VSt-Berechnung:
  - Geschäftsvorfall-Bestimmung (Inland / EU-OSS / EU-B2B-RC / Drittland)
  - Netto ↔ Brutto-Umrechnung mit korrektem Steuersatz
  - Steuerkonten-Zuordnung (USt 1776/1771, VSt 1576/1571, OSS-Sammelkonto 1767; je
    Kontenrahmen `oss_ust_konto`: SKR04 3817 — OPOS über `buchung.konten.erloeskonten`)
  - DATEV BU-Schlüssel und ELSTER-Kennziffern
  - Vorgabe der OSS-Erlöskonten (SKR03 8320–8327, SKR04 4320–4327 für acht Länder)

- **`oss.py`** — One-Stop-Shop-Engine:
  - €10.000-Schwellenwertprüfung
  - Quartalsmeldung mit Aufschlüsselung nach Land und Steuersatz
  - Abgabefristen-Berechnung
  - CSV-Export der Meldung

- **`voranmeldung.py`** — USt-Voranmeldung:
  - Alle ELSTER-Kennziffern (Kz 81, 86, 41, 43, 66, 89...)
  - Zahllast-Berechnung (USt − VSt)
  - OSS-Umsätze als Info-Zeile (nicht Teil der VA)
  - Text-Zusammenfassung für Review

```
Transaktion
    │
    ▼
┌──────────────────────┐
│ Geschäftsvorfall?    │
│                      │
│ Käufer DE? ─────────▶ Inland (19%/7%)
│ B2C-Dienstleistung? ▶ Inland (§ 3a Abs. 1), elektronisch: OSS (EU)
│ Käufer EU + B2C? ───▶ OSS (Steuersatz Bestimmungsland, Fernverkauf)
│ Käufer EU + B2B? ───▶ ig. Lieferung (0%, Reverse Charge)
│ Käufer Drittland? ──▶ Ausfuhr (0%)
└──────────────────────┘
    │
    ▼
  Buchungssatz mit korrekter Steuer
  + Steuerkonto + DATEV-Schlüssel
  + ELSTER-Kennziffer
```

### `elster/` *(teilweise — [Baustein 9](specs/2026-08-10-steuermeldungen-elster.md))*

Die Rechenlogik liegt in `steuer/`; hier kommen Datensatz, Abgabe und Nachweis dazu.

- `konfiguration.py` — Abschnitt `elster` (`lade_elster`), alles optional. *(vorhanden)*
- `steuernummer.py` — Steuernummer des Landes → 13-stelliges ELSTER-Format, Finanzamtsnummer. *(vorhanden)*
- `datensatz.py` — ELSTER-XML (TransferHeader/NutzdatenHeader v11, Nutzdaten `ustva/v{Jahr}`, Kz09 = Hersteller-ID nur bis 2026) für Voranmeldung und Dauerfristverlängerung; interne Prüfung inkl. nachgerechneter Kz 83. *(vorhanden)*
- `uebermittlung.py` — Schnittstelle `Uebermittler` (`pruefe`, `sende`), `AttrappenUebermittler`, Auswahl: ERiC nur mit Bibliothek, Zertifikat und PIN-Datei. *(vorhanden)*
- `eric.py` — ERiC über ctypes (Mt-API: Instanz, Zertifikat, `EricMtBearbeiteVorgang` mit EBV-8 zum Prüfen und EBV-6 zum Senden, Transferticket und PDF; Plugins aus `plugins2`). *(vorhanden, nicht gegen ELSTER erprobt)*
- `pin.py` — Zertifikats-PIN mit dem Tresor aus `bank/` verschlüsselt in einer Datei außerhalb der Datenbank. *(vorhanden)*
- `freigabe.py` — Freigabe durch einen Menschen, gebunden an den Hash der Formularwerte; eine erfolgreiche Abgabe verbraucht jede Freigabe derselben Werte bis zur genutzten (`unverbrauchte`). Mit `elster.vier_augen` zwei Personen (`person_fuer_freigabe`: Benutzer aus dem Einmalcode, sonst Anmeldename; Vermerk in `hinweise`), `stand_der_freigaben` für Anzeigen. Den Schalter nimmt `wirksamer_schalter`: geladener Stand ODER jüngste Datenbank-Version (`einstellungen.leser.datenbank_version`), eine Konfiguration kann eine eingeschaltete Version nicht abschalten (die Stufen der Lockerungen lesen ihn ebenso, `stufen.NUR_EINSCHALTBAR`); eine erste Freigabe mit Vermerk trägt auch ohne Schalter nie allein (`offene_freigabe`). *(vorhanden)*
- `protokoll.py` — Tabelle `steuermeldung_protokolle`: Datensatz, Ticket, Zeitpunkt, Ergebnis, Prüfbericht, Serverantwort; nur anfügen, Hash-Kette, SQLite-Trigger, Datensatz und PDF im Belegarchiv; `pruefe_protokoll()` findet Lücken, Änderungen und veränderte Archivdateien. Eine berichtigte Anmeldung tritt daneben. *(vorhanden)*
- `zahllast.py` — Zahllast als Eigenbeleg, Buchung 1780 (SKR04 3820) an Kreditor „Finanzamt“ und offener Posten zur Abgabefrist, Erstattung als Forderung; Berichtigung bucht die Differenz und verrechnet sie mit dem offenen Posten; Sondervorauszahlung auf 1781/3830; `buche_fehlende` holt gescheiterte Buchungen nach. *(vorhanden)*
- `ustva.py` — Ablauf vorbereiten → freigeben → übermitteln (Testmodus, Testfall, echt; Testmodus beim ersten Lauf, Attrappe nie echt; Testfall und Abgabe für ein Jahr erst ab dessen 01.01., deutscher Kalendertag). *(vorhanden)*

Ergänzungen in `steuer/`:

- **`voranmeldung.py`** — Vordruck 2026: alle Kennziffern mit Zeile und Art, Bemessungsgrundlagen in vollen Euro, Steuer zu 81/86/89/93 wie ELSTER, Kz 83.
- **`kennziffern.py`** — Ermittlung aus Buchungssätzen: DATEV-Schlüssel und Kennzifferkonten (SKR03/SKR04), Vorzeichen über die Sachkontoseite bzw. die Zugangsseite der Kennziffer, Erlösschmälerungen über den Beleg, Umbuchung „Vorsteuer im Folgejahr“ als Kz 66, ZM-USt-IdNr. aus der Ausgangsrechnung, Warnungen (§ 13b ohne Leistenden, Aufwand ohne Schlüssel gegen EU-Kreditor mit USt-IdNr. „§ 13b prüfen“, Steuerkonto ohne Kennziffer).
- **`plausibilitaet.py`** — Befunde mit Schweregrad vor der Abgabe; Fehler sperren die Freigabe. `beleg_nach_zeitraum`: Vorsteuer aus einer Rechnung, die erst nach Ende des Zeitraums erfasst wurde (Warnung).
- **`zeitraum.py`**, **`feiertage.py`**, **`fristen.py`** — Meldezeiträume, Feiertage je Land, Fristen nach § 108 Abs. 3 AO.
- **`zusammenfassende_meldung.py`** — ZM je USt-IdNr. (L/D/S) mit CSV für den Portal-Import.

### `anlagen/` und `abschluss/` *(teilweise — [Baustein 12](specs/2026-08-10-anlagen-jahresabschluss.md))*

`anlagen/` führt Anlagegüter (`Anlagegut` in `models/anlagen.py`, Tabellen `anlagegueter`,
`afa_vorgaenge`) und schreibt die AfA fort.

- `rechtsstand.py` + `rechtsstand.yaml` — Grenzbeträge mit Gültigkeitszeitraum und Quelle: GWG,
  Verzeichnis, Sammelposten (2008/2009 Pflicht), degressive Fenster (Faktor, Höchstsatz),
  E-Fahrzeug-Staffel, digitale Wirtschaftsgüter, RAP-Verzicht, AfA-Tabelle. Maßgeblich ist der
  Anschaffungstag. Eigene Datei per `anlagen.rechtsstand`. *(vorhanden)*
- `afa.py` — AfA-Plan, rein: linear monatsgenau über die Kumulierte (keine Rundungsdrift),
  degressiv vom Restbuchwert mit Wechsel zur linearen AfA, GWG, Sammelposten (1/5 der Summe zum
  Jahresende), digital, E-Fahrzeug; Prüfung der Wahlrechte (einheitlicher Sammelposten). *(vorhanden)*
- `lauf.py` — AfA-Lauf: je Anlagegut Soll bis Monat minus schon gebucht, eine Buchung je
  AfA-/Anlagekonto, Begründung im Vorgang, Status „zur Prüfung“; bei abweichendem
  Wirtschaftsjahr je Abschnitt des Kalenderjahres (`AnlagenEinstellungen.afa_abschnitt` aus
  `datev.wirtschaftsjahr_beginn`). *(vorhanden)*
- `abgang.py` — AfA bis Abgangsmonat, Restbuchwert auf 2310/2315, Erlös auf 8801/8820 mit USt aus
  `steuer/`. `spiegel.py` — Anlagenspiegel aus dem Plan. *(vorhanden)*
- `dienst.py` — Anlegen aus Eingaben, AfA-Tabelle, Beleg oder Zugangsbuchung
  (`anlagegueter.buchung_id`, Migration `2f7c7043043e`); `vorschlaege` nennt Zugänge auf
  Anlagekonten ohne verknüpftes Gut, ein Gut mit gleichem Konto, Datum und Kosten nur als
  „vermutlich erfasst“. `aenderung.py` — Stammdaten ändern und Abgang zurücknehmen: mit Grund
  und Journaleintrag (`objekt_typ` `anlage`); eigene AfA-Vorschläge werden verworfen und neu
  gerechnet, freigegebene AfA bekommt eine AfA-Korrektur (Vorschlag); gebuchte AfA in einem
  abgeschlossenen Jahr sperrt die Änderung. *(vorhanden)*

`abschluss/` arbeitet auf freigegebenen Buchungen, je Wirtschaftsjahr
(`konfiguration.wirtschaftsjahr(jahr, beginn)` aus `datev.wirtschaftsjahr_beginn`; `jahr` = Kalenderjahr
des WJ-Endes). Saldovortrag und Jahressperre gelten je Kalenderjahr und lehnen ein abweichendes
Wirtschaftsjahr ab.

- `kontenrahmen.py` + `kontenrahmen_skr03.yaml`/`…_skr04.yaml` — Kontoarten, Geld- und
  Steuerkonten, EÜR-Kennzahl je Kontenbereich. *(vorhanden)*
- `salden.py` — Kontobewegungen mit Steueraufteilung (Nettoseite, Steuerkonto, Bruttoseite;
  § 13b und ig. Erwerb mit Steuerpaar `steuerpaare`, z. B. SKR03 1577/1787),
  EB-Werte, Summen- und Saldenliste. *(vorhanden)*
- `kassenbuch.py` — Kassenbuch (Tabelle `kassenbuch`, nur anfügen): laufende Nummer, Bestand nie
  negativ, auch nicht rückwirkend; jeder Vorgang wird Transaktion des Kassenkontos, nie in einem
  abgeschlossenen Jahr oder festgeschriebenen Monat. Mit Gegenkonto (4–9 ASCII-Ziffern) und
  Steuersatz (nur 19 oder 7 %) entsteht sofort eine geprüfte Buchung — nicht, wenn die Prüfregel
  `steuerschluessel_konto` sie als Fehler einstuft (Vorsteuer auf Erlös, USt auf Aufwand, Steuer
  auf einem Personenkonto). *(vorhanden)*
- `pruefungen.py` — benannte Abschlussprüfungen mit Befunden (Fehler/Warnung/Hinweis): u. a.
  Bank-Saldenabstimmung gegen `kontoauszugssalden`, Kassenbuch, AfA, offene Vorschläge. *(vorhanden)*
- `abgrenzung.py` — ARAP/PRAP-Vorschläge aus dem Leistungszeitraum, Auflösung je Folgejahr gleich
  mit (Tabelle `abgrenzungen`). *(vorhanden)*
- `euer.py` + `euer_vordrucke.yaml` — EÜR nach Kennzahlen, Zeilen je Vordruckjahr. *(vorhanden)*
- `vortrag.py` — Eröffnungssalden, Saldovortrag (EB gegen 9000/9008/9009), Jahressperre
  (`abschluesse`, ORM-Ereignis auf `buchungssaetze` in `db/tabellen_abschluss.py`; die CLI lädt es
  über `befehle/abschluss.py` beim Start). `protokoll.py` — Protokoll `abschlussprotokoll` (nur
  anfügen, Hash-Kette, bei jeder Abschlussprüfung nachgerechnet). *(vorhanden)*
- Bilanz/GuV, Rückstellungen und Übermittlung *(geplant)*.

### `export/`

**DATEV-Export** (Priorität), Format EXTF Version 700, Windows-1252:
- `datev.py` — Buchungsstapel (`accounti export datev --period`), aus denselben Bausteinen wie
  `datev belege` (ohne Beleglink); ein Stapel je Wirtschaftsjahr, schon exportierte Buchungen
  (Status oder Journalvermerk, auch ungeprüfte aus `--alle`) nur mit `--erneut`; eine
  vorhandene Stapeldatei wird nie überschrieben (`…_2.csv`), ein Name aus dem Journal nie
  wieder vergeben.
- `datev_format.py`, `datev_felder.py` — Kopfzeile, Feldtypen und Feldlisten wörtlich aus DATEVs
  Musterdateien und Formatbeschreibung; was nicht passt, ist ein `DatevFormatError`.
- `datev_stammdaten.py` — Debitoren/Kreditoren (Kategorie 16, Version 5) aus `kontakte/`.
- `datev_belege.py` — Belegpaket (ZIP mit `document.xml` nach `Document_v060.xsd`) und
  Buchungsstapel mit Beleglink `BEDI "<GUID>"`: der Beleg hängt beim Empfänger am Buchungssatz.
- `kontoauszuege.py` — Monatsauszüge je Finanzkonto, lückenlos nummeriert, festgeschrieben
  (Tabellen `kontoauszuege`, `kontoauszug_umsaetze`, Hash-Kette), als MT940 und Saldenverlauf;
  `pruefe_auszuege` für Baustein 7.

Befehle: `accounti datev stammdaten|belege|kontoauszuege`.

Weitere Exportformate:
- CSV (generisch)
- JSON (für API-Konsumenten)

Geplant ([Baustein 11](specs/2026-08-10-integrationen-export.md)): Prüfungsdatenüberlassung.

### `bwa/`

Berechnet die BWA aus Buchungssätzen. Standard: DATEV BWA-Form 01. Unterstützt:
- Monatsauswertung
- Kumuliert (Jahresanfang bis Stichtag)
- Vorjahresvergleich

### `auth/` *(vorhanden — [Baustein 10](specs/2026-08-10-web-ui-auth-betrieb.md))*

Benutzer, Rollen, Sitzungen, zweiter Faktor, API-Token — alles in der **Systemdatenbank**
(ohne Registry: die Datenbank der Gesellschaft). Modelle `models/auth.py`, Tabellen
`db/tabellen_auth.py` (`auth_benutzer`, `auth_rollen`, `auth_wiederherstellungscodes`,
`auth_sitzungen`, `api_tokens`, `auth_ereignisse` — nur anfügen, SQLite-Trigger —,
`auth_merker`), Repository `db/repo_auth.py`.

- `passwort.py` — `hashlib.scrypt` (N = 2^17, r = 8, p = 1), Parameter im Hash, Neuberechnung
  bei der Anmeldung; Regeln nach NIST 800-63B-4 (Länge, Sperrliste, keine Zusammensetzung).
- `totp.py` — RFC 6238 mit `hmac` (Prüfwerte aus Anhang B), Toleranz ±1 Schritt, otpauth-URI;
  jeder Schritt wird nur einmal angenommen (`UPDATE … WHERE letzter < schritt`).
- `wiederherstellung.py` — zehn Codes je Benutzer, als HMAC mit einem Pepper aus dem Tresor
  gespeichert (ein Nachschlagen, gleiche Arbeit je Versuch), je einer genau einmal.
- `dienst.py` — anlegen, 2FA bestätigen (Geheimnis im Tresor, an den Benutzer gebunden),
  `pruefe_anmeldung` (Passwort **und** zweiter Faktor, sonst `AnmeldungError` ohne Grund;
  jeder Weg kostet eine Passwort-Prüfung), Sperre (jeder Versuch vor der Prüfung atomar
  gezählt, Obergrenze in Folge; Browser und Server-Shell getrennt), Sitzungen (256-Bit-Token, nur SHA-256 gespeichert,
  Leerlauf, Höchstdauer; Passwortwechsel, `benutzer sperren`, Rollenänderung und neuer
  zweiter Faktor beenden sie — Fehlversuche anderer nicht), Rollen je Gesellschaft.
- `token.py` — API-Token `accounti_api_…` mit Gesellschaft, Rechten (`TokenRecht`), Ablauf;
  nur SHA-256. Kein Token kann freigeben.
- `cli.py` — Rechte in der CLI: ohne Benutzer keine Prüfung; sonst Person mit Recht in der
  Gesellschaft der benutzten Datenbank und Einmalcode (in der CLI immer). Bindung jeder
  Gesellschafts-Datenbank an ihre Systemdatenbank (Merker `auth_merker`, fail-closed).
  Verwaltung mit Einrichtungsphase (der Installation und je Gesellschaft, Merker
  `verwaltet:<Kürzel>`), fremde Konten nur durch Verwalter aller ihrer Gesellschaften, der
  letzte Verwalter einer Gesellschaft weder sperr- noch entrechtbar. Eingebunden in `zahlung anlegen|freigeben|iban-klaeren|entfernen|sperre|stornieren`,
  `ustva freigeben`, `ustva dauerfrist`, `anlagen freigeben` und — über
  `befehle.handelnde_person`, das zugleich die geprüfte Person im Journal setzt — in die
  Befehle von Baustein 7 (vollständige Liste je Recht: `models.auth.FREIGABEWEGE`).
  Sperrwerte gelten in der CLI immer mit den Standardwerten, nie aus `--config`.
- `einstellungen.py` — Abschnitt `auth`.

Rollen → Rechte (`ROLLEN_RECHTE`): `betrachter` lesen · `buchhalter` lesen, buchen, Belege
einliefern, Läufe starten, Buchungen freigeben · `freigeber` lesen, Buchungen, Zahlungsläufe,
Steuermeldungen freigeben · `verwalter` lesen, verwalten. Additiv, nicht hierarchisch.

### `api/` *(vorhanden — [Baustein 10](specs/2026-08-10-web-ui-auth-betrieb.md); Auswertungen folgen)*

FastAPI-Anwendung aus `app.erstelle_app(Dienste)`: Systemdatenbank, Gesellschaften und ihre
Datenbanken (`dienste.py`), Sicherheitskopfzeilen und Zugriffsprotokoll ohne Personenbezug
(`sicherheit.py`), `/gesund`, `/statisch`. Gestartet mit `accounti serve` (`server.py`).

- `sitzung.py` — Dependencies `angemeldet`, `erfordert(Recht.X)`, `gesellschaft_db`; CSRF-Token
  aus dem Sitzungstoken, Pflicht bei jeder nicht lesenden Anfrage (Feld `csrf` oder Kopf
  `X-CSRF-Token`). Die aktive Gesellschaft steht in der Sitzung; Mitgliedschaft und Rechte
  werden je Anfrage neu gelesen.
- `seiten/` — HTML-Router-Registry (jedes Modul mit `router`, optional `NAVIGATION`):
  `anmeldung.py` (Passwort + Einmalcode, Double-Submit gegen Login-CSRF), `start.py`,
  `gesellschaft.py` (Wechsel), `freigaben.py` (Zahlungslauf, USt-VA mit frischem Einmalcode).
- `rest/` — REST-Registry unter `/api/v1`, nur mit API-Token (`erfordert_recht`, `TokenDb`):
  `ich`, `offene-posten`, `buchungen`, `belege` (über `belege.pipeline`, Kanal `api`),
  `laeufe/bank`, `laeufe/aufgaben`.
- `formular.py` (urlencoded ohne `python-multipart`), `einstellungen.py` (Abschnitt `server`).
- `registry.py` — Router-Registry; `Navigationspunkt(titel, pfad, bereich, symbol, recht,
  reihenfolge, zaehler, kurztitel)`. Die Bereiche (`Bereich`) stehen in fester Reihenfolge; ein
  Bereich erscheint nur mit registrierter Seite und Recht (`recht` als `frozenset`: eines
  genügt). `geruest.py` baut daraus Seitenleiste, untere Leiste, aktiven Bereich, Brotkrumen,
  Hilfe-Link und Kennfarbe der Gesellschaft (`kennfarben` über alle Gesellschaften der
  Registry, stabil je Kürzel, für alle Benutzer gleich).
- `vorlagen.py` — `async seite()` rendert mit dem Gerüst-Kontext; Zähler der Navigation laufen im
  eigenen Threadpool von `lesezugriff.py` (eigene Engines ohne `init_db`, nur lesend, kurze Fristen),
  nur für ganze Seiten ohne Fehlerstatus. Neue Seiten liefern mit `HX-Request` nur ihren Block
  `inhalt` (`seite(…, teil="inhalt")`). `vorlagen/basis.html` (Gerüst), `schlicht.html`
  (Anmeldung, 500), `_komponenten.html` (alle Bausteine des Design-Systems als Makros, jede auf
  `/muster`), `_makros.html` (fachliche Bausteine: Konto, Steuerschlüssel).

- `seiten/pruefen.py` — Supervisions-Queue: Liste, Arbeitsfläche (Beleg | Vorschlag mit
  Confidence, Herkunft und Begründung | Aktionen), freigeben, korrigieren (mit Regel),
  zurückstellen, Regelvorschau (HTMX-Fragment), gelernte Regeln. Ruft `buchung.pruefschlange` und
  `klassifikation.lernen` — dieselben Funktionen wie `review`, `bestaetige`, `korrigiere`, `lerne`.
- `seiten/buchungen.py` — Buchung mit Storno-Kette und Journal; Korrektur und Storno über
  `pruefung.storno` (Baustein 7), mit frischem Einmalcode (`einmalcode.py`, auch für die
  Freigaben in `seiten/freigaben.py`).
- `seiten/belege.py`, `belegantwort.py` — Belegvorschau nur aus dem Archiv der aktiven
  Gesellschaft: Typ aus dem Inhalt, inline nur PDF/PNG/JPEG, TIFF als PNG-Seiten, E-Rechnung als
  eigene Ansicht, alles andere nur als Download.
- `seiten/konto.py` (Mein Konto, Vorlieben am Benutzer über `auth.dienst.setze_vorlieben`),
  `menue.py` („Mehr“), `gesellschaft.py` (Liste mit Zählern, Wechsel), `hilfe.py` (Hilfe je
  Bereich aus `hilfe_inhalt.py`, ohne Anmeldung), `muster.py` (Musterseite mit erfundenen Daten).
- Fehlerseiten: `fehler.html` im Gerüst (403 nennt Recht und Rollen über `sitzung.verweigert`;
  Überschrift je Status, eine eigene über `vorlagen.Seitenfehler`),
  mit htmx das Fragment `_fehler.html`; 500 rendert die Middleware schlicht ohne Datenbank und
  ohne Einzelheiten.
- `handeln.py` — `im_namen(a)`: der angemeldete Benutzer als Person im Journal
  (`pruefung.person.journal_kontext`).
- `htmx.py` — HTMX-Erkennung; 409/422 als Fragment, ohne Sitzung `HX-Redirect`, CSRF-Fehler
  `HX-Refresh`, Datenbank beschäftigt 503 (htmx tauscht andere Fehlerantworten nicht ein).
- `statisch/` — **eine** Stildatei `accounti.css` (Ebenen `token`, `basis`, `layout`,
  `komponenten`, `seiten`, `hilfen`, `druck`; Token hell/dunkel, ein Test rechnet die Kontraste
  aus der Datei; ein zweiter Test hält die Farben an der Design-Leinwand in
  `docs/design/2026-10-26-leinwand/` fest; die Klassen `.thema-hell`/`.thema-dunkel` zeigen beide
  Modi nebeneinander auf `/muster`), `symbole.svg` (Lucide-Teilmenge, Lizenz daneben), `htmx-2.0.11.min.js` (ohne
  `eval`, Prüfsumme im Test), `accounti.js` (Fehlerhinweis, `aria-busy`, Fokus nach Austausch,
  Rückweg der Vorlieben über `input[data-hier]`),
  `pruefen.js` (Tasten, abschaltbar über `<body data-tastenkuerzel>`). Keine Inline-Skripte und
  -Stile, eigene Dateien mit Versionsanhang, Budgets im Test (CSS 40 KB, Skripte 20 KB, Symbole
  15 KB).

Die Oberfläche ruft dieselben Funktionen wie die CLI; jede Seite liest Daten nur über
`gesellschaft_db` und `a.gesellschaft`, Personen im Journal sind angemeldete Benutzer. Geplant
auf diesem Gerüst: die Auswertungen (`seiten/auswertungen.py`, 10b Teil 2).

### `i18n/` *(vorhanden — [Baustein 10](specs/2026-08-10-web-ui-auth-betrieb.md))*

Zweisprachigkeit der Oberfläche ohne Zusatzpaket: `jinja2.ext.i18n` (newstyle) mit Callables,
die die Sprache der Anfrage aus einer Context-Variable lesen; Deutsch ist Quellsprache, `en.yaml`
der Katalog (Glossar im Kopf). Sprachwahl: Benutzer → `Accept-Language` → `server.sprache`.
Formate für Beträge, Daten, Prozent, Monate je Sprache. `N_()` markiert Texte im Python-Code,
`Text()` übersetzbare Meldungen. Ein Test fordert für jeden Text einen Eintrag; geschützte
Fachbegriffe bleiben deutsch. CSV, CLI und E-Mails bleiben deutsch.

### `betrieb/` *(vorhanden — [Baustein 10](specs/2026-08-10-web-ui-auth-betrieb.md), [Betrieb](betrieb.md))*

- `gesellschaften.py` — Registry `gesellschaften`: je Kürzel Name, Datenbank, Archiv,
  Konfiguration, Regeln; Systemdatenbank; `${VAR}` erst bei Bedarf ersetzt.
- `kontext.py`, `cli.py` — Kontext je CLI-Aufruf: `--gesellschaft`/`ACCOUNTI_GESELLSCHAFT` bzw.
  `ACCOUNTI_DB`/`ARCHIV`/`KONFIG` setzen über `Context.default_map` die Standards von `--db`,
  `--archiv`, `--config` **aller** Befehle (Callback in `cli.py`).
- `verschluesselung.py`, `sicherung.py` — Sicherung als Tar-Strom (Tabellen als JSON-Zeilen,
  typgetreu; Archivdateien; Manifest mit SHA-256), AES-256-GCM in Stücken (STREAM, HKDF je
  Sicherung); Wiederherstellung nur in eine leere Umgebung, alles oder nichts.
- `aufbewahrung.py` — Fristen nach § 147 AO (BEG IV) und § 14b UStG, Bericht ohne Löschen;
  Journal, Buchungskorrekturen und Monatsabschlüsse als Bücher, ein spät festgeschriebener
  Monat als letzte Eintragung seines Wirtschaftsjahres.
- `planer.py` — geplanter Lauf (`bank lauf`, `aufgaben lauf` je Gesellschaft als Prozesse).
- `laufsperre.py` — je Gesellschaft und Art höchstens ein Lauf, über Prozesse hinweg
  (PostgreSQL-Advisory-Lock, SQLite-Dateisperre). Art `bank`: `bank lauf` und seine Schritte,
  `opos verbuchen`, `periode schliessen`; Art `aufgaben`: `aufgaben lauf`, `nachfordern`.
- `protokoll.py` — Schwärzung (IBAN, E-Mail, Token, Passwörter in URLs) an jedem Handler.

### `einstellungen/` *(vorhanden — [Baustein 10c](specs/2026-10-26-oberflaeche-einrichtung.md), Paket P4)*

Wo Einstellungen leben, wie sie gelesen und geschrieben werden. Paket P4a bringt das Lesen,
P4b das Schreiben mit Anträgen und Geheimnissen samt CLI (`befehle/einstellungen.py`), P4c den
Export, die Verfahrensdokumentation zum Stichtag und Vier-Augen für Steuermeldungen.

- **`leser.py`** — `lies_abschnitt(pfad, name)` ist der einzige Weg an einen Abschnitt der
  Konfiguration; jeder Lader (`lade_firma`, `lade_elster`, …) ruft ihn und validiert wie bisher
  mit seinem Modell. Vorrang je Abschnitt: Umgebung (`${VAR}`-Blätter der Datei) → Festlegung
  in der Datei (`einstellungen.quelle`/`festgelegt`) → neueste Version in der Datenbank → Datei
  → Standard. Betriebsabschnitte und -felder (`inventar.BETRIEBSFELDER`, alle Pfade; unter
  Alias und Feldname, `BETRIEBSFELD_NAMEN`) kommen immer aus der Datei. Ein `Stand` je
  CLI-Befehl bzw. Web-Anfrage (Kontextvariable) hält einen Schnappschuss der Versionen und die
  gelesenen Dateien fest; die CLI bindet ihn an die Datenbank aus `--db` bzw. der Gesellschaft
  (ohne beides `sqlite:///accounti.db`) und nimmt den Schnappschuss sofort; das Web bindet an
  die Gesellschaft der Sitzung oder des Tokens (`api/einstellungsstand.py`) und nimmt ihn erst
  beim ersten Lesen eines Datenbank-Abschnitts (`Dienste.quelle`: eigene Engine, ohne
  `init_db` — eine nicht erreichbare Datenbank hält `/gesellschaft`, Wechsel und Abmelden
  nicht auf). Ohne Stand (Unit-Tests, Werkzeuge): nur die Datei. Eine fehlende Datei ist ein leerer Startwert. Ein
  Web-Stand ohne Bindung und ein Pfad einer anderen Gesellschaft lesen keine
  Datenbank-Abschnitte (fail-closed). `${…}` kommt nur aus der Datei. `zum_stichtag(quelle,
  stichtag)` öffnet für einen Block einen Stand mit den Versionen bis zum Stichtag — mit den
  Grenzen des umgebenden Stands (Konfiguration der Gesellschaft, fremde Pfade, Kürzel), für die
  Verfahrensdokumentation.
- **`inventar.py`** — Daten: Abschnitte (Datenbank, nur Datei, nur Datenbank), Betriebs-,
  Geheim-, Perioden-, Konto- und meldepflichtige Felder, Modell je Abschnitt, gelesene
  Abschnitte je Lader (`LADER`, auch mittelbar — Strukturtests in
  `tests/test_einstellungen_inventar.py` und `tests/test_lader_umbau.py`).
- **`perioden.py`** — Periodenwerte „ab Zeitraum → Wert“ (`{2026: monat, 2027: quartal}`,
  OSS mit `"2027-Q1"`, Gewinnermittlung je Wirtschaftsjahr): Es gilt der größte Schlüssel ≤
  Zeitraum, der früheste auch davor. Die Rohfelder heißen im Modell `<name>_roh` (Alias =
  Dateiname); gelesen wird nur über `…_fuer(zeitraum)` bzw. `…_am(datum)`.
- `einrichtung.py` — Modell des Datenbank-Abschnitts `einrichtung` (für den Assistenten, P7).
- **`dienst.py`** — Schreiben in der Sitzung des Aufrufers: `speichere` (Versionsprüfung unter
  der Schreibsperre, Validierung über die echten Lader, unbekannte Felder, Querprüfungen,
  Sperren, Stufe K1/K2/K3, Version + Journal `einstellung_geaendert` mit den geänderten
  Feldern), `setze_feld`, `setze_periodenwert`, `setze_abschnitt`, `uebernehme_aus_datei`;
  Anträge (`bestaetige_antrag`, `lehne_antrag_ab`, `verfalle_antraege`); Geheimnisse
  (`setze_geheimnis`, `entferne_geheimnis`); `halte_standards_fest` (Journal
  `einstellung_standards`: Standards sind in Versionen nicht eingefroren, ihr Stand je
  Installation steht im Journal — beim ersten Schreiben und bei `db upgrade`). Die CLI ruft
  dieselben Funktionen wie später die Einstellungsseiten (P5); `Bestaetigung` sagt, womit die
  Person bestätigt hat (Einmalcode, Verwaltungsmodus, ohne Benutzer) und welche Rechte sie hat,
  `berechtigte` zählt die Personen je Recht (Anträge brauchen eine zweite).
- **`stufen.py`** — Bestätigungsstufen nach Spec 10c Anhang A als Daten: K1 (ohne), K2 (Code
  bzw. Verwaltungsmodus: steuer- und sicherheitsrelevante Felder, Ziel eines Zugangs, D26), K3
  (Lockerung einer aktiven Kontrolle → Antrag mit zweiter Person; `Lockerung(feld, art,
  kontrolle)`). Unter einem nur einschaltbaren Schalter (`NUR_EINSCHALTBAR`,
  `elster.vier_augen`) misst `gegen_basis` die Lockerungen zusätzlich an der jüngsten
  Datenbank-Version des Abschnitts bzw. am Standard (`dienst._basis`), damit eine eigene
  `--config` mit dem gelockerten Wert keinen Antrag umgeht.
- **`pruefung.py`** — Validierung über die Lader (D16), unbekannte Felder, Querprüfungen,
  Standards, Herkunft je Abschnitt (`herkunft`, `abweichend` — normalisiert über die Modelle,
  ohne Betriebs-, Platzhalter- und Geheimfelder) und `pruefe_alles` für `einstellungen pruefen`
  (Befunde je Stufe, ohne Werte; die Vier-Augen-Empfehlung liest den wirksamen Schalter,
  `_befunde_schalter` meldet `elster.vier_augen` nur aus der Konfiguration, bei
  festgelegtem `elster` mit dem Weg je Art der Festlegung aus `leser.festlegung`);
  `abweichungen` für die Startmeldung von `serve`.
- **`verlauf.py`** — je Version die Felder alt → neu gegenüber der vorigen Version desselben
  Abschnitts, ohne Geheimfelder (`einstellungen verlauf`, Anhang der Verfahrensdokumentation
  mit `bis=`).
- **`export.py`** — `exportiere(s, pfad)`: die wirksamen Abschnitte als eine YAML
  (`einstellungen export`, Rückweg zur Datei) in der Reihenfolge der Beispielkonfiguration, je
  Abschnitt die Herkunft als Kommentar; Geheimnisse als `${ACCOUNTI_GEHEIMNIS_…}`, Klartext in
  Geheimfeldern und unter Schlüsseln, die nach Geheimnis klingen, ebenso (`klingt_geheim`),
  Passwörter und Token in Adressen geschwärzt (`ohne_zugang` über `betrieb.kontext.ohne_passwort`:
  nur das Passwort der Zugangsdaten und Passwort- bzw. Token-Parameter, in Freitext nur
  `schema://benutzer:passwort@`); `geschwaerzt` bzw. `geschwaerzt_im_feld` machen dasselbe für
  Werte, die angezeigt werden (Anhang der Verfahrensdokumentation, `einstellungen verlauf`
  und `antraege`). Der Kopf nennt die Grenzen der Datei (kein Verlauf, keine Sperren, keine
  Meldepflicht). Kein Anker, kein Alias,
  Steuer- und Bidi-Zeichen nur als Escape.

## Datenmodell

Der Kern steht in `models/` und ist umgesetzt: `Transaktion`, `Konto`, `Buchungssatz`,
`Klassifikationsergebnis`, `Regel`. Die geplanten Bausteine erweitern ihn um:

| Entität | Kernfelder | Bezug |
|---------|-----------|-------|
| `Beleg` | Belegart, Richtung, Belegnummer, Beleg-/Leistungsdatum, Netto/Steuer/Brutto, Zahlungsziel, Skonto, Datei-Hash, Kanal, Status | → `Kontakt` |
| `Belegposition` | Bezeichnung, Menge, Netto, Steuersatz, Steuerbetrag, Kontovorschlag | → `Beleg`; `Buchungssatz.beleg_position_id` |
| `AbgeholteNachricht` | Kanal, Quelle, Schlüssel (UIDVALIDITY/UID, Dokument-ID), Message-ID, Absender, Betreff, Dateien (Hash), Hinweis | → `Beleg` über den Datei-Hash |
| `Kontakt` | Name, Anschrift, Land, USt-IdNr., IBAN, Zahlungsbedingungen, Personenkonto | → `Beleg`, `OffenerPosten` |
| `OffenerPosten` | Richtung, Betrag, Restbetrag, Fälligkeit, Skontofrist, Status, Mahnstufe | → `Kontakt`, `Beleg` |
| `UstIdPruefung` | Nr., Zeitpunkt, USt-IdNr., Art, Anfrage/Antwort roh, BZSt-Status und -ID, Ergebnisse A–D, Vorgänger-Hash, Hash | → `Kontakt` (nur anfügen) |
| `Belegabgleich` | Stufe, Status (vorgeschlagen → bestätigt/abgelehnt), Confidence, Begründung, Differenz | → `Transaktion`, `Beleg` |
| `Zahlungslauf` | Nr., Status (Entwurf → freigegeben → eingereicht → ausgeführt / storniert), Ausführungstag, Auftraggeber, Freigabe-Hash, SEPA-Datei | → `Zahlung`, Protokoll |
| `Zahlung` | Lauf, Posten, Empfänger, IBAN, Betrag, Skonto, Verwendungszweck, EndToEndId | → `OffenerPosten`, `Kontakt` |
| `Mahnung` | Nr., Stufe, Datum, Rest, Verzugsbeginn mit Grund, Zinsen mit Abschnitten, Pauschale, Gebühren, Frist, B2B/B2C mit Grund, Status, Versandtag und -weg, Datei-Hash | → `OffenerPosten`, `Kontakt` |
| `Aufgabe` | Art, Titel, Objektbezug, Zuständigkeit, Fälligkeit, Status, Idempotenzschlüssel | → beliebiges Objekt |
| `Kommentar` | Art (Kommentar, Rückfrage, Ereignis), Autor, Text, Zeitpunkt, Anhang-Beleg | → `Aufgabe` und/oder beliebiges Objekt (nur anfügen) |
| `Anlagegut` | Anschaffungsdatum und -kosten, Nutzungsdauer, AfA-Art, Restbuchwert, Abgang | → `Beleg`, `Buchungssatz` |
| `Journaleintrag` | Laufende Nummer, Zeitpunkt, Person, Vorgang, Objekt, Vorher/Nachher (JSON), Grund, Bezug, Hash des Vorgängers, Hash | → Buchung, Beleg, Zahlungslauf, Periode, Geschäftsjahr, Export (nur anfügen) |
| `Buchungskorrektur` | Original, Storno, Neubuchung, Datum, Grund, Person | → `Buchungssatz` (nur anfügen) |
| `Periodenabschluss` | Monat, gesperrt, geschlossen/geöffnet (Zeit, Person), Grund | → Buchungen des Monats |
| `Befund` | Regel, Kategorie, Schwere, Objekt, Datum, Betrag, Gegenpartei, Begründung, Abhilfe | nicht gespeichert |
| `Kontierungsgrund` | Quelle (Regelwerk, LLM, Beleg, Kontakt, Standard, OPOS, Kreditkarte, Anlagen, Marktplatz), Regel, LLM-Modell, Begründung, Zeitpunkt | → `Buchungssatz` (ohne Fremdschlüssel, nur anfügen) |
| `Kontierungsregel` | Name, Muster (Text oder Regex), Feld, Richtung, Soll, Haben, Steuerschlüssel, Buchungstext, Herkunft, angelegt/deaktiviert von und am, Grund | → `Buchungssatz` (Quelle), im Journal |

`Buchungssatz` hat zwei Ergänzungen: `beleg_position_id` für den Belegbezug (Prinzip 7) und
`storniert_durch` / `storno_von` (je eindeutig) für Korrekturen nach Freigabe (Prinzip 6).

Einstellungen (Baustein 10c, P4) liegen in drei Tabellen der Gesellschaftsdatenbank:

- `einstellungen` — Versionen je Abschnitt (Daten als JSON, Person, Grund, Quelle, Antrag,
  Hash des Datei-Abschnitts, Hash-Kette je Abschnitt); nur anfügen (ORM, `GESCHUETZT`, Trigger
  unter SQLite und PostgreSQL).
- `einstellungsantraege` — Lockerungen mit zweiter Person (Änderungen mit Basisversion,
  Inhalts-Hash, Kontrolle, Recht, Frist); der Status ändert sich nur einmal aus „offen“, nie
  gelöscht (Trigger, Migration `7741b6c9930b`).
- `geheimnisse` — je Name ein Chiffrat (AES-GCM mit `ACCOUNTI_SCHLUESSEL`, Bezug
  `<gesellschaft>:<name>`), gesetzt am und von; ersetzt bzw. entfernt nur mit Journaleintrag.

## Datenfluss

```
                    ┌──────────────────────────────┐
                    │         PostgreSQL           │
  Belege ─────────▶ │  belege · belegpositionen    │
                    │  kontakte                    │
  Import ─────────▶ │  transaktionen               │
  Bank live ──────▶ │  bankkonten                  │
                    │  buchungssaetze              │
  Klassifikation ──▶│  regeln · konten             │
                    │  offene_posten · zahlungen   │
  Prüfung ────────▶ │  journal · korrekturen       │
                    │  aufgaben                    │
  Steuer ─────────▶ │  meldungen · protokolle      │
  Abschluss ──────▶ │  anlagegueter · abschluesse  │
  BWA ◀──────────── │  bwa_berichte                │
  DATEV ◀────────── │  export_log                  │
                    └──────────────────────────────┘
```

## Sicherheit

- API-Keys liegen nie im Klartext in der Datenbank — als Geheimnis (`einstellungen geheimnis setzen`) nur verschlüsselt
- Bankzugänge und Übermittlungszertifikate liegen verschlüsselt, mit Schlüssel aus der Umgebung — nie im Klartext, nie in Logs
- LLM-Prompts enthalten keine echten Kontodaten — nur anonymisierte Muster
- DATEV-Exports werden lokal erzeugt, nie über externe APIs
- Self-Hosted: Deine Daten bleiben auf deinem Server. Deshalb ist auch die OCR-Engine standardmäßig lokal und Cloud-Verarbeitung opt-in
- Belege, Buchungen, Journale und Übermittlungsprotokolle unterliegen der zehnjährigen Aufbewahrungsfrist; das Löschkonzept kennt sie, statt sie zu ignorieren
- Anmeldung nur mit zweitem Faktor; Passwörter mit scrypt, Sitzungs- und API-Token nur als
  SHA-256, TOTP-Geheimnisse im Tresor; Freigaben mit Rolle und frischem Einmalcode
- Protokolle ohne IP-Adressen, Abfrageparameter, Namen, Token und Passwörter; Sicherungen
  verschlüsselt mit einem Schlüssel aus der Umgebung, getrennt aufzubewahren
- Belege gehen nur aus dem Archiv der aktiven Gesellschaft an den Browser, per ID, mit dem Typ
  aus dem Inhalt; inline nur PDF und Bilder, E-Rechnungen als eigene Ansicht, alles andere als
  Download. Keine Inline-Skripte und -Stile, HTMX ohne `eval`
- Vorschläge entscheidet die angemeldete Sitzung (Passwort und zweiter Faktor); Storno und
  Korrektur freigegebener Buchungen verlangen wie Zahlungslauf und USt-VA einen frischen
  Einmalcode; im Journal steht immer der angemeldete Benutzer
- Regelmuster aus dem Browser sind Text, keine regulären Ausdrücke; aus Korrekturen gelernte
  Regeln gelten nur in ihrer Zahlungsrichtung; Regeln anlegen verlangt buchen und Regeln lernen
- E-Rechnungen: DTD und Entities lehnt der Parser in jeder Kodierung ab (auch UTF-16); TIFF-Seiten
  werden nur bis zur Höchstzahl gelesen
- TIFF-Belege dekodiert nur der TIFF-Decoder von Pillow, mit Pixelgrenze je Seite; Belegdateien
  werden vor der Auslieferung gegen ihren Hash geprüft
- Einstellungen: Pfade und Betriebswerte nur aus Datei oder Umgebung, `${…}` nur aus der Datei;
  Geheimnisse nur als Chiffrat und nie in Modellen, Diffs, Journal, Meldungen oder Log, gelesen
  nur an ihren Verbrauchsstellen (Strukturtest), der Wert nur über stdin; mit Benutzern jede
  Änderung mit Rolle `verwalter` und Einmalcode, Lockerungen von Kontrollen nur mit zweiter
  Person; `einstellungen pruefen` und die Startmeldung nennen Abschnitte und Felder, nie Werte

## Erweiterungspunkte

### Neuen Konfigurationsabschnitt anschließen

1. Modell und Lader im Fachmodul wie bisher (`lade_x(pfad=STANDARD_PFAD) -> XEinstellungen`),
   gelesen **nur** über `einstellungen.lies_abschnitt(pfad, "x")` — `yaml.safe_load`
   außerhalb der Positivliste lässt `tests/test_lader_umbau.py` scheitern.
2. In `einstellungen/inventar.py` eintragen: `ABSCHNITTE["x"]`, `MODELL["x"]`, der Lader in
   `LADER` (mit allen Abschnitten, die er auch über andere Lader liest), Pfadfelder in
   `BETRIEBSFELDER`, Geheimnisse in `GEHEIMFELDER` (mit Verbrauchsstelle über
   `einstellungen.geheimnis`), Konten in `KONTOFELDER`; steuer- oder sicherheitsrelevante
   Felder (K2) und Lockerungen von Kontrollen (K3) in `einstellungen/stufen.py`. Der Hauptlader
   des Abschnitts gehört in `pruefung.HAUPTLADER` (Standards, Herkunft).
3. Ein Feld, das vom Zeitraum abhängt, als Periodenwert (`einstellungen/perioden.py`) mit
   `…_fuer(zeitraum)` und Eintrag in `PERIODENFELDER`; das Rohfeld heißt `<name>_roh` mit
   Alias.
4. Ein Pfadfeld als `Betriebsfeld[...]` (Strukturtest); nimmt das Modell es auch unter dem
   Feldnamen an (Alias und `populate_by_name`), zusätzlich in `BETRIEBSFELD_NAMEN`. `${…}` nur
   in der Datei — der Leser gibt keinen Platzhalter aus der Datenbank weiter.
5. Aufrufer geben dem Lader immer den Pfad mit (`--config`, unter `-g` die Konfiguration der
   Gesellschaft): Ein Lader ohne Pfad liest `config/accounti.yaml` des Arbeitsordners, unter
   einer Registry womöglich die Datei einer anderen Gesellschaft
   (`tests/test_bindung_struktur.py`, Ausnahmen nur für Werkzeuge und Tests ohne Stand).
6. Golden-Daten ergänzen (`tests/werkzeuge/golden_lader.py`). **Einen Standard ändern** heißt:
   Golden-Daten bewusst neu erzeugen und die Änderung mit altem und neuem Wert im CHANGELOG
   unter „Geändert“ nennen — Standards sind in Datenbank-Versionen nicht eingefroren;
   `accounti db upgrade` hält die Änderung je Installation als Journaleintrag
   `einstellung_standards` fest, `einstellungen pruefen` warnt, solange das fehlt.

### Neuen Baustein anschließen

Bausteine bringen ihren Code in eigene Module mit, damit sie unabhängig voneinander entstehen
können und keiner `cli.py`, `models/__init__.py` oder `db/tabellen.py` umbauen muss:

| Was | Wohin | Eingebunden durch |
|-----|-------|-------------------|
| Domänenmodelle | `src/accounti/models/<bereich>.py` | Import im Baustein |
| Tabellen | `src/accounti/db/tabellen_<bereich>.py` (Basis `accounti.db.Base`) | `registriere_tabellen()` — für `init_db` und Alembic |
| Repository-Funktionen | `src/accounti/db/repo_<bereich>.py` | Import im Baustein |
| CLI-Befehlsgruppe | `src/accounti/befehle/<bereich>.py` mit `NAME` und `befehl = typer.Typer(...)` | `haenge_befehle_ein()` in `cli.py` |
| Konfiguration | eigener Abschnitt in `config/accounti.yaml`, eigener Lader im Baustein | — |
| HTML-Seiten der Oberfläche | `src/accounti/api/seiten/<bereich>.py` mit `router` (optional `NAVIGATION`) | `routermodule()` in `api/app.py` |
| REST-Endpunkte | `src/accounti/api/rest/<bereich>.py` mit `router` | `routermodule()` in `api/app.py`, Präfix `/api/v1` |
| Texte der Oberfläche | `_()`/`{% trans %}` in Vorlagen, `N_()`/`Text()` im Code, Eintrag in `src/accounti/i18n/en.yaml` | `tests/test_i18n_katalog.py` |
| Schreibende Seite | Thread-Funktion in `with im_namen(a):`, Fachfunktion mit `von=`/`person=`, Commit in der Seite; Freigaben mit Außenwirkung zusätzlich `einmalcode.bestaetige_einmalcode` | `tests/test_api_journal_person.py`, Rechte-Matrix |

Migrationen entstehen beim Zusammenführen mit `alembic revision --autogenerate`. Danach
`SCHEMA_STAND` in `db/__init__.py` auf die neue Revision setzen: `init_db` vermerkt ihn in
jeder neu angelegten Datenbank (`alembic_version`), `tests/test_db_upgrade.py` hält ihn gleich
dem Kopf der Migrationen; `accounti db upgrade` leitet bei Datenbanken ohne Vermerk den Stand
aus dem Schema ab (`db/upgrade.py`) und bricht ab, wenn nach dem Lauf vorhandenen Tabellen
Spalten des Codes fehlen (Vermerk passt nicht zum Schema, etwa nach einem Zweig mit anderer
Reihenfolge der Migrationen).

### Neues Bankformat hinzufügen

Kein Code nötig — ein Profil in `config/banken.yaml` genügt:

```yaml
# config/banken.yaml
- name: meinebank
  delimiter: ";"
  encoding: auto
  datum_spalte: Buchungstag
  datum_format: "%d.%m.%Y"
  betrag_spalte: Betrag
  dezimal: ","
  verwendungszweck_spalte: Verwendungszweck
  gegenkonto_spalte: Empfänger
  erkennungs_spalten: [Buchungstag, Empfänger]   # für --format auto
```

Danach: `accounti import bank auszug.csv --format meinebank` (oder `--format auto`).
Für Betragsspalten mit getrennten Soll/Haben-Feldern: `betrag_modus: soll_haben`
plus `soll_spalte`/`haben_spalte`.

### Neuen Beleg-Kanal hinzufügen

Ein Kanal implementiert die Basisklasse aus `belege/kanaele/` und trägt sich in die Registry
`BELEG_KANAELE` ein — dasselbe Muster wie `BANK_IMPORTERS`. Er liefert Rohdatei plus
Herkunftsmetadaten, sonst nichts: Erkennung, OCR, Dublettenprüfung und Archivierung passieren
dahinter und sind für alle Kanäle identisch.

Wer nur ein anderes Postfach oder Verzeichnis anbinden will, braucht keinen neuen Kanal, sondern
nur einen Eintrag im Abschnitt `belegkanaele` der `config/accounti.yaml`.

Ein Belegportal braucht meist keinen neuen Kanal, sondern nur einen Eintrag unter
`belegkanaele.connectoren` mit `typ: json`. Reicht das nicht (OAuth, POST-Abfragen, eigene
Formate), implementiert ein Connector `BelegConnector` (`dokumente()`, `lade()`, eigenes
Einstellungsmodell) und trägt sich mit `registriere_connector` in `BELEG_CONNECTOREN` ein —
Dateiprüfung, Gedächtnis, Dublettenprüfung und Archiv bleiben dieselben.

### Neuen Bank-Provider hinzufügen

Ein Provider implementiert die Schnittstelle aus `bank/provider.py`: `felder` (Einstellungen),
`geheime_felder` (landen im Tresor) und `abrufen(konto, zugang, ab)` — Umsätze ab einem Stand,
optional Saldo. Verlangt die Bank eine Freigabe, fragt er über die mitgegebene Rückfrage nach
oder meldet `FreigabeNoetigError`; ändern sich Zugangsdaten (Sitzung, Tokens), gibt er sie in
`Abruf.zugang` zurück. Alles dahinter (Normalisierung, Dublettenschutz, Abgleich, Kontierung) ist
providerunabhängig. Vorbild: `bank/fints.py`.

Weil der bestehende Dateiimport selbst als Provider eingehängt ist, bleibt accounti auch dann
vollständig nutzbar, wenn kein einziger Live-Provider eingerichtet ist.

### Neue Prüfregel hinzufügen

Prüfregeln aus `pruefung/regeln/` sind benannt, tragen einen Schweregrad und liefern Befunde —
sie ändern nie Daten. Schwellenwerte (ab welchem Betrag ein fehlender Beleg auffällt, wie viele
Tage Zeitgerechtheit bedeutet) gehören in die Konfiguration, nicht in den Code.

Eine Klasse mit `name`, `kategorie`, `schwere`, `beschreibung`, einem Pydantic-Modell
`Parameter` (Schwellen mit Standardwerten) und `pruefe(kontext, parameter) -> list[Befund]`,
eingetragen mit `registriere_pruefregel`. Der `Kontext` bringt Sitzung, Zeitraum, Stichtag,
Einstellungen und einmal geladene Bestände mit; Schwellen setzt der Betrieb unter
`pruefung.regeln.<name>`, den Schweregrad unter `pruefung.schwere.<name>`.

### Aufgaben aus einem anderen Baustein melden

Direkt: `melde_aufgabe(session, art, Objekt(typ, id), titel=…, erzeugt_von=…)` und
`schliesse_wenn_erledigt(…)`, sobald der Anlass entfällt — mit einer eigenen Art. Als
Prüflauf: eine Klasse mit `name`, `beschreibung`, `grund_entfallen` und `finde(session,
einstellungen, stichtag, zeitraum) -> Pruefergebnis`, eingetragen mit `registriere_prueflauf`
in einem Modul `accounti.<baustein>.aufgaben_anbindung` — das Modul wird von selbst geladen,
der Lauf läuft mit `accounti aufgaben pruefen` und schließt Entfallenes selbst. Jeder
Prüflauf besitzt genau eine Aufgabenart, auch Aufgaben, die andere mit dieser Art angelegt
haben; wer die Regeln eines eingebauten Laufs ändern will, registriert einen Lauf gleichen
Namens. Eigene Objekttypen (`registriere_objekttyp`) und Benachrichtigungskanäle
(`adresse()` und `sende()`, eingetragen in `KANAELE`, in der Konfiguration unter
`benachrichtigung.kanaele` genannt) gehören in dasselbe Modul.

### Neue Seite anschließen

Ein Modul in `accounti/api/seiten/` mit `router` und, wenn die Seite ein Bereich ist, einem
`Navigationspunkt` (Bereich, Symbol aus `symbole.svg`, Recht, optional Zähler; Zähler lesen nur
und laufen über den Lesezugriff). Die Seite rendert mit `await seite(..., teil="inhalt")`
(mit `HX-Request` nur der Inhalt, ohne die ganze Seite). Weil dann nur der Block `inhalt` läuft,
steht in ihrer Vorlage auf oberster Ebene nur `{% extends %}` und Blöcke: `{% import
"_komponenten.html" as k with context %}` und `{% set %}` gehören **in** den Block, `super()` nicht
hinein – `seite()` prüft das und bricht sonst ab. Sie nutzt die Komponenten aus `_komponenten.html` und schreibt Stile nur als
Token-Verweise in `accounti.css` (Budget). Pflicht für jede neue Route: Eintrag in der
Rechte-Matrix (`tests/test_api_rechte_matrix.py`), in `GLEICHLAUF` (POST: Test von CLI und Browser
oder benannte Ausnahme) und `HTMX_FORMEN` (`tests/test_api_vollstaendigkeit.py`), alle Texte in
`i18n/en.yaml`, für einen neuen Bereich eine Hilfeseite in `api/hilfe_inhalt.py`, eine neue
Komponente auch auf `/muster` – jeweils im selben Commit wie die Route bzw. der Text, damit die
Suite grün bleibt. Neue Seiten stehen außerdem im Querschnitt
(`tests/test_api_bestand_design.py`, `UMGESTELLT`). Vor dem PR die Browserprobe
(`scripts/browserprobe/`) über die neuen Seiten laufen lassen.

### Neue Kontierungsregel hinzufügen

Am einfachsten aus der Korrektur: im Browser „Regel daraus machen“ oder
`accounti korrigiere <ID> --soll … --haben … --lernen`; einen regulären Ausdruck nimmt
`accounti lerne --muster … --soll … --haben … --name …` — beide landen in der Datenbank der
Gesellschaft und haben Vorrang (gelernt → Regeldatei → Standardregeln des Kontenrahmens,
`klassifikation.lernen.lade_regelwerk`; ein Regelmodell `engine.Regel` für alle drei, mit
denselben Richtungswerten). Handgeschriebene Regeln (auch reguläre Ausdrücke) stehen in der
Regeldatei der Gesellschaft (ohne Registry `config/regeln.yaml`; accounti schreibt sie nicht);
die erste passende gewinnt, `richtung` ist optional:

```yaml
# config/regeln.yaml (bzw. regeln: der Gesellschaft)
- name: "mein_lieferant"
  muster: "Firma XY GmbH"
  feld: "gegenkonto_name"    # verwendungszweck | gegenkonto_name | gegenkonto_iban | beide
  richtung: ausgabe          # ausgabe | einnahme | beide (ohne Angabe: beide)
  soll_konto: "3300"         # in Anführungszeichen: '0420' liest YAML sonst als Oktalzahl
  haben_konto: "1200"
  steuer_schluessel: 9
  pruefen: false             # true: Treffer immer zur Prüfung
  confidence: 1.0            # ab 0,95 automatisch gebucht
  buchungstext: "Wareneinkauf Firma XY"
```

Eine Regel mit `richtung` gilt nur für Umsätze dieser Richtung; passt sonst keine Regel
(und kein LLM-Vorschlag), schlägt `KlassifikationsEngine` sie als Gegenbuchung vor — Soll
und Haben getauscht, immer zur Prüfung (Erstattung mindert Aufwand und Vorsteuer, § 17
UStG). Unabhängig von der Quelle prüft `buchung/mapper.py` die Bankseite gegen das
Vorzeichen: Bankkonto auf der falschen Seite → tauschen und zur Prüfung; keine Seite das
Bankkonto (Regel eines anderen Kontenrahmens) → zur Prüfung; ergäbe die Kontierung Soll =
Haben, bleibt der Umsatz offen (`buchung/kontierung.py`). Aus einer Umbuchung zwischen eigenen
Geldkonten mit Kontoauszug (`Kontenrahmen.ist_zahlungsmittel`, ohne Geldtransit) wird keine
gelernte Regel. Der Lader (`klassifikation/regeln_loader.py`) prüft jeden Wert — Konten 4–9
ASCII-Ziffern (Personenkonten bei DATEV-Sachkontenlänge 8 haben 9 Stellen) (nur schlichte Dezimalzahlen liest er als Zahl: `0x1340`, `1:20:00`, `4_920`
bleiben Text und sind keine Kontonummer), Muster nicht leer, ein Steuerschlüssel, den accounti
kennt (1, 2, 3, 8, 9, 18, 19, 91, 94), keine unbekannten Schlüssel (`prüfen`, `steuerschluessel`)
— und meldet einen Fehler mit Regelname. Die eingebauten Regeln
liefert `standard_regeln(kontenrahmen, bank_konto)` für SKR03 und SKR04 (für andere
Kontenrahmen keine).
