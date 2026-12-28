"""Tests für den Teil Theme und den Dialog, gegen ein echtes Home Assistant."""

from pathlib import Path

from homeassistant.components.frontend import async_get_theme_names
from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import issue_registry as ir

DOMAIN = "n3xus"
INCLUDE = "  themes: !include_dir_merge_named themes\n"


async def _add_theme(hass: HomeAssistant) -> str:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert result["type"] is FlowResultType.MENU
    assert result["menu_options"] == ["theme", "insights"]
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "theme"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "n3xus Theme"
    await hass.async_block_till_done()
    return result["result"].entry_id


async def test_add_disable_enable_remove(hass: HomeAssistant, config_dir: Path) -> None:
    """Der ganze Weg eines Teils: hinzufügen, abschalten, einschalten, löschen."""
    theme = config_dir / "themes" / "n3xus" / "n3xus.yaml"
    entry_id = await _add_theme(hass)
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry.unique_id == "theme"
    assert entry.state is ConfigEntryState.LOADED
    assert not entry.supports_options
    assert theme.is_file()
    assert async_get_theme_names(hass) == ["n3xus"]
    assert not ir.async_get(hass).async_get_issue(DOMAIN, "theme_not_included")

    await hass.config_entries.async_reload(entry_id)
    assert theme.is_file()

    await hass.config_entries.async_set_disabled_by(entry_id, ConfigEntryDisabler.USER)
    assert not theme.parent.exists()
    assert async_get_theme_names(hass) == []

    await hass.config_entries.async_set_disabled_by(entry_id, None)
    assert async_get_theme_names(hass) == ["n3xus"]

    await hass.config_entries.async_remove(entry_id)
    await hass.async_block_till_done()
    assert not theme.exists()
    assert async_get_theme_names(hass) == []


async def test_only_once(hass: HomeAssistant, config_dir: Path) -> None:
    """Ein eingerichteter Teil wird nicht nochmals angeboten."""
    await _add_theme(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert result["menu_options"] == ["insights"]

    # Home Insights ohne Recorder: der Eintrag meldet den Fehler, das Theme läuft weiter
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "insights"}
    )
    for data in ({"persons": ["person.anna"]}, {}, {}, {}, {}, {}):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], data
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert result["result"].state is ConfigEntryState.SETUP_ERROR
    assert "Recorder" in result["result"].reason
    assert async_get_theme_names(hass) == ["n3xus"]

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "all_parts_configured"


async def test_updates_file_and_keeps_others(
    hass: HomeAssistant, config_dir: Path
) -> None:
    """Eine alte Theme-Datei wird ersetzt, fremde Dateien bleiben liegen."""
    folder = config_dir / "themes" / "n3xus"
    folder.mkdir()
    (folder / "n3xus.yaml").write_text("n3xus:\n  primary-color: red\n")
    (folder / "eigenes.yaml").write_text("eigenes:\n  primary-color: blue\n")
    entry_id = await _add_theme(hass)
    assert "red" not in (folder / "n3xus.yaml").read_text()
    await hass.config_entries.async_remove(entry_id)
    await hass.async_block_till_done()
    assert async_get_theme_names(hass) == ["eigenes"]


async def test_not_included(hass: HomeAssistant, config_dir: Path) -> None:
    """Ohne eingebundenen Ordner sagt ein Hinweis, was zu tun ist."""
    config = config_dir / "configuration.yaml"
    complete = config.read_text()
    config.write_text(complete.replace(INCLUDE, ""))
    entry_id = await _add_theme(hass)
    assert ir.async_get(hass).async_get_issue(DOMAIN, "theme_not_included")

    config.write_text(complete)
    await hass.config_entries.async_reload(entry_id)
    assert not ir.async_get(hass).async_get_issue(DOMAIN, "theme_not_included")
