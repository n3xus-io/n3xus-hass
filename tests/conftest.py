"""Startet für jeden Test ein echtes Home Assistant mit dieser Integration.

Beim ersten Lauf installiert Home Assistant fehlende Pakete selbst nach.
"""

from collections.abc import AsyncGenerator
from pathlib import Path
import shutil
import socket

from homeassistant import block_async_io, bootstrap
from homeassistant.core import HomeAssistant
from homeassistant.runner import RuntimeConfig
import pytest

INCLUDE = "frontend:\n  themes: !include_dir_merge_named themes\n"


@pytest.fixture
def config_dir(tmp_path: Path) -> Path:
    """Ein leerer Konfigurationsordner, in dem Themes eingebunden sind."""
    shutil.copytree(
        Path(__file__).parent.parent / "custom_components",
        tmp_path / "custom_components",
    )
    (tmp_path / "themes").mkdir()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    (tmp_path / "configuration.yaml").write_text(
        f"http:\n  server_host: 127.0.0.1\n  server_port: {port}\n{INCLUDE}"
    )
    return tmp_path


@pytest.fixture
async def hass(
    config_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> AsyncGenerator[HomeAssistant]:
    """Das laufende Home Assistant."""
    # Lässt sich pro Prozess nur einmal einschalten
    monkeypatch.setattr(block_async_io, "enable", lambda: None)
    instance = await bootstrap.async_setup_hass(
        RuntimeConfig(config_dir=str(config_dir))
    )
    assert instance is not None
    assert "frontend" in instance.config.components
    await instance.async_start()
    yield instance
    await instance.async_stop(force=True)
