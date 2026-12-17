"""Client for the balance API of RuCaptcha and 2Captcha."""
from __future__ import annotations

from typing import Any

import aiohttp

from homeassistant.exceptions import HomeAssistantError

TIMEOUT = aiohttp.ClientTimeout(total=15)
BAD_KEY_CODES = {"ERROR_KEY_DOES_NOT_EXIST", "ERROR_WRONG_USER_KEY"}


class CaptchaApiError(HomeAssistantError):
    """The balance could not be read."""


class CaptchaConnectionError(CaptchaApiError):
    """The service could not be reached; trying again may help."""


class CaptchaAuthError(CaptchaApiError):
    """The service rejected the API key."""


async def get_balance(
    session: aiohttp.ClientSession, api_key: str, api_domain: str
) -> float:
    """Return the account balance."""
    try:
        async with session.post(
            f"https://api.{api_domain}/getBalance",
            json={"clientKey": api_key},
            timeout=TIMEOUT,
        ) as response:
            if response.status >= 500:
                raise CaptchaConnectionError(f"HTTP status {response.status}")
            if response.status != 200:
                raise CaptchaApiError(f"HTTP status {response.status}")
            result = await response.json(content_type=None)
    except (aiohttp.ClientError, TimeoutError) as err:
        raise CaptchaConnectionError(f"Connection error: {err!r}") from err
    except ValueError as err:
        raise CaptchaApiError("Response is not JSON") from err
    return _parse_balance(result)


def _parse_balance(result: Any) -> float:
    """Read the balance from the decoded response."""
    if not isinstance(result, dict) or "errorId" not in result:
        raise CaptchaApiError("Unexpected response")

    if result["errorId"] != 0:
        code = result.get("errorCode")
        if code in BAD_KEY_CODES:
            raise CaptchaAuthError(f"API key rejected: {code}")
        raise CaptchaApiError(f"API error: {code}")

    try:
        return float(result["balance"])
    except (KeyError, TypeError, ValueError) as err:
        raise CaptchaApiError("Balance is not a number") from err
