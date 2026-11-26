"""Humidifier platform for Dreame Dehumidifier."""

from __future__ import annotations

from homeassistant.components.humidifier import (
    HumidifierAction,
    HumidifierDeviceClass,
    HumidifierEntity,
    HumidifierEntityFeature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DreameDehumidifierConfigEntry
from .const import (
    MAX_HUMIDITY,
    MIN_HUMIDITY,
    MODE_ID_TO_NAME,
    MODE_NAME_TO_ID,
    PROP_HUMIDITY,
    PROP_MODE,
    PROP_STATUS,
    PROP_TARGET_HUMIDITY,
    STATUS_PREHEATING,
    STATUS_STANDBY,
    STATUS_WORKING,
)
from .coordinator import DreameDehumidifierCoordinator, resolve_operating_state
from .entity import DreameDehumidifierEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DreameDehumidifierConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Dreame humidifier entity."""
    async_add_entities([DreameDehumidifierMainEntity(entry.runtime_data)])


class DreameDehumidifierMainEntity(DreameDehumidifierEntity, HumidifierEntity):
    """Primary dehumidifier entity for Dreame DD20."""

    _attr_name = None
    _attr_translation_key = "dehumidifier"
    _attr_device_class = HumidifierDeviceClass.DEHUMIDIFIER
    _attr_supported_features = HumidifierEntityFeature.MODES
    _attr_min_humidity = MIN_HUMIDITY
    _attr_max_humidity = MAX_HUMIDITY
    _attr_available_modes = list(MODE_NAME_TO_ID.keys())

    def __init__(self, coordinator: DreameDehumidifierCoordinator) -> None:
        """Initialize the dehumidifier entity."""
        super().__init__(coordinator, "dehumidifier")

    @property
    def is_on(self) -> bool | None:
        """Return True if the dehumidifier is actively working or preheating."""
        status = self._prop(PROP_STATUS)
        if status is None:
            return None
        return status in (STATUS_WORKING, STATUS_PREHEATING)

    @property
    def action(self) -> HumidifierAction | None:
        """Return the current operating action."""
        state = resolve_operating_state(self.coordinator.data)
        if state is None:
            return None
        if state == "working":
            return HumidifierAction.DRYING
        if state in ("preheating", "air_drying"):
            return HumidifierAction.IDLE
        return HumidifierAction.OFF

    @property
    def current_humidity(self) -> float | None:
        """Return the current ambient relative humidity."""
        return self._prop(PROP_HUMIDITY)

    @property
    def target_humidity(self) -> float | None:
        """Return the target humidity."""
        return self._prop(PROP_TARGET_HUMIDITY)

    @property
    def mode(self) -> str | None:
        """Return the active operating mode."""
        mode_id = self._prop(PROP_MODE)
        return MODE_ID_TO_NAME.get(mode_id)

    async def async_turn_on(self, **kwargs: object) -> None:
        """Turn the dehumidifier on."""
        await self.coordinator.async_set_property(*PROP_STATUS, STATUS_WORKING)

    async def async_turn_off(self, **kwargs: object) -> None:
        """Turn the dehumidifier off (standby)."""
        await self.coordinator.async_set_property(*PROP_STATUS, STATUS_STANDBY)

    async def async_set_humidity(self, humidity: int) -> None:
        """Set target relative humidity."""
        clamped = max(MIN_HUMIDITY, min(MAX_HUMIDITY, int(round(humidity))))
        await self.coordinator.async_set_property(*PROP_TARGET_HUMIDITY, clamped)

    async def async_set_mode(self, mode: str) -> None:
        """Set operating mode."""
        if mode not in MODE_NAME_TO_ID:
            raise ValueError(f"Unsupported mode: {mode}")
        await self.coordinator.async_set_property(*PROP_MODE, MODE_NAME_TO_ID[mode])
