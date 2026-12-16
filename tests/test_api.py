"""Tests for the API client."""
from __future__ import annotations

import http.client

import pytest

from custom_components.captcha_balance.api import (
    CaptchaApiError,
    CaptchaAuthError,
    get_balance,
)

from .common import RUCAPTCHA, TWOCAPTCHA
from .conftest import FakeApi


@pytest.mark.parametrize("api_domain", [RUCAPTCHA, TWOCAPTCHA])
def test_balance(fake_api: FakeApi, api_domain: str) -> None:
    fake_api.answer("14522.17")

    assert get_balance("my key", api_domain) == 14522.17
    assert fake_api.requests == [(api_domain, "my key")]
    assert fake_api.timeouts == [15]
    assert fake_api.open_connections == 0


@pytest.mark.parametrize("code", ["ERROR_KEY_DOES_NOT_EXIST", "ERROR_WRONG_USER_KEY"])
def test_bad_key(fake_api: FakeApi, code: str) -> None:
    fake_api.answer(code)

    with pytest.raises(CaptchaAuthError, match=code):
        get_balance("key", RUCAPTCHA)


@pytest.mark.parametrize(
    "answer",
    [
        "IP_BANNED",
        "not a number",
        (500, b'{"status": 1, "request": "5"}'),
        (200, b"<html>"),
        (200, b"\xff"),
        (200, b"[]"),
        (200, b'{"status": 1}'),
        OSError("network down"),
        TimeoutError("timed out"),
        http.client.IncompleteRead(b""),
    ],
)
def test_other_failures(fake_api: FakeApi, answer: object) -> None:
    fake_api.answer(answer)

    with pytest.raises(CaptchaApiError) as error:
        get_balance("secret", RUCAPTCHA)

    assert not isinstance(error.value, CaptchaAuthError)
    assert "secret" not in str(error.value)
    assert fake_api.open_connections == 0
