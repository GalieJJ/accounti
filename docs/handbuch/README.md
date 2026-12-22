# accounti — Handbuch

Dieses Handbuch beschreibt, wie accounti im Alltag bedient wird: vom ersten Start über
Belege, Bank, Prüfen und Freigeben bis zu Steuermeldung, Jahresabschluss und Betrieb. Es
erklärt Abläufe Schritt für Schritt und nennt zu jeder Funktion, ob sie in der
Kommandozeile (**CLI**), im **Browser** oder in beiden bedient wird.

> **Stand:** Baustein 10c, Paket P4 (P4a–P4c, Version `0.1.0-dev`; Einstellungen in der
> Datenbank mit `accounti einstellungen` samt Export, Verfahrensdokumentation zum Stichtag,
> Vier-Augen-Prinzip für Steuermeldungen). Was im [Bauplan](../bauplan.md) erst geplant ist —
> vor allem die Pakete P2, P3, P5–P7 von Baustein 10c (Übersicht „Heute zu tun“, neue
> Prüfschlange, Einstellungen, Benutzerverwaltung und Einrichtungsassistent im Browser) —,
> steht hier ausdrücklich als **geplant** und nicht als vorhanden.

## Für wen

| Leserin, Leser | Schwerpunkt | Kapitel |
|----------------|-------------|---------|
| Inhaberin, Inhaber eines kleinen Unternehmens | Überblick, Freigaben, Steuern, Abschluss | 1, 5, 7, 8, 9, 11 |
| Mitarbeitende in der Buchhaltung | Belege, Bank, Kontierung, Prüfen, Rechnungen, Mahnwesen | 3–7, 11 |
| Einrichtende Person (oft dieselbe) | Konfiguration, Kontenrahmen, Gesellschaften, Benutzer | 1, 2, 10 |
| Betreiberin, Betreiber des Servers | Installation, Docker, Sicherung, Upgrades, Sicherheit | 1, 12 und [Betrieb](../betrieb.md) |

accounti ersetzt keine Steuerberatung. Wo accounti sich nach UStG, AO, GoBD, HGB oder EStG
richtet, nennt das Handbuch die Vorschrift; ob eine Einstellung für das eigene Unternehmen
passt (Kontenrahmen, Gewinnermittlung, Voranmeldungszeitraum, Steuerschlüssel), ist mit
dem Steuerberater abzustimmen.

## Aufbau

Jedes Kapitel beginnt mit einer kurzen Einleitung (wozu), führt dann die Abläufe als
nummerierte Schritte vor und endet mit zwei festen Abschnitten:

- **Grenzen** — was accounti (noch) nicht kann.
- **Häufige Fehler** — Meldungen, die oft vorkommen, und was dagegen hilft.

Schreibweisen:

- Befehle stehen in `bash`-Blöcken und beginnen mit `accounti`. In einer Docker-Installation
  steht davor `docker compose exec app` (siehe [Betrieb](../betrieb.md)).
- **CLI** heißt: Befehl auf dem Server. **Browser** heißt: Web-Oberfläche nach
  `accounti serve`, mit Pfad der Ansicht, z. B. „Prüfen“ (`/pruefen`).
- **geplant** heißt: im Bauplan vorgesehen, auf `main` noch nicht vorhanden.
- Beispielausgaben stammen aus echten Probeläufen gegen eine Probedatenbank; Firmennamen,
  Nummern und Beträge darin sind erfunden.
- Platzhalter in Großbuchstaben (`NAME`, `<ID>`) sind durch eigene Werte zu ersetzen.

## Inhalt

| Nr. | Kapitel | Inhalt |
|-----|---------|--------|
| 1 | [Einstieg](01-einstieg.md) | Was accounti ist, Grundbegriffe, Installation in Kürze, Aufbau der CLI, Hilfe, Datenbank, Konfiguration und Gesellschaft (`-g`) |
| 2 | [Einrichtung](02-einrichtung.md) | Konfiguration, Kontenrahmen SKR03/SKR04, Gewinnermittlung, Wirtschaftsjahr, mehrere Gesellschaften, Benutzer, Rollen und zweiter Faktor, Einstellungen in der Datenbank, `db init`/`db upgrade` |
| 3 | [Belege](03-belege.md) | Belegeingang über Ordner, Upload, E-Mail, Webhook, Connector und REST-API; Erkennung, E-Rechnung im Eingang, Dubletten, Prüfung und Freigabe, Belegnachforderung, Belegarchiv und Aufbewahrung |
| 4 | [Bank und Kontierung](04-bank-und-kontierung.md) | Bankimport, Bankkonten und Live-Abruf (FinTS), Kreditkarten, Belegabgleich, Kontierung mit Regeln, Lernschleife und KI, geplanter Lauf (`bank lauf`) |
| 5 | [Prüfen und Freigeben](05-pruefen-und-freigeben.md) | Status einer Buchung, Prüfschlange, Freigeben, Korrektur und Storno, Zurückstellen, Rückfragen und Aufgaben, Rollen und Einmalcode, Prüfregeln |
| 6 | [Rechnungen, Kontakte, offene Posten](06-rechnungen-kontakte-opos.md) | Debitoren und Kreditoren, USt-IdNr.-Prüfung, Ausgangsrechnungen als XRechnung/ZUGFeRD mit Gutschrift und Korrektur, offene Posten mit Zuordnung und Verrechnung |
| 7 | [Zahlungen und Mahnwesen](07-zahlungen-und-mahnwesen.md) | Zahlungsvorschlag, Zahlungslauf, Vier-Augen-Prinzip, Freigabe, SEPA-Datei; Mahnlauf, Verzugszinsen, Mahnsperre; Kassenbuch |
| 8 | [Steuern](08-steuern.md) | Umsatzsteuer-Voranmeldung, ELSTER, Dauerfristverlängerung, Zusammenfassende Meldung, OSS, Fristenkalender |
| 9 | [Abschluss und GoBD](09-abschluss-und-gobd.md) | Wirtschaftsjahr, Anlagen und AfA, Kassenbuch (GoBD), Periodenabschluss (Festschreibung), Journal, Verfahrensdokumentation, Jahresabschluss und EÜR, DATEV-Übergabe |
| 10 | [Integrationen](10-integrationen.md) | Marktplätze und Zahlungsdienste, FinTS und Kreditkarten (Überblick), REST-API und Token, Beleg-Webhook, paperless-ngx (geplant) |
| 11 | [Web-Oberfläche](11-weboberflaeche.md) | Starten, Anmeldung, Navigation, Prüfen im Browser, Freigaben, Mein Konto, Hilfe, Handy, geplante Ansichten |
| 12 | [Betrieb und Sicherheit](12-betrieb-und-sicherheit.md) | Docker, geplanter Lauf, Laufsperre, Rechte je Rolle und Sicherheitsmodell, Sicherung und Wiederherstellung, Aufbewahrung, Upgrades, Protokolle |
| — | [Glossar](glossar.md) | Fachbegriffe von A bis Z |

## Weitere Dokumente

Das Handbuch verweist auf diese Dokumente, statt sie zu wiederholen:

- [README des Projekts](../../README.md) — Funktionsübersicht, Schnellstart, Befehlsbeispiele
- [Betrieb](../betrieb.md) — Docker Compose, Umgebungsvariablen, Gesellschaften, Benutzer,
  Reverse-Proxy, Sicherung, Aufbewahrung, Upgrades
- [Architektur](../architektur.md) — Module, Datenmodell, Erweiterungspunkte
- [Bauplan](../bauplan.md) — Bausteine, Reihenfolge, was vorhanden und was geplant ist
- [Changelog](../../CHANGELOG.md) — Änderungen je Version
- [Specs](../specs/) und [Pläne](../plans/) — fachliche Entscheidungen je Baustein
- [Beispielkonfiguration](../../config/accounti.example.yaml) — alle Konfigurationsschlüssel
  mit Kommentar
