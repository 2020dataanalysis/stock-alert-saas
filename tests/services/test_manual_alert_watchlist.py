import pytest

from app.services import watchlist_service


def make_rule(symbol, **overrides):
    rule = {
        "symbol": symbol,
        "rule_type": "premarket_gap",
        "is_active": 1,
        "auto_generated": 0,
    }

    rule.update(overrides)

    return rule


def test_combined_watchlist():
    result = watchlist_service.assemble_watchlist(
        ["AAPL", "NVDA"],
        ["TSLA", "AMD"],
        ["MSFT", "NVDA"],
    )

    assert result["symbols"] == [
        "AAPL",
        "AMD",
        "MSFT",
        "NVDA",
        "TSLA",
    ]

    assert result["count"] == 5
    assert result["favorites"] == ["AAPL", "NVDA"]
    assert result["movers"] == ["TSLA", "AMD"]
    assert result["alert_symbols"] == ["MSFT", "NVDA"]


def test_backward_compatibility():
    result = watchlist_service.assemble_watchlist(
        ["AAPL"],
        ["NVDA"],
    )

    assert result["symbols"] == ["AAPL", "NVDA"]
    assert result["alert_symbols"] == []


def test_manual_alert_symbols(monkeypatch):
    monkeypatch.setattr(
        watchlist_service,
        "get_active_alert_rules",
        lambda: [
            make_rule("NVDA"),
            make_rule("MSFT", rule_type="threshold"),
            make_rule("AMD", rule_type="whale_spike"),
            make_rule("NVDA"),
        ],
    )

    assert watchlist_service.get_manual_alert_symbols() == [
        "AMD",
        "MSFT",
        "NVDA",
    ]


@pytest.mark.parametrize(
    "rule",
    [
        make_rule("*"),
        make_rule(" * "),
        make_rule(""),
        make_rule("   "),
        make_rule("NVDA", is_active=0),
        make_rule("NVDA", auto_generated=1),
    ],
)
def test_excluded_symbols(monkeypatch, rule):
    monkeypatch.setattr(
        watchlist_service,
        "get_active_alert_rules",
        lambda: [rule],
    )

    assert watchlist_service.get_manual_alert_symbols() == []


def test_symbol_normalization(monkeypatch):
    monkeypatch.setattr(
        watchlist_service,
        "get_active_alert_rules",
        lambda: [
            make_rule(" nvda "),
            make_rule("NVDA"),
            make_rule("aapl"),
        ],
    )

    assert watchlist_service.get_manual_alert_symbols() == [
        "AAPL",
        "NVDA",
    ]


def test_no_active_rules(monkeypatch):
    monkeypatch.setattr(
        watchlist_service,
        "get_active_alert_rules",
        lambda: [],
    )

    assert watchlist_service.get_manual_alert_symbols() == []


@pytest.mark.parametrize(
    "function_name",
    ["build_watchlist", "load_watchlist"],
)
def test_watchlist_integration(
    monkeypatch,
    function_name,
):
    monkeypatch.setattr(
        watchlist_service,
        "load_settings",
        lambda: {
            "favorite_symbols": ["AAPL"],
            "use_movers": False,
        },
    )

    monkeypatch.setattr(
        watchlist_service,
        "get_active_alert_rules",
        lambda: [
            make_rule("MSFT"),
            make_rule("*"),
        ],
    )

    function = getattr(
        watchlist_service,
        function_name,
    )

    result = function()

    assert result["symbols"] == ["AAPL", "MSFT"]
    assert result["alert_symbols"] == ["MSFT"]
    assert result["count"] == 2


def test_alert_only_watchlist(monkeypatch):
    monkeypatch.setattr(
        watchlist_service,
        "load_settings",
        lambda: {
            "favorite_symbols": [],
            "use_movers": False,
        },
    )

    monkeypatch.setattr(
        watchlist_service,
        "get_active_alert_rules",
        lambda: [make_rule("MSFT")],
    )

    result = watchlist_service.build_watchlist()

    assert result["symbols"] == ["MSFT"]
    assert result["count"] == 1
