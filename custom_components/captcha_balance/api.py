"""Client for the balance API of RuCaptcha and 2Captcha."""
from __future__ import annotations

import http.client
import json
import urllib.parse

from homeassistant.exceptions import HomeAssistantError

TIMEOUT_SECONDS = 15
BAD_KEY_CODES = {"ERROR_KEY_DOES_NOT_EXIST", "ERROR_WRONG_USER_KEY"}


class CaptchaApiError(HomeAssistantError):
    """The balance could not be read."""


class CaptchaAuthError(CaptchaApiError):
    """The service rejected the API key."""


def get_balance(api_key: str, api_domain: str) -> float:
    """Return the account balance. Blocking: run it in the executor."""
    query = urllib.parse.urlencode(
        {"key": api_key, "action": "getbalance", "json": "1"}
    )
    connection = http.client.HTTPSConnection(api_domain, timeout=TIMEOUT_SECONDS)
    try:
        connection.request("GET", f"/res.php?{query}")
        response = connection.getresponse()
        body = response.read()
    except (OSError, http.client.HTTPException) as err:
        raise CaptchaApiError(f"Connection error: {err!r}") from err
    finally:
        connection.close()

    if response.status != 200:
        raise CaptchaApiError(f"HTTP status {response.status}")
    return _parse_balance(body)


def _parse_balance(body: bytes) -> float:
    """Read the balance from the response body."""
    try:
        result = json.loads(body)
        succeeded = result["status"] == 1
        value = result["request"]
    except (ValueError, TypeError, KeyError) as err:
        raise CaptchaApiError(f"Unexpected response: {type(err).__name__}") from err

    if not succeeded:
        if value in BAD_KEY_CODES:
            raise CaptchaAuthError(f"API key rejected: {value}")
        raise CaptchaApiError(f"API error: {value}")

    try:
        return float(value)
    except (ValueError, TypeError) as err:
        raise CaptchaApiError(f"Balance is not a number: {value}") from err
