"""Dreame Dehumidifier Home Assistant integration."""

from __future__ import annotations

from typing import TypeAlias

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .coordinator import DreameDehumidifierCoordinator

PLATFORMS: list[Platform] = [
    Platform.HUMIDIFIER,
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.SELECT,
    Platform.SWITCH,
    Platform.NUMBER,
]

DreameDehumidifierConfigEntry: TypeAlias = ConfigEntry[DreameDehumidifierCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: DreameDehumidifierConfigEntry) -> bool:
    """Set up Dreame Dehumidifier from a config entry."""
    coordinator = DreameDehumidifierCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: DreameDehumidifierConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        await hass.async_add_executor_job(entry.runtime_data.protocol.disconnect)
    return unload_ok
