# Einstellungen: Fachkern und CLI (Baustein 10c, Paket P4) — Umsetzungsplan

> **Für agentische Umsetzer:** Aufgaben der Reihe nach, jede testgetrieben (Test zuerst, rot sehen,
> implementieren, grün sehen). Checkboxen (`- [ ]`) zum Abhaken. Ablageort beim Zusammenführen:
> `docs/plans/2026-10-26-oberflaeche-p4-einstellungen-kern.md` (mit dem ersten PR, danach
> fortgeschrieben). **Drei PRs nacheinander** (D28), je Squash-Merge gegen `main`:
> `feat/oberflaeche-p4a-einstellungen-lesen` (Schritte 0–6), `feat/oberflaeche-p4b-einstellungen-schreiben`
> (Schritte 7–10, 12, 13, 16) und `feat/oberflaeche-p4c-steuer-vier-augen` (Schritte 11, 14, 15);
> Schritt 17 läuft je PR für dessen Teil. Ein PR zweigt erst ab, wenn der vorige auf `main` ist.
>
> **Fassung 3** (26.10.2026): Befunde der gegnerischen Prüfung von Fassung 1 und der Gegenprüfung
> von Fassung 2 (Kennung „G-…“) eingearbeitet (Abschnitt „Prüfbefunde und Umgang“ am Ende).
> Grundlage: Spec 10c (`spec-10c-oberflaeche-einrichtung.md`, Stand „entschieden“, Ablage beim
> Merge `docs/specs/2026-10-26-oberflaeche-einrichtung.md`) und Skizzen (`spec-10c-skizzen.md`, vor
> allem 6b und 7). Code gelesen auf `main` 87c6c8d (= 18faeaa + #32, Paket A gemergt) und in den
> Worktrees `gt-abschluss` (Paket F, 410cc64), `gt-steuer-datev` (Paket E, 243754f), `gt-belege`
> (2d1aec2), `gt-debitoren` (2f62e17) und `web-oberflaeche` (10b-1, 43031a7). Seit Fassung 2 hat
> keiner dieser Stände Lader, Konfigurationsmodule, Migrationen oder `yaml.safe_load`-Stellen
> außerhalb der Positivliste geändert, die Vorlage nur in einem Kommentar (nachgeprüft per
> `git diff`). **Abzweigen erst, wenn 10b-1 und alle
> `fix/gesamttest-*`-Branches auf `main` sind** (Spec Abschnitt 9, R2). Vor Schritt 0 die im
> Abschnitt „Was P4 vorfindet“ genannten Signaturen auf `main` neu lesen; weicht etwas ab, gilt
> `main`, und dieser Plan wird an der Stelle nachgezogen.
>
> **Vor Schritt 7 (P4b) vom Nutzer zu entscheiden:** D6 (Standards nicht einfrieren, Abweichung
> vom Wortlaut von F1; Ausgleich über Journaleinträge der Standards, keine Spalte). Siehe „Offene
> Punkte“ 5. **D6 ist entschieden** (04.11.2026, Nutzer): „Nur Datei + Änderung“, wie
> vorgeschlagen — Standards werden nicht eingefroren, der Ausgleich läuft über Journaleinträge
> `einstellung_standards`. **D26 ist entschieden** (26.10.2026, wie vorgeschlagen; vom Nutzer
> am 04.11.2026 bestätigt): Ziel-Host-Felder sind K2;
> die Ergänzung von Anhang A der Spec steht als Doku-Baustein „Spec 10c, Anhang A“ und wird mit
> P4b eingetragen.

**Ziel:** Einstellungen leben ab der ersten Änderung in der Datenbank der Gesellschaft: nur
anfügend versioniert, mit Person, Grund, Quelle, Hash-Kette und Journal. Die YAML bleibt Startwert
und kann Abschnitte festlegen; Betriebswerte kommen immer aus Datei oder Umgebung. Ein zentraler
Abschnittsleser ersetzt jedes `yaml.safe_load` der Konfiguration. Alle Lader behalten ihren
Modelltyp und ihre Signatur (Ausnahme: `lade_oss(pfad, zeitraum)` und
`gewinnermittlung_angegeben(pfad, wj)` bekommen den Zeitraum als Pflichtparameter, D14), sehen
aber je Befehl bzw. Anfrage genau einen Stand der Datenbank.
Wer eine Kontrolle abschwächen will, stellt einen Antrag, den eine zweite Person bestätigt.
Periodenwerte verhindern, dass eine Änderung auf abgeschlossene Zeiträume zurückwirkt.
Geheimnisse stehen nur als Chiffrat in der Datenbank. Die CLI kann alles, was P5 später im Browser
anbietet: zeigen, setzen, Verlauf, prüfen, Datei-Stand übernehmen, exportieren, Geheimnisse und
Anträge. Dazu kommt das Vier-Augen-Prinzip für Steuermeldungen (`elster.vier_augen`). P4 hat
**keine neuen Seiten**. Bestehende Web-Wege binden den Stand der aktiven Gesellschaft, damit
Datenbank-Werte dort wirken.

**Spec:** Abschnitte 1.3, 4 (Leitlinien 1, 6, 7), 5 (E1–E6), 6.4 und 6.10 (A113–A119) · Anforderungen
**A39–A54, A122, A124, A125** · Akzeptanz **AK24 (CLI-Teil), AK25, AK26 (Fachkern), AK27
(Fachkern + CLI), AK28 (Fachkern), AK30 (CLI-Teil), AK31–AK35, AK76–AK81 (AK81 ohne Seite),
AK100** · Anhang A (Inventar, Stufen, Perioden) · **Baut auf:** 10a (Kontext, Registry, Rechte in
der CLI, Tresor, Sicherung, Aufbewahrung), 7 (Journal, Schreibsperre, Sperren,
Verfahrensdoku), 9 (`elster.freigabe`, Protokoll), 10b-1 (Web-Gerüst, `angemeldet`, i18n),
Paket A (`lade_buchhaltung` mit einer Kontenrahmen-Quelle, `db upgrade`, `SCHEMA_STAND`),
Paket F (`abschluss.konfiguration.wirtschaftsjahr`), Paket E (`lade_abschluss` mit
Marktplatzkonten) · **Nicht hier:** alle Seiten unter `/einstellungen`, Verwaltungsmodus,
Benachrichtigung (P5); Benutzer und Einladung (P6); Assistent und `einrichtung.stand` (P7);
„wartet auf eine zweite Person“ in Übersicht, Fristenliste und `/freigaben`-Karten (P2).

```
 CLI (Typer)                                         Web (FastAPI, 10a/10b-1)
   Callback richte_kontext_ein ─ neuer Stand           Middleware Einstellungsstand ─ neuer Stand je Anfrage
   --db-Parameter (jede Ebene) ─ binde + Schnappschuss angemeldet / api_zugang ─ binde Gesellschaft + Schnappschuss
        │                                                   │
        ▼                                                   ▼
 einstellungen/leser.py   ContextVar _STAND ─▶ Stand(Quelle, Schnappschuss, Dateien)
   lies_abschnitt(pfad, name)  Vorrang E2: Umgebung (${VAR}) › Festlegung › Datenbank › Datei › Standard
   Betriebsabschnitte/-felder immer aus der Datei · ${…} nur aus der Datei · Geheimnisse nie im Modell
   fehlende Datei = {} · mit_quelle(…, stichtag) · ueberlagert({abschnitt: daten}) · pruefmodus · parse_text
        │  (alle Lader: lade_firma, lade_buchhaltung, lade_elster, … — Signatur und Modell unverändert)
        ▼
 einstellungen/dienst.py   speichere · setze_feld · setze_periodenwert · uebernehme_aus_datei
   pruefung.py (Modelle über die Lader + Querprüfungen) · perioden.py (Periodenwerte, Sperren)
   stufen.py (K1/K2/K3, Anhang A) · Anträge · Geheimnisse · verlauf.py · export.py
        │
        ▼
 db/tabellen_einstellungen.py  einstellungen (nur anfügen, Hash-Kette je Abschnitt, Trigger SQLite + PostgreSQL)
                               einstellungsantraege (Status nur aus „offen“) · geheimnisse (AES-GCM, Tresor)
 pruefung/journal.py (7)       einstellung_geaendert · einstellung_beantragt · antrag_bestaetigt · geheimnis_ersetzt …
                               journal pruefen: Teilstände je Feld (D27)
 elster/freigabe.py (9)        offene_freigabe(…, vier_augen) — zwei Personen, eine Abgabe verbraucht beide
```

---

## Umsetzung P4a — Stand und Abweichungen von `main`

Abgezweigt am 04.11.2026 als `feat/oberflaeche-p4a-einstellungen-lesen` von `main`
117275e (10b-1, alle Gesamttest-Pakete, 10c P1 = #40 gemergt). Wo `main` vom Plan abweicht,
gilt `main`; die Stellen stehen hier und an den Schritten.

- **Kopf der Migrationen:** `alembic heads` zeigt genau `1dd2f6b7c6c8` (P1, Vorlieben an
  `auth_benutzer`) = `db.SCHEMA_STAND`. P4a kettet sich daran (Offener Punkt 8).
- **YAML-Lesestellen:** Auf `main` liest die Konfiguration fast überall über
  `konfiguration.lies_yaml` (eine Stelle, Meldung bei kaputtem YAML) bzw.
  `betrieb/gesellschaften.lies_yaml`. Direkt `yaml.safe_load` steht noch an 12 Stellen in
  10 Dateien (Plan: 30 in 25): `konfiguration.py` (`lies_yaml`, `lade_eigene_firma`),
  `elster/konfiguration.py` (`lade_oss`, `lade_mandant`), `befehle/gesellschaft.py`
  (`_wirtschaftsjahr`), `betrieb/gesellschaften.py` (`lies_yaml`) und die Daten-Dateien
  der Positivliste. Schritt 4 baut damit vor allem die Aufrufer von `lies_yaml` um; dass
  `lies_yaml` danach entfällt, prüft `test_kein_lies_yaml_mehr`.
- **Signaturen** wie im Plan: `lade_buchhaltung(pfad)`, `lade_abschluss(pfad)`
  (mittelbar `buchhaltung`, `integrationen`, `datev`), `lade_wirtschaftsjahr_beginn(pfad)
  -> date | None`, `Dienste` (Engines je URL, `pruefe_schema`, `PFLICHTSPALTEN`),
  `angemeldet`/`api_zugang` (async), `richte_kontext_ein(ctx, gesellschaft)`. P1 ist
  gemergt: `angemeldet` und `vielleicht_angemeldet` teilen den Kern `_lade` (Offener
  Punkt 7).
- **Abschnitt B (Schritte 4–6 und 17 für P4a):** Abweichungen und Ergänzungen stehen als
  „Umgesetzt“ an den Schritten 4, 5, 6 und 17.
- **Kopf-Tests (G-M1, Offener Punkt 8):** P1 hat die Regel schon eingeführt
  (`tests/test_migration_regeln.py`: kein relatives Downgrade, kein `get_current_head()`,
  keine Aussage über „(head)“ außer der Zählung). `git grep` auf dem Abzweigpunkt findet
  keinen kopfabhängigen Test mehr; die P1-Tests (`test_migration_web.py`,
  `test_db_upgrade.py`, `test_api_schema.py`) führen `VORLIEBEN` fest und lesen `VOR` aus
  dem `ScriptDirectory`. Umzustellen war nichts; nachgeprüft mit P4a als Kopf (Schritt 1).

---

## Umsetzung P4b — Stand und Abweichungen von `main`

Abgezweigt am 04.11.2026 als `feat/oberflaeche-p4b-einstellungen-schreiben` von `main`
0afcdc3 (P4a = #41 auf 10c P1 = #40). Wo `main` vom Plan abweicht, gilt `main`; die Stellen
stehen hier und an den Schritten. Die Arbeit läuft in drei Abschnitten nacheinander.

- **Entscheidungen des Nutzers (04.11.2026):** D6 „Nur Datei + Änderung“ (der Vorschlag;
  Standards nicht eingefroren, Ausgleich über `einstellung_standards`, Offener Punkt 5);
  D26 bestätigt (Ziel-Host-Felder K2).
- **Kopf der Migrationen** ~~unverändert `83dfa5750c7f` = `SCHEMA_STAND`; P4b bringt keine
  Migration (wie geplant).~~ **Abweichung (Abschnitt B):** P4b bringt die Migration
  `7741b6c9930b` an `83dfa5750c7f` (nur Trigger für `einstellungsantraege`, siehe unten);
  `SCHEMA_STAND` = `7741b6c9930b`.
- **Signaturen auf `main`** wie in P4a beschrieben; für den Schreibweg zusätzlich gelesen:
  `repo_einstellungen.fuege_version_an` (Schreibsperre, Hash), `journal.schreibe`
  (ohne Zeitparameter), `leser.Stand.binde(…, sofort=False)` im Web,
  `BETRIEBSFELD_NAMEN` (P4a, sicher-2), `repo_elster.lade_freigaben`/`lade_uebermittlungen`,
  `tabellen_abschluss.AbschlussRow`, `pruefung.perioden.schliesse`.
- **Abschnitt A (Schritte 7 und 8, Offener Punkt 9):** Schreiben mit Versionen, Journal,
  Gleichzeitigkeit und Validierung, Standards festhalten (D6), Teilstände im Journal (D27),
  Sperren, Größengrenze, Betriebsfelder unter Alias und Feldname, Geheimnisse im Klartext und
  eigene `${…}`, Konsistenz im Web (späterer Schnappschuss, D4). Abweichungen als
  „Umgesetzt“ an den Schritten 7 und 8. Neues Modul `einstellungen/fehler.py`.
  Offen für die Abschnitte B und C: Schritte 9 (Stufen, Anträge; dann `bestaetigung` und
  `berechtigte` an `speichere`, Spec-Ergänzung Anhang A zu D26), 10, 12 (samt
  `test_sperre_gilt_in_der_cli`), 13, 16 und der P4b-Teil von Schritt 17.
- **Abschnitt B (Schritte 9 und 10, Trigger für `einstellungsantraege`):** Stufen und Anträge
  (`stufen.py`, `Bestaetigung`, Pflichtparameter `bestaetigung`/`berechtigte` an `speichere`,
  `bestaetige_antrag`, `lehne_antrag_ab`, `recht_zum_ablehnen`, `verfalle_antraege`,
  `auth.dienst.berechtigte`), Spec-Ergänzung Anhang A zu D26, Geheimnisse (`setze_geheimnis`,
  `entferne_geheimnis`, `leser.geheimnis`, vier Verbrauchsstellen). Abweichungen als
  „Umgesetzt“ an den Schritten 9 und 10.
  - **Trigger für `einstellungsantraege`** (Nacharbeit aus der Prüfung von P4a; bisher Grenzen
    db-1 „keine Trigger, nur ORM und `GESCHUETZT`“). *Entscheidung: ja.* Grund: `inhalt_hash`
    (N14) deckt nur `aenderungen`. Roh änderbar blieben `antragsteller` (die Prüfung „zweite
    Person“ vergleicht genau damit — wer die Spalte umschreibt, bestätigt seinen eigenen
    Antrag), `recht`, `kontrolle`, `gueltig_bis`; ein abgelehnter Antrag ließe sich roh wieder
    öffnen und bestätigen, ein Antrag löschen, obwohl er Organisationsunterlage ist
    (Schritt 16). Das widerspricht D10 („nur anfügen auch gegen rohes SQL“) für den Teil, der
    das Vier-Augen-Prinzip trägt. **Reichweite (berichtigt nach der gegnerischen Prüfung P4b,
    sicher-3):** Die Trigger verhindern das **Umschreiben** bestehender Anträge (feste Spalten,
    Status aus „offen“ nur einmal, Löschen, Wiederöffnen, Ersetzen); das Einfügen bleibt
    erlaubt. Ein roh eingefügter, in sich stimmiger Antrag mit beliebigem Antragsteller wird
    bestätigt — wer so schreiben kann, kann aber ebenso gleich eine Version samt Journaleintrag
    anfügen (beide Ketten sind SHA-256 ohne Geheimnis). Gegen ihn schützen weder Trigger noch
    Kette, nur der Zugriffsschutz auf die Datenbank. Einen Journal-Bezug als Bedingung der
    Bestätigung gibt es deshalb bewusst nicht; `einstellungen pruefen` meldet einen Antrag ohne
    Journaleintrag „beantragt“ aber als Fehler, auch nach der Bestätigung (d25589d). Seit der
    Behebung (2e609a0) folgt das Recht zum Bestätigen und Ablehnen aus der Kontrolle
    (`stufen.KONTROLLEN`, `dienst.recht_zum_bestaetigen`, `recht_zum_ablehnen`), nicht aus der
    Spalte `recht` (sie muss dazu passen, sonst `AntragError`), und `_speichere` bewertet die
    Stufe beim Bestätigen neu: genau diese Kontrolle, genau die Felder des Antrags.
    `schutz.nur_entscheiden_sql`:
    SQLite `BEFORE UPDATE` mit
    Bedingung (alter Status `offen`, neuer einer der anderen, feste Spalten unverändert),
    `BEFORE DELETE`, `BEFORE INSERT` gegen `REPLACE` über `id`; PostgreSQL Funktion
    `accounti_einstellungsantrag()` für UPDATE/DELETE je Zeile und TRUNCATE (Upsert und MERGE
    laufen darüber). Einfügen bleibt erlaubt (anlegen, Sicherung einspielen). Die festen
    Spalten (`ANTRAG_FEST`) hält ein Strukturtest gleich „alle außer den
    Entscheidungsfeldern“. Eigene Migration `7741b6c9930b` an `83dfa5750c7f`; das Downgrade
    entfernt nur Trigger und Funktion und geht deshalb auch mit Anträgen. Tests:
    `test_einstellungen_tabellen.py::test_antrag_gegen_rohes_sql_sqlite`, `::test_trigger_*`
    (PostgreSQL), `test_migration_einstellungsantraege.py` (feste `REV`/`VOR`).
  - **`db upgrade` und ein Schritt nur mit Triggern:** Ohne Tabellen und Spalten hatte der
    Schritt keine Merkmale, `Schritt.passt` war immer wahr — eine Datenbank ohne Vermerk auf
    `83dfa5750c7f` wäre als `7741b6c9930b` abgeleitet worden, ohne die Trigger je zu bekommen.
    `upgrade._merkmale` nimmt deshalb „Tabelle hat Trigger“ als Merkmal auf (wie Indizes nicht
    Struktur; je Tabelle, nicht je Name, weil SQLite und PostgreSQL die Trigger verschieden
    benennen). Test `::test_db_upgrade_ohne_vermerk_auf_vor_holt_die_trigger_nach`.
- **Abschnitt C (Schritte 12, 13, 16 und der P4b-Teil von 17):** CLI `accounti einstellungen`
  (`befehle/einstellungen.py`: `zeigen`, `setzen`, `verlauf`, `pruefen`, `uebernehmen`,
  `geheimnis setzen|entfernen|liste`, `antraege [bestaetigen|ablehnen]`), `einstellungen/
  verlauf.py`, in `pruefung.py` `Herkunft`/`herkunft`/`abweichend`/`abweichungen`,
  `wert_aus_text`, `Befund`/`pruefe_alles`, `standards_geaendert`; in `dienst.py` `wirksam` und
  `geheimnisstand`; `leser.aktuelles_kuerzel`; Startmeldung von `serve`
  (`api/server.einstellungsstand`); Aufbewahrung als Organisationsunterlage; Rundlauf der
  Sicherung; Protokoll- und Gleichlauftest; Doku-Bausteine; Handprobe als Skript (nicht
  ausgeführt). Abweichungen als „Umgesetzt“ an den Schritten 12, 13, 16 und im Stand von
  Schritt 17. Übernommen aus B: Commit bei `AntragVerfallenError`, `BestaetigungNoetig` als
  Meldung, `Bestaetigung.rechte` aus `auth.dienst.rechte_in`, `test_sperre_gilt_in_der_cli`,
  Geheimnisse nur über stdin, `pruefen` warnt „Geheimnis lässt sich nicht entschlüsseln“; der
  PostgreSQL-Test für `geheimnisse` ist der Rundlauf der Sicherung unter PostgreSQL.
  **Vorgefunden und behoben:** zehn Tests scheiterten auch auf `main` seit dem 02.12.2026
  (`test_cli_sicherung.py::test_fremde_gesellschaft_bekommt_den_merker_des_ziels`,
  `test_api_bestand_design.py::test_ergebnis_einer_freigabe_mit_h1_und_hinweis`,
  `test_api_fehlerseiten.py::test_ueberschrift_passt_zum_fehler`,
  `test_api_gesellschaften.py::test_eigene_konfiguration_je_gesellschaft`,
  `test_api_web_nachpruefung.py::test_zahlungslauf_doppelklick_409_ohne_fehlversuch` und
  fünf in `test_api_rechte_matrix.py`: `test_akzeptanz_3_betrachter_nichts_buchhalter_kein_zahlungslauf`,
  `test_vier_augen_im_browser`, `test_freigabe_gilt_nur_fuer_den_angezeigten_inhalt`,
  `test_ersteller_darf_freigeben_im_browser_mit_der_serverkonfiguration`,
  `test_freigabe_im_browser_steht_geprueft_im_journal`) —
  `tests/gesellschaft_hilfe.zahlungslauf` legte den Lauf mit festem `--stichtag 2026-12-01` an,
  der Ausführungstag lag inzwischen in der Vergangenheit (Zeitbombe im Test, nicht im Code).
  Der Stichtag ist jetzt `max(01.12.2026, heute)`.
- **Nachbau nach der Vollständigkeitsprüfung** (Branch gegen diesen Plan, fünf Lücken):
  - (1) **D7, Platzhalterfeld der Datei** — `::test_platzhalter_feld_abgewiesen` fehlte samt
    Verhalten; ein einfacher Wert an einem `${VAR}`-Blatt der Datei ergab still eine Version
    ohne Wirkung. Behoben mit `dienst._pruefe_platzhalterfelder` (Schritt 7, „Nachgeholt …“).
  - (2) **Handprobe Docker** — am 17.12.2026 ausgeführt und **bestanden** (Schritt 17), auf
    dem Stand 9348d5c vor den Behebungen der gegnerischen Prüfung; davor schon die Ersatzprobe
    ohne Image mit PostgreSQL, als `nobody`, mit nur lesbarer Konfiguration bestanden.
  - (3) **Gegnerische Prüfung P4b** — am 17.12.2026 gemacht (30 Befunde, keiner offen ohne
    Umgang), Abschnitt „Gegnerische Prüfung P4b“ unter „Prüfbefunde und Umgang“; die
    Behebungen stehen unten unter „Behebungen nach der gegnerischen Prüfung“ und an den
    Schritten.
  - (4) **Prüfläufe** — Ergebnisse von P4b an Schritt 17 eingetragen, Unterpunkt P4b abgehakt.
  - (5) **Handprobe-Skript** — `trap` zum Aufräumen, jede Prüfung fatal; dabei der Abbruch mit
    Exit 141 (SIGPIPE beim Passwort) gefunden und behoben (Schritt 17).
- **Behebungen nach der gegnerischen Prüfung P4b** (17.12.2026, Befunde im Abschnitt
  „Gegnerische Prüfung P4b“; jede Behebung testgetrieben, reine Testlücken mit
  Mutationsnachweis). Abweichungen und Ergänzungen gegenüber den Schritten:
  - **Feldnamen statt Datei-Schlüssel** (sicher-2, 7b6f618, d68df0d): Modelle mit
    `populate_by_name` nehmen auch `oss_roh`, `gewinnermittlung_roh`,
    `voranmeldungszeitraum_roh`, `dauerfrist_roh` an. `setzen` weist einen Feldnamen ab
    („Feldname des Modells — in Datei und Einstellungen heißt es …“); aus einer Datei oder
    einer alten Version gilt der Datei-Schlüssel (Hinweis „…: Feldname — als … übernommen“
    bzw. „… — es gilt …, nicht übernommen“). Alle Leser des Rohwerts gehen über
    `perioden.rohwert` (Alias, sonst Feldname), auch Sperren und Stufen.
  - **Stufen roh kanonisch** (sicher-4, 330d4ea): Der Rohvergleich in `stufen` setzt den
    Feldnamen unter den Datei-Schlüssel; ist eine Seite typisiert und die andere roh
    (gültig ↔ ungültig), ist die Änderung K2 (`dienst._Vergleich.gemischt`, fail-closed).
  - **Connector-Pfade** (sicher-5, 6c3ec40): `liste.pfad`/`datei.pfad` nur relativ zu
    `basis_url` — beim Speichern (`querpruefungen._connector_regeln`), in `pruefen` und zur
    Laufzeit (`KanalError`). Die Felder bleiben K1; die Host-Bindung ersetzt K2 (D26).
  - **Steuerzeichen im Freitext** (sicher-1, c152ebb, da864ee): Der Dienst weist im Grund
    (auch Entscheidungsgrund, Entfernen eines Geheimnisses) C0 außer Zeilenumbruch und
    Tabulator, DEL, C1 und Bidi-Steuerzeichen ab; ein roh gespeicherter Grund mit
    Steuerzeichen wird nicht bestätigt. Die CLI maskiert jeden Freitext aus der Datenbank
    (`anzeige.maskiere`, `--json` mit `\uXXXX`); in der Anzeige eines Antrags steht der Grund
    vor der Änderung.
  - **Recht aus der Kontrolle** (sicher-3, 2e609a0): siehe Abschnitt B, Trigger.
  - **Meldepflichtig nur bei echter Änderung** (verhalten-1, fach-3, tests-4, 91fb4ef):
    `_meldepflichtig` vergleicht je Feld aus `MELDEPFLICHTIG` den geltenden Wert vorher und
    nachher (fehlend = Standard; erste Version gegen Datei bzw. Standard), nicht mehr das
    erweiterte `nachher` von D27. Text der CLI „Meldepflichtige Änderung: …“; die
    Benachrichtigung kommt mit P5 (A60).
  - **Sperren fail-closed** (fach-1, de92a76, b5fd307) und **Freigaben sperren das Quartal**
    (fach-4, b997563): siehe Schritt 8.
  - **Kontenrahmen-Umzug auf der Datei-Seite** (verhalten-3, 7089c34):
    `pruefung.mit_umzug_der_datei` für Abweichung und Übernehmen; `mandant.kontenrahmen` gleich
    Basis, Datei oder wirksamem Wert entfällt mit Hinweis statt Fehler.
  - **Eingerichtete Bankkonten in `pruefen`** (verhalten-4, b1a6c96): `_befunde_gueltigkeit`
    ruft `querpruefungen` mit Sitzung; nach einem Bankwechsel ein Hinweis, wenn
    `zahlung.auftraggeber.iban` dadurch kein eigenes Konto mehr ist.
  - **Webhook ohne Adresse** (fach-8, 415e89a): siehe Schritt 10.
  - **`serve` mit unlesbarer Gesellschaft** (verhalten-2, aee9177): siehe Schritt 13.
  - **Fehlende Datei, unvollständige Version** (verhalten-5, 45c827d): neues Feld
    `Ergebnis.unvollstaendig` (auch `--json`); `setzen` nennt eine fehlende Datei, wenn dadurch
    eine erste Version entsteht, und jede unvollständige Version mit ihren Feldern.
    **Abweichung:** `uebernehmen --aus-datei` ohne Datei ist ein Fehler (Exit 1, „… nicht
    gefunden — nichts zu übernehmen“) statt eines Hinweises — es kann nie etwas tun.
  - **Einzelwert für ein Periodenfeld** (fach-7, 46679de): Hinweis „…: gilt für alle
    Zeiträume; für einen Wechsel ab einem Zeitraum --ab angeben“. Die Semantik von E3 bleibt;
    die Grenze (extern abgegebene Zeiträume kennt die Sperre nicht) steht in Grenzen,
    `docs/betrieb.md` und Handbuch.
  - **K2 ergänzt** (fach-2, fach-5, 8b26af6): `elster.finanzamt`,
    `integrationen.ermaessigte_artikel`, `integrationen.eu_fernverkaeufe_sonstige` —
    Spec-Ergänzung von Anhang A (17.12.2026), wie D26. Im Commit fehlt die Leerzeile nach dem
    Betreff (ohne Folgen beim Squash-Merge).
  - **Nur Tests:** tests-3 (d282135), tests-5/tests-7 (17e0e19), tests-6 (4df4dc6; die
    Grenze von 64 KB zählt Zeichen, nicht Bytes — vermerkt, nicht geändert), tests-8
    (224ef0e), tests-9 (6030413), tests-10 (ad7c821), tests-11 (821491d; PostgreSQL:
    Anträge entscheiden, Rundlauf der Sicherung mit entschiedenen Anträgen). **Offen:** der
    PostgreSQL-Zweig von `upgrade._mit_trigger` („db upgrade ohne Vermerk holt die Trigger
    nach“) hat weiter keinen eigenen Test.
  - **Doku** (tests-1, tests-2, tests-12, Doku-Teile von fach-4, fach-7, sicher-3): Handbuch
    auf dem Stand nach P4b, `docs/betrieb.md` (Synopsis, Sperren je Feld, Grenzen, neue
    Meldungen), dieser Plan, Spec Anhang A, CHANGELOG. Beim Abgleich der Beispielausgaben
    gefunden und behoben (acf76d7): Die Antragszeile lautete seit 2e609a0 „bestätigt von eine
    zweite Person …“, jetzt „bestätigt durch eine zweite Person mit Recht …“ (Test zuerst rot).

## Umsetzung P4c — Stand und Abweichungen von `main`

Abgezweigt als `feat/oberflaeche-p4c-vier-augen-export-stichtag` von `main` c5280d1 (P4b =
#44). Wo `main` vom Plan abweicht, gilt `main`; die Stellen stehen hier und an den Schritten.

- **Schritt 11 — Vier-Augen für Steuermeldungen** (132bf52, b73e58d, 3f4282d; Einzelheiten
  unter Schritt 11 „Umgesetzt (P4c)“):
  - `main` hatte die Regeln aus Schritt 9 schon (K2/K3, Lockerungen, „Kein Aussperren“ mit dem
    Text aus A125 in `dienst._pruefe_aussperren`); es fehlte nur das Feld. Mit ihm ist
    `stufen.NOCH_OHNE_FELD` leer, der Schalter meldepflichtig (A60) und im Golden-Test ein
    neues Feld mit Standard.
  - **Abweichungen von der Schnittstelle:** `vier_augen` ohne Standard (Pflicht-Schlüsselwort)
    in allen Freigabe- und Abgabefunktionen; `stand_der_freigaben(…, *, vier_augen)`;
    zusätzlich `unverbrauchte`, `person_fuer_freigabe` (in `elster.freigabe`) und
    `dauerfrist_stand`.
  - **Ergänzung:** Mit Schalter zählen nur Freigaben mit Vermerk in `hinweise` (keine
    Migration) — eine ältere Freigabe mit frei gewähltem `--von` ist keine Person.
  - **Auslegung D13/A125:** Mit Benutzern zählt der per Einmalcode bestätigte Benutzer, nicht
    der Anmeldename des Rechners (anders als `zahlung.vier_augen`); ein abweichendes `--von`
    ist nur ohne Benutzer ein Fehler.
  - **Verbrauch (D19, N15)** gilt mit und ohne Schalter; CHANGELOG „Geändert“ kommt mit den
    Doku-Bausteinen von P4c.
  - **Erledigt mit Schritt 15 bzw. 17:** die Zeile „Steuermeldungen: Vier-Augen-Prinzip
    ja/nein“ in der Verfahrensdokumentation mit `::test_verfahrensdoku_nennt_den_schalter`
    (a2139d6); die Doku-Bausteine (3e93fff, Handbuch 958dbca).
  - **Offen:** der Hinweis „schon freigegeben (von X), noch nicht abgegeben“ in
    `pruefung/perioden.py` und die Anzeige „1 von 2 Freigaben“ (A13, A120, A126) zeigen die
    zweite Person noch nicht (P2/P5, Daten über `stand_der_freigaben`). **Erledigt nach der
    gegnerischen Prüfung P4c:** `ustva dauerfrist --freigeben` hat eine Fachprobe vor dem
    Einmalcode (verhalten-5, 7e7bc60); `elster protokoll` zeigt „frei: …“ maskiert (Bau-Punkt,
    28e3724).
- **Schritt 13 — Vier-Augen-Empfehlung** in `einstellungen pruefen` (a54776e): wie geplant,
  `pruefe_alles` bekommt die Zählung der Berechtigten. Seit der Nachprüfung der Nachbesserung
  liest sie den wirksamen Schalter (c59931a), und ein Hinweis meldet `elster.vier_augen` nur
  aus der Konfiguration (b2c1ba3).
- **Schritt 14 — Export und Rundlauf** (abe84aa, 6b1fbf1, f3a52c5, bcf83ee, a91a61e;
  Einzelheiten unter Schritt 14 „Umgesetzt (P4c)“):
  - `gesellschaften` ist auf `main` `systemdatenbank` + `eintraege` (Zuordnung), keine Liste;
    beide Adressen gehen durch `ohne_passwort`.
  - **Ergänzungen (fail-closed):** ~~`ohne_passwort` schwärzt bis zum letzten „@“ und
    `password=` der Abfrage~~ **berichtigt nach der gegnerischen Prüfung P4c** (verhalten-2,
    sicher-3, 5c1bf42): `ohne_passwort` schwärzt nur das Passwort der Zugangsdaten und
    Passwort-Parameter der Abfrage einer Adresse, in Freitext nur `schema://benutzer:passwort@`
    (gilt überall, wo es angezeigt wird); der Export macht auch Werte unter Schlüsseln, die
    nach Geheimnis klingen, und Token-Parameter jeder Adresse zu Platzhaltern bzw. `***`;
    Klartext in einem Geheimfeld der Datei wird Platzhalter (seit sicher-2, 4a21ac6, auch
    Klartext neben einem `${VAR}`); `elster.pin` und `einrichtung` stehen nur als Kommentar da.
  - `--ziel` schreibt `0600` (neu mit `O_EXCL`, ersetzt atomar); Meldungen auf stderr.
  - G-N5: Downgrade-Meldung nennt `accounti einstellungen export --ziel DATEI`.
  - Doku-Bausteine zu `export` mit Schritt 17 (3e93fff, 958dbca).
- **Schritt 15 — Verfahrensdokumentation zum Stichtag** (a2139d6; Einzelheiten unter Schritt
  15 „Umgesetzt (P4c)“):
  - Die Quelle ist immer die Bindung der Sitzung (nicht „`db_url` oder Bindung“; seit der
    gegnerischen Prüfung P4c, 6e94ecd, auch das Datenbanksystem); der Stichtag gilt über
    `leser.zum_stichtag` mit den Grenzen des umgebenden Stands (D5).
  - Ein Stichtag in der Zukunft wird abgewiesen (CLI Exit 1); vor jeder Buchung ist er erlaubt.
  - Der Ausgangsstand der Standards steht als eine Zeile, spätere Standardänderungen als
    Tabellenzeilen „Standard (Programmstand)“; Werte im Anhang geschwärzt
    (`export.geschwaerzt`, `klingt_geheim`, `ohne_zugang` — neu und öffentlich in `export.py`).
  - Fassung mit Stichtag im Journal, Spalte „Stichtag“ in der Änderungshistorie; Namen in
    Rollen-, Freigeber-, Perioden- und Regeltabellen maskiert (Ergänzung; nach der
    gegnerischen Prüfung P4c auch Feldnamen im Anhang und die Kopfdaten in Abschnitt 1).
- **Schritt 17 — Doku und Probe** (3e93fff, 958dbca, 58fc0c5): Doku-Bausteine P4c und
  Benutzerhandbuch; Probe ohne Docker auf einer Scratch-Datenbank; dabei `antraege
  bestaetigen` berichtigt (meldete den bestätigten Antrag als „angelegt“). Einzelheiten unter
  Schritt 17 „Stand P4c“.
- **Schritt 17 — Protokoll** (2bf0fee): `test_vier_augen_steuer_ohne_werte_im_protokoll`;
  `export` (6b1fbf1) im `test_einstellungen_ohne_werte_im_protokoll` (stdout, `--ziel`,
  abgewiesenes Ziel).
- **Nachbau nach der Vollständigkeitsprüfung** (Branch gegen diesen Plan, eine Lücke):
  - (1) **Meldepflichtig in der Doku** (Schritt 11/17) — `docs/betrieb.md`, Glossar und die
    Grenzen in Kapitel 2 zählten die meldepflichtigen Felder ohne `elster.vier_augen` auf.
    Behoben mit Test (701ee62):
    `test_einstellungen_inventar.py::test_doku_nennt_jedes_meldepflichtige_feld` war gegen
    den Stand adf0ff4 an genau diesen drei Stellen rot (die Grenzen auch ohne IBAN des
    Finanzamts und Auftraggeber); Mutationsprobe 5 von 5 rot. Zusätzlich (18808a4) Kapitel 8
    im Abschnitt `elster` und der CHANGELOG-Eintrag zum Vier-Augen-Prinzip.
- **Behebungen nach der gegnerischen Prüfung P4c** (21.12.2026, Befunde im Abschnitt
  „Gegnerische Prüfung P4c“; Basis ab15fff, vier Gruppen: Vier-Augen, Schwärzung/Export/
  `pruefen`, Verfahrensdokumentation, Doku; jede Behebung testgetrieben, reine Testlücken mit
  Mutationsnachweis). Abweichungen und Ergänzungen gegenüber den Schritten:
  - **`elster.vier_augen` nur verschärfbar** (sicher-1 = verhalten-1 = fach-1, erste Linie
    4f94fb6, Folge cfc6110): neu `leser.datenbank_version(name)` (Daten der jüngsten Version
    im Schnappschuss, auch wenn die Datei den Abschnitt festlegt; `None` ohne Stand bzw.
    Version) und in `elster/freigabe.py` `Schalter(an, hinweis)` mit
    `wirksamer_schalter(geladen)`: an, wenn der geladene Stand ODER die Datenbank-Version ihn
    einschaltet (was in der Version kein klares Aus ist, gilt als an; ist sie nicht lesbar,
    an mit `SCHALTER_NICHT_LESBAR`, ohne Fehlertext). Genutzt in `ustva freigeben`
    (`lies_vier_augen`), `uebermitteln`, `dauerfrist` (nur mit `--freigeben` bzw.
    `--uebermitteln`; `befehle/ustva.vier_augen_wirksam` druckt den Hinweis
    `SCHALTER_AUS_DATENBANK` bzw. `SCHALTER_NICHT_LESBAR` gelb), in der Browser-Freigabe
    (kommt er nur aus der Datenbank-Version, eigener Text „… das Vier-Augen-Prinzip
    (Datenbank-Version, die Konfiguration kann es nur einschalten) verlangt eine zweite
    Person.“, mit `i18n/en.yaml`) und in der Zeile der Verfahrensdokumentation.
    **Abweichung vom Vorschlag „`_pruefe_registry` in der Abgabe“:** Die Gegenprüfung zeigte
    die Umgehung auch ohne Registry, nur mit `--db` und eigener `--config`; geschützt ist der
    Schalter deshalb durch Datenbank-ODER-Datei (wie `auth.cli.streng`), nicht durch die
    Registry. Im Commit 4f94fb6 fehlt die Leerzeile nach dem Betreff (ohne Folgen beim
    Squash-Merge).
  - **Erste Freigabe unter dem Schalter trägt nie allein** (zweite Linie, ae9b88b):
    `offene_freigabe` prüft auch ohne Schalter — hat die jüngste unverbrauchte Freigabe
    derselben Werte den Vermerk `vier_augen:`, zählt sie wie mit Schalter, sonst
    `FreigabeError` „… erst eine Freigabe unter dem Vier-Augen-Prinzip — eine zweite Person
    muss freigeben, oder nach dem Abschalten von elster.vier_augen neu freigeben“ (`NUR_ERSTE`,
    ohne Namen). Zwei Personen unter dem Schalter tragen auch ausgeschaltet („A und B“); eine
    neue Freigabe nach dem Abschalten (ohne Vermerk, dann die jüngste) trägt. D19 unverändert.
  - **Tests:** neu `tests/test_elster_vier_augen_schalter.py` (Registry mit chef und vize,
    Datenbank-Version per `einstellungen setzen`, eigene `--config` mit `quelle: datei` bzw.
    `festgelegt: [elster]` und `vier_augen: false` → Abgabe und Dauerfristantrag verweigert,
    nichts gesendet, keine Zahllast; ohne Registry, mit und ohne Benutzer; Gegenprobe: die
    Datei schaltet ein, auch wenn die Version aus sagt; Browser; Verfahrensdokumentation;
    Einheitstests des Schalters), in `test_elster_vier_augen.py`
    `::test_erste_freigabe_unter_dem_schalter_traegt_nie_allein`,
    `::test_zwei_personen_unter_dem_schalter_tragen_auch_ausgeschaltet`,
    `::test_dauerfrist_erste_freigabe_traegt_nie_allein`. Mutation je Linie rot
    (`wirksamer_schalter` gibt nur den geladenen Wert: 12 Tests; `uebermitteln` bzw.
    `dauerfrist` ohne den Schalter: 4 bzw. 2; zweite Linie entfernt: 3) — die zweite Linie
    verdeckt die erste nicht.
  - **`dauerfrist --freigeben` mit Fachprobe vor dem Code** (verhalten-5, 7e7bc60):
    `befehlsrecht_oder_ende(…, vorab=probe)` rechnet `berechne_svz` und
    `gib_dauerfrist_frei` für den Kandidaten in einer eigenen, zurückgerollten Sitzung;
    `--summe-vorjahr`/`--svz-vorjahr` werden dafür vor der Rechteprüfung gelesen
    (`::test_dauerfrist_zweite_freigabe_kostet_den_code_nicht`).
  - **`elster protokoll`** (Bau-Punkt, 28e3724): „frei: …“ über `maskiere`
    (`::test_protokoll_namen_maskiert`).
  - **Schwärzung nur des Passworts** (verhalten-2, sicher-3, 5c1bf42):
    `kontext.ohne_passwort(adresse, *, platzhalter, abfrage)` — ist der ganze Wert eine
    Adresse (Schema am Anfang, ~~kein Leerraum~~ seit der Gegenprüfung der Behebung, code-n1:
    Leerraum höchstens an den Enden oder in Benutzer und Passwort, außer der Wert liest sich
    wie ein Satz — `kontext._ganze_adresse`), nur das Passwort der Zugangsdaten und
    Abfrageparameter, deren Schlüssel %-dekodiert und ohne Groß-/Kleinschreibung in
    `PASSWORT_ABFRAGE` (`password`, `passwort`, `passwd`, `pwd`, `sslpassword`) bzw.
    `abfrage` steht; in Freitext nur `schema://benutzer:passwort@`. Die Zugangsdaten enden in
    derselben Lesart wie `rechner_der_adresse` (neu `protokoll.ende_der_zugangsdaten`).
    **Abweichung vom Vorschlag `netloc.rpartition('@')`** (fail-closed): Ein Passwort mit
    unkodiertem `#`, `?` oder `/` bliebe mit `urlsplit` ganz stehen; bei zwei Lesarten gilt
    die längere. `export._GEHEIME_ABFRAGE` ist eine Menge von Schlüsseln; der Hinweis
    „Passwort als *** geschwärzt“ kommt nur, wenn sich der Wert ändert.
  - **Export: nur reine Platzhalter, mehr Geheimnamen** (sicher-2, 4a21ac6): siehe Schritt 14.
  - **Grenzen der Datei im Export-Kopf** (fach-2, 7468937): siehe Schritt 14.
  - **`pruefen` ohne lesbare Systemdatenbank** (verhalten-3, 628a194): siehe Schritt 13.
  - **`verlauf` und `antraege` geschwärzt** (Bau-Punkt, b547bb4): neu
    `export.geschwaerzt_im_feld(feld, wert)` (eine Heuristik für Anhang und CLI); `verlauf`
    (Text und `--json`) und die Zeilen „abschnitt.feld: alt → neu“ von `antraege` schwärzen
    damit. **Dabei gefunden:** `antraege --json` gab die rohen Daten der Änderungen aus —
    ebenso behoben (`_antrag_geschwaerzt`).
  - **U+2028/U+2029 sind Steuerzeichen** (sicher-4, 0b91ebc): in `anzeige._STEUERND`; damit
    weist der Dienst sie im Grund ab, und `maskiere`, `json_ohne_steuerzeichen` und
    `steuerzeichen()` machen sie sichtbar. **PDF** (074e5f2): siehe Schritt 15.
  - **Verfahrensdokumentation** (verhalten-4 49d4be5, tests-3 dfac97b, fach-3 f191527,
    Bau-Punkt 6e94ecd): siehe Schritt 15.
  - **Nur Tests:** tests-1 (fe54e8b, `::test_gleichzeitige_freigaben_werden_beide_verbraucht`,
    mit und ohne Schalter; Mutation `<=` → `<` rot), tests-2 (da66b84,
    `test_pruefung_verfahrensdoku.py::test_maskiert_freitext_an_allen_stellen`; 11 von 11
    Mutanten je Stelle rot).
  - **Nach der Gegenprüfung der Behebung** (e7597cb, f5562fa, 4dfecb4, 4956e75, c35ebd4,
    fa09e75, 78638fa; Plan 53881ed): Die Stufen der Lockerungen unter `elster.vier_augen` nehmen den Schalter wie
    Freigabe und Abgabe (`stufen.NUR_EINSCHALTBAR`, `dienst._in_der_version_an`; code-n2);
    `ohne_passwort` schwärzt wieder Adressen mit Leerraum in Benutzer oder Passwort
    (`kontext._ganze_adresse`; code-n1), Texte, die mit einer Adresse beginnen, bleiben
    (code-n3); Doku zu Schalter nur in der Datei, Port vor „@“ ohne Pfad und `uebernehmen` bei
    festgelegtem Abschnitt eingeschränkt (tests-doku-n1/n2/n3). Einzelheiten unter
    „Gegnerische Prüfung P4c“, „Gegenprüfung der Behebung“.
  - **Nach der Nachprüfung der Nachbesserung (Runde 3)** — Code (af0e6c4, c0d00f7, e3ba779,
    c59931a, b2c1ba3, 9df3412) und Doku (f8a640a, 759bba7, 2d480ee, c7c7b2f, 97fb287,
    078fc87, dazu dieser Plan): Lockerungen unter `elster.vier_augen` auch gegen die
    Datenbank-Version bzw. den Standard (`stufen.gegen_basis`, `dienst._basis`; code-m1);
    `ohne_passwort` schwärzt wieder, was `main` schwärzte, bis auf benannte Grenzen
    (code-m2); die Verfahrensdokumentation maskiert jeden Freitext (code-m3, Einordnung d);
    die Empfehlung in `pruefen` liest den wirksamen Schalter, ein Hinweis meldet den Schalter
    nur aus der Konfiguration (Einordnung a, b); ein Test der Verfahrensdokumentation unter
    PostgreSQL; Doku zu Export-Kopf, Port vor „@“ im ersten Pfadabschnitt, „ohne Registry oder
    ohne eingerichtete Benutzer“, `--grund` in Vorlage und CHANGELOG (tests-doku-m1 bis -m4)
    und ein Nachtrag zu Spec R11/R13. Einzelheiten unter „Nachprüfung der Nachbesserung
    (Runde 3)“.
  - **Nach der Gegenprüfung der Nachbesserung (Runde 3)** — Code (585e82f, fe4190d, 02c29bd,
    47f4b76), Tests (979e0d5, 5d8bf8f) und Doku (da6c22d, dazu dieser Plan und
    `docs/architektur.md`): `_ganze_adresse` liest einen Text mit Uhrzeit oder Nummer vor dem
    ersten Doppelpunkt und „Wort: “ danach wieder als Satz (r3-n1), die Regel „weitere
    Adresse“ nur noch, wenn deren Schema am Trenner endet (r3-n2), Leerraum nur am Ende des
    Benutzers zählt nicht als Leerraum im Benutzer (code-m2, Rest); der Hinweis in `pruefen`
    nennt den Weg je Art der Festlegung (r3-n3); Tests für den Basis-Vergleich mit dem neuen
    Stand (r3-n4) und für den Zweig „SQLite-Trigger“ ohne PostgreSQL (pg-test). Einzelheiten
    unter „Nachprüfung der Nachbesserung (Runde 3)“, Absatz „Gegenprüfung der Nachbesserung“.
  - **Doku** (mit den Behebungen 58546d8, 7468937, 628a194, b547bb4, f191527; dazu die
    Doku-Gruppe): `docs/betrieb.md`, Handbuch Kapitel 2, 8, 9, 11, 12 und Glossar, README,
    CHANGELOG, `docs/architektur.md`, dieser Plan (Sicherheit, Grenzen, Schritte 11, 13–15, 17,
    „Gegnerische Prüfung P4c“); nach der Runde 3 auch die Vorlage und Spec R11/R13.

---

## Kontext und Abgrenzung

### Stand der Grundlage (gelesen am 26.10.2026)

- **`main` 87c6c8d** (#32 = Paket A auf 18faeaa). Die Konfiguration wird auf `main` an **30
  Stellen in 25 Dateien** mit `yaml.safe_load` gelesen, 10b-1 verschiebt eine Stelle aus `cli.py`
  nach `klassifikation/lernen.py` und bringt `i18n/__init__.py` mit (31 in 26). Jeder Lader liest
  die Datei bei jedem Aufruf neu. Fehlertexte nennen den Abschnittspfad.
- **Paket A (#32, auf `main`)** ändert `konfiguration.py`:
  - `_fehlertext(fehler, abschnitt, herkunft)` nennt jetzt den richtigen Abschnitt.
  - `KONTENRAHMEN = ("SKR03", "SKR04")` mit einem Validator in `Buchhaltung` (Tippfehler sind
    Fehler).
  - `lade_buchhaltung` übernimmt `mandant.kontenrahmen`, wenn `buchhaltung.kontenrahmen` fehlt,
    und bricht ab, wenn beide sich widersprechen.
  - `export/datev_stammdaten` liest den Kontenrahmen nur noch über `lade_buchhaltung`.
  - Die Beispielkonfiguration führt `kontenrahmen` unter `buchhaltung` (N1 ist dort behoben).
  - Neu sind `db.SCHEMA_STAND`, `db.stemple`, `db/upgrade.py` (`accounti db upgrade` leitet den
    Stand ohne Versionsvermerk aus Tabellen und Spalten ab) und die Migration `6d38d11fc348`.
  - `betrieb/cli.Wurzelgruppe` und `richte_kontext_ein` setzen den Kontext und die `default_map`
    jedes Befehls.
- **Paket F (`gt-abschluss`)** bringt `abschluss/konfiguration.py`:
  `Wirtschaftsjahr`, `wirtschaftsjahr(jahr, beginn)`, `wirtschaftsjahr_zum(tag, beginn)`,
  `lade_wirtschaftsjahr_beginn(pfad)` (liest noch „JJJJ-MM-TT“) und
  `AbschlussEinstellungen.wirtschaftsjahr_beginn`. Die Konvention lautet: `--jahr` ist das
  Kalenderjahr des WJ-Endes. Dazu kommt die Migration `2f7c7043043e`.
- **Paket E (`gt-steuer-datev`)**: `lade_abschluss` liest zusätzlich `lade_integrationen`
  (`marktplatz_konten`). Neu sind OSS-Konten je Land, EU-Steuersätze mit Gültigkeit und
  Kursdifferenzkonten (Beispielkonfiguration).
- **`gt-belege`, `gt-debitoren`**: je eine Migration (`46371a6681c2`, `a14acef69fae`). Dazu kommt
  der Validator `Rechnungseinstellungen.nummernformat` (`gt-debitoren`).
- **10b-1 (`web-oberflaeche`)** bringt:
  - die Migrationen `d5a849692843` und `e7153706b43a`
  - `api/dienste.Dienste` (Engines je Gesellschaft, `pruefe_schema`, `PFLICHTSPALTEN`)
  - `api/sitzung.angemeldet` (async), `gesellschaft_db` (synchroner Generator), `api/rest.api_zugang`
    (async)
  - Änderungen an `seiten/freigaben.py` (die Seite gibt es seit 10a, c019c2a; USt-VA-Freigabe im
    Browser über `gib_frei(s, v, a.benutzer.name)`)
  - `i18n` mit dem Vollständigkeitstest
- **Alembic:** Sechs Branch-Migrationen: `6d38d11fc348` (A), `2f7c7043043e` (F), `46371a6681c2`
  (belege), `a14acef69fae` (debitoren) und `d5a849692843` (10b-1) hängen an `ddc9a184ddb4`,
  `e7153706b43a` (10b-1) hängt an `d5a849692843`; Paket E bringt keine. Auf `main` ist
  `6d38d11fc348` jetzt Kopf (`SCHEMA_STAND`). Beim Mergen setzt jede später gemergte Kette ihre
  unterste `down_revision` auf den neuen Kopf. P4a nimmt den Kopf, den `alembic heads` beim
  Abzweigen zeigt, und zieht `SCHEMA_STAND` nach. Migrationstests, die am Kopf hängen
  (`downgrade -1`, „`<rev>` (head)“, `get_current_head()`), brechen dabei; Schritt 1 stellt sie um
  (G-M1). `main` macht es in `tests/test_migration_belegvollstaendigkeit.py:145` schon so
  („head ist inzwischen eine spätere Migration“).

### Was P4 vorfindet (nach dem Merge der Gesamttest-Branches)

| Baustein | Was P4 nutzt | Wo |
|----------|--------------|----|
| Kontext (10a, Paket A) | `aktueller_kontext()`, `Kontext.standardwerte["db"]`, `richte_kontext_ein(ctx, g)`, `standardwerte_fuer` (Baumlauf über alle Befehle) | `betrieb/kontext.py`, `betrieb/cli.py` |
| Rechte in der CLI (10a) | `befehlsrecht_oder_ende(db, config, recht, person)`, `pruefe_befehlsrecht`, `frage_einmalcode` (`ACCOUNTI_EINMALCODE`), `benutzer_eingerichtet(db)`, `aktueller_benutzername()` | `auth/cli.py` |
| Person (7) | `aktuelle_person(von)`, `journal_kontext(person=…)`, `geprueft_als` | `pruefung/person.py` |
| Vier-Augen Zahlung (6) | `person_fuer_freigabe`, `betriebssystem_benutzer()` (Anmeldename über die UID, nicht über die Umgebung) | `zahlung/freigabe.py` |
| Journal (7) | `schreibe(session, vorgang, objekt_typ, objekt_id, vorher=, nachher=, grund=, bezug=, person=)`, `schreibsperre(verbindung)`, `kanonisch` (ohne `default=`, nur JSON-Typen), `_pruefe_verlauf` (Vorher gegen letzten Nachher-Stand über die Vereinigung der Schlüssel) | `pruefung/journal.py` |
| Schutz (7) | `db.GESCHUETZT`, ORM-Sperre `before_update`/`before_delete`, `do_orm_execute`, SQLite-Trigger über `after_create` (PostgreSQL bisher nur ORM und Hash-Kette) | `db/__init__.py`, `db/tabellen_pruefung.py`, `pruefung/ereignisse.py` |
| Tresor (5) | `verschluessele(daten, schluessel, bezug)`, `entschluessele`, `lade_schluessel()` (`ACCOUNTI_SCHLUESSEL`) | `bank/tresor.py` |
| ELSTER (9) | `freigabe.speichere`/`gib_frei`/`offene_freigabe`/`inhalt_hash`, `ustva.uebermittle(…, modus, …)`, `dauerfrist.gib_dauerfrist_frei`/`uebermittle_dauerfrist`, `uebermittlung.waehle_uebermittler` (PIN-Datei) | `elster/` |
| Sperren (7, 12) | `repo_elster.lade_freigaben`/`lade_uebermittlungen`, `repo_abschluss.lade_gesperrte_jahre`, `pruefung.perioden.lade_perioden` | `db/`, `pruefung/` |
| Sicherung (10a) | sichert **alle** Tabellen aus `Base.metadata`, stellt nur in eine leere Umgebung wieder her, prüft die Gesellschaft im Manifest | `betrieb/sicherung.py` |
| Aufbewahrung (10a) | `BESTAND` (Tabelle, Spalte, Bezeichnung, Unterlage), `FRISTEN` | `betrieb/aufbewahrung.py` |
| Verfahrensdoku (7) | `_Doku.lade(lader, name)`, `_Doku.roh()` (ganze Datei), `erzeuge(s, config, *, db_url, archiv, stand: date \| None, system_db, gesellschaft)` | `pruefung/verfahrensdoku.py` |
| Lader-Wächter | fast jeder Lader endet bei fehlender Datei an `pfad.is_file()` (Standards bzw. „Vorlage kopieren“), bevor er etwas liest | `konfiguration.py`, `elster/`, `erechnung/versand.py`, `aufgaben/`, `belege/kanaele/`, `abschluss/`, `integrationen/`, `mahnwesen/`, `bank/`, `pruefung/`, `anlagen/`, `zahlung/` |

### Abgrenzung

- **P4 liefert keine Seiten.** Einziger sichtbarer Web-Unterschied ist die Meldung „erste Freigabe
  – eine zweite Person muss freigeben“ bei der USt-VA-Freigabe in `/freigaben`, wenn
  `elster.vier_augen` an ist. Sie läuft über die vorhandene `meldung.html`, der Text steht in
  `i18n/en.yaml`.
- **P5** baut auf der Schnittstelle unten auf: Formulare, Verwaltungsmodus
  (`Bestaetigung(k2=True, verfahren="verwaltungsmodus")`), Anträge im Browser, Herkunft und
  Abweichung auf der Seite, Verlauf, Benachrichtigung (`Ergebnis.meldepflichtig`),
  Experten-Ansicht (`leser.parse_text`), Docker-Probe im Browser (AK24-Rest) und der 409 mit
  Gegenüberstellung (AK28, AK83).
- **P2** zeigt „wartet auf eine zweite Person“ und „1 von 2 Freigaben“. Die Daten dafür liefert
  `elster.freigabe.stand_der_freigaben` aus Schritt 11.
- **P7** nutzt `dienst.speichere(…, quelle="assistent")` mit `vollstaendig=false` und den
  Datenbank-Abschnitt `einrichtung`. Die Fachfunktion `einrichtung.stand` gehört zu P7.

### Berührungspunkte mit P1 (läuft parallel)

P1 ändert Vorlagen, CSS, Navigation, `auth_benutzer` (Vorlieben-Spalten) und Teile von `api/`.
P4 berührt in `api/` nur wenig:

- `app.py`: eine Middleware, registriert **vor** `app.add_middleware(Sicherheit)`
  (`web-oberflaeche` `app.py:71`; in Starlette liegt die zuletzt hinzugefügte außen). So gilt die
  Absprache aus dem P1-Plan (R-P1-4, Offener Punkt 4): Sicherheit außen mit der 500-Seite,
  `Einstellungsstand` innen (G-N1).
- `sitzung.angemeldet` und `rest.api_zugang`: je ein Aufruf `binde_gesellschaft`
- `dienste.py`: `quelle(kuerzel)`, Name ohne Registry beim Start (D21)
- `seiten/freigaben.py`: Vier-Augen-Meldung (erst P4c)

Gemeinsam sind die Alembic-Kette, `.github/workflows/ci.yaml` (P4a ergänzt einen
PostgreSQL-Dienst) und `docs/betrieb.md`. Das später gemergte Paket setzt
`down_revision` und `SCHEMA_STAND` auf den neuen Kopf (A118, AK61) und stellt die Kopf-Tests des
zuerst gemergten auf feste Revisionen um. Beide hängen ihre eigenen Migrationstests an die
eigene Revision, nicht an den Kopf (G-M1, Offener Punkt 8). Konflikte in `sitzung.py` löst P4 durch
einen Aufruf am Ende von `angemeldet`, ohne die Struktur zu ändern. Ist P1 vorher auf `main`,
sitzt die Bindung im gemeinsamen Kern von `angemeldet` und `vielleicht_angemeldet` (P1-Plan
R-P1-4), damit sie auch für Hilfe und 404 gilt (G-N1).

---

## Entscheidungen

Die Spec legt E1–E6 fest (B, B, B, B, B, B). Hier steht, wie P4 sie technisch umsetzt, und jede
Stelle, an der der Plan von der Spec abweicht oder sie präzisiert.

1. **D1 — Ein Paket `accounti/einstellungen/`, Lader bleiben, wo sie sind.**
   - `leser.py` (lesen, ohne Importe aus Fachmodulen, keine Zyklen)
   - `inventar.py` (Daten: Abschnitte, Betriebs-, Geheim-, Perioden- und Kontofelder,
     meldepflichtige Felder)
   - `stufen.py` (Anhang A als Daten)
   - `perioden.py`, `pruefung.py`, `dienst.py`, `verlauf.py`, `export.py`

   Dazu kommen `db/tabellen_einstellungen.py`, `db/repo_einstellungen.py`,
   `models/einstellungen.py` und `befehle/einstellungen.py` (wird automatisch eingehängt).
   *Grund:* Das Muster der Bausteine bleibt (Spec E5 B). Die Lader in den Fachmodulen behalten
   ihre Signatur (`lade_x(pfad)`; Ausnahmen mit Zeitraum: `lade_oss`, `gewinnermittlung_angegeben`,
   D14). Nur ihr Inneres liest über `lies_abschnitt`.
2. **D2 — Der Abschnittsleser liefert Rohdaten.** `lies_abschnitt(pfad, name) -> dict` gibt den
   wirksamen Abschnitt als Zuordnung zurück. Die Lader validieren wie bisher mit ihrem Modell, mit
   ihren Querbezügen (`lade_zahlung` nimmt den Auftraggeber aus `mandant`) und ihren
   Fehlertexten. *Grund:* Es gibt kein zweites Modell je Abschnitt und keine Doppelung der
   Lader-Logik. Der Modelltyp bleibt gleich (A41).
3. **D3 — Bindung in der CLI über die `--db`-Parameter, Schnappschuss sofort.**
   `richte_kontext_ein` legt einen neuen `Stand` in die Kontextvariable. Danach hängt es an
   **jeden** Click-Parameter `db` im Befehlsbaum einen Callback (Baumlauf wie
   `standardwerte_fuer`, bestehende Callbacks werden verkettet). Der Callback bindet die
   Datenbank und nimmt **sofort** den Schnappschuss, also beim Parsen und vor dem Rumpf des
   Befehls. Ein Befehl ohne `--db` nutzt beim ersten Lesen `kontext.standardwerte["db"]`
   (Gesellschaft bzw. `ACCOUNTI_DB`), sonst `befehle.STANDARD_DB` (`sqlite:///accounti.db`, der
   Standard von `DB_OPTION`), also dieselbe Datenbank, die jeder andere Befehl ohne Angabe nimmt.
   „Nur die Datei“ gilt in der CLI nicht mehr. Die vier Befehle mit `--config`, aber ohne `--db`
   (`fristen`, `pruefen regeln`, `kanaele connectoren`, `elster pin`) bekommen `db: str =
   DB_OPTION`. Ein Strukturtest verlangt das für jeden Befehl mit `config`; die Ausnahmeliste ist
   leer und braucht je Eintrag einen Grund.
   *Gründe:*
   - (a) Die Spec verlangt die Datenbank des Befehls, nicht die der Datei (E5).
   - (b) Ein später, fauler Schnappschuss über eine zweite Verbindung stünde unter SQLite hinter
     der eigenen Schreibsperre des Befehls (EXCLUSIVE nach einem Cache-Überlauf) und wartete
     30 s auf sich selbst.
   - (c) A54: ein Stand je Befehl.
   - (d) Ohne Ersatzwert zeigte `fristen` „monatlich“ aus der Datei, während `ustva` aus
     `accounti.db` „quartal“ liest.

   Der Spec-Satz „die CLI setzt sie im Callback“ ist so umgesetzt: Der Callback legt den Stand an,
   die Parameter binden ihn.
4. **D4 — Bindung im Web über Middleware und `angemeldet` statt `gesellschaft_db`.** Eine reine
   ASGI-Middleware `Einstellungsstand` legt je HTTP-Anfrage einen neuen, ungebundenen `Stand` an
   und setzt ihn am Ende zurück. Die async-Dependencies `angemeldet` (Sitzung) und `api_zugang`
   (Token) binden ihn an die Gesellschaft: `Dienste.quelle(kuerzel)`, Konfigurationspfad, im
   Threadpool. **Berichtigt nach der gegnerischen Prüfung (sicher-3):** Die Bindung nimmt den
   Schnappschuss nicht sofort (`binde(..., sofort=False)`); er entsteht beim ersten Lesen eines
   Datenbank-Abschnitts der Anfrage, einmal je Stand unter einer Sperre des Stands. Sonst
   öffnete jede angemeldete Anfrage die Datenbank (bisher samt `init_db` unter der globalen
   Sperre), und eine nicht erreichbare oder gesperrte Datenbank hielte `/gesellschaft`,
   Wechsel und Abmelden auf (P1 B14). D3 (b) gilt im Web nicht, vor dem Endpunkt liegt keine
   eigene Schreibsperre. Folge für P4b: Eine Anfrage, die selbst eine Version schreibt, bevor
   sie zum ersten Mal einen Datenbank-Abschnitt liest, sieht die neue Version (Grenzen).
   *Gründe:* `gesellschaft_db` ist ein synchroner
   Generator. FastAPI führt ihn in einem kopierten Kontext im Threadpool aus, ein dort gesetztes
   `ContextVar` sähe der Endpunkt nicht. Gebunden wird ein **veränderliches** Stand-Objekt, das
   in allen Kopien dasselbe ist. Viele Routen lesen Lader außerhalb der Sitzung (z. B.
   `lade_zahlung(a.gesellschaft.konfiguration)`). Abweichung von A47 im Wortlaut, nicht in der
   Wirkung.
5. **D5 — Ungebundener Stand im Web: fail-closed.** Liest Code in einer Web-Anfrage einen
   Abschnitt mit Datenbank-Ziel, ohne dass der Stand gebunden ist, oder mit einem anderen
   Konfigurationspfad als dem der gebundenen Gesellschaft, folgt `EinstellungsquelleFehlt` (500,
   im Test sichtbar). Betriebsabschnitte (`server`, `auth`, `gesellschaften`, `einstellungen`)
   gehen immer. In der CLI gilt E5 wörtlich: Die Datenbank des Befehls gilt auch bei abweichendem
   `--config`. **Ausnahme in der CLI:** Gehört der gelesene Pfad (aufgelöst) zum
   `konfiguration`-Eintrag einer **anderen** Gesellschaft der Registry als der gebundenen und nicht
   zugleich zu ihr, folgt ebenfalls `EinstellungsquelleFehlt`. Wer über Gesellschaften hinweg liest
   (`gesellschaft liste|zeigen`, `dienste_aus_kontext`), tut das je Gesellschaft unter
   `mit_quelle(DatenbankQuelle(g.datenbank), g.konfiguration)`. Sonst zeigte `gesellschaft liste`
   für b den Kontenrahmen aus der Datenbank von a. Außerhalb von CLI und Web (Unit-Tests,
   Werkzeuge) gibt es keinen Stand. Dann gilt nur die Datei, wie heute.
6. **D6 — Die erste Version ist der Roh-Abschnitt der Datei plus Änderung, nicht `model_dump()`.**
   **Abweichung vom Wortlaut von E2/F1** („Datei bzw. Standard plus Änderung“), **vom Nutzer
   entschieden am 04.11.2026: „Nur Datei + Änderung“** (Offener Punkt 5).
   „Vollständig“ (E2) heißt hier: Alles, was die Datei für den Abschnitt angibt, steht in der
   Version. Die Datei wird danach für diesen Abschnitt nicht mehr gelesen, außer Betriebs- und
   Platzhalterfeldern. Es gibt also keine stille Mischung aus Datei und Datenbank. Standards des
   Modells werden **nicht** eingefroren.
   *Gründe:* Einfrieren über die Lader-Ergebnisse schriebe abgeleitete Werte als scheinbar
   gepflegte fest: `zahlung.auftraggeber` aus `mandant` (eine spätere Änderung der Firmen-IBAN käme
   im Zahlungsverkehr nicht mehr an), die Kontenrahmen-Standards von `abschluss` und `kasse`, die
   OSS-Konten, die `lade_elster` in `kennziffern_konten` einmischt. Einfrieren über das Modell allein
   scheitert dort, wo der Lader vor der Validierung ergänzt (`abschluss.ergebnis_konto` ist ohne
   Kontenrahmen-Standard Pflicht), und Optionen mit `None` überdeckten die Ersatzwerte der Lader
   (`setdefault`).
   *Ausgleich für die Nachvollziehbarkeit* (GoBD, A51; Gegenprüfung G-M4). Die accounti-Version
   taugt dafür nicht: Sie ist immer `0.1.0-dev` (`src/accounti/__init__.py:3`, so genannt in
   `pruefung/verfahrensdoku.py:173, 736`). Darum hält die Datenbank die Standards selbst fest:
   - `pruefung.standards()` liefert je Abschnitt die Ergebnisse der Lader aus `inventar.LADER` auf
     einem leeren Stand (ohne Datei, ohne Datenbank, wie Golden „leer“), einmal mit SKR03 und
     einmal mit `buchhaltung.kontenrahmen: SKR04`. Die Werte stehen in Normalform (D9), Fehler als
     Klasse und Text ohne Pfad (Serialisierung wie D20).
   - Weicht das vom zuletzt festgehaltenen Stand ab, schreibt `dienst.halte_standards_fest` je
     betroffenen Abschnitt einen Journaleintrag `einstellung_standards` (objekt_typ
     `einstellungsstandard`, objekt_id = Abschnitt, nur die geänderten Pfade alt → neu, Person
     „accounti“, Grund „Programmstand“; Teilstände nach D27). Das geschieht in `db upgrade` (dem
     dokumentierten Schritt jedes Updates) und in `speichere` vor der ersten Version der
     Transaktion. Hat die Datenbank keine Version und bekommt sie keine, wird nichts geschrieben.
   - `serve` beim Start und `pruefen` schreiben nicht, sie warnen nur, wenn die Standards vom
     letzten Eintrag abweichen („nach dem Update `accounti db upgrade` ausführen“).
   - Der Anhang der Verfahrensdokumentation (Schritt 15) führt diese Einträge wie Änderungen der
     Einstellungen. So ist der wirksame Wert zum Stichtag aus Version und Standard-Eintrag
     bestimmbar, auch nach einem Update **zwischen** zwei Versionen.

   Der Vorschlag der Gegenprüfung, je Version einen `standard_hash` (oder eine Build-Kennung) zu
   speichern, ist nicht gewählt. Ein Hash je Version zeigt nur den Stand beim Schreiben. Ein Update
   zwischen zwei Versionen bliebe unsichtbar, aus demselben Grund wie bei M8. Außerdem nennt er
   keine Werte. Da keine Spalte nötig ist, bleibt die Entscheidung zu D6 „vor Schritt 7“. Dazu
   bleiben der Golden-Test „leer“ (D20) als Wächter und die Regel, jede Standard-Änderung im
   CHANGELOG unter „Geändert“ mit altem und neuem Wert zu nennen (`docs/architektur.md`,
   Erweiterungspunkte). Bei F1 wörtlich bleibt der Eintrag für abgeleitete und später
   hinzukommende Felder nötig.
   *Alternative, falls der Nutzer bei F1 wörtlich bleibt:* Die erste Version friert die eigenen
   Felder des Abschnitts ein (`Modell.model_validate(roh).model_dump(mode="json", by_alias=True,
   exclude_none=True)`, ohne Betriebs-, Platzhalter- und Geheimfelder). Ausgenommen sind die
   Felder in `inventar.ABGELEITET` (Kontenrahmen-Standards von `abschluss` und `kasse`,
   `zahlung.auftraggeber` aus `mandant`, OSS-Anteil von `elster`), mit einem Test je Eintrag. Aufwand
   etwa ein Tag mehr in Schritt 7.
7. **D7 — Betriebs- und Platzhalterfelder werden beim Lesen aus der Datei übernommen, beim
   Schreiben abgewiesen.**
   - **Betriebsabschnitte:** `database`, `server`, `auth`, `gesellschaften`, `einstellungen`.
   - **`BETRIEBSFELDER`** nach A42, ergänzt um alle Pfadfelder:
     - `elster.eric.*`, `pruefung.archiv`, `pruefung.kontenrahmen_datei`
     - `belegkanaele.webhook.host|port`, `belegkanaele.email[name].ca_datei`
     - `ustid_pruefung.url`, `bank.fints.produkt_id`
     - `abschluss.kontenzuordnung`, `anlagen.rechtsstand`, später `bwa.schema`

   Quelle der Wahrheit ist eine **Markierung am Feld**: `Field(json_schema_extra={"accounti":
   "betrieb"})` über den Typ `Betriebsfeld[...]` in `einstellungen/inventar.py`. Der Strukturtest
   verlangt: Jedes markierte Feld steht in `BETRIEBSFELDER` und umgekehrt. Als Netz gilt
   zusätzlich: Ein Feld vom Typ `Path` oder mit einem Namen wie
   `datei|pfad|archiv|zuordnung|schema|rechtsstand|ordner` trägt die Markierung oder steht mit
   Grund in `KEIN_BETRIEBSFELD` (etwa `belegkanaele.email[].ordner|ziel_ordner`: IMAP-Ordner,
   kein Dateipfad; die „Ordnerpfade“ aus Anhang A sind im Modell nur diese).
   *Grund:* Ein im Browser gesetzter Pfad ließe den Server beliebige Dateien lesen.
   **Platzhalterfelder:** Steht in der Datei an einem Blatt `${VAR}`, bleibt das Blatt auch bei
   Datenbank-Version der Platzhalter, den der Lader wie heute auflöst. Das ist E2 Stufe 1
   „Umgebung schlägt alles“ (AK76), feldweise. Listen von Zuordnungen (`belegkanaele.email`,
   `belegkanaele.connectoren`) werden über `name` zugeordnet.
   **`${…}` nur aus der Datei** (Schutz der Umgebung, Prüfbefund H1): Die Lader setzen
   Umgebungsvariablen überall im Abschnitt ein (`_ersetze_variablen` in `lade_versand` und
   `lade_aufgaben_einstellungen`, `loese_auf` für Postfach-Passwörter und Connector-Kopfzeilen).
   Ein `${ACCOUNTI_SCHLUESSEL}` in `versand.betreff`, in `smtp.passwort` mit eigenem `smtp.host`
   oder in `connectoren[].kopfzeilen` gäbe sonst Tresor-Schlüssel und Datenbank-Passwörter an
   jeden, der Einstellungen ändern darf. Darum:
   - **Schreiben:** Jedes Blatt (auch Listenelement und Schlüssel einer Zuordnung) der neuen Daten,
     das `${` enthält, ergibt `PlatzhalterError`, außer es ist **gleich** dem Blatt der Datei an
     demselben Pfad (so bleibt `uebernehmen --aus-datei` mit `${SMTP_PASS}` möglich). Das gilt für
     alle Felder, auch für Geheimfelder (D8). Solche gleichen Platzhalterblätter werden **nicht
     gespeichert**, ebenso keine Betriebsfelder (G-N3). Beides legt der Leser ohnehin aus der Datei
     darüber. Eine in der Datei umbenannte Variable (`${SMTP_PASS}` → `${SMTP_PASSWORT}`) ließe
     sonst einen veralteten Platzhalter in der Version zurück, und `pruefen` wäre rot.
   - **Lesen:** Der Leser löst nichts auf, gibt aber auch kein `${` aus der Datenbank weiter. Ein
     Blatt der Version mit `${` (nur über rohes SQL möglich) wird durch das Blatt der Datei
     ersetzt, wenn die Datei an demselben Pfad einen Platzhalter hat. Sonst entfällt es (der Lader
     nimmt den Standard bzw. meldet das Pflichtfeld), und `pruefen` meldet einen Fehler
     („Platzhalter in der Datenbank an versand.smtp.passwort wird nicht aufgelöst“). Betriebsfelder
     einer Version entfallen vor dem Überlagern. Fehlen sie in der Datei, gilt der Standard, nicht
     die Version (A42).
8. **D8 — Geheimnisse kommen nie aus der Datenbank in ein Modell.** Geheimfelder sind
   `versand.smtp.passwort`, `llm.api_key`, `aufgaben.benachrichtigung.webhook.url` und
   `elster.pin`, das kein Konfigurationsfeld ist. Gelesen werden sie nur über
   `einstellungen.geheimnis(name)` an den **vier Verbrauchsstellen**:
   - SMTP-Anmeldung in `erechnung/versand`
   - `klassifikation/llm`
   - Webhook-Kanal in `aufgaben/benachrichtigung`
   - `elster/uebermittlung.waehle_uebermittler`

   Vorrang: Wert im Modell (aus Datei-`${VAR}` aufgelöst) → Geheimnis der Datenbank. Die
   PIN-Datei geht vor `elster.pin` (E4). Modelle, Anzeigen, Journal-Diffs und Export sehen damit
   nie einen entschlüsselten Wert. Ein Geheimfeld in neuen Daten muss fehlen oder **derselbe
   Platzhalter wie in der Datei** sein (D7, „`${…}` nur aus der Datei“); ein eigener `${VAR}` ist
   `PlatzhalterError`. Klartext wird abgewiesen, auch beim ersten Übernehmen aus einer Datei, die
   Klartext enthält. Der Fehler verweist auf `${VAR}` in der Datei oder `einstellungen geheimnis
   setzen`. *Grund:* Leitlinie 7.
   Ein Modell mit eingespritztem Klartext gelangte über `model_dump` früher oder später in eine
   Seite oder ein Log.
9. **D9 — Normalform, Hash-Kette, `datei_hash`.** `daten` wird als kanonisches JSON gespeichert.
   Vorher wandelt `einstellungen.normalform(wert)` alles in JSON-Typen: Datum als ISO-Text,
   `Decimal` als Text, Schlüssel als Text, Tupel als Listen. `journal.kanonisch` hat kein
   `default=` und bekommt nur so normierte Daten. Diese Form gilt auch für Hash, Vergleich und
   Journal-Diff. **Hash:** `hash = sha256(kanonisch(zeile))` über alle Spalten **außer `id` und
   `hash`**. `erstellt_am` geht als `Einstellungsversion.model_dump(mode="json")["erstellt_am"]`
   ein (naiv, Ortszeit wie das Journal, ein Wert je Schreibvorgang, wie `journal.schreibe`), damit
   SQLite und PostgreSQL denselben Text liefern. `daten` und `fehlend` gehen als ihr gespeicherter
   Text ein. Die Kette läuft je Abschnitt (GENESIS bei Version 1). Anträge tragen `inhalt_hash`
   (sha256 über die kanonischen `aenderungen`), der bei `antraege` angezeigt und bei der
   Bestätigung neu gerechnet wird (Abweichung → `AntragError`, Prüfbefund N14). **Zusätzlich** gibt es
   `datei_hash`: den Hash des normalisierten Datei-Abschnitts beim Schreiben (`null` ohne Datei).
   Er ist **nicht** der Cache-Schlüssel des Lesers (der ist der Hash der ganzen Datei, Schritt 2).
   Ein geänderter Kommentar oder ein anderer Abschnitt ändert ihn nicht (G-N2). Damit unterscheidet `pruefen` „weicht ab, aber die Datei ist unverändert Startwert“ (Hinweis)
   von „Datei **nach** der letzten Version geändert“ (Warnung, R1: „Ich habe die YAML geändert,
   nichts passiert“). Nur Letzteres meldet `serve` beim Start ausdrücklich. Dazu kommt
   `antrag_id` (nullable) als Bezug. Beides ergänzt die Spalten aus A39.
10. **D10 — PostgreSQL-Trigger neu, allgemein, nur für `einstellungen`.** `db/schutz.py` erzeugt
    für SQLite `BEFORE UPDATE`/`DELETE … RAISE(ABORT)`. Für PostgreSQL erzeugt es die Funktion
    `accounti_nur_anfuegen()` (plpgsql, `RAISE EXCEPTION '% ist unveränderbar'`) mit Triggern
    `BEFORE UPDATE OR DELETE … FOR EACH ROW` und `BEFORE TRUNCATE … FOR EACH STATEMENT`. Die
    Trigger entstehen über `after_create` (der Weg über `init_db`) und in der Migration.
    *Grund:* AK25 verlangt PostgreSQL ausdrücklich. Bisher schützt PostgreSQL das Journal nur über
    ORM und Hash-Kette. Journal und Korrekturen nachzurüsten ist ein eigener Schritt (Grenzen).
    **Ergänzt nach der gegnerischen Prüfung (db-1):** Unter SQLite kommt ein dritter Trigger
    `einstellungen_kein_ersetzen` dazu (`BEFORE INSERT … WHEN EXISTS (SELECT 1 FROM einstellungen
    WHERE id = NEW.id OR (abschnitt = NEW.abschnitt AND version = NEW.version) OR hash =
    NEW.hash) … RAISE(ABORT)`): Bei `REPLACE INTO`/`INSERT OR REPLACE` löscht SQLite die alte
    Zeile, ohne den DELETE-Trigger auszulösen (`recursive_triggers` ist aus, und das PRAGMA gilt
    nur je Verbindung). `nur_anfuegen_sql(…, *, eindeutig=…)` bekommt die eindeutigen Schlüssel
    (`tabellen_einstellungen.EINDEUTIG`; die Migration hat eine eigene gleiche Konstante, ein Test
    vergleicht sie), `entferne_sql` entfernt den Trigger mit. PostgreSQL bleibt unverändert:
    Upsert und `MERGE … UPDATE/DELETE` lösen den Zeilen-Trigger aus (jetzt getestet).
11. **D11 — Anträge umfassen die ganze Änderung.** Ist ein Abschnitt einer Änderung K3, wird die
    **gesamte** Änderung (alle Abschnitte, je mit Basisversion) ein Antrag, und es wird nichts
    gespeichert. Das folgt „alles oder nichts“ wie A45.
    - Ein Antrag läuft nach 7 Tagen ab.
    - Bestätigt wird er nur, wenn alle Basisversionen noch aktuell sind, sonst ist der Status
      „veraltet“.
    - Erst die Bestätigung schreibt die Versionen (`quelle="antrag"`, `antrag_id`).
    - `einstellungsantraege` ist veränderlich, aber nur aus `offen` heraus und nur in Status und
      Entscheidungsfeldern (ORM-Sperre; seit P4b auch Trigger unter SQLite und PostgreSQL,
      Migration `7741b6c9930b`). Jede Statusänderung steht im Journal.
12. **D12 — Rechte in der CLI wie 10a.**
    - **Schreibende Befehle:** `setzen`, `uebernehmen`, `geheimnis setzen|entfernen` brauchen
      mit eingerichteten Benutzern `VERWALTEN` und den Einmalcode. In der CLI gibt es keinen
      Verwaltungsmodus, also immer einen Code (E6: „K2 verlangt den Code immer“).
    - **`antraege bestaetigen`** braucht das Recht der Kontrolle (`ZAHLUNG_FREIGEBEN` bzw.
      `STEUER_FREIGEBEN`) mit eigenem Code. Die Person muss eine andere sein als die
      antragstellende.
    - **`antraege ablehnen`** (Prüfbefund N7): Die antragstellende Person zieht mit `VERWALTEN`
      und Code zurück; jede andere Person braucht das Recht der Kontrolle des Antrags und ihren
      Code. Das Recht wird vor der Code-Abfrage aus dem Antrag bestimmt.
    - **Lesende Befehle** (`zeigen`, `verlauf`, `pruefen`, `export`, `antraege`) prüfen wie alle
      Lesebefehle der CLI nicht (10a: Wer die CLI aufrufen kann, kann die Datenbank lesen).
    - **Ohne Benutzer** läuft alles wie bisher. Person ist dann `aktuelle_person()`, bei K3 der
      Anmeldename über `betriebssystem_benutzer()` (wie `zahlung.vier_augen`, D13).
13. **D13 — Person bei K3 ohne Benutzer ist der Anmeldename.** Antragsteller und Bestätiger werden
    über die UID bestimmt, `ACCOUNTI_BENUTZER` und `--von` zählen nicht. *Grund:* Die Kontrolle,
    die K3 schützt (`zahlung.vier_augen`), zählt ohne Benutzer genauso.
14. **D14 — Periodenwerte als „ab Zeitraum → Wert“.**
    - **Format:** `{2026: monat, 2027: quartal}`, für OSS mit Quartalsschlüsseln `"2027-Q1"`.
    - **Auswertung:** Es gilt der Eintrag mit dem größten Schlüssel ≤ Zeitraum. Der früheste
      Eintrag gilt auch für alle früheren Zeiträume. Ein Einzelwert gilt immer (A124).
    - **Umwandeln:** Ein Einzelwert `alt` mit Änderung „ab Z: neu“ wird zu `{Z−1: alt, Z: neu}`.
      So bleiben alle früheren Zeiträume beim alten Wert.
    - **CLI:** `einstellungen setzen elster.voranmeldungszeitraum quartal --ab 2027`. `--ab`
      ergänzt A49, weil eine Zuordnung sonst nur über `--datei` ginge.
    - **Lesen:** Lader-Modelle bekommen `…_fuer(zeitraum)`. Jeder Verbraucher fragt mit seinem
      Zeitraum, es gibt keinen Zugriff auf den Rohwert mehr.
    - **Prüfbar über mypy** (Prüfbefund M6): Das Rohfeld heißt im Modell anders als in der Datei,
      z. B. `voranmeldungszeitraum_roh: Periodisch[...] = Field(alias="voranmeldungszeitraum")`
      mit `populate_by_name=True`. Jeder alte Zugriff `einst.voranmeldungszeitraum` scheitert dann
      an `mypy` (pydantic definiert `__getattr__` nur außerhalb von `TYPE_CHECKING`), auch ein
      Vergleich wie `!= "bilanz"`, den der Union-Typ allein nicht fände. Funktionen, die heute
      einen Rohwert liefern, bekommen einen Pflichtparameter: `lade_oss(pfad, zeitraum) -> bool`
      (heute `bool(dict)`, also `True` für jede Zuordnung), `gewinnermittlung_angegeben(pfad, wj)`.
      Ausgaben, die geschrieben werden (Golden, Export, Verlauf), nutzen `by_alias=True`. Ein
      AST-Test erlaubt Zugriffe auf `*_roh` nur in `einstellungen/perioden.py` und im Modul des
      Modells.
15. **D15 — Sperren gelten für wirksame Werte.** Die Sperrprüfung vergleicht die Ergebnisse der
    echten Lader vor und nach der Änderung (Überlagerung) je Zeitraum, nicht die Pfade. Damit
    fällt auch ein Kontenrahmenwechsel über `mandant.kontenrahmen` (Fallback aus Paket A) unter
    die Sperre „nach der ersten Buchung“.
16. **D16 — Validierung über die echten Lader.** `pruefung.validiere(abschnitte)` führt unter
    `ueberlagert({…})` jeden Lader aus, der den Abschnitt liest, **auch mittelbar**
    (`inventar.LADER`: `lade_elster` liest seit Paket E auch `integrationen` und `buchhaltung`,
    `lade_zahlung` auch `mandant`, `lade_abschluss` auch `buchhaltung`, `integrationen`, `datev`).
    Es gelten also dieselben Modelle, Querbezüge und Fehlertexte wie beim Lesen (A44).
    **Zurechnung** (Prüfbefund M3):
    - Die Lader laufen zweimal, ohne und mit Änderung, beide unter `leser.pruefmodus()`. Im
      Prüfmodus wirft ein fehlender `${VAR}` keinen Fehler, der Platzhalter bleibt als Text
      stehen (gilt für `_ersetze_variablen` und `loese_auf`, die dafür `leser.im_pruefmodus()`
      fragen). So scheitert `einstellungen setzen versand.betreff …` nicht in einer CLI ohne
      SMTP-Variable (`docker compose run`).
    - Fehler an einem Platzhalterblatt der Datei zählen nie („nicht prüfbar ohne
      Umgebungsvariable“, Hinweis).
    - In einem **geänderten** Abschnitt zählen alle übrigen Fehler; die Version muss gültig sein.
    - In einem **nicht geänderten** Abschnitt zählen nur Fehler, die erst mit der Änderung
      entstehen (Vergleich nach Lader und Fehlertext). Schon vorhandene Fehler werden Hinweise
      („zahlung: … — besteht schon, betrifft diese Änderung nicht“). So blockiert eine kaputte
      `zahlung` nicht das Speichern von `mandant`, eine Änderung an `mandant`, die den
      Auftraggeber in `zahlung` ungültig macht, aber schon.

    **Unbekannte Felder** (Prüfbefund M4): `Firma`, `Buchhaltung`, `ElsterEinstellungen` und
    andere Modelle haben kein `extra="forbid"` und nähmen `mandant.rechnung.zahlungziel_tage`
    still hin. `pruefung.unbekannte_felder(abschnitt, daten)` läuft über `inventar.MODELL`
    (Abschnitt → Modell; bei `belegkanaele.connectoren[]` das Modell des Connector-Typs) und
    meldet jeden Schlüssel, den das Modell nicht kennt. Zuordnungen mit freien Schlüsseln
    (`dict[str, …]`, etwa `skonto_erhalten`, `sondervorauszahlung`) sind offen. Beim Schreiben ist
    ein unbekanntes Feld **in der Änderung selbst** (Wert von `setzen`, Inhalt von `--datei`,
    später das Formular) ein Fehler mit Pfad und Vorschlag (`difflib`, „meinten Sie
    rechnung.zahlungsziel_tage?“). Unbekannte Felder der **Basis** (Roh-Abschnitt der Datei, D6)
    und beim Übernehmen aus der Datei werden nicht übernommen und als Hinweis genannt (G-M2).
    Sonst scheiterte `setzen mandant.rechnung.zahlungsziel_tage` an einem Feld, das niemand
    angefasst hat. `pruefen` warnt über unbekannte Felder der Datei. Heute nur nebenbei gelesene
    Felder werden Modellfelder: `mandant.sachkonten_laenge: int = 4` (liest `datev_stammdaten`).
    Nachgeprüft: Sonst liest kein Lader einen Schlüssel von `mandant` am Modell `Firma` vorbei
    (`lade_mandant`, `lade_steuerangaben`, `lade_eigene_firma`, `lade_zahlung`, `_Doku` lesen nur
    Felder von `Firma`). Die eine Ausnahme ist der Umzug:

    **Umzug** (G-M2): `inventar.UMZUG = {"mandant.kontenrahmen": "buchhaltung.kontenrahmen"}`.
    `Firma` kennt `kontenrahmen` nicht. Ältere Dateien führen ihn aber noch unter `mandant`, und
    `lade_buchhaltung` liest ihn dort als Rückfall (`konfiguration.py:198–206` auf `main`). Ließe
    die erste `mandant`-Version das Feld still fallen, wechselte der Kontenrahmen ohne Buchungen
    von SKR04 auf SKR03; mit Buchungen käme `GesperrtError` beim Ändern des Zahlungsziels. Darum:
    Der Umzug greift nur, wenn `mandant.kontenrahmen` gesetzt ist und `buchhaltung.kontenrahmen`
    im wirksamen Abschnitt fehlt. Ein bloßer Standard wird nicht eingefroren (D6).
    - Die erste Version von `buchhaltung` nimmt den Wert in dieselbe Version auf.
    - Die erste Version von `mandant` lässt das Feld fallen und schreibt in derselben Transaktion
      eine eigene Version von `buchhaltung` mit dem Wert (Journal, Hinweis „mandant.kontenrahmen
      nach buchhaltung.kontenrahmen übernommen“).
    - Der wirksame Wert bleibt gleich, also greift weder eine Sperre (D15) noch eine Stufe.
    - Ist `buchhaltung` festgelegt, bricht `speichere` mit `FestgelegtError` ab und nennt
      `buchhaltung.kontenrahmen` in der Datei als Weg.

    **Unvollständig** (Prüfbefund M5): Was als „fehlt noch“ zählt, legt je Abschnitt
    `AbschnittInfo.unvollstaendig_erlaubt` fest, und zwar über Fehlerarten: `missing` und die neue
    Art `pflicht_fehlt`. `Firma._pflichten` wirft dafür `PydanticCustomError("pflicht_fehlt",
    "USt-IdNr. oder Steuernummer fehlt (§ 14 Abs. 4 Nr. 2 UStG)", {"felder": ["ust_id",
    "steuernummer"]})`. Der Text bleibt gleich, auch in `_fehlertext`. Solche Fehler werden zu
    `fehlend` (`["mandant.ust_id oder mandant.steuernummer"]`), die Version zu
    `vollstaendig=false`. Alle anderen Fehler bleiben Fehler. Zunächst gilt das nur für
    `mandant`; P7 ergänzt weitere Abschnitte.

    Danach folgen die **Querprüfungen** (A44):
    - **Konto bekannt** (Prüfbefund M10): Die `arten`-Spannen von SKR03 und SKR04 decken
      0000–9999 lückenlos ab, „Nummer in einer Spanne“ prüft also nichts. P4 prüft darum die
      Form: nur Ziffern; ein Sachkontenfeld verlangt genau die Sachkontenlänge
      (`mandant.sachkonten_laenge`, Standard 4; längere Nummern liest `Kontenrahmen._nummer` über
      die ersten vier Ziffern). 0000 ist unbekannt. Ein Personenkonto (Sachkontenlänge + 1 Stellen,
      also 5 bzw. 7; die Vorlage erlaubt `sachkonten_laenge` 4 oder 6) in einem Sachkontenfeld ist der Fehler
      „Personenkonto statt Sachkonto“. Ob ein Konto im Rahmen wirklich vorkommt, lässt sich erst
      mit den Bezeichnungslisten aus P3 prüfen (A36, mindestens 300 Konten je Rahmen). Das steht
      in den Grenzen, und AK77 ist für „unbekanntes Konto“ in P4 nur in dieser Form belegt.
    - **Kontoart je Feld** (`inventar.KONTOFELDER`): Sachkonto eines Bankkontos ist ein
      Bankkonto des Rahmens (`ist_bankkonto` bzw. eingerichtet über `mit_eingerichteten_konten`).
      Skontokonten und `standard_aufwand` sind Erfolgskonten (`art(...) is ERFOLG`). Ein Konto
      des anderen Rahmens fällt so auf, soweit seine Art dort abweicht: 3736 (SKR03 „Skonto
      erhalten“) ist unter SKR04 ein Bestandskonto. 8736 ist in beiden Rahmen ein Erfolgskonto und
      bleibt bis P3 unerkannt (Grenzen).
    - eine ausdrückliche `zahlung.auftraggeber.iban` gehört zu einem eigenen Bankkonto

    Querprüfungen sind beim Schreiben Fehler, aber **nur für gesetzte Werte** (neue Daten, Version
    oder Datei). Ein unpassender Standard wird Warnung: `Buchhaltung.skonto_erhalten` ist auch
    unter SKR04 mit SKR03-Konten vorbelegt (3736 dort ein Bestandskonto). Ein Fehler würde sonst
    jedes Speichern von `buchhaltung` unter SKR04 blockieren. In `pruefen` gelten Querprüfungen für
    Datei-Werte als Warnung („würde beim Speichern abgewiesen“), damit ein Update bestehende
    Installationen nicht rot macht.
17. **D17 — `WERT` als YAML-Skalar mit Vorrang für Text.** Erwartet das Modell an dieser Stelle
    `str`, gilt der Text wörtlich (`1200`, `0880`, `DE…` bleiben Text, `no` bleibt „no“). Sonst gilt
    der YAML-Wert. Listen und Zuordnungen gehen nur über `--datei` (A49).
18. **D18 — Der Abschnitt `llm` wirkt ab P4.** Neu sind das Modell `LlmEinstellungen` und
    `lade_llm`. Verdrahtet werden `auto_buchen_schwelle` (über `KlassifikationsEngine` in
    `zu_buchungssatz(auto_schwelle=…)`, nach der gegnerischen Prüfung, verhalten-2, auch an
    `kontiere_beleg`/`sachkonto_fuer_beleg(auto_schwelle=…)` und an `opos verbuchen`
    (`verbuche_belege(auto_schwelle=…)`); `buchung.mapper.AUTO_SCHWELLE` ist nur noch Standard,
    auch von `KlassifikationsEngine` und `LlmEinstellungen`) und Anbieter/Modell
    (`LLMEngine(model=…)`), `api_key` über
    D8. *Grund:* Heute gilt immer 0,95, und der Abschnitt ist toter Text. K3 für „Schwelle senken“
    (E6, AK100) schützte dann nichts. Die Beispielkonfiguration hat 0,95, der Golden-Test bleibt
    grün. Abweichende Werte in bestehenden Dateien **wirken ab jetzt**. Das steht im CHANGELOG und
    in `pruefen` als einmaliger Hinweis („llm.auto_buchen_schwelle 0,80 wirkt seit Baustein 10c“),
    solange keine Datenbank-Version besteht. `import` bekommt nur Modell und Lader (A44), die
    Wirkung bleibt wie heute: keine (Grenzen).
19. **D19 — Vier-Augen für Steuermeldungen ohne Migration.** `offene_freigabe(…, vier_augen=True)`
    verlangt zwei unverbrauchte Freigaben mit gleichem `inhalt_hash` von zwei verschiedenen
    Personen. Eine erfolgreiche Echt-Abgabe verbraucht **alle** Freigaben desselben Inhalts bis
    zur genutzten (Zeitpunkt ≤). Die Tabelle braucht so keine zweite `freigabe_id` (A125: „keine
    Migration“). **Die Verbrauchsregel gilt unabhängig vom Schalter** (Prüfbefund N15): Hinge sie
    an `vier_augen`, machte ein späteres Ausschalten die erste Freigabe eines schon abgegebenen
    Paars wieder „offen“, und dieselben Werte ließen sich ohne neue Freigabe noch einmal abgeben.
    Ohne Schalter ändert sich für den üblichen Ablauf nichts (eine Freigabe, eine Abgabe, AK100
    „wie bisher“). Neu ist nur, dass eine ältere, doppelte Freigabe derselben Werte mit verbraucht
    wird. Heute erlaubte sie eine zweite identische Abgabe ohne neue Freigabe. Das steht im
    CHANGELOG unter „Geändert“.
20. **D20 — Golden-Test vor dem Umbau.** Schritt 0 erzeugt aus dem **unveränderten** Code die
    Modelle aller Lader für vier Konfigurationen als JSON:
    - Beispielkonfiguration
    - SKR04 mit abweichendem WJ
    - leer
    - Einzelwerte

    Der Test ist grün, bevor ein Lader angefasst wird (Schutztest). Erlaubte Unterschiede stehen
    im Test: neue Felder mit Standard sowie `wirtschaftsjahr_beginn` nur nach Tag und Monat
    verglichen. Die Lader liefern verschiedene Typen (`lade_oss` bool, `lade_mandant` dict,
    `lade_eigene_firma` `Partnerdaten`, `lade_wirtschaftsjahr_beginn` Datum, `lade_firma` auf
    „leer“ einen Fehler). Darum serialisiert ein eigener Serialisierer `golden_lader.serialisiere`
    (Prüfbefund N13): Modell → `model_dump(mode="json", by_alias=True)`, Dataclass →
    `asdict`, Datum → ISO-Text, Fehler → `{"fehler": <Klasse>, "text": <Meldung ohne Pfad>}`,
    sonst der Wert. Der Golden-Test „leer“ bleibt nach P4 als Wächter über alle Standards (D6).
21. **D21 — Name der Gesellschaft ohne Registry beim Start aus ihrer Datenbank.** Mit Registry
    kommen die Namen aus den Einträgen der Registry (`gesellschaften[].name`, Betriebsabschnitt);
    `lade_eigene_firma` liest dort nur `ocr_erkenner(g)`, und das geschieht in einer gebundenen
    Anfrage. Ohne Registry liest `einzelne_gesellschaft` den Namen unter
    `mit_quelle(DatenbankQuelle(db), config)`. Damit folgt ein im Browser (P5) geänderter
    `mandant.name` nach dem Neustart. Ohne Datei oder Datenbank bleibt es beim Kürzel. Mit
    Registry bleibt der Name der Registry das Etikett des Betreibers. `pruefen` gibt einen Hinweis,
    wenn er vom `mandant.name` abweicht.
22. **D22 — Tresor-Bezug `<kuerzel>:<name>`** wie A48. Ohne Registry ist das Kürzel `standard`.
    Wer später auf eine Registry mit anderem Kürzel umzieht, setzt die Geheimnisse neu (Grenzen,
    Meldung von `pruefen`).
23. **D23 — „Datei weicht ab“ wird normalisiert verglichen.** Verglichen werden die
    Modell-Ausgaben, wo es ein Modell gibt (sonst die Normalform D9), ohne Betriebs-, Platzhalter-
    und Geheimfelder. Ein Abschnitt, der in der Datei fehlt, ist keine Abweichung. `serve` meldet
    beim Start nur Anzahl und Abschnittsnamen, nie Werte (A116). Weil der Vergleich die Modelle
    braucht, liegen `herkunft` und `abweichend` in `einstellungen/pruefung.py`, nicht im Leser
    (D1: der Leser importiert keine Fachmodule, Prüfbefund N4). Der Leser liefert nur
    `herkunft_roh` (Art, Version, Zeit, Person, `datei_hash`).
24. **D24 — Downgrade bricht mit Daten ab.** Die Migration lässt sich nur zurücknehmen, solange
    `einstellungen`, `einstellungsantraege` und `geheimnisse` leer sind. Sonst nennt die Meldung
    `accounti sicherung erstellen` als Weg, die Versionen sind Organisationsunterlagen (§ 147 AO).
    P4c ergänzt `einstellungen export`. Den Befehl gibt es erst ab P4c, die Migration kommt mit
    P4a (G-N5).
25. **D25 — Eine fehlende Datei ist ein leerer Startwert** (Prüfbefund H3). Heute endet fast jeder
    Lader an `pfad.is_file()`, bevor er etwas liest (`lade_firma` „Vorlage kopieren“,
    `lade_buchhaltung` Standards, ebenso `lade_elster`, `lade_versand`,
    `lade_aufgaben_einstellungen`, `lade_belegkanaele`, `abschluss._abschnitt`,
    `integrationen._abschnitt` …). Damit gälten bei fehlender Datei die Datenbank-Versionen nicht.
    Das widerspräche E5 (gilt auch bei anderem `--config`) und A71.3 („weder Datei- noch
    Datenbankwerte“) und verhinderte die Einrichtung im Container ohne Datei (P7). Darum:
    - `lies_abschnitt` liest eine fehlende Datei als `{}` (Festlegung, Platzhalter und
      Betriebsfelder gibt es dann nicht).
    - Die Wächter fallen aus allen Ladern weg, die Datenbank-Abschnitte lesen.
    - Meldungen wie „`<pfad>` fehlt — Vorlage … kopieren“ kommen nur noch, wenn
      `leser.quelle_vorhanden(pfad, name)` falsch ist, also weder Datei noch Version (bzw.
      Überlagerung) besteht. Der Wortlaut bleibt.
    - Betriebslader (`lade_auth`, `lade_server`, `lade_gesellschaften`) behalten ihr Verhalten.
26. **D26 — K2 für Felder, die bestimmen, wohin ein Zugang geht** (Prüfbefund H4). **Entschieden
    am 26.10.2026 wie vorgeschlagen** (Orchestrator; Offener Punkt 6). Das ist eine **Ergänzung von
    Anhang A der Spec**: Text im Doku-Baustein „Spec 10c, Anhang A“, eingetragen mit P4b. Anhang A
    macht nur Passwörter zu K2. Wer aber Host oder Verschlüsselung ändern darf, lenkt einen
    gespeicherten Zugang (Tresor, Geheimnis, `${VAR}`) an einen eigenen Server, ohne das Geheimnis
    je zu sehen:
    - IMAP: Passwort aus Tresor oder `${VAR}`, Host aus `belegkanaele.email[].host`
    - SMTP: `versand.smtp.passwort` bzw. Geheimnis, Host aus `versand.smtp.host`
    - Connector: `{zugang}` in den Kopfzeilen geht an `basis_url`
    - `llm.provider`/`llm.model` wirken ab D18 und bestimmen, wohin `llm.api_key` und die
      Bankumsätze gehen

    **K2 sind** (Feldnamen am Code geprüft: `erechnung/versand.py:62–66`,
    `belege/kanaele/einstellungen.py:63–66`, `belege/kanaele/json_http.py:108–113`):
    `versand.smtp.host|port|verschluesselung`, `belegkanaele.email[].host|port|verschluesselung`,
    `belegkanaele.connectoren[].basis_url|erlaubte_hosts|kopfzeilen`, `llm.provider|model`.
    `benutzer` bleibt K1, weil er nicht ändert, wohin das Geheimnis geht. `verschluesselung` kommt
    über den Vorschlag der Prüfung hinaus hinzu: `keine` schickte das Passwort im Klartext. In der
    CLI wirkt K2 nicht anders als K1 (D12: immer Code); die Stufe zählt ab P5 im Browser
    (Einmalcode bzw. Verwaltungsmodus).
    **Nicht übernommen** ist die Alternative der Gegenprüfung (G-N4), die Zielfelder eines Elements
    mit Zugang aus `${VAR}` wie Betriebsfelder zu behandeln. Sie widerspräche der Entscheidung (K2
    für alle Ziel-Host-Felder). Der Rest wird benannt: Im Verwaltungsmodus kann eine Person mit
    `VERWALTEN` und Einmalcode (bzw. im Verwaltungsmodus ab P5) einen Zugang des Betreibers aus
    `${VAR}` an einen eigenen Host lenken. Wer das
    ausschließen will, legt die Abschnitte in der Datei fest (`einstellungen.festgelegt: [versand,
    belegkanaele, llm]`). Das steht in den Grenzen und in `docs/betrieb.md`.
    **Nachtrag nach der gegnerischen Prüfung P4b (17.12.2026):** `liste.pfad` und `datei.pfad`
    eines Connectors lenkten den Zugang als absolute oder schema-relative URL ebenfalls an einen
    fremden Host (sicher-5). Sie bleiben K1, sind aber an `basis_url` gebunden: nur relativ,
    geprüft beim Speichern, in `pruefen` und beim Abruf. Nach demselben Gedanken — ein Feld, das
    bestimmt, wohin Geld geht oder wie Steuer berechnet wird — sind `elster.finanzamt` (Name und
    IBAN des Kreditors „Finanzamt“, fach-2) und die Steuersatz- und Lieferschwellenfelder
    `integrationen.ermaessigte_artikel` und `integrationen.eu_fernverkaeufe_sonstige` (fach-5)
    K2; Ergänzung von Anhang A mit Datum.
27. **D27 — Journalprüfung mit Teilständen** (Prüfbefund H2). `einstellung_geaendert` trägt nach
    A40 nur die geänderten Felder, als flache Punkt-Pfade (`{"rechnung.zahlungsziel_tage": 14}`),
    mit `objekt_id` = Abschnitt. `pruefung/journal._pruefe_verlauf` vergleicht heute den
    Vorher-Stand mit dem letzten Nachher-Stand über die Vereinigung der Schlüssel. Ab der zweiten
    Änderung an einem anderen Feld meldete `accounti journal pruefen` dann „an accounti vorbei
    geändert“. Für die Objekttypen in `journal.TEILSTAENDE = {"einstellung",
    "einstellungsantrag", "einstellungsstandard"}` (der letzte für D6) wird der Stand je Schlüssel fortgeschrieben (Nachher in den bisherigen
    Stand gemischt), und verglichen werden nur die Schlüssel des Vorher-Stands, die der bisherige
    Stand kennt. Eine echte Änderung an accounti vorbei fällt weiter auf, wenn ein späterer
    Eintrag dasselbe Feld mit anderem Vorher trägt. Die Hash-Kette je Abschnitt (D9) deckt den
    Rest.
28. **D28 — Drei PRs statt eines** (Prüfbefund M12). 18 Schritte über fast alle Module neben dem
    parallel laufenden P1 sind als ein PR schwer zu prüfen und zu mergen. Jeder Zwischenstand auf
    `main` muss sicher sein, also kommt das Schreiben erst mit allem, was es absichert:
    - **P4a Lesen** (Schritte 0–6): Golden-Test, alle drei Tabellen samt Migration und
      PostgreSQL-CI, Leser, Bindung in CLI und Web, Umbau aller Lader, neue Felder und Modelle
      (`llm` wirkt), Periodenwerte lesen. Ohne Schreibweg ist das Verhalten gleich (Golden). R2:
      Der Leser ist früh auf `main`, P5 und P7 bauen darauf. P1 liest keine YAML (P1-Plan B4,
      G-N9).
    - **P4b Schreiben** (Schritte 7–10, 12, 13, 16): Dienst, Validierung, Journal samt Prüfung
      (D27), Sperren, Stufen und Anträge, Geheimnisse, CLI, `pruefen`, Sicherung und
      Aufbewahrung. Sperren und Periodenwerte müssen vor dem ersten Schreibweg da sein, sonst
      wirkte `setzen elster.voranmeldungszeitraum` rückwirkend, und der Kontenrahmen ließe sich
      nach Buchungen wechseln. Darum weicht die Aufteilung vom Vorschlag der Prüfung ab, der
      Periodenwerte und Sperren erst in P4c sah.
    - **P4c Steuer-Vier-Augen, Export, Stichtag** (Schritte 11, 14, 15): `elster.vier_augen`
      (Feld, Stufen, Wirkung) kommt erst hier. So lässt sich der Schalter nicht vorher setzen, ohne
      dass er wirkt.

    Die Doku-Bausteine verteilen sich entsprechend (Abschnitt „Doku-Bausteine“, je Block
    vermerkt). Jeder PR durchläuft die gegnerische Prüfung.

---

## Schnittstelle (Fachfunktionen für CLI, P5 und P7)

```python
# einstellungen/leser.py — lesen; kein Import aus Fachmodulen
def lies_abschnitt(pfad: str | Path, name: str) -> dict[str, Any]   # wirksam nach E2 (ohne DB-Geheimnisse, ohne ${…} aus der DB);
                                                                     # fehlende Datei = {} (D25)
def quelle_vorhanden(pfad: str | Path, name: str) -> bool           # Datei-Abschnitt oder Version/Überlagerung vorhanden (D25)
def lies_datei(pfad: str | Path) -> dict[str, Any]                  # ganze Datei, Inhalts-Hash-Cache, Kopie (Registry, Export)
def geheimnis(name: str) -> str | None                              # nur Verbrauchsstellen (D8); Tresor-Bezug <kuerzel>:<name>
def herkunft_roh(pfad: str | Path, name: str) -> HerkunftRoh        # art: datenbank|datei|standard|festgelegt|betrieb,
                                                                     # version, erstellt_am, person, datei_hash (D23)
@contextmanager pruefmodus() -> Iterator[None] ; def im_pruefmodus() -> bool   # fehlender ${VAR} wirft nicht (D16)
def parse_text(text: str, *, grenze: int = 64 * 1024) -> Any        # safe_load, ohne Anker/Aliase, Zeile/Spalte im Fehler
@contextmanager neuer_stand(*, web: bool = False) -> Iterator[Stand]
@contextmanager mit_quelle(quelle: Quelle | None, konfiguration: Path | None = None,
                           stichtag: datetime | None = None) -> Iterator[Stand]
@contextmanager ueberlagert(abschnitte: Mapping[str, dict[str, Any]]) -> Iterator[None]
class DatenbankQuelle:  # url oder engine; legt keine SQLite-Datei an; ohne Tabelle: leer
    def schnappschuss(self, stichtag: datetime | None = None) -> Schnappschuss
class Stand:
    def binde(self, quelle: Quelle, konfiguration: Path | None = None, *, streng: bool = False,
              kuerzel: str | None = None, sofort: bool = True) -> None
              # sofort: Schnappschuss beim Binden (CLI, D3); Web sofort=False (D4, sicher-3)

# einstellungen/dienst.py — in der Sitzung des Aufrufers (flush, nie commit); Aufrufer committet
@dataclass(frozen=True)
class Bestaetigung:
    k2: bool
    verfahren: Literal["einmalcode", "verwaltungsmodus", "ohne_benutzer"]
@dataclass(frozen=True)
class Aenderung:
    abschnitt: str
    daten: dict[str, Any]
    erwartete_version: int   # 0 = noch keine
def speichere(s, pfad, aenderungen, *, person, grund, quelle, bestaetigung,
              berechtigte: Callable[[Recht], int | None], jetzt=None) -> Ergebnis
    # Ergebnis(versionen, antrag, meldepflichtig: list[str], hinweise: list[str])
def setze_feld(s, pfad, ziel: str, wert: Any, **kw) -> Ergebnis              # "mandant.rechnung.zahlungsziel_tage"
def setze_periodenwert(s, pfad, ziel: str, ab: str, wert: Any, **kw) -> Ergebnis
def setze_abschnitt(s, pfad, abschnitt: str, daten: dict, **kw) -> Ergebnis  # --datei / Experten-Ansicht (P5)
def uebernehme_aus_datei(s, pfad, abschnitte: list[str] | None, **kw) -> Ergebnis
def bestaetige_antrag(s, pfad, antrag_id, *, person, jetzt=None) -> Ergebnis
def lehne_antrag_ab(s, antrag_id, *, person, grund, jetzt=None) -> Antrag
def halte_standards_fest(s, *, jetzt=None) -> list[str]   # D6: Journal einstellung_standards, geänderte Abschnitte
def setze_geheimnis(s, kuerzel, name, wert, *, person, schluessel, jetzt=None) -> GeheimnisInfo
def entferne_geheimnis(s, name, *, person, grund, jetzt=None) -> None
def wirksam(pfad, abschnitt) -> dict[str, Any]          # für Anzeigen: Geheimfelder als Markierung
# Fehler (alle KonfigurationError, mit .feld und .meldung ohne CLI-Optionen):
# KonfliktError(abschnitt, erwartet, aktuell, von, am) · FestgelegtError · BetriebsfeldError
# PlatzhalterError · GeheimnisImKlartextError · GesperrtError(feld, zeitraum, grund)
# BestaetigungNoetig(stufe) · ValidierungError(fehler: list[Feldfehler]) · AntragError

# einstellungen/pruefung.py · stufen.py · perioden.py · verlauf.py · export.py
def validiere(s, pfad, abschnitte: Mapping[str, dict]) -> Pruefergebnis   # fehler, hinweise, fehlend, vollstaendig je Abschnitt (D16)
def unbekannte_felder(abschnitt: str, daten: dict) -> list[Feldfehler]     # gegen inventar.MODELL (D16, M4)
def herkunft(pfad, name) -> Herkunft                                       # herkunft_roh + abweichend, datei_geaendert (D23)
def abweichungen(pfad) -> list[str]                                         # Abschnittsnamen für die Startmeldung von serve (Schritt 13)
def standards() -> dict[str, Any]                                           # Lader auf leerem Stand, SKR03 und SKR04, Normalform (D6)
def pruefe_alles(s, pfad, *, berechtigte=None) -> list[Befund]             # stufe fehler|warnung|hinweis, abschnitt, text
def stufe(abschnitt, alt_wirksam, neu_wirksam, kontrollen) -> Bewertung    # K1|K2|K3, felder, kontrolle, recht
def wert_fuer(feldwert, zeitraum) -> Any ; def setze_ab(feldwert, ab, wert) -> Any
def pruefe_sperren(s, pfad, alt, neu) -> list[GesperrtError]
def verlauf(s, abschnitt=None, *, bis: datetime | None = None) -> list[Versionsdiff]   # Feld, alt → neu, ohne Geheimnisse
def exportiere(s, pfad) -> str

# elster/freigabe.py (9, ergänzt)
def gib_frei(session, v, von, jetzt=None, *, vier_augen: bool = False) -> Freigabe
def offene_freigabe(session, art, zeitraum, daten, *, vier_augen: bool = False) -> Freigabe
def stand_der_freigaben(session, art, zeitraum, daten) -> FreigabeStand   # personen, fehlt_zweite (für P2)

# pruefung/verfahrensdoku.py (7, ergänzt): erzeuge(s, config, *, db_url, archiv, stand, …) — `stand` ist der Stichtag (N2)
# pruefung/journal.py (7, ergänzt): TEILSTAENDE = {"einstellung", "einstellungsantrag", "einstellungsstandard"} (D27, D6)
```

---

## Aufgaben

> **PR P4a „Lesen“: Schritte 0–6** (D28). Danach Schritt 17 für P4a (Doku, Prüfläufe,
> gegnerische Prüfung), Merge, dann P4b.

### Schritt 0 — Abzweigen, Grundlage prüfen, Golden-Test · P4a

- [x] **Abzweigen und lesen**: `main` mit 10b-1 und allen `fix/gesamttest-*`; `alembic heads`
  zeigt genau einen Kopf (notieren: `<kopf>`), `db.SCHEMA_STAND == <kopf>`. Die Signaturen aus
  „Was P4 vorfindet“ gegenlesen (vor allem `lade_buchhaltung`, `lade_abschluss`,
  `lade_wirtschaftsjahr_beginn`, `Dienste`, `angemeldet`, `api_zugang`, `richte_kontext_ein`).
- [x] **Golden-Daten erzeugen** (D20): `tests/werkzeuge/golden_lader.py` ruft für jede
  Konfiguration in `tests/daten/lader_golden/` (`beispiel` = `config/accounti.example.yaml`,
  `skr04_abweichend.yaml`, `leer.yaml`, `einzelwerte.yaml`) jeden Lader aus
  `GOLDEN_LADER` auf und schreibt `serialisiere(ergebnis)` (D20: Modelle, bool, dict,
  `Partnerdaten`, Datum, Fehler) nach `tests/daten/lader_golden/<konfig>.json`. Das geschieht
  **einmal auf dem unveränderten Code**. Die JSON-Dateien werden eingecheckt. *Test*
  `tests/test_lader_golden.py::test_lader_wie_vor_10c[<konfig>-<lader>]`, mit `ERLAUBT`: neue
  Felder mit Standard, `wirtschaftsjahr_beginn` nur nach (Monat, Tag), umbenannte Rohfelder über
  ihren Alias (D14). Dazu `::test_serialisierer_kennt_jeden_rueckgabetyp`. Grün auf dem alten
  Code, Commit „Golden-Test der Lader (Schutz für P4)“. Ändert ein Commit auf `main` nach dem
  Abzweigen Lader oder Konfiguration, werden die Golden-Daten beim Rebase aus `main` ohne P4 neu
  erzeugt (eigener Worktree), und der Unterschied steht im PR (G-N8).
  *Umgesetzt:* Kopf `1dd2f6b7c6c8` = `SCHEMA_STAND` (siehe „Umsetzung P4a“). `GOLDEN_LADER`
  umfasst 28 Lader (alle öffentlichen Lader der Gesellschaftskonfiguration samt
  `gewinnermittlung_angegeben`, `sachkontenlaenge`, `lade_datev_mandant` zum 31.03.2026);
  `lade_korrekturumgebung` fehlt mit Grund (nur zusammengesetzt). Fest belegte Umgebung
  (`feste_umgebung`), Pfade als `<pfad>`/`<ordner>`. `ERLAUBT` zusätzlich: eine
  Fehlermeldung darf ergänzt werden (gleiche Klasse, alter Text enthalten; für den Verweis
  „Einstellungen › Firma & Steuern“ aus Schritt 4). Neue Felder trägt `NEUE_FELDER` je
  Lader mit Standard ein (Schritt 5).

### Schritt 1 — Tabellen, Schutz, Migration · P4a

- [x] **Tabellen und Modelle** (`db/tabellen_einstellungen.py`, `models/einstellungen.py`,
  `db/repo_einstellungen.py`):
  - **`einstellungen`:** `id` Integer PK, `abschnitt` String(40) indiziert, `version` Integer,
    `UniqueConstraint(abschnitt, version)`, `daten` Text (kanonisches JSON), `schema_version`
    Integer, `vollstaendig` Boolean, `fehlend` Text (JSON-Liste), `person` String(100), `grund`
    String(500), `quelle` String(20) (`browser|cli|assistent|datei_uebernahme|antrag`),
    `antrag_id` Integer nullable, `datei_hash` String(64) nullable, `erstellt_am` DateTime,
    `hash` String(64) unique, `vorgaenger_hash` String(64). Hash nach D9 (ohne `id`, `hash`).
  - **`einstellungsantraege`:** `id`, `aenderungen` (JSON: Abschnitt, Basisversion, Daten),
    `inhalt_hash` String(64) (D9), `grund`, `antragsteller`, `erstellt_am`, `gueltig_bis`, `kontrolle`
    (`zahlung.vier_augen|elster.vier_augen`), `recht`, `felder` (JSON), `status`
    (`offen|bestaetigt|abgelehnt|abgelaufen|veraltet`), `entschieden_von`, `entschieden_am`,
    `entscheidungsgrund`, `versionen` (JSON).
  - **`geheimnisse`:** `id`, `name` String(100) unique, `chiffrat` Text, `gesetzt_am`,
    `gesetzt_von`.
  - **Repository:** `neueste_versionen(s) -> dict[str, int]`, `lade_version(s, abschnitt,
    version)`, `lade_versionen(s, abschnitt=None, bis=None)`, `fuege_version_an(s, …)`
    (berechnet Hash und Vorgänger, unter `journal.schreibsperre`), `lade_antraege`,
    `lade_geheimnisse` (nur Name, gesetzt_am/von), `lade_chiffrate(s)`.

  *Tests zuerst* in `tests/test_einstellungen_tabellen.py`:
  - `::test_version_nur_anfuegen_orm` (`UnveraenderbarError` bei Ändern und Löschen)
  - `::test_version_nur_anfuegen_rohes_sql_sqlite` (Trigger)
  - `::test_massenaenderung_gesperrt` (`session.execute(update(...))`, `bulk_*`; `db.GESCHUETZT`)
  - `::test_versionen_je_abschnitt_fortlaufend`
  - `::test_doppelte_version_scheitert` (Unique)
  - `::test_hash_kette_je_abschnitt`
  - `::test_hash_gleich_unter_sqlite_und_postgresql` (`@mit_postgresql`: dieselbe Zeile ergibt
    denselben Hash; `erstellt_am` mit Mikrosekunden, `Decimal` und Datum in `daten`)
  - `::test_hash_ohne_id` (gleiche Zeile mit anderer `id` → gleicher Hash)
  - `::test_antrag_status_nur_aus_offen`
  - `::test_antrag_nicht_loeschbar`
  - `::test_geheimnis_name_eindeutig`

  Rot; Umsetzung; grün.
- [x] **Schutz für SQLite und PostgreSQL** (`db/schutz.py`: `nur_anfuegen_sql(tabelle, text,
  dialekt) -> list[str]`, PG-Funktion `accounti_nur_anfuegen()`; `after_create` an
  `einstellungen`). *Tests* `tests/test_einstellungen_tabellen.py::test_trigger_postgresql`
  (`@mit_postgresql`: `UPDATE`, `DELETE`, `TRUNCATE` scheitern mit „ist unveränderbar“, `INSERT`
  geht) und `::test_trigger_nach_init_db_postgresql` (Weg über `create_all`). Lokal mit
  `ACCOUNTI_TEST_PG` (postgres:16 im Wegwerf-Container).
- [x] **PostgreSQL in der CI** (Prüfbefund M11; AK25 sonst nur von Hand belegt):
  `.github/workflows/ci.yaml` bekommt einen Job `postgresql` (Python 3.12) mit
  `services: postgres` (Abbild `postgres:16.<n>`, genau gepinnt; beim Abzweigen die neueste
  Unterversion nehmen, die mindestens zwei Wochen alt ist), `POSTGRES_PASSWORD` nur für die CI,
  Healthcheck `pg_isready`, und `ACCOUNTI_TEST_PG=postgresql+psycopg://postgres:…@127.0.0.1:5432/postgres`.
  Schritte: Checkout, Python, `pip install -e ".[dev,fints]"` wie im Job `test`, dann `pytest`
  ganz, damit auch die bestehenden `@mit_postgresql`-Tests aus 7, 10a und den Gesamttest-Paketen
  laufen. **Ausdrücklich ohne** Tesseract, Prüfwerkzeuge und `ACCOUNTI_PRUEFWERKZEUGE_PFLICHT`
  (G-N6). Diese Tests überspringen dort (`skipif` auf `tesseract` bzw. auf den Prüfer ohne
  Pflicht-Variable, `tests/test_belege_ocr.py:49`, `tests/test_erechnung_kosit_pruefer.py:20`) und
  laufen im Job `test`, ebenso ruff, mypy und Coverage. Ein Kommentar im Job sagt das. `psycopg`
  ist schon Abhängigkeit, eine Python-Abhängigkeit kommt nicht hinzu. Scheitert ein bestehender PostgreSQL-Test, wird er in einem eigenen Commit
  behoben oder mit Befund im PR genannt, nicht still übersprungen. Ohne den Dienst (lokal)
  überspringen die Tests wie bisher.
- [x] **Migration** `alembic/versions/<rev>_add_einstellungen.py` mit `down_revision = "<kopf>"`
  nach dem Muster `ddc9a184ddb4`:
  - vorhandene Tabellen übernehmen (`init_db` kann sie schon angelegt haben)
  - Trigger je Dialekt mit `IF NOT EXISTS` bzw. `CREATE OR REPLACE`
  - Downgrade bricht mit Zeilen ab (D24, Meldung nach G-N5)
  - `db.SCHEMA_STAND = "<rev>"`

  *Tests* `tests/test_migration_einstellungen.py`. Alle hängen an der eigenen Konstante
  `REV = "<rev>"` und an `VOR = ScriptDirectory.from_config(…).get_revision(REV).down_revision`,
  nie an `downgrade -1`, `get_current_head()` oder „`<rev>` (head)“ (G-M1). So bleiben sie grün,
  wenn P1 oder ein späterer Branch sich daran kettet:
  - `::test_ein_kopf` (genau ein Kopf, Kopf == `db.SCHEMA_STAND`, `REV` steht in der Kette
    `… → VOR → REV`)
  - `::test_upgrade_auf_bestand` (Datenbank auf `VOR` mit Buchungen → `db upgrade` → Tabellen und
    Trigger da)
  - `::test_migration_uebernimmt_was_init_db_anlegte`
  - `::test_downgrade_leer_und_wieder_hinauf` (Downgrade auf `VOR`)
  - `::test_downgrade_mit_versionen_bricht_ab` (Downgrade auf `VOR`; Meldung nennt
    `accounti sicherung erstellen`)
  - `::test_db_upgrade_leitet_stand_ab` (Paket A: Datenbank ohne Vermerk mit den neuen Tabellen →
    abgeleiteter Stand stimmt)

  Dazu `tests/test_db_upgrade.py` (Paket A) mit `SCHEMA_STAND` grün. Alembic als Unterprozess mit
  `ACCOUNTI_DB` wie `tests/test_migration_belegvollstaendigkeit.py`.
- [x] **Kopfabhängige Migrationstests umstellen** (G-M1, **Pflicht vor dem Migrations-Commit**).
  Auf dem Abzweigpunkt `git grep -n -E '"downgrade", *"-1"|get_current_head|\(head\)' tests/`
  ausführen. Jeden Treffer, der eine bestimmte Migration meint, auf feste Revisionen umstellen:
  Upgrade bis zur eigenen Revision des Tests, Downgrade auf deren `down_revision`. Prüfungen wie
  `count("(head)") == 1` bleiben. Stand 26.10.2026:
  - `tests/test_db_upgrade.py:201, 227, 280, 289` (Paket A, `6d38d11fc348`). 227 und 280 erwarten
    „Downgrade abgebrochen … erp“ und würden mit P4 als Kopf rot, 201 und 289 prüften still die
    falsche Migration.
  - `gt-abschluss` `tests/test_migration_anlagen_buchung.py:35` (`downgrade -1` vor
    `buchung_id`).
  - `web-oberflaeche` `tests/test_migration_web.py:89, 92` (`SPRACHE` als Kopf) und `:134, 137`
    (zweimal `downgrade -1`).

  Was ein Branch bis zum Abzweigen schon umgestellt hat, entfällt. Die Liste steht im PR. Ist P1
  vorher gemergt, gehören dessen Tests dazu (`KOPF = get_current_head()` im P1-Plan, Schritt 3
  „Vorlieben am Benutzer“; Offener Punkt 8).

  *Umgesetzt (Schritt 1):*
  - Revision `83dfa5750c7f` (`REV`) an `1dd2f6b7c6c8` (P1), `SCHEMA_STAND = "83dfa5750c7f"`.
  - Kopf-Tests: Auf dem Abzweigpunkt findet der `git grep` nur erlaubte Zählungen
    (`count("(head)") == 1`) und den Wächter `tests/test_migration_regeln.py`, den P1
    mitgebracht hat. Alle oben genannten Stellen sind auf `main` schon umgestellt, auch die
    P1-Tests (`VORLIEBEN` fest, `VOR` aus dem `ScriptDirectory`). Umzustellen war nichts;
    mit `REV` als Kopf grün: `test_db_upgrade.py`, `test_migration_web.py`,
    `test_api_schema.py`, `test_migration_{belegvollstaendigkeit,steuerkennzeichen,
    verrechnungen,anlagen_buchung,regeln}.py` (SQLite und PostgreSQL).
  - **Abweichung:** Auch `einstellungsantraege` steht in `db.GESCHUETZT`. Sonst ginge ein
    Massen-`UPDATE` über die Sitzung an der ORM-Sperre „nur aus offen“ vorbei.
  - Trigger-Text „Die Einstellungsversion ist unveränderbar“ (SQLite `RAISE(ABORT)`,
    PostgreSQL `RAISE EXCEPTION '% ist unveränderbar', TG_ARGV[0]`). Trigger unter
    PostgreSQL: `einstellungen_nur_anfuegen` (UPDATE/DELETE je Zeile),
    `einstellungen_nicht_leeren` (TRUNCATE). Die Migration nimmt die Anweisungen aus
    `db/schutz.py`; das Downgrade entfernt die Funktion nur, wenn kein Trigger sie mehr
    nutzt.
  - **Nach der gegnerischen Prüfung (db-1, db-2, tests-5):** dritter SQLite-Trigger
    `einstellungen_kein_ersetzen` gegen `REPLACE INTO` (D10). Tests
    `test_einstellungen_tabellen.py::test_version_nur_anfuegen_rohes_sql_sqlite` (REPLACE über
    `id`, `(abschnitt, version)`, `hash`, Upsert), `::test_ersetzen_sperre_kennt_jeden_eindeutigen_schluessel`,
    PostgreSQL mit Upsert und MERGE; `test_migration_einstellungen.py::test_migration_nutzt_die_werte_der_tabelle`,
    `::test_db_upgrade_nach_init_db_leitet_rev_ab`; `pruefe_kette` mit
    `::test_kette_findet_eine_an_accounti_vorbei_geaenderte_version` und `::test_kette_findet_eine_luecke`.
  - Zusätzlich im Repository: `pruefe_kette(s)` (Lücke, falscher Vorgänger, veränderte
    Zeile je Abschnitt) und `zeilenhash`/`versionshash`; `normalform` liegt in
    `einstellungen/leser.py` (ohne Fachimporte), `einstellungen.normalform` reicht sie weiter.
  - CI-Job `postgresql` mit `postgres:16.15` (veröffentlicht am 13.08.2026; 16.16 gibt es
    am 04.11.2026 noch nicht), `ACCOUNTI_TEST_PG` auf den Dienst, `pytest` ganz.

### Schritt 2 — Abschnittsleser und Inventar · P4a

- [x] **Inventar als Daten** (`einstellungen/inventar.py`):
  - `ABSCHNITTE` (Name → `AbschnittInfo(ziel: "db"|"datei"|"nur_db", schema_version,
    unvollstaendig_erlaubt)`) für die Abschnitte aus Anhang A und `einrichtung`
  - `BETRIEBSABSCHNITTE`, `BETRIEBSFELDER`, Markierung `Betriebsfeld[...]`, `KEIN_BETRIEBSFELD`
    mit Grund (D7)
  - `GEHEIMFELDER` (D8, mit Prüffunktion je Name, z. B. URL-Form)
  - `PERIODENFELDER` (Feld → `"jahr"|"quartal"|"wirtschaftsjahr"`)
  - `KONTOFELDER` (Pfadmuster → `"sachkonto"|"bankkonto"|"erfolgskonto"`)
  - `MELDEPFLICHTIG` (A60 für P5)
  - `MODELL` (Abschnitt → Modell als Punktname, erst in `pruefung.py` aufgelöst; D16, M4)
  - `UMZUG` (`{"mandant.kontenrahmen": "buchhaltung.kontenrahmen"}`; D16, G-M2)
  - `LADER` (Lader → gelesene Abschnitte, **auch mittelbar**; wird in Schritt 4 gefüllt)

  *Tests* `tests/test_einstellungen_inventar.py`:
  - `::test_jeder_abschnitt_der_vorlage_ist_bekannt` (jeder Abschnitt von
    `config/accounti.example.yaml` steht in `ABSCHNITTE` oder `BETRIEBSABSCHNITTE`)
  - `::test_betriebsfelder_markiert_und_gelistet` (Strukturtest über alle Lader-Modelle und die
    Modelle der Connector-Typen: Markierung ⇔ `BETRIEBSFELDER`; Feld vom Typ `Path` oder mit
    Pfadnamen ohne Markierung nur mit Grund in `KEIN_BETRIEBSFELD`; D7, N11)
  - `::test_geheimfelder_haben_eine_verbrauchsstelle` (Liste gegen die vier Stellen)
- [x] **Leser** (`einstellungen/leser.py`):
  - **Datei-Cache** (Prüfbefund M7): Die Datei wird bei jedem ersten Lesen in einem Stand als
    Bytes gelesen (klein, eine Systemabfrage). Gecacht wird nur das Parsen, Schlüssel ist der
    SHA-256 des Inhalts → geparste Datei; Rückgabe als tiefe Kopie. Eine gleich lange Änderung
    im selben Zeitstempel-Takt (SKR03 → SKR04 im Test) kann so nicht alt bleiben. Dieser Hash der
    ganzen Datei ist nur der Cache-Schlüssel. `datei_hash` (D9) ist der Hash des normalisierten
    Abschnitts, sonst warnten `pruefen` und `serve` bei jeder Änderung an einem Kommentar oder
    einem anderen Abschnitt (G-N2). Ein Stand **heftet** jede Datei beim ersten Lesen an, damit A54
    auch bei einer Dateiänderung mitten im Befehl gilt. Fehlt die Datei, heftet der Stand `{}`
    an (D25).
  - **`DatenbankQuelle.schnappschuss`:** eine Abfrage je Abschnitt nach der neuesten Version bis
    zum Stichtag, mit `version` **und** `hash` der Zeile. Zeilen werden nur dort nachgeladen, wo
    sich der Zeilen-`hash` gegenüber dem Prozess-Cache (Schlüssel `datenbank_schluessel(url)`,
    Abschnitt, `hash`) geändert hat. Mit (url, Abschnitt, Version) als Schlüssel lieferte ein
    laufendes `serve` alte Inhalte, wenn unter derselben URL eine Datenbank neu angelegt wird,
    etwa bei einer Wiederherstellung (G-N7).
    Dazu kommen die Chiffrate der Geheimnisse (nur Name und Chiffrat, für `geheimnis()` ohne
    zweite Verbindung). Alles geschieht in **einer kurzen Lesetransaktion**
    (`with engine.connect() as c:`), danach ist die Verbindung geschlossen; der Schnappschuss
    liegt im Speicher (Prüfbefund N10). Eine offene SQLite-Lesetransaktion blockierte sonst das
    Commit des Befehls. Der Prozess-Cache ist durch ein `threading.Lock` geschützt (Web:
    Anfragen im Threadpool).
  - **Datenbank fehlt oder ist leer:** SQLite-Datei fehlt → leerer Schnappschuss, **ohne** die
    Datei anzulegen. Tabelle fehlt (Schema vor P4) → leer. Datenbank nicht erreichbar → der Stand
    merkt sich den Fehler, und das erste Lesen eines Datenbank-Abschnitts scheitert mit
    `EinstellungenNichtLesbar`, statt still die Datei zu nehmen (fail-closed).
  - **Vorrang in `lies_abschnitt`:**
    1. Betriebsabschnitt → Datei.
    2. `einstellungen.quelle: datei` oder `name in einstellungen.festgelegt` → Datei.
    3. Version im Schnappschuss → Daten. Dann Blätter mit `${` aus der Datenbank durch das
       Platzhalterblatt der Datei an demselben Pfad ersetzen oder entfernen (D7, „`${…}` nur aus
       der Datei“), Betriebsfelder der Version entfernen, danach Betriebsfelder und
       Platzhalterblätter aus der Datei darüberlegen (G-N3). Postfächer und Connectoren werden
       über ihren `name` zugeordnet.
    4. Datei-Abschnitt (fehlende Datei: `{}`, D25).
    5. `{}` (der Lader nimmt die Standards).
  - **`nur_db`-Abschnitte** (`einrichtung`) lesen nie die Datei.
  - **`ueberlagert`** legt einen abgeleiteten Schnappschuss an, in dem die genannten Abschnitte
    wie Versionen wirken, also auch mit Betriebs- und Platzhalterfeldern und denselben Regeln für
    `${`.
  - **`pruefmodus`** (D16): Kontextvariable; `im_pruefmodus()` fragen `_ersetze_variablen`
    (`erechnung/versand.py`, auch von `aufgaben` genutzt) und `loese_auf`
    (`belege/kanaele/einstellungen.py`). Ein fehlender `${VAR}` bleibt dann als Text stehen.
  - **`parse_text`:** `yaml.safe_load` mit Grenze 64 KB. `AnchorToken`/`AliasToken` aus
    `yaml.scan` werden abgewiesen. Der Fehler nennt Zeile und Spalte.
  - **Pilot-Lader** (Prüfbefund M9, damit die Tests in Schritt 3 echte Lader haben):
    `lade_buchhaltung` (mit Fallback `mandant.kontenrahmen` aus Paket A) und `lade_elster` lesen
    schon hier über `lies_abschnitt`, ohne `is_file`-Wächter (D25). Der Golden-Test bleibt grün.

  *Tests zuerst* in `tests/test_einstellungen_leser.py` (AK76, A41, A42, A54):
  - `::test_ohne_stand_nur_datei` (E5)
  - `::test_datenbank_schlaegt_datei`
  - `::test_ohne_beides_gilt_der_standard`
  - `::test_festgelegter_abschnitt_nimmt_die_datei_trotz_version`
  - `::test_quelle_datei_fuer_alle`
  - `::test_umgebung_schlaegt_alles` (`versand.absender: ${VERSAND_ABSENDER}` in der Datei, Version mit
    anderem Absender → `lies_abschnitt` liefert den Platzhalter der Datei; den aufgelösten Wert
    über `lade_versand` prüft Schritt 4)
  - `::test_platzhalter_aus_der_datenbank_wird_nicht_weitergegeben` (Version mit `betreff: "x
    ${HOME}"` → Blatt entfällt; Version mit `smtp.passwort: ${SMTP_PASS}` und gleichem Blatt in
    der Datei → Blatt der Datei; H1)
  - `::test_fehlende_datei_ist_leer_versionen_gelten` (Pfad existiert nicht, Version von
    `buchhaltung` → `lade_buchhaltung` liefert den Datenbank-Wert; `quelle_vorhanden` ohne beides
    falsch; D25)
  - `::test_pilot_lader_lesen_ueber_den_leser` (`lade_buchhaltung`, `lade_elster` unter
    `mit_quelle` mit Version)
  - `::test_pruefmodus_fehlende_variable_bleibt_text`
  - `::test_betriebsfeld_kommt_aus_der_datei` (`elster.eric.bibliothek`, `pruefung.archiv`, Postfach
    `ca_datei` je Name)
  - `::test_betriebsabschnitt_nie_aus_der_datenbank`
  - `::test_nur_db_abschnitt_ignoriert_die_datei`
  - `::test_schnappschuss_bleibt_in_der_anfrage` (zwei Lesevorgänge, dazwischen neue Version → beide
    alt)
  - `::test_datei_aenderung_im_stand_unsichtbar`
  - `::test_cache_liest_neu_nach_gleich_langer_aenderung` (SKR03 → SKR04, `os.utime` auf den alten
    Zeitstempel → neuer Stand sieht SKR04; M7)
  - `::test_datei_hash_nur_ueber_den_abschnitt` (Kommentar bzw. anderer Abschnitt geändert →
    `herkunft_roh(…).datei_hash` gleich; G-N2)
  - `::test_cache_erkennt_neu_angelegte_datenbank` (SQLite-Datei mit Version 1 lesen, Datei löschen,
    unter derselben URL neu anlegen, Version 1 mit anderem Inhalt → neuer Stand sieht den neuen
    Inhalt; G-N7)
  - `::test_betriebsfeld_der_version_gilt_nie` (rohe Version mit `pruefung.archiv`, Datei ohne →
    Standard; G-N3, A42)
  - `::test_rueckgabe_ist_eine_kopie`
  - `::test_schnappschuss_haelt_keine_verbindung` (nach `binde` hält eine zweite Sitzung `BEGIN
    EXCLUSIVE` und committet ohne Warten; N10)
  - `::test_prozess_cache_unter_threads` (acht Threads lesen gleichzeitig, ein Ergebnis)
  - `::test_stichtag_nimmt_die_damals_gueltige_version`
  - `::test_ueberlagert_wirkt_nur_im_block`
  - `::test_keine_neue_sqlite_datei`
  - `::test_ohne_tabelle_wie_datei`
  - `::test_nicht_erreichbar_fail_closed`
  - `::test_parse_text_grenze_anker_zeile_spalte`

  *Umgesetzt (Schritt 2), Abweichungen und Ergänzungen:*
  - **`KonfigurationError` liegt jetzt in `einstellungen/leser.py`**; `konfiguration.py`
    führt ihn weiter (`from … import KonfigurationError as KonfigurationError`, dieselbe
    Klasse). Der Leser meldet kaputtes YAML, fremde Kodierung, eine unlesbare Datei und
    einen Abschnitt, der keine Zuordnung ist, als `KonfigurationError` (Texte wie
    `konfiguration.lies_yaml`), darf aber `konfiguration.py` nicht importieren (D1, kein
    Zyklus: `konfiguration` importiert den Leser).
  - `EinstellungsquelleFehlt` und `EinstellungenNichtLesbar` sind `RuntimeError`, keine
    `KonfigurationError`: Routen und Befehle fangen `KonfigurationError` und zeigten sonst
    eine Meldung statt der 500 (D5). Die Meldungen nennen keinen Pfad und keine URL.
  - **Abschnitt keine Zuordnung** (`kasse: 5`): `lies_abschnitt` bricht mit „Abschnitt
    'kasse' muss eine Zuordnung sein“ ab (bisher je Lader verschieden: übergangen,
    Pydantic-Fehler oder dieselbe Meldung). `mandant: null` gilt als fehlend.
  - **Fehlende Datei** (D25) wirkt schon bei den Piloten: `lade_elster` auf einen
    fehlenden Pfad liefert jetzt dasselbe wie auf eine leere Datei (mit den OSS-Konten aus
    den Standards von `integrationen`); `tests/test_elster_konfiguration.py::
    test_ohne_datei_und_ohne_abschnitt_gelten_standards` ist darauf angepasst.
  - **Anker, Aliase und 64 KB** prüft nur `parse_text` (Eingaben über CLI und später den
    Browser). Die Datei des Betreibers liest `lies_datei` wie bisher mit `yaml.safe_load`;
    sonst bräche ein Update bestehende Dateien mit Ankern. Die Größe der Normalform beim
    Übernehmen aus der Datei prüft P4b (Offener Punkt 9).
  - `herkunft_roh` liefert zusätzlich `version_datei_hash` (der `datei_hash` der Version),
    damit `pruefung.herkunft` „Datei nach der letzten Version geändert“ ohne zweite
    Abfrage erkennt; `datei_hash` ist der Hash des Datei-Abschnitts jetzt.
  - Neu im Leser: `abschnitt_hash(daten)` (D9), `binde_gesellschaft` (Schritt 3),
    `aktueller_stand`/`setze_stand`/`ruecksetzen` (Middleware), `Stand.ersatz` und
    `Stand.fremde_pfade` (D3, D5). `neuer_stand(web=…, ersatz=…, fremde_pfade=…)`.
    `mit_quelle(…, konfiguration)` bindet streng (nur diese Datei).
  - Der Schnappschuss liest per SQL ohne die Tabellenmodule (eine Abfrage für die neueste
    Version je Abschnitt, Zeilen nur bei unbekanntem Hash, dazu die Chiffrate) und hält
    die Verbindung nur für diese Lesetransaktion (URL: eigene Engine ohne Pool). Nach der
    gegnerischen Prüfung (sicher-5, verhalten-5): Eine URL mit ungültigem Port (`ValueError`)
    gilt wie eine nicht lesbare Datenbank (Schlüssel `ungueltig:…`, Fehler im Schnappschuss,
    Meldung ohne Passwort); kaputtes YAML einer Datei meldet nur Zeile, Spalte und Problem
    (`leser._yaml_fehler`, wie `parse_text`), nie den Ausschnitt der Zeile.
  - Markiert mit `Betriebsfeld[...]`: `ElsterEinstellungen.eric`,
    `PruefEinstellungen.archiv|kontenrahmen_datei`, `WebhookEinstellungen.host|port`,
    `EmailPostfach.ca_datei`, `UstIdEinstellungen.url`, `FinTSEinstellungen.produkt_id`,
    `AbschlussEinstellungen.kontenzuordnung`, `AnlagenEinstellungen.rechtsstand_datei`
    (Alias `rechtsstand`; nach der gegnerischen Prüfung, sicher-2, zusätzlich in
    `inventar.BETRIEBSFELD_NAMEN`: Das Modell nimmt mit `populate_by_name` auch den Feldnamen
    an, der Leser entfernt deshalb beide Schlüssel aus einer Version, D7; Strukturtest
    `test_einstellungen_inventar.py::test_betriebsfeld_auch_unter_dem_feldnamen_geschuetzt`,
    Test `test_einstellungen_leser.py::test_betriebsfeld_unter_dem_feldnamen_nie_aus_der_version`).
    `KEIN_BETRIEBSFELD`: `belegkanaele.dateitypen`,
    `email[].ordner|ziel_ordner`, `webhook.max_dateien` und die URL-Pfade des
    JSON-Connectors (`liste.pfad`, `datei`, `datei.pfad`, `felder.dateiname`).
  - `MODELL` führt nur vorhandene Modelle; `datev`, `import`, `llm`, `einrichtung` trägt
    Schritt 5 nach, `bwa` 10b-2. `LADER` enthält die beiden Piloten.
  - Der Datei-Abschnitt `einstellungen` (`quelle`, `festgelegt`) wird im Leser schon
    geprüft (Wert von `quelle`, unbekannte Abschnitte in `festgelegt` mit Pfad); das
    Modell `EinstellungsQuelle` aus Schritt 5 kann diese Prüfung übernehmen.
  - Zusätzliche Tests: `::test_festlegung_mit_unbekanntem_abschnitt_ist_ein_fehler`,
    `::test_pilot_lader_fallback_mandant_kontenrahmen`,
    `::test_web_ungebunden_und_fremder_pfad_fail_closed`,
    `::test_cli_fremder_registry_pfad_fail_closed`, `::test_ersatzquelle_beim_ersten_lesen`,
    `::test_kaputtes_yaml_und_fremde_kodierung_sind_konfigurationsfehler`,
    `::test_datei_cache_ohne_wiederholtes_parsen`; im Inventar
    `::test_betriebsfelder_liegen_in_datenbank_abschnitten`,
    `::test_modelle_und_lader_sind_aufloesbar`.

### Schritt 3 — Bindung in CLI und Web · P4a

- [x] **CLI** (`betrieb/cli.py`):
  - `richte_kontext_ein` legt `neuer_stand()` an (Rücksetzen über `ctx.call_on_close`).
  - `binde_datenbank_parameter(ctx.command)` verkettet Callbacks an jedem Parameter `db` aller
    Ebenen, idempotent markiert (D3).
  - Ohne Bindung bis zum ersten Lesen gilt `kontext.standardwerte.get("db") or STANDARD_DB`
    (D3). `befehle.STANDARD_DB` ist neu, `DB_OPTION` nutzt ihn.
  - Der Stand kennt das Kürzel der gebundenen Gesellschaft und die Konfigurationspfade der
    Registry für die Ausnahme in D5 (fremder Registry-Pfad → `EinstellungsquelleFehlt`).
  - `fristen`, `pruefen regeln`, `kanaele connectoren`, `elster pin` bekommen `db: str =
    DB_OPTION` (M1).
  - `gesellschaft liste|zeigen`: Kontenrahmen und Wirtschaftsjahr je Gesellschaft unter
    `mit_quelle(DatenbankQuelle(g.datenbank), g.konfiguration)` (M2).

  *Tests* `tests/test_cli_einstellungsquelle.py` (Lader aus den Piloten in Schritt 2):
  - `::test_db_option_bindet_die_quelle`
  - `::test_gesellschaft_bindet_ihre_datenbank` (`-g b` → `buchhaltung.kontenrahmen` aus b, AK78)
  - `::test_config_anderer_datei_datenbank_gilt` (E5)
  - `::test_befehl_ohne_db_nimmt_standardwert`
  - `::test_ohne_db_und_gesellschaft_standard_db` (Version in `./accounti.db` im Arbeitsordner →
    `fristen --jahr 2027` und `ustva …` sehen denselben Voranmeldungszeitraum; M1)
  - `::test_jeder_befehl_mit_config_hat_db` (Strukturtest über den Typer-Baum; Ausnahmeliste
    leer; M1)
  - `::test_gesellschaft_liste_zeigt_kontenrahmen_je_datenbank` (SKR04 nur als Version in b → `liste`
    und `zeigen b` zeigen SKR04, a bleibt SKR03; M2)
  - `::test_fremder_registry_pfad_fail_closed` (gebunden an a, Lader liest
    `b.konfiguration` → `EinstellungsquelleFehlt`; M2)
  - `::test_schnappschuss_vor_dem_rumpf` (Testbefehl hält `BEGIN EXCLUSIVE` auf seiner SQLite-Sitzung
    und ruft dann `lade_buchhaltung` → kein Warten, < 1 s)
  - `::test_zwei_lader_ein_stand` (A54)
  - `::test_gruppe_mit_eigener_db_und_unterbefehl` (`ustva --db … pruefen`)

  *Umgesetzt (Schritt 3, CLI):*
  - `richte_kontext_ein` ruft `richte_stand_ein`: `ctx.with_resource(neuer_stand(ersatz=…,
    fremde_pfade=…))`, Kürzel am Stand, dann `binde_datenbank_parameter(ctx.command)`
    (Callback je Parameter `db`, vorhandener Callback läuft vorher, Marke am Parameter;
    nicht bei `resilient_parsing`). Typer baut den Click-Baum je Aufruf neu, die Marke
    wirkt also je Aufruf.
  - **Gruppe und Unterbefehl:** Beide binden; es gilt der zuletzt geparste Parameter, also
    der des Unterbefehls — dieselbe Datenbank, die sein Rumpf liest (`ustva --db X
    pruefen` liest die Daten aus der Standarddatenbank des Unterbefehls; das ist das
    bisherige Verhalten der Gruppen-Optionen). Der Test prüft genau diese Übereinstimmung.
  - `EinstellungenNichtLesbar` und `EinstellungsquelleFehlt` fängt `Wurzelgruppe.invoke`:
    Meldung, Exit 1 statt Traceback (Test `::test_unlesbare_datenbank_meldung_statt_traceback`).
  - `gesellschaft liste|zeigen` lesen je Gesellschaft unter `mit_quelle(DatenbankQuelle(
    g.datenbank), g.konfiguration)`; `_wirtschaftsjahr` liest über `lies_abschnitt`
    (`inventar.LADER`), ohne Datei jetzt „Kalenderjahr“ statt „—“ (D25). **Abweichung:**
    Ist die Datenbank einer Gesellschaft nicht erreichbar, zeigt `zeigen` alle übrigen
    Angaben, bei Kontenrahmen und Wirtschaftsjahr „— (Datenbank nicht lesbar)“, und endet
    mit der Meldung und Exit 1; `liste` zeigt die Meldung in der Zeile.
    `tests/test_cli_gesellschaft.py::test_gesellschaft_liste_und_zeigen_ohne_passwort`
    ist darauf umgestellt (bisher die Werte der Datei bei unerreichbarer Datenbank).
  - Eine ungültige URL (`--db kein-url`) wirft beim Binden nicht; der Schnappschuss merkt
    den Fehler (sonst endete `db upgrade --db kein-url` mit einem Traceback).
  - Zusätzlich: `::test_neue_db_option_an_den_vier_befehlen`.
- [x] **Web**:
  - `api/einstellungsstand.py`: reine ASGI-Middleware, in `erstelle_app` registriert, und zwar
    **vor** `app.add_middleware(Sicherheit)`. In Starlette liegt die zuletzt hinzugefügte
    Middleware außen. So bleibt Sicherheit mit der 500-Seite außen, wie mit P1 vereinbart (G-N1).
  - `Dienste.quelle(kuerzel) -> DatenbankQuelle` ~~auf der vorhandenen Engine~~ — berichtigt
    (sicher-3): je URL eine eigene `DatenbankQuelle(url, wartezeit=QUELLE_WARTEN,
    behalten=True)`, ohne `_fabrik`/`init_db` und ohne Verbindungsaufbau unter der globalen
    Sperre.
  - `leser.binde_gesellschaft(stand, dienste, g)` am Ende von `angemeldet` und in `api_zugang`,
    über `run_in_threadpool`, Modus streng (D5). Ist P1 vorher auf `main`, sitzt der Aufruf im
    gemeinsamen Kern von `angemeldet` und `vielleicht_angemeldet` (G-N1, Offener Punkt 7).
  - Name ohne Registry beim Start (D21) folgt in Schritt 4, die Startmeldung zu Abweichungen in
    Schritt 13 (G-M3). Beide brauchen Teile, die erst dort entstehen.

  *Tests* `tests/test_api_einstellungsstand.py`:
  - `::test_datenbank_wert_wirkt_in_freigaben` (`elster.voranmeldungszeitraum: quartal` als Version →
    `/freigaben/ustva` mit `2026-Q3` ist kein Fehler)
  - `::test_schnappschuss_je_anfrage` (Testroute: Lader, neue Version, Lader → gleich; nächste
    Anfrage → neu)
  - `::test_gesellschaften_getrennt` (Sitzung in a, Version nur in b)
  - `::test_rest_token_bindet_seine_gesellschaft` (`POST /api/v1/laeufe/bank` mit
    `buchhaltung.bank_konto` aus der Version; Pilot `lade_buchhaltung`)
  - `::test_ungebunden_fail_closed` (Testroute ohne Anmeldung liest `lade_elster` → 500,
    `EinstellungsquelleFehlt`)
  - `::test_anderer_pfad_fail_closed`
  - `::test_betriebsabschnitte_ohne_bindung`
  - `::test_sicherheit_ist_die_aeusserste_middleware` (`app.user_middleware[0].cls is Sicherheit`;
    `EinstellungsquelleFehlt` in einer Testroute ergibt die 500-Seite der Sicherheits-Middleware
    mit ihren Kopfzeilen; G-N1)

  Die Rechte-Matrix und der CSP-Test aus 10a/10b bleiben unverändert grün (keine neue Route).

  *Umgesetzt (Schritt 3, Web):* P1 ist gemergt — die Bindung sitzt im gemeinsamen Kern
  `sitzung._lade_gebunden` (ein Sprung in den Threadpool: Sitzung lesen, dann
  `binde_gesellschaft`), den `angemeldet` und `vielleicht_angemeldet` nutzen;
  `merke_benutzersprache` bindet nicht. `api_zugang` bindet nach der Tokenprüfung.
  `Dienste.quelle(kuerzel)` hält je URL eine `DatenbankQuelle` mit eigener Engine (nach der
  gegnerischen Prüfung, sicher-3: SQLite ohne Pool, sonst Pool mit `pool_pre_ping`,
  `QUELLE_WARTEN` = 3 s als SQLite-`timeout` bzw. PostgreSQL-`connect_timeout`; keine Datei, kein
  `init_db`, `schliesse` gibt die Engines frei); `binde_gesellschaft` bindet mit `sofort=False`
  (D4). Tests `tests/test_bindung_web.py` (nicht erreichbare und kaputte Datenbank der aktiven
  Gesellschaft: `/gesellschaft`, `/konto`, Wechsel und Abmelden gehen, ein Datenbank-Abschnitt
  scheitert fail-closed; keine Engine und kein Verbindungsaufbau unter `Dienste._sperre`;
  `/konto` verbindet nie; keine SQLite-Datei) und
  `test_einstellungen_leser.py::test_bindung_ohne_sofort_liest_beim_ersten_abschnitt`,
  `::test_behaltene_quelle_wartet_hoechstens_die_wartezeit` (PostgreSQL-URL gegen einen Server,
  der nie antwortet) und `::test_behaltene_quelle_unter_postgresql` (eine Engine mit Pool,
  `schliesse`).
  `test_rest_token_bindet_seine_gesellschaft` fängt
  `bank.lauf.bank_lauf` ab und prüft die übergebene `Buchhaltung` je Token (a: Datei, b:
  Version) und den Stand einer Token-Route. Zusätzlich
  `::test_dienste_quelle_je_datenbank_der_gesellschaft` (vorher
  `…_nutzt_die_engine_der_gesellschaft`, Erwartungen unverändert),
  `::test_rechte_haengen_nicht_an_der_bindung`; `::test_gesellschaften_getrennt` wechselt
  per `POST /gesellschaft` von a nach b.

### Schritt 4 — Lader-Umbau · P4a

- [x] **Jeder Lader liest über `lies_abschnitt`** (gleiche Signatur, gleicher Modelltyp, gleiche
  Fehlertexte). Der `is_file`-Wächter fällt dabei weg (D25). Wo er eine Meldung trug („Vorlage
  kopieren“), steht sie hinter `not quelle_vorhanden(pfad, name)`:

  | Datei | Lader | Abschnitte | Umbau |
  |-------|-------|------------|-------|
  | `konfiguration.py` | `lade_firma`, `lade_buchhaltung` (Pilot aus Schritt 2), `lade_ustid_pruefung` (`ACCOUNTI_EVATR_URL` bleibt), `lade_eigene_firma` | mandant, buchhaltung, ustid_pruefung | 4 Stellen; `lade_firma` nennt bei Fehlern zusätzlich „Einstellungen › Firma & Steuern“ (AK77) |
  | `abschluss/konfiguration.py` | `_abschnitt` → `lade_abschluss` (liest mittelbar buchhaltung, integrationen, datev), `gewinnermittlung_angegeben`, `lade_kasse`, `lade_wirtschaftsjahr_beginn` (Paket F) | abschluss, kasse, datev | `_abschnitt` wird zu `lies_abschnitt` |
  | `aufgaben/einstellungen.py` | `lade_aufgaben_einstellungen` | aufgaben | — |
  | `erechnung/versand.py` | `lade_versand` | versand | — |
  | `mahnwesen/konfiguration.py` | `lade_mahnwesen` | mahnwesen | — |
  | `pruefung/einstellungen.py` | `lade_pruefung` | pruefung | — |
  | `belege/kanaele/einstellungen.py` | `lade_belegkanaele` | belegkanaele | — |
  | `anlagen/konfiguration.py` | `lade_anlagen` | anlagen | — |
  | `elster/konfiguration.py` | `lade_elster` (Pilot; mittelbar integrationen, buchhaltung über `_mit_oss_konten`), `lade_oss`, `lade_mandant` | elster, mandant | 3 Stellen |
  | `integrationen/einstellungen.py` | `_abschnitt` → `lade_integrationen`, `lade_steuerangaben` | integrationen, mandant | — |
  | `bank/einstellungen.py` | `lade_bank_einstellungen` | bank | — |
  | `zahlung/konfiguration.py` | `lade_zahlung` (Auftraggeber aus `mandant`) | zahlung, mandant | — |
  | `export/datev_stammdaten.py` | `lade_datev_mandant` | datev, mandant | über `lade_datev` (Schritt 5) |
  | `auth/einstellungen.py`, `api/einstellungen.py` | `lade_auth`, `lade_server` | auth, server | Betriebsabschnitte |
  | `betrieb/gesellschaften.py` | `lies_yaml` → `leser.lies_datei` | gesellschaften | `lies_yaml` entfällt |
  | `befehle/gesellschaft.py` | `_wirtschaftsjahr`, `lade_buchhaltung` in `liste`/`zeigen` | datev, buchhaltung | beides je Gesellschaft unter `mit_quelle(DatenbankQuelle(g.datenbank), g.konfiguration)` (schon Schritt 3, M2) |
  | `befehle/betrieb.py` | `_wirtschaftsjahr_beginn` (über `lies_yaml`) | datev | `lade_wirtschaftsjahr_beginn` |
  | `pruefung/verfahrensdoku.py` | `_Doku.roh()` (genutzt nur für `mandant` und `belegkanaele`, Z. 129, 207, 732) | mandant, belegkanaele | `_Doku.abschnitt(name)` über `lies_abschnitt`, in `LADER` eingetragen; `roh()` entfällt (G-M3: kein `wirksam_alle` nötig, `wirksam` liegt erst in P4b) |
  | `api/dienste.py` | `einzelne_gesellschaft` (Name über `lade_eigene_firma`) | mandant | ohne Registry unter `mit_quelle(DatenbankQuelle(db), config)` (D21, aus Schritt 3 hierher, G-M3); mit Registry bleibt der Name der Registry |

  **Positivliste** (Daten-Dateien, keine Konfiguration):
  - `einstellungen/leser.py`
  - `abschluss/kontenrahmen.py`, `abschluss/euer.py`
  - `anlagen/rechtsstand.py`
  - `pruefung/regeln/richtigkeit.py`
  - `importers/profil.py` (`config/banken.yaml`)
  - `klassifikation/regeln_loader.py`, `klassifikation/lernen.py` (Regeldatei)
  - `i18n/__init__.py`

  Jeder Eintrag hat einen Grund im Test.
  *Tests zuerst*:
  - `tests/test_lader_umbau.py::test_safe_load_nur_in_der_positivliste` (AST über `src/`: Aufrufe
    `yaml.safe_load|load|full_load|unsafe_load` und Importe `from yaml import …load`)
  - `::test_kein_lies_yaml_mehr`
  - `::test_jeder_lader_ist_registriert` (AST: jede Funktion, die `lies_abschnitt` aufruft, steht in
    `inventar.LADER`)
  - `::test_lader_lesen_was_registriert_ist[<lader>]` (jeder Lader läuft unter einem
    aufzeichnenden Stand; die gelesenen Abschnitte, auch mittelbar, sind genau die in `LADER`
    eingetragenen, N1)
  - `::test_kein_is_file_waechter_mehr` (AST: kein `is_file()` in Ladern aus `LADER`, die einen
    Datenbank-Abschnitt lesen; `lade_auth`, `lade_server`, `lade_gesellschaften` ausgenommen; D25)
  - `::test_ohne_datei_gelten_versionen[<lader>]` (Pfad existiert nicht, Versionen von `mandant`
    und `buchhaltung` → `lade_firma` und `lade_buchhaltung` liefern die Datenbank-Werte; ohne
    Version: die bisherige Meldung bzw. die Standards; H3)
  - `::test_datenbankwert_wirkt[<lader>]` (parametrisiert über `LADER`: je Lader ein Feld, eine
    Version, erwarteter Wert unter `mit_quelle`)
  - `::test_umgebung_schlaegt_alles_im_lader` (`versand.absender: ${VERSAND_ABSENDER}` in der
    Datei, Version mit anderem Absender → `lade_versand` liefert den Umgebungswert; AK76)
  - `::test_platzhalter_der_datenbank_wird_nie_aufgeloest` (Version mit `versand.betreff: "x
    ${HOME}"` per Repository eingefügt → `lade_versand().betreff` ist der Standard, kein Inhalt
    von `HOME`; ebenso `belegkanaele.connectoren[].kopfzeilen`; H1)
  - `::test_cli_wirkt_mit_datenbankwert` (`fristen --jahr 2027` → Quartalsfristen aus der Version;
    `rechnung neu` → Zahlungsziel aus der Version)
  - `::test_andere_gesellschaft_eigene_werte` (AK78)
  - `tests/test_api_einstellungsstand.py::test_name_ohne_registry_beim_start_aus_der_datenbank`
    (mit Registry: Name der Registry; aus Schritt 3 hierher, G-M3)
  - `tests/test_pruefung_verfahrensdoku.py::test_doku_liest_mandant_aus_der_datenbank`
    (Version von `mandant` mit anderem Namen → Kopf und Abschnitt 1 nennen ihn; G-M3)

  Der Golden-Test aus Schritt 0 bleibt **ohne Änderung** grün. Rot; Umbau Lader für Lader; grün.

  *Umgesetzt (Schritt 4):*
  - Alle Lader der Tabelle lesen über `lies_abschnitt`; `konfiguration.lies_yaml`,
    `betrieb/gesellschaften.lies_yaml` und die Hilfen `abschluss._abschnitt`,
    `integrationen._abschnitt` entfallen. `yaml.safe_load` außerhalb der Positivliste:
    keine Stelle mehr. `inventar.LADER` hat 29 Einträge (jede Funktion, die
    `lies_abschnitt` ruft, samt `_Doku.abschnitt` und den drei Betriebsladern; der
    dynamische Test zeichnet die gelesenen Abschnitte über `leser._wirksam` auf).
  - **Neu im Leser:** `datei_vorhanden(pfad)` — nur für den Wortlaut der Meldung ohne
    Quelle („`<pfad>` fehlt — Vorlage …“ gegenüber „Abschnitt 'mandant' fehlt“), damit
    kein Lader selbst `is_file()` fragt (D25).
  - `lade_firma` hängt an jede Meldung „(Einstellungen › Firma & Steuern)“ an (AK77,
    `konfiguration.SEITE_FIRMA`); der Golden-Test erlaubt die Ergänzung (Schritt 0).
  - **Betriebslader** (`lade_auth`, `lade_server`, `lade_gesellschaften`) lesen ebenfalls
    über `lies_abschnitt` (Betriebsabschnitt → immer die Datei); ihr Verhalten ist gleich,
    der `is_file`-Wächter ist dabei überflüssig geworden. Die Meldungen für kaputtes YAML
    und fremde Kodierung kommen jetzt aus dem Leser („kein gültiges YAML (…)“ statt
    „…, Zeile N“). Der Leser liest Bytes: `tests/test_konfiguration_yaml_kaputt.py::
    test_registry_nicht_lesbar_ist_ein_konfigurationsfehler` täuscht den
    `PermissionError` darum an `Path.read_bytes` vor (bisher `read_text`).
  - „Nachsichtige“ Lader (`lade_oss`, `lade_mandant`, `lade_eigene_firma`,
    `lade_steuerangaben`, `lade_elster_konten`) melden einen Abschnitt, der keine
    Zuordnung ist, jetzt wie alle Lader als `KonfigurationError` (Schritt 2), und
    kaputtes YAML als Meldung statt `yaml.YAMLError`.
  - `befehle/betrieb._wirtschaftsjahr_beginn` ruft `lade_wirtschaftsjahr_beginn`
    (Meldung mit Pfad davor).
  - `_Doku.abschnitt(name)` ersetzt `_Doku.roh()` (Kopf, Abschnitt 1, Webhook-Zeile).
  - **D21:** `einzelne_gesellschaft` liest den Namen unter `mit_quelle(DatenbankQuelle(db),
    config)`; ist die Datenbank nicht lesbar, bleibt es beim Kürzel (nur Etikett).
  - **Gefunden über D5** (fail-closed im Web): `POST /api/v1/laeufe/aufgaben` las im
    Prüflauf `beleg_fehlt` den Abschnitt `pruefung` aus `config/accounti.yaml` des
    Arbeitsordners (`nachforderung._pruefeinstellungen` → `lade_pruefung()`), nicht aus
    der Konfiguration der Gesellschaft — jetzt 500. Die Route setzt
    `mit_pruefeinstellungen(lade_pruefung(<Konfiguration der Gesellschaft>))`
    (`tests/test_api_rechte_matrix.py` deckt es ab). ~~Die CLI (`aufgaben lauf|pruefen`)
    hat dieselbe Lücke ohne Fehler …; sie bleibt wie bisher (außerhalb von P4).~~
    **Berichtigt nach der gegnerischen Prüfung (sicher-1, verhalten-1):** Das stimmte nicht.
    Mit einer Registry, in der eine Gesellschaft die globale Datei nutzt (ohne
    `konfiguration:`), steht `config/accounti.yaml` für jede andere in `fremde_pfade`; drei
    Rückfälle auf den Standardpfad (`bank_lauf` ohne `bank_einstellungen`, der
    FinTS-Provider ohne Einstellungen, `beleg_fehlt` ohne `mit_pruefeinstellungen`) ließen
    `-g b bank lauf` (auch ohne Bankkonto), `bank abrufen`, `fints freigeben` und `aufgaben
    lauf|pruefen` mit Exit 1 enden, also jeden geplanten Lauf von b; im Web gab `POST
    /api/v1/laeufe/bank` mit FinTS-Konto 500. Jetzt wie die REST-Route: `aufgaben
    pruefen|lauf` laufen in `mit_pruefeinstellungen(lade_pruefung(config))`; `bank lauf`,
    `bank abrufen` und `fints freigeben` (beide neu mit `--config`) geben
    `lade_bank_einstellungen(config)` an `bank_lauf` bzw. `rufe_ab(..., bank_einstellungen=)`,
    das `bank.fints` an den Provider reicht. In `bank/kreditkarte.py` ist `einst` Pflicht
    (drei tote Rückfälle). Strukturtest `tests/test_bindung_struktur.py`: kein Lader ohne Pfad
    im Quellcode außer den drei begründeten Rückfällen für Werkzeuge und Tests ohne Stand, und
    deren Aufrufer geben immer Einstellungen mit; Verhaltenstests
    `tests/test_bindung_rueckfaelle.py` (Registry: a ohne `konfiguration:`, b mit eigener
    Datei; CLI und REST).
  - **Meldung bei fremder Konfiguration (CLI):** Seit `lade_zahlung` über den Leser liest,
    scheitert `-g b zahlung freigeben --db <a> --config <a.yaml>` schon beim Laden von
    `zahlung` (D5) statt erst an `_pruefe_registry`. Die Meldung nennt jetzt die gewählte
    Gesellschaft und den Weg („… einer anderen Gesellschaft — nicht der Gesellschaft b
    (--config und --gesellschaft passend wählen)“) statt `mit_quelle`;
    `tests/test_cli_bindung.py` bleibt unverändert grün.
  - Tests: `tests/test_lader_umbau.py` (70 Fälle; `rechnung ausstellen` statt `rechnung
    neu`, das die Firma nicht liest), `test_api_einstellungsstand.py::
    test_name_ohne_registry_beim_start_aus_der_datenbank`,
    `test_pruefung_verfahrensdoku.py::test_doku_liest_mandant_aus_der_datenbank`.

### Schritt 5 — Neue und geänderte Felder, fehlende Modelle (A44, A124) · P4a

- [x] **`mandant`**: `rechtsform: Literal["einzelunternehmen", "ek", "gbr", "ohg", "kg", "gmbh",
  "ug", "gmbh_co_kg", "ag", "eg", "partg", "sonstige"] | None`, `kennfarbe: int | None` (1–6). Beides
  steht in `Firma` und wird nachsichtig in `lade_eigene_firma` gelesen (P5 macht `kennfarbe`
  wählbar; P1 leitet die Farbe aus dem Kürzel ab und liest keine YAML, P1-Plan B4). Dazu `sachkonten_laenge: int = 4` (heute nur von `datev_stammdaten` roh gelesen;
  D16, M4) und `_pflichten` mit der Fehlerart `pflicht_fehlt` (D16, M5; Text unverändert).
- [x] **`datev`**: Modell `DatevEinstellungen` (`berater_nummer: str | None`, `mandanten_nummer:
  str | None`, je nur Ziffern; eine Zahl aus der YAML wird wie heute über `str()` zu Text, damit
  `berater_nummer: 12345` gültig bleibt, Prüfbefund N9; führende Nullen gehen dabei wie heute
  verloren, die Vorlage schreibt Text), `wirtschaftsjahr_beginn: TagMonat | None`) und
  `lade_datev(pfad)`.
  - `TagMonat` liest `"MM-TT"`, `"TT.MM."`, ein Datum mit Jahr (das Jahr zählt nicht, N2) und das
    YAML-Datum.
  - Geschrieben wird `"MM-TT"`.
  - `als_datum()` liefert `date(2000, m, t)` (Schaltjahr für den 29.02., wie
    `_beginn_im_jahr` in Paket F).
  - Umgestellt werden `lade_wirtschaftsjahr_beginn`, `lade_datev_mandant`,
    `befehle/gesellschaft`, `befehle/betrieb`, `export/datev_stammdaten.wirtschaftsjahr_beginn`.

  *Tests* `tests/test_konfiguration.py::test_wirtschaftsjahr_tag_monat[2026-01-01|"07-01"|"01.07."|date]`,
  `::test_wirtschaftsjahr_ungueltig_nennt_pfad`, `::test_rechtsform_und_kennfarbe`,
  `::test_kennfarbe_ausserhalb_1_bis_6`, `::test_datev_nummern_als_zahl_und_text` (N9),
  `::test_pflichten_fehlerart_pflicht_fehlt_text_gleich` (M5).
- [x] **`llm`** (D18): `LlmEinstellungen(provider, model, api_key: str | None, auto_buchen_schwelle
  = 0.95, pruefung_schwelle = 0.70)` mit `pruefung_schwelle ≤ auto_buchen_schwelle`,
  `lade_llm(pfad)`.
  - **`${VAR}` nur in `api_key` und nachsichtig** (G-M5): Fehlt die Variable (die Vorlage hat
    `api_key: "${ANTHROPIC_API_KEY}"`, `config/accounti.example.yaml:74`), ist `api_key=None`.
    Ab P4b folgt dann D8 (Geheimnis), und ohne Geheimnis liest litellm den Schlüssel wie heute selbst
    aus der Umgebung. Kein `_ersetze_variablen` über den Abschnitt, das bei fehlender Variable
    abbräche (`erechnung/versand.py:89–94`). Die Schwellen sind so immer lesbar: `bank lauf
    --no-llm`, `classify` ohne LLM und `verfahrensdoku` laufen ohne die Variable wie heute
    (`LLMEngine() if llm else None`, `cli.py:2261, 2329`).
  - Verdrahtet in `cli.classify`, `cli.bank_lauf` und `api/rest/laeufe`:
    `KlassifikationsEngine(auto_buchen_schwelle=…)`, `kontiere_umsaetze` reicht sie an
    `zu_buchungssatz(auto_schwelle=…)` durch, und `LLMEngine(model=f"{provider}/{model}",
    api_key=…)`.
  - `pruefung/verfahrensdoku.py` nimmt die Schwelle aus `lade_llm` statt aus dem
    Signatur-Standard.

  *Tests* `tests/test_llm_einstellungen.py::test_standard_wie_bisher`,
  `::test_schwelle_wirkt_auf_den_status` (Confidence 0,9 mit Schwelle 0,85 → auto,
  mit 0,95 → zur Prüfung), `::test_pruefschwelle_ueber_auto_ist_fehler`,
  `::test_verfahrensdoku_nennt_die_wirksame_schwelle`, `::test_ohne_api_key_variable_laeuft_no_llm`
  (Vorlage, `ANTHROPIC_API_KEY` nicht gesetzt → `lade_llm().api_key is None`, `bank lauf --no-llm`
  und `verfahrensdoku` mit Exit 0; G-M5).
- [x] **`import`**: `ImportEinstellungen(standard_bank: str | None, duplikat_check: bool = True)`,
  `lade_import`. Die Wirkung bleibt unverändert (Grenzen).
- [x] **Datei-Abschnitt `einstellungen`**: `EinstellungsQuelle(quelle: Literal["datenbank",
  "datei"] = "datenbank", festgelegt: list[str] = [])`. Unbekannte Abschnittsnamen sind ein
  Fehler mit Pfad.
- [x] **Datenbank-Abschnitt `einrichtung`**: `EinrichtungEinstellungen(ausgeblendet: list[str] =
  [])`, nur Datenbank (für P7).
- [x] **`elster.vier_augen: bool = False`** kommt erst mit P4c in Schritt 11 (Feld, Stufen,
  Wirkung zusammen; D28). *Umgesetzt (P4c, 132bf52):* Feld in `ElsterEinstellungen`;
  `tests/test_lader_golden.py` führt es in `NEUE_FELDER` (`lade_elster`, `lade_elster_konten`).

  *Tests* `tests/test_einstellungen_inventar.py::test_neue_felder_abwaertskompatibel` (jede
  Golden-Konfiguration ergibt dieselben Werte, die neuen Felder ihren Standard; AK80).

  *Umgesetzt (Schritt 5), Abweichungen und Ergänzungen:*
  - `Firma.rechtsform` (Literal wie oben), `Firma.kennfarbe` (1–6, strikt ganzzahlig),
    `Firma.sachkonten_laenge` (Standard 4) mit **derselben** Prüfung wie der DATEV-Export
    (`konfiguration.pruefe_sachkonten_laenge`: 4 bis 8, `4.0` gilt, `4.5`/`true` nicht;
    `datev_stammdaten._laenge` nutzt sie). Golden: `NEUE_FELDER["lade_firma"]`.
    `lade_eigene_firma` bleibt nachsichtig (validiert `Firma` nicht).
  - `_pflichten` wirft `PydanticCustomError("pflicht_fehlt", …, {"felder": [...]})`; der
    Text in `_fehlertext` bleibt gleich (kein „Value error,“ davor).
  - **`TagMonat`** und **`DatevEinstellungen`**/`lade_datev` liegen in
    `abschluss/konfiguration.py`. `TagMonat(monat, tag)` ist eine Dataclass mit
    Pydantic-Schema (liest „MM-TT“, „TT.MM.“, JJJJ-MM-TT und das YAML-Datum; JSON „MM-TT“),
    `als_datum()` → `date(2000, m, t)`. Die Meldung nennt alle Formate (enthält weiter
    „JJJJ-MM-TT“, `tests/test_abschluss_wirtschaftsjahr.py::test_falsches_format`).
  - **Abweichung:** `lade_wirtschaftsjahr_beginn` prüft nur `wirtschaftsjahr_beginn` über
    das Modell, nicht den ganzen Abschnitt — eine fehlerhafte Beraternummer hält so den
    Abschluss nicht auf (die prüft `lade_datev` beim DATEV-Export). Er liefert jetzt
    `date(2000, m, t)`; alle Verbraucher nutzen nur Tag und Monat (nachgeprüft).
    `lade_datev_mandant` liest über `lade_datev` (eine ungültige Nummer in der Datei ist
    jetzt auch mit `--berater` ein Fehler) und `sachkontenlaenge`; beide stehen damit
    nicht mehr in `LADER`, ebenso `befehle/gesellschaft._wirtschaftsjahr` (zeigt jetzt
    „01.07.“ statt des Rohwerts). `befehle/betrieb` nutzte schon den Lader (Schritt 4).
  - **Abweichung:** `LlmEinstellungen`/`lade_llm` liegen in
    `klassifikation/einstellungen.py` (neu), nicht in `klassifikation/llm.py` — dieses
    importiert litellm beim Laden, das brauchte sonst jeder Lauf ohne LLM. `modell` =
    `"<provider>/<model>"`. `${VAR}` nur in `api_key`, nachsichtig (fehlt eine Variable:
    `None`). `pruefung_schwelle` ist geprüft (≤ `auto_buchen_schwelle`, 0–1), wirkt aber
    nicht (wie bisher).
  - Verdrahtet: `classify` und `bank lauf` (`LLMEngine(model=…, api_key=…)`,
    `KlassifikationsEngine(auto_buchen_schwelle=…)`), `POST /api/v1/laeufe/bank`,
    `kontiere_umsaetze` → `zu_buchungssatz(auto_schwelle=engine.auto_buchen_schwelle)`;
    `LLMEngine` gibt `api_key` nur weiter, wenn er gesetzt ist. Verfahrensdokumentation
    (Abschnitt 2.3: Schwelle, Modell, „Prüfen“-Spalte der eigenen Regeln) und die
    Prüfen-Seite (`auto_schwelle(konfiguration)`, Anzeige der Schwelle) nehmen die
    wirksamen Werte. ~~**Grenze:** Die Kontierung **mit Beleg** (`buchung/mit_beleg.py`)
    vergleicht die Confidence einer Regel weiter mit der festen 0,95 (nur der Hinweis
    „zur Prüfung“ am Sachkonto); das bleibt außerhalb von P4a.~~ **Berichtigt nach der
    gegnerischen Prüfung (verhalten-2):** Die Grenze entfällt; sie war auch falsch beschrieben,
    `Sachkonto.pruefen` entschied den Status, nicht nur einen Hinweis, und die
    Verfahrensdokumentation versprach die Schwelle für alle Wege. Jetzt eine Schwelle für jeden
    Weg, auf dem eine Regel kontiert: `kontiere_umsaetze` →
    `kontiere_beleg(auto_schwelle=engine.auto_buchen_schwelle)`; `opos verbuchen` liest
    `lade_llm(config)` (ein Fehler im Abschnitt endet wie bei `classify` mit Exit 1) →
    `verbuche_belege(auto_schwelle=…)`. Die Verfahrensdokumentation (2.3) sagt, dass dieselbe
    Schwelle für die Belegbuchung und `opos verbuchen` gilt; `config/regeln.yaml` nennt
    `llm.auto_buchen_schwelle`. Prüfen-Seite (verhalten-3): `auto_schwelle(konfiguration)` liefert
    `(Schwelle, Fehler)`; bei einem ungültigen Abschnitt erscheint ein Hinweis mit der
    Fachmeldung statt still 95 %, die Prozentzahl rechnet wie `confidence_prozent` (0,57 →
    57 %). Tests `tests/test_schwelle_ueberall.py`, `test_llm_einstellungen.py::
    test_bank_lauf_nimmt_die_schwelle_der_konfiguration`,
    `::test_rest_banklauf_nimmt_die_schwelle_der_gesellschaft` (tests-4),
    `test_api_pruefen.py::test_schwelle_der_gesellschaft_am_vorschlag`,
    `::test_fehlerhafter_llm_abschnitt_zeigt_hinweis_statt_standard`.
  - `ImportEinstellungen`/`lade_import` in `importers/einstellungen.py` (neu, ohne
    Wirkung). `EinrichtungEinstellungen`/`lade_einrichtung` in
    `einstellungen/einrichtung.py` (neu; nur Datenbank). `EinstellungsQuelle` in
    `einstellungen/leser.py` (`extra="forbid"`; `_festlegung` prüft über das Modell, die
    Meldungen nennen weiter `einstellungen.quelle`/`einstellungen.festgelegt`).
  - `inventar.MODELL` um `datev`, `llm`, `import`, `einrichtung`, `einstellungen`
    ergänzt; `LADER` um `lade_datev`, `lade_llm`, `lade_import`, `lade_einrichtung`.
  - Tests: `test_konfiguration.py` (Schritt-5-Block, auch
    `::test_sachkonten_laenge_wie_der_datev_export`), `test_llm_einstellungen.py` (auch
    `::test_classify_nimmt_die_schwelle_der_konfiguration`,
    `::test_llm_stufe_bekommt_modell_und_schluessel`), `test_einstellungen_inventar.py::
    test_neue_felder_abwaertskompatibel`, `::test_einstellungsquelle_und_einrichtung`.

### Schritt 6 — Periodenwerte (E3, A46 Teil 1) · P4a

- [x] **`einstellungen/perioden.py`**: `wert_fuer(feldwert, zeitraum)`, `setze_ab(feldwert, ab,
  wert)` (D14), `schluessel_fuer(art, zeitraum)` (Jahr, `"JJJJ-Qn"`, WJ nach Paket F).
  Pydantic-Typen sind `Periodisch[T] = T | dict[int, T]` bzw. mit Quartalsschlüsseln, je mit
  Validator (Schlüsselform, mindestens ein Eintrag).
- [x] **Rohfelder umbenennen** (D14, M6): `voranmeldungszeitraum_roh`, `dauerfrist_roh`,
  `oss_roh`, `gewinnermittlung_roh`, je mit `alias` auf den Dateinamen und
  `populate_by_name=True`. Zuerst umbenennen, `mypy src/` laufen lassen: Die Fehlerliste ist die
  vollständige Liste der Verbraucher. Sie wird mit der Liste unten abgeglichen und im PR
  genannt.
- [x] **Felder und Verbraucher** (jeder fragt mit seinem Zeitraum):
  - `elster.voranmeldungszeitraum` und `elster.dauerfristverlaengerung` → `ElsterEinstellungen.
    voranmeldungszeitraum_fuer(jahr)`, `dauerfrist_fuer(jahr)`. Verbraucher: `elster/ustva.py`
    (Zeitraumprüfung, Dezember mit Dauerfrist), `elster/dauerfrist.py`, `elster/zahllast.py`,
    `befehle/fristen.py`, `steuer/fristen` (Aufrufer), `pruefung/verfahrensdoku.py`.
  - `mandant.oss` → `Firma.oss_am(datum)`, `lade_oss(pfad, zeitraum)` (Pflichtparameter; heute
    `bool(dict)`, also `True` für jede Zuordnung), `integrationen.Kontext.oss_am(datum)`.
    Verbraucher: `erechnung/erzeuger/aufbau.py` (~~Rechnungsdatum~~ — berichtigt nach der
    gegnerischen Prüfung, steuer-1: der Tag der Leistung, also das Leistungsdatum, sonst das
    Rechnungsdatum; eine Gutschrift/Korrektur ohne eigenes Leistungsdatum: die ursprüngliche
    Rechnung, BT-26; derselbe Tag für Steuersatz und BT-72), `befehle/ustva.py`,
    `befehle/fristen.py`, `api/seiten/freigaben.py`, `integrationen/buchung.py`.
  - `abschluss.gewinnermittlung` → `AbschlussEinstellungen.gewinnermittlung_fuer(wj)` und
    `gewinnermittlung_angegeben(pfad, wj)` (Paket F; heute Rohwert, bei einer Zuordnung `None`).
    Verbraucher: `abschluss/euer.py`, `vortrag.py`, `abgrenzung.py`, `pruefungen.py`,
    `befehle/abschluss.py`, `db/tabellen_pruefung.py` (aus dem Buchungsdatum über
    `wirtschaftsjahr_zum`), `opos/verbuchung.py`, `cli.py` (`gewinnermittlung_angegeben`, um
    Z. 1455), `pruefung/verfahrensdoku.py` (Z. 165 und 556: Wirtschaftsjahr des Stichtags).

  *Tests zuerst* in `tests/test_einstellungen_perioden.py`:
  - `::test_einzelwert_gilt_immer`
  - `::test_ab_zeitraum_groesster_schluessel`
  - `::test_fruehester_eintrag_gilt_auch_davor`
  - `::test_umwandlung_einzelwert`
  - `::test_quartalsschluessel_oss`
  - `::test_wirtschaftsjahr_schluessel_abweichendes_wj`
  - `::test_ungueltiger_schluessel_nennt_pfad`
  - `::test_kein_zugriff_auf_rohfelder` (AST: `*_roh` nur in `perioden.py` und im Modul des
    Modells, M6)

  Dazu `tests/test_elster_ustva.py::test_dezember_2026_monat_trotz_quartal_2027` (AK31, dritter
  Punkt), `tests/test_steuer_fristen.py::test_kalender_je_jahr_mit_periodenwert`,
  `tests/test_erechnung_aufbau.py::test_oss_ab_quartal_nach_leistungsdatum` (vorher
  `…_nach_rechnungsdatum`; er schrieb den Fehler steuer-1 fest und erwartet jetzt 19 % für
  Leistung 12/2026 mit Rechnung 01/2027), dazu `::test_oss_ab_quartal_leistung_vor_dem_oss_quartal`
  und `::test_oss_gutschrift_folgt_der_leistung_der_rechnung`,
  `tests/test_elster_konfiguration.py::test_lade_oss_mit_zuordnung_je_zeitraum` (`{2026-Q1:
  false, 2027-Q1: true}` → 2026 falsch, 2027 wahr; M6),
  `tests/test_abschluss_euer.py::test_gewinnermittlung_je_wirtschaftsjahr` und
  `tests/test_abschluss_konfiguration.py::test_gewinnermittlung_angegeben_mit_zuordnung` (M6).
  Golden bleibt grün (Einzelwerte).

  *Umgesetzt (Schritt 6), Abweichungen und Ergänzungen:*
  - `einstellungen/perioden.py`: `wert_fuer`, `setze_ab` (auch vor dem frühesten Eintrag
    behalten die Zeiträume davor ihren Wert), `schluessel_fuer(art, zeitraum, beginn=)`,
    `quartal_von`, `pruefe(art, typ)` als `BeforeValidator` (Schlüsselform; Jahre
    1900–2999, nach der gegnerischen Prüfung, steuer-4, auch als Text und in `JJJJ-Qn`;
    Quartale `JJJJ-Qn`; mindestens ein Eintrag; Schlüssel aus JSON als Text werden Zahlen;
    ein Schlüssel, der nach dem Vereinheitlichen doppelt vorkommt, ist ein Fehler; eine
    Meldung mit Schlüssel statt der Meldungen jedes Zweigs der
    Union) und die Feldtypen `JahresVoranmeldung`, `JahresSchalter`, `QuartalsSchalter`,
    `WirtschaftsjahrGewinnermittlung`.
  - Rohfelder: `ElsterEinstellungen.voranmeldungszeitraum_roh`/`dauerfrist_roh`,
    `Firma.oss_roh`, `AbschlussEinstellungen.gewinnermittlung_roh` (Alias = Dateiname,
    `populate_by_name`); Zugriff `voranmeldungszeitraum_fuer(jahr)`,
    `dauerfrist_fuer(jahr)`, `oss_am(datum)`, `gewinnermittlung_fuer(wj)`.
  - **Ergänzt:** Die drei Modelle erben von `perioden.Periodenmodell`, dessen
    `model_copy(update=…)` auch den Dateinamen nimmt. Sonst legte
    `model_copy(update={"oss": True})` (so in drei Tests auf `main`) still ein Attribut
    neben das Rohfeld, und es bliebe beim alten Wert.
  - **mypy-Liste nach dem Umbenennen** (abgeglichen mit der Liste oben):
    `erechnung/erzeuger/aufbau.py` (2), `elster/zahllast.py`, `elster/ustva.py` (4),
    `elster/dauerfrist.py`, `abschluss/abgrenzung.py`, `abschluss/pruefungen.py` (2),
    `abschluss/vortrag.py` (6), `befehle/fristen.py` (2), `pruefung/verfahrensdoku.py`
    (`gewinnermittlung_angegeben` 2), `cli.py` (`opos verbuchen`), dazu nach den neuen
    Pflichtparametern `befehle/ustva.py`, `api/seiten/freigaben.py` (`lade_oss`). **Nicht
    von mypy gefunden** (Werte aus `_Doku.lade` bzw. dem untypisierten
    `befehle/abschluss._einstellungen`, beide `Any`): `pruefung/verfahrensdoku.py`
    Z. 163 und 177 und `befehle/abschluss.py` (`susa`, `euer`) — per `grep` gefunden;
    `_einstellungen` ist jetzt typisiert, die beiden Doku-Stellen tragen eine Annotation.
    Im Plan nicht genannt, aber Verbraucher: `steuer/fristen.fristenkalender`
    (`oss: bool | Collection[int]` — die Quartale mit OSS), `integrationen/buchung.py`
    und `integrationen/lauf.py` (über `Kontext`), `elster/dauerfrist.berechne_svz`.
  - **Wirtschaftsjahr in der Verfahrensdokumentation:** Abschnitt 1 nennt
    Gewinnermittlung und Voranmeldungszeitraum für das WJ bzw. Jahr des Stichtags
    (`_Doku.stand`); 2.6 ebenso.
  - **`opos verbuchen`:** `verbuche_belege(gewinnermittlung=…)` nimmt auch eine
    Funktion des Belegdatums; die CLI gibt je Beleg die Gewinnermittlung seines WJ
    (`abschluss.wirtschaftsjahr_zum(belegdatum)`).
  - **Vortrag:** Abschluss und Journal mit der Gewinnermittlung des abgeschlossenen
    WJ. ~~… die Eröffnungsbuchungen mit der des Folgejahres.~~ **Berichtigt nach der
    gegnerischen Prüfung (steuer-2):** Über einen Wechsel der Gewinnermittlung trägt accounti
    nicht vor. Die Schlusssalden folgen den Kontenarten des alten Jahres, unter EÜR gingen die
    Umsatzsteuerkonten ins Kapital, der Eröffnungsbilanz fehlte die USt-Schuld. `trage_vor`
    lehnt deshalb wie beim abweichenden WJ ab (`AbschlussError`, bevor gesperrt, gebucht oder
    protokolliert wird; Übergangsbilanz R 4.6 EStR mit dem Steuerberater, EB über `abschluss
    eroeffnung`), `abschluss pruefen` meldet den Wechsel vorab (`wechsel_gewinnermittlung`,
    Warnung, `abschluss/pruefungen.py`). Ohne Wechsel sind die Gewinnermittlung des Abschlusses
    und die der Eröffnung damit stets gleich. Tests `tests/test_abschluss_vortrag.py::
    test_wechsel_der_gewinnermittlung_lehnt_den_vortrag_ab` (beide Richtungen),
    `::test_wechsel_eroeffnung_von_hand_und_befund_vorab`, `::test_wechsel_ueber_die_cli`,
    `::test_ohne_wechsel_bleibt_der_vortrag_wie_bisher`.
  - **OSS in `integrationen`:** `Kontext.oss_roh` (Alias im Golden-Serialisierer:
    `oss_registriert`, über `dataclasses.field(metadata={"alias": …})`),
    `Kontext.oss_am(datum)`, `Kontext.oss_immer`; `Buchungskontext.oss_am` ist eine
    Funktion des Tages (der Posten), `buche_abrechnung` fragt je Posten. Die
    Lieferschwelle (`eu_fernverkaeufe`) zählt, solange nicht in jedem Quartal OSS gilt.
    `lade_steuerangaben(pfad, datum)` bekommt den Tag als Pflichtparameter (wie
    `lade_oss`, auch ein Rohwert); `lade_kontext` liest über `_steuerangaben` (in
    `LADER` statt `lade_steuerangaben`).
  - **USt-VA:** OSS gilt im Quartal von `zeitraum.von` (`befehle/ustva`,
    `/freigaben/ustva`); die Meldung „kein Voranmeldungszeitraum“ nennt das Jahr
    („… ist 2027 „quartal““).
  - `gewinnermittlung_angegeben(pfad, wj)` bleibt nachsichtig (ungültiger Wert →
    `None`, `lade_abschluss` meldet ihn).
  - Golden: `GOLDEN_LADER` ruft `lade_oss`, `lade_steuerangaben` mit dem Stichtag
    31.03.2026 und `gewinnermittlung_angegeben` mit dem WJ 2026; die Golden-Daten sind
    unverändert.
  - Tests: `tests/test_einstellungen_perioden.py` (16; zusätzlich
    `::test_rohfelder_heissen_anders_als_in_der_datei`,
    `::test_model_copy_nimmt_auch_den_dateinamen`) und die sechs Tests oben.
  - **Nach der gegnerischen Prüfung ergänzt (Verbraucher mit Periodenwerten, tests-1 bis
    tests-3, steuer-4, verhalten-4):** `test_einstellungen_perioden.py::
    test_schluessel_als_text_im_bereich`, `::test_doppelter_schluessel_nach_normalisierung_ist_ein_fehler`;
    `test_integrationen_oss.py::test_oss_ab_quartal_je_posten_in_der_buchung`,
    `::test_oss_ab_quartal_abrechnung_ueber_die_quartalsgrenze`;
    `test_integrationen_lieferschwelle.py::test_oss_erst_ab_einem_spaeteren_quartal_zaehlt_die_lieferschwelle`;
    `test_elster_ustva.py::test_dezember_2026_kz39_und_faelligkeit_trotz_quartal_2027` (Kz 39 und
    Kz 83 im Dezember 2026, Zahllast 2026-12 fällig am 10.02.2027, 2027-Q1 ohne Dauerfrist am
    12.04.2027 — der 10.04. ist ein Samstag —, keine SVZ 2027 bei Quartal);
    `test_abschluss_abgrenzung.py::test_rechnungsabgrenzung_nach_der_gewinnermittlung_des_wirtschaftsjahres`
    und `test_opos_verbuchung.py::test_cli_vorsteuer_folgejahr_nach_dem_wirtschaftsjahr_des_belegs`
    (je Kalenderjahr und WJ 07-01); `test_elster_konfiguration.py::test_oss_als_text_ist_ein_schalter`,
    `::test_oss_ja_nein_ist_ein_fehler`. Mit Mutationen nachgewiesen, dass sie anschlagen.

> **PR P4b „Schreiben“: Schritte 7–10, 12, 13, 16** (D28), abzweigen nach dem Merge von P4a.
> Vorher entscheidet der Nutzer D6 (Offener Punkt 5). D26 ist entschieden (Offener Punkt 6).

### Schritt 7 — Schreiben: Versionen, Journal, Gleichzeitigkeit, Validierung · P4b

- [x] **`einstellungen/pruefung.py`**: `validiere` über die Lader unter Überlagerung, zweimal
  (ohne und mit Änderung) im Prüfmodus, mit der Zurechnung aus D16; `unbekannte_felder` (D16,
  M4); `querpruefungen(s, pfad, wirksam, gesetzt)` nur für gesetzte Werte (D16). Neu ist
  `Kontenrahmen.form_fehler(konto, sachkonten_laenge) -> str | None` (Form statt „in einer
  Spanne“, M10), dazu `mit_eingerichteten_konten` für Bankkonto-Sachkonten. `fehlend` kommt aus
  den Fehlerarten `missing` und `pflicht_fehlt` bei `unvollstaendig_erlaubt` (M5).
- [x] **`einstellungen/dienst.py::speichere`**:
  1. Unter `journal.schreibsperre` die aktuelle Version **frisch** lesen (nicht aus dem
     Schnappschuss). Weicht sie von `erwartete_version` ab → `KonfliktError` mit Person und
     Zeitpunkt der aktuellen Version (A45). Es wird nichts geschrieben.
  2. Für jeden Abschnitt, der in der Datei festgelegt ist, folgt `FestgelegtError`
     (E2, AK26).
  3. Bei geänderten Betriebsfeldern folgt `BetriebsfeldError` mit „vom Betreiber in `<Datei>`
     festgelegt“. **Jedes** Blatt der neuen Daten mit `${`, das nicht gleich dem Blatt der Datei
     ist, ergibt `PlatzhalterError` (D7, H1), Klartext in Geheimfeldern
     `GeheimnisImKlartextError` (D8). Unbekannte Felder **der Änderung** ergeben
     `ValidierungError` mit Vorschlag (D16, M4).
  4. Basis ist die wirksame Version, sonst der Roh-Abschnitt der Datei (D6). Unbekannte Felder
     der Basis entfallen mit Hinweis, `inventar.UMZUG` bringt `mandant.kontenrahmen` nach
     `buchhaltung.kontenrahmen` (D16, G-M2; A53, N1). Gleiche Platzhalterblätter und
     Betriebsfelder werden vor dem Speichern entfernt (D7, G-N3). Daten, die mit dem aktuellen
     Stand gleich sind, ergeben keine Version.
  5. `validiere` → `ValidierungError`, `pruefe_sperren` (Schritt 8) → `GesperrtError`, `stufe`
     (Schritt 9) → `BestaetigungNoetig` bzw. Antrag.
  6. Zuerst `halte_standards_fest` (D6, G-M4), dann je geänderten Abschnitt eine Version (Hash,
     Vorgänger, `datei_hash`, `vollstaendig`, `fehlend`).
  7. Journal: `schreibe(s, "einstellung_geaendert", "einstellung", abschnitt, vorher=<nur
     geänderte Felder als Punkt-Pfade>, nachher=<…>, grund=, bezug=f"einstellung:{abschnitt}:v{n}",
     person=)`. Das geschieht in derselben Transaktion (A40). Werte in Normalform (D9).
- [x] **`pruefung/journal.py`** (D27, H2): `TEILSTAENDE` und `_pruefe_verlauf` mit
  fortgeschriebenem Stand je Schlüssel für diese Objekttypen. *Tests zuerst* in
  `tests/test_pruefung_journal.py`:
  - `::test_einstellung_zwei_felder_nacheinander_kein_befund` (v2 ändert
    `rechnung.zahlungsziel_tage`, v3 `name` → `accounti journal pruefen` ohne Befund)
  - `::test_einstellung_falsches_vorher_ist_befund` (v3 nennt für `rechnung.zahlungsziel_tage`
    ein anderes Vorher als v2 Nachher → Befund „verlauf“)
  - `::test_andere_objekttypen_unveraendert` (bestehende Verlaufstests bleiben grün)
- [x] **Standards festhalten** (D6, G-M4; gehört zum Vorschlag D6): `pruefung.standards()` und
  `dienst.halte_standards_fest(s)` mit dem Journal `einstellung_standards`. Aufrufe in `speichere`
  (Punkt 6 oben) und in `accounti db upgrade` nach der Migration, je Gesellschaftsdatenbank. Die
  Serialisierung `golden_lader.serialisiere` (D20) zieht dafür nach `einstellungen/pruefung.py`,
  das Werkzeug importiert sie von dort. *Tests zuerst* in `tests/test_einstellungen_standards.py`:
  - `::test_erste_version_haelt_standards_fest` (Journal `einstellung_standards` je Abschnitt vor
    der ersten Version)
  - `::test_geaenderter_standard_nur_geaenderte_pfade` (Standard per `monkeypatch` geändert →
    `db upgrade` schreibt nur diesen Pfad alt → neu; zweiter Lauf schreibt nichts)
  - `::test_ohne_versionen_kein_eintrag`
  - `::test_journal_pruefen_mit_standard_eintraegen` (D27: kein Verlaufsbefund)
  - `::test_standards_unabhaengig_von_datei_und_datenbank` (andere Datei, andere Versionen →
    gleiche Standards)

  Dazu `setze_feld` (Pfad in Punktschreibweise, Listenindizes nicht erlaubt), `setze_abschnitt`,
  `uebernehme_aus_datei` (nur Abschnitte, die in der Datei stehen; Pflicht-Grund; `quelle =
  "datei_uebernahme"`) und `mandant.kontenrahmen` setzen → Fehler „gehört nach
  buchhaltung.kontenrahmen“.
  *Tests zuerst* in `tests/test_einstellungen_dienst.py`:
  - `::test_erste_version_ist_der_ganze_abschnitt` (AK76)
  - `::test_standards_werden_nicht_eingefroren` (D6; entscheidet der Nutzer für F1 wörtlich, wird
    daraus `::test_erste_version_friert_eigene_standards_ein` und
    `::test_abgeleitete_werte_nicht_eingefroren[auftraggeber|abschluss_konten|oss_konten]`)
  - `::test_version_und_journal_mit_person_vorher_nachher` (AK24 Fachkern:
    `mandant.rechnung.zahlungsziel_tage` 14 → 21; `lade_firma` unter neuem Stand → 21)
  - `::test_veraltete_version_konflikt_nichts_gespeichert` (AK28 Fachkern)
  - `::test_mehrere_abschnitte_eine_transaktion` (A45: `mandant` und `elster`, einer veraltet →
    keiner)
  - `::test_festgelegt_abgewiesen` (AK26)
  - `::test_betriebsfeld_abgewiesen_und_aus_datei` (AK26)
  - `::test_platzhalter_feld_abgewiesen` (Datei `versand.smtp.host: ${SMTP_HOST}` und
    Connector-Kopfzeile mit `${…}`: anderer Wert bzw. `None` per `setze_feld`/`setze_abschnitt`
    → `PlatzhalterError` ohne Wert; fehlend oder gleich → erlaubt, `lade_versand` nimmt die
    Variable; nachgeholt nach der Vollständigkeitsprüfung)
  - `::test_eigener_platzhalter_abgewiesen` (H1: `setze_feld versand.betreff 'x ${HOME}'`,
    `setze_abschnitt versand` mit `smtp.passwort: ${ACCOUNTI_SCHLUESSEL}` und eigenem `smtp.host`,
    `belegkanaele.connectoren[].kopfzeilen` mit `${…}` → je `PlatzhalterError`; `uebernehmen`
    mit `${SMTP_PASS}` wie in der Datei → erlaubt, das Blatt steht nicht in der Version)
  - `::test_platzhalter_und_betriebsfelder_werden_nicht_gespeichert` (Datei mit
    `smtp.passwort: ${SMTP_PASS}` und `pruefung.archiv`, `uebernehmen` → beides fehlt in `daten`;
    danach Variable in der Datei umbenannt → `lade_versand` nimmt die neue; den Teil zu `pruefen`
    prüft Schritt 13; G-N3)
  - `::test_geheimnis_im_klartext_abgewiesen_auch_bei_uebernahme`
  - `::test_unbekanntes_feld_abgewiesen_mit_vorschlag` (`mandant.rechnung.zahlungziel_tage` →
    Fehler, Vorschlag `zahlungsziel_tage`; beim Übernehmen nur Hinweis; M4)
  - `::test_unbekanntes_konto_fehler_mit_pfad` (Form: `12A0`, `123`, `0000`; Personenkonto `10001`
    in `buchhaltung.bank_konto`; M10)
  - `::test_bankkonto_sachkonto_ohne_kontoart_bank`
  - `::test_skontokonto_aus_anderem_rahmen` (3736 unter SKR04)
  - `::test_auftraggeber_iban_ohne_bankkonto` (vier Fehler mit Abschnittspfad, AK77)
  - `::test_unpassender_standard_nur_warnung` (SKR04 ohne eigene Skontokonten: `buchhaltung`
    speicherbar, Warnung zu `skonto_erhalten`)
  - `::test_unvollstaendiger_mandant_speicherbar_rechnung_scheitert_mit_verweis` (AK77; ohne
    Steuernummer **und** ohne USt-IdNr. → `vollstaendig=false`, `fehlend` nennt beide; M5)
  - `::test_fremder_fehler_blockiert_nicht` (`zahlung` in der Datei ungültig, `mandant` ändern →
    Version, Hinweis zu `zahlung`; M3)
  - `::test_neuer_fehler_im_anderen_abschnitt_blockiert` (`mandant.bank.bic` auf `"FALSCH"`:
    `Firma` prüft die BIC nicht, `lade_zahlung` übernimmt sie in den Auftraggeber und scheitert
    neu → Fehler, keine Version; M3)
  - `::test_ohne_umgebungsvariable_speicherbar` (`versand.smtp.passwort: ${SMTP_PASS}` in der
    Datei, Variable nicht gesetzt, `versand.betreff` ändern → Version; M3)
  - `::test_gleiche_daten_keine_version`
  - `::test_uebernahme_bringt_kontenrahmen_nach_buchhaltung` (A53)
  - `::test_erste_mandant_version_zieht_kontenrahmen_um` (Datei mit `mandant.kontenrahmen: SKR04`,
    ohne `buchhaltung.kontenrahmen`, eine Buchung vorhanden; `setze_feld
    mandant.rechnung.zahlungsziel_tage 21` → zwei Versionen (`mandant` ohne `kontenrahmen`,
    `buchhaltung` mit SKR04), je ein Journaleintrag, Hinweis, keine `GesperrtError`;
    `lade_buchhaltung().kontenrahmen == "SKR04"`; G-M2)
  - `::test_erste_buchhaltung_version_nimmt_kontenrahmen_mit` (gleiche Datei, `setze_feld
    buchhaltung.bank_konto …` → Version enthält `kontenrahmen: SKR04`; G-M2)
  - `::test_umzug_bei_festgelegter_buchhaltung_fehler` (`festgelegt: [buchhaltung]` →
    `FestgelegtError` mit Verweis auf `buchhaltung.kontenrahmen` in der Datei, keine Version; G-M2)
  - `::test_unbekanntes_feld_der_datei_blockiert_nicht` (Datei-`mandant` mit `altes_feld: 1`,
    `setze_feld mandant.rechnung.zahlungsziel_tage 21` → Version ohne `altes_feld`, Hinweis; G-M2)
  - `::test_mandant_kontenrahmen_setzen_abgewiesen`
  - `::test_journal_ohne_geheimnisse`
  - `::test_rollback_nimmt_version_und_journal_zurueck`

  *Umgesetzt (Schritt 7, P4b Abschnitt A), Abweichungen und Ergänzungen:*
  - **Fehler** in `einstellungen/fehler.py` (neu, im Plan nicht genannt; ohne Fachimporte wie
    der Leser): `Einstellungsfehler(KonfigurationError)` mit `feld` und `meldung` als Basis von
    `KonfliktError`, `FestgelegtError`, `BetriebsfeldError`, `PlatzhalterError`,
    `GeheimnisImKlartextError`, `GesperrtError`, `ValidierungError`; dazu `Feldfehler`
    (mit `stelle` im Abschnitt, damit der Dienst unbekannte Felder der Basis entfernen kann).
    Meldungen nennen Pfade, nie Werte. `BestaetigungNoetig` und `AntragError` folgen mit
    Schritt 9.
  - **`speichere(s, pfad, aenderungen, *, person, grund, quelle, jetzt=None)`** — noch ohne
    `bestaetigung` und `berechtigte`; beide kommen mit den Stufen (Schritt 9, Abschnitt B).
    `grund` ist Pflicht, ein unbekannter Abschnitt ist ein Fehler, ein Betriebsabschnitt
    `BetriebsfeldError`. **Reihenfolge:** Festlegung vor dem Konflikt (sonst meldete ein
    festgelegter Abschnitt mit alten Versionen `KonfliktError` statt `FestgelegtError`).
  - **Gleichzeitigkeit gegen den gelesenen Stand** (A45, D4; Prüfauftrag „Konsistenz im
    Web“): Seit P4a entsteht der Schnappschuss im Web erst beim ersten Lesen. Gefunden: (1)
    Schreibt eine Anfrage vor dem ersten Lesen, hinge es von der Reihenfolge ab, ob sie danach
    den alten oder den neuen Stand liest, und ein später Schnappschuss nach `flush` stünde
    unter SQLite hinter der eigenen Schreibsperre (D3 b). (2) Speichert ein Stand zweimal
    denselben Abschnitt, läge die zweite Änderung mit der Version des Schnappschusses auf der
    alten Basis — mit der neuen Version als `erwartete_version` ginge die erste Änderung still
    verloren. Geregelt: `speichere` nimmt den Schnappschuss des Stands **vor** der
    Schreibsperre (`_gelesener_stand`, der Stand muss zur Datenbank der Sitzung gehören, sonst
    `EinstellungsquelleFehlt`); `setze_feld`, `setze_periodenwert`, `setze_abschnitt` und
    `uebernehme_aus_datei` nehmen Basis **und** Version aus diesem Stand
    (`leser.gespeichert`); unter der Sperre liest der Dienst die Versionen frisch
    (`repo_einstellungen.aktuelle_zeilen`), vergleicht und prüft dann alles (Basis,
    Validierung, Querprüfungen, Sperren) gegen genau diesen frischen Stand in der eigenen
    Transaktion (`leser.mit_schnappschuss`, keine zweite Verbindung). Was die Anfrage danach
    liest, ist der Stand vor dem Schreiben (A54); ein zweites Speichern im selben Stand ist
    ein Konflikt (P5: speichern → Weiterleitung). Tests
    `test_einstellungen_dienst.py::test_web_schreiben_vor_dem_lesen_sieht_danach_den_alten_stand`,
    `::test_zweites_speichern_im_selben_stand_ist_ein_konflikt`,
    `::test_fremde_version_nach_dem_lesen_ist_ein_konflikt`,
    `::test_schnappschuss_vor_der_schreibsperre`, `::test_andere_datenbank_als_der_stand_fail_closed`,
    `::test_web_ungebunden_fail_closed`.
  - **Betriebsfelder beim Schreiben** unter Alias **und** Feldname (`leser.betriebsblaetter`
    über `BETRIEBSFELD_NAMEN`, sicher-2; Grenze aus P4a erledigt). „Geändert“ heißt: anders
    als das Blatt der Datei an derselben Stelle (`None` gilt wie „fehlt“); gleiche Blätter
    gehen durch und werden nicht gespeichert (`leser.zum_speichern`).
  - **Geheimfelder:** `None` gilt wie „fehlt“; ein `${…}` darin prüft die Platzhalterregel.
  - **Unbekannte Felder:** Ein unbekanntes Feld, dessen Wert gleich der Basis (Version) oder
    der Datei ist, gilt als Feld der Basis (Hinweis, entfernt) — so auch beim Übernehmen,
    wenn eine Version das Feld nicht hat.
  - **Umzug:** Ein anderer Wert unter `mandant.kontenrahmen` als in der Basis
    (`setze_abschnitt`) ist `ValidierungError` „gehört nach buchhaltung.kontenrahmen“,
    `setze_feld mandant.kontenrahmen` ein `Einstellungsfehler`.
  - **Gleiche Daten:** verglichen mit der aktuellen Version; ohne Version entsteht immer eine
    (`uebernehmen` soll die Datei gerade festhalten).
  - **Journal der ersten Version:** `vorher` = Unterschiede zum Datei-Abschnitt, `nachher` =
    der ganze Inhalt (D27: der fortgeschriebene Stand kennt so jedes Feld).
  - **`validiere`:** führt alle Lader aus `inventar.LADER` aus, die einen geänderten Abschnitt
    lesen, außer `pruefung.OHNE_PRUEFUNG` (je mit Grund: `_Doku.abschnitt`,
    `gewinnermittlung_angegeben`, die drei Betriebslader); `lade_oss` fragt mit heute. Die
    Feldfehler kommen aus dem `ValidationError` des Modells (`title` → Abschnitt über
    `MODELL`), sonst aus dem Text; Listenelemente mit ihrem Namen. Doppelte Fehler mehrerer
    Lader zählen einmal.
  - **`querpruefungen(s, pfad, abschnitte)`** (statt `wirksam, gesetzt`): wirksam ist das
    Ergebnis des Hauptladers (`pruefung.HAUPTLADER`), gesetzt, was im wirksamen Rohabschnitt
    steht. Erfolgskonto über `Kontenrahmen.art(…, "bilanz")` (Steuerkonten zählen nicht);
    eingerichtete Bankkonten (`lade_bankkonten`) gelten als Bankkonto; die Auftraggeber-IBAN
    muss `mandant.bank` oder einem eingerichteten Konto gehören. Ein unpassender Standard ist
    ein Hinweis (es gibt keine eigene Warnliste im `Pruefergebnis`).
  - **Standards (D6):** `pruefung.standards()` je Abschnitt mit Hauptlader auf einem leeren
    Stand (`mit_quelle(None)`, `os.devnull`), als Punkt-Pfade; `SKR04:<pfad>` nur, wo SKR04
    anders ist; ohne Betriebs- und Geheimfelder (sonst hingen sie an
    `ACCOUNTI_EVATR_URL`/`ACCOUNTI_FINTS_PRODUKT_ID`); `mandant` mit den Standards der
    Modellfelder, weil `lade_firma` ohne Pflichtfelder nur einen Fehler liefert; je Prozess
    einmal berechnet. `halte_standards_fest(s)` ohne `jetzt` (die Zeit setzt das Journal);
    Abschnitte, deren Standards alle `None` sind, bekommen keinen Eintrag.
    `accounti db upgrade` ruft danach `dienst.halte_standards_nach_upgrade` (nur mit
    Versionen), meldet „Standards festgehalten: …“ und endet bei einem Fehler mit Exit 1.
    `serialisiere` liegt jetzt in `einstellungen/pruefung.py`, `tests/werkzeuge/golden_lader.py`
    importiert sie.
  - `tests/test_lader_umbau.py::test_jeder_lader_ist_registriert` kennt `KEIN_LADER` (drei
    Prüffunktionen und `dienst._umzug`, die Rohabschnitte lesen, je mit Grund).
  - Neu im Leser (für den Schreibweg): `datei_abschnitt`, `festgelegt`, `gespeichert`,
    `mit_schnappschuss`, `datenbank_schluessel`, `Stand.quellschluessel`, `pfadtext`,
    `wert_an`, `platzhalterblaetter`, `betriebsblaetter`, `zum_speichern`, `FEHLT`.
  - Tests: `tests/test_einstellungen_dienst.py` (41 Tests, 44 Fälle, davon einer
    `@mit_postgresql`: Advisory-Lock, Kette, Journal, Konflikt), `tests/test_einstellungen_standards.py` (5),
    `tests/test_pruefung_journal.py` (3 neue). Zusätzlich zur Liste oben
    `::test_ohne_grund_abgewiesen`, `::test_listenindex_und_unbekannter_abschnitt_abgewiesen`,
    `::test_periodenwert_ab_jahr`, `::test_ungueltiger_wert_abgewiesen`,
    `::test_groesse_der_normalform_begrenzt` und die Tests zur Gleichzeitigkeit.
    **TDD:** Die Journal-Tests (D27) und die Verdrahtung von `db upgrade` liefen zuerst rot;
    Dienst und Prüfung entstanden in einem Entwurf vor ihren Tests. Dass die Tests das
    Verhalten festhalten, ist mit 20 Mutationen nachgewiesen (jede rot: Platzhalter,
    Betriebsfelder samt Feldname, Geheimnisse, Konflikt, Schnappschuss vor der Sperre, fremde
    Datenbank, Speichern ohne Platzhalter/Betriebsfelder, Größe, Zurechnung in beide
    Richtungen, Platzhalterfehler, Unvollständig, Standard als gesetzt, Kontoform,
    Auftraggeber, Umzug, gleiche Daten, unbekannte Felder).
  - **Nachgeholt nach der Vollständigkeitsprüfung (P4b):** `::test_platzhalter_feld_abgewiesen`
    fehlte samt Verhalten. `_pruefe_platzhalter` sah nur Blätter der **neuen** Daten mit `${`; ein
    einfacher Wert an einem Blatt, das in der **Datei** ein Platzhalter ist
    (`versand.smtp.host: ${SMTP_HOST}`, `setze_feld versand.smtp.host boese.example`), ergab
    still eine Version ohne Wirkung (der Leser legt das Blatt der Datei darüber). Neu
    `dienst._pruefe_platzhalterfelder` (nach `_pruefe_platzhalter`): Jedes Platzhalterblatt der
    Datei (auch im Listenelement über `name`, auch ein Schlüssel mit `${`) darf in den neuen
    Daten fehlen oder gleich sein; jeder andere Wert, auch `None` (wie bei Betriebsfeldern),
    ist `PlatzhalterError` „in <Datei> als Platzhalter ${…} festgelegt — der Wert kommt aus der
    Umgebung, hier nicht änderbar“ — ohne Wert und ohne Variablennamen. Ein Geheimfeld mit
    Klartext meldet weiter zuerst `GeheimnisImKlartextError`. Ein Antrag, dessen Feld die Datei
    inzwischen über `${VAR}` festlegt, scheitert beim Bestätigen (fail-closed). Test rot
    („DID NOT RAISE“), dann grün; Mutationsprobe mit 7 Mutanten, alle rot (Aufruf entfernt,
    `None` wie fehlt, nur außerhalb von Listen, Fehlen abgewiesen, gleicher Wert abgewiesen,
    Wert bzw. Variable in der Meldung). Doku: `docs/betrieb.md`, CHANGELOG.

### Schritt 8 — Sperren (A46 Teil 2) · P4b

- [x] **`perioden.pruefe_sperren(s, pfad, alt, neu)`** über die wirksamen Lader-Ergebnisse vor und
  nach der Änderung (D15). Gesperrt sind:
  - `buchhaltung.kontenrahmen` (auch über den Fallback) und `datev.wirtschaftsjahr_beginn`, sobald
    es eine Buchung gibt (`exists(buchungssaetze)`)
  - `elster.voranmeldungszeitraum` und `dauerfristverlaengerung` für ein Jahr mit Freigabe oder
    erfolgreicher Echt-Übermittlung einer USt-VA bzw. eines Dauerfristantrags dieses Jahres oder
    mit Jahresabschluss bzw. Jahressperre
  - `mandant.oss` für ein Quartal mit festgeschriebenem Monat (Baustein 7), übermittelter USt-VA
    eines Monats darin oder Jahressperre
  - `abschluss.gewinnermittlung` für ein Wirtschaftsjahr mit Abschluss bzw. Jahressperre

  Die Meldung nennt Feld, Zeitraum und Grund („gesperrt – USt-VA Januar bis August 2026
  übermittelt“, Skizze 7).
  *Tests zuerst* in `tests/test_einstellungen_sperren.py`:
  - `::test_voranmeldungszeitraum_2026_gesperrt_nach_uebermittlung` (AK31, erster Punkt; Attrappe
    im Echtmodus über einen Test-Übermittler)
  - `::test_ab_2027_noch_aenderbar`
  - `::test_kontenrahmen_gesperrt_nach_erster_buchung` (AK31, zweiter Punkt)
  - `::test_kontenrahmen_ueber_mandant_fallback_gesperrt`
  - `::test_wirtschaftsjahr_gesperrt_nach_erster_buchung`
  - `::test_oss_quartal_mit_festgeschriebenem_monat`
  - `::test_gewinnermittlung_wj_mit_abschluss`
  - `::test_sperre_gilt_in_der_cli` (über `setzen`)

  *Umgesetzt (Schritt 8, P4b Abschnitt A):* `perioden.pruefe_sperren(session, pfad, alt, neu)`
  mit `alt`/`neu` als Überlagerungen (`speichere` übergibt `{}` und die geänderten Abschnitte)
  und gibt die Liste zurück; `speichere` wirft den ersten `GesperrtError`. Gründe:
  Freigaben jeder Art, nur **erfolgreiche Echt**-Übermittlungen, festgeschriebene Monate,
  jeder Jahresabschluss (`abschluesse`, auch wieder geöffnet — „Jahresabschluss 2025
  (gesperrt)“); ein Jahresabschluss sperrt auch die Kalenderjahre und Quartale seines
  Wirtschaftsjahres. ~~Ein Lader, der scheitert, vergleicht sein Feld nicht (den Fehler meldet
  die Validierung).~~ **Berichtigt (gegnerische Prüfung P4b, fach-1):** Das war fail-open — ein
  ungültiger Nachbarabschnitt oder ein `${…}` ohne Variable hob die Sperre auf. Jetzt gilt:
  Scheitert der Lader auf einer Seite, zählt der Rohwert des Felds, geprüft wie im Modell
  (`_periodenwert_roh`, `_kontenrahmen_roh`); lässt auch der sich nicht deuten, werden die
  Rohangaben verglichen, und jede Änderung für einen gesperrten Zeitraum ist gesperrt („…;
  nicht prüfbar – der bisherige/neue Wert lässt sich nicht lesen, zuerst Abschnitt …
  reparieren (accounti einstellungen pruefen)“). Ist `datev.wirtschaftsjahr_beginn` nicht
  lesbar, sperrt ein Jahresabschluss n jedes mögliche WJ (Februar n−1 bis Dezember n). Grenze:
  Ein unlesbarer eigener Wert eines gesperrten Felds lässt sich über accounti nicht mehr ändern
  (nur über die Datei, wenn der Abschnitt von dort kommt). **Ergänzt (fach-4):** Auch eine
  bloße Freigabe einer USt-VA sperrt das Quartal für `mandant.oss` (bisher nur die
  Übermittlung); eine Dauerfrist sperrt nur das Jahr, kein Quartal; ein festgeschriebener Monat
  sperrt nur `mandant.oss`. Tests `::test_reparatur_des_alten_stands_umgeht_die_sperre_nicht`,
  `::test_kaputter_nachbarabschnitt_hebt_die_sperre_nicht_auf`,
  `::test_unlesbarer_eigener_wert_ist_nicht_pruefbar`,
  `::test_unlesbarer_wirtschaftsjahr_beginn_sperrt_jedes_moegliche_wj`,
  `::test_oss_quartal_mit_nur_freigegebener_ustva`, `::test_dauerfrist_freigabe_sperrt_kein_quartal`
  u. a. Die Meldung fasst gleiche Gründe zusammen („UStVA 2026-01 bis 2026-08
  übermittelt“). **Abweichung Test:** die Übermittlung wird über
  `repo_elster.speichere_uebermittlung` angelegt statt über einen Test-Übermittler.
  `::test_sperre_gilt_in_der_cli` gehört zum CLI-Befehl (Schritt 12). Tests
  `tests/test_einstellungen_sperren.py` (9; zusätzlich
  `::test_freigabe_und_dauerfrist_sperren_das_jahr`,
  `::test_ganzer_abschnitt_unterliegt_derselben_sperre`); acht Mutationen der Sperrgründe
  und des Vergleichs über den wirksamen Wert sind rot.

### Schritt 9 — Bestätigungsstufen und Anträge (E6, A39 Anträge) · P4b

- [x] **`einstellungen/stufen.py`**: Anhang A als Daten. K2-Felder je Abschnitt, K3-Lockerungen mit
  Kontrolle und Recht. Vergleicher:
  - `aus` (an → aus)
  - `an` (aus → an)
  - `senken`, `anheben_oder_entfernen` (Zahl kleiner bzw. größer oder `None`)
  - `erweitern` (Liste wird Obermenge bzw. eine nicht leere Liste wird leer)

  `stufe(...)` liefert die höchste Stufe aller geänderten Felder. **K3 gilt nur, solange die
  Kontrolle im alten wirksamen Stand an ist.** Dazu die K2-Einträge aus D26 (Ziel-Host-Felder,
  entschieden). Die K3-Regeln, die an `elster.vier_augen` hängen (Schwelle senken,
  Prüfregeln abschalten), stehen schon hier in den Daten; sie greifen erst, wenn P4c das Feld
  bringt (bis dahin ist die Kontrolle nie an).
- [x] **K2:** `speichere` mit `bestaetigung.k2 is False` und K2-Feld → `BestaetigungNoetig(K2)`.
  **K3:** Antrag nach D11 (Journal `einstellung_beantragt`, objekt_typ `einstellungsantrag`).
  `bestaetige_antrag`:
  - prüft Status `offen`, Ablauf (7 Tage → `abgelaufen`) und Basisversionen (→ `veraltet`)
  - rechnet `inhalt_hash` neu und vergleicht (D9, N14); die CLI zeigt vor der Code-Abfrage die
    Änderung (Feld alt → neu) und die ersten 12 Zeichen des Hashs
  - prüft, dass die Person nicht die antragstellende ist
  - prüft erneut Validierung und Sperren, schreibt dann die Versionen (`quelle="antrag"`,
    `antrag_id`)
  - Journal `einstellungsantrag_bestaetigt` mit beiden Personen

  `lehne_antrag_ab`: Die antragstellende Person zieht zurück, oder eine Person mit dem Recht der
  Kontrolle lehnt ab (D12, N7). Auch `uebernehme_aus_datei` und `setze_abschnitt` laufen durch
  `stufe`: Ein Datei-Stand mit `zahlung.vier_augen: false`, während die Datenbank `true` hat, wird
  ein Antrag (N8).
- [x] **Kein Aussperren** (A125) gehört zu `elster.vier_augen` und kommt mit P4c (Schritt 11):
  `elster.vier_augen` aus → an mit eingerichteten Benutzern nur, wenn
  `berechtigte(Recht.STEUER_FREIGEBEN) ≥ 2` (aktive Benutzer mit dem Recht in der Gesellschaft,
  aus der Systemdatenbank). Sonst Feldfehler mit dem Text aus A125. `berechtigte` gibt `None`
  zurück, wenn keine Benutzer eingerichtet sind; dann ist Einschalten erlaubt (Anmeldename, wie
  `zahlung.vier_augen`). Die Schnittstelle `berechtigte` legt P4b schon an.

  *Tests zuerst*:
  - `tests/test_einstellungen_stufen.py::test_stufen_wie_anhang_a` (tabellengetrieben: jedes Feld aus
    Anhang A → K2 bzw. K3, alles andere K1)
  - `::test_k3_nur_solange_kontrolle_an`
  - `::test_hoechste_stufe_gewinnt`
  - `::test_ziel_host_ist_k2` (D26, tabellengetrieben: `versand.smtp.host|port|verschluesselung`,
    `belegkanaele.email[].host|port|verschluesselung`,
    `belegkanaele.connectoren[].basis_url|erlaubte_hosts|kopfzeilen`, `llm.provider|model` → K2;
    `smtp.benutzer`, `email[].benutzer` → K1)
  - `tests/test_einstellungen_antraege.py`:
    - `::test_k2_ohne_bestaetigung_scheitert`
    - `::test_zahlung_vier_augen_aus_wird_antrag` (AK30 Fachkern: keine Version, Antrag offen)
    - `::test_uebernahme_aus_datei_mit_lockerung_wird_antrag` (Datei `zahlung.vier_augen: false`,
      Datenbank `true` → Antrag, keine Version; N8)
    - `::test_bestaetigung_durch_zweite_person_mit_zahlung_freigeben`
    - `::test_selbe_person_kann_nicht_bestaetigen`
    - `::test_antrag_inhalt_geaendert_wird_abgewiesen` (rohes `UPDATE` an `aenderungen` vorbei an
      der ORM-Sperre → `inhalt_hash` passt nicht → `AntragError`; N14)
    - `::test_ablehnen_antragsteller_oder_recht_der_kontrolle` (Antragsteller mit `VERWALTEN`
      zieht zurück; Dritter ohne `ZAHLUNG_FREIGEBEN` scheitert, mit kann ablehnen; N7)
    - `::test_antrag_laeuft_nach_7_tagen_ab`
    - `::test_veralteter_antrag_wird_abgewiesen`
    - `::test_ganze_aenderung_wird_ein_antrag` (D11)
    - `::test_freigeber_erweitern_hoechstbetrag_anheben_ersteller_an`
    - `::test_journal_fuer_antrag_bestaetigung_ablehnung`

  Die Tests zu `elster.vier_augen` (Schwelle senken, Prüfregeln erweitern, ausschalten,
  einschalten) stehen in Schritt 11 (P4c).

  **Umgesetzt (P4b, Abschnitt B)** — Abweichungen und Ergänzungen:
  - **`Bestaetigung(k2, verfahren, rechte)`**: dazu das Verfahren `sitzung` (angemeldet ohne
    Code; `k2=False`, für P5) und `rechte` (Rechte der per Code bestätigten Person in der
    Gesellschaft). `k2` muss zum Verfahren passen (sonst `ValueError`). `bestaetigung` und
    `berechtigte` sind **Pflicht** an `speichere` (auch über `setze_*` und
    `uebernehme_aus_datei`) — kein Standard, der still „bestätigt“ hieße.
  - **Fail-closed „ohne Benutzer“:** `verfahren="ohne_benutzer"`, obwohl `berechtigte` Benutzer
    meldet, ist ein Fehler — und umgekehrt. Ohne Benutzer zählt bei K3 der Anmeldename über die
    UID (`zahlung.freigabe.betriebssystem_benutzer`, D13) für Antragsteller und Bestätiger, nie
    `person`.
  - **Rechte im Dienst, nicht nur in der CLI** (Plan: D12 in der CLI): `bestaetige_antrag` und
    `lehne_antrag_ab` prüfen selbst Verfahren `einmalcode` (nicht `verwaltungsmodus`, nicht
    `sitzung`) und das nötige Recht in `bestaetigung.rechte` — so kann es P5 nicht vergessen.
    `recht_zum_ablehnen(antrag, person)` nennt das Recht vor der Code-Abfrage (N7).
  - **Signaturen:** `bestaetige_antrag(s, pfad, antrag_id, *, person, bestaetigung,
    berechtigte, inhalt_hash=None, jetzt=None)` — `inhalt_hash` ist der angezeigte Hash (N14:
    Inhalt geändert → „an accounti vorbei“, angezeigter Hash weicht ab → „nicht der angezeigte
    Antrag“); `lehne_antrag_ab(s, antrag_id, *, person, grund, bestaetigung, berechtigte,
    jetzt=None)`; neu `verfalle_antraege(s, *, jetzt=None)` (für die Liste, Schritt 12).
  - **Verfallen:** Abgelaufen bzw. veraltet schreibt `bestaetige_antrag` den Status samt Journal
    (`einstellungsantrag_abgelaufen|veraltet`, Person `accounti`) und wirft
    `AntragVerfallenError` (Name nach Konvention `…Error`); der Aufrufer committet. Eine Sperre
    (`GesperrtError`) beim Bestätigen lässt den Antrag offen.
  - **Mehrere Kontrollen in einer Änderung** (etwa `zahlung.vier_augen` und eine
    `elster`-Lockerung): `Einstellungsfehler` „je Kontrolle getrennt beantragen“ — ein Antrag
    hat genau ein Recht.
  - **Kein Aussperren schon jetzt, datengetrieben:** `stufen.NUR_MIT_ZWEITER_PERSON` (heute nur
    `elster.vier_augen`); der Mechanismus und `auth.dienst.berechtigte(s, gesellschaft)` sind
    da, wirksam wird er mit dem Feld in P4c. Getestet über ein eingesetztes
    `zahlung.vier_augen`.
  - **Stufe des alten und neuen Stands** über den Hauptlader (`pruefmodus`, `ueberlagert`),
    fällt er aus, über die Rohabschnitte (`stufen` deutet Rohwerte fail-closed);
    `test_lader_umbau.KEIN_LADER` kennt `dienst._Vergleich._lies`.
  - Version aus einem Antrag: Person und Grund der antragstellenden Person, `quelle="antrag"`,
    `antrag_id`; Journal `einstellungsantrag_bestaetigt` mit Antragsteller und Bestätiger.
  - Spec-Ergänzung Anhang A zu D26 eingetragen (Doku-Baustein „Spec 10c, Anhang A“).

### Schritt 10 — Geheimnisse (E4, A48) · P4b

- [x] **`setze_geheimnis`/`entferne_geheimnis`**: Chiffrat mit `verschluessele({"wert": …},
  schluessel, f"{kuerzel}:{name}")`. Erlaubte Namen stehen in `GEHEIMFELDER` mit Prüffunktion
  (URL-Form für den Webhook). Ohne `ACCOUNTI_SCHLUESSEL` folgt eine `TresorError`-Meldung für den
  Betreiber. Das Journal schreibt nur „Geheimnis `<name>` ersetzt/entfernt“, ohne Wert und ohne
  Chiffrat.
- [x] **`leser.geheimnis(name)`** entschlüsselt aus dem Schnappschuss (D8). Verbrauchsstellen:
  - `VersandDienst` mit `passwort = smtp.passwort or geheimnis("versand.smtp.passwort")`
  - `LLMEngine` mit `api_key = llm.api_key or geheimnis("llm.api_key")`
  - Webhook-Kanal mit `url = webhook.url or geheimnis("aufgaben.benachrichtigung.webhook.url")`
    (dafür wird `WebhookEinstellungen.url` optional, die Meldung „…webhook.url fehlt“ bleibt)
  - `waehle_uebermittler`: PIN-Datei, sonst `geheimnis("elster.pin")`. Heute verlangt die
    Schleife über `("bibliothek", "zertifikat", "pin_datei")` die PIN-Datei (Prüfbefund N5).
    Künftig ist `pin_datei` keine Pflicht mehr. Ist sie gesetzt, gilt sie wie heute (fehlt die
    Datei, ist das ein Fehler, kein stiller Wechsel zum Geheimnis). Sonst gilt das Geheimnis.
    Fehlt beides: „ERiC nicht eingerichtet: elster.eric.pin_datei oder Geheimnis elster.pin
    fehlt“.

  *Tests zuerst* in `tests/test_einstellungen_geheimnisse.py` (AK32):
  - `::test_nur_chiffrat_in_der_datenbank` (Rohabfrage findet den Klartext nicht)
  - `::test_journal_ohne_wert`
  - `::test_protokoll_ohne_wert` (caplog über alle Wege)
  - `::test_zeigen_und_export_ohne_wert`
  - `::test_umgebungsvariable_geht_vor`
  - `::test_pin_datei_geht_vor`
  - `::test_ohne_pin_datei_mit_geheimnis_gibt_es_einen_uebermittler` (N5; ohne beides: Meldung
    nennt beide Wege)
  - `::test_versand_nutzt_geheimnis` (SMTP-Attrappe)
  - `::test_llm_nutzt_geheimnis`
  - `::test_webhook_url_als_geheimnis`
  - `::test_ohne_schluessel_meldung`
  - `::test_bezug_bindet_an_gesellschaft` (Chiffrat aus a in b eingespielt → `TresorError`)

  **Umgesetzt (P4b, Abschnitt B)** — Abweichungen und Ergänzungen:
  - **Lesefehler als `leser.GeheimnisError`** (eine `KonfigurationError`) statt `TresorError`:
    Schlüssel fehlt, anderer Schlüssel oder Chiffrat einer anderen Gesellschaft — die Befehle
    melden das wie jeden Konfigurationsfehler, die Meldung nennt nur den Namen und den Weg
    „einstellungen geheimnis setzen“. Beim **Setzen** ohne Schlüssel bleibt es `TresorError`.
  - `setze_geheimnis(…, schluessel: str | None, …)`: `None` → `TresorError` für den Betreiber.
    Journal `geheimnis_gesetzt|ersetzt|entfernt` (objekt_typ `geheimnis`, Zustand nur
    `{"gesetzt": true}`), `entferne_geheimnis` mit Grund; nicht gesetzt → Fehler.
  - `geheimnis(name, umgebung=None)`: `umgebung` für `waehle_uebermittler(…, umgebung)`.
  - **PIN:** der neue Helfer `elster.uebermittlung._pin` ist die Verbrauchsstelle
    (`GEHEIMFELDER["elster.pin"].verbrauch`); Strukturtest
    `::test_gelesen_nur_an_den_verbrauchsstellen` hält die vier Stellen fest. Ein
    verschlossenes `elster.pin` ergibt einen Grund („PIN nicht verfügbar — …“), keine Ausnahme.
  - **SMTP:** gelesen in `SmtpVersand.sende` vor dem Verbindungsaufbau, nur mit
    `smtp.benutzer`; **LLM:** in `LLMEngine.__init__` (der Befehl baut sie unter seinem Stand).
  - **Webhook:** mit `url` optional entfällt die Modellprüfung „Kanal webhook braucht
    webhook.url“ (das Modell sieht das Geheimnis nie); die Meldung „…webhook.url fehlt“ kommt
    vom Kanal. **Ersatz (gegnerische Prüfung P4b, fach-8):** Ist der Kanal `webhook` an und
    weder eine Adresse noch das Geheimnis gesetzt, gibt das Speichern von `aufgaben` einen
    Hinweis und `pruefen` eine Warnung (`pruefung._webhook_ohne_adresse`, ohne Werte). Eine
    Adresse im Klartext der Datei wirkt nur, solange `aufgaben` keine Version hat (D8). Der
    Fall in `test_aufgaben_einstellungen::test_fehler_werden_benannt` ist entfernt.
  - `test_zeigen_und_export_ohne_wert` prüft Modell, Abschnitt und die Liste der Geheimnisse;
    die Befehle `zeigen`/`export` selbst kommen mit Schritt 12.
  - `test_nur_geheimfelder_mit_pruefung` (Name außerhalb `GEHEIMFELDER`, leer, URL-Form; keine
    Meldung nennt den Wert) ergänzt.

### Schritt 11 — Vier-Augen für Steuermeldungen (A125) · P4c

> **PR P4c: Schritte 11, 14, 15** (D28), abzweigen nach dem Merge von P4b.

- [x] **Feld und Einschalten:** `elster.vier_augen: bool = False` (A125), K2 beim Einschalten,
  K3 beim Ausschalten (Daten aus Schritt 9). Dazu „Kein Aussperren“ aus Schritt 9:
  `berechtigte(Recht.STEUER_FREIGEBEN) ≥ 2`, sonst Feldfehler mit dem Text aus A125.
- [x] **`elster/freigabe.py`**:
  - `gib_frei(…, vier_augen)` und `speichere(…, vier_augen)` weisen eine zweite Freigabe
    derselben Person für denselben Hash ab („hat bereits freigegeben — eine zweite Person muss
    freigeben“).
  - `offene_freigabe(…, vier_augen)` verlangt zwei Personen (D19), sonst `FreigabeError("eine
    zweite Person muss freigeben")`.
  - Der Verbrauch über alle Freigaben gleichen Inhalts bis zur genutzten folgt D19, **auch ohne
    Schalter** (N15).
  - `stand_der_freigaben(...)` liefert die Daten für P2.
  - `freigegeben_von` der Übermittlung: „A und B“ (≤ 100 Zeichen).
- [x] **Aufrufer** (ohne die Zeile in `verfahrensdoku.py`, siehe unten):
  - `elster/ustva.uebermittle(…, vier_augen=…)` und `elster/dauerfrist.gib_dauerfrist_frei`,
    `uebermittle_dauerfrist` (ebenso).
  - `befehle/ustva.py` (`freigeben`, `uebermitteln`, `dauerfrist --freigeben|--uebermitteln`):
    Person mit Benutzern ist der per Einmalcode bestätigte Benutzer, ohne Benutzer
    `betriebssystem_benutzer()`. Ein abweichendes `--von` ist mit `elster.vier_augen` ein Fehler
    wie bei `zahlung` (D13).
  - Nach der ersten Freigabe lautet die Ausgabe „Erste Freigabe von X — das Vier-Augen-Prinzip
    verlangt eine zweite Person“.
  - `api/seiten/freigaben._ustva_freigeben` übergibt `vier_augen` und zeigt die Meldung (Text in
    `i18n/en.yaml`).
- [x] **Verfahrensdokumentation:** `pruefung/verfahrensdoku.py` ergänzt die Zeile
  „Steuermeldungen: Vier-Augen-Prinzip ja/nein“ neben der Zeile für Zahlungsläufe. *P4c:* kommt
  mit Schritt 15 (Verfahrensdokumentation zum Stichtag), ebenso
  `::test_verfahrensdoku_nennt_den_schalter`. **Umgesetzt (P4c, a2139d6):** eigener Absatz
  unter der Zeile „Zahlungsläufe: …“ — „Steuermeldungen (Umsatzsteuer-Voranmeldung,
  Dauerfristantrag): Vier-Augen-Prinzip ja — eine Abgabe braucht zwei Freigaben derselben
  Werte von zwei Personen (…; --von zählt nicht als Person)“ bzw. „nein — eine Freigabe durch
  einen Menschen genügt“, beide mit der Verbrauchsregel (D19) und `(elster.vier_augen)`.
  `::test_verfahrensdoku_nennt_den_schalter` (CLI, Datei ohne und mit Schalter) und
  `test_pruefung_verfahrensdoku.py::test_vier_augen_zeilen` (Version der Datenbank, auch zum
  Stichtag) waren rot am Verhalten.

  *Tests zuerst* in `tests/test_elster_vier_augen.py` (AK100):
  - `::test_ohne_schalter_eine_freigabe_wie_bisher` (Golden)
  - `::test_erste_freigabe_abgabe_verweigert` (Test-Übermittler im Echtmodus → „eine zweite Person
    muss freigeben“)
  - `::test_selbe_person_nicht_zweimal`
  - `::test_von_zaehlt_nicht_als_person` (ohne Benutzer: `--von bob` als Anmeldename `alice` →
    Fehler; mit Benutzern zählt nur der per Code bestätigte)
  - `::test_zweite_person_dann_abgabe`
  - `::test_geaenderte_buchung_entwertet_erste_freigabe`
  - `::test_eine_abgabe_verbraucht_beide`
  - `::test_ausschalten_belebt_keine_alte_freigabe` (Paar abgegeben, Schalter per Antrag aus →
    keine erneute Abgabe ohne neue Freigabe; N15)
  - `::test_ohne_schalter_doppelte_freigabe_mit_verbraucht` (zwei Freigaben derselben Werte, eine
    Abgabe → keine zweite Abgabe ohne neue Freigabe; N15)
  - `::test_dauerfrist_freigeben_und_uebermitteln_ebenso`
  - `::test_web_meldung_erste_freigabe`
  - `::test_verfahrensdoku_nennt_den_schalter`

  Aus Schritt 9 hierher (`tests/test_einstellungen_antraege.py`, AK100):
  - `::test_auto_buchen_schwelle_senken_bei_elster_vier_augen`
  - `::test_pruefung_abgeschaltet_erweitern_bei_elster_vier_augen`
  - `::test_elster_vier_augen_aus_braucht_steuer_freigeben`
  - `::test_einschalten_mit_einem_berechtigten_fehler_mit_hinweis`
  - `::test_einschalten_ohne_benutzer_erlaubt`

  `tests/test_i18n_katalog.py` bleibt grün.

  **Umgesetzt (P4c, 132bf52 · b73e58d · 3f4282d)** — Abweichungen und Ergänzungen:
  - **`vier_augen` ist Pflicht-Schlüsselwort** (ohne `= False` wie in der Schnittstelle) in
    `gib_frei`, `speichere`, `offene_freigabe`, `stand_der_freigaben`, `gib_dauerfrist_frei`,
    `uebermittle` und `uebermittle_dauerfrist`: mypy findet jeden Aufrufer, der den Schalter
    vergisst (fail-closed). `stand_der_freigaben` braucht ihn ebenfalls (`fehlt_zweite`).
  - **Vermerk statt Migration** (A125 „keine Migration“): Eine Freigabe mit Schalter trägt in
    `hinweise` den Eintrag „vier_augen: erste Freigabe – eine zweite Person muss freigeben“
    bzw. „vier_augen: zweite Person – Vier-Augen-Prinzip erfüllt“ (gesehene Befunde stehen
    dort als „<schweregrad>: …“, keiner beginnt so). **Ergänzung:** Mit Schalter zählen nur
    Freigaben mit Vermerk — eine vor dem Einschalten mit frei gewähltem `--von` erteilte
    Freigabe ist keine bestätigte Person (A125 „nie `--von`“;
    `::test_freigabe_ohne_schalter_zaehlt_nicht_als_person`).
  - **`FreigabeStand(vier_augen, freigaben, andere_offen)`** mit `personen`, `freigegeben`,
    `fehlt_zweite` und `von` („A und B“; je Name höchstens 47 Zeichen mit „…“, bei mehr als
    zwei „A, B und C“ — immer ≤ 100). Dazu `unverbrauchte(session, art, zeitraum)` (D19, N15:
    eine erfolgreiche Echt-Abgabe verbraucht die genutzte Freigabe und jede derselben Werte mit
    Zeitpunkt ≤ ihrem) und `dauerfrist.dauerfrist_stand(session, svz, *, vier_augen)`.
  - **`offene_freigabe` mit Schalter** gibt die letzte Freigabe mit `freigegeben_von` „A und
    B“ zurück (`model_copy`); die Übermittlung trägt deren `freigabe_id`. Die Meldung mit nur
    einer Person nennt keinen Namen (sie kann im Protokoll landen): „USt-VA 2026-08: erst eine
    Freigabe — eine zweite Person muss freigeben (Vier-Augen-Prinzip, elster.vier_augen)“.
  - **Person** (`elster.freigabe.person_fuer_freigabe(von, *, vier_augen, benutzer)`): mit
    Benutzern der per Einmalcode bestätigte Benutzer; `--von` wählt nur, wessen Code gefragt
    wird (ohne `--von` mit Schalter `aktueller_benutzername()`). Ohne Benutzer mit Schalter der
    Anmeldename (`betriebssystem_benutzer()`); ein anderes `--von` ist der Fehler wie bei
    `zahlung` (D13). **Auslegung:** Anders als `zahlung.vier_augen` bindet die Steuerfreigabe
    mit Benutzern nicht an den Anmeldenamen des Rechners — die Identität kommt aus dem Code
    (A125 „per Einmalcode bestätigt“), sonst ginge Vier-Augen nicht, wenn alle unter demselben
    Konto arbeiten (Docker).
  - **`ustva freigeben --von`** ist nicht mehr Typer-Pflicht; ohne Schalter meldet der Befehl
    selbst „Wer gibt frei? Name angeben (--von)“ (Exit 2 wie bisher). Der Befehl liest den
    Schalter einmal und nutzt ihn für Person und Freigabe (schaltet jemand dazwischen ein,
    zählt die Freigabe ohne Vermerk nicht). Die Probe vor dem Code prüft auch „hat bereits
    freigegeben“ — ein zweiter Versuch derselben Person kostet den Code nicht.
  - **`dauerfrist --freigeben`** prüft das Recht jetzt nach dem Laden der Einstellungen, mit
    Schalter immer (auch ohne `--von`). ~~**Offen:** Wie bisher keine Fachprobe vor dem Code —
    ein zweiter Versuch derselben Person kostet dort den Code.~~ **Erledigt nach der
    gegnerischen Prüfung P4c** (verhalten-5, 7e7bc60): Fachprobe vor dem Code
    (`vorab=probe`: `berechne_svz` und `gib_dauerfrist_frei` in einer zurückgerollten
    Sitzung).
  - **Browser:** neuer Text „Umsatzsteuer-Voranmeldung %(zeitraum)s: Erste Freigabe von
    %(person)s — das Vier-Augen-Prinzip verlangt eine zweite Person.“ (mit `en.yaml`); nach der
    zweiten Freigabe „freigegeben von A und B“, der zweite Klick derselben Person ist 409.
  - **Meldepflichtig:** `elster.vier_augen` steht in `inventar.MELDEPFLICHTIG` (A60, „Ändern des
    Schalters löst eine Benachrichtigung aus“). `stufen.NOCH_OHNE_FELD` ist leer. **Nachgeholt
    nach der Vollständigkeitsprüfung (701ee62, 18808a4):** Betriebsdoku, Glossar und die
    Grenzen in Kapitel 2 zählten die meldepflichtigen Felder ohne den Schalter auf (die
    Grenzen auch ohne IBAN des Finanzamts und Auftraggeber); jetzt nennen alle vier
    Aufzählungen (mit der Hinweistabelle in Kapitel 2) jedes Feld, dazu Kapitel 8 und der
    CHANGELOG. `test_einstellungen_inventar.py::test_doku_nennt_jedes_meldepflichtige_feld`
    hält die Aufzählungen mit `MELDEPFLICHTIG` stimmig (Feldname oder Begriff je Feld; ein
    neues Feld ohne Begriff ist rot).
  - **Namen maskiert** (7306425): „Erste Freigabe von …“, „Freigegeben von …“ und „freigegeben
    von …“ nach der Abgabe gehen durch `anzeige.maskiere` (`::test_cli_namen_maskiert`).
    ~~**Offen (vor P4c):** `accounti elster protokoll` (`befehle/elster.py`) setzt „frei: …“ ohne
    `escape` und `maskiere` in die Tabelle.~~ **Erledigt nach der gegnerischen Prüfung P4c**
    (28e3724, `::test_protokoll_namen_maskiert`).
  - **Tests:** die Liste außer `::test_verfahrensdoku_nennt_den_schalter` (Schritt 15).
    `::test_von_zaehlt_nicht_als_person` prüft den Weg ohne Benutzer per CLI, mit Benutzern
    `::test_mit_benutzern_zaehlt_die_bestaetigte_person`;
    `::test_ausschalten_belebt_keine_alte_freigabe` schaltet über den Parameter aus (den Antrag prüft
    `test_einstellungen_antraege.py::test_elster_vier_augen_aus_braucht_steuer_freigeben`).
    Dazu `::test_freigabe_ohne_schalter_zaehlt_nicht_als_person`,
    `::test_freigegeben_von_passt_in_die_spalte`,
    `::test_spaetere_freigabe_derselben_werte_bleibt_offen`, `::test_cli_zweite_person_dann_abgabe`,
    `::test_cli_ohne_schalter_braucht_von`, `::test_cli_dauerfrist_vier_augen`;
    `test_einstellungen_antraege.py::test_ohne_elster_vier_augen_keine_antraege`;
    `test_einstellungen_stufen.py::test_elster_vier_augen_ist_eine_kontrolle`
    (`::test_kontrolle_ohne_feld_im_modell_ist_aus` prüft seither ein erfundenes Feld). TDD:
    16 von 18 rot am Verhalten gegen die Vorarbeit b73e58d (Parameter durchgereicht, ohne
    Wirkung; grün blieben die beiden Wächter für den Ablauf ohne Schalter und die spätere
    Freigabe); die fünf Antrags-Tests rot am fehlenden Feld. Mutationsproben: Verbrauch ohne
    Zeitgrenze, ohne Vermerk-Filter → je ein Test rot.
  - **Nach der gegnerischen Prüfung P4c** (sicher-1 = verhalten-1 = fach-1, 4f94fb6,
    ae9b88b, cfc6110): Der Schalter ist nur verschärfbar — `wirksamer_schalter(geladen)`
    nimmt den geladenen Stand ODER die jüngste Datenbank-Version von `elster` (auch bei
    `einstellungen.quelle: datei`, `festgelegt` oder eigener `--config`; nicht lesbar = an).
    Ohne Schalter trägt eine erste Freigabe mit Vermerk nie allein (`offene_freigabe`,
    `FreigabeError` „… erst eine Freigabe unter dem Vier-Augen-Prinzip — eine zweite Person
    muss freigeben, oder nach dem Abschalten von elster.vier_augen neu freigeben“). Kommt
    der Schalter nur aus der Datenbank-Version, lautet der Browser-Text „… das
    Vier-Augen-Prinzip (Datenbank-Version, die Konfiguration kann es nur einschalten)
    verlangt eine zweite Person.“ (mit `en.yaml`). Tests in
    `tests/test_elster_vier_augen_schalter.py` und drei in `test_elster_vier_augen.py`;
    Einzelheiten unter „Umsetzung P4c — Stand und Abweichungen“. **Nach der Gegenprüfung der
    Behebung** (code-n2, e7597cb): Auch die Stufen nehmen den Schalter so — Schwelle senken
    und Prüfregeln abschalten bleiben Anträge, wenn nur die Datenbank-Version ihn einschaltet
    (`stufen.NUR_EINSCHALTBAR`). Steht er nur in der Datei (keine Version), gilt die Datei;
    ohne Registry oder ohne eingerichtete Benutzer übergeht ihn eine eigene `--config`
    (Grenze, tests-doku-n2; „oder ohne eingerichtete Benutzer“ seit der Nachprüfung der
    Nachbesserung, tests-doku-m3: `pruefe_befehlsrecht` kehrt ohne Benutzer vor
    `_pruefe_registry` zurück). **Nach der Nachprüfung der Nachbesserung** (code-m1,
    af0e6c4): Die Stufe vergleicht unter einem eingeschalteten Schalter aus
    `NUR_EINSCHALTBAR` zusätzlich gegen die Basis — `dienst._basis(abschnitt)` =
    `datenbank_version(abschnitt) or {}` (ohne Version der Modell-Standard; nicht lesbar →
    `EinstellungenNichtLesbar`, fail-closed) über `stufen.gegen_basis(abschnitt, basis, neu,
    kontrollen, *, typisiert)`; K3, wenn der geladene Stand ODER die Basis lockert. Eine eigene
    `--config` ohne Festlegung, die die gesenkte Schwelle bzw. abgeschaltete Prüfregel schon
    enthält, speichert so nichts mehr ohne Antrag (`setzen`, Web, `uebernehmen --aus-datei`).
    Tests in `test_einstellungen_antraege.py` (`::test_eigene_datei_ohne_version_lockert_nur_mit_antrag`,
    `::test_eigene_datei_uebernehmen_lockert_nur_mit_antrag`,
    `::test_eigene_datei_ohne_schalter_wie_bisher`,
    `::test_ohne_lockerung_gegen_beide_basen_kein_antrag`, `::test_basis_nicht_lesbar_scheitert`)
    und `test_elster_vier_augen_schalter.py::test_eigene_config_ohne_festlegung_lockert_nur_per_antrag`.
    Gegen die Basis zählt der **neue** Stand: `::test_reparatur_der_eigenen_datei_ohne_antrag`
    (Gegenprüfung der Nachbesserung, r3-n4, 979e0d5) — eine eigene Datei mit gelockertem Wert
    ohne Version des Abschnitts verschärft über die Basis (`llm` 0,97, `pruefung` leer) ohne
    Antrag; die Mutante `vergleich.vorher` statt `vergleich.nachher` ist damit rot.

### Schritt 12 — CLI `accounti einstellungen` (A49) · P4b

- [x] **`befehle/einstellungen.py`** (`NAME = "einstellungen"`; jede Option `--db` und `--config`
  wie `DB_OPTION`/`KONFIG_OPTION`):

  ```bash
  accounti einstellungen zeigen [ABSCHNITT] [--herkunft] [--json]
  accounti einstellungen setzen ZIEL [WERT] [--ab ZEITRAUM] [--datei TEIL.yaml] --grund "…"
  accounti einstellungen verlauf ABSCHNITT [--json]
  accounti einstellungen pruefen [--json]
  accounti einstellungen uebernehmen --aus-datei [ABSCHNITT …] --grund "…"
  accounti einstellungen export [--ziel DATEI]
  accounti einstellungen geheimnis setzen NAME            # Wert nur über stdin
  accounti einstellungen geheimnis entfernen NAME --grund "…"
  accounti einstellungen geheimnis liste
  accounti einstellungen antraege [--alle]
  accounti einstellungen antraege bestaetigen ID
  accounti einstellungen antraege ablehnen ID --grund "…"
  ```

  - **`setzen`:** `ZIEL` mit Punkt ist ein Feld (`WERT` als Skalar, D17). `ZIEL` ohne Punkt mit
    `--datei` ist ein ganzer Abschnitt (`parse_text`, Grenze 64 KB). `--ab` gilt für
    Periodenfelder. `--grund` ist Pflicht.
  - **Person und Rechte** nach D12: `befehlsrecht_oder_ende(db, config, Recht.VERWALTEN,
    aktuelle_person())` → `Bestaetigung(k2=True, verfahren="einmalcode")`, ohne Benutzer
    `verfahren="ohne_benutzer"`. `berechtigte` zählt über `systemsitzung`.
  - **Ergebnis:**
    - Version: „mandant: Version 5 gespeichert“.
    - Antrag: „Antrag 3 angelegt — bestätigen: accounti einstellungen antraege bestaetigen 3
      (eine zweite Person mit Recht „Zahlungen freigeben“)“, Exit 0, `--json` mit `antrag`.
    - Fachfehler: Meldung, Exit 1.
  - **`zeigen`:** YAML des wirksamen Abschnitts. Geheimfelder erscheinen als „«gesetzt am
    21.10.2026 von jan»“, „«aus Umgebungsvariable SMTP_PASS (gesetzt)»“ oder „«nicht
    gesetzt»“. Mit `--herkunft` steht über jedem Abschnitt eine Zeile wie in Skizze 7.
  - **`geheimnis setzen`:** Ist stdin kein Terminal, wird stdin gelesen (genau ein abschließender
    Zeilenumbruch fällt weg). Sonst folgt eine verdeckte Eingabe mit Wiederholung. Es gibt
    **keine** Option für den Wert.
  - **`pruefen`:** kommt mit Schritt 13 (braucht `pruefe_alles`, Prüfbefund M9). Befunde nach
    Stufe. Exit 1 bei mindestens einem Fehler (Validierung, gebrochene Hash-Kette, Version ohne
    Journaleintrag, Platzhalter in der Datenbank), Exit 0 bei Warnungen und Hinweisen.
  - **`export`:** kommt mit Schritt 14 (P4c; umgesetzt, siehe dort).
  - **`antraege`:** zeigt je Antrag die Änderung (Feld alt → neu) und den Anfang von
    `inhalt_hash`. `bestaetigen` zeigt beides vor der Code-Abfrage (N14). `ablehnen` bestimmt das
    Recht aus Antrag und Person (D12, N7).

  *Tests zuerst* in `tests/test_cli_einstellungen.py`:
  - `::test_setzen_mit_grund_neue_version` (AK24 CLI-Teil: danach `zeigen` und `lade_firma` mit
    21; Journal mit Person)
  - `::test_setzen_ohne_grund_fehler`
  - `::test_k2_ohne_code_scheitert` (Benutzer eingerichtet, falscher bzw. fehlender
    `ACCOUNTI_EINMALCODE` → Exit 1, keine Version; AK79)
  - `::test_k3_erzeugt_antrag_statt_version` (AK79, AK30 CLI-Teil)
  - `::test_antrag_bestaetigen_zweite_person` (andere `ACCOUNTI_BENUTZER` + Code mit Rolle
    `freigeber`)
  - `::test_antrag_selbst_bestaetigen_abgewiesen`
  - `::test_festgelegt_abgewiesen` (AK79)
  - `::test_wert_als_skalar_text_vorrang` (`buchhaltung.bank_konto 1200` bleibt `"1200"`)
  - `::test_liste_nur_ueber_datei`
  - `::test_ab_fuer_periodenwert`
  - `::test_datei_mit_anker_abgewiesen`
  - `::test_geheimnis_nur_von_stdin` (Befehl hat außer `NAME`, `--db`, `--config` keinen Parameter;
    Wert aus stdin, nicht in der Ausgabe)
  - `::test_eigener_platzhalter_abgewiesen` (`setzen versand.betreff 'x ${HOME}'` → Exit 1, keine
    Version; H1)
  - `::test_antrag_ablehnen_rechte` (N7)
  - `::test_uebernehmen_mit_grund`
  - `::test_ohne_benutzer_wie_bisher`
  - `::test_mit_gesellschaft_eigene_datenbank`
  - `::test_verlauf_alt_neu_ohne_geheimnis`
  - `::test_hilfe_ohne_gesellschaft` (Paket A: Hilfe ohne `-g`)

  **Umgesetzt (P4b, Abschnitt C)** — Abweichungen und Ergänzungen (der Code gilt):
  - **Ablauf eines schreibenden Befehls** (`_schreibe`): Fachprobe in einer Sitzung, die
    zurückgerollt wird, dann `befehlsrecht_oder_ende(…, vorab=probe)` (Rechte, dann Probe,
    dann Code — ein Fachfehler kostet den Code nicht, wie `zahlung freigeben`), dann der Lauf
    unter `geprueft_als(benutzer)`. Die Probe läuft nur mit Benutzern; ihre `Bestaetigung`
    trägt `rechte={recht}` (die Rechteprüfung ist da schon bestanden). Danach
    `Bestaetigung(k2=True, "einmalcode", rechte=rechte_in(…))` (aus Abschnitt B übernommen),
    ohne Benutzer `"ohne_benutzer"` mit `aktuelle_person()`.
  - **`berechtigte`** zählt die Rechte **vorab** in der Systemsitzung und schließt sie, bevor
    der Dienst schreibt (ohne Registry ist es dieselbe SQLite-Datei — eine offene
    Lese-Transaktion hielte die Schreibsperre auf).
  - **`AntragVerfallenError`**: Status samt Journal werden committet, dann Exit 1 — auch in
    der Fachprobe (`test_veralteter_antrag_bleibt_veraltet`, `…_ohne_benutzer`).
    **`BestaetigungNoetig`** kann in der CLI nicht kommen (sie bestätigt immer per Code bzw.
    „ohne Benutzer“); falls doch, eine Meldung mit Verweis auf `ACCOUNTI_EINMALCODE`.
  - **Meldungen:** Antrag mit `RECHT_TEXT` („…mit Recht „Zahlungsläufe freigeben““, nicht
    „Zahlungen freigeben“); meldepflichtige Felder („Meldepflichtige Änderung: …“, nur bei
    echter Änderung, nach der gegnerischen Prüfung P4b; die Benachrichtigung kommt mit P5) und
    Hinweise des Dienstes gelb; `--json`
    gibt das `Ergebnis` aus. `bestaetigen` meldet „Antrag N bestätigt“ und die Version,
    `ablehnen` „abgelehnt“ bzw. „zurückgezogen“. Nach der gegnerischen Prüfung P4b ergänzt:
    `::test_antraege_kennzeichnet_veraltete_und_abgelaufene_vor_der_liste` (tests-8),
    `::test_bestaetigen_gibt_den_angezeigten_hash_weiter` (tests-9, N14),
    `::test_meldepflichtig_nur_bei_echter_aenderung` (verhalten-1),
    `::test_antraege_ohne_steuerzeichen_grund_vor_der_aenderung` (sicher-1),
    `::test_cli_fehlertabelle` (tests-7), `::test_ohne_datei_hinweis_und_unvollstaendig`
    (verhalten-5), `::test_einzelwert_fuer_periodenfeld_mit_hinweis` (fach-7).
  - **`zeigen`** ohne Abschnitt: alle Datenbank-Abschnitte, deren Herkunft nicht „Standard“
    ist; Betriebsabschnitt und unbekannter Abschnitt → Exit 1. YAML über `typer.echo`, mit
    `--herkunft` je Abschnitt `# <Herkunft.text()>`; `--json` als
    `{abschnitt: {daten, herkunft}}`. Die Werte liefert **`dienst.wirksam(s, pfad,
    abschnitt)`** (mit Sitzung: „gesetzt am … von …“ braucht die Geheimnisse der Datenbank),
    die Markierungen `dienst.geheimnisstand(s, pfad)` (auch `geheimnis liste`).
  - **`WERT`** liest `pruefung.wert_aus_text(ziel, text)` (braucht die Modelltypen, D17).
    `--datei` nimmt den Abschnitt mit oder ohne seinen Namen als obersten Schlüssel; ein
    `ZIEL` mit Punkt, `WERT` oder `--ab` zusammen mit `--datei` → Exit 1.
  - **`verlauf`** über das neue Modul `einstellungen/verlauf.py` (`verlauf(s, abschnitt=None,
    *, bis=None) -> list[Versionsdiff]`, Modelle `Feldaenderung`/`Versionsdiff` in
    `models/einstellungen.py`); Zeilen `feld: alt → neu` mit JSON-Werten, `—` für „fehlt“.
  - **`antraege`** ist eine Gruppe mit Callback (`invoke_without_command`, `--alle`, `--json`):
    vor der Liste `verfalle_antraege` (committet). `bestaetigen` zeigt den Antrag (Felder alt →
    neu: alt = Basisversion bzw. der Datei-Abschnitt bei Basis 0; Hash `[:12]`) vor Rechten und
    Code und übergibt den angezeigten `inhalt_hash`.
  - **`geheimnis setzen`** prüft den Namen vor stdin und Rechten; stdin höchstens 64 KB,
    `\r\n` bzw. `\n` am Ende fällt weg; am Terminal `typer.prompt(hide_input,
    confirmation_prompt)` (über `_ist_terminal`, im Test ersetzbar). Ausgabe „gesetzt“ bzw.
    „ersetzt“, nie der Wert. Kürzel aus `aktueller_kontext().kuerzel`.
  - **`uebernehmen`** ohne `--aus-datei` → Exit 1 (in P4b die einzige Quelle).
  - **`FREIGABEWEGE`** (`models/auth.py`, Verfahrensdoku) nennen die neuen Befehle.
  - `tests/test_lader_umbau.py::KEIN_LADER` um `dienst.wirksam`/`geheimnisstand` (und die
    Prüffunktionen aus Schritt 13) ergänzt — sie rufen `lies_abschnitt`, sind aber keine Lader.
  - **Tests:** alle der Liste; dazu `::test_k2_mit_code_und_recht`, `::test_fachfehler_vor_dem_code`,
    `::test_zeigen_mit_herkunft_und_json`, `::test_sperre_gilt_in_der_cli` (aus Schritt 8),
    `::test_antraege_zeigt_aenderung_und_hash`, `::test_antrag_ohne_benutzer_zaehlt_der_anmeldename`,
    `::test_veralteter_antrag_*`, `::test_freigabewege_nennen_die_befehle`,
    `::test_geheimnis_verdeckt_vom_terminal`, `::test_geheimnis_fehlerwege`,
    `::test_geheimnis_mit_benutzern_braucht_code`. `test_liste_nur_ueber_datei` setzt eine
    **kürzere** Freigeberliste (eine längere wäre bei aktivem Vier-Augen ein Antrag).
    TDD: die erste Gruppe rot („No such command“), die Fälle für Anträge und Geheimnisse kamen
    nach dem Code — Mutationsprobe (10 Mutanten, alle rot): Commit bei Verfall, Fachprobe,
    Anzeige vor dem Code, Zeilenumbruch von stdin, Rechte aus `rechte_in`, Recht zum Ablehnen,
    Text-Vorrang, Markierung der Geheimfelder, Terminal-Weiche.

### Schritt 13 — Herkunft, Abweichung, `pruefen` (A43 Fachkern, A53, A122) · P4b

- [x] **`pruefung.herkunft`** (D9, D23; auf `leser.herkunft_roh`) und **`pruefung.pruefe_alles`**,
  dazu der CLI-Befehl `einstellungen pruefen` (aus Schritt 12 hierher, M9). Die Befunde sind:
  - Validierungsfehler je wirksamem Abschnitt (Datei-Werte nach D16 als Warnung)
  - gebrochene Hash-Kette bzw. Lücke in den Versionen (Fehler)
  - Version ohne Journaleintrag (Fehler, über `bezug`)
  - Blatt mit `${` in einer Version an einem Pfad, an dem die Datei keinen Platzhalter hat
    (Fehler, D7/H1). Hat die Datei dort einen, auch mit anderem Namen, gilt er, und es gibt
    keinen Befund (G-N3). accounti selbst speichert keine Platzhalter.
  - Standards weichen vom letzten Eintrag `einstellung_standards` ab (Warnung „nach dem Update
    `accounti db upgrade` ausführen“, D6, G-M4)
  - unbekanntes Feld in der Datei (Warnung, D16/M4)
  - unpassender Standard, z. B. SKR03-Skontokonten unter SKR04 (Warnung, D16)
  - Name der Registry ≠ `mandant.name` (Hinweis, D21)
  - `vollstaendig=false` mit fehlenden Feldern (Warnung)
  - Datei ≠ Datenbank (Hinweis) bzw. Datei nach der letzten Version geändert (Warnung)
  - `kontenrahmen` nur unter `mandant` (Warnung, N1, A53)
  - `mandant.steuernummer` ≠ `elster.steuernummer` (Warnung, A122)
  - unbekannter Abschnitt in der Datei (Warnung)
  - Festlegung mit vorhandenen Datenbank-Versionen („Versionen werden nicht verwendet“, Hinweis)
  - Geheimnis lässt sich nicht entschlüsseln (Warnung, D22)
  - Empfehlung „Vier-Augen für Steuermeldungen einschalten?“, wenn mindestens zwei Benutzer
    `STEUER_FREIGEBEN` haben und der Schalter aus ist (Hinweis, A125; kommt mit dem Feld in P4c)
  - `llm`-Werte, die erst ab P4 wirken (Hinweis, D18)

  Dazu `pruefung.abweichungen(pfad)` für `serve` und der Aufruf in `api/server.py` (aus Schritt 3
  hierher, G-M3): nach `pruefe_schema` je Gesellschaft eine Warnzeile ohne Werte (A43, D23), dazu
  die Warnung zu geänderten Standards (D6).
  *Tests zuerst* in `tests/test_einstellungen_pruefung.py` (`::test_empfehlung_vier_augen` erst
  in P4c):
  - `::test_platzhalter_in_version_ist_fehler` (H1; rohes `INSERT` mit `${HOME}` an einem Pfad ohne
    Platzhalter der Datei → Fehler)
  - `::test_umbenannte_variable_kein_fehler` (Version ohne Platzhalter, Datei von `${SMTP_PASS}` auf
    `${SMTP_PASSWORT}` umgestellt → kein Befund, Exit 0; G-N3)
  - `::test_standards_nach_update_warnung` (D6, G-M4)
  - `tests/test_api_einstellungsstand.py::test_serve_meldet_abweichung_ohne_werte` (caplog:
    Abschnittsname ja, IBAN nein; aus Schritt 3 hierher, G-M3)
  - `tests/test_cli_einstellungen.py::test_pruefen_exit_code` (gebrochene Kette → 1; nur
    Abweichung → 0; aus Schritt 12 hierher, M9)
  - `::test_abweichung_sichtbar_und_uebernehmen_erzeugt_version` (AK27 Fachkern + CLI)
  - `::test_datei_nach_version_geaendert_ist_warnung`
  - `::test_fehlender_abschnitt_keine_abweichung`
  - `::test_kette_gebrochen_fehler` (rohes `INSERT` mit falschem Hash; unter SQLite vorbei am
    `UPDATE`-Trigger)
  - `::test_version_ohne_journal_fehler`
  - `::test_kontenrahmen_nur_unter_mandant_warnt` (AK80)
  - `::test_zwei_steuernummern_warnung` (AK81 P4-Teil)
  - `::test_vollstaendig_false_nennt_felder`
  - `::test_empfehlung_vier_augen`
  - `::test_herkunft_jeder_art`

  **Umgesetzt (P4b, Abschnitt C)** — Abweichungen und Ergänzungen:
  - **`Befund(stufe, abschnitt, text)`** (frozen dataclass), **`pruefe_alles(s, pfad, *,
    name_der_registry=None, kuerzel=None) -> list[Befund]`**, Fehler zuerst. `kuerzel` ohne
    Angabe aus dem Stand (neu `leser.aktuelles_kuerzel()`, auch von `leser.geheimnis`
    genutzt); die CLI gibt `aktueller_kontext().kuerzel` und den Namen der Registry mit.
  - **Gültigkeit:** alle Prüflader einmal im Prüfmodus plus `querpruefungen` über die
    wirksamen Abschnitte. Fehler in einem Abschnitt aus der Datenbank → Fehler („(Version n)“),
    aus der Datei → Warnung, in einem **nicht eingerichteten** Abschnitt (Herkunft Standard,
    etwa `versand` fehlt) → Hinweis „(nicht eingerichtet)“ — sonst warnte jede Installation
    ohne Versand. Fehlende Pflichtfelder einer unvollständigen Version stehen nur unter
    „unvollständig“; Fehler an Platzhalterstellen der Datei → Hinweis „nicht prüfbar“.
    Unpassende Standards (Hinweise von `querpruefungen`) → Warnung.
  - **Platzhalter in Versionen** über **alle** Versionen (nicht nur die neueste), verglichen
    mit den Platzhalterstellen der heutigen Datei.
  - **Standards:** neu `standards_geaendert(s) -> {abschnitt: [felder]}` (auch für `serve`),
    eine Warnung je Abschnitt mit den Feldnamen.
  - **`llm`-Hinweis** nur, solange `llm` aus der Datei kommt, und nur für Felder, die vom
    Standard abweichen — mit Feldnamen, **ohne Wert** (Plan: „0,80 wirkt seit …“).
  - **Unbekannte Felder:** `inventar.UMZUG` (`mandant.kontenrahmen`) ausgenommen, dafür die
    eigene Warnung (N1). Zwei Steuernummern unter Abschnitt `elster`.
  - **Geheimnisse** entschlüsselt `pruefe_alles` direkt mit `bank.tresor.entschluessele`
    (`leser.geheimnis` darf nur an den vier Verbrauchsstellen stehen, Strukturtest); ohne
    `ACCOUNTI_SCHLUESSEL` eine eigene Warnung.
  - **Vier-Augen-Empfehlung** kommt mit dem Feld in P4c (wie geplant). *Umgesetzt (P4c,
    a54776e):* `pruefe_alles(…, berechtigte=None)`; Hinweis unter `elster` „Vier-Augen für
    Steuermeldungen einschalten? …“, wenn `berechtigte(STEUER_FREIGEBEN) ≥ 2` und der Schalter
    aus ist. Die CLI zählt vorab (`befehle/einstellungen._zaehle_berechtigte`); ist die
    Benutzerverwaltung nicht lesbar, entfällt nur die Empfehlung. Tests
    `::test_empfehlung_vier_augen` (sechs Fälle, rot am Verhalten nach dem Parameter) und
    `test_cli_einstellungen.py::test_pruefen_empfiehlt_vier_augen_fuer_steuermeldungen`.
    **Berichtigt (gegnerische Prüfung P4c, verhalten-3, 628a194):** Die Zählung fing nur
    `AuthError` und `KonfigurationError`; eine ungültige, unerreichbare oder in einem
    fehlenden Verzeichnis liegende Systemdatenbank beendete `pruefen` mit Traceback (auf
    `main` Exit 0), eine fehlende SQLite-Datei legte sie an. Jetzt
    `_berechtigte_zur_pruefung`: auch `SQLAlchemyError`, `OSError`, `ValueError` und
    `ImportError` → keine Empfehlung, Hinweis „Systemdatenbank nicht lesbar —
    Vier-Augen-Empfehlung nicht geprüft“ (ohne Adresse), Exit 0; eine eigene
    Systemdatenbank, deren SQLite-Datei fehlt, wird nicht angelegt
    (`test_cli_einstellungen.py::test_pruefen_ohne_lesbare_systemdatenbank`). ~~**Offen
    (bewusst):** Die Empfehlung liest den geladenen Schalter, nicht `wirksamer_schalter` —
    legt eine Datei `elster` mit `vier_augen: false` fest, empfiehlt sie das Einschalten,
    obwohl die Datenbank-Version es schon tut (nur eine Empfehlung, kein Schutz).~~
    **Behoben nach der Nachprüfung der Nachbesserung** (Einordnung a, c59931a):
    `_befunde_empfehlung` fragt `elster.freigabe.wirksamer_schalter(geladen).an`
    (`test_einstellungen_pruefung.py::test_keine_empfehlung_wenn_die_version_einschaltet`).
    **Neu dabei** (Einordnung b, b2c1ba3; tests-doku-n2 „Folgepunkt“): Hinweis unter `elster`,
    wenn der geladene Stand den Schalter einschaltet, aber keine Datenbank-Version
    (`wirksamer_schalter(False).an` falsch, Datenbank lesbar) — `_geladener_schalter`,
    `_befunde_schalter`, Texte `NUR_AUS_DER_KONFIGURATION` („elster.vier_augen kommt nur aus
    der Konfiguration — ohne Registry oder ohne eingerichtete Benutzer kann eine eigene
    --config ihn übergehen; festhalten mit accounti einstellungen setzen elster.vier_augen
    true --grund …“) und `NUR_AUS_DER_KONFIGURATION_FESTGELEGT` (Zusatz „ (dafür elster
    vorübergehend aus einstellungen.festgelegt nehmen)“, weil `setzen` einen festgelegten
    Abschnitt abweist); ohne Werte, Exit 0; unlesbare Datenbank: kein Hinweis (der Schalter
    gilt dann ohnehin als an). Tests
    `test_einstellungen_pruefung.py::test_hinweis_wenn_vier_augen_nur_aus_der_konfiguration`,
    `::test_kein_hinweis_wenn_die_version_den_schalter_einschaltet` und der CLI-Teil in
    `test_cli_einstellungen.py::test_pruefen_empfiehlt_vier_augen_fuer_steuermeldungen`.
    **Nach der Gegenprüfung der Nachbesserung** (r3-n3, 47f4b76): Der Zusatz passt zur Art der
    Festlegung (`leser.festlegung(pfad)` → `(quelle: datei?, festgelegt)`):
    `NUR_AUS_DER_KONFIGURATION_FESTGELEGT` nur bei `festgelegt: [elster]`,
    `NUR_AUS_DER_KONFIGURATION_QUELLE` bei `einstellungen.quelle: datei` („ (dafür
    einstellungen.quelle: datei vorübergehend aus der Datei nehmen — das gibt alle Abschnitte
    frei)“; vorher stand dort der Weg über die Liste, die es dann nicht gibt),
    `NUR_AUS_DER_KONFIGURATION_QUELLE_UND_FESTGELEGT` bei beidem. Tests
    `::test_hinweis_wenn_vier_augen_nur_aus_der_konfiguration[ohne|festgelegt|quelle_datei|beides]`,
    `::test_der_weg_aus_dem_hinweis_traegt` (ohne die genannte Festlegung nimmt `setzen` den
    Schalter an, danach kein Hinweis; bei beidem reicht `quelle` allein nicht) und
    `test_cli_einstellungen.py::test_pruefen_nennt_bei_quelle_datei_den_passenden_weg`.
  - **`serve`:** `api/server.einstellungsstand(dienste) -> list[str]`, gelb auf stderr nach
    der Prüfung der Benutzer: je Gesellschaft „Einstellungen <kürzel>: n Abschnitt(e) weichen
    von der Datei ab (…) — es gilt die Datenbank; Einzelheiten: accounti einstellungen
    pruefen“ und die Standards-Zeile; mit Kürzel statt Name (der Name stammt aus `mandant`).
    Ist die Datenbank nicht lesbar: „nicht prüfbar“, der Start geht weiter. **Berichtigt
    (gegnerische Prüfung P4b, verhalten-2):** Bis dahin fing `api/server.einstellungsstand` nur
    `KonfigurationError`; eine unlesbare Gesellschaft hielt den ganzen Start an. Jetzt auch
    `EinstellungenNichtLesbar`, `EinstellungsquelleFehlt`, `SQLAlchemyError` und `OSError` —
    Zeile „Einstellungen <kürzel>: nicht prüfbar — accounti einstellungen pruefen“ ohne
    Ursache (sie kann eine URL mit Kennwort enthalten). `pruefe_alles` ruft die
    Querprüfungen mit Sitzung (verhalten-4: eingerichtete Bankkonten zählen).
    `test_serve_meldet_abweichung_ohne_werte` prüft Ausgabe **und** `caplog`.
  - **CLI `pruefen`:** Zeilen „Fehler|Warnung|Hinweis <abschnitt>: <text>“, Summe, `--json`
    (Liste der Befunde), Exit 1 bei mindestens einem Fehler.
  - **Tests:** alle der Liste außer `::test_empfehlung_vier_augen` (P4c);
    `::test_abweichung_sichtbar_und_uebernehmen_erzeugt_version` heißt
    `::test_uebernehmen_beseitigt_die_abweichung` (CLI-Teil: `test_cli_einstellungen.py::
    test_uebernehmen_mit_grund`). Dazu `::test_abweichung_normalisiert`,
    `::test_ungueltige_version_fehler_ungueltige_datei_warnung`, `::test_abweichung_ist_hinweis`,
    `::test_datei_befunde`, `::test_geheimnis_nicht_entschluesselbar_warnung`,
    `::test_keine_werte_in_befunden`, `::test_unpassender_standard_nur_warnung`,
    `::test_nicht_eingerichteter_abschnitt_ist_hinweis`,
    `::test_beispielkonfiguration_ohne_fehler_und_warnung` (AK80) und
    `test_cli_einstellungen.py::test_pruefen_geheimnis_nicht_entschluesselbar`. TDD: 13 rot
    gegen einen Stummel (`pruefe_alles` → `[]`), CLI rot („No such command“), `serve` rot;
    die übrigen nach dem Code mit Mutationsprobe (10 Mutanten; drei überlebten zuerst und
    führten zu schärferen Tests: Platzhalter an umbenannter Stelle, `llm` mit Standardwert,
    gleicher Name in der Registry).

### Schritt 14 — Export und Rundlauf (A50) · P4c

- [x] **`einstellungen/export.py`**: vollständige YAML aller wirksamen Abschnitte in der
  Reihenfolge der Beispielkonfiguration. Unbekannte Datei-Abschnitte werden übernommen, die
  Betriebsabschnitte aus der Datei ebenfalls, damit die Ausgabe eine vollständige Datei ist.
  - Je Abschnitt steht ein Kommentar mit der Herkunft („# elster: Datenbank, Version 4 vom
    21.10.2026, jan“).
  - Geheimfelder: der `${VAR}` der Datei, sonst `${ACCOUNTI_GEHEIMNIS_<NAME>}` mit Kommentar
    „Wert als Umgebungsvariable bereitstellen“.
  - `elster.pin` steht als Kommentar mit dem Weg über `elster pin`.
  - Datenbank-Adressen aus `database` und `gesellschaften[].datenbank` gehen durch
    `ohne_passwort` (Passwort als `***`, Kommentar „Passwort ergänzen oder `${VAR}`“); ein `${…}`
    der Datei bleibt stehen (Prüfbefund N12).
  - Ein Kopfkommentar erklärt `einstellungen: {quelle: datei}`.
  - Geschrieben wird mit `--ziel` als neue Datei (keine Überschreibung ohne `--ueberschreiben`),
    sonst auf stdout.

  *Tests zuerst* in `tests/test_einstellungen_export.py`:
  - `::test_rundlauf_gleiche_wirksame_werte` (AK33: Versionen in drei Abschnitten, Export,
    `einstellungen: {quelle: datei}` ergänzt, gleiche Lader-Ergebnisse; Geheimnisse mit gesetzter
    Umgebungsvariable gleich)
  - `::test_geheimnis_als_platzhalter` (AK32)
  - `::test_datenbank_passwort_geschwaerzt` (`database: postgresql+psycopg://u:geheim@h/db` →
    `geheim` steht nicht im Export; N12)
  - `::test_export_ist_gueltiges_yaml_ohne_anker`
  - `::test_herkunft_als_kommentar`
  - `::test_ziel_wird_nicht_ueberschrieben`

  **Umgesetzt (P4c, abe84aa · 6b1fbf1 · f3a52c5 · bcf83ee · a91a61e)** — Abweichungen und
  Ergänzungen (der Code gilt):
  - **Schnittstelle** wie geplant: `exportiere(s, pfad) -> str`, dazu `REIHENFOLGE` (die
    Abschnitte der Beispielkonfiguration samt der dort auskommentierten `einstellungen` und
    `gesellschaften`; Strukturtest gegen `config/accounti.example.yaml`). Danach weitere
    Abschnitte des Inventars (`bwa`), dann unbekannte der Datei in ihrer Reihenfolge.
    `exportiere` steht in `test_lader_umbau.KEIN_LADER` (liest `lies_abschnitt`, ist kein
    Lader).
  - **Welche Abschnitte:** Version der Datenbank immer; Datei, festgelegt und Betrieb nur, wenn
    die Datei den Abschnitt hat (ein leerer wäre für die Lader ein anderer als ein fehlender);
    `einrichtung` (nur Datenbank) bleibt dort, nur eine Kommentarzeile „… nur in der Datenbank
    (Einrichtung der Oberfläche), nicht exportiert“.
  - **Herkunft** als Text von `pruefung.Herkunft` (Skizze 7) ohne `abweichend` (das lädt die
    Modelle; der Export zeigt ohnehin den wirksamen Stand). Unbekannte: „… Datei P
    (unbekannter Abschnitt, übernommen)“. Hinweise (je Feld eine Zeile „# pfad: …“) stehen
    unter der Herkunftszeile, über dem Abschnitt. Jede Kommentarzeile ist maskiert
    (`anzeige.maskiere`, dazu U+2028/U+2029, Surrogate, U+FFFE/FFFF).
  - **Geheimfelder** (`inventar.GEHEIMFELDER`): ein Wert mit `${VAR}` der Datei bleibt (er geht
    dem Geheimnis vor). Sonst — Geheimnis der Datenbank gesetzt oder Klartext in der Datei —
    `${ACCOUNTI_GEHEIMNIS_<PFAD>}` mit „Wert als Umgebungsvariable … bereitstellen“ (bei einem
    Geheimnis der Datenbank: „oder die Zeile löschen: dann gilt das Geheimnis der Datenbank“);
    fehlende Ebenen werden angelegt, eine andere Ebene bleibt unberührt (dann nur der Hinweis).
    Ohne gesetztes Geheimnis kein Platzhalter (der Lader nähme eine fehlende Variable sonst
    als Fehler). `elster.pin` steht nie da (ein Schlüssel `pin` fällt weg), nur der Hinweis auf
    `elster.eric.pin_datei` + `accounti elster pin` bzw. `einstellungen geheimnis setzen`.
  - **Ergänzung (fail-closed):** Auch unter Schlüsseln, die nach Geheimnis klingen (Muster wie
    `json_http._GEHEIM`, dazu „kennwort“, „geheim“; außer `passwort_mindestlaenge`,
    `cookie_sicher`) und in allem darunter wird ein Wert zum Platzhalter — auch in unbekannten
    Abschnitten; Platzhalter (`${VAR}`, `{zugang}`, mit festem Präfix wie „Bearer “) und
    Wahrheitswerte bleiben. Jede Adresse mit `://` (nicht nur `database` und Registry) geht
    durch `ohne_passwort(…, platzhalter=True)`, dazu `***` für Token-Parameter der Abfrage
    (`token`, `api_key`, `secret`, `sig`, …), Hinweis „Passwort ergänzen oder ${VAR}“.
  - **Registry:** `gesellschaften` hat auf `main` `systemdatenbank` und `eintraege: {kürzel:
    {datenbank, …}}` (keine Liste wie im Plan, „`gesellschaften[].datenbank`“); beide gehen
    durch `ohne_passwort`.
  - ~~**`ohne_passwort` gehärtet** (`betrieb/kontext.py`): schwärzt bis zum letzten „@“ (ein
    unkodiertes @, ?, # oder / im Passwort ließ mit `[^@]*` dessen Rest stehen) und
    `password=` der Abfrage~~ (überholt, siehe unten); `platzhalter=True` lässt ein Passwort
    stehen, das nur `${VAR}` ist. Wirkt auch in `gesellschaft zeigen`, `sicherung` und
    `db upgrade`.
  - **YAML:** `SafeDumper` ohne Aliase (geteilte Objekte der Datei ausgeschrieben); Texte mit
    Steuer-, Bidi- oder Umbruchzeichen in doppelten Anführungszeichen, Bidi als `\uXXXX`
    (PyYAML schreibt sie mit `allow_unicode` sonst roh, U+2028 sogar in einfachen
    Anführungszeichen); bleibt doch eins stehen, bricht der Export ab. Ein Anker der Datei,
    der auf sich selbst verweist, ist eine Meldung ohne Werte, ebenso zu tiefe Verschachtelung.
  - **CLI:** ohne Rechteprüfung wie `zeigen` (D12). `--ziel` legt die Datei mit `O_EXCL` und
    `0600` an (folgt keinem Link); `--ueberschreiben` schreibt über `tempfile.mkstemp`
    daneben und `os.replace`; `--ueberschreiben` ohne `--ziel` ist ein Fehler. Meldungen gehen
    nach stderr (`_fehler(…, err=True)`, `_sitzung(…, err=True)`), stdout trägt nur das YAML;
    jeder Fehler Exit 1 ohne Traceback.
  - **G-N5:** Die Downgrade-Meldung der Migration nennt jetzt auch „accounti einstellungen
    export --ziel DATEI“ (`test_migration_einstellungen.py`, beide Downgrade-Tests).
  - **Tests** (`tests/test_einstellungen_export.py`, 25): die sechs des Plans; der Rundlauf
    setzt Versionen in `mandant`, `elster` (Periodenwert und `vier_augen` aus Schritt 11) und
    `zahlung` sowie Geheimnisse (SMTP, LLM, PIN), lädt alle `inventar.LADER` vor und nach dem
    Export (gegen dieselbe und eine leere Datenbank) und vergleicht die Modelle ohne
    Geheimfelder, die wirksamen Geheimnisse (`Modell or geheimnis()`) mit gesetzter
    Umgebungsvariable. Dazu Klartext, Steuerzeichen, Reihenfolge, Festlegung, Anker auf sich
    selbst, Zwischendatei, CLI (stdout, `--ziel`, Fehlerwege, Hilfe, Registry mit `-g`),
    `ohne_passwort` (7 Fälle) und ein Strukturtest: Jedes Modellfeld, dessen Name nach
    Geheimnis klingt, ist eines oder steht in `_KEIN_GEHEIMNIS`. TDD: rot gegen einen Stummel
    (`exportiere` → `""`, CLI „No such command“), die nach dem Code ergänzten Fälle mit
    Mutationsprobe (27 Mutanten, alle rot; zwei überlebten zuerst und führten zu schärferen
    Tests: Bidi ohne weiteres Steuerzeichen, Klartext in `webhook.url`).
  - **Offen (Schritt 17):** die Doku-Bausteine zu `export` (README, CHANGELOG,
    `docs/betrieb.md`).
  - **Nach der gegnerischen Prüfung P4c:**
    - **Schwärzung nur des Passworts** (verhalten-2, sicher-3, 5c1bf42): Die Regel „bis zum
      letzten „@““ schwärzte Freitext mit Adresse und E-Mail („(siehe https://firma.example):
      buchhaltung@firma.example“) bis zur E-Mail, und Text mit Port vor einem „@“ in Pfad
      oder Abfrage — der Export änderte so Mahntexte und Adressen still, der Rundlauf ergab
      andere Werte. Jetzt nur das Passwort der Zugangsdaten (Lesart von
      `rechner_der_adresse`, `protokoll.ende_der_zugangsdaten`) und Abfrageparameter mit
      Passwort-Bedeutung (`kontext.PASSWORT_ABFRAGE`: `password`, `passwort`, `passwd`,
      `pwd`, `sslpassword`; Schlüssel %-dekodiert, ohne Groß-/Kleinschreibung); in Freitext
      nur `schema://benutzer:passwort@`. Der Export nimmt dazu `_GEHEIME_ABFRAGE` (`token`,
      `access_token`, `api_key`, `apikey`, `key`, `secret`, `client_secret`, `sig`,
      `signature`, `auth`, `code`); der Hinweis „Passwort als *** geschwärzt“ steht nur an
      Feldern, deren Wert sich ändert. Preis (fail-closed): Hat eine Adresse ein Passwort
      und ein „@“ im ersten Pfadabschnitt, wird bis zu diesem „@“ geschwärzt; ohne Pfad ist
      „rechner:port?…@“ bzw. „…#…@“ ein Passwort mit „?“ bzw. „#“ (Lesart von
      `rechner_der_adresse`; Gegenprüfung der Behebung, tests-doku-n1, fa09e75), und ein
      „@“ mit Text davor im ersten Pfadabschnitt beendet auch ohne Passwort Zugangsdaten
      („https://dav.example:8443/user@example.com/cal“ →
      „https://dav.example:***@example.com/cal“; Nachprüfung der Nachbesserung,
      tests-doku-m2: Docstrings, CHANGELOG und Testkommentar sagten vorher „hinter einem
      Pfad“ ohne diese Einschränkung; der Fall steht jetzt in `GESCHWAERZT`, die Adresse
      mit dem „@“ im zweiten Pfadabschnitt in `UNVERAENDERT`). Tests
      `::test_ohne_passwort_laesst_texte_ohne_passwort`,
      `::test_rundlauf_texte_und_adressen_ohne_passwort`, `::test_ohne_passwort_platzhalter`
      und die Tabellen `UNVERAENDERT`/`GESCHWAERZT`.
    - **Wieder geschwärzt, was `main` schwärzte** (Nachprüfung der Nachbesserung, code-m2,
      c0d00f7): `kontext._ZUGANG_IM_TEXT` lässt im Passwort einer Adresse im Text „#“ und
      „?“ zu (Klasse `[^\s/@]+`); `_ganze_adresse` liest einen Wert nur noch als Satz, wenn
      hinter vollständigen Zugangsdaten ein Satz folgt, wenn Leerraum am Trenner UND im
      Benutzer steht oder wenn eine weitere Adresse folgt (`_WEITERE_ADRESSE`);
      `ohne_passwort` schickt auch den Rest hinter der ersten Adresse durch das Textmuster
      (zwei Adressen in einem Wert). Fünf neue Fälle in `GESCHWAERZT`, einer in
      `UNVERAENDERT` (Wächter für die Regel „weitere Adresse“); je Familie und Regel eine
      Mutation, alle rot. Korpus mit SQLAlchemy `make_url` als Orakel (1734 bzw. 1752
      Fälle): Rückfälle gegenüber `main` 191 → 78, kein Text ohne Passwort verändert (nur in
      diesem Korpus — der größere der Gegenprüfung fand sieben Texte ohne Passwort, die
      53881ed ließ, nächster Punkt). Die 78 und die Kehrseite stehen unter Grenzen
      („Schwärzen ist eine Heuristik“).
    - **Satz hinter einer Zahl, weitere Adresse am Trenner** (Gegenprüfung der Nachbesserung,
      r3-n1, r3-n2, code-m2; 585e82f, fe4190d, 02c29bd): `_ganze_adresse` liest einen Wert
      zusätzlich als Satz, wenn der Benutzer Leerraum enthält, eine Ziffer direkt hinter dem
      Doppelpunkt steht (Uhrzeit „08:00“, Telefon „089:1234“, „Ref:4711“) und im Passwort ohne
      „@“ nach einem weiteren Wort ein Satz-Doppelpunkt folgt (`_SATZ_NACH_EINEM_WORT`;
      „https://pay.firma.example — Hotline 08:00–18:00, Fragen: a@firma.example“ bleibt).
      Die Regel „weitere Adresse“ gilt nur noch, wenn der Benutzer Leerraum enthält und mit
      dem Schema einer weiteren Adresse endet, das Passwort also mit „//“ beginnt
      (`_SCHEMA_AM_ENDE`, auch „—https://“); „ schema://“ im Passwort macht keinen Satz
      mehr. Leerraum nur am Ende des Benutzers („u :pw“) zählt nicht als Leerraum im
      Benutzer. Vier Texte und „—https://“ in `UNVERAENDERT`, zehn Fälle in `GESCHWAERZT`
      (Wächter je Bedingung); jede Bedingung per Mutation rot. Korpus der Gegenprüfung (1851
      Fälle): Rückfälle gegenüber `main` 91 → 81, keiner gegenüber 53881ed; Texte ohne
      Passwort, die 53881ed ließ, ändert nur noch die benannte Kehrseite (fünf). Grenzen
      unter „Schwärzen ist eine Heuristik“.
    - **Nur reine Platzhalter** (sicher-2a, 4a21ac6): `_platzhalter` nimmt nur einen ganzen
      Platzhalter (`${VAR}` oder `{zugang}`, höchstens mit festem Präfix wie „Bearer “;
      `fullmatch`); in Geheimfeldern nur `${VAR}` als ganzer Wert (`_nur_variable`).
      `hunter2-${X}` oder `sk-live-1234${X}` gingen vorher im Klartext in den Export.
    - **Mehr Geheimnamen** (sicher-2b, 4a21ac6): `_GEHEIMER_NAME` kennt `zugang`
      (Wortanfang), `pin`, `pass`, `sig` (als Wort) und `schlüssel`/`schluessel` (als Wort)
      — außer fachlichen Schlüsseln (`_FACHLICHER_SCHLUESSEL`: BU-, Steuer-, USt-,
      Buchungs-, Konten-, Kostenstellenschlüssel); `pin_datei` und `zugang_tage` stehen in
      `_KEIN_GEHEIMNIS`. Strukturtest `::test_geheime_und_fachliche_namen`, dazu
      `::test_nur_reine_platzhalter_bleiben`, `::test_teilplatzhalter_und_deutsche_namen_nie_im_export`.
    - **Kopf nennt die Grenzen der Datei** (fach-2, 7468937): „Für Abschnitte aus der Datei
      gibt es keinen Versionsverlauf, keine Sperren abgeschlossener Zeiträume (A46) und
      keine Meldepflicht — wer dort gesperrte Periodenwerte ändert, ändert sie rückwirkend.
      elster.vier_augen kann die Datei nur einschalten.“ (`::test_kopf_nennt_die_grenzen_der_datei`);
      seit c35ebd4 (tests-doku-n2) genauer: „Schaltet eine Version der Datenbank
      elster.vier_augen ein, kann die Datei es nicht abschalten.“
      Eine Prüfung der Sperren gegen Datei-Werte ist ein Folgepaket (Grenzen).
    - **Offen (bewusst):** Die Heuristik erkennt ein Geheimnis nur an Geheimfeld,
      Schlüsselname oder Adressform; ein Kennwort in einem neutralen Feld geht in den Export
      (Grenze im Handbuch). Ein Schlüssel wie `access_code` klingt nicht geheim (der Wert
      bleibt sichtbar); ein festes Präfix vor einem Platzhalter, das selbst ein Geheimnis ist,
      erkennt der Export nicht.

### Schritt 15 — Verfahrensdokumentation zum Stichtag (A51) · P4c

- [x] **`accounti verfahrensdoku --stichtag JJJJ-MM-TT`** (Standard heute): Die Option füllt den
  vorhandenen Parameter `stand: date` von `erzeuge` (Prüfbefund N2; kein neuer Parameter).
  `erzeuge` arbeitet unter `mit_quelle(DatenbankQuelle(db_url oder session.get_bind()),
  stichtag=Ende des Tages von stand)`, damit der Stichtag auch ohne `db_url` greift.
  - Neu ist der Anhang „Änderungen der Einstellungen“ aus `verlauf(s, bis=stichtag)`: Datum,
    Abschnitt, Feld, alt → neu (ohne Geheimnisse), Person, Grund, Quelle, Antrag. Die Einträge
    `einstellung_standards` bis zum Stichtag stehen darin als „Standard (Programmstand)“ (D6,
    G-M4).
  - Die Zeile „Einstellungen: Quelle je Abschnitt“ nennt Datei bzw. Datenbank vN.
  - Vor der ersten Version steht ein Hinweis, dass die Datei keinen eigenen Verlauf hat (Grenzen).
  - Liegt der Stichtag vor heute, sagt der Kopf: „Einstellungen zum Stichtag; Benutzer, Rollen
    und Mengenangaben nach heutigem Stand der Datenbank“. Das Dokument mischt sonst unbemerkt
    zwei Stände.
  - Die Fassung (SHA-256) im Journal enthält den Stichtag.

  *Tests zuerst* in `tests/test_pruefung_verfahrensdoku.py`:
  - `::test_stichtag_vor_aenderung_alter_wert`
  - `::test_stichtag_nach_aenderung_neuer_wert`
  - `::test_anhang_aenderungen_ohne_geheimnisse` (AK34, beide mit Anhang)
  - `::test_anhang_nennt_standardaenderung` (Standard-Eintrag vor dem Stichtag erscheint, danach
    nicht; D6, G-M4)
  - `::test_quelle_je_abschnitt`
  - `::test_stichtag_ohne_db_url_aus_der_sitzung` (N2)
  - `::test_kopf_kennzeichnet_gemischten_stand` (N2)
  - `::test_vier_augen_zeilen` (AK100)

  **Umgesetzt (P4c, a2139d6)** — Abweichungen und Ergänzungen:
  - **Quelle immer aus der Sitzung:** `erzeuge` liest die Versionen über
    `DatenbankQuelle(engine=session.get_bind())` (eine `Connection` als Bindung über ihre
    Engine), nicht „`db_url` oder Bindung“. ~~`db_url` dient nur noch der Angabe des
    Datenbanksystems~~ (überholt, siehe unten: seit 6e94ecd auch das Datenbanksystem aus der
    Sitzung): Eine Angabe, die nicht zur Sitzung passt (Tests mit
    `db_url="sqlite:///x.db"`), läse sonst eine fremde oder keine Datenbank.
  - **`leser.zum_stichtag(quelle, stichtag)`** statt `mit_quelle(…, stichtag=…)`: ein eigener
    `Stand` für den Block, der die Grenzen des umgebenden Stands übernimmt (Konfiguration der
    gebundenen Gesellschaft mit `streng`, `fremde_pfade`, Kürzel, angeheftete Dateien) — sonst
    höbe der Stichtag den Schutz des Befehls auf (D5; `::test_stichtag_gilt_auch_unter_dem_stand_des_befehls`:
    unter `neuer_stand` mit fremder Konfiguration bleibt `EinstellungsquelleFehlt`).
  - **Anhang:** Tabelle `| Datum | Abschnitt | Feld | alt → neu | Person | Grund | Quelle |
    Antrag |`, je geändertes Feld eine Zeile, Abschnitt mit Version („mandant v2“), Antrag als
    „Antrag N“; eine Version ohne Feldänderung (nur Geheimfelder) als „keine Feldänderung“.
    Werte als JSON über `export.geschwaerzt` (neu, mit `klingt_geheim` und `ohne_zugang` aus
    dem Export): Passwörter und Token in Adressen `***`, Werte unter Schlüsseln, die nach
    Geheimnis klingen, `***` — auch wenn ein Segment des flachen Feldpfads so klingt
    (`smtp.zugang_token`); Geheimfelder fehlen ganz (`verlauf`). Person, Grund und Werte
    maskiert (`anzeige.maskiere`, `|` als `\|`).
  - **Standards (D6, G-M4):** Ein späterer Eintrag `einstellung_standards` bis zum Stichtag
    steht je geändertem Feld als Quelle „Standard (Programmstand)“ in der Tabelle; der **erste**
    Eintrag je Abschnitt (der festgehaltene Ausgangsstand, rund 280 Felder) steht nicht als
    Zeilen da, sondern als eine Zeile „Ausgangsstand der Standards festgehalten (Werte im
    Journal, Vorgang einstellung_standards): TT.MM.JJJJ: Abschnitte …“.
  - **Hinweis zur Datei** steht immer im Einleitungstext des Anhangs (nicht nur vor der ersten
    Version), mit dem Weg zu einem Ausgangsstand (`uebernehmen --aus-datei --grund
    "Ausgangsstand"`).
  - **Kopf:** Vor heute zusätzlich „ebenso Bankkonten, gelernte Regeln, Festschreibungen und
    Journal; Abschnitte aus der Konfigurationsdatei und die Regeldatei zeigen deren heutigen
    Stand“.
  - **Stichtag in der Zukunft** wird abgewiesen (`pruefe_stichtag`, `ValueError`; CLI Exit 1
    „Stichtag … liegt in der Zukunft — …“, keine Datei): Ein Dokument „zum 31.12.“ am 20.12.
    sähe aus wie ein Nachweis, beschriebe aber den heutigen Stand. Ein Stichtag **vor jeder
    Buchung** ist erlaubt; Perioden fragen das Jahr des Stichtags
    (`::test_stichtag_vor_jeder_buchung`). Ungültiges Datum: „--stichtag: '…' ist kein Datum“.
  - **Journal:** `vermerke(…, stichtag=)` schreibt `"stichtag": "JJJJ-MM-TT"` in `nachher`;
    die Änderungshistorie hat die Spalte „Stichtag“ (ältere Fassungen „—“).
  - **Ergänzung — Maskierung:** Auch Rollen-, Freigeber-, Perioden- und Regeltabellen zeigen
    Namen und Gründe maskiert (vorher roh; eine Person mit Bidi-Zeichen hätte die Tabelle
    verdreht).
  - **Tests** (15 in `test_pruefung_verfahrensdoku.py`, dazu
    `test_elster_vier_augen.py::test_verfahrensdoku_nennt_den_schalter`): die acht des Plans und
    `::test_stichtag_vor_der_ersten_version_gilt_die_datei`, `::test_anhang_maskiert_freitext`,
    `::test_stichtag_gilt_auch_unter_dem_stand_des_befehls`,
    `::test_stichtag_in_der_zukunft_abgewiesen`, `::test_stichtag_vor_jeder_buchung`,
    `::test_cli_stichtag` (Journal, Fehlerwege, Hilfe über `click.unstyle`, auch mit
    `GITHUB_ACTIONS=true`). TDD: alle 16 rot am Verhalten (Zusicherungen, DID NOT RAISE, „No
    such option: --stichtag“), keiner am Import. Mutationsprobe mit 19 Mutanten (u. a. ohne
    Stichtag im Schnappschuss, ohne Maskierung von Werten, Grund, Freigebern und Perioden,
    ohne Schwärzung, ohne Grenzen des Befehls, Zukunft erlaubt, Standards ohne Zeitgrenze,
    Kopf verkehrt, Stichtag nicht im Journal): 19 von 19 rot; zwei der ersten 18 überlebten
    zuerst (Schlüsselpfad nicht geprüft, Freigeber nicht maskiert) und führten zu schärferen
    Tests, dabei kam der Mutant für die Perioden-Tabelle dazu. Die gegnerische Prüfung P4c
    fand sechs weitere Stellen ohne Test (tests-2; „19 von 19“ galt nur für die gewählten
    Mutanten) — siehe unten.
  - **Nach der gegnerischen Prüfung P4c:**
    - **Vier-Augen-Zeile** (cfc6110, Folge aus sicher-1): nennt den wirksamen Schalter
      (`wirksamer_schalter`) — legte die Datei `elster` mit `vier_augen: false` fest, stand
      dort „nein“, obwohl die Datenbank-Version die Abgabe an zwei Personen bindet
      (`test_elster_vier_augen_schalter.py::test_verfahrensdoku_nennt_den_wirksamen_schalter`).
    - **Datenbanksystem aus der Sitzung** (Bau-Punkt, 6e94ecd): `_Doku.dialekt` =
      `session.get_bind().dialect.name`; „Datenbank …“ in Abschnitt 1 und „SQLite-Trigger“ in
      Abschnitt 3 kommen daraus (vorher ohne `db_url` „unbekannt“, mit abweichender `db_url`
      deren System). `db_url` dient nur noch zum Erkennen einer gleichen Systemdatenbank
      (`::test_datenbanksystem_aus_der_sitzung`). Unter PostgreSQL nicht von Hand angesehen;
      seit der Nachprüfung der Nachbesserung (9df3412) prüft
      `::test_datenbanksystem_postgresql` (`@mit_postgresql`, Fixture `pg_datenbank`) die
      Zeile „Datenbank postgresql“, „(ORM-Sperre)“ ohne „SQLite“, mit und ohne `db_url`, und
      dass weder Adresse noch Passwort im Text stehen — lokal übersprungen (kein PostgreSQL
      auf dem Server), der Lauf gehört zur PostgreSQL-Strecke (Schritt 17). Damit der Zweig
      auch lokal geprüft ist, täuscht `::test_sqlite_trigger_nur_unter_sqlite` (Gegenprüfung
      der Nachbesserung, pg-test, 5d8bf8f) das Datenbanksystem der Sitzung vor (`postgresql`,
      `mysql`): „Datenbank …“ mit dessen Namen, im Journal nur die ORM-Sperre.
    - **Feldnamen im Anhang maskiert** (verhalten-4, 49d4be5): Feld der Versionen, Abschnitt
      und Feld der Standards (`::test_anhang_maskiert_feldnamen`).
    - **Kopfdaten maskiert** (tests-3, dfac97b): Unternehmen, Anschrift, USt-IdNr. und
      Steuernummer in Abschnitt 1 über `_frei`.
    - **Maskierung je Stelle getestet** (tests-2, da66b84):
      `::test_maskiert_freitext_an_allen_stellen` (Titel, Regel angelegt/deaktiviert von und
      Grund, Rollenname und Personen, Periodengrund und geöffnet von, Person der
      Änderungshistorie, Person und Grund der Standards); 11 von 11 Mutanten rot.
    - **Zeilentrenner** (sicher-4, 0b91ebc, 074e5f2): U+2028/U+2029 sind Steuerzeichen
      (`anzeige._STEUERND`), `als_pdf` trennt nur am Zeilenumbruch
      (`::test_pdf_trennt_zeilen_nur_am_zeilenumbruch`,
      `::test_grund_mit_zeilentrenner_bleibt_eine_zeile`). Markdown/HTML in Freitext bleibt
      unescapt (Grenzen).
    - **Jeder Freitext maskiert** (Nachprüfung der Nachbesserung, code-m3 und Einordnung d,
      e3ba779): `aufgaben.erinnerung.eskalation_an` ging roh ins Dokument — ein Zeilenumbruch
      im Wert begann eine eigene Zeile „# …“, die `als_pdf` als Überschrift setzte (schon auf
      `main`); weitere Freitexte liefen nur über `_zelle` (nur `|` und Zeilenumbruch). Jetzt
      läuft jeder Text aus Datei, Datenbank oder Aufruf über `_frei` bzw. in Tabellen über
      `maskiere`: LLM-Modell, Regeldatei (Pfad, „fehlerhaft“), Kontenrahmen und Konten,
      Postfach (Name, Host, Benutzer, Ordner), Webhook-Host, Connector (Name, Typ, Fehler der
      `basis_url`), Bankkonten (Bezeichnung, IBAN, Sachkonto, Provider), gelernte und eigene
      Regeln, Benutzerliste, Schwellen und belegfreie Regeln, Vorgänge, Belegarchiv, Bezug,
      Quelle im Anhang, Pfad der Konfiguration und ihr Fehlertext.
      `::test_freitext_bleibt_an_jeder_stelle_eine_zeile` (19 Stellen; kein ESC, U+202E,
      U+2028 roh, keine Zeile „# Eingeschleust“, im PDF kein Stück größer als 9 pt); vorher 18
      von 19 rot im Verhalten, die Stelle „Regeldatei fehlerhaft“ (schon über `repr`) und der
      Ordner per Mutation belegt; je Stelle eine Mutation rot.
    - **Heute festgelegte Abschnitte gekennzeichnet** (fach-3, f191527): `_uebergangen`
      findet Abschnitte, die die Datei heute festlegt und die bis zum Stichtag Versionen
      haben; Quelle je Abschnitt „heute in der Datei festgelegt — zum Stichtag lag
      Datenbank-Version N vor (siehe Anhang)“, dazu ein Satz im Kopf (nur vor heute) und in der
      Einleitung des Anhangs. Die Werte bleiben der heutige Datei-Stand
      (`::test_stichtag_kennzeichnet_heute_festgelegte_abschnitte`; Mutationen 5 von 5 rot).
    - **Anhang wie `verlauf`** (b547bb4, verhalten-2, sicher-2): Werte über
      `export.geschwaerzt_im_feld` (dieselbe Heuristik wie `einstellungen verlauf`); Texte mit
      Adresse und E-Mail bleiben (`::test_anhang_laesst_texte_ohne_passwort`), deutsche
      Geheimnamen und `code=` werden geschwärzt (`::test_anhang_schwaerzt_deutsche_namen_und_code`).

### Schritt 16 — Sicherung und Aufbewahrung (A52) · P4b

- [x] **Sicherung**: Die neuen Tabellen laufen über `Base.metadata` automatisch mit, es gibt keine
  Ausnahmeliste. **Aufbewahrung**: `Unterlage.ORGANISATION` (10 Jahre, `_NR1`) und `BESTAND` um
  `einstellungen` (`erstellt_am`) und `einstellungsantraege` (`erstellt_am`) ergänzt. Die Zeile
  sagt „wird nicht ausgesondert (Verlauf der Verfahrensdokumentation)“ statt eines Datums.
  `geheimnisse` sind keine Unterlage und erscheinen nicht im Bericht.
  *Tests zuerst*:
  - `tests/test_betrieb_sicherung.py::test_einstellungen_antraege_geheimnisse_im_rundlauf` (AK35:
    Wiederherstellung in eine leere Umgebung, Hash-Kette gültig, `geheimnis()` mit demselben
    Schlüssel entschlüsselbar, mit anderem Schlüssel `TresorError`)
  - `::test_..._postgresql` (`@mit_postgresql`; Trigger blockieren das Einspielen nicht)
  - `tests/test_betrieb_aufbewahrung.py::test_einstellungsversionen_als_organisationsunterlagen`

  **Umgesetzt (P4b, Abschnitt C)** — Abweichungen und Ergänzungen:
  - **Aufbewahrung:** `Unterlage.ORGANISATION` mit `Frist(…, 10, _NR1)`, `NICHT_AUSSONDERN`
    (Unterlage → Hinweistext) und `Zeile.hinweis`; der Bericht setzt für sie `aussonderbar`
    auf 0 und trägt den Hinweis, die CLI zeigt ihn statt der Zahl
    (`::test_aufbewahrung_cli_zeigt_den_hinweis_statt_einer_zahl`). Beide Tests rot vor dem
    Code.
  - **Sicherung:** mit anderem Schlüssel `leser.GeheimnisError` „nicht entschlüsseln“ statt
    `TresorError` (wie Abschnitt B); der Rundlauf vergleicht `einstellungen`,
    `einstellungsantraege`, `geheimnisse` und `journal` Zeile für Zeile, prüft Kette, Journal
    und `geheimnis()` unter der Ziel-Datenbank. Die Tests waren sofort grün (die Tabellen
    liefen schon mit); Mutationsprobe: `geheimnisse` bzw. `einstellungsantraege` in
    `sicherung.AUSGELASSEN` → rot. Die PostgreSQL-Variante läuft gegen den Container.

### Schritt 17 — Abschluss · je PR

- [x] **Beispielkonfiguration und Doku** nach „Doku-Bausteine“ (README, CHANGELOG, Bauplan,
  Architektur, Betrieb, `config/accounti.example.yaml`), je PR der dort vermerkte Teil (D28).
  `i18n/en.yaml` bekommt die neuen Web-Texte (Schritt 11, P4c). *P4c (3e93fff, 958dbca):*
  siehe „Stand P4c“ unten.
- [x] **Protokoll ohne Personenbezug** (A116, P4b; P4c ergänzt die Vier-Augen-Wege):
  `tests/test_betrieb_protokoll.py::test_einstellungen_ohne_werte_im_protokoll`. Über `setzen`,
  `uebernehmen`, `geheimnis setzen`, Antrag, `serve`-Start mit Abweichung und Fehlerwege prüft
  er, dass IBAN, Steuernummer, USt-IdNr., E-Mail, Namen und Geheimnis nicht in der
  Protokollausgabe stehen. *P4c (2bf0fee):*
  `::test_vier_augen_steuer_ohne_werte_im_protokoll` — erste Freigabe, abgewiesene zweite
  derselben Person, `--von` mit anderem Namen, verweigerte und gelungene Abgabe (USt-VA und
  Dauerfristantrag): keine Steuernummer, IBAN, Beträge, Namen der Freigebenden. *P4c
  (6b1fbf1):* `einstellungen export` auf stdout, mit `--ziel` und abgewiesen (Datei gibt es)
  im selben Test — die Werte stehen im Export, nicht im Protokoll.
- [x] **Gleichlauf** (A113, Vorgriff P5; P4b): `tests/test_einstellungen_gleichlauf.py::test_cli_und_dienst_gleicher_zustand`.
  `setzen` per CLI und `dienst.setze_feld` mit denselben Daten ergeben dieselben Daten,
  denselben Hash ohne Zeit und Person und denselben Journal-Vorgang.
- [x] **Prüfläufe**: `ruff check`, `ruff format --check`, `mypy src/`, `pytest` (ohne
  `last`-Marker); PostgreSQL läuft ab P4a im CI-Job `postgresql` mit (Schritt 1, M11).
  - [x] *P4b:* Abschnitt C — ganze Suite wie in CI ohne `-m`, in 6 Gruppen nacheinander über
    `schwer`: **6.390 passed, 41 skipped, 0 failed** (im ersten Lauf rot nur die Zeitbombe
    der Testhilfe, behoben mit `9652ff4`, und einmal
    `test_betrieb_protokoll.py::test_lange_sprachangabe_haelt_den_server_nicht_an` wegen der
    Zeitmessung unter Serverlast — in der Wiederholung grün, der Branch berührt den Pfad nicht);
    PostgreSQL im eigenen Container (`postgres:16-alpine`, die 14 Dateien mit
    `@mit_postgresql`): **400 passed, 0 skipped**; `ruff check`, `ruff format --check`,
    `mypy src/` (347 Dateien) sauber. Nach dem Nachbau (D7, siehe Schritt 7): Gruppe 3 der
    Suite (alle `test_einstellungen_*`, CLI, Sicherung) und `test_api_einstellungsstand`,
    `test_betrieb_protokoll`, `test_lader_umbau` über `schwer`: **1.520 passed, 22 skipped,
    0 failed**; `ruff check`, `ruff format --check`, `mypy src/` sauber. Der CI-Lauf folgt mit
    dem PR.
  - [x] *P4c* (Stand afe9eb3): ganze Suite wie in CI ohne `-m`, in 5 Gruppen zu höchstens
    1.400 Tests nacheinander über `schwer`: **6.669 passed, 43 skipped, 0 failed** (im ersten
    Lauf, keine Wiederholung nötig); PostgreSQL im eigenen Container (`postgres:16-alpine`,
    die 15 Dateien mit `@mit_postgresql` bzw. `ACCOUNTI_TEST_PG`): **484 passed, 0 skipped**;
    die Testdateien mit neuen CLI-Tests (`test_elster_vier_augen`, `test_einstellungen_export`,
    `test_pruefung_verfahrensdoku`, `test_cli_einstellungen`, `test_cli_ustva`,
    `test_elster_dauerfrist`) zusätzlich mit `GITHUB_ACTIONS=true`: **205 passed**.
    **AK49:** die 12 Testdateien von `main` c5280d1, die der Branch ändert, unverändert gegen
    den Branch: 732 passed, 2 skipped, **41 failed, alle gewollt** — 31 × `TypeError: …
    missing 1 required keyword-only argument: 'vier_augen'` (`test_elster_ustva` 18,
    `test_elster_zahllast` 11, `test_elster_dauerfrist` 2; Pflicht-Schlüsselwort, Schritt 11),
    8 × `test_lader_golden.py::test_lader_wie_vor_10c[…-lade_elster|lade_elster_konten]` (das
    neue Feld `elster.vier_augen` fehlt in `NEUE_FELDER`),
    `test_lader_umbau.py::test_jeder_lader_ist_registriert` (`exportiere` liest Abschnitte,
    steht in `KEIN_LADER`), `test_einstellungen_stufen.py::test_kontrolle_ohne_feld_im_modell_ist_aus`
    (nahm `elster.vier_augen` als Feld ohne Modell; prüft jetzt ein erfundenes Feld). Keine
    alte Testfunktion ist gelöscht. `ruff check`, `ruff format --check`, `mypy src/` (1.x und
    2.5, auch `--python-version 3.11`; 348 Dateien) sauber. Der CI-Lauf folgt mit dem PR.
  - [x] *P4c nach der Runde 3* (Nachprüfung der Nachbesserung, Commits af0e6c4 bis zur
    Doku der Runde; siehe „Nachprüfung der Nachbesserung (Runde 3)“): In den Gruppen liefen
    nur die betroffenen Testdateien und ihre Nachbarn, dazu `ruff` und `mypy` (1.x und 2.5,
    auch `--python-version 3.11`); `test_pruefung_verfahrensdoku.py::test_datenbanksystem_postgresql`
    ist dort übersprungen (kein PostgreSQL auf dem Server). Nach der Gegenprüfung der
    Nachbesserung (585e82f bis zum Plan): Nachbarn über `schwer` (Export, Verfahrensdoku,
    Gesellschaft, Protokoll, Benachrichtigung, E-Mail, Planer, Einstellungsstand, Sicherung,
    pruefung, leser, antraege, dienst, stufen, CLI einstellungen und Einstellungsquelle,
    Vier-Augen und Schalter) 1052 passed, 4 skipped; CLI und Export mit
    `GITHUB_ACTIONS=true` 234 passed; Doku-Tests 62 passed; `ruff`, `mypy` (1.x und 2.5,
    auch `--python-version 3.11`) sauber.
    Prüfläufe nach der Runde 3 (Stand beeff2f, 21.12.2026): ganze Suite wie in CI ohne `-m`,
    in 5 Gruppen nacheinander über `schwer`: **6.862 passed, 44 skipped, 0 failed** (im
    ersten Lauf; davor auf 53881ed 6.797 passed, 43 skipped); PostgreSQL im eigenen Container
    (`postgres:16-alpine`, jetzt 16 Dateien mit `@mit_postgresql` bzw. `ACCOUNTI_TEST_PG`,
    neu `test_pruefung_verfahrensdoku.py`): **579 passed, 0 skipped** — darunter
    `test_datenbanksystem_postgresql` gegen ein echtes PostgreSQL; die Testdateien mit
    CLI-Tests (Vier-Augen und Schalter, Export, Verfahrensdoku, `einstellungen`, `ustva`,
    Dauerfrist, `pruefen`, Gesellschaft, Einstellungsquelle) mit `GITHUB_ACTIONS=true`:
    **439 passed, 1 skipped**; `ruff check`, `ruff format --check`, `mypy src/` (1.x und 2.5,
    auch `--python-version 3.11`; 348 Dateien) sauber. **Docker-Handprobe** (nachgeholt,
    siehe Gegnerische Prüfung unten): bestanden, Protokoll im PR.
- [x] **Handprobe Docker (CLI-Teil von AK24, P4b)**: `docker compose run --rm app einstellungen setzen
  mandant.rechnung.zahlungsziel_tage 21 --grund "Probe"` mit `config/:ro` und `read_only: true`,
  dann `docker compose restart app` und `docker compose run --rm app einstellungen zeigen mandant`
  → 21 (Protokoll im PR). Dazu einmal ohne `config/accounti.yaml` im Container (nur
  Datenbank-Versionen von `mandant` und `buchhaltung`): `einstellungen zeigen mandant` zeigt die
  Datenbank-Werte (D25). Die Browser-Probe folgt in P5.
  **17.12.2026, bestanden** — mit dem Handprobe-Skript im eigenen Compose-Projekt
  (`accounti-test-p4b`, Image des Branches, `config/:ro`, `read_only`), auf dem Stand 9348d5c,
  also **vor** den Behebungen der gegnerischen Prüfung. Kurzbefund (sinngemäß aus dem
  Protokoll): `setzen` → „mandant: Version 1 gespeichert“; nach dem Neustart `zeigen` → 21; die
  Startmeldung lautet „Einstellungen standard: 1 Abschnitt weicht von der Datei ab (mandant) —
  es gilt die Datenbank; Einzelheiten: accounti einstellungen pruefen“, ohne Werte; `verlauf`
  in Ordnung; `pruefen` → 0 Fehler, 0 Warnungen, 1 Hinweis (Exit 0); `uebernehmen --aus-datei
  mandant buchhaltung` → `mandant` Version 2, `buchhaltung` Version 1, danach erneut `setzen` →
  `mandant` Version 3; ohne `config/accounti.yaml` gelten die Versionen (`zeigen` → 21,
  `buchhaltung` mit `kontenrahmen: SKR03`); `/gesund` → ok. Aufgeräumt: `down -v`, das Image
  entfernt. Das Protokoll zeigt beim ersten `setzen` noch „Meldepflichtige Änderung (Verwalter
  und Freigeber erfahren sie): mandant.bank“ — genau den Befund verhalten-1/fach-3, inzwischen
  behoben (91fb4ef); eine Wiederholung auf dem Stand nach den Behebungen gab es nicht, die
  CLI-Ausgabe danach ist mit den Tests und einem Probelauf auf einer Scratch-Datenbank belegt.
  *Vorher (nach der Vollständigkeitsprüfung):* Das Skript wurde überarbeitet: `trap` räumt bei
  jedem Ende auf (Rückbenennung von `config/accounti.yaml`, `down -v` nur, wenn nichts Fremdes
  betroffen ist), jede Prüfung endet bei Abweichung mit Exit ≠ 0 (auch die Startmeldung,
  vorher nur eine Warnung), Ausgaben werden erst ganz gelesen und dann durchsucht. Dabei
  gefunden: Das alte Skript wäre schon vor dem ersten Docker-Befehl mit Exit 141 abgebrochen —
  `tr … < /dev/urandom | head -c 24` endet unter `pipefail` mit SIGPIPE; das Passwort kommt
  jetzt aus `secrets.token_hex`. Nachweis mit Attrappen für `docker`, `curl`, `ss`, `sleep`
  (kein echter Docker-Aufruf, fünf Fälle: Erfolg, falsches `zeigen`, Fehler ohne Datei,
  fehlende Startmeldung, fremder Container): altes Skript 5 von 5 rot (mit behobenem Passwort
  3 rot: kein `down -v`, Konfiguration bleibt umbenannt, fehlende Startmeldung mit Exit 0),
  neues Skript 5 von 5 grün.
  **Ersatzprobe ohne Image (davor, ersetzt die Containerprobe nicht):** derselbe Ablauf gegen
  PostgreSQL 16 im eigenen Container, mit `ACCOUNTI_DB`, `ACCOUNTI_KONFIG`, `ACCOUNTI_ARCHIV`,
  `ACCOUNTI_SCHLUESSEL` wie im Image, der Prozess als `nobody` mit leerer Umgebung,
  Arbeitsordner und `config/` nur lesbar (root, 555/444), schreibbar nur `daten/` und `tmp/`:
  `serve` startet, `setzen` → „mandant: Version 1 gespeichert“, Neustart von `serve` mit der
  Startmeldung „Einstellungen standard: 1 Abschnitt weicht von der Datei ab (mandant) — es gilt
  die Datenbank; …“, `zeigen mandant --herkunft` → „Datenbank, Version 1 …, probe — die Datei
  weicht ab“, `zeigen` → `zahlungsziel_tage: 21`, `verlauf`, `pruefen` (1 Hinweis, Exit 0),
  `uebernehmen --aus-datei mandant buchhaltung`, erneut 21; ohne `config/accounti.yaml`:
  `serve` startet, `/gesund` ok, `mandant` aus Version 3 mit 21, `buchhaltung` aus Version 1
  mit `kontenrahmen: SKR03` (D25). Keine Werte in der Ausgabe von `serve` (Startbanner mit
  dem Firmennamen wie auf `main`). **Bestanden.**
- [x] **Gegnerische Prüfung** (Technik und Fachlich) je PR wie in 10a/10b; Befunde im Plan
  nachtragen.
  - [x] *P4a (PR #41):* erledigt, 21 Befunde — „Prüfbefunde und Umgang“, Abschnitt
    „Gegnerische Prüfung P4a (PR #41)“.
  - [x] *P4b:* erledigt am 17.12.2026, 30 Befunde (sicher, verhalten, fach, tests) mit
    Gegenprüfung — „Prüfbefunde und Umgang“, Abschnitt „Gegnerische Prüfung P4b“; Behebungen
    unter „Umsetzung P4b — Stand und Abweichungen“.
  - [x] *P4c:* erledigt am 21.12.2026, 18 Befunde (sicher, verhalten, fach, tests) mit
    Gegenprüfung — „Prüfbefunde und Umgang“, Abschnitt „Gegnerische Prüfung P4c“; Behebungen
    unter „Umsetzung P4c — Stand und Abweichungen“. Eine Docker-Handprobe verlangt dieser
    Schritt nur für P4b; für P4c war keine geplant. **Nachgeholt am 21.12.2026 auf beeff2f,
    bestanden** — eigenes Compose-Projekt `accounti-test-p4c` (Image des Branches, PostgreSQL,
    `read_only`, `config/:ro`, je Container 512 MB, Port nur auf 127.0.0.1), ohne
    `ustva uebermitteln` (auch `--test` spräche ELSTER an): (1) `setzen elster.vier_augen
    true` → „elster: Version 1 gespeichert“, „Meldepflichtige Änderung: elster.vier_augen“;
    `zeigen elster` → `true`, mit eigener Datei (`einstellungen.quelle: datei`,
    `vier_augen: false`) → `false`; (2) `ustva freigeben` mit der eigenen Datei → Hinweis
    „Vier-Augen-Prinzip aus der Datenbank-Version …“ und „Erste Freigabe von accounti — das
    Vier-Augen-Prinzip verlangt eine zweite Person“, dieselbe Person noch einmal → „accounti
    hat bereits freigegeben — eine zweite Person muss freigeben“ (Exit 1); (3) `einstellungen
    export` mit dem Kopf „Schaltet eine Version der Datenbank elster.vier_augen ein …“ und
    `vier_augen: true`, ohne Datenbank-Passwort und `ACCOUNTI_SCHLUESSEL` (Adresse
    `postgresql://accounti:***@…`), `--ziel` mit Rechten 600, ein zweites Mal „gibt es schon“
    (Exit 1), die Datei als `--config` gelesen → `true`; (4) `verfahrensdoku --stichtag heute
    --pdf` → „Datenbank postgresql“, kein „SQLite-Trigger“, kein Passwort, „Steuermeldungen …:
    Vier-Augen-Prinzip ja“, Anhang „Änderungen der Einstellungen“, PDF beginnt mit `%PDF`;
    `--stichtag gestern` → „Vier-Augen-Prinzip nein“; `pruefen` und `/gesund` danach ok.
    Aufgeräumt mit `down -v`, das Image bleibt. Zwei Fehlläufe davor lagen am Skript bzw. an
    der Testgrenze, nicht am Branch: Der erste Lauf brach die Verfahrensdoku im
    `app`-Container mit Exit 137 ab (OOM: sie teilte sich die 512 MB der Probe mit dem
    Server; die Compose-Grenze ist 1 GB). Gemessen braucht sie mit PDF auf einer leeren
    SQLite-Datenbank 291 MB Spitze, `main` 289 MB, also kein Rückschritt. Die Probe startet
    sie seitdem mit `docker compose run --rm lauf`. Im zweiten Lauf fand das Suchmuster
    „im Journal vermerkt“ die auf 80 Spalten umbrochene Zeile nicht.

  *Stand P4a (Abschnitt B):* Doku-Bausteine des P4a-Teils eingearbeitet — CHANGELOG
  („Hinzugefügt“: Lesen aus der Datenbank, Periodenwerte, neue Felder; „Geändert“: `llm`,
  `datev.wirtschaftsjahr_beginn`, `--db` an den vier Befehlen, fehlende Datei, `gesellschaft
  liste|zeigen` bei unerreichbarer Datenbank, Meldungen der Lader, neue Pflichtparameter;
  „Behoben“: Prüflauf `beleg_fehlt` der REST-Route), `docs/architektur.md` (`einstellungen/`
  mit `leser.py`, `inventar.py`, `perioden.py`, `einrichtung.py`; Erweiterungspunkt „Neuen
  Konfigurationsabschnitt anschließen“ ohne `stufen.py` und ohne `einstellung_standards`, beides
  P4b), `docs/betrieb.md` (Upgrade-Block P4a mit `llm`, WJ, Periodenwerten, fehlender Datei
  und Festlegung; ohne `einstellungen pruefen` und ohne `db upgrade` nach späteren Updates),
  Vorlage. **Abweichung Vorlage:** `rechtsform: gmbh` steht auskommentiert — die Vorlage ist
  die Golden-Konfiguration „beispiel“, ein gesetzter Wert wäre kein Standard mehr
  (`ERLAUBT` nur wie im Plan). Die gegnerische Prüfung von P4a ist erledigt; ihre Befunde und
  der Umgang stehen unter „Prüfbefunde und Umgang“, die Berichtigungen an den Schritten 2–6, in
  D4, D10, D18, Sicherheit, Migration und Grenzen (jeweils „nach der gegnerischen Prüfung“).

  *Stand P4b (Abschnitt C):* Doku-Bausteine des P4b-Teils eingearbeitet — README
  (Feature-Zeile ohne „Verfahrensdokumentation zu jedem Stichtag“, Abschnitt „Einstellungen“
  ohne `export`), CHANGELOG („Hinzugefügt“: Schreiben, Anträge, Geheimnisse, CLI, `pruefen`,
  Startmeldung, Sicherung/Aufbewahrung, Migration `7741b6c9930b`; „Geändert“: Journalprüfung
  feldweise, `elster.eric.pin_datei` und `aufgaben.benachrichtigung.webhook.url` optional,
  `FREIGABEWEGE`), `docs/bauplan.md` (P4a und P4b, offen P4c), `docs/architektur.md`
  (`dienst.py`, `stufen.py`, `pruefung.py`, `verlauf.py`, Datenmodell der drei Tabellen,
  Sicherheit, Erweiterungspunkt mit `stufen.py`, `HAUPTLADER` und `einstellung_standards`;
  „API-Keys nie in der Datenbank“ → „nie im Klartext“), `docs/betrieb.md` (Abschnitt
  „Einstellungen: Datei und Datenbank“ ohne Vier-Augen für Steuermeldungen und ohne Export,
  dafür mit der Befehlsübersicht, `WERT`/`--datei`, `pruefen`-Exit und dem Weg des Antrags;
  Sicherung, Aufbewahrung, Upgrade-Block P4b), Vorlage (Kommentare: Geheimnis statt
  `${VAR}`/PIN-Datei/Webhook-Adresse, Hinweis auf `pruefen`). Spec Anhang A stand schon
  (Abschnitt B). `i18n/en.yaml`: keine neuen Web-Texte in P4b. **Abweichung Container-Beispiel:**
  `docker compose exec app accounti einstellungen …` statt `run --rm app …` (wie die übrigen
  Beispiele in `docs/betrieb.md`; `run` ginge ebenso). **Handprobe:** Skript im
  Arbeitsordner geschrieben (nicht im Repository), damals **nicht** ausgeführt — am
  17.12.2026 ausgeführt und bestanden, siehe oben (eigenes Projekt `accounti-test-p4b`, Image
  `accounti-test-p4b:lokal`, Port 8497 nur auf 127.0.0.1, `mem_limit: 512m` auch für
  PostgreSQL, `config/:ro`, `read_only`, `OCR=nein`; Compose ≥ 2.24.4 für
  `!override`/`!reset`; bricht bei fremden Containern ab; am Ende `down -v`; das Image wurde
  nach dem Lauf von Hand entfernt). Protokoll- und Gleichlauftest waren sofort grün
  (Schutztests); Mutationsprobe: Werte per `logging` im Dienst bzw. beim Geheimnis → rot;
  `quelle`, `WERT` ohne `wert_aus_text`, `grund` in der CLI verändert → Gleichlauf rot. Die
  Fehlermeldungen der Fehlerwege enthalten keine Werte (auch per `logging` ausgegeben grün).

  *Stand P4c:* Doku-Bausteine des P4c-Teils eingearbeitet (3e93fff) — README (Feature-Zeile
  mit „Verfahrensdokumentation zu jedem Stichtag“ und „Rückweg“, USt-VA „wählbar mit zwei
  Personen: `elster.vier_augen`“, `einstellungen export` im Abschnitt „Einstellungen“,
  `verfahrensdoku --stichtag`, Absatz zu Vier-Augen im ELSTER-Abschnitt), CHANGELOG
  („Hinzugefügt“: Vier-Augen für Steuermeldungen, `einstellungen export`, `verfahrensdoku
  --stichtag`; „Geändert“: Verbrauchsregel D19 auch ohne Schalter samt `--von` nicht mehr
  Typer-Pflicht, `ohne_passwort`, maskierte Namen in der Verfahrensdokumentation),
  `docs/betrieb.md` (Export als Rückweg mit Grenze, Stichtag im Verlauf, Bestätigung mit
  `elster.vier_augen`, Absatz „Vier-Augen für Steuermeldungen“ mit Grenze, Sicherung),
  `docs/architektur.md` (`export.py`, `leser.zum_stichtag`, `verlauf` mit `bis`,
  `elster/freigabe.py`, `pruefung/verfahrensdoku.py`; `einstellungen/` „vorhanden“),
  `docs/bauplan.md` („P4 fertig“), Vorlage (`elster.vier_augen`, Hinweis an
  `llm.auto_buchen_schwelle`). Spec Anhang A brauchte nichts (A125 und K2/K3 standen schon).
  **Benutzerhandbuch** (958dbca): Kapitel 8 neuer Abschnitt „Vier-Augen-Prinzip für
  Steuermeldungen“ mit Ausgaben aus der Probe, Kapitel 2 „Export — der Rückweg zur Datei“ und
  Anträge zu `elster.vier_augen`, Kapitel 9 „Zum Stichtag“, Kapitel 11 und 12, Glossar,
  Startseite. **Abweichungen:** Der Export-Satz in `docs/betrieb.md` steht als eigener Absatz
  „Export — der Rückweg zur Datei“ (mit Grenze und Hinweis auf IBAN/Steuernummer) statt am
  Ende des Absatzes zur Abweichung; die Grenze „eigene `--config` mit `quelle: datei`
  übergeht den Schalter“ ist ergänzt (wie bei `zahlung.vier_augen`). **Berichtigt nach der
  gegnerischen Prüfung P4c** (sicher-1 = verhalten-1 = fach-1): Diese Grenze und die Zusage
  „mit Registry und Benutzern verhindert accounti das“ trugen nicht — die Abgabe prüft keine
  Rechte. Seitdem kann eine Konfiguration `elster.vier_augen` nicht abschalten, wenn die
  Datenbank-Version ihn einschaltet (`wirksamer_schalter`); steht er nur in der Datei, gilt
  die Datei (Gegenprüfung der Behebung, tests-doku-n2). `docs/betrieb.md`, Handbuch und
  dieser Plan sagen das.
  **Probe ohne Docker** (Scratch-Datenbank, eigene Konfiguration, Protokoll im Arbeitsordner
  `s/p4c/c/probe/protokoll.txt`): `setzen` in `mandant` und `elster`, `export --ziel` (0600,
  kein Überschreiben ohne Schalter), Rundlauf mit `einstellungen: {quelle: datei}` — gleiche
  Werte je Abschnitt (`zeigen --json`), zweiter Export aus der Datei gleich; `verfahrensdoku
  --stichtag` gestern (Datei-Stand, alter Firmenname, Anhang leer) und heute (Datenbank v2,
  neuer Name, Anhang mit `name` alt → neu), morgen und „31.02.2026“ abgewiesen; Journal mit
  `stichtag`; `ustva freigeben` mit `elster.vier_augen` (zweite Person ohne Benutzer über den
  Anmeldenamen simuliert): erste Freigabe, dieselbe Person abgewiesen, `--von` abgewiesen,
  Abgabe nach einer Freigabe verweigert, zweite Person → „anna und bob“, Prüflauf mit der
  Attrappe, Abgabe über das ERiC-Doppel der Tests (sendet nichts), zweite Abgabe verweigert
  (verbraucht); Ausschalten per Antrag, Bestätigung durch die zweite Person → Anhang „Antrag
  1“. **Gefunden und behoben (58fc0c5):** `antraege bestaetigen` meldete nach dem Bestätigen
  zusätzlich „Antrag N angelegt — bestätigen: …“ (seit P4b, auch für `zahlung.vier_augen`);
  `test_cli_einstellungen.py::test_antrag_bestaetigen_zweite_person` war damit rot.
  **Nach der Vollständigkeitsprüfung (701ee62, 18808a4):** `elster.vier_augen` steht jetzt in
  jeder Aufzählung der meldepflichtigen Änderungen (`docs/betrieb.md`, Glossar, Grenzen in
  Kapitel 2, Kapitel 8, CHANGELOG); `test_doku_nennt_jedes_meldepflichtige_feld` (in
  `tests/test_einstellungen_inventar.py`) hält sie mit `inventar.MELDEPFLICHTIG` stimmig.
  **Nach der gegnerischen Prüfung P4c** (21.12.2026): Doku auf dem Stand der Behebungen —
  mit den Behebungen selbst (58546d8, 5c1bf42, 4a21ac6, 7468937, 628a194, b547bb4, f191527)
  und danach in eigenen Commits dieser Plan (Abschnitt „Gegnerische Prüfung P4c“, Sicherheit,
  Grenzen, Schritte 11, 13–15, 17), CHANGELOG (Vier-Augen nur verschärfbar, erste Freigabe
  trägt nie allein, Fachprobe bei `dauerfrist`, `pruefen` ohne lesbare Systemdatenbank,
  Schwärzung nur des Passworts, Freitext bleibt, Export-Kopf, `verlauf`/`antraege`
  geschwärzt, Maskierung, U+2028/U+2029, Kennzeichnung festgelegter Abschnitte),
  `docs/betrieb.md` (Fachprobenliste, Bindung an die Registry nur mit Rechteprüfung, Sperren
  nur für Datenbank-Versionen, Export-Kopf), Handbuch Kapitel 2, 8, 11, 12 und Glossar,
  README, `docs/architektur.md`. Die Doku-Tests (`test_einstellungen_inventar`,
  `test_spec_rueckverfolgung`, `test_api_hilfe`, `test_betrieb_docker`,
  `test_api_vollstaendigkeit`, `test_i18n_katalog`, `test_bindung_rueckfaelle`,
  `test_migration_belegvollstaendigkeit`) sind grün; ~~die Spec bleibt unverändert (R11/R13
  siehe Grenzen)~~ — seit der Nachprüfung der Nachbesserung (97fb287) tragen R11 und R13 je
  einen „Nachtrag P4c (Prüfung)“ (Anforderungstexte unverändert).
  **Nach der Nachprüfung der Nachbesserung (Runde 3):** Doku auf dem Stand der Runde —
  tests-doku-m1 bis -m4 (f8a640a, 759bba7, 2d480ee, c7c7b2f: Export-Kopf und Überschriften in
  `docs/betrieb.md`, Port vor „@“ im ersten Pfadabschnitt, „ohne Registry oder ohne
  eingerichtete Benutzer“, `--grund` in Vorlage und CHANGELOG), Spec R11/R13 (97fb287) und
  die Beschreibung der Code-Änderungen der Runde (078fc87: CHANGELOG, Handbuch Kapitel 2, 8,
  9, `docs/betrieb.md`, `docs/architektur.md`), dazu dieser Plan. Die in der Doku genannten
  Befehle (`einstellungen pruefen`, `setzen elster.vier_augen true --grund "…"`, `setzen
  llm.auto_buchen_schwelle … --grund …` unter dem Schalter mit eigener `--config`,
  `uebernehmen llm --aus-datei --grund …`, `export`, `verfahrensdoku --ausgabe` mit
  Zeilenumbruch in `eskalation_an`) liefen in einer Probe gegen eine Scratch-Datenbank wie
  beschrieben; die Doku-Tests oben sind grün.

---

## Dateien

| Datei | Art | Inhalt |
|-------|-----|--------|
| `src/accounti/einstellungen/__init__.py` | neu | öffentliche API (`lies_abschnitt`, `herkunft`, `geheimnis`, `mit_quelle`, …) |
| `src/accounti/einstellungen/leser.py` | neu | Datei-Cache (Inhalts-Hash), Stand, Kontextvariable, `DatenbankQuelle`, Schnappschuss, Vorrang, `${…}` nur aus der Datei, fehlende Datei, Überlagerung, Prüfmodus, `herkunft_roh`, `parse_text` |
| `src/accounti/einstellungen/inventar.py` | neu | Abschnitte, Betriebsfelder samt Markierung, Geheim-, Perioden-, Konto-, Meldefelder, `MODELL`, `LADER` (mittelbar) |
| `src/accounti/einstellungen/perioden.py` | neu | Periodenwerte, Sperren |
| `src/accounti/einstellungen/stufen.py` | neu | K1/K2/K3 nach Anhang A, Ziel-Host-Felder (D26) |
| `src/accounti/einstellungen/pruefung.py` | neu | Validierung über Lader mit Zurechnung, unbekannte Felder, Querprüfungen, `herkunft`, `pruefe_alles`, `abweichungen` |
| `src/accounti/einstellungen/dienst.py` | neu | Schreiben, Anträge, Geheimnisse |
| `src/accounti/einstellungen/fehler.py` | neu (P4b) | Fehler des Schreibwegs (`feld`, `meldung`), `Feldfehler` |
| `src/accounti/einstellungen/verlauf.py` | neu | Versionsdiffs |
| `src/accounti/einstellungen/export.py` | neu | YAML-Export |
| `src/accounti/db/tabellen_einstellungen.py`, `db/repo_einstellungen.py`, `db/schutz.py` | neu | Tabellen, Repository, Trigger SQLite/PG |
| `src/accounti/models/einstellungen.py` | neu | Version, Antrag, GeheimnisInfo, Herkunft, Befund, Ergebnis |
| `src/accounti/befehle/einstellungen.py` | neu | CLI |
| `src/accounti/api/einstellungsstand.py` | neu | ASGI-Middleware |
| `alembic/versions/<rev>_add_einstellungen.py` | neu | Migration |
| `.github/workflows/ci.yaml` | geändert | Job `postgresql` mit `services: postgres` (P4a, M11) |
| `src/accounti/db/__init__.py` | geändert | `GESCHUETZT` + `einstellungen`, `SCHEMA_STAND` |
| `src/accounti/pruefung/journal.py` | geändert | `TEILSTAENDE`, `_pruefe_verlauf` mit fortgeschriebenem Stand (D27) |
| `src/accounti/cli.py` (`db upgrade`, Z. 2789) | geändert | `halte_standards_fest` nach der Migration (D6, P4b) |
| `src/accounti/betrieb/cli.py`, `betrieb/kontext.py`, `befehle/__init__.py` | geändert | Stand im Callback, `binde_datenbank_parameter`, `STANDARD_DB` |
| `src/accounti/befehle/{fristen,pruefen,kanaele,elster}.py` | geändert | `--db` (D3, M1) |
| `src/accounti/api/app.py`, `api/sitzung.py`, `api/rest/__init__.py`, `api/dienste.py`, `api/server.py`, `api/seiten/freigaben.py` | geändert | Bindung, Name ohne Registry beim Start, Startmeldung, Vier-Augen-Meldung |
| `src/accounti/konfiguration.py` | geändert | Lader über `lies_abschnitt` ohne `is_file`, `rechtsform`, `kennfarbe`, `sachkonten_laenge`, `pflicht_fehlt`, `oss_am`, Verweis in Fehlern |
| `src/accounti/abschluss/konfiguration.py`, `abschluss/kontenrahmen.py` (`form_fehler`) | geändert | Leser, `TagMonat`, `gewinnermittlung_fuer`, `gewinnermittlung_angegeben(pfad, wj)` |
| `src/accounti/elster/konfiguration.py`, `elster/freigabe.py`, `elster/ustva.py`, `elster/dauerfrist.py`, `elster/zahllast.py`, `elster/uebermittlung.py` | geändert | Leser, Periodenwerte, `vier_augen`, PIN aus Geheimnis |
| `src/accounti/{aufgaben,belege/kanaele,pruefung,anlagen,bank,zahlung,mahnwesen,integrationen}/…einstellungen\|konfiguration.py`, `erechnung/versand.py`, `export/datev_stammdaten.py`, `auth/einstellungen.py`, `api/einstellungen.py`, `betrieb/gesellschaften.py` | geändert | Leser; `_ersetze_variablen` und `loese_auf` fragen den Prüfmodus |
| `src/accounti/klassifikation/{llm,engine}.py`, `buchung/kontierung.py`, `cli.py` (`classify`, `bank lauf`, `rechnung`), `api/rest/laeufe.py` | geändert | `lade_llm`, Schwelle, Modell, `api_key` |
| `src/accounti/befehle/{ustva,fristen,gesellschaft,betrieb,verfahrensdoku,abschluss}.py`, `steuer/fristen.py`, `erechnung/erzeuger/aufbau.py`, `integrationen/buchung.py`, `opos/verbuchung.py`, `abschluss/{euer,vortrag,abgrenzung,pruefungen}.py`, `db/tabellen_pruefung.py`, `cli.py` (`gewinnermittlung_angegeben`) | geändert | Periodenwerte, Vier-Augen, WJ-Beginn, Gesellschaften je eigener Datenbank |
| `src/accounti/pruefung/verfahrensdoku.py`, `betrieb/aufbewahrung.py` | geändert | Stichtag, Anhang, Organisationsunterlagen |
| `src/accounti/i18n/en.yaml` | geändert | Web-Texte Vier-Augen |
| `config/accounti.example.yaml`, `README.md`, `CHANGELOG.md`, `docs/{bauplan,architektur,betrieb}.md` | geändert | Doku-Bausteine |
| `tests/…` | neu/geändert | siehe Aufgaben; Golden-Daten in `tests/daten/lader_golden/` |

---

## Anforderungen und Akzeptanz → Schritt → Test

| Anf. | Inhalt | Schritt | Test |
|------|--------|---------|------|
| A39 | Tabelle `einstellungen`, nur anfügend, Hash-Kette, Anträge | 1, 9 | `test_einstellungen_tabellen.py::*`, `test_migration_einstellungen.py::*`, `test_einstellungen_antraege.py::*` |
| A40 | Journal `einstellung_geaendert` mit geänderten Feldern; `journal pruefen` bleibt ohne Fehlbefund (D27) | 7 | `test_einstellungen_dienst.py::test_version_und_journal_mit_person_vorher_nachher`, `::test_journal_ohne_geheimnisse`, `test_pruefung_journal.py::test_einstellung_zwei_felder_nacheinander_kein_befund`, `::test_einstellung_falsches_vorher_ist_befund` |
| A41 | Wirksamer Wert nach E2, gleicher Modelltyp, auch ohne Datei (D25) | 2, 4 | `test_einstellungen_leser.py::test_datenbank_schlaegt_datei` …, `::test_fehlende_datei_ist_leer_versionen_gelten`, `test_lader_umbau.py::test_ohne_datei_gelten_versionen[*]`, `test_lader_golden.py` |
| A42 | Betriebswerte nur aus Datei/Umgebung | 2, 7 | `test_einstellungen_leser.py::test_betriebsfeld_kommt_aus_der_datei`, `::test_betriebsabschnitt_nie_aus_der_datenbank`, `test_einstellungen_dienst.py::test_betriebsfeld_abgewiesen_und_aus_datei`, `test_einstellungen_inventar.py::test_betriebsfelder_markiert_und_gelistet` |
| A42 (Umgebung) | `${…}` nur aus der Datei, nie aus der Datenbank aufgelöst (D7, H1) | 2, 4, 7, 13 | `test_einstellungen_leser.py::test_platzhalter_aus_der_datenbank_wird_nicht_weitergegeben`, `test_lader_umbau.py::test_platzhalter_der_datenbank_wird_nie_aufgeloest`, `test_einstellungen_dienst.py::test_eigener_platzhalter_abgewiesen`, `test_einstellungen_pruefung.py::test_platzhalter_in_version_ist_fehler` |
| A43 | Herkunft, Abweichung, Datei-Stand übernehmen, Meldung beim Start (Fachkern) | 13 | `test_einstellungen_pruefung.py::test_abweichung_sichtbar_und_uebernehmen_erzeugt_version`, `::test_herkunft_jeder_art`, `test_api_einstellungsstand.py::test_serve_meldet_abweichung_ohne_werte` |
| A44 | Validierung, fehlende Modelle, `MM-TT`, Querprüfungen, Unvollständiges, unbekannte Felder, Zurechnung | 5, 7 | `test_einstellungen_dienst.py::test_unbekanntes_konto_*` … `::test_unvollstaendiger_mandant_*`, `::test_unbekanntes_feld_abgewiesen_mit_vorschlag`, `::test_fremder_fehler_blockiert_nicht`, `::test_neuer_fehler_im_anderen_abschnitt_blockiert`, `::test_ohne_umgebungsvariable_speicherbar`, `test_konfiguration.py::test_wirtschaftsjahr_tag_monat`, `::test_pflichten_fehlerart_pflicht_fehlt_text_gleich`, `test_llm_einstellungen.py::*` |
| A45 | Gleichzeitigkeit über Versionen, alle Abschnitte in einer Transaktion | 7 | `test_einstellungen_dienst.py::test_veraltete_version_konflikt_nichts_gespeichert`, `::test_mehrere_abschnitte_eine_transaktion` |
| A46 | Periodenwerte und Sperren | 6, 8 | `test_einstellungen_perioden.py::*` (mit `::test_kein_zugriff_auf_rohfelder`), `test_einstellungen_sperren.py::*`, `test_elster_ustva.py::test_dezember_2026_monat_trotz_quartal_2027`, `test_elster_konfiguration.py::test_lade_oss_mit_zuordnung_je_zeitraum`, `test_abschluss_konfiguration.py::test_gewinnermittlung_angegeben_mit_zuordnung` |
| A47 | Abschnittsleser, Kontextvariable, AST-Test, Datenbank des Befehls | 2, 3, 4 | `test_lader_umbau.py::test_safe_load_nur_in_der_positivliste`, `::test_datenbankwert_wirkt[*]`, `::test_lader_lesen_was_registriert_ist[*]`, `test_cli_einstellungsquelle.py::*` (mit `::test_jeder_befehl_mit_config_hat_db`, `::test_gesellschaft_liste_zeigt_kontenrahmen_je_datenbank`, `::test_fremder_registry_pfad_fail_closed`), `test_api_einstellungsstand.py::*` |
| A48 | Geheimnisse | 10 | `test_einstellungen_geheimnisse.py::*` |
| A49 | CLI | 12 | `test_cli_einstellungen.py::*` |
| A50 | Export als Rückweg | 14 | `test_einstellungen_export.py::*` |
| A51 | Verfahrensdoku zum Stichtag mit Änderungsanhang; Standards bestimmbar (D6) | 7, 15 | `test_pruefung_verfahrensdoku.py::test_stichtag_*`, `::test_anhang_aenderungen_ohne_geheimnisse`, `::test_anhang_nennt_standardaenderung`, `test_einstellungen_standards.py::*` |
| A52 | Sicherung, Aufbewahrung, Hinweis zum Schlüssel | 16, 17 | `test_betrieb_sicherung.py::test_einstellungen_antraege_geheimnisse_im_rundlauf`, `test_betrieb_aufbewahrung.py::test_einstellungsversionen_als_organisationsunterlagen`, Doku `betrieb.md` |
| A53 | Übergang ohne automatische Übernahme, N1 | 0, 7, 13 | `test_lader_golden.py`, `test_einstellungen_dienst.py::test_uebernahme_bringt_kontenrahmen_nach_buchhaltung`, `test_einstellungen_pruefung.py::test_kontenrahmen_nur_unter_mandant_warnt` |
| A54 | Ein Stand je Anfrage bzw. Befehl | 2, 3 | `test_einstellungen_leser.py::test_schnappschuss_bleibt_in_der_anfrage`, `test_cli_einstellungsquelle.py::test_zwei_lader_ein_stand`, `test_api_einstellungsstand.py::test_schnappschuss_je_anfrage` |
| A122 | Eine Steuernummer | 13 | `test_einstellungen_pruefung.py::test_zwei_steuernummern_warnung` (Seite: P5) |
| A124 | Neue und geänderte Felder, abwärtskompatibel | 5, 6 | `test_einstellungen_inventar.py::test_neue_felder_abwaertskompatibel`, `test_konfiguration.py::test_rechtsform_und_kennfarbe`, `test_einstellungen_perioden.py::test_einzelwert_gilt_immer` |
| A125 | Vier-Augen für Steuermeldungen | 11, 15 (P4c) | `test_elster_vier_augen.py::*`, `test_elster_vier_augen_schalter.py::*` (eine Konfiguration schaltet nur ein, nach der gegnerischen Prüfung P4c), `test_einstellungen_antraege.py::test_elster_vier_augen_aus_*`, `::test_einschalten_*` |
| A113 | Gleichlauf | 17 | `test_einstellungen_gleichlauf.py` |
| A116 | Protokoll ohne Personenbezug | 17 | `test_betrieb_protokoll.py::test_einstellungen_ohne_werte_im_protokoll` |
| A117 | Abhängigkeiten | — | keine neue |
| A118 | Migration, ein Kopf, `SCHEMA_STAND`; Tests an der eigenen Revision (G-M1) | 1 | `test_migration_einstellungen.py::*`, `test_db_upgrade.py`, umgestellte Kopf-Tests (Liste im PR) |
| A119 | Zweisprachigkeit | 11 | `test_i18n_katalog.py` |

| AK | Prüft | Test |
|----|-------|------|
| AK24 (CLI-Teil) | Version + Journal + `zeigen` + `lade_firma` | `test_cli_einstellungen.py::test_setzen_mit_grund_neue_version`; Handprobe Docker (Schritt 17) |
| AK25 | `UPDATE`/`DELETE` scheitern, ORM + Trigger, SQLite + PG | `test_einstellungen_tabellen.py::test_version_nur_anfuegen_orm`, `::test_version_nur_anfuegen_rohes_sql_sqlite`, `::test_trigger_postgresql`, `::test_trigger_nach_init_db_postgresql` (PostgreSQL im CI-Job `postgresql`, M11) |
| AK26 (Fachkern) | festgelegt abgewiesen, Betriebsfelder aus der Datei | `test_einstellungen_dienst.py::test_festgelegt_abgewiesen`, `::test_betriebsfeld_abgewiesen_und_aus_datei` |
| AK27 (Fachkern, CLI) | Abweichung sichtbar, Übernahme mit Grund | `test_einstellungen_pruefung.py::test_abweichung_sichtbar_und_uebernehmen_erzeugt_version`, `test_cli_einstellungen.py::test_uebernehmen_mit_grund` |
| AK28 (Fachkern) | veraltete Version, nichts gespeichert | `test_einstellungen_dienst.py::test_veraltete_version_konflikt_nichts_gespeichert` |
| AK30 (CLI-Teil) | Antrag, zweite Person, nicht selbst | `test_cli_einstellungen.py::test_k3_erzeugt_antrag_statt_version`, `::test_antrag_bestaetigen_zweite_person`, `::test_antrag_selbst_bestaetigen_abgewiesen` |
| AK31 | Sperren, Periodenwert Dezember | `test_einstellungen_sperren.py::test_voranmeldungszeitraum_2026_gesperrt_nach_uebermittlung`, `::test_kontenrahmen_gesperrt_nach_erster_buchung`, `test_elster_ustva.py::test_dezember_2026_monat_trotz_quartal_2027`, `::test_dezember_2026_kz39_und_faelligkeit_trotz_quartal_2027` (Kz 39, Fälligkeit, SVZ; tests-2) |
| AK32 | Geheimnis nie im Klartext, Platzhalter im Export | `test_einstellungen_geheimnisse.py::*`, `test_einstellungen_export.py::test_geheimnis_als_platzhalter` |
| AK33 | Rundlauf | `test_einstellungen_export.py::test_rundlauf_gleiche_wirksame_werte` |
| AK34 | Verfahrensdoku zum Stichtag | `test_pruefung_verfahrensdoku.py::test_stichtag_vor_aenderung_alter_wert`, `::test_stichtag_nach_aenderung_neuer_wert` |
| AK35 | Sicherung und Wiederherstellung | `test_betrieb_sicherung.py::test_einstellungen_antraege_geheimnisse_im_rundlauf` |
| AK76 | Vorrang-Matrix, erste Version vollständig, Stand je Anfrage | `test_einstellungen_leser.py::test_umgebung_schlaegt_alles`, `::test_festgelegter_abschnitt_nimmt_die_datei_trotz_version`, `::test_datenbank_schlaegt_datei`, `::test_ohne_beides_gilt_der_standard`, `test_einstellungen_dienst.py::test_erste_version_ist_der_ganze_abschnitt`, `test_api_einstellungsstand.py::test_schnappschuss_je_anfrage` |
| AK77 | Querprüfungen, unvollständiger `mandant` | `test_einstellungen_dienst.py::test_unbekanntes_konto_fehler_mit_pfad`, `::test_bankkonto_sachkonto_ohne_kontoart_bank`, `::test_skontokonto_aus_anderem_rahmen`, `::test_auftraggeber_iban_ohne_bankkonto`, `::test_unvollstaendiger_mandant_speicherbar_rechnung_scheitert_mit_verweis`. **Grenze:** „unbekanntes Konto“ heißt in P4 falsche Form oder Personenkonto statt Sachkonto, nicht „kommt im Rahmen nicht vor“ (die `arten`-Spannen decken 0000–9999 ab; Existenz erst mit den Listen aus P3, A36). „Skontokonto aus dem anderen Rahmen“ wird erkannt, wenn die Kontoart abweicht (3736 unter SKR04), nicht bei 8736 (M10) |
| AK78 | AST-Test, je Lader, CLI und Web, andere Gesellschaft | `test_lader_umbau.py::*`, `test_cli_einstellungsquelle.py::test_gesellschaft_bindet_ihre_datenbank`, `::test_gesellschaft_liste_zeigt_kontenrahmen_je_datenbank`, `test_api_einstellungsstand.py::test_datenbank_wert_wirkt_in_freigaben` |
| AK79 | CLI: Grund, K2, K3, festgelegt, stdin, `pruefen` mit Exit-Code | `test_cli_einstellungen.py::*` |
| AK80 | Golden, Einzelwerte, WJ mit Jahr, N1-Warnung, Vorlage | `test_lader_golden.py`, `test_einstellungen_inventar.py::test_neue_felder_abwaertskompatibel`, `test_einstellungen_pruefung.py::test_kontenrahmen_nur_unter_mandant_warnt` |
| AK81 (P4-Teil) | Warnung bei zwei Steuernummern | `test_einstellungen_pruefung.py::test_zwei_steuernummern_warnung` (das eine Feld auf der Firma-Seite: P5) |
| AK100 | Vier-Augen Steuermeldungen komplett (P4c) | `test_elster_vier_augen.py::*` (mit `::test_ausschalten_belebt_keine_alte_freigabe`, `::test_erste_freigabe_unter_dem_schalter_traegt_nie_allein`), `test_elster_vier_augen_schalter.py::*`, `test_einstellungen_antraege.py::test_auto_buchen_schwelle_senken_bei_elster_vier_augen`, `::test_elster_vier_augen_aus_braucht_steuer_freigeben`, `::test_einschalten_mit_einem_berechtigten_fehler_mit_hinweis`, `test_pruefung_verfahrensdoku.py::test_vier_augen_zeilen` |

---

## Sicherheit

- **Nur anfügen, nachweisbar.** Die Versionen sind auf drei Ebenen gegen Änderung geschützt
  (D10): ORM-Sperre, `GESCHUETZT` gegen Massenwege und Trigger unter SQLite (UPDATE, DELETE und
  nach der gegnerischen Prüfung, db-1, auch das Ersetzen per `REPLACE INTO`/`INSERT OR
  REPLACE`) **und** PostgreSQL (UPDATE, DELETE, Upsert, MERGE, TRUNCATE).
  Die Trigger schützen gegen das **Umschreiben** bestehender Zeilen (Versionen; Anträge nach
  ihrer Entscheidung). Hash-Kette und Journal-Bezug machen **unvollständige** Wege an accounti
  vorbei sichtbar: Eine roh eingefügte Version ohne passenden Journaleintrag oder mit falschem
  Hash meldet `einstellungen pruefen` als Fehler, ebenso (seit der Gegenprüfung der Behebung,
  d25589d) einen roh eingefügten Antrag ohne Journaleintrag „beantragt“ — auch nachdem er
  bestätigt ist. **Berichtigt nach der gegnerischen Prüfung
  P4b (sicher-3):** Mehr leisten sie nicht. Wer roh in die Datenbank schreiben kann (die
  SQLite-Datei bzw. unter PostgreSQL die Rolle der App oder der Tabelleneigentümer), kann
  Version **und** Journaleintrag stimmig anfügen — beide Ketten sind SHA-256 ohne Geheimnis —,
  dann bleiben `einstellungen pruefen` und `journal pruefen` stumm; wer Trigger entfernen darf,
  schreibt auch bestehende Zeilen um. Gegen ihn helfen nur der Zugriffsschutz auf Server und
  Datenbank und eine Sicherung außerhalb. Bei Anträgen folgt das Recht zum Bestätigen aus der
  Kontrolle, nicht aus der gespeicherten Spalte, und die Stufe wird beim Bestätigen neu
  bewertet (Abschnitt B, Trigger).
- **Geheimnisse:**
  - AES-GCM mit `ACCOUNTI_SCHLUESSEL`, an `<kuerzel>:<name>` gebunden (D22). Ein Chiffrat lässt
    sich keiner anderen Gesellschaft unterschieben.
  - Kein Modell, kein Diff, kein Journal, kein Export, kein `zeigen` und kein Log trägt den
    Klartext (D8). Gelesen wird er nur an den vier Verbrauchsstellen.
  - Der Wert kommt nur über stdin, nie als Argument (Prozessliste, Shell-Verlauf).
  - Ohne Schlüssel sind die Felder gesperrt, mit Hinweis.
- **Pfade nur vom Betreiber.** Alle Pfadfelder sind Betriebsfelder (D7, Markierung und
  Strukturtest), unter Alias und Feldname (`BETRIEBSFELD_NAMEN`, sicher-2). Weder CLI noch
  später der Browser können den Server über eine Einstellung eine beliebige Datei lesen lassen
  (Kontenzuordnung, Rechtsstand, Zertifikat, Archiv).
- **Umgebung nur vom Betreiber** (D7, H1). Ein `${…}` aus der Datenbank wird nie aufgelöst,
  ein eigener `${…}` in neuen Daten wird abgewiesen. Wer Einstellungen ändern darf, kann so weder
  `ACCOUNTI_SCHLUESSEL` noch Datenbank-Passwörter über Betreff, Kopfzeilen oder ein
  SMTP-Passwortfeld an sich leiten.
- **Zugänge bleiben bei ihrem Ziel** (D26, entschieden; Ergänzung von Anhang A). Host, Port und
  Verschlüsselung von SMTP und IMAP, `basis_url`, `erlaubte_hosts` und `kopfzeilen` eines
  Connectors sowie `llm.provider`/`model` sind K2. `liste.pfad` und `datei.pfad` eines
  Connectors bleiben K1, sind aber an den Host von `basis_url` gebunden (nur relative Pfade,
  geprüft beim Speichern und beim Abruf; gegnerische Prüfung P4b, sicher-5). Eine Sitzung ohne
  Code kann einen gespeicherten Zugang nicht an einen eigenen Server lenken (wirksam ab P5 im
  Browser). Mit Code bzw. im
  Verwaltungsmodus geht das, auch für einen Zugang des Betreibers aus `${VAR}`. Wer das
  ausschließen will, legt den Abschnitt in der Datei fest (G-N4, Grenzen).
- **YAML.** Nur `yaml.safe_load`, zentral in `parse_text`/`lies_datei`, mit 64 KB, ohne Anker und
  Aliase (keine Vervielfachung beim Speichern als JSON). Der AST-Test verhindert neue Umgehungen.
  Meldungen zu kaputtem YAML nennen nur Zeile, Spalte und Problem, nie den Ausschnitt der Zeile
  (dort kann ein Passwort stehen; verhalten-5) — sie landen über den Planer auch in Logs.
- **Kontrollen lassen sich nicht von der kontrollierten Person abschwächen** (E6).
  - K3 wird ein Antrag, bestätigt von einer zweiten Person mit dem Recht der Kontrolle und
    eigenem Code. Ohne Benutzer zählt der Anmeldename über die UID (D13).
  - Anträge laufen ab und verfallen, wenn sich der Stand inzwischen geändert hat.
  - Der Grund eines Antrags kann die Anzeige vor der Bestätigung nicht fälschen: Der Dienst
    weist Steuerzeichen ab, die CLI maskiert Freitext aus der Datenbank (sicher-1). Für die
    Seiten in P5 gilt dasselbe (Jinja maskiert HTML, nicht Bidi: `<bdi>` bzw. dieselbe
    Maskierung). Die Verfahrensdokumentation maskiert jeden Freitext aus Datei, Datenbank
    oder Aufruf, sodass kein Wert eine Zeile oder im PDF eine Überschrift einschleust
    (Nachprüfung der Nachbesserung, code-m3, e3ba779; vorher ging `eskalation_an` roh hinein).
  - Einschalten von `elster.vier_augen` ohne zweite berechtigte Person ist ausgeschlossen (kein
    Aussperren vor einer Frist, R13).
  - **Schaltet eine Datenbank-Version `elster.vier_augen` ein, kann ihn keine Konfiguration
    abschalten** (nach der gegnerischen Prüfung P4c, sicher-1 = verhalten-1 = fach-1; die
    Überschrift bis zur Nachprüfung der Nachbesserung, tests-doku-m1, unbedingt „kann eine
    Konfiguration nur einschalten“): Freigabe, Abgabe (`ustva uebermitteln`,
    `ustva dauerfrist --freigeben|--uebermitteln`), Browser-Freigabe,
    Verfahrensdokumentation und die Stufen der Lockerungen (Schwelle senken, Prüfregeln
    abschalten; `stufen.NUR_EINSCHALTBAR`, Gegenprüfung der Behebung code-n2) nehmen den
    geladenen Stand ODER die jüngste Datenbank-Version
    (`freigabe.wirksamer_schalter`, wie `auth.cli.streng`) — auch bei
    `einstellungen.quelle: datei`, `festgelegt` oder eigener `--config`; ist die Datenbank
    nicht lesbar, gilt er als an. Abschalten geht, wenn die Datenbank-Version ihn einschaltet,
    nur über den Antrag. Ohne Datenbank-Version gilt der Wert der Datei (wie vor P4) — ohne
    Registry oder ohne eingerichtete Benutzer übergeht ihn dann eine eigene `--config`
    (Grenzen; tests-doku-n2, tests-doku-m3). Eine
    erste Freigabe unter dem Schalter (Vermerk `vier_augen:`) trägt nie allein eine Abgabe,
    auch nicht nach dem Abschalten — dann neu freigeben (`offene_freigabe`). Geschützt ist
    der Schalter durch Datenbank-ODER-Datei, nicht durch `_pruefe_registry`; die Meldewerte
    selbst schützt der Freigabe-Hash. **Lockerungen unter dem Schalter gegen die Basis**
    (Nachprüfung der Nachbesserung, code-m1, af0e6c4): Die Stufe vergleicht nicht nur den
    geladenen Stand vorher und nachher, sondern auch die neue Fassung mit der jüngsten
    Datenbank-Version des Abschnitts (ohne Version mit dem Modell-Standard) — sonst speicherte
    eine eigene `--config`, die die gesenkte Schwelle schon enthält, die Lockerung ohne Antrag
    als Version, die danach für alle gilt; ist die Datenbank nicht lesbar, scheitert die
    Änderung (fail-closed). `einstellungen pruefen` meldet einen Schalter, der nur aus der
    Konfiguration kommt (Einordnung b, b2c1ba3), und empfiehlt das Einschalten nur, wenn er
    wirksam aus ist (Einordnung a, c59931a).
- **Rechte in der CLI** wie 10a (D12). Schreiben braucht mit Benutzern `VERWALTEN` und immer den
  Einmalcode, auch wenn `auth.einmalcode_bestaetigung: false` gesetzt ist (`streng`). Bei
  Befehlen mit Rechteprüfung (etwa `ustva freigeben`, `einstellungen setzen`, `zahlung sepa`)
  müssen mit Registry und Benutzern `--db` und `--config` zur Gesellschaft gehören
  (`_pruefe_registry`, nur in `pruefe_befehlsrecht`). Befehle ohne Rechteprüfung — `ustva uebermitteln`, `ustva
  dauerfrist --uebermitteln`, alle Anzeigen — prüfen `--config` nicht gegen die Registry: Wer
  sie mit eigener `--config` samt `einstellungen.quelle: datei` aufruft, übergeht
  Datenbank-Werte auch mit Registry und Benutzern und handelt als Betreiber (außer bei
  `elster.vier_augen`, siehe oben). Das ist gegenüber heute keine Erweiterung, denn bisher
  wirkte jede `--config` vollständig (Grenzen). **Berichtigt nach der gegnerischen Prüfung
  P4c:** Bis dahin stand hier, mit Registry verhindere `_pruefe_registry` das allgemein.
- **Web fail-closed** (D5). Ohne gebundenen Stand oder mit fremdem Pfad liest keine Anfrage
  Datenbank-Abschnitte. Damit kann keine Route still Werte aus der Datei statt aus der Datenbank
  nehmen oder die Werte einer anderen Gesellschaft zeigen. Die Bindung hängt an derselben
  Gesellschaft wie die Rechteprüfung (`angemeldet` bzw. Token). In der CLI gilt dasselbe für den
  Pfad einer anderen Gesellschaft der Registry (D5, M2).
- **Datenbank nicht erreichbar** heißt Abbruch, nicht still die Datei (Schritt 2), auch bei
  einer ungültigen URL (sicher-5). Im Web scheitert nur das Lesen eines Datenbank-Abschnitts;
  die Bindung öffnet die Datenbank nicht, `/gesellschaft`, Wechsel und Abmelden bleiben der
  Ausweg (D4, sicher-3). **Datei fehlt** heißt nicht „Datenbank ignorieren“ (D25).
- **Protokoll** (A116): Die Startmeldung nennt nur Anzahl und Abschnittsnamen. Fehlertexte nennen
  Feldpfade, keine Werte, außer dort, wo der Lader es schon heute tut (IBAN-Prüfziffer nennt die
  IBAN: Das bleibt so in der CLI-Ausgabe, landet aber nicht im Anwendungsprotokoll, Test
  Schritt 17).
- **CSP, CSRF, WCAG:** Es gibt keine neuen Seiten, Routen, Vorlagen, Skripte oder Stile. Die eine
  geänderte Meldung nutzt die vorhandene `meldung.html`; der Hinweis der Prüfen-Seite bei
  ungültigem `llm`-Abschnitt (verhalten-3) nutzt das vorhandene `k.hinweis` mit Eintrag in
  `i18n/en.yaml`. P4c bringt zwei Texte der Browser-Freigabe („Erste Freigabe von … — das
  Vier-Augen-Prinzip verlangt eine zweite Person.“, nach der gegnerischen Prüfung dazu die
  Fassung „(Datenbank-Version, die Konfiguration kann es nur einschalten)“), beide mit
  `i18n/en.yaml`, in der vorhandenen Vorlage. Der Vorlagen-Test (kein `style=`, kein
  Inline-Skript), die Rechte-Matrix, der CSRF-Test und der i18n-Vollständigkeitstest aus 10a/10b
  bleiben grün und decken das ab. Prüfbare Barrierefreiheit (axe-core, Fokus, Kontrast) beginnt
  mit den Seiten in P1 und P5.
- **Abhängigkeiten:** keine neue Python-Abhängigkeit (A117). Gebraucht werden nur
  Standardbibliothek, `pyyaml`, `pydantic`, `sqlalchemy`, `psycopg` und `cryptography`, alle schon
  in `pyproject.toml`. Ihre Versionsgrenzen bleiben unverändert: `sqlalchemy>=2.0`,
  `pydantic>=2.5` und `pyyaml>=6.0` haben keine Obergrenze, nur `cryptography` ist begrenzt
  (`>=50.0.2,<51`). Neu in der CI ist das Abbild `postgres:16.<n>` (PostgreSQL License), genau
  gepinnt und beim Abzweigen mindestens zwei Wochen alt (Schritt 1). Kein CDN.

---

## Migration

- **Eine Migration** `<rev>_add_einstellungen` in der gemeinsamen Kette, mit P4a für alle drei
  Tabellen (P4b und P4c bringen keine), `down_revision` = Kopf beim Abzweigen (nach 10b-1 und den
  Gesamttest-Branches). Wird P1 vorher gemergt, setzt P4a `down_revision` auf dessen Kopf (A118,
  AK61) und stellt dessen Kopf-Tests um. `SCHEMA_STAND` in `db/__init__.py` wird nachgezogen
  (`tests/test_db_upgrade.py`). Migrationstests hängen an der eigenen Revision, nie am Kopf (G-M1,
  Schritt 1).
- **Inhalt:** die Tabellen `einstellungen` (mit Unique `abschnitt, version`, Index `abschnitt`),
  `einstellungsantraege` und `geheimnisse` (Unique `name`). Trigger für `einstellungen` unter
  SQLite (`CREATE TRIGGER IF NOT EXISTS`) und PostgreSQL (`CREATE OR REPLACE FUNCTION
  accounti_nur_anfuegen()`, `DROP TRIGGER IF EXISTS` + `CREATE TRIGGER`). Vorhandene Tabellen aus
  `init_db` werden übernommen, ergänzt wird nur, was fehlt (Muster `ddc9a184ddb4`).
- **Gesellschafts- und Systemdatenbank** teilen die Kette. Die Systemdatenbank bekommt die
  Tabellen leer mit. Ohne Registry ist sie zugleich Gesellschaftsdatenbank.
- **`accounti db upgrade`** (Paket A) erkennt den Schritt an den neuen Tabellen. ~~Hat `init_db`
  sie vorher angelegt, zählt der Schritt als offen, und die Migration verträgt das.~~
  **Berichtigt nach der gegnerischen Prüfung (db-2):** Hat `init_db` sie vorher angelegt, leitet
  `db upgrade` `83dfa5750c7f` (bzw. einen Nachfolger) aus dem Schema ab und führt den Schritt
  nicht aus; die Trigger stammen dann aus `after_create`
  (`test_migration_einstellungen.py::test_db_upgrade_nach_init_db_leitet_rev_ab`). `alembic
  upgrade` über von `init_db` angelegte Tabellen verträgt die Migration weiter
  (`::test_migration_uebernimmt_was_init_db_anlegte`).
- **Downgrade** nur mit leeren Tabellen (D24). Die Meldung nennt `accounti sicherung erstellen`,
  ab P4c auch `einstellungen export` (G-N5).
- **Keine Datenmigration.** Bestehende Installationen bleiben unverändert, bis jemand speichert
  (A53). `elster.vier_augen` braucht keine Migration (A125, D19).
- **P4b: `7741b6c9930b` an `83dfa5750c7f`** — nur Trigger für `einstellungsantraege`
  (`schutz.nur_entscheiden_sql`, Abschnitt „Umsetzung P4b“). `init_db` auf einer Datenbank mit
  der Tabelle legt sie nicht neu an, `after_create` feuert nicht — die Trigger kommen dort nur
  über `db upgrade`. `db upgrade` ohne Vermerk erkennt den Schritt an „Tabelle hat Trigger“.
  Downgrade entfernt nur Trigger und Funktion (Anträge bleiben).
- **Reihenfolge beim Update:** Sicherung → `db upgrade` → Start. Läuft ein Befehl des neuen
  Abbilds vorher, legt `init_db` die Tabellen samt Triggern selbst an. Das ist unkritisch.

---

## Grenzen

- **Keine Seiten** (P5): Formulare, Verwaltungsmodus, Anträge im Browser, Benachrichtigung bei
  Bank- und Freigabeänderungen (A60; der Fachkern liefert `Ergebnis.meldepflichtig`), Verlauf mit
  Vergleich, Docker-Probe im Browser.
- **Die Datei hat keinen Verlauf.** Die Verfahrensdokumentation zu einem Stichtag vor der ersten
  Datenbank-Version zeigt den heutigen Datei-Stand, mit Hinweis. Wer GoBD-genau dokumentieren
  will, übernimmt die Datei einmal (`einstellungen uebernehmen --aus-datei --grund
  "Ausgangsstand"`). Legt die Datei einen Abschnitt heute fest, zeigt die Dokumentation zu
  jedem Stichtag seinen heutigen Datei-Stand; lagen bis zum Stichtag Datenbank-Versionen vor,
  kennzeichnen Quelle je Abschnitt, Kopf und Anhang das (seit wann festgelegt ist, hält
  accounti nicht fest; fach-3, f191527).
- **Für Abschnitte aus der Datei** gibt es keinen Versionsverlauf, keine Sperren
  abgeschlossener Zeiträume (A46; `dienst.pruefe_sperren` prüft nur beim Schreiben einer
  Version) und keine Meldepflicht — auch nach dem Rückweg über `einstellungen export` und
  `einstellungen: {quelle: datei}`. Wer dort gesperrte Periodenwerte ändert, ändert sie
  rückwirkend; `pruefen` und `ustva` merken das nicht. Das sagen der Kopf des Exports, das
  Handbuch und `docs/betrieb.md` (fach-2, 7468937). Eine Prüfung der Sperren gegen
  Datei-Werte ist ein Folgepaket, ebenso das Abweisen überlappender Zeiträume (Quartal nach
  einem freigegebenen Monat; Lücke vor P4c).
- **Langlaufende Prozesse außer `serve`** lesen den Stand beim Start, vor allem
  `kanaele webhook starten`. Nach einer Änderung muss der Prozess neu starten. `betrieb lauf`
  startet je Schritt einen eigenen Prozess und ist nicht betroffen.
- **Die CLI mit eigener `--config`** kann über `einstellungen.quelle: datei` Datenbank-Werte
  übergehen: ohne Registry oder ohne eingerichtete Benutzer immer, mit Registry und Benutzern
  bei jedem Befehl ohne Rechteprüfung (`ustva uebermitteln`, `ustva dauerfrist
  --uebermitteln`, Anzeigen) — `_pruefe_registry` läuft nur in `pruefe_befehlsrecht`, und
  das kehrt ohne Benutzer vorher zurück (`auth/cli.py`; Nachprüfung der Nachbesserung,
  tests-doku-m3). Wie bisher ist der Aufrufer der CLI Betreiber. ~~Mit Registry und
  Benutzern verhindert `_pruefe_registry` das.~~ **Berichtigt nach der gegnerischen Prüfung
  P4c** (sicher-1 = verhalten-1 = fach-1): Die Zusage trug für die Abgabe nicht. Ausnahme ist
  `elster.vier_augen`: Schaltet eine Datenbank-Version den Schalter ein, kann ihn keine
  Konfiguration abschalten (Datenbank-Version ODER geladener Stand, `wirksamer_schalter`),
  und eine erste Freigabe unter dem Schalter trägt nie allein (Sicherheit). Steht
  `vier_augen: true` nur in der Datei, übergeht ihn ohne Registry oder ohne eingerichtete
  Benutzer eine eigene `--config` (mit Registry und Benutzern weist `ustva freigeben` sie
  ab); verlässlich ist er als Version
  (`einstellungen setzen elster.vier_augen true --grund "…"`; Gegenprüfung der Behebung,
  tests-doku-n2,
  `::test_schalter_nur_in_der_datei_haelt_erst_eine_version_fest`). ~~Ein Hinweis in
  `pruefen`, wenn der Schalter nur aus der Datei kommt, ist ein Folgepunkt.~~ Seit der
  Nachprüfung der Nachbesserung weist `pruefen` darauf hin (Einordnung b, b2c1ba3; Schritt
  13). Die Lockerungen unter dem Schalter (Schwelle senken, Prüfregeln abschalten) misst die
  Stufe auch gegen die jüngste Datenbank-Version bzw. den Standard (code-m1, af0e6c4): Eine
  eigene `--config` mit dem gelockerten Wert macht daraus keine Version ohne Antrag mehr.
  Die Meldewerte schützt der Freigabe-Hash; `zahlung.vier_augen` lesen `zahlung freigeben`
  und `zahlung sepa`, beide mit Rechteprüfung.
- **PostgreSQL-Trigger nur für `einstellungen`.** Journal, Korrekturen und USt-IdNr.-Protokoll
  bleiben unter PostgreSQL bei ORM-Sperre und Hash-Kette. `db/schutz.py` erlaubt das Nachrüsten
  als eigenen Schritt.
- **`llm.auto_buchen_schwelle` wirkt jetzt** (D18), für jede Kontierung durch eine Regel (auch
  mit Beleg und in `opos verbuchen`). Wer in der Datei bisher wirkungslos einen anderen Wert als
  0,95 stehen hatte, bekommt ihn ab dem Update. `pruefen` weist darauf hin. Ein ungültiger
  Abschnitt (`pruefung_schwelle` über `auto_buchen_schwelle`) hält `classify`, `bank lauf`,
  `opos verbuchen` und den REST-Lauf an. **`aufgaben.pruefung.kontierung_schwelle`** bleibt eine
  eigene Schwelle (Standard 0,95): Senkt man `llm.auto_buchen_schwelle`, wird jede automatisch
  gebuchte Buchung unter 0,95 zur Aufgabe `kontierung_pruefen`, bis man sie passend setzt (ob
  sie künftig der LLM-Schwelle folgt, ist offen).
  **`import.standard_bank`/`duplikat_check`** haben ein Modell, aber weiter keine Wirkung (die
  Erkennung ist automatisch, Dubletten prüft accounti immer).
- **Periodenwerte** gibt es nur für die vier Felder aus A46. `sondervorauszahlung` bleibt „je
  Jahr“. Die OSS-Sperre je Quartal stützt sich auf Monatsabschluss, Jahresabschluss und
  freigegebene oder übermittelte USt-VA (die Freigabe seit der gegnerischen Prüfung P4b,
  fach-4). Alle Sperren kennen nur, was in accounti freigegeben, übermittelt, festgeschrieben
  oder abgeschlossen ist: Zeiträume, die außerhalb gemeldet wurden (ELSTER-Portal,
  Steuerkanzlei), sperrt nichts; ein Einzelwert ohne `--ab` gilt dort rückwirkend — `setzen`
  weist darauf hin (fach-7). Ein eigenes OSS-Meldeprotokoll gibt es nicht (Abgabe im BZSt-Portal).
- **„Konto bekannt“** prüft in P4 nur die Form (Ziffern, Sachkontenlänge, kein Personenkonto in
  einem Sachkontenfeld) und die Kontoart je Feld. Die `arten`-Spannen von SKR03 und SKR04 decken
  0000–9999 lückenlos ab, „liegt in einer Spanne“ wäre keine Prüfung. Ob ein Konto im Rahmen
  vorkommt, lässt sich erst mit den Bezeichnungslisten aus P3 prüfen (N4, A36). Dann kommt dort
  eine Warnung für Konten, die weder in der Liste noch eingerichtet noch bebucht sind. Ein
  Skontokonto des anderen Rahmens mit gleicher Kontoart (8736) bleibt bis dahin unerkannt.
- **Standards werden nicht eingefroren** (D6, sofern der Nutzer zustimmt). Ändert ein späteres
  Update einen Standard, wirkt der neue Wert auch für Abschnitte mit Datenbank-Version. Der
  Golden-Test „leer“ macht jede solche Änderung sichtbar; sie steht dann im CHANGELOG und, ab
  `db upgrade`, als Eintrag `einstellung_standards` im Journal (G-M4). Befehle des neuen Abbilds,
  die vor `db upgrade` laufen, rechnen schon mit dem neuen Standard. Der Eintrag folgt mit
  `db upgrade` bzw. der nächsten Änderung, `serve` und `pruefen` warnen bis dahin.
- **Ziel-Host-Felder sind K2, keine Betriebsfelder** (D26, G-N4). Wer `VERWALTEN` und den Code
  hat (ab P5: den Verwaltungsmodus), kann auch einen Zugang des Betreibers aus `${VAR}` an einen
  eigenen Host lenken. Wer das ausschließen will, legt `versand`, `belegkanaele` bzw. `llm` in
  der Datei fest.
- **Unpassende Standards** wie die SKR03-Skontokonten unter SKR04 meldet P4 als Warnung, ändert
  sie aber nicht (eigener Befund außerhalb von P4).
- **Mit Registry** bleibt der Name einer Gesellschaft der Name aus der Registry, auch wenn
  `mandant.name` in der Datenbank anders lautet (D21; `pruefen` weist darauf hin).
- **Geheimnisse und Kürzel:** Ein Umzug in eine Registry mit anderem Kürzel macht die Chiffrate
  unlesbar (D22). Dann die Geheimnisse neu setzen. `pruefen` meldet das.
- **`zahlung.vier_augen` einschalten** prüft nicht, ob es zwei Freigabe-Berechtigte gibt. Das
  bleibt wie vor 10c (A125 verlangt die Prüfung nur für Steuermeldungen).
- **Ohne zweite Person** ist ein K3-Antrag nicht bestätigbar. Ausweg ist die Festlegung des
  Abschnitts in der Datei durch den Betreiber (R11, gewollt) — **nicht für
  `elster.vier_augen`**, sobald eine Datenbank-Version ihn einschaltet (nach der gegnerischen
  Prüfung P4c): Die Datei kann ihn dann nicht abschalten. Ausweg ist dort eine zweite Person
  mit `steuer_freigeben` (ohne Benutzer ein zweites Konto am Rechner); ist `elster`
  festgelegt, die Festlegung zum Abschalten kurz aufheben, Antrag stellen und bestätigen
  lassen. ~~Spec R11/R13 nennen die Festlegung weiter als Ausweg; die Spec ist darin nicht
  angepasst (offen).~~ Spec R11 und R13 tragen dazu je einen „Nachtrag P4c (Prüfung)“
  (Nachprüfung der Nachbesserung, 97fb287; die Anforderungstexte bleiben).
- **Schwärzen ist eine Heuristik** (Export, Anhang der Verfahrensdokumentation, `einstellungen
  verlauf` und `antraege`): Ein Geheimnis erkennt accounti an Geheimfeld, Schlüsselname
  (`klingt_geheim`) oder Adressform (Passwort der Zugangsdaten, Passwort- und Token-Parameter).
  Ein Kennwort in einem neutralen Feld (etwa im Host) oder unter einem neutralen Schlüssel wie
  `access_code` bleibt sichtbar; ein festes Präfix vor einem Platzhalter, das selbst ein
  Geheimnis ist, ebenso (sicher-2). Hat eine Adresse ein Passwort und ein „@“ im ersten
  Pfadabschnitt, wird bis zu diesem „@“ geschwärzt (fail-closed, verhalten-2). Ohne Pfad ist
  „rechner:port?…@“ bzw. „…#…@“ ein Passwort mit „?“ bzw. „#“ — wie in `rechner_der_adresse`
  nicht von „benutzer:4711?…@rechner“ zu unterscheiden (tests-doku-n1, `GESCHWAERZT`).
  Ebenso ohne Passwort: Ein „@“ mit Text davor im ersten Pfadabschnitt hinter
  „rechner:port/“ beendet Zugangsdaten — „https://dav.example:8443/user@example.com/cal“
  wird zu „https://dav.example:***@example.com/cal“ (nicht von „benutzer:8443/pw@rechner“
  mit „/“ im Passwort zu unterscheiden, fail-closed; Nachprüfung der Nachbesserung,
  tests-doku-m2, `GESCHWAERZT`); ab dem zweiten Pfadabschnitt bleibt die Adresse
  (`UNVERAENDERT`). Ob ein
  Wert mit Leerraum eine Adresse oder ein Text ist, entscheidet `kontext._ganze_adresse`
  (code-n1/code-n3): Leerraum in Benutzer oder Passwort heißt Adresse; ein Doppelpunkt mit
  Leerraum daneben und mehrere Wörter davor („https://pay.example — Fragen: a@b.example“)
  heißen Satz (Stand code-n3; seit code-m2 und der Gegenprüfung der Nachbesserung genauer,
  unten). Im Zweifel die Adresse: „https://u:pw@h.example Mail a@b.example“ wird zu
  „https://u:***@b.example“, „https://pay.example: dort zahlen, Fragen an a@b.example“ zu
  „https://pay.example:***@b.example“ (zu viel geschwärzt, mit Hinweis im Export). Leerraum im
  Benutzer und neben dem Doppelpunkt („mein user: geheim@h“) liest sich als Satz und bleibt
  stehen; in einem Text ohne Passwort in den Zugangsdaten bleibt auch die Abfrage.
  *Nach der Nachprüfung der Nachbesserung* (code-m2, c0d00f7): Mehrere Adressen in einem
  Wert werden alle geschwärzt, im Text auch ein Passwort mit „#“ oder „?“; ein Wert gilt nur
  noch als Satz, wenn hinter vollständigen Zugangsdaten ein Satz folgt, wenn Leerraum am
  Trenner und im Benutzer steht oder wenn eine weitere Adresse folgt. Gegenüber `main` bleiben
  im Korpus 78 Paare aus Fall und Geheimnis stehen (vorher 191), alle in zwei Familien:
  Leerraum im Benutzer UND am Trenner („mein user: geheim@h“, auch „ :“, Tab, NBSP, U+3000;
  75 Paare — als Satz „Wort: Text@…“ nicht von Zugangsdaten zu unterscheiden) und Leerraum in
  den Zugangsdaten einer Adresse mitten im Text („Server postgresql://u:Ge heim@h/db —
  Fragen …“, „DB postgresql://mein user:geheim@h/db“; das Textmuster lässt keinen Leerraum
  zu). Kehrseite der Passwortklasse im Text: „Siehe https://rechner:8443?x=1@foo dort“ wird
  „Siehe https://rechner:***@foo dort“. Unverändert wie auf `main` (code-m4, nicht behoben):
  Ein Benutzer mit „@“ (`admin@srv`) und „#“, „?“ oder „/“ im Passwort bleibt stehen
  („postgresql+psycopg://admin@srv:pa#ss@srv.postgres.example/db“), ebenso ein
  Abfrageparameter mit Leerzeichen im Wert in einer Adresse ohne Passwort in den
  Zugangsdaten („postgresql://u@h/db?password=ge heim“).
  *Nach der Gegenprüfung der Nachbesserung* (r3-n1, r3-n2, code-m2; 585e82f, fe4190d,
  02c29bd): Mit Leerraum und einem Passwort in den Zugangsdaten ist ein Wert genau dann ein
  Satz, wenn (a) hinter vollständigen Zugangsdaten ohne
  Leerraum ein Satz folgt, (b) Leerraum im Benutzer (nicht nur an seinem Ende) und am Trenner
  steht, (c) der Benutzer Leerraum enthält und mit dem Schema einer weiteren Adresse endet
  („https://a.example und https://b.example: …“) oder (d) der Benutzer Leerraum enthält, eine
  Ziffer hinter dem Doppelpunkt steht und im Passwort ohne „@“ nach einem weiteren Wort ein
  Satz-Doppelpunkt folgt („https://pay.firma.example — Hotline 08:00–18:00, Fragen:
  a@firma.example“). Im Korpus der Gegenprüfung (1851 Fälle; mit den neuen Testfällen 1872)
  bleiben gegenüber `main` 81 (82) Paare stehen: 76 der Familie „Leerraum im Benutzer UND am
  Trenner“, 5 „Leerraum in den Zugangsdaten einer Adresse mitten im Text“ (auch einer
  zweiten: „postgresql://u:pw@h/db und mysql://mein user:pw2@k/db“) und — nur unter den
  neuen Fällen, Grenze der Regel (d) — ein Benutzer mit Leerraum und ein Passwort, das mit einer Ziffer beginnt und nach
  einem weiteren Wort „Wort: “ enthält („postgresql://mein user:2024 Kennwort: x@h/db“ liest
  sich wie „… Ref:4711, Fragen: a@…“); ebenso ein Passwort, das mit „//“ beginnt, hinter einem
  Benutzer mit Leerraum, der auf ein Wort endet (liest sich wie eine zweite Adresse).
  Gegenüber 53881ed bleibt nichts mehr stehen. Ohne „Wort: “ hinter der Zahl bleibt es die
  Adresse wie auf `main`: „https://firma.example — Tel. 089:1234, Mail a@b.example“ wird
  „https://firma.example — Tel. 089:***@b.example“ (`GESCHWAERZT`), ebenso — jetzt wieder wie
  auf `main` und 53881ed — „https://a.example: siehe https://b.example, Mail a@b.example“.
  Texte ohne Passwort, die 53881ed stehen ließ, ändert nur noch die Kehrseite der
  Passwortklasse im Text (oben): „rechner:port?…@“ bzw. „…#…@“ ohne Pfad im Text
  („Ticket https://jira.example:8443?jql=assignee=a@b.example“ → „Ticket
  https://jira.example:***@b.example“; fünf Texte im Korpus) — wie in einer ganzen Adresse
  nicht von „benutzer:2024#Sommer@rechner“ zu unterscheiden (fail-closed, wie `main`).
- **Das Journal schwärzt nicht:** `einstellung_geaendert` speichert die geänderten Felder ohne
  Geheimfelder, aber mit Adressen samt Passwort und Werten unter Kopfzeilen wie `X-Zugang` in
  `vorher`/`nachher` (Teil der Hash-Kette). Ob Ausgaben des Journals schwärzen, ist offen
  (schon auf `main`; in der Nachprüfung der Nachbesserung als Einordnung c einem Folgepaket
  zugewiesen).
- **Verfahrensdokumentation als Markdown** (sicher-4): Freitext steht in der `.md` ohne
  Markdown- oder HTML-Escape (Steuer-, Bidi- und Zeilentrennzeichen als Escape); ob ein
  Betrachter rohes HTML oder Links darin ausführt, hängt vom Werkzeug ab. Das PDF setzt
  Freitext als Text. ~~Weitere Freitexte laufen nur über `_zelle` (nur `|` und Zeilenumbruch),
  nicht über `maskiere`: Postfach, Bankkonto-Bezeichnung, Namen und Muster von Regeln,
  LLM-Modell, `aufgaben.erinnerung.eskalation_an`, `pruefung.belegfrei`, Pfade.~~
  **Berichtigt nach der Nachprüfung der Nachbesserung** (code-m3 und Einordnung d, e3ba779):
  `eskalation_an` lief nicht über `_zelle`, sondern roh (ein Zeilenumbruch schleuste eine
  Überschrift ein, schon auf `main`); seitdem läuft jeder Freitext über `maskiere` (Schritt
  15). Offen bleibt nur Markdown/HTML in der `.md`.
- ~~**Die Empfehlung „Vier-Augen einschalten?“** in `pruefen` liest den geladenen Schalter: Legt
  die Datei `elster` mit `vier_augen: false` fest und schaltet die Datenbank-Version ihn ein,
  empfiehlt sie das Einschalten, obwohl er wirkt (nur ein Hinweis).~~ Behoben nach der
  Nachprüfung der Nachbesserung (Einordnung a, c59931a): Die Empfehlung liest
  `wirksamer_schalter`.
- **Gleichzeitige Prozesse:** Der Datei-Cache ist je Prozess. Zwei Prozesse sehen eine geänderte
  Datei nach ihrem nächsten Stand. Datenbank-Versionen sind über die Unique-Bedingung und die
  Schreibsperre gegen doppelte Versionsnummern geschützt.

*Nach der gegnerischen Prüfung von P4a ergänzt:*

- **Rückfälle mit Absicht** (sicher-1): `bank.lauf.bank_lauf` ohne `bank_einstellungen`,
  `FinTSProvider` ohne Einstellungen und der Prüflauf `beleg_fehlt` ohne
  `mit_pruefeinstellungen` lesen `config/accounti.yaml` des Arbeitsordners. Das gilt nur für
  Werkzeuge und Tests ohne Stand; `tests/test_bindung_struktur.py` stellt sicher, dass der
  Quellcode diese Wege nicht erreicht.
- **Web, später Schnappschuss** (D4, sicher-3): Eine Anfrage, die selbst eine Version schreibt,
  bevor sie zum ersten Mal einen Datenbank-Abschnitt liest, sieht die neue Version (P4b:
  speichern → Weiterleitung, oder vorher lesen, wenn der alte Stand gebraucht wird). **P4b
  regelt das** (Schritt 7, „Gleichzeitigkeit gegen den gelesenen Stand“): `speichere` nimmt den
  Schnappschuss vor der Schreibsperre, die Anfrage liest danach also den Stand vor dem
  Schreiben, und ein zweites Speichern im selben Stand ist ein Konflikt. Hält ein
  anderer Prozess die SQLite-Datei gesperrt, scheitert das Lesen von Einstellungen nach 3 s
  (`QUELLE_WARTEN`) mit `EinstellungenNichtLesbar` (500), statt wie die Datenseiten bis zu 30 s
  zu warten (unter PostgreSQL begrenzt `connect_timeout` den Verbindungsaufbau, nicht eine
  hängende Abfrage).
- **P4b, Schreibweg:** Die Abweisung von Betriebsfeldern beim Schreiben prüft auch
  `BETRIEBSFELD_NAMEN` (Feldname `rechtsstand_datei`), sonst landete der Pfad in der Version
  (wirkungslos, denn der Leser entfernt ihn, sicher-2). *Erledigt in P4b (Schritt 7).*
- **Geheimfelder einer Version** (sicher-4, widerlegt): Der Leser entfernt Klartext in
  Geheimfeldern einer roh angefügten Version nicht; D8 weist Klartext beim Schreiben ab (P4b).
  In P4a gibt es keinen Schreibweg, und wer roh schreibt, setzt nur einen eigenen Wert.
- **OSS ab Quartalsbeginn** (steuer-3, entschieden in Spec E3/D14): Den Beginn mitten im Quartal
  durch Überschreiten der Lieferschwelle (§ 3c Abs. 4 UStG, Art. 57d Abs. 1 UAbs. 2 MwSt-DVO)
  bildet accounti nicht ab; `2026-Q3: true` besteuert die Lieferungen vor der Überschreitung mit
  OSS, `2026-Q4: true` die danach bis Quartalsende mit deutscher Steuer. Marktplatzposten meldet
  `integrationen` im zweiten Fall als „lieferschwelle“, E-Rechnungen an EU-Privatkunden prüfen
  die Lieferschwelle nicht (schon vor P4a so). Mögliche spätere Arbeit: Tagesschlüssel und eine
  Warnung bei E-Rechnungen im Jahr der Überschreitung.
- **Ein Leistungstag je Rechnung bzw. Korrektur** (steuer-1): Teilt eine Korrektur Leistungen
  verschiedener Tage oder Quartale, gilt ein Tag für alle Positionen (eigenes Leistungsdatum,
  sonst das der ursprünglichen Rechnung, sonst deren Rechnungsdatum).
- **Wechsel der Gewinnermittlung** (steuer-2): kein Saldovortrag und keine Jahressperre über den
  Wechsel; Übergangsbilanz und Übergangsgewinn rechnet accounti nicht. `abschluss eroeffnung`
  nimmt die EB-Werte nur an, solange das Vorjahr keinen Jahresabschluss hat. Wer erst
  vorgetragen und danach den Wechsel eingetragen hat, korrigiert die EB-Buchungen von Hand
  (Bestand gibt es nicht, vor P4a war der Wechsel nicht eintragbar).
- **REPLACE an älteren Tabellen** (db-1): `journal`, `buchungskorrekturen`, `kontierungsgruende`,
  `ustid_pruefungen`, `kassenbuch`, die ELSTER-, Zahlungs- und Abschlussprotokolle,
  `verrechnungen` u. a. haben unter SQLite nur `BEFORE UPDATE`/`BEFORE DELETE`; `REPLACE INTO`
  ersetzt dort weiter Zeilen. Nachrüsten über `nur_anfuegen_sql(…, eindeutig=…)` mit eigener
  Migration ist ein eigener Schritt. ~~`einstellungsantraege` hat keine Trigger (nur ORM und
  `GESCHUETZT`, D11)~~ **P4b:** `einstellungsantraege` hat Trigger (Migration `7741b6c9930b`);
  `geheimnisse` ist bewusst veränderlich.
- **Entwicklungs-Datenbanken des PR-Stands vor der Prüfung** bekommen den Trigger
  `einstellungen_kein_ersetzen` nicht nach (`after_create` feuert nur beim Anlegen, die Migration
  ist gestempelt). Unveröffentlicht, betrifft nur Test- und Vorschau-Datenbanken; Abhilfe:
  Downgrade auf `1dd2f6b7c6c8` und wieder hinauf (leere Tabellen).

---

## Offene Punkte (vor bzw. bei der Umsetzung)

1. Beim Abzweigen `alembic heads` und `SCHEMA_STAND` lesen und die Kette eintragen (Schritt 0).
2. Prüfen, ob 10b-1 bzw. P1 neue Lader mitbringen (etwa `lade_korrekturumgebung`, Vorlieben) und
   ob sie in `inventar.LADER` gehören. Der AST-Test findet sie ohnehin.
   *Erledigt (P4a, Schritt 4):* `pruefung.storno.lade_korrekturumgebung` setzt sich aus
   Ladern zusammen und ruft `lies_abschnitt` nicht selbst — kein Eintrag; P1 liest keine YAML
   (Vorlieben am Benutzer).
3. Nach dem Merge von Paket E die Verbraucher von `mandant.oss` in `integrationen/` neu zählen
   (OSS-Konten je Land), bevor Schritt 6 beginnt.
   *Erledigt (P4a, Schritt 6):* `integrationen/einstellungen.Kontext` (`lade_kontext`,
   `lade_steuerangaben`), `integrationen/lauf._buchungskontext` (Lieferschwelle) und
   `integrationen/buchung.buche_abrechnung` (je Posten); die OSS-Konten je Land hängen
   nicht an `mandant.oss`.
4. Die Liste der Rechtsformen mit P7 (Assistent, Vorschläge nach Rechtsform, A74) abgleichen.
   Werte dürfen nur hinzukommen, nicht wegfallen.
5. **Entscheidung des Nutzers zu D6** (vor Schritt 7): Standards nicht einfrieren (Vorschlag,
   Ausgleich über Journaleinträge `einstellung_standards`, Golden-Test und CHANGELOG; G-M4) oder
   F1 wörtlich (eigene Standards einfrieren, außer `inventar.ABGELEITET`, etwa ein Tag mehr). Die
   Spec sagt „Datei bzw. Standard plus Änderung“. Der Ausgleich braucht keine Spalte, die
   Migration von P4a hängt also nicht an der Entscheidung. Den von der Gegenprüfung genannten
   `standard_hash` je Version empfiehlt der Plan nicht (D6).
   *Erledigt (04.11.2026):* Der Nutzer hat „Nur Datei + Änderung“ entschieden (der Vorschlag).
   Umgesetzt in Schritt 7: `pruefung.standards`, `dienst.halte_standards_fest`, Aufruf in
   `speichere` und `db upgrade`; `inventar.ABGELEITET` entfällt.
6. **D26 entschieden** (26.10.2026, wie vorgeschlagen): Ziel-Host-Felder sind K2. Mit P4b wird
   Anhang A der Spec um den Doku-Baustein „Spec 10c, Anhang A“ ergänzt (**Spec-Ergänzung**).
7. Beim Abzweigen **von P4a**, P4b und P4c prüfen, ob P1 inzwischen gemergt ist und Berührungspunkte
   (`api/app.py` Reihenfolge der Middlewares, `api/sitzung.py` mit `vielleicht_angemeldet`,
   `seiten/freigaben.py`, `docs/betrieb.md`, Alembic-Kette) neu zu lesen sind (G-N1).
8. **Mit P1 dieselbe Regel für Migrationstests vereinbaren** (G-M1): Der P1-Plan (Schritt 3,
   `KOPF = skripte.get_current_head()`, `VOR = get_revision(KOPF).down_revision`) bricht, sobald
   P4a nach P1 gemergt wird. Dann ist `VOR` die P1-Revision, und
   `test_start_ohne_vorlieben_bricht_mit_hinweis_ab` wird rot. Beide hängen ihre Tests an die
   eigene Revision (`REV`, `VOR = get_revision(REV).down_revision`). Wer als Zweiter merged,
   kettet sich an, setzt `SCHEMA_STAND` auf seine Revision und stellt die Kopf-Tests des Ersten
   um. Das geht als Hinweis an P1, den P1-Plan ändert dieser Plan nicht.
9. **(P4b, aus P4a)** Beim Übernehmen aus der Datei und bei `setze_abschnitt` die Größe
   der Normalform begrenzen (64 KB wie `parse_text`): `lies_datei` weist Anker und Aliase
   in der Datei des Betreibers nicht ab (Schritt 2, Abweichung).
   *Erledigt (P4b, Schritt 7):* `dienst.GRENZE` = 64 KB; `speichere` prüft jede Änderung vor
   der Schreibsperre und den Abschnitt, wie er gespeichert würde, `setze_abschnitt` schon
   beim Aufruf (`test_einstellungen_dienst.py::test_groesse_der_normalform_begrenzt`, auch
   mit Ankern in der Datei).

---

## Doku-Bausteine

Fertige Texte zum Einarbeiten beim Zusammenführen. Grundlage ist der Stand **nach** dem Merge von
10b-1 und den Gesamttest-Branches (Paket A trägt `db upgrade`, `SCHEMA_STAND` und den
Kontenrahmen unter `buchhaltung` schon in Doku und Vorlage). Wo P1 vorher gemergt ist, bleiben
dessen Texte, P4 ergänzt nur.

**Verteilung auf die PRs** (D28):

| PR | Teile |
|----|-------|
| P4a | CHANGELOG „Geändert“: `llm` wirkt, `datev.wirtschaftsjahr_beginn` als Tag und Monat, `--db` an `fristen`, `pruefen regeln`, `kanaele connectoren`, `elster pin`, Standard-Datenbank für Befehle ohne `--db`; „Hinzugefügt“: neue Felder und Modelle, Periodenwerte. `docs/architektur.md`: `leser.py`, `inventar.py`, `perioden.py`, Erweiterungspunkt. `docs/betrieb.md`: Upgrade-Block (Migration, `llm`, WJ), Periodenwerte. Vorlage: `einstellungen`, `rechtsform`, `kennfarbe`, `oss`, `datev`, `voranmeldungszeitraum`, `gewinnermittlung`, `llm` |
| P4b | README (Feature-Zeile, Abschnitt „Einstellungen“), CHANGELOG „Einstellungen in der Datenbank“, Journalprüfung, `docs/architektur.md` (`dienst.py`, `stufen.py`, `pruefung.py`, `verlauf.py`, Datenmodell, Sicherheit), `docs/betrieb.md` (Abschnitt „Einstellungen: Datei und Datenbank“ ohne Vier-Augen für Steuermeldungen und ohne Export, Sicherung, Aufbewahrung), `docs/bauplan.md`, Spec 10c Anhang A (D26) |
| P4c | README-Zeile USt-Voranmeldung, CHANGELOG „Vier-Augen-Prinzip für Steuermeldungen“ und Verbrauchsregel (D19), `export.py`, `verfahrensdoku --stichtag`, `docs/betrieb.md` (Vier-Augen, Export), Vorlage `elster.vier_augen`, `docs/bauplan.md` „P4 fertig“ |

Die Blöcke unten zeigen den **Endstand nach P4c** (G-N9). P4b kürzt beim Einarbeiten:
- README: ohne die Zeile `einstellungen export`.
- CHANGELOG „Einstellungen in der Datenbank“: ohne `export` in der Befehlsliste und ohne den Satz
  zu `verfahrensdoku --stichtag`.
- Den Eintrag „Vier-Augen-Prinzip für Steuermeldungen“ und die `ustva`-Zeile unter „Geändert“
  ohne die Verbrauchsregel lässt P4b ganz weg.
- `docs/betrieb.md` ohne „Vier-Augen für Steuermeldungen“, ohne `elster.vier_augen` im Absatz
  „Bestätigung“ und ohne die Sätze zu `export`.

P4c ergänzt genau diese Teile. Ebenso lässt P4a im Upgrade-Block von `docs/betrieb.md` den Satz
zu `accounti einstellungen pruefen` und den zu `db upgrade` nach späteren Updates weg; den
Befehl und die Standard-Einträge gibt es erst ab P4b (beim Einarbeiten von G-N5 gefunden). Der
Baustein „Spec 10c, Anhang A“ gehört zu P4b.

### README.md

**Ergänzt** die Feature-Tabelle im Block „Belegvollständigkeit & Ordnungsmäßigkeit“ nach der
Zeile **Unveränderbares Journal** um:

```markdown
| ✅ | **Einstellungen mit Verlauf** | Einstellungen je Gesellschaft in der Datenbank — nur anfügend versioniert mit Person, Grund und Journal, Verfahrensdokumentation zu jedem Stichtag; Werte, die vom Zeitraum abhängen (Voranmeldungszeitraum, Dauerfrist, OSS, Gewinnermittlung), wirken nie zurück; Lockerungen von Kontrollen nur auf Antrag mit zweiter Person; Geheimnisse verschlüsselt; die YAML bleibt Startwert, Festlegung und Rückweg (`accounti einstellungen`) |
```

**Ersetzt** in der Zeile **USt-Voranmeldung** den Schluss „…, Freigabe durch den Menschen“ durch
„…, Freigabe durch den Menschen (wählbar mit zwei Personen: `elster.vier_augen`)“.

**Fügt** nach dem Abschnitt „### Betrieb, Benutzer und mehrere Gesellschaften“ ein:

````markdown
### Einstellungen

Ab der ersten Änderung gilt für einen Abschnitt der Stand aus der Datenbank der Gesellschaft —
die YAML bleibt Startwert. Jede Änderung ist eine neue Version mit Person und Grund; nichts wird
überschrieben.

```bash
accounti einstellungen zeigen elster --herkunft          # wirksamer Wert und woher er kommt
accounti einstellungen setzen mandant.rechnung.zahlungsziel_tage 21 --grund "neue AGB"
accounti einstellungen setzen elster.voranmeldungszeitraum quartal --ab 2027 \
  --grund "Bescheid vom 12.10.2026"                     # 2026 bleibt monatlich
accounti einstellungen verlauf elster                    # Versionen: Feld alt → neu, Person, Grund
accounti einstellungen pruefen                           # Validierung, Verlauf, Datei ≠ Datenbank
printf '%s' "$SMTP_PASS" | accounti einstellungen geheimnis setzen versand.smtp.passwort
accounti einstellungen export --ziel accounti-stand.yaml # Rückweg zur Datei
```

Mit eingerichteten Benutzern braucht jede Änderung die Rolle `verwalter` und den Einmalcode.
Wer bei aktivem Vier-Augen-Prinzip eine Kontrolle abschwächt (z. B. `zahlung.vier_augen` aus),
stellt einen Antrag; wirksam wird er erst, wenn eine zweite Person mit Freigaberecht ihn mit
`accounti einstellungen antraege bestaetigen ID` bestätigt. Details:
[docs/betrieb.md](docs/betrieb.md#einstellungen-datei-und-datenbank).
````

### CHANGELOG.md

*Stand P4a:* Der P4a-Teil steht im CHANGELOG und im Upgrade-Block von `docs/betrieb.md` und ist
dort nach der gegnerischen Prüfung fortgeschrieben (Schwelle auch mit Beleg und in `opos
verbuchen`, `llm` geprüft, `mandant.oss` als Schalter, OSS am Tag der Leistung, Wechsel der
Gewinnermittlung, `--config` an `bank abrufen`/`fints freigeben`, Trigger gegen `REPLACE`). Die
Bausteine hier sind der Entwurf für das ganze Paket P4; P4b und P4c übernehmen ihren Teil.

**Unter `## [Unreleased]` → `### Hinzugefügt`** oben einfügen:

```markdown
- **Einstellungen in der Datenbank** (Baustein 10c, Paket P4): Je Gesellschaft liegen die
  Abschnitte der Konfiguration ab der ersten Änderung als nur anfügende Versionen in der
  Datenbank (`einstellungen`: Person, Grund, Quelle, Hash-Kette je Abschnitt, SQLite- und
  PostgreSQL-Trigger gegen Ändern und Löschen, Journal `einstellung_geaendert` mit den
  geänderten Feldern). Vorrang: Umgebung (`${VAR}`) vor Festlegung in der Datei
  (`einstellungen.quelle: datei` bzw. `einstellungen.festgelegt: [...]`) vor Datenbank vor Datei
  vor Standard; Betriebswerte (`database`, `server`, `auth`, `gesellschaften`, alle Pfade,
  `elster.eric`, Webhook-Adresse, eVatR-URL, FinTS-Produkt-ID) kommen immer aus Datei oder
  Umgebung. Ein zentraler Abschnittsleser ersetzt jedes `yaml.safe_load` der Konfiguration;
  innerhalb eines Befehls bzw. einer Anfrage gilt ein Stand, und es gelten die Einstellungen der
  Datenbank, mit der der Befehl arbeitet. Validierung mit denselben Modellen wie beim Lesen und
  Querprüfungen (Konten im Kontenrahmen, Bankkonto-Sachkonto, Skontokonten, Auftraggeber-IBAN);
  Gleichzeitigkeit über Versionsnummern; Bestätigungsstufen nach Spec 10c Anhang A — Lockerungen
  von Kontrollen werden bei aktivem Vier-Augen-Prinzip ein Antrag (`einstellungsantraege`, 7 Tage
  gültig), den eine zweite Person mit Freigaberecht bestätigt. Werte, die vom Zeitraum abhängen
  (`elster.voranmeldungszeitraum`, `elster.dauerfristverlaengerung`, `mandant.oss`,
  `abschluss.gewinnermittlung`), als „ab Zeitraum → Wert“; gesperrt, sobald der Zeitraum
  freigegeben, übermittelt oder abgeschlossen ist, Kontenrahmen und Wirtschaftsjahresbeginn
  nach der ersten Buchung. Geheimnisse (`versand.smtp.passwort`, `llm.api_key`, Webhook-Adresse
  der Benachrichtigung, ELSTER-PIN) verschlüsselt in `geheimnisse` (AES-GCM,
  `ACCOUNTI_SCHLUESSEL`), nie im Klartext in Datenbank, Journal, Log oder Export.
  `accounti einstellungen zeigen|setzen|verlauf|pruefen|uebernehmen|export|geheimnis|antraege`;
  `accounti verfahrensdoku --stichtag` mit Anhang „Änderungen der Einstellungen“. Einstellungen,
  Anträge und Geheimnisse laufen in Sicherung und Wiederherstellung mit und stehen als
  Organisationsunterlagen (10 Jahre) im Aufbewahrungsbericht.
- **Vier-Augen-Prinzip für Steuermeldungen** (`elster.vier_augen`, Standard aus): USt-VA und
  Dauerfristantrag brauchen dann zwei Freigaben derselben Werte von zwei verschiedenen Personen
  mit Recht `steuer_freigeben`; einschalten nur mit zwei solchen Personen, ausschalten nur auf
  Antrag. Ohne Schalter genügt eine Freigabe wie bisher.
- Neue Felder: `mandant.rechtsform`, `mandant.kennfarbe` (1–6); Modelle für `llm`, `import`,
  `datev`.
```

**Unter `### Geändert`** einfügen:

```markdown
- `llm.auto_buchen_schwelle`, `llm.provider` und `llm.model` wirken jetzt (bisher galt immer
  0,95 und das Standardmodell). Wer einen anderen Wert in der Konfiguration stehen hat, bekommt
  ihn ab diesem Update — `accounti einstellungen pruefen` weist darauf hin.
- `datev.wirtschaftsjahr_beginn` wird als Tag und Monat gelesen und geschrieben (`"07-01"`); ein
  Datum mit Jahr bleibt gültig, das Jahr zählt nicht.
- `accounti ustva freigeben`/`uebermitteln` und `ustva dauerfrist --freigeben|--uebermitteln`
  achten auf `elster.vier_augen`; `--von` zählt dann nicht als Person. Eine erfolgreiche Abgabe
  verbraucht alle Freigaben derselben Werte bis zur genutzten — auch ohne Schalter; eine ältere,
  doppelte Freigabe erlaubt keine zweite Abgabe mehr.
- `accounti fristen`, `pruefen regeln`, `kanaele connectoren` und `elster pin` haben `--db`;
  ohne Angabe gilt wie bei allen Befehlen `sqlite:///accounti.db` bzw. die Gesellschaft.
- Fehlt die Konfigurationsdatei, gelten die Einstellungen der Datenbank (bisher: Standards bzw.
  „Vorlage kopieren“).
- `accounti journal pruefen` vergleicht Einstellungsänderungen feldweise (nur geänderte Felder
  stehen im Journal).
```

### docs/bauplan.md

**Ergänzt** nach dem Absatz zu Baustein 10 (bzw. nach dem Absatz zu 10c, falls P1 ihn schon
angelegt hat):

```markdown
**Baustein 10c — Oberfläche und Einrichtung** ([Spec](specs/2026-10-26-oberflaeche-einrichtung.md))
entsteht in sieben Paketen in vier Wellen. **Paket P4 (Einstellungen: Fachkern + CLI) ist
fertig** ([Plan](plans/2026-10-26-oberflaeche-p4-einstellungen-kern.md)): Einstellungen je
Gesellschaft in der Datenbank, nur anfügend versioniert mit Journal und Hash-Kette; die YAML
bleibt Startwert und kann Abschnitte festlegen; Betriebswerte nur aus Datei und Umgebung; ein
Abschnittsleser für alle Lader mit einem Stand je Befehl bzw. Anfrage; Periodenwerte mit
Sperren; Lockerungen von Kontrollen nur auf Antrag mit zweiter Person; Geheimnisse im Tresor;
`accounti einstellungen`; Verfahrensdokumentation zum Stichtag; Vier-Augen-Prinzip für
Steuermeldungen. Die Seiten dazu folgen mit P5, Benutzer mit P6, der Assistent mit P7.
```

### docs/architektur.md

**Fügt** nach dem Abschnitt `### betrieb/` ein:

```markdown
### `einstellungen/` *(vorhanden — [Baustein 10c](specs/2026-10-26-oberflaeche-einrichtung.md), Paket P4)*

Wo Einstellungen leben und wie sie gelesen werden.

- **`leser.py`** — `lies_abschnitt(pfad, name)` ist der einzige Weg an einen Abschnitt der
  Konfiguration; jeder Lader (`lade_firma`, `lade_elster`, …) ruft ihn und validiert wie bisher
  mit seinem Modell. Vorrang je Abschnitt: Umgebung (`${VAR}`-Blätter der Datei) → Festlegung
  in der Datei (`einstellungen.quelle`/`festgelegt`) → neueste Version in der Datenbank → Datei
  → Standard. Betriebsabschnitte und -felder (`inventar.BETRIEBSFELDER`, alle Pfade) kommen immer
  aus der Datei. Ein `Stand` je CLI-Befehl bzw. Web-Anfrage (Kontextvariable) hält einen
  Schnappschuss der Versionen und die gelesenen Dateien fest; die CLI bindet ihn an die
  Datenbank aus `--db` bzw. der Gesellschaft (ohne beides `sqlite:///accounti.db`), das Web an
  die Gesellschaft der Sitzung oder des Tokens (`api/einstellungsstand.py`). Ohne Stand
  (Unit-Tests, Werkzeuge): nur die Datei. Eine fehlende Datei ist ein leerer Startwert. Ein
  Web-Stand ohne Bindung und ein Pfad einer anderen Gesellschaft lesen keine
  Datenbank-Abschnitte (fail-closed). `${…}` kommt nur aus der Datei. `geheimnis(name)`
  entschlüsselt Geheimnisse nur an den Stellen, die sie brauchen.
- **`dienst.py`** — Schreiben in der Sitzung des Aufrufers: `speichere` (Versionsprüfung unter
  der Schreibsperre, Validierung über die echten Lader, Querprüfungen, Sperren, Stufe K1/K2/K3,
  Version + Journal), `setze_feld`, `setze_periodenwert`, `uebernehme_aus_datei`, Anträge,
  Geheimnisse. CLI (`befehle/einstellungen.py`) und Einstellungsseiten (P5) rufen dieselben
  Funktionen.
- **`inventar.py`, `stufen.py`, `perioden.py`** — Daten: Abschnitte, Betriebs-, Geheim-,
  Perioden- und Kontofelder; Bestätigungsstufen nach Spec 10c Anhang A; Periodenwerte „ab
  Zeitraum → Wert“ und ihre Sperren.
- **`pruefung.py`, `verlauf.py`, `export.py`** — `einstellungen pruefen` (Validierung,
  Hash-Kette, Journalbezug, Datei ≠ Datenbank), Diffs je Version (Journal, Verfahrensdoku,
  Verlauf), YAML-Export als Rückweg.
```

**Ergänzt** im Abschnitt „## Datenmodell“ die Liste der Tabellen der Gesellschaftsdatenbank um:

```markdown
- `einstellungen` — Versionen je Abschnitt (nur anfügen; ORM, `GESCHUETZT`, Trigger unter
  SQLite und PostgreSQL; Hash-Kette je Abschnitt), `einstellungsantraege` (Lockerungen mit
  zweiter Person; Status nur aus „offen“), `geheimnisse` (AES-GCM, Bezug `<gesellschaft>:<name>`).
```

**Ergänzt** im Abschnitt „## Sicherheit“:

```markdown
- Einstellungen: Pfade und Betriebswerte nur aus Datei oder Umgebung; Geheimnisse nur als
  Chiffrat und nie in Modellen, Diffs, Journal, Log oder Export; Lockerungen von Kontrollen nur
  mit zweiter Person; `yaml.safe_load` nur an einer Stelle (AST-Test).
```

**Fügt** unter „## Erweiterungspunkte“ ein:

````markdown
### Neuen Konfigurationsabschnitt anschließen

1. Modell und Lader im Fachmodul wie bisher (`lade_x(pfad=STANDARD_PFAD) -> XEinstellungen`),
   gelesen **nur** über `einstellungen.lies_abschnitt(pfad, "x")` — `yaml.safe_load` außerhalb
   der Positivliste lässt `tests/test_lader_umbau.py` scheitern.
2. In `einstellungen/inventar.py` eintragen: `ABSCHNITTE["x"]`, der Lader in `LADER`, Pfadfelder
   in `BETRIEBSFELDER`, Geheimnisse in `GEHEIMFELDER` (mit Verbrauchsstelle über
   `einstellungen.geheimnis`), Konten in `KONTOFELDER`; steuer- oder sicherheitsrelevante Felder
   in `stufen.py`.
3. Ein Feld, das vom Zeitraum abhängt, als `Periodisch[...]` mit `…_fuer(zeitraum)` und Eintrag in
   `PERIODENFELDER` samt Sperrregel; das Rohfeld heißt `<name>_roh` mit Alias.
4. Ein Pfadfeld als `Betriebsfeld[...]` (Strukturtest); nimmt das Modell es auch unter dem
   Feldnamen an (Alias und `populate_by_name`), zusätzlich in `BETRIEBSFELD_NAMEN`. `${…}` nur in
   der Datei — der Leser gibt keinen Platzhalter aus der Datenbank weiter. Aufrufer geben dem
   Lader immer den Pfad mit (`tests/test_bindung_struktur.py`).
5. Golden-Daten ergänzen (`tests/werkzeuge/golden_lader.py`). **Einen Standard ändern** heißt:
   Golden-Daten bewusst neu erzeugen und die Änderung mit altem und neuem Wert im CHANGELOG unter
   „Geändert“ nennen — Standards sind in Datenbank-Versionen nicht eingefroren; `db upgrade`
   hält die Änderung je Installation als Journaleintrag `einstellung_standards` fest.
````

### docs/betrieb.md

**Fügt** nach dem Abschnitt „## Mehrere Gesellschaften“ ein:

````markdown
## Einstellungen: Datei und Datenbank

Die Konfigurationsdatei ist der **Startwert**. Sobald ein Abschnitt (z. B. `mandant`, `elster`,
`zahlung`) einmal über `accounti einstellungen` (oder später im Browser) geändert wird, gilt für
ihn der Stand aus der Datenbank der Gesellschaft. Die Datei wird für diesen Abschnitt dann nicht
mehr gelesen — mit drei Ausnahmen:

- **Betriebswerte** kommen immer aus der Datei: die Abschnitte `database`, `server`, `auth`,
  `gesellschaften`, `einstellungen` sowie `elster.eric.*`, `pruefung.archiv`,
  `pruefung.kontenrahmen_datei`, `abschluss.kontenzuordnung`, `anlagen.rechtsstand`,
  `belegkanaele.webhook.host`/`port`, `belegkanaele.email[].ca_datei`, `ustid_pruefung.url` und
  `bank.fints.produkt_id`. Sie lassen sich nicht über `einstellungen setzen` ändern.
- **Umgebungsvariablen** gehen vor: Steht in der Datei `${VAR}`, gilt die Variable, auch wenn
  der Abschnitt in der Datenbank gepflegt ist (dazu `ACCOUNTI_EVATR_URL`). Platzhalter gibt es
  nur in der Datei: `einstellungen setzen` weist einen eigenen `${…}` ab, ebenso einen anderen
  Wert an einem Feld, das in der Datei ein `${VAR}` hat (er bliebe ohne Wirkung), und aus der
  Datenbank wird nie eine Umgebungsvariable eingesetzt.
- **Festlegung:** Wer Konfiguration als Code führt, legt Abschnitte in der Datei fest — sie sind
  dann nur noch dort änderbar:

  ```yaml
  einstellungen:
    quelle: datei                 # alle Abschnitte aus der Datei (Datenbank-Versionen ruhen)
    # festgelegt: [elster, zahlung]   # oder nur diese
  ```

Ohne Datenbank-Version ändert sich nach dem Update nichts. Fehlt die Datei ganz (etwa im
Container nach der Einrichtung im Browser), gelten die Werte der Datenbank. `accounti einstellungen pruefen`
zeigt je Abschnitt die Herkunft und meldet, wenn die Datei vom Stand der Datenbank abweicht
(„es gilt die Datenbank“) — als Warnung, wenn die Datei **nach** der letzten Version geändert
wurde; `accounti serve` meldet das beim Start. Den Datei-Stand übernimmt
`accounti einstellungen uebernehmen --aus-datei [ABSCHNITT] --grund "…"`; den Stand der
Datenbank als Datei liefert `accounti einstellungen export --ziel DATEI` (Geheimnisse als
`${…}`). Zusammen mit `einstellungen.quelle: datei` ergibt der Export dieselben Werte.

**Verlauf.** Jede Änderung ist eine neue Version mit Person, Zeitpunkt, Quelle und Grund; nichts
wird überschrieben oder gelöscht (Organisationsunterlagen, § 147 Abs. 1 Nr. 1 AO, 10 Jahre).
`accounti verfahrensdoku --stichtag JJJJ-MM-TT` dokumentiert den damals gültigen Stand samt
Änderungsanhang. Werte, die vom Zeitraum abhängen, tragen ein „ab“:

```yaml
elster:
  voranmeldungszeitraum: { 2026: monat, 2027: quartal }   # Einzelwert gilt für alle Jahre
mandant:
  oss: { 2026-Q1: false, 2027-Q1: true }
```

Ein Zeitraum mit freigegebener oder übermittelter Meldung, festgeschriebenem Monat oder
abgeschlossenem Jahr ist gesperrt; Kontenrahmen und Beginn des Wirtschaftsjahres nach der ersten
Buchung.

**Bestätigung.** Mit eingerichteten Benutzern braucht jede Änderung in der CLI die Rolle
`verwalter` und den Einmalcode (`ACCOUNTI_EINMALCODE` für Skripte). Wer bei aktivem
`zahlung.vier_augen` bzw. `elster.vier_augen` eine Kontrolle abschwächt (Vier-Augen aus,
Freigeberliste erweitern, Höchstbetrag anheben, KI-Schwelle senken, Prüfregeln abschalten),
stellt einen Antrag; eine zweite Person mit `zahlung_freigeben` bzw. `steuer_freigeben`
bestätigt ihn mit ihrem Code (`accounti einstellungen antraege bestaetigen ID`) innerhalb von
7 Tagen. Gibt es keine zweite Person, bleibt nur die Festlegung in der Datei.

Felder, die bestimmen, wohin ein Zugang geht — Host, Port und Verschlüsselung von SMTP
(`versand.smtp`) und Postfächern (`belegkanaele.email[]`), `basis_url`, `erlaubte_hosts` und
`kopfzeilen` eines Connectors, `llm.provider` und `llm.model` —, brauchen im Browser den Code bzw.
den Verwaltungsmodus. Wer Zugänge über `${VAR}` bereitstellt und ihr Ziel allein bestimmen will,
legt die Abschnitte fest (`einstellungen.festgelegt: [versand, belegkanaele, llm]`).

**Vier-Augen für Steuermeldungen** (`elster.vier_augen`, Standard aus): USt-VA und
Dauerfristantrag brauchen dann zwei Freigaben derselben Werte von zwei Personen mit
`steuer_freigeben`. Einschalten geht nur, wenn es zwei solche aktive Benutzer gibt — sonst
bliebe jede Meldung vor der Frist hängen.

**Geheimnisse.** SMTP-Passwort, LLM-API-Schlüssel, die Webhook-Adresse der Benachrichtigung und
die ELSTER-PIN lassen sich verschlüsselt in der Datenbank ablegen:

```bash
printf '%s' "$SMTP_PASS" | accounti -g muster einstellungen geheimnis setzen versand.smtp.passwort
accounti -g muster einstellungen geheimnis liste       # nur Name, gesetzt am, von
```

Der Wert kommt nur über stdin. Ein `${VAR}` in der Datei und die PIN-Datei
(`elster.eric.pin_datei`) gehen vor. Ein Klartext-Passwort in der Datei verhindert, dass der
Abschnitt in die Datenbank übernommen wird — vorher auf `${VAR}` oder ein Geheimnis umstellen.

**Container.** `config/` bleibt schreibgeschützt (`:ro`, `read_only: true`); Einstellungen
ändern sich trotzdem — sie liegen in der Datenbank:

```bash
docker compose run --rm app einstellungen setzen mandant.rechnung.zahlungsziel_tage 21 --grund "neue AGB"
```
````

**Ergänzt** im Abschnitt „## Sicherung und Wiederherstellung“ nach dem ersten Absatz:

```markdown
Einstellungsversionen, Anträge und Geheimnisse sind Tabellen der Gesellschaftsdatenbank und
laufen mit. Geheimnisse liegen nur als Chiffrat in der Sicherung: Wiederherstellen lassen sie
sich nur mit **demselben** `ACCOUNTI_SCHLUESSEL` und in eine Gesellschaft mit demselben Kürzel
(sonst `einstellungen geheimnis setzen` neu). Die Konfigurationsdatei selbst ist nicht in der
Sicherung — wer sie mitsichern will, legt `accounti einstellungen export` daneben.
```

**Ergänzt** im Abschnitt „## Upgrades“ nach dem Block „Update auf Baustein 7“:

```markdown
**Update auf Baustein 10c, Paket P4** (Migration `<rev>`: Tabellen `einstellungen`,
`einstellungsantraege`, `geheimnisse`; Trigger gegen Ändern und Löschen der Versionen unter
SQLite und PostgreSQL): `db upgrade` wie oben, sonst nichts — bis zur ersten Änderung gelten die
Werte der Datei wie bisher. Zwei Dinge wirken ab diesem Stand neu: `llm.auto_buchen_schwelle`,
`llm.provider` und `llm.model` (bisher ohne Wirkung, immer 0,95) und `datev.wirtschaftsjahr_beginn`
als Tag und Monat (ein Datum mit Jahr bleibt gültig). `accounti einstellungen pruefen` einmal
ausführen: Es meldet ungültige oder unvollständige Abschnitte und einen Kontenrahmen, der nur
unter `mandant` steht. Das Downgrade geht nur, solange noch keine Einstellung in der Datenbank
gespeichert ist. Nach jedem späteren Update `accounti db upgrade` ausführen, auch ohne neue
Migration: Es hält geänderte Standards der Einstellungen im Journal fest (Verfahrensdokumentation).
```

**Ergänzt** im Abschnitt „## Aufbewahrung und Löschkonzept“ in der Aufzählung:

```markdown
- Einstellungsversionen und Änderungsanträge sind Organisationsunterlagen (§ 147 Abs. 1 Nr. 1,
  Abs. 3 AO, 10 Jahre); accounti sondert sie nie aus — sie tragen den Verlauf der
  Verfahrensdokumentation.
```

### Spec 10c, Anhang A (Ergänzung, P4b; **Spec-Ergänzung**, D26)

**Eingetragen (P4b, Abschnitt B):** unter der Tabelle von Anhang A als „Weitere K2-Felder“.

**Ergänzt** in Anhang A der Spec (`docs/specs/2026-10-26-oberflaeche-einrichtung.md`) bei den
K2-Feldern, mit Datum und Verweis auf diesen Plan:

```markdown
- **Ziel eines Zugangs** (Ergänzung 26.10.2026, P4 D26): `versand.smtp.host`, `.port`,
  `.verschluesselung`; `belegkanaele.email[].host`, `.port`, `.verschluesselung`;
  `belegkanaele.connectoren[].basis_url`, `.erlaubte_hosts`, `.kopfzeilen`; `llm.provider`,
  `llm.model`. Grund: Wer sie ändert, lenkt einen gespeicherten Zugang (Tresor, Geheimnis,
  `${VAR}`) oder die Bankumsätze an einen anderen Server, ohne das Geheimnis zu sehen;
  `verschluesselung: keine` schickte das Passwort im Klartext. `benutzer` bleibt K1.
```

### config/accounti.example.yaml

**Ergänzt** am Anfang nach `database:`:

```yaml
# Einstellungen (optional): Ab der ersten Änderung über "accounti einstellungen" (bzw. im
# Browser) gilt je Abschnitt der Stand aus der Datenbank; diese Datei ist dann Startwert.
# einstellungen:
#   quelle: datei                # alle Abschnitte nur aus dieser Datei
#   festgelegt: [elster, zahlung]  # oder nur diese Abschnitte
```

**Ergänzt** in `mandant:` nach `name:`:

```yaml
  rechtsform: gmbh             # einzelunternehmen, ek, gbr, ohg, kg, gmbh, ug, gmbh_co_kg, ag, eg, partg, sonstige
  # kennfarbe: 1               # 1–6: Farbe der Gesellschaft in der Oberfläche (sonst aus dem Kürzel)
```

**Ersetzt** in `mandant:` die Zeile `oss: false …` durch:

```yaml
  oss: false                   # OSS-registriert? Dann zahlen EU-Privatkunden ihren Landessatz;
                               # ab einem Quartal: { 2026-Q1: false, 2027-Q1: true }
```

**Ersetzt** in `datev:` die Zeile(n) zu `wirtschaftsjahr_beginn` durch:

```yaml
  wirtschaftsjahr_beginn: "01-01"   # MM-TT; abweichendes WJ (§ 4a EStG) z.B. "07-01":
                                    # abschluss --jahr 2026 = 01.07.2025–30.06.2026 (Jahr des
                                    # WJ-Endes); ein Datum mit Jahr wird weiter gelesen
```

**Ergänzt** in `elster:` nach `dauerfristverlaengerung:`:

```yaml
  # voranmeldungszeitraum und dauerfristverlaengerung ab einem Jahr:
  #   voranmeldungszeitraum: { 2026: monat, 2027: quartal }
  vier_augen: false                # true: USt-VA und Dauerfristantrag brauchen zwei Personen
                                   # mit steuer_freigeben (einschalten nur mit zwei solchen)
```

**Ergänzt** in `abschluss:` beim Kommentar zu `gewinnermittlung`:

```yaml
                                 # ab einem Wirtschaftsjahr: { 2026: euer, 2027: bilanz }
```

**Ersetzt** in `llm:` den Kommentar über `auto_buchen_schwelle` durch:

```yaml
  # Ab welcher Confidence automatisch buchen (0.0-1.0)? Wirkt ab Baustein 10c; bei
  # elster.vier_augen ist Senken nur mit zweiter Person möglich
```

---

## Prüfbefunde und Umgang

Gegnerische Prüfung von Fassung 1 auf `main` 18faeaa (Urteil: „umsetzbar: nein“; nach H1–H4 mit
H4 als Entscheidung des Nutzers und M1–M6: ja). Jeder Befund ist am Code nachgeprüft, bevor er
übernommen wurde. Die Fundstellen stehen in der Spalte „Nachgeprüft“. Eine Spalte „Umgang“
nennt, wo der Befund in Fassung 2 steht, und begründet jede Abweichung vom Vorschlag. Die
Gegenprüfung von Fassung 2 steht darunter (Kennung „G-…“, eingearbeitet in Fassung 3). Wo sie
einen Umgang aus der ersten Runde ändert, ist das in der Zeile vermerkt.

### Hoch

| Nr. | Nachgeprüft | Umgang |
|-----|-------------|--------|
| H1 `${VAR}` aus Datenbank-Werten löst jede Umgebungsvariable auf | **bestätigt:** `erechnung/versand._ersetze_variablen` über den ganzen Abschnitt (auch von `aufgaben` genutzt), `belege/kanaele/einstellungen.loese_auf` für Postfach-Passwort (`aufbau.passwort_fuer`) und Connector-Kopfzeilen und -Parameter (`json_http._aufloesen`); D8 erlaubte `${VAR}` in Geheimfeldern neuer Daten | **übernommen.** D7 „`${…}` nur aus der Datei“: Schreiben weist jedes `${` ab, das nicht gleich dem Blatt der Datei ist (auch Geheimfelder, D8 angepasst). Der Leser gibt keinen Platzhalter aus der Datenbank weiter (ersetzt durch das gleiche Datei-Blatt oder entfernt), `pruefen` meldet einen Fehler. Tests in Schritt 2, 4, 7, 12, 13; Sicherheit, Doku |
| H2 `journal pruefen` meldet ab der zweiten Änderung falsche Verlaufsbefunde | **bestätigt:** `pruefung/journal._pruefe_verlauf` mit `_unterschiede` über `set(alt) \| set(neu)`; A40 schreibt nur geänderte Felder unter `objekt_id` = Abschnitt | **übernommen** als D27: `TEILSTAENDE`, Stand je Schlüssel fortgeschrieben, verglichen nur die Schlüssel des Vorher-Stands. Das prüft strenger als „nur gemeinsame Schlüssel“: Ein falsches Vorher für ein früher geändertes Feld fällt weiter auf. Tests in Schritt 7 |
| H3 Fehlende Datei: Lader ignorieren die Datenbank | **bestätigt:** `is_file()`-Wächter in `konfiguration.py` (119, 165, 192, 214), `elster/konfiguration.py` (178, 192, 203), `erechnung/versand.py` 103, `aufgaben/einstellungen.py` 185, `belege/kanaele/einstellungen.py` 209, `abschluss/konfiguration.py`, `integrationen/einstellungen.py`, `mahnwesen`, `bank`, `pruefung`, `anlagen`, `zahlung`, `export/datev_stammdaten`, `pruefung/verfahrensdoku._Doku.roh` | **übernommen** als D25: fehlende Datei = `{}`, Wächter entfallen, Meldung nur ohne Datei und ohne Version (`quelle_vorhanden`). Pilot-Lader schon in Schritt 2; AST-Test, Lader-Tests, Handprobe im Container ohne Datei |
| H4 Wechsel des Ziel-Hosts gibt gespeicherte Zugänge preis | **bestätigt:** IMAP-Host aus `EmailPostfach.host`, Passwort aus Tresor bzw. `${VAR}`; SMTP ebenso; `{zugang}` geht an `basis_url`; `llm.provider`/`model` wirken ab D18; Anhang A macht nur Passwörter zu K2 | **übernommen als Vorschlag, entschieden am 26.10.2026 wie vorgeschlagen** (D26, Offener Punkt 6; Spec-Ergänzung Anhang A; Rest siehe G-N4). Abweichungen vom Vorschlag: `verschluesselung` (SMTP und IMAP) kommt hinzu, weil `keine` das Passwort im Klartext schickte. `benutzer` bleibt K1, weil er das Ziel des Geheimnisses nicht ändert. In der CLI wirkt K2 wie K1 (immer Code); die Stufe zählt ab P5 |

### Mittel

| Nr. | Nachgeprüft | Umgang |
|-----|-------------|--------|
| M1 Befehle ohne `--db` lesen nur die Datei | **bestätigt:** AST über `cli.py` und `befehle/` findet genau `fristen`, `pruefen regeln`, `kanaele connectoren`, `elster pin` mit `config` ohne `db`; `kontext.standardwerte["db"]` nur mit Registry oder `ACCOUNTI_DB` | **übernommen, beide Vorschläge:** Ersatzwert `STANDARD_DB` (= Standard von `DB_OPTION`) und `--db` an den vier Befehlen, Strukturtest mit leerer Ausnahmeliste (D3, Schritt 3) |
| M2 `gesellschaft liste/zeigen` lesen b unter dem Stand von a | **bestätigt:** `befehle/gesellschaft.py` ruft `lade_buchhaltung(g.konfiguration)` je Eintrag (gt-betrieb Z. 67, 88) | **übernommen:** `mit_quelle` je Gesellschaft und fail-closed in der CLI für den Pfad einer anderen Gesellschaft der Registry (D5, Schritt 3, Tests mit SKR04 nur in b) |
| M3 Validierung über alle Lader hat Nebenwirkungen | **bestätigt:** `_ersetze_variablen` wirft bei fehlender Variable; D16 lief jeden Lader, der den Abschnitt liest, ohne Zurechnung | **übernommen, verfeinert:** Prüfmodus ohne Auflösung, Fehler an Platzhalterblättern zählen nicht. Abweichung vom Vorschlag „übrige Fehler werden Hinweise“: In nicht geänderten Abschnitten zählen Fehler, die **erst durch die Änderung** entstehen, weiter als Fehler (Vergleich ohne/mit Änderung). Sonst ließe sich über `mandant.bank.bic` ein ungültiger Auftraggeber in `zahlung` speichern (`Firma` prüft die BIC nicht, `Auftraggeber` schon). Schon vorhandene Fehler werden Hinweise (D16, Tests in Schritt 7) |
| M4 Unbekannte Feldpfade still angenommen | **bestätigt:** `extra="forbid"` nur in `abschluss/kontenrahmen.py`, `belege/kanaele/*`, `pruefung/einstellungen.py`; `Firma`, `Buchhaltung`, `ElsterEinstellungen` ohne | **übernommen:** `unbekannte_felder` über `inventar.MODELL` mit Vorschlag, beim Übernehmen nur Hinweis. Beim Nachprüfen gefunden: `datev_stammdaten` liest `mandant.sachkonten_laenge` am Modell vorbei; das Feld wird Modellfeld (D16, Schritt 5, 7) |
| M5 Unvollständiger `mandant` ohne Steuernummer und USt-IdNr. nicht speicherbar | **bestätigt:** `Firma._pflichten` wirft `ValueError` (Fehlerart `value_error`) | **übernommen:** Fehlerart `pflicht_fehlt` (`PydanticCustomError`, Text unverändert), `unvollstaendig_erlaubt` je Abschnitt über Fehlerarten (D16, Schritt 5, 7) |
| M6 Periodenwerte noch roh gelesen | **bestätigt:** `gewinnermittlung_angegeben` (gt-abschluss) mit Verbrauchern `cli.py` 1455 und `pruefung/verfahrensdoku.py` 165, 556 fehlte; `lade_oss` liefert `bool(dict)`; `mypy` (strict, ohne pydantic-Plugin) fände `!= "bilanz"` nicht | **übernommen:** Rohfelder `*_roh` mit Alias, damit `mypy` jeden alten Zugriff findet; `lade_oss(pfad, zeitraum)` und `gewinnermittlung_angegeben(pfad, wj)` mit Pflichtparameter; AST-Test gegen Rohzugriffe (D14, Schritt 6) |
| M7 Datei-Cache über (realpath, mtime_ns, size) kann veralten | **bestätigt** (Zeitstempel-Takt, gleiche Länge) | **übernommen** mit Inhalts-Hash als Schlüssel (Datei klein lesen, nur Parsen cachen). Dass der Hash zugleich `datei_hash` sei, ist durch G-N2 berichtigt: `datei_hash` gilt dem normalisierten Abschnitt (D9). `st_ino`/`st_ctime_ns` nicht gewählt, weil auch das bei schnellem Neuschreiben am Ort nicht sicher wäre (Schritt 2) |
| M8 D6 weicht von E2 (F1) ab | **bestätigt:** Spec E2 „Datei bzw. Standard plus Änderung“ | **berechtigt, als Entscheidung des Nutzers vorgelegt** (D6, Offener Punkt 5). Die Begründung gegen das Einfrieren steht jetzt in D6: Rückfallwerte (`zahlung.auftraggeber`, `buchhaltung.kontenrahmen`), Kontenrahmen-Standards von `abschluss`/`kasse` und OSS-Konten von `elster`. Die Alternative für F1 wörtlich ist beschrieben. **Zurückgewiesen** ist der Teilvorschlag „je Version die accounti-Version festhalten“: `__version__` ist `0.1.0-dev` und wird nicht je Update erhöht, und ein Update zwischen zwei Versionen bliebe unsichtbar. Als Ausgleich bleibt der Golden-Test „leer“ dauerhaft Wächter über alle Standards, und jede Standard-Änderung steht im CHANGELOG. **Durch G-M4 ergänzt:** Der Ausgleich nannte noch die accounti-Version. Jetzt hält die Datenbank die Standards als Journaleinträge `einstellung_standards` fest (D6) |
| M9 TDD-Reihenfolge stimmt nicht | **bestätigt:** Schritt-3-Tests brauchen umgebaute Lader; `test_umgebung_schlaegt_alles` brauchte `lade_versand`; `test_pruefen_exit_code` brauchte `pruefe_alles` | **übernommen:** Pilot-Lader `lade_buchhaltung`, `lade_elster` in Schritt 2; `test_umgebung_schlaegt_alles` prüft in Schritt 2 den Leser, der Lader-Teil steht in Schritt 4; `pruefen` samt Exit-Code-Test in Schritt 13 |
| M10 „unbekanntes Konto“ mit Spannen nicht prüfbar | **bestätigt** per Skript: `arten` von SKR03 (21 Spannen) und SKR04 (20) decken 0000–9999 ohne Lücke ab; `namen` hat nur 45 bzw. 26 Einträge | **übernommen:** „unbekannt“ = Form (Ziffern, Sachkontenlänge, 0000) und Personenkonto statt Sachkonto; Kontoart je Feld. Grenze in D16, Grenzen und AK-Zuordnung (AK77) ehrlich benannt. Beim Nachprüfen gefunden: 8736 (SKR03 „Skonto gewährt“) ist auch unter SKR04 ein Erfolgskonto und bleibt unerkannt; SKR03-Skontostandards unter SKR04 hätten jedes Speichern von `buchhaltung` blockiert, darum gelten Querprüfungen nur für gesetzte Werte, Standards ergeben eine Warnung |
| M11 CI ohne PostgreSQL | **bestätigt:** `.github/workflows/ci.yaml` ohne Dienst, `tests/pg_hilfe.py` überspringt ohne `ACCOUNTI_TEST_PG` | **übernommen:** Job `postgresql` mit `services: postgres:16.<n>` (genau gepinnt, mindestens zwei Wochen alt), ganze Suite, bestehende PG-Tests laufen mit (Schritt 1) |
| M12 Ein PR mit 18 Schritten | **berechtigt** | **übernommen, anderer Schnitt** (D28): P4a Lesen (0–6, mit Periodenwerten), P4b Schreiben (7–10, 12, 13, 16, mit Sperren), P4c Steuer-Vier-Augen, Export, Stichtag (11, 14, 15). Abweichung vom Vorschlag: Periodenwerte und Sperren nicht erst in P4c. Sonst gäbe es auf `main` einen Schreibweg, der den Voranmeldungszeitraum rückwirkend ändert oder den Kontenrahmen nach Buchungen wechselt. `elster.vier_augen` kommt geschlossen in P4c, damit der Schalter nie gesetzt, aber wirkungslos ist |

### Niedrig

| Nr. | Nachgeprüft | Umgang |
|-----|-------------|--------|
| N1 Falsche Annahmen | **bestätigt:** nur `cryptography` begrenzt; `e7153706b43a` hängt an `d5a849692843`, Paket E ohne Migration; `seiten/freigaben.py` seit c019c2a; mit Registry Namen aus der Registry; `lade_elster` liest über `_mit_oss_konten` auch `integrationen`, `buchhaltung`; Worktrees inzwischen gt-debitoren 82120b5, web-oberflaeche 1d3cf59 | **übernommen:** Stand der Grundlage, Kopf, Sicherheit (Abhängigkeiten), D21, `LADER` mittelbar mit dynamischem Test (`test_lader_lesen_was_registriert_ist`) |
| N2 `erzeuge` hat schon `stand` | **bestätigt** (`pruefung/verfahrensdoku.py`, `stand: date \| None`) | **übernommen:** `--stichtag` füllt `stand`, Quelle aus `session.get_bind()`, Kopf kennzeichnet den gemischten Stand (Schritt 15) |
| N3 `fristen 2027` | **bestätigt** (`--jahr` ist Option) | **übernommen** (`fristen --jahr 2027`) |
| N4 Importzyklus `leser.herkunft` | **bestätigt** (D1 gegen D23) | **übernommen:** `herkunft` nach `pruefung.py`, im Leser nur `herkunft_roh` (D23) |
| N5 `waehle_uebermittler` verlangt `pin_datei` | **bestätigt** (Schleife über `bibliothek`, `zertifikat`, `pin_datei`) | **übernommen:** `pin_datei` keine Pflicht mehr, gesetzte PIN-Datei geht vor, Test ohne PIN-Datei mit Geheimnis (Schritt 10) |
| N6 Hash-Definition | **bestätigt** (`journal.kanonisch` ohne `default=`) | **übernommen:** ohne `id` und `hash`, Normalform vorher, `erstellt_am` wie das Journal über `model_dump(mode="json")`, Test SQLite = PostgreSQL (D9, Schritt 1) |
| N7 Rechte für `antraege ablehnen` widersprüchlich | **bestätigt** (D12 gegen Schritt 9) | **übernommen:** Antragsteller mit `VERWALTEN`, sonst Recht der Kontrolle (D12, Tests) |
| N8 `uebernehmen` mit Lockerung | **bestätigt** als Testlücke (`stufe` vergleicht schon alt/neu wirksam) | **übernommen:** Test `test_uebernahme_aus_datei_mit_lockerung_wird_antrag` |
| N9 `berater_nummer` als Zahl | **bestätigt** (`str(datev.get(...))`, Vorlage mit Text) | **übernommen:** Text mit Ziffernprüfung, Zahl wird wie heute zu Text (Schritt 5) |
| N10 Schnappschuss-Verbindung schließen, Sperre im Prozess-Cache | **berechtigt** | **übernommen:** eine kurze Lesetransaktion, Schnappschuss im Speicher, `threading.Lock`, zwei Tests (Schritt 2) |
| N11 Namens-Regex anfällig | **berechtigt** | **übernommen mit Ergänzung:** Markierung `Betriebsfeld[...]` ist die Quelle der Wahrheit; Regex und Typ `Path` bleiben als Netz mit begründeten Ausnahmen, weil eine vergessene Markierung sonst unbemerkt bliebe (D7) |
| N12 Export mit Passwort in der URL | **berechtigt** (`ohne_passwort` vorhanden) | **übernommen** (Schritt 14, Test) |
| N13 Golden-Test braucht eigenen Serialisierer | **bestätigt** (bool, dict, `Partnerdaten`, Datum; `lade_firma` auf „leer“ wirft) | **übernommen** inklusive Fehler als Ergebnis (D20, Schritt 0) |
| N14 Antragsinhalt hashen | **berechtigt** | **übernommen:** `inhalt_hash`, Anzeige und Neuberechnung bei der Bestätigung (D9, Schritt 9, 12) |
| N15 D19-Verbrauch nur mit `vier_augen`? | **berechtigt** (Klarstellung fehlte) | **entschieden: gilt immer**, mit Begründung in D19 (sonst belebte das Ausschalten alte Freigaben). Der übliche Ablauf ohne Schalter bleibt wie bisher. Neu ist nur, dass eine doppelte ältere Freigabe mit verbraucht wird; das steht im CHANGELOG. Zwei Tests |

### Gegenprüfung von Fassung 2 (eingearbeitet in Fassung 3)

Urteil der Gegenprüfung: „umsetzbar: ja“, mit der Bedingung, M1, M3, M4 und M5 vor bzw. in P4a
und M2 vor Schritt 7 nachzutragen. Kein Hoch-Befund. Nachgeprüft auf `main` 87c6c8d (Paket A
inzwischen gemergt) und in den Branches. Die Bestätigungen der Gegenprüfung (H1–H3, M1–M7,
M9–M12 eingearbeitet; Zurückweisungen zu M3, M12, H4, M7, N11 und der Grund zu M8 berechtigt)
stehen nicht noch einmal hier. Die Zeilennummern beziehen sich auf den genannten Stand.

**Entscheidung D26** (zu H4, G-N4): entschieden am 26.10.2026 wie vorgeschlagen (Orchestrator).
Host, Port und Verschlüsselung bei SMTP und IMAP, `basis_url`, `erlaubte_hosts` und `kopfzeilen`
der Connectoren sowie `llm.provider`/`llm.model` sind K2 (Einmalcode). Die Ergänzung von Anhang A
der Spec ist als Doku-Baustein „Spec 10c, Anhang A“ markiert und kommt mit P4b. Eingetragen in
Kopf, D26, Schritt 9, Sicherheit, Grenzen, Offener Punkt 6 und `docs/betrieb.md`.

| Nr. | Nachgeprüft | Umgang |
|-----|-------------|--------|
| G-M1 Kopfabhängige Migrationstests brechen, sobald P4a Kopf wird | **bestätigt:** `main` `tests/test_db_upgrade.py:201, 227, 280, 289` (`downgrade -1`; 227 und 280 erwarten „Downgrade abgebrochen … erp“), `fix/gesamttest-abschluss` `tests/test_migration_anlagen_buchung.py:35`, `feat/web-oberflaeche` `tests/test_migration_web.py:89, 92` (`SPRACHE` als Kopf) und `:134, 137`; P1-Plan Schritt 3 mit `KOPF = get_current_head()`. `main` stellt `test_migration_belegvollstaendigkeit.py:145` schon auf `VOR` um | **übernommen:** Tests an `REV`/`VOR` (Schritt 1), Kopftest nur „ein Kopf, == `SCHEMA_STAND`, `REV` in der Kette“. Neu ist die Pflichtaufgabe „Kopfabhängige Migrationstests umstellen“ mit `git grep` vor dem Migrations-Commit und der Liste im PR. Regel mit P1 als Offener Punkt 8; den P1-Plan ändert dieser Plan nicht. Ergänzt in Kontext (Alembic), Berührungspunkte, Migration und A118 |
| G-M2 Unbekannte Felder der Datei-Basis blockieren oder verfälschen (`mandant.kontenrahmen`) | **bestätigt:** `Firma` (`konfiguration.py:61–76`) kennt `kontenrahmen` nicht, `lade_buchhaltung` liest ihn als Rückfall (`:198–206`). Die Vorlage auf `main` 87c6c8d führt ihn nicht mehr unter `mandant`, das Prüfskript meldet dort nur `mandant.sachkonten_laenge`. Bestandsdateien können ihn aber noch dort haben; dafür gibt es den Rückfall. Zusätzlich geprüft: `lade_mandant`, `lade_steuerangaben`, `lade_eigene_firma`, `lade_zahlung` und `_Doku` lesen nur Felder von `Firma` | **übernommen:** Fehler nur für unbekannte Felder der Änderung, Felder der Basis entfallen mit Hinweis (D16, Schritt 7). `inventar.UMZUG` wie vorgeschlagen. Ergänzt wurde: Die erste `buchhaltung`-Version nimmt den Wert gleich mit, bei festgelegter `buchhaltung` kommt `FestgelegtError` mit Weg. Vier Tests in Schritt 7 |
| G-M3 P4a nutzt Teile aus P4b | **bestätigt:** `pruefung.abweichungen` entsteht erst in Schritt 13. `einzelne_gesellschaft` liest den Namen über `lade_eigene_firma` (`web-oberflaeche` `api/dienste.py:149`), umgebaut erst in Schritt 4. `_Doku.roh()` wird nur für `mandant` und `belegkanaele` genutzt (`verfahrensdoku.py:129, 207, 732`) | **übernommen:** Startmeldung samt Test nach Schritt 13, Name samt Test nach Schritt 4. **Abweichung:** kein `wirksam_alle`. `_Doku.abschnitt(name)` liest über `lies_abschnitt` (Schritt 4); `lies_abschnitt` gibt ohnehin keine Datenbank-Geheimnisse aus (D8), ein neuer Leser-Aufruf ist unnötig |
| G-M4 Ausgleich in D6 widerspricht der Zurückweisung von M8 | **bestätigt:** `__version__ = "0.1.0-dev"` (`src/accounti/__init__.py:3`), genutzt in `verfahrensdoku.py:173, 736`; kein Build-Argument im `Dockerfile` | **übernommen, andere Lösung:** Journaleinträge `einstellung_standards` je Abschnitt (nur geänderte Pfade) aus `db upgrade` und `speichere`; `serve` und `pruefen` warnen; Anhang der Verfahrensdoku (D6, Schritte 7, 13, 15). **Nicht gewählt:** `standard_hash` je Version bzw. Build-Kennung. Beides zeigt nur den Stand beim Schreiben, ein Update zwischen zwei Versionen bliebe unsichtbar (der Grund aus M8). Werte nennt beides nicht. Keine Spalte, darum hängt die Migration von P4a nicht an D6 |
| G-M5 `lade_llm` bricht ohne `${ANTHROPIC_API_KEY}` | **bestätigt:** Vorlage `config/accounti.example.yaml:74`, `cli.py:2261, 2329` (`LLMEngine() if llm else None`), `_ersetze_variablen` wirft (`erechnung/versand.py:89–94`); `LLMEngine` hat heute kein `api_key` (`klassifikation/llm.py:34–40`) | **übernommen:** `${VAR}` nur in `api_key`, nachsichtig (`None`), Schwellen immer lesbar, Test `test_ohne_api_key_variable_laeuft_no_llm` (Schritt 5) |
| G-N1 Absprache mit P1 zur Middleware | **bestätigt:** P1-Plan R-P1-4 und Offener Punkt 4, `web-oberflaeche` `api/app.py:71` `add_middleware(Sicherheit)`; Starlette fügt vorn ein, die zuletzt hinzugefügte liegt außen | **übernommen:** Registrierung vor `Sicherheit`, Test `test_sicherheit_ist_die_aeusserste_middleware`, Bindung im gemeinsamen Kern mit `vielleicht_angemeldet`, falls P1 vorher gemergt ist; Offener Punkt 7 gilt auch für P4a (Berührungspunkte, Schritt 3) |
| G-N2 `datei_hash` widersprüchlich | **bestätigt** (Schritt 2 gegen D9) | **übernommen:** D9 gilt, der Hash der ganzen Datei ist nur Cache-Schlüssel; Test `test_datei_hash_nur_ueber_den_abschnitt` |
| G-N3 Platzhalter in Versionen machen `pruefen` rot | **bestätigt** am Plan: Der Leser legt Platzhalterblätter ohnehin aus der Datei darüber, gespeicherte sind wirkungslos | **übernommen:** gleiche Platzhalterblätter werden nicht gespeichert; Fehler nur für `${` ohne Platzhalter der Datei an demselben Pfad (D7, Schritte 2, 7, 13). **Beim Einarbeiten ergänzt:** Betriebsfelder werden ebenso nicht gespeichert, und der Leser entfernt sie aus einer Version vor dem Überlagern. Sonst gälte bei fehlendem Datei-Blatt der Datenbank-Wert (A42). Test `test_betriebsfeld_der_version_gilt_nie` |
| G-N4 K2 lenkt im Verwaltungsmodus trotzdem ein `${VAR}`-Geheimnis um | **berechtigt** als Restrisiko | **nicht übernommen** (Alternative zur Entscheidung D26, die wie vorgeschlagen gefallen ist). Benannt in D26, Sicherheit, Grenzen und `docs/betrieb.md`, mit der Festlegung des Abschnitts in der Datei als Weg |
| G-N5 D24 verweist zu früh auf `einstellungen export` | **bestätigt:** `export` erst P4c; `accounti sicherung erstellen` gibt es (`befehle/sicherung.py:133`) | **übernommen:** Meldung nennt `sicherung erstellen`, P4c ergänzt `export` (D24, Schritt 1, Migration). Beim Einarbeiten gefunden: Der Upgrade-Block für P4a nannte `einstellungen pruefen` (erst P4b); er wird beim Aufteilen gekürzt (Doku-Bausteine) |
| G-N6 PostgreSQL-Job ungenau | **bestätigt:** `ci.yaml` installiert Tesseract und Prüfwerkzeuge und setzt `ACCOUNTI_PRUEFWERKZEUGE_PFLICHT=1`. Die Tests überspringen ohne beides (`test_belege_ocr.py:49`, `test_erechnung_kosit_pruefer.py:20`) | **übernommen** als „ausdrücklich ohne“: der Job installiert `.[dev,fints]` und läuft ohne Tesseract, Prüfwerkzeuge und Pflicht-Variable; ruff, mypy und Coverage nur im Job `test` (Schritt 1) |
| G-N7 Prozess-Cache veraltet bei neu angelegter Datenbank | **berechtigt** (etwa Wiederherstellung unter derselben URL bei laufendem `serve`) | **übernommen:** Schlüssel mit Zeilen-`hash` aus derselben Abfrage; Test `test_cache_erkennt_neu_angelegte_datenbank` (Schritt 2) |
| G-N8 Stände der Worktrees veraltet | **bestätigt und überholt:** `main` steht inzwischen auf 87c6c8d (#32, Paket A), `gt-betrieb` gibt es nicht mehr. `gt-debitoren` 2f62e17, `gt-steuer-datev` 243754f, `gt-belege` 2d1aec2, `web-oberflaeche` 43031a7. `git diff` seit den Ständen von Fassung 2: keine Änderung an Ladern, Konfigurationsmodulen, Migrationen; `safe_load` weiter 30 Stellen in 25 Dateien | **übernommen:** Kopf und „Stand der Grundlage“ nachgezogen; Golden-Daten beim Rebase aus `main` ohne P4 neu erzeugen, falls Lader sich ändern (Schritt 0) |
| G-N9 Kleinigkeiten | **bestätigt:** Fristen zu D26 widersprüchlich; `lade_oss(pfad, zeitraum)` gegen „Signatur unverändert“; Vorlage `mandant.sachkonten_laenge` „4 oder 6“ (Z. 11); Doku-Blöcke für P4b mit Export und Vier-Augen; P1-Plan B4: P1 liest keine YAML und leitet die Kennfarbe aus dem Kürzel ab | **übernommen:** D26 entschieden (Frist entfällt); Ausnahme in Ziel und D1 benannt; „Personenkonto = Sachkontenlänge + 1“ (D16); Kürzungsliste für P4b und P4a bei den Doku-Bausteinen; D28 und Schritt 5 berichtigt (P5 und P7 bauen auf dem Leser, nicht P1) |

### Zurückgewiesen

Kein Befund ist ganz zurückgewiesen. Teilweise nicht übernommen, jeweils oben begründet:
- M8: accounti-Version je Version festhalten
- M3: alle Fehler anderer Abschnitte zu Hinweisen machen
- M12: Periodenwerte und Sperren erst in P4c
- H4: `benutzer` als K2
- M7: `st_ino`/`st_ctime_ns` als Schlüssel
- G-M3: `wirksam_alle` im Leser (unnötig, `_Doku.abschnitt` über `lies_abschnitt`)
- G-M4: `standard_hash` je Version bzw. Build-Kennung (ersetzt durch Journaleinträge der Standards)
- G-N4: Ziel-Host-Felder bei `${VAR}`-Zugang als Betriebsfelder (D26 ist anders entschieden; Restrisiko benannt)

### Gegnerische Prüfung P4c

Prüfung am 21.12.2026 (Lauf wf_9d3f33b8-5e8) des Branches
`feat/oberflaeche-p4c-vier-augen-export-stichtag` (ab15fff, Diff gegen `main` 53bd13a) in vier
Blicken (sicher, verhalten, fach, tests), je mit Gegenprüfung. Die Schwere ist die nach der
Gegenprüfung, in Klammern die des Prüfers, wo sie abweicht; „Urteil“ ist das der Gegenprüfung.
Behoben in vier Gruppen (Vier-Augen; Schwärzung, Export und `pruefen`;
Verfahrensdokumentation; Doku): Jeder Befund, der Code betrifft, testgetrieben (Test zuerst
rot), reine Testlücken mit Mutationsnachweis. Einzelheiten unter „Umsetzung P4c — Stand und
Abweichungen“ (Behebungen nach der gegnerischen Prüfung P4c) und an den Schritten 11, 13, 14
und 15.

**sicher-1, verhalten-1 und fach-1 sind ein Fehler**, aus drei Blicken gefunden: Die Abgabe
(`ustva uebermitteln`, `ustva dauerfrist --uebermitteln`) hat keine Rechteprüfung, also läuft
`_pruefe_registry` dort nie; eine eigene `--config` mit `einstellungen.quelle: datei` und ohne
`vier_augen` schaltete das Vier-Augen-Prinzip der Datenbank ab — auch mit Registry und
Benutzern, entgegen der Zusage in Sicherheit, Grenzen, `docs/betrieb.md` und Handbuch. Die
Gegenprüfung von verhalten-1 stufte auf Mittel herab (wer die Datenbank beschreiben kann,
kann Freigaben ohnehin fälschen; der CLI-Aufrufer gilt als Betreiber) und zeigte, dass die
Umgehung auch ohne Registry nur mit `--db` und `--config` geht — `_pruefe_registry` in der
Abgabe hätte sie nicht geschlossen. Die Gegenprüfungen von sicher-1 und fach-1 hielten Hoch:
Die kontrollierte Person bestimmt selbst, wie viele Freigaben die Abgabe braucht, und
`zahlung.vier_augen` (das Vorbild) ist über `_handelnd` geschützt.

| Nr. | Schwere | Urteil | Befund | Umgang |
|-----|---------|--------|--------|--------|
| sicher-1 | Hoch | bestätigt | Vier-Augen für Steuermeldungen lässt sich auch mit Registry und Benutzern per eigener `--config` umgehen | **behoben mit Test** (4f94fb6, ae9b88b, cfc6110; Doku 58546d8): `elster.vier_augen` nur verschärfbar — `wirksamer_schalter` nimmt Datenbank-Version ODER geladenen Stand (nicht lesbar = an) in Freigabe, Abgabe, Dauerfrist, Browser und Verfahrensdokumentation; eine erste Freigabe unter dem Schalter trägt nie allein, auch nicht nach dem Abschalten. Geschützt durch Datenbank-ODER-Datei, nicht durch `_pruefe_registry` |
| verhalten-1 | Mittel (von Hoch) | teilweise | dasselbe wie sicher-1, mit der falschen Zusage in `docs/betrieb.md` | **behoben** (wie sicher-1); Zusagen in Plan, `docs/betrieb.md` und Handbuch berichtigt |
| fach-1 | Hoch | bestätigt | dasselbe wie sicher-1 | **behoben** (wie sicher-1) |
| sicher-2 | Niedrig | teilweise | Export und Anhang lassen Klartext neben `${VAR}` und Geheimnisse unter deutschen Schlüsselnamen (`zugang`, `pin`, `schlüssel`, `sig`, `code=`) stehen | **behoben mit Test** (4a21ac6): nur reine Platzhalter bleiben (in Geheimfeldern nur `${VAR}` als ganzer Wert); `_GEHEIMER_NAME` erweitert, fachliche Schlüssel (BU-, Steuer-, Kontenschlüssel …) ausgenommen; `code` als geheimer Abfrageparameter. **Offen:** `access_code` als Schlüssel klingt nicht geheim (Heuristik, Grenze). Die Gegenprüfung: Fall (a) stammt nur aus der vom Betreiber geschriebenen Datei; ein gesetztes Geheimnis (AK32) kommt nie in den Export |
| sicher-3 | Niedrig | teilweise | `ohne_passwort`: `sslpassword` und `pass%77ord` bleiben sichtbar, eine Adresse ohne Zugangsdaten mit „@“ in der Abfrage wird auf einen falschen Rechner umgeschrieben | **behoben mit Test** (5c1bf42, mit verhalten-2). Die Gegenprüfung: die Anzeige verhielt sich schon auf `main` so; neu war nur der Export mit derselben Funktion |
| sicher-4 | Niedrig | bestätigt | U+2028/U+2029 im Grund oder in Werten schleust im PDF der Verfahrensdokumentation Überschriften ein; HTML/Markdown aus Freitext unmaskiert | **teilweise behoben mit Test** (0b91ebc, 074e5f2): U+2028/U+2029 sind Steuerzeichen (`anzeige._STEUERND`; im Grund abgewiesen, in Ausgaben als Escape), `als_pdf` trennt nur am Zeilenumbruch. **Bewusst nicht:** Markdown-/HTML-Escape von Freitext in der `.md` (Grenze; das PDF setzt ihn als Text) |
| verhalten-2 | Mittel | bestätigt | Export verstümmelt Freitexte und Adressen mit „://…:…@“ (Schwärzen bis zum letzten „@“) und schreibt sie so zurück; der Rundlauf ist gebrochen | **behoben mit Test** (5c1bf42): nur das Passwort der Zugangsdaten (Lesart von `rechner_der_adresse`) und Passwort-Parameter (auch `sslpassword`, Schlüssel %-dekodiert); in Freitext nur `schema://benutzer:passwort@`. Rundlauf mit Mahntext und Adresse gleich |
| verhalten-3 | Niedrig (von Mittel) | teilweise | `einstellungen pruefen` endet mit Traceback, wenn die Systemdatenbank ungültig oder nicht erreichbar ist (`main`: Exit 0); eine fehlende SQLite-Datei wird angelegt | **behoben mit Test** (628a194): Hinweis „Systemdatenbank nicht lesbar — Vier-Augen-Empfehlung nicht geprüft“, Exit 0, nichts angelegt |
| verhalten-4 | Niedrig | bestätigt | Feldnamen im Anhang der Verfahrensdokumentation nicht maskiert (Bidi/ESC aus Schlüsseln wie Rollennamen) | **behoben mit Test** (49d4be5) |
| verhalten-5 | Niedrig | teilweise | Eine zweite Dauerfrist-Freigabe derselben Person verbraucht den Einmalcode und scheitert erst danach | **behoben mit Test** (7e7bc60): Fachprobe vor dem Code. Die Gegenprüfung: im Plan schon als offen genannt (Schritt 11), kein Umgehen |
| verhalten-6 | Niedrig | **widerlegt** | Export macht frei gewählte Schlüssel (Rolle „keyuser“) zu Platzhaltern; das Rücklesen scheitert | **bewusst so**, keine Änderung. Die Gegenprüfung: Das ist die begründete Ergänzung „fail-closed“ aus Schritt 14 (lieber zu viel schwärzen als ein Geheimnis exportieren); die Folge ist laut, nicht still (Meldung „Umgebungsvariable … nicht gesetzt“); mit gesetzter Variable ergibt der Rundlauf dieselben Werte, und `docs/betrieb.md` verspricht „dieselben Werte“ zusammen mit dem Weg über die Variable |
| verhalten-7 | Niedrig | **widerlegt** | `--stichtag` rechnet in naiver Serverzeit; im Container (UTC) landen Änderungen kurz nach Mitternacht deutscher Zeit am Vortag | **bewusst so**, keine Änderung. Die Gegenprüfung: kein Befund des Diffs — D9 legt naive Ortszeit „wie das Journal“ fest, systemweit und schon auf `main` (Verfahrensdokumentation `date.today()`, Journal `datetime.now()`); Zeiten im Anhang und Tagesgrenze des Stichtags stehen in derselben Serverzeit; das fehlende `TZ` im Image ist älter als P4c; `pruefe_sendejahr` nimmt Europe/Berlin wegen einer ELSTER-Regel, nicht als Konvention |
| fach-2 | Niedrig (von Mittel) | teilweise | Nach dem Rückweg (Export, `quelle: datei`) gelten die Sperren abgeschlossener Zeiträume (A46) nicht mehr, ohne Hinweis | **dokumentiert mit Test** (7468937): Kopf des Exports, Handbuch Kapitel 2, `docs/betrieb.md`, Grenzen. Die Gegenprüfung: nicht neu und nicht an den Export gebunden — ein Abschnitt aus der Datei hatte nie Verlauf, Sperren oder Meldepflicht. **Folgepaket:** Sperren gegen Datei-Werte prüfen; überlappende Zeiträume (Q3 nach freigegebenem August) weist `ustva freigeben` nicht ab (Lücke vor P4c) |
| fach-3 | Niedrig | bestätigt | Verfahrensdokumentation zu einem vergangenen Stichtag zeigt für heute festgelegte Abschnitte den Datei-Stand, obwohl bis dahin Datenbank-Versionen galten, ohne Hinweis | **behoben mit Test** (f191527): Werte weiter wie heute (seit wann festgelegt ist, weiß accounti nicht), aber gekennzeichnet — Quelle je Abschnitt „heute in der Datei festgelegt — zum Stichtag lag Datenbank-Version N vor (siehe Anhang)“, Satz im Kopf und im Anhang; Handbuch Kapitel 9 |
| tests-1 | Niedrig | teilweise | Die einschließliche Zeitgrenze des Verbrauchs (D19/N15, `<=`) ist ungetestet | **Test ergänzt** (fe54e8b, mit und ohne Schalter; Mutation `<` rot). Die Gegenprüfung: gleiche Zeitpunkte gibt es praktisch nur in Tests (Mikrosekunden) |
| tests-2 | Niedrig | bestätigt | Maskierung der Verfahrensdokumentation nur im Anhang, bei Freigebern und Perioden-Person getestet; sechs Mutanten überleben | **Test ergänzt** (da66b84): je Stelle eine Zusicherung, 11 von 11 Mutanten rot |
| tests-3 | Niedrig | bestätigt | Firmenname im Titel maskiert, in „Unternehmen:“ (Abschnitt 1) roh | **behoben mit Test** (dfac97b): Kopfdaten über `_frei` |
| tests-4 | Niedrig | bestätigt | Handbuch-Fehlertabelle: „Wer gibt frei?“ nur ohne Benutzer — gilt aber immer ohne Schalter und ohne `--von` | **dokumentiert** (58546d8), am Code geprüft |

**Offene Punkte des Baus vor der Prüfung** (Umsetzung P4c, Schritte 11 und 15): (1) `elster
protokoll` setzte „frei: …“ unmaskiert in die Tabelle — **behoben mit Test** (28e3724).
(2) `einstellungen verlauf` zeigte alt → neu ungeschwärzt — **behoben mit Test** (b547bb4,
`export.geschwaerzt_im_feld`, auch `verlauf --json`); dabei gefunden und ebenso behoben:
`einstellungen antraege` (Zeilen und `--json`) gab die Daten der Änderungen ungeschwärzt
aus. (3) Ohne `db_url` nannte die Verfahrensdokumentation das Datenbanksystem „unbekannt“
und keinen SQLite-Trigger, mit abweichender `db_url` deren System — **behoben mit Test**
(6e94ecd: aus dem Dialekt der Sitzung, `db_url` nur noch zum Erkennen einer gleichen
Systemdatenbank); unter PostgreSQL nicht von Hand angesehen (erwartet „Datenbank
postgresql“ ohne SQLite-Trigger). (4) `ustva dauerfrist --freigeben` ohne Fachprobe vor dem
Code — **behoben mit Test** (7e7bc60, verhalten-5).

**Handprobe:** Schritt 17 verlangt die Docker-Handprobe nur für P4b (CLI-Teil von AK24,
bestanden am 17.12.2026). Für P4c war keine geplant; P4c decken die Probe ohne Docker auf
einer Scratch-Datenbank (Schritt 17), die CLI-Proben der Prüfer und Gegenprüfer und die
Testsuite ab. *Nachtrag:* Nach der Runde 3 ist eine Docker-Handprobe unter PostgreSQL
nachgeholt und bestanden (beeff2f; Schritt 17, Gegnerische Prüfung) — auch die
Verfahrensdokumentation unter PostgreSQL (Bau-Punkt 3 oben) ist damit von Hand angesehen.

**Offen nach der Prüfung (benannt, nicht Auftrag):** Sperren gegen Datei-Werte und
überlappende Zeiträume (Folgepaket, fach-2); die Empfehlung in `pruefen` liest den geladenen
Schalter statt `wirksamer_schalter` (Schritt 13); das Journal (`einstellung_geaendert`)
speichert Adressen mit Passwort und Werte unter Kopfzeilen wie `X-Zugang` ungeschwärzt in
`vorher`/`nachher` (Geheimfelder fehlen dort; die Werte sind Teil der Hash-Kette, ob die
Anzeige schwärzt, ist eine eigene Entscheidung); weitere Freitexte der
Verfahrensdokumentation laufen nur über `_zelle`, nicht über `maskiere` (Postfach,
Bankkonto-Bezeichnung, Namen und Muster von Regeln, LLM-Modell,
`aufgaben.erinnerung.eskalation_an`, `pruefung.belegfrei`, Pfade); Markdown/HTML in Freitext
der `.md` (sicher-4); `access_code` und andere neutrale Namen (sicher-2); Spec R11/R13 nennen
die Festlegung in der Datei als Ausweg ohne zweite Person — für `elster.vier_augen` gilt das
nicht mehr, wenn die Datenbank-Version ihn einschaltet (die Datei kann ihn dann nicht
abschalten; Ausweg ist eine zweite Person mit `steuer_freigeben`), die Spec ist nicht
angepasst; im Commit 4f94fb6 fehlt die Leerzeile nach dem Betreff (ohne Folgen beim
Squash-Merge). *Stand nach der Nachprüfung der Nachbesserung:* Empfehlung (c59931a),
Freitexte der Verfahrensdokumentation (e3ba779) und Spec R11/R13 (Nachtrag, 97fb287) sind
erledigt; Journal und überlappende Zeiträume bleiben Folgepakete (schon auf `main`).

#### Gegenprüfung der Behebung

Eine unabhängige Gegenprüfung der Behebungen (21.12.2026, Stand 76ca219) ließ zwei Befunde
teilweise offen (sicher-2, sicher-4) und fand sechs neue (code-n1, code-n2, code-n3,
tests-doku-n1, tests-doku-n2, tests-doku-n3). Jeder Punkt wurde am Code nachgeprüft;
Code-Änderungen testgetrieben (Test zuerst rot), reine Testlücken und festgeschriebene
Grenzen mit Mutationsnachweis.

| Nr. | Art | Nachprüfung | Umgang |
|-----|-----|-------------|--------|
| code-n2 | neu, Mittel | trifft zu: `_bewerte` nahm für die Lockerungen unter `elster.vier_augen` (Schwelle senken, Prüfregeln abschalten) nur den alten wirksamen Stand — mit einer eigenen `--config`, die `elster` mit `vier_augen: false` festlegt, waren sie K2 mit einem Code („llm: Version 1 gespeichert“), während Freigabe und Abgabe den Schalter über `wirksamer_schalter` als an sahen. Für `zahlung.vier_augen` trifft es nicht zu: Die Freigabe der Zahlungen liest denselben geladenen Stand wie die Stufen (`zahlung/freigabe.py`), es gibt keine Schieflage; mit Registry schützt die Rechteprüfung von `zahlung freigeben`/`zahlung sepa` | **behoben mit Test** (e7597cb): `stufen.NUR_EINSCHALTBAR = {"elster.vier_augen"}`; `_bewerte` nimmt dafür den alten Stand ODER die Datenbank-Version (`dienst._in_der_version_an`, Lesart wie `wirksamer_schalter`: was kein klares Aus ist, gilt als an; ist die Datenbank nicht lesbar, scheitert die Änderung). `test_einstellungen_antraege.py::test_festgelegte_datei_schaltet_die_kontrolle_der_steuer_nicht_ab` (beide Lockerungen) mit Gegenprobe `::test_festgelegte_datei_und_version_aus_keine_antraege`, CLI `test_elster_vier_augen_schalter.py::test_eigene_config_lockert_unter_dem_schalter_nur_per_antrag` (Aufbau des Prüfers: Benutzer, keine Registry), `::test_stufen_lesen_die_version_wie_freigabe_und_abgabe` (sieben Werte). Mutationen: `NUR_EINSCHALTBAR` leer 3 rot, Wert der Version ignoriert 5 rot |
| code-n1 | neu, Niedrig | trifft zu: Seit 5c1bf42 galt jeder Wert mit Leerraum als Text, dessen Muster in Benutzer und Passwort keinen Leerraum zulässt; `postgresql+psycopg://buchhaltung:Mein Sicheres Kennwort@…` stand in `einstellungen export` und `gesellschaft zeigen` im Klartext (per CLI nachgestellt), mit Zeilenumbruch am Ende ein Teil des Passworts; `main` schwärzte beides | **behoben mit Test** (4dfecb4, 4956e75): `kontext._ganze_adresse` — Schema am Anfang (Leerraum an den Enden zählt nicht und bleibt stehen) und Leerraum nur in Benutzer und Passwort: eine Adresse. Ein Text bleibt es ohne Passwort in den Zugangsdaten oder als Satz (Doppelpunkt mit Leerraum daneben und mehrere Wörter davor bzw. Zugangsdaten ohne Leerraum davor). Neue Fälle in `GESCHWAERZT` (Leerzeichen, Tab, Zeilenumbruch, „@“ mit Leerzeichen, Leerraum am Anfang, `u: geheim`, Satz hinter Zugangsdaten), `test_cli_gesellschaft.py::test_gesellschaft_liste_und_zeigen_ohne_passwort[streng geheim]`, Anhang und Rundlauf. Neun Mutationen, je Zweig eine, alle rot. Grenze (im Zweifel die Adresse): Grenzen, „Schwärzen ist eine Heuristik“ |
| code-n3 | neu, Niedrig | trifft zu: Der Mutant „nur ohne Schema ist Text“ überlebte; kein Test hielt Texte fest, die mit einer Adresse beginnen | **Test ergänzt** (f5562fa): drei solche Texte in `UNVERAENDERT` (auch als Mahntexte im Rundlauf und im Anhang); der Mutant ist rot (4 Tests). Nach code-n1 tragen sie die Zweige „mehrere Wörter“ und „kein Passwort“ (Mutationen rot) |
| tests-doku-n2 | neu, Mittel | trifft zu: `wirksamer_schalter` nimmt die Datenbank-Version nur als Untergrenze; ohne Version gilt der geladene Wert, und ohne Registry oder ohne eingerichtete Benutzer prüft niemand die `--config` (`_pruefe_registry` kehrt ohne Registry zurück, `pruefe_befehlsrecht` ohne Benutzer schon vorher — „oder ohne eingerichtete Benutzer“ ergänzt nach der Nachprüfung der Nachbesserung, tests-doku-m3). Kapitel 8 (Grenzen), Kapitel 2 (Vorrang), CHANGELOG und der Kopf des Exports sagten unbedingt „nur einschalten“ | **dokumentiert mit Test** (c35ebd4): eingeschränkt auf „schaltet die Datenbank-Version ihn ein“, mit Grenze und Ausweg (`einstellungen setzen elster.vier_augen true --grund "…"` hält ihn als Version fest; `--grund` in Vorlage und CHANGELOG erst seit der Nachprüfung der Nachbesserung, tests-doku-m4) in Kapitel 8 und 2, `docs/betrieb.md`, `docs/architektur.md`, CHANGELOG, Kopf des Exports (`::test_kopf_nennt_die_grenzen_der_datei`) und Vorlage; `test_elster_vier_augen_schalter.py::test_schalter_nur_in_der_datei_haelt_erst_eine_version_fest`. **Folgepunkt:** ein Hinweis in `pruefen`, wenn der Schalter nur aus der Datei kommt — umgesetzt nach der Nachprüfung der Nachbesserung (Einordnung b, b2c1ba3) |
| tests-doku-n1 | neu, Niedrig | trifft zu: Ohne Pfad liest `_ende_hinter_zugangsdaten` „rechner:port?…@“ bzw. „…#…@“ als Passwort mit „?“ bzw. „#“ — wie `rechner_der_adresse`; CHANGELOG, Testkommentar und Docstrings sagten „in Pfad, Abfrage oder Fragment“ ohne Einschränkung | **dokumentiert mit Test** (fa09e75): auf „hinter einem Pfad“ eingeschränkt (CHANGELOG, Tests, `ohne_passwort`, `ende_der_zugangsdaten`, Schritt 14, Grenzen); drei Fälle ohne Pfad in `GESCHWAERZT`. Regel bewusst nicht geändert: Die Mutation „ohne Pfad kein Passwort“ ließ auch `u:2024#Sommer@h/db` stehen (5 Tests rot) — ohne Pfad sind beide Lesarten gleich (fail-closed) |
| tests-doku-n3 | neu, Niedrig | trifft zu: `speichere` weist einen festgelegten Abschnitt ab („… dort ändern“), `uebernehmen` ohne Auswahl überspringt ihn („nicht übernommen“) | **dokumentiert mit Test** (78638fa): Kapitel 2 nennt beides und dass `uebernehmen` nach dem Aufheben der Festlegung einen abweichenden Periodenwert eines gesperrten Zeitraums abweist; `test_einstellungen_antraege.py::test_uebernehmen_festgelegt_erst_ohne_festlegung_und_mit_sperren` (Mutationen Festlegung und Sperre je rot) |
| sicher-2 | teilweise | trifft als Grenze zu, am Code nachgesehen: `klingt_geheim("access_code")` und `klingt_geheim("code")` sind falsch — ein Schlüssel `access_code:` bzw. `code:` und `?access_code=` in einer Adresse bleiben im Klartext, `?code=` wird geschwärzt (`_GEHEIME_ABFRAGE`; nachgestellt); benannt in `docs/betrieb.md` (Export), Schritt 14 und Grenzen | **bewusst so**, keine Änderung: Heuristik; der Wert stammt aus der vom Betreiber geschriebenen Datei, ein gesetztes Geheimnis (AK32) kommt nie in den Export, und jeder weitere Name macht auch Buchhaltungswerte zu Platzhaltern (laut, verhalten-6) |
| sicher-4 | teilweise | trifft als Grenze zu: U+2028/U+2029 stehen in `anzeige._STEUERND`, `als_pdf` trennt mit `split("\n")`; Markdown/HTML im Freitext der `.md` bleibt unmaskiert (Grenzen, „Verfahrensdokumentation als Markdown“) | **bewusst so**, keine Änderung: Das PDF setzt Freitext als Text; ein Escape änderte den Text der `.md` für jeden Leser |

**Offen nach der Gegenprüfung (benannt, nicht Auftrag):** Hinweis in `pruefen`, wenn
`elster.vier_augen` nur aus der Datei kommt (tests-doku-n2); Port vor „@“ ohne Pfad
(tests-doku-n1) und die Abgrenzung Text/Adresse bei Leerraum (code-n1/code-n3) als Grenzen
der Heuristik; `access_code` (sicher-2) und Markdown/HTML in der `.md` (sicher-4) wie
benannt. Die volle Suite und PostgreSQL liefen in diesem Schritt nicht (nur betroffene
Dateien und Nachbarn). *Stand nach der Nachprüfung der Nachbesserung:* Den Hinweis in
`pruefen` gibt es (b2c1ba3).

#### Nachprüfung der Nachbesserung (Runde 3)

Eine weitere unabhängige Nachprüfung (21.12.2026, Stand 53881ed gegen `main` 53bd13a; zwei
Blicke, Code und Tests/Doku, mit Korpus und CLI-Proben in eigenen Kopien) prüfte die
Behebungen der Gegenprüfung nach: code-n3, tests-doku-n3 und die Doku zu code-n1 und code-n2
behoben; code-n1, code-n2, tests-doku-n1 und tests-doku-n2 teilweise — die Reste stehen
unter den neuen Punkten code-m1, code-m2, tests-doku-m1 bis -m4. Dazu ordnete sie offene
Punkte ein (a bis e, Spec R11/R13). Behoben in zwei Gruppen (Code; Doku): Code-Änderungen
testgetrieben (Test zuerst rot im Verhalten), reine Testlücken und festgeschriebene Grenzen
mit Mutationsnachweis (jede Mutation danach zurückgenommen, `diff -q` leer).

| Nr. | Schwere bzw. Einordnung | Urteil | Umgang |
|-----|-------------------------|--------|--------|
| code-m1 | neu, Mittel | trifft zu: Den alten Wert eines Lockerungsfelds nahm `_bewerte` aus dem wirksamen Stand. Eine eigene `--config` ohne Festlegung, die `llm.auto_buchen_schwelle` bzw. `pruefung.abgeschaltet` schon gelockert enthielt, ergab „keine Lockerung“ — `setzen` und `uebernehmen --aus-datei` speicherten die Version ohne Antrag, und sie galt danach für alle, während die Datenbank-Version `elster.vier_augen` einschaltete. Neu in P4c (das Feld kam mit 132bf52) | **behoben mit Test** (af0e6c4): `stufen.gegen_basis` und `dienst._basis` (jüngste Datenbank-Version des Abschnitts, ohne Version der Modell-Standard; nicht lesbar → Abbruch); K3, wenn der geladene Stand ODER die Basis lockert (Schritt 11, Sicherheit, Grenzen). Fünf Tests in `test_einstellungen_antraege.py`, einer per CLI in `test_elster_vier_augen_schalter.py`; Mutationen (Basis-Vergleich weg, `_basis` immer leer, Lesefehler abgefangen, Schalter ignoriert) je rot |
| code-m2 | neu, Niedrig | trifft zu: Drei Familien, die `main` schwärzte, blieben stehen — Leerraum im Benutzer mit „ :“ bzw. „: “, weitere Adressen hinter der ersten, „#“, „?“ oder Leerraum im Passwort einer Adresse im Text; im Korpus (1734 Fälle, SQLAlchemy `make_url` als Orakel) 191 Rückfälle gegenüber `main` | **behoben mit Test, mit Grenzen** (c0d00f7): Passwortklasse im Text mit „#“/„?“, Satz-Regeln in `_ganze_adresse`, Rest hinter der ersten Adresse durch das Textmuster (Schritt 14). Fünf Fälle in `GESCHWAERZT`, einer in `UNVERAENDERT`; je Familie und Regel eine Mutation rot. Rückfälle 191 → 78, ~~kein Text ohne Passwort verändert~~ im Korpus der Nachprüfung kein Text ohne Passwort verändert (der größere Korpus der Gegenprüfung fand sieben, darunter Mahntexte mit Uhrzeit — r3-n1, unten); die 78 und „rechner:8443?x=1@foo“ im Text als Passwort unter Grenzen („Schwärzen ist eine Heuristik“) |
| code-m3 | neu, Niedrig | trifft zu: `aufgaben.erinnerung.eskalation_an` ging roh in die Verfahrensdokumentation — ein Zeilenumbruch begann eine Zeile „# …“, im PDF eine Überschrift; das LLM-Modell lief nur über `_zelle` (ESC, U+202E, U+2028 roh). Schon auf `main`; der Grenztext im Plan behauptete `_zelle` | **behoben mit Test** (e3ba779, zusammen mit Einordnung d): jeder Freitext über `_frei` bzw. `maskiere` (Schritt 15); `test_pruefung_verfahrensdoku.py::test_freitext_bleibt_an_jeder_stelle_eine_zeile` (19 Stellen, vorher 18 rot im Verhalten); Grenztext berichtigt |
| code-m4 | neu, Niedrig | trifft zu, schon auf `main`: Ein Benutzer mit „@“ (`admin@srv`) und „#“, „?“ oder „/“ im Passwort bleibt ungeschwärzt, ebenso ein Abfrageparameter `password=` mit Leerzeichen in einer Adresse ohne Passwort in den Zugangsdaten | **bewusst nicht geändert** (keine Regression gegenüber `main`): als Grenze benannt (Grenzen „Schwärzen ist eine Heuristik“, Doku 078fc87) |
| tests-doku-m1 | neu, Niedrig | trifft zu: `docs/betrieb.md` nannte noch den alten Export-Kopf („nur einschalten“), zwei Überschriften dort und die in Sicherheit waren unbedingt | **berichtigt** (f8a640a): Export-Kopf wörtlich, Überschriften „Schaltet eine Datenbank-Version den Schalter ein, kann ihn keine Konfiguration abschalten“ (betrieb.md, Sicherheit, Grenzen) |
| tests-doku-m2 | neu, Niedrig | trifft zu: Docstrings (`ende_der_zugangsdaten`, `ohne_passwort`), CHANGELOG und ein Testkommentar sagten, ein Port vor „@“ hinter einem Pfad sei kein Passwort; ein „@“ mit Text davor im ersten Pfadabschnitt beendet aber Zugangsdaten („https://dav.example:8443/user@example.com/cal“ → „https://dav.example:***@example.com/cal“) | **dokumentiert mit Test** (759bba7): Regel bewusst gelassen (fail-closed, nicht von „/“ im Passwort zu unterscheiden); Texte auf „hinter dem ersten Pfadabschnitt bzw. in Abfrage oder Fragment hinter einem Pfad“ eingeschränkt, Schritt 14 und Grenzen ergänzt; zwei Fälle in `GESCHWAERZT`, einer in `UNVERAENDERT`. Mutationen („@“ im ersten Pfadabschnitt kein Ende: 3 Tests rot; der ganze Pfad statt des ersten Abschnitts: 2 rot) |
| tests-doku-m3 | neu, Niedrig | trifft zu: „ohne Registry übergeht ihn eine eigene `--config`“ — `pruefe_befehlsrecht` kehrt ohne eingerichtete Benutzer vor `_pruefe_registry` zurück, also auch mit Registry | **berichtigt** (2d480ee): „ohne Registry oder ohne eingerichtete Benutzer“ in Kapitel 2 und 8, `docs/betrieb.md`, CHANGELOG und Plan (Schritt 11, Sicherheit, Grenzen, Tabelle der Gegenprüfung) |
| tests-doku-m4 | neu, Niedrig | trifft zu: Vorlage und CHANGELOG empfahlen `accounti einstellungen setzen elster.vier_augen true` ohne `--grund` (Exit 2) | **berichtigt** (c7c7b2f): mit `--grund "…"`; der Befehl gegen eine Scratch-Datenbank geprüft, die Tests, die die Vorlage lesen, grün |
| Einordnung a | neu in P4c (Vorschlag: nur Doku) | Die Empfehlung „Vier-Augen einschalten?“ las den geladenen Schalter | **behoben mit Test** (c59931a): `wirksamer_schalter(geladen).an`; `test_einstellungen_pruefung.py::test_keine_empfehlung_wenn_die_version_einschaltet` (Mutation rot) |
| Einordnung b | neu in P4c (nacharbeiten) | Kein Hinweis in `pruefen`, wenn `elster.vier_augen` nur aus der Konfiguration kommt (Folgepunkt aus tests-doku-n2) | **behoben mit Test** (b2c1ba3): Hinweis mit Weg, bei festgelegtem `elster` mit Zusatz; zwei Tests in `test_einstellungen_pruefung.py`, der CLI-Test in `test_cli_einstellungen.py` ergänzt, Mutationen je rot (Schritt 13) |
| Einordnung c | schon auf `main` | Das Journal (`einstellung_geaendert`) schwärzt nicht | **Folgepaket (schon auf main)**: Grenzen „Das Journal schwärzt nicht“ |
| Einordnung d | schon auf `main` (in P4c beheben) | Freitexte der Verfahrensdokumentation nur über `_zelle` | **behoben mit Test** (e3ba779, siehe code-m3) |
| Einordnung e | schon auf `main` | `ustva freigeben` weist überlappende Zeiträume nicht ab (Quartal nach freigegebenem Monat) | **Folgepaket (schon auf main)**: wie bei fach-2 (Grenzen) |
| Spec R11/R13 | neu in P4c (in P4c beheben) | R11 und R13 nannten die Festlegung in der Datei als Ausweg ohne zweite Person; für `elster.vier_augen` trägt sie nicht, sobald eine Datenbank-Version ihn einschaltet | **Nachtrag** (97fb287): je Zeile „Nachtrag P4c (Prüfung)“ mit dem Ausweg (zweite Person mit `STEUER_FREIGEBEN`, Abschalten per K3-Antrag, bei festgelegtem `elster` erst die Festlegung aufheben); Anforderungstexte unverändert |
| PostgreSQL | Bau-Punkt (Schritt 15: „unter PostgreSQL nicht von Hand angesehen“) | Kein Test sah die Verfahrensdokumentation unter PostgreSQL | **Test ergänzt** (9df3412): `test_pruefung_verfahrensdoku.py::test_datenbanksystem_postgresql`; lokal übersprungen (kein PostgreSQL auf dem Server), der Lauf gehört zur PostgreSQL-Strecke (Schritt 17) |

**Offen nach der Nachprüfung der Nachbesserung (benannt, nicht Auftrag):** Journal ohne
Schwärzung (Einordnung c) und überlappende Zeiträume (Einordnung e) als Folgepakete, beide
schon auf `main`; die 78 verbleibenden Rückfälle der Schwärzung gegenüber `main` (code-m2)
und code-m4 als Grenzen der Heuristik; `access_code` (sicher-2) und Markdown/HTML in der
`.md` (sicher-4) wie benannt. Die Gruppen liefen nur die betroffenen Testdateien und ihre
Nachbarn; volle Suite, PostgreSQL und Docker-Handprobe stehen unter Schritt 17
(„Prüfläufe nach der Runde 3“).

**Gegenprüfung der Nachbesserung (Runde 3).** Eine unabhängige Gegenprüfung der Runde (Stand
e68e2db; Korpus von 1851 Fällen — Nachprüfung 1734, g6 18, Testfälle 3, eigene 96 — mit
SQLAlchemy `make_url` als Orakel, CLI-Proben in eigenen Kopien, Mutationen) ließ zwei Punkte
offen (code-m2, PostgreSQL-Test) und fand vier neue (r3-n1 bis r3-n4). Jeder Punkt am Code
nachgestellt; Code testgetrieben (Test zuerst rot im Verhalten), reine Testlücken mit
Mutationsnachweis (jede Mutation zurückgenommen, `diff -q` leer).

| Nr. | Schwere bzw. Stand | Urteil | Umgang |
|-----|--------------------|--------|--------|
| code-m2 | teilweise | trifft zu: Im größeren Korpus blieben 91 Paare stehen, die `main` schwärzte — 76 + 7 in der Familie „Leerraum im Benutzer und am Trenner“ (die 7 nur mit Leerraum am Ende des Benutzers, „u :pw@h“), 5 „Adresse mitten im Text“, 3 außerhalb der benannten Familien (r3-n2); sieben Texte ohne Passwort, die 53881ed ließ, änderte e68e2db (r3-n1; fünf davon die benannte Kehrseite „rechner:port?…@“). Der Satz „kein Text ohne Passwort verändert“ (Schritt 14, Tabelle oben) galt nur für den alten Korpus | **behoben bis auf benannte Grenzen** (585e82f, fe4190d, 02c29bd): r3-n1 und r3-n2 wie unten; dazu zählt Leerraum nur am Ende des Benutzers nicht als Leerraum im Benutzer (zwei Fälle in `GESCHWAERZT`, Mutation rot). Korpus: 91 → 81 (76 „Leerraum im Benutzer und am Trenner“, 5 „Adresse mitten im Text“), keiner gegenüber 53881ed; Texte ohne Passwort, die 53881ed ließ, ändert nur die benannte Kehrseite (fünf). Schritt 14, Grenzen und die Zeile code-m2 oben nachgetragen |
| PostgreSQL (pg-test) | teilweise | trifft zu als Lücke der lokalen Läufe: `test_datenbanksystem_postgresql` läuft nur in der PostgreSQL-Strecke der CI (`ACCOUNTI_TEST_PG`); lokal blieb die Mutation „, SQLite-Trigger“ für jedes System außer `mysql` grün | **Test ergänzt** (5d8bf8f): `test_pruefung_verfahrensdoku.py::test_sqlite_trigger_nur_unter_sqlite` täuscht `postgresql` bzw. `mysql` vor; die Mutationen „außer mysql“ und „immer“ lokal rot. Der echte Lauf unter PostgreSQL bleibt Schritt 17 |
| r3-n1 | neu, Mittel | trifft zu, am Code nachgestellt: „https://pay.firma.example — Hotline 08:00–18:00, Fragen: a@firma.example“ las `_ganze_adresse` seit c0d00f7 als Adresse (der erste Doppelpunkt steht in der Uhrzeit, ohne Leerraum daneben) und schwärzte bis zum „@“; Export und `verlauf` änderten den Mahntext, 53881ed nicht. Genauer als im Befund: „Tel. 089:1234“, „Ref:4711“ und „9:00–17:00“ ohne „Wort: “ danach schwärzten auch 53881ed und `main`. Der Vorschlag (`_SATZ.search(passwort)`) machte „mein user:Kennwort: Sommer@h“ (seit c0d00f7 in `GESCHWAERZT`) wieder zum Satz | **behoben mit Test** (585e82f), enger als vorgeschlagen: Satz, wenn der Benutzer Leerraum enthält, eine Ziffer hinter dem Doppelpunkt steht und im Passwort ohne „@“ nach einem weiteren Wort ein Satz-Doppelpunkt folgt (`_SATZ_NACH_EINEM_WORT`). Vier Texte in `UNVERAENDERT` (Export, Rundlauf, Anhang), fünf Wächter in `GESCHWAERZT`; Mutationen (Regel weg, ohne Ziffer, ohne „@“-Bedingung, Satz-Doppelpunkt irgendwo, ohne Leerraum im Benutzer) je rot. Grenze: „mein user:2024 Kennwort: x@h“ (Grenzen) |
| r3-n2 | neu, Niedrig | trifft zu: `_WEITERE_ADRESSE` suchte in den ganzen Zugangsdaten; „ schema://“ im Passwort („postgresql://u:Gx71 https://x@h/db“, auch mit Leerraum im Benutzer) ließ die Adresse im Klartext, `main` und 53881ed schwärzten | **behoben mit Test** (fe4190d): Satz nur, wenn der Benutzer Leerraum enthält und mit dem Schema einer weiteren Adresse endet, das Passwort also mit „//“ beginnt (`_SCHEMA_AM_ENDE`; auch „—https://b.example: …“, den 53881ed ließ und e68e2db schwärzte). Drei Fälle in `GESCHWAERZT`, einer in `UNVERAENDERT`; Mutationen (alte Regel, ohne Regel, nur Leerraum vor dem Schema, ohne „//“, ohne Leerraum im Benutzer) je rot. Kehrseite wie auf `main` und 53881ed: „https://a.example: siehe https://b.example, Mail a@b.example“ wird bis zum „@“ geschwärzt (Grenzen) |
| r3-n3 | neu, Niedrig | trifft zu: `_befunde_schalter` hängte bei jeder Festlegung „(dafür elster vorübergehend aus einstellungen.festgelegt nehmen)“ an; mit `einstellungen: {quelle: datei}` gibt es keine Liste, `setzen` scheiterte trotzdem (per CLI nachgestellt). Dieselbe Formulierung in Handbuch Kapitel 2 und 8, `docs/betrieb.md`, CHANGELOG und Schritt 13 | **behoben mit Test** (47f4b76; Doku da6c22d): `leser.festlegung(pfad)`; der Zusatz je Art (`festgelegt`, `quelle: datei` „… — das gibt alle Abschnitte frei“, beides). Tests je Art (vorher `quelle_datei` und `beides` rot im Verhalten), „der Weg trägt“ (danach `setzen` erfolgreich, kein Hinweis mehr) und CLI mit `quelle: datei` (auch `GITHUB_ACTIONS=true`); Mutationen je Zweig rot |
| r3-n4 | neu, Niedrig | trifft zu: Die Mutante `vergleich.vorher` statt `vergleich.nachher` in `dienst._bewerte` (Basis gegen den alten Stand) überlebte alle Tests; der Code war richtig | **Test ergänzt** (979e0d5): `test_einstellungen_antraege.py::test_reparatur_der_eigenen_datei_ohne_antrag` (`llm.auto_buchen_schwelle` 0,97 und `pruefung.abgeschaltet` leer aus einer eigenen Datei mit gelockerten Werten, ohne Version: kein Antrag); mit der Mutante beide rot (Schritt 11) |

**Offen nach der Gegenprüfung (benannt, nicht Auftrag):** die Rückfälle der Schwärzung
gegenüber `main` in den zwei benannten Familien (76 „Leerraum im Benutzer und am Trenner“, 5
„Leerraum in den Zugangsdaten einer Adresse mitten im Text“), die Grenze der Regel (d)
(„mein user:2024 Kennwort: x@h“) und die Kehrseite „rechner:port?…@“ bzw. „…#…@“ im Text
(Grenzen „Schwärzen ist eine Heuristik“); der Lauf von `test_datenbanksystem_postgresql`
gegen ein echtes PostgreSQL in der CI (Schritt 17). Die Gruppe lief nur die betroffenen
Testdateien und ihre Nachbarn; volle Suite und PostgreSQL stehen unter Schritt 17.

### Gegnerische Prüfung P4b

Prüfung am 17.12.2026 (Lauf wf_ce495c75-a15) des Branches
`feat/oberflaeche-p4b-einstellungen-schreiben` (9348d5c, gegen `main` 5c5ba4b) in vier Blicken
(sicher, verhalten, fach, tests) mit Gegenprüfung. Die Schwere ist die nach der Gegenprüfung,
in Klammern die des Prüfers, wo sie abweicht; „Urteil“ ist das der Gegenprüfung. Behoben in
fünf Gruppen (vier nach Dateien getrennt, eine für die Doku): Jeder Befund, der Code betrifft,
testgetrieben (Test zuerst rot), reine Testlücken mit Mutationsnachweis. Einzelheiten zu den
Behebungen unter „Umsetzung P4b — Stand und Abweichungen“ und an den Schritten 8, 10, 12, 13.

| Nr. | Schwere | Urteil | Befund | Umgang |
|-----|---------|--------|--------|--------|
| sicher-1 | Mittel (von Hoch) | teilweise | Steuerzeichen im Antragsgrund fälschen die Anzeige, die die zweite Person vor der Bestätigung sieht | **behoben mit Test** (c152ebb, da864ee): Der Dienst weist Steuerzeichen im Grund ab, die CLI maskiert Freitext aus der Datenbank, der Grund steht vor der Änderung |
| sicher-2 | Hoch | bestätigt | `mandant.oss` unter dem Feldnamen `oss_roh` umgeht die Festschreibungssperre und spaltet die OSS-Logik | **behoben mit Test** (7b6f618, d68df0d): Feldnamen beim Setzen abgewiesen, alle Leser über `perioden.rohwert`, beim Übernehmen gilt der Datei-Schlüssel (Hinweis) |
| sicher-3 | Niedrig (von Mittel) | teilweise | Roh eingefügter Antrag wird ohne Journal-Bezug bestätigt, Antragsteller und Recht frei wählbar | **teilweise behoben mit Test** (2e609a0): Recht aus der Kontrolle, Stufe beim Bestätigen neu bewertet. **Bewusst kein** Journal-Bezug: Wer roh einfügen kann, fügt Version und Journal genauso an. Zu starke Zusagen berichtigt (Abschnitt B, Sicherheit, `docs/betrieb.md`). Nach der Gegenprüfung der Behebung: `pruefen` meldet einen Antrag ohne Journaleintrag (d25589d) |
| sicher-4 | Niedrig (von Mittel) | teilweise | K2-Feld unter dem Feldnamen im Rohvergleich als K1 eingestuft (wirksam ab P5) | **behoben mit Test** (330d4ea): Rohvergleich kanonisch, gültig ↔ ungültig ist K2 |
| sicher-5 | Mittel | bestätigt | `liste.pfad`/`datei.pfad` (K1) lenken den gespeicherten Zugang an einen fremden Host | **behoben mit Test** (6c3ec40): nur Pfade relativ zu `basis_url`, beim Speichern, in `pruefen` und beim Abruf; die Felder bleiben K1. Die Prüfung der fertigen Adresse hat seit der Gegenprüfung der Behebung eigene Tests (52ecd53, code-n1) |
| verhalten-1 | Niedrig (von Mittel) | teilweise | `Ergebnis.meldepflichtig` meldet bei jeder ersten Version auch unveränderte Felder | **behoben mit Test** (91fb4ef, mit fach-3 und tests-4): geltender Wert vorher/nachher; Text ohne Versprechen einer Benachrichtigung (P5) |
| verhalten-2 | Mittel | bestätigt | `serve` startet nicht, wenn die Datenbank einer Gesellschaft nicht lesbar ist | **behoben mit Test** (aee9177): Zeile „nicht prüfbar“ ohne Ursache, der Start geht weiter |
| verhalten-3 | Mittel | bestätigt | Nach dem Kontenrahmen-Umzug kippt `uebernehmen --aus-datei buchhaltung` SKR04 still auf SKR03; `uebernehmen mandant` scheitert dauerhaft | **behoben mit Test** (7089c34): Umzug auch auf der Seite der Datei, gleicher Wert unter `mandant` entfällt mit Hinweis |
| verhalten-4 | Niedrig | bestätigt | `pruefen` kennt eingerichtete Bankkonten nicht (falscher Fehler, Exit 1) | **behoben mit Test** (b1a6c96): Querprüfung mit Sitzung; Hinweis, wenn ein Bankwechsel den Auftraggeber ungültig macht |
| verhalten-5 | Niedrig | bestätigt | Fehlende oder vertippte `--config`: erste Version still aus `{}` + Änderung | **behoben mit Test** (45c827d): Hinweis, `Ergebnis.unvollstaendig`; `uebernehmen` ohne Datei Exit 1 |
| fach-1 | Mittel | bestätigt | Sperren fail-open, wenn der wirksame Stand schon ungültig ist | **behoben mit Test** (de92a76, b5fd307): Rohwert, sonst „nicht prüfbar“; unlesbarer WJ-Beginn sperrt jedes mögliche WJ |
| fach-2 | Niedrig (von Mittel) | teilweise | Finanzamt-IBAN (Empfänger der Steuerzahlung) ist K1 | **behoben mit Test** (8b26af6): `elster.finanzamt` K2; **Spec-Ergänzung** Anhang A (17.12.2026) |
| fach-3 | Niedrig (von Mittel) | bestätigt | Erste Version meldet Bank- und Freigabeänderungen, die es nicht gab | **behoben mit Test** (91fb4ef, siehe verhalten-1) |
| fach-4 | Niedrig | bestätigt | Sperrgründe je Feld enger als A46 bzw. als in `docs/betrieb.md` beschrieben | **behoben mit Test** (b997563: auch die Freigabe sperrt das Quartal) und **dokumentiert** (Sperren je Feld in `docs/betrieb.md` und Handbuch) |
| fach-5 | Niedrig | teilweise | Steuersatz- und Lieferschwellenfelder in `integrationen` sind K1 | **behoben mit Test** (8b26af6); **Spec-Ergänzung** Anhang A (17.12.2026) |
| fach-6 | Niedrig | teilweise | Zahlungsgrenzen und Freigeberliste ohne `vier_augen` K1, `einzelbuchung` K2 | **bewusst spec-konform** (Anhang A, E6: K3 nur „solange `vier_augen` an ist“); die Freigabe jedes Zahlungslaufs verlangt weiter den Code, eine Lockerung wird gemeldet. **Designanmerkung für P5:** Grenzen und Freigeberliste auch ohne Vier-Augen als K2 erwägen (dann Spec-Änderung) |
| fach-7 | Niedrig | teilweise | Einzelwert für ein Periodenfeld ohne `--ab` wirkt still rückwirkend | **behoben mit Test** (46679de): Hinweis in `setzen`; E3 bleibt; Grenze „extern abgegebene Zeiträume kennt die Sperre nicht“ **dokumentiert** (Grenzen, `docs/betrieb.md`, Handbuch) |
| fach-8 | Niedrig | teilweise | Webhook-Kanal ohne Adresse und Geheimnis wird gespeichert, `pruefen` schweigt | **behoben mit Test** (415e89a): Hinweis beim Speichern, Warnung in `pruefen` |
| tests-1 | Niedrig (von Mittel) | teilweise | Handbuch nennt nach P4b weiter „Wo: Datei“ | **dokumentiert** (99d4749): Handbuch auf dem Stand nach P4b; „für bestehende Installationen ändert sich nichts“ bleibt richtig (keine Datenmigration) |
| tests-2 | Niedrig | bestätigt | Handbuch: weitere durch P4b veraltete Stellen | **dokumentiert** (99d4749) |
| tests-3 | Niedrig | bestätigt | Ungetestet: Journal der ersten Version trägt den ganzen Abschnitt | **Test ergänzt** (d282135, Mutation rot) |
| tests-4 | Niedrig | bestätigt | `Ergebnis.meldepflichtig` ohne Test | **behoben mit Test** (91fb4ef, siehe verhalten-1) |
| tests-5 | Niedrig | bestätigt | Ungetestet: `setzen ABSCHNITT --datei … --ab` wird abgewiesen | **Test ergänzt** (17e0e19, Mutationen rot) |
| tests-6 | Niedrig | bestätigt | Ungetestet: 64-KB-Grenze und CR LF beim Geheimnis über stdin | **Test ergänzt** (4df4dc6; mit echtem Strom, der CliRunner übersetzt CR LF selbst) |
| tests-7 | Niedrig | bestätigt | CLI-Fehlerpfade ohne Test | **Tests ergänzt** (17e0e19, Fehlertabelle mit 17 Fällen; jede Mutation rot) |
| tests-8 | Niedrig | bestätigt | Ungetestet: `antraege` kennzeichnet Abgelaufene und Veraltete vor der Liste | **Test ergänzt** (224ef0e, Mutation rot) |
| tests-9 | Niedrig | bestätigt | Ungetestet: die CLI gibt den angezeigten Hash an `bestaetige_antrag` weiter (N14) | **Test ergänzt** (6030413, Mutation rot) |
| tests-10 | Niedrig | bestätigt | Test hängt vom tmp-Pfad ab | **Test berichtigt** (ad7c821) |
| tests-11 | Niedrig | teilweise | PostgreSQL: Entscheiden von Anträgen und Rundlauf mit entschiedenen Anträgen ungetestet | **Tests ergänzt** (821491d); **offen:** PostgreSQL-Zweig von `upgrade._mit_trigger` |
| tests-12 | Niedrig | bestätigt | Synopsis `geheimnis …` ohne `NAME`, ohne Pflicht-`--grund` bei `entfernen` | **dokumentiert** (65fdfff): Synopsis wie die CLI |

**Vor der Prüfung vorgemerkt:** (1) Die Vollständigkeitsprüfung des Branches fand fünf Lücken,
alle geschlossen (Schritte 7 und 17); die Docker-Handprobe ist am 17.12.2026 bestanden
(Schritt 17). (2) Die Beobachtung aus der Ersatz-Handprobe — die **erste** Version meldete
`mandant.bank` als meldepflichtig, obwohl sich nichts geändert hatte — ist derselbe Fehler wie
verhalten-1/fach-3/tests-4 und **behoben** (91fb4ef).

**Beim Abgleich der Doku gefunden:** Seit 2e609a0 lautete die Antragszeile „bestätigt von eine
zweite Person mit Recht …“ — **behoben mit Test** (acf76d7, „bestätigt durch eine zweite
Person …“).

**Offen nach der Prüfung (benannt, nicht Auftrag):** PostgreSQL-Zweig von
`upgrade._mit_trigger` ohne Test (tests-11); `journal liste|zeige` und andere Befehle drucken
alte Gründe aus dem Journal roh (vor P4b, modulübergreifend); Benutzernamen in den Abfragen von
`auth.cli` nicht maskiert; die Seiten in P5 brauchen dieselbe Maskierung (Bidi); die Grenze von
64 KB für Geheimnisse zählt Zeichen, nicht Bytes.

#### Gegenprüfung der Behebung

Eine unabhängige Gegenprüfung der Behebungen (17.12.2026, Stand 38b7d46) ließ vier Befunde
teilweise offen (sicher-3, fach-4, fach-6, tests-11) und fand drei neue (code-n1,
tests-doku-n1, tests-doku-n2). Jeder Punkt wurde am Code nachgeprüft; Code-Änderungen
testgetrieben (Test zuerst rot), reine Testlücken mit Mutationsnachweis.

| Nr. | Art | Nachprüfung | Umgang |
|-----|-----|-------------|--------|
| code-n1 | neu, Mittel | trifft zu: `/ //host/…`, `/\t//…`, `/\n//…`, `/\x00//…` und auch `/https://host/…` haben für sich weder Schema noch Host; erst `urljoin` macht aus dem Rest nach dem führenden `/` eine Adresse auf `host`. Allein die Prüfung der fertigen Adresse in `json_http.unter_basis` fängt sie — ohne Test, im Docstring und in den Notizen als „Reserve, durch keinen Test erreichbar“ beschrieben | **Test ergänzt** (52ecd53): Speichern (Modell, Dienst) und Abruf (keine Anfrage an den fremden Host); Docstring berichtigt — die Prüfung der Adresse ist die eigentliche Grenze. Mutation „Prüfung der Adresse entfernt“: 14 Tests rot (vorher überlebte sie). Die erste Stufe bleibt bewusst wie sie ist: Schärfer gefasst (Leer- und Steuerzeichen, Rest nach dem `/`), wäre die zweite wieder durch keinen Test erreichbar |
| tests-doku-n1 | neu, Niedrig | trifft zu: Tippfehler in `einstellungen.festgelegt` (ebenso eine ungültige `einstellungen.quelle` oder kaputtes YAML) ließ `einstellungen zeigen`, `pruefen` und `geheimnis liste` mit Traceback enden, `antraege` bei einem offenen Antrag ohne Basisversion ebenso; `serve` verweist bei „nicht prüfbar“ gerade auf `pruefen` | **behoben mit Test** (781ce84): Jeder Befehl der Gruppe endet mit der Meldung (Exit 1); `pruefen` meldet sie als Fehler `datei` (auch `--json`). `verlauf` liest nur die Datenbank und läuft weiter (Test). Handbuch und `docs/betrieb.md` angepasst (c9f6252) |
| tests-doku-n2 | neu, Niedrig | trifft zu: Handbuch Kapitel 2 sagte, `uebernehmen` übernehme Feldnamen des Programms nicht; der Dienst stellt einen Feldnamen unter den Schlüssel der Datei, wenn dieser fehlt (`dienst._ohne_unbekannte`, Hinweis „… als mandant.oss übernommen“) | **dokumentiert** (c9f6252), wie `docs/betrieb.md` |
| sicher-3 | teilweise | Code-Teil hält: Ein Antrag mit `recht='buchen'` scheitert („Recht passt nicht zur Kontrolle“). Ein roh eingefügter, in sich stimmiger Antrag wird weiter bestätigt — bewusst (wer so schreibt, fügt Version und Journal ebenso an). **Neu gefunden:** Er blieb danach unsichtbar, denn accounti schreibt bei der Bestätigung Version und Journal selbst; die Zusage „unvollständige Wege an accounti vorbei sind sichtbar“ galt nur für Versionen | **behoben mit Test** (d25589d): `einstellungen pruefen` meldet einen Antrag ohne Journaleintrag „beantragt“ als Fehler, auch nach der Bestätigung (Probe des Prüfers: jetzt „Antrag 1 ohne Journaleintrag — an accounti vorbei angelegt“). Kein Journal-Bezug als Bedingung der Bestätigung (Entscheidung bleibt); Sicherheit, Abschnitt B, `docs/betrieb.md`, Handbuch ergänzt |
| fach-4 | teilweise | trifft nicht (mehr) zu: Die Freigabe sperrt das Quartal für `mandant.oss` (b997563). Dass ein festgeschriebener Monat `elster.voranmeldungszeitraum` nicht sperrt, ist spec-konform: A46 sperrt Periodenwerte bei „freigegebener oder übermittelter Meldung bzw. Jahresabschluss oder Jahressperre“; die Jahressperre entsteht mit dem Jahresabschluss und ist abgedeckt. Probe `test_vaz_trotz_festgeschriebenem_monat_aenderbar` weiter grün, wie gewollt | **bewusst so**, dokumentiert (`docs/betrieb.md`, Tabelle „gesperrt“) |
| fach-6 | teilweise | trifft als Entscheidung zu: Anhang A legt K3 für Grenzen und Freigeberliste nur „solange `vier_augen` an ist“ fest; Probe `test_zahlungsgrenzen_ohne_vier_augen_k1` grün, wie gewollt | **bewusst spec-konform**, Designanmerkung für P5 bleibt (Tabelle oben) |
| tests-11 | teilweise | trifft zu: Der PostgreSQL-Zweig von `upgrade._mit_trigger` (`# pragma: no cover — nur Postgres`) läuft zwar in `test_db_upgrade.py::test_postgresql_migration_und_db_upgrade` mit, dort entscheiden aber fehlende Spalten; kein PG-Test prüft den Stand, dem **nur** die Trigger fehlen. Die übrigen PG-Tests töten die Mutationen am Trigger und an `entscheide_antrag` | **offen**, benannt: Ein Test braucht PostgreSQL (Container), den dieser Lauf nicht starten durfte. Vorschlag für den nächsten Lauf mit PostgreSQL: `test_db_upgrade_ohne_vermerk_auf_vor_holt_die_trigger_nach` (`tests/test_migration_einstellungsantraege.py`) als PG-Variante |

### Gegnerische Prüfung P4a (PR #41)

Prüfung des Branches `feat/oberflaeche-p4a-einstellungen-lesen` (d8a1223) in fünf Blicken
(sicher, db, steuer, verhalten, tests) mit Gegenprüfung; die Schwere ist die nach der
Gegenprüfung („n. g.“: nicht gegengeprüft, Schwere des Prüfers). Jeder Befund, der Code
betrifft, ist testgetrieben behoben: Test zuerst rot gesehen (bzw. bei reinen Testlücken mit
Mutationen in einer Kopie nachgewiesen, dass er anschlägt), dann grün.

| Nr. | Schwere | Befund | Umgang |
|-----|---------|--------|--------|
| sicher-1 | Hoch | Lader mit Standardpfad scheitern an der strengen Bindung: REST-Banklauf mit FinTS-Konto 500, `-g b aufgaben lauf` bricht ab | **behoben mit Test** (zusammen mit verhalten-1): Einstellungen bis zum Verbraucher durchgereicht, Strukturtest gegen Lader ohne Pfad; Schritt 4 berichtigt |
| sicher-2 | Mittel (von Hoch) | Betriebsfeld `anlagen.rechtsstand` kam über den Feldnamen `rechtsstand_datei` aus der Datenbank | **behoben mit Test:** `BETRIEBSFELD_NAMEN`, Strukturtest für Alias + `populate_by_name`; Grenze für den P4b-Schreibweg |
| sicher-3 | Mittel | Bindung in `angemeldet` hängt jede Seite an die Datenbank der aktiven Gesellschaft (Wechsel, Abmelden, `/konto` 500) | **behoben mit Test:** eigene Quelle ohne `init_db`, Schnappschuss beim ersten Lesen (`sofort=False`); D4 berichtigt, Grenze „später Schnappschuss“ |
| sicher-4 | — (widerlegt) | Geheimfelder im Klartext aus einer Version landen im Modell | **widerlegt:** D8 schützt beim Schreiben (P4b); kein Schreibweg in P4a, kein Gewinn für einen Rohschreiber; als Grenze benannt |
| sicher-5 | Niedrig (n. g.) | `--db` mit ungültigem Port endet im Traceback | **behoben mit Test:** `ValueError` wie eine nicht lesbare Datenbank |
| db-1 | Niedrig (von Hoch) | SQLite: `REPLACE INTO` ersetzt eine Version an beiden Triggern vorbei | **behoben mit Test:** Trigger `einstellungen_kein_ersetzen` (D10); ältere Tabellen als **Nacharbeit** (Grenzen) |
| db-2 | Niedrig (n. g.) | Docstring und Plan: „db upgrade nach init_db zählt als offen“ | **behoben mit Test:** eigener Test, Docstring und Abschnitt Migration berichtigt |
| steuer-1 | Hoch | E-Rechnung entscheidet OSS nach dem Rechnungs- statt nach dem Leistungsdatum | **behoben mit Test:** Tag der Leistung (Korrektur: ursprüngliche Rechnung) für OSS, Satz und BT-72; der Test schrieb den Fehler fest und ist berichtigt; Schritt 6 berichtigt |
| steuer-2 | Mittel | Saldovortrag beim Wechsel EÜR → Bilanz ohne USt-Salden, Kapital zu hoch | **behoben mit Test:** kein Vortrag über den Wechsel (fail-closed), Prüfung `wechsel_gewinnermittlung`; Grenze |
| steuer-3 | Niedrig (von Mittel) | OSS nur ab Quartalsbeginn, Beginn mitten im Quartal nicht abbildbar | **dokumentiert als Grenze** (entschieden in E3/D14): Spec E3, `docs/betrieb.md`, Grenzen; Tagesschlüssel mögliche spätere Arbeit |
| steuer-4 | Niedrig (n. g.) | Jahresschlüssel als Text ohne Bereichsprüfung, doppelte Schlüssel still | **behoben mit Test:** 1900–2999 auch als Text und in `JJJJ-Qn`, doppelte Schlüssel ein Fehler |
| verhalten-1 | Hoch | Registry: `bank lauf`, `bank abrufen`, `fints freigeben`, `aufgaben lauf\|pruefen` brechen für Gesellschaften mit eigener Datei ab | **behoben mit Test** (mit sicher-1): `--config` an `bank abrufen`/`fints freigeben`, `mit_pruefeinstellungen` in `aufgaben` |
| verhalten-2 | Mittel | Schwelle gilt nicht für die Kontierung mit Beleg; Verfahrensdoku und Plan falsch | **behoben mit Test:** eine Schwelle für Belegbuchung und `opos verbuchen`; Grenze gestrichen, Doku berichtigt |
| verhalten-3 | Niedrig (n. g.) | Ungültiger `llm`-Abschnitt stoppt Läufe, Doku sagt „bekommt ihn“, Prüfen-Seite zeigt still 95 % | **behoben mit Test** (Prüfen-Seite zeigt Hinweis) und **dokumentiert** (CHANGELOG, Upgrade-Block) |
| verhalten-4 | Niedrig (n. g.) | `mandant.oss` streng als Schalter (`"false"` aus, `"ja"`/`"nein"` Fehler), fehlt im CHANGELOG | **dokumentiert** (CHANGELOG „Geändert“, Upgrade-Block); Verhalten mit Test festgehalten |
| verhalten-5 | Niedrig (n. g.) | Kaputte Konfiguration: Meldung zeigt die Zeile im Klartext (Passwort) | **behoben mit Test:** nur Zeile, Spalte und Problem |
| tests-1 | Mittel | „OSS ab Quartal“ in der Marktplatzbuchung und die Lieferschwelle ungetestet | **behoben mit Test** (nur Tests; Mutationen rot) |
| tests-2 | Mittel | AK31-Test prüft nur das Modell: Kz 39, Fälligkeit, SVZ mit Periodenwerten ungetestet | **behoben mit Test** (nur Tests; Mutationen rot); AK-Zuordnung ergänzt |
| tests-3 | Niedrig (von Mittel) | Gewinnermittlung je WJ: Abgrenzung, `opos verbuchen`, Prüfungen ungetestet | **behoben mit Test** (nur Tests, auch WJ 07-01; Mutationen rot) |
| tests-4 | Niedrig (n. g.) | `llm.auto_buchen_schwelle` nur für `classify` getestet | **behoben mit Test** (`bank lauf`, REST je Gesellschaft; Mutationen rot) |
| tests-5 | Niedrig (n. g.) | `pruefe_kette`: Zweige „Lücke“ und „Hash“ ungetestet | **behoben mit Test** (nur Tests; Mutationen rot) |

Beim Zusammenführen ergänzt: PostgreSQL-Weg der Web-Quelle (`connect_timeout`, Pool) mit zwei
Tests; Hilfe von `abschluss eroeffnung`, Kommentare der Vorlage (`oss`, `llm`, Gewinnermittlung,
`kontierung_schwelle`) und Spec E3. **Nacharbeit außerhalb von P4a:** REPLACE-Lücke der älteren
Tabellen, Trigger für `einstellungsantraege`, `aufgaben.pruefung.kontierung_schwelle` gegenüber
`llm.auto_buchen_schwelle`, `ValueError` bei ungültigem Port in `api/lesezugriff.verbindung`
und `Dienste._fabrik` (nur `serve --db` ohne Registry).

**Nachprüfung der Behebung** (zwei gegnerische Nachprüfer, Technik und Fachlich, mit den
Proben der ersten Prüfung): alle Befunde behoben bzw. richtig dokumentiert, außer
verhalten-5 (teilweise: PyYAML zitiert Werte auch im Problem, `!…`-Tag und `*…`-Alias).
Dazu vier neue Niedrig-Befunde, alle **behoben mit Test**: (1) Fehlt das Verzeichnis der
SQLite-Datei (Volume nicht eingehängt), las eine Seite still die Datei — jetzt ein Fehler im
Schnappschuss (fail-closed), nur eine fehlende Datei allein ist leer; (2) der Test des
REPLACE-Triggers prüfte den Konflikt nur auf `id` nicht (Mutation blieb grün); (3) die
Wartezeit von höchstens 3 s auf eine gesperrte SQLite-Datei war ungetestet (Mutation auf
30 s blieb grün); (4) `docs/betrieb.md` behauptete den Befund „lieferschwelle“ für beide
Schreibweisen des OSS-Beginns, er entsteht nur bei `2026-Q4: true`. verhalten-5 ist mit
Test geschlossen: zitierte Werte im Problem werden ausgelassen.
