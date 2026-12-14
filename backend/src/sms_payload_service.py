import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class SmsPayloadUnavailable(Exception):
    pass


class SmsPayloadService:
    def __init__(self, base_url=None, api_token=None, timeout_seconds=5):
        self.base_url = (
            base_url if base_url is not None
            else os.getenv("CUSTOMER_CONTACT_API_BASE_URL", "")
        ).rstrip("/")
        self.api_token = (
            api_token if api_token is not None
            else os.getenv("CUSTOMER_CONTACT_API_TOKEN", "")
        )
        self.timeout_seconds = timeout_seconds

    def get_payload(self, customer_ref_id, application_id):
        if not self.base_url or not self.api_token:
            raise SmsPayloadUnavailable("Customer contact provider is not configured")

        query = urlencode({
            "customerRefId": customer_ref_id,
            "applicationId": application_id,
        })
        headers = {"Accept": "application/json"}
        headers["Authorization"] = f"Bearer {self.api_token}"
        request = Request(
            f"{self.base_url}/api/v1/sms-payload?{query}",
            headers=headers,
        )

        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise SmsPayloadUnavailable("Customer contact provider is unavailable") from exc

        if (
            not isinstance(payload, dict)
            or not isinstance(payload.get("phoneNumber"), str)
            or not payload["phoneNumber"].strip()
            or not isinstance(payload.get("messageContent"), str)
            or not payload["messageContent"].strip()
        ):
            raise SmsPayloadUnavailable("Customer contact provider returned an invalid payload")

        return {
            "phoneNumber": payload["phoneNumber"],
            "messageContent": payload["messageContent"],
        }
