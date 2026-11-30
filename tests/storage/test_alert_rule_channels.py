import sqlite3
from contextlib import contextmanager

import pytest

from app.storage import sqlite_store
from app.services import alert_rule_service


@pytest.fixture
def rule_database(tmp_path, monkeypatch):
    db_path = tmp_path / "market_data.db"

    monkeypatch.setattr(
        sqlite_store, "DB_PATH", db_path
    )

    monkeypatch.setattr(
        sqlite_store,
        "init_log_db",
        lambda: None,
    )

    @contextmanager
    def test_connection():
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row

        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    monkeypatch.setattr(
        alert_rule_service,
        "market_db_connection",
        test_connection,
    )

    monkeypatch.setattr(
        alert_rule_service,
        "get_row_connection",
        test_connection,
    )

    sqlite_store.init_db()

    return db_path


CHANNEL_COMBINATIONS = [
    (False, False),
    (True, False),
    (False, True),
    (True, True),
]


@pytest.mark.parametrize(
    "notify_email,notify_ha",
    CHANNEL_COMBINATIONS,
)
def test_threshold_channels(
    rule_database,
    notify_email,
    notify_ha,
):
    alert_rule_service.create_alert_rule(
        symbol="NVDA",
        metric="last",
        operator=">",
        threshold=100,
        notify_email=notify_email,
        notify_ha=notify_ha,
    )

    rules = alert_rule_service.get_alert_rules()

    assert len(rules) == 1

    rule = rules[0]

    assert rule["rule_type"] == "threshold"
    assert rule["notify_email"] == int(notify_email)
    assert rule["notify_ha"] == int(notify_ha)
    assert rule["auto_generated"] == 0


@pytest.mark.parametrize(
    "notify_email,notify_ha",
    CHANNEL_COMBINATIONS,
)
@pytest.mark.parametrize(
    "direction",
    ["up", "down"],
)
def test_whale_channels(
    rule_database,
    notify_email,
    notify_ha,
    direction,
):
    alert_rule_service.create_whale_rule(
        symbol="NVDA",
        direction=direction,
        price_change_pct=1.0,
        volume_change_pct=20,
        window_size=5,
        notify_email=notify_email,
        notify_ha=notify_ha,
    )

    rules = alert_rule_service.get_alert_rules()

    assert len(rules) == 1

    rule = rules[0]

    expected_type = (
        "whale_spike"
        if direction == "up"
        else "whale_drop"
    )

    assert rule["rule_type"] == expected_type
    assert rule["notify_email"] == int(notify_email)
    assert rule["notify_ha"] == int(notify_ha)
    assert rule["auto_generated"] == 0


def test_backward_compatible_defaults(rule_database):
    alert_rule_service.create_alert_rule(
        symbol="AAPL",
        metric="last",
        operator=">",
        threshold=200,
    )

    rule = alert_rule_service.get_alert_rules()[0]

    assert rule["notify_email"] == 0
    assert rule["notify_ha"] == 1


def test_legacy_database_migration(
    rule_database,
):
    with sqlite3.connect(rule_database) as conn:
        conn.execute(
            "ALTER TABLE alert_rules DROP COLUMN notify_email"
        )
        conn.execute(
            "ALTER TABLE alert_rules DROP COLUMN notify_ha"
        )

        conn.execute("""
            INSERT INTO alert_rules (
                symbol,
                metric,
                operator,
                threshold,
                created_at,
                updated_at
            )
            VALUES (
                'AAPL', 'last', '>', 200,
                '2026-11-30', '2026-11-30'
            )
        """)

    sqlite_store.init_db()
    sqlite_store.init_db()

    rules = alert_rule_service.get_alert_rules()

    assert len(rules) == 1
    assert rules[0]["symbol"] == "AAPL"
    assert rules[0]["notify_email"] == 0
    assert rules[0]["notify_ha"] == 1
