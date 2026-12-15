import hashlib
import hmac
import json
import time

import pytest


TEST_BANK_WEBHOOK_SECRET = (
    "test-bank-webhook-secret-at-least-32-bytes"
)


@pytest.fixture(autouse=True)
def configure_test_bank_webhook_secret(monkeypatch):
    monkeypatch.setenv(
        "BANK_WEBHOOK_SECRET",
        TEST_BANK_WEBHOOK_SECRET,
    )


@pytest.fixture
def signed_event_request():
    def _sign(payload):
        raw_body = json.dumps(
            payload,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode("utf-8")

        timestamp = str(int(time.time()))

        signed_message = (
            timestamp.encode("ascii") + b"." + raw_body
        )

        signature = hmac.new(
            TEST_BANK_WEBHOOK_SECRET.encode("utf-8"),
            signed_message,
            hashlib.sha256,
        ).hexdigest()

        return {
            "content": raw_body,
            "headers": {
                "Content-Type": "application/json",
                "X-Bank-Timestamp": timestamp,
                "X-Bank-Signature": f"sha256={signature}",
            },
        }

    return _sign
