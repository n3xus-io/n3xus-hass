"""Binärsensoren: Auffälligkeiten und fehlende Aufzeichnung."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import InsightsConfigEntry
from .coordinator import InsightsCoordinator
from .entity import InsightsEntity, device_for


async def async_setup_entry(hass: HomeAssistant, entry: InsightsConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    coord = entry.runtime_data
    async_add_entities([AnomalySensor(coord, entry.entry_id), NotRecordedSensor(coord, entry.entry_id)])


class AnomalySensor(InsightsEntity, BinarySensorEntity):
    """An, wenn der gestrige Tag in mindestens einer Kennzahl deutlich vom Üblichen abwich."""

    _attr_name = "Ungewöhnlicher Tag gestern"
    _attr_icon = "mdi:chart-timeline-variant-shimmer"
    _unrecorded_attributes = frozenset({"details", "insights_key", "insights_group"})

    def __init__(self, coord: InsightsCoordinator, entry_id: str) -> None:
        super().__init__(coord)
        self._attr_unique_id = f"{entry_id}_anomaly_yesterday"
        self._attr_device_info = device_for(entry_id, "Haushalt")

    @property
    def is_on(self) -> bool | None:
        if not self.coordinator.data:
            return None
        return bool(self.coordinator.data["anomalies"])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        an = (self.coordinator.data or {}).get("anomalies", [])
        return {"anzahl": len(an), "hinweise": [a["text"] for a in an], "details": an,
                "insights_key": "anomaly_yesterday", "insights_group": "Haushalt"}


class NotRecordedSensor(InsightsEntity, BinarySensorEntity):
    """Problem, wenn eine gewählte Quelle vom Recorder ausgeschlossen ist."""

    _attr_name = "Quellen ohne Aufzeichnung"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coord: InsightsCoordinator, entry_id: str) -> None:
        super().__init__(coord)
        self._attr_unique_id = f"{entry_id}_not_recorded"
        self._attr_device_info = device_for(entry_id, "Haushalt")

    @property
    def is_on(self) -> bool | None:
        if not self.coordinator.data:
            return None
        return bool(self.coordinator.data.get("not_recorded"))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"entitaeten": (self.coordinator.data or {}).get("not_recorded", [])}
