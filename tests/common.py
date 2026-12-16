"""Helpers for the integration tests."""
from __future__ import annotations

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.captcha_balance.const import DOMAIN

RUCAPTCHA = "rucaptcha.com"
TWOCAPTCHA = "2captcha.com"


def make_entry(
    hass: HomeAssistant,
    api_domain: str = RUCAPTCHA,
    update_interval: int = 60,
    **kwargs: object,
) -> MockConfigEntry:
    """Add a config entry as versions 1.2.x and later store it."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=api_domain,
        data={
            "api_key": "k" * 32,
            "api_domain": api_domain,
            "update_interval": update_interval,
            "currency": "RUB",
        },
        **kwargs,
    )
    entry.add_to_hass(hass)
    return entry


async def set_up(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Set up an entry and wait for it."""
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def advance(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, minutes: int
) -> None:
    """Move time forward minute by minute."""
    for _ in range(minutes):
        freezer.tick(timedelta(minutes=1))
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)
