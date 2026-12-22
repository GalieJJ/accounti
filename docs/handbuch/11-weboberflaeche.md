# 11 Web-Oberfläche

Dieses Kapitel beschreibt die Bedienung im **Browser**: Anmeldung mit zweitem Faktor,
Aufbau und Navigation, Prüfen mit Tastatur und Belegvorschau, Korrektur mit Regel,
Freigaben von Zahlungsläufen und Voranmeldung, „Mein Konto“ mit Sprache und Darstellung
sowie die Bedienung auf dem Handy. Am Ende steht, welche Ansichten noch **geplant** sind.

Die Web-Oberfläche ist auf `main` bewusst schmal: Sie deckt den täglichen Kreislauf
„prüfen, korrigieren, freigeben“ ab. Einrichtung, Importe, Läufe, Auswertungen und Abschluss
laufen weiter über die CLI (Kapitel 2–10). Jede Aktion im Browser nutzt dieselben
Fachfunktionen wie die CLI und steht mit dem angemeldeten Benutzer im Journal.

## Starten

**Wo:** CLI auf dem Server; in Docker läuft der Dienst `app` schon
([Kapitel 12](12-betrieb-und-sicherheit.md)).

```bash
accounti serve
accounti serve --host 127.0.0.1 --port 8400
```

| Option | Bedeutung |
|--------|-----------|
| `--host`, `--port` | Adresse und Port (sonst `server.host`, `server.port`; Standard `127.0.0.1:8400`) |
| `--db`, `--archiv`, `--config` | Datenbank, Belegarchiv, Konfiguration — mit Registry gelten die der Gesellschaften |

accounti spricht selbst nur HTTP. Davor gehört ein **Reverse-Proxy mit TLS** (Caddy oder
nginx, [Betrieb › Reverse-Proxy](../betrieb.md#reverse-proxy-mit-tls)); die Anwendung muss
unter `/` liegen. Nur zum Ausprobieren auf dem eigenen Rechner ohne TLS
`server.cookie_sicher: false` setzen.

Wichtige Schlüssel im Abschnitt `server` ([Vorlage](../../config/accounti.example.yaml)):

| Schlüssel | Bedeutung |
|-----------|-----------|
| `host`, `port` | Adresse (im Container `0.0.0.0`) und Port |
| `cookie_sicher` | Sitzungs-Cookie nur über HTTPS (Standard `true`) |
| `vertrauenswuerdige_proxies` | nur deren `X-Forwarded-*` gelten |
| `sprache` | Sprache, wenn weder Benutzer noch Browser eine nennen (`de` oder `en`) |
| `max_vorschau_megapixel` | TIFF-Belege darüber werden nicht als Bild umgewandelt |
| `anmeldungen_gleichzeitig`, `anmeldung_warten_sekunden` | gleichzeitige Passwortprüfungen; sonst Antwort 503 |

Zustand für Überwachung und Docker: `GET /gesund` (prüft auch die Datenbank).

## Anmelden

**Wo:** Browser, `/anmelden`. Benutzer und zweiten Faktor richtet heute die CLI ein
([Kapitel 2](02-einrichtung.md#benutzer-rollen-und-zweiter-faktor)); eine
Benutzerverwaltung im Browser ist **geplant** (P6).

1. `https://accounti.example.de/anmelden` öffnen.
2. Benutzer und Passwort eingeben — ein Passwortmanager darf beides einfügen.
3. Den sechsstelligen **Code aus der Authenticator-App** (TOTP) eingeben. Ohne App: über
   „Wiederherstellungscode verwenden“ einen der zehn Wiederherstellungscodes; jeder gilt
   genau einmal.
4. „Anmelden“. Die Startseite ist die Übersicht.

Die Fehlermeldung sagt nie, was falsch war. Nach 5 Fehlversuchen ist die Anmeldung
15 Minuten gesperrt (`auth.sperre_nach_fehlversuchen`, `auth.sperre_minuten`); ab 100
Fehlversuchen in Folge bleibt sie bis zum Entsperren gesperrt. Entsperren auf der
Server-Shell: `accounti benutzer entsperren NAME` ([Betrieb](../betrieb.md#benutzer-rollen-anmeldung)).

Eine Sitzung endet nach 30 Minuten ohne Aktivität und spätestens nach 8 Stunden
(`auth.sitzung_leerlauf_minuten`, `auth.sitzung_hoechstdauer_stunden`), außerdem beim
Abmelden, bei Passwortwechsel, Sperre, Rollenänderung und neuem zweitem Faktor.
**Abmelden:** Benutzermenü oben rechts (auf dem Handy unter „Mehr“) → „Abmelden“.

## Aufbau und Navigation

**Wo:** Browser, auf jeder Seite.

- **Kopfleiste:** „accounti“, die **aktive Gesellschaft** mit Kennfarbe und Kürzel, rechts
  „Hilfe“ und das Benutzermenü (Mein Konto, Abmelden).
- **Seitenleiste** (breite Bildschirme): Bereiche in fester Reihenfolge mit Zählern. Auf
  `main` gibt es die Bereiche:

| Bereich | Pfad | Zähler | sichtbar für |
|---------|------|--------|--------------|
| Übersicht | `/` | — | alle |
| Prüfen | `/pruefen` | offene Vorschläge (ohne zurückgestellte) | alle |
| Freigaben | `/freigaben` | Zahlungsläufe im Entwurf und Voranmeldungen, die auf Freigabe warten | Rollen mit Freigaberecht (Zahlung oder Steuer) |
| Aufgaben | `/aufgaben` | alle aktiven Aufgaben (nicht nur die an Sie) | alle |
| Steuern | `/steuern/fristen` | — | alle |

Weitere Bereiche (Belege, Bank, Rechnungen, Auswertungen, Einstellungen) sind **geplant**
und erscheinen erst, wenn es ihre Seiten gibt ([Geplant](#geplant)). Ein Bereich, den die
Rolle nicht öffnen darf, fehlt in der Navigation.

**Gesellschaft wechseln:** Bei mehr als einer Gesellschaft führt ihr Name in der Kopfleiste
zu `/gesellschaft` (auf dem Handy unter „Mehr“). Der Wechsel schaltet alle Seiten um;
Rollen gelten je Gesellschaft, eine Gesellschaft ohne Rolle erscheint nicht.

**Hilfe** (`/hilfe`, je Bereich `/hilfe/<thema>`): Anleitung zu Übersicht, Prüfen, Steuern, Aufgaben,
Freigaben, Anmeldung und Mein Konto sowie eine Liste der Begriffe (Alltagswort ↔
Fachbegriff). Die Hilfe ist auch ohne Anmeldung erreichbar und enthält keine Daten.

## Übersicht

**Wo:** Browser, `/` („Heute zu tun“). CLI: `accounti uebersicht` (dieselben Karten, mit
`--json` maschinenlesbar).

Die Übersicht zeigt nur, was zu tun ist — als **Karten**, die dringendste zuerst:
überfällige Steuerfristen, Freigaben, Prüfen, Aufgaben, Bank, Einrichtung & Betrieb. Jede
Karte sagt, was offen ist und wohin es geht; der Knopf bzw. Link unten führt zur Arbeit.
Was erledigt ist, steht in einer Zeile „Erledigt: …“ mit der nächsten Steuerfrist. Ist
nichts offen, steht dort „Alles erledigt“.

- **Rolle:** Jede Karte erscheint nur, wenn Ihre Rolle die Arbeit darf (Freigaben nur mit
  Freigaberecht, „Einrichtung & Betrieb“ nur für die Verwaltung).
- **In anderen Gesellschaften:** je Gesellschaft mit Rolle die Zahlen der anderen
  Gesellschaften; ein Klick auf eine Zahl wechselt dorthin. „nichts offen“, „Zahlen
  unvollständig“ (eine Zahl kam nicht rechtzeitig) oder „nicht erreichbar“.
- **Beträge verbergen:** der Schalter auf der Übersicht oder „Mein Konto“ → „Beträge
  verbergen“ blendet ihre Beträge aus (z. B. am Empfang). Freitexte wie Aufgabentitel bleiben; `/freigaben` zeigt Beträge
  immer, denn dort wird über sie entschieden.
- **Jahresabschluss:** Ab dem ersten Tag des letzten Monats des Wirtschaftsjahres erinnert
  ein Prüfhinweis an den Abschluss, bis das Jahr gesperrt ist, längstens bis sechs Monate
  nach dem Ende des Wirtschaftsjahres.
- **Einstellungen:** Kann accounti die Einstellungen der Gesellschaft nicht lesen, steht
  oben auf der Übersicht für alle Rollen die Meldezeile „Einstellungen nicht lesbar —
  accounti einstellungen pruefen“; die Karten, die die Einstellungen brauchen, fehlen.

## Steuern: Fristen

**Wo:** Browser, `/steuern/fristen` (alle Rollen). CLI: `accounti fristen --monate 12`
(`--ab`, `--json`; [Kapitel 8](08-steuern.md#fristenliste)).

Die Liste nennt je Meldung (Voranmeldung, Dauerfristverlängerung, Zusammenfassende Meldung,
OSS) Zeitraum, Fälligkeit (mit Wochenenden und Feiertagen verschoben, § 108 Abs. 3 AO),
Resttage und **Stand**: offen, vorbereitet, „1 von 2 Freigaben“, freigegeben, übermittelt
(nach einer Abgabe mit dem Stand der Berichtigung daneben, „Berichtigung: …“) oder „Abgabe
im BZSt-Portal“ (ZM und OSS gibt accounti nicht selbst ab).
Überfällig ist eine Frist erst ab dem Zeitraum, ab dem die Meldung über accounti läuft
(**Meldeweg über accounti**, ab der ersten echten Übermittlung bzw. der ersten Freigabe).
Die ZM erscheint, wenn `elster.zm_zeitraum` gesetzt ist.

## Aufgaben

**Wo:** Browser, `/aufgaben` und `/aufgaben/<nr>`. CLI: `accounti aufgaben liste --filter
… --person … --json` ([Kapitel 5](05-pruefen-und-freigeben.md#zurückstellen-rückfragen-und-aufgaben)).

- **Filter:** „An mich“, „An meine Rolle“ (Rollen aus `aufgaben.rollen`), „Unzugewiesen“,
  „Alle“, „Überfällig“ — mit Zahl. Erledigte Aufgaben zeigt nur die CLI.
- **Detail:** Art, Objekt (mit Link auf Buchung, Beleg oder Lauf), zuständig, fällig, Stand
  und der Verlauf mit Kommentaren und Rückfragen.
- **Aktionen:** „Erledigen“, „Mir zuweisen“, „Kommentieren“ — mit jeder Rolle außer
  `betrachter`. „Beleg fehlt“ erledigt nur, wer buchen oder Buchungen freigeben darf, und
  nur mit Begründung (Belegprinzip).

Hat jemand die Aufgabe seit dem Öffnen geändert, lehnt accounti ab („Inzwischen geändert“,
409) und ändert nichts; neu laden und erneut versuchen.

## Prüfen

**Wo:** Browser, `/pruefen`; dieselbe Liste in der CLI: `accounti review`. Fachliche
Grundlagen (Vorschläge, Freigabe, Storno, Prüfregeln): [Kapitel 5](05-pruefen-und-freigeben.md).

Unter „Prüfen“ stehen **Buchungsvorschläge**, die accounti nicht sicher genug selbst
buchen wollte — aus Regelwerk, KI-Vorschlag, Beleg, Kontakt, offenen Posten,
Kreditkartenabgleich, Anlagen oder Marktplatz.

### Liste

Reiter: **Offen**, **Zurückgestellt** (mit offener Rückfrage) und **Gelernte Regeln**.
Die Tabelle zeigt Datum, Gegenpartei mit Verwendungszweck, Betrag, Vorschlag
(Soll an Haben, Steuerschlüssel), Confidence und Begründung mit Herkunft. Auf schmalen
Bildschirmen wird sie zu Karten.

1. Reiter wählen.
2. „Durcharbeiten“ (Taste `j`) öffnet den ersten Eintrag in der Arbeitsfläche; ein Klick
   auf das Datum öffnet einen bestimmten.

### Arbeitsfläche

Links der **Beleg**, rechts der **Vorschlag** mit Herkunft und Begründung, darunter die
Aktionen. „Voriger“ (`k`) und „Nächster“ (`j`) blättern.

1. **Beleg ansehen:** PDF, Bild (PNG, JPEG, TIFF seitenweise) oder E-Rechnung als lesbare
   Ansicht. „Beleg in neuem Tab öffnen“ (`b`) öffnet die Belegseite `/belege/<ID>` mit
   Angaben, Vorschau, Buchungen, Rückfragen und Download des Originals.
2. **Passt der Vorschlag:** „Freigeben“ (`f`). Die Buchung ist gebucht, der nächste
   Eintrag erscheint.
3. **Passt er nicht:** im Bereich „Korrigieren“ (`e` setzt den Fokus auf „Soll“) Soll,
   Haben und Steuerschlüssel ändern, bei Bedarf einen Grund (steht im Journal; Pflicht bei
   „ohne Steuer“), dann „Korrigieren“ (`Strg`+`Enter`). Ändert sich das Sachkonto, fragt
   accounti den Steuerschlüssel ausdrücklich ab.
4. **Unklar:** „Zurückstellen mit Rückfrage“ (`z` setzt den Fokus auf das Textfeld),
   Rückfrage schreiben, optional einen Benutzer nennen. Der Eintrag wandert unter
   „Zurückgestellt“, die Rückfrage in die Aufgaben ([Kapitel 5](05-pruefen-und-freigeben.md)).

Verletzt der Vorschlag die Prüfregel „Steuerschlüssel und Konto“, zeigt die Arbeitsfläche
die Befunde; bei einem Fehler ist „Freigeben“ gesperrt, bis Konto oder Steuerschlüssel
korrigiert sind. Liegt die Buchung in einem festgeschriebenen Monat oder abgeschlossenen
Jahr, ist keine Entscheidung möglich ([Kapitel 9](09-abschluss-und-gobd.md#periodenabschluss)).

Hat jemand anderes die Buchung inzwischen geändert, entscheidet accounti nicht über den
alten Stand, sondern zeigt die Buchung neu (Antwort 409).

### Tastenkürzel

| Taste | Wirkung |
|-------|---------|
| `j` | nächster Eintrag (in der Liste: Durcharbeiten) |
| `k` | voriger Eintrag |
| `f` | freigeben |
| `e` | korrigieren (Fokus auf Soll) |
| `r` | Regel daraus machen (an/aus) |
| `z` | zurückstellen (Fokus auf die Rückfrage) |
| `b` | Beleg in neuem Tab |
| `?` | Tastenhilfe ein- und ausblenden |
| `Strg`+`Enter` / `Esc` | im Eingabefeld: absenden / Feld verlassen |

Die Tasten wirken nur auf der Prüfseite, nie mit `Strg`/`Alt` und nie, während ein
Eingabefeld den Fokus hat. Abschalten: in der Tastenhilfe („Tastenkürzel ausschalten“) oder
unter „Mein Konto“ — gilt am Benutzer, also auf jedem Gerät.

### Korrektur → Regel

Aus einer Korrektur kann accounti eine **Regel** lernen, damit künftige Umsätze
derselben Gegenpartei gleich kontiert werden.

1. Im Bereich „Regel daraus machen“ den Haken „Künftige Umsätze in dieser Zahlungsrichtung
   so kontieren“ setzen (`r`).
2. Das **Muster** prüfen — vorgeschlagen ist der Name der Gegenpartei ohne Rechtsform (Text,
   nur ganze Wörter, 3–100 Zeichen) — und wählen, wo gesucht wird: Gegenpartei und
   Verwendungszweck, nur Gegenpartei oder nur Verwendungszweck.
3. „Regelvorschau“ zeigt, für welche Umsätze die Regel greifen würde, bisherige Kontierung
   und Beispiele. Träfe das Muster auch andere Gegenparteien, speichert accounti die Regel
   nur mit dem Haken „Regel trotzdem mit diesem Muster speichern“.
4. „Korrigieren“ — Korrektur und Regel entstehen zusammen und stehen im Journal.

Bei Buchungen aus einem Beleg heißt der Haken „Sachkonto am Kontakt lernen“. Gelernte
Regeln gelten nur in der Zahlungsrichtung des Umsatzes, haben Vorrang vor der Regeldatei
und werden nicht bearbeitet, nur deaktiviert und neu gelernt: Reiter „Gelernte Regeln“
(`/pruefen/regeln`) → Grund eintragen → „Deaktivieren“. Aus Umbuchungen zwischen eigenen
Konten entsteht keine Regel. Regeln anlegen dürfen Benutzer mit den Rechten buchen und
Regeln lernen (`buchhalter`), deaktivieren auch `verwalter`. CLI-Gegenstücke:
`accounti korrigiere … --lernen`, `accounti regeln liste|deaktivieren`
([Kapitel 4](04-bank-und-kontierung.md)).

### Freigegebene Buchungen korrigieren oder stornieren

**Wo:** Browser, `/buchungen/<ID>` (Link „Zur Buchung“ aus der Prüfung, aus der Belegseite
oder aus den gelernten Regeln).

Die Buchungsseite zeigt Original, Storno, Neubuchung und das Journal der Buchung. Eine
**freigegebene** Buchung ändert accounti nie, sondern bucht einen Storno und eine
Neubuchung (§ 146 Abs. 4 AO):

1. „Korrigieren (Storno und Neubuchung)“ oder „Stornieren“ wählen.
2. Konten und Steuerschlüssel bzw. nur den Grund eingeben (Grund Pflicht).
3. Liegt die Buchung in einem gesperrten Zeitraum, das **Datum** für Storno und Neubuchung
   eingeben — es ist dann Pflicht und nicht vorbelegt.
4. Den **frischen Code** aus der Authenticator-App eingeben und bestätigen.

## Freigaben

**Wo:** Browser, `/freigaben` (lesen dürfen alle; freigeben nur `freigeber`). CLI:
`accounti zahlung freigeben`, `accounti ustva freigeben` ([Kapitel 7](07-zahlungen-und-mahnwesen.md),
[Kapitel 8](08-steuern.md)).

Freigaben mit Außenwirkung verlangen zusätzlich zur Sitzung einen **frischen Einmalcode**
(`auth.einmalcode_bestaetigung`, Standard `true`) — eine offene Sitzung allein genügt nicht.

Jede Freigabe steht als **Karte**: Zusammenfassung oben, Einzelheiten zum Aufklappen,
Codefeld und Knopf unten — auf dem Handy wie am Schreibtisch.

### Zahlungslauf

1. Auf der Karte des Laufs prüfen: Ausführungsdatum, Anzahl, wer ihn
   angelegt hat, und jede Zahlung mit Empfänger, IBAN, Betrag und Verwendungszweck.
2. Code aus der Authenticator-App eingeben, „Zahlungslauf freigeben“.

Freigegeben wird **genau der angezeigte Inhalt**: Hat sich der Lauf seitdem geändert,
lehnt accounti ab (409); nach „Zurück“ steht der neue Stand da. Wer den Lauf angelegt
hat, gibt ihn nicht frei (außer `zahlung.ersteller_darf_freigeben: true` für Ein-Personen-Betriebe); mit
`zahlung.vier_augen: true` braucht er zwei verschiedene Freigeber. Zahlungsläufe legt die
Buchhaltung in der CLI an (`accounti zahlung vorschlag`, `accounti zahlung anlegen`).

### Umsatzsteuer-Voranmeldung

1. Jede Voranmeldung, die auf Freigabe wartet, steht als Karte da; höchstens zwei mit
   Kennziffern, Zahllast und Befunden, weitere als Zeile mit „Ansehen und freigeben“.
   „Anderer Zeitraum …“ wählt einen der letzten 24 Monate; er steht danach als erste Karte
   dieses Abschnitts. Die Befunde der Prüfregeln
   lädt jede Karte getrennt nach (bei sehr vielen Buchungen dauert das länger); ohne
   JavaScript führt „Befunde der Prüfregeln ansehen“ zu ihnen. Meldet die Karte „Befunde der
   Prüfregeln nicht geladen“, denselben Link öffnen oder die Seite neu laden. Die Befunde
   sperren die Freigabe nicht.
2. Werte und Befunde prüfen: Freigegeben wird **genau der gesehene Inhalt** (Werte-Hash im
   Formular); ändern sich die Werte vor dem Absenden, lehnt accounti ab (409) und „Zurück“
   führt auf die Karte dieses Zeitraums mit den neuen Werten.
3. Code eingeben, „Voranmeldung freigeben“.

accounti prüft Zeitraum, Werte und Befunde, bevor es den Code verbraucht; ein fachlicher
Fehler kostet keinen Code. Ändern sich die Werte erst nach der Prüfung des Codes, ist der
Code verbraucht und es entsteht keine Freigabe. Mit `elster.vier_augen: true` meldet die erste Freigabe „Erste
Freigabe von … — das Vier-Augen-Prinzip verlangt eine zweite Person.“ (legt die
Konfiguration des Servers `elster` mit `vier_augen: false` fest und schaltet ihn die
Datenbank-Version ein: „… das Vier-Augen-Prinzip (Datenbank-Version, die Konfiguration kann
es nur einschalten) verlangt eine zweite Person.“); eine zweite Person gibt dieselben Werte
mit ihrem eigenen Code frei, dieselbe Person ein zweites Mal wird
abgewiesen ([Kapitel 8](08-steuern.md#vier-augen-prinzip-für-steuermeldungen)). Die
Übermittlung an ELSTER bleibt ein eigener Schritt in der CLI. Mit Vier-Augen-Prinzip zeigt
die Karte den Stand „wartet auf eine zweite Person (freigegeben von …)“, die Fristenliste
„1 von 2 Freigaben“. Ändern sich die Werte nach
einer Freigabe, steht sie unter „Freigegeben, noch nicht übermittelt“ mit „Werte geändert —
neu freigeben“. Sperrt nach der Freigabe ein Fehler die Abgabe (etwa eine Buchung ohne
Steuerschlüssel), nennt die Karte ihn mit „Abgabe gesperrt“ statt des Befehls. Ist ein
Zeitraum schon übermittelt, sagt die Karte vor dem Codefeld, dass eine Freigabe eine
berichtigte Voranmeldung (Kz 10) erzeugt und ob sich die Zahllast geändert hat; der Knopf
heißt dann „Berichtigte Voranmeldung freigeben“. Die Dauerfristverlängerung zeigt die Seite
nur an; freigegeben wird sie in der CLI (`accounti ustva dauerfrist`).

## Mein Konto: Sprache und Darstellung

**Wo:** Browser, `/konto` (Benutzermenü → „Mein Konto“).

| Vorliebe | Werte | Wirkung |
|----------|-------|---------|
| Sprache | automatisch, Deutsch, Englisch | „automatisch“ folgt dem Browser, sonst `server.sprache` |
| Darstellung | automatisch, hell, dunkel | „automatisch“ folgt dem Gerät |
| Fachansicht | an, aus | zeigt Konten, Soll und Haben und Steuerschlüssel |
| Beträge verbergen | an, aus | blendet Beträge auf der Übersicht aus (z. B. am Empfang) |
| Tastenkürzel | an, aus | Tasten der Prüfseite |

1. Werte wählen (die Auswahl allein ändert noch nichts).
2. „Speichern“.

Die Vorlieben liegen am Benutzer in der Systemdatenbank und gelten auf jedem Gerät; ohne
Anmeldung gilt „automatisch“. Fachmeldungen aus der Buchhaltung (Prüfregeln, Begründungen)
können auch in der englischen Oberfläche deutsch bleiben.

## Handy und Tablet

Die Oberfläche passt sich der Bildschirmbreite an:

- **Breit** (ab etwa Tablet quer): Seitenleiste links, Kopfleiste oben.
- **Schmal** (Handy): schmale Kopfleiste und eine **untere Leiste** mit Übersicht, Prüfen,
  Freigaben (nur mit Freigaberecht) und **„Mehr“**. „Mehr“ (`/menue`) führt zu allen
  Bereichen mit Zählern, zum Wechsel der Gesellschaft und zu „Mein Konto“ mit Hilfe und
  Abmelden.

Tabellen werden auf schmalen Bildschirmen zu Karten; Tastenkürzel spielen dort keine Rolle.
**Freigaben unterwegs:** Auf dem Handy liegen Zusammenfassung, Codefeld und Knopf der ersten
Karte im ersten Bild; Knöpfe und Links unten auf Karten sind so breit wie die Karte und
mindestens 44 px hoch. Auf dem Handy taugt die Oberfläche für Freigaben unterwegs, Aufgaben
und einzelne Prüfentscheidungen; der Beleg öffnet sich über „Beleg in neuem Tab öffnen“. Eine eigene
Belegvorschau für das Handy mit „PDF öffnen“ und Reitern Vorschlag/Beleg ist **geplant** (P3).

## Für Betreiber: Musterseite

`/muster` (angemeldet) zeigt alle Bausteine des Design-Systems — Farben, Schrift, Knöpfe,
Status, Felder, Hinweise, Tabellen — hell und dunkel nebeneinander. Vorlage ist die
Design-Leinwand unter [`docs/design/2026-10-26-leinwand/`](../design/2026-10-26-leinwand/README.md).
Alle Stile, Symbole und Skripte liefert accounti selbst unter `/statisch` aus; nichts kommt
von fremden Servern.

## Geplant

Die folgenden Ansichten sind in Baustein 10c ([Spec](../specs/2026-10-26-oberflaeche-einrichtung.md),
[Skizzen](../specs/2026-10-26-oberflaeche-skizzen.md)) bzw. 10b Teil 2 vorgesehen und auf `main`
**noch nicht vorhanden**. Aussehen und Aufbau zeigt die Design-Leinwand
[`docs/design/2026-10-26-leinwand/`](../design/2026-10-26-leinwand/README.md).

| Paket | Ansicht | Zeichenfläche der Leinwand |
|-------|---------|----------------------------|
| P3 | Neue Prüfschlange: Ein-Klick-Freigabe, Gruppen gleicher Vorschläge, Massenfreigabe, Kontovorschläge und -suche, „Später klären“ mit Personenwahl, Belegvorschau auf dem Handy, Belege hochladen und Belegliste | `Pruefen-Liste`, `Pruefen-Arbeitsflaeche`, `Handy-Pruefen` |
| P5 (Fachkern P4) | Einstellungen im Browser unter `/einstellungen`: Firma & Steuern, Bank & Zahlungen, Benutzer & Rollen, Belege & Anbindungen, Gesellschaften, Betrieb mit Sicherungsprotokoll; Änderungen mit Bestätigung durch eine zweite Person | `Einstellungen-Firma` |
| P6 | Benutzerverwaltung: Einladung, Rollen, Sperren, API-Token, Anmeldeprotokoll, zweiter Faktor mit QR-Code | — |
| P7 | Einrichtungsassistent für den ersten Start | `Assistent-Steuern` |
| 10b Teil 2 | Auswertungen: BWA mit Vorjahr, Summen- und Saldenliste, Kontenblätter mit Absprung zum Beleg, OPOS-Auswertungen, CSV und PDF | — |
| P8–P16 (Entwurf, noch nicht freigegeben) | Bankumsätze, Belege mit paperless-ngx, Buchungen/Journal, Rechnungen, Kontakte, Anlagen; Bank und Belege auf dem Handy | `Bank-Umsaetze`, `Belege-paperless`, `Buchungen`, `Rechnungen`, `Kontakt-Detail`, `Anlagen`, `Handy-Bank`, `Handy-Belege` |

Bis dahin laufen Belegliste, Bank, Rechnungen, offene Posten, Zahlungsvorschlag,
Prüfbefunde, Periodenabschluss, Auswertungen und Einstellungen über die CLI.

## Grenzen

- Kein Hochladen von Belegen im Browser (CLI, Ordner, E-Mail, Webhook oder REST-API,
  [Kapitel 3](03-belege.md)).
- Keine Massenfreigabe; jeder Vorschlag wird einzeln entschieden.
- Keine Einrichtung, keine Benutzerverwaltung, keine Läufe, keine Auswertungen im Browser.
- Zahlungsläufe anlegen, Aufgaben anlegen, erledigte Aufgaben ansehen, die
  Dauerfristverlängerung freigeben und Meldungen übermitteln geht nur in der CLI.
- Mit sehr vielen Buchungen (Zehntausende) braucht `/freigaben` einige Sekunden (bei
  50 000 Buchungen rund 3 s), denn die Voranmeldung rechnet über alle Buchungen; die
  Befunde der Prüfregeln kommen später — die Karten laden sie nacheinander, die der ersten
  sind nach rund 12 s da, die der zweiten nach rund 24 s —, und das Freigeben
  selbst dauert rund 20 s, weil die Prüfregeln dabei laufen.
- Der Browser prüft nicht, zu welcher Systemdatenbank eine Gesellschaft gehört; das legt
  der Betreiber beim Start von `accounti serve` fest ([Betrieb](../betrieb.md#benutzer-rollen-anmeldung)).

## Häufige Fehler

| Lage oder Meldung | Ursache und Abhilfe |
|-------------------|--------------------|
| Anmeldung scheitert ohne Grund | Absichtlich ohne Angabe. Uhrzeit des Handys prüfen (TOTP braucht die richtige Zeit), sonst einen Wiederherstellungscode nehmen. |
| Anmeldung gesperrt | Nach 5 Fehlversuchen 15 Minuten warten oder auf dem Server `accounti benutzer entsperren NAME`. |
| „Gerade melden sich viele an — bitte gleich noch einmal versuchen.“ | Zu viele Anmeldungen zugleich (`server.anmeldungen_gleichzeitig`, je Prüfung 128 MiB Speicher); kurz warten. |
| „Ein Lauf schreibt gerade — bitte gleich noch einmal“ (503) | Ein Bank- oder Buchungslauf hält die Schreibsperre der Datenbank länger, als die Aktion wartet; nach wenigen Sekunden erneut versuchen. |
| „Das Formular ist abgelaufen — bitte erneut senden.“ | Die Anmeldeseite stand zu lange offen; neu laden und erneut anmelden. |
| Anmelden geht lokal ohne HTTPS nicht | Das Cookie ist `Secure`: TLS über den Proxy, oder zum Ausprobieren `server.cookie_sicher: false`. |
| Hinter dem Proxy klappt die Anmeldung nicht | `server.vertrauenswuerdige_proxies` nennt die Adresse des Proxys nicht — dann gelten dessen `X-Forwarded-*`-Angaben nicht ([Betrieb › Reverse-Proxy](../betrieb.md#reverse-proxy-mit-tls)). |
| „Diese Buchung ist nicht mehr in der Prüfung“ | Schon entschieden; Korrektur nur noch per Storno auf der Buchungsseite. |
| „Inzwischen geändert“ bei einer Freigabe (409) | Der Zahlungslauf bzw. die Voranmeldung hat sich nach dem Öffnen geändert; „Zurück“, neu prüfen und erneut freigeben. |
| „Werte geändert — neu freigeben“ | Nach der Freigabe kam eine Buchung im Zeitraum hinzu; die Voranmeldung mit den neuen Werten erneut freigeben. |
| „Inzwischen geändert“ bei einer Aufgabe (409) | Jemand hat die Aufgabe seit dem Öffnen geändert; neu laden. |
| Steuerfrist ohne „überfällig“ | Vor dem Meldeweg über accounti (erste Übermittlung bzw. Freigabe) zählt accounti keine Frist als überfällig. |
| „Freigaben“ fehlt in der Navigation | Die Rolle hat kein Freigaberecht; lesen geht über `/freigaben`. |
| Tasten wirken nicht | Fokus steht in einem Eingabefeld (`Esc`), oder Tastenkürzel sind unter „Mein Konto“ ausgeschaltet. |
| Gesellschaft fehlt im Wechsler | Keine Rolle in dieser Gesellschaft ([Kapitel 2](02-einrichtung.md#mehrere-gesellschaften)). |
| `serve` startet nicht mit Hinweis auf `accounti db upgrade` | Die Datenbank ist älter als der Code: [Kapitel 12](12-betrieb-und-sicherheit.md#upgrades). |
