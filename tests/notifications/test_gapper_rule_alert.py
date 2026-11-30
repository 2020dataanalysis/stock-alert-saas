from unittest.mock import Mock

import pytest

from app.notifications import gapper_rule_alert


def make_rule(**overrides):
    rule = {
        "id": 1,
        "rule_type": "premarket_gap",
        "symbol": "*",
        "direction": "both",
        "threshold": 3.0,
        "is_active": 1,
        "auto_generated": 0,
        "notify_email": 1,
        "notify_ha": 0,
        "auto_disable_on_trigger": 0,
    }

    rule.update(overrides)

    return rule


def make_quote(last=103.5, symbol="NVDA"):
    return {
        "symbol": symbol,
        "last": last,
        "previous_close": 100.0,
        "volume": 100000,
    }


@pytest.fixture
def processor(monkeypatch):
    rules = Mock(return_value=[make_rule()])
    reserve = Mock(return_value=True)
    dispatcher = Mock()

    monkeypatch.setattr(
        gapper_rule_alert,
        "save_alert",
        Mock(),
    )

    dispatcher.dispatch.return_value = {
        "status": "processed",
    }

    monkeypatch.setattr(
        gapper_rule_alert,
        "get_active_alert_rules",
        rules,
    )

    monkeypatch.setattr(
        gapper_rule_alert,
        "reserve_gapper_trigger",
        reserve,
    )

    return rules, reserve, dispatcher


def test_no_rules_no_notification(processor):
    rules, reserve, dispatcher = processor
    rules.return_value = []

    result = gapper_rule_alert.process_gapper_rules(
        make_quote(),
        dispatcher,
    )

    assert result == []
    reserve.assert_not_called()
    dispatcher.dispatch.assert_not_called()


def test_below_threshold(processor):
    rules, reserve, dispatcher = processor

    result = gapper_rule_alert.process_gapper_rules(
        make_quote(last=102.5),
        dispatcher,
    )

    assert result == []
    reserve.assert_not_called()
    dispatcher.dispatch.assert_not_called()


def test_qualifying_gap(processor):
    rules, reserve, dispatcher = processor

    result = gapper_rule_alert.process_gapper_rules(
        make_quote(),
        dispatcher,
    )

    reserve.assert_called_once()
    dispatcher.dispatch.assert_called_once()

    event = dispatcher.dispatch.call_args.args[0]

    assert event.alert_type == "premarket_gap"
    assert event.symbol == "NVDA"
    assert event.details["gap_pct"] == 3.5
    assert event.details["rule_id"] == 1

    assert len(result) == 1
    assert result[0]["rule_id"] == 1
    assert result[0]["gap_pct"] == 3.5


def test_duplicate_not_dispatched(processor):
    rules, reserve, dispatcher = processor
    reserve.return_value = False

    result = gapper_rule_alert.process_gapper_rules(
        make_quote(),
        dispatcher,
    )

    assert result == []
    reserve.assert_called_once()
    dispatcher.dispatch.assert_not_called()


@pytest.mark.parametrize(
    "overrides",
    [
        {"is_active": 0},
        {"auto_generated": 1},
        {"rule_type": "threshold"},
        {"rule_type": "whale_spike"},
        {"symbol": "AAPL"},
        {"direction": "down"},
    ],
)
def test_ineligible_rules(processor, overrides):
    rules, reserve, dispatcher = processor

    rules.return_value = [
        make_rule(**overrides)
    ]

    result = gapper_rule_alert.process_gapper_rules(
        make_quote(),
        dispatcher,
    )

    assert result == []
    reserve.assert_not_called()
    dispatcher.dispatch.assert_not_called()


@pytest.mark.parametrize(
    "email,ha",
    [
        (False, False),
        (True, False),
        (False, True),
        (True, True),
    ],
)
def test_channel_selection(processor, email, ha):
    rules, reserve, dispatcher = processor

    rules.return_value = [
        make_rule(
            notify_email=int(email),
            notify_ha=int(ha),
        )
    ]

    gapper_rule_alert.process_gapper_rules(
        make_quote(),
        dispatcher,
    )

    event = dispatcher.dispatch.call_args.args[0]

    assert event.details["notify_email"] is email
    assert event.details["notify_ha"] is ha


def test_independent_rules(processor):
    rules, reserve, dispatcher = processor

    rules.return_value = [
        make_rule(id=1),
        make_rule(id=2),
    ]

    results = gapper_rule_alert.process_gapper_rules(
        make_quote(),
        dispatcher,
    )

    assert len(results) == 2
    assert reserve.call_count == 2
    assert dispatcher.dispatch.call_count == 2

    assert {
        result["rule_id"] for result in results
    } == {1, 2}


def test_independent_of_collection_threshold(processor):
    rules, reserve, dispatcher = processor

    rules.return_value = [
        make_rule(threshold=1.0)
    ]

    result = gapper_rule_alert.process_gapper_rules(
        make_quote(last=101.5),
        dispatcher,
    )

    assert len(result) == 1
    dispatcher.dispatch.assert_called_once()


def test_dispatcher_not_created_without_trigger(
    processor,
    monkeypatch,
):
    rules, reserve, dispatcher = processor
    rules.return_value = []

    factory = Mock()

    monkeypatch.setattr(
        gapper_rule_alert,
        "NotificationDispatcher",
        factory,
    )

    result = gapper_rule_alert.process_gapper_rules(
        make_quote(),
    )

    assert result == []
    factory.assert_not_called()


@pytest.mark.parametrize(
    "last,expected_gap",
    [
        (103.5, 3.5),
        (95.0, -5.0),
    ],
)
def test_alert_history(
    processor,
    last,
    expected_gap,
):
    rules, reserve, dispatcher = processor

    gapper_rule_alert.process_gapper_rules(
        make_quote(last=last),
        dispatcher,
    )

    gapper_rule_alert.save_alert.assert_called_once()

    alert = gapper_rule_alert.save_alert.call_args.args[0]

    assert alert["symbol"] == "NVDA"
    assert alert["type"] == "premarket_gap"
    assert alert["price_change_pct"] == expected_gap
    assert alert["oldest_price"] == 100.0
    assert alert["newest_price"] == last
    assert alert["volume_change_pct"] is None
    assert alert["oldest_volume"] is None
    assert alert["newest_volume"] == 100000
    assert alert["timestamp"]


def test_no_history_without_rules(processor):
    rules, reserve, dispatcher = processor
    rules.return_value = []

    gapper_rule_alert.process_gapper_rules(
        make_quote(),
        dispatcher,
    )

    gapper_rule_alert.save_alert.assert_not_called()


def test_no_history_below_threshold(processor):
    rules, reserve, dispatcher = processor

    gapper_rule_alert.process_gapper_rules(
        make_quote(last=102.0),
        dispatcher,
    )

    gapper_rule_alert.save_alert.assert_not_called()


def test_no_duplicate_history(processor):
    rules, reserve, dispatcher = processor
    reserve.side_effect = [True, False]

    gapper_rule_alert.process_gapper_rules(
        make_quote(),
        dispatcher,
    )

    gapper_rule_alert.process_gapper_rules(
        make_quote(),
        dispatcher,
    )

    gapper_rule_alert.save_alert.assert_called_once()
    dispatcher.dispatch.assert_called_once()


def test_independent_rule_history(processor):
    rules, reserve, dispatcher = processor

    rules.return_value = [
        make_rule(id=1),
        make_rule(id=2),
    ]

    gapper_rule_alert.process_gapper_rules(
        make_quote(),
        dispatcher,
    )

    assert gapper_rule_alert.save_alert.call_count == 2
