import sqlite3
from contextlib import contextmanager

import pytest

from app.storage import sqlite_store
from app.services import gapper_rule_service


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

        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    monkeypatch.setattr(
        gapper_rule_service,
        "market_db_connection",
        connection,
    )

    sqlite_store.init_db()

    return connection


def read_rule(database, rule_id):
    with database() as conn:
        return dict(conn.execute(
            "SELECT * FROM alert_rules WHERE id = ?",
            (rule_id,),
        ).fetchone())


def test_default_gapper_rule(database):
    rule_id = gapper_rule_service.create_gapper_rule()
    rule = read_rule(database, rule_id)

    assert rule["symbol"] == "*"
    assert rule["rule_type"] == "premarket_gap"
    assert rule["direction"] == "both"
    assert rule["metric"] == "gap_pct"
    assert rule["operator"] == ">="
    assert rule["threshold"] == 3.0
    assert rule["is_active"] == 1
    assert rule["auto_generated"] == 0
    assert rule["auto_disable_on_trigger"] == 0
    assert rule["notify_email"] == 1
    assert rule["notify_ha"] == 0
    assert rule["trigger_count"] == 0


@pytest.mark.parametrize(
    "direction",
    ["up", "down", "both"],
)
def test_custom_gapper_rule(database, direction):
    rule_id = gapper_rule_service.create_gapper_rule(
        symbol=" nvda ",
        direction=direction,
        threshold=5.5,
        is_active=False,
        auto_disable_on_trigger=True,
        notify_email=False,
        notify_ha=True,
    )

    rule = read_rule(database, rule_id)

    assert rule["symbol"] == "NVDA"
    assert rule["direction"] == direction
    assert rule["threshold"] == 5.5
    assert rule["is_active"] == 0
    assert rule["auto_disable_on_trigger"] == 1
    assert rule["notify_email"] == 0
    assert rule["notify_ha"] == 1
    assert rule["auto_generated"] == 0


@pytest.mark.parametrize(
    "email,ha",
    [
        (False, False),
        (True, False),
        (False, True),
        (True, True),
    ],
)
def test_notification_channels(database, email, ha):
    rule_id = gapper_rule_service.create_gapper_rule(
        notify_email=email,
        notify_ha=ha,
    )

    rule = read_rule(database, rule_id)

    assert rule["notify_email"] == int(email)
    assert rule["notify_ha"] == int(ha)


@pytest.mark.parametrize(
    "threshold",
    [0, -3, float("nan"), float("inf"), float("-inf")],
)
def test_invalid_threshold(database, threshold):
    with pytest.raises(ValueError):
        gapper_rule_service.create_gapper_rule(
            threshold=threshold,
        )


@pytest.mark.parametrize("symbol", ["", "   "])
def test_invalid_symbol(database, symbol):
    with pytest.raises(ValueError):
        gapper_rule_service.create_gapper_rule(
            symbol=symbol,
        )


def test_invalid_direction(database):
    with pytest.raises(ValueError):
        gapper_rule_service.create_gapper_rule(
            direction="invalid",
        )
