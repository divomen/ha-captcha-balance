"""The RuCaptcha / 2Captcha integration."""
from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN
from .coordinator import CaptchaConfigEntry, CaptchaDataUpdateCoordinator

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS: list[Platform] = [Platform.SENSOR]

# Versions before 1.3.0 gave this unique_id to the sensor of every service.
OLD_UNIQUE_ID = "captcha_balance"


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Upgrade the entity registry before any entry is set up."""
    _async_upgrade_unique_id(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: CaptchaConfigEntry) -> bool:
    """Set up RuCaptcha / 2Captcha from a config entry."""
    coordinator = CaptchaDataUpdateCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: CaptchaConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


@callback
def _async_upgrade_unique_id(hass: HomeAssistant) -> None:
    """Give the sensor of 1.2.x the unique_id of its service, keeping its entity_id."""
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id(Platform.SENSOR, DOMAIN, OLD_UNIQUE_ID)
    if entity_id is None:
        return

    owner_id = registry.entities[entity_id].config_entry_id
    owner = hass.config_entries.async_get_entry(owner_id) if owner_id else None
    if owner is None:
        return

    api_domain = owner.data["api_domain"]
    if registry.async_get_entity_id(Platform.SENSOR, DOMAIN, api_domain) is None:
        registry.async_update_entity(entity_id, new_unique_id=api_domain)
