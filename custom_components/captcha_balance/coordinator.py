"""Data update coordinator for RuCaptcha / 2Captcha."""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import CaptchaApiError, CaptchaAuthError, get_balance
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

RETRY_PAUSES_SECONDS = (1, 2)

type CaptchaConfigEntry = ConfigEntry[CaptchaDataUpdateCoordinator]


class CaptchaDataUpdateCoordinator(DataUpdateCoordinator[float]):
    """Poll the balance at the configured interval."""

    config_entry: CaptchaConfigEntry

    def __init__(self, hass: HomeAssistant, entry: CaptchaConfigEntry) -> None:
        """Initialize the coordinator from the entry's options and data."""
        settings = {**entry.data, **entry.options}
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(minutes=settings["update_interval"]),
        )
        self.api_domain: str = settings["api_domain"]
        self.currency: str = settings["currency"]
        self._api_key: str = settings["api_key"]

    async def _async_update_data(self) -> float:
        """Read the balance, with a few attempts for short failures."""
        for pause in RETRY_PAUSES_SECONDS:
            try:
                return await self._async_get_balance()
            except CaptchaAuthError as err:
                raise UpdateFailed(str(err)) from err
            except CaptchaApiError:
                await asyncio.sleep(pause)
        try:
            return await self._async_get_balance()
        except CaptchaApiError as err:
            raise UpdateFailed(str(err)) from err

    async def _async_get_balance(self) -> float:
        return await self.hass.async_add_executor_job(
            get_balance, self._api_key, self.api_domain
        )
