# 2 Einrichtung

Dieses Kapitel führt durch die Grundeinrichtung: Konfigurationsdatei, Firmendaten,
Kontenrahmen, Gewinnermittlung und Wirtschaftsjahr, mehrere Gesellschaften, Benutzer mit
Rollen und zweitem Faktor sowie Anlegen und Aktualisieren der Datenbank. Es beschreibt
auch, wie Einstellungen seit Paket P4b in der Datenbank gepflegt werden (`accounti
einstellungen`) und was davon noch geplant ist.

Die Einrichtung läuft heute über die **Datei** `config/accounti.yaml` und die **CLI**: Die
Datei ist der Startwert, geändert wird danach mit `accounti einstellungen` — ab der ersten
Änderung gilt für einen Abschnitt der Stand aus der Datenbank
([Einstellungen in der Datenbank](#einstellungen-in-der-datenbank)). Ein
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
| `elster` | Voranmeldungszeitraum, Dauerfrist, Bundesland, Finanzamt, ERiC, Vier-Augen-Freigabe | 2, 8 |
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
| `einstellungen` | Festlegung von Abschnitten in der Datei ([Festlegen](#abschnitte-in-der-datei-festlegen)) | 2 |
| `database` | wird **nicht** gelesen; Datenbank über `--db`, `-g` oder `ACCOUNTI_DB` | 1 |

Die Abschnitte von `mandant` bis `integrationen` lassen sich auch mit `accounti einstellungen`
in der Datenbank pflegen; `server`, `auth`, `gesellschaften`, `einstellungen` und `database`
stehen immer nur in der Datei.

**Geheimnisse** (Passwörter, API-Schlüssel, Webhook-Adressen) stehen nie im Klartext in der
Datei, sondern als `${VARIABLE}`; der Wert kommt aus der Umgebung:

```yaml
versand:
  smtp:
    passwort: "${ACCOUNTI_SMTP_PASSWORT}"
```

Statt einer Variablen lassen sich SMTP-Passwort, LLM-API-Schlüssel, die Webhook-Adresse der
Benachrichtigung und die ELSTER-PIN verschlüsselt in der Datenbank ablegen (`accounti
einstellungen geheimnis setzen`, [Geheimnisse](#geheimnisse-in-der-datenbank)); ein
`${VARIABLE}` der Datei geht vor. Postfach-Passwörter, Connector-Schlüssel, Bankzugänge und
die PIN-Datei des ELSTER-Zertifikats legt accounti ebenfalls verschlüsselt ab (`kanaele
zugang …`, `fints …`, `elster pin`). Für alles Verschlüsselte braucht es
`ACCOUNTI_SCHLUESSEL` ([Benutzer](#benutzer-rollen-und-zweiter-faktor), Schritt 1).

## Firmendaten (`mandant`)

**Wo:** Datei oder `accounti einstellungen`
([Einstellungen in der Datenbank](#einstellungen-in-der-datenbank)). Die Firmendaten
erscheinen auf Ausgangsrechnungen, in der Verfahrensdokumentation, im DATEV-Export und in
der Oberfläche. Eine Änderung der Bankverbindung ist meldepflichtig.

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

**Wo:** Datei oder `accounti einstellungen`, Schlüssel `buchhaltung.kontenrahmen` (`SKR03`
oder `SKR04`, Standard `SKR03`). Nach der ersten Buchung lässt er sich nicht mehr ändern
([Sperren](#verlauf-und-sperren)).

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

**Wo:** Datei oder `accounti einstellungen`, Schlüssel `abschluss.gewinnermittlung` (`euer`
oder `bilanz`, Standard `euer`).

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

**Wo:** Datei oder `accounti einstellungen`, Schlüssel `datev.wirtschaftsjahr_beginn` im
Format `"MM-TT"` (nur Monat und Tag; ein Datum mit Jahr wird weiter gelesen). Ohne Angabe
gilt das Kalenderjahr. Nach der ersten Buchung lässt er sich nicht mehr ändern
([Sperren](#verlauf-und-sperren)).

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

**Wo:** Datei oder `accounti einstellungen`
([Einstellungen in der Datenbank](#einstellungen-in-der-datenbank)). Die Einzelheiten zu
Voranmeldung, Dauerfrist und OSS stehen in [Kapitel 8](08-steuern.md); hier nur, was bei der
Einrichtung festzulegen ist.

| Schlüssel | Werte | Rechtsgrundlage |
|-----------|-------|-----------------|
| `elster.voranmeldungszeitraum` | `monat` oder `quartal` | § 18 Abs. 2 UStG |
| `elster.dauerfristverlaengerung` | `true`/`false` | §§ 46–48 UStDV |
| `elster.bundesland` | z. B. `BY` — Feiertage für Fristen und Format der Steuernummer | § 108 Abs. 3 AO |
| `elster.finanzamt.name`, `.iban` | Kreditor für die Zahllast und seine Bankverbindung | — |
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

Mit `accounti einstellungen` entsteht ein solcher Wechsel über `--ab`; aus dem Einzelwert
`monat` wird dabei `{ 2026: monat, 2027: quartal }`, die früheren Jahre bleiben beim alten
Wert:

```bash
accounti einstellungen setzen elster.voranmeldungszeitraum quartal --ab 2027 \
  --grund "Bescheid vom 12.10.2026"
```

Ohne `--ab` gilt der neue Wert für **alle** Zeiträume, auch frühere; accounti weist darauf hin
(„elster.voranmeldungszeitraum: gilt für alle Zeiträume; für einen Wechsel ab einem Zeitraum
--ab angeben“). Zeiträume mit freigegebener oder übermittelter Meldung oder mit Abschluss
ändert es nie ([Verlauf und Sperren](#verlauf-und-sperren)).

`mandant.oss` gilt ab Quartalsbeginn und wird am Tag der Leistung gefragt. Den OSS-Beginn
mitten im Quartal durch Überschreiten der Lieferschwelle (§ 3c Abs. 4 UStG) bildet accounti
nicht ab ([Kapitel 8](08-steuern.md)).

## KI-Kontierung (`llm`)

**Wo:** Datei oder `accounti einstellungen`. accounti kontiert zuerst über Regeln; ein
Sprachmodell (LLM) fragt es nur, wenn der Abschnitt eingerichtet ist und der Befehl es nutzt
(`classify` standardmäßig, `bank lauf` nur mit `--llm`). Einzelheiten in
[Kapitel 4](04-bank-und-kontierung.md).

| Schlüssel | Bedeutung |
|-----------|-----------|
| `provider` | `anthropic`, `openai` oder `ollama` (lokales Modell) |
| `model` | Modellname des Anbieters |
| `api_key` | als `${VARIABLE}` oder als Geheimnis `llm.api_key` ([Geheimnisse](#geheimnisse-in-der-datenbank)) |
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

**Stand nach Paket P4c:** Die Abschnitte der Konfiguration lassen sich mit
`accounti einstellungen` in der Datenbank der Gesellschaft pflegen — mit Verlauf, Sperren für
abgeschlossene Zeiträume, Bestätigung, Anträgen, verschlüsselten Geheimnissen und dem
[Export](#export--der-rückweg-zur-datei) als Rückweg zur Datei; die Verfahrensdokumentation
beschreibt den Stand zu jedem Stichtag. Einstellungsseiten im Browser sind **geplant** (P5).
Solange ein Abschnitt keine
Datenbank-Version hat, gilt für ihn allein die Datei; für bestehende Installationen ändert
sich mit dem Update nichts.

### Wie der wirksame Wert entsteht

Je Abschnitt (nicht je Feld) gilt die erste zutreffende Quelle:

1. **Umgebung** — `${VAR}`-Platzhalter der Datei.
2. **Festlegung in der Datei** — `einstellungen.quelle: datei` (alle Abschnitte) oder
   `einstellungen.festgelegt: [...]` (nur die genannten).
3. **Neueste Version in der Datenbank** der Gesellschaft, mit der der Befehl arbeitet.
4. **Datei** als Startwert.
5. **Standardwert** des Programms.

Ausnahme `elster.vier_augen`: Schaltet die neueste Datenbank-Version das Vier-Augen-Prinzip
für Steuermeldungen ein, kann eine Datei es nicht abschalten — es bleibt auch bei Festlegung
an. Steht es nur in der Datei (keine Version), gilt die Datei; ohne Registry oder ohne
eingerichtete Benutzer übergeht es dann eine eigene `--config`. Als Version festhalten:
`accounti einstellungen setzen elster.vier_augen true --grund "…"`
([Kapitel 8](08-steuern.md#vier-augen-prinzip-für-steuermeldungen)). `einstellungen pruefen`
weist auf diesen Fall hin („elster.vier_augen kommt nur aus der Konfiguration — …“); legt die
Datei `elster` fest, hebt man die Festlegung dafür vorübergehend auf — `elster` aus
`einstellungen.festgelegt` nehmen bzw. `einstellungen.quelle: datei` herausnehmen (das gibt
solange alle Abschnitte frei); sonst weist `setzen` ab: „in der Datei festgelegt (…) — dort
ändern“. Danach die Festlegung wieder eintragen; die Version hält den Schalter.

Ab der **ersten Version** eines Abschnitts in der Datenbank liest accounti die Datei für
diesen Abschnitt nicht mehr — auch nicht für Felder, die erst später in die Datei kommen.
Eine Änderung der Datei wirkt dann erst nach `accounti einstellungen uebernehmen`
([Herkunft und Abweichung](#herkunft-abweichung-und-prüfung)).

**Betriebswerte** kommen immer aus Datei oder Umgebung, nie aus der Datenbank: die
Abschnitte `database`, `server`, `auth`, `gesellschaften`, `einstellungen`, alle Pfade
(z. B. `pruefung.archiv`, `anlagen.rechtsstand`, `abschluss.kontenzuordnung`),
`elster.eric`, Adresse und Port des Webhooks, die eVatR-Adresse und die FinTS-Produkt-ID.
`einstellungen setzen` weist sie ab.

Innerhalb eines Befehls bzw. einer Anfrage im Browser gilt ein Stand. Ist die Datenbank des
Befehls nicht lesbar, bricht er ab, statt still nur die Datei zu nehmen.

### Einstellungen ändern

**Wo:** CLI (`accounti einstellungen …`); im Browser **geplant** (P5). Alle Befehle kennen
`--db` und `--config`; mit Registry gilt die Gesellschaft aus `-g`.

| Befehl | Wirkung |
|--------|---------|
| `zeigen [ABSCHNITT] [--herkunft] [--json]` | wirksamer Stand als YAML; Geheimnisse nur als Markierung |
| `setzen ZIEL [WERT] [--ab ZEITRAUM] [--datei TEIL.yaml] --grund "…" [--json]` | neue Version (bzw. ein [Antrag](#bestätigung-und-anträge)) |
| `verlauf ABSCHNITT [--json]` | Versionen mit Person, Grund und den Feldern alt → neu |
| `pruefen [--json]` | Gültigkeit, Verlauf, Abweichung von der Datei; Exit 1 bei Fehlern |
| `uebernehmen [ABSCHNITT …] --aus-datei --grund "…" [--json]` | Stand der Datei als neue Version |
| `geheimnis setzen NAME`, `geheimnis entfernen NAME --grund "…"`, `geheimnis liste` | [Geheimnisse](#geheimnisse-in-der-datenbank) |
| `antraege [--alle] [--json]`, `antraege bestaetigen NR`, `antraege ablehnen NR --grund "…"` | [Anträge](#bestätigung-und-anträge) |
| `export [--ziel DATEI] [--ueberschreiben]` | wirksamer Stand aller Abschnitte als eine YAML ([Export](#export--der-rückweg-zur-datei)) |

So wird geändert:

- `ZIEL` mit Punkt ist ein Feld, `WERT` ein YAML-Wert. Text bleibt Text, wo das Feld Text
  erwartet (`buchhaltung.bank_konto 1200` bleibt `"1200"`).
- Listen und Zuordnungen (etwa `zahlung.freigeber` oder Postfächer) gehen nur als ganzer
  Abschnitt: `setzen zahlung --datei zahlung.yaml` — höchstens 64 KB, ohne Anker und Aliase,
  mit oder ohne den Abschnittsnamen als obersten Schlüssel.
- `--ab` gilt für die [Periodenwerte](#steuerliche-grundwerte-und-periodenwerte).
- `--grund` ist Pflicht und steht in Verlauf und Journal. Steuerzeichen weist accounti ab;
  erlaubt sind Text, Zeilenumbruch und Tabulator.
- accounti prüft mit denselben Regeln wie beim Lesen. Ein ungültiger Wert, ein unbekanntes
  Feld (mit Vorschlag), ein Betriebswert, ein eigenes `${…}` oder ein Feldname des Programms
  statt des Schlüssels der Datei (etwa `mandant.oss_roh` statt `mandant.oss`) ergibt Exit 1,
  und es entsteht keine Version.
- Hat jemand den Abschnitt inzwischen geändert, bricht `setzen` ab („inzwischen geändert —
  Version …“): neu ansehen und noch einmal ändern.

Probelauf:

```bash
accounti einstellungen setzen mandant.rechnung.zahlungsziel_tage 21 --grund "neue AGB"
```

```
mandant: Version 1 gespeichert
```

Die **erste Version** eines Abschnitts ist sein Stand in der Datei plus die Änderung; die
Standardwerte des Programms friert accounti nicht ein. Fehlt die Datei, entsteht die erste
Version ohne sie, und accounti sagt es („Konfigurationsdatei … nicht gefunden — die erste
Version entsteht ohne Datei“). Fehlen einer Version dabei Pflichtfelder, nennt accounti sie
(„mandant: Version 1 ist unvollständig, es fehlen: mandant.name, …“); `einstellungen pruefen`
warnt dann, bis sie gesetzt sind.

Nach dem Speichern erscheinen bei Bedarf **Hinweise** (gelb, ohne Werte):

| Hinweis | Bedeutung |
|---------|-----------|
| `Meldepflichtige Änderung: mandant.bank` | Bankverbindung, IBAN des Finanzamts, Auftraggeber, eine Kontrolle des Zahlungsverkehrs (`zahlung.vier_augen`, Freigeber, Höchstbeträge) oder `elster.vier_augen` geändert. Dass alle Verwalter und Freigeber davon erfahren, ist **geplant** (P5). |
| `elster.voranmeldungszeitraum: gilt für alle Zeiträume; …` | Einzelwert ohne `--ab` ([Periodenwerte](#steuerliche-grundwerte-und-periodenwerte)) |
| `zahlung.auftraggeber.iban: nach dieser Änderung an mandant.bank kein eigenes Bankkonto …` | Die Bank ist gewechselt, der Auftraggeber der Zahlungsläufe zeigt noch auf das alte Konto: ihn anpassen (`einstellungen setzen zahlung.auftraggeber …`), sonst scheitert jede Änderung an `zahlung`. |
| `aufgaben.benachrichtigung.webhook.url: Kanal webhook ist an, aber weder eine Adresse noch das Geheimnis dazu ist gesetzt …` | Erinnerungen über den Webhook kommen nicht an ([Geheimnisse](#geheimnisse-in-der-datenbank)). |
| `mandant.kontenrahmen nach buchhaltung.kontenrahmen übernommen` | Ein Kontenrahmen, der in der Datei noch unter `mandant` steht, zieht an seinen Platz in `buchhaltung`; gilt dort schon einer, entfällt er („… es gilt buchhaltung.kontenrahmen — nicht übernommen“). Ein abweichender Wert ist ein Fehler. |

### Herkunft, Abweichung und Prüfung

`zeigen --herkunft` schreibt über jeden Abschnitt, woher er kommt: Datenbank (mit Version,
Datum und Person), Datei, Festlegung oder Standard. Probelauf vor und nach der ersten
Änderung:

```
# mandant: Datei config/accounti.yaml (noch keine Version in der Datenbank)
# mandant: Datenbank, Version 1 vom 17.12.2026, root — die Datei weicht ab, es gilt der Stand aus der Datenbank
```

Weicht die Datei vom Stand der Datenbank ab, gilt die Datenbank. `accounti serve` nennt beim
Start je Gesellschaft Anzahl und Namen dieser Abschnitte, nie Werte („Einstellungen standard:
1 Abschnitt weicht von der Datei ab (mandant) — es gilt die Datenbank; Einzelheiten: accounti
einstellungen pruefen“). Lässt sich die Datenbank einer Gesellschaft dabei nicht lesen, steht
dort „nicht prüfbar“, und der Server startet trotzdem.

```bash
accounti einstellungen pruefen
```

```
Hinweis mandant: die Datei weicht ab — es gilt Version 1 der Datenbank; übernehmen: accounti einstellungen uebernehmen --aus-datei mandant --grund …
0 Fehler, 0 Warnung(en), 1 Hinweis(e)
```

`pruefen` meldet immer ohne Werte:

- **Fehler** (Exit 1): gebrochene Hash-Kette, Version oder Antrag ohne Journaleintrag (an
  accounti vorbei geschrieben), Platzhalter in einer Version, ungültige Version. Ist die
  Datei nicht lesbar (YAML, Tippfehler unter `einstellungen`), ist das der einzige Fehler,
  bis sie repariert ist.
- **Warnungen**: ungültige Datei, unbekannte Felder und Abschnitte, unvollständige Version,
  Datei nach der letzten Version geändert, Kontenrahmen nur unter `mandant`, zwei
  verschiedene Steuernummern, unpassende oder nach einem Update geänderte Standards,
  Geheimnis nicht entschlüsselbar, Webhook-Kanal ohne Adresse.
- **Hinweise**: etwa die Abweichung von der Datei, ein Abschnitt, der noch nicht
  eingerichtet ist, die Empfehlung, das Vier-Augen-Prinzip für Steuermeldungen einzuschalten,
  oder dass `elster.vier_augen` nur aus der Konfiguration kommt:

  ```
  Hinweis elster: elster.vier_augen kommt nur aus der Konfiguration — ohne Registry oder ohne eingerichtete Benutzer kann eine eigene --config ihn übergehen; festhalten mit accounti einstellungen setzen elster.vier_augen true --grund …
  ```

  Legt die Datei `elster` fest, steht dahinter der Weg je Art der Festlegung: „(dafür elster
  vorübergehend aus einstellungen.festgelegt nehmen)“, bei `einstellungen.quelle: datei`
  „(dafür einstellungen.quelle: datei vorübergehend aus der Datei nehmen — das gibt alle
  Abschnitte frei)“, bei beidem „(dafür einstellungen.quelle: datei und elster in
  einstellungen.festgelegt vorübergehend aus der Datei nehmen — das gibt alle Abschnitte
  frei)“. Die Empfehlung kommt nur, wenn der Schalter für Freigabe
  und Abgabe aus ist — schaltet ihn eine Datenbank-Version ein, empfiehlt `pruefen` nichts,
  auch wenn die Datei `vier_augen: false` festlegt.

Den Stand der Datei übernimmt `uebernehmen`; ohne Abschnitt alle, die in der Datei stehen:

```bash
accounti einstellungen uebernehmen mandant --aus-datei --grund "Datei gepflegt"
```

Unbekannte Felder übernimmt es nicht (Hinweis „…: unbekanntes Feld der Datei — nicht
übernommen“). Ein Feldname des Programms statt des Schlüssels der Datei (`oss_roh` statt
`oss`) zählt als dieser Schlüssel, wenn der in der Datei fehlt („mandant.oss_roh: Feldname —
als mandant.oss übernommen“) — ein altes `oss_roh: true` wird also wirksam; steht der
Schlüssel daneben, gilt er („… — es gilt mandant.oss, nicht übernommen“). Fehlt die Datei,
endet es mit Exit 1 („Konfigurationsdatei … nicht gefunden — nichts zu übernehmen“).
Bei aktivem `elster.vier_augen` wird `uebernehmen` zum [Antrag](#bestätigung-und-anträge),
wenn die Datei `llm.auto_buchen_schwelle` unter die Datenbank-Version bzw. den Standard senkt
oder Prüfregeln abschaltet — auch wenn sie den Wert schon vorher enthielt.

### Verlauf und Sperren

Jede Änderung ist eine neue Version mit Person, Zeitpunkt, Quelle und Grund; nichts wird
überschrieben oder gelöscht. Die Versionen eines Abschnitts bilden eine Hash-Kette, und jede
steht zusätzlich im [Journal](09-abschluss-und-gobd.md#journal) (`einstellung_geaendert`, nur
die geänderten Felder, Geheimfelder nie — ein Passwort in einer Adresse oder ein Wert unter
einer Kopfzeile wie `X-Zugang` steht dort, wie er gespeichert wurde; `verlauf` zeigt ihn als
`***`). Sie laufen in der Sicherung mit und gelten als
Organisationsunterlagen (10 Jahre, § 147 Abs. 1 Nr. 1 AO).

```bash
accounti einstellungen verlauf mandant
```

Werte unter Schlüsseln, die nach Geheimnis klingen (etwa `token`, `X-Zugang`), und
Passwörter in Adressen stehen dort als `***` — wie im Anhang der Verfahrensdokumentation.

```
mandant Version 2 vom 17.12.2026 23:24, root (cli) — AGB 2027
  rechnung.zahlungsziel_tage: 21 → 30
```

Den Stand zu einem früheren Tag samt allen Änderungen bis dahin dokumentiert
`accounti verfahrensdoku --stichtag JJJJ-MM-TT`
([Kapitel 9](09-abschluss-und-gobd.md#verfahrensdokumentation)).

Einige Werte wirkten schon auf abgeschlossene Zeiträume. Eine Änderung über `accounti
einstellungen` (eine neue Version), die dort den wirksamen Wert ändern würde, weist accounti
ab:

| Feld | gesperrt, sobald … |
|------|--------------------|
| `buchhaltung.kontenrahmen` (auch über `mandant.kontenrahmen`), `datev.wirtschaftsjahr_beginn` | es eine Buchung gibt |
| `elster.voranmeldungszeitraum`, `elster.dauerfristverlaengerung` | je Kalenderjahr: eine USt-VA (Monat oder Quartal) oder der Dauerfristantrag dieses Jahres freigegeben oder echt übermittelt ist, oder ein Jahresabschluss vorliegt, dessen Wirtschaftsjahr Monate dieses Jahres umfasst (auch wieder geöffnet). Ein festgeschriebener Monat allein sperrt hier nicht. |
| `mandant.oss` | je Quartal: ein Monat darin festgeschrieben ist, eine USt-VA für einen Monat darin oder für das Quartal freigegeben oder echt übermittelt ist, oder ein Jahresabschluss einen Monat des Quartals umfasst. Der Dauerfristantrag sperrt kein Quartal. |
| `abschluss.gewinnermittlung` | je Wirtschaftsjahr mit Jahresabschluss (auch wieder geöffnet) |

Die Meldung nennt Feld, Zeitraum und Grund, etwa „elster.voranmeldungszeitraum: gesperrt für
2026 – UStVA 2026-01 bis 2026-03 übermittelt“. Einen Wechsel für spätere Zeiträume macht
`--ab`. Ist ein beteiligter Abschnitt ungültig, prüft accounti mit den Werten, wie sie
dastehen; lassen auch die sich nicht deuten, bleibt jede Änderung für einen gesperrten Zeitraum
gesperrt („nicht prüfbar – … zuerst Abschnitt … reparieren“).

**Grenze — Abschnitte aus der Datei:** Verlauf, Sperren und Meldepflicht gelten nur für
Versionen der Datenbank. Kommt ein Abschnitt aus der Datei — festgelegt (`einstellungen.quelle:
datei` oder `festgelegt`, auch nach einem [Export](#export--der-rückweg-zur-datei)) oder ohne
Version in der Datenbank —, gibt es für ihn keinen Versionsverlauf, keine Sperre und keine
Meldepflicht. Wer dort etwa `elster.voranmeldungszeitraum` für ein Jahr mit freigegebener
USt-VA ändert, ändert den Wert rückwirkend; accounti prüft das nicht. Einen nachvollziehbaren
Stand hält `accounti einstellungen uebernehmen --aus-datei --grund "…"` fest — bei einem
festgelegten Abschnitt erst nach dem Aufheben der Festlegung (sonst „in der Datei festgelegt
(…) — dort ändern“ bzw., ohne Auswahl, „nicht übernommen“). Einen abweichenden Periodenwert
für einen gesperrten Zeitraum weist `uebernehmen` dabei ab.

> **Grenze:** Die Sperre kennt nur, was in accounti freigegeben, übermittelt, festgeschrieben
> oder abgeschlossen ist. Hat etwa die Steuerkanzlei Voranmeldungen außerhalb von accounti
> abgegeben, sperrt nichts diese Zeiträume — vor einem Wechsel ohne `--ab` mit ihr abstimmen.

### Bestätigung und Anträge

**Ohne eingerichtete Benutzer** prüft accounti keine Rechte; als Person steht
`ACCOUNTI_BENUTZER` bzw. der Anmeldename im Verlauf. **Mit Benutzern** braucht jede Änderung
in der CLI die Rolle `verwalter` und den Einmalcode (in Skripten aus `ACCOUNTI_EINMALCODE`).
Ein Fachfehler kommt vor der Code-Abfrage; der Code bleibt dann unverbraucht.

Die Stufen aus [Spec 10c, Anhang A](../specs/2026-10-26-oberflaeche-einrichtung.md)
unterscheiden einfache Änderungen (K1) von steuer- und sicherheitsrelevanten (K2: etwa
Steuernummer, IBAN, Kontenrahmen, Voranmeldungszeitraum, OSS, Finanzamt, Host und
Verschlüsselung von Postfächern und SMTP, Connector-Adressen, KI-Anbieter). In der CLI
verlangen beide den Code; im Browser wird der Unterschied mit P5 sichtbar (**geplant**).

Ein **Antrag** (K3) entsteht, wenn jemand eine aktive Kontrolle lockert:

| Kontrolle | Lockerung | bestätigt mit dem Recht |
|-----------|-----------|-------------------------|
| `zahlung.vier_augen` | Vier-Augen aus, Freigeberliste erweitern oder leeren, Höchstbetrag anheben oder entfernen, `ersteller_darf_freigeben` an | „Zahlungsläufe freigeben“ |
| `elster.vier_augen` ([Kapitel 8](08-steuern.md#vier-augen-prinzip-für-steuermeldungen)) | Vier-Augen aus, `llm.auto_buchen_schwelle` senken, `pruefung.abgeschaltet` erweitern | „Steuermeldungen freigeben“ |

Dann wird nichts gespeichert, bis eine zweite Person zustimmt. Die beiden Lockerungen unter
`elster.vier_augen` misst accounti nicht nur am bisher geladenen Stand, sondern auch an der
jüngsten Datenbank-Version des Abschnitts (ohne Version am Standard: Schwelle 0,95, keine
Prüfregel abgeschaltet). Eine eigene `--config`, die die gesenkte Schwelle schon enthält,
macht `setzen` bzw. `uebernehmen --aus-datei` also trotzdem zum Antrag („Antrag 1 angelegt
(llm.auto_buchen_schwelle lockert elster.vier_augen) — …“); ist die Datenbank nicht lesbar,
scheitert die Änderung. `elster.vier_augen`
**einschalten** geht mit Benutzern nur, wenn es zwei aktive Personen mit dem Recht
„Steuermeldungen freigeben“ gibt („Vier-Augen braucht eine zweite Person mit dem Recht
‚Steuermeldungen freigeben‘ – zuerst einladen …“). Probelauf:

```bash
accounti einstellungen setzen zahlung.vier_augen false --grund "Urlaub"
```

```
Antrag 1 angelegt (zahlung.vier_augen lockert zahlung.vier_augen) — eine zweite Person mit dem Recht ‚Zahlungsläufe freigeben‘ bestätigt ihn innerhalb von 7 Tagen; bis dahin gilt der bisherige Stand
Antrag 1 angelegt — bestätigen: accounti einstellungen antraege bestaetigen 1 (eine zweite Person mit Recht „Zahlungsläufe freigeben“)
```

Die zweite Person — mit dem Recht der Kontrolle, hier „Zahlungsläufe freigeben“ (Rolle
`freigeber`) — bestätigt mit ihrem eigenen Code. Vorher zeigt accounti den Antrag mit Grund,
jedem Feld alt → neu und dem Anfang des Inhalts-Hashs:

```bash
ACCOUNTI_BENUTZER=eva accounti einstellungen antraege bestaetigen 1   # eva mit Rolle freigeber
```

```
Antrag 1 · offen · von root am 17.12.2026 23:22 · gültig bis 24.12.2026 23:22
  lockert zahlung.vier_augen (zahlung.vier_augen) — bestätigt durch eine zweite Person mit Recht „Zahlungsläufe freigeben“
  Grund: Urlaub
  zahlung.vier_augen: true → false
  Hash: 01585f1ed3aa
```

- Wer den Antrag gestellt hat, bestätigt ihn nicht selbst („Antrag 1: von root selbst
  gestellt — eine zweite Person muss bestätigen“, Exit 1). Ohne Benutzer zählt dafür der
  Anmeldename am Server; `ACCOUNTI_BENUTZER` zählt nicht.
- Das nötige Recht leitet accounti beim Bestätigen aus der Kontrolle ab, und es bewertet die
  Änderung dann neu.
- Ändert sich der Abschnitt vor der Bestätigung, ist der Antrag **veraltet**; nach 7 Tagen
  ist er **abgelaufen**. Beides wird nie wirksam — dann neu beantragen.
- Ablehnen kann jede Person mit dem Recht der Kontrolle, zurückziehen die antragstellende
  Person (`antraege ablehnen NR --grund "…"`).
- `antraege` zeigt die offenen Anträge, `--alle` auch die entschiedenen.
- Gibt es keine zweite Person, bleibt nur die Festlegung in der Datei
  ([Festlegen](#abschnitte-in-der-datei-festlegen)) — außer für `elster.vier_augen`, wenn
  es die Datenbank-Version einschaltet (die Datei kann es dann nicht abschalten): dort eine
  zweite Person mit „Steuermeldungen freigeben“ einrichten.

### Geheimnisse in der Datenbank

Vier Geheimnisse lassen sich verschlüsselt in der Datenbank der Gesellschaft ablegen:
`versand.smtp.passwort`, `llm.api_key`, `aufgaben.benachrichtigung.webhook.url` und
`elster.pin`. Verschlüsselt wird mit `ACCOUNTI_SCHLUESSEL`, gebunden an Gesellschaft und
Namen ([Ersten Verwalter einrichten](#ersten-verwalter-einrichten), Schritt 1).

```bash
printf '%s' "$SMTP_PASS" | accounti einstellungen geheimnis setzen versand.smtp.passwort
accounti einstellungen geheimnis liste
accounti einstellungen geheimnis entfernen llm.api_key --grund "Anbieter gewechselt"
```

- Der Wert kommt nur über stdin oder am Terminal verdeckt mit Wiederholung, nie als
  Argument; höchstens 64 KB, ein abschließender Zeilenumbruch (LF oder CR LF) fällt weg.
- Ein `${VARIABLE}` der Datei geht vor, bei der PIN die PIN-Datei (`elster.eric.pin_datei`,
  [Kapitel 8](08-steuern.md#elster-einrichten)).
- `geheimnis liste` und `zeigen` nennen nie den Wert, nur woher er kommt (Probelauf ohne
  gesetzte Variablen):

  ```
  versand.smtp.passwort: «aus Umgebungsvariable ACCOUNTI_SMTP_PASSWORT (nicht gesetzt)»
  llm.api_key: «aus Umgebungsvariable ANTHROPIC_API_KEY (nicht gesetzt)»
  aufgaben.benachrichtigung.webhook.url: «nicht gesetzt»
  elster.pin: «nicht gesetzt»
  ```

- Ein Geheimnis im Klartext nimmt keine Version an („Geheimnis im Klartext — als
  ${VARIABLE} in der Datei oder als Geheimnis speichern …“). Steht eines im Klartext in der
  Datei, scheitern deshalb die erste Version und `uebernehmen` dieses Abschnitts.
- Die **Webhook-Adresse** der Benachrichtigung als `${VARIABLE}` oder als Geheimnis angeben:
  Eine Adresse im Klartext der Datei wirkt nur, bis `aufgaben` eine Version hat. Ist der
  Kanal `webhook` an und weder Adresse noch Geheimnis gesetzt, warnt `pruefen`.
- `pruefen` warnt auch, wenn sich ein Geheimnis mit dem jetzigen Schlüssel nicht
  entschlüsseln lässt (anderer Schlüssel, andere Gesellschaft).

### Abschnitte in der Datei festlegen

Wer die Konfiguration als Datei führt („Konfiguration als Code“) und verhindern will, dass
Änderungen über `accounti einstellungen` (und später aus dem Browser) wirken, legt Abschnitte
fest:

```yaml
einstellungen:
  quelle: datei                 # alle Abschnitte nur aus dieser Datei
  # festgelegt: [elster, zahlung]   # oder nur diese Abschnitte
```

Ein festgelegter Abschnitt ist nur noch in der Datei änderbar; `einstellungen setzen` weist
ihn ab, vorhandene Versionen ruhen. Für ihn gibt es dann keinen Versionsverlauf, keine Sperren
abgeschlossener Zeiträume und keine Meldepflicht — eine Änderung in der Datei wirkt auch
rückwirkend ([Verlauf und Sperren](#verlauf-und-sperren)). `festgelegt` nimmt nur Abschnitte an, die in der
Datenbank leben können. Ein Tippfehler bricht jeden Befehl ab, der Einstellungen liest, und
nennt die möglichen Namen (Exit 1, Probelauf):

```
config/muster-fest.yaml: einstellungen.festgelegt: unbekannter Abschnitt elstr
(möglich: abschluss, anlagen, aufgaben, bank, belegkanaele, buchhaltung, bwa,
datev, elster, import, integrationen, kasse, llm, mahnwesen, mandant, pruefung,
ustid_pruefung, versand, zahlung)
```

`accounti einstellungen pruefen` meldet dasselbe als Fehler (`Fehler datei: …`, auch mit
`--json`) und prüft erst nach der Reparatur weiter. `einstellungen verlauf` und die Liste der
Anträge lesen nur die Datenbank und laufen weiter.

Wer Zugänge über `${VAR}` bereitstellt und allein bestimmen will, wohin sie gehen, legt
`versand`, `belegkanaele` und `llm` fest.

### Export — der Rückweg zur Datei

**Wo:** CLI. `accounti einstellungen export` schreibt den wirksamen Stand aller Abschnitte
als eine YAML — für die Konfiguration als Code, als Beilage zur Sicherung oder vor einem
Zurückgehen auf eine ältere Version von accounti.

1. Exportieren (ohne `--ziel` geht die YAML auf die Standardausgabe):

   ```bash
   accounti einstellungen export --ziel accounti-stand.yaml
   ```

   ```
   Einstellungen exportiert nach accounti-stand.yaml — Geheimnisse nur als ${…} (Hinweise in der Datei)
   ```

   Je Abschnitt steht die Herkunft als Kommentar darüber (Probelauf):

   ```yaml
   # mandant: Datenbank, Version 2 vom 21.12.2026, erika
   mandant:
     # … Anschrift, Bank, Kontakt …
     name: Galerie Probe Neu GmbH
     rechnung:
       zahlungsziel_tage: 21
   ```

2. Soll nur noch die Datei gelten, darin festlegen und als Konfiguration verwenden:

   ```yaml
   einstellungen:
     quelle: datei
   ```

   Damit ergeben sich dieselben Werte wie aus der Datenbank (die Versionen ruhen,
   `zeigen --herkunft` nennt „dort festgelegt“). Ab dann gilt für diese Abschnitte, was für
   die Datei gilt: kein Versionsverlauf, keine Sperren abgeschlossener Zeiträume, keine
   Meldepflicht — wer gesperrte Periodenwerte in der Datei ändert, ändert sie rückwirkend.
   Das sagt auch der Kopf des Exports. Schaltet eine Version `elster.vier_augen` ein, kann
   die Datei es nicht abschalten.

| Option | Bedeutung |
|--------|-----------|
| `--ziel DATEI` | neue Datei mit Rechten `0600`; eine vorhandene Datei bleibt unberührt (Exit 1) |
| `--ueberschreiben` | eine vorhandene Datei `--ziel` in einem Schritt ersetzen |

Was im Export steht und was nicht:

- **Geheimnisse nie:** Ein `${VAR}` der Datei bleibt — als ganzer Wert (höchstens mit festem
  Präfix wie `Bearer ${VAR}`); Klartext daneben (`hunter2-${VAR}`) gilt als Klartext. Ein
  Geheimnis aus der Datenbank oder ein Klartext in einem Geheimfeld wird
  `${ACCOUNTI_GEHEIMNIS_…}` mit Hinweis — die Variable vor dem Start setzen. `elster.pin`
  steht nur als Kommentar (Weg über `elster.eric.pin_datei`).
  Passwörter und Token in Adressen werden `***` — in einem Wert, der eine Adresse ist, das
  Passwort der Zugangsdaten und Parameter wie `password`, `sslpassword` oder `token`; in einem
  Freitext nur `schema://benutzer:passwort@`. Ein Text mit Adresse und E-Mail („siehe
  https://firma.example: buchhaltung@firma.example“) bleibt, wie er ist. Werte unter
  Schlüsseln, die nach Geheimnis klingen (Token, Passwort, Zugang, PIN, Signatur `sig`,
  Schlüssel — nicht fachliche wie BU- oder Steuerschlüssel), werden ebenfalls Platzhalter.
- **Fachwerte schon:** IBAN, Steuernummer und Anschrift stehen darin wie in
  `einstellungen zeigen` — die Datei ist so vertraulich wie die Konfiguration.
- Steuer- und Bidi-Zeichen in Werten und Kommentaren stehen nur als Escape.
- Eine Rechteprüfung gibt es nicht (wie bei `zeigen`).

### Geplant

- **P5:** Einstellungsseiten im Browser mit Bestätigung nach Stufen (Einmalcode bzw.
  Verwaltungsmodus) und eine Benachrichtigung aller Verwalter und Freigeber bei
  meldepflichtigen Änderungen.
- **P6** Benutzerverwaltung im Browser, **P7** Einrichtungsassistent mit Einrichtungscode
  beim ersten Start.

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

- Einrichtung nur über Datei und CLI (`accounti einstellungen`). Assistent,
  Einstellungsseiten und Benutzerverwaltung im Browser sind **geplant** (P5–P7).
- Der Export erkennt ein Geheimnis nur an Geheimfeld, Schlüsselname oder Adressform; ein
  Kennwort in einem neutralen Feld (etwa im Host) übernimmt er. Liest sich ein Wert wie ein
  Satz, bleiben Zugangsdaten mit Leerraum in Benutzer oder Passwort stehen („DB
  postgresql://mein user:geheim@h/db“). Umgekehrt schwärzt er einen Port vor einem „@“ ohne
  Pfad oder im ersten Pfadabschnitt wie ein Passwort
  („https://dav.example:8443/user@example.com/cal“ wird
  „https://dav.example:***@example.com/cal“), ebenso einen Text, der mit einer Adresse
  beginnt und dessen erster Doppelpunkt in einer Nummer steht, wenn danach kein „Wort: “
  folgt („https://firma.example — Tel. 089:1234, Mail a@b.example“ wird
  „https://firma.example — Tel. 089:***@b.example“; mit „…, Fragen: a@b.example“ bleibt er).
- Hat ein Abschnitt eine Version in der Datenbank, wirkt eine spätere Änderung der Datei erst
  nach `einstellungen uebernehmen --aus-datei`; `pruefen` und der Start von `serve` zeigen die
  Abweichung.
- Die Sperre für abgeschlossene Zeiträume kennt keine Meldungen, die außerhalb von accounti
  abgegeben wurden, und gilt nur für Datenbank-Versionen, nicht für Abschnitte aus der Datei
  ([Verlauf und Sperren](#verlauf-und-sperren)).
- Meldepflichtige Änderungen (Bankverbindung, IBAN des Finanzamts, Auftraggeber, Kontrollen
  des Zahlungsverkehrs, `elster.vier_augen`) zeigt die CLI nur der handelnden Person an; eine
  Benachrichtigung aller Verwalter und Freigeber ist **geplant** (P5).
- Ohne zweite Person mit dem Recht der Kontrolle lässt sich eine Kontrolle nicht über einen
  Antrag lockern; dann bleibt nur die Festlegung in der Datei — nicht für `elster.vier_augen`,
  wenn es die Datenbank-Version einschaltet (die Datei kann es dann nicht abschalten; dort
  hilft nur eine zweite berechtigte Person).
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
| `… gibt es schon — ersetzen mit --ueberschreiben` | `einstellungen export --ziel` auf eine vorhandene Datei | anderes Ziel oder `--ueberschreiben` |
| `Vier-Augen braucht eine zweite Person mit dem Recht ‚Steuermeldungen freigeben‘ – zuerst einladen …` | `elster.vier_augen` einschalten mit weniger als zwei aktiven Freigebern | zweite Person mit Rolle `freigeber` einrichten ([Weitere Benutzer](#weitere-benutzer)) |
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
| Datei geändert, aber der neue Wert wirkt nicht | Der Abschnitt hat eine Version in der Datenbank; dann gilt sie. | `accounti einstellungen pruefen`, dann `uebernehmen ABSCHNITT --aus-datei --grund …` oder mit `setzen` ändern |
| `… gesperrt – es gibt schon Buchungen` | Kontenrahmen oder Beginn des Wirtschaftsjahrs nach der ersten Buchung geändert | mit dem Steuerberater klären; ein Wechsel mitten im Bestand ist nicht vorgesehen |
| `elster.voranmeldungszeitraum: gesperrt für 2026 – UStVA … übermittelt` | Der Wert hätte sich für einen abgeschlossenen Zeitraum geändert. | `--ab` mit dem ersten offenen Zeitraum angeben |
| `…; nicht prüfbar – der bisherige Wert lässt sich nicht lesen, zuerst Abschnitt … reparieren` | ein beteiligter Abschnitt ist ungültig | `accounti einstellungen pruefen`, Abschnitt reparieren, dann ändern |
| `…: inzwischen geändert — Version …` | Jemand hat den Abschnitt zwischendurch geändert. | neu ansehen (`zeigen`, `verlauf`) und noch einmal ändern |
| `…: in der Datei festgelegt (…, einstellungen) — dort ändern` | Abschnitt steht in `einstellungen.quelle`/`festgelegt` | in der Datei ändern oder die Festlegung aufheben |
| `…: Betriebswert — vom Betreiber in … festgelegt, hier nicht änderbar` | Pfad, Port oder ein anderer Betriebswert | in der Datei bzw. Umgebung ändern |
| `mandant.oss_roh: Feldname des Modells — in Datei und Einstellungen heißt es mandant.oss` | Feldname des Programms statt Schlüssel der Datei | den Schlüssel aus der Meldung nehmen |
| `Grund enthält ein Steuerzeichen (U+001B) — erlaubt sind Text, Zeilenumbruch und Tabulator` | Grund aus einem Skript mit Farb- oder Steuercodes | Grund als reinen Text angeben |
| `Antrag 1: von root selbst gestellt — eine zweite Person muss bestätigen` | eigener Antrag | eine zweite Person mit dem Recht der Kontrolle bestätigt |
| `ACCOUNTI_SCHLUESSEL fehlt — Geheimnisse werden nur verschlüsselt gespeichert; …` | `geheimnis setzen` ohne Tresor-Schlüssel | `ACCOUNTI_SCHLUESSEL` setzen ([Ersten Verwalter einrichten](#ersten-verwalter-einrichten)) |
| `…: Geheimnis im Klartext — als ${VARIABLE} in der Datei oder als Geheimnis speichern …` | Passwort, Schlüssel oder Webhook-Adresse im Klartext | `${VARIABLE}` in der Datei oder `geheimnis setzen` |
| `Konfigurationsdatei … nicht gefunden — nichts zu übernehmen` | `uebernehmen` ohne Datei | `--config` prüfen; ohne Datei mit `setzen` ändern |
