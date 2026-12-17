"""Tests for the API client."""
from __future__ import annotations

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import pytest

from custom_components.captcha_balance.api import (
    CaptchaApiError,
    CaptchaAuthError,
    CaptchaConnectionError,
    get_balance,
)

from .common import RUCAPTCHA, TWOCAPTCHA
from .conftest import FakeApi


async def read(hass: HomeAssistant, api_key: str, api_domain: str = RUCAPTCHA) -> float:
    return await get_balance(async_get_clientsession(hass), api_key, api_domain)


@pytest.mark.parametrize("api_domain", [RUCAPTCHA, TWOCAPTCHA])
async def test_balance(hass: HomeAssistant, fake_api: FakeApi, api_domain: str) -> None:
    fake_api.answer(14522.17)

    assert await read(hass, "my key", api_domain) == 14522.17
    assert fake_api.requests == [(api_domain, "my key")]


@pytest.mark.parametrize("code", ["ERROR_KEY_DOES_NOT_EXIST", "ERROR_WRONG_USER_KEY"])
async def test_bad_key(hass: HomeAssistant, fake_api: FakeApi, code: str) -> None:
    fake_api.answer(code)

    with pytest.raises(CaptchaAuthError, match=code):
        await read(hass, "key")


@pytest.mark.parametrize(
    "answer",
    [
        (500, b""),
        (503, b"<html>"),
        aiohttp.ClientConnectionError("network down"),
        TimeoutError("timed out"),
    ],
)
async def test_service_unreachable(
    hass: HomeAssistant, fake_api: FakeApi, answer: object
) -> None:
    fake_api.answer(answer)

    with pytest.raises(CaptchaConnectionError):
        await read(hass, "secret")


@pytest.mark.parametrize(
    "answer",
    [
        "IP_BANNED",
        "not a number",
        (403, b""),
        (200, b"<html>"),
        (200, b"\xff"),
        (200, b"[]"),
        (200, b'{"errorId": 0}'),
        (200, b'{"balance": 5}'),
    ],
)
async def test_other_failures(
    hass: HomeAssistant, fake_api: FakeApi, answer: object
) -> None:
    fake_api.answer(answer)

    with pytest.raises(CaptchaApiError) as error:
        await read(hass, "secret")

    assert not isinstance(error.value, (CaptchaAuthError, CaptchaConnectionError))
    assert "secret" not in str(error.value)
