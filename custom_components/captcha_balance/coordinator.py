"""Data update coordinator for RuCaptcha / 2Captcha."""
from __future__ import annotations

import asyncio
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import CaptchaApiError, CaptchaAuthError, CaptchaConnectionError, get_balance
from .const import DOMAIN, UPDATE_INTERVAL

_LOGGER = logging.getLogger(__name__)

RETRY_PAUSES_SECONDS = (1, 2)

type CaptchaConfigEntry = ConfigEntry[CaptchaDataUpdateCoordinator]


def entry_currency(entry: ConfigEntry) -> str:
    """Return the currency label of an entry: the option if set, else the one stored when added."""
    return entry.options.get("currency", entry.data["currency"])


class CaptchaDataUpdateCoordinator(DataUpdateCoordinator[float]):
    """Poll the balance."""

    config_entry: CaptchaConfigEntry

    def __init__(self, hass: HomeAssistant, entry: CaptchaConfigEntry) -> None:
        """Initialize the coordinator from the entry."""
        self.api_domain: str = entry.data["api_domain"]
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {self.api_domain}",
            update_interval=UPDATE_INTERVAL,
        )
        self.currency = entry_currency(entry)
        self._session = async_get_clientsession(hass)

    async def _async_update_data(self) -> float:
        """Read the balance, with a few attempts when the service is unreachable."""
        pauses = list(RETRY_PAUSES_SECONDS)
        while True:
            try:
                return await get_balance(
                    self._session, self.config_entry.data["api_key"], self.api_domain
                )
            except CaptchaAuthError as err:
                raise ConfigEntryAuthFailed(str(err)) from err
            except CaptchaConnectionError as err:
                if not pauses:
                    raise UpdateFailed(str(err)) from err
            except CaptchaApiError as err:
                raise UpdateFailed(str(err)) from err
            await asyncio.sleep(pauses.pop(0))
