"""Tests for setup, polling and the upgrade from 1.2.x."""
from __future__ import annotations

import asyncio
from unittest.mock import patch

import aiohttp
import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.captcha_balance.const import DOMAIN
from custom_components.captcha_balance.coordinator import CaptchaDataUpdateCoordinator

from .common import RUCAPTCHA, TWOCAPTCHA, advance, make_entry, set_up
from .conftest import FakeApi

SENSOR = "sensor.rucaptcha_balance"
OLD_UNIQUE_ID = "captcha_balance"
DOWN = aiohttp.ClientConnectionError("down")


def add_old_row(
    hass: HomeAssistant, entry: MockConfigEntry, object_id: str = "my_balance"
) -> str:
    """Register the sensor as 1.2.x did."""
    row = er.async_get(hass).async_get_or_create(
        "sensor",
        DOMAIN,
        OLD_UNIQUE_ID,
        config_entry=entry,
        suggested_object_id=object_id,
    )
    er.async_get(hass).async_update_entity(row.entity_id, name="My balance")
    return row.entity_id


async def test_sensor(hass: HomeAssistant, fake_api: FakeApi) -> None:
    entry = make_entry(hass)
    await set_up(hass, entry)

    state = hass.states.get(SENSOR)
    assert state.state == "42.5"
    assert state.name == "RuCaptcha Balance"
    assert state.attributes["unit_of_measurement"] == "RUB"
    assert state.attributes["balance_status"] == "medium"
    assert state.attributes["icon"] == "mdi:cash-minus"
    assert "last_update_success" not in state.attributes
    assert er.async_get(hass).async_get(SENSOR).entity_category is None
    [device] = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert device.entry_type is dr.DeviceEntryType.SERVICE


@pytest.mark.parametrize(
    ("balance", "level", "icon"),
    [(9.99, "low", "mdi:cash-remove"), (100, "high", "mdi:cash-multiple")],
)
async def test_balance_levels(
    hass: HomeAssistant, fake_api: FakeApi, balance: float, level: str, icon: str
) -> None:
    fake_api.answer(balance)
    await set_up(hass, make_entry(hass))

    state = hass.states.get(SENSOR)
    assert (state.attributes["balance_status"], state.attributes["icon"]) == (level, icon)


async def test_unload(hass: HomeAssistant, fake_api: FakeApi) -> None:
    entry = make_entry(hass)
    await set_up(hass, entry)

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_setup_is_retried(
    hass: HomeAssistant,
    fake_api: FakeApi,
    no_retry_pause: list[float],
    freezer: FrozenDateTimeFactory,
) -> None:
    entry = make_entry(hass)
    fake_api.answer(DOWN)
    await set_up(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert len(fake_api.requests) == 3

    fake_api.answer(7)
    await advance(hass, freezer, 5)

    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get(SENSOR).state == "7.0"


async def test_short_failure_is_retried_within_one_update(
    hass: HomeAssistant, fake_api: FakeApi, no_retry_pause: list[float]
) -> None:
    fake_api.answer(DOWN, (502, b""), 7)

    await set_up(hass, make_entry(hass))

    assert hass.states.get(SENSOR).state == "7.0"
    assert len(fake_api.requests) == 3
    assert no_retry_pause == [1, 2]


@pytest.mark.parametrize("answer", ["ERROR_KEY_DOES_NOT_EXIST", "IP_BANNED"])
async def test_api_errors_are_not_retried_within_one_update(
    hass: HomeAssistant, fake_api: FakeApi, no_retry_pause: list[float], answer: str
) -> None:
    fake_api.answer(answer)

    await set_up(hass, make_entry(hass))

    assert len(fake_api.requests) == 1
    assert no_retry_pause == []


async def test_rejected_key_while_running_starts_reauth(
    hass: HomeAssistant, fake_api: FakeApi, freezer: FrozenDateTimeFactory
) -> None:
    entry = make_entry(hass)
    await set_up(hass, entry)

    fake_api.answer("ERROR_KEY_DOES_NOT_EXIST")
    await advance(hass, freezer, 16)

    [flow] = hass.config_entries.flow.async_progress()
    assert flow["context"]["source"] == "reauth"
    assert flow["context"]["entry_id"] == entry.entry_id


@pytest.mark.parametrize("options", [{}, {"update_interval": 1, "currency": "RUB"}])
async def test_polling_every_15_minutes(
    hass: HomeAssistant,
    fake_api: FakeApi,
    freezer: FrozenDateTimeFactory,
    options: dict,
) -> None:
    await set_up(hass, make_entry(hass, options=options))
    assert len(fake_api.requests) == 1

    await advance(hass, freezer, 14)
    assert len(fake_api.requests) == 1

    await advance(hass, freezer, 2)
    assert len(fake_api.requests) == 2


async def test_sensor_recovers_after_failure(
    hass: HomeAssistant,
    fake_api: FakeApi,
    no_retry_pause: list[float],
    freezer: FrozenDateTimeFactory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    await set_up(hass, make_entry(hass))

    fake_api.answer(DOWN)
    await advance(hass, freezer, 31)
    assert hass.states.get(SENSOR).state == STATE_UNAVAILABLE
    errors = [r.getMessage() for r in caplog.records if r.levelname == "ERROR"]
    assert len(errors) == 1
    assert RUCAPTCHA in errors[0]

    fake_api.answer(7)
    await advance(hass, freezer, 16)
    assert hass.states.get(SENSOR).state == "7.0"


async def test_both_services(hass: HomeAssistant, fake_api: FakeApi) -> None:
    fake_api.answer(1, domain=RUCAPTCHA)
    fake_api.answer(2, domain=TWOCAPTCHA)
    make_entry(hass, RUCAPTCHA)
    await set_up(hass, make_entry(hass, TWOCAPTCHA))

    assert hass.states.get(SENSOR).state == "1.0"
    assert hass.states.get("sensor.2captcha_balance").state == "2.0"


async def test_upgrade_keeps_the_entity(hass: HomeAssistant, fake_api: FakeApi) -> None:
    entry = make_entry(hass, TWOCAPTCHA)
    entity_id = add_old_row(hass, entry)
    await set_up(hass, make_entry(hass, RUCAPTCHA))

    row = er.async_get(hass).async_get(entity_id)
    assert (row.unique_id, row.name) == (TWOCAPTCHA, "My balance")
    assert hass.states.get(entity_id).state == "42.5"
    assert hass.states.get(SENSOR).state == "42.5"
    assert len(er.async_get(hass).entities) == 2


async def test_upgrade_without_api_then_new_key(
    hass: HomeAssistant, fake_api: FakeApi
) -> None:
    entry = make_entry(hass, TWOCAPTCHA)
    entity_id = add_old_row(hass, entry)
    fake_api.answer("ERROR_KEY_DOES_NOT_EXIST")
    await set_up(hass, entry)
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert er.async_get(hass).async_get(entity_id) is None

    fake_api.answer(7)
    await set_up(hass, make_entry(hass, TWOCAPTCHA))

    assert hass.states.get(entity_id).state == "7.0"


@pytest.mark.parametrize("owner_disabled_by", [None, ConfigEntryDisabler.USER])
async def test_upgrade_with_two_entries_of_one_service(
    hass: HomeAssistant,
    fake_api: FakeApi,
    owner_disabled_by: ConfigEntryDisabler | None,
) -> None:
    owner = make_entry(hass, disabled_by=owner_disabled_by)
    entity_id = add_old_row(hass, owner)
    other = make_entry(hass)

    update = CaptchaDataUpdateCoordinator._async_update_data

    async def owner_answers_last(coordinator: CaptchaDataUpdateCoordinator) -> float:
        if coordinator.config_entry is owner:
            while other.state is not ConfigEntryState.LOADED:
                await asyncio.sleep(0)
        return await update(coordinator)

    with patch.object(
        CaptchaDataUpdateCoordinator, "_async_update_data", owner_answers_last
    ):
        await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done()

    assert list(er.async_get(hass).entities) == [entity_id]
    assert hass.states.get(entity_id).state == "42.5"


async def test_upgrade_after_downgrade_changes_nothing(
    hass: HomeAssistant, fake_api: FakeApi
) -> None:
    entry = make_entry(hass)
    current = er.async_get(hass).async_get_or_create(
        "sensor", DOMAIN, RUCAPTCHA, config_entry=entry, suggested_object_id="current"
    )
    extra = add_old_row(hass, entry, "extra")

    await set_up(hass, entry)

    assert er.async_get(hass).async_get(extra).unique_id == OLD_UNIQUE_ID
    assert hass.states.get(current.entity_id).state == "42.5"


async def test_upgrade_of_a_disabled_entry_when_enabled(
    hass: HomeAssistant, fake_api: FakeApi
) -> None:
    entry = make_entry(hass, disabled_by=ConfigEntryDisabler.USER)
    entity_id = add_old_row(hass, entry)

    await hass.config_entries.async_set_disabled_by(entry.entry_id, None)
    await hass.async_block_till_done()

    assert er.async_get(hass).async_get(entity_id).unique_id == RUCAPTCHA
    assert hass.states.get(entity_id).state == "42.5"
