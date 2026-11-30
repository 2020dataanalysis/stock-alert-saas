from unittest.mock import patch

from app.signals.typed_rule_engine import (
    evaluate_typed_rules,
)


def make_rule(auto_generated=0):
    return {
        "id": 1,
        "symbol": "NVDA",
        "rule_type": "threshold",
        "metric": "last",
        "operator": ">",
        "threshold": 100,
        "is_active": 1,
        "auto_generated": auto_generated,
        "notify_email": 0,
        "notify_ha": 1,
        "auto_disable_on_trigger": 0,
        "last_triggered_at": None,
        "cooldown_seconds": 0,
    }


def make_quote():
    return {
        "symbol": "NVDA",
        "last": 110,
        "timestamp": "2026-11-30T14:00:00+00:00",
    }


@patch("app.signals.typed_rule_engine.mark_rule_triggered")
@patch("app.signals.typed_rule_engine.get_active_alert_rules")
def test_no_rules_no_alerts(get_rules, mark_triggered):
    get_rules.return_value = []

    assert evaluate_typed_rules(make_quote()) == []
    mark_triggered.assert_not_called()


@patch("app.signals.typed_rule_engine.mark_rule_triggered")
@patch("app.signals.typed_rule_engine.get_active_alert_rules")
def test_automatic_rule_cannot_trigger(get_rules, mark_triggered):
    get_rules.return_value = [make_rule(auto_generated=1)]

    assert evaluate_typed_rules(make_quote()) == []
    mark_triggered.assert_not_called()


@patch("app.signals.typed_rule_engine.mark_rule_triggered")
@patch("app.signals.typed_rule_engine.get_active_alert_rules")
def test_manual_rule_can_trigger(get_rules, mark_triggered):
    get_rules.return_value = [make_rule(auto_generated=0)]

    alerts = evaluate_typed_rules(make_quote())

    assert len(alerts) == 1
    assert alerts[0]["rule_id"] == 1
    mark_triggered.assert_called_once()
