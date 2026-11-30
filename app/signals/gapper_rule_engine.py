from math import isfinite

from app.notifications.gap_alert import calculate_gap_pct


def evaluate_gapper_rule(rule, quote):
    if rule["rule_type"] != "premarket_gap":
        return None

    if not rule["is_active"]:
        return None

    if rule["auto_generated"]:
        return None

    symbol = str(quote.get("symbol", "")).strip().upper()

    if not symbol:
        return None

    if rule["symbol"] not in {"*", symbol}:
        return None

    gap_pct = calculate_gap_pct(
        quote.get("last"),
        quote.get("previous_close"),
    )

    if gap_pct is None or not isfinite(gap_pct):
        return None

    if gap_pct == 0:
        return None

    if abs(gap_pct) < rule["threshold"]:
        return None

    direction = "up" if gap_pct > 0 else "down"

    if rule["direction"] not in {"both", direction}:
        return None

    return {
        "symbol": symbol,
        "type": "premarket_gap",
        "rule_id": rule["id"],
        "gap_pct": gap_pct,
        "gap_direction": direction,
        "notify_email": bool(rule["notify_email"]),
        "notify_ha": bool(rule["notify_ha"]),
        "auto_disable_on_trigger": bool(
            rule["auto_disable_on_trigger"]
        ),
    }
