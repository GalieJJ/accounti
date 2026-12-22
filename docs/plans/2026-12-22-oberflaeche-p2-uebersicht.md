# Übersicht, Aufgaben, Fristen, Freigaben unterwegs (Baustein 10c, Paket P2) — Umsetzungsplan

> **Für agentische Umsetzer:** Schritte der Reihe nach, jeder testgetrieben (Test zuerst, rot
> sehen, implementieren, grün sehen), je Schritt **ein Commit**. Checkboxen (`- [ ]`) zum
> Abhaken. Branch `feat/oberflaeche-p2-uebersicht`, **ein PR** mit Squash-Merge gegen `main`.
> Ablageort beim Zusammenführen: `docs/plans/2026-12-22-oberflaeche-p2-uebersicht.md`
> (legt Schritt 0 ab).
>
> **Fassung 2** (22.12.2026), nach der gegnerischen Prüfung (Technik T1–T19, Fach F1–F24;
> `pruefung-technik.md`, `pruefung-fach.md` im selben Ordner). Alle 43 Befunde sind am Code
> nachgeprüft: 36 bestätigt, 7 teilweise, keiner widerlegt. Eingearbeitet sind sie
> - als neue Entscheidungen: D2a (Hauptaktionen), D6a (Fristen-Karte), D6b (Meldeweg über
>   accounti), D11a (Aufgaben-Karte), D11b (Pfad und Fehler der Aufgaben-Routen) und D21a
>   (Startseite ohne lesbare Einstellungen);
> - als Änderungen an D2, D4–D12, D14–D20, D22, D23, D25, D27–D30, an den Schritten 0–3 und
>   5–19, an Befunden (B1, B3, B4, neu B18–B24), LA-Tabelle (LA23–LA31), Schnittstelle, Dateien,
>   Spec-Rückverfolgung und den Abschnitten Leistung, Rechte, Handy, i18n, Sicherheit, Grenzen,
>   Risiken und Übergabe.
>
> Den Umgang je Befund zeigt die Tabelle „Prüfbefunde und Umgang“ am Ende. Die offenen Punkte
> mit Empfehlung stehen unter „Offene Punkte“. **Stand Fassung 2:** P4c ist als #46 auf `main`
> (**bcbad88**). `git diff 8d75f3b bcbad88` ist leer, die Zeilenangaben gelten also
> unverändert. Der Branch `feat/oberflaeche-p2-uebersicht` steht im Worktree `web-oberflaeche`
> schon auf bcbad88.
>
> **Fassung 1** (22.12.2026). Grundlage: Spec 10c (`docs/specs/2026-10-26-oberflaeche-einrichtung.md`,
> im Plan „S:Zeile“), Skizzen (`docs/specs/2026-10-26-oberflaeche-skizzen.md`, „SK:Zeile“), der
> Nachtrag Ansichten (`/opt/accounti/.claude/arbeit/s2/spec-10c-nachtrag-ansichten.md`, „NT:Zeile“;
> noch nicht im Repo), die Pläne P1 (`docs/plans/2026-10-28-oberflaeche-p1-design.md`, „PL1:Zeile“)
> und P4 (`docs/plans/2026-10-26-oberflaeche-p4-einstellungen-kern.md`, „PL4:Zeile“), die
> Leinwand (`/opt/accounti/.claude/arbeit/design-komplett/project/`, „LW Fläche:Zeile“) sowie die
> drei Grundlagen unter `/opt/accounti/.claude/arbeit/s2/p2/` (`grundlage-spec.md` = „GS“,
> `grundlage-code.md` = „GC“, `grundlage-design.md` = „GD“). Gelesen: Worktree
> `web-oberflaeche` **8d75f3b** = `main` **53bd13a** (#45) + P4c (wird gerade gemergt). Alle
> Zeilenangaben zu `src/accounti/…` und `tests/…` beziehen sich auf 8d75f3b.
> **Abzweigen erst, wenn P4c auf `main` ist** (Schritt 0 prüft die Annahmen).
>
> **Arbeitsregeln auf dem Server** (gemeinsamer VPS, 15 GB, Mailserver):
> - Tests nur über `/opt/accounti/.claude/arbeit/begrenzt` (systemd-Scope 2,5 GB, 2 Kerne); die
>   ganze Suite und PostgreSQL nur über `/opt/accounti/.claude/arbeit/schwer` (höchstens zwei
>   schwere Läufe gleichzeitig auf dem Server, Sperre per `flock`).
> - Immer `PYTHONPATH=src`, `-p no:cacheprovider`, `--basetemp` unter
>   `/opt/accounti/.claude/arbeit/p2/tmp/<schritt>` (nie `/tmp`), `ruff … --no-cache`, nach jeder
>   Änderung unter `src/` `mypy src/`.
> - CLI-Tests mit `GITHUB_ACTIONS=true` (Typer färbt sonst die Ausgabe, Tests auf Text schlagen
>   fehl).
> - Docker nur mit `--memory 512m --cpus 1`, Namen mit Präfix `accounti-test-`.
> - Kein Aufruf gegen `sqlite:///accounti.db` im Projektordner; keine echten ELSTER-, Bank- oder
>   Mail-Wege (Attrappen und Testwelten wie in P1/P4).
> - Kein `git stash`, kein Rebase, kein Amend; Zwischenstände als eigene Commits.

**Prüfblock** (in jedem Schritt mit den genannten Testdateien `T…`):

```bash
cd <worktree von feat/oberflaeche-p2-uebersicht>
A=/opt/accounti/.claude/arbeit
$A/begrenzt env PYTHONPATH=src GITHUB_ACTIONS=true python -m pytest -q -p no:cacheprovider \
  --basetemp=$A/p2/tmp/schritt-N T…
ruff check --no-cache src tests scripts && ruff format --check --no-cache src tests scripts
$A/begrenzt env PYTHONPATH=src mypy src/          # nach jeder Änderung unter src/
```

---

**Ziel:** Nach diesem Paket beginnt der Tag in accounti auf einer Übersicht, die nur zeigt, was
jetzt zu tun ist. Karten nach Dringlichkeit: überfällige Fristen und Aufgaben zuerst, Karten ohne
Einträge in einer Zeile „Erledigt“. Jede Zahl ist ein Link auf genau die Liste dahinter. Die
Karten richten sich nach den Rechten der Person: Ein Betrachter sieht Zahlen ohne Knöpfe. Dazu
kommen die Zeile „In anderen Gesellschaften“ und der Schalter „Beträge verbergen“. Neu sind die
Fristenliste `/steuern/fristen` mit Stand je Meldung (offen, vorbereitet, 1 von 2 Freigaben,
freigegeben, übermittelt) und die Aufgabenliste `/aufgaben` mit Filtern, Detail und den Aktionen
„erledigt“, „mir zuweisen“, „kommentieren“. `/freigaben` wird für das Handy umgebaut: je Freigabe
eine Karte mit Zusammenfassung, Werten im Aufklapper, Codefeld und Knopf. Die USt-VA-Karten
kommen aus dem Fristenkalender; freigegeben wird genau der gesehene Inhalt (Werte-Hash, sonst
409). Bei Vier-Augen steht „wartet auf eine zweite Person“ mit Namen. Jede neue Ansicht und Aktion
hat ihren CLI-Weg mit denselben Daten (`accounti uebersicht --json`, `accounti fristen --monate 12
--json`, `accounti aufgaben liste --filter … --json`, `accounti ustva --stichtag … --json`,
`accounti ustva freigeben --gesehen`). Fristen erscheinen nur dann als „überfällig“ und
„wartet auf Freigabe“, wenn die Gesellschaft die Meldeart schon über accounti meldet (D6b).
Keine Migration, keine neue Abhängigkeit.

**Spec:** [`docs/specs/2026-10-26-oberflaeche-einrichtung.md`](../specs/2026-10-26-oberflaeche-einrichtung.md)
· **Anforderungen** A10 (S:601–605), A12–A21 (S:617–664), A120 (S:665–671), A126 (S:672–696) ·
**mitgetragen** A1, A2, A4 (S:538–573: Steuern, Aufgaben, Zähler), A87 (Beträge verbergen,
S:1323–1331), A125 (Anzeige „wartet auf eine zweite Person“, S:991–1043), A43 (Abweichung in
„Einrichtung & Betrieb“, S:884–890), E17/A71/A79 (nur die Haken für P5/P7), E19 (S:495–507),
E6, Nachtrag A127–A131 (NT:359–463; P2 entscheidet „Aufgaben“ als Bereich) und Anhang E (NT:3229,
`ustva dauerfrist` → `/freigaben`) · **Akzeptanz** AK9–AK14 (S:1560–1577), AK62–AK64
(S:1760–1772), AK101 (S:1945–1956), AK43 für die Abläufe dieses Pakets · Querschnitt A102–A119 ·
Skizzen 1, 2, 8, 9/9a (SK:23–138, SK:801–914) ·
**Leinwand:** Main, Handy-Uebersicht, Aufgaben, Handy-Aufgaben, Freigaben, Handy-Freigaben,
Handy-Mehr (Schritt 0 legt die fehlenden ab) ·
**Baut auf:** 10a (Freigaben, Rollen, Einmalcode), 10b-1 (Prüfschlange, htmx), P1 (Gerüst,
Komponenten, Registry, Lesezugriff, Vorlieben), P4/P4c (Abschnittsleser, Periodenwerte E3,
`elster.vier_augen`, `stand_der_freigaben`) ·
**Nicht hier:** Prüfschlange neu und `/belege`-Liste (P3), Karten „Zahlungen“, „Forderungen“,
„Kennzahlen“-Inhalt (10b-2, E19), Einstellungsseiten (P5), Zähler mit Person (P8, A128), Reiter
unter „Steuern“ (P16, A129), ELSTER-Übermittlung im Browser (Nicht-Ziel).

```
 Browser (Jinja2 · htmx 2.0.11 · ohne neues Skript)
   │  GET /  ·  /steuern/fristen  ·  /aufgaben[?filter=…&art=…]  ·  /aufgaben/{nr}
   │  GET /freigaben[?zeitraum=…]  ·  POST /aufgaben/{nr}/(erledigen|zuweisen|kommentieren)
   │  POST /freigaben/ustva (+ werte_hash)  ·  POST /gesellschaft (+ weiter)  ·  POST /konto/vorlieben
   ▼
 api/seiten/start.py ─────┐   api/seiten/steuern.py   api/seiten/aufgaben.py   api/seiten/freigaben.py
   (Übersicht, A17)       │        │                        │                        │
   geruest.gesellschaften_│mit_zaehlern (Lesezugriff)       │                        │
                          ▼        ▼                        ▼                        ▼
               uebersicht.lade_uebersicht   steuer.fristenliste   aufgaben.liste   elster.ustva.lade_vorbereitung
                  │  │  │  │                 │   ▲                ▲   erzeugung.*    elster.freigabe.gib_frei(gesehen)
                  │  │  │  └─ zahlung.freigabe.stand_der_freigabe │                 zahlung.freigabe.freigeben
                  │  │  └──── elster.meldestand (nur Datenbank) ──┘
                  │  └─────── buchung.pruefschlange.anzahl_offen / aelteste_offen
                  └────────── lade_bankkonten · lade_aufgaben · Systemlage (gesperrte Benutzer, Schlüssel)
   ▲ dieselben Fachfunktionen
 CLI: accounti uebersicht [--json] · fristen --monate 12 [--ab] [--json] · aufgaben liste --filter … [--json]
      ustva [--json: + werte_hash] · ustva freigeben [--gesehen HASH]
```

---

## Kontext und Abgrenzung

### Stand der Grundlage

| Annahme | Beleg (8d75f3b) | Schritt 0 prüft |
|---|---|---|
| Gerüst, Registry, Navigation aus P1 | `api/registry.py:29–71` (`Bereich`, `UNTEN` :45, `REIHENFOLGE` :46, `Navigationspunkt`), `api/geruest.py:37–83` (`NavEintrag`, `Geruest` mit `betraege_verbergen` :81), `geruest()` :280–323 | Zeilen und Signaturen |
| Zähler über den Lesezugriff, eine Sitzung je Gesellschaft, ohne Einstellungen | `api/lesezugriff.py:145–179` (`zaehle`), `geruest.py:221–228` (`zaehlfunktionen`), `:341–390` (`gesellschaften_mit_zaehlern`, `GesellschaftsZeile` :326–338) | dito |
| Stand der Einstellungen je Anfrage, im Threadpool sichtbar | `api/einstellungsstand.py:1–16`, `einstellungen/leser.py:682–698` (`_STAND`), `:719–734` (`mit_quelle`), `:845–855` (`binde_gesellschaft`; Fassung 1 nannte :838–848, T19) | dito |
| Periodenwerte E3 und Vier-Augen aus P4/P4c | `elster/konfiguration.py:100–155` (`voranmeldungszeitraum_fuer` :149, `dauerfrist_fuer` :153, `vier_augen` :122), `lade_elster` :218, `elster/freigabe.py:82–117` (`wirksamer_schalter`), `:225–331` (`FreigabeStand`, `unverbrauchte`, `stand_der_freigaben`, `offene_freigabe`) | P4c ist gemergt; `wirksamer_schalter` unverändert |
| Freigaben aus 10a | `api/seiten/freigaben.py:52–366` (Läufe, `_gesehen` :100, `_ustva_freigeben` :235–337), `zahlung/freigabe.py:134–145` (`freigabe_hash`), `:336–410` (`freigeben`) | dito |
| Vorlieben | `api/seiten/konto.py:32–120` (`SCHALTER`, `vorlieben_aus_formular`, POST `/konto/vorlieben`), `models/auth.py:209` (`betraege_verbergen`) | dito |
| Hilfe | `api/hilfe_inhalt.py:36–50` (`Hilfethema`), `HILFE`, `fehlende_hilfe` | dito |
| Vollständigkeitslisten | `tests/test_api_rechte_matrix.py:28–79` (`SEITEN`, `MIT_EINMALCODE`), `:157–203` (`anfrage`); `tests/test_api_vollstaendigkeit.py:48–123` (`GLEICHLAUF`, `HTMX_FORMEN`); `tests/test_api_bestand_design.py:27–60` (`UMGESTELLT`, `CODESEITEN`, `HAUPTAKTION`, `LEERE_LISTEN`) | dito |
| Budgets | CSS 39 743 von 40 960 Bytes (`tests/test_design_token.py:393–397`); Skripte 4 457 + 3 175 von 20 480 (`tests/test_api_statisch.py:247`); Sprite 6 508 von 15 360, **genau 36 Symbole** (`tests/test_symbole.py:103–106`) | messen |
| Alembic | P2 bringt **keine** Migration (A118, S:1515–1517) | `alembic heads` = ein Kopf, unverändert am Ende |

Die Testliste von `main` (nach P4c) wird in Schritt 0 gesichert und in Schritt 19 abgeglichen
(AK49: kein Test verschwindet still).

### Befunde im Quelltext

| Nr | Befund | Beleg | Folge im Plan |
|---|---|---|---|
| B1 | Die Web-Freigabe der USt-VA rechnet **ohne Prüfregeln**: `bereite_vor` ohne `konfiguration=`; die CLI übergibt `konfiguration=self.config`. Zwischen Browser und CLI weichen die Befunde (Warnungen und Hinweise der Prüfregeln) und die mit der Freigabe gespeicherten `hinweise` ab. `freigabe_gesperrt` weicht **nicht** ab: Prüfregel-Fehler werden Warnung (B22, Fassung 1 irrte hier, T3) | `api/seiten/freigaben.py:265–271` gegen `befehle/ustva.py:68–82`; Prüfregeln nur mit `konfiguration` (`elster/ustva.py:330–387`) | D8: gemeinsame Fachfunktion `lade_vorbereitung`; PR nennt die Verhaltensänderung richtig |
| B2 | `gib_frei` hat kein `gesehen`; in `speichere` heißt eine Hinweisliste schon `gesehen` | `elster/freigabe.py:160–177`, `:197` | D9 |
| B3 | Zwei Seiten rechnen mit `date.today()` statt der Uhr der Dienste. Dazu kommen die USt-VA-Vorbereitung (`_zeitraum_befunde` :128, `pruef_befunde` mit Stichtag `date.today()` :267) und die CLI `ustva`, die kein `--stichtag` hat (T10) | `api/seiten/start.py:68`, `api/seiten/freigaben.py:162`, `elster/ustva.py:128`, `:267`, `befehle/ustva.py:68–82`, `:214–230`, `befehle/aufgaben.py:136`; Testuhr `tests/api_hilfe.py:145–157` (20.10.2026 09:00) | D8, D23 |
| B4 | Zähler laufen per `run_in_executor` ohne Kontext und lesen keine Einstellungen; `mit_quelle` bindet einen eigenen Stand für einen Block | `api/lesezugriff.py:131–133`, `einstellungen/leser.py:719–734`; Muster `api/server.py:62–63` (Fassung 1 nannte :52–53, das sind Importzeilen, T19) | D14 |
| B5 | `fristenkalender` liefert ein Jahr, `faellige_fristen` nur künftige und wird nirgends aufgerufen; `accounti fristen` ohne Stand, ohne JSON, `--jahr`-Standard zur Importzeit | `steuer/fristen.py:87–121`, `befehle/fristen.py:14–94` (:16, :81, :84) | D6, Schritt 2–3 |
| B6 | Protokoll und Freigaben kennen nur USt-VA und Dauerfrist; kein Feld für den ZM-Zeitraum | `models/elster.py:13–15`, `db/tabellen_elster.py:26–64`, `elster/konfiguration.py:100–147` | D6 |
| B7 | Freigaben unter Vier-Augen tragen einen Vermerk; damit ist „1 von 2“ aus der Datenbank allein bestimmbar | `elster/freigabe.py:261–269` (`_mit_vermerk`), `:272–292` (`unverbrauchte`), `db/repo_elster.py:26–39` (`lade_freigaben` auch ohne Zeitraum) | D7 |
| B8 | Die Filter der Aufgabenliste stecken im CLI-Befehl; „an mich“ schließt die Rollen ein; kein „überfällig“ (streng vor heute), kein `--json` | `befehle/aufgaben.py:112–179`, `aufgaben/zustaendigkeit.py:62–100` | D11 |
| B9 | Die CLI bindet `aufgaben` an kein Recht; `befehlsrecht_oder_ende` verlangt immer einen Einmalcode | `models/auth.py:84–140` (`FREIGABEWEGE` :90 ohne `aufgaben`; Kommentar :84–89: Bindung heißt Rolle **und** Einmalcode), `auth/cli.py:607` | D12 |
| B10 | `vorlieben_aus_formular` lässt fehlende Felder unverändert — ein Einzelformular für „Beträge verbergen“ geht ohne neue Route (GS 6.18 erledigt) | `api/seiten/konto.py:36–68`, POST :101–120 | D16 |
| B11 | POST `/gesellschaft` leitet immer auf `/`; die Zahlen der Zeile „In anderen Gesellschaften“ hätten kein Ziel (A16) | `api/seiten/gesellschaft.py:30–56` | D15 |
| B12 | Der Zeitpunkt des letzten Prüflaufs wird nirgends gespeichert | `aufgaben/prueflaeufe.py:428–470` (nur `aktualisiert_am` geänderter Aufgaben) | D20 |
| B13 | `buchungssaetze.status` und `.datum` ohne Index; die Prüfen-Karte zählt per `COUNT` (wie der Zähler) | `db/tabellen.py:56`, `:64`; `buchung/pruefschlange.py:307–325` | D4, AK13-Messung |
| B14 | Im CSS sind 1 217 Bytes frei; 1 488 Bytes sind Kommentare | `tests/test_design_token.py:393–397`; gemessen mit `grep -o '/\*…\*/'` | D25, Schritt 1 |
| B15 | Für `clipboard-check` und `circle` liegt lucide-static 1.55.0 lokal (Integrität prüft `scripts/symbole.py --tarball`) | `/opt/accounti/.claude/arbeit/s/gesamttest/p1a/lucide-tarball/lucide-static-1.55.0.tgz`; `scripts/symbole.py:1–40` | Schritt 8 |
| B16 | Testwelten registrieren `/steuern` als Stub und erwarten genau drei Hilfe-Bereiche | `tests/test_api_navigation.py:25–42`, `tests/test_api_hilfe.py:43–55` | umgestellt in Schritt 9 |
| B17 | Die Freigabe eines Zahlungslaufs unter Vier-Augen steht nur im Laufprotokoll; der Lauf bleibt ENTWURF | `zahlung/freigabe.py:328–410` (`_freigaben_fuer` :328, `freigeben` :336, erste Freigabe nur Protokoll) | D10 |
| B18 | Bei der USt-VA zählt der wirksame Schalter: Mit `vier_augen=True` zählen nur Freigaben mit Vermerk. Ohne Schalter braucht die jüngste Freigabe mit Vermerk trotzdem eine zweite Person („zweite Linie“). Eine Freigabe ohne Vermerk von vor dem Einschalten trägt keine Abgabe (T1, F4) | `elster/freigabe.py:99–116` (`wirksamer_schalter`), `:294–314` (`stand_der_freigaben`), `:317–345` (`offene_freigabe`, zweite Linie :334) | D7, D14 |
| B19 | `lade_uebermittlungen` lädt ganze Zeilen samt `datensatz`-XML. `unverbrauchte` und `abgegeben` fragen je Zeitraum ab (T6) | `db/repo_elster.py:60–75`, `models/elster.py:50`, `elster/freigabe.py:272–291`, `elster/ustva.py:444–448` | D7, Leistung |
| B20 | `zaehle` liefert bei Fristablauf `None`, dann ist die ganze Gesellschaft „nicht erreichbar“. Alle Zähler laufen nacheinander in einem `lauf()`. Der Pool-Thread hat keinen Stand, und ohne Stand gilt still die Datei. Der Schnappschuss der Dienste wartet bis `QUELLE_WARTEN = 3` s, so lang wie die ganze `FRIST` (T5) | `api/lesezugriff.py:41`, `:145–179`; `einstellungen/leser.py:19–27`; `api/dienste.py:46`, `:99–113` | D14 |
| B21 | `lade_aufgabe` nimmt `isdigit()`, also auch „２“ (wird 2), sonst ein ID-Präfix. Eine sehr große Zahl läuft beim Binden über (SQLite `OverflowError` bzw. PG `DataError`, dann 500). „Nicht gefunden“ und „mehrdeutig“ sind `AufgabenError` wie die fachlichen Fehler (T8) | `db/repo_aufgaben.py:147–162`, `aufgaben/erzeugung.py:90–97`; Muster `ascii_zahl` in `api/seiten/freigaben.py:119–127` | D11b |
| B22 | Prüfregel-Befunde sperren nie: Aus ihren Fehlern macht `pruef_befunde` Warnungen, aus dem Rest einen Hinweis. Sperrend sind nur Fehler der Voranmeldung selbst, z. B. `zeitraum` und `zeitraum_laufend` (T3) | `elster/ustva.py:245–289`, `:113–139`; `elster/freigabe.py:194–196` | D8, D22 |
| B23 | Periodenwerte tragen fort: Mit `{2026: true}` gilt die Dauerfrist auch 2027. Q1/2027 ist dann am 10.05.2027 fällig, nicht am 12.04.2027 (F6) | `einstellungen/perioden.py:88–98`; Testdaten `tests/test_elster_ustva.py` (`AK31_EINST` mit `{2026: True, 2027: False}`) | Schritt 2, 10 |
| B24 | `dienste.uhr` ist `datetime.now` ohne Zeitzone. Dockerfile und `docker-compose.yml` setzen kein `TZ`, der Container läuft also in UTC. Nur `_heute_in_deutschland` rechnet mit `Europe/Berlin` (F24) | `api/dienste.py:68`; `elster/ustva.py:484–488` | Grenzen |

### Abgrenzung

| Teil | Paket | Aussehen nach P2 |
|---|---|---|
| Karten „Zahlungen“, „Forderungen“, Inhalt der „Kennzahlen“ | 10b-2 (E19, S:503–507) | fehlen, solange `/auswertungen` bzw. `/auswertungen/opos` nicht registriert sind; P2 baut den Rahmen (Kartenquellen, Kennzahlenblock mit „•••“) |
| „davon in Gruppen sofort freigebbar“, Beleg-Teilzahl der Prüfen-Karte | P3 (A11, A24) | fehlen; die Beleg-Teilzahl erscheint ohne Änderung an P2, sobald `/belege` registriert ist (D4) |
| Sicherung, Einrichtungsschritte in „Einrichtung & Betrieb“ | P5 (E17), P7 (A79) | fehlen |
| Ziele „Einstellungen“ der Karten Bank und Einrichtung | P5, P8 (`/bank`, A131) | Befehlshinweis bzw. reine Anzeige |
| Verweise von Aufgaben auf Umsatz, Kontakt, Rechnung | P8 (A131) | Beschreibung ohne Link |
| Zähler mit Person, Steuern-Zähler | P8 (A128) | Aufgaben zählt alle aktiven, Steuern ohne Zähler |
| Reiter unter „Steuern“, „Abgabe vermerken“ für ZM/OSS | P16 (A129) | nur `/steuern/fristen`, ZM/OSS mit Stand „im BZSt-Portal“ |
| Dauerfrist-Antrag im Browser freigeben | eigene Anforderung (Nachtrag) | Anzeige mit Befehl `accounti ustva dauerfrist --jahr J --freigeben` |
| ELSTER-Übermittlung im Browser | Nicht-Ziel | Stand „übermittelt“ nur anzeigen |
| `/freigaben` in Bank/Steuern aufteilen | P16 (A220) | bleibt eigener Bereich |
| „Abgabe außerhalb von accounti vermerken“ (USt-VA, Sondervorauszahlung: Steuerberater, Mein ELSTER) | P16 (F3) | Meldeart ohne Geschichte gilt als „nicht über accounti“ und bleibt neutral (D6b) |
| „Keine Voranmeldung“ (Kleinunternehmer, Jahreszahler) als Wert von `elster.voranmeldungszeitraum` | P5/P16 (F3) | ohne Geschichte neutral (D6b); Grenze |
| Zeitzone des Servers (`TZ`, Uhr der Dienste) | eigene Entscheidung Betrieb (F24) | Grenze und Betriebshinweis (Schritt 18) |

---

## Entscheidungen

Jede Entscheidung mit Begründung. Wo die Spec oder die Grundlagen eine Frage offen lassen, steht
die Empfehlung hier als Entscheidung; die Liste „Offene Fragen“ danach verweist auf sie. Der
Orchestrator übernimmt die Empfehlung, wenn er nichts anderes festlegt.

### Fachkern

**D1 Fachmodul `uebersicht` (A20).** Neues Paket `src/accounti/uebersicht/`:
- `__init__.py`: Datenklassen (siehe „Schnittstelle“), `lade_uebersicht`, `als_dict`.
- `karten.py`: eine Funktion je Karte, Reihenfolge nach A13 in `KARTEN`.
- `einstellungen.py`: `Uebersichtseinstellungen` und `lade_uebersichtseinstellungen(pfad, heute)`
  (Elster, Aufgaben, Zahlung, Fristwerte, Beginn des Wirtschaftsjahres).
- `system.py`: `Systemlage` (gesperrte Benutzer, Schlüssel) aus der Systemdatenbank.

Signatur: `lade_uebersicht(s, rechte, heute, einstellungen, *, person, ziele, system=None,
jetzt=None)`. Das weicht von A20 (S:661–662: `(s, rechte, heute, einstellungen)`) ab:
- `person` braucht „Aufgaben an mich“;
- `ziele` braucht A16;
- `system` liest Daten, die in der Systemdatenbank liegen, nicht in der Datenbank der
  Gesellschaft;
- `jetzt` braucht Bankabruf und Begrüßung.

A17 bleibt außerhalb, weil es mehrere Datenbanken und den Lesezugriff braucht (GS 6.19). Die CLI
liefert dieselben Abschnitte (D30).

**D2 Dringlichkeit (A14).**
- `Stufe(IntEnum)`: `UEBERFAELLIG=0`, `HEUTE=1`, `BALD=2` (≤ 7 Tage), `UEBRIG=3`. Die Stufe
  einer Karte ist das Minimum ihrer Einträge. Sortiert wird nach `(stufe, Index in KARTEN)`, also
  innerhalb einer Stufe nach der Tabelle A13 (Prüfen, Wartet auf Freigabe, Fristen, Zahlungen,
  Forderungen, Aufgaben & Rückfragen, Bank, Prüfhinweise, Einrichtung & Betrieb).
- Eine Warnung (Bank, Einrichtung) setzt `Karte.warnung` (Pille `warn` im Kopf) und ändert die
  Stufe nicht.
- Karten ohne **offene Einträge** kommen in `erledigt`. Was ein offener Eintrag ist, legt jede
  Karte fest: Fristen D6a, Aufgaben D11a, Wartet auf Freigabe D5, Bank D19, Prüfhinweise D20,
  Einrichtung D18, Prüfen D4. In der Zeile stehen nur Karten, die es gibt (Ziel registriert) und
  die die Person sehen darf (A14–A16). Sind alle Karten leer, gilt `alles_erledigt` mit
  `letzter_bankabruf` (F1).
- Karten, deren Quelle nicht lesbar ist (D21a), stehen weder unter „Heute zu tun“ noch unter
  „Erledigt“. In diesem Fall gibt es kein „Alles erledigt“.
- Die Pillen tragen **keine Zahl** („überfällig“, „heute fällig“), denn nach A16 wäre jede Zahl
  ein Link. Das weicht von der Leinwand („1 heute fällig“) ab; es gilt die Spec.

**D2a Hauptaktionen je Karte (A13, A15, A21, AK9, AK63; F7).** Zwei Arten:
- **Navigationslink** (`art="link"`): öffnet die Liste hinter der Karte. Er braucht nur das
  Recht der Zielseite (`LESEN`) und ist kein „Aktionsknopf“ im Sinn von AK9.
- **Knopf** (`art="primaer"`/`"sekundaer"`): steht für eine Aktion und braucht das Recht dieser
  Aktion.

| Karte | Hauptaktion | Art | Ziel | Recht |
|---|---|---|---|---|
| Prüfen | „Prüfen starten“ | primaer | `/pruefen` | `BUCHEN` oder `BUCHUNG_FREIGEBEN` (D4) |
| Wartet auf Freigabe | „Freigaben ansehen“ | primaer | `/freigaben` | `ZAHLUNG_FREIGEBEN` oder `STEUER_FREIGEBEN` |
| Fristen | „Alle Fristen“ | link | `/steuern/fristen` | `LESEN` |
| Aufgaben & Rückfragen | „Alle Aufgaben“ | link | `/aufgaben` | `LESEN` |
| Bank, Prüfhinweise, Einrichtung & Betrieb | keine (Ziele erst ab P5/P8; Prüfhinweise haben mehrere Ziele je Art) | — | — | — |

- AK9 „betrachter: keine Aktionsknöpfe“ heißt: keine Hauptaktion der Art primaer/sekundaer.
  Navigationslinks darf er sehen.
- Unter 40rem gehen **beide** Arten über die volle Breite und sind mindestens 2,75rem (44 px)
  hoch. Heute gilt das nur für `.karte-fuss .knopf` (`accounti.css:192`), `.karte-aktion` hat
  `min-height:1.5rem` (:224) und 44 px nur bei grobem Zeiger (:225). Schritt 8 ergänzt die Regel
  für `.karte-fuss .karte-aktion` (D25).

**D3 Ziele und Kartenquellen (A16, AK10, E19).** `ziele: frozenset[str]` sind die GET-Pfade der
Registry: die neue Funktion `api.registry.registrierte_ziele(navigation, endpunkte)` vereinigt die
Pfade der Navigationspunkte mit den GET-Endpunkten (`api/registry.py:86–112`).
- Eine Karte entsteht nur, wenn der Pfad ihres Ziels (ohne Query) in `ziele` liegt und ihr Recht
  in `rechte`.
- Die Karten „Zahlungen“, „Forderungen“ und der Inhalt von „Kennzahlen“ stehen in `KARTEN`, haben
  in P2 aber keine Ladefunktion (`lade=None`). 10b-2 trägt sie ein, wie E19 es festlegt
  (S:503–507).
- P2 baut den Kennzahlenblock trotzdem: Aufklapper, „Beträge verbergen“ mit „•••“, eine
  Ladefunktion, die eine Liste von `Kennzahl(titel, betrag, ziel)` liefert.
- AK10 prüft beide Seiten: In der Registry ohne `/auswertungen` fehlen die drei Karten. In einer
  Test-Registry mit dem Stub `/auswertungen` (Muster `tests/test_api_navigation.py:25–42`) und
  einer Test-Ladefunktion erscheinen sie, und AK63 sieht dann nur „•••“.

**D4 Prüfen-Karte.**
- Die Zahl ist `pruefschlange.anzahl_offen(s)` (`buchung/pruefschlange.py:307–325`), also
  dieselbe wie der Zähler und die Ansicht „Offen“. Link: `/pruefen`.
- „Älteste seit n Tagen“ kommt aus der neuen Funktion `pruefschlange.aelteste_offen(s) -> date |
  None`: `MIN(datum)` unter denselben Bedingungen, ein Statement (B13).
- Der Knopf „Prüfen starten“ erscheint nur mit `BUCHEN` oder `BUCHUNG_FREIGEBEN` (A13, AK9).
- Die Beleg-Teilzahl (`lade_belege({ZUR_PRUEFUNG})`) mit Link `/belege?status=pruefung`
  erscheint nur, wenn `/belege` in `ziele` liegt. P3 schaltet sie so ohne Änderung an P2 frei
  (GS 6.4).
- Stufe `UEBRIG`. Offen ist die Karte, wenn eine der beiden Zahlen > 0 ist; sonst steht sie in
  „Erledigt“.

**D5 Karte „Wartet auf Freigabe“.** Sichtbar mit `ZAHLUNG_FREIGEBEN` oder `STEUER_FREIGEBEN`;
jede Eintragsart nur mit ihrem Recht. Die Anzahl im Titel ist die Zahl der Einträge. Sie ist
gleich der Zahl der Einträge im Abschnitt „Wartet auf Freigabe“ auf `/freigaben`, also Karten
und Listenzeilen (D22), und gleich dem Zähler (D14). Freigegebene, noch nicht übermittelte
Meldungen zählen nicht mit. Jeder Eintrag ist offen; ohne Einträge steht die Karte in „Erledigt“.
- **Zahlungslauf im ENTWURF:**
  - Zeile 1: „Zahlungslauf {nr}“; Zeile 2: „{n} Zahlungen · Ausführung {datum}“; dazu die Summe.
  - Stand aus D10.
  - Link `/freigaben#lauf-{nr}`.
  - Stufe nach der Ausführung: vor heute überfällig, heute fällig, in ≤ 7 Tagen bald.
- **USt-VA bereit:** Einträge der Fristenliste (D6) mit Art „UStVA“, Meldeweg über accounti
  (D6b) und Stand `VORBEREITET` oder `EINE_VON_ZWEI`. Dazu kommt eine Berichtigung im Stand
  „1 von 2“ (D7, `berichtigung`).
  - Die Zahllast (Kz 83) kommt **nur aus einer vorhandenen Freigabe** (`Freigabe.werte`). Ohne
    Freigabe steht keine Zahllast da, und `bereite_vor` läuft nicht (A19, GS 6.8).
  - Mit Zahllast steht immer „laut Freigabe vom {Datum}“ daneben (F5). Die Übersicht prüft
    nicht, ob die Werte noch stimmen. Dieselbe Zahl mit demselben Zusatz steht auf der
    Zielkarte in `/freigaben` (D22), so gilt AK10 auch nach einer Spätbuchung.
  - Link `/freigaben#ustva-{zeitraum}`; Stufe nach der Frist.
- **Dauerfrist-Antrag fällig:** Eintrag „Sondervorauszahlung“ der Fristenliste mit Meldeweg
  (D6b) und Stand `VORBEREITET` oder `EINE_VON_ZWEI`. Nur Anzeige mit dem Befehl `accounti ustva
  dauerfrist --jahr J --freigeben` (`befehle/ustva.py:619–636`).
  - A126 nennt nur Lauf und USt-VA. Ein neuer POST bräuchte Gleichlauf und `MIT_EINMALCODE`
    (GS 6.12, Anhang E NT:3229).
- „Wartet auf eine zweite Person“ steht mit dem Namen der ersten Person (A125, A126 „Stand“).

**D6 Fristenliste (A120, AK11, AK64).** Neues Modul `src/accounti/steuer/fristenliste.py`;
`steuer/fristen.py` bleibt rein.
- **Werte:**
  - `Fristwerte` je Jahr: Voranmeldungszeitraum, Dauerfrist und OSS-Quartale. Dazu kommen
    ZM-Zeitraum, Bundesland und der **wirksame Vier-Augen-Schalter** `vier_augen =
    wirksamer_schalter(lade_elster(pfad).vier_augen).an` (`elster/freigabe.py:99–116`; T1, F4).
  - Erzeugt von `fristwerte(pfad, jahre)` mit `lade_elster`/`lade_oss`, wie
    `befehle/fristen.py:44–72` es heute für ein Jahr tut. Der Aufruf braucht einen gebundenen
    Stand: im Web die Anfrage, im Zähler `mit_quelle` (D14), in der CLI den Befehl.
- **Geschichte** (D7): je Meldeart einmal `lade_geschichte(session, art)` mit zwei Abfragen
  (T6). Daraus kommen Meldeweg (D6b), Untergrenze und Stand aller Zeiträume, ohne weitere
  Abfrage je Zeitraum.
- **Fenster:**
  - `fristenkalender` (`steuer/fristen.py:87–113`) läuft für jedes berührte Jahr mit den Werten
    **dieses** Jahres. Das Fenster beginnt beim früheren von `heute.year − 1` und dem Jahr der
    Untergrenze (erster Zeitraum mit Geschichte, unten). Es endet bei `(heute + monate).year`.
    `heute.year − 1` bleibt nötig, denn Zeiträume des Vorjahres werden erst im laufenden Jahr
    fällig, z. B. Dezember und 4. Quartal, ZM und OSS. Mit der Untergrenze erscheinen auch ältere
    überfällige Zeiträume (A120 „alle überfälligen“, F14). Fassung 1 begann starr bei
    `heute.year − 1`.
  - Daraus ergibt sich AK64 mit den Testdaten `dauerfristverlaengerung: {2026: true, 2027:
    false}`: Dezember 2026 ist am **10.02.2027** fällig (Mittwoch). Das 1. Quartal 2027 ohne
    Dauerfrist hat das gesetzliche Ende 10.04.2027, einen Samstag, und ist damit am
    **12.04.2027** fällig.
  - Achtung, Periodenwerte tragen fort (B23): Mit nur `{2026: true}` gilt die Dauerfrist auch
    2027, und Q1/2027 ist am **10.05.2027** fällig (Montag, F6). Die Hilfe sagt das.
  - Künftig sind alle Fristen mit `heute ≤ faellig_am < heute + 12 Monate`.
  - `faellige_fristen(…, vorlauf_tage=7)` (`:116–121`) markiert die Stufe `BALD`. Damit trägt
    die Funktion, die A120 nennt.
- **Überfällig:** `faellig_am < heute` und nicht übermittelt, nur bei Meldeweg über accounti
  (D6b).
  - Untergrenze für USt-VA und Sondervorauszahlung: Überfällig kann eine Frist erst ab dem
    ersten Zeitraum sein, zu dem es für diese Meldeart eine Freigabe oder eine echte
    Übermittlung gibt (`Modus.ECHT`, erfolgreich oder nicht). Prüf- und Testfall-Läufe zählen
    nicht, denn wer nur ausprobiert, meldet noch nicht über accounti. Fristen davor stehen
    nicht in der Liste.
- **Stand** (`Meldestand`):
  - `OFFEN`: Der Zeitraum läuft noch. Bei einer Meldeart ohne Meldeweg (D6b) gilt `OFFEN` für
    alle angezeigten Fristen.
  - `VORBEREITET`: Der Zeitraum ist abgelaufen, und es gibt keine zählende Freigabe (GS 6.7,
    F-2 Variante c).
  - `EINE_VON_ZWEI` („1 von 2 Freigaben“, A125), `FREIGEGEBEN`, `UEBERMITTELT`: aus D7 mit dem
    wirksamen Schalter.
  - `IM_PORTAL`: nur ZM und OSS.
  - Nach einer Abgabe zeigt der Zusatz `berichtigung` (D7) eine Berichtigung im Stand „1 von 2“
    bzw. „freigegeben“: „übermittelt · Berichtigung 1 von 2“.
  - Bei der Sondervorauszahlung ist der Zeitraum das Jahr (`elster/dauerfrist.py:63–66`). Sie
    ist `VORBEREITET` ab dem 1. Januar dieses Jahres. Den Dauerfrist-Antrag von Quartalszahlern
    erzeugt `fristenkalender` nicht (`steuer/fristen.py:104–105`); das ist eine Grenze (F17).
- **ZM und OSS** (GS 6.5, 6.6, F-3):
  - Abgegeben werden sie im BZSt-Portal; accounti sieht diese Abgabe nicht.
  - Stand `OFFEN`, solange der Zeitraum läuft, danach `IM_PORTAL` („Abgabe im BZSt-Portal“).
  - „Überfällig“ bis 7 Tage nach `faellig_am`, spiegelbildlich zur Stufe „bald“. Danach fallen
    sie aus der Liste. So bleibt AK63 („überfällige ZM“ steht vor „Prüfen“) erfüllbar, ohne
    ewige Warnung. Das ist eine Spec-Abweichung für den Nachtrag.
  - Die ZM ist nur bei innergemeinschaftlichen Umsätzen abzugeben; eine Nullmeldung gibt es
    nicht. accounti prüft das nicht, denn die Kennziffern zu rechnen wäre teuer (A19). Hilfe und
    Grenzen sagen: „ZM-Zeitraum nur eintragen, wenn EU-Umsätze anfallen“ (F16).
- **ZM-Zeitraum:**
  - Die ZM erscheint nur mit dem neuen optionalen Feld `elster.zm_zeitraum: Literal["monat",
    "quartal"] | None = None`. Das ist ein reines Pydantic-Feld der Stufe K1, keine Migration
    (D29); die Maske baut P5 (A55, S:1054).
  - `accounti fristen --zm` überschreibt das Feld wie bisher.
  - Kein Periodenwert, also derselbe Wert für alle Jahre; das ist eine Grenze.
- **Reihenfolge:** überfällige zuerst, dann `(faellig_am, art)` wie `fristenkalender` (:113).

**D6a Fristen-Karte der Übersicht (A13, A14, AK11, AK63; F1).**
- **Offene Einträge** sind Fristen, die nicht übermittelt sind und bei denen eine der folgenden
  Bedingungen gilt:
  - Stufe `UEBERFAELLIG`, `HEUTE` oder `BALD` (≤ 7 Tage). Für ZM und OSS gilt nur diese
    Bedingung, also bis 7 Tage nach der Fälligkeit.
  - Nur bei Meldeweg über accounti (D6b): Stand `VORBEREITET`, `EINE_VON_ZWEI` oder
    `FREIGEGEBEN`. Dazu zählt auch eine laufende Berichtigung.

  Bei einer Meldeart ohne Meldeweg ist nichts offen.
- **Inhalt der Karte**, wenn es einen offenen Eintrag gibt:
  - zuerst alle offenen Einträge in der Reihenfolge der Liste (überfällige zuerst), aufgefüllt
    bis drei mit den nächsten übrigen Fristen, je mit Stand und Resttagen bzw. dem Wort
    „überfällig“. Aufgefüllte Zeilen haben Stufe `UEBRIG` und ändern die Kartenstufe nicht;
  - steht die nächste nicht übermittelte USt-VA nicht darunter, kommt sie als vierte Zeile dazu
    (AK11). Beispiel am 01.12.2026 (Quartal, Dauerfrist, ZM monatlich, OSS): ZM 11/2026 am
    28.12. (25. und 26.12. Feiertage, 27.12. Sonntag), ZM 12/2026 am 25.01.2027, OSS Q4 am
    31.01.2027, dann USt-VA Q4 am 10.02.2027.
  - Zeilen mit Stand vorbereitet, „1 von 2“ oder freigegeben verlinken auf
    `/freigaben#ustva-…`, alle anderen auf `/steuern/fristen`.
- **Stufe:** das Minimum über die **offenen** Einträge. Eine bloß angezeigte künftige Frist
  hebt die Karte nicht.
- **Ohne offene Einträge** steht „Fristen“ in der Erledigt-Zeile mit dem Zusatz „nächste:
  {Kurzform} am {Datum}“ als Link auf `/steuern/fristen`. „Alles erledigt“ trägt dieselbe Zeile
  „Nächste Steuerfrist: …“. Ein Datum ist nach A16 keine Zahl. So erscheint die nächste
  USt-VA-Frist auch ohne Karte (AK11).
- Hauptaktion „Alle Fristen“ (D2a).

**D6b Meldeweg über accounti (F3, T2).** Je Meldeart (USt-VA, Sondervorauszahlung) gilt der
Meldeweg als aktiv, wenn es eine Freigabe oder eine echte Übermittlung dieser Art gibt
(`Meldegeschichte.aktiv`, D7).
- **Aktiv:** Stand, „überfällig“, Karte „Wartet auf Freigabe“, Zähler und Begrüßung wie in D5,
  D6, D6a, D14 und D17.
- **Nicht aktiv** (Steuerberater, Mein ELSTER, Kleinunternehmer, neu eingerichtet):
  - Die Fristenliste zeigt die künftigen Fristen neutral mit Stand `OFFEN`, ohne „überfällig“
    und ohne Stufe.
  - Keine Karte in „Wartet auf Freigabe“, kein Zähler, keine Erwähnung in der Begrüßung.
  - Über der Tabelle auf `/steuern/fristen` steht eine Meldezeile: „Umsatzsteuer-Voranmeldung
    noch nie über accounti freigegeben — Stand und ‚überfällig‘ erscheinen ab der ersten
    Freigabe (Freigaben › Anderer Zeitraum … oder accounti ustva freigeben).“
- **Begründung:** Ohne Geschichte kann accounti „noch nie abgegeben“ nicht von „woanders
  abgegeben“ unterscheiden. Ein Dauer-„überfällig“ für alle, die extern melden, wäre schlimmer
  als ein stiller erster Monat. Fassung 1 zeigte ohne Geschichte die jüngste abgelaufene Frist
  als überfällig; diese Regel entfällt.
- **Grenze:** Wer erst über accounti meldet und später extern, bleibt aktiv. Seine abgelaufenen
  Zeiträume stehen weiter auf „vorbereitet“, bis P16 „Abgabe außerhalb vermerken“ bringt. Die
  Obergrenze auf `/freigaben` (D22) hält die Seite trotzdem schnell. Die Alternative, ein
  ausdrückliches Feld `elster.meldeweg`, steht unter „Offene Punkte“ (Q24).

**D7 Meldestand nur aus der Datenbank.** Neues Modul `src/accounti/elster/meldestand.py`
(B7, B18, B19):
- **Laden, einmal je Meldeart** (T6): `lade_geschichte(session, art) -> Meldegeschichte` mit
  zwei Abfragen:
  - `lade_freigaben(session, art)` ohne Zeitraum (`db/repo_elster.py:26–39`);
  - neu `lade_uebermittlungen_kurz(session, art)`: nur Zeitraum, Modus, erfolgreich,
    `freigabe_id` und Zeitpunkt, **ohne** `datensatz`-XML und Prüfbericht.

  Das gilt für `/`, `/steuern/fristen`, `/freigaben`, den Freigaben-Zähler und die CLI.
- **Rechnen, rein:** `meldestand(geschichte, zeitraum, *, vier_augen: bool) -> MeldestandInfo`
  mit den Feldern `stand`, `personen`, `zahllast`, `freigabe_am`, `freigabe_hash`,
  `berichtigung`.
  - `vier_augen` ist der **wirksame** Schalter aus `Fristwerte` (D6). Einen Standard gibt es
    nicht; Fassung 1 hatte `None` und verlor dadurch den Schalter (T1, F4).
- **Eine Logik:** `elster.freigabe.unverbrauchte` (:272–291) bekommt eine reine Hilfsfunktion
  `_unverbrauchte(freigaben, echte_uebermittlungen)`. `unverbrauchte` und `meldestand` nutzen sie
  beide, so können Anzeige und Abgabe nicht auseinanderlaufen.
- **Regeln** (gleich `offene_freigabe`, `elster/freigabe.py:317–345`):
  - Eine erfolgreiche echte Übermittlung des Zeitraums ergibt `UEBERMITTELT` (wie `abgegeben`,
    `elster/ustva.py:444–448`).
  - Sonst gilt die jüngste unverbrauchte Freigabe. Gezählt werden die Personen mit ihrem
    `inhalt_hash`:
    - Schalter an: nur Freigaben mit Vermerk (`_mit_vermerk`, :261–269), zwei Personen nötig.
      Eine alte Freigabe ohne Vermerk von vor dem Einschalten zählt nicht. Ist sie die einzige,
      ist der Stand `VORBEREITET`, nicht „freigegeben“ (T1).
    - Schalter aus: eine Person genügt. Trägt die jüngste Freigabe aber den Vermerk, braucht
      sie trotzdem eine zweite Person (zweite Linie, :334).
  - Genug Personen ergibt `FREIGEGEBEN`, eine von zwei `EINE_VON_ZWEI`, keine zählende
    Freigabe `VORBEREITET`.
  - `zahllast` ist Kz 83 aus den `werte` dieser Freigabe, `freigabe_am` ihr Zeitpunkt,
    `freigabe_hash` ihr `inhalt_hash`.
- **Berichtigung** (F15): Ist der Zeitraum übermittelt und gibt es danach unverbrauchte
  Freigaben, also mit Zeitpunkt nach der letzten erfolgreichen echten Übermittlung, steht deren
  Stand (`EINE_VON_ZWEI` oder `FREIGEGEBEN`) in `berichtigung`. Ältere, veraltete Freigaben von
  vor der Abgabe zählen nicht. Eine Berichtigung ohne Freigabe (nur geänderte Buchungen)
  erkennt nur `bereite_vor` (`abgegeben_abweichend`). Das ist eine Grenze, denn die Übersicht
  rechnet nicht (A19).
- **„Freigegeben“ heißt:** Eine vollständige Freigabe liegt vor. Ob die Werte noch stimmen,
  prüft die Übersicht nicht (A19). Das tun `/freigaben` und `ustva uebermitteln`
  (`offene_freigabe`):
  - `/freigaben` zeigt jeden freigegebenen, nicht übermittelten Zeitraum im eigenen Abschnitt.
    Weichen die Werte ab, steht dort „Werte geändert — neu freigeben“ mit Formular (D22; T4,
    F5).
  - Die Hilfe sagt das. Fassung 1 verwies auf `/freigaben`, ohne dort eine Karte zu zeigen.

**D8 Eine Vorbereitung für CLI und Browser (B1, B3, B22).** Neu sind
`elster.ustva.lade_vorbereitung(session, zeitraum, pfad, *, test=False, heute=None,
pruefregeln=True) -> Vorbereitung` und `vorbereitungen(session, zeitraeume, pfad, *, heute,
pruefregeln=True) -> dict[Zeitraum, Vorbereitung]`.
- Beide laden Buchhaltung, Elster, USt-IdNr.-Prüfung und OSS des Quartals. Sie rufen
  `bereite_vor(…, konfiguration=str(pfad) if pruefregeln else None, test=test, heute=heute)`.
- `vorbereitungen` lädt die Grunddaten (`_Daten`, `elster/ustva.py:292–326`: alle Buchungen,
  Kontakte, Posten) **einmal** für alle Zeiträume. Dafür bekommt `bereite_vor` den optionalen
  Parameter `daten`. Fassung 1 lud sie je Karte neu (T2).
- `heute` gilt bis in die Prüfregeln: `pruef_befunde` bekommt `heute` und gibt es als Stichtag
  an den Kontext weiter; heute steht dort `date.today()` (:267, T10).
- **Nutzer:**
  - `Lauf.vorbereiten` (`befehle/ustva.py:68–82`, mit Prüfregeln, `heute` aus `--stichtag`,
    D23);
  - die USt-VA-Karten auf `/freigaben` (D22, mit Prüfregeln, höchstens zwei Zeiträume);
  - `_ustva_freigeben` (`api/seiten/freigaben.py:235–337`): Die beiden Proben vor dem
    Einmalcode laufen mit `pruefregeln=False`, denn sperren kann nur ein Fehler der
    Voranmeldung selbst (B22). Die letzte Vorbereitung, die die Freigabe schreibt, läuft mit
    Prüfregeln. So speichert die Freigabe dieselben `hinweise` wie die CLI. Fassung 1 rechnete
    im POST dreimal mit Prüfregeln (T2).
- **Verhaltensänderung, im PR und im CHANGELOG genannt** (berichtigt nach T3):
  - Im Browser erscheinen jetzt dieselben **Warnungen und Hinweise** der Prüfregeln wie in der
    CLI (Prüfregel-Fehler als Warnung, der Rest als ein Hinweis).
  - Die Freigabe speichert sie in `hinweise`. Sperren tun sie nicht.
  - Sperrend sind weiter nur Fehler der Voranmeldung selbst, z. B. ein Zeitraum, der nicht zum
    Periodenwert passt, oder ein laufender Zeitraum (`elster/ustva.py:113–139`).

**D9 `gesehen` bei der USt-VA (A126, GS 6.9).**
- **Signatur:** `gib_frei(session, v, von, jetzt=None, *, vier_augen, gesehen: str | None =
  None)`.
- **Abgleich:** Weicht `inhalt_hash(ustva_inhalt(v))` von `gesehen` ab, folgt die neue
  `InhaltGeaendertError(FreigabeError)` vor jedem Schreiben.
- **Umbenennung:** Die lokale Hinweisliste in `speichere` (`elster/freigabe.py:197`) heißt künftig
  `hinweise_gesehen`.
- **CLI:**
  - `als_json` (`befehle/ustva.py:195–211`) bekommt den Schlüssel `werte_hash`. Das ist
    abwärtsverträglich, weil der Schlüssel nur hinzukommt.
  - `accounti ustva freigeben --gesehen HASH` ist optional; bei Abweichung Exit 1 ohne
    Einmalcode-Verbrauch, weil die Prüfung in `probe` liegt (`befehle/ustva.py:331–345`).
- **Web:**
  - Der Abgleich liegt in der Probe vor dem Einmalcode. `InhaltGeaendertError` wird zu
    `Seitenfehler(409, …, titel=N_("Inzwischen geändert"))`, wie `_gesehen` beim Lauf
    (`api/seiten/freigaben.py:100–116`). Heute wird jeder `FreigabeError` zu einer
    `HTTPException(409)` ohne Titel (:307–309, T15).
  - **Wettlauf nach dem Code:** Ändert eine Buchung die Werte zwischen der Probe unter der
    Freigabesperre und dem Schreiben, schlägt der Abgleich erst nach `bestaetige_einmalcode`
    fehl. Dann gilt 409 mit **verbrauchtem** Code. Das ist fail-closed und gewollt: Es entsteht
    keine Freigabe. Die Meldung sagt „neu laden und mit neuem Code freigeben“, ein Test hält das
    fest. Die Freigabesperre sperrt nur Freigaben, keine Buchungen.

**D10 Stand eines Zahlungslaufs (B17, GS 6.15).** Neu ist
`zahlung.freigabe.stand_der_freigabe(session, lauf, einstellungen) -> LaufStand` mit `personen`,
`fehlt_zweite` und `ersteller`. Sie liest `_freigaben_fuer(session, lauf, freigabe_hash(lauf))`
(`zahlung/freigabe.py:328–333`).
- Für mehrere Läufe (Übersicht, `/freigaben`) gibt es `stand_der_freigaben_fuer(session, laeufe,
  einstellungen) -> dict[int, LaufStand]`. Sie liest das Laufprotokoll **einmal** für alle Läufe
  über die neue Funktion `lade_protokolle(session, lauf_ids)` in `db/repo_zahlung.py` (T12).
- Die Zahlungen je Lauf lädt `lade_laeufe` weiter einzeln (`db/repo_zahlung.py:98–107`,
  :153–159). Der Freigabe-Hash braucht sie, und es gibt wenige Läufe im Entwurf.
- Mit `vier_augen`, wenn die Person schon freigegeben hat: „wartet auf eine zweite Person
  (freigegeben von {erste})“.
- Hat die Person den Lauf selbst angelegt und ist die Freigabe durch den Ersteller ausgeschlossen
  (`ersteller_ausgeschlossen`, :344, :360): „angelegt von Ihnen – freigeben muss eine andere
  Person“.

### Aufgaben

**D11 „Aufgaben“ wird ein Bereich (F-1, GS 6.11, NT A127).**
- **Bereich:** `Bereich.AUFGABEN = "aufgaben"` steht im Enum nach `FREIGABEN` und vor
  `EINSTELLUNGEN`. Das ist die Reihenfolge von Skizze 8: … Freigaben, Aufgaben, Einstellungen
  (SK:801–841).
- **Platz in der Navigation:**
  - In der Seitenleiste ist Aufgaben ein normaler Eintrag, nicht abgesetzt. Abgesetzt ist nach
    NT A127 nur „Einstellungen“; die Leinwand setzt beide ab (GD N11), es gilt der Nachtrag.
  - Auf `/menue` steht es in der Gruppe „Bereiche“ (A127).
  - Nicht in der unteren Leiste (A4, A130).
- **Symbol:** `clipboard-check` (LW Main:56) kommt neu in den Sprite.
- **Zähler:** alle aktiven Aufgaben, DB-only. Das ist genau die Liste `/aufgaben` ohne Filter,
  und `alle` ist der Standardfilter. Den Zähler je Person bringt A128 (P8).
- **Hilfe:** neues `Hilfethema.AUFGABEN`.
- **Fachfunktion** `aufgaben.liste.liste(aufgaben, filter, person, einstellungen, heute, *,
  art=None)` und `zaehle_filter(…) -> dict[Filter, int]`. Die Filter:
  - `an-mich`: `zustaendig == person`;
  - `an-meine-rolle`: `zustaendig is None` und `rolle in rollen_von(einstellungen, person)` (wie `ist_zustaendig`, `aufgaben/zustaendigkeit.py:76–82`; Vereinigung mit `an-mich` = alte Option `--zustaendig`);
  - `unzugewiesen`: `a.unzugewiesen`;
  - `ueberfaellig`: aktiv und `faellig_am < heute`, gleich wem;
  - `alle`: alle aktiven.

  Sortiert wird wie die CLI (`befehle/aufgaben.py:148`). Die Logik aus `:138–148` zieht um, die
  CLI ruft die Fachfunktion. Erledigte Aufgaben zeigt nur die CLI mit `--alle`; das ist eine
  Grenze.
- **Reihenfolge der Filterpillen** nach A10: an mich, an meine Rolle, unzugewiesen, alle,
  überfällig. Die Leinwand stellt „Überfällig“ vor „Alle“ (LW Aufgaben:66–70); es gilt die Spec.
- **Person im Browser:** `a.benutzer.name`. Die Rollen kommen aus `aufgaben.rollen`, nicht aus
  der Anmeldung (`aufgaben/zustaendigkeit.py:72–74`); die Hilfe sagt das (GS 6.2).
- **Routen:**
  - `GET /aufgaben?filter=…&art=…`;
  - `GET /aufgaben/{nr}`: Detail mit Angaben, Objektlink, Verlauf und Formularen;
  - `POST /aufgaben/{nr}/erledigen` (`text`);
  - `POST /aufgaben/{nr}/zuweisen` („mir zuweisen“): Der Server nimmt `an=a.benutzer.name`, ein
    Formularfeld `an` gibt es nicht. Ein mitgeschicktes `an` bleibt unbeachtet (T18), denn
    `weise_zu` nimmt jeden Text (`aufgaben/erzeugung.py:359–389`);
  - `POST /aufgaben/{nr}/kommentieren` (`text`).
- **Fachfunktionen der POSTs:** `erledige`, `weise_zu`, `kommentiere`
  (`aufgaben/erzeugung.py:278`, `:359`, `:397`).
- **Konflikte und Fehler:** siehe D11b. Den optimistischen Lock des Schreibens behält
  `_schreibe` (:113–118).
- **Objektlinks:**
  - Buchung → `/pruefen/{id}`, Beleg → `/belege/{id}`, Zahlungslauf → `/freigaben#lauf-{nr}`.
  - Andere Objekte nur als Text aus `beschreibe` (`aufgaben/objekte.py:62`); deren Links bringt
    A131 mit P8.
- **Nicht in P2:**
  - Der Haken „als Rückfrage an …“ der Leinwand. Eine Rückfrage zu stellen ist `aufgaben
    rueckfrage`, und A10 verlangt nur „kommentieren“.
  - „Beleg hochladen“ (P3).

**D11a Aufgaben-Karte der Übersicht (A13, A16, AK10, AK63; F2, GS 6.14).**
- **Vier Zahlen**, je eine Zeile mit Link. Jede Zahl ist per Bau die Länge der Liste dahinter:
  `len(liste(aufgaben, Filter.X, person, einstellungen, heute))` aus `zaehle_filter` (D11).

  | Zeile | Filter | Link |
  |---|---|---|
  | „an mich“ | `an-mich` (direkt zugewiesen) | `/aufgaben?filter=an-mich` |
  | „an meine Rolle“ | `an-meine-rolle` (ohne die direkt zugewiesenen; D11) | `/aufgaben?filter=an-meine-rolle` |
  | „unzugewiesen“ | `unzugewiesen` | `/aufgaben?filter=unzugewiesen` |
  | „überfällig“ | `ueberfaellig` (gleich wem) | `/aufgaben?filter=ueberfaellig` |

  Zeilen mit 0 entfallen. Der Titel trägt keine Anzahl. Eine Gesamtzahl wäre die Vereinigung
  der vier Filter und hätte keine Liste mit genau diesen Einträgen (A16).
- **Neue Rückfragen an mich** (GS 6.14): offene Aufgaben der Art `rueckfrage`, an mich oder an
  eine meiner Rollen. Davon die jüngsten drei nach `erstellt_am`, je mit Titel und Link auf
  `/aufgaben/{nr}`. „Neu“ heißt also „offen und jung“; ein Gelesen-Merkmal je Person gibt es
  nicht (`models/aufgaben.py:100–145`), und P2 baut keins.
- **Stufe:** frühestes `faellig_am` über die Aufgaben der vier Filter. Davor heißt
  `UEBERFAELLIG`, heute `HEUTE`, in ≤ 7 Tagen `BALD`, sonst `UEBRIG`.
- **Offen** ist die Karte, wenn eine der vier Zahlen > 0 ist. Sonst steht „Aufgaben“ in der
  Erledigt-Zeile (AK63).
- Prüflauf-Aufgaben zählen hier mit und zusätzlich in „Prüfhinweise“ (D20). Beide Zahlen
  verweisen auf ihre eigene Liste; so verlangt es A13.
- Die Summenzeile der Leinwand („2 an Sie · 1 an die Buchhaltung“) entfällt. An ihre Stelle
  treten die vier verlinkten Zahlen (LA27).
- Hauptaktion „Alle Aufgaben“ (D2a).

**D11b Pfad und Fehler der Aufgaben-Routen (B21; T7, T8).**
- **Reihenfolge der Prüfungen:**
  1. Recht: `erfordert(…)` als Abhängigkeit, also 403 vor jeder Existenzprüfung.
  2. `nr` über `ascii_zahl` (`api/seiten/pruefen.py`, wie `_laufnummer`,
     `api/seiten/freigaben.py:119–127`). Keine ASCII-Ziffern oder außerhalb einer
     Datenbank-Ganzzahl (32 Bit, SI-4) ergibt **404**. Damit sind `/aufgaben/abc`, `/aufgaben/２` und
     `/aufgaben/99999999999999999999` abgedeckt. Ein ID-Präfix nimmt die Route nicht; das bleibt
     der CLI.
  3. Aufgabe vorab laden (`lade_aufgabe(s, int)`). `ValueError` ergibt **404**.
  4. POST: `version` aus dem Formular gegen `aufgabe.version` (`models/aufgaben.py:118`).
     Fehlt sie oder weicht sie ab: **409** „Inzwischen geändert“ (`Seitenfehler` mit Titel),
     ohne Schreiben.
  5. Vorbedingungen ausdrücklich, vor der Fachfunktion:
     - nicht `aktiv`: **409** „schon erledigt/hinfällig“;
     - Erledigen einer Art aus `BEGRUENDUNG_NOETIG` ohne Text: **422** mit Fehlerliste (A108);
     - leerer Kommentar: **422**;
     - Erledigen von `beleg_fehlt` ohne `BUCHEN`/`BUCHUNG_FREIGEBEN`: **403** (D12).
  6. Erst dann die Fachfunktion. Ein übriger `AufgabenError`, etwa der optimistische Lock in
     `_schreibe`, wird zu **409**. *Gesamtprüfung SI-1:* Erledigen und Zuweisen bekommen die
     geprüfte Aufgabe, nicht ihre Nummer; eine Änderung seit der Prüfung ist 409.
- Ein Bildschirmleser bekommt die Fehler als Fragment mit `role="alert"` (A110).

**D12 Rechte der Aufgaben (F-7, GS 6.1, B9).**
- `GET` mit `LESEN`.
- Alle drei Aktionen mit „eines von allen Rechten außer `LESEN`“, also mit jeder Rolle außer
  `betrachter`. In der Matrix steht das als `EinesVon(frozenset(Recht) - {Recht.LESEN})`
  (`tests/test_api_rechte_matrix.py:24–26`); der Code prüft wie `verweigert(a, …)`
  (`api/seiten/pruefen.py:719`).
- Begründung:
  - A15/AK9 verlangen, dass ein Betrachter keine Knöpfe sieht, und AK62 verlangt 403 ohne
    Recht.
  - Aufgaben gehen nach `aufgaben.rollen` an Personen. Diese Rollen hängen nicht an den Rollen
    der Anmeldung, und auch ein Verwalter kann zuständig sein. `BUCHEN`/`BUCHUNG_FREIGEBEN`
    allein (GS-Vorschlag) schlösse ihn aus.
- **Ausnahme Belegprinzip** (T18): Eine Aufgabe einer Art aus `BEGRUENDUNG_NOETIG`
  (`beleg_fehlt`, `aufgaben/erzeugung.py:275`) zu erledigen, erklärt meist einen Umsatz für
  belegfrei (GoBD). Das ist eine Buchungsentscheidung. Erledigen dieser Arten verlangt daher
  `BUCHEN` oder `BUCHUNG_FREIGEBEN`, sonst 403 mit der fehlenden Rolle (D11b). Die Matrix
  behält für die Route `EinesVon(≠ LESEN)`; die Prüfung je Art testet
  `test_beleg_fehlt_erledigen_nur_mit_buchen`. Kommentieren und Zuweisen bleiben bei jeder
  Rolle außer `betrachter`.
- Die CLI bleibt ungebunden. Eine Bindung verlangte einen Einmalcode für jeden Kommentar
  (`auth/cli.py:607`). Die Abweichung von A10 („Rechte wie in der CLI“) steht im PR und im
  Nachtrag.
- Kein Einmalcode für Aufgaben-POSTs (A114).

### Navigation, Zähler, Gerüst

**D13 Bereich „Steuern“ (A1, A120, AK44).**
- `api/seiten/steuern.py` mit `NAVIGATION = [Navigationspunkt(N_("Steuern"), "/steuern/fristen",
  Bereich.STEUERN, "calendar", Recht.LESEN)]`, ohne Zähler (A128).
- `h1` „Fristen“, Brotkrumen aus `brotkrumen()` (`api/geruest.py:243–255`).
- Keine Reiter, solange es nur diese Seite gibt. Mit P16 wird „Fristen“ der erste Reiter (GD 3.8).

**D14 Freigaben-Zähler mit USt-VA (F-8, GS 6.16, O5, B4).**
- Das Problem:
  - Ein Zähler aus Datenbankdaten allein kennt die Periodenwerte nicht. Er könnte vorbereitete
    USt-VA nicht zählen, und dann wiche die Zahl in der Zeile „In anderen Gesellschaften“ (A17,
    damit AK10) von der Liste `/freigaben` ab.
- Die Entscheidung: Der Zähler liest die Einstellungen der Gesellschaft über eine **eigene
  Bindung**, so wie `api/server.py:62–63` es beim Start tut.
  - `Navigationspunkt` bekommt das optionale Feld `zaehler_fuer: Callable[[Zaehlkontext],
    Zaehler] | None = None`.
  - `Zaehlkontext` ist `(konfiguration, quelle, heute)`.
  - `zaehlfunktionen(punkte, rechte, kontext=None)` nimmt `zaehler_fuer(kontext)`, wenn ein
    Kontext da ist, sonst `zaehler`. Zähler mit Kontext stehen **zuletzt** im Ergebnis, denn
    `zaehle` arbeitet die Zähler in dieser Reihenfolge ab.
  - `geruest()` (`api/geruest.py:280–323`) und `gesellschaften_mit_zaehlern` (:341–390) geben
    `Zaehlkontext(g.konfiguration, dienste.zaehlquelle(g.kuerzel), dienste.uhr().date())` mit.
  - **Eigene Quelle mit kurzer Wartezeit** (T5): Neu ist `Dienste.zaehlquelle(kuerzel)`, eine
    zweite, behaltene `DatenbankQuelle(url, wartezeit=ZAEHLER_QUELLE_WARTEN, behalten=True)` je
    Datenbank mit `ZAEHLER_QUELLE_WARTEN = 1`. Die Quelle der Anfragen wartet bis
    `QUELLE_WARTEN = 3` s (`api/dienste.py:46`, :99–113), also die ganze `FRIST` von 3,0 s
    (`api/lesezugriff.py:41`). Der Schnappschuss liest je Aufruf die neueste Version je
    Abschnitt (Zeilen aus dem Prozess-Cache) und die Chiffrate (`einstellungen/leser.py:511–553`).
    Das sind zwei kurze Abfragen; Schritt 16 misst sie.
  - Der Zähler von „Freigaben“ läuft im Thread des Lesezugriffs. Dort liest er unter
    `with mit_quelle(kontext.quelle, kontext.konfiguration)` (`einstellungen/leser.py:719–734`)
    die `Fristwerte` samt wirksamem Vier-Augen-Schalter (D6). Mit `lade_geschichte` (D7) gibt
    er `Läufe im ENTWURF + bereite USt-VA + fällige Dauerfrist` zurück, also genau die Einträge
    im Abschnitt „Wartet auf Freigabe“ auf `/freigaben` (D5, D22).
- **`zaehle` wird fail-closed und liefert Teilergebnisse** (`api/lesezugriff.py:145–179`, T5):
  - `lauf()` läuft unter `neuer_stand(web=True)`. Liest ein Zähler außerhalb von `mit_quelle`
    einen Abschnitt aus der Datenbank, scheitert er mit `EinstellungsquelleFehlt`, und nur seine
    Zahl fehlt. Heute gälte im Pool-Thread ohne Stand still die Datei
    (`einstellungen/leser.py:19–27`).
  - Läuft die Frist ab, gibt `zaehle` die bis dahin fertigen Zähler zurück, kopiert unter einer
    Sperre. Erst wenn keiner fertig ist, ist das Ergebnis `None` („nicht erreichbar“). Ein
    hängender Schnappschuss nimmt dann nur die Freigaben-Zahl weg, nicht die ganze
    Gesellschaft. Der bestehende Test `test_frist_bei_haengender_verbindung`
    (`tests/test_api_lesezugriff.py:90`) bleibt gültig, denn dort hängt der einzige Zähler.
  - Ein abgebrochener Lauf belegt seinen Pool-Thread höchstens bis zum Ende der kurzen
    Wartezeit plus der Anweisungsfrist (`SQLITE_WARTEN`, `PG_ANWEISUNG_MS`). *Gesamtprüfung
    SI-7:* Antwortet die Datenbank einem Zähler nicht, entfallen die übrigen; die Zählquelle
    hat unter PostgreSQL ein eigenes Zeitlimit je Anweisung (2 s).
- `Zaehler = Callable[[Session], int]` bleibt unverändert. Die Änderung der Schnittstelle nach
  A128 (P8) bleibt möglich.
- Rückfall, falls die Prüfung das ablehnt: Der Zähler zählt nur aus der Datenbank (Läufe plus
  Meldungen mit `EINE_VON_ZWEI`), und die A17-Zeile nennt nur „zu prüfen“ und „Zahlungsläufe“.

**D15 „In anderen Gesellschaften“ (A17, AK63, B11).**
- **Quelle:** `gesellschaften_mit_zaehlern`, ohne die aktive Gesellschaft. Die Zahlen der aktiven
  Gesellschaft nimmt das Gerüst aus `ZAHLEN_AKTIV`, sie werden nicht doppelt gezählt.
- **Formular je Gesellschaft:** ein POST-Formular auf `/gesellschaft` mit drei Knöpfen:
  - Name → `weiter=/`;
  - „{n} zu prüfen“ → `weiter=/pruefen`;
  - „{m} Freigaben“ → `weiter=/freigaben`.

  POST `/gesellschaft` nimmt dafür das optionale Feld `weiter` über `sicheres_ziel`
  (`api/seiten/anmeldung.py:45`); Standard bleibt `/`. So führt jede Zahl auf ihre Liste (A16).
- **Anzeige:**
  - Nur Zahlen > 0; sind beide 0: „nichts offen“.
  - Eine Gesellschaft, deren Zähler alle fehlen, steht als „nicht erreichbar“ da, wie auf
    `/gesellschaft`. Fehlt nur eine Zahl (D14, Teilergebnis), entfällt nur ihr Knopf.
  - Ohne weitere Gesellschaft entfällt die Zeile.
- **Fristen** anderer Gesellschaften zeigt die Zeile nicht, denn A17 verlangt nur Prüfungen und
  Freigaben (F-6).

**D16 „Beträge verbergen“ (A18, A87, F-5, O4).**
- **Wirkung:** Auf `/` zeigt jeder **strukturierte** Betrag „•••“: Kennzahlen, Lauf-Summen,
  Zahllast. Das gilt auch in Attributen (`title`, `aria-label`, `value`) und im htmx-Fragment.
  Der Server lässt die Zahl weg, die Datenklasse behält sie.
- **Grenze** (F20): Freitexte wie Aufgabentitel („Beleg fehlt – Amazon, 89,00 €“) oder
  Rückfragen bleiben, wie sie sind. Ein Betrag darin ist sichtbar. Hilfe und Handbuch sagen das
  („ein Schalter, kein Schutz“, A18).
- **Hilfetext:** Er passt so, wie er ist (`api/hilfe_inhalt.py:226–227`, „blendet Beträge auf der
  Übersicht aus“).
- **`/freigaben`:** Dort bleiben die Beträge sichtbar. A18 nennt nur die Übersicht, und die
  Freigabe braucht die Summe.
- **Schalter:** ein Formular POST `/konto/vorlieben` mit nur `betraege_verbergen` und `weiter=/`
  (B10, Ausnahme in `GLEICHLAUF` vorhanden). Knopf „Beträge verbergen“ bzw. „Beträge zeigen“
  (`knopf(art="still", groesse="klein")`).
- **Platz:** eine `.liste-kopf`-Zeile über dem Kennzahlenblock. Ohne Kennzahlen steht er unter
  „Heute zu tun“, und nur, wenn die Seite einen Betrag zeigt.

**D17 Begrüßung (A12, F-9, O3).**
- **h1** (Klasse `begruessung`, GD N1): „Guten Morgen“ vor 11 Uhr, „Guten Tag“ vor 18 Uhr, sonst
  „Guten Abend“. Die Zeit kommt aus `dienste.uhr()`.
  - Mit Namen: „…, {Vorname}“; Vorname ist das erste Wort von `anzeigename`.
  - Ohne Anzeigenamen „Hallo“.
- **Datum:** lang, aus `i18n.datum` in der Seitensprache.
- **Satz** (GD D7), nur aus sichtbaren Karten der Stufen `UEBERFAELLIG` und `HEUTE` (F18;
  Fassung 1 nannte „Stufen 1–2“): „Überfällig: {Karten}. Heute fällig: {Karten}.“, höchstens
  drei Namen. Ohne Dringendes entfällt der Satz. Meldearten ohne Meldeweg (D6b) kommen nicht
  vor.
- **Uhrzeit:** `dienste.uhr()` ist die Ortszeit des Servers. Im Container ohne `TZ` ist das UTC
  (B24), die Begrüßung liegt dann ein bis zwei Stunden daneben. Das ist eine Grenze mit
  Betriebshinweis (Schritt 18).

**D18 „Einrichtung & Betrieb“ (A13, A43; nur mit `VERWALTEN`).** Meldezeilen (GD N5) ohne Zahl,
mit Befehlshinweis (S:635: „bis dahin Befehlshinweis ohne Zahl“). Quellen:
- **Schlüssel:** `dienste.schluessel()` wirft `TresorError` (`bank/tresor.py:48–58`,
  `api/dienste.py:67`), in der CLI `lade_schluessel()`. Die Meldezeile hängt an nichts anderem,
  denn verschlüsselt sind Bankzugänge, Belegkanal-Zugänge (`belege/kanaele/zugaenge.py:30`,
  :54) und Geheimnisse der Einstellungen. Das folgt dem Wortlaut von A13 („`ACCOUNTI_SCHLUESSEL`
  fehlt“, F13); Fassung 1 prüfte nur bei Bankkonten mit Zugang. Hinweis: `accounti bank
  schluessel` (`cli.py:2607`).
- **Gesperrte Benutzer:** Gibt es Benutzer mit Rolle in der aktiven Gesellschaft, deren
  `gesperrt_bis` oder `cli_gesperrt_bis` nach `jetzt` liegt (`models/auth.py:195–198`)?
  - Neu ist `db.repo_auth.gibt_gesperrte(session, gesellschaft, jetzt) -> bool`, **eine**
    Abfrage (Join Rollenzuordnung, `EXISTS`). Fassung 1 rief `benutzer_mit_rolle`
    (`db/repo_auth.py:297–308`) je Rolle einmal auf.
  - `Systemlage.gesperrte` ist ein `bool`, kein Name: Die Karte zeigt weder Namen noch Zahl
    (T17).
  - Hinweis: `accounti benutzer liste`, dann `accounti benutzer entsperren NAME`
    (`befehle/benutzer.py:391`).
- **Bankzugang abgelehnt oder abgelaufen:** `KontoZustand.ZUGANG_ABGELEHNT` → Hinweis
  `accounti bank verbinde` (`cli.py:2619`) bzw. `accounti fints zugang`
  (`befehle/fints.py:263`). Eine abgelaufene PSD2-Zustimmung zeigt sich als
  `FREIGABE_NOETIG` (`models/__init__.py:435–439`, `bank/lauf.py:158–163`) → Hinweis `accounti
  bank abrufen` (interaktiv mit TAN; F13). Die Bank-Karte (D19) zeigt dieselben Konten mit
  Warnung für alle mit `LESEN`.
- **Abweichung Datei ↔ Datenbank (P4):** `einstellungen.pruefung.abweichungen(pfad)`
  (`einstellungen/pruefung.py:993–1000`). Hinweis: `accounti einstellungen pruefen`.
  - Die Abweichung wird je Aufruf und nur mit `VERWALTEN` gerechnet, im gebundenen Stand der
    Anfrage, also ohne eigene Verbindung.
  - Ein Startergebnis gibt es nicht zu übernehmen: `einstellungsstand` (`api/server.py:39–90`)
    druckt nur, und eine Version kann sich nach dem Start ändern. Darum entfällt der Vorschlag
    aus T17, den Wert aus `app.state` zu lesen.
  - Schritt 16 misst den Aufwand als Person mit allen Rollen. Liegt er über 30 ms, merkt sich
    das Fachmodul das Ergebnis je Gesellschaft für 60 s.

**D19 Karte „Bank“ (A13, AK12).**
- **Wann sie erscheint:** wenn mindestens ein Konto eine Warnung hat:
  - `letzter_abruf` ist älter als 3 Tage;
  - der Zustand ist `FEHLER` oder `ZUGANG_ABGELEHNT`;
  - der Zustand ist `FREIGABE_NOETIG` (`models/__init__.py:435–459`).
- **Ohne `letzter_abruf`** (F22): Diesen Wert setzt nur der Banklauf, auch wenn der Abruf
  scheitert (`bank/lauf.py:169–172`). Fehlt er, lief der Abruf für dieses Konto nie; es wird nur
  über Importe gefüllt oder ist neu. Es steht als „noch nie abgerufen“ **ohne** Warnung in der
  Liste. A13 nennt nur „älter als 3 Tage“, „Fehler“ und „ausstehende Freigabe“.
- **Inhalt:** alle Konten mit Bezeichnung, letztem Abruf, Abrufstand, Zustand und Meldung, ohne
  IBAN.
- **Darstellung:** Pille `warn` „Achtung“. Kein Link: Das Ziel kommt mit P5/P8 (A131). Stufe
  `UEBRIG`.
- **Ohne Warnung** steht „Bank“ in der Zeile „Erledigt“; ohne Konten gibt es keine Karte.
- `letzter_bankabruf` (für „Alles erledigt“) ist das Maximum über alle Konten.

**D20 „Prüfhinweise“ (A13, F-10, B12).**
- **Inhalt:** aktive Aufgaben der Arten aus `PRUEFLAEUFE` (`aufgaben/prueflaeufe.py:82–89`,
  vorher `lade_anbindungen()`), gezählt je Art.
- **Link:** `/aufgaben?filter=alle&art={art}`; so ist die Zahl gleich der Liste.
- **Bezeichnung:** aus `ART_TEXT` (msgids) in `api/seiten/aufgaben.py`, sonst
  `Prueflauf.beschreibung`.
- **Kein Zeitpunkt des letzten Prüflaufs:** Es gibt keine Quelle, und P2 hat keine Migration.
  `aktualisiert_am` der Aufgaben zeigt nur die letzte **Änderung** und täuschte. Grenze, Übergabe
  an P5 (Betrieb).
- **„Jahresabschluss vorbereiten“** **ab** dem ersten Tag des letzten Monats eines
  Wirtschaftsjahres (S:635 „Ab dem letzten Monat“, F12; Fassung 1 sagte „im letzten Monat“).
  - Der Hinweis gilt, bis das Jahr gesperrt ist (`lade_gesperrte_jahre`,
    `db/repo_abschluss.py:86`), längstens sechs Monate nach dem Ende des Wirtschaftsjahres. Das
    ist die Aufstellungsfrist kleiner Kapitalgesellschaften (§ 264 Abs. 1 Satz 4 HGB) und
    verhindert einen Dauerhinweis, wenn der Abschluss außerhalb von accounti entsteht.
  - Geprüft werden das laufende und das vorige Wirtschaftsjahr (`wirtschaftsjahr_zum`,
    `abschluss/konfiguration.py:113–128`, mit `lade_datev(pfad).wirtschaftsjahr_beginn` :223).
  - Als Text mit Link auf `/hilfe/uebersicht#jahresabschluss`. Der Hinweis macht die Karte
    offen (Stufe `UEBRIG`).
- **Offen** ist die Karte mit einer Zahl > 0 oder mit dem Jahresabschluss-Hinweis.

**D21 Die vier Zahlen und die Posten-Tabelle von 10a entfallen (F-4, O1).**
- `kennzahlen()` (`api/seiten/start.py:31–59`) und der Inhalt von `start.html` werden ersetzt.
  Offene Posten kommen mit 10b-2 als „Forderungen“/„Zahlungen“ zurück (A16).
- Bestandstests werden **umgestellt, nicht gelöscht** (Grundsatz A121):
  - `tests/test_api_app.py:113–144` (`test_uebersicht_im_design`);
  - `tests/test_api_gesellschaften.py:36–72` (Akzeptanz 5: Merkmal statt „111,00“ auf `/` ist
    die Lauf-Summe auf der Karte „Wartet auf Freigabe“ bzw. die Prüfen-Zahl, je nach Rolle der
    Testperson);
  - `tests/test_api_bestand_design.py:55–60` (`LEERE_LISTEN["/"]`: „Alles erledigt“).
- Verwaiste msgids fallen aus `i18n/en.yaml` (`tests/test_i18n_katalog.py:83`). „Offene Posten“
  bleibt in Gebrauch (`api/seiten/pruefen.py:86`, `muster.html:93`).

**D21a Startseite ohne lesbare Einstellungen (A13, A21, AK63; T9).**
- Ausgangslage: Fristen, Freigaben, Aufgaben, Jahresabschluss und Lauf-Stand lesen
  Einstellungen. Ist der Stand nicht lesbar (`EinstellungenNichtLesbar`,
  `EinstellungsquelleFehlt`), würde `GET /` heute mit 500 enden. Die Middleware setzt den Stand
  fail-closed (`api/einstellungsstand.py`), und bisher las `/` keine Einstellungen
  (`api/seiten/start.py:62–69`).
- **Entscheidung:** `lade_uebersicht` fängt diese beiden Fehler **je Karte**:
  - Die betroffenen Karten („Wartet auf Freigabe“, „Fristen“, „Aufgaben & Rückfragen“ und der
    Jahresabschluss-Hinweis in „Prüfhinweise“) entfallen.
  - Oben steht eine Meldezeile `hinweis("fehler")`: „Einstellungen nicht lesbar — `accounti
    einstellungen pruefen`“. Die Ursache steht nur im Server-Log, nicht im HTML (A43).
  - Die übrigen Karten (Prüfen, Bank, Einrichtung) bleiben sichtbar.
  - Es gibt weder „Alles erledigt“ noch eine Erledigt-Zeile mit den ausgefallenen Karten.
- Alle anderen Seiten bleiben fail-closed (500), auch `/freigaben`, `/steuern/fristen` und
  `/aufgaben`. Die Startseite ist Einstieg und darf nicht dunkel werden. Freigeben mit unklarer
  Konfiguration ist dagegen gefährlich.
- `accounti uebersicht` meldet denselben Zustand in `lage.einstellungen_lesbar=false`, mit
  Exit 0.

### Seiten und Formen

**D22 `/freigaben` für unterwegs (A126, AK101).**
- **Aufbau:**
  - Seitenkopf mit h1 „Freigaben“.
  - Abschnitt „Zahlungsläufe“, Abschnitt „Umsatzsteuer-Voranmeldung“, Abschnitt „Hinweise“
    (Dauerfrist).
  - Abschnitt „Freigegeben, noch nicht übermittelt“ (T4, F5), unterhalb, nicht gezählt.
- **Laden:**
  - Je GET wird die Einstellung **einmal** gelesen (`fristwerte`, wirksamer Schalter),
    ebenso einmal die Geschichte je Meldeart (D7) und einmal die Protokolle der Läufe (D10).
  - Für USt-VA-Karten mit Werten gibt es höchstens **zwei** Vorbereitungen mit Prüfregeln, über
    `vorbereitungen` mit einmal geladenen Grunddaten (D8, T2). Vorrang hat der Zeitraum aus
    `?zeitraum=`, danach die übrigen nach Frist.
- **Lauf-Karte** (`id="lauf-{nr}"`):
  - Kopf mit Nummer und Summe.
  - `angaben`: Ausführung, Zahlungen, Angelegt von, Stand (D10).
  - Aufklapper „Zahlungen ansehen“ (`aufklapper(art="karte")`) mit der Tabelle in der Karte;
    unter 64rem als Kartenstapel, ohne waagrechtes Scrollen.
  - Danach der Satz zur Prüfsumme (`p.neben`, GD D8), Codefeld und Knopf „Zahlungslauf
    freigeben“.
  - So liegen bei 390 × 844 Zusammenfassung, Codefeld und Knopf im ersten Bildschirm (AK101);
    die Zahlungsliste ist zugeklappt.
- **USt-VA-Einträge:** je Zeitraum mit Meldeweg (D6b) und Stand `VORBEREITET` oder
  `EINE_VON_ZWEI` aus der Fristenliste (D6), dazu Berichtigungen „1 von 2“ (D7).
  - Die ersten zwei (Vorrang siehe „Laden“) werden **Karten mit Werten** (`id="ustva-{zeitraum}"`):
    - Werte aus `vorbereitungen` (D8): Kopf mit Zeitraum und Zahllast (Kz 83), beschriftet
      „Zahllast (Kz 83)“ bzw. bei negativem Wert „Überschuss (Kz 83)“ (GA-5).
    - `angaben`: Frist mit Resttagen bzw. „überfällig“, Stand.
    - Bei `EINE_VON_ZWEI` mit anderem Hash als die erste Freigabe steht zusätzlich „laut
      Freigabe vom {Datum} von {erste}: Zahllast {Betrag}“. So sind die Zahl der Übersicht
      (D5) und die Zahl hier vergleichbar (AK10, F5).
    - Befunde als Meldezeilen. Nur Fehler der Voranmeldung selbst sperren, dann ohne Formular;
      Warnungen und Hinweise der Prüfregeln stehen da, sperren aber nicht (B22).
    - Aufklapper „Kennziffern ansehen“ mit Tabelle.
    - Verborgene Felder `zeitraum` und `werte_hash`, dazu Codefeld und Knopf „Voranmeldung
      freigeben“.
  - Weitere bereite Zeiträume werden **Listenzeilen ohne Werte** (`id="ustva-{zeitraum}"`): Zeitraum,
    Frist, Stand und Link „Ansehen und freigeben“ auf `/freigaben?zeitraum=…#ustva-…`.
    „Ohne Werte“ meint die gerechneten: Bei „1 von 2“ nennt die Zeile die Zahllast laut
    Freigabe wie die Übersicht (D5, GA-6).
    Sie zählen als Einträge (D5, D14). Das ersetzt „keine feste Obergrenze“ aus Fassung 1
    (T2): Ein Rückstand macht die Seite nicht langsam.
- **Abschnitt „Freigegeben, noch nicht übermittelt“** (T4, F5):
  - Je Zeitraum mit Stand `FREIGEGEBEN` (auch als Berichtigung) eine Zeile mit Zeitraum,
    Zahllast „laut Freigabe vom {Datum}“, Freigebenden und dem Befehl `accounti ustva
    uebermitteln --zeitraum …`.
  - Für diese Zeiträume läuft eine Vorbereitung **ohne** Prüfregeln. Sie zählt zur Obergrenze
    von zwei, mit Vorrang nach den bereiten Karten.
  - Weicht der Werte-Hash von der Freigabe ab (`offene_freigabe` meldet `veraltet`): Meldezeile
    `warn` „Werte geändert — neu freigeben“ mit Formular wie bei einer bereiten Karte. Außerhalb
    der Obergrenze nur mit Link `?zeitraum=`.
  - Sperrt bei gleichen Werten ein Befund, der nach der Freigabe entstand, steht er da und
    „Abgabe gesperrt“ statt des Befehls (FA-3).
  - Diese Zeilen zählen nicht für die Übersicht und den Zähler. Ein Zähler kann geänderte Werte
    nach vollständiger Freigabe nicht sehen, ohne zu rechnen (A19). Das ist eine Grenze; die
    Hilfe nennt sie.
- **„Anderer Zeitraum …“:**
  - Aufklapper mit GET-Formular und Auswahl `zeitraum`: alle Voranmeldungszeiträume der letzten
    24 Monate nach Periodenwert.
  - `GET /freigaben?zeitraum=…` zeigt diesen Zeitraum als erste Karte mit Werten, auch wenn er
    noch läuft. Dann steht der sperrende Befund `zeitraum_laufend` da, ohne Formular. Ist er
    schon übermittelt, sagt die Karte vor dem Formular, dass die Freigabe eine berichtigte
    Voranmeldung (Kz 10) erzeugt (GA-4).
  - Ungültig ergibt 422 mit Fehlerliste. Das Tippen entfällt (A126 „wählen statt tippen“).
- **Stand bei Vier-Augen:** „wartet auf eine zweite Person (freigegeben von {erste})“. Hat die
  Person selbst schon freigegeben, steht kein Formular da.
- **Ohne Freigaberecht:**
  - Karten nur lesbar, mit `hinweis("info")` und `RECHT_TEXT` (`models/auth.py:46–56`).
  - `betrachter` sieht keinen Knopf (A126 „Rechte“).
- **Darstellung:** Karten in **allen** Breiten. Die Spec sagt „ab 40rem als Tabelle“ (S:676).
  Jede Freigabe hat aber ein eigenes Formular mit Codefeld, das in keine Tabellenzeile passt; die
  Leinwand zeigt Karten. Dafür ist eine Fortschreibung von A126 im Nachtrag nötig (GD D9, O2).
- **POST `/freigaben/ustva`:**
  - Felder `zeitraum` (verborgen), `werte_hash` (Pflicht), `einmalcode`, `csrf`.
  - Ablauf: Probe ohne Prüfregeln (Vorbereitung, Hash-Abgleich → 409 „Inzwischen geändert“,
    `offene_freigabe` → 409). Dann die Probe unter der Freigabesperre, ebenfalls ohne
    Prüfregeln, danach der Code. Zuletzt `gib_frei(…, gesehen=werte_hash)` auf einer
    Vorbereitung **mit** Prüfregeln (D8, D9).
- **Knopftexte** „Zahlungslauf freigeben“ und „Voranmeldung freigeben“ (GD D8); `HAUPTAKTION`
  wird angepasst.

**D23 Eine Uhr (B3, B24).**
- **Seiten:** Alle P2-Seiten rechnen mit `dienste.uhr()`; dafür ändern sich
  `api/seiten/start.py:68` und `api/seiten/freigaben.py:162`. `heute` geht durch bis
  `bereite_vor` und `pruef_befunde` (D8).
- **CLI, nur lesend:** `--stichtag` bzw. `--ab` für Tests und Rückblick; Standard ist
  `date.today()`.
  - `accounti fristen` bekommt `--ab`, `accounti uebersicht` und `accounti aufgaben liste`
    (`befehle/aufgaben.py:136`) bekommen `--stichtag`.
  - `accounti ustva` (Callback, `befehle/ustva.py:214–230`) bekommt `--stichtag`. Es reicht
    `heute` an `Lauf.vorbereiten` und `lade_vorbereitung` weiter. So lässt sich der
    Gleichlauf-Test (Schritt 5) gegen die Testuhr des Webs fahren (T10).
- **Nicht für schreibende Befehle:** `ustva freigeben` und `ustva uebermitteln` bekommen kein
  `--stichtag`. Sonst ließe sich `zeitraum_laufend` (`elster/ustva.py:128`) umgehen, also ein
  laufender Monat freigeben. Der Gleichlauf-Test für die Freigabe ruft deshalb die Fachfunktion
  mit `heute=` auf, nicht die CLI.
- **Werte-Hash:** Der Werte-Hash (`inhalt_hash(ustva_inhalt(v))`) hängt nur an Art, Zeitraum
  und Kennziffern, nicht am Datum (`elster/freigabe.py:143–157`). Damit ist er unter beiden
  Uhren gleich.
- **Zeitzone:** `dienste.uhr()` ist die Ortszeit des Prozesses (B24). Die neuen reinen
  Funktionen nehmen `heute`/`jetzt` als Parameter. Eine Umstellung auf
  `ZoneInfo("Europe/Berlin")` wie in `_heute_in_deutschland` (`elster/ustva.py:484–488`) ist
  damit später an einer Stelle möglich. In P2 ändert sie sich nicht (F24, Q27).

**D24 htmx-Formen (A115).**
- `GET /`, `/freigaben`, `/steuern/fristen`, `/aufgaben`, `/aufgaben/{nr}` rendern über
  `seite(…, teil="inhalt")`. `HTMX_FORMEN` stellt `/` und `/freigaben` von
  `("ganze_seite", BESTAND)` auf `("fragment", "neue Seite: Block inhalt")` um
  (`tests/test_api_vollstaendigkeit.py:88–89`).
- Die Aufgaben-POSTs antworten mit htmx als Fragment des Details, ohne htmx mit 303 auf
  `/aufgaben/{nr}`.
- POST `/gesellschaft` bleibt `weiterleitung` mit dem Grund „303 auf weiter (Standard /)“.

**D25 CSS (B14, R-P1-3, GS 6.17).**
- **Schritt 1 legt zuerst zusammen**, ohne sichtbare Änderung:
  - Kommentare kürzen, die kein Test liest;
  - gleiche Deklarationsblöcke zusammenführen.

  Ziel: mindestens 1,6 KB frei.
- **Danach die neuen Bausteine** aus GD 4.2, geschätzt etwa 760 B: N1 Begrüßung, N3/N4
  Kennzahl/Anzahl als Link, N5 Meldezeile, N7 Filterpillen, N8 Status „neutral“, N9
  Verlaufsliste.
- **Dazu die Handyregel der Kartenaktion** (D2a, F7), etwa 70 B: unter 40rem
  `.karte-fuss .karte-aktion{display:flex;align-items:center;width:100%;min-height:2.75rem}`,
  eingefügt in den bestehenden Block `accounti.css:190–192`.
- **Messen:** nach jedem Schritt mit `wc -c`. Der Budgettest
  (`tests/test_design_token.py:393–397`) bleibt grün.
- **Kein neues Skript.**

**D26 Leistungsmessung AK13 (F-11).**
- Datei: `tests/test_uebersicht_last.py`.
- Marker `last`: in `pyproject.toml` unter `[tool.pytest.ini_options] markers` registriert
  (`pyproject.toml:96–98`). `tests/conftest.py` überspringt ihn ohne `ACCOUNTI_TEST_LAST=1`.
  CI ruft `pytest` ohne `-m` auf (`.github/workflows/ci.yaml:59`, `:99`), daher reicht der Marker
  allein nicht.
- Läuft einmal in Schritt 16 über `schwer`.
- Die Zahlen stehen im PR.

**D27 Leinwand ablegen (O11).**
- Neu: `Aufgaben.dc.html`, `Freigaben.dc.html`, `Handy-Aufgaben.dc.html` aus
  `/opt/accounti/.claude/arbeit/design-komplett/project/`.
- Ersetzt durch die Fassung „komplett“: `Main`, `Handy-Uebersicht`, `Handy-Mehr`. Grund: die
  Seitenleiste mit „Aufgaben“ und die ZM „heute fällig, 26.10.“ (GD 1; GD D15).
- `canvas.json` (`order`, `boards`) und `README.md` (Tabelle „wer baut was“) ergänzen.
  - Gepflegt werden **nur** die drei neuen und die drei ersetzten Einträge. Die Fassung
    „komplett“ hat 54 Flächen; die übrigen kommen mit ihren Paketen (F10).
  - Der Test verlangt, dass die Menge der abgelegten `*.dc.html` gleich `order` ist und jeder
    Name im README steht (`tests/test_spec_rueckverfolgung.py:122–139`).
- **Was aus der Fassung „komplett“ nicht gilt**, im README vermerkt (F10; LA28–LA30):
  - In der Seitenleiste von `Main` fehlt „Freigaben“. Es gilt die Spec (A1/A2, NT A127):
    „Freigaben“ bleibt eigener Punkt.
  - Die Flächen verlinken auf Flächen, die nicht abgelegt sind (Steuern-UStVA,
    Auswertungen-BWA, Handy-Auswertungen, Zahlungslauf). Diese Links sind tot, bis die Pakete
    sie ablegen.
  - Für `/steuern/fristen` gibt es keine Fläche. Den Bildvergleich gibt es dort nicht; es
    gelten die Bausteine aus GD 4.2.
- Test: `tests/test_spec_rueckverfolgung.py::test_leinwand_abgelegt` (:122–139).

**D28 Texte.**
- Alle Texte als msgid mit Eintrag in `i18n/en.yaml` (A112).
- Anhang B (S:2408–2432): „Umsatzsteuer-Voranmeldung“ bei der ersten Nennung je Seite, danach
  „USt-VA“; „Code aus Ihrer Authenticator-App“.
- Neuer Jinja-Filter `zeitraum` („September 2026“, „3. Quartal 2026“, „2026“), über `i18n.monat`
  (`api/vorlagen.py:152–157`), GD O9.
- **Fristarten** (F19): `Frist.bezeichnung` (`steuer/fristen.py:42–50`) liefert deutsche
  Literale und bleibt für die CLI, wie sie ist.
  - Für die Oberfläche bekommt `api/seiten/fristen.py` die Zuordnung `FRISTART_TEXT: dict[art,
    (N_(lang), N_(kurz))]` für alle Arten aus `fristenkalender`: USt-VA, Sondervorauszahlung,
    ZM, OSS. Sie steht samt Kurzform (GD O10) in `i18n/en.yaml`.
  - Dazu kommt `N_("Samstag")`/`N_("Sonntag")` für den Grund der Verschiebung aus
    `kein_werktag` (`steuer/feiertage.py:102–108`).
- **Grenze** (F19): Feiertagsnamen, `beschreibe()` der Aufgabenobjekte und Meldungen der Bank
  bleiben deutsch. Die Hilfe nennt das.

**D29 Keine Migration (A118).**
- `elster.zm_zeitraum` ist ein Pydantic-Feld.
- Einzutragen in `NEUE_FELDER` (`tests/test_lader_golden.py:41–45`), und zwar bei **beiden**
  Ladern, die `ElsterEinstellungen` liefern: `lade_elster` und `lade_elster_konten` (T13).
- **Stufe K1**, also **nicht** in `K2_FELDER` (`einstellungen/stufen.py:69` führt dort
  `elster.voranmeldungszeitraum`). Das Feld steuert nur die Anzeige einer Frist, keine
  Steuerberechnung und keine Übermittlung. Fassung 1 stellte es fälschlich neben den
  Voranmeldungszeitraum.
- In die Doku nur, wenn `tests/test_einstellungen_inventar.py::test_doku_nennt_jedes_meldepflichtige_feld`
  es verlangt.

**D30 CLI `accounti uebersicht` (A20, AK14).**
- Datei: `src/accounti/befehle/uebersicht.py` mit `NAME = "uebersicht"`, wird automatisch
  eingehängt.
- **Optionen:**
  - `--json`;
  - `--rolle` (mehrfach; Standard alle vier Rollen, also alle Rechte, wie die Server-Shell
    heute alles liest);
  - `--person` (Standard `wer_bin_ich`, `aufgaben/zustaendigkeit.py:62–69`);
  - `--stichtag`, `--db`, `--config`.
- **`ziele`:** `registrierte_ziele` über `routermodule(seiten)`.
- **`system`:** aus der Systemdatenbank, wenn eingerichtet.
- **`andere_gesellschaften`** (T11, F9): über **denselben** Weg wie das Web. Gemeinsam ist die
  Kernfunktion `api.geruest.zaehle_andere(registry, kuerzel_aktiv, rechte_je_gesellschaft,
  kontext_fuer) -> list[AndereGesellschaft]`. Sie nutzt `Lesezugriff`/`zaehle`
  (`api/lesezugriff.py:145–179`) und ruft `zaehle` per `asyncio.run` auf.
  - Damit gelten `mode=ro`, die Fristen und „fehlende Datei bleibt fehlend“ wie im Web. Eine
    eigene Sitzung über `session_factory` (`db/__init__.py:101–112`) entfällt: Sie würde eine
    fehlende SQLite-Datei anlegen und bis 30 s warten.
  - **Rechte:** Mit Systemdatenbank kommen sie je Gesellschaft aus `rechte_in` für `--person`,
    wie in `gesellschaften_mit_zaehlern` (`api/geruest.py:341–390`). Ohne Systemdatenbank gelten
    die Rechte aus `--rolle` für alle Gesellschaften.
- **Textausgabe:** Rich, je Karte Titel, Zahlen mit Ziel. **JSON:** `als_dict`.

---

## Offene Fragen (Empfehlung = Entscheidung oben)

| Nr | Frage | Empfehlung | Quelle |
|---|---|---|---|
| Q1 | Wird „Aufgaben“ ein eigener Bereich, und wo steht er? | **Bereich** `AUFGABEN` zwischen Freigaben und Einstellungen, in der Seitenleiste nicht abgesetzt, auf `/menue`, nicht in der unteren Leiste (D11) | F-1, GS 6.11, GD D1/N11, NT A127 |
| Q2 | Was heißt „vorbereitet“? | Zeitraum abgelaufen, keine Freigabe (ohne Rechnung, A19) (D6, D7) | F-2, GS 6.7 |
| Q3 | Stand von ZM/OSS und Quelle des ZM-Zeitraums? | Stand „Abgabe im BZSt-Portal“; „überfällig“ nur 7 Tage nach Fälligkeit; neues optionales Feld `elster.zm_zeitraum` ohne Migration (D6, D29) | F-3, GS 6.5/6.6 |
| Q4 | Ab wann gilt eine USt-VA als überfällig (Untergrenze)? | Ab dem ersten Zeitraum mit Freigabe oder echter Übermittlung dieser Meldeart; ohne solche Geschichte gilt die Meldeart als „nicht über accounti“ und bleibt neutral (D6, D6b). *Fassung 2:* Die Regel „jüngste abgelaufene Frist“ entfällt (F3), das Fenster beginnt beim früheren von `heute.year − 1` und dem Jahr der Untergrenze (F14) | neu, F3, F14 |
| Q5 | Was wird aus den vier Zahlen und der Tabelle „Fällige offene Posten“? | Sie entfallen; die Tests werden umgestellt (D21) | F-4, GD O1 |
| Q6 | Was verbirgt „Beträge verbergen“? | Alle Beträge auf `/`, nicht auf `/freigaben` (D16) | F-5, GD O4 |
| Q7 | Fristen in „In anderen Gesellschaften“? | Nein, nur Prüfungen und Freigaben wie A17 (D15) | F-6 |
| Q8 | Rechte der Aufgabenaktionen? | Jede Rolle außer `betrachter`; die CLI bleibt ungebunden, die Abweichung von A10 kommt in den Nachtrag (D12) | F-7, GS 6.1 |
| Q9 | Zählt der Freigaben-Zähler die USt-VA, obwohl er keine Einstellungen hat? | Ja, über eine eigene Bindung je Gesellschaft (`zaehler_fuer`, `mit_quelle`, eigene Quelle mit 1 s Wartezeit); `zaehle` fail-closed mit Teilergebnissen; Rückfall: nur aus der Datenbank (D14) | F-8, GS 6.16, GD O5, T5 |
| Q10 | Begrüßung? | Tageszeit mit Vorname, sonst „Hallo“; Datum lang; ein kurzer Satz zu den dringenden Karten (D17) | F-9, GD O3/D7 |
| Q11 | Zeitpunkt des letzten Prüflaufs? | In P2 weglassen, Übergabe an P5; kein Ableiten aus `aktualisiert_am` (D20) | F-10, GS 6.10 |
| Q12 | Wie läuft der AK13-Lasttest, ohne CI und Server zu belasten? | Marker `last` plus `ACCOUNTI_TEST_LAST=1`, ein Lauf über `schwer` (D26) | F-11 |
| Q13 | `/freigaben` ab 40rem als Tabelle (A126) oder Karten (Leinwand)? | Karten in allen Breiten; Fortschreibung von A126 im Nachtrag (D22) | GD D9/O2 |
| Q14 | Zahllast auf der Übersicht? | Nur aus einer vorhandenen Freigabe, sonst ohne Betrag (D5) | GS 6.8 |
| Q15 | Beleg-Teilzahl der Prüfen-Karte vor P3? | Erscheint erst, wenn `/belege` registriert ist (D4) | GS 6.4 |
| Q16 | Dauerfrist-Antrag auf `/freigaben`? | Nur Anzeige mit CLI-Befehl, kein neuer POST (D5) | GS 6.12 |
| Q17 | Signatur von `lade_uebersicht`? | Mit `person`, `ziele`, `system`, `jetzt`, als Abweichung von A20 benannt (D1) | GS 6.19 |
| Q18 | Wie viele USt-VA-Karten auf `/freigaben`? | *Fassung 2:* höchstens zwei Karten mit Werten, die übrigen bereiten Zeiträume als Listenzeilen mit Link `?zeitraum=` (D22, Q30) | neu, T2 |
| Q19 | Gemeinsame Vorbereitung CLI/Web? | Ja, `lade_vorbereitung`/`vorbereitungen` mit Prüfregeln; das Web zeigt dadurch mehr Warnungen und Hinweise, sperrt aber nicht strenger (D8, B1, B22) | neu, T3 |
| Q20 | Inhalte von „Zahlungen“, „Forderungen“, „Kennzahlen“ in P2 oder 10b-2? | 10b-2 nach E19; P2 baut den Rahmen und prüft AK10/AK63 mit einer Test-Registry (D3) | E19, GS 5 |
| Q21 | Darf POST `/gesellschaft` ein Ziel `weiter` bekommen? | Ja, optional und über `sicheres_ziel` (D15) | B11 |
| Q22 | Ersetzt P2 die abgelegten Flächen Main, Handy-Uebersicht und Handy-Mehr durch die Fassung „komplett“? | Ja, mit Vermerk im README (D27) | GD 1, O11 |
| Q23 | Anhang E (N:3200) ordnet auch `aufgaben status` und `aufgaben objekt` dem Ort `/aufgaben` zu: gehören sie in P2? | Nein. P2 baut A10 (liste, zeige, erledigen, zuweisen, kommentieren); `status` und `objekt` bleiben vorerst CLI; die Grenze steht im PR. Das Detail zeigt den Status nur lesend | N Anh. E, A10 |

---

## Leinwand und Spec: Abweichungen und was gilt

„Spec“ heißt: Spec 10c oder Nachtrag; „Leinwand“: Fassung komplett. Bei Widerspruch gilt die
Spec; das Aussehen folgt der Leinwand, soweit es die Spec zulässt.

| Nr | Leinwand | Spec | Es gilt / Umsetzung |
|---|---|---|---|
| LA1 | Freigaben als Reiter unter „Aufgaben“, ohne eigenen Punkt (LW Aufgaben:62–65, LW Main:45–58) | A1/A2, NT A127: „Freigaben“ eigener Punkt, `/freigaben` Sammelseite | **Spec.** Eigene Seiten; auf `/aufgaben` ein stiller Link „Freigaben (n)“ nur mit Freigaberecht (GD D1) |
| LA2 | „Aufgaben“ und „Einstellungen“ abgesetzt (LW Main:55–57) | NT A127: abgesetzt nur „Einstellungen“ | **Spec** (D11) |
| LA3 | Status ohne Symbol, Textzeichen ✓ ! i ○ (GD D2) | A89 | **Spec:** `status(art, wort)` mit Symbol |
| LA4 | „heute fällig“ mal `fehler`, mal `warn` (GD D3) | A14 unterscheidet drei Stufen | überfällig = `fehler`, heute = `warn`, bald ohne Pille (D2) |
| LA5 | Pillen mit Zahl („1 heute fällig“) | A16 | **Spec:** Pillen ohne Zahl (D2) |
| LA6 | Kein Schalter „Beträge verbergen“ (LW Main:177–184) | A18, Skizze 1 | **Spec** (D16) |
| LA7 | Schatten nur auf dem Desktop | — | einheitlich mit Schatten (GD D5) |
| LA8 | „Einrichtung fortsetzen“, Sicherung (LW Main:159–166) | A13: P2 nur Schlüssel, gesperrte Benutzer, Bankzugänge, Abweichung | **Spec** (D18) |
| LA9 | Begrüßungssatz mit „Rechnung überfällig“, „Vorschläge“ | A16 (Forderungen erst 10b-2), Anhang B „Buchungen“ | Satz nur aus sichtbaren Karten (D17) |
| LA10 | Freigeben über Modaldialog mit Skript, Haken „gesehen“ (LW Freigaben:160–181) | A99, A92, A126/AK101 | **Spec:** Codefeld und Knopf in der Karte, kein Haken; das trägt der Hash (GD D8) |
| LA11 | `/freigaben` als Karten | A126 „ab 40rem als Tabelle“ | **Leinwand**, mit Fortschreibung von A126 (D22, Q13) |
| LA12 | Tabellen mit `min-width:900px` (LW Steuern-UStVA) | A93, AK1 | **Spec:** Kartenform unter 64rem |
| LA13 | Handy-Aufgaben: Rückpfeil, drei Filter abgeschnitten, roter Rand, „Beleg fotografieren“ | A4/A5, A10, A89, A11 | **Spec:** Kopf wie P1, fünf Filter mit Umbruch, Objektlink statt Kamera (GD D11) |
| LA14 | Handy-Freigaben: USt-VA ohne Codefeld, Knopf und „Anderer Zeitraum“ | A126, SK:870–891 | **Spec:** gleiches Markup wie Desktop (GD D12) |
| LA15 | Rollenzeile im Seitenkopf | — | weglassen (GD D13) |
| LA16 | „Tägliche Übersicht per E-Mail um 7:00“ | — | nur mit eingetragenem Empfänger, ohne Uhrzeit; sonst weg (GD D14) |
| LA17 | Erledigt-Zeile „Zahlungen · Forderungen · Prüfhinweise“ | A16 | nur vorhandene, erlaubte Karten (GD D16) |
| LA18 | Prüfen-Karte mit Gruppen und Belegzeile | A13: Gruppen ab P3, Belegzeile mit `/belege` | **Spec** (D4) |
| LA19 | Handy-Mehr: „Steuern“ → Voranmeldung | A120: erste Seite ist die Fristenliste | **Spec:** `/steuern/fristen` |
| LA20 | Reihenfolge der Karten Fristen, Aufgaben, Prüfen, Freigabe, Bank (LW Main) | A14: innerhalb der Stufe die Reihenfolge der Tabelle A13 | **Spec** (D2) |
| LA21 | Filterreihenfolge „… Überfällig, Alle“ | A10: „… alle, überfällig“ | **Spec** (D11) |
| LA22 | Haken „als Rückfrage an …“ im Kommentarformular | A10: nur „kommentieren“ | **Spec**; Rückfrage bleibt CLI (D11) |
| LA23 | Freigaben: eigener Abschnitt „Wartet auf eine zweite Person“ (LW Freigaben:149–155) | A126 „Stand“ je Karte | Stand **in der Karte**, kein eigener Abschnitt; so bleibt die Zahl der Karten gleich der Zahl der Einträge (D5, D22; F11) |
| LA24 | Prüfzeile des Laufs auf der Lauf-Karte (GD O8) | keine Quelle im Lauf | **entfällt**; die Prüfsumme steht als Satz (GD D8; F11) |
| LA25 | USt-VA-Karte „vorbereitet von …“ | „vorbereitet“ heißt „Zeitraum abgelaufen, keine Freigabe“ (D6) | **entfällt**: Eine Vorbereitung hat keinen Urheber und wird je Anzeige gerechnet (F11) |
| LA26 | „Alle Fristen“ als schlichter Textlink in der Karte (LW Handy-Uebersicht:41) | A21: Hauptaktion je Karte unter 40rem volle Breite, ≥ 44 px | **Spec:** Navigationslink mit Handyregel `.karte-fuss .karte-aktion` (volle Breite, 2,75rem); „Freigaben ansehen“ und „Prüfen starten“ als Knöpfe (D2a, D25; F7) |
| LA27 | Aufgaben-Karte mit Summenzeile „2 an Sie · 1 an die Buchhaltung“ | A16: jede Zahl ein Link auf ihre Liste | vier verlinkte Zahlen nach Filter, dazu die neuen Rückfragen (D11a; F2) |
| LA28 | Seitenleiste in `Main` (Fassung „komplett“) ohne „Freigaben“ | A1/A2, NT A127 | **Spec:** „Freigaben“ bleibt eigener Punkt; im README vermerkt (D27; F10) |
| LA29 | Links auf nicht abgelegte Flächen (Steuern-UStVA, Auswertungen-BWA, Handy-Auswertungen, Zahlungslauf) | — | tote Links der Leinwand, im README vermerkt; die Flächen kommen mit ihren Paketen (D27; F10) |
| LA30 | keine Fläche für `/steuern/fristen` | A120 | Aufbau aus GD 4.2; kein Bildvergleich für diese Seite (D27, Schritt 17; F10) |
| LA31 | Fristen-Karte mit „1 heute fällig“ auch ohne baldige Frist | A14/A16, AK63 | nur offene Einträge (D6a) machen die Karte dringend; sonst Erledigt-Zeile mit „nächste: …“ (F1) |

---

## Seitenstruktur

| Pfad | Recht | Bereich | Inhalt | Formen |
|---|---|---|---|---|
| `GET /` | `LESEN` | Übersicht | Begrüßung, „Heute zu tun“ (Karten), Erledigt-Zeile oder „Alles erledigt“, „In anderen Gesellschaften“, Schalter „Beträge verbergen“, Kennzahlen (nur mit `/auswertungen`) | fragment (`teil="inhalt"`) |
| `GET /steuern/fristen` | `LESEN` | Steuern (neu) | Tabelle „Steuerfristen der nächsten 12 Monate“ (Art + Zeitraum als `th scope="row"`, Datum mit „gesetzlich … · Grund“, Resttage, Stand mit Link auf `/freigaben` bei vorbereitet/1 von 2), Fußtext ELSTER bleibt CLI | fragment |
| `GET /aufgaben` | `LESEN` | Aufgaben (neu) | Filterpillen mit Zahl (`?filter=`), optional `?art=`, Tabelle Aufgabe/Zuständig/Fällig/Stand, Link auf das Detail; still „Freigaben (n)“ mit Freigaberecht | fragment |
| `GET /aufgaben/{nr}` | `LESEN` | Aufgaben | Kopf „Nr. {nr} · {Art}“, h1 Titel, `angaben` (Objekt mit Link, Zuständig, Fällig, Stand), Formulare (Erledigen im `<details>`, Mir zuweisen, Kommentieren) ab Recht D12, Verlauf (N9) | fragment |
| `POST /aufgaben/{nr}/erledigen` | eines von ≠ LESEN | Aufgaben | `erledige` | htmx: fragment Detail, sonst 303 |
| `POST /aufgaben/{nr}/zuweisen` | eines von ≠ LESEN | Aufgaben | `weise_zu(an=person)` | dito |
| `POST /aufgaben/{nr}/kommentieren` | eines von ≠ LESEN | Aufgaben | `kommentiere` | dito |
| `GET /freigaben[?zeitraum=]` | `LESEN` | Freigaben | D22 | fragment |
| `POST /freigaben/zahlungslauf/{nr}` | `ZAHLUNG_FREIGEBEN` + Code | Freigaben | unverändert (10a) | Ergebnis als Seite |
| `POST /freigaben/ustva` | `STEUER_FREIGEBEN` + Code | Freigaben | + `werte_hash` (D9, D22) | Ergebnis als Seite |
| `POST /gesellschaft` | angemeldet | — | + `weiter` (D15) | 303 auf weiter |

Kein neuer POST für „Beträge verbergen“ (D16). Keine Route unter `/steuern` außer der Fristenliste.

---

## Schnittstelle

```python
# src/accounti/steuer/fristenliste.py
class Meldestand(str, enum.Enum):
    OFFEN = "offen"; VORBEREITET = "vorbereitet"; EINE_VON_ZWEI = "eine_von_zwei"
    FREIGEGEBEN = "freigegeben"; UEBERMITTELT = "uebermittelt"; IM_PORTAL = "im_portal"

@dataclass(frozen=True)
class Fristwerte:
    voranmeldungszeitraum: Mapping[int, Literal["monat", "quartal"]]   # je Jahr
    dauerfrist: Mapping[int, bool]
    oss_quartale: Mapping[int, frozenset[int]]
    zm: Literal["monat", "quartal"] | None
    bundesland: str | None
    vier_augen: bool                  # wirksamer_schalter(lade_elster(pfad).vier_augen).an (T1)

def fristwerte(pfad: str | Path, jahre: Iterable[int], *, zm: str | None = None,
               voranmeldungszeitraum: str | None = None, dauerfrist: bool | None = None,
               oss: bool | None = None, bundesland: str | None = None) -> Fristwerte: ...
    # Überschreibungen der CLI gelten für alle Jahre des Fensters (F23)

@dataclass(frozen=True)
class Fristeintrag:
    frist: Frist                      # steuer.fristen.Frist
    stand: Meldestand
    resttage: int                     # negativ = überfällig seit
    stufe: Stufe                      # uebersicht.Stufe (UEBERFAELLIG, HEUTE, BALD, UEBRIG)
    erste_person: str | None          # bei EINE_VON_ZWEI
    zahllast: Decimal | None          # nur aus einer Freigabe (Kz 83)
    freigabe_am: datetime | None      # „laut Freigabe vom …“ (F5)
    berichtigung: Meldestand | None   # EINE_VON_ZWEI/FREIGEGEBEN nach Abgabe (F15)
    meldeweg: bool                    # Meldeart über accounti aktiv (D6b)
    ziel: str | None                  # "/freigaben#ustva-2026-09" bei VORBEREITET/EINE_VON_ZWEI/FREIGEGEBEN

def fristenliste(session: Session, heute: date, werte: Fristwerte, *, monate: int = 12,
                 geschichte: Mapping[Meldeart, Meldegeschichte] | None = None
                 ) -> list[Fristeintrag]: ...   # lädt die Geschichte selbst, wenn None
def bereite_meldungen(eintraege: Iterable[Fristeintrag]) -> list[Fristeintrag]: ...  # D5/D14
def freigegebene_meldungen(eintraege: Iterable[Fristeintrag]) -> list[Fristeintrag]: ...  # D22
def offene_fristen(eintraege: Iterable[Fristeintrag]) -> list[Fristeintrag]: ...  # D6a

# src/accounti/elster/meldestand.py
@dataclass(frozen=True)
class UebermittlungKurz:            # ohne datensatz-XML (T6)
    zeitraum: str; modus: Modus; erfolgreich: bool; freigabe_id: int | None; zeitpunkt: datetime

@dataclass(frozen=True)
class Meldegeschichte:
    art: Meldeart
    freigaben: tuple[Freigabe, ...]
    uebermittlungen: tuple[UebermittlungKurz, ...]
    @property
    def aktiv(self) -> bool: ...    # Freigabe oder echte Übermittlung vorhanden (D6b)
    def erster_zeitraum(self) -> str | None: ...   # Untergrenze (D6)

@dataclass(frozen=True)
class MeldestandInfo:
    stand: Meldestand; personen: tuple[str, ...]; zahllast: Decimal | None
    freigabe_am: datetime | None; freigabe_hash: str | None
    berichtigung: Meldestand | None

def lade_geschichte(session: Session, art: Meldeart) -> Meldegeschichte: ...  # 2 Abfragen
def meldestand(geschichte: Meldegeschichte, zeitraum: str, *,
               vier_augen: bool) -> MeldestandInfo: ...   # rein, ohne Standardwert (T1)

# src/accounti/db/repo_elster.py (Ergänzung)
def lade_uebermittlungen_kurz(session: Session, art: Meldeart) -> list[UebermittlungKurz]: ...

# src/accounti/elster/ustva.py
def lade_vorbereitung(session: Session, zeitraum: Zeitraum, pfad: str | Path, *,
                      test: bool = False, heute: date | None = None,
                      pruefregeln: bool = True) -> Vorbereitung: ...
def vorbereitungen(session: Session, zeitraeume: Sequence[Zeitraum], pfad: str | Path, *,
                   heute: date, pruefregeln: bool = True) -> dict[Zeitraum, Vorbereitung]: ...
# bereite_vor(..., daten: _Daten | None = None); pruef_befunde(..., heute: date | None = None)
# src/accounti/elster/freigabe.py
class InhaltGeaendertError(FreigabeError): ...
def gib_frei(session, v, von, jetzt=None, *, vier_augen: bool,
             gesehen: str | None = None) -> Freigabe: ...
def _unverbrauchte(freigaben: Sequence[Freigabe],
                   echte: Sequence[UebermittlungKurz]) -> list[Freigabe]: ...  # rein, von unverbrauchte genutzt

# src/accounti/zahlung/freigabe.py
@dataclass(frozen=True)
class LaufStand:
    personen: tuple[str, ...]; fehlt_zweite: bool; ersteller: str
def stand_der_freigabe(session: Session, lauf: Zahlungslauf,
                       einstellungen: ZahlungEinstellungen) -> LaufStand: ...
def stand_der_freigaben_fuer(session: Session, laeufe: Sequence[Zahlungslauf],
                             einstellungen: ZahlungEinstellungen) -> dict[int, LaufStand]: ...
# src/accounti/db/repo_zahlung.py (Ergänzung)
def lade_protokolle(session: Session, lauf_ids: Collection[int]) -> dict[int, list[Protokolleintrag]]: ...  # T12

# src/accounti/db/repo_auth.py (Ergänzung)
def gibt_gesperrte(session: Session, gesellschaft: str, jetzt: datetime) -> bool: ...  # T17

# src/accounti/buchung/pruefschlange.py
def aelteste_offen(session: Session) -> date | None: ...

# src/accounti/aufgaben/liste.py
class Filter(str, enum.Enum):
    AN_MICH = "an-mich"; AN_MEINE_ROLLE = "an-meine-rolle"; UNZUGEWIESEN = "unzugewiesen"
    ALLE = "alle"; UEBERFAELLIG = "ueberfaellig"
def liste(aufgaben: Iterable[Aufgabe], filter: Filter, person: str,
          einstellungen: AufgabenEinstellungen, heute: date, *, art: str | None = None
          ) -> list[Aufgabe]: ...
def zaehle_filter(aufgaben, person, einstellungen, heute, *, art=None) -> dict[Filter, int]: ...

# src/accounti/uebersicht/__init__.py
class Stufe(enum.IntEnum): UEBERFAELLIG = 0; HEUTE = 1; BALD = 2; UEBRIG = 3
class Kartenart(str, enum.Enum):          # Reihenfolge = Tabelle A13
    PRUEFEN = "pruefen"; FREIGABE = "freigabe"; FRISTEN = "fristen"; ZAHLUNGEN = "zahlungen"
    FORDERUNGEN = "forderungen"; AUFGABEN = "aufgaben"; BANK = "bank"
    PRUEFHINWEISE = "pruefhinweise"; EINRICHTUNG = "einrichtung"

@dataclass(frozen=True)
class Zahl:                      # A16: jede Zahl mit Ziel
    wert: int | Decimal; ziel: str; betrag: bool = False

@dataclass(frozen=True)
class Eintrag:
    titel: str                   # msgid oder Name (Lauf, Zeitraum, Aufgabe)
    neben: str | None            # Nebenzeile (msgid mit Platzhaltern, siehe werte)
    werte: Mapping[str, object]  # Platzhalter für neben (Datum, Anzahl, Person …)
    zahl: Zahl | None
    stufe: Stufe
    faellig_am: date | None
    ziel: str | None

@dataclass(frozen=True)
class Hauptaktion:
    text: str; ziel: str; art: Literal["link", "primaer", "sekundaer"]

@dataclass(frozen=True)
class Karte:
    art: Kartenart; titel: str; anzahl: Zahl | None; eintraege: tuple[Eintrag, ...]
    stufe: Stufe; warnung: str | None; hauptaktion: Hauptaktion | None
    meldungen: tuple[str, ...] = ()       # Einrichtung & Betrieb, Bank, Prüfhinweise

@dataclass(frozen=True)
class Kennzahl:
    titel: str; betrag: Decimal; ziel: str

@dataclass(frozen=True)
class Uebersicht:
    heute: date
    karten: tuple[Karte, ...]                # nur mit offenen Einträgen, sortiert (D2)
    erledigt: tuple[Kartenart, ...]          # in A13-Reihenfolge
    letzter_bankabruf: datetime | None
    kennzahlen: tuple[Kennzahl, ...] | None  # None: Ziel nicht registriert (10b-2)
    naechste_frist: Fristeintrag | None      # Erledigt-Zeile, „Alles erledigt“ (D6a)
    einstellungen_lesbar: bool = True        # False: D21a, Karten mit Einstellungen fehlen

@dataclass(frozen=True)
class Uebersichtseinstellungen:
    elster: ElsterEinstellungen; aufgaben: AufgabenEinstellungen
    zahlung: ZahlungEinstellungen; fristwerte: Fristwerte; wj_beginn: date | None
    # vier_augen_steuer aus Fassung 1 entfällt: der Schalter steht in fristwerte.vier_augen (T1)

@dataclass(frozen=True)
class Systemlage:
    gesperrte: bool; schluessel_fehlt: bool; abweichungen: tuple[str, ...]   # keine Namen (T17)

def lade_uebersichtseinstellungen(pfad: str | Path, heute: date) -> Uebersichtseinstellungen: ...
def lade_uebersicht(s: Session, rechte: Collection[Recht], heute: date,
                    einstellungen: Uebersichtseinstellungen, *, person: str,
                    ziele: Collection[str], system: Systemlage | None = None,
                    jetzt: datetime | None = None) -> Uebersicht: ...
def als_dict(u: Uebersicht) -> dict[str, Any]: ...  # JSON der CLI, Schlüssel = Kartenart

# src/accounti/api/registry.py (Ergänzung)
@dataclass(frozen=True)
class Zaehlkontext:
    konfiguration: str; quelle: Quelle; heute: date
# Navigationspunkt: + zaehler_fuer: Callable[[Zaehlkontext], Zaehler] | None = None

# src/accounti/api/dienste.py (Ergänzung)
ZAEHLER_QUELLE_WARTEN = 1
# Dienste.zaehlquelle(kuerzel) -> Quelle   # eigene, behaltene DatenbankQuelle je DB (T5)

# src/accounti/api/lesezugriff.py (Änderung)
# zaehle(...) -> dict[str, int] | None: lauf() unter neuer_stand(web=True); bei Fristablauf
#   die fertigen Teilergebnisse, None nur ohne ein fertiges (T5)
def registrierte_ziele(navigation: Iterable[Navigationspunkt],
                       endpunkte: Iterable[Endpunkt]) -> frozenset[str]: ...
# Bereich: + AUFGABEN = "aufgaben" (nach FREIGABEN)

# src/accounti/api/geruest.py (Ergänzung)
def zaehlfunktionen(punkte, rechte, kontext: Zaehlkontext | None = None) -> dict[str, Zaehler]: ...
    # Zähler mit Kontext zuletzt
def zaehle_andere(registry, kuerzel_aktiv: str, rechte_je: Mapping[str, Collection[Recht]],
                  kontext_fuer: Callable[[Gesellschaft], Zaehlkontext]
                  ) -> list[AndereGesellschaft]: ...   # Web und CLI (T11)
```

CLI (Gleichlauf):

```
accounti uebersicht [--json] [--rolle R]… [--person NAME] [--stichtag JJJJ-MM-TT]
accounti fristen [--jahr J | --monate N [--ab JJJJ-MM-TT]] [--json] [--zm monat|quartal] …
accounti aufgaben liste [--filter an-mich|an-meine-rolle|unzugewiesen|alle|ueberfaellig]
                        [--person NAME] [--art ART] [--stichtag D] [--json]   # alte Optionen bleiben
accounti ustva [--stichtag D] --period P --json   # + "werte_hash"; --stichtag nur lesend (T10)
accounti ustva freigeben --period P [--gesehen HASH]   # ohne --stichtag
```

---

## Schritte

**Regeln für jeden Schritt**:
- Zuerst die Tests (rot), dann der Code (grün), dann der Prüfblock, dann **ein** Commit mit
  dem Präfix „Oberfläche P2: “.
- **Listen im selben Schritt nachtragen.** Jede neue Route kommt im selben Schritt in diese
  Listen: `SEITEN`, `HTMX_FORMEN`, `GLEICHLAUF` (POST), `UMGESTELLT`, `LEERE_LISTEN`,
  `HAUPTAKTION`. Die Vollständigkeitstests (`tests/test_api_rechte_matrix.py:152`,
  `tests/test_api_vollstaendigkeit.py`) sind sonst rot.
- **Bestandstests werden umgestellt, nicht gelöscht.** Jede geänderte Zusicherung bekommt den
  Kommentar „umgestellt (Plan P2, Schritt N): …“, wie in P1.
- **Neue Texte** kommen sofort nach `i18n/en.yaml`.
- **CSS messen:** `wc -c src/accounti/api/statisch/accounti.css` nach jedem Schritt mit CSS.
- **Neue Makros** kommen auf `/muster` (AK51).

### Schritt 0 — Abzweigen, Grundlage prüfen, Plan und Leinwand ablegen

- [x] **Grundlage:**
  - P4c ist als #46 auf `main` (bcbad88). Der Branch `feat/oberflaeche-p2-uebersicht` steht im
    Worktree `web-oberflaeche` schon auf bcbad88. Prüfen: `git log -1 --format=%H` ist gleich
    `git rev-parse origin/main`, sonst neu von `main` abzweigen. `git diff 8d75f3b bcbad88` ist
    leer (geprüft in Fassung 2), also gelten die Zeilenangaben dieses Plans.
  - `alembic heads` zeigt genau einen Kopf; Wert notieren. Am Ende ist er unverändert (A118).
  - Die Zeilen unter „Stand der Grundlage“ und „Befunde“ stichprobenartig prüfen
    (`git grep -n` je Funktion). Weicht etwas ab, hier nachtragen.
- [x] **Testliste sichern:**
  `$A/begrenzt env PYTHONPATH=src python -m pytest --collect-only -q -p no:cacheprovider >
  $A/p2/testliste-main.txt`. Sie dient dem Abgleich in Schritt 19 (AK49).
- [x] **Plan ablegen** unter `docs/plans/2026-12-22-oberflaeche-p2-uebersicht.md`.
- [x] **Leinwand** nach D27:
  - Neu: `Aufgaben`, `Freigaben`, `Handy-Aufgaben`.
  - Ersetzt: `Main`, `Handy-Uebersicht`, `Handy-Mehr`.
  - `canvas.json`: `order` und `boards` übernehmen.
  - README: Zeilen „baut P2“ und der Vermerk „Fassung komplett (Stand 17.12.2026); Abweichungen
    siehe Plan P2, Abschnitt Leinwand und Spec“.
  - *Tests* (bestehend, grün):
    - `tests/test_spec_rueckverfolgung.py::test_leinwand_abgelegt`;
    - `tests/test_design_token.py::test_token_wie_leinwand`.
- [x] Prüfblock mit `tests/test_spec_rueckverfolgung.py tests/test_design_token.py`. Commit
  „Oberfläche P2: Plan und Leinwand (Aufgaben, Freigaben, Handy-Aufgaben)“.

### Schritt 1 — CSS zusammenlegen (ohne sichtbare Änderung)

- [x] **Schutz:** Vorher die berechneten Stile von `/muster` und den P1-Seiten als
  Referenz festhalten: `scripts/browserprobe/probe.mjs --bilder --seiten /muster,/,/freigaben`
  mit der Welt aus `tests/browserprobe_welt.py`, nur Chromium, über `begrenzt`. Danach dieselbe
  Probe; die Bilder sind gleich (Bildvergleich `--vergleich`).
- [x] **Zusammenlegen:**
  - Kommentare kürzen. Nur Schichtköpfe und Kommentare bleiben, die ein Test liest
    (`tests/test_design_token.py`).
  - Gleiche Deklarationsblöcke zusammenführen.
  - Ungenutzte Selektoren entfernen. Ungenutzt heißt: kein Treffer in `api/vorlagen/**`,
    `statisch/*.js`, `hilfe_inhalt.py` (`git grep -n` je Klasse).
  - Ziel: ≥ 1 600 Bytes frei.
- [x] *Tests* (bestehend, grün):
  - `tests/test_design_token.py`;
  - `tests/test_api_muster.py`;
  - `tests/test_api_bestand_design.py`;
  - `tests/test_api_statisch.py`.
- [x] Commit „Oberfläche P2: CSS zusammengelegt (Platz für P2)“. Die Größe vorher/nachher steht
  in der Commit-Nachricht.

### Schritt 2 — Meldestand und Fristenliste (Fachfunktionen, A120, AK11, AK64)

- [x] *Tests* `tests/test_elster_meldestand.py` (neu; Freigaben und Protokoll über
  `speichere_freigabe`/`speichere_uebermittlung`, `db/repo_elster.py:19`, `:48`):
  - `::test_ohne_freigabe_vorbereitet`
  - `::test_eine_freigabe_ohne_schalter_ist_freigegeben`
  - `::test_vermerk_und_eine_person_ist_eine_von_zwei` — mit Schalter aus (zweite Linie, :334)
    und an
  - `::test_schalter_an_alte_freigabe_ohne_vermerk_ist_vorbereitet` (T1, F4)
  - `::test_gleich_offene_freigabe` — parametrisiert über Schalter an/aus, mit/ohne Vermerk,
    eine/zwei Personen: `FREIGEGEBEN` genau dann, wenn `offene_freigabe` (`elster/freigabe.py:317`)
    keinen Fehler „Freigabe fehlt“ oder „zweite Person“ meldet
  - `::test_zwei_personen_gleicher_hash_freigegeben`
  - `::test_neuer_hash_zaehlt_neu` — andere Werte, die Personen der alten zählen nicht
  - `::test_echte_abgabe_ist_uebermittelt_und_verbraucht`
  - `::test_pruefmodus_zaehlt_nicht_als_uebermittelt`
  - `::test_berichtigung_eine_von_zwei_nach_abgabe` (F15) — Freigabe nach der echten Übermittlung
  - `::test_alte_freigabe_vor_abgabe_ist_keine_berichtigung`
  - `::test_zahllast_und_freigabe_am_aus_der_freigabe` — Kz 83
  - `::test_geschichte_zwei_abfragen_ohne_datensatz` (T6) — Abfragen zählen über einen
    `before_cursor_execute`-Hörer; keine Abfrage liest die Spalte `datensatz`
  - `::test_aktiv_nur_mit_freigabe_oder_echter_uebermittlung` (D6b)
  - `::test_unverbrauchte_unveraendert` — `elster.freigabe.unverbrauchte` gibt mit der reinen
    Hilfsfunktion dasselbe wie vorher (Bestandstests von `unverbrauchte` grün)
- [x] *Tests* `tests/test_steuer_fristenliste.py` (neu; `heute` fest, Periodenwerte über
  `Fristwerte`):
  - `::test_fenster_zwoelf_monate_ueber_die_jahresgrenze`
  - `::test_ak64_dauerfrist_2026_und_quartal_2027`: Werte `dauerfristverlaengerung: {2026: true,
    2027: false}`, `voranmeldungszeitraum: {2026: monat, 2027: quartal}`. Dezember 2026 fällig am
    10.02.2027; 1. Quartal 2027 am 12.04.2027 (gesetzlich 10.04., Samstag); Zeiträume „2026-12“
    und „2027-Q1“ (F6).
  - `::test_dauerfrist_traegt_fort_quartal` (F6): nur `{2026: true}` ergibt Q1/2027 am
    10.05.2027
  - `::test_ak11_naechste_ustva_mit_periodenwert` — Datum gleich `fristenkalender`
  - `::test_ueberfaellig_ab_erster_meldung` — Untergrenze D6
  - `::test_fenster_beginnt_bei_untergrenze` (F14) — `heute` 15.03.2027, erste Freigabe für
    2025-11: 2025-12 erscheint überfällig
  - `::test_ohne_meldeweg_neutral` (D6b, F3) — ohne Freigabe und echte Übermittlung: nur
    künftige Fristen, Stand `OFFEN`, Stufe `UEBRIG`, nicht in `bereite_meldungen`
  - `::test_pruef_und_testfall_machen_keinen_meldeweg`
  - `::test_schalter_an_alte_freigabe_ohne_vermerk_vorbereitet` (T1) — die Fristenliste reicht
    `werte.vier_augen` durch
  - `::test_stand_offen_waehrend_des_zeitraums`
  - `::test_stand_aus_meldestand` — vorbereitet, 1 von 2, freigegeben, übermittelt
  - `::test_sondervorauszahlung_mit_dauerfrist_protokoll` — Zeitraum = Jahr
  - `::test_zm_nur_mit_zm_zeitraum_und_im_portal`
  - `::test_zm_und_oss_ueberfaellig_nur_sieben_tage`
  - `::test_oss_je_quartal_nach_periodenwert`
  - `::test_sortierung_ueberfaellige_zuerst_dann_datum_und_art`
  - `::test_bald_ueber_faellige_fristen` — `faellige_fristen` mit 7 Tagen
  - `::test_ziel_nur_bei_vorbereitet_eine_von_zwei_freigegeben`
  - `::test_offene_fristen_d6a` (F1) — Stufe ≤ BALD oder (Meldeweg und vorbereitet/1 von
    2/freigegeben); ZM/OSS nur in der 7-Tage-Spanne
  - `::test_freigegebene_meldungen_fuer_freigaben_seite`
- [x] *Tests* (bestehend, erweitert):
  - `tests/test_elster_konfiguration.py::test_zm_zeitraum_optional` (Standard `None`,
    `monat`/`quartal`, sonst Fehler);
  - `tests/test_lader_golden.py`: `NEUE_FELDER["lade_elster"]` **und**
    `NEUE_FELDER["lade_elster_konten"]` um `"zm_zeitraum": None` (:41–45, T13);
  - `tests/test_einstellungen_inventar.py` bleibt grün; `zm_zeitraum` ist K1 (nicht in
    `K2_FELDER`).
- [x] **Umsetzung:**
  - `elster/meldestand.py` (D7).
  - `lade_uebermittlungen_kurz` in `db/repo_elster.py`; reine Hilfsfunktion `_unverbrauchte`
    in `elster/freigabe.py` (D7).
  - `steuer/fristenliste.py` (D6, D6a, D6b) mit `fristwerte`, `fristenliste`,
    `bereite_meldungen`, `freigegebene_meldungen`, `offene_fristen`.
  - Feld `zm_zeitraum` in `ElsterEinstellungen` (`elster/konfiguration.py:100–147`), Stufe K1
    (D29).
  - `Stufe` steht vorläufig in `steuer/fristenliste.py`; Schritt 7 verschiebt sie nach
    `uebersicht` und importiert zurück.
- [x] Prüfblock mit den vier Dateien plus `tests/test_steuer_fristen.py tests/test_lader_golden.py
  tests/test_einstellungen_inventar.py`; `mypy src/`. Commit „Oberfläche P2: Fristenliste mit
  Stand (Fachfunktion)“.

### Schritt 3 — CLI `accounti fristen` mit 12 Monaten, Stand und JSON (A120, AK64)

- [x] *Tests* `tests/test_cli_fristen.py` (Bestand :13, :28, :52 bleibt grün; dazu):
  - `::test_monate_mit_stand_und_ueberfaelligen` — Tabelle mit Spalte „Stand“
  - `::test_json_gleich_fachfunktion`: `--monate 12 --ab 2026-12-01 --json` ergibt dieselben
    Einträge (Art, Zeitraum, Datum, Resttage, Stand) wie `fristenliste`
  - `::test_jahr_bleibt_wie_bisher` — ohne `--monate`
  - `::test_zm_option_ueberschreibt_feld`
  - `::test_monate_mit_quartal_ueberschreibt_alle_jahre` (F23) — `--quartal --monate 12` über
    die Jahresgrenze: alle Jahre quartalsweise
  - `::test_monate_und_jahr_zusammen_ist_fehler` — Exit 2
  - `::test_json_nennt_meldeweg` — Meldeart ohne Geschichte mit `"meldeweg": false`
- [x] **Umsetzung** in `befehle/fristen.py:14–94`:
  - Der Modus `--monate` (bzw. `--json` ohne `--jahr`) nutzt `fristwerte` und `fristenliste`.
  - Die Überschreibungen `--quartal`, `--dauerfrist`, `--zm`, `--oss`, `--bundesland` gelten
    im Modus `--monate` für alle Jahre des Fensters (F23); die Hilfe der Optionen sagt das.
  - `--ab` ist der Stichtag, Standard `date.today()`.
  - Der Standard von `--jahr` wird `None`, aufgelöst zur Laufzeit statt zur Importzeit (B5).
  - JSON: Liste von Objekten `{art, bezeichnung, zeitraum, faellig_am, gesetzlich, grund, resttage,
    stand, erste_person, berichtigung, meldeweg}`.
- [x] Prüfblock mit `tests/test_cli_fristen.py` (`GITHUB_ACTIONS=true`); `mypy src/`. Commit
  „Oberfläche P2: accounti fristen --monate/--json“.

### Schritt 4 — Aufgabenliste als Fachfunktion, CLI mit Filtern und JSON (A10, AK62)

- [x] *Tests* `tests/test_aufgaben_liste.py` (neu; Aufgaben über `aufgaben/erzeugung.py`, Rollen
  über `AufgabenEinstellungen.rollen`):
  - `::test_an_mich_nur_direkt_zugewiesene`
  - `::test_an_meine_rolle_ueber_aufgaben_rollen`
  - `::test_unzugewiesen_gemeinsame_liste`
  - `::test_ueberfaellig_streng_vor_heute_gleich_wem`
  - `::test_alle_aktiven_ist_standard`
  - `::test_art_schraenkt_jeden_filter_ein`
  - `::test_sortierung_wie_bisher` — Fälligkeit, Priorität, Nr
  - `::test_zaehle_filter_gleich_laenge_der_listen`
- [x] *Tests* `tests/test_cli_aufgaben.py` (Bestand :52–230 grün; dazu):
  - `::test_liste_filter_json` — je Filter; JSON-Felder `nr, art, titel, zustaendig, rolle,
    faellig_am, status, prioritaet, objekt, version`
  - `::test_alte_optionen_gleichbedeutend`: `--zustaendig ich` = Vereinigung von `an-mich` und
    `an-meine-rolle`; `--unzugewiesen` = `unzugewiesen`
  - `::test_filter_mit_alter_option_ist_fehler` — Exit 2
  - `::test_person_option_statt_wer_bin_ich`
- [x] **Umsetzung:**
  - `aufgaben/liste.py` mit `Filter`, `liste`, `zaehle_filter`.
  - `befehle/aufgaben.py:112–179`: neue Optionen `--filter`, `--person`, `--stichtag`, `--json`;
    die Filterlogik aus :138–148 ruft `liste`. Die Ausgabe bleibt für die alten Optionen gleich.
- [x] Prüfblock mit beiden Dateien; `mypy src/`. Commit „Oberfläche P2: Aufgabenliste als
  Fachfunktion, CLI-Filter und JSON“.

### Schritt 5 — USt-VA: eine Vorbereitung, `gesehen`, Werte-Hash in der CLI (A126, B1, B2)

- [x] *Tests* `tests/test_elster_ustva.py` (erweitert):
  - `::test_lade_vorbereitung_mit_pruefregeln` — Befund aus einer Prüfregel erscheint; ohne
    Konfiguration der Hinweis „nicht gelaufen“ wie bisher (`elster/ustva.py:358–370`)
  - `::test_lade_vorbereitung_gleich_lauf_vorbereiten` — CLI-Weg und Fachfunktion ergeben dieselben
    Kennziffern und Befunde
  - `::test_pruefregel_fehler_wird_warnung_und_sperrt_nicht` (B22, T3) — Freigabe bleibt möglich
  - `::test_vorbereitungen_laedt_grunddaten_einmal` (T2) — zwei Zeiträume, `_Daten` einmal
    (Abfragezähler), Ergebnis gleich zwei Einzelaufrufen
  - `::test_ohne_pruefregeln_gleicher_hash_gleiche_sperre` — `pruefregeln=False` ergibt dieselben
    Kennziffern, denselben Hash und dasselbe `freigabe_gesperrt`
  - `::test_pruef_befunde_mit_heute` (T10) — Stichtag der Prüfregeln ist `heute`, nicht
    `date.today()`
- [x] *Tests* `tests/test_elster_vier_augen.py` bzw. `tests/test_elster_protokoll.py` (erweitert):
  - `::test_gib_frei_mit_gesehen_gleich`
  - `::test_gib_frei_mit_gesehen_abweichend_schreibt_nichts` — `InhaltGeaendertError`, keine
    Zeile in `steuermeldung_freigaben`
  - `::test_speichere_hinweise_unveraendert` — die umbenannte Variable ändert keine gespeicherten
    `hinweise`
- [x] *Tests* `tests/test_cli_ustva.py` (erweitert):
  - `::test_json_mit_werte_hash` — gleich `inhalt_hash(ustva_inhalt(v))`
  - `::test_stichtag_lesend` (T10) — `accounti ustva --stichtag 2026-10-20 --period 2026-09
    --json` ergibt Befunde wie die Fachfunktion mit `heute=20.10.2026`
  - `::test_freigeben_hat_keinen_stichtag` — Exit 2 bei `ustva freigeben --stichtag`
  - `::test_freigeben_mit_gesehen_abweichend_exit_1_ohne_code`
  - `::test_freigeben_mit_gesehen_gleich`
- [x] **Umsetzung:**
  - `lade_vorbereitung` und `vorbereitungen` in `elster/ustva.py` (D8); `bereite_vor` bekommt
    `daten=`, `pruef_befunde` bekommt `heute=` (:267). `Lauf.vorbereiten`
    (`befehle/ustva.py:68–82`) ruft `lade_vorbereitung` mit `heute`; Option `--stichtag` am
    Callback `ustva` (:214–230), nicht an `freigeben`/`uebermitteln` (D23).
  - `gib_frei(…, gesehen=)`, `InhaltGeaendertError` und die Umbenennung (`elster/freigabe.py:160–201`).
  - `als_json` + `werte_hash`; Option `--gesehen` in `freigeben` (:307), geprüft in `probe` und
    beim Schreiben.
  - Das Web stellt noch nicht um (Schritt 13).
- [x] Prüfblock mit den Dateien plus `tests/test_elster_vier_augen_schalter.py`; `mypy src/`.
  Commit „Oberfläche P2: USt-VA – gemeinsame Vorbereitung und gesehener Inhalt“.

### Schritt 6 — Stand eines Zahlungslaufs, älteste Buchung zur Prüfung

- [x] *Tests* `tests/test_zahlung_freigabe.py` (erweitert):
  - `::test_stand_der_freigabe_ohne_freigabe`
  - `::test_stand_der_freigabe_erste_person_wartet_auf_zweite`
  - `::test_stand_der_freigabe_neuer_inhalt_zaehlt_neu`
  - `::test_stand_der_freigabe_nennt_ersteller`
  - `::test_stand_der_freigaben_fuer_eine_protokollabfrage` (T12) — drei Läufe, das Protokoll
    in einer Abfrage, Ergebnis gleich `stand_der_freigabe` je Lauf
- [x] *Tests* `tests/test_pruefschlange.py` (erweitert):
  - `::test_aelteste_offen_ohne_zurueckgestellte` — gleiche Bedingungen wie `anzahl_offen`
  - `::test_aelteste_offen_leer_none`
- [x] **Umsetzung:**
  - `zahlung/freigabe.py`: `LaufStand`, `stand_der_freigabe`, `stand_der_freigaben_fuer`
    (D10); `db/repo_zahlung.py`: `lade_protokolle(lauf_ids)`.
  - `buchung/pruefschlange.py`: `aelteste_offen` neben `anzahl_offen` (:307), die Bedingungen
    als gemeinsame Hilfsfunktion.
- [x] Prüfblock; `mypy src/`. Commit „Oberfläche P2: Stand eines Zahlungslaufs, älteste offene
  Buchung“.

### Schritt 7 — Fachmodul `uebersicht` und CLI `accounti uebersicht` (A12–A20, AK9–AK14)

- [x] *Tests* `tests/test_uebersicht.py` (neu; Testdaten über Fachfunktionen, `heute` und
  `jetzt` fest):
  - `::test_ak9_karten_je_rolle` — parametrisiert über die vier Rollen (`ROLLEN_RECHTE`,
    `models/auth.py:58–82`):
    - betrachter: keine Hauptaktion der Art primaer/sekundaer, Navigationslinks erlaubt (D2a);
    - freigeber: „Wartet auf Freigabe“ mit Knopf „Freigaben ansehen“;
    - buchhalter: Prüfen mit Hauptaktion;
    - verwalter: „Einrichtung & Betrieb“;
    - keine Karte ohne ihr Recht.
  - `::test_hauptaktionen_je_karte` (D2a, F7) — Tabelle D2a
  - `::test_dringlichkeit_stufen_und_reihenfolge_a13`
  - `::test_warnung_rueckt_nicht_vor`
  - `::test_erledigt_nur_vorhandene_und_erlaubte_karten`
  - `::test_alles_erledigt_mit_letztem_bankabruf_und_naechster_frist` (D6a)
  - `::test_fristen_karte_ohne_baldige_frist_ist_erledigt` (F1) — nächste Frist in 20 Tagen:
    „Fristen“ in `erledigt`, `naechste_frist` gesetzt
  - `::test_ak11_naechste_ustva_frist_mit_dauerfrist_und_periodenwert`
  - `::test_ak11_ustva_auch_hinter_zm_und_oss` (F1) — `heute` 01.12.2026 mit ZM monatlich und
    OSS: ZM 11 (28.12.), ZM 12 (25.01.), OSS Q4 (31.01.), dazu USt-VA Q4 (10.02.2027) als
    vierte Zeile
  - `::test_ak11_ueberfaellige_frist_oben_mit_wort`
  - `::test_ohne_meldeweg_keine_freigabe_karte_und_keine_stufe` (D6b, F3)
  - `::test_schalter_an_alte_freigabe_ohne_vermerk_wartet` (T1, F4) — Eintrag in „Wartet auf
    Freigabe“, Stand vorbereitet
  - `::test_ak12_bank_warnung_drei_tage_fehler_freigabe` — 3 Tage + 1 Minute warnt, 3 Tage
    nicht; `FEHLER`, `ZUGANG_ABGELEHNT`, `FREIGABE_NOETIG`
  - `::test_bank_noch_nie_abgerufen_ohne_warnung` (F22)
  - `::test_ak10_ohne_ziel_keine_karte` — ohne `/auswertungen` keine Zahlungen, Forderungen,
    Kennzahlen; ohne `/belege` keine Beleg-Teilzahl
  - `::test_ak10_jede_zahl_hat_ziel` — jede `Zahl` hat ein Ziel aus `ziele`
  - `::test_wartet_auf_freigabe_lauf_und_ustva_und_dauerfrist`
  - `::test_zweite_person_mit_namen_lauf_und_ustva` (A125)
  - `::test_zahllast_nur_aus_freigabe_mit_datum` (F5) — „laut Freigabe vom …“
  - `::test_berichtigung_eine_von_zwei_wartet` (F15)
  - `::test_aufgaben_karte_vier_filter_und_drei_rueckfragen` (D11a, F2) — jede Zahl gleich
    `len(liste(...))` ihres Filters; die drei jüngsten offenen Rückfragen an mich oder meine
    Rolle; ohne Treffer in `erledigt`
  - `::test_aufgaben_stufe_aus_fruehester_faelligkeit`
  - `::test_pruefhinweise_nach_art_und_jahresabschluss`
  - `::test_jahresabschluss_ab_letztem_monat_bis_sperre` (F12) — WJ = Kalenderjahr: 30.11. nein,
    01.12. ja, 15.01. des Folgejahres ja, nach `sperre_jahr` nein, 01.07. des Folgejahres nein
  - `::test_jahresabschluss_abweichendes_wj` — WJ 01.07.–30.06.: 01.06. ja
  - `::test_einrichtung_nur_mit_verwalten_und_befehlshinweis`
  - `::test_schluessel_fehlt_ohne_bankkonto` (F13) — `TresorError` genügt
  - `::test_freigabe_noetig_in_einrichtung_mit_bank_abrufen` (F13)
  - `::test_gesperrte_ohne_namen` (T17) — `Systemlage.gesperrte` ist `bool`; `gibt_gesperrte`
    stellt eine Abfrage
  - `::test_einstellungen_nicht_lesbar_teilansicht` (D21a, T9) — `EinstellungenNichtLesbar`
    beim Lesen: Prüfen und Bank bleiben, Fristen/Freigabe/Aufgaben fehlen,
    `einstellungen_lesbar=False`, kein „Alles erledigt“
  - `::test_begruessung_nur_ueberfaellig_und_heute` (F18)
  - `::test_keine_teure_rechnung`: `bereite_vor`, `summen_und_salden`, `fuehre_prueflaeufe_aus`
    per `monkeypatch` auf Fehler setzen; die Übersicht lädt trotzdem (A19)
  - `::test_als_dict_stabil` — Schlüssel und Typen für die CLI
- [x] *Tests* `tests/test_cli_uebersicht.py` (neu, `GITHUB_ACTIONS=true`):
  - `::test_json_aufbau_und_zahlen`
  - `::test_rolle_betrachter_ohne_hauptaktionen`
  - `::test_person_und_stichtag`
  - `::test_andere_gesellschaften_aus_der_registry`
  - `::test_andere_fehlende_datei_bleibt_fehlend` (T11) — SQLite-Datei einer anderen
    Gesellschaft fehlt: „nicht erreichbar“, und die Datei ist danach nicht angelegt
  - `::test_andere_ohne_rolle_nicht` (F9) — mit Systemdatenbank fehlt eine Gesellschaft ohne
    Rolle der Person; ohne Systemdatenbank gilt `--rolle`
  - `::test_einstellungen_nicht_lesbar_exit_0`
  - `::test_text_ausgabe_nennt_ziele`
- [x] **Umsetzung:**
  - Paket `uebersicht/` (D1–D6a, D11a, D16–D21a fachlich).
  - `db/repo_auth.py`: `gibt_gesperrte` (D18).
  - `api/geruest.py`: `zaehle_andere` als gemeinsame Kernfunktion für Web und CLI (D30); das
    Web stellt in Schritt 9 um.
  - `befehle/uebersicht.py` (D30).
  - `api/registry.py`: `registrierte_ziele` (ohne neuen Bereich; der folgt in Schritt 9).
  - Die Systemlage für das Web liest `api/seiten/start.py` in Schritt 12; die CLI liest sie
    hier.
- [x] Prüfblock mit beiden Dateien plus `tests/test_steuer_fristenliste.py`; `mypy src/`. Commit
  „Oberfläche P2: Fachfunktion uebersicht und accounti uebersicht“.

### Schritt 8 — Komponenten und Symbole für P2 auf `/muster` (AK51)

- [x] **Sprite:**
  - `scripts/symbole.py`: `clipboard-check` (Aufgaben) und `circle` (Status „neutral“) in
    `SYMBOLE`.
  - Sprite neu erzeugen aus dem Tarball (B15) in einem **eigenen, leeren Ordner** unter
    `$A/p2/lucide/`: `python scripts/symbole.py $A/p2/lucide/package --tarball
    …/lucide-static-1.55.0.tgz`.
  - `LIZENZ-lucide.txt` wird mit erzeugt.
  - *Test* `tests/test_symbole.py::test_sprite_budget_und_ids` (:103–106) von 36 auf **38**
    umgestellt.
- [x] **Makros und Klassen** (`api/vorlagen/_komponenten.html`, `accounti.css`), nach GD 4.2:
  - N1: `h1.begruessung`; die Regel `.mit-kopftitel #inhalt h1` (accounti.css:419) nimmt
    `:not(.begruessung)` an.
  - N3/N4: `karte(…, kennzahl=(zahl, satz, href))` und `karte(…, anzahl_ziel=href)` machen Zahl
    bzw. Anzahl zum Link (unterstrichen).
  - N5: `meldezeile(art, text)` mit `.meldezeile-ok`/`-warn`.
  - N7: `filterpillen(pillen)` als `nav` mit Links und `aria-current`; die Regel hängt an
    `.segment-pille`.
  - N8: `status("neutral", wort)` mit `circle`.
  - N9: `verlauf(eintraege)` als `ol.verlauf`.
  - Gesellschaftszeile (D15) mit `marke(klein=True)` und Formularknöpfen `.knopf-still`.
  - Handyregel `.karte-fuss .karte-aktion` unter 40rem (D2a, D25; F7).
- [x] *Tests:*
  - `tests/test_api_muster.py` (erweitert): `::test_p2_bausteine_auf_der_musterseite` — jedes
    neue Makro hell und dunkel; dazu eine Karte mit Navigationslink und eine mit Knopf.
  - `tests/test_api_vorlagen.py` bleibt grün (kein `style=`, kein Inline-Skript).
  - `tests/test_design_token.py::test_css_budget`.
- [x] Prüfblock; CSS-Größe notieren. Commit „Oberfläche P2: Bausteine Begrüßung, Meldezeile,
  Filterpillen, Verlauf, Status neutral“.

### Schritt 9 — Registry: Steuern, Aufgaben, Freigaben-Zähler mit USt-VA (A1, A2, A4, AK44, AK47)

- [x] *Tests* `tests/test_api_navigation.py`:
  - **umgestellt (Plan P2, Schritt 9):** In `STUBS` (:25–42) entfällt der Stub `/steuern`, der
    echte Punkt ist `/steuern/fristen`. `OHNE_FREIGABE`/`MIT_FREIGABE` (:41–42) werden
    `["/", "/pruefen", "/belege", "/steuern/fristen", "/auswertungen", "/aufgaben"]` bzw. mit
    `/freigaben` vor `/aufgaben`.
  - neu `::test_ak44_steuern_und_aufgaben_je_rolle` — Reihenfolge A1/Skizze 8; Aufgaben nicht
    in `unten`
  - neu `::test_aufgaben_auf_menue_in_der_gruppe_bereiche`
  - neu `::test_freigaben_zaehler_mit_ustva`: ein Lauf im Entwurf und ein vorbereiteter Zeitraum
    ergeben 2; gleich der Anzahl der Karten (Schritt 13 prüft die Seite)
  - neu `::test_zaehler_fuer_liest_einstellungen_der_gesellschaft` — Periodenwert aus der
    Datenbank-Version, nicht aus der Datei
  - neu `::test_zaehler_fuer_fehler_laesst_nur_den_zaehler_weg`
  - neu `::test_haengender_schnappschuss_laesst_nur_freigaben_weg` (T5) — `zaehlquelle` hängt
    länger als `FRIST`: Prüfen-Zahl und Aufgaben-Zahl sind da, die Freigaben-Zahl fehlt, die
    Gesellschaft ist nicht „nicht erreichbar“
  - neu `::test_zaehler_ohne_mit_quelle_liest_nicht_still_die_datei` (T5) — ein Zähler, der
    ohne `mit_quelle` Einstellungen liest, scheitert (`EinstellungsquelleFehlt`), nur seine
    Zahl fehlt
  - neu `::test_zaehler_mit_kontext_zuletzt`
  - neu `::test_schalter_an_alte_freigabe_zaehlt` (T1) — Zähler gleich Einträgen auf
    `/freigaben`
  - neu `::test_aufgaben_zaehler_alle_aktiven`
  - **umgestellt (Plan P2, Schritt 9):** `::test_bereich_ohne_seite_entfaellt` (:106–116)
    erwartet `["/", "/pruefen", "/steuern/fristen", "/freigaben", "/aufgaben"]` (T14).
- [x] *Tests* `tests/test_api_lesezugriff.py` (erweitert, T5):
  - `::test_teilergebnis_bei_fristablauf` — zwei Zähler, der zweite hängt: Ergebnis enthält
    den ersten
  - `::test_frist_bei_haengender_verbindung` (:90–115) bleibt unverändert grün (einziger
    Zähler hängt → `None`)
- [x] *Tests* `tests/test_api_hilfe.py`:
  - **umgestellt:** `::test_jeder_bereich_hat_eine_hilfeseite` (:43–55) erwartet
    `{UEBERSICHT, PRUEFEN, STEUERN, FREIGABEN, AUFGABEN}`.
  - Die Hilfetexte selbst folgen in Schritt 14; hier reicht ein Eintrag je Thema mit einem
    Abschnitt, damit `fehlende_hilfe` grün bleibt.
- [x] *Tests* `tests/test_api_gesellschaften.py`:
  - neu `::test_zaehler_anderer_gesellschaft_mit_eigenen_einstellungen` — zwei Gesellschaften
    mit verschiedenem Voranmeldungszeitraum
- [x] *Tests* Aufgabe Nr. 1 für die Matrix (T7):
  - `tests/test_api_rechte_matrix.py::fachdaten` (:105–129) legt eine aktive Aufgabe Nr. 1 der
    Art `rueckfrage` (ohne Begründungspflicht) an. Damit prüfen die POSTs auf `/aufgaben/1/…`
    mehr als 404.
  - `tests/browserprobe_welt.py`: `_bestand` legt dieselbe Aufgabe an, `_pfad` (:123–131)
    ersetzt `{nr}` durch 1.
  - `tests/test_api_bestand_design.py` kommt in den Prüfblock dieses Schritts, denn die neuen
    GET-Routen fallen sofort unter `test_alle_seiten_im_querschnitt` (:434–439) und `html_von`
    (200 verlangt, :157–161).
- [x] **Umsetzung:**
  - `Bereich.AUFGABEN` (`api/registry.py:29–41`), `Zaehlkontext`, `Navigationspunkt.zaehler_fuer`.
  - `zaehlfunktionen(…, kontext)` (`api/geruest.py:221–228`), Zähler mit Kontext zuletzt;
    `geruest()` und `gesellschaften_mit_zaehlern` reichen den Kontext durch, letztere über
    `zaehle_andere` (Schritt 7).
  - `api/dienste.py`: `zaehlquelle`, `ZAEHLER_QUELLE_WARTEN = 1` (D14).
  - `api/lesezugriff.py`: `zaehle` mit `neuer_stand(web=True)` und Teilergebnissen (D14).
  - `api/seiten/freigaben.py`: `NAVIGATION` (:58) mit `zaehler_fuer=freigaben_zaehler`;
    `laeufe_im_entwurf` (:52) bleibt der `zaehler` ohne Kontext.
  - `api/seiten/steuern.py` (nur `NAVIGATION`; die Route folgt in Schritt 10) und
    `api/seiten/aufgaben.py` (nur `NAVIGATION` und Zähler; die Routen folgen in Schritt 11).
    Damit `test_bereich_ohne_seite_entfaellt` (:106) stimmt, legt dieser Schritt beide GET-Routen
    mit dem Leerzustand an; die Inhalte folgen in 10/11.
  - Diese Routen kommen in `SEITEN`, `HTMX_FORMEN` und `UMGESTELLT`.
  - `Hilfethema.AUFGABEN` (`api/hilfe_inhalt.py:38–52`).
- [x] Prüfblock mit `tests/test_api_navigation.py tests/test_api_hilfe.py
  tests/test_api_gesellschaften.py tests/test_api_geruest.py tests/test_api_lesezugriff.py
  tests/test_api_rechte_matrix.py tests/test_api_vollstaendigkeit.py
  tests/test_api_bestand_design.py`; `mypy src/`. Commit
  „Oberfläche P2: Bereiche Steuern und Aufgaben, Freigaben zählt USt-VA“.

### Schritt 10 — Seite `/steuern/fristen` (A120, AK64, AK46, AK54)

- [x] *Tests* `tests/test_api_fristen.py` (neu; `webwelt` mit Uhr 01.12.2026, Elster-Abschnitt
  mit Dauerfrist 2026 und Periodenwert 2027 „quartal“ in der Einstellungen-Datenbank):
  - `::test_ak64_seite_gleich_cli`: Art, Zeitraum, Datum, Stand aus dem HTML (`th scope="row"`
    und Zellen mit `data-label`) gleich `accounti fristen --monate 12 --ab 2026-12-01 --json`;
    darin Dezember 2026 → 10.02.2027 und 2027-Q1 → 12.04.2027.
  - `::test_vorbereitet_und_eine_von_zwei_verlinken_freigaben`
  - `::test_ohne_meldeweg_meldezeile_und_neutral` (D6b, F3)
  - `::test_englisch_ohne_deutsche_fristart` (F19) — mit `en` kein „Zusammenfassende“, kein
    „Samstag“
  - `::test_verschiebung_mit_grund` — „gesetzlich 10.04. · Samstag“
  - `::test_ueberfaellig_oben_mit_wort_und_status_fehler`
  - `::test_leer_ein_satz_und_ein_link` (AK54) — `leer()` mit `/hilfe/steuern`
  - `::test_betrachter_liest_ohne_knopf`
  - `::test_ein_h1_und_brotkrumen` (AK46)
  - `::test_fragment_mit_hx_request` (A115)
- [x] **Umsetzung:**
  - `api/seiten/steuern.py`: `GET /steuern/fristen` mit `erfordert(Recht.LESEN)`.
    `fristwerte` und `fristenliste` laufen über `run_in_threadpool` (der Stand ist gebunden,
    `api/einstellungsstand.py:1–16`); `heute = dienste.uhr().date()`.
  - Vorlage `steuern_fristen.html` mit `tabelle()` (caption „Steuerfristen der nächsten 12
    Monate“), Kartenform unter 64rem, `status(…)`, Filter `zeitraum` (D28), `FRISTART_TEXT`
    (D28), Meldezeile ohne Meldeweg (D6b) und Fußtext.
  - Listen nachtragen: `LEERE_LISTEN["/steuern/fristen"]`.
- [x] Prüfblock mit `tests/test_api_fristen.py tests/test_api_bestand_design.py
  tests/test_api_vollstaendigkeit.py`. Commit „Oberfläche P2: Fristenliste /steuern/fristen“.

### Schritt 11 — `/aufgaben` mit Filtern, Detail und Aktionen (A10, AK62)

- [x] *Tests* `tests/test_api_aufgaben.py` (neu; Aufgaben über die Fachfunktionen, Personen per
  `webwelt`, `aufgaben.rollen` in der Konfiguration):
  - `::test_ak62_filter_gleich_cli[an-mich|an-meine-rolle|unzugewiesen|alle|ueberfaellig]` —
    Nummern aus dem HTML gleich `accounti aufgaben liste --filter F --person jan --stichtag …
    --json`
  - `::test_art_filter_gleich_cli`
  - `::test_ak62_erledigen_wie_cli` — Zustand nach Browser = Zustand nach `aufgaben erledigen NR
    --text … --von jan` in einer Zwillingsdatenbank: Status, `erledigt_von`, Kommentar
  - `::test_ak62_mir_zuweisen_wie_cli` — `aufgaben zuweisen NR --an jan`
  - `::test_ak62_kommentieren_wie_cli` — `aufgaben kommentieren NR --text …`
  - `::test_ak62_ohne_recht_403` — betrachter; 403 nennt die fehlende Rolle (AK48)
  - `::test_veraltete_version_409_ohne_aenderung` — Titel „Inzwischen geändert“
  - `::test_begruendung_fehlt_422_mit_fehlerliste` — `beleg_fehlt`, A108
  - `::test_leerer_kommentar_422`
  - `::test_schon_erledigt_409`
  - `::test_nr_nicht_ascii_oder_zu_gross_404` (T8) — `/aufgaben/abc`, `/aufgaben/２`,
    `/aufgaben/99999999999999999999`, ID-Präfix: je 404, kein 500, für GET und POST
  - `::test_beleg_fehlt_erledigen_nur_mit_buchen` (T18) — Rolle `freigeber` bekommt 403 mit
    der fehlenden Rolle; `buchhalter` darf
  - `::test_mir_zuweisen_ignoriert_fremdes_an` (T18) — POST mit `an=chefin` weist `jan` zu
  - `::test_objektlinks_buchung_beleg_lauf_sonst_text`
  - `::test_filterpillen_mit_zahl_und_aria_current`
  - `::test_leer_je_filter` (AK54)
  - `::test_detail_verlauf_und_formulare_nur_mit_recht`
  - `::test_htmx_fragment_und_ohne_js_303` (A115, AK23-Muster)
  - `::test_stiller_link_freigaben_nur_mit_freigaberecht` (LA1)
- [x] **Umsetzung:**
  - `api/seiten/aufgaben.py`: GET-Liste, GET-Detail, drei POSTs nach D11, D11b und D12.
  - Der Schreibweg läuft über `run_in_threadpool` mit `geprueft_als(a.benutzer.name)` (Muster
    `api/seiten/freigaben.py:228–233`).
  - Vorlagen `aufgaben.html` und `aufgabe.html`; `ART_TEXT` für die Arten.
  - Listen:
    - `SEITEN`: GET mit `LESEN`, die drei POSTs mit `EinesVon(frozenset(Recht) - {Recht.LESEN})`.
    - `GLEICHLAUF`: je POST der Testname oben.
    - `HTMX_FORMEN`: `("fragment", "Detail der Aufgabe; ohne htmx 303")`.
    - `UMGESTELLT`: `/aufgaben/{nr}`.
    - `LEERE_LISTEN["/aufgaben"]`: `["/aufgaben", "/aufgaben?filter=an-mich"]`.
  - `tests/test_api_rechte_matrix.py::anfrage` (:159–203) füllt `text` und `version` für
    `/aufgaben/{nr}/…`. Aufgabe Nr. 1 gibt es seit Schritt 9 (T7). Die Matrix verlangt bei
    Recht weiter nur „nicht 401/403“. `version` kommt aus der Fachdatenbank, damit die erste
    erlaubte Anfrage wirklich schreibt und nicht schon an der Version scheitert.
- [x] Prüfblock mit `tests/test_api_aufgaben.py tests/test_api_rechte_matrix.py
  tests/test_api_vollstaendigkeit.py tests/test_api_bestand_design.py tests/test_cli_aufgaben.py`;
  `mypy src/`. Commit „Oberfläche P2: Aufgabenliste im Browser“.

### Schritt 12 — Übersicht `/` (A12–A21, AK9–AK12, AK63)

- [x] *Tests* `tests/test_api_uebersicht.py` (neu):
  - `::test_ak9_rollen_matrix_auf_der_seite` — wie Schritt 7, im HTML: Knöpfe und Karten je Rolle
  - `::test_ak10_jede_zahl_ist_link_mit_gleicher_liste`: jedes `<a>` mit Zahl (Anzahl,
    Kennzahl, Zeilen-Zahl, A17-Knopf) öffnen. Die Zielliste hat genau so viele Einträge:
    - `/pruefen` (Ansicht Offen);
    - `/aufgaben?filter=…`;
    - `/freigaben` (Karten);
    - `/aufgaben?filter=alle&art=…`.
  - `::test_ak10_ohne_auswertungen_fehlen_karten_mit_test_registry_erscheinen_sie` (D3)
  - `::test_ak63_reihenfolge_erledigt_und_alles_erledigt`: Testdaten mit überfälliger ZM
    (`elster.zm_zeitraum`), offenen Prüfungen, ohne Aufgaben. Fristen steht vor Prüfen,
    „Aufgaben“ in der Erledigt-Zeile. Danach alles erledigen: „Alles erledigt“ mit dem
    Zeitpunkt des letzten Bankabrufs.
  - `::test_ak63_andere_gesellschaften_mit_und_ohne_rolle`
  - `::test_ak63_betraege_verborgen` (T16) — Test-Registry mit `/auswertungen`, Lauf, Freigabe
    mit Zahllast: Jeder formatierte Betrag der Testdaten (über `i18n.betrag` erzeugt) kommt in
    der **ganzen** Antwort von `GET /` nicht vor, auch nicht in Attributen. Das gilt mit und
    ohne `HX-Request`. Stattdessen steht „•••“ da.
  - `::test_zahllast_laut_freigabe_gleich_freigaben_seite` (F5, AK10) — nach einer Spätbuchung
    zeigen Übersicht und `/freigaben` dieselbe Zahl mit „laut Freigabe vom …“
  - `::test_einstellungen_nicht_lesbar_seite_200_mit_meldezeile` (D21a, T9) — Einstellungen-DB
    mit unlesbarer Version: 200, Meldezeile ohne Ursache, Prüfen-Karte da, kein „Alles erledigt“;
    `/freigaben` bleibt 500
  - `::test_kein_benutzername_gesperrter_im_html` (T17)
  - `::test_hauptaktion_link_und_knopf` (D2a, F7) — Fristen/Aufgaben mit `a.karte-aktion`,
    Wartet auf Freigabe mit `.knopf`; betrachter ohne `.knopf` in Karten
  - `::test_schalter_betraege_verbergen_post_und_zurueck` — POST `/konto/vorlieben` mit nur
    `betraege_verbergen`, andere Vorlieben unverändert (B10)
  - `::test_wechsel_mit_weiter_fuehrt_auf_die_liste` (D15) und
    `::test_wechsel_weiter_nur_sicheres_ziel` (fremde URL ergibt `/`)
  - `::test_begruessung_nach_tageszeit_und_datum` — Uhr 09:00, 14:00, 20:00; ohne Anzeigenamen
    „Hallo“
  - `::test_uhr_der_dienste_statt_date_today` (B3)
  - `::test_fragment_mit_hx_request`
  - `::test_ak14_cli_json_gleich_seite`: dieselbe Person und Rolle, `accounti uebersicht --json
    --rolle … --person … --stichtag …`. Alle Zahlen mit Ziel gleich den Links der Seite; die
    Kartenreihenfolge ist gleich.
- [x] *Tests* (umgestellt, Plan P2, Schritt 12):
  - `tests/test_api_app.py::test_uebersicht_im_design` (:113–144) wird zu
    `::test_uebersicht_karten_im_design`: `.layout-karten`, `karte(ebene=3)`, Erledigt-Zeile
    statt vier Zahlen.
  - `tests/test_api_gesellschaften.py::test_akzeptanz_5_wechsel_aendert_alle_ansichten` (:36–72):
    Merkmal auf `/` ist die Lauf-Summe der Karte „Wartet auf Freigabe“ (Testperson mit
    Freigaberecht) bzw. die Prüfen-Zahl.
  - `tests/test_api_bestand_design.py`: `LEERE_LISTEN["/"]` und, falls nötig, `HAUPTAKTION["/"]`
    („Prüfen starten“ für buchhalter).
  - `tests/test_betrieb_protokoll.py::test_geruest_ohne_personenbezug` (:763) bekommt `/` mit
    Marker im Namen eines Zahlungsempfängers und einer Aufgabe (AK59).
- [x] **Umsetzung:**
  - `api/seiten/start.py`:
    - `kennzahlen` entfällt.
    - `start` lädt in **einem** `run_in_threadpool` `lade_uebersichtseinstellungen`,
      `lade_uebersicht`, `Systemlage` (Systemdatenbank; `abweichungen` nur mit `VERWALTEN`) und
      `registrierte_ziele` (aus `app.state`). `EinstellungenNichtLesbar` und
      `EinstellungsquelleFehlt` fängt `lade_uebersicht` je Karte (D21a); die Ursache geht ins
      Log.
    - Parallel dazu `gesellschaften_mit_zaehlern` (A17).
    - Dann `seite(…, teil="inhalt")`.
  - Vorlage `start.html`: Abschnitte wie in „Seitenstruktur“. Karten mit `karte(ebene=3)`,
    Einträge als `.karte-liste`, Beträge über `betrag` bzw. „•••“.
  - POST `/gesellschaft` + `weiter`.
  - Listen: `HTMX_FORMEN[("GET", "/")]` und `[("POST", "/gesellschaft")]`.
- [x] Prüfblock mit `tests/test_api_uebersicht.py tests/test_api_app.py
  tests/test_api_gesellschaften.py tests/test_api_bestand_design.py tests/test_api_konto.py
  tests/test_betrieb_protokoll.py tests/test_api_vollstaendigkeit.py`; `mypy src/`. Commit
  „Oberfläche P2: Übersicht mit Karten nach Dringlichkeit“.

### Schritt 13 — `/freigaben` für unterwegs (A126, AK101, A125)

- [x] *Tests* `tests/test_api_freigaben_unterwegs.py` (neu):
  - `::test_lauf_karte_mit_angaben_und_aufklapper` — Nummer, Ausführung, Anzahl, Summe,
    angelegt von, Stand; Zahlungen im `<details>`
  - `::test_ustva_karten_aus_der_fristenliste` — vorbereitete und „1 von 2“-Zeiträume, keine
    übermittelten
  - `::test_hoechstens_zwei_karten_mit_werten_rest_als_zeilen` (T2) — vier bereite Zeiträume:
    zwei Karten mit Werten, zwei Zeilen mit Link `?zeitraum=`; Anzahl Einträge = 4 = Zähler
  - `::test_zeitraum_parameter_hat_vorrang` — `?zeitraum=` eines dritten Zeitraums wird erste
    Karte mit Werten
  - `::test_ustva_karte_werte_gleich_cli_json` — Kz-Werte, Befunde, `werte_hash` gleich
    `accounti ustva --stichtag 2026-10-20 --period P --json` (T10; Testuhr des Webs)
  - `::test_pruefregel_warnung_auf_karte_und_in_cli_json` (T3) — eine Prüfregel mit Fehler:
    Warnung auf der Karte und in der CLI, Formular bleibt
  - `::test_freigegeben_nicht_uebermittelt_abschnitt` (T4, F5) — Zeile mit Zahllast „laut
    Freigabe vom …“ und Befehl `ustva uebermitteln`; nicht gezählt
  - `::test_werte_geaendert_nach_freigabe_neu_freigeben` (T4) — nach Freigabe eine Buchung:
    Meldezeile „Werte geändert — neu freigeben“ mit Formular
  - `::test_eine_von_zwei_mit_geaenderten_werten_zeigt_erste_zahllast` (F5)
  - `::test_schalter_an_alte_freigabe_ohne_vermerk_bereit` (T1, F4) — Karte mit Formular,
    Stand vorbereitet
  - `::test_ohne_meldeweg_keine_karte` (D6b)
  - `::test_anderer_zeitraum_per_auswahl` — GET `?zeitraum=`; ungültig 422 mit Fehlerliste
  - `::test_werte_geaendert_409_ohne_freigabe_und_ohne_codeverbrauch`: eine Buchung zwischen
    Anzeige und Absenden → 409 mit Titel „Inzwischen geändert“ (T15). Keine Zeile in
    `steuermeldung_freigaben`; der Wiederherstellungscode ist unverbraucht.
  - `::test_werte_geaendert_nach_code_409_code_verbraucht` (T15) — Buchung zwischen Probe unter
    der Sperre und Schreiben (per `monkeypatch` auf `bestaetige_einmalcode`): 409, keine
    Freigabe, Code verbraucht, Meldung „neu laden und mit neuem Code freigeben“
  - `::test_post_proben_ohne_pruefregeln_schreiben_mit` (T2) — Zähler auf `pruef_befunde`:
    genau ein Aufruf je erfolgreichem POST; gespeicherte `hinweise` gleich CLI
  - `::test_gleichlauf_ustva_freigabe_browser_und_cli` — derselbe Eintrag (Art, Zeitraum,
    `inhalt_hash`, `werte`) über Browser und `accounti ustva freigeben`
  - `::test_vier_augen_wartet_auf_zweite_person_mit_namen` (Lauf und USt-VA)
  - `::test_wer_schon_freigab_sieht_kein_formular`
  - `::test_betrachter_und_buchhalter_nur_lesbar` — `hinweis` mit `RECHT_TEXT`, kein Codefeld
  - `::test_dauerfrist_nur_anzeige_mit_befehl`
  - `::test_befund_fehler_sperrt_formular` (T3) — über `?zeitraum=` des laufenden Monats:
    Befund `zeitraum_laufend`, kein Formular
  - `::test_anzahl_eintraege_gleich_zaehler` (D14) — Karten plus Listenzeilen
  - `::test_leer` (AK54, Bestand `freigaben.html:28`)
- [x] *Tests* (umgestellt, Plan P2, Schritt 13): POSTs auf `/freigaben/ustva` senden
  `werte_hash`. Neue Hilfe `werte_hash(client, zeitraum)` in `tests/api_hilfe.py`, Muster
  `freigabe_hash` :133–142. Betroffen (grep):
  - `tests/test_api_fehlerseiten.py`, `tests/test_api_htmx.py`;
  - `tests/test_api_einstellungsstand.py`, `tests/test_api_geruest.py`;
  - `tests/test_api_web_nachpruefung.py`, `tests/test_api_sprache.py`;
  - `tests/test_elster_vier_augen.py`, `tests/test_elster_vier_augen_schalter.py`;
  - `tests/test_api_rechte_matrix.py::anfrage` (64 × „0“, erlaubte Rollen bekommen 409).
  - `tests/test_api_bestand_design.py::HAUPTAKTION["/freigaben"]` → `["Zahlungslauf freigeben",
    "Voranmeldung freigeben"]`.
  - `GLEICHLAUF[("POST", "/freigaben/ustva")]` → Testname oben statt `Bestand(PLAN_10A)`.
  - Die Regex von `freigabe_hash` (`tests/api_hilfe.py:136–141`) setzt voraus, dass
    `freigabe_hash` im Formular nach `action` steht; die neue Vorlage hält diese Reihenfolge.
- [x] **Umsetzung:**
  - `api/seiten/freigaben.py`:
    - `uebersicht` (:72) mit `fristwerte` (einmal), `fristenliste` (Geschichte einmal je Art),
      `vorbereitungen` für höchstens zwei Zeiträume, `stand_der_freigaben_fuer` für alle Läufe,
      `?zeitraum=` (D22).
    - `_ustva_freigeben` (:235) mit `lade_vorbereitung`: Proben mit `pruefregeln=False`, das
      Schreiben mit Prüfregeln; Hash-Abgleich in der Probe; `gib_frei(gesehen=)`;
      `InhaltGeaendertError` → `Seitenfehler(409, titel="Inzwischen geändert")` (D9).
    - `date.today()` (:162) → `dienste.uhr().date()`.
  - Vorlage `freigaben.html` nach D22; Kopfkommentar :1–3 aktualisieren.
- [x] Prüfblock mit der neuen Datei und allen umgestellten; `mypy src/`. Commit „Oberfläche P2:
  Freigaben unterwegs – Karten, Werte, Zeitraum wählen, gesehener Inhalt“.

### Schritt 14 — Hilfe und Übersetzungen (AK47, AK57, A112, A119)

- [x] **Hilfe** `api/hilfe_inhalt.py`:
  - `UEBERSICHT` neu geschrieben: Karten, Dringlichkeit, Erledigt mit „nächste Frist“,
    andere Gesellschaften, Beträge verbergen (nur strukturierte Beträge, Freitexte bleiben;
    F20), Jahresabschluss (ab dem letzten Monat, bis zur Sperre, längstens sechs Monate),
    „Einstellungen nicht lesbar“ (D21a). Der Abschnitt `offene-posten` (:101–107) entfällt oder
    verweist auf 10b-2.
  - `STEUERN`:
    - Fristenliste, Stand, ZM/OSS im Portal, § 108 Abs. 3 AO.
    - Meldeweg: Stand und „überfällig“ erst ab der ersten Freigabe über accounti (D6b, F3).
    - Periodenwerte gelten fort: Steht ein Wert nur für 2026, gilt er auch 2027 (F6).
    - ZM-Zeitraum nur eintragen, wenn EU-Umsätze anfallen; eine Nullmeldung gibt es nicht
      (F16).
    - Den Dauerfrist-Antrag von Quartalszahlern zeigt die Liste nicht (F17).
    - Fristarten auf Englisch, Feiertagsnamen bleiben deutsch (F19).
  - `AUFGABEN`: Filter, „an meine Rolle“ = `aufgaben.rollen`, Rechte, „Beleg fehlt“ erledigen nur
    mit Buchen oder Buchungsfreigabe (D12).
  - `FREIGABEN` ergänzt:
    - USt-VA-Karten (höchstens zwei mit Werten), gesehener Inhalt, „1 von 2“, Dauerfrist per
      CLI;
    - „Freigegeben, noch nicht übermittelt“ und „Werte geändert — neu freigeben“ (T4, F5);
    - Vier-Augen: Nach dem Einschalten zählen alte Freigaben ohne Vermerk nicht (T1);
    - 409 nach dem Code: Der Code ist verbraucht, neu laden (T15);
    - „gesehen“ deckt die Werte, nicht die Befunde: Kommt zwischen Anzeige und Absenden eine
      Warnung hinzu, steht sie trotzdem in den `hinweise` der Freigabe (F21).
    - Ist die Fachkonfiguration ungültig, fehlt nur der Abschnitt USt-VA („Einstellungen
      nicht lesbar“), Zahlungsläufe bleiben freigebbar; unlesbare Einstellungen: 500 (W76).
    - Ohne Zahlungslauf steht die USt-VA oben (W78); ältere bereite Zeiträume als 24 Monate
      öffnen ihre Zeile, die Auswahl zeigt sie nicht (W77).

    `test_abschnitt_zahlungslauf` (`tests/test_api_hilfe.py:159`) bleibt.
- [x] **i18n:**
  - Alle neuen msgids in `i18n/en.yaml`.
  - Verwaiste aus `start.html` entfernen (`tests/test_i18n_katalog.py:83`).
  - Begriffe aus Anhang B prüfen (`::test_begriffe_aus_anhang_b_im_katalog`, :155).
- [x] *Tests:*
  - `tests/test_api_hilfe.py` (neu `::test_hilfe_steuern_und_aufgaben_abschnitte`,
    `::test_jede_p2_seite_verlinkt_ihre_hilfe`);
  - `tests/test_i18n_katalog.py`;
  - `tests/test_api_sprache.py::test_p2_seiten_englisch` (neu: `/`, `/steuern/fristen`,
    `/aufgaben`, `/freigaben` mit `en` ohne deutsche Reste außer Fachbegriffen,
    `::test_fachbegriffe_bleiben_deutsch` :109). Fristarten über `FRISTART_TEXT` (F19).
- [x] Prüfblock. Commit „Oberfläche P2: Hilfe und Übersetzungen“.

### Schritt 15 — Querschnitt A102–A119 als Tests

- [x] Für jede neue oder umgebaute Seite (`/`, `/steuern/fristen`, `/aufgaben`, `/aufgaben/{nr}`,
  `/freigaben`) laufen die vorhandenen Querschnittstests ohne Sonderfall. Wo eine Liste fehlt, wird
  sie ergänzt:
  - `tests/test_api_bestand_design.py` (`UMGESTELLT`, `LEERE_LISTEN`, `HAUPTAKTION`, `CODESEITEN`
    unverändert);
  - `tests/test_api_vorlagen.py` (Vorlagen-Scan: kein `style=`, kein Inline-Skript, kein `on…=`;
    AK5);
  - `tests/test_api_rechte_matrix.py` (A114, AK58: jede Route, CSRF-403, `MIT_EINMALCODE`
    unverändert);
  - `tests/test_api_vollstaendigkeit.py` (A113/A115: `::test_htmx_formen_wirken`);
  - `tests/test_api_fehlerseiten.py` (AK48: 403/404/409/422 der neuen Routen als Fragment mit
    htmx).
- [x] Neu `tests/test_api_p2_querschnitt.py`:
  - `::test_formulare_mit_label_und_fehlerliste` (A108): Kommentarfeld, Begründung,
    Zeitraumauswahl mit `<label for>`; 422 mit `role="alert"`-Fehlerliste.
  - `::test_tabellen_mit_caption_und_rollen` (A111): Fristen, Aufgaben, Kennziffern,
    Zahlungsliste.
  - `::test_hauptaktion_44px_regel` (F7): CSS-Regeln für `.karte-fuss .knopf` **und**
    `.karte-fuss .karte-aktion` unter 40rem: je `width:100%` und `min-height` ≥ 2.75rem (A21;
    gemessen in Schritt 17).
  - `::test_fehlerwege_aufgaben_ohne_500` (D11b): alle Fehlerwege der Aufgaben-Routen als
    Fragment mit htmx und als Seite ohne htmx.
  - `::test_keine_neue_abhaengigkeit` (A117, AK60): `pyproject.toml` und `package.json` der
    Browserprobe unverändert gegen `main`.
  - `::test_keine_migration` (A118): Alembic-Kopf wie in Schritt 0.
  - `::test_protokoll_ohne_personenbezug_p2` (A116, AK59): Marker in IBAN, Empfängername,
    Aufgabentitel, Kommentar. Nach allen P2-Routen ist kein Marker im Log.
- [x] Prüfblock mit den genannten Dateien. Commit „Oberfläche P2: Querschnittstests“.

### Schritt 16 — Leistung AK13 (A19)

- [x] `tests/test_uebersicht_last.py::test_ak13_serverzeit_p95` (Marker `last`, D26):
  - Testdatenbank: 50 000 Buchungen, davon 2 000 zur Prüfung; 5 000 Belege, 300 Aufgaben,
    3 Bankkonten, 24 USt-VA-Freigaben. Erzeugt per `insert().execute(many)` in SQLite unter
    `--basetemp`.
  - Angemeldet als Person mit allen Rollen: 20 Aufrufe von `GET /` mit dem `TestClient`.
    Gemessen wird die Serverzeit (Middleware-Zeitstempel oder `time.perf_counter` um den
    Aufruf), p95 ≤ 300 ms.
  - Lastdaten zusätzlich: **echte** Übermittlungen mit vollem `datensatz`-XML für 24 Monate,
    zwei Läufe im Entwurf mit je 50 Zahlungen und Protokoll (T6, T12).
  - Dazu `::test_ak13_fristen_und_freigaben_zaehler` (T6): der Zähler aus D14 über
    `zaehle` auf einer **beliebigen** Seite (`/pruefen`), Serverzeit p95 ≤ 100 ms; die Quelle
    `zaehlquelle` ist darin enthalten.
  - Neu `::test_freigaben_get_p95` (T2): `GET /freigaben` mit zwei bereiten Zeiträumen und
    zwei Läufen, 20 Aufrufe, Ziel p95 ≤ 1 000 ms (Q25). Liegt der Wert darüber, gilt der
    Rückfall: Prüfregeln nur für die erste Karte, die zweite ohne (Befunde der Prüfregeln
    dann mit Link „mit Prüfregeln ansehen“ auf `?zeitraum=`).
    *Umgesetzt nach Prüfung D (D-1, W97):* erweiterter Rückfall — keine Karte rechnet die
    Prüfregeln beim Öffnen, jede lädt sie nach; das Ziel bleibt verfehlt (3,2 s), N2/Q34.
  - Neu `::test_post_ustva_serverzeit` — ein POST mit gültigem Code, gemessen, im PR genannt.
  - Neu `::test_abweichungen_kosten` (T17): `abweichungen(pfad)` als verwalter, p95 notiert;
    über 30 ms gilt der 60-s-Puffer aus D18.
- [x] `pyproject.toml`: `markers = ["last: Lasttest (AK13), nur mit ACCOUNTI_TEST_LAST=1"]`;
  `tests/conftest.py` mit `pytest_collection_modifyitems` (überspringen ohne Variable).
- [x] Lauf: `$A/schwer env PYTHONPATH=src ACCOUNTI_TEST_LAST=1 python -m pytest -q -p
  no:cacheprovider --basetemp=$A/p2/tmp/last tests/test_uebersicht_last.py`. Die Zahlen
  (p50/p95) kommen in den Plan, Abschnitt „Leistung“, und in den PR.
- [x] Liegt p95 über 300 ms, mit `cProfile` den Engpass suchen; erlaubt ist nur eine Änderung
  ohne Migration.
- [x] Commit „Oberfläche P2: Lasttest der Übersicht (AK13)“.

### Schritt 17 — Browserprobe, Handy und Bildvergleich (AK1, AK2, AK63, AK101)

- [x] **Welt:** `tests/browserprobe_welt.py` erweitern (Test
  `tests/test_browserprobe_welt.py::test_p2_welt`):
  - vorbereitete USt-VA (Buchungen im Vormonat, Elster-Abschnitt);
  - Zahlungslauf im Entwurf mit 12 Zahlungen und langen Verwendungszwecken;
  - Aufgaben aller Filter, Rückfrage;
  - Bankkonto mit altem Abruf;
  - zweite Gesellschaft mit Rolle;
  - ZM-Zeitraum gesetzt.
- [x] **Probe** über `begrenzt`, nur Chromium (Firefox läuft beim Nutzer, wie in P1):
  `node scripts/browserprobe/probe.mjs --welt …/probe.json --seiten
  /,/steuern/fristen,/aufgaben,/aufgaben/1,/freigaben --breiten 1440,390,320 --themen
  hell,dunkel --bilder --ablaeufe`. Geprüft wird:
  - AK1/A107: `scrollWidth` ≤ Breite, auch in der aufgeklappten Zahlungsliste.
  - AK2/A102: axe 0 Verstöße hell und dunkel, 1440 und 390.
  - AK101: 390 × 844 als `fritz` (freigeber). Zusammenfassung, Codefeld und „Zahlungslauf
    freigeben“ der ersten Karte liegen vollständig im ersten Bildschirm; der Knopf ist ≥ 44 px
    hoch und so breit wie der Karteninhalt.
    - Nach Prüfung C (C-3, W78) auch **ohne** Lauf (erste USt-VA-Karte) messen, beides mit
      grobem Zeiger (`hasTouch`, wie `probe.mjs`) und gegen die Oberkante der unteren Leiste.
      Stand 9eb654a…a0582be: mit Lauf und grobem Zeiger liegt der Knopf bei 742–786, also
      6 px unter der Leiste (780; feiner Zeiger 722–766) — N1, siehe „Prüfung des
      Abschnitts C“; gelöst in Schritt 17 (W92: Angaben als Paare, Knopf 622–666).
  - AK63 (Teil Handy): Hauptaktion jeder Karte auf `/` bei 390 px volle Breite, ≥ 44 px, für
    Knopf **und** Navigationslink (D2a, F7).
  - AK55/A106: Klickziele ≥ 24 px, mit grobem Zeiger 44 px; Filterpillen und Gesellschaftsknöpfe.
- [x] **Bildvergleich** `--vergleich scripts/browserprobe/ergebnisse/leinwand` gegen Main,
  Handy-Uebersicht, Aufgaben, Handy-Aufgaben, Freigaben, Handy-Freigaben, Handy-Mehr.
  - Die Bilder kommen in den PR.
  - Abweichungen nur mit Verweis auf LA1–LA31.
  - `/steuern/fristen` hat keine Fläche und ist vom Bildvergleich ausgenommen (LA30).
  - Kein Pixelvergleich als Abbruchgrund (S:1976–1977).
- [x] **AK43, Teil 1 — Tastatur auf dem Server** (F8; wie P1): ein Playwright-Ablauf in
  `--ablaeufe`, nur Tastatur (Tab, Umschalt+Tab, Enter, Leertaste, Escape), in der Welt:
  - eine Aufgabe erledigen, zuweisen, kommentieren;
  - einen Lauf freigeben (Einmalcode aus `probe.json`);
  - eine USt-VA freigeben;
  - „Beträge verbergen“;
  - die Gesellschaft über eine Zahl wechseln.

  Geprüft: jedes Ziel erreichbar, Fokus sichtbar (`:focus-visible`), keine Falle, Reihenfolge
  wie im Bild (seit Prüfung D, D-8, W99: Dokumentreihenfolge, kein positiver `tabindex`,
  Lesereihenfolge in `main`). Das Protokoll (Schritte, Fokusziele) kommt in den PR.
- [x] **AK43, Teil 2 — Bildschirmleser bei der Person** (F8): NVDA mit Firefox und VoiceOver auf
  iOS laufen nicht auf dem Server. Der PR enthält dafür eine Checkliste (dieselben Abläufe;
  Überschriften, Landmarken, Namen der Knöpfe, Ansage von 409/422 über `role="alert"`, Stand
  „1 von 2“) und vermerkt AK43 als **offen bis zur Handprüfung**. So hielt es auch P1.
- [x] **A43 ist etwas anderes** (Herkunft sichtbar, S:884; in P2 die Meldezeile „Abweichung
  Datei ↔ Datenbank“, D18). Fassung 1 vermischte A43 und AK43 (F8). Beide stehen jetzt getrennt
  in der Spec-Rückverfolgung. AK43 deckt für P2 Übersicht, Fristen, Aufgaben und Freigabe mit
  Code ab (S:1677–1679 nennt die Übersicht ausdrücklich).
- [x] Commit „Oberfläche P2: Browserprobe der P2-Seiten“ (nur die Welt und Skripte; keine Bilder
  im Repo, wie P1).

### Schritt 18 — Doku

- [x] **Handbuch** (`docs/handbuch/`):
  - `11-weboberflaeche.md`:
    - neue Abschnitte „Übersicht“, „Steuern: Fristen“, „Aufgaben“ nach „Aufbau und Navigation“
      (:69);
    - „Freigaben“ (:203–242) um Karten, Zeitraum wählen, gesehenen Inhalt und „1 von 2“;
    - „Handy und Tablet“ (:262) um Freigaben unterwegs;
    - „Geplant“ (:285) und „Grenzen“ (:305) nachführen.
  - `08-steuern.md`: Fristenliste mit Stand, `fristen --monate/--ab/--json`, `ustva freigeben
    --gesehen`, `werte_hash`, `elster.zm_zeitraum`.
  - `05-pruefen-und-freigeben.md`: `aufgaben liste --filter/--person/--json`, Rechte im Browser
    (D12).
  - `glossar.md`: „Meldestand“, „1 von 2 Freigaben“, „Abgabe im BZSt-Portal“, „Meldeweg über
    accounti“.
- [x] **`CHANGELOG.md`** (Abschnitt „Unreleased“):
  - neue Seiten und CLI-Optionen (`ustva --stichtag` nur lesend);
  - die Verhaltensänderung aus D8, berichtigt (T3): Der Browser zeigt die Warnungen und
    Hinweise der Prüfregeln wie die CLI und speichert sie mit der Freigabe; er sperrt nicht
    strenger;
  - `werte_hash` Pflicht im Formular;
  - `zaehle` liefert Teilergebnisse (D14).
- [x] **`docs/betrieb.md`:** neues Feld `elster.zm_zeitraum`; Lasttest-Schalter
  `ACCOUNTI_TEST_LAST`; der Freigaben-Zähler liest Einstellungen je Gesellschaft (D14).
  - **Zeitzone** (F24, B24): Der Server rechnet „heute“ und die Begrüßung in der Ortszeit des
    Prozesses. Im Container ohne `TZ` ist das UTC; zwischen 0 und 2 Uhr deutscher Zeit gilt
    dann noch der Vortag. Hinweis: `TZ=Europe/Berlin` in der Umgebung setzen (das Image muss
    `tzdata` enthalten). Eine Änderung an Dockerfile oder Compose gehört nicht zu P2 (Q27).
- [x] **README/Bauplan:** Stand P2.
- [x] **Spec-Nachtrag** (Text für den Orchestrator, im PR):
  - A126 „Karten in allen Breiten“ (D22);
  - A10 Rechte (D12);
  - A20 Signatur (D1);
  - ZM/OSS-Stand (D6);
  - A127 „Aufgaben ist Bereich nach Freigaben“ (D11);
  - A120 Untergrenze und Fenster der überfälligen Fristen (D6, F14);
  - A120/A13 Meldeweg über accounti (D6b, F3);
  - A13/A14 Fristen-Karte nur mit offenen Einträgen, „nächste Frist“ in Erledigt-Zeile und
    „Alles erledigt“ (D6a, F1);
  - A13 Ende des Jahresabschluss-Hinweises (D20, F12);
  - A13 Startseite ohne lesbare Einstellungen (D21a, T9).
- [x] *Test* `tests/test_spec_rueckverfolgung.py` und die Doku-Tests (`test_doku_*`) grün.
  Commit „Oberfläche P2: Doku“.

### Schritt 19 — Abschluss: Prüfläufe und gegnerische Prüfung

- [x] **Testliste abgleichen** (AK49): `--collect-only` erneut ausführen und mit
  `$A/p2/testliste-main.txt` vergleichen. *Ergebnis:* 6 914 Zeilen von `main`; es fehlt nur
  `tests/test_api_app.py::test_uebersicht_im_design` — umgestellt (Plan P2, Schritt 12).
  Nach der Gegenprüfung (7 381 Tests) tragen dazu die zwei Fälle von
  `tests/test_api_navigation.py::test_zaehler_fehler_laesst_nur_den_zaehler_weg` neue
  Kennungen — umgestellt mit SI-7, jetzt drei Fälle.
  - Jeder Test von `main` ist noch da oder steht mit „umgestellt (Plan P2, Schritt N)“ in der
    Liste im PR.
  - Kein Test fehlt still.
- [x] **Ganze Suite wie in CI**, ohne `-m`: in 5 Gruppen nacheinander über `schwer`,
  `GITHUB_ACTIONS=true`, `--basetemp` je Gruppe. Gruppen nach Dateinamen:
  1. `tests/test_a*`
  2. `tests/test_b*–test_e*`
  3. `tests/test_f*–test_o*`
  4. `tests/test_p*–test_s*`
  5. Rest

  Ergebnis (passed/skipped/failed) in den Plan. *Auf `bafcd33`: 7 321 passed, 60 skipped,
  0 failed, zusammen die 7 381 gesammelten Tests. Gruppen 1 und 2 geteilt, weil Gruppe 1 mit
  den neuen Dateien an die Grenze von 2,5 GB stieß (je Test nicht mehr Speicher als `main`).*
- [x] **PostgreSQL:** eigener Container `accounti-test-p2-pg` (`postgres:16-alpine`,
  `--memory 512m --cpus 1`, Port nur `127.0.0.1`).
  - Lauf über `schwer` mit `ACCOUNTI_TEST_PG=…`, `tests/pg_hilfe.py`.
  - Die PG-Tests der berührten Bereiche: Lesezugriff/Zähler mit `zaehler_fuer`,
    `meldestand`, `aufgaben.liste`, `/aufgaben`-POSTs. *Geschrieben und gegen PostgreSQL 16
    gelaufen mit SI-5 (Ergebnis unter „Prüfung des Codes“). Abschlusslauf auf `bafcd33`: alle
    20 Dateien mit PG-Tests, 699 passed, 0 skipped.*
  - Danach den Container entfernen.
- [x] **Docker-Handprobe**, eigenes Compose-Projekt `accounti-test-p2`, Speichergrenzen wie oben,
  schreibgeschütztes `config/`:
  - `/`, `/steuern/fristen`, `/aufgaben`, `/freigaben` im Browser öffnen;
  - eine Aufgabe erledigen;
  - USt-VA-Werte ansehen, aber **nicht** übermitteln; keine echten Bank- oder ELSTER-Wege.

  Danach `docker compose -p accounti-test-p2 down -v`.

  *Bestanden auf `bafcd33`* (Compose mit PostgreSQL, nur lesbares Abbild, `config/` `:ro`,
  512 MB je Container, Chromium): alle vier Seiten und zwei Hilfeseiten 200; Aufgabe erledigt;
  falscher Werte-Hash 409 ohne Codeverbrauch, der richtige mit demselben Code angenommen;
  danach „Freigegeben, noch nicht übermittelt“ und Stand „freigegeben“ in Browser und CLI;
  `--gesehen falsch` in der CLI Exit 1; Betrachter bei 390 px ohne Formulare; Protokoll ohne
  Ausnahme, Passwort oder Betrag; kein Neustart. Der Server belegt im Leerlauf rund 330 MB
  (Stand P4c ebenso); CLI-Befehle liefen darum in eigenen Containern.
- [x] **Lasttest** einmal mit Ergebnis (Schritt 16). `alembic heads` ist unverändert.
  *Auf `bafcd33`: 7 passed, 1 xfailed (`/freigaben`, Q34). `/` p95 108 ms, Zähler p95 28 ms,
  `abweichungen` p95 6,2 ms, `GET /freigaben` p50 2,9 s (max 3,3 s), Prüfregeln 12,5 s und
  12,1 s nacheinander, `POST /freigaben/ustva` 20,3 s. `alembic heads`: `7741b6c9930b`.*
- [x] **Gegnerische Prüfung** (ein frischer Prüfer ohne Vorwissen, gegen Plan, Spec und Diff):
  - Rechte je Rolle (AK9, A15); jede Zahl ein Link mit gleicher Liste (AK10).
  - Gleichlauf CLI ↔ Web (AK14, AK62, AK64, A126).
  - 409 ohne Codeverbrauch vor dem Code; nach dem Code 409 mit verbrauchtem Code (D9).
  - Zähler mit Einstellungen anderer Gesellschaften (keine Vermischung, fail-closed nur für die
    Zahl, Teilergebnisse).
  - Vier-Augen-Stand gleich `offene_freigabe` (D7).
  - Beträge verbergen serverseitig.
  - Keine Personendaten im Log.
  - CSS-Budget; keine Migration.

  Befunde und Umgang als Tabelle unter „Prüfbefunde und Umgang › Prüfung des Codes“ am Ende
  des Plans. Nachbesserung als
  eigene Commits; danach dieselben Prüfläufe für die berührten Gruppen.
- [ ] **PR** gegen `main`, Squash-Merge. Der PR-Text enthält:
  - die Spec-Rückverfolgung (Tabelle unten mit Testnamen bzw. Handprotokoll);
  - die Verhaltensänderungen (D8 berichtigt, D9 Pflichtfeld, D14 Teilergebnisse, D15
    `weiter`);
  - die Spec-Abweichungen (D1, D6, D6a, D6b, D11, D12, D20, D21a, D22) und Bilder;
  - die Leistungszahlen;
  - AK43 Teil 2 als offen mit Checkliste.

  Erst nach grüner CI mergen.

---

## Dateien

**Neu:**

| Datei | Schritt | Inhalt |
|---|---|---|
| `src/accounti/elster/meldestand.py` | 2 | `UebermittlungKurz`, `Meldegeschichte`, `lade_geschichte`, `MeldestandInfo`, `meldestand` (D7) |
| `src/accounti/steuer/fristenliste.py` | 2 | `Meldestand`, `Fristwerte`, `fristwerte`, `Fristeintrag`, `fristenliste`, `bereite_meldungen`, `freigegebene_meldungen`, `offene_fristen` (D6, D6a, D6b) |
| `src/accounti/aufgaben/liste.py` | 4 | `Filter`, `liste`, `zaehle_filter` (D11) |
| `src/accounti/uebersicht/__init__.py`, `karten.py`, `einstellungen.py`, `system.py` | 7 | Fachmodul (D1–D6a, D11a, D16–D21a) |
| `src/accounti/befehle/uebersicht.py` | 7 | CLI `accounti uebersicht` (D30) |
| `src/accounti/api/seiten/steuern.py`, `api/vorlagen/steuern_fristen.html` | 9, 10 | Fristenliste (D13) |
| `src/accounti/api/seiten/aufgaben.py`, `api/vorlagen/aufgaben.html`, `aufgabe.html` | 9, 11 | Aufgaben (D11, D11b, D12) |
| `src/accounti/api/vorlagen/freigaben_pruefregeln.html` | Prüfung D | Befunde der Prüfregeln einer USt-VA-Karte, nachgeladen (D-1, W97) |
| `docs/plans/2026-12-22-oberflaeche-p2-uebersicht.md` | 0 | dieser Plan |
| `docs/design/2026-10-26-leinwand/Aufgaben.dc.html`, `Freigaben.dc.html`, `Handy-Aufgaben.dc.html` | 0 | Leinwand (D27) |
| Tests: `test_elster_meldestand.py`, `test_steuer_fristenliste.py`, `test_aufgaben_liste.py`, `test_uebersicht.py`, `test_cli_uebersicht.py`, `test_api_fristen.py`, `test_api_aufgaben.py`, `test_api_uebersicht.py`, `test_api_freigaben_unterwegs.py`, `test_api_p2_querschnitt.py`, `test_uebersicht_last.py` | 2–16 | siehe Schritte |

**Geändert:**

| Datei | Schritt | Änderung |
|---|---|---|
| `src/accounti/api/statisch/accounti.css` | 1, 8 | zusammengelegt; N1, N3–N5, N7–N9 (D25) |
| `src/accounti/elster/konfiguration.py` | 2 | `zm_zeitraum`, Stufe K1 (D6, D29); `einstellungen/stufen.py` bleibt unverändert |
| `src/accounti/db/repo_elster.py` | 2 | `lade_uebermittlungen_kurz` (D7) |
| `src/accounti/befehle/fristen.py` | 3 | `--monate`, `--ab`, `--json`, Stand (D6) |
| `src/accounti/befehle/aufgaben.py` | 4 | `--filter`, `--person`, `--stichtag`, `--json`, ruft `aufgaben.liste` |
| `src/accounti/elster/ustva.py`, `elster/freigabe.py`, `befehle/ustva.py` | 2, 5 | `lade_vorbereitung`, `vorbereitungen`, `bereite_vor(daten=)`, `pruef_befunde(heute=)`, `_unverbrauchte`, `gib_frei(gesehen=)`, `InhaltGeaendertError`, `werte_hash`, `--gesehen`, `ustva --stichtag` (D7, D8, D9, D23) |
| `src/accounti/zahlung/freigabe.py`, `db/repo_zahlung.py`, `buchung/pruefschlange.py` | 6 | `stand_der_freigabe`, `stand_der_freigaben_fuer`, `lade_protokolle`, `aelteste_offen` (D4, D10) |
| `src/accounti/db/repo_auth.py` | 7 | `gibt_gesperrte` (D18) |
| `src/accounti/api/registry.py` | 7, 9 | `registrierte_ziele`, `Bereich.AUFGABEN`, `Zaehlkontext`, `zaehler_fuer` (D3, D11, D14) |
| `scripts/symbole.py`, `api/statisch/symbole.svg`, `api/vorlagen/_komponenten.html`, `api/vorlagen/muster.html` | 8 | Symbole und Makros |
| `src/accounti/api/geruest.py` | 7, 9 | `zaehle_andere`; `zaehlfunktionen(…, kontext)`; Kontext in `geruest`, `gesellschaften_mit_zaehlern` (D14, D30) |
| `src/accounti/api/lesezugriff.py`, `api/dienste.py` | 9 | `zaehle` mit `neuer_stand(web=True)` und Teilergebnissen; `zaehlquelle`, `ZAEHLER_QUELLE_WARTEN` (D14) |
| `src/accounti/api/seiten/freigaben.py`, `api/vorlagen/freigaben.html` | 9, 13, Prüfung D | Zähler mit USt-VA, Karten, `werte_hash`, Zeitraum wählen, Uhr (D14, D22, D23); Prüfregeln nachgeladen, `GET /freigaben/ustva/{zeitraum}/pruefregeln` (D-1, W97) |
| `src/accounti/api/seiten/start.py`, `api/vorlagen/start.html` | 12 | neue Übersicht (D21) |
| `src/accounti/api/seiten/gesellschaft.py` | 12 | `weiter` (D15) |
| `src/accounti/api/vorlagen.py` | 10 | Filter `zeitraum` (D28) |
| `src/accounti/api/hilfe_inhalt.py`, `src/accounti/i18n/en.yaml` | 9, 14 | Themen STEUERN/AUFGABEN, Texte |
| `tests/browserprobe_welt.py` | 9, 17 | Aufgabe Nr. 1 und `{nr}` in `_pfad` (Schritt 9); P2-Welt (Schritt 17) |
| `pyproject.toml`, `tests/conftest.py` | 16 | Marker `last` (D26) |
| `docs/design/2026-10-26-leinwand/canvas.json`, `README.md`, `Main`, `Handy-Uebersicht`, `Handy-Mehr` | 0 | D27 |
| `docs/handbuch/05-…`, `08-steuern.md`, `11-weboberflaeche.md`, `glossar.md`, `CHANGELOG.md`, `docs/betrieb.md` | 18 | Doku |
| Bestandstests (umgestellt) | 2, 9, 11, 12, 13 | `test_api_navigation.py` (auch `test_bereich_ohne_seite_entfaellt`), `test_api_hilfe.py`, `test_api_app.py`, `test_api_gesellschaften.py`, `test_api_bestand_design.py`, `test_api_rechte_matrix.py` (`fachdaten` mit Aufgabe Nr. 1), `test_api_vollstaendigkeit.py`, `test_symbole.py`, `test_lader_golden.py` (beide Elster-Lader), `api_hilfe.py` und die USt-VA-Formtests (Schritt 13) |

---

## Spec-Rückverfolgung

| Anforderung | Inhalt (kurz) | Schritt | Nachweis (Test bzw. Protokoll) |
|---|---|---|---|
| A1 | Bereich „Steuern“, Reihenfolge der Navigation | 9, 10 | `test_api_navigation.py::test_ak44_steuern_und_aufgaben_je_rolle` |
| A2 | „Freigaben“ nur mit Freigaberecht, Seite mit `LESEN` | 9, 13 | `test_api_navigation.py` (`OHNE_FREIGABE`/`MIT_FREIGABE`), `test_api_freigaben_unterwegs.py::test_betrachter_und_buchhalter_nur_lesbar` |
| A4 | untere Leiste, Freigaben-Zähler | 9 | `test_api_navigation.py::test_freigaben_zaehler_mit_ustva`, `::test_ak44_…` (Aufgaben nicht unten) |
| A10 | `/aufgaben` Filter, Objekte, Aktionen, Gleichlauf | 4, 11 | `test_api_aufgaben.py::test_ak62_*`, `test_aufgaben_liste.py` |
| A12 | Begrüßung, Datum, Satz | 7, 12 | `test_api_uebersicht.py::test_begruessung_nach_tageszeit_und_datum` |
| A13 | Karten, Inhalte, Quellen, Rechte, Ziele | 7, 12 | `test_uebersicht.py` (je Karte, u. a. `::test_aufgaben_karte_vier_filter_und_drei_rueckfragen`, `::test_jahresabschluss_ab_letztem_monat_bis_sperre`, `::test_schluessel_fehlt_ohne_bankkonto`), `test_api_uebersicht.py::test_ak9_*`, `::test_einstellungen_nicht_lesbar_seite_200_mit_meldezeile` |
| A14 | Dringlichkeit, Erledigt, Alles erledigt | 7, 12 | `test_uebersicht.py::test_dringlichkeit_stufen_und_reihenfolge_a13`, `::test_fristen_karte_ohne_baldige_frist_ist_erledigt`, `test_api_uebersicht.py::test_ak63_reihenfolge_erledigt_und_alles_erledigt` |
| A15 | Rechte je Karte und Knopf | 7, 12 | `test_uebersicht.py::test_ak9_karten_je_rolle`, `test_api_uebersicht.py::test_ak9_rollen_matrix_auf_der_seite` |
| A16 | jede Zahl ein Link auf dieselbe Liste, nur vorhandene Ziele | 7, 12 | `test_uebersicht.py::test_ak10_*`, `test_api_uebersicht.py::test_ak10_*` |
| A17 | andere Gesellschaften | 9, 12 | `test_api_uebersicht.py::test_ak63_andere_gesellschaften_mit_und_ohne_rolle`, `test_api_gesellschaften.py::test_zaehler_anderer_gesellschaft_mit_eigenen_einstellungen` |
| A18, A87 | Beträge verbergen | 12 | `test_api_uebersicht.py::test_ak63_betraege_verborgen`, `::test_schalter_betraege_verbergen_post_und_zurueck` |
| A19 | keine teure Rechnung, ≤ 300 ms | 7, 16 | `test_uebersicht.py::test_keine_teure_rechnung`, `test_uebersicht_last.py::test_ak13_serverzeit_p95` |
| A20 | Fachfunktion + CLI Gleichlauf | 7, 12 | `test_cli_uebersicht.py`, `test_api_uebersicht.py::test_ak14_cli_json_gleich_seite` |
| A21 | Handy: Hauptaktion volle Breite, 44 px | 8, 17 | `test_api_p2_querschnitt.py::test_hauptaktion_44px_regel` (Knopf und Link), Browserprobe 390 px |
| A43 | Herkunft sichtbar: Abweichung Datei/Datenbank in „Einrichtung & Betrieb“ | 7 | `test_uebersicht.py::test_einrichtung_nur_mit_verwalten_und_befehlshinweis` |
| A120 | Fristenliste 12 Monate, Stand, `faellige_fristen`, alle überfälligen | 2, 3, 10 | `test_steuer_fristenliste.py` (u. a. `::test_fenster_beginnt_bei_untergrenze`, `::test_ohne_meldeweg_neutral`, `::test_vor_der_untergrenze_neutral_auch_kuenftig`, `::test_fenster_obergrenze_offen`), `test_cli_fristen.py`, `test_api_fristen.py` |
| A125 | „wartet auf eine zweite Person“ (Übersicht, Fristen, Freigaben), wirksamer Schalter | 2, 6, 7, 10, 13 | `test_elster_meldestand.py::test_vermerk_und_eine_person_ist_eine_von_zwei`, `::test_schalter_an_alte_freigabe_ohne_vermerk_ist_vorbereitet`, `::test_gleich_offene_freigabe`, `test_steuer_fristenliste.py::test_fristwerte_wirksamer_schalter`, `test_cli_fristen.py::test_wirksamer_schalter_aus_der_datenbank`, `test_uebersicht.py::test_zweite_person_mit_namen_lauf_und_ustva`, `test_api_fristen.py::test_vorbereitet_und_eine_von_zwei_verlinken_freigaben`, `test_api_freigaben_unterwegs.py::test_vier_augen_wartet_auf_zweite_person_mit_namen` |
| A126 | `/freigaben` unterwegs | 5, 13, 17 | `test_api_freigaben_unterwegs.py` (u. a. `::test_pruefregel_warnung_auf_karte_und_in_cli_json`, `::test_freigegeben_nicht_uebermittelt_abschnitt`, `::test_hoechstens_zwei_karten_mit_werten_rest_als_zeilen`, `::test_pruefregeln_nachgeladen_nicht_beim_oeffnen` (D-1), `::test_betrag_im_kartenkopf_ist_beschriftet` (GA-5), `::test_sperrender_befund_nach_der_freigabe_statt_des_befehls` (FA-3)), Browserprobe AK101 (nach dem Nachladen gemessen) |
| A127 | Seitenleiste, `/menue`, Aufgaben-Platz | 9 | `test_api_navigation.py::test_aufgaben_auf_menue_in_der_gruppe_bereiche`, `::test_menue_gruppen_wie_leinwand` (:335) |
| A128 | Zähler-Schnittstelle (P8) | 9 | unverändert `Zaehler`; `zaehler_fuer` optional, Übergabe P8 |
| A129 | Steuern-Reiter (P16) | 10 | keine Reiter; Grenze |
| A130 | Aufgaben nicht unten | 9 | `test_api_navigation.py::test_ak44_…` |
| A131 | Ziele ohne Seite ohne Link | 7, 11 | `test_uebersicht.py::test_ak10_ohne_ziel_keine_karte`, `test_api_aufgaben.py::test_objektlinks_buchung_beleg_lauf_sonst_text` |
| E6 | frischer Code je Freigabe | 13 | `test_api_freigaben_unterwegs.py::test_werte_geaendert_409_ohne_freigabe_und_ohne_codeverbrauch`; `MIT_EINMALCODE` unverändert |
| E17 | Sicherungswarnung | — | P5 (Übergabe) |
| E19 | Zahlungen/Forderungen/Kennzahlen in 10b-2 | 7, 12 | `test_api_uebersicht.py::test_ak10_ohne_auswertungen_fehlen_karten_mit_test_registry_erscheinen_sie` |
| A71, A79 | „Einrichtung fortsetzen“ | — | P7 (Übergabe) |
| Anh. E | CLI → Ort | 3, 4, 11, 13 | `fristen` → `/steuern/fristen`; `aufgaben liste/zeige/erledigen/zuweisen/kommentieren` → `/aufgaben`; `ustva freigeben` → `/freigaben`; `ustva dauerfrist` → Anzeige auf `/freigaben` (Q16); `aufgaben status/objekt` CLI (Q23) |
| AK9 | Rollen-Matrix der Übersicht | 7, 12 | s. A15 |
| AK10 | Zahlen = Listen, fehlende Ziele | 7, 12 | s. A16 |
| AK11 | nächste USt-VA-Frist mit Periodenwert | 2, 7 | `test_uebersicht.py::test_ak11_*`, `test_steuer_fristenliste.py::test_ak11_naechste_ustva_mit_periodenwert` |
| AK12 | Bank-Warnung | 7 | `test_uebersicht.py::test_ak12_bank_warnung_drei_tage_fehler_freigabe` |
| AK13 | p95 ≤ 300 ms | 16 | `test_uebersicht_last.py` (Zahlen im PR; dazu Zähler ≤ 100 ms). `/freigaben` ≤ 1 000 ms (Q25) **verfehlt** (W86, N2; nach D-1 rund 3,2 s): `::test_freigaben_get_p95` endet mit `pytest.xfail` nach dem ersten Aufruf über 1 s (D-6), die Struktur prüft `::test_freigaben_struktur` |
| AK14 | CLI = Seite | 7, 12 | `test_api_uebersicht.py::test_ak14_cli_json_gleich_seite` |
| AK62 | Aufgaben Gleichlauf, 403 | 4, 11 | `test_api_aufgaben.py::test_ak62_*` |
| AK63 | Reihenfolge, Erledigt, andere Gesellschaften, Beträge | 12, 17 | `test_api_uebersicht.py::test_ak63_*`, Browserprobe |
| AK64 | Fristen Seite = CLI über Jahresgrenze | 2, 3, 10 | `test_api_fristen.py::test_ak64_seite_gleich_cli`, `test_steuer_fristenliste.py::test_ak64_dauerfrist_2026_und_quartal_2027` |
| AK43 | Tastatur, NVDA + Firefox, VoiceOver iOS je Paket | 17 | Teil 1: Tastaturablauf der Browserprobe, Protokoll im PR; Teil 2: Checkliste im PR, **offen** bis zur Handprüfung durch die Person (F8) |
| AK101 | 390 × 844 Freigabe ohne Scrollen | 13, 17 | Browserprobe (Schritt 17), Protokoll im PR |

---

## Querschnitt A102–A119

Wortlaute: Spec S:1446–1524; Zuordnung nach GS (grundlage-spec.md:306–318).

| Anforderung | Spec | Prüfung in P2 |
|---|---|---|
| A102 WCAG 2.2 AA | S:1446 | AK2: axe 0 Verstöße hell/dunkel, 1440/390 px für `/`, `/steuern/fristen`, `/aufgaben`, `/aufgaben/{nr}`, `/freigaben` (Schritt 17) |
| A105 Tastatur, A106 Ziele | S:1454, S:1457 | Hauptaktion ≥ 44 px (A21), Klickziele ≥ 24 px (AK55 sinngemäß): Browserprobe; `test_api_p2_querschnitt.py::test_hauptaktion_44px_regel`, `::test_zielgroessen_der_p2_links` (Schritt 17, W94) |
| A107 Umbruch/Zoom | S:1460 | AK1/AK56: `scrollWidth` ≤ Breite bei 320/390 px, auch mit aufgeklappter Zahlungsliste (Schritt 17) |
| A108 Formulare/Fehler, A109 Code | S:1462 | AK53: `test_api_p2_querschnitt.py::test_formulare_mit_label_und_fehlerliste`; Codefeld `autocomplete="one-time-code"` (bestehender Makro-Test) |
| A110 Dynamik | S:1472 | AK54: Ergebnis einer Aufgabenaktion per htmx in `role="status"`, `aria-busy` (`test_api_aufgaben.py::test_htmx_fragment_und_ohne_js_303`); Leerzustände je Seite |
| A111 Tabellen als Karten | S:1476 ff. | AK52: `test_api_p2_querschnitt.py::test_tabellen_mit_caption_und_rollen` (Fristen, Aufgaben, Kennziffern, Zahlungsliste); `/freigaben` Karten statt Tabelle (D22, Q13) |
| A112, A119 Sprache | S:1480, S:1523–1524 | AK57: `test_i18n_katalog.py`, `test_api_sprache.py::test_p2_seiten_englisch`, Anhang B (S:2408–2432) |
| A113 Gleichlauf | S:1490–1493 | `GLEICHLAUF` mit konkreten Testnamen für die drei Aufgaben-POSTs und `/freigaben/ustva`; „Beträge verbergen“ über die bestehende Ausnahme `POST /konto/vorlieben` |
| A114 Rechte, CSRF, Code | S:1494–1496 | `SEITEN` für alle neuen Routen (`test_api_rechte_matrix.py`); CSRF-403; `MIT_EINMALCODE` unverändert; Aufgaben-POSTs ohne Einmalcode |
| A115 htmx | S:1497–1499 | `HTMX_FORMEN`: `/` und `/freigaben` auf `fragment` umgestellt, neue Routen eingetragen; `::test_htmx_formen_wirken` |
| A116 Protokoll | S:1500–1503 | AK59: `test_api_p2_querschnitt.py::test_protokoll_ohne_personenbezug_p2`, `test_betrieb_protokoll.py::test_geruest_ohne_personenbezug` |
| A117 Abhängigkeiten | S:1504–1507 | AK60: `test_api_p2_querschnitt.py::test_keine_neue_abhaengigkeit` |
| A118 Migrationen | S:1508–1522 | `test_api_p2_querschnitt.py::test_keine_migration`; `alembic heads` wie in Schritt 0 |

A103/A104 nennt die Grundlage für P2 nicht gesondert; die bestehenden Fokus- und Token-Tests
(`tests/test_design_token.py`) laufen unverändert mit.

---

## Leistung (A19, AK13)

- **Was die Übersicht liest:**
  - Prüfen: `anzahl_offen`, `aelteste_offen` (`COUNT`/`MIN`).
  - Läufe im Entwurf: `lade_laeufe([ENTWURF])` lädt je Lauf die Zahlungen (`db/repo_zahlung.py:98–107`,
    :153–159), dazu das Protokoll aller Läufe in **einer** Abfrage (`lade_protokolle`, D10).
    Fassung 1 sprach von „COUNT/MIN/LIMIT“; das stimmte für die Läufe nicht (T12). Ein
    `COUNT`/`SUM` reicht nicht, denn der Stand braucht den Freigabe-Hash über die Zahlungen.
  - Aufgaben: `lade_aufgaben(status=AKTIVE_STATUS)`; Bank: `lade_bankkonten`.
  - USt-VA: je Meldeart `lade_geschichte` mit zwei Abfragen, ohne `datensatz`-XML (D7, T6).
  - Einrichtung (nur `VERWALTEN`): `gibt_gesperrte` (eine Abfrage), `abweichungen` (gemessen).
  - Keine Salden, kein `bereite_vor`, kein Prüflauf (Test `test_keine_teure_rechnung`).
- **Aufgaben:** in Python gefiltert, wie heute in der CLI. Bei 300 aktiven Aufgaben
  unkritisch; wächst die Zahl stark, gehört der Filter in SQL (Übergabe P8, A128).
- **Fristenliste:** reine Kalenderrechnung über das Fenster ab der Untergrenze, dazu zwei
  Abfragen je Meldeart (D7). Fassung 1 rechnete mit bis zu 30 Abfragen je Zeitraum (T6).
- **Freigaben-Zähler:** läuft auf **jeder** Seite (Gerüst) und je anderer Gesellschaft (A17).
  Kosten: Schnappschuss der Einstellungen (zwei kurze Abfragen über `zaehlquelle`), Geschichte
  (zwei Abfragen je Art), Läufe. Die Frist bleibt bei 3,0 s. Ein hängender Teil kostet nur die
  eigene Zahl (D14). Gemessen in Schritt 16.
- **`/freigaben`:** höchstens zwei Vorbereitungen mit Prüfregeln je GET, Grunddaten einmal
  (D8, D22); POST: Proben ohne Prüfregeln, die Prüfregeln einmal beim Schreiben (T2). Ziel
  p95 ≤ 1 000 ms (Q25), mit Rückfall. Nach Prüfung D (D-1, W97): GET ohne Prüfregeln, jede
  Karte lädt sie nach (`/freigaben/ustva/{zeitraum}/pruefregeln`).
- **Messen:** Schritt 16; Ziel p95 ≤ 300 ms Serverzeit für `/`.
- **Gemessen in Schritt 16** (50 000 Buchungen, SQLite, 20 Aufrufe nach einem zum
  Aufwärmen, `time.perf_counter` um den Aufruf):

  | Messung | p50 | p95 | Ziel |
  |---------|-----|-----|------|
  | `GET /` (alle Rollen) | 85 ms | 96 ms | ≤ 300 ms ✓ |
  | Zähler der Navigation auf `/pruefen` (`zaehle`, mit Freigaben-Zähler) | 23 ms | 33 ms | ≤ 100 ms ✓ |
  | `abweichungen(pfad)` beim Aufbau von `/` | 4,5 ms | 4,9 ms | ≤ 30 ms, sonst 60-s-Puffer — nicht nötig ✓ |
  | `GET /freigaben` (zwei bereite Zeiträume, zwei Läufe) | 26,9 s | 27,3 s | ≤ 1 000 ms ✗ (W86, N2) |
  | `POST /freigaben/ustva` mit gültigem Code (ein Aufruf) | 20,0 s | — | genannt |
  | nach D-1: `GET /freigaben` (Prüfregeln nachgeladen; drei Aufrufe, dann `xfail`) | 3,2 s | 3,3 s (max) | ≤ 1 000 ms ✗ (N2, Q34) |
  | nach D-1: `GET /freigaben/ustva/2026-10/pruefregeln` (ein Aufruf, je Karte) | 12,4 s | — | genannt |
  | nach D-1: `POST /freigaben/ustva` (ein Aufruf) | 19,8 s | — | genannt |
  | Gesamtprüfung GA-3: Prüfregeln beider Karten nacheinander (`hx-sync`; je ein Aufruf) | 12,0 s und 11,8 s — zweite Karte nach 23,9 s | — | genannt |

  Zugleich geladen, wie vor GA-3, dauerten beide Karten je rund 29 s (Messung der
  Gesamtprüfung). Lauf zu GA-3 (`begrenzt`): `GET /freigaben` 3,0 s (max 3,2 s).

  Lauf nach D-1 (`schwer`, 1 min 27 s statt 11 min 35 s, D-6): `/` p95 109 ms, Zähler p95
  25 ms, `abweichungen` p95 5,1 ms. Die 3,2 s von `GET /freigaben` sind fast ganz
  `lade_buchungen` aller Buchungen in `_Daten` (Baustein 6, W86).

  Erster Lauf (2 000 Buchungen zur Prüfung über alle Monate verteilt): `/` p95 105 ms,
  Zähler p95 32 ms, `/freigaben` p95 27,5 s, `abweichungen` p95 7,8 ms.

## Rechte (A15)

| Element | Recht |
|---|---|
| Seite `/`, `/steuern/fristen`, `/aufgaben`, `/aufgaben/{nr}`, `/freigaben`, `/freigaben/ustva/{zeitraum}/pruefregeln` (D-1) | `LESEN` |
| Karte Prüfen; Knopf „Prüfen starten“ | `LESEN`; Knopf `BUCHEN` oder `BUCHUNG_FREIGEBEN` |
| Karte „Wartet auf Freigabe“; Knopf „Freigaben ansehen“ | `ZAHLUNG_FREIGEBEN` (Läufe) bzw. `STEUER_FREIGEBEN` (USt-VA, Dauerfrist) |
| Karte Fristen, Aufgaben, Bank, Prüfhinweise; Navigationslinks „Alle Fristen“, „Alle Aufgaben“ | `LESEN` (D2a) |
| Karte „Einrichtung & Betrieb“ | `VERWALTEN` |
| Aufgaben-Aktionen | eines von allen Rechten außer `LESEN` (D12) |
| Aufgabe der Art `beleg_fehlt` erledigen | zusätzlich `BUCHEN` oder `BUCHUNG_FREIGEBEN` (D12, T18) |
| Lauf freigeben, USt-VA freigeben | wie 10a + Einmalcode (`MIT_EINMALCODE`) |
| „Beträge verbergen“ | angemeldet (`/konto/vorlieben`) |

## Handy (A21)

- Karten einspaltig unter 40rem; Hauptaktion je Karte `width:100%`, ≥ 44 px, für Knopf und
  Navigationslink (D2a, D25).
- `/freigaben` (AK101):
  - Zusammenfassung, Codefeld und Knopf im ersten Bildschirm.
  - Zahlungen zugeklappt.
- `/aufgaben`: Filterpillen brechen um, kein waagrechtes Scrollen.
- Fristenliste: Kartenform.
- Prüfung: Browserprobe bei 390 und 320 px (Schritt 17).

## i18n und Hilfe

- **Texte:**
  - Alle Texte als msgid (`_()`/`N_()`), englisch in `i18n/en.yaml`.
  - Fachbegriffe bleiben deutsch (`test_fachbegriffe_bleiben_deutsch`).
  - Datum und Betrag über `i18n.datum`/`i18n.betrag`; Zeiträume über den Filter `zeitraum`.
  - Fristarten und Wochentage über `FRISTART_TEXT`; Feiertagsnamen, `beschreibe()` und
    Bankmeldungen bleiben deutsch (Grenze, D28).
- **Hilfethemen:**
  - `UEBERSICHT` (neu geschrieben), `STEUERN`, `AUFGABEN` (neu), `FREIGABEN` (ergänzt).
  - Jede P2-Seite verlinkt ihr Thema über den Kopf (`kopf-hilfe`).
  - Leerzustände verlinken einen Abschnitt.

---

## Sicherheit

- **Keine neue Freigabe ohne Einmalcode.** Die USt-VA-Freigabe prüft jetzt zusätzlich den
  gesehenen Inhalt (`werte_hash`).
  - Ein Konflikt vor dem Code wird erkannt; der Code wird nicht verbraucht.
  - Ändern sich die Werte zwischen der Probe unter der Freigabesperre und dem Schreiben, gilt 409
    mit **verbrauchtem** Code, und es entsteht keine Freigabe (D9, T15). Das ist fail-closed;
    der Test `test_werte_geaendert_nach_code_409_code_verbraucht` hält es fest.
  - 409 trägt den Titel „Inzwischen geändert“ wie beim Lauf.
- **Vier-Augen:** Anzeige und Zähler nutzen den wirksamen Schalter und dieselbe Regel wie
  `offene_freigabe` (D7). Eine alte Freigabe ohne Vermerk erscheint nicht als „freigegeben“
  (T1).
- **Aufgaben-POSTs:**
  - mit CSRF;
  - Rechte nach D12, `beleg_fehlt` erledigen nur mit Buchungsrecht (T18);
  - „Mir zuweisen“ nimmt nur die angemeldete Person (T18);
  - `nr` nur als ASCII-Zahl im Wertebereich, sonst 404 ohne 500 (D11b, T8);
  - optimistische Sperre über `version` (409);
  - Freitexte (Kommentar, Begründung) werden escaped (Jinja-Autoescape) und nicht protokolliert
    (A116).
- **`weiter` auf `/gesellschaft`:** nur über `sicheres_ziel` (keine fremden Hosts, kein `//`).
- **„Beträge verbergen“:** serverseitig; der Betrag steht nicht im HTML.
- **Zähler mit `mit_quelle`:**
  - Die Bindung gilt nur im Worker-Thread des Zählers und wird beim Verlassen zurückgesetzt.
    Vermischung zwischen Gesellschaften prüft `test_zaehler_anderer_gesellschaft_mit_eigenen_einstellungen`.
  - Fehler lassen nur die Zahl weg (fail-closed für die Anzeige).
  - Außerhalb von `mit_quelle` liest ein Zähler keine Einstellungen still aus der Datei:
    `lauf()` läuft unter `neuer_stand(web=True)` (D14, T5).
- **Startseite bei unlesbaren Einstellungen:** Teilansicht ohne Ursache im HTML (D21a); alle
  anderen Seiten bleiben fail-closed.
- **Prüfregeln nachgeladen (D-1):** `GET /freigaben/ustva/{zeitraum}/pruefregeln` liest nur
  (Sitzung am Ende zurückgerollt), Recht `LESEN` wie die Seite, Zeitraum nur ASCII und
  gültig (sonst 422), ungültige Fachkonfiguration ohne Ursache im HTML (Typname im
  Protokoll). Die Freigabe hängt nicht an diesem Abruf: Werte-Hash und sperrende Befunde
  stehen auf der Karte, der POST rechnet die Prüfregeln selbst (F21 unverändert).
- **Anzeige von Bankkonten:** ohne IBAN.
- **Gesperrte Benutzer:** auf der Übersicht nur eine Meldezeile mit Befehlshinweis, ohne Namen
  und ohne Zahl (D18, S:635). `Systemlage.gesperrte` ist ein `bool`, die Namen gelangen also
  nicht einmal in die Datenklasse (T17). Die Namen nennt `accounti benutzer liste`; die Karte
  sieht nur `VERWALTEN`.
- **„Beträge verbergen“** prüft der Test über die ganze Antwort, Attribute und Fragment
  eingeschlossen (T16).

## Migration

Keine (A118, D29). `elster.zm_zeitraum` ist ein optionales Pydantic-Feld der
Einstellungen-Datenbank (Abschnitt `elster`); alte Stände laden unverändert
(`test_neue_felder_abwaertskompatibel`, `tests/test_einstellungen_inventar.py:270`).

## Grenzen

- **Karten aus 10b-2:** Zahlungen, Forderungen und der Inhalt der Kennzahlen fehlen. Den Rahmen
  baut P2, den Inhalt 10b-2 (E19).
- **Fehlende Quellen und Ziele:**
  - Zeitpunkt des letzten Prüflaufs: keine Quelle (B12) → P5.
  - Sicherungswarnung (E17) → P5.
  - „Einrichtung fortsetzen“ (A71/A79) → P7.
  - Ziele „Bank“ und Aufgabenobjekte ohne Seite → P8 (A131).
- **ZM/OSS:** Die Abgabe sieht accounti nicht. Der Stand „Abgabe im BZSt-Portal“ ist ein
  Hinweis, kein Nachweis. `elster.zm_zeitraum` gilt für alle Jahre (der Wechsel Monat/Quartal
  ist jahresabhängig). Die ZM erscheint auch ohne EU-Umsätze; eine Prüfung der Kennziffern
  41/21/42 entfällt, weil sie rechnen müsste (A19, F16).
- **Meldeweg** (D6b, F3): accounti erkennt ihn nur an der eigenen Geschichte. Wer extern meldet
  und nie über accounti freigab, sieht neutrale Fristen ohne „überfällig“. Wer einmal über
  accounti meldete und dann extern weitermacht, sieht abgelaufene Zeiträume als „vorbereitet“,
  bis P16 „Abgabe außerhalb vermerken“ bringt.
- **Dauerfrist:** Antrag nur per CLI, die Freigabe im Browser fehlt (Q16). Den Dauerfrist-Antrag
  der Quartalszahler (ohne Sondervorauszahlung) zeigt die Fristenliste nicht
  (`steuer/fristen.py:104–105`, F17).
- **Periodenwerte tragen fort** (F6): Ein Wert nur für 2026 gilt auch 2027 ff.
- **Meldestand ohne Rechnung:**
  - „freigegeben“ prüft nicht, ob die Werte noch stimmen; das zeigt erst `/freigaben` (D7, D22).
    Der Zähler sieht geänderte Werte nach vollständiger Freigabe nicht (T4). Ebenso zeigt
    ein freigegebener Zeitraum außerhalb der zwei Karten mit Werten erst über „Werte
    ansehen“, dass ein Befund die Abgabe sperrt (FA-3).
  - Eine Berichtigung nach der Abgabe, für die es noch keine Freigabe gibt, zeigt nur
    `bereite_vor` (F15).
- **„Gesehen“** umfasst die Werte, nicht die Befunde. Eine Warnung, die zwischen Anzeige und
  Absenden hinzukommt, steht in den `hinweise` der Freigabe, obwohl die Person sie nicht sah
  (F21). Ein eigener Befund-Hash entfällt, denn A126 legt den Hash über die Werte fest.
- **„Beträge verbergen“** wirkt auf strukturierte Beträge, nicht auf Freitexte wie
  Aufgabentitel (F20).
- **Englisch:** Feiertagsnamen, `beschreibe()` der Aufgabenobjekte und Bankmeldungen bleiben
  deutsch (F19).
- **Zeitzone:** „heute“ ist die Ortszeit des Servers; im Container ohne `TZ` UTC (B24, F24,
  Q27).
- **Aufgaben:**
  - `status` und `objekt` bleiben CLI (Q23); erledigte Aufgaben zeigt nur die CLI.
  - Die Rollen für „an meine Rolle“ kommen aus `aufgaben.rollen`, nicht aus der Anmeldung.
- **Zähler:** „Aufgaben“ zählt alle aktiven, nicht je Person (A128, P8).
- **Freigaben unterwegs:** Höchstens zwei USt-VA-Karten mit Werten je Aufruf; weitere Zeiträume
  stehen als Zeilen mit Link (D22). Wer viele Zeiträume nachholt, öffnet sie einzeln.
- **Dauer von `/freigaben` bei sehr vielen Buchungen** (N2, W86, D-1): Mit 50 000 Buchungen
  öffnet die Seite in rund 3 s (Ziel 1 s verfehlt). Die Befunde der Prüfregeln laden die
  Karten nacheinander (GA-3): die erste nach rund 12 s, die zweite nach rund 24 s. Das
  Freigeben dauert rund 20 s. Je App laufen höchstens zwei Prüfläufe zugleich (SI-2);
  öffnen mehrere Personen die Seite gleichzeitig, warten die übrigen entsprechend länger. Wer freigibt, bevor die Befunde
  da sind, hat sie nicht gesehen; sie stehen trotzdem bei der Freigabe (wie F21).
- **Startseite ohne lesbare Einstellungen** zeigt nur einen Teil (D21a); `/freigaben`,
  `/steuern/fristen` und `/aufgaben` bleiben dann 500.
- **Fehlende oder defekte Kontenrahmen-Datei** (nicht lesbar, nicht in UTF-8, kein gültiges
  YAML): `accounti einstellungen pruefen` prüft nur die Einstellungen und meldet sie nicht. Der
  feste Text (FA-4) nennt darum danach `accounti pruefen`, das die Ursache nennt (N-3).

## Risiken

| Risiko | Wirkung | Gegenmaßnahme |
|---|---|---|
| CSS-Budget reicht nach Schritt 1 nicht | Schritt 8 rot | Schritt 1 schafft ≥ 1 600 B; sonst Bausteine zusammenlegen (N3/N4 über eine Klasse), kein neuer Budgetwert ohne Orchestrator |
| `zaehler_fuer` mit `mit_quelle` im Thread wird abgelehnt | Zähler ohne USt-VA, A17 weicht ab | Rückfall D14 (nur DB); AK10 dann mit Ausnahme im Nachtrag |
| D8 bringt Prüfregeln in den Browser | Nutzer sehen mehr Warnungen und Hinweise; die Freigabe speichert sie in `hinweise`. Sperren tun sie nicht (B22; Fassung 1 behauptete das Gegenteil, T3) | so gewollt (Gleichlauf); im PR und CHANGELOG richtig beschrieben |
| Kosten von `/freigaben` (T2) | langsame Seite unterwegs | höchstens zwei Vorbereitungen mit Prüfregeln, Grunddaten einmal, Messung in Schritt 16 mit Rückfall (Q25). **Eingetreten** (W86): 27 s; nach D-1 (Prüfregeln nachgeladen) 3,2 s, weiter über 1 s — N2, Q34 |
| Zähler hängt am Schnappschuss der Einstellungen (T5) | Gesellschaft fälschlich „nicht erreichbar“ | `zaehlquelle` mit 1 s, Teilergebnisse in `zaehle` (D14) |
| Pflichtfeld `werte_hash` bricht Bestandstests | viele rote Tests in Schritt 13 | Hilfe `werte_hash()` in `tests/api_hilfe.py`; alle Fundstellen per grep (Liste in Schritt 13) |
| Untergrenze „überfällig“ und Meldeweg (D6, D6b) verdecken echte Versäumnisse vor der ersten Meldung | eine alte Frist fehlt; ohne Geschichte gar kein „überfällig“ | Meldezeile auf `/steuern/fristen` sagt, ab wann Stand und „überfällig“ gelten; Hilfe erklärt die Regel; Alternative `elster.meldeweg` (Q24) |
| Meldeart wird extern gemeldet, nachdem sie über accounti lief | Dauer-„vorbereitet“ und Einträge in „Wartet auf Freigabe“ | Grenze; P16 „Abgabe außerhalb vermerken“; die Zeilen auf `/freigaben` bleiben billig (D22) |
| AK13 verfehlt | Abnahme offen | Profil in Schritt 16; Abfragen bündeln; keine Migration. Für `/` gehalten (p95 96–109 ms); für `/freigaben` (Q25) **verfehlt**, N2/Q34 zur Entscheidung |
| P4c noch nicht auf `main` | erledigt: #46 ist gemergt (bcbad88) | Schritt 0 prüft nur noch den Stand |
| Leinwand-Abweichungen werden als Fehler gelesen | Diskussion im PR | Tabelle LA1–LA31 mit „es gilt“ im PR |
| Startseite fängt Einstellungsfehler (D21a) und verdeckt einen Fehler | Störung fällt später auf | Meldezeile `fehler` oben, Ursache im Log, alle anderen Seiten 500 |
| Zeitabhängige Tests | flackernde Tests | überall `dienste.uhr()`/`--stichtag`, nie `date.today()` in Tests |

## Übergabe

- **P3 (Belege):** Beleg-Teilzahl der Prüfen-Karte erscheint, sobald `/belege` registriert ist
  (D4); Objektlink Beleg → `/belege/{id}` ist schon gesetzt.
- **10b-2:** trägt Ladefunktionen für Zahlungen, Forderungen, Kennzahlen in `KARTEN` ein (D3); das
  Ziel `/auswertungen` macht sie sichtbar. „Beträge verbergen“ wirkt sofort.
- **P5 (Betrieb):** Sicherungswarnung (E17) und Zeitpunkt des letzten Prüflaufs als Meldezeilen in
  „Einrichtung & Betrieb“ bzw. „Prüfhinweise“; Maske für `elster.zm_zeitraum` (A55).
- **P7 (Einrichtung):** „Einrichtung fortsetzen“ als Meldezeile (A71, A79).
- **P8:** Zähler-Schnittstelle nach A128 (`Zaehlkontext` geht darin auf); Aufgaben-Zähler je
  Person; Ziele für Bank und Aufgabenobjekte (A131).
- **P16:** Reiter unter „Steuern“ (A129); Dauerfrist-Freigabe im Browser (Q16); „Abgabe
  außerhalb von accounti vermerken“ für USt-VA und Sondervorauszahlung (D6b, F3); ggf.
  „keine Voranmeldung“ als Periodenwert; Dauerfrist-Antrag der Quartalszahler (F17).
- **Baustein 6/7 (N2, Q34):** `/freigaben` p95 ≤ 1 000 ms braucht Grunddaten der
  Voranmeldung je Zeitraum statt `lade_buchungen` aller Buchungen (`elster/ustva.py`
  `_Daten`; Skonto-Zuordnung braucht ältere Buchungen, `ermittle`) und Prüfregeln über den
  Zeitraum statt das Journal (`pruefung/regeln`); dazu der POST (20 s). Beides ändert die
  Fachschicht und gehört nicht in P2.
- **Betrieb (eigene kleine Änderung):** `TZ=Europe/Berlin` in Compose bzw. Uhr der Dienste mit
  Zeitzone (Q27, F24).
- **Person (AK43 Teil 2):** NVDA + Firefox und VoiceOver iOS nach der Checkliste im PR (F8).
- **Spec-Nachtrag (Orchestrator):** A10 Rechte (D12, mit `beleg_fehlt`), A20 Signatur (D1), A126
  Karten in allen Breiten (D22, höchstens zwei mit Werten), ZM/OSS-Stand (D6), Aufgaben als
  Bereich (D11), Anhang E `aufgaben status/objekt` (Q23), A120 Untergrenze/Fenster und Meldeweg
  (D6, D6b), A13/A14 Fristen-Karte und „nächste Frist“ (D6a), A13 Jahresabschluss-Ende (D20), A13
  Startseite ohne lesbare Einstellungen (D21a).

---

## Offene Punkte

Die Empfehlung gilt als Entscheidung, solange der Nutzer nichts anderes sagt. Q1–Q23 oben sind
entschieden. Die folgenden Punkte kamen mit Fassung 2 hinzu.

| Nr | Frage | Empfehlung (gilt) | Begründung / Alternative | Quelle |
|---|---|---|---|---|
| Q24 | Woran erkennt accounti, dass eine Meldeart über accounti gemeldet wird? | **An der Geschichte:** eine Freigabe oder eine echte Übermittlung dieser Art (D6b). Kein neues Feld in P2. | `elster.steuernummer` taugt nicht als Zeichen, denn das Feld ist optional („sonst mandant.steuernummer“, `elster/konfiguration.py:113–115`). Ein Feld `elster.meldeweg: accounti/extern` wäre genauer, braucht aber eine Maske (P5) und eine Inventarzeile. Nachteil der Empfehlung: Bei einer neuen Gesellschaft erscheint die erste USt-VA nicht von selbst in „Wartet auf Freigabe“. Die Meldezeile auf `/steuern/fristen` zeigt den Weg („Anderer Zeitraum …“ bzw. CLI). Kommt das Feld später, ersetzt es die Erkennung an einer Stelle (`Meldegeschichte.aktiv`). | F3 |
| Q25 | Welches Messziel gilt für `GET /freigaben`? | **p95 ≤ 1 000 ms** Serverzeit mit zwei Karten mit Werten und zwei Läufen (Schritt 16). Wird es verfehlt, gilt der Rückfall: Prüfregeln nur für die erste Karte. | A19/AK13 nennen nur die Übersicht. `/freigaben` rechnet bewusst (Werte für den Code), soll aber unterwegs flüssig bleiben. | T2 |
| Q26 | Wann endet der Hinweis „Jahresabschluss vorbereiten“? | **Mit der Sperre des Jahres**, längstens sechs Monate nach dem Ende des Wirtschaftsjahres (D20). | Die Spec nennt nur den Beginn („ab dem letzten Monat“, S:635). Sechs Monate entsprechen der Aufstellungsfrist kleiner Kapitalgesellschaften (§ 264 Abs. 1 Satz 4 HGB). Ohne Obergrenze bliebe der Hinweis bei einem Abschluss außerhalb von accounti dauerhaft stehen. | F12 |
| Q27 | Zeitzone des Servers? | **Nicht in P2.** Eine eigene kleine Änderung: `TZ=Europe/Berlin` in `docker-compose.yml` (mit `tzdata` im Image) oder `dienste.uhr` mit `ZoneInfo("Europe/Berlin")` wie `_heute_in_deutschland` (`elster/ustva.py:484–488`). P2 nennt die Grenze und den Betriebshinweis (Schritt 18). | Die Uhr betrifft alle Seiten und die CLI, nicht nur P2. Eine Änderung am Container gehört in einen eigenen, getesteten Schritt. | F24 |
| Q28 | Wer darf eine Aufgabe „Beleg fehlt“ erledigen? | **Nur mit `BUCHEN` oder `BUCHUNG_FREIGEBEN`** (D12). Kommentieren und Zuweisen bleiben bei jeder Rolle außer `betrachter`. | Erledigen mit Begründung erklärt einen Umsatz für belegfrei (GoBD), also eine Buchungsentscheidung. Die CLI bleibt ungebunden (D12); die Abweichung steht im Nachtrag. | T18 |
| Q29 | Zeigt die Erledigt-Zeile bzw. „Alles erledigt“ die nächste Frist? | **Ja**, als „nächste: {Art} am {Datum}“ mit Link auf `/steuern/fristen` (D6a). | So bleibt AK11 erfüllt, auch wenn die Fristen-Karte keine offenen Einträge hat. Ein Datum ist keine Zahl im Sinn von A16. | F1 |
| Q30 | Wie viele USt-VA-Karten mit Werten zeigt `/freigaben`? | **Höchstens zwei**, Vorrang `?zeitraum=`, dann nach Frist. Die übrigen bereiten Zeiträume stehen als Zeilen mit Link und zählen als Einträge (D22). | Begrenzt die Rechenzeit (T2). Zähler und Übersicht bleiben gleich der Zahl der Einträge (AK10). | T2 |
| Q31 | Darf die Startseite bei unlesbaren Einstellungen eine Teilansicht zeigen statt 500? | **Ja, nur `/`** (D21a), mit Meldezeile ohne Ursache. Alle anderen Seiten bleiben fail-closed. | Die Startseite ist der Einstieg und zeigt nichts, was mit falschen Einstellungen gefährlich wäre. Freigaben und Fristen fehlen in diesem Fall ganz, statt falsch zu erscheinen. | T9 |
| Q32 | Begründen Prüf- und Testfall-Übermittlungen einen Meldeweg oder eine Untergrenze? | **Nein**, nur Freigaben und echte Übermittlungen (`Modus.ECHT`) (D6, D6b). | Ausprobieren heißt noch nicht, über accounti zu melden. | F3, T6 |
| Q34 (N2, Prüfung D) | Q25 verfehlt: `GET /freigaben` braucht mit 50 000 Buchungen 27 s, der Rückfall aus Q25 (Prüfregeln nur für die erste Karte) brächte rund 24 s. Was gilt? | **Erweiterter Rückfall** (gebaut, D-1, W97): keine Karte rechnet die Prüfregeln beim Öffnen, jede lädt sie nach (htmx, ohne JS Link) — die Seite steht nach 3,2 s statt 27 s; die Befunde folgen nacheinander, die der ersten Karte nach rund 12 s, die der zweiten nach rund 24 s (GA-3, nachgemessen); das Ziel 1 s bleibt für P2 verfehlt und ist **ausdrückliche Abweichung von Q25** zur Entscheidung des Orchestrators. Die übrigen 3 s (alle Buchungen laden) gehören zu Baustein 6 (Übergabe). | Alternative: Ziel für `/freigaben` an eine Datenmenge binden (etwa ≤ 10 000 Buchungen) oder `_Daten` auf Zeitraum, Vorperiode und Vorjahr begrenzen — nicht in P2, denn `ermittle` braucht ältere Buchungen für die Skonto-Zuordnung (`steuer/kennziffern.py:739–755`), eine Begrenzung änderte Werte. | W86, D-1 |
| Q33 | Was gilt als Berichtigung nach einer Abgabe? | **Unverbrauchte Freigaben mit Zeitpunkt nach der letzten erfolgreichen echten Übermittlung** (D7). | Der Prüfer schlug „anderer Hash“ vor. Eine alte Freigabe von vor der Abgabe hätte aber auch einen anderen Hash und erschiene fälschlich als Berichtigung. Der Zeitpunkt trennt sauber. | F15 |

---

## Umsetzung P2 — Stand und Abweichungen

Je Schritt: was gebaut ist, wo der Code vom Plan abweicht und wie entschieden wurde. Die
Commit-Nachrichten beginnen nach Vorgabe des Orchestrators mit „Übersicht P2: “ (der Plan
nannte „Oberfläche P2: “).

### Schritt 0

- **Grundlage geprüft:** `git rev-parse origin/main` = HEAD = bcbad88; `git diff 8d75f3b
  bcbad88` leer. `alembic heads` = **7741b6c9930b** (ein Kopf). Stichproben der Zeilen unter
  „Stand der Grundlage“ und „Befunde“ (`registry.py`, `geruest.py`, `lesezugriff.py`,
  `leser.py`, `server.py:62`, `elster/konfiguration.py`, `elster/freigabe.py`,
  `api/seiten/freigaben.py`, `zahlung/freigabe.py`, `konto.py`, `models/auth.py`,
  `hilfe_inhalt.py`, Vollständigkeitslisten, Budgets: CSS 39 743, Skripte 4 457 + 3 175,
  Sprite 6 508 mit 36 Symbolen) stimmen. Das lokale `main` im Hauptcheckout steht noch auf
  #35; maßgeblich ist `origin/main`.
- **Testliste:** 6 906 Tests, gesichert in `/opt/accounti/.claude/arbeit/p2/testliste-main.txt`.
- **Leinwand:** `Aufgaben`, `Freigaben`, `Handy-Aufgaben` neu; `Main`, `Handy-Uebersicht`,
  `Handy-Mehr` aus der Fassung komplett ersetzt; README mit Abschnitt „Fassung komplett —
  abgelegt mit P2“ (baut P2, LA1/LA2/LA28–LA30). Die toten Links sind genau die vier aus
  LA29.

**Widersprüche und Lücken der Fassung 2 (Schritte 0–4) und Entscheidung:**

| Nr | Widerspruch / Lücke | Entscheidung |
|---|---|---|
| W1 | Schritt 0: „`canvas.json`: `order` und `boards` übernehmen“ gegen D27/F10: „gepflegt werden nur die drei neuen und die drei ersetzten Einträge“ (sonst ist `test_leinwand_abgelegt` rot) | **D27.** Nur die drei neuen Flächen kommen in `boards` und `order` (Lage, Größe und Titel aus der Fassung komplett; `Handy-Aufgaben` auf die Handy-Reihe dieser Ablage, y = 1560). Die ersetzten behalten ihre Einträge (Größe und Titel gleich). Die Reihenüberschriften `t_desktop`/`t_handy` sind so breit wie in der Fassung komplett |
| W2 | Commit-Präfix „Oberfläche P2: “ (Regeln der Schritte) | Vorgabe des Orchestrators: „Übersicht P2: “ |
| W3 | D6 nimmt in die Liste nur künftige Fristen und überfällige (nicht übermittelte) auf. D5, D6a, D7 und D22 verlangen aber Einträge mit laufender **Berichtigung** (übermittelt, danach „1 von 2“ bzw. freigegeben) in „Wartet auf Freigabe“, in der Fristen-Karte und auf `/freigaben`. Eine Berichtigung betrifft fast immer einen Zeitraum, dessen Frist vorbei ist; nach D6 fiele sie aus der Liste | Die Fristenliste nimmt bei Meldeweg auch **abgelaufene, übermittelte Zeiträume mit offener Berichtigung** auf (ab der Untergrenze, wie überfällige). Stand `UEBERMITTELT`, `berichtigung` gesetzt, Stufe `UEBRIG` (nicht „überfällig“, denn abgegeben ist), Ziel `/freigaben#ustva-…` |
| W4 | `fristwerte(pfad, jahre)` braucht die Jahre, das Fenster hängt aber von der Untergrenze aus der Geschichte ab (D6); `fristenliste(…, geschichte=None)` lädt die Geschichte erst selbst | Neue reine Hilfsfunktion `jahre_im_fenster(heute, monate, geschichte) -> range` in `steuer/fristenliste.py`. Aufrufer laden die Geschichte, rechnen die Jahre und dann `fristwerte`. Fehlt `fristenliste` ein Jahr in `werte`, ist das ein `ValueError` mit Hinweis (kein stiller Ersatzwert) |
| W5 | Schnittstelle: `UebermittlungKurz` in `elster/meldestand.py`, `lade_uebermittlungen_kurz` in `db/repo_elster.py`, `Meldestand` in `steuer/fristenliste.py` — das ergibt Ringimporte (`repo_elster` ↔ `meldestand`, `meldestand` ↔ `fristenliste`) | `UebermittlungKurz` steht in `models/elster.py` (neben `Freigabe`/`Uebermittlung`), `Meldestand` in `elster/meldestand.py`; beide werden dort bzw. in `steuer/fristenliste.py` wieder ausgeführt, die Namen der Schnittstelle gelten also unverändert. `lade_uebermittlungen_kurz` bekommt ein optionales `zeitraum` (für `unverbrauchte`) |
| W6 | Stufe ist nur für offene Einträge beschrieben; offen für Meldearten ohne Meldeweg „ohne Stufe“ (D6b), für übermittelte Einträge nicht festgelegt | Ohne Meldeweg und bei `UEBERMITTELT` gilt `UEBRIG`. Sonst überfällig → `UEBERFAELLIG`, heute → `HEUTE`, über `faellige_fristen(…, vorlauf_tage=7)` → `BALD`, sonst `UEBRIG`; ZM/OSS ebenso nach Datum |
| W7 | Schritt 3: „Modus `--monate` (bzw. `--json` ohne `--jahr`)“ lässt `--jahr` mit `--json` offen | `--jahr` zusammen mit `--monate`, `--ab` oder `--json` ist ein Fehler (Exit 2): JSON gibt es nur für die Fristenliste mit Stand. `--ab` allein schaltet wie `--json` in den Modus `--monate` (12) |
| W8 | `Fristeintrag.ziel` nennt nur `/freigaben#ustva-…`; die Sondervorauszahlung hat auf `/freigaben` den Abschnitt „Hinweise“ (D5, D22) | Sondervorauszahlung mit Meldeweg und Stand vorbereitet, 1 von 2 oder freigegeben: Ziel `/freigaben#dauerfrist-{jahr}` (Schritt 13 setzt diesen Anker) |
| W9 | Schritt 4: `--filter` mit „alter Option“ ist Exit 2; offen, ob `--alle` (auch Erledigte) dazugehört | Ja: `--filter` verträgt sich nicht mit `--zustaendig`, `--unzugewiesen`, `--faellig` und `--alle` (die Filter gelten für aktive Aufgaben, D11). `--json` geht mit beiden Formen |

### Schritt 1

- **CSS:** 39 743 → 37 001 Bytes; frei 3 959 statt 1 217 (Ziel ≥ 1 600).
  - Kommentare: 2 103 → rund 700 Bytes. Es bleiben der Dateikopf und kurze Abschnittsköpfe;
    kein Test liest einen Kommentar (`tests/design_hilfe.py` überspringt sie).
  - Ungenutzt und entfernt: `.layout-einspaltig` und `.unternavigation` (vier Regeln, auch
    unter `pointer: coarse`). Alle übrigen Klassen ohne wörtlichen Treffer entstehen in den
    Makros aus Teilen (`status-{{ art }}`, `knopf-…`, `hinweis-{{ art }}`, `marke-…`,
    `sicherheit-{{ stufe }}`, `farbfeld-{{ name }}`, `symbol-{groesse}`, `aufklapper-…`,
    `betrag-…`, `breite-…`, `feld-warnung`) und bleiben. P5 legt die Unternavigation der
    Einstellungen neu an (Plan P1, L-Tabelle „Unternavigation“).
  - Zusammengelegt, jeweils an der ersten Stelle in derselben Ebene und demselben
    `@media`: der Schleier beim Überfahren (sieben Regeln), 44 px unter `pointer: coarse`
    (drei Einzeiler, an der letzten Stelle), Nebentext klein/grau (vier), Anzahl/Pflicht
    (drei), Hilfe-/Standzeile, Schritt- und Navigationsliste, aktueller Schritt und
    Navigationseintrag, `caption` der Kartenform, `.formular` mit den Spalten der
    Arbeitsfläche. Nicht zusammengelegt: Regeln mit Herstellerpräfix im Selektor
    (`::-webkit-…`, `::-moz-…` — ein unbekannter Selektor verwürfe die ganze Liste) und
    `display:none` (`.kopf-konto` muss nach `.kopf-hilfe, .kopf-konto{display:inline-flex}`
    stehen).
- **Nachweis ohne sichtbare Änderung:**
  - Deklarationen je Ebene, `@media` und Einzelselektor vorher/nachher gleich (Parser aus
    `tests/design_hilfe.py`); verschwunden sind genau die Deklarationen der beiden
    ungenutzten Selektoren. Jede Verschiebung ist gegen Regeln gleicher Spezifität
    dazwischen geprüft (z. B. `.knopf:disabled{background-image:none}` steht weiter nach dem
    Schleier).
  - Browserprobe: eine Welt (`tests/browserprobe_welt.py`, Port 8491), Chromium,
    `--seiten /muster,/,/freigaben --bilder`, alle fünf Benutzer, 1440/390/320 px, hell und
    dunkel. Vorher und nachher je 120 Messungen ohne Befund; **die 120 Bilder sind
    pixelgleich** (Pixelvergleich mit Pillow).
  - Abweichung: `--vergleich` stellt Bilder der Anwendung neben die der Leinwand und
    vergleicht nicht vorher/nachher; der Pixelvergleich ist der strengere Nachweis.
- **Tests:** `test_design_token`, `test_api_muster`, `test_api_bestand_design`,
  `test_api_statisch` und die übrigen Leser der CSS (`test_komponenten`, `test_api_geruest`,
  `test_api_gesellschaften`, `test_api_belege`, `test_symbole`, `test_abhaengigkeiten`):
  263 passed.

### Schritt 2

- **Gebaut:**
  - `elster/meldestand.py`: `Meldestand`, `Meldegeschichte` (`aktiv`, `erster_zeitraum`),
    `MeldestandInfo`, `lade_geschichte`, `meldestand`.
  - `db/repo_elster.lade_uebermittlungen_kurz`.
  - `elster/freigabe._unverbrauchte`; `unverbrauchte` nutzt sie mit der kurzen Abfrage.
  - `steuer/fristenliste.py`: `Fristwerte`, `fristwerte`, `jahre_im_fenster`,
    `lade_meldegeschichten`, `Fristeintrag`, `fristenliste`, `bereite_meldungen`,
    `freigegebene_meldungen`, `offene_fristen`, vorläufig `Stufe`.
  - Feld `elster.zm_zeitraum` (K1).
- **Abweichungen:**
  - W10: Die Schnittstelle nennt `UebermittlungKurz.freigabe_id: int | None`. Freigaben
    haben eine UUID (`models/elster.py`), also `UUID | None`.
  - W11: Eine **künftige** Frist steht immer in der Liste, auch wenn ihr Zeitraum vor der
    Untergrenze liegt. Die Untergrenze begrenzt nur abgelaufene Fristen; der Satz „Fristen
    davor stehen nicht in der Liste“ steht in D6 unter „Überfällig“.
    - *Nach Prüfung A (F2):* Ein solcher Zeitraum hat keinen Stand über accounti. Er steht
      neutral da wie ohne Meldeweg (D6b): `OFFEN`, Stufe `UEBRIG`, `meldeweg` aus, ohne
      Ziel — also weder in `bereite_meldungen` noch in `offene_fristen`. Nach der Frist
      fehlt er wie jede Frist vor der Untergrenze.
    - Vorher stand er (nur mit Dauerfrist möglich, z. B. September am 05.11. nach der
      ersten Freigabe für Oktober) als „vorbereitet“, Stufe bald, mit Ziel `/freigaben`
      in „Wartet auf Freigabe“. Am Tag nach der Frist verschwand er still, ohne je
      „überfällig“ zu werden.
  - W13 (Prüfung A, F2): `Fristeintrag.meldeweg` gilt **je Eintrag**: Meldeart aktiv
    (D6b) **und** Zeitraum ab der Untergrenze (D6). Die Zeile der Schnittstelle („Meldeart
    über accounti aktiv“) ist so zu lesen.
    - Ob eine Meldeart überhaupt einen Meldeweg hat (Meldezeile auf `/steuern/fristen`,
      Schritt 10; Zeile „noch keine Freigabe …“ der CLI), ergibt sich aus den Meldearten,
      bei denen **kein** Eintrag `meldeweg` hat — bzw. aus `Meldegeschichte.aktiv`.
    - Ein Eintrag vor der Untergrenze darf diese Zeile nicht auslösen.
  - Bei `UEBERMITTELT` ohne Berichtigung bleiben `personen`, `zahllast`, `freigabe_am` und
    `freigabe_hash` leer. Sie gehören zur zählenden Freigabe (D7), und nach der Abgabe
    zählt nur eine Berichtigung.
  - `zahllast` ist Kz 83; eine Freigabe der Dauerfrist hat keine, dort ist sie `None`.
  - `bereite_meldungen` und `freigegebene_meldungen` nehmen USt-VA **und**
    Sondervorauszahlung (D5 „Dauerfrist-Antrag fällig“, D14 „+ fällige Dauerfrist“). Wer
    nur USt-VA braucht (D22), filtert nach `frist.art`.
  - Hilfsmodul `tests/meldestand_hilfe.py` (Freigaben und Protokoll für beide
    Testdateien).
  - Zusätzliche Tests:
    - `test_steuer_fristenliste.py::test_fristwerte_ueberschreiben_alle_jahre` (F23,
      `mandant.oss` je Quartal, Fehler);
    - `::test_fehlendes_jahr_ist_ein_fehler` (W4);
    - `test_elster_meldestand.py::test_dauerfrist_zeitraum_ist_das_jahr`.
- **Tests:**
  - `test_elster_meldestand.py`: 25 passed. Rot gesehen gegen ein Gerüst (immer
    `VORBEREITET`, Geschichte über die volle Abfrage mit `datensatz`).
    `test_unverbrauchte_unveraendert` ist ein Umbautest mit Mutationsnachweis: ohne die
    Zeitbedingung bzw. ohne den Filter auf `ECHT` rot, zurückgenommen.
  - `test_steuer_fristenliste.py`: 29 passed. Rot gesehen gegen ein Gerüst (leere
    Listen).
  - `test_elster_konfiguration.py::test_zm_zeitraum_optional`: rot (Feld fehlt), dann
    grün.
  - `test_lader_golden.py` `NEUE_FELDER`: Mutationsnachweis — ohne `zm_zeitraum` bei
    `lade_elster_konten` 4 failed, zurückgenommen.
  - Prüfblock samt Nachbarn: 333 passed. Dateien: die vier neuen bzw. erweiterten,
    `test_steuer_fristen`, `test_lader_golden`, `test_einstellungen_inventar`,
    `test_elster_vier_augen(_schalter)`, `test_elster_ustva`, `test_elster_dauerfrist`,
    `test_elster_uebermittlung`, `test_elster_protokoll`, `test_cli_fristen`.

### Schritt 3

- **Gebaut:** `accounti fristen` in zwei Formen.
  - `--jahr` (Standard ohne weitere Optionen) zeigt den Kalender wie bisher; der Standard
    wird zur Laufzeit aufgelöst.
  - `--monate N` / `--ab JJJJ-MM-TT` / `--json` zeigen die Fristenliste mit Stand.
- **Abweichungen:**
  - Siehe W7 aus Schritt 0:
    - `--jahr` zusammen mit `--monate`, `--ab` oder `--json` endet mit Exit 2;
    - `--ab` allein wählt die Liste mit 12 Monaten;
    - ein ungültiges `--ab` endet mit Exit 2 („JJJJ-MM-TT“).
  - `--oss` bleibt wie bisher ein Schalter. An heißt alle Quartale; aus heißt
    `mandant.oss` je Quartal. Ein „nie OSS“ über die CLI gibt es weiterhin nicht.
  - Die Textform zeigt die Spalten Fällig am, Meldung, Zeitraum, Stand, Hinweis.
    - Der Hinweis nennt „überfällig seit N Tagen“, „heute fällig“ oder „in N Tagen“ und
      eine Verschiebung.
    - Überfällige Zeilen sind rot, heute fällige gelb.
    - Stand „1 von 2 (Person)“; nach einer Abgabe „übermittelt, Berichtigung …“.
    - Eine Zeile nennt die Meldearten ohne Meldeweg über accounti (D6b, „noch keine
      Freigabe oder Übermittlung über accounti“).
  - Die Liste öffnet die Datenbank wie die anderen Befehle (`init_db`). Der Kalender
    öffnet sie weiterhin nicht.
  - *Nach Prüfung A (F5):* Auch der Kalender liest `elster.zm_zeitraum`, `--zm`
    überschreibt es (D6). Vorher las nur die Liste das Feld, die Hilfe zu `--zm` nannte
    es aber für beide Formen. Das Feld ist neu in P2; ohne Angabe bleibt der Kalender
    ohne ZM wie bisher.
  - *Nach Prüfung A (F2, W13):* Die Zeile „noch keine Freigabe oder Übermittlung über
    accounti“ nennt nur Meldearten, bei denen kein Eintrag einen Meldeweg hat.
  - Zusätzliche Tests:
    - `test_ab_ungueltig_ist_fehler`;
    - `test_monate_und_jahr_zusammen_ist_fehler` über `--monate`, `--ab` und `--json`
      (parametrisiert).
- **Tests:**
  - `test_cli_fristen.py`: 13 passed, davon 3 aus dem Bestand.
    - Rot gesehen im Verhalten gegen ein Gerüst mit den Optionen, aber altem Rumpf: 9
      failed (Tabelle ohne „Stand“, kein JSON, kein Exit 2).
    - Davor scheiterten sie nur an „No such option“.
  - Prüfblock: `test_cli_fristen`, `test_cli_einstellungsquelle`, `test_steuer_fristen`,
    `test_steuer_fristenliste`, `test_erweiterungen`, `test_cli_gesellschaft` — 111 passed.

### Schritt 4

- **Gebaut:**
  - `aufgaben/liste.py` mit `Filter`, `liste`, `zaehle_filter` sowie den Bausteinen
    `trifft` (die Prüfung eines Filters ohne Status) und `sortiert`.
  - `aufgaben liste` hat neu `--filter`, `--person`, `--stichtag` und `--json`.
- **Abweichungen:**
  - W12: Die alten Optionen (`--zustaendig`, `--unzugewiesen`, `--faellig`) rufen nicht
    `liste`, sondern dieselben Prüfungen `trifft` und `sortiert`.
    - Grund: `liste` zeigt nur aktive Aufgaben (D11). Mit `--alle` filtern die alten
      Optionen aber auch erledigte und hinfällige, und ihre Ausgabe soll gleich bleiben.
    - `--zustaendig X` = `an-mich` ∪ `an-meine-rolle` für X (gleich `ist_zustaendig`).
    - `--unzugewiesen` = `trifft(…, UNZUGEWIESEN)`.
    - Ohne Option = `--filter alle`.
    - Der Test `test_alte_optionen_gleichbedeutend` vergleicht die JSON-Ausgaben.
  - Siehe W9 aus Schritt 0:
    - `--filter` mit `--zustaendig`, `--unzugewiesen`, `--faellig` oder `--alle` endet
      mit Exit 2;
    - ein unbekannter Filter endet mit Exit 2 und nennt die Werte;
    - `--json` geht mit beiden Formen.
  - `--filter` ist ein Text mit eigener Prüfung, kein Typer-Enum. So lädt das Modul
    `befehle/aufgaben.py` die Fachmodule weiter erst beim Aufruf.
  - `--person` ersetzt `wer_bin_ich` für die Filter und für `--zustaendig ich`.
    - *Nach Prüfung A (F7):* `--person` gilt nur mit `--filter an-mich`, `--filter
      an-meine-rolle` oder `--zustaendig ich`; sonst Exit 2 (wie W9). Vorher wurde es
      still übergangen: `aufgaben liste --person bert` zeigte alle aktiven Aufgaben.
  - `--stichtag` gilt für `ueberfaellig`, für `--faellig` (bisher immer heute) und für
    die rote Fälligkeit in der Tabelle.
  - JSON:
    - `objekt` ist `"typ:id"` (wie `Objekt.aus_text`);
    - `faellig_am` ist ISO-Datum oder `null`;
    - `status` und `prioritaet` sind die Enum-Werte.
  - Der Hinweis auf die gemeinsame Liste nennt in der neuen Form
    `--filter unzugewiesen`, in der alten weiter `--unzugewiesen`.
  - Zusätzlicher Test: `test_liste_json_felder` (alle Felder einer Aufgabe).
- **Tests:**
  - `test_aufgaben_liste.py`: 12 passed.
    - Rot gesehen gegen ein Gerüst mit `Filter` und leeren Funktionen: alle Prüfungen
      scheiterten im Verhalten.
  - `test_cli_aufgaben.py`: 22 passed, davon 10 aus dem Bestand.
    - Rot gesehen gegen ein Gerüst mit den neuen Optionen und altem Rumpf: 12 failed
      (kein JSON, kein Exit 2).
  - Prüfblock mit Nachbarn:
    - `test_cli_aufgaben`, `test_aufgaben_liste`, `test_aufgaben_zustaendigkeit`,
      `_erzeugung`, `_einstellungen`, `_repository`, `_erinnerung`: 96 passed;
    - `test_aufgaben_benachrichtigung`, `test_cli_nachfordern`: 55 passed.

### Prüfung des Abschnitts A (Schritte 0–4)

Eine unabhängige Prüfung des Abschnitts A ergab sieben Befunde (F1–F7, keiner „Hoch“).
Jeder Befund wurde am Code nachgeprüft (Proben und Mutanten unter
`/opt/accounti/.claude/arbeit/p2/pruef-A/`); alle sieben treffen zu. Behoben wurde
testgetrieben: Code-Änderungen mit Test zuerst rot, reine Testlücken mit
Mutationsnachweis (Mutation zurückgenommen, `git diff` leer; Skript
`/opt/accounti/.claude/arbeit/p2/nach-a/mutiere.py`).

| Nr | Schwere | Urteil | Befund | Umgang | Commit |
|---|---|---|---|---|---|
| F1 | Mittel | bestätigt (Testlücke) | Kein Test prüft, dass `Fristwerte.vier_augen` der **wirksame** Schalter aus der Datenbank-Version ist (T1/F4); der Mutant `vier_augen=einstellungen.vier_augen` überlebte | `test_steuer_fristenliste.py::test_fristwerte_wirksamer_schalter` (Datei mit `quelle: datei` bzw. `festgelegt: [elster]` und `vier_augen: false`, Version an, parametrisiert) und `test_cli_fristen.py::test_wirksamer_schalter_aus_der_datenbank` (`einstellungen setzen elster.vier_augen true`, eigene Konfiguration, Freigabe ohne Vermerk → „vorbereitet“); Mutant rot | 4feab69 |
| F2 | Mittel | bestätigt (Fehler) | Künftiger Zeitraum vor der Untergrenze als „vorbereitet/bald/wartet auf Freigabe“, verschwindet nach der Frist still (fail-open) | wie ohne Meldeweg: `OFFEN`, `UEBRIG`, `meldeweg` aus, ohne Ziel (W11 ergänzt, W13 neu); CLI-Zeile „noch keine Freigabe“ nur für Meldearten ganz ohne Meldeweg. Tests `test_steuer_fristenliste.py::test_vor_der_untergrenze_neutral_auch_kuenftig`, `test_cli_fristen.py::test_vor_der_untergrenze_neutral_ohne_meldezeile` (beide zuerst rot) | 4c7b808 |
| F3 | Niedrig | bestätigt (Testlücke) | Berichtigung „1 von 2“ in `bereite_meldungen` und erste Person dazu ungetestet | Prüfungen in `test_offene_fristen_d6a`; Mutanten (ohne `berichtigung`-Zweig, `_erste_person` nur für `stand`) rot | 1776abd |
| F4 | Niedrig | bestätigt (Testlücke) | Listenform: `--dauerfrist`, `--oss` (Standard `mandant.oss`), `--bundesland`, 12 Monate als Standard, Stand-Text „1 von 2 (Person)“/„Berichtigung …“ und Farben ungetestet | fünf CLI-Tests (`test_ab_und_json_ohne_monate_sind_zwoelf`, `test_dauerfrist_und_bundesland_fuer_alle_jahre`, `test_oss_aus_mandant_je_quartal_ohne_option`, `test_stand_text_mit_erster_person_und_berichtigung`, `test_farben_ueberfaellig_rot_heute_gelb` mit fest farbiger Konsole); alle acht Mutanten rot | 07626a4 |
| F5 | Niedrig | bestätigt (Abweichung) | Kalender las `elster.zm_zeitraum` nicht, Hilfe zu `--zm` sagte es für beide Formen | Kalender liest das Feld (D6), Hilfe stimmt jetzt; `test_cli_fristen.py::test_kalender_liest_zm_zeitraum` (zuerst rot) | 30da7b3 |
| F6 | Niedrig | bestätigt (Testlücke) | Offene Obergrenze `faellig_am < heute + 12 Monate` und Nebensortierung nach Art über Jahre ungetestet | `test_fenster_obergrenze_offen` (ohne/mit Meldeweg, ZM), Reihenfolge am 10.02.2027 in `test_sondervorauszahlung_mit_dauerfrist_protokoll`; Mutanten (`<= ende`, `> ende` in beiden Zweigen, Sortierung ohne `art`) rot | 1776abd |
| F7 | Niedrig | bestätigt (Testlücke + Fehler) | `--faellig --stichtag` ungetestet; `--person` ohne passenden Filter still übergangen | `test_cli_aufgaben.py::test_faellig_mit_stichtag` (Mutant `date.today()` rot); `--person` sonst Exit 2, Hilfe nennt den Geltungsbereich; `::test_person_ohne_passenden_filter_ist_fehler` (sieben Fälle, zuerst rot) | 5e2e078 |

- **Tests danach:** `test_steuer_fristenliste` 33, `test_cli_fristen` 21,
  `test_cli_aufgaben` 30, `test_aufgaben_liste` 12, `test_elster_meldestand` 25.
- **Prüfblock mit Nachbarn** (26 Dateien: die fünf, `test_steuer_fristen`,
  `test_cli_einstellungsquelle`, `test_erweiterungen`, `test_cli_gesellschaft`,
  `test_lader_golden`, `test_lader_umbau`, `test_einstellungen_inventar`,
  `test_elster_konfiguration`, `test_elster_vier_augen(_schalter)`, `test_elster_ustva`,
  `test_elster_dauerfrist`, `test_elster_uebermittlung`, `test_elster_protokoll`,
  `test_aufgaben_zustaendigkeit`, `_erzeugung`, `_einstellungen`, `_repository`,
  `_erinnerung`, `_benachrichtigung`, `test_cli_nachfordern`): 631 passed, mit und ohne
  `GITHUB_ACTIONS=true`.
- `ruff check`, `ruff format --check`, `mypy src/` (venv, 2.5, 2.5 mit 3.11) grün.

### Schritt 5

- **Gebaut:**
  - `elster/ustva.py`: `lade_vorbereitung` und `vorbereitungen` (D8). Beide laden
    Buchhaltung, Elster und USt-IdNr.-Prüfung über die private `_Grundlage`, OSS je Zeitraum
    (Quartal), und rufen `bereite_vor(…, konfiguration=str(pfad) if pruefregeln else None,
    test, heute, daten=)`. `bereite_vor` hat `daten: _Daten | None = None`, `pruef_befunde`
    hat `heute` (Stichtag der Prüfregeln, sonst `date.today()`).
  - `elster/freigabe.py`: `InhaltGeaendertError(FreigabeError)`; `gib_frei(…, gesehen=)`
    prüft vor `speichere`, also vor jedem Schreiben und vor der Fehler-Sperre. Die lokale
    Liste in `speichere` heißt `hinweise_gesehen`.
  - `befehle/ustva.py`: `Lauf.heute`, `Lauf.vorbereiten` ruft `lade_vorbereitung`;
    `ustva --stichtag` (Callback, nur lesend); `als_json` mit `werte_hash`;
    `ustva freigeben --gesehen HASH` (Probe vor dem Einmalcode und Schreiben).
- **Abweichungen:**
  - W14: `ustva --stichtag X freigeben …` (Option des Callbacks **vor** dem Unterbefehl)
    nahm Typer an und überging sie still. Jetzt endet das mit Exit 2 und der Meldung
    „--stichtag gilt nur für die Anzeige …“ (D23: kein Stichtag für schreibende Befehle;
    auch nicht für `pruefen`, das der Plan nicht nennt). Ein ungültiges Datum ist ebenfalls
    Exit 2 (wie `fristen --ab`).
  - W15: `Lauf` behält seine geladenen Felder (`buchhaltung`, `einstellungen`, …): `sitzung`
    lädt sie weiter vorab, damit ein Konfigurationsfehler sauber mit Exit 2 endet, und
    `uebermitteln`/`dauerfrist` nutzen sie. `lade_vorbereitung` lädt die Konfiguration
    deshalb ein zweites Mal (kleine YAML-Last, dafür eine Vorbereitung für CLI und Web).
  - `InhaltGeaendertError` nennt den Zeitraum und `accounti ustva --period …` zum neuen
    Anzeigen; ein leerer `gesehen` (`""`) zählt als abweichend, nur `None` heißt „nicht
    geprüft“ (CLI ohne `--gesehen` wie bisher).
- **Tests:**
  - `test_elster_ustva.py`: 30 passed, davon 6 neu. Rot gesehen: 5 mit `ImportError`
    (`lade_vorbereitung` fehlte); `test_pruef_befunde_mit_heute` zusätzlich im Verhalten
    (Mutant `date.today()` statt `heute` rot). `test_vorbereitungen_laedt_grunddaten_einmal`
    zählt `_Daten` (genau einmal) und die Abfragen auf `buchungssaetze` (zwei Zeiträume so
    viele wie einer); Mutant `daten=None` rot.
  - `test_elster_vier_augen.py`: 31 passed, davon 4 neu (der Abweichungs-Test für beide
    Schalterstellungen). Rot: `TypeError` (`gesehen`), `ImportError`
    (`InhaltGeaendertError`); Mutant `if False:` statt des Abgleichs: 3 rot.
    `test_speichere_hinweise_unveraendert` ist eine reine Testlücke (grün vor der
    Umbenennung); Mutant „nur Hinweise statt aller Nicht-Fehler“ rot.
  - `test_cli_ustva.py`: 25 passed, davon 5 neu. Rot im Verhalten: `KeyError: werte_hash`,
    `--stichtag`/`--gesehen` unbekannt (Exit 2 statt 0), „--stichtag“ nicht gemeldet.
  - Prüfblock mit Nachbarn (`test_elster_ustva`, `_vier_augen`, `_protokoll`,
    `_vier_augen_schalter`, `_dauerfrist`, `_jahreswechsel`, `_zahllast`, `test_cli_ustva`,
    `test_cli_zm`, `test_cli_rechte_freigaben`, `test_cli_elster`): 172 passed;
    `test_api_web_nachpruefung`, `test_api_einstellungsstand`, `test_integrationen_lauf`:
    94 passed.
  - `ruff check`, `ruff format --check`, `mypy src/` (venv, 2.5, 2.5 mit 3.11) grün.

### Schritt 6

- **Gebaut:**
  - `zahlung/freigabe.py`: `LaufStand`, `stand_der_freigabe`, `stand_der_freigaben_fuer`
    (D10). Gemeinsam mit `_freigaben_fuer` nutzen sie die reine Hilfe `_personen`
    (Freigaben genau dieses Inhalts, in der Reihenfolge des Protokolls, jede Person
    einmal). `fehlt_zweite` = `vier_augen` und Lauf im Entwurf und mindestens eine
    Person.
  - `db/repo_zahlung.py`: `lade_protokolle` (eine Abfrage mit `IN`, je Lauf nach `nr`
    sortiert); `lade_protokoll` und `lade_protokolle` teilen `_protokolleintrag`.
  - `buchung/pruefschlange.py`: `aelteste_offen` (`MIN(datum)`); die Bedingungen von
    `anzahl_offen` stehen in `_offen()` und gelten für beide.
- **Abweichungen:**
  - W16: Die Schnittstelle nannte `lade_protokolle(session, lauf_ids: Collection[int]) ->
    dict[int, list[Protokolleintrag]]`. Im Code heißt das Modell `LaufProtokoll`, und das
    Protokoll verweist über `lauf_id` (UUID) auf den Lauf. Deshalb
    `lade_protokolle(session, lauf_ids: Collection[UUID]) -> dict[UUID,
    list[LaufProtokoll]]`; `stand_der_freigaben_fuer` gibt wie geplant `dict[int,
    LaufStand]` je Laufnummer zurück. Ohne Läufe wird nichts abgefragt (`{}`).
  - W17: `fehlt_zweite` nur im Entwurf: Ein freigegebener Lauf (auch einer, der vor dem
    Einschalten von `vier_augen` mit einer Person freigegeben wurde) wartet auf niemanden.
- **Tests:**
  - `test_zahlung_freigabe.py`: 16 passed, davon 5 neu. Rot zuerst mit `ImportError`,
    dann gegen ein Gerüst (leerer `LaufStand`, `{}`) im Verhalten: 3 von 5 rot (die beiden
    ohne Freigabe sind beim Gerüst zufällig richtig). Der Protokoll-Test zählt die
    Abfragen auf `zahlungslauf_protokoll` (genau eine für drei Läufe).
  - `test_pruefschlange.py`: 50 passed, 1 übersprungen (PostgreSQL), davon 2 neu. Rot
    gegen das Gerüst `return None`: 1 von 2 (der leere Fall ist beim Gerüst richtig).
  - Mutanten rot: ohne Entwurfs-Bedingung (2), ohne Inhaltsvergleich (1), ohne Ausschluss
    der zurückgestellten (2), Protokoll absteigend sortiert (1).
  - Prüfblock (`test_zahlung_freigabe`, `test_pruefschlange`, `test_cli_zahlung`,
    `test_opos_zahlungslauf`, `test_zahlung_pruefung`, `_sepa`, `_datei`,
    `test_api_pruefen`, `test_api_navigation`): 194 passed, 1 übersprungen.
  - `ruff check`, `ruff format --check`, `mypy src/` (venv, 2.5, 2.5 mit 3.11) grün.

### Schritt 7

- **Gebaut:**
  - Paket `uebersicht/`: `__init__.py` (Datenklassen, `Stufe` — von `steuer/fristenliste`
    hierher verschoben, dort weiter importierbar —, `stufe_zum`, `ziel_registriert`,
    `lade_uebersicht`, `als_dict`), `karten.py` (eine Ladefunktion je Karte, `KARTEN`
    in der Reihenfolge A13, `KENNZAHLEN = None`), `einstellungen.py`
    (`Uebersichtseinstellungen`), `system.py` (`Systemlage`, `lade_systemlage`).
  - `db/repo_auth.py`: `gibt_gesperrte` (eine `EXISTS`-Abfrage über Rollenzuordnung und
    Benutzer, Browser- oder CLI-Sperre). `db/repository.py`: `anzahl_belege`.
  - `api/registry.py`: `registrierte_ziele` (Pfade der Navigation und GET-Endpunkte,
    Vorlagen bleiben). `api/geruest.py`: `AndereGesellschaft`, `zaehle_andere`.
  - `befehle/uebersicht.py`: `accounti uebersicht [--json] [--rolle R]… [--person P]
    [--stichtag D] [--db] [--config]`.
- **Abweichungen:**
  - W18: `Uebersichtseinstellungen` ist keine Datenklasse mit geladenen Werten, sondern
    liest jeden Abschnitt erst, wenn eine Karte ihn braucht, und merkt ihn sich
    (`aufgaben()`, `zahlung()`, `fristwerte(jahre)`, `wj_beginn()`); es gibt kein
    `lade_uebersichtseinstellungen(pfad, heute)`. Grund: D21a verlangt, dass
    `lade_uebersicht` die Lesefehler **je Karte** fängt — bei vorab geladenen Werten gäbe
    es dort nichts zu fangen. Außerdem hängen die Fristwerte vom Fenster ab, das seit F14
    die Geschichte der Datenbank kennt (`jahre_im_fenster(heute, 12, geschichte)`);
    `(pfad, heute)` reicht dafür nicht. Als „nicht lesbar“ gilt zusätzlich ein
    `KonfigurationError` (ungültiger Abschnitt): Die Startseite soll auch dann nicht mit
    500 enden (Begründung von D21a); die Ursache steht nur im Protokoll (Typname).
  - W19: `Eintrag` hat zusätzlich `stand: str | None` (msgid des Stands: Freigabe D5/D10,
    Frist D6a, Kontozustand). `Uebersicht` hat `alles_erledigt` und `dringend` (Satz der
    Begrüßung, D17: überfällige, dann heute fällige Karten, zusammen höchstens drei).
    `ziel_registriert` (Pfad ohne Query und Anker; `{name}` steht für ein Pfadstück) und
    `stufe_zum` liegen im Paket, damit Web und CLI dieselbe Regel nutzen.
  - W20: `zaehle_andere(lesezugriff, punkte, gesellschaften, rechte_je)` ist `async` und
    gibt für **jede** Gesellschaft mit Rechten `AndereGesellschaft(gesellschaft, zahlen)`
    zurück, auch für die aktive: Das Web braucht deren Zahlen für die Navigation
    (`ZAHLEN_AKTIV`). Die CLI lässt die aktive weg; sie ruft die Funktion mit
    `asyncio.run` und eigenem `Lesezugriff`. `kontext_fuer` kommt mit `Zaehlkontext` in
    Schritt 9.
  - W21: Die Beleg-Teilzahl zählt mit `anzahl_belege` (eine `COUNT`-Abfrage) statt
    `len(lade_belege(…))` (lädt alle Belege mit Positionen; A19).
  - W22: Jahresabschluss: „längstens sechs Monate nach dem Ende“ heißt bis zum letzten Tag
    des sechsten Monats danach (WJ bis 31.12.: 30.06.; bis 30.06.: 31.12.), wie § 264
    HGB „in den ersten sechs Monaten des Geschäftsjahrs“. Der Beginn kommt aus
    `lade_wirtschaftsjahr_beginn` (liest nur dieses Feld) statt `lade_datev` — eine
    fehlerhafte Beraternummer hält die Übersicht nicht auf.
  - W23: Fristen-Karte: Die vierte Zeile (AK11) ist die nächste **künftige**, nicht
    übermittelte USt-VA; sonst wäre bei einer überfälligen USt-VA keine nächste dabei.
    Füllzeilen überspringen übermittelte Fristen. `naechste_frist` ist die nächste
    künftige, nicht übermittelte Frist jeder Art. Das Beispiel am 01.12.2026 (D6a,
    `test_ak11_ustva_auch_hinter_zm_und_oss`) ergibt ZM 10/2026 (fällig 25.11., sechs
    Tage überfällig, also offen), ZM 11 (28.12.), ZM 12 (25.01.2027) und als vierte Zeile
    die USt-VA Q4 (10.02.2027); der Plan nannte statt ZM 10 die OSS Q4, ohne die überfällige
    ZM zu sehen. Ohne offenen Eintrag steht die Karte in „Erledigt“.
  - W24: Prüfhinweise: Die Zahlen brauchen das Ziel `/aufgaben` (A16), der
    Jahresabschluss-Hinweis `/hilfe/{thema}`; fehlt beides, gibt es die Karte nicht. Die
    Zahlen haben Stufe `UEBRIG` (überfällige Prüflauf-Aufgaben hebt schon die
    Aufgaben-Karte). Titel ist `Prueflauf.beschreibung`, die Art steht in `werte["art"]`
    für `ART_TEXT` der Seite (Schritt 11/12).
  - W25: CLI: Die Systemlage liest sie über `systemsitzung` wie die anderen Befehle (legt
    eine fehlende Systemdatenbank an); die anderen Gesellschaften nur lesend über den
    Lesezugriff. In Schritt 7 sind `/steuern/fristen` und `/aufgaben` noch nicht
    registriert, deshalb zeigt `accounti uebersicht` Fristen und Aufgaben erst ab Schritt 9;
    die CLI-Tests prüfen bis dahin Prüfen, Freigabe, Prüfhinweise und Einrichtung.
  - Die msgids der Übersicht stehen noch nicht in `i18n/en.yaml`: `test_i18n_katalog`
    prüft nur `api/` und die Vorlagen, Einträge ohne Verwendung dort wären verwaist.
    Schritt 12 (Seite) trägt sie mit ihrer Verwendung ein.
- **Tests:**
  - `test_uebersicht.py`: 43 passed (neu; Hilfen in `tests/uebersicht_hilfe.py`). Rot gegen
    ein Gerüst (leere Übersicht, `NotImplementedError`, `gibt_gesperrte` = `False`): 42
    von 43 im Verhalten; grün von Anfang an war `test_ziel_registriert_ohne_query_und_mit_vorlage`
    (die Funktion stand schon im Gerüst) — Mutant „Vorlage passt auf mehrere Pfadstücke“
    rot.
  - `test_cli_uebersicht.py`: 8 passed (neu). Rot gegen ein Gerüst, das `{}` ausgibt: 8 von
    8.
  - Mutanten rot: Bankwarnung ab genau drei Tagen (1), Begrüßung mit „bald“ (1),
    `gibt_gesperrte` ohne CLI-Sperre (1), Vorlage über mehrere Pfadstücke (1).
  - Prüfblock (`test_uebersicht`, `test_cli_uebersicht`, `test_steuer_fristenliste`,
    `test_cli_fristen`, `test_aufgaben_liste`, `test_api_navigation`, `test_api_geruest`,
    `test_api_gesellschaften`, `test_auth_repo`, `test_cli_gesellschaft`,
    `test_cli_einstellungsquelle`, `test_erweiterungen`, `test_i18n_katalog`,
    `test_elster_meldestand`): 277 passed.
  - `ruff check`, `ruff format --check`, `mypy src/` (venv, 2.5, 2.5 mit 3.11) grün.

### Schritt 8

- **Gebaut:**
  - Sprite mit `clipboard-check` und `circle` (38 Symbole, 6 812 Bytes), erzeugt aus dem
    Tarball in `$A/p2/lucide/` (eigener, leerer Ordner); `LIZENZ-lucide.txt` neu,
    `THIRD-PARTY.md` nennt 38 Symbole.
  - `_komponenten.html`: `status("neutral", …)` mit `circle`; `karte(…, kennzahl=(zahl, satz,
    href), anzahl_ziel=href)`; neu `meldezeile`, `filterpillen`, `verlauf`,
    `gesellschaftszeile`. Alle stehen hell und dunkel auf `/muster` im neuen Abschnitt
    „Übersicht und Aufgaben“ (mit Begrüßung, Karte mit Knopf, Karte mit Navigationslink,
    Kennzahl als Link).
  - `accounti.css`: N1, N3, N5–N9 und die Handyregel `.karte-fuss .karte-aktion` (volle
    Breite, 2,75rem) im 40rem-Block. Wo es ging, hängen die neuen Selektoren an
    vorhandenen Regeln (Symbolfarben der Hinweise, `.knopf-primaer`, `.segment-pille`,
    Nebentext, `.karte-liste`). **CSS: 37 001 → 38 173 Bytes** (+1 172; Grenze 40 960, frei
    2 787).
- **Abweichungen:**
  - W26: `filterpillen(beschriftung, pillen, aktiv)` statt `filterpillen(pillen)`, wie
    `reiter`: Eine `nav` braucht einen Namen (es gibt mehrere auf der Seite), und die aktive
    Pille ergibt sich aus dem Schlüssel. `pillen` = `(schluessel, text, href[, anzahl])`.
  - W27: N1 ist eine Klasse, kein Makro. `.begruessung` trägt ihre Größe selbst (28 px,
    unter 64rem 22 px) und ihren Rand (`margin:0`), damit `/muster` sie in einem `h4` zeigen
    kann, ohne ein zweites `h1` auf die Seite zu setzen.
  - W28: `meldezeile(art, text=none, wort=none, element="p")`: zusätzlich die Art `info`
    (neutrale Zeilen wie „älteste seit …“), Text auch als Aufruf (Befehlshinweis mit
    Markup), `element="li"` für Kartenlisten. `gesellschaftszeile(z)` (D15/N6) ist ein
    Makro: verstecktes `kuerzel`, drei Knöpfe `.knopf-still` mit `name="weiter"` (`/`,
    `/pruefen`, `/freigaben`); das Lesen von `weiter` in POST `/gesellschaft` kommt mit der
    Seite. `verlauf(eintraege)` nimmt `(art, kopf, zeit, text)`, `zeit` schon formatiert.
  - W29: `circle` stammt von Feather; der Lizenztest zählt deshalb 23 statt 22 Symbole im
    MIT-Teil (`test_symbole.py::test_lizenz_isc_und_mit_beigelegt`).
  - Die msgids der Musterseite stehen in `i18n/en.yaml` (dort gelesen von
    `test_i18n_katalog`), dazu „nichts offen“.
- **Tests:**
  - `test_komponenten.py`: 8 neu (Status neutral, Kennzahl/Anzahl als Link, Meldezeile,
    Filterpillen, Verlauf, Gesellschaftszeile, Begrüßung auf dem Handy sichtbar, Kartenaktion
    schmal) — alle 8 zuerst rot (fehlende Makros bzw. Parameter, Schlüssel `neutral`, CSS-Regeln
    fehlten).
  - `test_api_muster.py::test_p2_bausteine_auf_der_musterseite` neu, zuerst rot.
  - `test_symbole.py::test_sprite_budget_und_ids` auf 38 umgestellt, zuerst rot.
  - Prüfblock (`test_api_vorlagen`, `test_design_token`, `test_api_bestand_design`,
    `test_komponenten`, `test_api_muster`, `test_symbole`, `test_i18n_katalog`,
    `test_api_gesellschaften`): 223 passed.
  - `ruff check`, `ruff format --check`, `mypy src/` (venv, 2.5, 2.5 mit 3.11) grün.

### Schritt 9

- **Gebaut:**
  - `registry`: `Bereich.AUFGABEN` (nach Freigaben), `Zaehlkontext(konfiguration, quelle,
    heute)`, `Navigationspunkt.zaehler_fuer` (letztes Feld) und die Eigenschaft `zaehlt`
    (Zähler oder Zähler mit Kontext).
  - `geruest`: `zaehlfunktionen(punkte, rechte, kontext=None)` mit den Kontext-Zählern
    zuletzt; `zaehlkontext(dienste, g)`; `geruest()` gibt den Kontext der aktiven
    Gesellschaft mit; `gesellschaften_mit_zaehlern` zählt über `zaehle_andere(…,
    kontext_fuer)` (je Gesellschaft ihre Konfiguration und Zählquelle) und setzt weiter
    `ZAHLEN_AKTIV`.
  - `dienste`: `ZAEHLER_QUELLE_WARTEN = 1`, `zaehlquelle(kuerzel)` (zweite, behaltene
    Quelle je Datenbank), in `schliesse` freigegeben.
  - `lesezugriff.zaehle`: `lauf()` unter `neuer_stand(web=True)`, fertige Zähler unter einer
    Sperre; bei Fristablauf die Kopie, `None` nur ohne fertigen Zähler.
  - `freigaben.freigaben_zaehler(kontext)`: Läufe im Entwurf + `bereite_meldungen` der
    Fristenliste (Fenster `uebersicht.karten.MONATE`), Fristwerte unter `mit_quelle`.
    `laeufe_im_entwurf` bleibt der Zähler ohne Kontext.
  - Neu `api/seiten/steuern.py` (Steuern → `/steuern/fristen`, `calendar`, `LESEN`, ohne
    Zähler) und `api/seiten/aufgaben.py` (Aufgaben → `/aufgaben`, `clipboard-check`,
    `LESEN`, Zähler `aktive_aufgaben` per `COUNT` über das neue
    `repo_aufgaben.anzahl_aufgaben`); beide GET-Routen mit `erfordert(Recht.LESEN)`, Vorlagen
    `steuern_fristen.html` (`h1` „Fristen“, Leerzustand mit Link `/hilfe/steuern#fristen`)
    und `aufgaben.html` (Leerzustand mit `/hilfe/aufgaben#aufgaben` bzw. die Zahl der
    aktiven Aufgaben).
  - `Hilfethema.AUFGABEN`; `HILFE[STEUERN]` und `HILFE[AUFGABEN]` mit je einem Abschnitt
    (`fristen`, `aufgaben`); englische Texte in `i18n/en.yaml`.
  - `accounti uebersicht`: die anderen Gesellschaften zählen mit Kontext (je Gesellschaft
    `DatenbankQuelle(g.datenbank, wartezeit=ZAEHLER_QUELLE_WARTEN)` und der Stichtag), wie
    das Web (D30).
- **Abweichungen:**
  - W30 Leistung (D14): `freigaben_zaehler` nimmt **keinen** Schnappschuss der Einstellungen,
    wenn keine Meldeart eine Geschichte hat (`erster_zeitraum()` überall `None`). Dann ist
    jeder Eintrag der Fristenliste neutral (`meldeweg` aus, `_ueber_accounti`), und
    `bereite_meldungen` wäre leer. So kostet der Zähler ohne Meldeweg über accounti nur die
    Abfragen der Läufe und der Geschichte, keine Wartezeit auf eine gesperrte
    Einstellungen-Datenbank. Test `::test_freigaben_zaehler_ohne_meldeweg_liest_keine_einstellungen`.
  - W31 `zaehle_andere` baut **alle** Kontexte, bevor das erste Zählen beginnt.
    `zaehlquelle` hält kurz `Dienste._sperre`; liefe das in den Koroutinen nach dem ersten
    `await`, verbände ein Pool-Thread der vorigen Gesellschaft, während die Sperre gehalten
    wird. `tests/test_bindung_web.py::test_binden_ohne_init_db_und_ohne_globale_sperre` hat
    genau das gefunden (rot, danach dreimal grün). *Überholt durch Prüfung B, B1:*
    `zaehlquelle` nimmt jetzt nur `Dienste._quellensperre`, die nie über I/O gehalten
    wird; die Kontexte entstehen weiter vor dem ersten Zählen.
  - W32 Die Seiten `/steuern/fristen` und `/aufgaben` zeigen bis Schritt 10/11 einen
    Platzhalter mit Leerzustand. `/aufgaben` nennt bei aktiven Aufgaben deren Zahl und den
    Befehl `accounti aufgaben`, damit die Seite nicht „keine Aufgabe“ sagt, während der
    Zähler eine Zahl zeigt. `LEERE_LISTEN` bleibt für Schritt 10/11.
  - W33 Der Zähler „Freigaben“ zählt Läufe und USt-VA ohne Blick auf die Rechte der Person
    (wie die Sammelseite `/freigaben`, die alle mit `LESEN` lesen; `Zaehlkontext` hat keine
    Rechte, D14). Die Karte „Wartet auf Freigabe“ zeigt Läufe nur mit
    `ZAHLUNG_FREIGEBEN` und Meldungen nur mit `STEUER_FREIGEBEN`. Für eine Rolle mit nur
    einem der beiden Rechte kann der Zähler also größer sein als die Karte. Mit den
    Standardrollen (Freigeber und Verwalter haben beide Rechte) sind die Zahlen gleich.
  - Umgestellt statt gelöscht: `test_api_navigation` (`STUBS` ohne `/steuern`,
    `OHNE_FREIGABE`/`MIT_FREIGABE`, `::test_bereich_ohne_seite_entfaellt`,
    `::test_zaehler_im_geruest`, `::test_zaehler_fehler_laesst_nur_den_zaehler_weg`,
    `::test_menue_ohne_js`), `test_api_hilfe` (`::test_jeder_bereich_hat_eine_hilfeseite`,
    `::test_fehlende_hilfe_wird_gemeldet` mit dem Stub „Bank & Zahlungen“ statt Steuern),
    `test_api_gesellschaften::test_kaputte_datenbank_ist_nicht_erreichbar` (die Tabelle
    `aufgaben` fällt mit weg, sonst bliebe der Aufgaben-Zähler und die Gesellschaft wäre
    erreichbar — *zurückgenommen in Prüfung B, B4:* der Test steht wieder wie in P1, das
    Verhalten ist wiederhergestellt), `test_api_app::test_navigation_nur_mit_recht` (Betrachter sieht jetzt
    auch Steuern und Aufgaben), `test_cli_uebersicht::test_text_ausgabe_nennt_ziele`
    („Erledigt: Fristen, Aufgaben & Rückfragen, Prüfhinweise“, weil beide Ziele jetzt
    registriert sind).
- **Tests:**
  - `test_api_navigation.py` (34): 10 neue Funktionen (13 Fälle), dazu 9 umgestellte
    Fälle. Rot vor der Umsetzung: 23 Fälle, im Verhalten (Reihenfolge, Zahlen, fehlende
    Seiten) bzw. bei `zaehlquelle`/`Zaehlkontext` als fehlendes Attribut.
  - `test_api_lesezugriff.py` (10): `::test_teilergebnis_bei_fristablauf` und
    `::test_zaehler_ohne_stand_liest_keine_datenbank_einstellungen` neu, beide rot im
    Verhalten; `::test_frist_bei_haengender_verbindung` unverändert grün.
  - `test_api_hilfe.py` (12), `test_api_gesellschaften.py` (19, davon
    `::test_zaehler_anderer_gesellschaft_mit_eigenen_einstellungen` neu, rot),
    `test_cli_uebersicht.py` (9, `::test_andere_zaehlen_ustva_mit_eigenen_einstellungen`
    neu, rot: 0 statt 1).
  - Matrix: `SEITEN` mit `GET /steuern/fristen` und `GET /aufgaben` (`LESEN`); `fachdaten`
    und `browserprobe_welt._bestand` legen die aktive Aufgabe Nr. 1 (`rueckfrage`) an,
    `_pfad` ersetzt `{nr}`. `HTMX_FORMEN` und `UMGESTELLT` mit beiden Routen.
  - Mutationen, alle getötet: ohne Schnellweg, Kontext-Zähler zuerst, kein Teilergebnis,
    ohne `neuer_stand`, Kontext der aktiven statt der eigenen Gesellschaft, Aufgaben-Zähler
    ohne Statusfilter.
  - Prüfblock (`test_api_navigation`, `test_api_hilfe`, `test_api_gesellschaften`,
    `test_api_geruest`, `test_api_lesezugriff`, `test_api_rechte_matrix`,
    `test_api_vollstaendigkeit`, `test_api_bestand_design`, `test_cli_uebersicht`,
    `test_uebersicht`, `test_i18n_katalog`, `test_api_app`, `test_bindung_web`): 311 passed,
    1 skipped. Nachbarn (`test_api_einstellungsstand`, `test_api_konto`, `test_api_rest`,
    `test_api_statisch`, `test_api_web_nachpruefung`, `test_api_htmx`, `test_api_sprache`,
    `test_api_server`, `test_aufgaben_repository`, `test_aufgaben_liste`,
    `test_einstellungen_leser`, `test_komponenten`, `test_api_muster`, `test_api_vorlagen`,
    `test_symbole`, `test_api_fehlerseiten`, `test_api_pruefen`, `test_bindung_struktur`,
    `test_api_anmeldung`, `test_api_csrf`, `test_api_belege`, `test_api_buchungen`,
    `test_design_token`, `test_api_schema`) grün.
  - `ruff check`, `ruff format --check`, `mypy src/` (venv, 2.5, 2.5 mit 3.11) grün.

### Prüfung des Abschnitts B (Schritte 5–9)

Eine unabhängige Prüfung des Abschnitts B ergab fünf Befunde (B1–B5; drei „Mittel“,
zwei „Niedrig“, keiner „Hoch“). Jeder Befund wurde am Code nachgeprüft: die Proben der
Prüfung als Tests im Repo (zuerst rot), die überlebenden Mutanten im Worktree erneut
(`/opt/accounti/.claude/arbeit/p2/nach-pruef-b/`, Skript `mutiere.py`, Ergebnisse
`b5-vorher.txt`/`b5-nachher.txt`). Alle fünf treffen zu. Behoben wurde testgetrieben:
Code-Änderungen mit Test zuerst rot (im Verhalten), reine Testlücken mit
Mutationsnachweis (Mutation zurückgenommen, Datei danach gleich).

| Nr | Schwere | Urteil | Befund | Umgang | Commit |
|---|---|---|---|---|---|
| B1 | Mittel | bestätigt (Fehler) | `geruest()` und `gesellschaften_mit_zaehlern` bildeten den Zählkontext im Event-Loop; `Dienste.zaehlquelle` nahm dabei die globale `Dienste._sperre`, die `_fabrik` über `init_db` und den Verbindungsaufbau hält. Hielt ein Arbeitsthread sie, stand der ganze Server (auch `/statisch`). Der Kontext entstand auch ohne Zählen (Fragmente, Fehlerseiten) | `Dienste._quellensperre` nur für `_quellen`/`_zaehlquellen`, nie über I/O gehalten (`DatenbankQuelle(…)` verbindet nicht); `quelle`, `zaehlquelle`, `schliesse` nehmen sie statt `_sperre`. `geruest()` bildet den Kontext nur, wenn es zählt (nicht für Fragmente und Fehlerseiten, nicht nach `ZAHLEN_AKTIV`). Tests `test_bindung_web.py::test_seite_nimmt_die_sperre_der_dienste_nicht_im_event_loop` (Spion auf `_sperre`; `/konto`, `/gesellschaft`, `/menue`, `/hilfe`; vorher `[False, False, True]`), `::test_gehaltene_sperre_haelt_andere_anfragen_nicht_auf` (`/konto`, `/hilfe`: gehaltene Sperre, `/statisch/accounti.css` < 0,5 s; vorher 2,81 s), `test_api_navigation.py::test_zaehlkontext_nur_wenn_gezaehlt_wird` (vorher `['a', 'a']` für Fragment und 404) — alle zuerst rot | 29141c5 |
| B2 | Mittel | bestätigt (Fehler) | Gesellschaftszeile (Makro) und CLI zeigten „nichts offen“, wenn eine Zahl fehlte (Freigaben-Zähler in der Frist, D14) — fail-open bei Freigaben, gegen D15; der Komponententest schrieb das fest | `AndereGesellschaft.erlaubt` (die Bereiche, deren Zähler die Rechte erlauben), `vollstaendig` und `nichts_offen` (jede Zahl der Zeile — Prüfen, Freigaben, soweit erlaubt — da und 0); `GesellschaftsZeile.nichts_offen`; das Makro zeigt „nichts offen“ nur damit, sonst nur die Knöpfe der Zahlen über 0 (D15: fehlt eine Zahl, entfällt nur ihr Knopf). CLI: „nichts offen“ nur mit `nichts_offen`, fehlt eine Zahl „Zahlen unvollständig“ (W34). Tests `test_api_gesellschaften.py::test_nichts_offen_nur_mit_allen_zahlen_der_zeile` (hängende Zählquelle von b, Frist 0,5 s; Freigeber und Buchhalter), `test_cli_uebersicht.py::test_andere_haengender_freigaben_zaehler_ist_nicht_nichts_offen`, `test_komponenten.py::test_gesellschaftszeile_formular_mit_knoepfen_je_ziel` umgedreht — alle zuerst rot; Matrix `test_api_gesellschaften.py::test_andere_gesellschaft_erreichbar_und_nichts_offen` (9 Fälle); Mutant „nichts_offen ohne vollstaendig“ getötet | abde663 |
| B3 | Mittel | bestätigt (Testlücke) | Ohne Benutzer schützt nur das abschließende `gib_frei(…, gesehen=)` in `befehle/ustva.py` das Versprechen von `--gesehen`; ebenso das Fenster zwischen Probe und Einmalcode; leerer Hash. Mutanten M15 (ohne `gesehen=`) und M14 (`if gesehen and`) überlebten (86 passed) | `test_cli_ustva.py::test_freigeben_ohne_benutzer_mit_gesehen_abweichend` (`0…0` und `""`: Exit 1, „geändert“, keine Freigabe), `::test_freigeben_werte_aendern_sich_nach_der_probe` (echtes `befehlsrecht_oder_ende` mit Probe und Einmalcode, danach Spätbuchung: Exit 1, keine Freigabe), `test_elster_vier_augen.py::test_gib_frei_mit_leerem_gesehen_schreibt_nichts`; M15 von jedem der beiden CLI-Tests allein getötet, M14 von den Tests mit leerem Hash | dfa01a4 |
| B4 | Niedrig | bestätigt (Fehler) | Seit dem Aufgaben-Zähler (Schritt 9) galt eine Gesellschaft als erreichbar, wenn nur er gelang — die Zeile auf `/gesellschaft` stand still leer (Rückschritt zu P1 N2); der N2-Test war angepasst statt das Verhalten erhalten | `AndereGesellschaft.erreichbar`: nur mit mindestens einer Zahl der Zeile (Prüfen, Freigaben), die die Rechte zeigen; `GesellschaftsZeile.erreichbar` daraus. Der N2-Test `test_api_gesellschaften.py::test_kaputte_datenbank_ist_nicht_erreichbar` steht wieder ohne `DROP TABLE aufgaben` (zuerst rot: Zeile b ohne „nicht erreichbar“); Mutant „erreichbar wie vorher“ getötet. Die Zahlen der aktiven Gesellschaft für die Navigation (`ZAHLEN_AKTIV`) bleiben alle gezählten, auch Aufgaben | abde663 |
| B5 | Niedrig | bestätigt (Testlücken) | Mutanten überlebten: Prüfen-Knopf nur mit `BUCHEN` (M28), Rückfragen ohne Statusfilter (M4), `<` statt `<=` bei `BALD_TAGE` (M40), unbekannte `--person` erhält alle Gesellschaften (M46), Zählquelle mit `QUELLE_WARTEN` (M1), CLI-Zählquelle ohne Wartezeit (M3), `schliesse` ohne Zählquellen (M37), `vorbereitungen` mit `heute=None` (M17), `registrierte_ziele` mit POST (M35) — vorher alle überlebt, M3 inzwischen nur zufällig durch den B2-Test getötet | `test_uebersicht.py::test_ak9_karten_je_rolle` (Freigeber: „Prüfen starten“), `::test_rueckfrage_nur_offen_ist_neu`, `::test_stufe_bald_bis_einschliesslich_sieben_tage` (Funktion und Karte); `test_cli_uebersicht.py::test_andere_ohne_rolle_nicht` (`--person niemand` → `[]`), `::test_andere_zaehlquelle_wartet_kurz` (gesperrte Datei, Schnappschuss < 2 s); `test_api_navigation.py::test_zaehlquelle_wartet_kurz_und_eigen`, `::test_schliesse_gibt_alle_quellen_frei`, `::test_registrierte_ziele_nur_navigation_und_get`; `test_elster_ustva.py::test_vorbereitungen_mit_heute`. Alle neun Mutanten getötet, M1, M3 und M37 auch gezielt nur vom neuen Test | c4e2a55 |

- **Abweichungen dazu:**
  - W34 (B2) Für die CLI legt D15 keinen Text bei fehlender Zahl fest. Sie zeigt die
    Zahlen über 0 und „Zahlen unvollständig“, nie „nichts offen“ (wie das Web: keine
    Entwarnung). Das JSON bleibt gleich (`pruefen`/`freigaben` `null` = unbekannt oder
    ohne Recht, `erreichbar` nach B4).
  - W35 (B2, B4) Schnittstelle ergänzt: `AndereGesellschaft(gesellschaft, zahlen,
    erlaubt)` mit `vollstaendig` und `nichts_offen`, `GesellschaftsZeile.nichts_offen`,
    `geruest.ZEILENZAHLEN`, `Dienste._quellensperre`. Das Muster `/muster`
    (`AndereBeispiel`) trägt `nichts_offen=False`.
  - W36 (B1) Die Effekt-Probe läuft nur für `/konto` und `/hilfe`: Auf `/gesellschaft`
    wartet die Seite zuerst im Threadpool (`dienste.system()` unter `_sperre`), der
    Event-Loop bleibt dort schon vorher frei; den Kern deckt der Spion für alle vier
    Seiten.
- **Tests danach** (Endlauf, `schwer`, in drei Teilen; Dateiliste
  `/opt/accounti/.claude/arbeit/p2/nach-pruef-b/testdateien.txt`): 85 Dateien — die
  Abschnittsdateien der Schritte 5–9, die Nachbarliste der Prüfung und die Prüfblöcke
  aus Schritt 9 — 1 943 passed, 8 skipped, mit und ohne `GITHUB_ACTIONS=true` (je
  596 + 508 + 839). Neue bzw. umgestellte Fälle: `test_bindung_web` +6,
  `test_api_navigation` +4, `test_api_gesellschaften` +10 (1 umgestellt zurück),
  `test_komponenten` 1 umgestellt, `test_cli_uebersicht` +2 (1 erweitert),
  `test_cli_ustva` +3, `test_elster_vier_augen` +1, `test_uebersicht` +2 (1 erweitert),
  `test_elster_ustva` +1.
- `ruff check`, `ruff format --check`, `mypy src/` (venv, 2.5, 2.5 mit 3.11) grün.

### Schritt 10

- **Gebaut:**
  - `api/seiten/steuern.py`: `GET /steuern/fristen` mit `erfordert(Recht.LESEN)` und
    `gesellschaft_db`; `lade_fristen(s, pfad, heute)` (Geschichte, `fristwerte` über
    `jahre_im_fenster`, `fristenliste` mit `uebersicht.karten.MONATE`) im Threadpool,
    `heute = dienste.uhr().date()`. `ohne_meldeweg(eintraege)` nach W13 (Meldearten, bei
    denen kein Eintrag `meldeweg` hat). Dazu `FRISTART_TEXT`, `GRUND_TEXT` (Samstag,
    Sonntag), `STAND_TEXT` (Pille und Wort je Meldestand) und `MELDEZEILE` (USt-VA nach
    D6b, Sondervorauszahlung entsprechend).
  - Vorlage `steuern_fristen.html`: Seitenkopf mit Satz (GD 3.8), Meldezeilen (D6b), Tabelle
    „Steuerfristen der nächsten 12 Monate“ mit Zeilenkopf (`th scope="row"`: Art und
    Zeitraum), Datum (`<time>`, Nebenzeile „gesetzlich 10.04. · Samstag“), Resttage
    (überfällig = Pille `fehler` + „seit n Tagen“, heute = Pille `warn`, sonst „in n
    Tagen“, D3), Stand (Pille; mit Ziel als Link auf `/freigaben#ustva-…`; Berichtigung als
    zweite Pille; „freigegeben von …“ bei „1 von 2“), Fußtext; leer: Satz und Link
    `/hilfe/steuern#fristen`.
  - Filter `zeitraum` (`api/vorlagen.py`, über `i18n.monat`, „%(quartal)s. Quartal
    %(jahr)s“) und `datum_kurz` (`i18n.datum_kurz`: DE „10.04.“, EN ISO).
  - `geruest.brotkrumen`: auch die erste Seite eines Bereichs, die unter seinem Wurzelpfad
    liegt, trägt die Kette (W37).
  - CSS: Zeilenkopf in der Kartenform (`tbody th` als Block), 76 Byte; `accounti.css`
    38 249 Byte (Budget 40 960).
  - `i18n/en.yaml`: 28 Einträge; der Platzhaltertext aus Schritt 9 entfällt.
- **Abweichungen:**
  - W37 (D13, AK46) `brotkrumen()` lieferte für `/steuern/fristen` nichts: Der Pfad des
    Bereichs ist die Seite selbst, „unterhalb“ hieß bisher „Pfad beginnt mit Bereich + /“.
    Liegt der Pfad des Bereichs selbst unter einem Wurzelpfad (mehr als ein Abschnitt), trägt
    nun auch diese erste Seite die Kette „Steuern › Fristen“ (Steuern verlinkt auf
    `/steuern/fristen`, bis P16 weitere Steuerseiten bringt). Andere Bereiche (`/pruefen`,
    `/freigaben`, `/aufgaben`, `/`) bleiben ohne Kette (Test
    `test_api_geruest.py::test_brotkrumen_unterhalb_eines_bereichs` grün).
  - W38 (AK54) `LEERE_LISTEN["/steuern/fristen"]` bleibt leer: Mit leerer Datenbank ist die
    Fristenliste **nicht** leer (Voranmeldung standardmäßig monatlich, die künftigen
    Fristen stehen immer da). Der leere Zustand kommt nur ohne USt-Pflicht vor, die es als
    Wert noch nicht gibt (P5/P16). `::test_leer_ein_satz_und_ein_link` prüft ihn mit einer
    leeren Fristenliste (Satz, ein Link, ohne `role`, Sprungziel `#fristen` in der Hilfe).
  - W39 (D28) Die Zuordnungen stehen in `api/seiten/steuern.py` (dem Modul der Route aus
    Schritt 9), nicht in einem neuen `api/seiten/fristen.py`. Die Kurzformen (`USt-VA`,
    `ZM`, `OSS`, `Sondervorauszahlung`) stehen mit im Katalog, für die Karten in Schritt 12.
    Die Tabelle nennt in jeder Zeile die Langform (GD 3.8: Spalte Art); „USt-VA“ statt
    „Umsatzsteuer-Voranmeldung“ ab der zweiten Zeile wäre in der Kartenform je Karte
    missverständlich.
  - W40 (AK52) Der Zeilenkopf trägt `role="rowheader"`. Der Querschnitt
    `test_api_bestand_design.py::test_jede_tabelle_mit_caption_und_rollen` verlangte für jedes
    `th` `columnheader`; er prüft jetzt `th scope="row"` auf `rowheader` (umgestellt, nicht
    gelockert: jedes `th` braucht weiter seine Rolle).
  - W41 Resttage ohne Stufe in der Vergangenheit (übermittelt, mit laufender Berichtigung)
    zeigen „vor n Tagen“ ohne Pille — ohne Meldeweg und nach der Abgabe ist das nicht
    „überfällig“ (D6b, W3).
- **Tests:**
  - `test_api_fristen.py` (11, neu): die zehn aus dem Plan und `::test_heute_faellig_warn`
    (D3). Rot vor der Umsetzung: 11 failed, im Verhalten (keine Tabelle, keine Kette,
    Platzhalter statt Satz).
  - Umgestellt: `test_api_bestand_design.py::test_jede_tabelle_mit_caption_und_rollen` (W40).
  - Prüfblock (`test_api_fristen`, `test_api_bestand_design`, `test_api_vollstaendigkeit`)
    mit `test_api_geruest`, `test_i18n_katalog`, `test_design_token`, `test_cli_fristen`:
    211 passed. Nachbarn `test_api_navigation`, `test_komponenten`, `test_api_rechte_matrix`,
    `test_i18n`: 103 passed.
  - `ruff check`, `ruff format --check`, `mypy src/` (venv, 2.5, 2.5 mit 3.11) grün.

### Schritt 11

- **Gebaut:**
  - `api/seiten/aufgaben.py`:
    - `GET /aufgaben?filter=&art=`: `liste`/`zaehle_filter` für `a.benutzer.name` mit
      `aufgaben.rollen` der Gesellschaft und `heute = dienste.uhr().date()`; je Eintrag das
      Objekt aus `beschreibe` und die Tage bis zur Fälligkeit (`Eintrag`).
    - `GET /aufgaben/{nr}`: Detail mit Objektlink (`objektlink`), Verlauf
      (`lade_kommentare`), den Formularen je Recht und der Meldung aus `?erledigt=`.
    - `POST /aufgaben/{nr}/erledigen|zuweisen|kommentieren` über `_aktion` in der
      Reihenfolge von D11b: Recht (403, `verweigert` mit allen Rechten außer `LESEN`),
      `ascii_zahl` (404), `lade_aufgabe` (404), `version` (409 „Inzwischen geändert“),
      Vorbedingung (403/409/422), dann die Fachfunktion in `im_namen(a)` mit `jetzt` der
      Uhr; ein übriger `AufgabenError` → 409 (aus `AufgabeVeraltetError` wieder
      „Inzwischen geändert“). Mit htmx das Detail als Fragment, sonst 303 auf
      `/aufgaben/{nr}?erledigt=…`.
    - `ART_TEXT` (sechs Arten: die fünf Prüfläufe und `rueckfrage`), `STATUS_TEXT`,
      `PRIORITAET_TEXT`, `VERLAUF_TEXT`, `FILTER_TEXT`, `LEER_TEXT`, `ERLEDIGT`.
  - Vorlagen `aufgaben.html` (Seitenkopf mit Satz aus GD 3.3, stiller Link „Freigaben (n)“,
    Filterpillen, Meldezeile der Art mit „Alle Arten“, Tabelle mit Zeilenkopf, Fußtext,
    leer je Filter) und `aufgabe.html` (`#aufgabe`: Kopf „Nr. · Art“, h1, `angaben`,
    Abschnitt „Bearbeiten“ mit „Mir zuweisen“ und „Erledigt …“ im `aufklapper`, Verlauf mit
    Kommentarformular; Fehlerliste bei 422).
  - `db/repo_zahlung.laufnummer(s, id)` für den Link auf einen Zahlungslauf.
  - `i18n/en.yaml`: 43 Einträge; der Platzhaltertext aus Schritt 9 entfällt. Kein CSS
    (38 249 Byte).
  - Listen: `SEITEN` (GET `LESEN`, drei POSTs `EinesVon(≠ LESEN)`), `anfrage()` mit `text`
    und `version` aus der Fachdatenbank (`aufgabe_version`), `GLEICHLAUF` (die drei
    `test_ak62_…_wie_cli`), `HTMX_FORMEN` (GET-Detail „neue Seite“, POSTs „Detail der
    Aufgabe; ohne htmx 303“), `UMGESTELLT` `/aufgaben/{nr}`, `LEERE_LISTEN["/aufgaben"]`,
    dazu `FEHLERFAELLE["/aufgaben/{nr}"]` (422 mit Fehlerliste und `aria-invalid`).
- **Abweichungen:**
  - W42 (D12, T18) Der Plan nennt für `::test_beleg_fehlt_erledigen_nur_mit_buchen` die
    Rolle `freigeber` als die mit 403. Sie hat aber `buchung_freigeben`
    (`models/auth.py:70–76`) und darf nach D12 „Beleg fehlt“ erledigen. Der Test nimmt den
    `verwalter` (ohne `buchen` und `buchung_freigeben`); der Freigeber und der Buchhalter
    erledigen. Die 403-Seite nennt `buchhalter` und `freigeber`.
  - W43 (D11b) Innerhalb der Vorbedingungen steht das Recht des Belegprinzips (403) vorn,
    vor „nicht aktiv“ und der Begründung: Wer nicht darf, erfährt nichts über den Inhalt.
    „Nicht aktiv → 409“ gilt für Erledigen und Zuweisen; Kommentieren bleibt an einer
    erledigten Aufgabe möglich wie in der CLI (`kommentiere` prüft keinen Status, AK62).
    Das Detail einer erledigten Aufgabe zeigt darum nur das Kommentarformular. Die Version
    prüfen alle drei Aktionen (D11b 4).
  - W44 (A108, AK53) Die 422 ist keine Fehlerseite, sondern das Detail mit Fehlerliste, dem
    Feld mit `aria-invalid` und offenem „Erledigt …“ (wie die Arbeitsfläche); die Eingabe
    bleibt. 409 und 403 bleiben Fehlerseiten bzw. -fragmente.
  - W45 (LA1, D14) Der stille Link nimmt den Eintrag „Freigaben“ der Navigation aus
    `geruest.bereiche`: dasselbe Recht wie die Navigation und ihre Zahl (D14: Läufe plus
    bereite USt-VA), ohne zweite Zählung; fehlt die Zahl (Fragment ohne Zähler, Zähler zu
    langsam), steht „Freigaben“ ohne Zahl.
  - W46 (A115) Die Formulare tauschen `#aufgabe` (`hx-swap="outerHTML"`), nicht `#inhalt`:
    Brotkrumen, `#status` und `#netzhinweis` stehen in `main#inhalt` außerhalb des Blocks
    und gingen beim Tausch des Inhalts verloren.
  - W47 (D11) Objektlinks: Für den Zahlungslauf braucht der Link die Nummer
    (`repo_zahlung.laufnummer`); die Anker `#lauf-{nr}` bringt Schritt 13. Buchung und
    Beleg sind nur mit einer UUID verlinkt (sonst Text, kein toter Link).
  - W48 (D28-Grenze) Titel, `beschreibe()` und die Ereignisse im Verlauf („angelegt von
    system; zuständig: @buchhaltung“, „erledigt von jan“) bleiben deutsch wie in der CLI;
    die Seite übersetzt Arten, Stand, Filter, Beschriftungen und Meldungen. „Zuständig“
    zeigt „Rolle buchhaltung“ bzw. „unzugewiesen“ (A10) statt `@buchhaltung`/„gemeinsam“
    der CLI.
  - W49 Ein unbekannter Wert von `?filter=` gilt als „alle“ (kein 4xx, wie `?ansicht=` in
    `/pruefen`); `?art=` ist frei, eine unbekannte Art ergibt die leere Liste mit
    Meldezeile und „Alle Arten“.
  - W50 „Mir zuweisen“ fehlt, wenn die Aufgabe schon der Person gehört (keine Wirkung);
    den Abschnitt „Bearbeiten“ gibt es nur mit Zuweisen oder Erledigen.
- **Tests:**
  - `test_api_aufgaben.py` (30, neu): die 19 aus dem Plan (Filter fünfmal, leer je Filter
    fünfmal) und `::test_ohne_filter_alle`, `::test_zeilen_mit_art_objekt_zustaendig_faellig_stand`,
    `::test_englisch_ohne_deutsche_texte_der_oberflaeche`. Rot vor der Umsetzung: 28 failed
    im Verhalten (404, keine Tabelle, Platzhalter); grün schon vorher
    `::test_leer_je_filter[alle]` (Platzhalter aus Schritt 9) und
    `::test_nr_nicht_ascii_oder_zu_gross_404` (ohne Route) — Mutationsbeweis: `_nummer`
    ohne `ascii_zahl` (`int(nr)`) ergibt 500 für `/aufgaben/abc`, der Test wird rot.
  - Prüfblock `test_api_rechte_matrix`, `test_api_vollstaendigkeit`,
    `test_api_bestand_design`: 142 passed (vor den Listen rot: Matrix, Gleichlauf,
    htmx-Formen, Browserprobe). Nachbarn `test_api_aufgaben`, `test_cli_aufgaben`,
    `test_i18n_katalog`, `test_api_navigation`, `test_uebersicht`, `test_cli_uebersicht`,
    `test_aufgaben_liste`, `test_api_app`, `test_komponenten`, `test_api_geruest`:
    251 passed.
  - `ruff check`, `ruff format --check`, `mypy src/` (venv, 2.5, 2.5 mit 3.11) grün.

### Schritt 12

- **Gebaut:**
  - `api/seiten/start.py` neu (`kennzahlen` entfällt):
    - `lade_start(s, a, dienste, ziele, jetzt)` in **einem** `run_in_threadpool`: die
      Systemlage (`lade_systemlage` über `dienste.system()`, nur mit `VERWALTEN`) und
      `lade_uebersicht` mit `a.rechte`, `a.benutzer.name`,
      `Uebersichtseinstellungen(a.gesellschaft.konfiguration)`, den Zielen aus
      `registrierte_ziele(app.state.navigation, app.state.endpunkte)` und der Uhr der
      Dienste. Parallel dazu (`asyncio.gather`) `gesellschaften_mit_zaehlern`, nur mit
      mindestens zwei Gesellschaften. Dann `seite(…, teil="inhalt")`.
    - Ansicht je Karte (`kartenansicht`): Titel, Anzahl, bei Prüfen die erste Zeile als
      Kennzahl, Zeilen, Pille nach Stufe (überfällig/heute fällig, sonst die Warnung),
      Hauptaktion, Meldungen. `begruessung` (D17), `satz` (überfällig, heute fällig).
    - `KARTENTEXTE`: die 55 msgids aus `uebersicht/*.py`; nur sie werden übersetzt,
      alles andere ist Freitext. `_Wert`, `_Frist`, `_Liste` formatieren Datum, Zeitpunkt,
      Zeitraum und Fristnamen erst beim Rendern, in der Sprache der Seite.
  - `start.html` neu: Seitenkopf mit `h1.begruessung`, Satz und `<time>` (`datum_lang`);
    Hinweis „Einstellungen nicht lesbar — accounti einstellungen pruefen“; Abschnitt „Heute
    zu tun“ mit `.layout-karten` und `karte(ebene=3)`, Einträge als `.karte-liste`, Zahlen
    als Links, Beträge über `betrag` bzw. „•••“ mit unsichtbarem „Betrag verborgen“;
    Schalter „Beträge verbergen/zeigen“; Erledigt-Zeile (`meldezeile` ok); „Alles erledigt“
    (`leer`); „In anderen Gesellschaften“; Kennzahlen im `aufklapper` (nur mit
    `/auswertungen`).
  - `api/vorlagen.py`: Filter `datum_lang` mit den Wochentagen als msgids.
  - `api/geruest.py`: `GesellschaftsZeile.vollstaendig` (aus `AndereGesellschaft`).
  - `api/seiten/gesellschaft.py`: `POST /gesellschaft` mit `weiter` über `sicheres_ziel`
    (D15).
  - `i18n/en.yaml`: 60 Einträge neu, 4 verwaiste aus dem alten `start.html` entfernt. Kein
    CSS (38 249 Byte).
  - Listen: `HTMX_FORMEN[("GET", "/")]` „fragment“, `[("POST", "/gesellschaft")]` „303 auf
    weiter (Standard /)“.
- **Abweichungen:**
  - W51 (D21a, T9) Der Plan verlangt in `::test_einstellungen_nicht_lesbar_…`, dass
    `/freigaben` 500 bleibt. In Schritt 12 liest `/freigaben` die Einstellungen noch nicht
    (200); der Test prüft hier `/aufgaben` und `/steuern/fristen` mit 500. Die Prüfung für
    `/freigaben` kommt mit Schritt 13 (USt-VA-Karten mit Fristwerten) dazu.
  - W52 (F5, AK10) `::test_zahllast_laut_freigabe_gleich_freigaben_seite` heißt hier
    `::test_zahllast_laut_freigabe_auf_der_karte`: Zahl und „Zahllast laut Freigabe vom
    05.10.2026“ bleiben nach einer Spätbuchung, der Link zeigt auf `/freigaben#ustva-…`.
    Den Vergleich mit `/freigaben` ergänzt Schritt 13, denn erst dort zeigt die Seite die
    USt-VA-Werte.
  - W53 (D18) Die Systemlage lädt die Seite **nur** mit `VERWALTEN`, nicht nur deren
    `abweichungen`. Sperren und Schlüssel braucht allein die Karte „Einrichtung & Betrieb“,
    und die verlangt `VERWALTEN`. Ohne das Recht liest die Seite die Systemdatenbank nicht
    zusätzlich.
  - W54 Der Plan nennt `lade_uebersichtseinstellungen`. Im Code gibt es
    `Uebersichtseinstellungen(pfad)`, das jeden Abschnitt erst beim Zugriff liest. So fängt
    `lade_uebersicht` `EinstellungenNichtLesbar` je Karte (D21a).
  - W55 (D28) Der Katalogtest liest nur `api/`. Darum führt `start.KARTENTEXTE` die msgids
    der Fachschicht; `::test_kartentexte_vollstaendig` hält die Liste über den AST gleich.
    Was nicht in der Liste steht, bleibt Freitext und unübersetzt: Titel von Aufgaben,
    Namen von Bankkonten und `beschreibung` von Prüfläufen. Prüfhinweise nehmen den Text der
    Art aus `ART_TEXT` (Schritt 11). Fristen stehen als Kurzform mit Zeitraum aus
    `FRISTART_TEXT` da, also „USt-VA November 2026“ statt der deutschen `bezeichnung`
    (F19).
  - W56 (D17, AK63) Die Erledigt-Zeile nennt die Frist mit Zeitraum: „Fristen (nächste:
    USt-VA November 2026 am 10.12.2026)“, verlinkt auf `/steuern/fristen`. „Alles erledigt“
    ist `leer`: der Satz, als Nebensatz „Letzter Bankabruf: …“, als Link „Nächste
    Steuerfrist: … am …“. Ohne Frist zeigt der Link auf `/hilfe/uebersicht` („Was die
    Übersicht zeigt“), weil AK54 einen Link verlangt.
  - W57 (D16) Wo der Schalter steht: Gibt es Kennzahlen, steht er im Kennzahlenblock über
    dem Aufklapper, sonst unter den Karten. Er erscheint nur, wenn ein Betrag auf der Seite
    steht. Der Wert dafür heißt `mit_schalter`, denn das Makro `schalter` hätte ihn
    verdeckt (vom Test gefunden: der Schalter stand auch ohne Betrag da).
  - W58 (A17, D15) „In anderen Gesellschaften“ ist ein Abschnitt mit `h2.etikett`, keine
    Zeile mit Doppelpunkt. Je Gesellschaft gibt es ein Formular `POST /gesellschaft` mit
    `kuerzel`; die Knöpfe tragen `name="weiter"`: der Name führt auf `/`, „n zu prüfen“ auf
    `/pruefen`, „n Freigaben“ auf `/freigaben`. Dazu „nicht erreichbar“, „nichts offen“ und
    „Zahlen unvollständig“ (neues Feld `GesellschaftsZeile.vollstaendig`).
  - W59 `HAUPTAKTION["/"]` bleibt leer. Die Hauptaktionen der Karten sind Links
    (`a.knopf`), und der AK49-Test sucht `<button>`. „Prüfen starten“ als `knopf-primaer`
    prüft `::test_hauptaktion_link_und_knopf`.
  - W60 (D17) Die Grenzen der Begrüßung: vor 11 Uhr „Guten Morgen“, vor 18 Uhr „Guten Tag“,
    sonst „Guten Abend“. Der Vorname ist das erste Wort des Anzeigenamens. Das lange Datum
    kommt über den neuen Filter `datum_lang`, auf Englisch „Friday, 20 November 2026“.
  - W61 Die verwaisten msgids des alten `start.html` (laut Plan Schritt 14) entfallen schon
    jetzt, weil der Katalogtest keine Waisen duldet: „Belege zur Prüfung“, „Fällige offene
    Posten“, „Keine offenen Posten sind fällig.“ und „Rest“. Die Hilfe zur Übersicht
    (Abschnitt `offene-posten`) schreibt Schritt 14 neu.
  - W62 Umgestellt wurden auch Tests außerhalb der Liste des Plans:
    - `test_api_geruest::test_hilfe_link_gleiche_stelle`, zwei in `test_api_htmx` und zwei
      in `test_api_fehlerseiten` ersetzen jetzt `start.lade_start` statt `kennzahlen`.
    - `test_api_gesellschaften`: Das Merkmal ist die Prüfen-Zahl (1 in A, 2 in B), denn
      `jan` ist Buchhalter ohne Freigaberecht. „Beta Rahmen KG“ steht jetzt auf `/` unter
      „In anderen Gesellschaften“, im Kopf weiterhin nicht.
    - `_leere_posten` bleibt in `test_api_app` für die Fixture in
      `test_api_bestand_design`.
  - W63 Der Test macht die Einstellungen unlesbar, indem er den Trigger
    `einstellungen_kein_update` (nur anfügen) löscht und dann `daten` überschreibt. Ein
    `UPDATE` allein scheitert an dem Schutz.
- **Tests:**
  - `test_api_uebersicht.py` (32, neu): die 17 des Plans und
    `::test_fristen_in_der_erledigt_zeile_mit_naechster_frist`,
    `::test_andere_gesellschaft_nichts_offen`, `::test_kartentexte_vollstaendig`,
    `::test_englisch_karten_und_freitext` und `::test_ohne_offenes_und_ohne_kennzahlen_kein_schalter`.
    Gegen den Stand vor der Umsetzung (HEAD 149ad53) waren 27 rot und zeigten falsches
    Verhalten: alte Seite, kein `weiter`, kein Schalter. Grün waren nur die fünf
    `::test_wechsel_weiter_nur_sicheres_ziel`, denn der alte Handler führt immer auf `/`.
    Mutationsbeweis: `weiter` ohne `sicheres_ziel` macht 4 von 5 rot; der fünfte Fall
    (leer) führt in beiden Fällen auf `/`.
  - Umgestellt: `test_api_app::test_uebersicht_karten_im_design`,
    `test_api_gesellschaften::test_akzeptanz_5_…`,
    `test_betrieb_protokoll::test_geruest_ohne_personenbezug` mit Marker im Empfänger und
    in einer Rückfrage, `test_api_vollstaendigkeit` (HTMX_FORMEN) sowie die Tests aus W62.
  - Prüfblock und Nachbarn (`test_api_uebersicht`, `test_api_app`, `test_api_gesellschaften`,
    `test_api_bestand_design`, `test_api_konto`, `test_betrieb_protokoll`,
    `test_api_vollstaendigkeit`, `test_i18n_katalog`, `test_uebersicht`,
    `test_cli_uebersicht`, `test_api_navigation`, `test_api_geruest`, `test_komponenten`,
    `test_design_token`, `test_api_rechte_matrix`, `test_api_htmx`, `test_api_fehlerseiten`,
    `test_api_hilfe`): 604 passed.
  - `ruff check`, `ruff format --check`, `mypy src/` (venv, 2.5, 2.5 mit 3.11) grün.

### Schritt 13

- **Gebaut:**
  - `api/seiten/freigaben.py`:
    - `GET /freigaben[?zeitraum=]` mit `teil="inhalt"`; alles in **einem**
      `run_in_threadpool` (`lade_freigaben`): Läufe im Entwurf mit
      `stand_der_freigaben_fuer` (ein Protokoll, D10), Geschichte je Meldeart einmal,
      `fristwerte` einmal (Fenster plus die letzten zwei Jahre für die Auswahl),
      `fristenliste`, `bereite_meldungen`/`freigegebene_meldungen`, höchstens zwei
      Vorbereitungen über `vorbereitungen` (Vorrang `?zeitraum=`, dann bereit nach Frist,
      dann freigegeben). Datenklassen `LaufKarte`, `Meldekarte`, `Freigabeseite`.
    - `POST /freigaben/ustva` mit `werte_hash` (Pflicht): Probe ohne Prüfregeln
      (`lade_vorbereitung(pruefregeln=False, heute=Uhr)`), Hash-Abgleich → 409 „Inzwischen
      geändert“, `offene_freigabe` → 409; unter der Freigabesperre dieselbe Probe, Code,
      dann `gib_frei(…, jetzt=Uhr, gesehen=werte_hash)` mit Prüfregeln;
      `InhaltGeaendertError` nach dem Code → 409 „… neu laden und mit neuem Code
      freigeben“ (Code verbraucht).
    - Lauf-POST: `date.today()` → `dienste.uhr().date()` (D23).
  - `elster/ustva.py`: `vorbereitungen(…, ohne_pruefregeln=())` — Zeiträume ohne
    Prüfregeln (die freigegebenen, D22).
  - `freigaben.html` neu nach D22 (Kopfkommentar neu): Abschnitte „Zahlungsläufe“,
    „Umsatzsteuer-Voranmeldung“ (Karten mit Werten, Zeilen mit Link, „Anderer Zeitraum …“
    als Aufklapper mit GET-Formular und `auswahl`), „Hinweise“ (Dauerfrist mit Befehl),
    „Freigegeben, noch nicht übermittelt“. `karte` bekommt `id` (Sprungziel).
  - CSS: `.werte-hash{overflow-wrap:anywhere}` (36 Byte; 38 285 von 40 960).
  - `i18n/en.yaml`: 32 Einträge neu (Abschnitt „Plan P2, Schritt 13“), vier verwaiste
    entfernt („Zahlungsläufe im Entwurf“, „Monat (2026-09) oder Quartal (2026-Q3)“,
    „Zeitraum“, „Werte freigeben“); „Umsatzsteuer-Voranmeldung %(zeitraum)s“,
    „Dauerfristverlängerung %(zeitraum)s“, „wartet auf eine zweite Person (freigegeben von
    %(personen)s)“ und „angelegt von Ihnen – …“ teilt die Seite mit der Übersicht.
- **Abweichungen:**
  - W64 (D9, D22) Die Probe prüft den Werte-Hash **vor** den sperrenden Befunden, in der
    Reihenfolge von `gib_frei`. Ein POST ohne bzw. mit fremdem Hash bekommt auch für einen
    gesperrten Zeitraum 409 „Inzwischen geändert“. Darum prüft
    `test_api_fehlerseiten::test_ueberschrift_passt_zum_fehler` den Fachfehler jetzt am
    laufenden Monat mit dem Hash seiner Karte (statt 2026-Q3 ohne Karte), und
    `test_api_einstellungsstand::test_datenbank_wert_wirkt_in_freigaben` nimmt für 2026-Q3
    unter „monatlich“ den Hash aus der Fachschicht; nach der Version kommt er von der
    Karte (und `?zeitraum=2026-Q3` war vorher 422).
  - W65 (D22) „Werte geändert — neu freigeben“ vergleicht `MeldestandInfo.freigabe_hash`
    der zählenden Freigabe mit dem Hash der Vorbereitung — ohne eigene Abfrage über
    `offene_freigabe`; dasselbe entscheidet, ob die Person „genau diese Werte“ schon
    freigegeben hat (dann kein Formular).
  - W66 (D10) Hat die Person den Lauf angelegt und darf der Ersteller nicht freigeben,
    steht „angelegt von Ihnen – freigeben muss eine andere Person“ als Stand und **kein**
    Formular. `test_api_rechte_matrix::test_wer_den_lauf_anlegt_gibt_ihn_im_browser_nicht_frei`
    prüft das und nimmt den Hash für den POST von der Seite einer anderen Person; die
    Grenze bleibt der Server (409 „angelegt“).
  - W67 (GD D8, Leinwand) Der Satz zur Prüfsumme zeigt sie gekürzt („7c2e … 41a0“) wie die
    Leinwand; den vollen Werte-Hash zeigt der Aufklapper „Kennziffern ansehen“ als
    `code.werte-hash` (auch ohne Formular — daraus liest `tests/api_hilfe.werte_hash`). Für
    den Umbruch auf 320 px eine CSS-Regel (36 Byte).
  - W68 (D22) Freigegebene Zeiträume bekommen ihre Vorbereitung ohne Prüfregeln über den
    neuen Parameter `ohne_pruefregeln`; ein über `?zeitraum=` gewählter freigegebener
    Zeitraum läuft mit Prüfregeln (er kann neu freigegeben werden).
  - W69 (D22) `?zeitraum=` gilt nur, wenn er in der Auswahl steht (ASCII; 24 Monate mit
    dem laufenden, nach dem Periodenwert des Jahres) — sonst 422 mit Fehlerliste,
    Feldfehler an `select#zeitraum` und offenem Aufklapper; die übrigen Karten bleiben.
  - W70 (D5, D22) Eine freigegebene, nicht übermittelte Dauerfristverlängerung steht in
    „Freigegeben, noch nicht übermittelt“ mit `accounti ustva dauerfrist --jahr J
    --uebermitteln`; die bereite als Zeile `li#dauerfrist-J` unter „Hinweise“ mit
    `--freigeben`. Befehle mit `--period` (so heißt die Option der CLI; der Plan schreibt
    `--zeitraum`).
  - W71 (D22) Einträge in „Freigegeben, noch nicht übermittelt“ sind Karten (Ebene 3), keine
    Zeilen: Angaben „Zahllast laut Freigabe vom …“ und „Freigegeben von“, Befehl. Mit
    Vorbereitung (innerhalb der Obergrenze) stehen die Kennziffern zugeklappt da; Befunde
    nur bei geänderten Werten; außerhalb ein Link „Werte ansehen“ (`?zeitraum=`).
    *Berichtigt nach der Gesamtprüfung (FA-3):* Befunde stehen auch da, wenn bei gleichen
    Werten einer die Abgabe sperrt (etwa eine Buchung ohne Steuerschlüssel nach der
    Freigabe) — mit „Abgabe gesperrt — erst klären, dann übermitteln“ statt des Befehls.
  - W72 (D22) Der Abschnitt „Umsatzsteuer-Voranmeldung“ steht für alle (bisher nur mit
    `STEUER_FREIGEBEN`); ohne Recht je Karte `hinweis("info")` mit `RECHT_TEXT`, die
    Zeilen verlinken mit „Ansehen“.
  - W73 Ein sperrender Befund steht als `meldezeile("warn")` mit dem Wort „Fehler:“ —
    `meldezeile` kennt keine Art „fehler“, und eine neue Art kostete CSS.
  - W74 Browserprobe: Die Welt (`tests/browserprobe_welt._bestand`) meldet in Gesellschaft
    A „2026-06“ als übermittelt (Meldeweg, D6b) — so hat `/freigaben` USt-VA-Karten mit
    Formular für `HAUPTAKTION` (AK49). `probe.mjs` klappt für AK52 einen zugeklappten
    Aufklapper auf, ehe er die Tabelle misst. Die Probe fand „Ansehen 69×24“ (zu kleines
    Ziel bei grobem Zeiger): Die Links der Zeilen tragen jetzt `karte-aktion` und stehen
    unter dem Text. Danach `alle`, `leo`, `fritz` auf `/freigaben` bei 1440, 390, 320 px,
    hell und dunkel: 18 Messungen, 0 Befunde.
  - W75 (D23) Auch der Zeitpunkt der USt-VA-Freigabe kommt von der Uhr der Dienste (vorher
    `datetime.now()`), „Zahllast laut Freigabe vom …“ zeigt so das Datum der Web-Uhr.
- **Tests:**
  - `test_api_freigaben_unterwegs.py` (24, neu, die Liste des Plans). Gegen HEAD 0e04df9
    waren 23 rot im Verhalten (alte Seite, kein `werte_hash`, keine Karten); grün nur
    `::test_gleichlauf_ustva_freigabe_browser_und_cli` (der alte POST rief dieselbe
    Funktion). Mutationsbeweis: `gib_frei` mit `a.benutzer.name.upper()` macht ihn rot
    (`'CHEF' == 'chef'`).
  - `test_elster_ustva.py::test_vorbereitungen_ohne_pruefregeln_je_zeitraum` (neu): rot
    gegen HEAD (`ohne_pruefregeln` unbekannt); Mutation „Parameter ignorieren“ rot
    (`['2026-07', '2026-08'] == ['2026-08']`).
  - Umgestellt: `tests/api_hilfe.werte_hash` (neu), `test_api_fehlerseiten`,
    `test_api_einstellungsstand`, `test_api_web_nachpruefung` (2),
    `test_elster_vier_augen`, `test_elster_vier_augen_schalter`, `test_api_rechte_matrix`
    (`anfrage` mit 64 × „0“, `::test_ustva_freigabe_im_browser`, B-M10),
    `test_api_bestand_design` (`HAUPTAKTION`), `test_api_vollstaendigkeit` (`GLEICHLAUF`,
    `HTMX_FORMEN` „fragment“), `test_api_uebersicht` (`/freigaben` 500, Vergleich der
    Zahllast „laut Freigabe“ auf `/freigaben`, `_eintraege` zählt Karten und Zeilen bis
    „Freigegeben, …“), `tests/browserprobe_welt.py`. `test_api_htmx`, `test_api_geruest`,
    `test_api_sprache` blieben grün ohne Änderung (ihre POSTs scheitern vor dem Hash: ohne
    Recht, ohne CSRF bzw. mit unlesbarem Zeitraum).
  - Prüfblock: 22 Dateien (die neue, alle umgestellten, `test_api_htmx`,
    `test_api_geruest`, `test_api_sprache`, `test_i18n_katalog`, `test_api_navigation`,
    `test_komponenten`, `test_design_token`, `test_api_gesellschaften`, `test_api_app`,
    `test_elster_ustva`, `test_browserprobe_welt`, `test_cli_ustva`) 574 passed; Nachbarn
    (`test_api_anmeldung`, `test_api_aufgaben`, `test_api_fristen`, `test_api_konto`,
    `test_betrieb_protokoll`, `test_steuer_fristenliste`, `test_uebersicht`,
    `test_cli_uebersicht`, `test_api_hilfe`, `test_elster_zahllast`,
    `test_elster_meldestand`, `test_akzeptanz_web`, `test_api_statisch`) 392 passed; nach
    der Korrektur der Zeilen erneut 7 Dateien 267 passed.
  - `ruff check`, `ruff format --check`, `mypy src/` (venv, 2.5, 2.5 mit 3.11) grün.

### Prüfung des Abschnitts C (Schritte 10–13)

Eine unabhängige Prüfung des Abschnitts C ergab sechs Befunde (C-1 bis C-6; drei „Mittel“,
drei „Niedrig“, keiner „Hoch“). Jeder Befund wurde am Code nachgeprüft (Arbeitsordner
`/opt/accounti/.claude/arbeit/p2/nach-pruef-c/`: `t.sh`, `mutiere.py`, `mess.mjs`,
`endlauf.sh`). Alle sechs treffen zu. Behoben wurde testgetrieben: Code-Änderungen mit Test
zuerst rot (im Verhalten), reine Testlücken mit Mutationsnachweis (Mutation zurückgenommen,
Datei danach gleich, per SHA-256 geprüft).

| Nr | Schwere | Urteil | Befund | Umgang | Commit |
|---|---|---|---|---|---|
| C-1 | Mittel | bestätigt (Fehler) | Eine ungültige Fachkonfiguration (`KonfigurationError`, z. B. `ustid_pruefung: max_alter_tage: kaputt`) machte `GET /freigaben` ganz zu 500 — auch die Lauf-Freigabe im Browser fiel aus (Formular und `freigabe_hash` nur auf dieser Seite), vor Schritt 13 ging sie. D21a/Q31 entscheidet 500 nur für unlesbare Einstellungen | `lade_freigaben` teilt sich: Läufe, dann `_mit_ustva`; ein `KonfigurationError` dort lässt fail-closed den USt-VA-Teil weg (keine Karten, Zeilen, Formulare, keine Auswahl, `?zeitraum=` unbeachtet), an seiner Stelle `hinweis("fehler")` „Einstellungen nicht lesbar — accounti einstellungen pruefen“ (msgid der Startseite), Ursache nur als Typname im Protokoll. `EinstellungenNichtLesbar` bleibt 500 (`test_api_uebersicht::test_einstellungen_nicht_lesbar_seite_200_mit_meldezeile` unverändert grün). Test `test_api_freigaben_unterwegs.py::test_konfiguration_kaputt_lauf_bleibt_ustva_faellt_weg` (auch mit `?zeitraum=`; danach POST des Laufs 200) — zuerst rot (500) | 5b1d78b |
| C-2 | Mittel | bestätigt (Fehler) | Zeilen und „Werte ansehen“ verlinken `?zeitraum=` auch für Zeiträume älter als 24 Monate; `?zeitraum=` galt nur für die Auswahl (W69) → 422, im Browser nicht freigebbar, aber gezählt (A16, D22) | Erlaubt sind die Auswahl und jeder USt-VA-Zeitraum aus `bereite_meldungen` und `freigegebene_meldungen`; die Auswahl zeigt weiter nur 24 Monate, ein alter Zeitraum ohne Eintrag bleibt 422. Test `::test_alter_bereiter_zeitraum_zeilenlink_fuehrt_auf_die_freigabe` (Meldeweg 2024-05, freigegeben 2024-06, Uhr 20.10.2026: 2024-09, 2024-10 und 2024-06 → 200 mit Werten, bereite mit Formular; 2024-05/2024-04 → 422) — zuerst rot (422 für 2024-09) | 77ddf55 |
| C-3 | Mittel | bestätigt (Fehler) | Ohne Zahlungslauf schob der Leerblock der Läufe Codefeld und Knopf der ersten USt-VA-Karte bei 390 × 844 aus dem ersten Bildschirm (A126) | Nachgemessen (Chromium, Playwright 1.59.1, `fritz`, hell und dunkel; Lauf auf „storniert“): vorher laut Prüfung Knopf 923–967. Der Vorschlag „Leerzustand als eine Zeile“ allein reichte nicht (Knopf 781–825 fein, 801–845 grob; Leiste ab 780), denn die USt-VA-Karte ist höher als die Lauf-Karte. Darum steht ohne Lauf, aber mit USt-VA-Einträgen der Abschnitt USt-VA **vor** dem der Läufe (Vorschlag 2 der Prüfung); der Leerzustand der Läufe bleibt mit Satz und Link (AK54). Danach Knopf 701–745 (fein) bzw. 721–765 (grob). Test `::test_ohne_lauf_steht_ustva_zuerst` (mit Lauf bleibt die Reihenfolge) — zuerst rot (`['laeufe', 'ustva']`); Schritt 17 misst AK101 auch ohne Lauf | 94888e4 |
| C-4 | Niedrig | bestätigt (Testlücke) | Die Umstellung des Lauf-POST auf `dienste.uhr().date()` (D23) prüfte kein Test; M10 (`date.today()`) überlebte | `::test_lauf_freigabe_mit_der_uhr_der_dienste`: Uhr einen Tag nach dem Ausführungstag → 409 „Vergangenheit“, Lauf bleibt Entwurf, derselbe Code gilt danach. M10 rot (200 statt 409) | d50957c |
| C-5 | Niedrig | bestätigt (Testlücke) | Dass freigegebene Zeiträume auf `GET /freigaben` ohne Prüfregeln vorbereitet werden (D22, W68), prüfte nur die Fachfunktion; M4 („ohne = leere Menge“) überlebte | `::test_freigegebene_auf_der_seite_ohne_pruefregeln`: bereite plus freigegebene Karte mit Werten → genau ein `pruef_befunde`; über `?zeitraum=` gewählt zwei. M4 rot (2 ≠ 1), Mutation „gewählt auch ohne Prüfregeln“ rot (1 ≠ 2) | ea9877d |
| C-6 | Niedrig | bestätigt (Fehler) | „1 Zahlungen · Ausführung …“ auf `/` und in der CLI (englisch „1 payments“); dieselbe Lücke bei „überfällig seit 1 Tagen“ und „in 1 Tagen“ der Fristzeilen | Die Fachschicht wählt die msgid nach der Zahl wie schon bei „älteste seit %(tage)s Tag“: `%(anzahl)s Zahlung · …`, `überfällig seit %(tage)s Tag`, `fällig am …, in %(tage)s Tag` neu in `KARTENTEXTE` und `en.yaml`. Tests `test_uebersicht.py::test_einzahl_bei_einer_zahlung_und_einem_tag`, `test_api_freigaben_unterwegs.py::test_uebersicht_eine_zahlung_in_der_einzahl` (de, en), `test_cli_uebersicht.py::test_text_ausgabe_nennt_ziele` erweitert — alle zuerst rot | a0582be |

- **Abweichungen dazu:**
  - W76 (C-1, D21a, Q31) Ein `KonfigurationError` (ungültiger Wert einer Fachkonfiguration)
    nimmt auf `/freigaben` nur den USt-VA-Teil weg, statt die Seite zu 500 zu machen. D21a
    nennt nur `EinstellungenNichtLesbar`/`EinstellungsquelleFehlt`; dabei bleibt es (500).
    Begründung: Die Lauf-Freigabe liest nur den Abschnitt `zahlung`; ein Fehler in
    `ustid_pruefung`, `buchhaltung` oder `elster` macht sie nicht unsicher. Fail-closed bleibt
    der USt-VA-Teil, denn freigeben mit unklarer Konfiguration wäre gefährlich (D21a). Ein
    Fehler in `zahlung` selbst bleibt 500, sobald ein Lauf wartet (`lade_zahlung` vor dem
    Fang).
  - W77 (C-2, W69) `?zeitraum=` gilt für die Auswahl **und** für jeden bereiten bzw.
    freigegebenen USt-VA-Zeitraum der Fristenliste, auch außerhalb der 24 Monate. Die
    Auswahl selbst bleibt bei 24 Monaten (A126 „wählen statt tippen“).
  - W78 (C-3, D22) Ohne Lauf, aber mit USt-VA-Karten oder -Zeilen steht der Abschnitt
    „Umsatzsteuer-Voranmeldung“ vor „Zahlungsläufe“ (D22 nennt die Läufe zuerst). Mit Lauf,
    und wenn keine USt-VA wartet, gilt die Reihenfolge des Plans.
  - W79 (C-6) Drei msgids neu statt `ngettext`: Die Karten tragen msgids als Daten
    (`Eintrag.neben`, JSON der CLI), `ngettext` bräuchte eine zweite Form im Datensatz.
    Deutsch und Englisch unterscheiden nur 1 und den Rest; so macht es die Prüfen-Karte
    schon.
- **Neu beobachtet, offen:**
  - N1 (AK101, Schritt 17; **gelöst** in Schritt 17, W92) Mit Lauf und **grobem** Zeiger (`hasTouch`, wie `probe.mjs` bei
    390 px) liegt „Zahlungslauf freigeben“ bei 742–786, 6 px unter der Oberkante der
    unteren Leiste (780). Die Prüfung maß mit feinem Zeiger (722–766). Mehr Höhe hat das
    Codefeld: Der Link „Wiederherstellungscode verwenden“ bekommt mit grobem Zeiger 44 px
    (P1-Baustein). Die Entscheidung (welches Element kürzer wird) gehört in die
    Browserprobe von Schritt 17, die AK101 ohnehin so misst.
  - Die Hilfe zu W76–W78 kommt mit Schritt 14 (dort eingetragen).
- **Tests danach** (Endlauf, `schwer`, in drei Teilen; Dateiliste
  `/opt/accounti/.claude/arbeit/p2/nach-pruef-c/testdateien.txt`): 37 Dateien — die
  Abschnittsdateien der Schritte 10–13, der Prüfblock und die Nachbarn aus Schritt 13 sowie
  `test_aufgaben_liste`, `test_cli_fristen` — 1 006 passed, mit und ohne
  `GITHUB_ACTIONS=true` (je 376 + 274 + 356). Neue bzw. erweiterte Fälle:
  `test_api_freigaben_unterwegs` +6 (24 → 30), `test_uebersicht` +1, `test_cli_uebersicht`
  1 erweitert.
- `ruff check`, `ruff format --check`, `mypy src/` (venv, 2.5, 2.5 mit 3.11) grün.

### Schritt 14

- **Gebaut:**
  - `api/hilfe_inhalt.py`:
    - `UEBERSICHT` neu: Einleitung und Anleitung (Zahlen der Navigation mit USt-VA und
      Aufgaben, Rolle), Abschnitte `karten` (Dringlichkeit, Reihenfolge, Erledigt mit
      nächster Steuerfrist, „Alles erledigt“), `andere-gesellschaften` („nichts offen“,
      „Zahlen unvollständig“, „nicht erreichbar“), `betraege` (nur strukturierte Beträge,
      Freitexte bleiben, F20; `/freigaben` zeigt Beträge immer, Q6), `jahresabschluss`
      (D20, Q26), `einstellungen` (D21a). Der Abschnitt `offene-posten` entfällt.
    - `STEUERN`: `fristen` (§ 108 Abs. 3 AO, Periodenwerte tragen fort F6,
      Dauerfrist-Antrag der Quartalszahler fehlt F17, `accounti fristen --monate 12`),
      `stand` (offen … übermittelt, Berichtigung, „Abgabe im BZSt-Portal“), `meldeweg`
      (D6b, Untergrenze, ZM/OSS sieben Tage), `zm-oss` (`elster.zm_zeitraum` nur bei
      EU-Umsätzen, keine Nullmeldung, F16), `sprache` (Feiertage deutsch, F19).
    - `AUFGABEN`: Anleitung um das Detail ergänzt; `filter` (`aufgaben.rollen`,
      `--filter`, Erledigte nur in der CLI), `rechte` (D12, „Beleg fehlt“ nur mit Buchen
      oder Buchungsfreigabe und Begründung).
    - `FREIGABEN`: `zahlungslauf` bleibt; neu `ustva` (höchstens zwei Karten mit Werten,
      24 Monate, ältere über ihre Zeile W77, gesehener Inhalt, Befunde nicht gedeckt F21,
      ohne Lauf oben W78), `vier-augen` („1 von 2“, alte Freigaben ohne Vermerk zählen
      nach dem Einschalten nicht, T1), `freigegeben` („Werte geändert — neu freigeben“,
      Zähler sieht es nicht, T4/F5), `dauerfrist` (CLI), `konflikt` (409 vor und nach dem
      Code, T15), `einstellungen` (W76).
  - `i18n/en.yaml`: 53 Einträge neu (Abschnitt „Plan P2, Schritt 14“), 7 verwaiste
    entfernt (alte Übersicht samt `offene-posten`, alte Einleitung Steuern, alter Satz zu
    `accounti fristen`). Die verwaisten msgids des alten `start.html` waren schon in
    Schritt 12 entfernt (W61).
  - Vorlagen: Befunde der USt-VA-Karten (`freigaben.html`) stehen in `<span lang="de">`,
    Ereignisse im Verlauf (`_komponenten.verlauf`, Art `ereignis`) in `<p lang="de">`
    (W80).
- **Abweichungen:**
  - W80 (A112, D28-Grenze) Befundtexte der Prüfregeln und der Voranmeldung sowie die
    Ereignisse im Verlauf einer Aufgabe kommen deutsch aus der Fachschicht (wie
    `beschreibe()`, W48). Sie waren im Englischen nicht als deutsch ausgezeichnet; der neue
    Test fand sie. Jetzt tragen sie `lang="de"` wie schon die Kennziffern auf `/freigaben`
    und die Steuerbefunde auf `/pruefen` (A112: „`lang="de"` für deutsche Fachbegriffe in
    der englischen Oberfläche“). Umgestellt: zwei Markup-Prüfungen in
    `test_api_freigaben_unterwegs.py` (`::test_pruefregel_warnung_auf_karte_und_in_cli_json`,
    `::test_befund_fehler_sperrt_formular`). Übersetzt werden die Befunde nicht (Grenze).
  - W81 `::test_p2_seiten_englisch` prüft allgemein statt einer Wortliste: Keine msgid mit
    eigener Übersetzung (Textteile ab vier Zeichen, ganze Wörter) steht auf Englisch im
    Inhalt von `/`, `/steuern/fristen`, `/aufgaben`, `/aufgaben/{nr}`, `/freigaben` und
    den vier Hilfeseiten, außer in Teilen mit `lang="de"` und in Freitexten der Welt
    (Aufgabentitel, Namen). `test_fachbegriffe_bleiben_deutsch` steht in
    `test_i18n_katalog.py` (der Plan nannte `test_api_sprache.py:109`) und läuft
    unverändert.
  - W82 Neu `test_api_hilfe.py::test_sprungziele_der_hilfe_gibt_es`: Jeder Link
    `/hilfe/<thema>#<abschnitt>` in Vorlagen und Code zeigt auf einen vorhandenen
    Abschnitt. Er fand das tote Sprungziel `/hilfe/uebersicht#jahresabschluss` des
    Prüfhinweises (Schritt 7, W24), das jetzt existiert. Dazu
    `::test_hilfe_uebersicht_neu` und `::test_hilfe_freigaben_ergaenzt` (die Abschnitte
    in fester Reihenfolge mit ihren Kernaussagen).
- **Tests:**
  - `test_api_hilfe.py`: 17 passed (5 neu). Rot vor der Umsetzung im Verhalten: die vier
    Inhaltstests (fehlende Abschnitte, `offene-posten` statt der neuen, totes
    Sprungziel). `::test_jede_p2_seite_verlinkt_ihre_hilfe` war von Anfang an grün (der
    Kopf-Link stammt aus P1); Mutationsnachweis: `hilfe_pfad` immer
    `/hilfe/uebersicht` → rot, zurückgenommen.
  - `test_api_sprache.py::test_p2_seiten_englisch` neu: rot im Verhalten (Befunde und
    Verlauf ohne `lang="de"`), danach grün; Mutation „Verlauf ohne `lang`“ → rot.
  - `test_i18n_katalog.py`: grün (vor dem Katalog rot: 53 fehlend, 7 verwaist).
  - Prüfblock (`test_api_hilfe`, `test_i18n_katalog`, `test_api_sprache`,
    `test_komponenten`, `test_api_muster`, `test_api_freigaben_unterwegs`,
    `test_api_aufgaben`, `test_api_uebersicht`, `test_api_fristen`, `test_api_vorlagen`,
    `test_api_bestand_design`, `test_api_geruest`, `test_api_navigation`, `test_i18n`):
    397 passed nach der Umstellung (vorher 2 failed, die beiden Markup-Prüfungen aus
    W80); dazu `test_api_freigaben_unterwegs`, `test_api_web_nachpruefung`,
    `test_api_einstellungsstand`, `test_api_fehlerseiten`, `test_api_htmx`: 102 passed.
  - `ruff check`, `ruff format --check`, `mypy src/` (venv, 2.5, 2.5 mit 3.11) grün.

### Schritt 15

- **Gebaut:**
  - Die Listen der vorhandenen Querschnittstests führten die P2-Seiten schon (Schritte 9–13):
    `UMGESTELLT` mit `/steuern/fristen`, `/aufgaben`, `/aufgaben/{nr}`; `LEERE_LISTEN` mit
    `/` und `/aufgaben`; `HAUPTAKTION` `/freigaben` mit beiden Knöpfen; `CODESEITEN`
    unverändert; `test_api_rechte_matrix.SEITEN` mit allen sechs neuen Routen und
    `MIT_EINMALCODE` unverändert; `HTMX_FORMEN`/`GLEICHLAUF` in
    `test_api_vollstaendigkeit` mit allen neuen Routen. Der Vorlagen-Scan in
    `test_api_vorlagen` liest alle Vorlagen ohne Liste. Keine Ergänzung nötig.
  - Neu `test_api_fehlerseiten.py::test_htmx_fehler_der_p2_routen_als_fragment` (AK48):
    403, 404 (POST und GET), 409, 422 der Aufgaben-Routen und 422 der Zeitraumauswahl auf
    `/freigaben`, je mit htmx als Fragment und ohne als ganze Seite.
  - Neu `tests/test_api_p2_querschnitt.py` mit den sieben Tests des Plans.
- **Abweichungen:**
  - W83 `::test_keine_neue_abhaengigkeit` vergleicht nicht per `git show main:…`: CI holt
    nur den Commit des PR (`actions/checkout` ohne `fetch-depth`), `main` fehlt dort. Der
    Test hält den Stand von `main` (bcbad88) fest: Paketlisten in `dependencies` und
    `optional-dependencies` samt Versionsgrenzen, `build-system`, SHA-256 von
    `package.json` und `package-lock.json` der Browserprobe. Die Marker in
    `[tool.pytest.ini_options]` (Schritt 16) zählen nicht. Strenger als
    `test_abhaengigkeiten.py::test_pyproject_ohne_neue_abhaengigkeit` (nur Paketnamen).
  - W84 `::test_formulare_mit_label_und_fehlerliste` und
    `::test_tabellen_mit_caption_und_rollen` laufen in der Welt aus
    `test_api_sprache._p2_welt` (jede Karte offen, Lauf, USt-VA mit einer von zwei
    Freigaben, Rückfrage). Der Querschnitt in `test_api_bestand_design` nutzt die Welt der
    Browserprobe; so sind die Tabellen „Kennziffern“ und „Zahlungen“ und das Formular
    „Erledigen“ einer Rückfrage sicher auf der Seite. Die 422 der Zeitraumauswahl ist ein
    GET (`/freigaben?zeitraum=quatsch`), keine POST-Antwort.
  - W85 `::test_fehlerwege_aufgaben_ohne_500` prüft 14 Fehlerwege (404 Nummer bei GET und
    POST, 403 Rolle, 403 „Beleg fehlt“ für den Verwalter, 409 Version alt/leer, 409 schon
    erledigt, 422 ohne Begründung, 422 leerer Kommentar) je mit und ohne htmx, dazu 403
    ohne CSRF-Token; danach ist der Stand der Aufgaben 1, 3 und 6 unverändert.
- **Tests:**
  - `test_api_p2_querschnitt.py`: 7 passed. Alle sieben waren gleich grün (Testlücken,
    der Code stammt aus den Schritten 9–13). Mutationsnachweise, je zurückgenommen und die
    Datei per Prüfsumme gleich:
    - `role="alert"` der Fehlerliste entfernt → `::test_formulare_…` rot;
    - `role="row"` im Tabellenkopf entfernt → `::test_tabellen_…` rot;
    - `.karte-fuss .karte-aktion` `min-height:2.5rem` und `.karte-fuss .knopf` ohne
      `width:100%` → `::test_hauptaktion_44px_regel` je rot;
    - `_pruefe_version` übersprungen → `::test_fehlerwege_…` rot (303 statt 409). Die
      Mutation „`_pruefe_aktiv` beim Zuweisen weg“ blieb grün: die Fachschicht
      (`weise_zu`) lehnt die erledigte Aufgabe selbst mit 409 ab (gleichwertig);
    - Paket `tabulate` ergänzt → `::test_keine_neue_abhaengigkeit` rot;
    - `SCHEMA_STAND` geändert → `::test_keine_migration` rot;
    - `protokollpfad` schreibt den Pfad statt der Vorlage → `::test_protokoll_…` rot
      (`/aufgaben/Aufgaben-Marke` im Protokoll).
  - `test_api_fehlerseiten.py::test_htmx_fehler_der_p2_routen_als_fragment`: grün;
    Mutation „Fehler nie als Fragment“ (`app.py`) → rot.
  - Prüfblock (`test_api_p2_querschnitt`, `test_api_fehlerseiten`,
    `test_api_bestand_design`, `test_api_vorlagen`, `test_api_rechte_matrix`,
    `test_api_vollstaendigkeit`, `test_abhaengigkeiten`, `test_betrieb_protokoll`):
    333 passed. `ruff`, `mypy` ×3 grün (keine Änderung unter `src/`).

### Schritt 16

- **Gebaut:**
  - `tests/test_uebersicht_last.py`: Lastwelt (Gesellschaft a der Webwelt am 20.11.2026)
    mit 50 000 Buchungen (2 000 zur Prüfung, alle im laufenden Monat), 5 000 Belegen,
    300 Aufgaben, 3 Bankkonten, 24 USt-VA-Freigaben mit echten Übermittlungen und vollem
    Datensatz-XML (09/2024–08/2026; je rund 5 KB), zwei Läufen im Entwurf mit je 50
    Zahlungen. Tests `::test_lastwelt_hat_den_umfang`, `::test_ak13_serverzeit_p95`,
    `::test_ak13_fristen_und_freigaben_zaehler`, `::test_freigaben_get_p95`,
    `::test_abweichungen_kosten`, `::test_post_ustva_serverzeit` (alle Marker `last`) und
    `::test_marker_last_nur_mit_schalter` (ohne Marker, läuft in CI).
  - `pyproject.toml`: `markers = ["last: …"]`; `tests/conftest.py`:
    `pytest_collection_modifyitems` setzt ohne `ACCOUNTI_TEST_LAST=1` `skip` auf jeden
    Lasttest.
- **Abweichungen:**
  - W86 **`/freigaben` verfehlt das Ziel deutlich (offen, N2).** p95 27,3 s statt 1 000 ms.
    `cProfile` (`vorbereitungen` für 09 und 10/2026): 44 s, davon 40 s in den Prüfregeln von
    Baustein 7 (`fuehre_regeln_aus`; `richtigkeit._belege` 10 s Eigenzeit, `lade_journal`
    und `lade_buchungen` dreimal über alle 50 000 Buchungen). Ohne Prüfregeln bleiben 4,6 s,
    davon 3,5 s für `lade_buchungen` aller Buchungen in `_Daten` (Grunddaten der
    Voranmeldung). Der Rückfall aus dem Plan (Prüfregeln nur für die erste Karte) brächte
    rund 4,6 + 20 s — das Ziel bleibt unerreichbar, und die zweite Karte zeigte dann ihre
    Befunde nicht (F21). Darum nicht gebaut. Der Engpass liegt in Baustein 6/7
    (Voranmeldung und Prüfregeln laden alles statt des Zeitraums); die CLI `accounti ustva
    --period` hat dieselben Kosten. Eine Änderung dort ist mehr als „eine Änderung ohne
    Migration“ an der Übersicht und gehört nicht in P2. `::test_freigaben_get_p95` steht mit
    `xfail(strict=True)` und Verweis auf W86/N2: Wird die Seite schnell genug, meldet der
    Test das. *Nachtrag Prüfung D:* Der Rückfall ist in erweiterter Form gebaut (D-1, W97;
    3,2 s), der Test bricht nach dem ersten Aufruf über 1 s mit `pytest.xfail` ab (D-6,
    W98); N2 steht jetzt unter „Offene Punkte“ (Q34), „Übergabe“ und „Risiken“.
  - W87 Die Buchungen entstehen einzeln über die Sitzung (`speichere_buchung`, je 5 000 in
    einem Commit, mit Journal), nicht per `insert().execute(many)` wie im Plan:
    `buchungssaetze` ist gegen Massenwege gesperrt (`db.GESCHUETZT`,
    `pruefung/ereignisse._keine_massenaenderung`), auch gegen Core-DML über die Sitzung.
    Belege per `executemany` aus einer Musterzeile. Aufbau rund 16 s.
  - W88 Die 2 000 Buchungen zur Prüfung liegen im laufenden Monat (11/2026). Im ersten Lauf
    lagen sie über alle Monate verteilt; dann sperrte der Prüfbefund „Buchungen zur Prüfung
    im Zeitraum“ die bereite Voranmeldung, und der POST endete mit 409 — fachlich richtig,
    aber keine Messung einer Freigabe.
  - W89 Gemessen wird `time.perf_counter` um den Aufruf des `TestClient` nach einem Aufruf
    zum Aufwärmen (Vorlagen, Verbindungen); 20 Messungen, p95 nach nächstem Rang (19. Wert).
    Der Zähler wird um `geruest.zaehle` gemessen (eine Sitzung, alle Zähler der Navigation
    samt `zaehlquelle`), `abweichungen` um `einstellungen.pruefung.abweichungen` beim
    Aufbau von `/`.
- **Leistung** (Lauf über `schwer`, SQLite, 11 min 35 s): siehe Abschnitt „Leistung“,
  „Gemessen in Schritt 16“.
- **Tests:** `test_uebersicht_last.py` mit `ACCOUNTI_TEST_LAST=1`: 6 passed, 1 xfailed.
  Ohne Schalter: 1 passed, 6 skipped. `::test_marker_last_nur_mit_schalter` war vor dem
  Eintrag in `pyproject.toml` rot (`'last'` nicht registriert). `ruff` grün; keine Änderung
  unter `src/`.

### Schritt 17

- **Gebaut:**
  - `tests/browserprobe_welt.py`: `P2_KONFIGURATION` (Elster SH mit Finanzamt,
    `zm_zeitraum: monat`, Aufgabenrollen) und `_p2_bestand`: 3 geprüfte Buchungen im
    Vormonat (bereite USt-VA), 11 Gläubiger mit langen Rechnungsnummern und Skonto (Lauf
    mit 12 Zahlungen), 5 Aufgaben für alle Filter (an jan, an die Rolle `buchhaltung`,
    unzugewiesen und überfällig, „Beleg fehlt“ an fritz, Rückfrage), Hausbank mit Abruf vor
    12 Tagen, eine Buchung zur Prüfung und ein Lauf in Gesellschaft b, `fritz` dort
    Freigeber. Test `tests/test_browserprobe_welt.py::test_p2_welt` (rot gesehen: keine
    Buchung im Vormonat).
  - `scripts/browserprobe/probe.mjs`: Abläufe `ak101` (390 × 844, `hasTouch`, als fritz, mit
    und nach AK43 ohne Lauf; gemessen gegen die Oberkante der unteren Leiste), `ak63handy`
    (Hauptaktion jeder Karte auf `/` volle Breite, ≥ 44 px) und `ak43p2` (nur Tastatur);
    `VERGLEICH` um Freigaben (1440), Aufgaben (1440) und Handy-Aufgaben ergänzt, Sätze der
    P1-Einträge auf P2 nachgeführt, je mit LA-Verweis.
  - `accounti.css`: Klickziele der P2-Listen (AK55/A106) — Zahl am Ende einer
    Kartenzeile und Titel in der Zeilenüberschrift der Aufgabenliste ≥ 1,5rem, mit grobem
    Zeiger 2,75rem; `a.kennzahl-wert` mit grobem Zeiger 2,75rem hoch und breit.
    `.angaben-paare` (neu, `angaben(paare=true)` in `freigaben.html`) hält die Angaben der
    Freigabe-Karten auch unter 40rem als Paare.
- **N1 gelöst** (W92): Mit grobem Zeiger lag „Zahlungslauf freigeben“ bei 742–786 unter der
  Leiste (780). Die Angaben (Ausführung, Zahlungen, Angelegt von, Stand) standen schmal
  untereinander, 240 px für vier kurze Werte; als Paare sind es 4 Zeilen. Jetzt 622–666 mit
  Lauf, 657–701 ohne Lauf (erste USt-VA-Karte). Nicht gewählt: den Link
  „Wiederherstellungscode verwenden“ kleiner machen (A106 verlangt 44 px) oder den Satz
  zur Prüfsumme kürzen (GD D8). Test
  `test_api_freigaben_unterwegs.py::test_angaben_der_karten_bleiben_paare_auf_dem_handy`
  (rot gesehen).
- **Probe** (Chromium, `begrenzt`, Welt auf 127.0.0.1:8475, frisch): `--seiten
  /,/steuern/fristen,/aufgaben,/aufgaben/1,/freigaben --breiten 1440,390,320 --themen
  hell,dunkel --bilder --ablaeufe --vergleich …/leinwand`: 168 Messungen. AK1 100/100,
  AK2 (axe) 100/100, AK5, Abschnitte, Seite, AK52, AK56, Bewegung ohne Befund. Abläufe
  AK7, AK8 (9), AK45, AK53, AK54, Rückweg, AK63 (Handy, 4 Aktionen), AK43 (19 Schritte),
  AK101 mit und ohne Lauf grün. Befunde nur `ziele_grob` „a 3 27×44“ (Kennzahl „3“ der
  Prüfen-Karte, 10× auf `/` bei 390) — behoben (Breite), Nachlauf `/` und `/freigaben` bei
  390 und 320, hell und dunkel: 40 Messungen, 0 Befunde.
  - Erster Lauf (vor den Änderungen dieses Schritts): 42 Befunde — Zahlen der Kartenzeilen
    10 × 24 px, Aufgabentitel 19 px hoch (AK55), AK101 mit Lauf (N1), AK43 brach ab
    (`waitForLoadState` kehrte vor dem POST zurück, siehe W93).
- **Bildvergleich:** `ergebnisse/2026-12-22-vergleich/2026-12-22-vergleich.html` (nicht im
  Repo, wie P1; die Bilder kommen in den PR). Die Referenzen Freigaben, Aufgaben und
  Handy-Aufgaben fehlten im Ordner `leinwand` und wurden mit `leinwand.mjs --nur
  Freigaben,Aufgaben,Handy-Aufgaben` erzeugt (ohne Netz). Abweichungen nur wie in LA1–LA31;
  `/steuern/fristen` ausgenommen (LA30). Gesehen: Main/Handy-Übersicht mit Karten nach
  Stufe (LA20), Pillen ohne Zahl (LA5), „Alle Fristen“ als Hauptaktion (LA26).
  *Berichtigt nach Prüfung D (D-2, W100):* Die Bilder von `/freigaben` dieses Laufs zeigten
  die Sicht von jan (nur lesbar, ohne Codefeld und Knopf) — die Aussage zu LA14 war damit
  nicht belegt. Neu erzeugt als fritz (Freigaberecht) vor den Abläufen: Handy-Freigaben
  mit Codefeld und Knopf je Karte (LA14), Angaben als Paare, Befunde der Prüfregeln
  nachgeladen („Prüfregeln ohne Befund im Zeitraum“); 1440 hell und dunkel ebenso.
- **AK43, Teil 1 — Protokoll** (Ablauf `ak43p2`, als „alle“, 1440 px; je Schritt Ziel per
  Tab erreicht, `:focus-visible`, Umschalt+Tab verlässt das Ziel und Tab kehrt zurück):
  1. `/`: „Beträge verbergen“ (37 Tabs) → Enter → Beträge verborgen; „Beträge zeigen“
     (37) → Enter → wieder sichtbar.
  2. `/aufgaben/3`: „Mir zuweisen“ (12) → Enter; Kommentarfeld (14), Text; „Kommentieren“
     (1) → Enter; Aufklapper „Erledigt …“ (13) → Enter; Begründung (1), Text; „Als
     erledigt melden“ (1) → Enter → Kommentar im Verlauf, kein Erledigen-Formular mehr.
  3. `/freigaben`: Codefeld des Laufs (13), Code; „Zahlungslauf freigeben“ (1) → Enter →
     Ergebnis.
  4. `/freigaben`: Codefeld der USt-VA (13), Code; „Voranmeldung freigeben“ (1) → Enter →
     Ergebnis.
  5. `/`: „1 zu prüfen“ in „In anderen Gesellschaften“, Zeile b (35) → Enter → Gesellschaft
     b, `/pruefen`.

  Reihenfolge wie im Bild (Inhalt nach Kopf und Seitenleiste); keine Falle. *Nach Prüfung
  D (D-8, W99):* Diese Aussage war nicht geprüft. Jetzt prüft `tabBis` den Weg jedes
  Schritts: Dokumentreihenfolge, kein positiver `tabindex`, in `main` nie „nach oben
  links“ (Toleranz 4 px). Lauf nach D-1/D-8: alle 19 Schritte grün, Reihenfolge ohne
  Verstoß (Tabs: 37, 37, 12, 14, 1, 13, 1, 1, 13, 1, 14, 1, 35).
- **AK43, Teil 2 — Checkliste für die Handprüfung** (NVDA + Firefox, VoiceOver iOS; offen bis
  zur Prüfung durch die Person, wie P1):
  - [ ] Übersicht: h1 Begrüßung, Landmarke `main`, Abschnitt „Heute zu tun“ als Überschrift;
        jede Karte mit h3, Stufe als Text („überfällig“, „Achtung“), Zahlen als Links mit
        Ziel („an mich 1“); „Beträge verbergen“ als Knopf mit Namen.
  - [ ] Steuern › Fristen: Tabellenkopf und Zeilenüberschriften angesagt, Stand und
        „überfällig seit …“ je Zeile, Meldezeile ohne Meldeweg.
  - [ ] Aufgaben: Filter als Links mit aktuellem Zustand, Titel als Zeilenüberschrift;
        Detail: „Mir zuweisen“, „Kommentieren“, Aufklapper „Erledigt …“ (auf/zu
        angesagt), Fehler 422 der Begründung über `role="alert"` und am Feld.
  - [ ] Freigaben: Karte mit h3, Angaben als Beschreibungsliste, Aufklapper „Zahlungen
        ansehen“/„Kennziffern ansehen“, Codefeld mit Beschriftung und Hilfe, Knopf
        „Zahlungslauf freigeben“/„Voranmeldung freigeben“; Stand „1 von 2“ als Text;
        409 (Werte geändert, Code verbraucht) über `role="alert"` angesagt.
  - [ ] Gesellschaft über die Zahl wechseln: Knopf „1 zu prüfen“ mit Gesellschaft im
        Zusammenhang (Zeile), danach Kopf mit neuer Gesellschaft.
  - [ ] VoiceOver iOS: `/freigaben` bei 390 px, Codefeld mit Ziffernblock, Knopf im ersten
        Bild erreichbar (AK101).
- **Abweichungen:**
  - (W90 und W91 sind nicht vergeben; Prüfung D, D-7.)
  - W92 N1 durch Paare statt untereinander gelöst (oben). `.angaben-paare` gilt nur für
    `freigaben.html`; andere Seiten behalten die schmale Form aus P1.
  - W93 In `ak43p2` wartet ein Schritt nach Enter auf die Antwort des POST
    (`waitForResponse`), nicht auf `waitForLoadState`: Das kehrt sofort zurück, wenn der
    Zustand schon erreicht ist, und htmx-Formulare laden die Seite nicht neu. „Beträge
    verbergen“ läuft zuerst, weil der Schalter nur steht, solange `/` Beträge zeigt
    (offener Lauf). Escape und Leertaste kommen im Ablauf nicht vor: Kein P2-Ziel braucht
    sie (Aufklapper öffnet mit Enter).
  - W94 Der Plan verlangt die Klickziele „Filterpillen und Gesellschaftsknöpfe“; die
    Probe fand stattdessen die Zahlen der Kartenzeilen, die Titel der Aufgabenliste und
    die Kennzahl als zu klein — Filter und Gesellschaftsknöpfe waren schon groß genug
    (P1-Bausteine). Test `test_api_p2_querschnitt.py::test_zielgroessen_der_p2_links`
    (rot gesehen).
- **Tests:** `test_browserprobe_welt.py` 4 passed; `test_api_freigaben_unterwegs.py` +1,
  `test_api_p2_querschnitt.py` +1; Nachbarn der Stilregeln und Vorlagen (14 Dateien) 492
  passed, danach (Paare, Kennzahl) 8 Dateien 276 passed und 69 passed. `ruff`, `mypy` ×3
  grün. Server und Browser beendet (eigene PIDs).

### Schritt 18

- **Gebaut:**
  - Handbuch: `11-weboberflaeche.md` neue Abschnitte „Übersicht“, „Steuern: Fristen“,
    „Aufgaben“ nach „Aufbau und Navigation“; Navigationstabelle mit Aufgaben und Steuern;
    „Freigaben“ mit Karten, Zeitraumwahl, gesehenem Inhalt, „1 von 2“, „Werte geändert —
    neu freigeben“; „Handy und Tablet“ mit Freigaben unterwegs; „Geplant“ ohne die P2-Zeile;
    „Grenzen“ und „Häufige Fehler“ nachgeführt. `08-steuern.md`: „Fristenliste mit Stand“
    (`fristen --monate/--ab/--json`, Meldestand, Meldeweg), „Freigeben mit gesehenem
    Inhalt“ (`ustva freigeben --gesehen`, `werte_hash`, `ustva --stichtag`),
    `elster.zm_zeitraum` in der Tabelle; die Sätze „geplant (P2)“ ersetzt.
    `05-pruefen-und-freigeben.md`: `aufgaben liste --filter/--person/--json`, Rechte im
    Browser (D12). `glossar.md`: „Abgabe im BZSt-Portal“, „Meldestand“, „Meldeweg über
    accounti“, „1 von 2 Freigaben“. Dazu die „geplant (P2)“-Stellen in `01-einstieg.md`,
    `03-belege.md`, `07-zahlungen-und-mahnwesen.md`.
  - `CHANGELOG.md` (Unreleased): Hinzugefügt (Seiten, CLI-Optionen, `elster.zm_zeitraum`),
    Geändert (USt-VA-Freigabe im Browser nach D8/T3 mit `werte_hash`, Teilergebnisse der
    Zähler, D14).
  - `docs/betrieb.md`: `TZ` und `ACCOUNTI_TEST_LAST` in der Tabelle der Umgebungsvariablen,
    Absatz „Zeitzone“ (F24, B24) und „Lasttest“, neuer Abschnitt „Neu mit P2:
    `elster.zm_zeitraum` und die Zähler der Navigation“ (D14).
  - `README.md` (Feature-Liste) und `docs/bauplan.md`: Stand P2.
- **Spec-Nachtrag** (Text für den Orchestrator, im PR):
  1. **A126** „Karten in allen Breiten“: `/freigaben` zeigt Läufe und Voranmeldungen auf
     jeder Breite als Karte (Zusammenfassung, Einzelheiten im Aufklapper, Codefeld, Knopf);
     höchstens zwei Voranmeldungen mit Werten, weitere als Zeile mit `?zeitraum=` (D22).
  2. **A10 Rechte der Aufgaben:** lesen alle Rollen; erledigen, „Mir zuweisen“ und
     kommentieren jede Rolle außer `betrachter`; „Beleg fehlt“ erledigen nur mit `buchen`
     oder `buchung_freigeben` und mit Begründung (D12).
  3. **A20 Signatur:** `lade_uebersicht(s, rechte, heute, einstellungen, *, person, ziele,
     system=None, jetzt=None)` — `person` für „an mich“, `ziele` für A16, `system` für Daten
     der Systemdatenbank (D1).
  4. **ZM/OSS-Stand:** accounti gibt ZM und OSS nicht ab; ihr Stand ist „Abgabe im
     BZSt-Portal“, sie sind nur bis 7 Tage nach der Fälligkeit offen (D6, D6a).
  5. **A127** „Aufgaben“ ist ein eigener Bereich nach „Freigaben“ (D11).
  6. **A120 Untergrenze und Fenster:** Die Fristenliste beginnt beim früheren von Vorjahr
     und erstem Zeitraum mit Meldegeschichte; überfällig sind alle Zeiträume ab dieser
     Untergrenze (D6, F14).
  7. **A120/A13 Meldeweg über accounti:** Stand, „überfällig“, Karte und Zähler erst ab
     einer Freigabe oder echten Übermittlung der Meldeart; davor neutrale Liste mit
     Meldezeile (D6b, F3).
  8. **A13/A14 Fristen-Karte:** nur mit offenen Einträgen; sonst „nächste: …“ in der
     Erledigt-Zeile bzw. bei „Alles erledigt“ (D6a, F1).
  9. **A13 Jahresabschluss-Hinweis:** ab dem letzten Monat des Wirtschaftsjahres bis zur
     Sperre des Jahres, längstens sechs Monate nach dessen Ende (D20, F12).
  10. **A13 Startseite ohne lesbare Einstellungen:** Die betroffenen Karten entfallen, eine
      Meldezeile nennt `accounti einstellungen pruefen`; alle anderen Seiten bleiben
      fail-closed (D21a, T9).
  11. **A19/AK13 (neu aus Schritt 16, W86):** `/freigaben` erreicht mit 50 000 Buchungen
      das Ziel p95 ≤ 1 000 ms nicht (27 s); Engpass in Voranmeldung und Prüfregeln
      (Baustein 6/7). Vorschlag: Ziel für `/freigaben` an eine Datenmenge binden oder die
      Verbesserung in Baustein 7 einplanen (N2). *Nach Prüfung D (D-1):* Prüfregeln
      nachgeladen, 3,2 s; ausdrückliche Abweichung von Q25, zur Entscheidung als Q34.
- **Abweichungen:**
  - W95 Die Plan-Liste nennt „Doku-Tests (`test_doku_*`)“; solche Dateien gibt es nicht.
    Geprüft wurden `test_spec_rueckverfolgung.py` und alle Tests, die Handbuch, CHANGELOG,
    Betrieb, Bauplan oder README lesen (`grep`), dazu `test_i18n_katalog`: 302 passed
    (zwölf Dateien).
  - W96 Über den Plan hinaus wurden die „geplant (P2)“-Sätze in `01-einstieg.md`,
    `03-belege.md`, `05-…`, `07-…` und `08-steuern.md` nachgeführt — sie wären mit P2
    falsch. Die Handbuch-Grenze nennt jetzt die Dauer von `/freigaben` bei sehr vielen
    Buchungen (W86).
- **Tests:** siehe W95; nach dem Eintrag in den Plan `test_spec_rueckverfolgung.py` und
  `test_einstellungen_inventar.py` noch einmal: 18 passed. Commit „Übersicht P2: Doku“.

### Prüfung des Abschnitts D (Schritte 14–18)

Eine unabhängige Prüfung des Abschnitts D (4dc090d..bd0966c) ergab acht Befunde (D-1 bis
D-8; zwei „Mittel“, sechs „Niedrig“, keiner „Hoch“, kein Sicherheitsfehler). Jeder Befund
wurde am Code nachgeprüft (Arbeitsordner `/opt/accounti/.claude/arbeit/p2/nach-pruef-d/`:
`t.sh`, `mutiere.sh`, `reihenfolge-probe.mjs`, Läufe `last-d6.log`, `last-d1.log`,
`probe.log`). Alle acht treffen zu; vom Vorschlag zu D-1 ist ein Teil abgelehnt (`_Daten`
begrenzen, siehe W97). Code-Änderungen mit Test zuerst rot (im Verhalten), reine
Testlücken mit Mutationsnachweis (Mutation zurückgenommen, Datei per SHA-256 gleich).

| Nr | Schwere | Urteil | Befund | Umgang | Commit |
|---|---|---|---|---|---|
| D-1 | Mittel | bestätigt | `GET /freigaben` 27,3 s statt ≤ 1 000 ms (Q25); der Rückfall aus Q25 nicht gebaut, in P2 keine Abhilfe; N2 nur in W86 | **Erweiterter Rückfall gebaut** (W97): `GET /freigaben` bereitet ohne Prüfregeln vor (Werte, Hash, sperrende Befunde, Codefeld, Knopf sofort), jede Karte lädt die Befunde der Prüfregeln über `GET /freigaben/ustva/{zeitraum}/pruefregeln` nach (htmx `load` in `role="status"`; ohne JS Link auf dieselbe Adresse als ganze Seite mit Rückweg); `LESEN`, 422 bei unbekanntem Zeitraum, `KonfigurationError` fail-closed. Gemessen (50 000 Buchungen): 27 s → 3,2 s, Nachladen 12,4 s je Karte (*Nachtrag GA-3:* gilt für einen Abruf; zwei zugleich je rund 29 s, seit GA-3 nacheinander: 12 s und 24 s), POST 19,8 s. Ziel bleibt verfehlt → **Q34** (ausdrückliche Abweichung von Q25 zur Entscheidung), dazu „Offene Punkte“, „Übergabe“ (Baustein 6/7), „Risiken“, „Grenzen“, Spec-Nachtrag 11. Tests `test_api_freigaben_unterwegs.py::test_pruefregeln_nachgeladen_nicht_beim_oeffnen`, `::test_pruefregeln_nachgeladen_konfiguration_kaputt` (zuerst rot: `pruef_befunde` lief zweimal, Route 404); umgestellt `::test_pruefregel_warnung_auf_karte_und_in_cli_json`, `::test_ustva_karte_werte_gleich_cli_json`, `::test_freigegebene_auf_der_seite_ohne_pruefregeln`; Lasttest `::test_freigaben_struktur` prüft das Nachladen, `::test_freigaben_pruefregeln_nachgeladen` misst | 3549c9d, ad4fbb9 (Doku) |
| D-2 | Mittel | bestätigt | Bildvergleich meldete nur `benutzer[0]` (jan, nur lesbar) an — `/freigaben` ohne Codefeld und Knopf, Aussage „LA14 gesehen“ unbelegt | `VERGLEICH`-Einträge mit `benutzer` (`/freigaben` als fritz), `vergleich()` je Person, vor den Abläufen (sie geben Lauf und USt-VA frei), `networkidle` (W100). Bilder neu erzeugt (`ergebnisse/2026-12-22-vergleich/`, alte nach `nach-pruef-d/vergleich-alt-bd0966c`), Satz in Schritt 17 berichtigt | 8c32197 |
| D-3 | Niedrig | bestätigt | Handbuch: Zähler „Aufgaben“ „an Sie“, Jahresabschluss „bis gebucht“, „Einstellungen nicht lesbar“ in „Einrichtung & Betrieb“, Meldestand „berichtigt“ | Alle vier an Code und Hilfe angeglichen (`11-weboberflaeche.md`, `08-steuern.md`, dazu `glossar.md` mit demselben „berichtigt“). Doku-lesende Tests (12 Dateien) 302 passed | ad4fbb9 |
| D-4 | Niedrig | bestätigt | CHANGELOG: 409 „ohne den Code zu verbrauchen“ gilt nur vor der Code-Prüfung | CHANGELOG und Handbuch (Freigaben) ergänzt: nach der Code-Prüfung ist der Code verbraucht, keine Freigabe (D9/T15) | ad4fbb9 |
| D-5 | Niedrig | bestätigt | Hilfe der Übersicht: „Freigaben öffnen in diesem Fall nicht“ — bei `KonfigurationError` öffnet `/freigaben` mit den Läufen (W76) | Satz unterscheidet ganz unlesbar / ein Wert ungültig; en.yaml nachgezogen. Test `test_api_hilfe.py::test_hilfe_uebersicht_einstellungen_unlesbar_oder_ungueltig` (deutsch und englisch; zuerst rot) | 2716175 |
| D-6 | Niedrig | bestätigt | `xfail(strict)` deckte auch die Strukturprüfungen; 21 × 27 s; Marker-Test allein über die Knoten-ID leer (m5 grün) | Struktur in `::test_freigaben_struktur` ohne xfail; `::test_freigaben_get_p95` nach dem ersten Aufruf über 1 s drei Messungen und `pytest.xfail` (W98); Marker-Test ruft `pytest_collection_modifyitems` mit den Lasttests dieser Datei (per Name) auf. Mutationen m5 (`add_marker` → `pass`) und m5b (Schalter immer an) allein über die Knoten-ID rot (vorher m5 grün nachgestellt). Lastlauf 11 min 35 s → 4 min (vor D-1) bzw. 1 min 27 s | 78c709f |
| D-7 | Niedrig | bestätigt | W90/W91 fehlen; AK13-Zeile ohne Verfehlen; A106 ohne `test_zielgroessen_der_p2_links`; Checkboxen 16/17 nur durch W86 bzw. „offen“ gedeckt | „W90 und W91 nicht vergeben“ vermerkt (Schritt 17); AK13 und A105/A106 nachgeführt; Checkbox Schritt 16 mit Nachtrag D-1; AK43 Teil 2 bleibt abgehakt als „Checkliste geliefert, Handprüfung offen“ (wie P1) | dieser Commit |
| D-8 | Niedrig | bestätigt | „Reihenfolge wie im Bild“ ungeprüft; `goto` zwischen den Teilen | `tabBis` prüft den Fokusweg (Dokumentreihenfolge, kein positiver `tabindex`, Lesereihenfolge in `main`, W99). Gegenprobe `reihenfolge-probe.mjs`: sechs erfundene Wege, drei Verstöße erkannt, drei Wege ohne. `goto` zwischen den Teilen bleibt (W99) | 8c32197 |

- **Abweichungen:**
  - W97 (D-1) Gebaut ist der Rückfall aus Q25 in erweiterter Form: nicht „Prüfregeln nur
    für die erste Karte“, sondern für keine beim Öffnen, für jede nachgeladen — die
    erste Karte mit Prüfregeln kostete allein rund 12 s. Die Adresse ist
    `/freigaben/ustva/{zeitraum}/pruefregeln` (Pfad statt `?zeitraum=` wie im Vorschlag):
    so hat die Route ohne Zeitraum keine 422-Form, und Rechte-Matrix, htmx-Formen und
    Probe-Welt setzen den Platzhalter wie `{nr}`. Abgelehnt ist der zweite Teil des
    Vorschlags, `_Daten` auf Zeitraum, Vorperiode und Vorjahr zu begrenzen: `ermittle`
    braucht ältere Buchungen für die Skonto-Zuordnung (`steuer/kennziffern.py:739–755`),
    eine Begrenzung änderte Kennziffern und Hash — Baustein 6, nicht P2 (Übergabe, Q34).
    Der POST bleibt bei 20 s (Prüfregeln beim Schreiben, D8/T3).
  - W98 (D-6) `pytest.xfail(…)` im Test statt `xfail(strict=True)`: Wird die Seite schnell
    genug, misst der Test voll und besteht — das „strict“ entfällt, das Ziel bleibt
    überwacht (`assert p95 <= 1.000`).
  - W99 (D-8) Die Teile des Ablaufs beginnen weiter mit `goto`: Der Weg zwischen den Seiten
    per Tastatur (Navigation, Rückweg) prüfen `ak8`, `ak45` und `rueckweg`; AK43 Teil 1
    prüft die Ziele je Seite ab dem Seitenanfang.
  - W100 (D-2) Der Vergleich läuft vor den Abläufen und wartet wie Seiten und AK101 auf
    `networkidle`; AK101 misst so den Endzustand nach dem Nachladen (ohne Lauf 693–737
    statt 657–701: die Zeile „Prüfregeln ohne Befund im Zeitraum“ kam hinzu; Leiste 780).
    Mit langen Befunden der Prüfregeln rutscht der Knopf tiefer — wie vor D-1, als die
    Befunde serverseitig darüber standen.
- **Probe nach D-1/D-2/D-8** (Chromium, `begrenzt`, frische Welt auf 127.0.0.1:8471, 22
  GET-Seiten): `--seiten /,/steuern/fristen,/aufgaben,/aufgaben/1,/freigaben,
  /freigaben/ustva/2026-09/pruefregeln --breiten 1440,390,320 --themen hell,dunkel
  --bilder --ablaeufe --vergleich …/leinwand`: 198 Messungen, 0 Befunde (neue Seite 30
  Messungen, alle Personen 200). AK7, AK8 (9), AK45, AK53, AK54, Rückweg, AK63 Handy,
  AK43 (19 Schritte) und AK101 mit und ohne Lauf grün. Welt per PID beendet.
- **Tests danach** (Endlauf, `schwer`; Dateiliste
  `/opt/accounti/.claude/arbeit/p2/nach-pruef-d/testdateien.txt`): 35 Dateien — die
  Testdateien der Schritte 14–18, die Freigaben- und Querschnittsnachbarn (Rechte-Matrix,
  htmx-Formen, Bestand-Design, Navigation, Übersicht, Fristen, Aufgaben, Vorlagen,
  Komponenten, i18n, Sprache, `test_elster_ustva`) und die zwölf Doku-lesenden Dateien —
  846 passed, 8 skipped (Lasttests ohne Schalter), mit und ohne `GITHUB_ACTIONS=true`.
  Lasttests mit `ACCOUNTI_TEST_LAST=1` nach D-1: 8 passed, 1 xfailed (1 min 27 s). Neue
  bzw. geänderte Fälle: `test_api_freigaben_unterwegs` +2 (31 → 33), `test_api_hilfe` +1,
  `test_uebersicht_last` +2 (`::test_freigaben_struktur`,
  `::test_freigaben_pruefregeln_nachgeladen`).
- `ruff check`, `ruff format --check`, `mypy src/` (venv, 2.5, 2.5 mit 3.11) grün.

---

## Prüfbefunde und Umgang

### Prüfung des Plans (Fassung 1 → Fassung 2)

Zwei unabhängige Prüfungen von Fassung 1 liegen vor, eine technische und eine fachliche
(`pruefung-technik.md`, `pruefung-fach.md`). Jeder Befund wurde am Code des Worktrees
`web-oberflaeche` geprüft (bcbad88 = `main`; Diff zu 8d75f3b leer). Ergebnis: 36 bestätigt,
7 teilweise, 0 widerlegt. Abgelehnt wurden nur einzelne Teilvorschläge, je mit Begründung in
der Spalte „Umgang“.

| Nr | Schwere | Urteil | Befund | Umgang |
|---|---|---|---|---|
| T1 | Hoch | bestätigt | Fristenliste und Meldestand kennen den wirksamen Vier-Augen-Schalter nicht; `meldestand(vier_augen=None)` zeigt eine alte Freigabe ohne Vermerk als „freigegeben“ (`elster/freigabe.py:99–116`, :294–314, :317–345) | `Fristwerte.vier_augen` aus `wirksamer_schalter`, `meldestand(..., vier_augen: bool)` ohne Standard, Logik gleich `offene_freigabe` mit zweiter Linie (D6, D7, B18); Tests in Schritt 2, 7, 9, 13 |
| T2 | Hoch | bestätigt | `/freigaben` rechnet je USt-VA-Karte die volle Vorbereitung mit Prüfregeln, ohne Obergrenze; der POST dreimal (`api/seiten/freigaben.py:340–366`, `elster/ustva.py:292–326`) | höchstens zwei Karten mit Werten, Rest als Zeilen (D22, Q30); `vorbereitungen` lädt `_Daten` einmal (D8); POST-Proben ohne Prüfregeln; Messung p95 ≤ 1 000 ms mit Rückfall (Schritt 16, Q25); „im Portal abgegeben“ über D6b |
| T3 | Mittel | bestätigt | D8 nahm an, Prüfregel-Befunde sperrten; `pruef_befunde` macht Fehler zu Warnungen (`elster/ustva.py:245–289`), `speichere` sperrt nur bei FEHLER (`elster/freigabe.py:194–196`) | B1, D8, CHANGELOG und Risiken berichtigt (B22); `test_befund_fehler_sperrt_formular` über `?zeitraum=` des laufenden Monats; neu `test_pruefregel_warnung_auf_karte_und_in_cli_json` |
| T4 | Mittel | bestätigt | „freigegeben“ ohne Werteabgleich, `/freigaben` zeigt den Fall nicht | Abschnitt „Freigegeben, noch nicht übermittelt“ mit „Werte geändert — neu freigeben“ (D22); Satz in D7 berichtigt; Grenze: Zähler sieht es nicht |
| T5 | Mittel | teilweise | Zähler: Schnappschuss wartet bis 3 s (`api/dienste.py:46`) gleich `FRIST`; ohne Stand gilt im Pool-Thread still die Datei (`einstellungen/leser.py:19–27`). Überzogen: Der Schnappschuss liest nicht „alle Versionen“, sondern die neueste je Abschnitt mit Prozess-Cache (:511–556) | `zaehlquelle` mit 1 s, `lauf()` unter `neuer_stand(web=True)`, Teilergebnisse bei Fristablauf, Zähler mit Kontext zuletzt (D14); Tests in Schritt 9 |
| T6 | Mittel | bestätigt | `meldestand` je Zeitraum; `lade_uebermittlungen` lädt `datensatz`-XML (`db/repo_elster.py:60–75`, `models/elster.py:50`) | `lade_geschichte` mit zwei Abfragen je Art, `lade_uebermittlungen_kurz` ohne XML, reine `meldestand`, gemeinsame `_unverbrauchte` (D7); Lastdaten mit XML, Zähler auf beliebiger Seite gemessen (Schritt 16) |
| T7 | Mittel | bestätigt | `fachdaten` ohne Aufgabe (`tests/test_api_rechte_matrix.py:105–129`), `_pfad` ersetzt kein `{nr}` (`tests/browserprobe_welt.py:123–131`), Bestandsdesign-Test fehlt im Prüfblock von Schritt 9 | Aufgabe Nr. 1 (`rueckfrage`) in `fachdaten` und `_bestand`, `{nr}` in `_pfad`, `test_api_bestand_design.py` in den Prüfblock von Schritt 9; 403 vor 404 über `erfordert` (D11b) |
| T8 | Mittel | bestätigt | `lade_aufgabe` nimmt `isdigit()` (`int("２") = 2`) und ID-Präfixe; große Zahl ergibt 500; Fehler unscharf zugeordnet (`db/repo_aufgaben.py:147–162`, `aufgaben/erzeugung.py:90–97`) | D11b: Reihenfolge `ascii_zahl` → laden → Version → Vorbedingungen → Fachfunktion; Tests für `abc`, `２`, sehr große Zahl, Präfix |
| T9 | Mittel | bestätigt | Startseite liest künftig Einstellungen; bei `EinstellungenNichtLesbar` fiele `/` mit 500 aus | D21a: Teilansicht mit Meldezeile ohne Ursache; nur `/`, andere Seiten fail-closed (Q31) |
| T10 | Mittel | teilweise | Gleichlauf hängt am echten Datum: `pruef_befunde` mit `date.today()` (`elster/ustva.py:267`), CLI `ustva` ohne `--stichtag` | `--stichtag` nur für `accounti ustva` (lesend), `heute` bis `pruef_befunde` (D8, D23). **Abgelehnt:** `--stichtag` für `ustva freigeben`, denn damit ließe sich `zeitraum_laufend` (:128) umgehen. B3 ergänzt um `:267` und `befehle/aufgaben.py:136` |
| T11 | Mittel | bestätigt | CLI-„andere Gesellschaften“ über eigene Sitzung: legt SQLite-Dateien an, wartet 30 s (`db/__init__.py:101–112`), ohne A17-Filter | gemeinsame Kernfunktion `zaehle_andere` über `Lesezugriff`/`zaehle` (`asyncio.run`), Rechte über `rechte_in` bzw. `--rolle` (D30); Tests „fehlende Datei bleibt fehlend“, „ohne Rolle nicht“ |
| T12 | Niedrig | teilweise | Leistungsaussage falsch: `lade_laeufe` lädt die Zahlungen je Lauf (`db/repo_zahlung.py:98–107`), das Protokoll je Lauf (`zahlung/freigabe.py:328–333`) | Aussage berichtigt; `lade_protokolle(lauf_ids)` in einer Abfrage (D10). **Abgelehnt:** `COUNT`/`SUM` für die Karte, denn der Stand braucht den Freigabe-Hash über die Zahlungen (`zahlung/freigabe.py:135 ff.`) |
| T13 | Niedrig | bestätigt | `NEUE_FELDER` braucht `zm_zeitraum` bei beiden Elster-Ladern (`tests/test_lader_golden.py:41–45`); Eintrag neben `voranmeldungszeitraum` machte das Feld K2 (`einstellungen/stufen.py:69`) | beide Lader; Stufe K1, nicht in `K2_FELDER` (D29, Schritt 2) |
| T14 | Niedrig | bestätigt | `test_bereich_ohne_seite_entfaellt` erwartet wörtlich `["/", "/pruefen", "/freigaben"]` (`tests/test_api_navigation.py:106–116`) | umgestellt in Schritt 9 auf `["/", "/pruefen", "/steuern/fristen", "/freigaben", "/aufgaben"]` |
| T15 | Niedrig | bestätigt | 409 der USt-VA ohne Titel (`api/seiten/freigaben.py:307–309`); Wettlauf nach `bestaetige_einmalcode` verbraucht den Code | `InhaltGeaendertError` → `Seitenfehler(409, titel="Inzwischen geändert")`; verbrauchter Code in D9, Sicherheit und Test `test_werte_geaendert_nach_code_409_code_verbraucht` |
| T16 | Niedrig | bestätigt | Test „Beträge verbergen“ prüft nur Kennzahlen und Lauf-Summen | ganze Antwort `GET /` mit und ohne `HX-Request`, auch Attribute (Schritt 12, Sicherheit) |
| T17 | Niedrig | teilweise | `Systemlage.gesperrte` trägt Namen; `benutzer_mit_rolle` je Rolle (`db/repo_auth.py:297–308`); `abweichungen` je Anfrage teuer | `gesperrte: bool` aus `gibt_gesperrte` (eine Abfrage), Test „kein Benutzername im HTML“; `abweichungen` nur mit `VERWALTEN`, gemessen, 60-s-Puffer bei > 30 ms (D18). **Abgelehnt:** Startergebnis aus `app.state`, denn `einstellungsstand()` (`api/server.py:39–91`) speichert es nicht, und es würde veralten; `int` statt `bool`, weil keine Zahl gezeigt wird |
| T18 | Niedrig | bestätigt | `beleg_fehlt` erledigen ohne Buchungsrecht möglich; „mir zuweisen“ nimmt jedes `an` (`aufgaben/erzeugung.py:275`, :359–389) | `beleg_fehlt` nur mit `BUCHEN`/`BUCHUNG_FREIGEBEN` (D12, Q28); `an = a.benutzer.name`, Formularfeld unbeachtet (D11); Tests |
| T19 | Niedrig | bestätigt | Zitierfehler `api/server.py:52–53` und `leser.py:838–848` | berichtigt auf `:62–63` und `:845–855` |
| F1 | Hoch | bestätigt | Fristen-Karte nicht entschieden; mit jeder künftigen Frist ist „Alles erledigt“ unerreichbar | D6a: offene Einträge, Auffüllen auf drei, nächste USt-VA dazu (AK11), Stufe nur aus offenen, sonst Erledigt-Zeile mit „nächste Frist“ (Q29); Tests mit Kalenderdaten 2026/27 |
| F2 | Hoch | bestätigt | Aufgaben-Karte nicht entschieden (Zahlen, „neu“, Stufe, leer) | D11a: vier Zahlen = `len(liste(...))`, drei jüngste offene Rückfragen, Stufe aus frühestem `faellig_am`, sonst Erledigt; Summenzeile als LA27 |
| F3 | Hoch | bestätigt | Ohne Meldeweg über accounti dauerhaft „überfällig“ und „Wartet auf Freigabe“ | D6b: Meldeweg aus Geschichte, sonst neutral ohne Karte, Zähler und Begrüßung; Meldezeile; P16 „Abgabe außerhalb vermerken“; Grenze und Risiko. **Abgelehnt:** „`elster`-Abschnitt mit Steuernummer“ als Zeichen, weil das Feld optional ist (`elster/konfiguration.py:113–115`) (Q24) |
| F4 | Mittel | bestätigt | wie T1, fachlich | wie T1 |
| F5 | Mittel | bestätigt | veraltete Freigabe unsichtbar; Zahllast der Übersicht kann von `/freigaben` abweichen | „laut Freigabe vom …“ auf Übersicht und `/freigaben`; Abschnitt „Freigegeben, noch nicht übermittelt“; bei „1 von 2“ mit neuen Werten die Zahl der ersten Freigabe (D5, D7, D22) |
| F6 | Mittel | bestätigt | AK64-Testdaten mehrdeutig; `{2026: true}` trägt fort, Q1/2027 am 10.05.2027 (`einstellungen/perioden.py:88–98`) | Testwelt `{2026: true, 2027: false}`; neuer Test `test_dauerfrist_traegt_fort_quartal`; Hilfe (B23, D6) |
| F7 | Mittel | bestätigt | Hauptaktion als Link (`.karte-aktion`) weder volle Breite noch 44 px (`accounti.css:190–192`, :224–225) | D2a Tabelle je Karte; CSS-Regel für `.karte-fuss .karte-aktion` (D25, ~70 B); Test verlangt beide Klassen |
| F8 | Mittel | bestätigt | AK43 als Funktionsprüfung gelesen, A43 mit AK43 vermischt | Schritt 17 geteilt: Tastatur per Playwright mit Protokoll; NVDA/VoiceOver als Checkliste an die Person, AK43 offen; eigene Zeile AK43 in der Rückverfolgung |
| F9 | Mittel | bestätigt | CLI ohne Rollenfilter für andere Gesellschaften | wie T11: `rechte_in` je Gesellschaft für `--person`, ohne Systemdatenbank `--rolle` |
| F10 | Mittel | bestätigt | `canvas.json` übernehmen bricht `test_leinwand_abgelegt` (`tests/test_spec_rueckverfolgung.py:122–139`); Main „komplett“ ohne „Freigaben“ | nur sechs Einträge pflegen (D27); LA28–LA30 (Seitenleiste, tote Links, kein Bildvergleich für `/steuern/fristen`) |
| F11 | Niedrig | bestätigt | LA-Tabelle unvollständig | LA23–LA25 und LA27 (zweite Person, Prüfzeile, „vorbereitet von“, Summenzeile); dazu LA26 (Textlink, F7) und LA28–LA31 (F10, F1) |
| F12 | Niedrig | bestätigt | „im“ statt „ab dem“ letzten Monat, ohne Ende | D20: ab dem letzten Monat bis zur Sperre, längstens sechs Monate (Q26); Tests über die Jahresgrenze und mit abweichendem WJ |
| F13 | Niedrig | bestätigt | `FREIGABE_NOETIG` fehlt in „Einrichtung & Betrieb“; Schlüsselprüfung nur bei Bankkonten | `FREIGABE_NOETIG` mit Hinweis `accounti bank abrufen`; Schlüsselzeile bei jedem `TresorError` (D18) |
| F14 | Niedrig | bestätigt | Fenster ab `heute.year − 1` verliert ältere Überfällige; Untergrenze fehlt im Nachtrag | Fenster ab dem früheren von `heute.year − 1` und dem Jahr der Untergrenze (D6); Untergrenze, Fenster und Meldeweg in den Spec-Nachtrag (Schritt 18) |
| F15 | Niedrig | bestätigt | „übermittelt“ verdeckt eine offene Berichtigung | `MeldestandInfo.berichtigung` aus Freigaben nach der letzten echten Übermittlung; „1 von 2“ mit Karte und Zähler; Berichtigung ohne Freigabe als Grenze (D7, Q33) |
| F16 | Niedrig | teilweise | ZM erscheint ohne Meldepflicht | Hilfe und Grenze („nur bei EU-Umsätzen“). **Abgelehnt:** Prüfung Kz 41/21/42 vor „überfällig“, denn die Übersicht rechnet keine Kennziffern (A19) |
| F17 | Niedrig | bestätigt | Dauerfrist-Antrag der Quartalszahler fehlt (`steuer/fristen.py:104–105`) | Grenze in Hilfe und Handbuch; Übergabe an P16 |
| F18 | Niedrig | bestätigt | „Stufen 1–2“ passt nicht zu `UEBERFAELLIG = 0` | D17: „Stufen `UEBERFAELLIG` und `HEUTE`“ |
| F19 | Niedrig | bestätigt | Fristarten und Wochentage ohne msgid (`steuer/fristen.py:42–50`, `steuer/feiertage.py:102–108`) | `FRISTART_TEXT` mit `N_()` und Samstag/Sonntag (D28); Feiertagsnamen, `beschreibe()`, Bankmeldungen als Grenze; Test ohne „Zusammenfassende“ auf Englisch |
| F20 | Niedrig | bestätigt | Beträge in Freitexten bleiben sichtbar | D16 auf strukturierte Beträge beschränkt; Grenze in Hilfe und Handbuch |
| F21 | Niedrig | teilweise | „gesehen“ umfasst die Befunde nicht (`elster/freigabe.py:143–157`, :197–201) | Grenze in Hilfe und Handbuch. **Abgelehnt:** eigener `befund_hash`, denn A126 legt den gesehenen Inhalt über die Werte fest, und Prüfregel-Befunde sperren nicht (B22) |
| F22 | Niedrig | bestätigt | `letzter_abruf` fehlt → Dauerwarnung (`bank/lauf.py:169–172`) | „noch nie abgerufen“ ohne Warnung (D19) |
| F23 | Niedrig | bestätigt | Wirkung der CLI-Überschreibungen im Modus `--monate` offen | gelten für alle Jahre des Fensters; Test `test_monate_mit_quartal_ueberschreibt_alle_jahre` (Schritt 3) |
| F24 | Niedrig | teilweise | „heute“ hängt an der Server-Zeitzone; kein `TZ` im Container | Grenze und Betriebshinweis in `docs/betrieb.md` (B24, Schritt 18); reine Funktionen nehmen `heute`. **Abgelehnt für P2:** Änderung an Compose oder Uhr, dafür eine eigene Änderung (Q27) |

### Prüfung des Codes (Schritt 19)

Drei unabhängige Prüfer (Fachlogik FA, Sicherheit und Technik SI, Ganzes gegen Plan, Spec
und Doku GA) fanden 21 Befunde; je Sicht prüfte ein Gegenprüfer jeden Befund am Code
(Belege und Urteile: `/opt/accounti/.claude/arbeit/p2/gesamt/befunde.json`). Die Schwere ist
die der Gegenprüfung: 7 „Mittel“, 14 „Niedrig“, keiner „Hoch“; 17 bestätigt, 4 teilweise.
Alle sind behoben. Tests zuerst rot im Verhalten, wo nicht anders vermerkt. Dateien:
`unterwegs` = `test_api_freigaben_unterwegs.py`, `doku` = `test_doku_p2.py` (neu).

| Nr | Schwere | Urteil | Befund | Behebung | Commit | Test |
|---|---|---|---|---|---|---|
| FA-1, GA-1 | Mittel | bestätigt | Laufende Berichtigung nach der Frist: „in -40 Tagen · übermittelt“ auf `/` und in `accounti uebersicht` | „Frist war am …“, „heute fällig“, Stand „übermittelt · Berichtigung 1 von 2“ bzw. „… freigegeben, noch nicht übermittelt“; Web, CLI, Englisch | 2fce334 | `test_uebersicht.py::test_fristen_karte_nennt_berichtigung_und_vergangene_frist`, `::test_fristen_karte_berichtigung_vor_und_nach_der_frist`, `test_cli_uebersicht.py::test_berichtigung_nach_der_frist_mit_stand`, `test_api_uebersicht.py::test_berichtigung_nach_der_frist_auf_der_startseite` |
| FA-2 | Niedrig | bestätigt | Eine Prüfregel, die mit einer anderen Ausnahme abbricht, macht die Freigabe erst nach dem Einmalcode zu 500 | Jede Ausnahme einer Regel wird Warnung mit Typnamen; nur Datenbankfehler und nicht lesbare Einstellungen gehen weiter | 0e91d89 | `unterwegs::test_pruefregel_wirft_sperrt_nicht`, `test_cli_kontenrahmen_datei.py`, `test_pruefung_regeln.py::test_beschaedigtes_pdf_im_archiv_kostet_nur_seine_angaben` |
| SI-3 | Mittel | bestätigt | wie FA-2, etwa ein nicht lesbares Original im Archiv | mit FA-2 | 0e91d89 | wie FA-2 |
| FA-3 | Niedrig | bestätigt | Freigegebene Karte verschweigt einen sperrenden Befund, der nach der Freigabe entstand (W71) | Befund und „Abgabe gesperrt …“ statt des Befehls; W71, Grenze, Hilfe | 005346d | `unterwegs::test_sperrender_befund_nach_der_freigabe_statt_des_befehls` |
| FA-4 | Niedrig | teilweise | Ungültiger Abschnitt `pruefung`: Fehlertext mit Serverpfad für jede Person mit `LESEN` | Fester Text ohne Pfad und Ursache auf Karte, in Hinweisen und CLI; Typname im Protokoll | 19364bc | `unterwegs::test_pruefregeln_abschnitt_pruefung_ungueltig_ohne_ursache`, `test_cli_kontenrahmen_datei.py::test_ustva_json_mit_warnung_ohne_pfad` |
| SI-6 | Niedrig | bestätigt | wie FA-4 | mit FA-4 | 19364bc | wie FA-4 |
| FA-5, GA-8 | Niedrig | bestätigt | `accounti uebersicht` nennt in „Fristen“ keinen Zeitraum | Zeitraum am Titel, JSON unverändert | 275b857 | `test_cli_uebersicht.py::test_fristen_text_nennt_den_zeitraum` |
| SI-1 | Mittel | bestätigt | Änderung einer Aufgabe zwischen Prüfung und Schreiben wird überschrieben | Die geprüfte Aufgabe geht weiter, `finde_aufgabe` vergleicht die Version (D11b) | d186b26 | `test_api_aufgaben.py::test_aenderung_zwischen_pruefung_und_schreiben_409`, unter PostgreSQL `::test_gleichzeitige_zuweisung_unter_postgresql` |
| SI-2 | Mittel | bestätigt | Nachgeladene Prüfläufe ohne Grenze im gemeinsamen Threadpool | Höchstens zwei je App (`app.state.prueflaeufe`), keiner für eine verlassene Seite | b1f1473 | `unterwegs::test_pruefregeln_hoechstens_zwei_gleichzeitig`, `::test_pruefregeln_verlassene_seite_rechnet_nicht` |
| SI-4 | Niedrig | bestätigt | PostgreSQL: Nummer über 32 Bit und NUL im Formular ergeben 500 | `ascii_zahl` bis 2^31-1 (404), NUL in jedem Formular 400 | 5ead198 | `test_api_aufgaben.py::test_ascii_zahl_hoechstens_32_bit`, `::test_nul_im_formular_400_ohne_schreiben` |
| SI-5 | Niedrig | bestätigt | Kein P2-Test lief gegen PostgreSQL | Sechs Tests mit `@mit_postgresql` (unten); `webwelt(db=…)`. Kein weiterer Fehler gefunden | 978909e | unten |
| SI-7 | Niedrig | bestätigt | Gesperrte Datenbank belegt den Zählthread je Zähler neu | Antwortet sie nicht, entfallen die übrigen Zähler; Zeitlimit der Zählquelle (D14) | 44e5a0a | `test_api_lesezugriff.py::test_gesperrte_datenbank_belegt_thread_nur_einmal` |
| GA-2 | Niedrig | bestätigt | Handbuch 6, 7, 8 beschreiben die Oberfläche vor P2; CHANGELOG verschweigt den Wegfall (D21) | Vier Stellen angeglichen, Wegfall und Ersatz im CHANGELOG | 7e5f153 | `doku::test_handbuch_ohne_die_oberflaeche_vor_p2`, `::test_changelog_nennt_den_wegfall_der_alten_uebersicht` |
| GA-3 | Mittel | teilweise | „Rund 12 s je Karte“ gilt nur für einen Abruf; zwei zugleich dauerten je 29 s | `hx-sync`: Karten laden nacheinander. Nachgemessen: 12,0 s, zweite nach 23,9 s; Handbuch, „Leistung“, „Grenzen“, Q34 | b1f1473, 1cb2d6c | `unterwegs::test_pruefregeln_nachgeladen_nicht_beim_oeffnen`, `test_uebersicht_last.py::test_freigaben_pruefregeln_nachgeladen` (Messung, ohne Ziel) |
| GA-4 | Niedrig | teilweise | Schon übermittelter Zeitraum bietet das Formular ohne Hinweis auf Kz 10 an | Meldezeile vor dem Formular, Knopf „Berichtigte Voranmeldung freigeben“, Titel „Berichtigung …“. Das Formular bleibt (wie CLI) | 7dd344b | `unterwegs::test_schon_uebermittelt_nennt_die_berichtigung` |
| GA-5 | Mittel | bestätigt | Betrag im Kartenkopf ohne Bezeichnung (A126) | „Zahllast (Kz 83)“ bzw. „Überschuss (Kz 83)“, `karte(summe_text=…)` | 418fbad | `unterwegs::test_betrag_im_kartenkopf_ist_beschriftet`, Browserprobe (unten) |
| GA-6 | Niedrig | bestätigt | Ab dem dritten Zeitraum fehlt die Zahllast, auf die die Übersicht verlinkt (D5, AK10) | Zeile mit „Zahllast laut Freigabe vom …“; AK10-Test vergleicht Beträge am Ziel | 97929cf | `unterwegs::test_zeile_nennt_die_zahllast_laut_freigabe`, `test_api_uebersicht.py::test_ak10_jede_zahl_ist_link_mit_gleicher_liste` |
| GA-7 | Niedrig | teilweise | Sechs Texte in Hilfe, Handbuch, CHANGELOG und Auswahl passen nicht zum Code | Texte angeglichen; „Anderer Zeitraum …“ springt zu `#ustva-titel`. Abgelehnt: Pille „1 von 2“ auf der Karte (A126) und andere Reihenfolge (D22, W78) | 28aecaa | `test_api_hilfe.py::test_hilfe_nennt_was_die_seiten_zeigen`, `doku::test_doku_nennt_was_die_seiten_zeigen`, `unterwegs::test_anderer_zeitraum_per_auswahl` |
| GA-9 | Niedrig | bestätigt | `TZ` in `.env` erreicht den Container nicht | `betrieb.md` nennt den Block `environment`; Compose-Datei unverändert (Q27) | 7ee9e5c | `doku::test_betriebsanleitung_sagt_wie_tz_in_den_container_kommt` |

- **PostgreSQL (SI-5):** `test_api_lesezugriff.py::test_zaehler_fuer_unter_postgresql`,
  `test_elster_meldestand.py::test_geschichte_und_stand_unter_postgresql`,
  `test_aufgaben_liste.py::test_filter_und_anzahl_unter_postgresql`,
  `test_api_aufgaben.py::test_posts_unter_postgresql` und
  `::test_gleichzeitige_zuweisung_unter_postgresql` (2 Fälle),
  `test_api_uebersicht.py::test_alle_karten_unter_postgresql`. Die Behebungen lagen schon vor,
  darum waren sie sofort grün; dass sie greifen, zeigen Mutationen in einer Kopie: ohne
  32-Bit-Grenze 500 statt 404, ohne NUL-Prüfung 500 statt 400, ohne Versionsvergleich zweimal
  303, ohne Zeitlimit der Zählquelle Zeitüberschreitung. Lauf gegen PostgreSQL 16: alle
  20 Dateien mit PG-Tests, 699 passed, keiner übersprungen.
  Der CI-Job `postgresql` ruft `pytest` ohne Dateiliste auf und nimmt die Tests von selbst mit.
- **Browserprobe nach GA-5** (Chromium, `/freigaben`, 1440, 390 und 320 px, hell und dunkel,
  alle Personen, mit Abläufen): 48 Messungen, 0 Befunde (AK1 bei 390 und 320 px, AK2 bei 1440
  und 390 px — axe läuft bei 320 px nicht). AK101 bei 390 × 844:
  Knopf mit Lauf 622–666, ohne Lauf 694–738, Leiste ab 780 (vorher ohne Lauf 693–737). Bei
  320 px (AK1 mit und ohne Lauf ohne Befund) liegt der Knopf unter dem ersten Bild
  (320 × 568); AK101 gilt nur für 390 × 844. Nach GA-7 (nur 390 × 844, mit Lauf)
  „Anderer Zeitraum …“ geprüft: Der Abschnitt steht direkt unter der Kopfleiste.

**Gegenprüfung der Nachbesserung:** Ein frischer Prüfer hielt von den 21 Behebungen 20 für
vollständig (GA-7 teilweise) und fand sechs weitere Punkte (1 „Mittel“, 5 „Niedrig“). Alle
sind am Code nachgeprüft, bestätigt und behoben; abgelehnt ist keiner.

| Nr | Schwere | Urteil | Befund | Behebung | Commit | Test |
|---|---|---|---|---|---|---|
| GA-7 (Rest), N-4 | Niedrig | bestätigt | „nach „Zurück“ stehen die neuen Werte da“ stimmt nicht für einen über „Anderer Zeitraum …“ gewählten Zeitraum: „Zurück“ führte auf `/freigaben` ohne ihn | Die Route gibt den Rückweg vor (`request.state.zurueck`, gelesen von `zurueck_pfad`): jede Fehlerseite der USt-VA-Freigabe führt auf `/freigaben?zeitraum=…#ustva-…`, auch nach falschem Code (403); unverständlicher Zeitraum weiter `/freigaben`. Hilfetext unverändert, jetzt richtig; Handbuch 11 ergänzt | d383806 | `unterwegs::test_zurueck_fuehrt_auf_die_karte_des_zeitraums` |
| N-1 | Niedrig | bestätigt (Rückfall durch b1f1473) | Seit `hx-sync` blendet der Abruf der zweiten Karte die Fehlermeldung der ersten sofort aus | Die Karte sagt es selbst: „Befunde der Prüfregeln nicht geladen“ mit Link (`[data-nicht-geladen]`, vom Server gerendert, von `accounti.js` gezeigt); ein nachgeladener Abruf räumt `#netzhinweis` auch sonst nicht weg | 11a42f4 | `unterwegs::test_pruefregeln_nicht_geladen_steht_auf_der_karte`; im Browser `--ablaeufe` „Prüfregeln nicht geladen“ (neu; 500, 503, Netzabbruch): vorher 6 von 12 Punkten rot, jetzt alle grün |
| N-2 | Mittel | bestätigt | `test_kein_web_eintrag_ohne_angemeldeten_benutzer` ist seit 28527bd rot: Er zählt die Aufgabe Nr. 1 des Aufbaus („system“) mit | Nur Zeilen nach dem Aufbau zählen; beide Tabellen müssen neue Zeilen haben. „system“ bleibt verboten: Mit „system“ als Autor bzw. Ersteller im Code ist der Test rot | 3531d2d | der Test selbst, umgestellt |
| N-3 | Niedrig | bestätigt | Bei fehlender oder defekter Kontenrahmen-Datei verweist der feste Text auf `accounti einstellungen pruefen`, das „0 Fehler“ meldet | Text ohne Pfad: „… einstellungen pruefen, sonst accounti pruefen“; CHANGELOG und Grenze angepasst. `einstellungen pruefen` prüft die Datei weiter nicht (Befunde nennen Abschnitte und Felder, nie Werte, A116) | 6c53648 | `test_cli_kontenrahmen_datei.py::test_ustva_json_mit_warnung_ohne_pfad` (führt den zweiten Befehl aus), `unterwegs::test_pruefregeln_abschnitt_pruefung_ungueltig_ohne_ursache` |
| N-5 | Niedrig | bestätigt | Handbuch 11 („Sperrt danach …“ am falschen Bezug) und CHANGELOG („fehlt nur seine Zahl“, seit SI-7 unvollständig) | Beide Stellen angeglichen | 7d2c7e2 | `doku::test_doku_nennt_was_die_seiten_zeigen` (2 Fälle) |
| N-6 | Niedrig | bestätigt | Sechs Mutationen an den Behebungen überleben | Sechs Fälle ergänzt; jede Mutation ist jetzt rot (Verhalten unverändert, darum sofort grün) | 626c56e | `unterwegs::test_betrag_im_kartenkopf_ist_beschriftet` (0,00 €), `::test_pruefregeln_datenbankfehler_bleibt_ein_fehler[quelle]`, `test_cli_kontenrahmen_datei.py` (`gesperrt`), `test_belege_erkennung.py::test_pdf_mit_kennwort_nennt_das_kennwort`, `test_api_lesezugriff.py::test_antwortet_nicht_erkennt_sperre_zeitlimit_und_verbindung` (verworfene Verbindung, 08006) |

- **Läufe danach** (`begrenzt`, `GITHUB_ACTIONS=true`, ohne PostgreSQL): `test_api_*`
  688 passed, 7 skipped; `test_cli_*` 576 passed, 1 skipped; ELSTER, Übersicht, Belege, i18n,
  Doku und Browserprobe-Welt 638 passed, 9 skipped; Prüfregeln und Abhängigkeiten 318 passed, 5 skipped. Kein
  Fehler; `ruff` und `mypy` ×3 grün. Browserprobe `/freigaben` (fritz, 1440, 390, 320 px, hell
  und dunkel) mit AK101 und dem neuen Ablauf: 8 Messungen, 0 Befunde.
