"""Config flow for Dreame Dehumidifier."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME

from .cloud import DreameHomeCloudProtocol
from .const import (
    ACCOUNT_TYPES,
    CONF_ACCOUNT_TYPE,
    CONF_AUTH_KEY,
    CONF_COUNTRY,
    CONF_DID,
    CONF_MAC,
    CONF_MODEL,
    COUNTRIES,
    DEFAULT_ACCOUNT_TYPE,
    DEFAULT_COUNTRY,
    DOMAIN,
    MODEL_PREFIX_DEHUM,
    SUPPORTED_MODELS,
)

_LOGGER = logging.getLogger(__name__)

USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_USERNAME): str,
        vol.Required(CONF_PASSWORD): str,
        vol.Required(CONF_COUNTRY, default=DEFAULT_COUNTRY): vol.In(COUNTRIES),
        vol.Required(CONF_ACCOUNT_TYPE, default=DEFAULT_ACCOUNT_TYPE): vol.In(ACCOUNT_TYPES),
    }
)


def _authenticate_and_list(
    username: str, password: str, account_type: str, country: str
) -> tuple[DreameHomeCloudProtocol, list[dict[str, Any]]]:
    """Authenticate against DreameHome cloud and return supported dehumidifier records."""
    cloud = DreameHomeCloudProtocol(username=username, password=password, account_type=account_type, country=country)
    try:
        if not cloud.login():
            return cloud, []
        devices = cloud.get_devices()
        dehumidifiers = [d for d in devices if str(d.get("model", "")).startswith(MODEL_PREFIX_DEHUM)]
        return cloud, dehumidifiers
    finally:
        cloud.disconnect()


class DreameDehumidifierConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Dreame Dehumidifier."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize flow state."""
        self._user_input: dict[str, Any] = {}
        self._devices: dict[str, dict[str, Any]] = {}
        self._auth_key: str | None = None
        self._reauth_entry: ConfigEntry | None = None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle the initial login step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            cloud, devices = await self.hass.async_add_executor_job(
                _authenticate_and_list,
                user_input[CONF_USERNAME],
                user_input[CONF_PASSWORD],
                user_input[CONF_ACCOUNT_TYPE],
                user_input[CONF_COUNTRY],
            )
            if cloud.auth_failed:
                errors["base"] = "invalid_auth"
            elif not cloud.logged_in and not devices and not cloud.auth_key:
                errors["base"] = "cannot_connect"
            elif not devices:
                errors["base"] = "no_devices_found"
            else:
                self._user_input = user_input
                self._auth_key = cloud.auth_key
                self._devices = {str(d["did"]): d for d in devices}

                if len(self._devices) == 1:
                    did = next(iter(self._devices))
                    return await self._create_entry_for_device(did)
                return await self.async_step_select_device()

        return self.async_show_form(step_id="user", data_schema=USER_SCHEMA, errors=errors)

    async def async_step_select_device(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Select which dehumidifier to configure when multiple are present."""
        if user_input is not None:
            return await self._create_entry_for_device(user_input[CONF_DID])

        options = {}
        for did, dev in self._devices.items():
            model = dev.get("model", "")
            display = dev.get("customName") or dev.get("deviceInfo", {}).get("displayName") or SUPPORTED_MODELS.get(
                model, model
            )
            options[did] = f"{display} ({model})"

        return self.async_show_form(
            step_id="select_device",
            data_schema=vol.Schema({vol.Required(CONF_DID): vol.In(options)}),
        )

    async def _create_entry_for_device(self, did: str) -> ConfigFlowResult:
        """Create the config entry for the chosen device."""
        dev = self._devices[did]
        model = str(dev.get("model", ""))
        title = (
            dev.get("customName")
            or dev.get("deviceInfo", {}).get("displayName")
            or SUPPORTED_MODELS.get(model, "Dreame Dehumidifier")
        )

        await self.async_set_unique_id(did)
        self._abort_if_unique_id_configured()

        data = {
            CONF_USERNAME: self._user_input[CONF_USERNAME],
            CONF_PASSWORD: self._user_input[CONF_PASSWORD],
            CONF_COUNTRY: self._user_input[CONF_COUNTRY],
            CONF_ACCOUNT_TYPE: self._user_input[CONF_ACCOUNT_TYPE],
            CONF_DID: did,
            CONF_MODEL: model,
            CONF_MAC: dev.get("mac"),
            CONF_AUTH_KEY: self._auth_key,
        }
        return self.async_create_entry(title=title, data=data)

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        """Handle reauthentication when credentials expire or change."""
        self._reauth_entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Confirm new credentials during reauth."""
        assert self._reauth_entry is not None
        errors: dict[str, str] = {}

        if user_input is not None:
            country = self._reauth_entry.data.get(CONF_COUNTRY, DEFAULT_COUNTRY)
            account_type = self._reauth_entry.data.get(CONF_ACCOUNT_TYPE, DEFAULT_ACCOUNT_TYPE)
            cloud, _ = await self.hass.async_add_executor_job(
                _authenticate_and_list,
                user_input[CONF_USERNAME],
                user_input[CONF_PASSWORD],
                account_type,
                country,
            )
            if cloud.auth_failed:
                errors["base"] = "invalid_auth"
            elif not cloud.auth_key and not cloud.logged_in:
                errors["base"] = "cannot_connect"
            else:
                new_data = {
                    **self._reauth_entry.data,
                    CONF_USERNAME: user_input[CONF_USERNAME],
                    CONF_PASSWORD: user_input[CONF_PASSWORD],
                    CONF_AUTH_KEY: cloud.auth_key,
                }
                self.hass.config_entries.async_update_entry(self._reauth_entry, data=new_data)
                await self.hass.config_entries.async_reload(self._reauth_entry.entry_id)
                return self.async_abort(reason="reauth_successful")

        schema = vol.Schema(
            {
                vol.Required(CONF_USERNAME, default=self._reauth_entry.data.get(CONF_USERNAME, "")): str,
                vol.Required(CONF_PASSWORD): str,
            }
        )
        return self.async_show_form(step_id="reauth_confirm", data_schema=schema, errors=errors)
