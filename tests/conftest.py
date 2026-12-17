"""Shared fixtures: a fake captcha API behind Home Assistant's aiohttp session."""
from __future__ import annotations

from collections.abc import Generator
import json
import re
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
    AiohttpClientMockResponse,
)
from yarl import URL

from custom_components.captcha_balance import coordinator

API_URL = re.compile(r"^https://api\.[^/]+/getBalance$")


class FakeApi:
    """Answer requests from a script; the last answer repeats."""

    def __init__(self) -> None:
        self.requests: list[tuple[str, str]] = []
        self.answers: dict[str, list[tuple[int, bytes] | Exception]] = {}

    def answer(self, *answers: object, domain: str = "*") -> None:
        """Set the next answers: a balance, an error code, (status, body) or an exception."""
        self.answers[domain] = [self._encode(answer) for answer in answers]

    @staticmethod
    def _encode(answer: object) -> tuple[int, bytes] | Exception:
        if isinstance(answer, (Exception, tuple)):
            return answer
        if str(answer).startswith(("ERROR", "IP_")):
            result: dict[str, Any] = {"errorId": 1, "errorCode": str(answer)}
        else:
            result = {"errorId": 0, "balance": answer}
        return 200, json.dumps(result).encode()

    async def respond(
        self, method: str, url: URL, data: dict[str, Any]
    ) -> AiohttpClientMockResponse:
        """Record one request and return its answer."""
        api_domain = url.host.removeprefix("api.")
        self.requests.append((api_domain, data["clientKey"]))
        script = self.answers.get(api_domain) or self.answers["*"]
        answer = script.pop(0) if len(script) > 1 else script[0]
        if isinstance(answer, Exception):
            return AiohttpClientMockResponse(method, url, exc=answer)
        status, body = answer
        return AiohttpClientMockResponse(method, url, status=status, response=body)


@pytest.fixture
def fake_api(aioclient_mock: AiohttpClientMocker) -> FakeApi:
    """Route balance requests to the fake API."""
    fake = FakeApi()
    fake.answer(42.5)
    aioclient_mock.post(API_URL, side_effect=fake.respond)
    return fake


@pytest.fixture
def no_retry_pause() -> Generator[list[float]]:
    """Skip the pauses between attempts and record them."""
    pauses: list[float] = []

    async def no_sleep(delay: float) -> None:
        pauses.append(delay)

    # Replace the module's own name: patching asyncio.sleep itself would affect HA too.
    with patch.object(coordinator, "asyncio", SimpleNamespace(sleep=no_sleep)):
        yield pauses


@pytest.fixture(autouse=True)
def custom_integrations(enable_custom_integrations: None) -> None:
    """Load integrations from custom_components."""
