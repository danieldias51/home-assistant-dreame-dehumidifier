"""Number platform for Dreame Dehumidifier."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DreameDehumidifierConfigEntry
from .const import MAX_TIMER_HOURS, PROP_TIMER_ENABLED, PROP_TIMER_SET
from .coordinator import DreameDehumidifierCoordinator
from .entity import DreameDehumidifierEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DreameDehumidifierConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Dreame dehumidifier number entities."""
    async_add_entities([DreameTimerNumberEntity(entry.runtime_data)])


class DreameTimerNumberEntity(DreameDehumidifierEntity, NumberEntity):
    """Off-timer duration in hours (0 disables the timer)."""

    _attr_name = "Off timer"
    _attr_icon = "mdi:timer-outline"
    _attr_mode = NumberMode.SLIDER
    _attr_native_min_value = 0
    _attr_native_max_value = MAX_TIMER_HOURS
    _attr_native_step = 1
    _attr_native_unit_of_measurement = UnitOfTime.HOURS

    def __init__(self, coordinator: DreameDehumidifierCoordinator) -> None:
        """Initialize the timer number entity."""
        super().__init__(coordinator, "off_timer")

    @property
    def native_value(self) -> float | None:
        """Return configured off-timer in hours (0 when disabled)."""
        enabled = self._prop(PROP_TIMER_ENABLED)
        hours = self._prop(PROP_TIMER_SET)
        if enabled is None and hours is None:
            return None
        if enabled == 0:
            return 0
        return hours

    async def async_set_native_value(self, value: float) -> None:
        """Set or disable the off-timer."""
        hours = max(0, min(MAX_TIMER_HOURS, int(round(value))))
        if hours == 0:
            try:
                await self.coordinator.async_set_properties([(*PROP_TIMER_ENABLED, 0), (*PROP_TIMER_SET, 0)])
            except HomeAssistantError:
                await self.coordinator.async_set_property(*PROP_TIMER_ENABLED, 0)
        else:
            await self.coordinator.async_set_properties([(*PROP_TIMER_ENABLED, 1), (*PROP_TIMER_SET, hours)])
