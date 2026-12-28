"""Gemeinsame Basis der Home-Insights-Entitäten."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import slugify

from ..const import DOMAIN
from .coordinator import InsightsCoordinator


def device_for(entry_id: str, group: str) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, f"{entry_id}_{slugify(group)}")},
        name=group,
        manufacturer="n3xus",
        model="Auswertung",
        entry_type=DeviceEntryType.SERVICE,
    )


class InsightsEntity(CoordinatorEntity[InsightsCoordinator]):
    _attr_has_entity_name = True
