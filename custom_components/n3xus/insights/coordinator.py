"""Holt den Verlauf aus dem Recorder und lässt ihn auswerten."""

from __future__ import annotations

from datetime import date, datetime, timedelta
import logging
from typing import Any

from homeassistant.components.recorder import get_instance, history
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_FRIENDLY_NAME, ATTR_UNIT_OF_MEASUREMENT
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from ..const import DOMAIN
from .analysis import Config, Inputs, Series, analyze
from .assign import CONF_ASSIGNMENTS, apply_assignments
from .const import (
    CONF_BEDTIME_LIGHT,
    CONF_DAY_START,
    CONF_DAYS,
    CONF_INTERVAL,
    CONF_MEASUREMENTS,
    DEFAULT_DAY_START,
    DEFAULT_DAYS,
    DEFAULT_INTERVAL,
    LIST_KEYS,
    PART,
)

_LOGGER = logging.getLogger(__name__)


def build_config(options: dict[str, Any]) -> Config:
    kw = {k: list(options.get(k) or []) for k in LIST_KEYS}
    return Config(
        **kw,
        bedtime_light=options.get(CONF_BEDTIME_LIGHT) or None,
        days=int(options.get(CONF_DAYS, DEFAULT_DAYS)),
        day_start_hour=int(options.get(CONF_DAY_START, DEFAULT_DAY_START)),
    )


class InsightsCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Rechnet alle Kennzahlen in einem Durchgang."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{PART}",
            update_interval=timedelta(minutes=int(entry.options.get(CONF_INTERVAL, DEFAULT_INTERVAL))),
        )
        self.cfg = build_config(dict(entry.options))
        self._apply_assignments(entry.options.get(CONF_ASSIGNMENTS) or {})
        # Messwerte (oft sehr viele Zeilen) nur einmal pro Tag neu laden
        self._measure_cache: tuple[date, dict[str, Series]] | None = None

    def _apply_assignments(self, assignments: dict[str, Any]) -> None:
        """Geräte und Entitäten den Personen zuordnen und passende Werte automatisch auswerten."""
        if not assignments:
            return
        reg = er.async_get(self.hass)

        def entities_of_device(device_id: str) -> list[str]:
            return [e.entity_id for e in er.async_entries_for_device(reg, device_id) if not e.disabled_by]

        def state_info(entity_id: str):
            st = self.hass.states.get(entity_id)
            ent = reg.async_get(entity_id)
            dc = (st.attributes.get("device_class") if st else None) or (ent.device_class or ent.original_device_class if ent else None)
            if st is None and ent is None:
                return None
            numeric = False
            if st is not None:
                try:
                    float(st.state)
                    numeric = True
                except (TypeError, ValueError):
                    numeric = st.attributes.get("state_class") is not None or st.attributes.get("unit_of_measurement") is not None
            elif ent is not None:
                numeric = bool(ent.unit_of_measurement) or bool((ent.capabilities or {}).get("state_class"))
            return dc, numeric

        apply_assignments(self.cfg, assignments, entities_of_device, state_info)

    def clear_cache(self) -> None:
        self._measure_cache = None

    # Läuft im Executor des Recorders
    def _fetch(self, start: datetime, end: datetime, entity_ids: list[str]) -> dict[str, list[State]]:
        return history.get_significant_states(
            self.hass,
            start,
            end,
            entity_ids,
            include_start_time_state=True,
            significant_changes_only=True,
            minimal_response=False,
            no_attributes=True,
        )

    @staticmethod
    def _to_series(states: list[State], start: datetime) -> Series:
        out: Series = []
        for st in states:
            if not isinstance(st, State):
                continue
            t = dt_util.as_local(st.last_changed)
            if t < start:
                t = start
            if out and out[-1][1] == st.state:
                continue
            if out and out[-1][0] == t:
                out[-1] = (t, st.state)
            else:
                out.append((t, st.state))
        return out

    async def _async_update_data(self) -> dict[str, Any]:
        cfg = self.cfg
        now = dt_util.now()
        start = dt_util.start_of_local_day(now.date() - timedelta(days=cfg.days))
        measure = set(cfg.measurements)
        regular = {e for k in LIST_KEYS if k != CONF_MEASUREMENTS for e in getattr(cfg, k)}
        if cfg.bedtime_light:
            regular.add(cfg.bedtime_light)
        for src in cfg.sleep.values():
            regular |= set(src.values())
        regular |= set(cfg.persons)
        regular -= measure

        instance = get_instance(self.hass)
        try:
            raw = {}
            if regular:
                raw = await instance.async_add_executor_job(self._fetch, start, now, sorted(regular))
            hist: dict[str, Series] = {e: self._to_series(raw.get(e, []), start) for e in regular}
            if measure:
                if self._measure_cache is None or self._measure_cache[0] != now.date():
                    mraw = await instance.async_add_executor_job(self._fetch, start, now, sorted(measure))
                    self._measure_cache = (now.date(), {e: self._to_series(mraw.get(e, []), start) for e in measure})
                hist.update(self._measure_cache[1])
        except Exception as err:  # noqa: BLE001 - Recorder-Fehler sichtbar machen
            raise UpdateFailed(f"Verlauf konnte nicht gelesen werden: {err}") from err

        names: dict[str, str] = {}
        units: dict[str, str] = {}
        for e in set(hist) | regular | measure:
            st = self.hass.states.get(e)
            if st is None:
                continue
            if fn := st.attributes.get(ATTR_FRIENDLY_NAME):
                names[e] = fn
            if (u := st.attributes.get(ATTR_UNIT_OF_MEASUREMENT)) is not None:
                units[e] = u
            # Den aktuellen Zustand anhängen, falls der Recorder noch nicht geschrieben hat
            ser = hist.setdefault(e, [])
            if not ser or ser[-1][1] != st.state:
                t = max(dt_util.as_local(st.last_changed), start)
                if not ser or t > ser[-1][0]:
                    ser.append((t, st.state))

        not_recorded = []
        if instance.entity_filter is not None:
            not_recorded = sorted(e for e in regular | measure if not instance.entity_filter(e))

        result = await self.hass.async_add_executor_job(
            analyze, cfg, Inputs(now=now, start=start, history=hist, names=names, units=units)
        )
        result["not_recorded"] = not_recorded
        result["updated"] = now
        return result
