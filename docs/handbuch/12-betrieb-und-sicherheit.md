# 12 Betrieb und Sicherheit

Dieses Kapitel richtet sich an die Person, die accounti auf einem Server betreibt. Es gibt
einen Überblick über Docker, den geplanten Lauf, die Laufsperre, Rollen und Rechte,
Sicherung und Wiederherstellung, Aufbewahrung, Upgrades und Protokolle. Die vollständige
Betriebsanleitung mit allen Einzelheiten steht in **[Betrieb](../betrieb.md)**; dieses
Kapitel wiederholt sie nicht, sondern führt durch die Abläufe und verweist auf die Stellen.

**Wo:** alles in der **CLI** bzw. auf dem Server (Docker Compose). Im **Browser** sind ein
Bereich „Betrieb“ mit Sicherungsprotokoll, Aufbewahrung und Schemastand sowie eine
Benutzerverwaltung **geplant** (Baustein 10c, P5 und P6); eine Sicherung aus dem Browser
heraus ist nicht vorgesehen.

## Docker Compose

accounti läuft am einfachsten mit Docker Compose: drei Dienste aus einem Abbild.

| Dienst | Aufgabe |
|--------|---------|
| `db` | PostgreSQL 16, ohne veröffentlichten Port |
| `app` | `accounti serve` — Web-Oberfläche und REST-API, nur auf `127.0.0.1:${ACCOUNTI_PORT:-8400}` |
| `lauf` | `accounti betrieb lauf` — Bank- und Aufgabenlauf je Gesellschaft, alle `${ACCOUNTI_LAUF_MINUTEN:-60}` Minuten |

Erstinstallation in Kürze ([Betrieb › Schnellstart](../betrieb.md#schnellstart-mit-docker-compose)):

1. `config/accounti.yaml` aus der Vorlage anlegen und ausfüllen ([Kapitel 2](02-einrichtung.md)).
2. Geheimnisse in `.env` neben `docker-compose.yml` (`chmod 600`, nie ins Repository):
   `POSTGRES_PASSWORD`, `ACCOUNTI_SCHLUESSEL` (`accounti bank schluessel`),
   `ACCOUNTI_SICHERUNG_SCHLUESSEL` (`accounti sicherung schluessel`).
3. Starten:

   ```bash
   docker compose up -d --build
   ```

4. Ersten Verwalter mit zweitem Faktor anlegen:

   ```bash
   docker compose exec app accounti benutzer anlegen chef --rolle verwalter --rolle freigeber
   docker compose exec app accounti benutzer 2fa chef
   ```

5. Reverse-Proxy mit TLS davor ([Betrieb › Reverse-Proxy](../betrieb.md#reverse-proxy-mit-tls)).

Befehle im Container beginnen mit `docker compose exec app accounti …`; mit eingerichteten
Benutzern die handelnde Person mitgeben:
`docker compose exec -e ACCOUNTI_BENUTZER=chef app accounti …` (der Einmalcode wird
abgefragt). Das Abbild läuft als eigener Benutzer, schreibgeschützt bis auf das
Daten-Volume, ohne Linux-Capabilities, mit Speichergrenze (`ACCOUNTI_SPEICHER`, Standard
`1g`). Nicht enthalten sind FinTS, ERiC (ELSTER) und die Java-Prüfwerkzeuge für
E-Rechnungen ([Betrieb › Was im Abbild steckt](../betrieb.md#was-im-abbild-steckt--und-was-nicht)).
Alle Umgebungsvariablen: [Betrieb › Umgebungsvariablen](../betrieb.md#umgebungsvariablen).

## Geplanter Lauf

Der **geplante Lauf** holt regelmäßig Bankumsätze, gleicht ab, kontiert und erzeugt
Aufgaben und Erinnerungen — ohne dass jemand einen Befehl startet.

```bash
accounti betrieb lauf --intervall-minuten 60   # wiederholt, je Gesellschaft (Docker: Dienst lauf)
accounti betrieb lauf --einmal                 # ein Durchgang, z. B. aus Cron
```

Je Gesellschaft der Registry führt er `bank lauf` (abrufen → Kreditkarten → offene Posten
zuordnen → abgleichen → kontieren, ohne KI) und `aufgaben lauf` (Prüfläufe, Erinnerungen)
aus und protokolliert Schritt, Rückgabewert und Dauer; ein Fehler steht mit Grund im
Protokoll (`docker compose logs lauf`). Ohne Docker genügt ein Cron-Eintrag mit
`accounti betrieb lauf --einmal`.

Belege holt der geplante Lauf **nicht** ab: `accounti belege abholen --kanal …` für Ordner,
E-Mail und Connector braucht je Kanal einen eigenen Cron-Eintrag
([Kapitel 3](03-belege.md#belegkanäle)).

## Laufsperre

Je Gesellschaft läuft ein Bank- bzw. Aufgabenlauf höchstens **einmal zugleich** — über
geplanten Lauf, CLI und REST-API hinweg. Zwei gleichzeitige Läufe würden denselben Umsatz
doppelt kontieren. Die Sperre liegt in der Datenbank (PostgreSQL: Advisory-Lock; SQLite:
Sperrdatei `*.lauf-*.sperre` neben der Datenbank). Wer sie nicht bekommt, **wartet nicht**:
CLI Exit 1, REST-API 409.

Dieselbe Sperre halten auch die Einzelschritte der Bankkette (`bank abrufen`,
`fints freigeben`, `kreditkarte abgleich`, `opos zuordnen`, `bank abgleich`, `classify`),
`opos verbuchen` und `periode schliessen`; `nachfordern` hält die Sperre des
Aufgabenlaufs ([Betrieb › REST-API](../betrieb.md#rest-api)). Bricht ein Befehl mit dem
Hinweis auf einen laufenden Lauf ab: kurz warten und wiederholen.

## Benutzer, Rollen und Rechte

Einrichtung und Befehle: [Kapitel 2](02-einrichtung.md#benutzer-rollen-und-zweiter-faktor);
alle Regeln zu Sperre, Sitzung, Verwaltung mehrerer Gesellschaften und letztem Verwalter:
[Betrieb › Benutzer, Rollen, Anmeldung](../betrieb.md#benutzer-rollen-anmeldung).

Rollen sind nicht hierarchisch; ein Benutzer kann mehrere haben, je Gesellschaft
verschieden.

| Recht | `betrachter` | `buchhalter` | `freigeber` | `verwalter` |
|-------|:-:|:-:|:-:|:-:|
| lesen | ✓ | ✓ | ✓ | ✓ |
| buchen, prüfen, korrigieren | | ✓ | | |
| Belege einliefern | | ✓ | | |
| Läufe starten | | ✓ | | |
| Buchungen freigeben (auch Festschreiben, Saldovortrag, DATEV-Export) | | ✓ | ✓ | |
| Zahlungsläufe freigeben | | | ✓ | |
| Steuermeldungen freigeben (auch Monat und Jahr wieder öffnen) | | | ✓ | |
| Regeln lernen (anlegen nur zusammen mit buchen) | | ✓ | | ✓ (deaktivieren) |
| verwalten: Benutzer, Token, Einstellungen | | | | ✓ |

Welche Befehle zu welchem Recht gehören, zeigen
[Kapitel 5 › Rollen und Einmalcode](05-pruefen-und-freigeben.md#rollen-und-einmalcode), die
Kapitel 7–9 und
[README › Prüfung, Journal und Festschreibung](../../README.md#prüfung-journal-und-festschreibung);
die maßgebliche Liste steht in der Verfahrensdokumentation.

**Sicherheitsmodell in Kürze:**

- Anmeldung im Browser nur mit Passwort (mindestens 12 Zeichen) **und** zweitem Faktor
  (TOTP-App oder einmal gültiger Wiederherstellungscode).
- Freigaben mit Außenwirkung (Zahlungslauf, Voranmeldung, Storno freigegebener Buchungen)
  verlangen im Browser einen frischen Einmalcode; in der CLI verlangt jede gebundene Aktion
  den Einmalcode der handelnden Person.
- Funktionstrennung: Wer einen Zahlungslauf anlegt, gibt ihn nicht frei (im Browser für
  Ein-Personen-Betriebe abschaltbar, `zahlung.ersteller_darf_freigeben`); wer bucht, öffnet
  keine Festschreibung. Zahlungsläufe (`zahlung.vier_augen`) und Steuermeldungen
  (`elster.vier_augen`, [Kapitel 8](08-steuern.md#vier-augen-prinzip-für-steuermeldungen))
  lassen sich zusätzlich an zwei Personen binden; schaltet die Datenbank-Version den Schalter
  für Steuermeldungen ein, kann ihn keine Konfiguration abschalten (auch keine eigene
  `--config` in der CLI), nur ein bestätigter Antrag.
- Bankzugänge, TOTP-Geheimnisse, Postfach-Passwörter und die Geheimnisse der Einstellungen
  (SMTP-Passwort, LLM-API-Schlüssel, Webhook-Adresse, ELSTER-PIN) liegen verschlüsselt in
  der Datenbank (Tresor-Schlüssel `ACCOUNTI_SCHLUESSEL`); API-Token nur als Hash.
- Einstellungen ändern sich nur über neue Versionen mit Person und Grund
  (`accounti einstellungen`); wer bei aktivem Vier-Augen-Prinzip eine Kontrolle lockert,
  braucht eine zweite Person ([Kapitel 2](02-einrichtung.md#bestätigung-und-anträge)). Wer
  roh in die Datenbank schreiben kann, kann auch Versionen und Journal fälschen — der Schutz
  gilt gegen Versehen und gegen Wege über accounti, nicht gegen Zugriff auf den Server.
- Die CLI läuft auf dem Server: Wer sie aufrufen kann, kommt meist auch an die Datenbank.
  Die Rechteprüfung bindet Freigaben an Personen und fängt Versehen ab; sie ersetzt keine
  Zugriffskontrolle auf den Server.

## Sicherung und Wiederherstellung

**Wo:** CLI. Einzelheiten: [Betrieb › Sicherung](../betrieb.md#sicherung-und-wiederherstellung).

Eine Sicherung enthält Datenbank und Belegarchiv in **einer verschlüsselten Datei**
(AES-256-GCM, Schlüssel aus `ACCOUNTI_SICHERUNG_SCHLUESSEL`) mit Manifest; sie läuft im
laufenden Betrieb und ergibt einen stimmigen Stand. Die Einstellungen der Datenbank laufen
mit; die Konfigurationsdatei nicht — wer sie mitsichern will, legt `accounti einstellungen
export --ziel …` daneben ([Kapitel 2](02-einrichtung.md#export--der-rückweg-zur-datei); die
Datei enthält keine Geheimnisse, aber IBAN und Steuernummer).

1. Einmal einen Schlüssel erzeugen und **getrennt von den Sicherungen** aufbewahren
   (Passwortmanager, Tresor) — ohne ihn ist keine Sicherung lesbar:

   ```bash
   accounti sicherung schluessel
   ```

2. Regelmäßig sichern (z. B. täglich per Cron), je Gesellschaft und die Systemdatenbank:

   ```bash
   accounti sicherung erstellen --ziel /sicherungen/
   accounti -g tochter sicherung erstellen --ziel /sicherungen/
   accounti sicherung erstellen --system --ziel /sicherungen/
   ```

3. Die Dateien vom Server weg kopieren (z. B. mit restic oder borg — sie sind schon
   verschlüsselt).
4. Prüfen, ohne etwas zu schreiben:

   ```bash
   accounti sicherung pruefen /sicherungen/accounti-standard-20261020-030000.sicherung
   ```

5. Wiederherstellen — nur in eine **leere** Datenbank und ein leeres Archiv, alles oder
   nichts:

   ```bash
   accounti sicherung wiederherstellen DATEI --db postgresql+psycopg://…/leer --archiv /leer/belege
   ```

| Option | `erstellen` | `wiederherstellen` |
|--------|-------------|--------------------|
| `--ziel` | Datei oder Ordner (dann mit Zeitstempel), Pflicht | — |
| `--archiv` | Belegarchiv | Ziel des Belegarchivs |
| `--ohne-archiv` | nur die Datenbank | nur die Datenbank |
| `--system` | Systemdatenbank (Benutzer, Rollen, Token) | Ziel ist die Systemdatenbank |
| `--fremde-gesellschaft` | — | Sicherung einer anderen Gesellschaft bewusst übernehmen |

**Wiederherstellungstest** jedes Quartal und nach jedem Update: in eine Probedatenbank
zurückspielen, mit lesenden Befehlen vergleichen (`opos liste`, `abschluss susa`, `journal`)
und `journal pruefen --kopf NR:HASH` mit dem notierten Kopf aufrufen
([Betrieb › Wiederherstellungstest](../betrieb.md#wiederherstellungstest-jedes-quartal-und-nach-jedem-update)).
Das Ergebnis im Betriebsprotokoll festhalten.

Nach dem Zurückspielen einer **älteren Systemdatenbank** gelten widerrufene Token, alte
Passwörter und entzogene Rollen wieder: `benutzer liste` und `token liste` prüfen und
nachziehen.

## Aufbewahrung

**Wo:** CLI. Einzelheiten und Rechtsstand: [Betrieb › Aufbewahrung](../betrieb.md#aufbewahrung-und-löschkonzept).

```bash
accounti betrieb aufbewahrung
accounti betrieb aufbewahrung --stichtag 2027-01-01
accounti betrieb aufbewahrung --institut          # Kreditinstitut, Versicherung: Belege 10 Jahre
```

Der Bericht zeigt je Bestand (Buchungen, Belege, Protokolle, Kassenbuch, Journal …) Frist,
Rechtsgrundlage, ältesten Eintrag und wie viele Einträge frühestens ausgesondert werden
**dürften**. Kurz: Bücher, Journal und Protokolle 10 Jahre, Buchungsbelege und Rechnungen
8 Jahre (§ 147 AO in der Fassung des BEG IV, § 14b UStG), jeweils ab Schluss des
Kalenderjahres; die Frist läuft nicht ab, solange die Unterlagen für eine noch offene
Steuerfestsetzung von Bedeutung sind (§ 147 Abs. 3 Satz 5 AO).

**accounti löscht nichts von selbst.** Das Belegarchiv hat keinen Löschpfad; Buchungen und
Protokolle sind unveränderbar. Ein protokolliertes Aussondern ist noch nicht umgesetzt.
Sicherungen fallen unter dieselben Fristen. Welche Unterlagen wann vernichtet werden, mit
dem Steuerberater abstimmen.

## Upgrades

**Wo:** CLI. Einzelheiten je Version: [Betrieb › Upgrades](../betrieb.md#upgrades) und
[Changelog](../../CHANGELOG.md).

1. Neues Abbild bauen, schreibende Dienste anhalten, sichern:

   ```bash
   docker compose build
   docker compose stop app lauf
   docker compose run --rm app sicherung erstellen --ziel /arbeit/daten/sicherungen/
   ```

2. Datenbanken migrieren — die **Systemdatenbank zuerst**, dann jede Gesellschaft:

   ```bash
   set -a; . ./.env; set +a
   docker compose run --rm app -g muster db upgrade --db "$ACCOUNTI_SYSTEM_DB"
   docker compose run --rm app -g muster db upgrade
   docker compose run --rm app -g tochter db upgrade
   ```

   Ohne Registry genügt `docker compose run --rm app db upgrade`.

3. Starten:

   ```bash
   docker compose up -d
   ```

`db upgrade` erkennt auch Datenbanken ohne Versionsvermerk und leitet ihren Stand aus dem
Schema ab. Passt der Vermerk nicht zum Schema (z. B. nach einem Entwicklungszweig), bricht
es mit Erklärung ab; dann hilft `db upgrade --aus-schema` (vorher sichern). `db upgrade`
legt keine neue SQLite-Datei an — dafür ist `db init` da.

| Option von `db upgrade` | Bedeutung |
|-------------------------|-----------|
| `--db` | Datenbank (sonst `-g` bzw. `ACCOUNTI_DB`) |
| `--alembic-ini` | eigene `alembic.ini` (sonst die des Quellbaums bzw. `/app/alembic.ini`) |
| `--aus-schema` | Stand aus dem Schema ableiten und fehlende Migrationen nachholen |

Nach dem Update auf Baustein 7 (Journal) einmal `journal uebernehmen` und `journal pruefen`
([Kapitel 9](09-abschluss-und-gobd.md#bestand-übernehmen-nur-nach-einem-upgrade)).

Nach dem Update auf Baustein 10c, Paket P4b (Migration `7741b6c9930b`) einmal `accounti
einstellungen pruefen` je Gesellschaft. `db upgrade` nach **jedem** Update ausführen, auch
ohne neue Migration: Es hält geänderte Standards der Einstellungen im Journal fest; bis
dahin warnen `einstellungen pruefen` und der Start von `serve`
([Betrieb › Einstellungen](../betrieb.md#einstellungen-datei-und-datenbank)).

## Protokolle

| Protokoll | Inhalt | Wo |
|-----------|--------|----|
| Anmeldeprotokoll | Anmeldungen, Fehlversuche, Sperren, Rollen- und Tokenänderungen | `accounti benutzer protokoll [--benutzer NAME] [--anzahl 50]` |
| Journal | jede Buchung, Freigabe, Korrektur, Festschreibung, jeder Export | `accounti journal` ([Kapitel 9](09-abschluss-und-gobd.md#journal)) |
| Fachprotokolle | Übermittlung, USt-IdNr.-Prüfung, Zahlungslauf, Abschluss | je Fachbefehl, im Aufbewahrungsbericht gezählt |
| Betriebsprotokoll | Zugriffe (ohne IP und Benutzer), Fehler, Schritte des geplanten Laufs | Fehlerausgabe des Prozesses (stderr); in Docker `docker compose logs app` bzw. `lauf` |

Das Betriebsprotokoll schwärzt IBAN, E-Mail-Adressen, Token, Passwörter, PIN und TAN und
schreibt keine Belegtexte. Stufe und Format: `ACCOUNTI_PROTOKOLL_STUFE` (`INFO` …) und
`ACCOUNTI_PROTOKOLL_FORMAT` (`text` oder `json` für einen Log-Sammler). Einzelheiten:
[Betrieb › Protokollierung](../betrieb.md#protokollierung).

## Grenzen

- Kein Betriebsbereich, keine Benutzerverwaltung und keine Anzeige des Sicherungsstands im
  Browser (geplant, P5/P6).
- Keine eingebaute Rotation oder Fernablage der Sicherungen; das übernimmt ein
  Sicherungswerkzeug.
- Kein protokolliertes Aussondern nach Ablauf der Fristen.
- Abschnitte `bank` (FinTS-Produkt-ID, Kreditkarten-Muster) gelten teilweise für die ganze
  Installation ([Betrieb › Mehrere Gesellschaften](../betrieb.md#mehrere-gesellschaften)).
- Eine Begrenzung der Anmeldeversuche je IP-Adresse gehört in den Reverse-Proxy.

## Häufige Fehler

| Meldung oder Lage | Ursache und Abhilfe |
|-------------------|--------------------|
| Befehl endet mit Exit 1, ein Lauf läuft schon | [Laufsperre](#laufsperre): warten und wiederholen; im Zweifel `docker compose logs lauf`. |
| `serve` startet nicht (Exit 2) mit Hinweis auf `accounti db upgrade` | Die Systemdatenbank ist nicht migriert: `db upgrade` mit `--db` der Systemdatenbank, dann die Gesellschaften. |
| Befehle scheitern nach dem Update an einer fehlenden Spalte oder Tabelle | `db upgrade` für diese Datenbank fehlt. |
| `serve` meldet „Einstellungen …: 1 Abschnitt weicht von der Datei ab (…)“ | Die Datei weicht von der Datenbank ab; es gilt die Datenbank. Einzelheiten mit `accounti einstellungen pruefen`, ggf. `uebernehmen --aus-datei` ([Kapitel 2](02-einrichtung.md#herkunft-abweichung-und-prüfung)). |
| `serve` meldet „Einstellungen …: nicht prüfbar — accounti einstellungen pruefen“ | Die Datenbank dieser Gesellschaft ist beim Start nicht lesbar; der Server startet trotzdem. `accounti -g KUERZEL einstellungen pruefen` nennt die Ursache. |
| `db upgrade` bricht ab, „Vermerk passt nicht zum Schema“ | Sichern, dann `db upgrade --aus-schema` ([Betrieb › Upgrades](../betrieb.md#upgrades)). |
| `sicherung erstellen` bricht ab, Archiv fehlt oder leer | Falsches `--archiv` oder Arbeitsverzeichnis (Cron). Pfad prüfen; relative Pfade gelten ab dem Arbeitsverzeichnis. |
| `sicherung wiederherstellen` lehnt ab | Ziel nicht leer, Sicherung einer anderen Gesellschaft (`--fremde-gesellschaft`) oder Systemsicherung ohne `--system`. |
| Sicherung nicht lesbar | Falscher oder fehlender `ACCOUNTI_SICHERUNG_SCHLUESSEL` (sonst `ACCOUNTI_SCHLUESSEL`). |
| Niemand kann sich mehr anmelden, letzter Verwalter gesperrt | Selbst entsperren auf der Shell: `ACCOUNTI_BENUTZER=chef accounti benutzer entsperren chef`; Sonderfälle in [Betrieb › Benutzer](../betrieb.md#benutzer-rollen-anmeldung). |
| Freigabe in der CLI bricht mit Hinweis auf die Systemdatenbank ab | `ACCOUNTI_SYSTEM_DB` bzw. Registry zeigt auf eine andere Benutzerverwaltung als die, an die die Gesellschaft gebunden ist ([Betrieb › Benutzer](../betrieb.md#benutzer-rollen-anmeldung)). |
