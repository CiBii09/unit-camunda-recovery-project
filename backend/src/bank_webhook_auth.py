import hashlib
import hmac
import os
import time


MAX_TIMESTAMP_AGE_SECONDS = 300


class WebhookAuthenticationError(Exception):
    """Raised when a bank webhook cannot be authenticated."""


class WebhookConfigurationError(Exception):
    """Raised when webhook authentication is not configured."""


def verify_bank_signature(
    raw_body: bytes,
    timestamp: str,
    signature_header: str,
    secret: str = None,
    now: int = None,
):
    """
    Verify HMAC-SHA256 signature.

    Signed message:
        timestamp + "." + raw_body

    Expected header:
        sha256=<hex_digest>
    """
    configured_secret = (
        secret if secret is not None
        else os.getenv("BANK_WEBHOOK_SECRET")
    )

    if not configured_secret or len(configured_secret.encode("utf-8")) < 32:
        raise WebhookConfigurationError(
            "Bank webhook secret is missing or too short"
        )

    if not isinstance(raw_body, bytes):
        raise WebhookAuthenticationError("Invalid request body")
    if (
        not isinstance(timestamp, str)
        or not timestamp
        or not timestamp.isascii()
        or not timestamp.isdecimal()
    ):
        raise WebhookAuthenticationError("Invalid webhook timestamp")

    current_time = int(time.time()) if now is None else int(now)
    request_time = int(timestamp)

    if abs(current_time - request_time) > MAX_TIMESTAMP_AGE_SECONDS:
        raise WebhookAuthenticationError("Webhook timestamp expired")

    if not isinstance(signature_header, str):
        raise WebhookAuthenticationError("Missing webhook signature")

    if not signature_header.startswith("sha256="):
        raise WebhookAuthenticationError("Invalid signature format")

    supplied_signature = signature_header[7:]

    if len(supplied_signature) != 64:
        raise WebhookAuthenticationError("Invalid signature length")

    signed_message = timestamp.encode("ascii") + b"." + raw_body

    expected_signature = hmac.new(
        configured_secret.encode("utf-8"),
        signed_message,
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(
        supplied_signature.lower(),
        expected_signature,
    ):
        raise WebhookAuthenticationError("Invalid webhook signature")

    return True
