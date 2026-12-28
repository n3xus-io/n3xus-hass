"""Sensoren für alle berechneten Kennzahlen."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import InsightsConfigEntry
from .analysis import Metric
from .coordinator import InsightsCoordinator
from .entity import InsightsEntity, device_for

# Listen und Verweise fürs Dashboard: nicht bei jeder Aktualisierung im Recorder speichern
LIST_ATTRS = frozenset({
    "insights_key", "insights_group", "spalte", "stunden_pro_ort", "besuche", "anteil_leer_pro_stunde",
    "bewegungen_pro_stunde", "bewegungen_pro_wochentag", "heatmap", "pro_stunde", "pro_stunde_summe_h",
    "stunden_pro_licht", "zeitpunkte", "tage", "von", "bis", "beginn", "zuletzt", "text", "vorname",
})
BIG_ATTRS = LIST_ATTRS | {"rekorde", "auffaelligkeiten_gestern", "nicht_aufgezeichnet", "zeitraum_von", "zeitraum_bis"}


async def async_setup_entry(hass: HomeAssistant, entry: InsightsConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    coord = entry.runtime_data
    known: set[str] = set()

    @callback
    def _add_new() -> None:
        if not coord.data:
            return
        new = []
        for m in coord.data["metrics"]:
            if m.key in known:
                continue
            known.add(m.key)
            cls = InsightsSummarySensor if m.big_attrs else InsightsSensor
            new.append(cls(coord, entry.entry_id, m))
        if new:
            async_add_entities(new)

    _add_new()
    # Kennzahlen, die erst später Daten haben (z. B. eine erste Sitzung), nachträglich anlegen
    entry.async_on_unload(coord.async_add_listener(_add_new))


class InsightsSensor(InsightsEntity, SensorEntity):
    """Eine Kennzahl."""

    _unrecorded_attributes = LIST_ATTRS

    def __init__(self, coord: InsightsCoordinator, entry_id: str, m: Metric) -> None:
        super().__init__(coord)
        self._key = m.key
        self._group = m.group
        self._attr_unique_id = f"{entry_id}_{m.key}"
        self._attr_name = m.name
        self._attr_icon = m.icon
        self._attr_device_info = device_for(entry_id, m.group)
        if m.kind == "duration":
            self._attr_device_class = SensorDeviceClass.DURATION
            self._attr_native_unit_of_measurement = m.unit
            self._attr_state_class = SensorStateClass.MEASUREMENT
            self._attr_suggested_display_precision = 0 if m.unit == "min" else 1
        elif m.kind == "timestamp":
            self._attr_device_class = SensorDeviceClass.TIMESTAMP
        elif m.kind in ("number", "count", "percent"):
            self._attr_native_unit_of_measurement = m.unit
            self._attr_state_class = SensorStateClass.MEASUREMENT
        # time / text: reiner Text ohne Statistik

    def _metric(self) -> Metric | None:
        if not self.coordinator.data:
            return None
        for m in self.coordinator.data["metrics"]:
            if m.key == self._key:
                return m
        return None

    @property
    def available(self) -> bool:
        return super().available and self._metric() is not None

    @property
    def native_value(self) -> Any:
        m = self._metric()
        if m is None:
            return None
        v = m.value
        if isinstance(v, datetime) or v is None:
            return v
        if m.kind in ("number", "count", "percent", "duration"):
            try:
                return float(v) if not isinstance(v, int) else v
            except (TypeError, ValueError):
                return None
        s = str(v)
        return s[:255]

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        m = self._metric()
        attrs = dict(m.attrs) if m and m.attrs else {}
        # Verweise, über die das Dashboard die Sensoren findet
        attrs["insights_key"] = self._key
        attrs["insights_group"] = self._group
        return attrs


class InsightsSummarySensor(InsightsSensor):
    """Zusammenfassung mit Tagestabelle (grosse Attribute nicht im Recorder)."""

    _unrecorded_attributes = BIG_ATTRS

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        attrs = super().extra_state_attributes or {}
        attrs["nicht_aufgezeichnet"] = self.coordinator.data.get("not_recorded", []) if self.coordinator.data else []
        return attrs
