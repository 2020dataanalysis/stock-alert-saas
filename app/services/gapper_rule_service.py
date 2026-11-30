from datetime import datetime, UTC
from math import isfinite

from app.storage.sqlite_store import market_db_connection


def create_gapper_rule(
    symbol="*",
    direction="both",
    threshold=3.0,
    is_active=True,
    auto_disable_on_trigger=False,
    notify_email=True,
    notify_ha=False,
):
    symbol = symbol.strip().upper()
    direction = direction.strip().lower()
    threshold = float(threshold)

    if not symbol:
        raise ValueError("Stock symbol is required.")

    if direction not in {"up", "down", "both"}:
        raise ValueError("Invalid gap direction.")

    if not isfinite(threshold) or threshold <= 0:
        raise ValueError(
            "Gap percentage must be positive and finite."
        )

    now = datetime.now(UTC).isoformat()

    with market_db_connection() as conn:
        cursor = conn.execute("""
            INSERT INTO alert_rules (
                symbol,
                rule_type,
                direction,
                metric,
                operator,
                threshold,
                is_active,
                auto_disable_on_trigger,
                auto_generated,
                notify_email,
                notify_ha,
                created_at,
                updated_at
            )
            VALUES (
                ?, 'premarket_gap', ?,
                'gap_pct', '>=', ?,
                ?, ?, 0, ?, ?, ?, ?
            )
        """, (
            symbol,
            direction,
            threshold,
            int(is_active),
            int(auto_disable_on_trigger),
            int(notify_email),
            int(notify_ha),
            now,
            now,
        ))

        return cursor.lastrowid
