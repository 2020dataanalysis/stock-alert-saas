from dataclasses import replace

import pytest

from app.notifications.dispatcher import NotificationDispatcher
from app.notifications.settings import NotificationSettings
from app.notifications.typed_alert import dispatch_typed_alert


def make_settings():
    return NotificationSettings(
        enabled_types=frozenset({"premarket_gap"}),
        email_enabled=True,
        ha_webhook_enabled=True,
        gmail_username="test@example.com",
        gmail_app_password="test-password",
        to_email="recipient@example.com",
        ha_webhook_url="http://example.test/webhook",
        request_timeout_seconds=1,
        email_enabled_types=frozenset({"premarket_gap"}),
        ha_enabled_types=frozenset({
            "premarket_gap",
            "threshold",
            "whale_spike",
            "whale_drop",
        }),
    )


def dispatch_alert(
    notify_email,
    notify_ha,
    settings=None,
):
    sent = []

    def fake_email(event, settings):
        sent.append("email")
        return {}

    def fake_ha(event, settings):
        sent.append("home_assistant")
        return {}

    dispatcher = NotificationDispatcher(
        settings=settings or make_settings(),
        email_sender=fake_email,
        ha_sender=fake_ha,
    )

    result = dispatch_typed_alert(
        {
            "symbol": "NVDA",
            "type": "threshold",
            "rule_id": 1,
            "notify_email": notify_email,
            "notify_ha": notify_ha,
        },
        dispatcher=dispatcher,
    )

    return sent, result


@pytest.mark.parametrize(
    "notify_email,notify_ha,expected",
    [
        (False, False, []),
        (True, False, ["email"]),
        (False, True, ["home_assistant"]),
        (True, True, ["email", "home_assistant"]),
    ],
)
def test_explicit_channel_selection(
    notify_email,
    notify_ha,
    expected,
):
    sent, result = dispatch_alert(
        notify_email,
        notify_ha,
    )

    assert sent == expected
    assert set(result["channels"]) == set(expected)


def test_global_email_disable():
    settings = replace(
        make_settings(),
        email_enabled=False,
    )

    sent, _ = dispatch_alert(
        True,
        True,
        settings,
    )

    assert sent == ["home_assistant"]


def test_global_ha_disable():
    settings = replace(
        make_settings(),
        ha_webhook_enabled=False,
    )

    sent, _ = dispatch_alert(
        True,
        True,
        settings,
    )

    assert sent == ["email"]


def test_both_global_channels_disabled():
    settings = replace(
        make_settings(),
        email_enabled=False,
        ha_webhook_enabled=False,
    )

    sent, result = dispatch_alert(
        True,
        True,
        settings,
    )

    assert sent == []
    assert result["status"] == "skipped"
