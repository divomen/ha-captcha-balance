"""Tests for the config and options flows."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from homeassistant.config_entries import SOURCE_USER, ConfigEntryDisabler
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

import custom_components.captcha_balance as integration
from custom_components.captcha_balance.const import DOMAIN

from .common import RUCAPTCHA, TWOCAPTCHA, make_entry, set_up
from .conftest import FakeApi

USER_INPUT = {
    "api_key": "n" * 32,
    "api_domain": RUCAPTCHA,
    "update_interval": 30,
    "currency": "USD",
}


async def submit(hass: HomeAssistant, user_input: dict = USER_INPUT) -> dict:
    """Open the add form and submit it."""
    form = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert form["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(form["flow_id"], user_input)
    await hass.async_block_till_done()
    return result


async def test_add(hass: HomeAssistant, fake_api: FakeApi) -> None:
    result = await submit(hass)

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "RuCaptcha"
    assert result["data"] == USER_INPUT
    assert fake_api.requests[0] == (RUCAPTCHA, "n" * 32)


@pytest.mark.parametrize(
    ("answer", "error"),
    [
        ("ERROR_KEY_DOES_NOT_EXIST", "invalid_auth"),
        ("IP_BANNED", "cannot_connect"),
        (OSError("down"), "cannot_connect"),
    ],
)
async def test_add_fails_then_works(
    hass: HomeAssistant, fake_api: FakeApi, answer: object, error: str
) -> None:
    fake_api.answer(answer)
    result = await submit(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}

    fake_api.answer("1")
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

    fake_api.requests.clear()
    other = await submit(hass, USER_INPUT | {"api_domain": TWOCAPTCHA})
    assert other["type"] is FlowResultType.CREATE_ENTRY
    assert fake_api.requests[0] == (TWOCAPTCHA, "n" * 32)


async def test_options(hass: HomeAssistant, fake_api: FakeApi) -> None:
    entry = make_entry(hass, update_interval=60)
    await set_up(hass, entry)

    form = await hass.config_entries.options.async_init(entry.entry_id)
    assert form["type"] is FlowResultType.FORM
    assert form["data_schema"]({}) == {"update_interval": 60, "currency": "RUB"}

    await hass.config_entries.options.async_configure(
        form["flow_id"], {"update_interval": 5, "currency": "EUR"}
    )
    await hass.async_block_till_done()

    assert entry.runtime_data.update_interval.total_seconds() == 300
    state = hass.states.get("sensor.rucaptcha_balance")
    assert state.attributes["unit_of_measurement"] == "EUR"

    form = await hass.config_entries.options.async_init(entry.entry_id)
    assert form["data_schema"]({}) == {"update_interval": 5, "currency": "EUR"}


def test_translations() -> None:
    path = Path(integration.__file__).parent / "translations" / "en.json"
    texts = json.loads(path.read_text(encoding="utf-8"))

    assert set(texts["config"]["step"]["user"]["data"]) == set(USER_INPUT)
    assert set(texts["options"]["step"]["init"]["data"]) == {
        "update_interval",
        "currency",
    }
    assert set(texts["config"]["error"]) == {
        "cannot_connect",
        "invalid_auth",
        "unknown",
    }
    assert set(texts["config"]["abort"]) == {"already_configured"}
