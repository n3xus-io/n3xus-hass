"""Zuordnung von Geräten und Entitäten zu Personen.

Ordnet man einer Person ein Gerät zu (z. B. eine Garmin-Uhr), gehören alle
seine Entitäten ihr. Aus einem Gerät werden nur die aussagekräftigen Werte
automatisch ausgewertet (Schritte, Schlaf, Puls …), nicht alle 100+ Sensoren.
Einzeln zugeordnete Entitäten werden immer ausgewertet.
"""

from __future__ import annotations

import re
from typing import Any

from .analysis import Config

CONF_ASSIGNMENTS = "assignments"

# Ausschlüsse: Vortag, Wochenwerte, Ziele, Rekorde, Empfehlungen
_EXCLUDE = re.compile(
    r"yesterday|weekly|week|goal|latest|ziel|average_step|gesamt|total|highest|lowest|optimal|previous|achievable|"
    r"pending|nicht_stabil|unstabil|power_to|(^|_)(max|min)(_|$)|charged|drained|veranderung|directory|"
    r"last_synced|_2$"
)

# (Schlüssel, Muster auf die object_id, deutscher Name) – pro Person je Schlüssel höchstens ein Treffer
DAILY_PATTERNS: list[tuple[str, re.Pattern, str]] = [
    ("steps", re.compile(r"(^|_)steps$|(^|_)schritte$"), "Schritte"),
    ("sleep_score", re.compile(r"sleep_score$|schlaf_?score$"), "Schlafscore"),
    ("sleep_duration", re.compile(r"sleep_duration$|schlafdauer$"), "Schlafdauer"),
    ("resting_hr", re.compile(r"resting_heart_rate$|ruhepuls$|ruheherzfrequenz$"), "Ruhepuls"),
    ("stress", re.compile(r"average_stress_level$|durchschnittliche[rs]?_stress(_?level)?$"), "Stress"),
    ("body_battery", re.compile(r"(^|_)body_battery$"), "Body Battery"),
    ("hrv", re.compile(r"hrv_last_night_average$|(^|_)hrv$"), "HRV"),
    ("weight", re.compile(r"(^|_)weight$|(^|_)gewicht$|s_weight$"), "Gewicht"),
    ("spo2", re.compile(r"average_spo2$|(^|_)spo2$"), "Sauerstoffsättigung"),
    ("intensity", re.compile(r"intensity_minutes$|intensitatsminuten$"), "Intensitätsminuten"),
    ("active", re.compile(r"(^|_)active_time$|aktive_zeit$"), "Aktive Zeit"),
    ("floors", re.compile(r"floors_ascended$|stockwerke$"), "Stockwerke"),
]
TIME_PATTERNS: dict[str, re.Pattern] = {
    "bed": re.compile(r"(^|_)bedtime$|schlafenszeit$|einschlafzeit$|sleep_start$"),
    "wake": re.compile(r"(^|_)wake_time$|aufwachzeit$|sleep_end$"),
}
# Geräte-Hauptentitäten, die sich als «Nutzung» eignen
USAGE_AUTO_DOMAINS = {"cover", "media_player", "fan", "vacuum", "lawn_mower", "humidifier"}
NUMERIC_DOMAINS = {"sensor", "number", "input_number"}


def detect(entity_id: str, device_class: str | None, numeric: bool) -> tuple[str, str] | None:
    """Rolle eines Sensors erkennen: ("daily", Schlüssel|Name), ("bed"/"wake", "") oder None."""
    domain, obj = entity_id.split(".", 1)
    if domain not in NUMERIC_DOMAINS:
        return None
    obj = obj.lower()
    if _EXCLUDE.search(obj):
        return None
    if device_class == "timestamp":
        for role, pat in TIME_PATTERNS.items():
            if pat.search(obj):
                return (role, "")
        return None
    if not numeric:
        return None
    for key, pat, label in DAILY_PATTERNS:
        if pat.search(obj):
            return ("daily", f"{key}|{label}")
    return None


def apply_assignments(cfg: Config, assignments: dict[str, Any], entities_of_device, state_info) -> None:
    """Zuordnungen in die Auswertungs-Konfiguration übernehmen.

    entities_of_device(device_id) -> list[entity_id]
    state_info(entity_id) -> (device_class | None, numeric: bool) oder None, wenn unbekannt
    """
    configured = set(cfg.usage) | set(cfg.measurements) | set(cfg.daily_values) | set(cfg.counters) | set(cfg.events)
    for pid, a in (assignments or {}).items():
        if pid not in cfg.persons:
            continue
        auto = a.get("auto", True)
        from_devices: list[str] = []
        for dev in a.get("devices") or []:
            from_devices += entities_of_device(dev)
        explicit = list(a.get("entities") or [])
        for e in from_devices + explicit:
            cfg.owners.setdefault(e, pid)

        used_keys: set[str] = set()
        sleep: dict[str, str] = {}
        # Kürzere IDs zuerst: «sensor.jonas_garmin_steps» vor «…_steps_2»
        for e in sorted(set(from_devices), key=lambda x: (len(x), x)):
            if e in configured or not auto:
                continue
            info = state_info(e)
            if info is None:
                continue
            dc, numeric = info
            role = detect(e, dc, numeric)
            if role is None:
                if e.split(".", 1)[0] in USAGE_AUTO_DOMAINS:
                    cfg.usage.append(e)
                    configured.add(e)
                continue
            kind, val = role
            if kind in ("bed", "wake"):
                sleep.setdefault(kind, e)
                continue
            key, label = val.split("|", 1)
            if key in used_keys:
                continue
            used_keys.add(key)
            cfg.daily_values.append(e)
            cfg.labels[e] = label
            configured.add(e)

        # Einzeln gewählte Entitäten immer auswerten
        for e in explicit:
            if e in configured:
                continue
            info = state_info(e)
            dc, numeric = info if info else (None, False)
            role = detect(e, dc, numeric)
            if role and role[0] in ("bed", "wake"):
                sleep[role[0]] = e
            elif e.split(".", 1)[0] in NUMERIC_DOMAINS and numeric:
                cfg.daily_values.append(e)
                if role:
                    cfg.labels[e] = role[1].split("|", 1)[1]
            else:
                cfg.usage.append(e)
            configured.add(e)
        if sleep:
            cfg.sleep[pid] = sleep
