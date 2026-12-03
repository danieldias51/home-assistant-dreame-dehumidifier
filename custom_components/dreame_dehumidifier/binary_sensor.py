"""Binary sensor platform for Dreame Dehumidifier."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DreameDehumidifierConfigEntry
from .const import (
    FAULT_WATER_TANK_FULL,
    PROP_AIR_DRY_REMAINING,
    PROP_FAULT,
    PROP_PREHEATING,
)
from .coordinator import DreameDehumidifierCoordinator
from .entity import DreameDehumidifierEntity


@dataclass(frozen=True, kw_only=True)
class DreameBinarySensorEntityDescription(BinarySensorEntityDescription):
    """Describe a Dreame dehumidifier binary sensor."""

    prop: tuple[int, int]
    is_on_fn: Callable[[Any], bool]


BINARY_SENSORS: tuple[DreameBinarySensorEntityDescription, ...] = (
    DreameBinarySensorEntityDescription(
        key="water_tank_full",
        name="Water tank full",
        prop=PROP_FAULT,
        device_class=BinarySensorDeviceClass.PROBLEM,
        icon="mdi:cup-water",
        is_on_fn=lambda v: v == FAULT_WATER_TANK_FULL,
    ),
    DreameBinarySensorEntityDescription(
        key="preheating",
        name="Preheating",
        prop=PROP_PREHEATING,
        device_class=BinarySensorDeviceClass.HEAT,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=lambda v: bool(v),
    ),
    DreameBinarySensorEntityDescription(
        key="air_drying",
        name="Air drying",
        prop=PROP_AIR_DRY_REMAINING,
        device_class=BinarySensorDeviceClass.RUNNING,
        is_on_fn=lambda v: bool(v and v > 0),
    ),
    DreameBinarySensorEntityDescription(
        key="fault",
        name="Fault",
        prop=PROP_FAULT,
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=lambda v: bool(v and v != 0),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DreameDehumidifierConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Dreame dehumidifier binary sensors."""
    coordinator = entry.runtime_data
    async_add_entities(DreameDehumidifierBinarySensorEntity(coordinator, desc) for desc in BINARY_SENSORS)


class DreameDehumidifierBinarySensorEntity(DreameDehumidifierEntity, BinarySensorEntity):
    """Representation of a Dreame dehumidifier binary sensor."""

    entity_description: DreameBinarySensorEntityDescription

    def __init__(
        self,
        coordinator: DreameDehumidifierCoordinator,
        description: DreameBinarySensorEntityDescription,
    ) -> None:
        """Initialize binary sensor entity."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        """Return True if the binary sensor condition is active."""
        val = self._prop(self.entity_description.prop)
        if val is None:
            return None
        return self.entity_description.is_on_fn(val)
