"""Config flow for RuCaptcha / 2Captcha integration."""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult

from .api import CaptchaApiError, CaptchaAuthError, get_balance
from .const import API_DOMAINS, CURRENCIES, DEFAULT_API_DOMAIN, DOMAIN

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required("api_key"): str,
        vol.Optional("api_domain", default=DEFAULT_API_DOMAIN): vol.In(list(API_DOMAINS.keys())),
        vol.Optional("update_interval", default=1): vol.All(vol.Coerce(int), vol.Range(min=1, max=1440)),
        vol.Optional("currency", default="RUB"): vol.In(CURRENCIES),
    }
)


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for RuCaptcha."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        """Get the options flow for this handler."""
        return OptionsFlowHandler()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            api_domain = user_input["api_domain"]
            try:
                await self.hass.async_add_executor_job(
                    get_balance, user_input["api_key"], api_domain
                )
            except CaptchaAuthError:
                errors["base"] = "invalid_auth"
            except CaptchaApiError as err:
                _LOGGER.warning("Cannot read the balance from %s: %s", api_domain, err)
                errors["base"] = "cannot_connect"
            except Exception:  # pylint: disable=broad-except
                _LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"
            else:
                self._async_abort_entries_match({"api_domain": api_domain})
                return self.async_create_entry(
                    title=API_DOMAINS[api_domain], data=user_input
                )

        return self.async_show_form(
            step_id="user", data_schema=STEP_USER_DATA_SCHEMA, errors=errors
        )


class OptionsFlowHandler(config_entries.OptionsFlowWithReload):
    """Handle options flow for RuCaptcha."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle options flow."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        options_schema = vol.Schema(
            {
                vol.Optional(
                    "update_interval",
                    default=self.config_entry.options.get(
                        "update_interval", self.config_entry.data.get("update_interval", 1)
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=1440)),
                vol.Optional(
                    "currency",
                    default=self.config_entry.options.get(
                        "currency", self.config_entry.data.get("currency", "RUB")
                    ),
                ): vol.In(CURRENCIES),
            }
        )

        return self.async_show_form(step_id="init", data_schema=options_schema)
