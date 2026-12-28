"""Das n3xus-Theme.

Home Assistant kennt nur Themes aus der Konfiguration. Darum legt dieser Teil die
Datei unter themes/n3xus/ ab und lädt die Themes neu.
"""

from pathlib import Path

from homeassistant.components.frontend import (
    DOMAIN as FRONTEND_DOMAIN,
    async_get_theme_names,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError
from homeassistant.helpers import issue_registry as ir
from homeassistant.util.file import write_utf8_file_atomic

from ..const import DOMAIN

THEME_NAME = "n3xus"
ISSUE_NOT_INCLUDED = "theme_not_included"
_SOURCE = Path(__file__).parent / "n3xus.yaml"


def _target(hass: HomeAssistant) -> Path:
    return Path(hass.config.path("themes", "n3xus", "n3xus.yaml"))


def _write(target: Path) -> bool:
    """Die Theme-Datei ablegen und melden, ob sie sich geändert hat."""
    content = _SOURCE.read_text(encoding="utf-8")
    if target.is_file() and target.read_text(encoding="utf-8") == content:
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    write_utf8_file_atomic(str(target), content)
    return True


def _remove(target: Path) -> bool:
    """Die Theme-Datei entfernen, fremde Dateien im Ordner bleiben."""
    if not target.is_file():
        return False
    target.unlink()
    if not any(target.parent.iterdir()):
        target.parent.rmdir()
    return True


async def _reload(hass: HomeAssistant) -> None:
    await hass.services.async_call(FRONTEND_DOMAIN, "reload_themes", blocking=True)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Das Theme ablegen und laden."""
    try:
        changed = await hass.async_add_executor_job(_write, _target(hass))
        if changed or THEME_NAME not in async_get_theme_names(hass):
            await _reload(hass)
    except (OSError, HomeAssistantError) as err:
        raise ConfigEntryNotReady(f"Theme nicht geladen: {err}") from err

    if THEME_NAME in async_get_theme_names(hass):
        ir.async_delete_issue(hass, DOMAIN, ISSUE_NOT_INCLUDED)
    else:
        ir.async_create_issue(
            hass,
            DOMAIN,
            ISSUE_NOT_INCLUDED,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_NOT_INCLUDED,
        )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Das Theme nur beim Deaktivieren entfernen.

    Bei einem blossen Neuladen bleibt es liegen, sonst fiele ein als Standard
    gewähltes Theme auf das von Home Assistant zurück.
    """
    if entry.disabled_by:
        await async_remove_entry(hass, entry)
    return True


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Das Theme entfernen."""
    ir.async_delete_issue(hass, DOMAIN, ISSUE_NOT_INCLUDED)
    if await hass.async_add_executor_job(_remove, _target(hass)):
        await _reload(hass)
