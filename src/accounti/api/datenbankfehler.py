"""Datenbankfehler einordnen: gesperrt (503) oder ohne Antwort (Zähler, D14)."""

from __future__ import annotations

from sqlalchemy.exc import DBAPIError, OperationalError


def datenbank_beschaeftigt(fehler: OperationalError) -> bool:
    """SQLite „database is locked“/„busy“, PostgreSQL Sperr-Zeitüberschreitung."""
    text_ = str(getattr(fehler, "orig", fehler)).lower()
    code = getattr(getattr(fehler, "orig", None), "sqlstate", None)
    return (
        "database is locked" in text_
        or "database is busy" in text_
        or "lock timeout" in text_
        or code in ("55P03", "40P01")
    )


def antwortet_nicht(fehler: BaseException) -> bool:
    """Hat die Datenbank selbst nicht geantwortet — gesperrt, Zeitlimit der Anweisung
    (57014) oder keine Verbindung? Dann wartete jeder weitere Zähler genauso lange
    vergeblich (Gesamtprüfung P2, SI-7). Ein Fehler der Anweisung (Tabelle fehlt)
    zählt nicht dazu."""
    if not isinstance(fehler, DBAPIError):
        return False
    if fehler.connection_invalidated:
        return True
    if not isinstance(fehler, OperationalError):
        return False
    code = getattr(fehler.orig, "sqlstate", "")  # sqlite3 kennt keinen
    # psycopg ohne Code: der Server war nicht zu erreichen; 08…: Verbindung verloren,
    # 57…: Zeitlimit, Server fährt herunter
    return code is None or code[:2] in ("08", "57") or datenbank_beschaeftigt(fehler)
