"""Die Integration n3xus: Theme und weitere Teile, einzeln abschaltbar."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN
from .parts import PARTS, part_of

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Einrichten, was unabhängig von den Einträgen gilt, zum Beispiel Dienste."""
    for part in PARTS.values():
        if setup := getattr(part, "async_setup", None):
            await setup(hass, config)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Den Teil dieses Eintrags einrichten."""
    return await part_of(entry).async_setup_entry(hass, entry)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Den Teil dieses Eintrags entladen."""
    return await part_of(entry).async_unload_entry(hass, entry)


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Aufräumen, nachdem der Eintrag gelöscht wurde."""
    if remove := getattr(part_of(entry), "async_remove_entry", None):
        await remove(hass, entry)
