"""RuCaptcha / 2Captcha balance sensor."""
from __future__ import annotations

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import API_DOMAINS, DOMAIN
from .coordinator import CaptchaConfigEntry, CaptchaDataUpdateCoordinator

LEVEL_ICONS = {
    "low": "mdi:cash-remove",
    "medium": "mdi:cash-minus",
    "high": "mdi:cash-multiple",
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CaptchaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the RuCaptcha/2Captcha sensor."""
    async_add_entities([CaptchaBalanceSensor(entry.runtime_data)])


class CaptchaBalanceSensor(
    CoordinatorEntity[CaptchaDataUpdateCoordinator], SensorEntity
):
    """The account balance of one service."""

    _attr_has_entity_name = True
    _attr_translation_key = "balance"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: CaptchaDataUpdateCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        service_name = API_DOMAINS[coordinator.api_domain]
        self._attr_unique_id = coordinator.api_domain
        self._attr_native_unit_of_measurement = coordinator.currency
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.api_domain)},
            name=service_name,
            manufacturer=service_name,
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def native_value(self) -> float:
        """Return the balance."""
        return self.coordinator.data

    @property
    def icon(self) -> str:
        """Return the icon of the balance level."""
        return LEVEL_ICONS[self._balance_level]

    @property
    def extra_state_attributes(self) -> dict[str, str]:
        """Return the balance level."""
        return {"balance_status": self._balance_level}

    @property
    def _balance_level(self) -> str:
        """Return low, medium or high."""
        if self.coordinator.data < 10:
            return "low"
        if self.coordinator.data < 100:
            return "medium"
        return "high"
