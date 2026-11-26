"""Select platform for Dreame Dehumidifier."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DreameDehumidifierConfigEntry
from .const import FAN_ID_TO_NAME, FAN_NAME_TO_ID, PROP_FAN_SPEED
from .coordinator import DreameDehumidifierCoordinator
from .entity import DreameDehumidifierEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DreameDehumidifierConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Dreame dehumidifier select entities."""
    async_add_entities([DreameFanSpeedSelectEntity(entry.runtime_data)])


class DreameFanSpeedSelectEntity(DreameDehumidifierEntity, SelectEntity):
    """Fan speed selector (Low / High)."""

    _attr_translation_key = "fan_speed"
    _attr_icon = "mdi:fan"
    _attr_options = list(FAN_NAME_TO_ID.keys())

    def __init__(self, coordinator: DreameDehumidifierCoordinator) -> None:
        """Initialize the fan speed select entity."""
        super().__init__(coordinator, "fan_speed")

    @property
    def current_option(self) -> str | None:
        """Return the current fan speed option."""
        return FAN_ID_TO_NAME.get(self._prop(PROP_FAN_SPEED))

    async def async_select_option(self, option: str) -> None:
        """Change the fan speed."""
        if option not in FAN_NAME_TO_ID:
            raise ValueError(f"Unsupported fan speed: {option}")
        await self.coordinator.async_set_property(*PROP_FAN_SPEED, FAN_NAME_TO_ID[option])
