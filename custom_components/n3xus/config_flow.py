"""Einrichtungsdialog: zuerst den Teil wählen, dann dessen eigene Schritte."""

from collections.abc import Mapping
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers.schema_config_entry_flow import (
    SchemaCommonFlowHandler,
    SchemaConfigFlowHandler,
    SchemaFlowFormStep,
    SchemaFlowMenuStep,
    SchemaFlowStep,
    SchemaOptionsFlowHandlerWithReload,
)

from .const import DOMAIN
from .parts import FLOWS


async def _available_parts(handler: SchemaCommonFlowHandler) -> list[str]:
    """Die Teile, die es noch nicht als Eintrag gibt."""
    configured = handler.parent_handler._async_current_ids()  # noqa: SLF001
    return [part for part in FLOWS if part not in configured]


_CONFIG_FLOW: dict[str, SchemaFlowStep] = {"user": SchemaFlowMenuStep(_available_parts)}
for _flow in FLOWS.values():
    _CONFIG_FLOW |= _flow.CONFIG_STEPS


class N3xusConfigFlow(SchemaConfigFlowHandler, domain=DOMAIN):
    """Einrichtungsdialog von n3xus."""

    config_flow = _CONFIG_FLOW

    async def async_start_part(
        self, part: str, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        """Den ersten Schritt eines Teils zeigen, jeden Teil gibt es nur einmal."""
        await self.async_set_unique_id(part)
        self._abort_if_unique_id_configured()
        return await self._common_handler.async_step(part, user_input)

    @callback
    def async_config_entry_title(self, options: Mapping[str, Any]) -> str:
        """Der Titel des Eintrags."""
        return FLOWS[str(self.unique_id)].TITLE

    @classmethod
    @callback
    def async_supports_options_flow(cls, config_entry: ConfigEntry) -> bool:
        """Nur Teile mit Einstellungen haben einen Dialog dafür."""
        return bool(FLOWS[str(config_entry.unique_id)].OPTIONS_STEPS)


def _first_step(part: str) -> Any:
    async def _step(
        self: N3xusConfigFlow, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self.async_start_part(part, user_input)

    return _step


@callback
def _options_flow(config_entry: ConfigEntry) -> OptionsFlow:
    part = str(config_entry.unique_id)
    return SchemaOptionsFlowHandlerWithReload(
        config_entry,
        {"init": SchemaFlowFormStep(next_step=part), **FLOWS[part].OPTIONS_STEPS},
    )


async def _step_user(
    self: N3xusConfigFlow, user_input: dict[str, Any] | None = None
) -> ConfigFlowResult:
    if not await _available_parts(self._common_handler):
        return self.async_abort(reason="all_parts_configured")
    return await self._common_handler.async_step("user", user_input)


# SchemaConfigFlowHandler legt diese Methoden beim Anlegen der Klasse selbst an,
# darum lassen sie sich erst danach ersetzen
N3xusConfigFlow.async_step_user = _step_user
N3xusConfigFlow.async_get_options_flow = staticmethod(_options_flow)
for _part in FLOWS:
    setattr(N3xusConfigFlow, f"async_step_{_part}", _first_step(_part))
