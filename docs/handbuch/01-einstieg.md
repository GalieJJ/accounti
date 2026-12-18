# 1 Einstieg

Dieses Kapitel erklärt, was accounti ist und wie es bedient wird: die wichtigsten
Grundbegriffe, die Installation in Kürze, den Aufbau der Kommandozeile, wo es Hilfe gibt und
wie accounti Datenbank, Konfiguration und Gesellschaft findet. Wer accounti zum ersten Mal
einrichtet, liest danach [Kapitel 2 – Einrichtung](02-einrichtung.md).

## Was accounti ist

accounti erledigt die laufende Buchhaltung eines kleinen oder mittleren Unternehmens in
Deutschland auf dem eigenen Server. Es nimmt Belege und Kontoumsätze entgegen, führt beides
zusammen, schlägt Buchungssätze nach SKR03 oder SKR04 vor und legt dem Menschen nur vor, was
unsicher ist. Daraus entstehen offene Posten, Zahlungsläufe, Mahnungen, die
Umsatzsteuer-Voranmeldung, der DATEV-Export für den Steuerberater und der Jahresabschluss
(bei Einnahmenüberschussrechnung bis zur Anlage EÜR).

```
  Belege                              Kontoumsätze
  Ordner · Upload · E-Mail            CSV · MT940/CAMT · FinTS
  Webhook · Belegportal               Kreditkarte · Marktplatz
        │                                    │
        └────────────────┬───────────────────┘
                         ▼
        Abgleich Beleg ↔ Umsatz → Kontierung (Regeln, Lernschleife, KI)
                         │
          sicher ────────┼──────── unsicher → Prüfen (Mensch gibt frei)
                         ▼
     Buchungssätze · Journal · offene Posten · Aufgaben
                         │
     Zahlung/Mahnung · USt-VA/ELSTER · DATEV · Abschluss/EÜR
```

Grundsätze, die überall gelten:

- **Der Mensch entscheidet.** Unsichere Vorschläge, Zahlungsläufe und Steuermeldungen gibt
  ein Mensch frei; Steuermeldungen und Zahlungen verlassen accounti nie ohne Freigabe.
- **Nichts wird überschrieben.** Eine freigegebene Buchung ändert sich nur noch per Storno
  mit Neubuchung; jede Buchung, Freigabe, Korrektur und jeder Export steht im
  hash-verketteten Journal (GoBD, § 146 Abs. 4 AO).
- **Die Daten bleiben im Haus.** Datenbank, Belegarchiv und Konfiguration liegen auf dem
  eigenen Server; die Oberfläche lädt nichts von fremden Servern. Ein KI-Dienst wird nur
  gefragt, wenn er eingerichtet ist (Abschnitt `llm`, siehe [Kapitel 2](02-einrichtung.md)).

## Grundbegriffe

Ausführlicher im [Glossar](glossar.md).

| Begriff | Bedeutung in accounti |
|---------|-----------------------|
| Beleg | Rechnung, Quittung, Gutschrift, Kontoauszug als Datei (PDF, Bild, XRechnung, ZUGFeRD) im Belegarchiv. Ohne Beleg keine Buchung (GoBD). |
| Umsatz | Eine Bewegung auf einem Bank-, Kreditkarten- oder Zahlungsdienstkonto (in der CLI auch „Transaktion“). |
| Buchungssatz | Soll-Konto, Haben-Konto, Betrag, Steuerschlüssel, Datum, Belegbezug. |
| Kontierung | Die Wahl der Konten und des Steuerschlüssels für einen Umsatz oder Beleg. |
| Vorschlag | Eine Kontierung, die accounti selbst gefunden hat, mit Sicherheit (Confidence) und Begründung. |
| Freigeben | Einen Vorschlag, einen Zahlungslauf oder eine Steuermeldung als geprüft bestätigen. |
| Storno | Gegenbuchung, die eine freigegebene Buchung aufhebt; beide bleiben sichtbar. |
| Journal | Unveränderbares, hash-verkettetes Protokoll aller Buchungen und Änderungen. |
| Kontenrahmen | Nummernsystem der Konten, SKR03 oder SKR04 (DATEV). |
| Gesellschaft | Eine eigene Firma mit eigener Datenbank, eigenem Belegarchiv und eigener Konfiguration. |
| Offener Posten | Eine Rechnung, die noch nicht (ganz) bezahlt ist — Forderung oder Verbindlichkeit. |
| Aufgabe | Etwas, das ein Mensch entscheiden oder erledigen muss (z. B. „Beleg fehlt“). |

## Wo was bedient wird

accounti hat zwei Bedienwege. Die **CLI** (Kommandozeile auf dem Server) kann alles, was
accounti kann. Der **Browser** zeigt heute die Übersicht, die Prüfschlange, Freigaben und
die persönlichen Einstellungen; weitere Seiten folgen mit Baustein 10c.

| Aufgabe | CLI | Browser |
|---------|-----|---------|
| Belege abholen, Bank abrufen, kontieren | ja | geplant (Belege hochladen: P3) |
| Vorschläge prüfen, freigeben, korrigieren | ja (`review`, `bestaetige`, `korrigiere`) | ja: Prüfen (`/pruefen`) |
| Storno und Korrektur freigegebener Buchungen | ja | ja: Buchung (`/buchungen/<ID>`) |
| Zahlungslauf und USt-VA freigeben | ja | ja: Freigaben (`/freigaben`) |
| Übersicht der Kennzahlen | — | ja: Übersicht (`/`); „Heute zu tun“ geplant (P2) |
| Gesellschaft wechseln | `-g` | ja: Gesellschaft (`/gesellschaft`) |
| Sprache, Darstellung, Tastenkürzel | — | ja: Mein Konto (`/konto`) |
| Konfiguration und Einstellungen | Datei `config/accounti.yaml` und `einstellungen …` | geplant (P5) |
| Benutzer, Rollen, zweiter Faktor | ja (`benutzer …`) | geplant (P6) |
| Einrichtungsassistent | — | geplant (P7) |
| Steuern, Abschluss, DATEV, Mahnwesen | ja | — (Fristenliste geplant: P2; weitere Ansichten nur als Entwurf, [Kapitel 11](11-weboberflaeche.md#geplant)) |

Die Web-Oberfläche beschreibt [Kapitel 11](11-weboberflaeche.md).

## Installation in Kürze

Es gibt zwei Wege. Beide stehen ausführlich an anderer Stelle; hier nur der Überblick.

**Mit Docker Compose (für den Betrieb empfohlen)** — App, PostgreSQL und geplanter Lauf in
Containern, Anleitung in [Betrieb › Schnellstart](../betrieb.md#schnellstart-mit-docker-compose):

```bash
cp config/accounti.example.yaml config/accounti.yaml   # Abschnitt mandant ausfüllen
# Geheimnisse in .env (POSTGRES_PASSWORD, ACCOUNTI_SCHLUESSEL, ACCOUNTI_SICHERUNG_SCHLUESSEL)
docker compose up -d --build
docker compose exec app accounti benutzer anlegen chef --rolle verwalter --rolle freigeber
docker compose exec app accounti benutzer 2fa chef
```

**Aus dem Quellcode (zum Ausprobieren und Entwickeln)** — Python 3.11 oder neuer,
Anleitung im [README › Quickstart](../../README.md#quickstart):

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp config/accounti.example.yaml config/accounti.yaml
accounti db init
```

Zusatzpakete und Werkzeuge, die nicht immer gebraucht werden: FinTS (`pip install
"accounti[fints]"`), Tesseract für gescannte Belege, Java mit KoSIT und Mustang für die
formale Prüfung von E-Rechnungen (`scripts/pruefwerkzeuge_installieren.sh`), ERiC für die
ELSTER-Übermittlung. Was davon wofür nötig ist, steht in den jeweiligen Kapiteln und im
[README › Voraussetzungen](../../README.md#voraussetzungen).

Prüfen, ob accounti läuft:

```bash
accounti version
```

```
accounti 0.1.0-dev
```

## Erste Schritte

Die Reihenfolge für eine neue Installation aus dem Quellcode (Docker: siehe oben):

1. Konfiguration anlegen: `config/accounti.example.yaml` nach `config/accounti.yaml`
   kopieren und mindestens `mandant` (Firmendaten), `buchhaltung.kontenrahmen` und
   `datev.wirtschaftsjahr_beginn` anpassen — [Kapitel 2](02-einrichtung.md#konfigurationsdatei).
2. Datenbank anlegen: `accounti db init` (ohne `--db` eine SQLite-Datei `accounti.db` im
   aktuellen Ordner).
3. Tresor-Schlüssel erzeugen und in die Umgebung legen: `accounti bank schluessel`, dann die
   ausgegebene Zeile `export ACCOUNTI_SCHLUESSEL=…` ausführen. Ohne ihn gibt es keinen
   zweiten Faktor, also keine Anmeldung im Browser.
4. Ersten Benutzer anlegen — er muss Verwalter sein — und den zweiten Faktor einrichten:
   `accounti benutzer anlegen chef --rolle verwalter --rolle freigeber`,
   `accounti benutzer 2fa chef` — [Kapitel 2](02-einrichtung.md#benutzer-rollen-und-zweiter-faktor).
5. Web-Oberfläche starten: `accounti serve` (TLS über einen Reverse-Proxy, siehe
   [Betrieb › Reverse-Proxy](../betrieb.md#reverse-proxy-mit-tls)), dann im Browser
   `/anmelden`.
6. Erste Daten: Bankumsätze importieren (`accounti import bank DATEI`) oder ein Bankkonto
   verbinden, Belege abholen, kontieren — [Kapitel 3](03-belege.md) und
   [Kapitel 4](04-bank-und-kontierung.md).

## Aufbau der Kommandozeile

Jeder Aufruf hat diese Form:

```bash
accounti [-g GESELLSCHAFT] GRUPPE BEFEHL [ARGUMENTE] [OPTIONEN]
```

- **Gruppe und Befehl:** Die Befehle sind nach Fachgebiet gruppiert, z. B. `belege
  abholen`, `opos liste`, `zahlung freigeben`. Einige Befehle stehen für sich, ohne
  Gruppe: `classify`, `review`, `bestaetige`, `korrigiere`, `lerne`, `serve`, `bwa`,
  `version`. Andere laufen für sich und haben zusätzlich Unterbefehle, z. B. `pruefen`
  (und `pruefen regeln`), `ustva` (und `ustva freigeben`), `nachfordern`, `verfahrensdoku`.
- **`-g` / `--gesellschaft`** ist die einzige Option **vor** der Gruppe. Sie wählt eine
  Gesellschaft aus der Registry und setzt damit `--db`, `--archiv` und `--config` aller
  Befehle (unten, [Gesellschaft](#gesellschaft--g)).
- **Optionen des Befehls** stehen **nach** dem Befehl: `accounti opos liste --db …`. Die
  meisten Befehle kennen `--db` (Datenbank), viele `--config` (Konfigurationsdatei) und
  `--archiv` (Belegarchiv). Welche genau, zeigt `--help` des Befehls.
- **Handelnde Person:** Befehle, die eine Freigabe oder Buchung auslösen, fragen bei
  eingerichteten Benutzern nach dem Einmalcode der handelnden Person. Wer handelt, steht in
  `ACCOUNTI_BENUTZER` (sonst der Anmeldename auf dem Server, bei manchen Befehlen `--von`) —
  [Kapitel 2](02-einrichtung.md#benutzer-rollen-und-zweiter-faktor).

Die Befehlsgruppen im Überblick:

| Gruppe | Wofür | Kapitel |
|--------|-------|---------|
| `db` | Datenbank anlegen und migrieren | 2 |
| `gesellschaft`, `benutzer`, `token` | Gesellschaften, Benutzer und Rollen, API-Token | 2, 10 |
| `einstellungen` | Einstellungen in der Datenbank: zeigen, ändern, Verlauf, Anträge, Geheimnisse | 2 |
| `belege`, `kanaele`, `rechnung` | Belegeingang, Kanäle, E-Rechnung | 3, 6 |
| `import`, `bank`, `fints`, `kreditkarte`, `classify`, `lerne`, `regeln` | Umsätze und Kontierung | 4 |
| `review`, `bestaetige`, `korrigiere`, `buchung`, `pruefen`, `nachfordern`, `aufgaben` | Prüfen, Freigeben, Aufgaben | 5 |
| `kontakte`, `opos` | Debitoren, Kreditoren, offene Posten | 6 |
| `zahlung`, `mahnwesen` | Zahlungsverkehr und Mahnwesen | 7 |
| `ustva`, `zm`, `elster`, `fristen` | Steuermeldungen | 8 |
| `journal`, `periode`, `anlagen`, `kasse`, `abschluss`, `verfahrensdoku` | Abschluss und GoBD | 9 |
| `export`, `datev`, `marktplatz` | DATEV und Marktplätze | 10 |
| `serve`, `betrieb`, `sicherung` | Web-Oberfläche, geplanter Lauf, Sicherung | 11, 12 |

**Rückgabewerte** (für Skripte und Cron): `0` = erledigt, `1` = fachlicher Fehler oder
Befund, der die Aktion stoppt (z. B. Fehler-Befunde bei `pruefen`, abgelehnte Freigabe),
`2` = Aufruf falsch (unbekannte Option, unbekannte oder fehlende Gesellschaft).

## Hilfe

**CLI:** Jede Ebene hat `--help`. Die Beschreibungen sind deutsch; die festen Texte der
Hilfe selbst (`Usage`, `Options`, `Show this message and exit`) kommen vom verwendeten
CLI-Baustein und sind englisch.

```bash
accounti --help                    # alle Gruppen und Befehle
accounti benutzer --help           # Befehle einer Gruppe
accounti benutzer anlegen --help   # Argumente und Optionen eines Befehls, mit Standardwerten
```

Ein Gruppenname ohne Befehl zeigt bei den meisten Gruppen die Hilfe, bei einigen nur
„Missing command.“ — dann `--help` anhängen. Die Vervollständigung mit der Tab-Taste richtet
`accounti --install-completion` für die laufende Shell ein.

**Browser:** „Hilfe“ (Fragezeichen-Symbol) in der Kopfleiste öffnet die Hilfe zum aktuellen
Bereich, `/hilfe` die Übersicht — auch ohne Anmeldung, ohne Daten. Hilfeseiten gibt es heute für
Übersicht, Prüfen, Freigaben, Anmeldung und Mein Konto; in der Prüfschlange zeigt `?` die
Tastenkürzel.

**Dieses Handbuch** und das [Glossar](glossar.md) erklären die Fachbegriffe.

## Datenbank

accounti speichert alles außer den Belegdateien in einer SQL-Datenbank: Umsätze, Belege
(Metadaten), Buchungen, Journal, Kontakte, offene Posten, Aufgaben, Protokolle.

| Datenbank | Wofür | URL-Beispiel |
|-----------|-------|--------------|
| SQLite | Ausprobieren, Einzelplatz, Tests | `sqlite:///accounti.db` (relativ zum aktuellen Ordner), `sqlite:////pfad/accounti.db` (absolut, vier Schrägstriche) |
| PostgreSQL | Betrieb, mehrere Personen, Docker | `postgresql+psycopg://accounti:PASSWORT@db:5432/accounti` |

Welche Datenbank ein Befehl nimmt, in dieser Reihenfolge:

1. die Option `--db` des Befehls,
2. die Datenbank der Gesellschaft aus `-g` (bzw. `ACCOUNTI_GESELLSCHAFT` oder dem
   `standard` der Registry),
3. die Umgebungsvariable `ACCOUNTI_DB`,
4. `sqlite:///accounti.db` im aktuellen Ordner.

Der Eintrag `database.url` in der Konfigurationsdatei wird **nicht** gelesen (so steht es
auch in der Vorlage).

Eine neue Datenbank anlegen und den Stand prüfen (Beispiel aus einem Probelauf):

```bash
accounti db init --db sqlite:///probe.db
accounti db upgrade --db sqlite:///probe.db
```

```
Datenbank initialisiert: sqlite:///probe.db
sqlite:///probe.db: Stand 7741b6c9930b (0 Migration(en))
```

`7741b6c9930b` ist die Kennung der neuesten Migration (hier die von Paket P4b); „0
Migration(en)“ heißt: Die Datenbank war schon auf dem Stand des Codes.

Fehlen in einer vorhandenen Datenbank Tabellen, legt accounti sie beim ersten Befehl selbst
an. Nach einem Update bringt `accounti db upgrade` die Datenbank auf den Stand des Codes —
[Kapitel 2](02-einrichtung.md#datenbank-anlegen-und-aktualisieren) und
[Betrieb › Upgrades](../betrieb.md#upgrades).

## Konfiguration

Die Konfiguration ist eine YAML-Datei, standardmäßig `config/accounti.yaml` relativ zum
aktuellen Ordner. Sie enthält Firmendaten, Kontenrahmen, Steuereinstellungen, Kanäle,
Zahlungs- und Mahnregeln. Vorlage mit allen Schlüsseln und Kommentaren:
[`config/accounti.example.yaml`](../../config/accounti.example.yaml).

Welche Datei gilt: `--config` des Befehls → Konfiguration der Gesellschaft (`-g`) →
`ACCOUNTI_KONFIG` → `config/accounti.yaml`. Daneben liest accounti `config/regeln.yaml`
(Kontierungsregeln, je Gesellschaft eigene Datei möglich) und `config/banken.yaml`
(CSV-Profile der Banken).

Geheimnisse (Passwörter, API-Schlüssel) gehören nicht in die Datei, sondern als Platzhalter
`${VARIABLE}` hinein und mit ihrem Wert in die Umgebung:

```yaml
llm:
  api_key: "${ANTHROPIC_API_KEY}"
```

Alternativ legt `accounti einstellungen geheimnis setzen` SMTP-Passwort, LLM-API-Schlüssel,
Webhook-Adresse und ELSTER-PIN verschlüsselt in der Datenbank ab (mit `ACCOUNTI_SCHLUESSEL`;
der Wert kommt über stdin); ein `${VARIABLE}` der Datei geht vor.

Die Datei ist der **Startwert**. Seit Paket P4b lassen sich die Abschnitte mit `accounti
einstellungen` in der Datenbank der Gesellschaft ändern — mit Verlauf, Person und Grund:

```bash
accounti einstellungen zeigen mandant --herkunft
accounti einstellungen setzen mandant.rechnung.zahlungsziel_tage 21 --grund "neue AGB"
```

Ab der ersten Änderung gilt für diesen Abschnitt der Stand aus der Datenbank, und die Datei
wird für ihn nicht mehr gelesen; solange ein Abschnitt keine Version hat, gilt allein die
Datei. Einzelheiten: [Kapitel 2 › Einstellungen in der Datenbank](02-einrichtung.md#einstellungen-in-der-datenbank).

Ist die Datei kaputt (YAML-Fehler, fehlerhafte Registry), laufen `accounti version` und
Befehle mit ausdrücklichem `--db` mit einem Hinweis weiter; Befehle mit `-g`, mit
Rechteprüfung (Freigaben, `benutzer …`, `token …`) sowie `serve`, `betrieb lauf` und
`sicherung` brechen mit der Fehlermeldung ab.

## Gesellschaft (`-g`)

Ohne weitere Einrichtung gibt es genau eine Gesellschaft namens `standard`; Datenbank,
Archiv und Konfiguration kommen dann aus den Optionen bzw. den Umgebungsvariablen. Wer
mehrere eigene Firmen bucht, trägt sie in die **Registry** ein (Abschnitt `gesellschaften`
der globalen Konfiguration, [Kapitel 2](02-einrichtung.md#mehrere-gesellschaften)) und wählt
sie je Aufruf:

```bash
accounti gesellschaft liste
accounti gesellschaft zeigen tochter
accounti -g tochter opos liste
export ACCOUNTI_GESELLSCHAFT=tochter      # gilt für alle folgenden Befehle der Shell
```

Ausgabe aus einem Probelauf mit zwei Gesellschaften:

```
                  Gesellschaften
┏━━━━━━━━━┳━━━━━━━━━━━━━┳━━━━━━━━━━━━━━┳━━━━━━━━━━┓
┃ Kürzel  ┃ Name        ┃ Kontenrahmen ┃ Standard ┃
┡━━━━━━━━━╇━━━━━━━━━━━━━╇━━━━━━━━━━━━━━╇━━━━━━━━━━┩
│ muster  │ Muster GmbH │ SKR03        │ ✓        │
│ tochter │ Tochter UG  │ SKR04        │          │
└─────────┴─────────────┴──────────────┴──────────┘
```

Ohne Registry antwortet `gesellschaft liste` mit einem Satz: „Eine Gesellschaft (standard) —
Datenbank, Archiv und Konfiguration aus den Optionen bzw. ACCOUNTI_DB, ACCOUNTI_ARCHIV,
ACCOUNTI_KONFIG. Mehrere: Abschnitt gesellschaften in …“.

Im **Browser** steht die aktive Gesellschaft mit Kennfarbe und Kürzel in der Kopfleiste. Wer
Rollen in mehreren Gesellschaften hat, kommt über diesen Namen zur Seite Gesellschaft
(`/gesellschaft`) und wechselt dort; alle Seiten zeigen danach die gewählte Gesellschaft.
Gesellschaften ohne eigene Rolle erscheinen nicht.

## Umgebungsvariablen

Die wichtigsten für den Alltag (vollständige Liste: [Betrieb › Umgebungsvariablen](../betrieb.md#umgebungsvariablen)):

| Variable | Bedeutung |
|----------|-----------|
| `ACCOUNTI_DB` | Datenbank-URL statt `--db` |
| `ACCOUNTI_ARCHIV` | Belegarchiv statt `--archiv` (Standard `archiv/belege`) |
| `ACCOUNTI_KONFIG` | Konfigurationsdatei statt `--config`, zugleich Ort der Registry |
| `ACCOUNTI_GESELLSCHAFT` | Gesellschaft statt `-g` |
| `ACCOUNTI_SCHLUESSEL` | Tresor-Schlüssel für Bankzugänge, Postfach-Passwörter und den zweiten Faktor |
| `ACCOUNTI_BENUTZER` | handelnde Person in der CLI |
| `ACCOUNTI_EINMALCODE` | Einmalcode für genau einen CLI-Befehl (Skripte) |

## Grenzen

- Der Browser deckt heute Übersicht, Prüfen, Buchungsdetail, Freigaben, Gesellschaftswechsel,
  Mein Konto und Hilfe ab. Einrichtung, Einstellungen, Benutzerverwaltung, Belege-Liste,
  Bank, Rechnungen, Steuern und Auswertungen im Browser sind **geplant** (Baustein 10b Teil 2
  und 10c P2–P7).
- `accounti bwa --period JJJJ-MM` gibt auf `main` nur „Noch nicht implementiert“ aus; die
  Berechnung nach DATEV-Schema ist vorhanden, die Ausgabe folgt. Auswertungen im Browser
  folgen mit Baustein 10b, Teil 2 (**geplant**).
- Die festen Texte der CLI-Hilfe sind englisch (siehe [Hilfe](#hilfe)).
- Ohne Benutzer prüft accounti keine Rechte: Jeder, der die CLI aufrufen kann, darf alles.
  Für den Betrieb mit mehreren Personen deshalb Benutzer einrichten
  ([Kapitel 2](02-einrichtung.md#benutzer-rollen-und-zweiter-faktor)).

## Häufige Fehler

| Meldung oder Beobachtung | Ursache | Abhilfe |
|--------------------------|---------|---------|
| Befehl findet keine Daten, im Ordner liegt plötzlich eine neue `accounti.db` | Befehl im falschen Ordner ohne `--db`/`ACCOUNTI_DB` aufgerufen: Der erste Befehl legt die SQLite-Datei samt Tabellen neu an. | Im richtigen Ordner arbeiten oder `ACCOUNTI_DB` bzw. eine Gesellschaft setzen; die leere Datei löschen. |
| `No such option: --db` | `--db` (oder `--config`) vor der Gruppe angegeben, z. B. `accounti --db … opos liste`. | Optionen nach dem Befehl: `accounti opos liste --db …`. |
| `No such option: -g` | `-g` nach dem Befehl angegeben. | `-g` direkt nach `accounti`: `accounti -g tochter opos liste`. |
| `Gesellschaft 'x' gibt es nicht (eingetragen: muster, tochter)` (Exit 2) | Tippfehler im Kürzel oder falsche Registry (`ACCOUNTI_KONFIG`). | `accounti gesellschaft liste` |
| `Mehrere Gesellschaften eingerichtet (muster, tochter) — --gesellschaft angeben oder gesellschaften.standard setzen` (Exit 2) | Registry ohne `standard`, Befehl ohne `-g`. | `-g` angeben oder `gesellschaften.standard` setzen. |
| `… gibt es nicht — --db prüfen; eine neue Datenbank legt 'accounti db init' an (nichts geändert)` | `db upgrade` auf eine SQLite-Datei, die es nicht gibt (Tippfehler im Pfad). | Pfad prüfen; neu anlegen nur mit `accounti db init`. |
| Befehle scheitern nach einem Update an fehlenden Tabellen oder Spalten | Datenbank nicht migriert. | `accounti db upgrade` (je Gesellschaft `accounti -g K db upgrade`), vorher sichern — [Betrieb › Upgrades](../betrieb.md#upgrades). |
| `Missing command.` | Gruppe ohne Befehl aufgerufen. | `accounti GRUPPE --help` |
