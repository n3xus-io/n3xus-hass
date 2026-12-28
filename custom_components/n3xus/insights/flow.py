"""Dialogschritte für Einrichtung und Optionen von Home Insights."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.helpers.schema_config_entry_flow import (
    SchemaCommonFlowHandler,
    SchemaFlowError,
    SchemaFlowFormStep,
)
from homeassistant.helpers.selector import (
    BooleanSelector,
    DeviceSelector,
    DeviceSelectorConfig,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
)

from .assign import CONF_ASSIGNMENTS
from .const import (
    CONF_ACTIVITY,
    CONF_BEDTIME_LIGHT,
    CONF_COUNTERS,
    CONF_DAILY_VALUES,
    CONF_DAY_START,
    CONF_DAYS,
    CONF_DOORS,
    CONF_EVENTS,
    CONF_INTERVAL,
    CONF_LIGHTS,
    CONF_LOCKS,
    CONF_MEASUREMENTS,
    CONF_PERSONS,
    CONF_SIDEBAR,
    CONF_USAGE,
    DEFAULT_DAY_START,
    DEFAULT_DAYS,
    DEFAULT_INTERVAL,
    LIST_KEYS,
    TITLE,
)

__all__ = ["CONFIG_STEPS", "OPTIONS_STEPS", "TITLE"]

USAGE_DOMAINS = [
    "media_player", "fan", "vacuum", "cover", "switch", "input_boolean", "timer",
    "alarm_control_panel", "climate", "humidifier", "water_heater", "lawn_mower",
    "remote", "sensor", "binary_sensor", "lock", "valve", "siren",
]
EVENT_DOMAINS = ["event", "scene", "script", "button", "input_button", "automation"]


def _multi(domain: str | list[str]) -> EntitySelector:
    return EntitySelector(EntitySelectorConfig(domain=domain, multiple=True))


SOURCES_SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_PERSONS): _multi("person"),
        vol.Optional(CONF_ACTIVITY): _multi("binary_sensor"),
        vol.Optional(CONF_DOORS): _multi("binary_sensor"),
        vol.Optional(CONF_LOCKS): _multi("lock"),
    }
)

LIGHTS_SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_LIGHTS): _multi(["light", "switch"]),
        vol.Optional(CONF_BEDTIME_LIGHT): EntitySelector(EntitySelectorConfig(domain=["light", "switch"])),
    }
)

DEVICES_SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_USAGE): _multi(USAGE_DOMAINS),
        vol.Optional(CONF_EVENTS): _multi(EVENT_DOMAINS),
    }
)

VALUES_SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_MEASUREMENTS): _multi(["sensor", "number", "input_number", "weather"]),
        vol.Optional(CONF_DAILY_VALUES): _multi(["sensor", "number", "input_number"]),
        vol.Optional(CONF_COUNTERS): _multi(["sensor", "counter", "input_number"]),
    }
)

SETTINGS_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_DAYS, default=DEFAULT_DAYS): NumberSelector(
            NumberSelectorConfig(min=7, max=90, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="Tage")
        ),
        vol.Required(CONF_DAY_START, default=DEFAULT_DAY_START): NumberSelector(
            NumberSelectorConfig(min=0, max=8, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="Uhr")
        ),
        vol.Required(CONF_INTERVAL, default=DEFAULT_INTERVAL): NumberSelector(
            NumberSelectorConfig(min=5, max=240, step=5, mode=NumberSelectorMode.BOX, unit_of_measurement="min")
        ),
        vol.Required(CONF_SIDEBAR, default=True): BooleanSelector(),
    }
)


CONF_ASSIGN_PERSON = "assign_person"
CONF_ASSIGN_DEVICES = "devices"
CONF_ASSIGN_ENTITIES = "entities"
CONF_ASSIGN_AUTO = "auto"
_TARGET = "_assign_target"


def _person_name(handler: SchemaCommonFlowHandler, pid: str) -> str:
    st = handler.parent_handler.hass.states.get(pid)
    return (st.attributes.get("friendly_name") if st else None) or pid.split(".", 1)[-1].title()


async def _assign_schema(handler: SchemaCommonFlowHandler) -> vol.Schema:
    persons = handler.options.get(CONF_PERSONS) or []
    return vol.Schema(
        {vol.Optional(CONF_ASSIGN_PERSON): EntitySelector(EntitySelectorConfig(domain="person", include_entities=persons or None))}
    )


async def _assign_placeholders(handler: SchemaCommonFlowHandler) -> dict[str, str]:
    persons = handler.options.get(CONF_PERSONS) or []
    assigned = handler.options.get(CONF_ASSIGNMENTS) or {}
    lines = []
    for pid in persons:
        a = assigned.get(pid) or {}
        nd, ne = len(a.get(CONF_ASSIGN_DEVICES) or []), len(a.get(CONF_ASSIGN_ENTITIES) or [])
        what = "noch nichts zugeordnet" if not nd and not ne else f"{nd} {'Gerät' if nd == 1 else 'Geräte'}, {ne} {'Entität' if ne == 1 else 'Entitäten'}"
        lines.append(f"- {_person_name(handler, pid)}: {what}")
    return {"summary": "\n".join(lines) if lines else "Es sind keine Personen ausgewählt."}


async def _validate_assign(handler: SchemaCommonFlowHandler, user_input: dict[str, Any]) -> dict[str, Any]:
    pid = user_input.pop(CONF_ASSIGN_PERSON, None)
    if pid:
        handler.options[_TARGET] = pid
    else:
        handler.options.pop(_TARGET, None)
    return user_input


async def _after_assign(options: dict[str, Any]) -> str | None:
    return "insights_assign_person" if options.get(_TARGET) else None


ASSIGN_PERSON_SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_ASSIGN_DEVICES): DeviceSelector(DeviceSelectorConfig(multiple=True)),
        vol.Optional(CONF_ASSIGN_ENTITIES): EntitySelector(EntitySelectorConfig(multiple=True)),
        vol.Required(CONF_ASSIGN_AUTO, default=True): BooleanSelector(),
    }
)


async def _assign_person_suggested(handler: SchemaCommonFlowHandler) -> dict[str, Any]:
    a = (handler.options.get(CONF_ASSIGNMENTS) or {}).get(handler.options.get(_TARGET), {})
    return {CONF_ASSIGN_DEVICES: a.get(CONF_ASSIGN_DEVICES, []), CONF_ASSIGN_ENTITIES: a.get(CONF_ASSIGN_ENTITIES, []),
            CONF_ASSIGN_AUTO: a.get(CONF_ASSIGN_AUTO, True)}


async def _assign_person_placeholders(handler: SchemaCommonFlowHandler) -> dict[str, str]:
    return {"person": _person_name(handler, handler.options.get(_TARGET, ""))}


async def _validate_assign_person(handler: SchemaCommonFlowHandler, user_input: dict[str, Any]) -> dict[str, Any]:
    pid = handler.options.pop(_TARGET, None)
    if pid:
        assigned = dict(handler.options.get(CONF_ASSIGNMENTS) or {})
        entry = {
            CONF_ASSIGN_DEVICES: list(user_input.get(CONF_ASSIGN_DEVICES) or []),
            CONF_ASSIGN_ENTITIES: list(user_input.get(CONF_ASSIGN_ENTITIES) or []),
            CONF_ASSIGN_AUTO: bool(user_input.get(CONF_ASSIGN_AUTO, True)),
        }
        if entry[CONF_ASSIGN_DEVICES] or entry[CONF_ASSIGN_ENTITIES]:
            assigned[pid] = entry
        else:
            assigned.pop(pid, None)
        handler.options[CONF_ASSIGNMENTS] = assigned
    return {}


async def _validate_settings(handler: SchemaCommonFlowHandler, user_input: dict[str, Any]) -> dict[str, Any]:
    opts = {**handler.options, **user_input}
    if not any(opts.get(k) for k in LIST_KEYS):
        raise SchemaFlowError("no_sources")
    for k in (CONF_DAYS, CONF_DAY_START, CONF_INTERVAL):
        user_input[k] = int(user_input[k])
    return user_input


CONFIG_STEPS: dict[str, SchemaFlowFormStep] = {
    "insights": SchemaFlowFormStep(SOURCES_SCHEMA, next_step="insights_lights"),
    "insights_lights": SchemaFlowFormStep(LIGHTS_SCHEMA, next_step="insights_devices"),
    "insights_devices": SchemaFlowFormStep(DEVICES_SCHEMA, next_step="insights_values"),
    "insights_values": SchemaFlowFormStep(VALUES_SCHEMA, next_step="insights_settings"),
    "insights_settings": SchemaFlowFormStep(SETTINGS_SCHEMA, validate_user_input=_validate_settings, next_step="insights_assign"),
    "insights_assign": SchemaFlowFormStep(_assign_schema, validate_user_input=_validate_assign, next_step=_after_assign,
                                          description_placeholders=_assign_placeholders),
    "insights_assign_person": SchemaFlowFormStep(ASSIGN_PERSON_SCHEMA, validate_user_input=_validate_assign_person,
                                                 next_step="insights_assign", suggested_values=_assign_person_suggested,
                                                 description_placeholders=_assign_person_placeholders),
}

# Beim Ändern gelten dieselben Schritte wie bei der Einrichtung
OPTIONS_STEPS: dict[str, SchemaFlowFormStep] = dict(CONFIG_STEPS)
