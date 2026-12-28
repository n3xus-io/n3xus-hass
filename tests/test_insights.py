"""Home Insights gegen ein echtes Home Assistant mit Recorder und erfundenen Daten."""

from datetime import datetime, timedelta
from pathlib import Path

import aiohttp
from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL, DATA_PANELS
from homeassistant.components.lovelace.const import LOVELACE_DATA
from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.db_schema import States, StatesMeta
from homeassistant.components.recorder.util import session_scope
from homeassistant.config_entries import ConfigEntry, ConfigEntryDisabler, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util
import pytest

DOMAIN = "n3xus"
DAYS = 10
SETTINGS = {"days": 14, "day_start_hour": 4, "update_minutes": 30}
SOURCES = [
    {"persons": ["person.jonas", "person.anna"], "activity": ["binary_sensor.motion"],
     "doors": ["binary_sensor.door"], "locks": ["lock.front"]},
    {"lights": ["light.living"], "bedtime_light": "light.living"},
    {"usage": ["media_player.tv"], "events": ["event.button"]},
    {"measurements": ["sensor.temp"], "daily_values": ["sensor.steps"], "counters": ["sensor.km"]},
]
NAMES = {"person.jonas": "Jonas", "person.anna": "Anna", "media_player.tv": "TV", "sensor.steps": "Jonas Schritte",
         "sensor.km": "Km"}

type History = dict[str, list[tuple[datetime, str]]]


@pytest.fixture
def config_dir(config_dir: Path) -> Path:
    """Zusätzlich der Recorder und eine feste Zeitzone."""
    with (config_dir / "configuration.yaml").open("a") as f:
        f.write("homeassistant:\n  time_zone: Europe/Zurich\nrecorder:\n")
    return config_dir


def _everyday() -> History:
    """Zehn gleichförmige, erfundene Tage bis gestern."""
    h: History = {}
    km = 1000

    def put(entity_id: str, t: datetime, state: object) -> None:
        h.setdefault(entity_id, []).append((t, str(state)))

    today = dt_util.now().date()
    for n in range(DAYS):
        day = today - timedelta(days=DAYS - n)

        def at(hour: int, minute: int = 0, day=day) -> datetime:
            return datetime(day.year, day.month, day.day, hour, minute, tzinfo=dt_util.get_default_time_zone())

        if n == 0:
            for entity_id, state in {"person.jonas": "home", "person.anna": "home", "lock.front": "locked",
                                     "light.living": "off", "media_player.tv": "off", "binary_sensor.door": "off",
                                     "binary_sensor.motion": "off", "sensor.km": km}.items():
                put(entity_id, at(0), state)
        put("sensor.temp", at(0, 30), 21 if n % 2 else 22)
        for motion in (at(6, 15 + n), at(17, 30), at(22, 45)):
            put("binary_sensor.motion", motion, "on")
            put("binary_sensor.motion", motion + timedelta(minutes=1), "off")
        for door in (at(7, 30), at(17, 30)):
            put("binary_sensor.door", door, "on")
            put("binary_sensor.door", door + timedelta(minutes=1), "off")
        for on, off in ((at(6, 15), at(7, 31)), (at(19), at(23))):
            put("light.living", on, "on")
            put("light.living", off, "off")
        put("lock.front", at(7, 30), "unlocked")
        put("lock.front", at(7, 32), "locked")
        put("person.jonas", at(7, 31), "Büro")
        put("person.jonas", at(17, 30), "home")
        put("person.anna", at(8), "not_home")
        put("person.anna", at(17, 30), "home")
        put("sensor.steps", at(12), 3000 + n * 500)
        km += 25 + n
        put("sensor.km", at(17, 31), km)
        put("event.button", at(19), at(19).isoformat())
        put("media_player.tv", at(20), "on")
        put("media_player.tv", at(21, 30 + n), "off")
    return h


async def _record(hass: HomeAssistant, history: History, attributes: dict[str, dict] | None = None) -> None:
    """Den Verlauf rückwirkend in den Recorder schreiben und die letzten Zustände setzen."""

    def _write() -> None:
        with session_scope(hass=hass) as session:
            for entity_id, states in history.items():
                meta = StatesMeta(entity_id=entity_id)
                session.add(meta)
                session.flush()
                session.add_all(States(metadata_id=meta.metadata_id, state=state, last_updated_ts=t.timestamp())
                                for t, state in states)

    await get_instance(hass).async_add_executor_job(_write)
    for entity_id, states in history.items():
        extra = (attributes or {}).get(entity_id, {})
        hass.states.async_set(entity_id, states[-1][1], {"friendly_name": NAMES.get(entity_id, entity_id), **extra})
    await hass.async_block_till_done()


async def _start(hass: HomeAssistant, part: str = "insights") -> dict:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] is FlowResultType.MENU
    return await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": part})


async def _add_insights(hass: HomeAssistant, *assign: dict) -> ConfigEntry:
    """Alle Schritte des Dialogs durchlaufen."""
    result = await _start(hass)
    for data in (*SOURCES, SETTINGS, *assign, {}):
        assert result["type"] is FlowResultType.FORM, result
        result = await hass.config_entries.flow.async_configure(result["flow_id"], data)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Home Insights"
    await hass.async_block_till_done()
    return result["result"]


def _by_key(hass: HomeAssistant) -> dict:
    return {s.attributes["insights_key"]: s for s in hass.states.async_all() if s.attributes.get("insights_key")}


async def test_flow_steps_and_required_source(hass: HomeAssistant) -> None:
    """Die Schritte folgen aufeinander, ohne Quelle geht es nicht weiter."""
    result = await _start(hass)
    for step in ("insights", "insights_lights", "insights_devices", "insights_values"):
        assert result["step_id"] == step
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["step_id"] == "insights_settings"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], SETTINGS)
    assert result["errors"] == {"base": "no_sources"}


async def test_sensors_service_and_options(hass: HomeAssistant) -> None:
    """Die Kennzahlen stimmen, der Dienst rechnet neu, Optionen gelten sofort."""
    await _record(hass, _everyday())
    entry = await _add_insights(hass)
    assert entry.unique_id == "insights"
    assert entry.state is ConfigEntryState.LOADED

    st = _by_key(hass)
    assert len(st) > 60
    assert st["bedtime_typ"].state == "23:00"
    assert 1.5 < float(st["media_player_tv_avg"].state) < 1.7
    assert 25 < float(st["sensor_km_avg"].state) < 35
    assert float(st["sensor_km_today"].state) == 0
    assert 13 < float(st["person_jonas_home_avg7"].state) < 15
    assert st["person_jonas_departure_typ"].state == "07:31"
    assert st["person_jonas_top_place"].state == "Büro"
    assert float(st["door_avg"].state) == 2.0
    assert st["summary"].attributes["tage"] and st["summary"].attributes["rekorde"]
    text = st["person_jonas_story"].attributes["text"]
    assert "An Werktagen brichst du" in text
    assert "- " not in text
    assert hass.states.get("binary_sensor.haushalt_quellen_ohne_aufzeichnung").state == "off"

    before = st["summary"].last_reported
    await hass.services.async_call(DOMAIN, "insights_refresh", blocking=True)
    assert _by_key(hass)["summary"].last_reported > before

    result = await hass.config_entries.options.async_init(entry.entry_id)
    if result["step_id"] == "init":
        result = await hass.config_entries.options.async_configure(result["flow_id"], {})
    assert result["step_id"] == "insights"
    for data in (*SOURCES, {**SETTINGS, "days": 7}, {}):
        result = await hass.config_entries.options.async_configure(result["flow_id"], data)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options["days"] == 7
    assert entry.state is ConfigEntryState.LOADED


async def test_dashboard_follows_the_entry(hass: HomeAssistant) -> None:
    """Dashboard und Oberfläche sind da, solange der Teil eingeschaltet ist."""

    def loaded() -> bool:
        panel = "home-insights" in hass.data[DATA_PANELS]
        script = any("home-insights.js" in url for url in hass.data[DATA_EXTRA_MODULE_URL].urls)
        assert panel == script
        return panel

    await _record(hass, _everyday())
    assert not loaded()
    entry = await _add_insights(hass)
    assert loaded()
    dashboard = hass.data[LOVELACE_DATA].dashboards["home-insights"]
    assert await dashboard.async_load(False) == {"strategy": {"type": "custom:home-insights"}}

    url = f"http://127.0.0.1:{hass.http.server_port}/n3xus_insights_static/home-insights.js"
    async with aiohttp.ClientSession() as session, session.get(url) as response:
        assert response.status == 200
        assert "ll-strategy-dashboard-home-insights" in await response.text()

    await hass.config_entries.async_set_disabled_by(entry.entry_id, ConfigEntryDisabler.USER)
    assert not loaded()
    await hass.config_entries.async_set_disabled_by(entry.entry_id, None)
    await hass.async_block_till_done()
    assert loaded()
    await hass.config_entries.async_remove(entry.entry_id)
    assert not loaded()


async def test_assigned_watch(hass: HomeAssistant) -> None:
    """Eine zugeordnete Uhr liefert Werte und Schlafzeiten für ihre Person."""
    # Die Uhr hängt am Eintrag des Themes, damit es keine zweite Integration braucht
    theme = (await _start(hass, "theme"))["result"]
    watch = dr.async_get(hass).async_get_or_create(
        config_entry_id=theme.entry_id, identifiers={("demo", "watch")}, name="Fitnessuhr"
    )
    for name in ("steps", "yesterday_steps", "sleep_score", "bedtime", "optimal_bedtime", "wake_time", "calories"):
        er.async_get(hass).async_get_or_create(
            "sensor", DOMAIN, name, suggested_object_id=f"watch_{name}", device_id=watch.id, config_entry=theme
        )

    history = _everyday()
    today = dt_util.start_of_local_day()
    for n in range(DAYS):
        day = dt_util.start_of_local_day(today.date() - timedelta(days=DAYS - 1 - n))
        morning = day + timedelta(minutes=1)  # damit auch der heutige Tag schon Werte hat
        for name, state in {
            "bedtime": (day - timedelta(minutes=60 - n * 5)).isoformat(),  # 23:00 bis 23:45 am Vorabend
            "optimal_bedtime": (day - timedelta(hours=2)).isoformat(),
            "wake_time": (day + timedelta(hours=6, minutes=30 + n)).isoformat(),
            "sleep_score": 70 + n,
            "calories": 2000 + n,
            "steps": 6000 + n * 300,
            "yesterday_steps": 5000,
        }.items():
            history.setdefault(f"sensor.watch_{name}", []).append((morning, str(state)))
    time, number = {"device_class": "timestamp"}, {"state_class": "measurement"}
    await _record(hass, history, {f"sensor.watch_{name}": time if name.endswith("time") else number
                                  for name in ("steps", "yesterday_steps", "sleep_score", "bedtime",
                                               "optimal_bedtime", "wake_time", "calories")})

    entry = await _add_insights(hass, {"assign_person": "person.jonas"}, {"devices": [watch.id], "auto": True})
    assert entry.options["assignments"] == {"person.jonas": {"devices": [watch.id], "entities": [], "auto": True}}
    assert "_assign_target" not in entry.options

    st = _by_key(hass)
    # Erkannt werden Schritte und Schlafscore, nicht Vortag, Kalorien und Empfehlung
    assert st["sensor_watch_steps_avg7"].attributes["insights_group"] == "Person Jonas"
    assert st["sensor_watch_steps_avg7"].attributes["spalte"] == "Jonas Schritte"
    assert "sensor_watch_sleep_score_avg7" in st
    assert "sensor_watch_yesterday_steps_avg7" not in st
    assert "sensor_watch_calories_avg7" not in st
    assert st["person_jonas_sleep_bed"].state.startswith("23:2")
    assert st["person_jonas_sleep_wake"].state.startswith("06:3")
    assert 7 < float(st["person_jonas_sleep_avg7"].state) < 8
    assert "person_anna_sleep_bed" not in st
    text = st["person_jonas_story"].attributes["text"]
    assert "Laut deiner Uhr schläfst du meistens von" in text
    assert "Schritte" in text
