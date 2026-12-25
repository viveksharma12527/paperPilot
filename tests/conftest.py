import os

import psycopg
import pytest

from paperpilot.store import connect

TEST_DATABASE = "postgresql://localhost:5433/paperpilot_test"  # emptied before every test


@pytest.fixture
def conn():
    try:
        conn = connect(TEST_DATABASE)
    except psycopg.OperationalError:
        if os.environ.get("CI"):
            raise  # on GitHub, a missing database must fail, not hide the tests
        pytest.skip("PostgreSQL is not running on port 5433")
    with conn:
        conn.execute("TRUNCATE papers, conversations CASCADE")
        yield conn
