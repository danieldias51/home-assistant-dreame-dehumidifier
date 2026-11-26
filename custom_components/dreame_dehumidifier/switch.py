"""Switch platform for Dreame Dehumidifier."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DreameDehumidifierConfigEntry
from .const import (
    PROP_AIR_DRY_MAINT,
    PROP_AUTO_DRY,
    PROP_CHILD_LOCK,
    PROP_KEYPRESS_TONE,
    PROP_PLASMA,
    PROP_STATUS,
    PROP_SWING,
    STATUS_STANDBY,
)
from .coordinator import DreameDehumidifierCoordinator, is_air_drying
from .entity import DreameDehumidifierEntity


@dataclass(frozen=True, kw_only=True)
class DreameSwitchEntityDescription(SwitchEntityDescription):
    """Describe a Dreame dehumidifier switch."""

    prop: tuple[int, int]


SWITCHES: tuple[DreameSwitchEntityDescription, ...] = (
    DreameSwitchEntityDescription(
        key="swing",
        name="Swing",
        prop=PROP_SWING,
        icon="mdi:weather-windy",
    ),
    DreameSwitchEntityDescription(
        key="child_lock",
        name="Child lock",
        prop=PROP_CHILD_LOCK,
        entity_category=EntityCategory.CONFIG,
        icon="mdi:lock",
    ),
    DreameSwitchEntityDescription(
        key="plasma_purification",
        name="Plasma purification",
        prop=PROP_PLASMA,
        icon="mdi:air-purifier",
    ),
    DreameSwitchEntityDescription(
        key="auto_dry_after_shutdown",
        name="Auto dry after shutdown",
        prop=PROP_AUTO_DRY,
        entity_category=EntityCategory.CONFIG,
        icon="mdi:hair-dryer",
    ),
    DreameSwitchEntityDescription(
        key="keypress_tone",
        name="Keypress tone",
        prop=PROP_KEYPRESS_TONE,
        entity_category=EntityCategory.CONFIG,
        icon="mdi:volume-high",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DreameDehumidifierConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Dreame dehumidifier switches."""
    coordinator = entry.runtime_data
    entities: list[SwitchEntity] = [DreameDehumidifierSwitchEntity(coordinator, desc) for desc in SWITCHES]
    entities.append(DreameAirDryingSwitchEntity(coordinator))
    async_add_entities(entities)


class DreameDehumidifierSwitchEntity(DreameDehumidifierEntity, SwitchEntity):
    """Representation of a Dreame dehumidifier boolean switch."""

    entity_description: DreameSwitchEntityDescription

    def __init__(
        self,
        coordinator: DreameDehumidifierCoordinator,
        description: DreameSwitchEntityDescription,
    ) -> None:
        """Initialize the switch entity."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        """Return True if the switch is on."""
        val = self._prop(self.entity_description.prop)
        if val is None:
            return None
        return bool(val)

    async def async_turn_on(self, **kwargs: object) -> None:
        """Turn the feature on."""
        await self.coordinator.async_set_property(*self.entity_description.prop, 1)

    async def async_turn_off(self, **kwargs: object) -> None:
        """Turn the feature off."""
        await self.coordinator.async_set_property(*self.entity_description.prop, 0)


class DreameAirDryingSwitchEntity(DreameDehumidifierEntity, SwitchEntity):
    """Unified switch to start air dry maintenance or stop active air drying."""

    _attr_name = "Air drying"
    _attr_icon = "mdi:fan-clock"

    def __init__(self, coordinator: DreameDehumidifierCoordinator) -> None:
        """Initialize the unified air drying switch."""
        super().__init__(coordinator, "air_drying")

    @property
    def is_on(self) -> bool | None:
        """Return True when air drying (post-shutdown or maintenance) is active."""
        return is_air_drying(self.coordinator.data)

    async def async_turn_on(self, **kwargs: object) -> None:
        """Start air dry maintenance."""
        await self.coordinator.async_set_property(*PROP_AIR_DRY_MAINT, 1)

    async def async_turn_off(self, **kwargs: object) -> None:
        """Stop active air drying (maintenance or post-shutdown)."""
        if self._prop(PROP_AIR_DRY_MAINT):
            try:
                await self.coordinator.async_set_properties(
                    [(*PROP_AIR_DRY_MAINT, 0), (*PROP_STATUS, STATUS_STANDBY)]
                )
                return
            except HomeAssistantError:
                pass
        await self.coordinator.async_set_property(*PROP_STATUS, STATUS_STANDBY)
