"""Tests for the add, re-authentication, reconfigure and options flows."""
from __future__ import annotations

import json
from pathlib import Path

import aiohttp
import pytest
from homeassistant.config_entries import (
    SOURCE_RECONFIGURE,
    SOURCE_USER,
    ConfigEntryDisabler,
    ConfigEntryState,
)
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.selector import TextSelector, TextSelectorType

import custom_components.captcha_balance as integration
from custom_components.captcha_balance.const import DOMAIN

from .common import RUCAPTCHA, TWOCAPTCHA, make_entry, set_up
from .conftest import FakeApi

SENSOR = "sensor.rucaptcha_balance"
USER_INPUT = {"api_domain": RUCAPTCHA, "api_key": "n" * 32}


def assert_api_key_is_hidden(form: dict) -> None:
    """The form must not show the API key while it is typed."""
    selector = form["data_schema"].schema["api_key"]
    assert isinstance(selector, TextSelector)
    assert selector.config["type"] == TextSelectorType.PASSWORD


async def submit(hass: HomeAssistant, user_input: dict = USER_INPUT) -> dict:
    """Open the add form and submit it."""
    form = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert form["type"] is FlowResultType.FORM
    assert_api_key_is_hidden(form)
    result = await hass.config_entries.flow.async_configure(form["flow_id"], user_input)
    await hass.async_block_till_done()
    return result


@pytest.mark.parametrize(
    ("api_domain", "title", "currency"),
    [(RUCAPTCHA, "RuCaptcha", "RUB"), (TWOCAPTCHA, "2Captcha", "USD")],
)
async def test_add(
    hass: HomeAssistant, fake_api: FakeApi, api_domain: str, title: str, currency: str
) -> None:
    result = await submit(hass, USER_INPUT | {"api_domain": api_domain})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == title
    assert result["data"] == USER_INPUT | {"api_domain": api_domain, "currency": currency}
    assert fake_api.requests[0] == (api_domain, "n" * 32)
    state = hass.states.get(f"sensor.{title.lower()}_balance")
    assert state.attributes["unit_of_measurement"] == currency


@pytest.mark.parametrize(
    ("answer", "error"),
    [
        ("ERROR_KEY_DOES_NOT_EXIST", "invalid_auth"),
        ("IP_BANNED", "cannot_connect"),
        (aiohttp.ClientConnectionError("down"), "cannot_connect"),
    ],
)
async def test_add_fails_then_works(
    hass: HomeAssistant, fake_api: FakeApi, answer: object, error: str
) -> None:
    fake_api.answer(answer)
    result = await submit(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}

    fake_api.answer(1)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize("disabled_by", [None, ConfigEntryDisabler.USER])
async def test_one_entry_per_service(
    hass: HomeAssistant, fake_api: FakeApi, disabled_by: ConfigEntryDisabler | None
) -> None:
    make_entry(hass, RUCAPTCHA, disabled_by=disabled_by)

    result = await submit(hass)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert fake_api.requests == []

    other = await submit(hass, USER_INPUT | {"api_domain": TWOCAPTCHA})
    assert other["type"] is FlowResultType.CREATE_ENTRY
    assert fake_api.requests[0] == (TWOCAPTCHA, "n" * 32)


async def test_reauth_after_the_key_is_rejected(
    hass: HomeAssistant, fake_api: FakeApi
) -> None:
    entry = make_entry(hass)
    fake_api.answer("ERROR_KEY_DOES_NOT_EXIST")
    await set_up(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_ERROR

    [flow] = hass.config_entries.flow.async_progress()
    assert flow["context"]["source"] == "reauth"

    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"api_key": "still wrong"}
    )
    assert result["errors"] == {"base": "invalid_auth"}
    assert result["step_id"] == "reauth_confirm"
    assert_api_key_is_hidden(result)

    fake_api.answer(7)
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"api_key": "new key"}
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data["api_key"] == "new key"
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get(SENSOR).state == "7.0"


async def test_reconfigure_changes_the_key(
    hass: HomeAssistant, fake_api: FakeApi
) -> None:
    entry = make_entry(hass)
    await set_up(hass, entry)

    form = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id}
    )
    assert form["step_id"] == "reconfigure"
    assert_api_key_is_hidden(form)
    fake_api.answer(3)
    result = await hass.config_entries.flow.async_configure(
        form["flow_id"], {"api_key": "new key"}
    )
    await hass.async_block_till_done()

    assert result["reason"] == "reconfigure_successful"
    assert entry.data["api_key"] == "new key"
    assert fake_api.requests[-1] == (RUCAPTCHA, "new key")
    assert hass.states.get(SENSOR).state == "3.0"


async def test_options(hass: HomeAssistant, fake_api: FakeApi) -> None:
    entry = make_entry(hass)
    await set_up(hass, entry)

    form = await hass.config_entries.options.async_init(entry.entry_id)
    assert form["data_schema"]({}) == {"currency": "RUB"}

    await hass.config_entries.options.async_configure(
        form["flow_id"], {"currency": "EUR"}
    )
    await hass.async_block_till_done()

    assert hass.states.get(SENSOR).attributes["unit_of_measurement"] == "EUR"
    form = await hass.config_entries.options.async_init(entry.entry_id)
    assert form["data_schema"]({}) == {"currency": "EUR"}


def test_translations() -> None:
    path = Path(integration.__file__).parent / "translations" / "en.json"
    texts = json.loads(path.read_text(encoding="utf-8"))
    steps = texts["config"]["step"]

    assert set(steps["user"]["data"]) == set(USER_INPUT)
    assert set(steps["reauth_confirm"]["data"]) == {"api_key"}
    assert set(steps["reconfigure"]["data"]) == {"api_key"}
    assert set(texts["options"]["step"]["init"]["data"]) == {"currency"}
    assert set(texts["config"]["error"]) == {"cannot_connect", "invalid_auth", "unknown"}
    assert set(texts["config"]["abort"]) == {
        "already_configured",
        "reauth_successful",
        "reconfigure_successful",
    }
    assert texts["entity"]["sensor"]["balance"]["name"] == "Balance"
