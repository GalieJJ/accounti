"""Gemeinsame Test-Einstellungen."""

import importlib.util
import os

import pytest

from tests.pg_hilfe import pg_datenbank  # noqa: F401 - Fixture (ACCOUNTI_TEST_PG)

# FinTS ist ein Zusatzpaket (`pip install "accounti[fints]"`): ohne python-fints
# entfallen die Tests, die das Paket selbst brauchen.
collect_ignore = []
if importlib.util.find_spec("fints") is None:
    collect_ignore += [
        "test_bank_fints.py",
        "test_bank_fints_testbank.py",
        "test_cli_fints.py",
    ]


def pytest_collection_modifyitems(config, items):  # noqa: ANN001, ANN201
    """Lasttests (Marker ``last``, Plan P2, D26) nur mit ``ACCOUNTI_TEST_LAST=1`` —
    CI ruft ``pytest`` ohne ``-m`` auf, der Marker allein reicht nicht."""
    if os.environ.get("ACCOUNTI_TEST_LAST") == "1":
        return
    ueberspringen = pytest.mark.skip(reason="Lasttest: nur mit ACCOUNTI_TEST_LAST=1")
    for item in items:
        if item.get_closest_marker("last") is not None:
            item.add_marker(ueberspringen)
