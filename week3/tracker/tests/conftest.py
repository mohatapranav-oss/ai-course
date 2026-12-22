"""Shared pytest fixtures. pytest loads this file automatically."""

from datetime import date

import pytest

import database

# A fixed "today" so no test depends on the real date. (A Tuesday.)
TODAY = date(2026, 12, 22)


@pytest.fixture
def connection():
    """A fresh in-memory database with tables created; closed after the test."""
    conn = database.connect(":memory:")
    database.create_tables(conn)
    yield conn
    conn.close()


@pytest.fixture
def today() -> date:
    """The fixed date tests use as today."""
    return TODAY
