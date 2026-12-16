"""RuCaptcha / 2Captcha balance sensor."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import API_DOMAINS, DOMAIN
from .coordinator import CaptchaConfigEntry, CaptchaDataUpdateCoordinator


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
    """Representation of a RuCaptcha/2Captcha balance sensor."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: CaptchaDataUpdateCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        service_name = API_DOMAINS[coordinator.api_domain]
        self._attr_name = f"{service_name} Balance"
        self._attr_unique_id = coordinator.api_domain
        self._attr_native_unit_of_measurement = coordinator.currency
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.api_domain)},
            name=service_name,
            manufacturer=service_name,
            model="Balance Monitor",
        )

    @property
    def native_value(self) -> float:
        """Return the balance."""
        return self.coordinator.data

    @property
    def icon(self) -> str:
        """Return the icon based on balance level."""
        if self.coordinator.data < 10:
            return "mdi:cash-remove"
        if self.coordinator.data < 100:
            return "mdi:cash-minus"
        return "mdi:cash-multiple"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return additional state attributes."""
        if self.coordinator.data < 10:
            balance_status = "low"
        elif self.coordinator.data < 100:
            balance_status = "medium"
        else:
            balance_status = "high"
        return {
            "last_update_success": self.coordinator.last_update_success,
            "balance_status": balance_status,
        }
