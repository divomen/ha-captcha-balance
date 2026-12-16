"""Shared fixtures: a fake captcha API at the http.client boundary."""
from __future__ import annotations

import json
from collections.abc import Generator
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import pytest

from custom_components.captcha_balance import api, coordinator


class FakeApi:
    """Answer requests from a script; the last answer repeats."""

    def __init__(self) -> None:
        self.requests: list[tuple[str, str]] = []
        self.timeouts: list[float | None] = []
        self.open_connections = 0
        self.answers: dict[str, list[tuple[int, bytes] | Exception]] = {}

    def answer(self, *answers: object, domain: str = "*") -> None:
        """Set the next answers: a balance, an error code or an exception."""
        self.answers[domain] = [self._encode(answer) for answer in answers]

    @staticmethod
    def _encode(answer: object) -> tuple[int, bytes] | Exception:
        if isinstance(answer, (Exception, tuple)):
            return answer
        status = 0 if str(answer).startswith(("ERROR", "IP_")) else 1
        return 200, json.dumps({"status": status, "request": str(answer)}).encode()

    def handle(self, domain: str, url: str) -> tuple[int, bytes]:
        """Record one request and return its answer."""
        parts = urlsplit(url)
        query = parse_qs(parts.query)
        assert parts.path == "/res.php"
        assert (query["action"], query["json"]) == (["getbalance"], ["1"])
        self.requests.append((domain, query["key"][0]))
        script = self.answers.get(domain) or self.answers["*"]
        answer = script.pop(0) if len(script) > 1 else script[0]
        if isinstance(answer, Exception):
            raise answer
        return answer


@pytest.fixture
def fake_api() -> Generator[FakeApi]:
    """Replace the HTTPS connection with the fake API."""
    fake = FakeApi()
    fake.answer("42.5")

    class Response:
        def __init__(self, status: int, body: bytes) -> None:
            self.status = status
            self._body = body

        def read(self) -> bytes:
            return self._body

    class Connection:
        def __init__(self, host: str, timeout: float | None = None) -> None:
            self._host = host
            fake.timeouts.append(timeout)
            fake.open_connections += 1

        def request(self, method: str, url: str) -> None:
            self._response = Response(*fake.handle(self._host, url))

        def getresponse(self) -> Response:
            return self._response

        def close(self) -> None:
            fake.open_connections -= 1

    with patch.object(api.http.client, "HTTPSConnection", Connection):
        yield fake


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
