"""Config flow for Even Agent."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    ConversationAgentSelector,
    EntitySelector,
    EntitySelectorConfig,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import (
    CONF_AGENT_ID,
    CONF_LOCAL_FIRST,
    CONF_PC_SWITCH,
    CONF_RELAY_PREFIXES,
    CONF_RELAY_SECRET,
    CONF_RELAY_URL,
    DEFAULT_AGENT_ID,
    DEFAULT_LOCAL_FIRST,
    DEFAULT_PC_SWITCH,
    DEFAULT_RELAY_PREFIXES,
    DOMAIN,
)


def _schema(defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(
                CONF_AGENT_ID,
                default=defaults.get(CONF_AGENT_ID, DEFAULT_AGENT_ID),
            ): ConversationAgentSelector(),
            vol.Required(
                CONF_LOCAL_FIRST,
                default=defaults.get(CONF_LOCAL_FIRST, DEFAULT_LOCAL_FIRST),
            ): BooleanSelector(),
            vol.Optional(
                CONF_RELAY_URL,
                description={"suggested_value": defaults.get(CONF_RELAY_URL, "")},
            ): TextSelector(TextSelectorConfig(type=TextSelectorType.URL)),
            vol.Optional(
                CONF_RELAY_SECRET,
                description={"suggested_value": defaults.get(CONF_RELAY_SECRET, "")},
            ): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
            vol.Required(
                CONF_RELAY_PREFIXES,
                default=defaults.get(CONF_RELAY_PREFIXES, DEFAULT_RELAY_PREFIXES),
            ): TextSelector(),
            vol.Optional(
                CONF_PC_SWITCH,
                description={
                    "suggested_value": defaults.get(CONF_PC_SWITCH, DEFAULT_PC_SWITCH)
                },
            ): EntitySelector(EntitySelectorConfig(domain=["switch", "button"])),
        }
    )


class EvenAgentConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle setup."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title="Even Agent", data={}, options=user_input)
        return self.async_show_form(step_id="user", data_schema=_schema({}))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return EvenAgentOptionsFlow()


class EvenAgentOptionsFlow(OptionsFlow):
    """Change the agent or local-first setting."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init", data_schema=_schema(dict(self.config_entry.options))
        )
