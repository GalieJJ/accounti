"""add trigger einstellungsantraege (Baustein 10c P4b: Anträge gegen rohes SQL)

Revision ID: 7741b6c9930b
Revises: 83dfa5750c7f
Create Date: 2026-12-17 12:00:00.000000

``einstellungsantraege`` (seit ``83dfa5750c7f``) bekommt Trigger: Ein Antrag ändert
sich nur einmal — aus „offen“ in einen der anderen Status, dabei nur Status und
Entscheidungsfelder —, wird nie gelöscht und nie ersetzt. Unter SQLite ``BEFORE
UPDATE`` (mit Bedingung), ``BEFORE DELETE`` und ``BEFORE INSERT`` gegen ``REPLACE``;
unter PostgreSQL die Funktion ``accounti_einstellungsantrag()`` für UPDATE/DELETE je
Zeile und TRUNCATE (``db/schutz.py``, dieselben Anweisungen wie ``after_create``,
wiederholbar). Bisher schützten nur ORM und ``db.GESCHUETZT``; ``inhalt_hash`` deckt
nur ``aenderungen``, nicht Antragsteller, Recht, Kontrolle und Frist.

Nur Trigger, keine Tabellen oder Spalten: ``db upgrade`` erkennt den Schritt an den
Tabellen mit Trigger (``upgrade._merkmale``). Das Downgrade entfernt nur die Trigger
(und die Funktion) — die Anträge bleiben, es geht deshalb auch mit Zeilen.
"""
from typing import Sequence, Union

from alembic import op

from accounti.db.schutz import entferne_entscheiden_sql, nur_entscheiden_sql


# revision identifiers, used by Alembic.
revision: str = '7741b6c9930b'
down_revision: Union[str, Sequence[str], None] = '83dfa5750c7f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# wie tabellen_einstellungen (ANTRAG_TRIGGER_TEXT, ANTRAG_FEST, ANTRAGSSTATUS) — eine
# Migration hängt nicht an späterem Code (Test gleicht sie ab)
TRIGGER_TEXT = 'Der Einstellungsantrag'
FEST = (
    'id',
    'aenderungen',
    'inhalt_hash',
    'grund',
    'antragsteller',
    'erstellt_am',
    'gueltig_bis',
    'kontrolle',
    'recht',
    'felder',
)
OFFEN = 'offen'
ENDE = ('bestaetigt', 'abgelehnt', 'abgelaufen', 'veraltet')


def upgrade() -> None:
    """Upgrade schema."""
    for sql in nur_entscheiden_sql(
        'einstellungsantraege',
        TRIGGER_TEXT,
        op.get_bind().dialect.name,
        fest=FEST,
        offen=OFFEN,
        ende=ENDE,
    ):
        op.execute(sql)


def downgrade() -> None:
    """Downgrade schema."""
    for sql in entferne_entscheiden_sql(
        'einstellungsantraege', op.get_bind().dialect.name
    ):
        op.execute(sql)
