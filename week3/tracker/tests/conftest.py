"""Shared pytest fixtures. pytest loads this file automatically."""

import os
from datetime import date

import pytest

# Draw charts off-screen during tests: Matplotlib's "Agg" backend can only
# draw to memory or files, so no test can ever open a window. This must be
# set before anything imports Matplotlib, and conftest.py is loaded first.
os.environ["MPLBACKEND"] = "Agg"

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
