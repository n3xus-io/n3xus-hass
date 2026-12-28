"""Persönliches Dashboard: Oberfläche bereitstellen und in der Seitenleiste anmelden."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.json import json_bytes, json_fragment

from ..const import DOMAIN
from .const import PART, VERSION

_LOGGER = logging.getLogger(__name__)

URL_PATH = "home-insights"
STATIC_URL = f"/{DOMAIN}_{PART}_static"
JS_URL = f"{STATIC_URL}/home-insights.js?v={VERSION}"
DATA_FRONTEND = f"{DOMAIN}_{PART}_frontend"
DASHBOARD_CONFIG = {"strategy": {"type": "custom:home-insights"}}


async def async_setup_frontend(hass: HomeAssistant) -> None:
    """Karte und Dashboard-Vorlage für den Browser bereitstellen."""
    if "http" not in hass.config.components:
        return
    if not hass.data.get(DATA_FRONTEND):  # Pfade lassen sich nur einmal pro Start anmelden
        from homeassistant.components.http import StaticPathConfig  # noqa: PLC0415

        hass.data[DATA_FRONTEND] = True
        await hass.http.async_register_static_paths(
            [StaticPathConfig(STATIC_URL, str(Path(__file__).parent / "frontend"), cache_headers=False)]
        )
    if "frontend" in hass.config.components:
        from homeassistant.components.frontend import add_extra_js_url  # noqa: PLC0415

        add_extra_js_url(hass, JS_URL)


@callback
def async_remove_frontend(hass: HomeAssistant) -> None:
    """Die Oberfläche nicht mehr laden, wenn der Teil ausgeschaltet ist."""
    if "frontend" in hass.config.components:
        from homeassistant.components.frontend import remove_extra_js_url  # noqa: PLC0415

        remove_extra_js_url(hass, JS_URL)


def _dashboard_class():
    from homeassistant.components.lovelace.dashboard import LovelaceConfig  # noqa: PLC0415

    class InsightsDashboard(LovelaceConfig):
        """Schreibgeschütztes Dashboard, das sich aus der Vorlage selbst aufbaut."""

        def __init__(self, hass: HomeAssistant, title: str) -> None:
            super().__init__(hass, URL_PATH, {"mode": "yaml", "title": title, "icon": "mdi:chart-box-outline",
                                              "show_in_sidebar": True, "require_admin": False})

        @property
        def mode(self) -> str:
            return "yaml"

        async def async_get_info(self) -> dict[str, Any]:
            return {"mode": self.mode, "views": 0}

        async def async_load(self, force: bool) -> dict[str, Any]:
            return DASHBOARD_CONFIG

        async def async_json(self, force: bool) -> json_fragment:
            return json_fragment(json_bytes(DASHBOARD_CONFIG))

    return InsightsDashboard


@callback
def async_register_dashboard(hass: HomeAssistant, title: str) -> bool:
    """Das Dashboard «Insights» in der Seitenleiste anmelden."""
    if "lovelace" not in hass.config.components or "frontend" not in hass.config.components:
        return False
    try:
        from homeassistant.components.frontend import async_register_built_in_panel  # noqa: PLC0415
        from homeassistant.components.lovelace.const import LOVELACE_DATA  # noqa: PLC0415
    except ImportError:
        return False
    data = hass.data.get(LOVELACE_DATA)
    if data is None:
        return False
    existing = data.dashboards.get(URL_PATH)
    if existing is not None and existing.__class__.__name__ != "InsightsDashboard":
        _LOGGER.warning("Ein anderes Dashboard nutzt bereits /%s – Insights-Dashboard nicht angemeldet", URL_PATH)
        return False
    data.dashboards[URL_PATH] = _dashboard_class()(hass, title)
    async_register_built_in_panel(
        hass,
        "lovelace",
        sidebar_title=title,
        sidebar_icon="mdi:chart-box-outline",
        frontend_url_path=URL_PATH,
        config={"mode": "yaml"},
        require_admin=False,
        update=existing is not None,
    )
    return True


@callback
def async_remove_dashboard(hass: HomeAssistant) -> None:
    try:
        from homeassistant.components.frontend import async_remove_panel  # noqa: PLC0415
        from homeassistant.components.lovelace.const import LOVELACE_DATA  # noqa: PLC0415
    except ImportError:
        return
    data = hass.data.get(LOVELACE_DATA)
    if data is not None and data.dashboards.get(URL_PATH).__class__.__name__ == "InsightsDashboard":
        data.dashboards.pop(URL_PATH, None)
        async_remove_panel(hass, URL_PATH, warn_if_unknown=False)
