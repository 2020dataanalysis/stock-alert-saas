from unittest.mock import patch

import pytest

from app.signals.typed_rule_engine import (
    evaluate_typed_rules,
)


@pytest.mark.parametrize(
    "notify_email,notify_ha",
    [
        (False, False),
        (True, False),
        (False, True),
        (True, True),
    ],
)
def test_triggered_alert_preserves_channels(
    notify_email,
    notify_ha,
):
    rule = {
        "id": 1,
        "symbol": "NVDA",
        "rule_type": "threshold",
        "metric": "last",
        "operator": ">",
        "threshold": 100,
        "is_active": 1,
        "auto_generated": 0,
        "auto_disable_on_trigger": 0,
        "last_triggered_at": None,
        "cooldown_seconds": 0,
        "notify_email": int(notify_email),
        "notify_ha": int(notify_ha),
    }

    quote = {
        "symbol": "NVDA",
        "last": 110,
        "timestamp": "2026-11-30T14:00:00+00:00",
    }

    with (
        patch(
            "app.signals.typed_rule_engine.get_active_alert_rules",
            return_value=[rule],
        ),
        patch(
            "app.signals.typed_rule_engine.mark_rule_triggered"
        ),
    ):
        alerts = evaluate_typed_rules(quote)

    assert len(alerts) == 1
    assert alerts[0]["rule_id"] == 1
    assert alerts[0]["notify_email"] is notify_email
    assert alerts[0]["notify_ha"] is notify_ha
