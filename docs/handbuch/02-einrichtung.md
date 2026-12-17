# 2 Einrichtung

Dieses Kapitel führt durch die Grundeinrichtung: Konfigurationsdatei, Firmendaten,
Kontenrahmen, Gewinnermittlung und Wirtschaftsjahr, mehrere Gesellschaften, Benutzer mit
Rollen und zweitem Faktor sowie Anlegen und Aktualisieren der Datenbank. Es beschreibt
auch, was Paket P4a an „Einstellungen in der Datenbank“ schon mitbringt und was davon noch
geplant ist.

Die Einrichtung läuft heute über die **Datei** `config/accounti.yaml` und die **CLI**. Ein
Einrichtungsassistent, Einstellungsseiten und eine Benutzerverwaltung im **Browser** sind
**geplant** (Baustein 10c, Pakete P5–P7).

Fachliche Entscheidungen (Kontenrahmen, Gewinnermittlung, Wirtschaftsjahr,
Voranmeldungszeitraum) vor dem ersten Buchen mit dem Steuerberater abstimmen: Ein späterer
Wechsel ist möglich, kostet aber Umbuchungen und Abstimmung.

## Überblick: Reihenfolge der Einrichtung

1. Konfigurationsdatei aus der Vorlage anlegen und Firmendaten eintragen
   ([Konfigurationsdatei](#konfigurationsdatei), [Firmendaten](#firmendaten-mandant)).
2. Kontenrahmen festlegen und bei SKR04 die Standardkonten umstellen
   ([Kontenrahmen](#kontenrahmen-skr03-und-skr04)).
3. Gewinnermittlung und Wirtschaftsjahr eintragen
   ([Gewinnermittlung](#gewinnermittlung-eür-oder-bilanz), [Wirtschaftsjahr](#wirtschaftsjahr)).
4. Steuerliche Grundwerte setzen: Voranmeldungszeitraum, Dauerfristverlängerung,
   Bundesland, OSS ([Steuerliche Grundwerte](#steuerliche-grundwerte-und-periodenwerte),
   Einzelheiten in [Kapitel 8](08-steuern.md)).
5. Bei mehreren eigenen Firmen: Registry der Gesellschaften anlegen
   ([Mehrere Gesellschaften](#mehrere-gesellschaften)).
6. Datenbank anlegen ([Datenbank](#datenbank-anlegen-und-aktualisieren)).
7. Tresor-Schlüssel erzeugen, ersten Verwalter mit zweitem Faktor anlegen, weitere Benutzer
   ([Benutzer](#benutzer-rollen-und-zweiter-faktor)).
8. Fachliche Anschlüsse einrichten: Belegkanäle ([Kapitel 3](03-belege.md)), Bankkonten
   ([Kapitel 4](04-bank-und-kontierung.md)), Rechnungsversand
   ([Kapitel 6](06-rechnungen-kontakte-opos.md)), Zahlungsverkehr
   ([Kapitel 7](07-zahlungen-und-mahnwesen.md)), ELSTER ([Kapitel 8](08-steuern.md)),
   DATEV und Marktplätze ([Kapitel 10](10-integrationen.md)).
9. Betrieb: Reverse-Proxy, geplanter Lauf, Sicherung ([Kapitel 12](12-betrieb-und-sicherheit.md)).

## Konfigurationsdatei

**Wo:** CLI/Datei. **Vorlage:** [`config/accounti.example.yaml`](../../config/accounti.example.yaml)
— jeder Schlüssel steht dort mit Kommentar und Standardwert.

```bash
cp config/accounti.example.yaml config/accounti.yaml
```

In Docker liegt `config/` auf dem Server und wird schreibgeschützt in die Container
eingehängt; bearbeitet wird die Datei auf dem Server
([Betrieb](../betrieb.md#schnellstart-mit-docker-compose)).

Welche Datei ein Befehl liest, steht in [Kapitel 1 › Konfiguration](01-einstieg.md#konfiguration).
Fehlt ein optionaler Abschnitt, gelten die Standardwerte des Programms. Jeder Abschnitt wird
beim Lesen geprüft; ein falscher Wert bricht den Befehl mit dem Schlüssel und dem Grund ab
(Beispiele unter [Häufige Fehler](#häufige-fehler)).

Die Abschnitte und wo sie im Handbuch beschrieben sind:

| Abschnitt | Inhalt | Kapitel |
|-----------|--------|---------|
| `mandant` | Firmendaten, Anschrift, USt-IdNr./Steuernummer, Bank, OSS, Rechnungsnummern | 2, 6 |
| `buchhaltung` | Kontenrahmen, Personenkontenkreise, Bank- und Standardkonten, Skonto, gelernte Regeln | 2, 4, 6 |
| `datev` | Berater- und Mandantennummer, Beginn des Wirtschaftsjahrs | 2, 10 |
| `abschluss`, `kasse`, `anlagen` | Gewinnermittlung, Ergebniskonto, Kassenkonto, AfA-Konten | 2, 9 |
| `elster` | Voranmeldungszeitraum, Dauerfrist, Bundesland, Finanzamt, ERiC | 2, 8 |
| `ustid_pruefung` | Bestätigung von USt-IdNrn. beim BZSt | 6 |
| `llm` | KI-Anbieter, Modell, Schwellen für Buchen und Prüfen | 2, 4 |
| `import`, `bank` | Standardformat, Dublettenprüfung, FinTS, Kreditkarten | 4 |
| `belegkanaele` | E-Mail-Postfächer, Webhook, Connectoren | 3 |
| `versand` | SMTP für Rechnungen und Benachrichtigungen | 6 |
| `zahlung`, `mahnwesen` | Zahlungsvorschlag, Vier-Augen-Freigabe, Mahnstufen | 7 |
| `aufgaben`, `pruefung` | Zuständigkeiten, Erinnerungen, Prüfregeln, Belegnachforderung | 5 |
| `integrationen` | Marktplätze, Zahlungsdienste, OSS-Konten | 10 |
| `server`, `auth` | Web-Oberfläche, Anmeldung, Sitzungen, Sperren | 11, 12 |
| `gesellschaften` | Registry mehrerer Gesellschaften (nur in der globalen Datei) | 2 |
| `einstellungen` | Festlegung von Abschnitten in der Datei (P4a) | 2 |
| `database` | wird **nicht** gelesen; Datenbank über `--db`, `-g` oder `ACCOUNTI_DB` | 1 |

**Geheimnisse** (Passwörter, API-Schlüssel, Webhook-Adressen) stehen nie im Klartext in der
Datei, sondern als `${VARIABLE}`; der Wert kommt aus der Umgebung:

```yaml
versand:
  smtp:
    passwort: "${ACCOUNTI_SMTP_PASSWORT}"
```

Postfach-Passwörter, Connector-Schlüssel, Bankzugänge und die ELSTER-PIN legt accounti
zusätzlich verschlüsselt ab (`kanaele zugang …`, `fints …`, `elster pin`); dafür braucht es
`ACCOUNTI_SCHLUESSEL` ([Benutzer](#benutzer-rollen-und-zweiter-faktor), Schritt 2).

## Firmendaten (`mandant`)

**Wo:** Datei. Die Firmendaten erscheinen auf Ausgangsrechnungen, in der
Verfahrensdokumentation, im DATEV-Export und in der Oberfläche.

| Schlüssel | Bedeutung | Hinweis |
|-----------|-----------|---------|
| `name` | Firmenname | Pflicht |
| `rechtsform` | `einzelunternehmen`, `ek`, `gbr`, `ohg`, `kg`, `gmbh`, `ug`, `gmbh_co_kg`, `ag`, `eg`, `partg`, `sonstige` | optional |
| `kennfarbe` | Farbe der Gesellschaft in der Oberfläche, `1` bis `6` | ohne Angabe aus dem Kürzel abgeleitet |
| `kuerzel` | Schlüssel des Rechnungsnummernkreises | ohne Angabe der Name |
| `sachkonten_laenge` | Stellen der Sachkonten im DATEV-Export, 4 bis 8 | Standard 4; Personenkonten haben eine Stelle mehr |
| `anschrift` | `strasse`, `plz`, `ort`, `land` | Pflicht |
| `ust_id`, `steuernummer` | mindestens eines davon | § 14 Abs. 4 Nr. 2 UStG |
| `email` | elektronische Adresse für E-Rechnungen (BT-34) | Pflicht |
| `kontakt` | `name`, `telefon`, `email` der Ansprechperson | Pflicht |
| `bank` | `iban`, `bic` für Rechnungen und SEPA | Pflicht |
| `oss` | Teilnahme am OSS-Verfahren, auch je Quartal | [Periodenwerte](#steuerliche-grundwerte-und-periodenwerte) |
| `rechnung.nummernformat` | z. B. `"{jahr}-{nummer:04d}"`, lückenlos je Kürzel und Jahr | ohne `{jahr}` jahresübergreifend |
| `rechnung.zahlungsziel_tage` | Zahlungsziel auf Ausgangsrechnungen | Standard laut Vorlage 14 |

## Kontenrahmen (SKR03 und SKR04)

**Wo:** Datei, Schlüssel `buchhaltung.kontenrahmen` (`SKR03` oder `SKR04`, Standard `SKR03`).

Ein **Kontenrahmen** legt fest, welche Kontonummer wofür steht. accounti kennt die beiden
DATEV-Standardkontenrahmen: SKR03 (gegliedert nach dem Ablauf im Betrieb, verbreitet bei
kleinen Unternehmen) und SKR04 (gegliedert nach dem Aufbau des Jahresabschlusses). Welcher
passt, entscheidet in der Regel die Steuerkanzlei — der Kontenrahmen muss zu dem passen,
mit dem sie die DATEV-Daten weiterverarbeitet.

```yaml
buchhaltung:
  kontenrahmen: SKR04
```

**Was automatisch dem Kontenrahmen folgt:** Umsatzsteuer und Kennziffern der Voranmeldung,
Prüfregeln, Jahresabschluss (Kontoarten, EÜR-Zuordnung, Saldovortrag), Anlagen (wenn der
Abschnitt `anlagen` fehlt), Kassenkonto, Ergebniskonto, Abgrenzungs- und
Verrechnungskonten (wenn in `abschluss` bzw. `kasse` nicht angegeben), Geldtransit der
Kreditkarte (wenn leer), OSS- und Kursdifferenzkonten der Marktplätze, DATEV-Export.

**Was bei SKR04 von Hand umzustellen ist:** Die folgenden Standardwerte sind SKR03 und
wechseln bewusst nicht mit — eine SKR04-Gesellschaft, die bisher mit diesen Werten
buchte, hätte sonst ihre Bank mitten im Jahr auf zwei Konten
([Betrieb › Mehrere Gesellschaften](../betrieb.md#mehrere-gesellschaften)).

| Schlüssel | Standard (SKR03) | SKR04 |
|-----------|------------------|-------|
| `buchhaltung.bank_konto` | `1200` | `1800` |
| `buchhaltung.standard_aufwand` | `4900` | `6300` |
| `buchhaltung.skonto_erhalten` | `{"19": "3736", "7": "3731", "0": "3730"}` | `{"19": "5736", "7": "5731", "0": "5730"}` |
| `buchhaltung.skonto_gewaehrt` | `{"19": "8736", "7": "8731", "0": "8730"}` | `{"19": "4736", "7": "4731", "0": "4730"}` |
| `integrationen.*` (Erlös-, Geldtransit-, Verrechnungskonten der Marktplätze) | SKR03 | alle Konten außer OSS und Kursdifferenz überschreiben |

> **Achtung beim Kopieren der Vorlage für SKR04:** Die Vorlage trägt in mehreren Abschnitten
> SKR03-Konten **ausdrücklich** ein, die sonst dem Kontenrahmen folgen würden:
> `abschluss.ergebnis_konto: "0880"` (SKR04 `2010`), `abschluss.verrechnungskonten`
> (SKR04 `["1460", "1370", "3630"]`), `kasse.konto: "1000"` (SKR04 `1600`),
> `bank.kreditkarte.geldtransit_konto: "1360"` (SKR04 `1460`) und den ganzen Block
> `anlagen.konten`. Diese Zeilen bei SKR04 anpassen oder löschen — dann gilt der Standard
> des Kontenrahmens.

**Personenkonten:** Debitoren und Kreditoren bekommen eigene Kontonummern aus den Kreisen
`buchhaltung.debitoren_von`/`_bis` (Standard 10000–69999) und `kreditoren_von`/`_bis`
(70000–99999). Die Kreise gelten für SKR03 und SKR04 gleich und müssen zur
`mandant.sachkonten_laenge` passen (Personenkonten eine Stelle länger als Sachkonten).

**Kontendateien:** Für SKR03 liefert accounti eine Kontendatei mit Bezeichnungen,
Steuerautomatik und BWA-Zuordnung mit (`accounti/pruefung/skr03.yaml`, gegen den
DATEV-Kontenrahmen 2026 abgeglichen); für SKR04 arbeiten die Prüfregeln mit
Kontenbereichen. Eine eigene Datei lässt sich mit `pruefung.kontenrahmen_datei` einbinden;
Kontoarten und EÜR-Zuordnung für den Abschluss mit `abschluss.kontenzuordnung`
([README › Kontenrahmen & Steuer](../../README.md#kontenrahmen--steuer)).

**Kontrolle:**

```bash
accounti gesellschaft zeigen KUERZEL      # mit Registry: Kontenrahmen und Wirtschaftsjahr
accounti verfahrensdoku --ausgabe verfahrensdoku.md   # nennt die verwendeten Konten
```

## Gewinnermittlung (EÜR oder Bilanz)

**Wo:** Datei, Schlüssel `abschluss.gewinnermittlung` (`euer` oder `bilanz`, Standard
`euer`).

- **Einnahmenüberschussrechnung (EÜR, § 4 Abs. 3 EStG):** Gewinn = Betriebseinnahmen minus
  Betriebsausgaben, grundsätzlich nach Zahlungsfluss. Erlaubt für Freiberufler und für
  Gewerbetreibende, die weder nach Handelsrecht (§§ 238, 241a HGB) noch nach Steuerrecht
  (§ 141 AO) Bücher führen müssen. accounti erstellt die Anlage EÜR
  (`accounti abschluss euer`, [Kapitel 9](09-abschluss-und-gobd.md)).
- **Bilanzierung (Betriebsvermögensvergleich, § 4 Abs. 1, § 5 EStG):** Pflicht für
  Kapitalgesellschaften (GmbH, UG, AG) und für Kaufleute ohne Befreiung nach § 241a HGB.
  Nur bei `bilanz` schlägt accounti Rechnungsabgrenzungsposten (ARAP/PRAP) vor.

Welche Art gilt, klärt der Steuerberater. Die Einstellung wirkt außerdem auf
`opos verbuchen --buchungsdatum`: Eine Eingangsrechnung zu einem festgeschriebenen Monat
bucht accounti bei Bilanzierung — und solange `abschluss.gewinnermittlung` gar nicht
angegeben ist — nicht über den Geschäftsjahreswechsel in einen offenen Monat. Deshalb den
Wert ausdrücklich eintragen, auch wenn `euer` gilt.

**Wechsel der Gewinnermittlung:** als Periodenwert je Wirtschaftsjahr, z. B.

```yaml
abschluss:
  gewinnermittlung: { 2026: euer, 2027: bilanz }
```

Über den Wechsel trägt `abschluss vortrag` nicht vor, sondern lehnt ab; `abschluss pruefen`
warnt vorab (Prüfung `wechsel_gewinnermittlung`). Übergangsbilanz und Übergangsgewinn
(R 4.6 EStR) entstehen mit dem Steuerberater, die Eröffnungssalden kommen über
`abschluss eroeffnung` ([Kapitel 9](09-abschluss-und-gobd.md)).

## Wirtschaftsjahr

**Wo:** Datei, Schlüssel `datev.wirtschaftsjahr_beginn` im Format `"MM-TT"` (nur Monat und
Tag; ein Datum mit Jahr wird weiter gelesen). Ohne Angabe gilt das Kalenderjahr.

```yaml
datev:
  wirtschaftsjahr_beginn: "07-01"    # Wirtschaftsjahr 01.07.–30.06.
```

Ein vom Kalenderjahr abweichendes Wirtschaftsjahr (§ 4a EStG) ist nur für bestimmte
Unternehmen zulässig (z. B. im Handelsregister eingetragene Gewerbetreibende) und lässt sich
nur im Einvernehmen mit dem Finanzamt umstellen — mit dem Steuerberater klären.

Was das Wirtschaftsjahr in accounti bewirkt:

| Bereich | Wirkung |
|---------|---------|
| Jahresabschluss | `abschluss … --jahr 2026` meint das Wirtschaftsjahr, das **2026 endet**: bei Beginn 1. Juli also 01.07.2025–30.06.2026 (ebenso `susa`, `pruefen`, `buchen`, `abgrenzungen`, `euer`, `eroeffnung`). |
| Saldovortrag | `abschluss vortrag` lehnt ein abweichendes Wirtschaftsjahr noch ab; die Eröffnungssalden jedes Folgejahres je Bestandskonto mit `abschluss eroeffnung --jahr <Folgejahr>` erfassen. |
| AfA-Lauf | rechnet je Abschnitt (`anlagen afa --jahr 2025` = Juli–Dezember 2025, `--bis-monat 6` = Januar–Juni). |
| Anlage EÜR | Vordruck des Jahres, in dem das Wirtschaftsjahr **beginnt**. |
| DATEV-Export | ein Buchungsstapel gehört zu genau einem Wirtschaftsjahr. |

Kontrolle mit Registry: `accounti gesellschaft zeigen KUERZEL` zeigt „Wirtschaftsjahr ab“.

## Steuerliche Grundwerte und Periodenwerte

**Wo:** Datei. Die Einzelheiten zu Voranmeldung, Dauerfrist und OSS stehen in
[Kapitel 8](08-steuern.md); hier nur, was bei der Einrichtung festzulegen ist.

| Schlüssel | Werte | Rechtsgrundlage |
|-----------|-------|-----------------|
| `elster.voranmeldungszeitraum` | `monat` oder `quartal` | § 18 Abs. 2 UStG |
| `elster.dauerfristverlaengerung` | `true`/`false` | §§ 46–48 UStDV |
| `elster.bundesland` | z. B. `BY` — Feiertage für Fristen und Format der Steuernummer | § 108 Abs. 3 AO |
| `elster.finanzamt.name` | Kreditor für die Zahllast | — |
| `mandant.oss` | Teilnahme am OSS-Verfahren | § 18j UStG |
| `abschluss.gewinnermittlung` | `euer` oder `bilanz` | § 4 EStG |

Vier dieser Werte ändern sich typischerweise **ab einem Zeitraum** und gelten seit Paket
P4a auch als „ab Zeitraum → Wert“. Ein Einzelwert gilt wie bisher immer.

| Schlüssel | Schlüssel des Zeitraums | Beispiel |
|-----------|------------------------|----------|
| `elster.voranmeldungszeitraum` | Jahr | `{ 2026: monat, 2027: quartal }` |
| `elster.dauerfristverlaengerung` | Jahr | `{ 2026: false, 2027: true }` |
| `mandant.oss` | Quartal `JJJJ-Qn` | `{ 2026-Q1: false, 2027-Q1: true }` |
| `abschluss.gewinnermittlung` | Wirtschaftsjahr (Kalenderjahr seines Endes) | `{ 2026: euer, 2027: bilanz }` |

Es gilt der Wert mit dem größten Schlüssel, der nicht nach dem gefragten Zeitraum liegt;
vor dem frühesten Schlüssel gilt der früheste. So bleibt die Voranmeldung für Dezember 2026
monatlich, auch wenn sie im Januar 2027 nach dem Wechsel auf Quartal entsteht. Jahre von
1900 bis 2999 sind erlaubt, auch als Text; ein doppelter Schlüssel ist ein Fehler.

Beispiel aus einem Probelauf mit `voranmeldungszeitraum: { 2026: monat, 2027: quartal }`:

```bash
accounti fristen --jahr 2027
```

```
                 Fristenkalender 2027 (Bayern)
┏━━━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Fällig am  ┃ Meldung ┃ Zeitraum ┃ Hinweis                    ┃
┡━━━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 12.04.2027 │ UStVA   │ 2027-Q1  │ statt 10.04.2027 (Samstag) │
│ 12.07.2027 │ UStVA   │ 2027-Q2  │ statt 10.07.2027 (Samstag) │
│ 11.10.2027 │ UStVA   │ 2027-Q3  │ statt 10.10.2027 (Sonntag) │
│ 10.01.2028 │ UStVA   │ 2027-Q4  │                            │
└────────────┴─────────┴──────────┴────────────────────────────┘
```

`accounti fristen --jahr 2026` zeigt mit derselben Datei weiter zwölf Monatsfristen, zuletzt
„11.01.2027 · UStVA · 2026-12“.

`mandant.oss` gilt ab Quartalsbeginn und wird am Tag der Leistung gefragt. Den OSS-Beginn
mitten im Quartal durch Überschreiten der Lieferschwelle (§ 3c Abs. 4 UStG) bildet accounti
nicht ab ([Kapitel 8](08-steuern.md)).

## KI-Kontierung (`llm`)

**Wo:** Datei. accounti kontiert zuerst über Regeln; ein Sprachmodell (LLM) fragt es nur,
wenn der Abschnitt eingerichtet ist und der Befehl es nutzt (`classify` standardmäßig,
`bank lauf` nur mit `--llm`). Einzelheiten in [Kapitel 4](04-bank-und-kontierung.md).

| Schlüssel | Bedeutung |
|-----------|-----------|
| `provider` | `anthropic`, `openai` oder `ollama` (lokales Modell) |
| `model` | Modellname des Anbieters |
| `api_key` | als `${VARIABLE}` |
| `auto_buchen_schwelle` | ab dieser Sicherheit (0,0–1,0) bucht accounti ohne Prüfung |
| `pruefung_schwelle` | wird geprüft (höchstens `auto_buchen_schwelle`, sonst halten `classify`, `bank lauf` und `opos verbuchen` an), **wirkt aber noch nicht** auf die Kontierung |

Ohne KI: `accounti classify --no-llm`. Mit KI gehen Umsatzdaten an den eingerichteten
Anbieter; wer das vermeiden will, nutzt ein lokales Modell über `ollama` oder arbeitet ohne
KI nur mit Regeln.

Bei SKR04 beachten: Die Vorgabe an das Modell und die mitgelieferte Regeldatei
`config/regeln.yaml` sind auf SKR03 ausgerichtet — Regeldatei anpassen und KI-Vorschläge
besonders genau prüfen ([Kapitel 4 › Regeln](04-bank-und-kontierung.md#regeln)).

## Mehrere Gesellschaften

**Wo:** Datei (Registry in der globalen Konfiguration) und CLI. Wechsel im Browser über
die Seite Gesellschaft (`/gesellschaft`). Ausführlich, mit allen Regeln der Trennung:
[Betrieb › Mehrere Gesellschaften](../betrieb.md#mehrere-gesellschaften).

Jede eigene Firma bekommt eine eigene Datenbank, ein eigenes Belegarchiv, eine eigene
Konfiguration (Kontenrahmen, Wirtschaftsjahr, Firmendaten, Bankkonten, Nummernkreise) und
eine eigene Regeldatei. Benutzer, Rollen, Sitzungen und API-Token liegen zentral in der
**Systemdatenbank**; Rollen gelten je Gesellschaft.

1. Registry in die globale Konfiguration (`config/accounti.yaml` bzw. `ACCOUNTI_KONFIG`)
   eintragen:

   ```yaml
   gesellschaften:
     systemdatenbank: "${ACCOUNTI_SYSTEM_DB}"   # Pflicht ab zwei Gesellschaften
     standard: muster                            # gilt ohne -g
     eintraege:
       muster:
         name: Muster GmbH
         datenbank: "${ACCOUNTI_DB_MUSTER}"
         archiv: archiv/muster
         konfiguration: config/muster.yaml
       tochter:
         name: Tochter UG
         datenbank: "${ACCOUNTI_DB_TOCHTER}"
         archiv: archiv/tochter
         konfiguration: config/tochter.yaml
         regeln: config/tochter-regeln.yaml      # sonst regeln.yaml neben der Konfiguration
   ```

2. Je Gesellschaft eine Konfigurationsdatei anlegen (Kopie der Vorlage, eigene Firmendaten,
   eigener Kontenrahmen und eigenes Wirtschaftsjahr).
3. Bei PostgreSQL je Gesellschaft eine Datenbank anlegen, in Docker z. B.
   `docker compose exec db createdb -U accounti tochter`, und die URLs in `.env` eintragen.
4. Prüfen und Datenbanken anlegen:

   ```bash
   accounti gesellschaft liste
   accounti gesellschaft zeigen tochter
   accounti -g muster db init
   accounti -g tochter db init
   ```

   Ausgabe von `gesellschaft zeigen` aus einem Probelauf (Pfade gekürzt):

   ```
   Kürzel               tochter
   Name                 Tochter UG
   Datenbank            sqlite:///…/tochter.db
   Belegarchiv          …/archiv/tochter
   Konfiguration        …/config/tochter.yaml
   Regeln               …/config/tochter-regeln.yaml
   Kontenrahmen         SKR04
   Wirtschaftsjahr ab   01.07.
   Systemdatenbank      sqlite:///…/system.db
   ```

5. Den ersten Verwalter gleich danach anlegen ([Benutzer](#benutzer-rollen-und-zweiter-faktor)).
   Erst damit ist jede Gesellschafts-Datenbank fest an diese Systemdatenbank gebunden.
6. Rollen je Gesellschaft vergeben: `accounti -g tochter benutzer rolle eva --rolle buchhalter`.

Regeln der Registry (sie prüft sie nach dem Einsetzen der `${VARIABLEN}`): Keine zwei
Gesellschaften teilen Datenbank, Archiv, Konfiguration oder Regeldatei. Ohne
`konfiguration:` gilt die globale Datei — das darf höchstens eine Gesellschaft. Liegen zwei
Konfigurationen im selben Ordner, braucht mindestens eine ein eigenes `regeln:`.

**Neue Gesellschaft besetzen:** Hatte eine Gesellschaft noch nie einen Verwalter mit
zweitem Faktor, richtet sie ein Verwalter **irgendeiner** Gesellschaft mit seinem
Einmalcode ein (`accounti -g tochter benutzer rolle chef --rolle verwalter` oder ein eigener
Verwalter mit `benutzer anlegen` und `benutzer 2fa`). Sobald sie einen eigenen Verwalter mit
zweitem Faktor hat, verwalten nur noch ihre Verwalter sie.

## Benutzer, Rollen und zweiter Faktor

**Wo:** CLI (`accounti benutzer …`). Die Anmeldung damit erfolgt im Browser. Benutzer
einladen, Rollen vergeben und den zweiten Faktor per QR-Code einrichten im Browser ist
**geplant** (P6). Ausführlich: [Betrieb › Benutzer, Rollen, Anmeldung](../betrieb.md#benutzer-rollen-anmeldung).

**Ohne Benutzer prüft accounti nichts:** Jede Person, die die CLI aufrufen kann, darf alles,
und im Journal steht ein Freitext statt eines geprüften Namens. Sobald der erste Benutzer
existiert, gelten Rollen und Einmalcodes.

### Rollen

Rollen gelten je Gesellschaft, sind nicht hierarchisch, und eine Person kann mehrere haben.

| Rolle | darf |
|-------|------|
| `betrachter` | lesen |
| `buchhalter` | lesen, buchen, prüfen, korrigieren, Belege einliefern, Läufe starten, Buchungen freigeben, Regeln lernen |
| `freigeber` | lesen, Buchungen, **Zahlungsläufe** und **Steuermeldungen** freigeben, Festschreibung aufheben |
| `verwalter` | lesen, Benutzer, API-Token und Einstellungen verwalten, gelernte Regeln deaktivieren (anlegen nicht — dazu fehlt ihm „buchen“) |

Funktionstrennung: Sind Benutzer eingerichtet, gibt die Person, die einen Zahlungslauf
angelegt hat, ihn nicht selbst frei (in der CLI nie, im Browser nur mit
`zahlung.ersteller_darf_freigeben: true`); ohne Benutzer prüft accounti das nicht. Wer
bucht, hebt keine Festschreibung auf (GoBD Rz. 100–102). Welche Befehle welches Recht
brauchen, steht in [Kapitel 5](05-pruefen-und-freigeben.md) und in
[Betrieb › Benutzer, Rollen, Anmeldung](../betrieb.md#benutzer-rollen-anmeldung). Für
Ein-Personen-Betriebe: Rollen `verwalter`, `freigeber` und `buchhalter` an dieselbe Person;
im Browser erlaubt `zahlung.ersteller_darf_freigeben: true` die eigene Freigabe eines
Zahlungslaufs ([Kapitel 7](07-zahlungen-und-mahnwesen.md)).

### Ersten Verwalter einrichten

1. Tresor-Schlüssel erzeugen — er verschlüsselt den zweiten Faktor, Bankzugänge und
   Postfach-Passwörter:

   ```bash
   accounti bank schluessel
   ```

   ```
   Diesen Schlüssel sicher aufbewahren (Passwortmanager) und in der Umgebung setzen
   — ohne ihn sind gespeicherte Bankzugänge nicht mehr lesbar:
   export ACCOUNTI_SCHLUESSEL=…
   ```

2. Die ausgegebene `export`-Zeile in die Umgebung des Servers übernehmen (in Docker in die
   Datei `.env`), den Schlüssel zusätzlich im Passwortmanager ablegen. Ein verlorener
   Schlüssel macht alle gespeicherten Zugänge und zweiten Faktoren unbrauchbar.
3. Ersten Benutzer anlegen. Er **muss** die Rolle `verwalter` haben; das Passwort wird
   verdeckt zweimal abgefragt:

   ```bash
   accounti benutzer anlegen chef --rolle verwalter --rolle freigeber --anzeigename "Chefin Muster"
   ```

   ```
   Benutzer chef angelegt (verwalter, freigeber in muster). Zweiter Faktor: accounti benutzer 2fa chef
   ```

4. Zweiten Faktor einrichten. accounti zeigt eine `otpauth://`-Adresse und den Schlüssel in
   Vierergruppen; den Schlüssel in einer Authenticator-App (TOTP nach RFC 6238) hinzufügen
   und den angezeigten sechsstelligen Code eingeben:

   ```bash
   accounti benutzer 2fa chef
   ```

   ```
   In der Authenticator-App einen Schlüssel hinzufügen (QR-Code aus dieser Adresse oder den Schlüssel abtippen):
   otpauth://totp/accounti:chef?secret=…&issuer=accounti&algorithm=SHA1&digits=6&period=30
   XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX
   Code aus der App: ……
   Zweiter Faktor für chef eingerichtet. Wiederherstellungscodes — jeder gilt genau einmal, jetzt sicher ablegen:
     XXXXX-XXXXX
     …
   ```

5. Die zehn **Wiederherstellungscodes** erscheinen genau einmal: ausdrucken oder im
   Passwortmanager ablegen. Jeder ersetzt einmal den Code aus der App (Handy verloren).

Ab jetzt verlangen alle Befehle `benutzer …` und `token …` einen Verwalter mit Einmalcode.
Wer handelt, sagt `ACCOUNTI_BENUTZER` (sonst gilt der Anmeldename auf dem Server, in Docker
`accounti`); den Code fragt accounti ab, in Skripten kommt er aus `ACCOUNTI_EINMALCODE`.

### Weitere Benutzer

```bash
export ACCOUNTI_BENUTZER=chef
accounti benutzer anlegen eva --rolle buchhalter --anzeigename "Eva Beispiel"
accounti benutzer 2fa eva            # am besten mit Eva gemeinsam: Code aus ihrer App
accounti -g tochter benutzer rolle eva --rolle betrachter   # Rolle in einer weiteren Gesellschaft
accounti benutzer liste
```

Ausgabe von `benutzer liste` aus einem Probelauf (vor der Einrichtung von Evas zweitem
Faktor):

```
                                    Benutzer
┏━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━┳━━━━━━━━┳━━━━━━━━━━━━━━━━━━┓
┃ Name               ┃ Rollen              ┃ 2FA   ┃ Status ┃ Letzte Anmeldung ┃
┡━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━╇━━━━━━━━╇━━━━━━━━━━━━━━━━━━┩
│ chef (Chefin       │ muster: freigeber,  │ ✓     │ aktiv  │ —                │
│ Muster)            │ muster: verwalter   │       │        │                  │
│ eva (Eva Beispiel) │ muster: buchhalter  │ fehlt │ aktiv  │ —                │
└────────────────────┴─────────────────────┴───────┴────────┴──────────────────┘
```

Eine Rollenänderung beendet die Sitzungen der Person („eva meldet sich neu an“).

### Benutzerbefehle

| Befehl | Wirkung |
|--------|---------|
| `benutzer anlegen NAME --rolle R [--rolle R …] [--anzeigename TEXT]` | Benutzer mit Rollen in der aktiven Gesellschaft anlegen |
| `benutzer 2fa NAME` | zweiten Faktor einrichten bzw. neu einrichten, zehn Wiederherstellungscodes |
| `benutzer codes NAME` | neue Wiederherstellungscodes, die alten werden ungültig |
| `benutzer liste` | Benutzer mit Rollen je Gesellschaft, 2FA und Status |
| `benutzer rolle NAME --rolle R [--entfernen]` | Rolle in der aktiven Gesellschaft geben oder nehmen |
| `benutzer passwort NAME` | neues Passwort, alle Sitzungen enden |
| `benutzer sperren NAME` | sofort und dauerhaft sperren, Sitzungen enden |
| `benutzer entsperren NAME` | Sperre aufheben, auch nach Fehlversuchen |
| `benutzer protokoll [--benutzer NAME] [--anzahl N]` | Anmeldungen, Fehlversuche, Sperren, Rollen- und Tokenänderungen |

Alle kennen `--db` und `--config`; mit Registry wirken `anlegen` und `rolle` in der
Gesellschaft aus `-g`. Passwort, zweiten Faktor und Wiederherstellungscodes des eigenen
Kontos ändert jede Person selbst; fremde Konten verwaltet nur, wer in **jeder**
Gesellschaft Verwalter ist, in der das Konto Rollen hat.

### Anmeldung und Sperren (Abschnitt `auth`)

**Wo:** Datei, gilt für den Browser; die CLI nutzt immer die Standardwerte.

| Schlüssel | Standard | Bedeutung |
|-----------|----------|-----------|
| `passwort_mindestlaenge` | `12` | Mindestlänge; keine Zusammensetzungsregeln, der Benutzername darf nicht enthalten sein |
| `sperre_nach_fehlversuchen` | `5` | Fehlversuche bis zur Sperre |
| `sperre_minuten` | `15` | Dauer der Sperre (höchstens 1440) |
| `fehlversuche_obergrenze` | `100` | danach gesperrt bis `benutzer entsperren` |
| `sitzung_leerlauf_minuten` | `30` | Abmeldung nach Leerlauf |
| `sitzung_hoechstdauer_stunden` | `8` | längste Sitzung |
| `totp_toleranz_schritte` | `1` | Toleranz der App-Uhr in 30-Sekunden-Schritten |
| `einmalcode_bestaetigung` | `true` | Browser: Zahlungslauf, USt-VA und Storno freigegebener Buchungen mit frischem Einmalcode (CLI: immer) |
| `aussteller` | `accounti` | Name in der Authenticator-App |

Browser und Server-Shell zählen Fehlversuche getrennt: Eine Sperre aus dem Netz sperrt nie
den Einmalcode in der CLI. Wer im Browser gesperrt ist, entsperrt sich auf der Shell selbst:
`ACCOUNTI_BENUTZER=chef accounti benutzer entsperren chef` (Einmalcode wird abgefragt).

Den **letzten Verwalter** mit zweitem Faktor einer Gesellschaft sperrt oder entrechtet
accounti nicht. Probelauf:

```bash
accounti benutzer sperren chef
```

```
chef ist der letzte aktive Verwalter mit zweitem Faktor in muster — erst einen weiteren einrichten (accounti -g muster benutzer rolle NAME --rolle verwalter, dann benutzer 2fa NAME); nichts geändert
```

Deshalb früh einen zweiten Verwalter einrichten. Was zu tun ist, wenn trotzdem kein
Verwalter mehr zugreifen kann, steht in
[Betrieb › Benutzer, Rollen, Anmeldung](../betrieb.md#benutzer-rollen-anmeldung)
(„Letzter Verwalter“).

**Persönliche Einstellungen** (Sprache, hell/dunkel, Fachansicht, Beträge verbergen,
Tastenkürzel) stellt jede Person im Browser unter „Mein Konto“ (`/konto`) ein
([Kapitel 11](11-weboberflaeche.md)).

## Einstellungen in der Datenbank

**Stand auf `main` (Paket P4a):** accounti kann Abschnitte der Konfiguration aus der
Datenbank der Gesellschaft **lesen**. Das **Schreiben** — über die CLI `accounti
einstellungen` und über Einstellungsseiten im Browser — ist **geplant** (P4b, P4c, P5).
Solange keine Datenbank-Version eines Abschnitts existiert, gilt allein die Datei; für
bestehende Installationen ändert sich nichts.

### Wie der wirksame Wert entsteht

Je Abschnitt (nicht je Feld) gilt die erste zutreffende Quelle:

1. **Umgebung** — `${VAR}`-Platzhalter der Datei.
2. **Festlegung in der Datei** — `einstellungen.quelle: datei` (alle Abschnitte) oder
   `einstellungen.festgelegt: [...]` (nur die genannten).
3. **Neueste Version in der Datenbank** der Gesellschaft, mit der der Befehl arbeitet.
4. **Datei** als Startwert.
5. **Standardwert** des Programms.

**Betriebswerte** kommen immer aus Datei oder Umgebung, nie aus der Datenbank: die
Abschnitte `database`, `server`, `auth`, `gesellschaften`, `einstellungen`, alle Pfade
(z. B. `pruefung.archiv`, `anlagen.rechtsstand`, `abschluss.kontenzuordnung`),
`elster.eric`, Adresse und Port des Webhooks, die eVatR-Adresse und die FinTS-Produkt-ID.

Innerhalb eines Befehls bzw. einer Anfrage im Browser gilt ein Stand. Ist die Datenbank des
Befehls nicht lesbar, bricht er ab, statt still nur die Datei zu nehmen.

### Abschnitte in der Datei festlegen

Wer die Konfiguration als Datei führt („Konfiguration als Code“) und verhindern will, dass
später Änderungen aus dem Browser wirken, legt Abschnitte schon jetzt fest:

```yaml
einstellungen:
  quelle: datei                 # alle Abschnitte nur aus dieser Datei
  # festgelegt: [elster, zahlung]   # oder nur diese Abschnitte
```

`festgelegt` nimmt nur Abschnitte an, die in der Datenbank leben können. Ein Tippfehler
bricht jeden Befehl ab und nennt die möglichen Namen (Probelauf):

```
config/muster-fest.yaml: einstellungen.festgelegt: unbekannter Abschnitt elstr
(möglich: abschluss, anlagen, aufgaben, bank, belegkanaele, buchhaltung, bwa,
datev, elster, import, integrationen, kasse, llm, mahnwesen, mandant, pruefung,
ustid_pruefung, versand, zahlung)
```

### Geplant

- **CLI `accounti einstellungen`** (P4b/P4c, auf `main` noch nicht vorhanden): `zeigen
  [ABSCHNITT] [--herkunft]`, `setzen ZIEL [WERT] [--ab ZEITRAUM] --grund …`, `verlauf`,
  `pruefen`, `uebernehmen --aus-datei`, `export`, `geheimnis setzen|entfernen|liste`,
  `antraege` mit `bestaetigen`/`ablehnen` — laut
  [Plan P4](../plans/2026-10-26-oberflaeche-p4-einstellungen-kern.md); Namen und Optionen
  können sich bis zum Merge noch ändern.
- **Bestätigungsstufen:** einfache Änderungen ohne Code, steuer- und sicherheitsrelevante
  mit Einmalcode, das Lockern einer Kontrolle bei aktivem Vier-Augen-Prinzip als Antrag,
  den eine zweite Person bestätigt ([Spec 10c, E6](../specs/2026-10-26-oberflaeche-einrichtung.md)).
- **Vier-Augen für Steuermeldungen** (`elster.vier_augen`).
- **Geheimnisse in der Datenbank** (verschlüsselt mit `ACCOUNTI_SCHLUESSEL`); `${VAR}` in
  der Datei behält Vorrang.
- **Einstellungsseiten im Browser** (P5), **Benutzerverwaltung im Browser** (P6),
  **Einrichtungsassistent** mit Einrichtungscode beim ersten Start (P7).

## Datenbank anlegen und aktualisieren

**Wo:** CLI.

| Befehl | Optionen | Wirkung |
|--------|----------|---------|
| `accounti db init` | `--db` | legt Tabellen an und vermerkt den Stand der Migrationen |
| `accounti db upgrade` | `--db`, `--alembic-ini`, `--aus-schema` | migriert bis zum Stand des Codes, auch Datenbanken ohne Versionsvermerk |

Neue Installation:

```bash
accounti db init                      # bzw. accounti -g KUERZEL db init je Gesellschaft
```

Nach jedem Update von accounti, **vorher sichern** und alle Läufe anhalten:

```bash
accounti sicherung erstellen --ziel /sicherungen/
accounti db upgrade
# mit Registry: je Gesellschaft und die Systemdatenbank
accounti -g muster db upgrade
accounti -g tochter db upgrade
accounti -g muster db upgrade --db "$ACCOUNTI_SYSTEM_DB"
```

`db upgrade` legt keine neue SQLite-Datei an (Schutz vor Tippfehlern im Pfad); scheitert
eine Migration, nennt es Grund und erreichten Stand (Exit 1). `--aus-schema` ist für
Sonderfälle (Datenbank von einem Entwicklungszweig) und nur nach einer Sicherung gedacht.
Alles Weitere — Docker, Versionsvermerk, Sonderfälle — in
[Betrieb › Upgrades](../betrieb.md#upgrades).

## Grenzen

- Einrichtung nur über Datei und CLI. Assistent, Einstellungsseiten und
  Benutzerverwaltung im Browser sind **geplant** (P5–P7); `accounti einstellungen` ist
  **geplant** (P4b/P4c).
- Der zweite Faktor wird in der CLI über die `otpauth://`-Adresse bzw. den abgetippten
  Schlüssel eingerichtet; einen QR-Code zeigt accounti erst mit P6 (**geplant**).
- Beim Kontenrahmen SKR04 stellt accounti die SKR03-Standardkonten nicht selbst um; ein
  Wechsel des Kontenrahmens mitten im Bestand ist nicht vorgesehen.
- Für SKR04 gibt es keine mitgelieferte Kontendatei mit Bezeichnungen; die Prüfregeln
  arbeiten mit Kontenbereichen.
- Abweichendes Wirtschaftsjahr und Wechsel der Gewinnermittlung: kein automatischer
  Saldovortrag (`abschluss vortrag` lehnt ab); Eröffnungssalden von Hand.
- Bei `bilanz` gibt es Abgrenzungen und Summen- und Saldenliste, aber noch keine Bilanz und
  GuV als Bericht ([Kapitel 9](09-abschluss-und-gobd.md)).
- OSS-Beginn mitten im Quartal (Lieferschwelle) lässt sich mit `mandant.oss` nicht abbilden.
- Ohne eingerichtete Benutzer keine Rechteprüfung; die Rechteprüfung in der CLI bindet
  Freigaben an Personen, ersetzt aber keine Zugriffskontrolle auf den Server.

## Häufige Fehler

| Meldung oder Beobachtung | Ursache | Abhilfe |
|--------------------------|---------|---------|
| `Der erste Benutzer braucht die Rolle verwalter — sonst kann niemand Benutzer verwalten` | erster Benutzer ohne `--rolle verwalter` | mit `--rolle verwalter` (und ggf. weiteren Rollen) anlegen |
| `Das Passwort braucht mindestens 12 Zeichen` | Passwort zu kurz | längeres Passwort, gern eine Passphrase |
| `Das Passwort darf den Benutzernamen nicht enthalten` | z. B. „Eva-…“ für den Benutzer `eva` | anderes Passwort |
| `root ist kein aktiver Benutzer von accounti (accounti benutzer liste)` | Nach dem ersten Verwalter gilt als handelnde Person der Anmeldename des Servers. | `ACCOUNTI_BENUTZER=chef` setzen (bzw. `docker compose exec -e ACCOUNTI_BENUTZER=chef app …`). |
| `Umgebungsvariable ACCOUNTI_SCHLUESSEL fehlt — …` | Tresor-Schlüssel nicht in der Umgebung (z. B. bei `benutzer 2fa`) | `export ACCOUNTI_SCHLUESSEL=…` bzw. in `.env`; einen neuen nur erzeugen, wenn noch nichts verschlüsselt ist |
| `chef ist der letzte aktive Verwalter mit zweitem Faktor in muster — …` | letzter Verwalter soll gesperrt oder entrechtet werden | erst einen weiteren Verwalter mit zweitem Faktor einrichten |
| `Abschnitt 'gesellschaften': muster und tochter nutzen dieselbe Regeldatei — regeln: je Gesellschaft angeben …` | zwei Konfigurationen im selben Ordner ohne eigenes `regeln:` | je Gesellschaft `regeln:` mit eigener Datei |
| `systemdatenbank fehlt — …` | Registry mit mehreren Gesellschaften ohne `systemdatenbank` | `systemdatenbank:` eintragen (z. B. `"${ACCOUNTI_SYSTEM_DB}"`) |
| `einstellungen.festgelegt: unbekannter Abschnitt …` | Tippfehler oder Betriebsabschnitt in `festgelegt` | Namen aus der Meldung nehmen |
| `elster.voranmeldungszeitraum: Schlüssel '2026': doppelt (2026 steht schon da)` | Periodenwert mit `2026` und `"2026"` | jeden Zeitraum nur einmal angeben |
| `… buchhaltung.kontenrahmen (SKR04) und mandant.kontenrahmen (SKR03) widersprechen sich …` | alter Schlüssel `mandant.kontenrahmen` neben dem neuen | nur `buchhaltung.kontenrahmen` angeben |
| SKR04-Gesellschaft bucht Bank auf 1200, Kasse auf 1000 oder Ergebnis auf 0880 | SKR03-Werte aus der Vorlage übernommen | Werte laut [Kontenrahmen](#kontenrahmen-skr03-und-skr04) umstellen — vor dem ersten Buchen |
| `USt-IdNr. oder Steuernummer fehlt (§ 14 Abs. 4 Nr. 2 UStG)` | `mandant` ohne beides | mindestens eines eintragen |
