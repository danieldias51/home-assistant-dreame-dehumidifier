"""Sensor platform for Dreame Dehumidifier."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, PERCENTAGE, UnitOfTemperature, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DreameDehumidifierConfigEntry
from .const import (
    PROP_AIR_DRY_REMAINING,
    PROP_FAULT,
    PROP_HUMIDITY,
    PROP_STATUS,
    PROP_TEMPERATURE,
    PROP_TIMER_REMAINING,
    STATUS_MAP,
)
from .coordinator import DreameDehumidifierCoordinator, resolve_operating_state
from .entity import DreameDehumidifierEntity


@dataclass(frozen=True, kw_only=True)
class DreameSensorEntityDescription(SensorEntityDescription):
    """Describe a Dreame dehumidifier sensor entity."""

    prop: tuple[int, int]
    value_fn: Callable[[Any], Any] = lambda v: v
    state_fn: Callable[[dict[tuple[int, int], Any] | None], Any] | None = None


SENSORS: tuple[DreameSensorEntityDescription, ...] = (
    DreameSensorEntityDescription(
        key="humidity",
        name="Humidity",
        prop=PROP_HUMIDITY,
        device_class=SensorDeviceClass.HUMIDITY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    DreameSensorEntityDescription(
        key="temperature",
        name="Temperature",
        prop=PROP_TEMPERATURE,
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    DreameSensorEntityDescription(
        key="operating_state",
        translation_key="operating_state",
        prop=PROP_STATUS,
        device_class=SensorDeviceClass.ENUM,
        options=list(STATUS_MAP.values()),
        state_fn=resolve_operating_state,
        icon="mdi:state-machine",
    ),
    DreameSensorEntityDescription(
        key="air_dry_remaining",
        name="Air dry remaining",
        prop=PROP_AIR_DRY_REMAINING,
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:timer-sand",
    ),
    DreameSensorEntityDescription(
        key="timer_remaining",
        name="Timer remaining",
        prop=PROP_TIMER_REMAINING,
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS,
        icon="mdi:timer-outline",
    ),
    DreameSensorEntityDescription(
        key="fault_code",
        name="Fault code",
        prop=PROP_FAULT,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:alert-circle-outline",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DreameDehumidifierConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Dreame dehumidifier sensors."""
    coordinator = entry.runtime_data
    async_add_entities(DreameDehumidifierSensorEntity(coordinator, desc) for desc in SENSORS)


class DreameDehumidifierSensorEntity(DreameDehumidifierEntity, SensorEntity):
    """Representation of a Dreame dehumidifier sensor."""

    entity_description: DreameSensorEntityDescription

    def __init__(
        self,
        coordinator: DreameDehumidifierCoordinator,
        description: DreameSensorEntityDescription,
    ) -> None:
        """Initialize sensor entity."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        """Return the sensor value."""
        if self.entity_description.state_fn is not None:
            return self.entity_description.state_fn(self.coordinator.data)
        val = self._prop(self.entity_description.prop)
        if val is None:
            return None
        return self.entity_description.value_fn(val)
