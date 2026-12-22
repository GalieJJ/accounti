# 8 Steuern

Dieses Kapitel beschreibt die Umsatzsteuer-Meldungen, die accounti aus den Buchungen
erstellt: die **Umsatzsteuer-Voranmeldung** (USt-VA) mit Übermittlung an ELSTER, die
**Dauerfristverlängerung** mit Sondervorauszahlung, die **Zusammenfassende Meldung** (ZM),
die **OSS-Meldung** und den **Fristenkalender**.

Wozu: Unternehmer melden die Umsatzsteuer monatlich oder vierteljährlich elektronisch an
(§ 18 Abs. 1 UStG). accounti ermittelt die Kennziffern des amtlichen Vordrucks aus den
Buchungen, prüft sie auf Plausibilität, lässt sie von einem Menschen freigeben und
übermittelt erst dann — mit einem Protokoll, das nur wachsen kann. Steuererklärungen
werden abgegeben, nicht ausgelöst: Ohne menschliche Freigabe geht nichts an das Finanzamt.

accounti ersetzt keine Steuerberatung. Voranmeldungszeitraum, Dauerfristverlängerung, OSS
und die Zuordnung der Konten zu Kennziffern mit dem Steuerberater abstimmen.

## Wo wird was bedient?

| Funktion | CLI | Browser |
|----------|-----|---------|
| Kennziffern berechnen, Plausibilisierung | `accounti ustva`, `ustva pruefen` | — |
| Voranmeldung freigeben | `accounti ustva freigeben` | **Freigaben** (`/freigaben`): Abschnitt „Umsatzsteuer-Voranmeldung“, Zeitraum eintippen, Einmalcode |
| Übermitteln (Test oder echt) | `accounti ustva uebermitteln` | — |
| Dauerfristverlängerung | `accounti ustva dauerfrist` | — |
| Zusammenfassende Meldung | `accounti zm` | — |
| OSS-Meldung | `accounti marktplatz oss` | — |
| Fristenkalender | `accounti fristen` | — |
| Übermittlungsprotokoll, Zahllast nachholen, Zertifikats-PIN | `accounti elster protokoll`, `zahllast`, `pin` | — |
| Vier-Augen-Prinzip für Steuermeldungen ein- oder ausschalten | `accounti einstellungen setzen elster.vier_augen true --grund …` | — (Einstellungsseiten **geplant**, P5); die zweite Freigabe geht auch auf **Freigaben** |

**Im Browser** (Baustein 10c, P2): Fristenliste mit Stand (`/steuern/fristen`), Fristen-Karte
in der Übersicht und Freigabe der Voranmeldung „unterwegs“ mit Kennziffern, Befunden,
Zeitraumwahl und dem Stand „wartet auf eine zweite Person“ beim Vier-Augen-Prinzip
([Kapitel 11](11-weboberflaeche.md#umsatzsteuer-voranmeldung)).

## Grundlagen

| Begriff | Bedeutung |
|---------|-----------|
| Voranmeldungszeitraum | Monat oder Kalendervierteljahr (§ 18 Abs. 2 UStG); in accounti `2026-08` bzw. `2026-Q3` |
| Abgabefrist | 10. Tag nach Ablauf des Zeitraums (§ 18 Abs. 1 UStG); mit Dauerfristverlängerung einen Monat später (§ 46 UStDV); Wochenende und Feiertag → nächster Werktag (§ 108 Abs. 3 AO) |
| Kennziffer (Kz) | Feld des Vordrucks, z. B. Kz 81 Umsätze 19 %, Kz 66 Vorsteuer, Kz 83 Vorauszahlung (Zahllast) |
| Zahllast | Kz 83: Umsatzsteuer minus Vorsteuer; negativ = Erstattung |

accounti rechnet nach dem Vordruck **USt 1 A 2026** (BMF-Schreiben vom 29.12.2025). Zwei
Regeln daraus: Bemessungsgrundlagen stehen in **vollen Euro** (Cent werden abgeschnitten),
Steuerbeträge mit Cent; zu Kz 81, 86, 87, 89, 93 und 90 rechnet ELSTER die Steuer selbst aus
der Bemessungsgrundlage — accounti rechnet genauso, damit Kz 83 zu ELSTERs Rechnung passt.
Innergemeinschaftliche Fernverkäufe im OSS stehen als Nettoumsatz in Kz 45; die Steuer
darauf geht über die OSS-Meldung.

## Einstellungen (`elster`)

**Wo:** Datei oder `accounti einstellungen`
([Kapitel 2](02-einrichtung.md#einstellungen-in-der-datenbank)); `eric.*` nur in der Datei.
Alles ist optional: Ohne den Abschnitt rechnet accounti monatlich, ohne
Dauerfristverlängerung, mit den bundeseinheitlichen Feiertagen und kann nur im Testmodus
übermitteln. Zeitabhängige Werte („ab 2027 Quartal“, mit `einstellungen setzen … --ab 2027`)
beschreibt
[Kapitel 2 › Steuerliche Grundwerte](02-einrichtung.md#steuerliche-grundwerte-und-periodenwerte).
Voranmeldungszeitraum und Dauerfristverlängerung eines Jahres mit freigegebener oder
übermittelter Meldung oder mit Jahresabschluss ändert accounti nicht mehr
([Kapitel 2 › Verlauf und Sperren](02-einrichtung.md#verlauf-und-sperren)). Finanzamt,
Steuernummer, Bundesland und Voranmeldungszeitraum gehören zur Stufe mit Einmalcode (in der
CLI braucht mit Benutzern ohnehin jede Änderung den Code); eine neue IBAN des Finanzamts ist
meldepflichtig. `vier_augen` einschalten gehört ebenfalls zu dieser Stufe; ausschalten ist bei
aktivem Schalter ein **Antrag**, den eine zweite Person bestätigt
([Vier-Augen-Prinzip](#vier-augen-prinzip-für-steuermeldungen)). Jede Änderung an
`vier_augen` ist meldepflichtig.

| Schlüssel | Standard | Bedeutung |
|-----------|----------|-----------|
| `voranmeldungszeitraum` | `monat` | `monat` oder `quartal`, auch je Jahr (`{ 2026: monat, 2027: quartal }`) |
| `dauerfristverlaengerung` | `false` | Frist + 1 Monat, auch je Jahr |
| `sondervorauszahlung` | — | festgesetzte Sondervorauszahlung je Jahr, z. B. `{2026: 4000.00}` (Kz 39 im Dezember); sonst die angemeldete aus dem Protokoll |
| `bundesland` | — | Kürzel, z. B. `BY`: Feiertage für Fristen und Format der Steuernummer |
| `steuernummer` | `mandant.steuernummer` | Steuernummer im 13-stelligen ELSTER-Format |
| `finanzamt.name` | — | Kreditor für die Zahllast |
| `finanzamt.iban` | — | hilft der Zuordnung von Zahlung oder Lastschrift |
| `hersteller_id` | — | eigene Hersteller-ID (TransferHeader, bis 2026 auch Kz 09); ohne sie nur Testmodus |
| `produkt_name` | `accounti` | Produktname im Datensatz |
| `uebermittler` | `eric` | `eric` oder `attrappe` (gibt nie ab, nur für `--test`/`--testfall`) |
| `zm_zeitraum` | — | `monat` oder `quartal`: Meldezeitraum der Zusammenfassenden Meldung (Fristenliste, Übersicht); ohne Wert keine ZM-Fristen |
| `vier_augen` | `false` | `true`: USt-VA und Dauerfristantrag brauchen zwei Freigaben von zwei Personen ([Vier-Augen-Prinzip](#vier-augen-prinzip-für-steuermeldungen)) |
| `eric.bibliothek`, `eric.plugins`, `eric.log` | — | Pfade der ERiC-Bibliothek, ihrer Plugins (Standard `plugins2` daneben) und des Protokollordners |
| `eric.zertifikat`, `eric.pin_datei` | — | ELSTER-Zertifikat (`.pfx`) und verschlüsselte PIN-Datei (`accounti elster pin`); ohne PIN-Datei gilt das Geheimnis `elster.pin` |
| `abweichung_prozent`, `abweichung_mindestens` | 50, 1000 | Hinweis, wenn Kz 83 so stark vom Vormonat/Vorjahresmonat abweicht |
| `steuerrelevante_konten` | Erlöskonten des Kontenrahmens | ersetzt die Liste der Erlöskonten (Bereiche wie `"8000-8959"`) |
| `kennziffern_konten` | — | eigene Konten → Kennziffer, z. B. `{"8150": 43}` |
| `konten_ohne_kennziffer` | — | Steuerkonten außerhalb der deutschen Voranmeldung (ohne Warnung) |
| `konto_vorauszahlung`, `konto_sondervorauszahlung` | SKR03 1780/1781, SKR04 3820/3830 | Konten der Zahllast-Buchung |

**Steuernummer:** ELSTER verlangt das 13-stellige Bundesschema: Finanzamtsnummer (4 Stellen),
eine `0`, dann Bezirk, Unterscheidungsnummer und Prüfziffer. Aus der Landesschreibweise
rechnet accounti mit `bundesland` um (Bayern `181/815/08155` → `9181081508155`). Passt die
Nummer nicht, bricht die Übermittlung mit dem Grund ab (siehe
[Häufige Fehler](#häufige-fehler)).

## Umsatzsteuer-Voranmeldung

**Wo:** CLI; Freigabe auch im Browser.

### Ablauf

1. **Zeitraum vollständig buchen.** Bankumsätze kontiert, offene Posten zugeordnet,
   Rechnungen verbucht, Buchungen „zur Prüfung“ entschieden ([Kapitel 4](04-bank-und-kontierung.md)
   bis [Kapitel 6](06-rechnungen-kontakte-opos.md)). Die Prüfregeln aus
   [Kapitel 5](05-pruefen-und-freigeben.md) laufen mit `accounti pruefen --period 2026-09`.

2. **Kennziffern berechnen** — mit Plausibilisierung:

   ```bash
   accounti ustva --period 2026-09
   accounti ustva --period 2026-09 --json     # maschinenlesbar
   ```

   Ausgabe aus einem Probelauf (Ausgangsrechnung über 960 € zu 19 % und 40 € zu 7 %):

   ```
                               Umsatzsteuer-Voranmeldung September 2026
   ┏━━━━━━━┳━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┓
   ┃ Zeile ┃ Kz ┃ Bezeichnung                                      ┃ Bemessungsgrundlage ┃ Steuer ┃
   ┡━━━━━━━╇━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━┩
   │    13 │ 81 │ Steuerpflichtige Umsätze zum Steuersatz von 19 % │                 960 │ 182,40 │
   │    14 │ 86 │ Steuerpflichtige Umsätze zum Steuersatz von 7 %  │                  40 │   2,80 │
   │    37 │    │ Umsatzsteuer                                     │                     │ 185,20 │
   │ 38–44 │    │ Vorsteuer                                        │                     │   0,00 │
   │    50 │ 83 │ Vorauszahlung                                    │                     │ 185,20 │
   └───────┴────┴──────────────────────────────────────────────────┴─────────────────────┴────────┘
     i Hinweis  3 weitere Prüfbefunde (Warnung, Hinweis) im Zeitraum — accounti pruefen --period
   2026-09
   Freigabe möglich (accounti ustva freigeben)
   ```

3. **Nur die Befunde** (Exit-Code 1, wenn die Freigabe gesperrt ist — für Skripte):

   ```bash
   accounti ustva pruefen --period 2026-09
   ```

4. **Freigeben** — immer durch einen Menschen. Die Freigabe hält fest, wer welche Werte wann
   freigegeben hat, und hängt am Prüfwert (Hash) genau dieser Werte:

   ```bash
   accounti ustva freigeben --period 2026-09 --von "Erika Muster"
   ```

   ```
   Freigegeben von Erika Muster am 17.12.2026 15:57 — Kz 83 185,20 € (Werte-Hash 77f1eaafc02f…)
   Abgeben: accounti ustva uebermitteln --period 2026-09
   ```

   Mit eingerichteten Benutzern muss `--von` ein Benutzer mit Rolle `freigeber` sein, der
   seinen Einmalcode eingibt. Ändert sich danach eine Buchung im Zeitraum, passt die
   Freigabe nicht mehr; ein neuer Fehler-Befund sperrt die Abgabe auch mit Freigabe. Eine
   erfolgreiche Abgabe verbraucht die genutzte Freigabe und jede ältere Freigabe derselben
   Werte — eine doppelte Freigabe trägt keine zweite Abgabe; eine berichtigte Anmeldung
   braucht eine neue Freigabe. Mit `elster.vier_augen: true` geben zwei Personen frei
   ([unten](#vier-augen-prinzip-für-steuermeldungen)).

   **Im Browser:** **Freigaben** (`/freigaben`) → Abschnitt „Umsatzsteuer-Voranmeldung“:
   Karte des Zeitraums öffnen oder ihn unter „Anderer Zeitraum …“ wählen, Einmalcode
   eingeben, **Voranmeldung freigeben**.
   Die Seite meldet „Umsatzsteuer-Voranmeldung … freigegeben von … — Kz 83 … €“. Sind genau
   diese Werte schon freigegeben, meldet sie „nichts zu tun“; der Code wird bei fachlichen
   Fehlern nicht verbraucht. Die Karte zeigt vorher Kennziffern, Zahllast und Befunde;
   freigegeben wird genau dieser Inhalt (Werte-Hash).

5. **Im Testmodus übermitteln** — Datensatz erzeugen und prüfen, nichts abgeben:

   ```bash
   accounti ustva uebermitteln --period 2026-09 --test --ausgabe ustva-2026-09.xml
   ```

   Ausgabe aus dem Probelauf (Übermittler `attrappe`, ohne eigene Hersteller-ID):

   ```
   Datensatz → ustva-2026-09.xml
   Datensatz geprüft — nichts abgegeben
     warnung: Hersteller-ID 74931 ist seit ERiC 39.4 gesperrt, auch für Testfälle — eigene
   Hersteller-ID eintragen (elster.hersteller_id)
     Modus pruefung · Weg attrappe (Attrappe (elster.uebermittler) — nichts wird abgegeben)
     Kz 83 185,20 €
     Protokoll Nr. 1 · Datensatz 20bd2ac608b5…
   Attrappe (elster.uebermittler) — es wurde nichts an ELSTER gesendet
   ```

6. **Abgeben** (nur mit eingerichtetem ERiC, [unten](#elster-einrichten)):

   ```bash
   accounti ustva uebermitteln --period 2026-09
   ```

   Nach erfolgreicher Abgabe bucht accounti die Zahllast als offenen Posten beim Finanzamt
   ([Zahllast](#zahllast)) und schlägt vor, die Monate festzuschreiben
   (`accounti periode schliessen 2026-09`, GoBD Rz. 108–110; [Kapitel 9](09-abschluss-und-gobd.md)).

Die Übermittlungsarten:

| Aufruf | Modus | Was geschieht |
|--------|-------|---------------|
| `uebermitteln --test` | Prüfung | Datensatz erzeugen und prüfen (mit ERiC durch ERiC selbst), nichts senden; geht auch ohne Freigabe und vor Ablauf des Zeitraums |
| `uebermitteln --testfall` | Testfall | mit Testmerker an ELSTER senden — ELSTER verarbeitet und löscht ihn; braucht ERiC und eigene Hersteller-ID |
| `uebermitteln` | echt | abgeben — nur mit Freigabe, nach Ablauf des Zeitraums und ohne Fehler-Befund |

**Jahreswechsel:** Daten eines Jahres (Voranmeldung oder Dauerfristverlängerung) sendet
accounti erst ab dem 1. Januar dieses Jahres; ELSTER verarbeitet früher übermittelte Daten
nicht, sie gelten als nicht abgegeben. Vorher geht nur `--test`. Ab dem Anmeldungszeitraum 2027
enthält der Datensatz keine Kz 09 mehr (ELSTER bietet sie nicht mehr an); dafür ist ERiC 45.2
oder neuer nötig.

**Erster Lauf ist immer Testmodus:** Gab es über den eingerichteten Weg noch keinen
erfolgreichen Prüf- oder Testfall-Lauf, prüft ein echter Aufruf nur („Erster Lauf über …:
Testmodus“); erst der nächste Aufruf gibt ab. Die Attrappe (`uebermittler: attrappe`) gibt nie
ab:

```
Die Attrappe gibt nichts ab — echte Abgabe nur über ERiC; Probeläufe mit --test oder --testfall
```

| Option (`ustva uebermitteln`) | Bedeutung |
|-------------------------------|-----------|
| `--period` | Zeitraum, z. B. `2026-08` oder `2026-Q3` |
| `--test` | Testmodus: erzeugen und prüfen, nichts abgeben |
| `--testfall` | mit Testmerker senden (schließt `--test` aus) |
| `--ausgabe DATEI` | Datensatz zusätzlich in diese Datei schreiben |
| `--archiv` | Belegarchiv für den übermittelten Datensatz (Standard `archiv/belege`) |

### Vier-Augen-Prinzip für Steuermeldungen

**Wo:** CLI (`ustva freigeben`, `ustva dauerfrist --freigeben`); die Freigabe der
Voranmeldung auch im Browser. Einstellung `elster.vier_augen` (Standard `false`).

Wozu: Eine Voranmeldung ist eine Steueranmeldung (§ 150 Abs. 1 Satz 3, § 168 AO) — wer allein
freigibt, kann sich auch allein irren. Mit dem Schalter gibt accounti eine Voranmeldung oder
einen Dauerfristantrag erst ab, wenn **zwei verschiedene Personen** genau dieselben Werte
freigegeben haben (GoBD Rz. 100–102, internes Kontrollsystem).

1. **Einschalten** — mit eingerichteten Benutzern nur, wenn es mindestens zwei aktive
   Benutzer mit dem Recht „Steuermeldungen freigeben“ (Rolle `freigeber`) gibt, sonst bliebe
   jede Meldung vor der Frist hängen:

   ```bash
   accounti einstellungen setzen elster.vier_augen true --grund "zwei Personen geben Steuermeldungen frei"
   ```

   ```
   elster: Version 2 gespeichert
   Meldepflichtige Änderung: elster.vier_augen
   ```

   Gibt es zwei solche Personen und ist der Schalter aus, empfiehlt ihn `accounti
   einstellungen pruefen` als Hinweis — „aus“ heißt wie für Freigabe und Abgabe: weder die
   Konfiguration noch die Datenbank-Version schalten ihn ein. Ist die Systemdatenbank nicht
   lesbar (ungültige Adresse, nicht erreichbar, Datei fehlt), läuft `pruefen` trotzdem durch
   und sagt „Systemdatenbank nicht lesbar — Vier-Augen-Empfehlung nicht geprüft“; eine
   fehlende Datei legt es nicht an. Steht `vier_augen: true` nur in der Datei (keine Version
   schaltet ihn ein), sagt `pruefen` „Hinweis elster: elster.vier_augen kommt nur aus der
   Konfiguration — ohne Registry oder ohne eingerichtete Benutzer kann eine eigene --config
   ihn übergehen; festhalten mit accounti einstellungen setzen elster.vier_augen true
   --grund …“ (bei festgelegtem `elster` mit dem Weg: „(dafür elster vorübergehend aus
   einstellungen.festgelegt nehmen)“ bzw. bei `einstellungen.quelle: datei` „(dafür
   einstellungen.quelle: datei vorübergehend aus der Datei nehmen — das gibt alle Abschnitte
   frei)“) — dann wie in diesem Schritt als Version festhalten.

2. **Erste Freigabe** — wie gewohnt, ohne `--von` (ohne Benutzer zählt der Anmeldename am
   Rechner):

   ```bash
   accounti ustva freigeben --period 2026-08
   ```

   ```
   Erste Freigabe von anna — das Vier-Augen-Prinzip verlangt eine zweite Person.
   Die zweite Person gibt frei mit: accounti ustva freigeben --period 2026-08
   ```

3. **Zweite Freigabe** — eine andere Person, angemeldet mit ihrem eigenen Konto am Rechner
   bzw. mit ihrem eigenen Einmalcode:

   ```bash
   accounti ustva freigeben --period 2026-08
   ```

   ```
   Freigegeben von anna und bob am 21.12.2026 12:35 — Kz 83 171,00 € (Werte-Hash 24d64cb1b2fd…)
   Abgeben: accounti ustva uebermitteln --period 2026-08
   ```

4. **Abgeben** — `accounti ustva uebermitteln --period 2026-08` wie oben. Vorher endet die
   Abgabe mit „UStVA 2026-08: erst eine Freigabe — eine zweite Person muss freigeben
   (Vier-Augen-Prinzip, elster.vier_augen)“. Das Übermittlungsprotokoll nennt beide
   („frei: anna und bob“).

Wer als Person zählt:

| Lage | Person | Regel |
|------|--------|-------|
| mit Benutzern (CLI) | der Benutzer, dessen Einmalcode bestätigt wurde (Rolle `freigeber`) | `--von` wählt nur, wessen Code gefragt wird; ohne `--von` der aktuelle Benutzer (`ACCOUNTI_BENUTZER` bzw. Anmeldename) |
| mit Benutzern (Browser) | der angemeldete Benutzer mit Einmalcode | **Freigaben** → „Umsatzsteuer-Voranmeldung“; die erste Freigabe meldet „Erste Freigabe von … — das Vier-Augen-Prinzip verlangt eine zweite Person.“ |
| ohne Benutzer | Anmeldename des **Betriebssystems** | `--von` und `ACCOUNTI_BENUTZER` zählen nicht; ein `--von` mit anderem Namen ist ein Fehler |

Dieselbe Person ein zweites Mal wird abgewiesen („anna hat bereits freigegeben — eine zweite
Person muss freigeben“) — vor der Abfrage des Einmalcodes, der Code bleibt unverbraucht (auch
beim Dauerfristantrag). Eine Freigabe von **vor** dem Einschalten zählt nicht mit; ändern sich
die Werte zwischen den beiden Freigaben, beginnt es von vorn. Der Dauerfristantrag geht genauso
(`ustva dauerfrist --jahr 2027 … --freigeben` durch beide Personen, dann `--uebermitteln`).

**Ausschalten** ist bei aktivem Schalter eine Lockerung: `einstellungen setzen
elster.vier_augen false --grund …` legt einen **Antrag** an, den eine zweite Person mit dem
Recht „Steuermeldungen freigeben“ innerhalb von 7 Tagen bestätigt (`accounti einstellungen
antraege bestaetigen NR`). Schaltet ihn die jüngste Datenbank-Version ein, geht er nur so
aus: Eine Konfigurationsdatei kann ihn dann nicht **abschalten** — er bleibt an, auch wenn die
Datei `elster` festlegt (`einstellungen.quelle: datei`, `festgelegt`) oder jemand eine eigene
`--config` übergibt; die CLI sagt dann „Vier-Augen-Prinzip aus der Datenbank-Version
(elster.vier_augen) — eine Konfiguration kann es nur einschalten“. Steht `vier_augen: true`
dagegen nur in der Datei (noch keine Version von `elster`), gilt die Datei: Wer sie ändert
oder ohne Registry bzw. ohne eingerichtete Benutzer eine eigene `--config` übergibt,
schaltet ihn ab. Wer sich auf den Schalter
verlassen will, hält ihn als Version fest: `accounti einstellungen setzen elster.vier_augen
true --grund "…"`. Eine erste Freigabe, die noch mit Schalter entstand, trägt allein keine
Abgabe; nach dem Abschalten neu freigeben.
Ebenso bei aktivem Schalter: die Schwelle für automatisches Buchen
(`llm.auto_buchen_schwelle`) senken und Prüfregeln abschalten (`pruefung.abgeschaltet`) —
beides ändert, was in der Voranmeldung landet
([Kapitel 2](02-einrichtung.md#bestätigung-und-anträge)). Gemessen wird dabei auch an der
jüngsten Datenbank-Version von `llm` bzw. `pruefung` (ohne Version am Standard): Eine eigene
`--config`, die die gesenkte Schwelle schon enthält, macht aus `setzen` oder `uebernehmen
--aus-datei` trotzdem einen Antrag.

### Plausibilisierung

Jede Berechnung prüft die Werte. **Fehler** sperren die Freigabe, **Warnungen** und
**Hinweise** muss ein Mensch gesehen haben, sie halten nichts auf. Die Regeln ändern nie
Daten.

| Regel | Schwere | Befund |
|-------|---------|--------|
| `zeitraum_laufend` | Fehler (im Testmodus Warnung) | Zeitraum noch nicht abgelaufen — die Werte sind vorläufig |
| `offene_buchungen` | Fehler | Buchungen im Zeitraum liegen noch zur Prüfung |
| `ohne_steuerschluessel` | Fehler | Erlöse ohne Steuerschlüssel und ohne Kennziffer |
| `ustid` | Fehler | ig. Lieferung, Dreiecksgeschäft oder EU-Leistung ohne qualifiziert bestätigte USt-IdNr. ([Kapitel 6](06-rechnungen-kontakte-opos.md#ust-idnr-beim-bzst-bestätigen)) |
| `konsistenz` | Fehler / Warnung | Bemessungsgrundlage ohne Steuer und umgekehrt; § 13b-Steuer passt zu keinem Satz |
| `verprobung` | Warnung | gebuchte Umsatzsteuer weicht von der gemeldeten ab |
| `oss` | Warnung | EU-Privatkunde mit deutscher Umsatzsteuer trotz OSS |
| `ermittlung` | Warnung / Hinweis | § 13b ohne bekannten Leistenden, Steuerkonto ohne Kennziffer, EU-Kunde auf nicht steuerbarem Konto; fehlender Steuerbetrag |
| `beleg_nach_zeitraum` | Warnung | Vorsteuer aus einer Rechnung, die erst nach Ende des Zeitraums einging (§ 15 Abs. 1 Nr. 1 UStG) |
| `abgegeben_abweichend` | Warnung | die abgegebene Anmeldung passt nicht mehr zu den Buchungen ([Berichtigung](#berichtigte-voranmeldung)) |
| `marktplatz` | Warnung | offener Fehler-Befund einer Marktplatz-Abrechnung im Zeitraum |
| `pruefung` | Warnung / Hinweis | Befunde der Prüfregeln aus Baustein 7 im Zeitraum |
| `vergleich` | Hinweis | Kz 83 weicht stark vom Vormonat/Vorjahresmonat ab |

Beispiel eines gesperrten Zeitraums aus dem Probelauf:

```
  ✗ Fehler  Zeitraum 2026-12 ist noch nicht abgelaufen (endet am 31.12.2026) — abgegeben wird nach
seinem Ablauf (§ 18 Abs. 1 UStG), die Werte sind vorläufig
  ✗ Fehler  10.12.2026 4900 an 70000 100,00 € (RE-2026-0042): noch zur Prüfung (pruefung) — erst
entscheiden (accounti review), dann melden
Freigabe gesperrt: 3 Fehler — erst beheben
```

### Berichtigte Voranmeldung

Ändern sich Buchungen eines schon abgegebenen Zeitraums (Korrektur, Storno, nachträglich
geöffneter Monat), meldet die Plausibilisierung `abgegeben_abweichend` mit den geänderten
Kennziffern. Eine berichtigte Anmeldung ist **Pflicht**, wenn die Zahllast steigt
(§ 153 Abs. 1 AO), sonst möglich (oder über die Jahreserklärung):

1. Monat begründet öffnen, falls festgeschrieben (`accounti periode oeffnen 2026-09 --grund …`,
   Rolle `freigeber`).
2. Buchungen korrigieren.
3. `accounti ustva freigeben --period 2026-09 --von …` — accounti setzt Kz 10 (berichtigte
   Anmeldung).
4. `accounti ustva uebermitteln --period 2026-09`. Die berichtigte Anmeldung tritt im
   Protokoll neben die alte; gebucht wird nur die Differenz der Zahllast.

### Zahllast

Nach einer erfolgreichen echten Abgabe bucht accounti die Vorauszahlung (Kz 83) und führt
sie als offenen Posten beim Kreditor „Finanzamt“ (`elster.finanzamt.name`), fällig zur
Abgabefrist:

- Buchung: Umsatzsteuer-Vorauszahlungen (SKR03 1780, SKR04 3820) an Kreditor; die
  Sondervorauszahlung auf 1781 bzw. 3830.
- Eine Erstattung bucht umgekehrt und ist eine Forderung gegen das Finanzamt.
- Eine Berichtigung bucht nur die Differenz und verrechnet sie zuerst mit dem offenen Posten
  desselben Zeitraums.
- Zahlung oder Lastschrift gleicht den Posten über den Kontoumsatz aus (`accounti opos
  zuordnen`, [Kapitel 6](06-rechnungen-kontakte-opos.md#zahlungen-zuordnen)).

Scheitert die Buchung nach der Abgabe, bleibt der Nachweis im Protokoll. Nachholen:

```bash
accounti elster zahllast
```

```
Alle Abgaben sind gebucht — nichts nachzubuchen
```

## Dauerfristverlängerung und Sondervorauszahlung

**Wo:** CLI. Rechtsgrundlage: §§ 46–48 UStDV.

Mit Dauerfristverlängerung verschiebt sich jede Voranmeldungsfrist um einen Monat.
**Monatszahler** melden dafür bis zum 10. Februar eine **Sondervorauszahlung** an: ein Elftel
der Vorauszahlungen des Vorjahres zuzüglich der im Vorjahr abgezogenen Sondervorauszahlung.
Abgezogen wird sie in der letzten Voranmeldung des Jahres (Kz 39). **Quartalszahler** stellen
den Antrag ohne Sondervorauszahlung; er gilt fort.

1. In der Konfiguration `elster.dauerfristverlaengerung` setzen (ab dem Jahr, z. B.
   `{ 2026: false, 2027: true }`).
2. Sondervorauszahlung berechnen. Die Vorauszahlungen des Vorjahres liest accounti aus dem
   Übermittlungsprotokoll; fehlen Monate, ist die Summe anzugeben:

   ```bash
   accounti ustva dauerfrist --jahr 2027 --summe-vorjahr 24000
   ```

   ```
   Dauerfristverlängerung 2027
     Vorauszahlungen 2026: 24.000,00 € · Sondervorauszahlung 2026: 0,00 €
     Sondervorauszahlung 2027 (Kz 38, 1/11): 2.181,82 € — anzumelden bis 10.02.2027
   ```

   Ohne `--summe-vorjahr` und mit Lücken im Protokoll:

   ```
   Im Protokoll fehlen Voranmeldungen 2026: 2026-01, 2026-02, … — Summe der Vorauszahlungen mit --summe-vorjahr
   angeben
   ```

3. Freigeben, testen, abgeben — wie die Voranmeldung:

   ```bash
   accounti ustva dauerfrist --jahr 2027 --summe-vorjahr 24000 --freigeben --von "Erika Muster"
   accounti ustva dauerfrist --jahr 2027 --summe-vorjahr 24000 --test
   accounti ustva dauerfrist --jahr 2027 --summe-vorjahr 24000 --uebermitteln
   ```

   Nach der Abgabe bucht accounti die Sondervorauszahlung als offenen Posten beim Finanzamt.
   `--testfall` und `--uebermitteln` gehen für 2027 erst ab dem 01.01.2027 (siehe
   Jahreswechsel oben); im Dezember 2026 nur freigeben und `--test`.

   Ab 2027 enthält der Antrag keine Kz 09 mehr. Ein Antrag ohne Sondervorauszahlung
   (Quartalszahler) besteht dann nur aus Jahr und Steuernummer; diese Form ist noch nicht gegen
   das amtliche Schema 2027 geprüft — vor der ersten Abgabe mit `--test` über ERiC prüfen.

| Option (`ustva dauerfrist`) | Bedeutung |
|-----------------------------|-----------|
| `--jahr` | Jahr der Dauerfristverlängerung (Pflicht) |
| `--summe-vorjahr` | Summe der Vorauszahlungen (Kz 83) im Vorjahr, z. B. `39000` oder `39.000,00` |
| `--svz-vorjahr` | im Vorjahr abgezogene Sondervorauszahlung |
| `--freigeben`, `--von` | Freigabe erteilen (mit Benutzern: Rolle `freigeber`, Einmalcode; mit `elster.vier_augen` zwei Personen, ohne Benutzer zählt der Anmeldename statt `--von`) |
| `--uebermitteln` | abgeben |
| `--test`, `--testfall` | nur erzeugen und prüfen bzw. mit Testmerker senden |

Ist die Sondervorauszahlung vom Finanzamt abweichend festgesetzt, den Betrag in
`elster.sondervorauszahlung` eintragen; er gilt dann für Kz 39 im Dezember.

## Zusammenfassende Meldung

**Wo:** CLI. Rechtsgrundlage: § 18a UStG.

Wer innergemeinschaftliche Lieferungen, Dreiecksgeschäfte oder sonstige Leistungen nach § 3a
Abs. 2 UStG an Unternehmen in anderen EU-Staaten erbringt, meldet sie je USt-IdNr. des
Abnehmers an das BZSt — bis zum 25. Tag nach Ablauf des Meldezeitraums. Meldezeitraum ist der
Monat; vierteljährlich genügt, solange die ig. Lieferungen und Dreiecksgeschäfte im laufenden
und in keinem der vier vorangegangenen Quartale 50.000 € übersteigen (§ 18a Abs. 1 UStG) —
im Zweifel mit dem Steuerberater klären.

| Art | Kz der USt-VA | Inhalt |
|-----|---------------|--------|
| `L` | 41 | innergemeinschaftliche Lieferung |
| `D` | 42 | Lieferung des ersten Abnehmers im Dreiecksgeschäft |
| `S` | 21 | sonstige Leistung nach § 3a Abs. 2 UStG |

Beträge in vollen Euro; Minderungen (Gutschrift, Skonto) im Zeitraum, in dem sie eintreten.

```bash
accounti zm --period 2026-Q3
accounti zm --period 2026-Q3 --csv zm-2026-Q3.csv
```

Ohne EU-Umsätze aus dem Probelauf:

```
III. Quartal 2026: keine EU-Umsätze — keine Zusammenfassende Meldung nötig
```

Mit Umsätzen zeigt accounti je USt-IdNr. Abnehmer, Art und Summe, die Frist und die Befunde.
Ein Fehler (etwa eine unbestätigte USt-IdNr.) verhindert die CSV-Datei. Die Datei
(CSV-Version 3.0) wird im **ELSTER-Portal** über den ZM-Import hochgeladen — accounti
übermittelt die ZM nicht selbst.

## OSS-Meldung

**Wo:** CLI. Rechtsgrundlage: § 18j UStG.

Im **One-Stop-Shop** (OSS) meldet ein Unternehmen die Umsatzsteuer auf Fernverkäufe und
elektronische Leistungen an Privatkunden in anderen EU-Staaten zentral beim BZSt, mit dem
Steuersatz des Bestimmungslands — quartalsweise, bis zum letzten Tag des Folgemonats (ohne
Verschiebung auf Werktage). Die Teilnahme steht in `mandant.oss`, auch je Quartal
([Kapitel 2](02-einrichtung.md#steuerliche-grundwerte-und-periodenwerte)).

accounti stellt die Meldung aus den gebuchten Umsätzen auf OSS-Erlöskonten zusammen: aus
Marktplatz-Abrechnungen ([Kapitel 10](10-integrationen.md)) und aus eigenen Rechnungen (bei
SKR04 Länderkonten 4320–4327). Dabei gleicht es die gebuchte gegen die gemeldete Steuer ab.

```bash
accounti marktplatz oss --quartal 2026-Q3
accounti marktplatz oss --quartal 2026-Q3 --csv oss-2026-Q3.csv
```

```
                   OSS-Meldung 2026-Q3
┏━━━━━━━━┳━━━━━━┳━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━┓
┃ Land   ┃ Satz ┃ Bemessungsgrundlage ┃ Steuer ┃ Anzahl ┃
┡━━━━━━━━╇━━━━━━╇━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━┩
│ Gesamt │      │ 0,00                │ 0,00   │ 0      │
└────────┴──────┴─────────────────────┴────────┴────────┘
Abgabe beim BZSt bis 31.10.2026 (§ 18j UStG).
```

Liegen OSS-Buchungen noch zur Prüfung, ist die Meldung vorläufig; Differenzen zwischen
gebuchter und gemeldeter Steuer und negative Länderzeilen nennt accounti ausdrücklich. Die
Meldung selbst gibt der Nutzer im **BZSt-Online-Portal** ab — accounti übermittelt sie nicht.

## Fristenkalender

**Wo:** CLI (`accounti fristen`); im Browser `/steuern/fristen` (Liste mit Stand,
[Kapitel 11](11-weboberflaeche.md#steuern-fristen)).

```bash
accounti fristen --jahr 2026 --oss --zm quartal
```

```
                 Fristenkalender 2026 (Bayern)
┏━━━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Fällig am  ┃ Meldung ┃ Zeitraum ┃ Hinweis                    ┃
┡━━━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 10.02.2026 │ UStVA   │ 2026-01  │                            │
│ …          │         │          │                            │
│ 12.10.2026 │ UStVA   │ 2026-09  │ statt 10.10.2026 (Samstag) │
│ 26.10.2026 │ ZM      │ 2026-Q3  │ statt 25.10.2026 (Sonntag) │
│ 31.10.2026 │ OSS     │ 2026-Q3  │                            │
│ 10.11.2026 │ UStVA   │ 2026-10  │                            │
│ 10.12.2026 │ UStVA   │ 2026-11  │                            │
│ 11.01.2027 │ UStVA   │ 2026-12  │ statt 10.01.2027 (Sonntag) │
│ 25.01.2027 │ ZM      │ 2026-Q4  │                            │
│ 31.01.2027 │ OSS     │ 2026-Q4  │                            │
└────────────┴─────────┴──────────┴────────────────────────────┘
UStVA = Umsatzsteuer-Voranmeldung · ZM = Zusammenfassende Meldung · OSS = OSS-Steuererklärung
§ 108 Abs. 3 AO: Fristende an Samstag, Sonntag oder Feiertag → nächster Werktag; ZM mit den
Feiertagen am Sitz des BZSt (NW); OSS unverschoben.
```

Mit Dauerfristverlängerung als Monatszahler erscheint die Sondervorauszahlung
(`accounti fristen --jahr 2027 --dauerfrist --monat`):

```
│ 10.02.2027 │ Sondervorauszahlung │ 2027     │                            │
│ 10.03.2027 │ UStVA               │ 2027-01  │                            │
│ 12.04.2027 │ UStVA               │ 2027-02  │ statt 10.04.2027 (Samstag) │
```

| Option (`fristen`) | Bedeutung |
|--------------------|-----------|
| `--jahr` | Meldejahr (Standard: laufendes Jahr) |
| `--quartal` / `--monat` | Voranmeldungszeitraum (sonst Konfiguration) |
| `--dauerfrist` / `--ohne-dauerfrist` | Dauerfristverlängerung (sonst Konfiguration) |
| `--zm monat\|quartal` | ZM-Fristen zeigen |
| `--oss` | OSS-Fristen zeigen (ohne die Option nur für Quartale mit `mandant.oss`) |
| `--bundesland` | Feiertage dieses Landes (sonst `elster.bundesland`, sonst bundeseinheitlich) |

Vergangene Fristen erscheinen grau. Ob eine Meldung schon abgegeben ist, zeigt der Kalender
nicht — dafür die **Fristenliste**.

### Fristenliste mit Stand

```bash
accounti fristen --monate 12            # nächste 12 Monate und überfällige, mit Stand
accounti fristen --monate 6 --ab 2026-11-20 --json
```

| Option | Bedeutung |
|--------|-----------|
| `--monate N` | Fristen der nächsten N Monate samt überfälligen (Standard 12 mit `--ab` oder `--json`) |
| `--ab JJJJ-MM-TT` | Stichtag statt heute |
| `--json` | maschinenlesbar, mit Stand je Frist |

Der **Meldestand** je Frist: `offen`, `vorbereitet` (Zeitraum abgelaufen, noch keine
zählende Freigabe), `1 von 2 Freigaben`
(Vier-Augen-Prinzip), `freigegeben`, `übermittelt` (mit Berichtigung daneben: „Berichtigung:
…“, in `--json` das Feld `berichtigung`) und für ZM und OSS „Abgabe im BZSt-Portal“
(accounti gibt sie nicht selbst ab). Überfällig zählt eine Frist
erst ab dem **Meldeweg über accounti**: ab der ersten echten Übermittlung bzw. der ersten
Freigabe dieser Meldeart; davor gab der Betrieb anders ab. Die Werte der Fristen (Zeitraum,
Dauerfrist, Bundesland) gelten je Jahr wie in den Einstellungen; ein Antrag auf
Dauerfristverlängerung der Quartalszahler steht nicht in der Liste. Die ZM erscheint mit
`elster.zm_zeitraum` (`monat` oder `quartal`). Dieselbe Liste zeigt der Browser unter
`/steuern/fristen`, die dringenden auf der Übersicht.

### Freigeben mit gesehenem Inhalt

`accounti ustva --period 2026-10 --json` gibt den `werte_hash` der angezeigten Werte aus;
`accounti ustva freigeben --period 2026-10 --gesehen <werte_hash>` gibt nur frei, wenn die
Werte noch dieselben sind. Der Browser macht dasselbe: Das Formular trägt den Werte-Hash der
Karte. `accounti ustva --stichtag JJJJ-MM-TT` rechnet die Anzeige zu einem anderen Tag (nur
lesend; beim Freigeben gilt heute).

## ELSTER einrichten

**Wo:** Datei und CLI, auf dem Server. Die ERiC-Bibliothek ist im Docker-Abbild **nicht**
enthalten ([Betrieb](../betrieb.md#was-im-abbild-steckt--und-was-nicht)).

accounti übermittelt über **ERiC** (ELSTER Rich Client), die Programmbibliothek der
Finanzverwaltung. Dafür braucht es:

1. **Registrierung als Softwarehersteller** bei ELSTER (Bayerisches Landesamt für Steuern) und
   eine **eigene Hersteller-ID**. Die frühere Test-Hersteller-ID 74931 ist seit ERiC 39.4
   gesperrt, auch für Testfälle. Eintragen: `elster.hersteller_id`.
2. **ERiC-Bibliothek** für Linux aus dem Herstellerbereich herunterladen und auf dem Server
   ablegen; Pfade in `elster.eric.bibliothek` (z. B. `/opt/eric/lib/libericapi.so`),
   `eric.plugins` und `eric.log` eintragen.
3. **ELSTER-Zertifikat** (`.pfx`, aus „Mein ELSTER“ für das Unternehmen) auf dem Server ablegen,
   nur für den Dienstbenutzer lesbar: `elster.eric.zertifikat`.
4. **Tresor-Schlüssel** setzen (`ACCOUNTI_SCHLUESSEL`,
   [Kapitel 2](02-einrichtung.md#benutzer-rollen-und-zweiter-faktor)) und die **PIN** des
   Zertifikats verschlüsselt ablegen — entweder als PIN-Datei: accounti fragt sie zweimal
   verdeckt ab und schreibt sie nach `elster.eric.pin_datei` (nur für den Eigentümer lesbar,
   gebunden an den Zweck „elster-pin“):

   ```bash
   accounti elster pin
   ```

   oder ohne `pin_datei` als Geheimnis in der Datenbank der Gesellschaft (Wert über stdin
   bzw. verdeckt, [Kapitel 2](02-einrichtung.md#geheimnisse-in-der-datenbank)):

   ```bash
   accounti einstellungen geheimnis setzen elster.pin
   ```

   Ist `pin_datei` gesetzt, gilt sie; fehlt die Datei dann, ist das ein Fehler, kein Wechsel
   zum Geheimnis.

5. `elster.uebermittler: eric`, `elster.bundesland` und die Steuernummer prüfen.
6. Ersten Lauf im Testmodus machen: `accounti ustva uebermitteln --period … --test` (prüft
   über ERiC), empfohlen zusätzlich einmal `--testfall` (ELSTER nimmt den Fall an und löscht
   ihn). Erst nach einem erfolgreichen Prüf- oder Testfall-Lauf über ERiC gibt ein Aufruf
   ohne Option ab.

Fehlt etwas, nennt accounti den Grund und bleibt im Testmodus, z. B. „ERiC nicht
eingerichtet: elster.eric.zertifikat fehlt“, „ERiC nicht eingerichtet: elster.eric.pin_datei
oder Geheimnis elster.pin fehlt“ oder „ERiC: ACCOUNTI_SCHLUESSEL fehlt — ohne ihn bleibt die
PIN verschlossen“.

### Übermittlungsprotokoll

Jede Prüfung, jeder Testfall und jede Abgabe steht im Übermittlungsprotokoll: Datensatz,
Ticket, Zeitpunkt, Ergebnis, Prüfbericht. Einträge werden nur angefügt und tragen den Hash
ihres Vorgängers; der Datensatz liegt zusätzlich unverändert im Belegarchiv.

```bash
accounti elster protokoll
accounti elster protokoll 2026-09 --csv elster.csv
```

```
                                       Übermittlungsprotokoll
┏━━━━┳━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Nr ┃ Zeitpunkt           ┃ Meldung       ┃ Modus               ┃ Ticket ┃ Ergebnis               ┃
┡━━━━╇━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 1  │ 17.12.2026 15:57:30 │ UStVA 2026-09 │ pruefung (attrappe) │ —      │ Datensatz geprüft —    │
│    │                     │               │                     │        │ nichts abgegeben · Kz  │
│    │                     │               │                     │        │ 83 185,20 €            │
└────┴─────────────────────┴───────────────┴─────────────────────┴────────┴────────────────────────┘
Protokoll vollständig und unverändert — 1 Eintrag, Hash-Kette geprüft
```

Findet die Prüfung Lücken, veränderte Einträge oder veränderte Archivdateien, meldet sie das
und endet mit Fehler.

## Grenzen

- **ERiC ist nur gegen eine Attrappe der Bibliothek erprobt, nie gegen ELSTER.** Vor der ersten
  echten Abgabe Test- und Testfall-Läufe machen und das Ergebnis in „Mein ELSTER“ bzw. beim
  Steuerberater gegenprüfen.
- Ohne eigene Hersteller-ID nur Testmodus (`--test`); `--testfall` und echte Abgaben lehnt
  accounti ab.
- ERiC, Zertifikat und Hersteller-ID besorgt der Betreiber selbst; sie sind nicht Teil von
  accounti oder des Docker-Abbilds.
- Kennziffern nach dem Vordruck USt 1 A 2026, für 2027 unverändert bis auf den Wegfall der
  Kz 09; eigene Konten brauchen ggf.
  `elster.kennziffern_konten`.
- **ZM und OSS** erzeugt accounti nur als Meldung bzw. Datei; abgegeben werden sie im
  ELSTER-Portal bzw. BZSt-Online-Portal.
- Keine Umsatzsteuer-Jahreserklärung, keine Lohnsteuer-Anmeldung, keine Ertragsteuer-
  oder Gewerbesteuererklärung; die elektronische Übermittlung des Jahresabschlusses fehlt
  ([Bauplan](../bauplan.md), Baustein 12).
- Den OSS-Beginn mitten im Quartal (Überschreiten der Lieferschwelle, § 3c Abs. 4 UStG) bildet
  accounti nicht ab ([Kapitel 2](02-einrichtung.md#steuerliche-grundwerte-und-periodenwerte)).
- Im Browser keine Übermittlung und keine Freigabe der Dauerfristverlängerung (CLI);
  Einstellungen im Browser sind **geplant** (P5).
- Das Vier-Augen-Prinzip ohne Benutzer ist so stark wie die Anmeldung am Rechner — wer zwei
  Konten hat oder die Datenbank direkt ändert, umgeht es. Schaltet die Datenbank-Version den
  Schalter ein, kann ihn keine Konfiguration abschalten (auch nicht mit
  `einstellungen: {quelle: datei}`), und eine erste Freigabe unter dem Schalter trägt nie
  allein eine Abgabe. Steht er nur in der Datei (keine Version von `elster`), übergeht ihn ohne
  Registry oder ohne eingerichtete Benutzer eine eigene `--config` — wer die CLI so aufruft,
  handelt als Betreiber; mit Registry und Benutzern weist `ustva freigeben` eine abweichende
  `--config` ab. Wer sich auf
  den Schalter verlassen will, speichert ihn als Version (`accounti einstellungen setzen
  elster.vier_augen true --grund "…"`). Fehlt die zweite Person dauerhaft, hilft dann keine
  Festlegung in der Datei: eine zweite Person mit „Steuermeldungen freigeben“ einrichten (ohne
  Benutzer: ein zweites Konto am Rechner).
- Der Fristenkalender kennt nur die Umsatzsteuer-Meldungen (USt-VA, Sondervorauszahlung, ZM,
  OSS) und keine Fristverlängerung im Einzelfall; ob eine Meldung abgegeben ist, zeigt er
  nicht.
- Ob die ZM monatlich oder vierteljährlich abzugeben ist (50.000-€-Grenze), entscheidet
  accounti nicht — der Zeitraum wird beim Aufruf gewählt.

## Häufige Fehler

| Meldung | Ursache und Abhilfe |
|---------|---------------------|
| `Zeitraum … ist noch nicht abgelaufen … die Werte sind vorläufig` | erst nach Ablauf freigeben und abgeben; `--test` geht schon vorher. |
| `… noch zur Prüfung (pruefung) — erst entscheiden (accounti review), dann melden` | Buchungen entscheiden ([Kapitel 5](05-pruefen-und-freigeben.md)), dann neu berechnen. |
| `Freigabe gesperrt: … Fehler — erst beheben` | Fehler-Befunde der Tabelle oben beheben. |
| `config/accounti.yaml: 912034567890: fünfte Stelle muss 0 sein` | Steuernummer passt nicht zum Bundesland — `elster.bundesland` prüfen oder `elster.steuernummer` im 13-stelligen ELSTER-Format eintragen. |
| `Hersteller-ID 74931 ist seit ERiC 39.4 gesperrt …` | eigene Hersteller-ID in `elster.hersteller_id` eintragen. |
| `Eigene Hersteller-ID fehlt (elster.hersteller_id) — ELSTER nimmt ohne sie weder Test- noch Echtfälle an` | wie oben; bis dahin nur `--test`. |
| `Die Attrappe gibt nichts ab — echte Abgabe nur über ERiC …` | `elster.uebermittler: eric` und ERiC einrichten. |
| `Erster Lauf über …: Testmodus …` | Hinweis, kein Fehler: denselben Befehl erneut aufrufen, um abzugeben. |
| `ERiC nicht eingerichtet: elster.eric.… fehlt` / `ERiC: … nicht gefunden` | Pfade in `elster.eric` prüfen ([ELSTER einrichten](#elster-einrichten)). |
| `ERiC nicht eingerichtet: elster.eric.pin_datei oder Geheimnis elster.pin fehlt` | PIN ablegen: `accounti elster pin` (mit `pin_datei`) oder `accounti einstellungen geheimnis setzen elster.pin`. |
| `elster.voranmeldungszeitraum: gesperrt für 2026 – …` | Das Jahr hat schon eine freigegebene oder übermittelte Meldung; den Wechsel mit `--ab` für das nächste offene Jahr setzen ([Kapitel 2](02-einrichtung.md#verlauf-und-sperren)). |
| `ERiC: ACCOUNTI_SCHLUESSEL fehlt — ohne ihn bleibt die PIN verschlossen` | Tresor-Schlüssel in der Umgebung setzen. |
| `--test und --testfall schließen sich aus` | nur eine der beiden Optionen. |
| `… hat bereits freigegeben — eine zweite Person muss freigeben` | Vier-Augen-Prinzip: Die zweite Freigabe gibt eine andere Person (eigene Anmeldung bzw. eigener Einmalcode). |
| `… erst eine Freigabe — eine zweite Person muss freigeben (Vier-Augen-Prinzip, elster.vier_augen)` | Abgabe erst nach der zweiten Freigabe derselben Werte. |
| `--von ist mit elster.vier_augen nicht erlaubt — es gibt frei, wer am Rechner angemeldet ist (…)` | Ohne Benutzer zählt der Anmeldename: `--von` weglassen; die zweite Person meldet sich selbst an. |
| `Wer gibt frei? Name angeben (--von)` | Ohne Vier-Augen-Prinzip ist `--von` Pflicht (mit Benutzern dazu der Einmalcode); nur mit `elster.vier_augen` zählt ohne `--von` die eigene Anmeldung. |
| `… erst eine Freigabe unter dem Vier-Augen-Prinzip — eine zweite Person muss freigeben, oder nach dem Abschalten von elster.vier_augen neu freigeben` | Die jüngste Freigabe entstand mit Schalter, er ist inzwischen aus: eine zweite Person gibt frei, oder neu freigeben (die neue Freigabe trägt). |
| `Vier-Augen-Prinzip aus der Datenbank-Version (elster.vier_augen) — eine Konfiguration kann es nur einschalten` | Hinweis: Die Konfiguration sagt `vier_augen: false` (festgelegt oder eigene `--config`), die Datenbank-Version an — es gilt an. Ausschalten nur per Antrag. |
| `Hinweis elster: elster.vier_augen kommt nur aus der Konfiguration — …` (`einstellungen pruefen`) | Der Schalter steht nur in der Datei, keine Datenbank-Version schaltet ihn ein: mit `accounti einstellungen setzen elster.vier_augen true --grund "…"` als Version festhalten; legt die Datei `elster` fest, die Festlegung dafür vorübergehend aufheben (`elster` aus `einstellungen.festgelegt` bzw. `einstellungen.quelle: datei` heraus — der Hinweis nennt die Stelle). |
| `Vier-Augen braucht eine zweite Person mit dem Recht ‚Steuermeldungen freigeben‘ – zuerst einladen …` | Beim Einschalten gibt es weniger als zwei aktive Benutzer mit Rolle `freigeber`: erst die zweite Person einrichten ([Kapitel 2](02-einrichtung.md#benutzer-rollen-und-zweiter-faktor)). |
| `… ist nicht freigegeben (accounti ustva freigeben)` nach einer Abgabe | Die Abgabe hat die Freigaben derselben Werte verbraucht; eine berichtigte Anmeldung braucht eine neue Freigabe. |
| `Im Protokoll fehlen Voranmeldungen …` (Dauerfrist) | `--summe-vorjahr` angeben. |
| `Daten für 2027 nimmt ELSTER erst ab dem 01.01.2027 an …` | ELSTER verarbeitet ein neues Jahr erst ab dem 1. Januar; bis dahin nur `--test`, danach erneut aufrufen. |
| `Kz09 gibt es ab 2027 nicht mehr …` | Datensatz von außen verändert oder alt; accounti neu erzeugen lassen. |
| `ZM-Meldezeitraum ist der Monat oder das Quartal` | `zm --period 2026-Q3` oder `2026-07`, nicht `2026`. |
| Zahllast nicht gebucht nach Abgabe | `accounti elster zahllast`. |
