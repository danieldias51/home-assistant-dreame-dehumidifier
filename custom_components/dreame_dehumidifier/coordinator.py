"""DataUpdateCoordinator and MQTT push handler for Dreame Dehumidifier."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .cloud import DreameHomeCloudProtocol
from .const import (
    ALL_PROPERTIES,
    CONF_ACCOUNT_TYPE,
    CONF_AUTH_KEY,
    CONF_COUNTRY,
    CONF_DID,
    CONF_MAC,
    CONF_MODEL,
    DEFAULT_ACCOUNT_TYPE,
    DEFAULT_COUNTRY,
    DEFAULT_POLL_INTERVAL_SECONDS,
    DOMAIN,
    PROP_AIR_DRY_MAINT,
    PROP_AIR_DRY_REMAINING,
    PROP_PREHEATING,
    PROP_STATUS,
    STATUS_AIR_DRYING,
    STATUS_MAP,
    STATUS_PREHEATING,
    STATUS_STANDBY,
    STATUS_WORKING,
    SUPPORTED_MODELS,
)

_LOGGER = logging.getLogger(__name__)


def is_air_drying(data: dict[tuple[int, int], Any] | None) -> bool | None:
    """Return True if air drying (post-shutdown or maintenance) is active."""
    if not data:
        return None
    if (
        PROP_AIR_DRY_REMAINING not in data
        and PROP_AIR_DRY_MAINT not in data
        and PROP_STATUS not in data
    ):
        return None
    return (
        (data.get(PROP_AIR_DRY_REMAINING) or 0) > 0
        or bool(data.get(PROP_AIR_DRY_MAINT))
        or data.get(PROP_STATUS) == STATUS_AIR_DRYING
    )


def resolve_operating_state(data: dict[tuple[int, int], Any] | None) -> str | None:
    """Resolve effective operating state across preheating and post-shutdown air drying."""
    if not data:
        return None
    status = data.get(PROP_STATUS)
    if status is None:
        return None
    if status == STATUS_STANDBY and (data.get(PROP_AIR_DRY_REMAINING) or 0) > 0:
        return STATUS_MAP[STATUS_AIR_DRYING]
    if status == STATUS_PREHEATING and data.get(PROP_PREHEATING) == 0:
        return STATUS_MAP[STATUS_WORKING]
    return STATUS_MAP.get(status)


def parse_mqtt_payload(data: dict[str, Any]) -> dict[tuple[int, int], Any]:
    """Extract (siid, piid) -> value updates from a DreameHome MQTT message."""
    updates: dict[tuple[int, int], Any] = {}
    if not isinstance(data, dict):
        return updates

    method = data.get("method")
    params = data.get("params")

    if method == "properties_changed" and isinstance(params, list):
        for item in params:
            if isinstance(item, dict) and "siid" in item and "piid" in item and "value" in item:
                updates[(int(item["siid"]), int(item["piid"]))] = item["value"]
    elif method == "event_occured" and isinstance(params, dict):
        siid = params.get("siid")
        arguments = params.get("arguments")
        if siid is not None and isinstance(arguments, list):
            for arg in arguments:
                if isinstance(arg, dict) and "piid" in arg and "value" in arg:
                    updates[(int(siid), int(arg["piid"]))] = arg["value"]

    return updates


class DreameDehumidifierCoordinator(DataUpdateCoordinator[dict[tuple[int, int], Any]]):
    """Manage DreameHome cloud polling and real-time MQTT push updates."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{entry.data[CONF_DID]}",
            update_interval=timedelta(seconds=DEFAULT_POLL_INTERVAL_SECONDS),
        )
        self.config_entry = entry
        self.did: str = str(entry.data[CONF_DID])
        self.model: str = str(entry.data.get(CONF_MODEL, "dreame.dehum.u2512"))
        self.mac: str | None = entry.data.get(CONF_MAC)
        self.device_name: str = entry.title or SUPPORTED_MODELS.get(self.model, "Dreame Dehumidifier")
        self.fw_version: str | None = None
        self.device_meta: dict[str, Any] = {}

        self.protocol = DreameHomeCloudProtocol(
            username=entry.data[CONF_USERNAME],
            password=entry.data[CONF_PASSWORD],
            account_type=entry.data.get(CONF_ACCOUNT_TYPE, DEFAULT_ACCOUNT_TYPE),
            country=entry.data.get(CONF_COUNTRY, DEFAULT_COUNTRY),
            auth_key=entry.data.get(CONF_AUTH_KEY),
            did=self.did,
        )
        self._mqtt_started = False

    def _sync_update(self) -> tuple[dict[str, Any] | None, dict[tuple[int, int], Any]]:
        """Run blocking login, MQTT connect, and property fetch in executor."""
        if not self.protocol.logged_in:
            if not self.protocol.login():
                if self.protocol.auth_failed:
                    raise ConfigEntryAuthFailed("Invalid DreameHome credentials")
                raise UpdateFailed("Failed to authenticate with DreameHome cloud")

        info: dict[str, Any] | None = None
        if not self._mqtt_started or not self.protocol.connected:
            info = self.protocol.connect(
                message_callback=self._on_mqtt_message,
                connected_callback=self._on_mqtt_connected,
            )
            if info is None:
                raise UpdateFailed("Failed to fetch DreameHome device info")
            self._mqtt_started = True
        else:
            info = self.protocol.get_device_info()

        props = self.protocol.get_properties(ALL_PROPERTIES)
        if not props and self.data:
            props = dict(self.data)
        elif not props:
            raise UpdateFailed("Failed to read dehumidifier properties from DreameHome cloud")

        return info, props

    async def _async_update_data(self) -> dict[tuple[int, int], Any]:
        """Fetch latest device properties and maintain MQTT connection."""
        info, props = await self.hass.async_add_executor_job(self._sync_update)
        if info:
            self.device_meta = info
            self.fw_version = info.get("fw_ver") or info.get("ver")
            if not self.mac and info.get("mac"):
                self.mac = info.get("mac")

        if self.protocol.auth_key and self.protocol.auth_key != self.config_entry.data.get(CONF_AUTH_KEY):
            new_data = {**self.config_entry.data, CONF_AUTH_KEY: self.protocol.auth_key}
            self.hass.config_entries.async_update_entry(self.config_entry, data=new_data)

        merged = dict(self.data or {})
        merged.update(props)
        return merged

    def _on_mqtt_connected(self) -> None:
        """Handle MQTT connection established on protocol worker thread."""
        _LOGGER.debug("DreameHome MQTT connected for %s", self.did)

    def _on_mqtt_message(self, data: dict[str, Any]) -> None:
        """Receive MQTT push payload on protocol worker thread and forward to event loop."""
        self.hass.loop.call_soon_threadsafe(self._handle_mqtt_data, data)

    @callback
    def _handle_mqtt_data(self, data: dict[str, Any]) -> None:
        """Apply MQTT property changes on the Home Assistant event loop."""
        updates = parse_mqtt_payload(data)
        if not updates:
            return
        merged = dict(self.data or {})
        merged.update(updates)
        preheat_ended = (
            updates.get(PROP_PREHEATING) == 0
            and merged.get(PROP_STATUS) == STATUS_PREHEATING
        )
        if preheat_ended:
            merged[PROP_STATUS] = STATUS_WORKING
        self.async_set_updated_data(merged)
        if preheat_ended:
            self.hass.async_create_task(self._async_delayed_refresh(1.0))

    def _sync_set_properties(self, items: list[tuple[int, int, Any]]) -> list[dict[str, Any]] | None:
        """Send set_properties synchronously in executor."""
        if not self.protocol.logged_in and not self.protocol.login():
            return None
        if not self.protocol.connected:
            self.protocol.connect(
                message_callback=self._on_mqtt_message,
                connected_callback=self._on_mqtt_connected,
            )
        return self.protocol.set_properties(items)

    async def async_set_properties(self, items: list[tuple[int, int, Any]]) -> None:
        """Set multiple (siid, piid, value) properties on the device."""
        res = await self.hass.async_add_executor_job(self._sync_set_properties, items)
        if not res or not all(item.get("code") == 0 for item in res):
            raise HomeAssistantError(f"Failed to set Dreame dehumidifier properties {items}: {res}")

        merged = dict(self.data or {})
        for siid, piid, value in items:
            merged[(siid, piid)] = value
        self.async_set_updated_data(merged)

        if any((s, p) in (PROP_STATUS, PROP_AIR_DRY_MAINT) for s, p, _ in items):
            self.hass.async_create_task(self._async_delayed_refresh())

    async def _async_delayed_refresh(self, delay: float = 2.0) -> None:
        """Re-read properties briefly after power transitions to catch derived states (e.g. post-shutdown air dry)."""
        await asyncio.sleep(delay)
        try:
            props = await self.hass.async_add_executor_job(self.protocol.get_properties, ALL_PROPERTIES)
        except Exception:
            _LOGGER.debug("Delayed refresh after command failed", exc_info=True)
            return
        if props:
            merged = dict(self.data or {})
            merged.update(props)
            self.async_set_updated_data(merged)

    async def async_set_property(self, siid: int, piid: int, value: Any) -> None:
        """Set a single (siid, piid) property on the device."""
        await self.async_set_properties([(siid, piid, value)])
