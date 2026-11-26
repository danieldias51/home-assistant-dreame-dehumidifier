"""Base entity for Dreame Dehumidifier."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, PROP_SERIAL_NUMBER, SUPPORTED_MODELS
from .coordinator import DreameDehumidifierCoordinator


class DreameDehumidifierEntity(CoordinatorEntity[DreameDehumidifierCoordinator]):
    """Base entity shared across all Dreame Dehumidifier platforms."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: DreameDehumidifierCoordinator, key: str) -> None:
        """Initialize the base entity."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.did}_{key}"

    def _prop(self, prop: tuple[int, int], default: Any = None) -> Any:
        """Return the cached property value for (siid, piid)."""
        if not self.coordinator.data:
            return default
        return self.coordinator.data.get(prop, default)

    @property
    def device_info(self) -> DeviceInfo:
        """Return Home Assistant device metadata."""
        connections = {(CONNECTION_NETWORK_MAC, self.coordinator.mac)} if self.coordinator.mac else set()
        return DeviceInfo(
            identifiers={(DOMAIN, self.coordinator.did)},
            connections=connections,
            manufacturer="Dreame",
            model=SUPPORTED_MODELS.get(self.coordinator.model, self.coordinator.model),
            name=self.coordinator.device_name,
            sw_version=self.coordinator.fw_version,
            serial_number=self._prop(PROP_SERIAL_NUMBER),
        )
