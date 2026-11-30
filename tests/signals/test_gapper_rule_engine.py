import pytest

from app.signals.gapper_rule_engine import evaluate_gapper_rule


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


def make_quote(last=103.0, symbol="NVDA"):
    return {
        "symbol": symbol,
        "last": last,
        "previous_close": 100.0,
    }


@pytest.mark.parametrize(
    "last,expected",
    [
        (102.0, False),
        (102.99, False),
        (103.0, True),
        (103.01, True),
        (110.0, True),
        (100.0, False),
        (98.0, False),
        (97.01, False),
        (97.0, True),
        (96.99, True),
        (90.0, True),
    ],
)
def test_threshold(last, expected):
    result = evaluate_gapper_rule(
        make_rule(),
        make_quote(last=last),
    )

    assert (result is not None) is expected


@pytest.mark.parametrize(
    "direction,last,expected",
    [
        ("up", 105, True),
        ("up", 95, False),
        ("down", 105, False),
        ("down", 95, True),
        ("both", 105, True),
        ("both", 95, True),
    ],
)
def test_direction(direction, last, expected):
    result = evaluate_gapper_rule(
        make_rule(direction=direction),
        make_quote(last=last),
    )

    assert (result is not None) is expected


@pytest.mark.parametrize(
    "rule_symbol,quote_symbol,expected",
    [
        ("*", "NVDA", True),
        ("*", "AAPL", True),
        ("NVDA", "NVDA", True),
        ("NVDA", "AAPL", False),
    ],
)
def test_symbol_scope(rule_symbol, quote_symbol, expected):
    result = evaluate_gapper_rule(
        make_rule(symbol=rule_symbol),
        make_quote(symbol=quote_symbol),
    )

    assert (result is not None) is expected


@pytest.mark.parametrize(
    "overrides",
    [
        {"is_active": 0},
        {"auto_generated": 1},
        {"rule_type": "threshold"},
        {"rule_type": "whale_spike"},
    ],
)
def test_rejects_ineligible_rules(overrides):
    assert evaluate_gapper_rule(
        make_rule(**overrides),
        make_quote(),
    ) is None


@pytest.mark.parametrize(
    "last,previous_close",
    [
        (None, 100),
        (103, None),
        (103, 0),
        (float("nan"), 100),
        (float("inf"), 100),
    ],
)
def test_invalid_quote(last, previous_close):
    quote = make_quote(last=last)
    quote["previous_close"] = previous_close

    assert evaluate_gapper_rule(
        make_rule(),
        quote,
    ) is None


@pytest.mark.parametrize(
    "email,ha",
    [
        (False, False),
        (True, False),
        (False, True),
        (True, True),
    ],
)
def test_notification_channels(email, ha):
    result = evaluate_gapper_rule(
        make_rule(
            notify_email=int(email),
            notify_ha=int(ha),
        ),
        make_quote(),
    )

    assert result["notify_email"] is email
    assert result["notify_ha"] is ha


def test_custom_threshold():
    rule = make_rule(threshold=5.0)

    assert evaluate_gapper_rule(
        rule,
        make_quote(last=103),
    ) is None

    assert evaluate_gapper_rule(
        rule,
        make_quote(last=105),
    ) is not None


def test_trigger_details():
    result = evaluate_gapper_rule(
        make_rule(auto_disable_on_trigger=1),
        make_quote(last=95),
    )

    assert result["symbol"] == "NVDA"
    assert result["type"] == "premarket_gap"
    assert result["rule_id"] == 1
    assert result["gap_pct"] == -5.0
    assert result["gap_direction"] == "down"
    assert result["auto_disable_on_trigger"] is True
