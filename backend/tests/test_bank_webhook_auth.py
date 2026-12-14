import hashlib
import hmac

import pytest

from src.bank_webhook_auth import (
    WebhookAuthenticationError,
    WebhookConfigurationError,
    verify_bank_signature,
)


SECRET = "test-bank-webhook-secret-at-least-32-bytes"
NOW = 1_800_000_000
BODY = b'{"event_id":"EVENT_001","event_type":"APPLICATION_STARTED"}'


def make_signature(body=BODY, timestamp=str(NOW), secret=SECRET):
    message = timestamp.encode("ascii") + b"." + body
    digest = hmac.new(
        secret.encode("utf-8"),
        message,
        hashlib.sha256,
    ).hexdigest()
    return f"sha256={digest}"


def test_valid_signature_is_accepted():
    assert verify_bank_signature(
        BODY,
        str(NOW),
        make_signature(),
        secret=SECRET,
        now=NOW,
    ) is True


def test_invalid_signature_is_rejected():
    with pytest.raises(WebhookAuthenticationError):
        verify_bank_signature(
            BODY,
            str(NOW),
            "sha256=" + ("0" * 64),
            secret=SECRET,
            now=NOW,
        )


def test_modified_body_is_rejected():
    with pytest.raises(WebhookAuthenticationError):
        verify_bank_signature(
            BODY + b" ",
            str(NOW),
            make_signature(),
            secret=SECRET,
            now=NOW,
        )


def test_expired_timestamp_is_rejected():
    old_timestamp = str(NOW - 301)

    with pytest.raises(WebhookAuthenticationError):
        verify_bank_signature(
            BODY,
            old_timestamp,
            make_signature(timestamp=old_timestamp),
            secret=SECRET,
            now=NOW,
        )


def test_future_timestamp_outside_window_is_rejected():
    future_timestamp = str(NOW + 301)

    with pytest.raises(WebhookAuthenticationError):
        verify_bank_signature(
            BODY,
            future_timestamp,
            make_signature(timestamp=future_timestamp),
            secret=SECRET,
            now=NOW,
        )


def test_missing_secret_is_rejected(monkeypatch):
    monkeypatch.delenv("BANK_WEBHOOK_SECRET", raising=False)

    with pytest.raises(WebhookConfigurationError):
        verify_bank_signature(
            BODY,
            str(NOW),
            make_signature(),
            now=NOW,
        )


def test_short_secret_is_rejected():
    with pytest.raises(WebhookConfigurationError):
        verify_bank_signature(
            BODY,
            str(NOW),
            make_signature(secret="short-secret"),
            secret="short-secret",
            now=NOW,
        )


def test_missing_signature_is_rejected():
    with pytest.raises(WebhookAuthenticationError):
        verify_bank_signature(
            BODY,
            str(NOW),
            None,
            secret=SECRET,
            now=NOW,
        )
def test_unicode_timestamp_is_rejected():
    unicode_timestamp = "١" + str(NOW)[1:]

    with pytest.raises(WebhookAuthenticationError):
        verify_bank_signature(
            BODY,
            unicode_timestamp,
            "sha256=" + ("0" * 64),
            secret=SECRET,
            now=NOW,
        )