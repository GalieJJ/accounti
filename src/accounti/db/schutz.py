"""Nur anfügen auch gegen rohes SQL — Trigger je Dialekt (Baustein 10c P4, D10).

``nur_anfuegen_sql(tabelle, text, dialekt, eindeutig=…)`` liefert die Anweisungen, mit
denen eine Tabelle Änderungen und Löschungen ablehnt — für ``after_create`` (der Weg
über ``init_db``) und die Migration gleich, wiederholbar:

* **SQLite:** ``BEFORE UPDATE``/``BEFORE DELETE`` mit ``RAISE(ABORT, …)``
  (``CREATE TRIGGER IF NOT EXISTS``), wie bisher ``journal`` und
  ``kontierungsgruende``. Dazu ``BEFORE INSERT`` gegen das Ersetzen: ``REPLACE INTO``
  bzw. ``INSERT OR REPLACE`` löscht bei einem Konflikt die alte Zeile, ohne den
  DELETE-Trigger auszulösen (``recursive_triggers`` ist aus, und das PRAGMA gilt nur
  für die eigene Verbindung). Der Trigger lehnt deshalb jedes Einfügen ab, das mit
  einer vorhandenen Zeile auf einem der eindeutigen Schlüssel (``eindeutig``:
  Primärschlüssel und Unique) zusammenträfe — ein gewöhnliches Anfügen geht weiter.
  ``journal`` und die übrigen älteren Tabellen haben diese Lücke noch (Plan, Grenzen).
* **PostgreSQL:** die allgemeine Funktion ``accounti_nur_anfuegen()`` (plpgsql,
  ``CREATE OR REPLACE``) mit ``BEFORE UPDATE OR DELETE … FOR EACH ROW`` und
  ``BEFORE TRUNCATE … FOR EACH STATEMENT`` (``DROP TRIGGER IF EXISTS`` vorher). Der
  Text kommt als Trigger-Argument mit; die Meldung lautet „<text> ist unveränderbar“.

Bisher schützt PostgreSQL Journal und Korrekturen nur über ORM-Sperre und Hash-Kette;
sie hier nachzurüsten ist ein eigener Schritt (Plan, Grenzen).

``nur_entscheiden_sql`` (P4b) schützt eine Tabelle mit **einem** Übergang aus „offen“
— ``einstellungsantraege``: feste Spalten, kein Löschen, kein Ersetzen; Einfügen geht.
"""

from __future__ import annotations

from collections.abc import Sequence

FUNKTION = "accounti_nur_anfuegen"

PG_FUNKTION = (
    f"CREATE OR REPLACE FUNCTION {FUNKTION}() RETURNS trigger LANGUAGE plpgsql AS $$ "
    "BEGIN RAISE EXCEPTION '% ist unveränderbar', TG_ARGV[0]; END $$"
)


def _literal(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"


def _konflikt(schluessel: Sequence[str]) -> str:
    """Bedingung „gleicher Schlüssel wie die neue Zeile“ (NULL zählt wie bei Unique
    nicht als gleich)."""
    teile = [f"{spalte} = NEW.{spalte}" for spalte in schluessel]
    return teile[0] if len(teile) == 1 else "(" + " AND ".join(teile) + ")"


def nur_anfuegen_sql(
    tabelle: str, text: str, dialekt: str, *, eindeutig: Sequence[Sequence[str]]
) -> list[str]:
    """Anweisungen für „nur anfügen“ an ``tabelle`` (andere Dialekte: keine).
    ``eindeutig``: jeder eindeutige Schlüssel der Tabelle als Spaltenfolge — unter
    SQLite die Bedingung des Triggers gegen das Ersetzen."""
    if dialekt == "sqlite":
        meldung = _literal(f"{text} ist unveränderbar")
        konflikt = " OR ".join(_konflikt(s) for s in eindeutig)
        return [
            *(
                f"CREATE TRIGGER IF NOT EXISTS {tabelle}_kein_{aktion.lower()} BEFORE "
                f"{aktion} ON {tabelle} BEGIN SELECT RAISE(ABORT, {meldung}); END"
                for aktion in ("UPDATE", "DELETE")
            ),
            f"CREATE TRIGGER IF NOT EXISTS {tabelle}_kein_ersetzen BEFORE INSERT ON "
            f"{tabelle} WHEN EXISTS (SELECT 1 FROM {tabelle} WHERE {konflikt}) "
            f"BEGIN SELECT RAISE(ABORT, {meldung}); END",
        ]
    if dialekt == "postgresql":
        argument = _literal(text)
        return [
            PG_FUNKTION,
            f"DROP TRIGGER IF EXISTS {tabelle}_nur_anfuegen ON {tabelle}",
            f"CREATE TRIGGER {tabelle}_nur_anfuegen BEFORE UPDATE OR DELETE ON "
            f"{tabelle} FOR EACH ROW EXECUTE FUNCTION {FUNKTION}({argument})",
            f"DROP TRIGGER IF EXISTS {tabelle}_nicht_leeren ON {tabelle}",
            f"CREATE TRIGGER {tabelle}_nicht_leeren BEFORE TRUNCATE ON {tabelle} "
            f"FOR EACH STATEMENT EXECUTE FUNCTION {FUNKTION}({argument})",
        ]
    return []


def entferne_sql(tabelle: str, dialekt: str) -> list[str]:
    """Die Trigger von ``nur_anfuegen_sql`` wieder entfernen (Downgrade). Die
    PostgreSQL-Funktion bleibt, solange sie ein anderer Trigger nutzt."""
    if dialekt == "sqlite":
        return [
            f"DROP TRIGGER IF EXISTS {tabelle}_kein_{aktion}"
            for aktion in ("update", "delete", "ersetzen")
        ]
    if dialekt == "postgresql":
        return [
            f"DROP TRIGGER IF EXISTS {tabelle}_nur_anfuegen ON {tabelle}",
            f"DROP TRIGGER IF EXISTS {tabelle}_nicht_leeren ON {tabelle}",
        ]
    return []


# --- Nur entscheiden: ein Übergang aus „offen“ (einstellungsantraege, P4b) ----------

ENTSCHEIDEN_FUNKTION = "accounti_einstellungsantrag"


def _nur_entscheiden_pg(fest: Sequence[str], offen: str, ende: Sequence[str]) -> str:
    neu = ", ".join(f"NEW.{s}" for s in fest)
    alt = ", ".join(f"OLD.{s}" for s in fest)
    ziele = ", ".join(_literal(s) for s in ende)
    return (
        f"CREATE OR REPLACE FUNCTION {ENTSCHEIDEN_FUNKTION}() RETURNS trigger "
        "LANGUAGE plpgsql AS $$ BEGIN "
        f"IF TG_OP = 'UPDATE' THEN IF OLD.status = {_literal(offen)} "
        f"AND NEW.status IN ({ziele}) "
        f"AND ROW({neu}) IS NOT DISTINCT FROM ROW({alt}) THEN RETURN NEW; END IF; "
        "RAISE EXCEPTION '% ändert sich nur einmal: aus „offen“ in einen Status, nur "
        "Status und Entscheidung', TG_ARGV[0]; END IF; "
        "RAISE EXCEPTION '% ist unlöschbar', TG_ARGV[0]; END $$"
    )


def nur_entscheiden_sql(
    tabelle: str,
    text: str,
    dialekt: str,
    *,
    fest: Sequence[str],
    offen: str,
    ende: Sequence[str],
) -> list[str]:
    """Anweisungen für eine Tabelle, deren Zeilen sich **einmal** ändern: aus dem
    Status ``offen`` in einen aus ``ende``, die Spalten ``fest`` (samt ``id``) dabei
    unverändert; nie gelöscht, nie ersetzt (andere Dialekte: keine). Für
    ``after_create`` und die Migration gleich, wiederholbar.

    * **SQLite:** ``BEFORE UPDATE`` mit Bedingung, ``BEFORE DELETE`` und ``BEFORE
      INSERT`` gegen das Ersetzen über ``id`` (wie ``nur_anfuegen_sql``).
    * **PostgreSQL:** Funktion ``accounti_einstellungsantrag()`` (die Spalten stehen
      darin) für UPDATE/DELETE je Zeile und TRUNCATE. ``ON CONFLICT … DO UPDATE``
      und ``MERGE`` laufen über dieselben Trigger.
    Einfügen bleibt erlaubt (anlegen; eine Sicherung einspielen)."""
    if dialekt == "sqlite":
        aendern = _literal(
            f"{text} ändert sich nur einmal: aus „offen“ in einen Status, nur Status "
            "und Entscheidung"
        )
        loeschen = _literal(f"{text} ist unlöschbar")
        ziele = ", ".join(_literal(s) for s in ende)
        bedingung = " OR ".join(
            [
                f"OLD.status IS NOT {_literal(offen)}",
                "NEW.status IS NULL",
                f"NEW.status NOT IN ({ziele})",
                *(f"NEW.{s} IS NOT OLD.{s}" for s in fest),
            ]
        )
        return [
            f"CREATE TRIGGER IF NOT EXISTS {tabelle}_nur_entscheiden BEFORE UPDATE ON "
            f"{tabelle} WHEN {bedingung} BEGIN SELECT RAISE(ABORT, {aendern}); END",
            f"CREATE TRIGGER IF NOT EXISTS {tabelle}_nie_loeschen BEFORE DELETE ON "
            f"{tabelle} BEGIN SELECT RAISE(ABORT, {loeschen}); END",
            f"CREATE TRIGGER IF NOT EXISTS {tabelle}_kein_ersetzen BEFORE INSERT ON "
            f"{tabelle} WHEN EXISTS (SELECT 1 FROM {tabelle} WHERE id = NEW.id) "
            f"BEGIN SELECT RAISE(ABORT, {loeschen}); END",
        ]
    if dialekt == "postgresql":
        argument = _literal(text)
        return [
            _nur_entscheiden_pg(fest, offen, ende),
            f"DROP TRIGGER IF EXISTS {tabelle}_nur_entscheiden ON {tabelle}",
            f"CREATE TRIGGER {tabelle}_nur_entscheiden BEFORE UPDATE OR DELETE ON "
            f"{tabelle} FOR EACH ROW EXECUTE FUNCTION "
            f"{ENTSCHEIDEN_FUNKTION}({argument})",
            f"DROP TRIGGER IF EXISTS {tabelle}_nicht_leeren ON {tabelle}",
            f"CREATE TRIGGER {tabelle}_nicht_leeren BEFORE TRUNCATE ON {tabelle} "
            f"FOR EACH STATEMENT EXECUTE FUNCTION {ENTSCHEIDEN_FUNKTION}({argument})",
        ]
    return []


def entferne_entscheiden_sql(tabelle: str, dialekt: str) -> list[str]:
    """Die Trigger von ``nur_entscheiden_sql`` (und unter PostgreSQL ihre Funktion)
    wieder entfernen (Downgrade)."""
    if dialekt == "sqlite":
        return [
            f"DROP TRIGGER IF EXISTS {tabelle}_{name}"
            for name in ("nur_entscheiden", "nie_loeschen", "kein_ersetzen")
        ]
    if dialekt == "postgresql":
        return [
            f"DROP TRIGGER IF EXISTS {tabelle}_nur_entscheiden ON {tabelle}",
            f"DROP TRIGGER IF EXISTS {tabelle}_nicht_leeren ON {tabelle}",
            f"DROP FUNCTION IF EXISTS {ENTSCHEIDEN_FUNKTION}()",
        ]
    return []
