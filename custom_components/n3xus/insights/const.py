"""Konstanten für den Teil Home Insights."""

PART = "insights"          # unique_id des Konfigurationseintrags
TITLE = "Home Insights"

CONF_PERSONS = "persons"
CONF_ACTIVITY = "activity"
CONF_DOORS = "doors"
CONF_LOCKS = "locks"
CONF_LIGHTS = "lights"
CONF_BEDTIME_LIGHT = "bedtime_light"
CONF_USAGE = "usage"
CONF_EVENTS = "events"
CONF_MEASUREMENTS = "measurements"
CONF_DAILY_VALUES = "daily_values"
CONF_COUNTERS = "counters"
CONF_DAYS = "days"
CONF_DAY_START = "day_start_hour"
CONF_INTERVAL = "update_minutes"
CONF_SIDEBAR = "sidebar_dashboard"
VERSION = "1.4.0"

LIST_KEYS = [
    CONF_PERSONS, CONF_ACTIVITY, CONF_DOORS, CONF_LOCKS, CONF_LIGHTS, CONF_USAGE,
    CONF_EVENTS, CONF_MEASUREMENTS, CONF_DAILY_VALUES, CONF_COUNTERS,
]

DEFAULT_DAYS = 30
DEFAULT_DAY_START = 4
DEFAULT_INTERVAL = 30

SERVICE_REFRESH = "insights_refresh"
