from datetime import datetime, UTC
from zoneinfo import ZoneInfo

from app.storage.sqlite_store import market_db_connection


PACIFIC = ZoneInfo("America/Los_Angeles")


def reserve_gapper_trigger(trigger, quote, now=None):
    now = now or datetime.now(UTC)

    triggered_at = now.isoformat()
    trade_date = now.astimezone(PACIFIC).date().isoformat()

    rule_id = trigger["rule_id"]
    symbol = trigger["symbol"].upper()

    with market_db_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")

        cursor = conn.execute("""
            INSERT INTO gapper_rule_triggers (
                rule_id,
                symbol,
                trade_date,
                triggered_at,
                gap_pct
            )
            SELECT ?, ?, ?, ?, ?
            FROM alert_rules
            WHERE id = ?
                AND rule_type = 'premarket_gap'
                AND is_active = 1
                AND auto_generated = 0
                AND symbol IN ('*', ?)
            ON CONFLICT (
                rule_id,
                symbol,
                trade_date
            ) DO NOTHING
        """, (
            rule_id,
            symbol,
            trade_date,
            triggered_at,
            trigger["gap_pct"],
            rule_id,
            symbol,
        ))

        if cursor.rowcount != 1:
            return False

        conn.execute("""
            UPDATE alert_rules
            SET
                trigger_count = trigger_count + 1,
                last_triggered_at = ?,
                last_triggered_price = ?,
                last_triggered_quote_time = ?,
                updated_at = ?,
                is_active = CASE
                    WHEN auto_disable_on_trigger = 1
                    THEN 0
                    ELSE is_active
                END
            WHERE id = ?
        """, (
            triggered_at,
            quote.get("last"),
            quote.get("timestamp"),
            triggered_at,
            rule_id,
        ))

        return True
