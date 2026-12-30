"""Config flow for RuCaptcha / 2Captcha integration."""
from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import CaptchaApiError, CaptchaAuthError, get_balance
from .const import API_DOMAINS, CURRENCIES, DEFAULT_API_DOMAIN, DEFAULT_CURRENCIES, DOMAIN
from .coordinator import entry_currency

_LOGGER = logging.getLogger(__name__)

API_KEY_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
USER_SCHEMA = vol.Schema(
    {
        vol.Required("api_domain", default=DEFAULT_API_DOMAIN): vol.In(API_DOMAINS),
        vol.Required("api_key"): API_KEY_SELECTOR,
    }
)
API_KEY_SCHEMA = vol.Schema({vol.Required("api_key"): API_KEY_SELECTOR})


class CaptchaConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add a service, and replace its API key."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> CaptchaOptionsFlow:
        """Get the options flow for this handler."""
        return CaptchaOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add a service."""
        errors: dict[str, str] = {}
        if user_input is not None:
            api_domain = user_input["api_domain"]
            self._async_abort_entries_match({"api_domain": api_domain})
            errors = await self._async_check_api_key(user_input["api_key"], api_domain)
            if not errors:
                return self.async_create_entry(
                    title=API_DOMAINS[api_domain],
                    data=user_input | {"currency": DEFAULT_CURRENCIES[api_domain]},
                )

        return self.async_show_form(
            step_id="user", data_schema=USER_SCHEMA, errors=errors
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Ask for a new API key after the service rejected the stored one."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Replace a rejected API key."""
        return await self._async_step_new_api_key(
            "reauth_confirm", self._get_reauth_entry(), user_input
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Replace the API key at the user's request."""
        return await self._async_step_new_api_key(
            "reconfigure", self._get_reconfigure_entry(), user_input
        )

    async def _async_step_new_api_key(
        self, step_id: str, entry: ConfigEntry, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        """Ask for an API key, check it and store it in the entry."""
        api_domain = entry.data["api_domain"]
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = await self._async_check_api_key(user_input["api_key"], api_domain)
            if not errors:
                return self.async_update_reload_and_abort(
                    entry, data_updates={"api_key": user_input["api_key"]}
                )

        return self.async_show_form(
            step_id=step_id,
            data_schema=API_KEY_SCHEMA,
            errors=errors,
            description_placeholders={"service": API_DOMAINS[api_domain]},
        )

    async def _async_check_api_key(self, api_key: str, api_domain: str) -> dict[str, str]:
        """Read the balance once; return the form errors."""
        try:
            await get_balance(async_get_clientsession(self.hass), api_key, api_domain)
        except CaptchaAuthError:
            return {"base": "invalid_auth"}
        except CaptchaApiError as err:
            _LOGGER.warning("Cannot read the balance from %s: %s", api_domain, err)
            return {"base": "cannot_connect"}
        except Exception:  # noqa: BLE001
            _LOGGER.exception("Unexpected error while checking the API key")
            return {"base": "unknown"}
        return {}


class CaptchaOptionsFlow(OptionsFlowWithReload):
    """Change the currency label."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the options form."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        options_schema = vol.Schema(
            {
                vol.Required(
                    "currency", default=entry_currency(self.config_entry)
                ): vol.In(CURRENCIES),
            }
        )
        return self.async_show_form(step_id="init", data_schema=options_schema)
