"""Home Insights: Kennzahlen über das Leben zuhause aus dem Recorder."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ConfigEntryError
from homeassistant.helpers.typing import ConfigType

from ..const import DOMAIN
from .const import CONF_SIDEBAR, SERVICE_REFRESH
from .coordinator import InsightsCoordinator
from .dashboard import async_register_dashboard, async_remove_dashboard, async_remove_frontend, async_setup_frontend

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR]

type InsightsConfigEntry = ConfigEntry[InsightsCoordinator]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Dienst zum sofortigen Neuberechnen registrieren."""

    async def _refresh(call: ServiceCall) -> None:
        for entry in hass.config_entries.async_entries(DOMAIN):
            # Unter der Domain liegen auch die Einträge der anderen Teile
            coord = getattr(entry, "runtime_data", None)
            if entry.state is ConfigEntryState.LOADED and isinstance(coord, InsightsCoordinator):
                coord.clear_cache()
                await coord.async_refresh()

    hass.services.async_register(DOMAIN, SERVICE_REFRESH, _refresh)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: InsightsConfigEntry) -> bool:
    # Nur dieser Teil braucht den Recorder, darum steht er nicht unter dependencies
    if "recorder" not in hass.config.components:
        raise ConfigEntryError("Home Insights braucht den Recorder: `recorder:` oder `default_config:` in der configuration.yaml")
    coord = InsightsCoordinator(hass, entry)
    await coord.async_config_entry_first_refresh()
    entry.runtime_data = coord
    await async_setup_frontend(hass)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    if entry.options.get(CONF_SIDEBAR, True):
        async_register_dashboard(hass, "Insights")
    return True


async def async_unload_entry(hass: HomeAssistant, entry: InsightsConfigEntry) -> bool:
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    async_remove_dashboard(hass)
    async_remove_frontend(hass)
    return True
