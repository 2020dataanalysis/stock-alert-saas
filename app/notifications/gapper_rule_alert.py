from dataclasses import replace

from app.storage.sqlite_store import save_alert

from app.services.alert_rule_service import (
    get_active_alert_rules,
)
from app.services.gapper_trigger_service import (
    reserve_gapper_trigger,
)
from app.signals.gapper_rule_engine import (
    evaluate_gapper_rule,
)
from app.notifications.gap_alert import (
    build_premarket_gap_event,
)
from app.notifications.dispatcher import (
    NotificationDispatcher,
)


def process_gapper_rules(quote, dispatcher=None):
    results = []

    for rule in get_active_alert_rules():
        trigger = evaluate_gapper_rule(rule, quote)

        if trigger is None:
            continue

        event = build_premarket_gap_event(
            quote,
            minimum_gap_pct=rule["threshold"],
        )

        if event is None:
            continue

        if not reserve_gapper_trigger(trigger, quote):
            continue

        event = replace(
            event,
            details={
                **event.details,
                "rule_id": trigger["rule_id"],
                "notify_email": trigger["notify_email"],
                "notify_ha": trigger["notify_ha"],
            },
        )

        save_alert({
            "timestamp": event.occurred_at,
            "symbol": event.symbol,
            "type": event.alert_type,
            "price_change_pct": trigger["gap_pct"],
            "volume_change_pct": None,
            "oldest_price": quote.get("previous_close"),
            "newest_price": quote.get("last"),
            "oldest_volume": None,
            "newest_volume": quote.get("volume"),
        })

        if dispatcher is None:
            dispatcher = NotificationDispatcher()

        delivery = dispatcher.dispatch(event)

        results.append({
            "rule_id": trigger["rule_id"],
            "symbol": trigger["symbol"],
            "gap_pct": trigger["gap_pct"],
            "delivery": delivery,
        })

    return results
