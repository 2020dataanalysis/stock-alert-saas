import sqlite3
from contextlib import contextmanager
from datetime import datetime, UTC, timedelta

import pytest

from app.storage import sqlite_store
from app.services import gapper_rule_service
from app.services import gapper_trigger_service


NOW = datetime(2026, 11, 30, 14, 0, tzinfo=UTC)


@pytest.fixture
def database(tmp_path, monkeypatch):
    path = tmp_path / "market_test.db"

    monkeypatch.setattr(sqlite_store, "DB_PATH", path)
    monkeypatch.setattr(
        sqlite_store,
        "init_log_db",
        lambda: None,
    )

    @contextmanager
    def connection():
        conn = sqlite3.connect(path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")

        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    for module in (
        gapper_rule_service,
        gapper_trigger_service,
    ):
        monkeypatch.setattr(
            module,
            "market_db_connection",
            connection,
        )

    sqlite_store.init_db()

    return connection


def create_rule(**kwargs):
    return gapper_rule_service.create_gapper_rule(
        **kwargs
    )


def reserve(rule_id, symbol="NVDA", now=NOW):
    return gapper_trigger_service.reserve_gapper_trigger(
        trigger={
            "rule_id": rule_id,
            "symbol": symbol,
            "gap_pct": 3.5,
        },
        quote={
            "symbol": symbol,
            "last": 103.5,
            "timestamp": now.isoformat(),
        },
        now=now,
    )


def read_rule(database, rule_id):
    with database() as conn:
        return dict(conn.execute(
            "SELECT * FROM alert_rules WHERE id = ?",
            (rule_id,),
        ).fetchone())


def count_triggers(database):
    with database() as conn:
        return conn.execute(
            "SELECT COUNT(*) FROM gapper_rule_triggers"
        ).fetchone()[0]


def test_first_trigger(database):
    rule_id = create_rule()

    assert reserve(rule_id) is True
    assert count_triggers(database) == 1

    rule = read_rule(database, rule_id)

    assert rule["trigger_count"] == 1
    assert rule["last_triggered_at"] == NOW.isoformat()
    assert rule["last_triggered_price"] == 103.5
    assert rule["last_triggered_quote_time"] == NOW.isoformat()
    assert rule["is_active"] == 1


def test_duplicate_trigger(database):
    rule_id = create_rule()

    assert reserve(rule_id) is True

    assert reserve(
        rule_id,
        now=NOW + timedelta(minutes=5),
    ) is False

    assert count_triggers(database) == 1
    assert read_rule(database, rule_id)["trigger_count"] == 1


def test_duplicate_survives_initialization(database):
    rule_id = create_rule()

    assert reserve(rule_id) is True

    sqlite_store.init_db()

    assert reserve(rule_id) is False
    assert count_triggers(database) == 1


def test_different_symbols(database):
    rule_id = create_rule()

    assert reserve(rule_id, "NVDA") is True
    assert reserve(rule_id, "AAPL") is True

    assert count_triggers(database) == 2
    assert read_rule(database, rule_id)["trigger_count"] == 2


def test_next_trading_date(database):
    rule_id = create_rule()

    assert reserve(rule_id) is True

    assert reserve(
        rule_id,
        now=NOW + timedelta(days=1),
    ) is True

    assert count_triggers(database) == 2


def test_independent_rules(database):
    first = create_rule()
    second = create_rule()

    assert reserve(first) is True
    assert reserve(second) is True

    assert count_triggers(database) == 2


def test_inactive_rule(database):
    rule_id = create_rule(is_active=False)

    assert reserve(rule_id) is False
    assert count_triggers(database) == 0


def test_deleted_rule(database):
    rule_id = create_rule()

    with database() as conn:
        conn.execute(
            "DELETE FROM alert_rules WHERE id = ?",
            (rule_id,),
        )

    assert reserve(rule_id) is False
    assert count_triggers(database) == 0


def test_automatic_rule_rejected(database):
    rule_id = create_rule()

    with database() as conn:
        conn.execute("""
            UPDATE alert_rules
            SET auto_generated = 1
            WHERE id = ?
        """, (rule_id,))

    assert reserve(rule_id) is False
    assert count_triggers(database) == 0


def test_wrong_rule_type(database):
    rule_id = create_rule()

    with database() as conn:
        conn.execute("""
            UPDATE alert_rules
            SET rule_type = 'threshold'
            WHERE id = ?
        """, (rule_id,))

    assert reserve(rule_id) is False


def test_specific_symbol(database):
    rule_id = create_rule(symbol="NVDA")

    assert reserve(rule_id, "AAPL") is False
    assert reserve(rule_id, "NVDA") is True

    assert count_triggers(database) == 1


def test_auto_disable(database):
    rule_id = create_rule(
        auto_disable_on_trigger=True,
    )

    assert reserve(rule_id, "NVDA") is True
    assert reserve(rule_id, "AAPL") is False

    assert reserve(
        rule_id,
        now=NOW + timedelta(days=1),
    ) is False

    rule = read_rule(database, rule_id)

    assert rule["is_active"] == 0
    assert rule["trigger_count"] == 1
    assert count_triggers(database) == 1


def test_cascade_delete(database):
    rule_id = create_rule()

    assert reserve(rule_id) is True

    with database() as conn:
        conn.execute(
            "DELETE FROM alert_rules WHERE id = ?",
            (rule_id,),
        )

    assert count_triggers(database) == 0


def test_pacific_trading_date(database):
    rule_id = create_rule()

    first = datetime(
        2026, 11, 30, 23, 59, tzinfo=UTC
    )

    second = first + timedelta(minutes=2)

    assert reserve(rule_id, now=first) is True
    assert reserve(rule_id, now=second) is False

    with database() as conn:
        row = conn.execute("""
            SELECT trade_date
            FROM gapper_rule_triggers
        """).fetchone()

    assert row["trade_date"] == "2026-11-30"
