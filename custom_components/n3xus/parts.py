"""Die Teile der Integration.

Jeder Teil ist ein Unterordner und ein eigener Konfigurationseintrag, dessen
unique_id der Name des Teils ist. So lässt er sich in Home Assistant einzeln
hinzufügen, deaktivieren und löschen.

Ein Teil bringt mit:
- in __init__.py: async_setup_entry und async_unload_entry, bei Bedarf auch
  async_remove_entry und async_setup
- in flow.py: TITLE, CONFIG_STEPS und OPTIONS_STEPS. Der erste Schritt heisst wie
  der Teil, alle weiteren <teil>_<name>. Leere OPTIONS_STEPS: keine Einstellungen.
"""

from types import ModuleType

from homeassistant.config_entries import ConfigEntry

from . import insights, theme
from .insights import flow as insights_flow
from .theme import flow as theme_flow

PARTS: dict[str, ModuleType] = {"theme": theme, "insights": insights}
FLOWS: dict[str, ModuleType] = {"theme": theme_flow, "insights": insights_flow}


def part_of(entry: ConfigEntry) -> ModuleType:
    """Den Teil zu einem Konfigurationseintrag liefern."""
    return PARTS[str(entry.unique_id)]
