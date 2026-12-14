"""Shared fixtures. Tests marked `db` skip unless PostGIS is reachable (LOTCHECK_DB_URL) and loaded."""

import pytest

from lotcheck.pipeline.db import connect, db_available


def _loaded() -> bool:
    if not db_available():
        return False
    try:
        with connect() as c:
            return c.execute("SELECT to_regclass('lc.lot_facts') IS NOT NULL").fetchone()[0]
    except Exception:
        return False


DB_READY = _loaded()


def pytest_collection_modifyitems(config, items):
    if DB_READY:
        return
    skip = pytest.mark.skip(reason="PostGIS not reachable or not loaded (run docker compose up -d && "
                                   "uv run python -m lotcheck.pipeline load)")
    for item in items:
        if "db" in item.keywords:
            item.add_marker(skip)


@pytest.fixture(scope="session")
def db_conn():
    with connect() as c:
        yield c
