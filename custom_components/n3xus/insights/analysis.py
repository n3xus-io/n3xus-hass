"""Reine Auswertungslogik für Home Insights.

Dieses Modul kennt Home Assistant nicht. Es bekommt Zustandsverläufe als
Listen von (Zeitpunkt, Zustand) und liefert eine Liste von Kennzahlen zurück.
So lässt es sich unabhängig von Home Assistant testen.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
import math
from statistics import mean, median, pstdev
from typing import Any, Callable, Iterable

# --------------------------------------------------------------------------
# Datentypen
# --------------------------------------------------------------------------

Series = list[tuple[datetime, str]]  # sortiert, aufeinanderfolgende Duplikate entfernt

UNAVAILABLE = {"unavailable", "unknown", "none", ""}
INACTIVE = {
    "off", "idle", "standby", "paused", "docked", "closed", "locked", "disarmed",
    "not_home", "charging", "stopped", "0", "false", "inactive", "none", "aus",
}
WEEKDAYS_DE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
WD_SHORT = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]


@dataclass
class Metric:
    """Eine berechnete Kennzahl, aus der später ein Sensor wird."""

    key: str                      # stabil, eindeutig (wird Teil der unique_id)
    name: str                     # Anzeigename (ohne Gerätename)
    group: str                    # Gerät, zu dem der Sensor gehört
    value: Any                    # float | int | str | datetime | None
    unit: str | None = None
    kind: str = "number"          # number | duration | time | timestamp | text | count | percent
    icon: str | None = None
    attrs: dict[str, Any] = field(default_factory=dict)
    big_attrs: bool = False       # Attribute nicht im Recorder speichern


@dataclass
class Config:
    persons: list[str] = field(default_factory=list)
    activity: list[str] = field(default_factory=list)
    doors: list[str] = field(default_factory=list)
    locks: list[str] = field(default_factory=list)
    lights: list[str] = field(default_factory=list)
    bedtime_light: str | None = None
    usage: list[str] = field(default_factory=list)
    events: list[str] = field(default_factory=list)
    measurements: list[str] = field(default_factory=list)   # Tagesmittel
    daily_values: list[str] = field(default_factory=list)   # letzter Wert des Tages
    counters: list[str] = field(default_factory=list)       # Zählerstände -> Tageszuwachs
    days: int = 30
    day_start_hour: int = 4
    owners: dict[str, str] = field(default_factory=dict)    # entity_id -> person.entity_id
    labels: dict[str, str] = field(default_factory=dict)    # entity_id -> Anzeigename (automatisch erkannt)
    sleep: dict[str, dict[str, str]] = field(default_factory=dict)  # person -> {"bed": eid, "wake": eid}


@dataclass
class Inputs:
    now: datetime                     # lokale, zeitzonenbewusste Zeit
    start: datetime                   # Beginn des Auswertungsfensters (lokale Mitternacht)
    history: dict[str, Series]
    names: dict[str, str] = field(default_factory=dict)
    units: dict[str, str] = field(default_factory=dict)


# --------------------------------------------------------------------------
# Hilfsfunktionen
# --------------------------------------------------------------------------

def hours(sec: float) -> float:
    return round(sec / 3600, 2)


def fmt_hm(h: float | None) -> str | None:
    """Stunden seit Mitternacht (auch >24) als HH:MM."""
    if h is None or (isinstance(h, float) and math.isnan(h)):
        return None
    m = int(round(h * 60)) % (24 * 60)
    return f"{m // 60:02d}:{m % 60:02d}"


def hod(t: datetime, base: date | None = None) -> float:
    """Uhrzeit als Stunden; nach Mitternacht relativ zu base als >24."""
    h = t.hour + t.minute / 60 + t.second / 3600
    if base is not None and t.date() > base:
        h += 24 * (t.date() - base).days
    return h


def avg(values: Iterable[float | None], nd: int = 2) -> float | None:
    v = [x for x in values if x is not None]
    return round(mean(v), nd) if v else None


def med(values: Iterable[float | None]) -> float | None:
    v = [x for x in values if x is not None]
    return median(v) if v else None


def day_start(d: date, tz, hour: int = 0) -> datetime:
    return datetime.combine(d, time(hour), tzinfo=tz)


def intervals(series: Series, pred: Callable[[str], bool], start: datetime, end: datetime) -> list[tuple[datetime, datetime, str]]:
    """Zeitabschnitte, in denen pred(state) gilt, beschnitten auf [start, end]."""
    out = []
    for i, (t, s) in enumerate(series):
        t2 = series[i + 1][0] if i + 1 < len(series) else end
        a, b = max(t, start), min(t2, end)
        if b > a and pred(s):
            out.append((a, b, s))
    return out


def per_day(ivs: Iterable[tuple], tz) -> dict[date, float]:
    """Sekunden pro Kalendertag."""
    res: dict[date, float] = defaultdict(float)
    for a, b, *_ in ivs:
        while a < b:
            nxt = datetime.combine(a.date() + timedelta(days=1), time(0), tzinfo=tz)
            e = min(b, nxt)
            res[a.date()] += (e - a).total_seconds()
            a = e
    return res


def per_hour(ivs: Iterable[tuple]) -> list[float]:
    """Sekunden pro Stunde des Tages (0–23), über alle Tage summiert."""
    res = [0.0] * 24
    for a, b, *_ in ivs:
        x = a
        while x < b:
            nh = x.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
            e = min(nh, b)
            res[x.hour] += (e - x).total_seconds()
            x = e
    return res


def transitions_to(series: Series, pred: Callable[[str], bool], start: datetime) -> list[datetime]:
    """Zeitpunkte, an denen der Zustand in einen pred-Zustand wechselt."""
    out = []
    prev = None
    for t, s in series:
        if s in UNAVAILABLE:
            continue  # Ausfälle zählen nicht als Wechsel
        if prev is not None and pred(s) and (not pred(prev) or (prev != s and _is_event_like(s))):
            if t >= start:
                out.append(t)
        prev = s
    return out


def _is_event_like(s: str) -> bool:
    # Ereignis- und Szenen-Entitäten haben einen Zeitstempel als Zustand:
    # jeder neue Wert ist ein neues Ereignis.
    return len(s) >= 19 and s[4] == "-" and s[10] in "T "


def is_active(s: str) -> bool:
    return s not in UNAVAILABLE and s.lower() not in INACTIVE


def to_float(s: str) -> float | None:
    try:
        v = float(s)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def zscore(value: float | None, ref: list[float]) -> float | None:
    ref = [r for r in ref if r is not None]
    if value is None or len(ref) < 7:
        return None
    sd = pstdev(ref)
    if sd < 1e-9:
        return None
    return (value - mean(ref)) / sd


def slug(entity_id: str) -> str:
    return entity_id.replace(".", "_")


# --------------------------------------------------------------------------
# Hauptfunktion
# --------------------------------------------------------------------------

class Analyzer:
    def __init__(self, cfg: Config, inp: Inputs) -> None:
        self.cfg = cfg
        self.inp = inp
        self.tz = inp.now.tzinfo
        self.now = inp.now
        self.today = inp.now.date()
        self.start = inp.start
        d0 = inp.start.date()
        self.days = [d0 + timedelta(days=i) for i in range((self.today - d0).days + 1)]
        # Erster Tag mit echten Daten: Liegt der früheste Eintrag nach Fensterbeginn,
        # hat der Recorder weniger gespeichert; dieser angebrochene Tag zählt nicht.
        firsts = [s[0][0] for s in inp.history.values() if s]
        if firsts:
            f = min(firsts)
            data_start = f.date() if f <= inp.start else f.date() + timedelta(days=1)
        else:
            data_start = self.today
        self.data_start = data_start
        self.past = [d for d in self.days if data_start <= d < self.today]   # volle Tage mit Daten
        self.past7 = self.past[-7:]
        self.prev7 = self.past[-14:-7]
        self.yesterday = self.today - timedelta(days=1)
        self.metrics: list[Metric] = []
        self.daily: dict[date, dict[str, Any]] = {d: {} for d in self.days}
        self.facts: list[str] = []
        self.anomaly_checks: list[tuple[str, str, float | None, list[float], str]] = []

    # -- Hilfen ------------------------------------------------------------
    def name(self, eid: str) -> str:
        return self.inp.names.get(eid) or eid.split(".", 1)[-1].replace("_", " ").title()

    def owner(self, eid: str) -> str | None:
        """Name der Person, der eine Entität zugeordnet ist."""
        p = self.cfg.owners.get(eid)
        return self.name(p) if p else None

    def label(self, eid: str) -> str:
        return self.cfg.labels.get(eid) or self.name(eid)

    def h(self, eid: str) -> Series:
        return self.inp.history.get(eid, [])

    def add(self, *args, **kw) -> Metric:
        m = Metric(*args, **kw)
        self.metrics.append(m)
        return m

    def weekday(self, d: date) -> bool:
        return d.weekday() < 5

    def dfmt(self, d: date) -> str:
        return f"{WD_SHORT[d.weekday()]} {d.day:02d}.{d.month:02d}."

    def check(self, label: str, key: str, ref_values: dict[date, float | None], unit: str, fmt: Callable[[float], str] | None = None) -> None:
        """Gestrigen Wert gegen die Tage davor prüfen (für die Auffälligkeiten)."""
        ref = [v for d, v in ref_values.items() if self.data_start <= d < self.yesterday and v is not None]
        val = ref_values.get(self.yesterday)
        self.anomaly_checks.append((label, key, val, ref, unit if fmt is None else "__fmt__"))
        if fmt is not None:
            self._fmts[key] = fmt

    _fmts: dict[str, Callable[[float], str]] = {}

    # -- Ablauf ------------------------------------------------------------
    def run(self) -> dict[str, Any]:
        self._fmts = {}
        home_any = self.presence()
        self.activity()
        self.bedtime()
        self.doors()
        self.locks(home_any)
        self.lights(home_any)
        self.usage()
        self.events()
        self.measurements()
        self.daily_values()
        self.counters()
        self.sleep()
        anomalies = self.anomalies()
        try:
            from .stories import write_stories
        except ImportError:  # eigenständig getestet
            from stories import write_stories  # type: ignore[no-redef]
        write_stories(self, anomalies)
        self.summary(anomalies)
        return {"metrics": self.metrics, "anomalies": anomalies}

    # -- Anwesenheit -------------------------------------------------------
    def trips(self, series: Series) -> list[tuple[datetime, datetime]]:
        """Abwesenheiten: kurze Heimkehr (<10 min) wird überbrückt, Abwesenheit ≥20 min."""
        raw = intervals(series, lambda s: s != "home" and s not in UNAVAILABLE, self.start, self.now)
        merged: list[list[datetime]] = []
        for a, b, _ in raw:
            if merged and (a - merged[-1][1]).total_seconds() < 600:
                merged[-1][1] = b
            else:
                merged.append([a, b])
        return [(a, b) for a, b in merged if (b - a).total_seconds() >= 1200]

    def presence(self) -> list[tuple[datetime, datetime, str]] | None:
        cfg = self.cfg
        if not cfg.persons:
            return None
        per_person_home = {}
        for p in cfg.persons:
            s = self.h(p)
            pname = self.name(p)
            g = f"Person {pname}"
            k = slug(p)
            home = intervals(s, lambda x: x == "home", self.start, self.now)
            per_person_home[p] = home
            hd = per_day(home, self.tz)
            for d in self.days:
                self.daily[d][f"{pname} zuhause h"] = hours(hd.get(d, 0))
            trips = self.trips(s)
            self.add(f"{k}_home_today", "Zuhause heute", g, hours(hd.get(self.today, 0)), "h", "duration", "mdi:home-clock", attrs={"spalte": f"{pname} zuhause h"})
            self.add(f"{k}_home_avg7", "Zuhause Ø 7 Tage", g, avg(hours(hd.get(d, 0)) for d in self.past7), "h", "duration", "mdi:home-clock-outline")
            self.add(f"{k}_home_avg", f"Zuhause Ø {cfg.days} Tage", g, avg(hours(hd.get(d, 0)) for d in self.past), "h", "duration", "mdi:home-clock-outline",
                     attrs={"werktags": avg(hours(hd.get(d, 0)) for d in self.past if self.weekday(d)),
                            "wochenende": avg(hours(hd.get(d, 0)) for d in self.past if not self.weekday(d))})
            total = sum(hd.get(d, 0) for d in self.past)
            span = len(self.past) * 86400
            self.add(f"{k}_home_share", "Zuhause-Anteil", g, round(100 * total / span, 1) if span else None, "%", "percent", "mdi:percent")

            # Abwesenheiten
            trips_today = [t for t in trips if t[0].date() == self.today]
            self.add(f"{k}_trips_today", "Abwesenheiten heute", g, len(trips_today), None, "count", "mdi:walk")
            per_d = Counter(a.date() for a, _ in trips)
            self.add(f"{k}_trips_avg", "Abwesenheiten Ø pro Tag", g, avg(per_d.get(d, 0) for d in self.past), None, "number", "mdi:walk")
            first_dep = {}
            last_ret = {}
            for a, b in trips:
                if a.hour >= cfg.day_start_hour and a.date() not in first_dep:
                    first_dep[a.date()] = a
                if b < self.now:
                    last_ret[b.date()] = b
            fd = first_dep.get(self.today)
            self.add(f"{k}_first_departure_today", "Erster Aufbruch heute", g, fd, None, "timestamp", "mdi:door-open")
            lr = last_ret.get(self.today)
            self.add(f"{k}_last_return_today", "Letzte Heimkehr heute", g, lr, None, "timestamp", "mdi:home-import-outline")
            dep_wd = [hod(first_dep[d]) for d in self.past if d in first_dep and self.weekday(d) and first_dep[d].hour < 14]
            ret_wd = [hod(last_ret[d]) for d in self.past if d in last_ret and self.weekday(d) and last_ret[d].hour >= 12]
            self.add(f"{k}_departure_typ", "Typischer Aufbruch (werktags)", g, fmt_hm(med(dep_wd)), None, "time", "mdi:clock-start",
                     attrs={"stunden": med(dep_wd), "tage": len(dep_wd)})
            self.add(f"{k}_return_typ", "Typische Heimkehr (werktags)", g, fmt_hm(med(ret_wd)), None, "time", "mdi:clock-end",
                     attrs={"stunden": med(ret_wd), "tage": len(ret_wd)})
            if trips:
                la, lb = max(trips, key=lambda t: t[1] - t[0])
                self.add(f"{k}_longest_trip", "Längste Abwesenheit", g, hours((lb - la).total_seconds()), "h", "duration", "mdi:timer-sand",
                         attrs={"von": la.isoformat(), "bis": lb.isoformat()})
            away_d = per_day([(a, b) for a, b in trips], self.tz)
            full_home = [d for d in self.past if away_d.get(d, 0) < 900 and hd.get(d, 0) > 0]
            self.add(f"{k}_days_home", "Tage ganz zuhause", g, len(full_home), "Tage", "count", "mdi:sofa",
                     attrs={"tage": [d.isoformat() for d in full_home]})
            streak = 0
            for d in reversed(self.past):
                if away_d.get(d, 0) >= 900:
                    streak += 1
                else:
                    break
            self.add(f"{k}_out_streak", "Tage in Folge aus dem Haus", g, streak, "Tage", "count", "mdi:calendar-arrow-right")

            # Orte
            zones = intervals(s, lambda x: x not in UNAVAILABLE and x not in ("home", "not_home"), self.start, self.now)
            zh: dict[str, float] = defaultdict(float)
            visits: Counter = Counter()
            prev = None
            for a, b, z in zones:
                zh[z] += (b - a).total_seconds()
                if z != prev:
                    visits[z] += 1
                prev = z
            top = sorted(zh.items(), key=lambda kv: -kv[1])
            self.add(f"{k}_top_place", "Häufigster Ort", g, top[0][0] if top else None, None, "text", "mdi:map-marker-star",
                     attrs={"stunden_pro_ort": {z: hours(v) for z, v in top[:15]}, "besuche": dict(visits.most_common(15))})
            self.add(f"{k}_places", "Verschiedene Orte", g, len(zh), None, "count", "mdi:map-marker-multiple")
            nh = per_day(intervals(s, lambda x: x == "not_home", self.start, self.now), self.tz)
            self.add(f"{k}_away_unknown", "Unterwegs ohne Zone Ø pro Tag", g, avg(hours(nh.get(d, 0)) for d in self.past),
                     "h", "duration", "mdi:map-marker-question")
            # Weg bis zur ersten Zone (morgens)
            commute = []
            for a, b in trips:
                if not (cfg.day_start_hour <= a.hour < 12) or not self.weekday(a.date()) or a.date() >= self.today:
                    continue
                for t, z in s:
                    if a <= t < b and z not in UNAVAILABLE and z not in ("home", "not_home"):
                        commute.append((t - a).total_seconds() / 60)
                        break
            self.add(f"{k}_commute", "Weg bis zum ersten Ort (werktags)", g, round(med(commute), 0) if commute else None, "min", "duration", "mdi:car-clock",
                     attrs={"fahrten": len(commute)})
            # Für Auffälligkeiten
            self.check(f"{pname} zuhause", f"{k}_home", {d: hours(hd.get(d, 0)) for d in self.days}, "h")
            self.check(f"{pname} Aufbruch", f"{k}_dep", {d: hod(first_dep[d]) if d in first_dep else None for d in self.days}, "", fmt_hm)

        # Haushalt
        g = "Haushalt"
        # Zeitachse: Anzahl Personen zuhause
        pts = sorted({self.start, self.now, *[t for p in cfg.persons for t, _ in self.h(p) if self.start <= t <= self.now]})
        # effizient: Zustände schrittweise vorrücken
        idx = {p: 0 for p in cfg.persons}
        cur = {p: None for p in cfg.persons}
        empty, all_home = [], []
        for i, t in enumerate(pts[:-1]):
            for p in cfg.persons:
                s = self.h(p)
                while idx[p] < len(s) and s[idx[p]][0] <= t:
                    cur[p] = s[idx[p]][1]
                    idx[p] += 1
            t2 = pts[i + 1]
            known = [c for c in cur.values() if c is not None and c not in UNAVAILABLE]
            if not known:
                continue
            n_home = sum(1 for c in known if c == "home")
            if n_home == 0:
                empty.append((t, t2, "empty"))
            if n_home == len(cfg.persons):
                all_home.append((t, t2, "all"))
        ed = per_day(empty, self.tz)
        ad = per_day(all_home, self.tz)
        for d in self.days:
            self.daily[d]["Wohnung leer h"] = hours(ed.get(d, 0))
        self.add("household_empty_today", "Wohnung leer heute", g, hours(ed.get(self.today, 0)), "h", "duration", "mdi:home-off-outline", attrs={"spalte": "Wohnung leer h"})
        self.add("household_empty_avg", f"Wohnung leer Ø {cfg.days} Tage", g, avg(hours(ed.get(d, 0)) for d in self.past), "h", "duration", "mdi:home-off-outline",
                 attrs={"werktags": avg(hours(ed.get(d, 0)) for d in self.past if self.weekday(d)),
                        "wochenende": avg(hours(ed.get(d, 0)) for d in self.past if not self.weekday(d))})
        if len(cfg.persons) > 1:
            self.add("household_together_today", "Alle zuhause heute", g, hours(ad.get(self.today, 0)), "h", "duration", "mdi:account-group")
            self.add("household_together_avg", f"Alle zuhause Ø {cfg.days} Tage", g, avg(hours(ad.get(d, 0)) for d in self.past), "h", "duration", "mdi:account-group-outline")
        eh = per_hour(empty)
        self.add("household_empty_profile", "Typisch leere Stunde", g,
                 f"{max(range(24), key=lambda i: eh[i]):02d} Uhr" if any(eh) else None, None, "text", "mdi:home-clock",
                 attrs={"anteil_leer_pro_stunde": [round(100 * v / (3600 * max(1, len(self.days))), 1) for v in eh]})
        self.check("Wohnung leer", "empty", {d: hours(ed.get(d, 0)) for d in self.days}, "h")
        return empty

    # -- Aktivität (Bewegung) ---------------------------------------------
    def activity_events(self) -> list[datetime]:
        ev = []
        for e in self.cfg.activity:
            ev += transitions_to(self.h(e), is_active, self.start)
        return sorted(ev)

    def activity(self) -> None:
        cfg = self.cfg
        if not cfg.activity:
            return
        g = "Haushalt"
        ev = self.activity_events()
        self._ev = ev
        by_day = Counter(t.date() for t in ev)
        for d in self.days:
            self.daily[d]["Bewegungen"] = by_day.get(d, 0)
        self.add("activity_today", "Bewegungen heute", g, by_day.get(self.today, 0), None, "count", "mdi:motion-sensor", attrs={"spalte": "Bewegungen"})
        self.add("activity_avg", "Bewegungen Ø pro Tag", g, avg((by_day.get(d, 0) for d in self.past), 0), None, "number", "mdi:motion-sensor")
        # Erste Aktivität pro Tag (ab day_start_hour)
        first: dict[date, datetime] = {}
        for t in ev:
            if t.hour >= cfg.day_start_hour and t.date() not in first and t.hour < 14:
                first[t.date()] = t
        self._first = first
        for d in self.days:
            self.daily[d]["Erste Aktivität"] = fmt_hm(hod(first[d])) if d in first else None
        self.add("first_activity_today", "Erste Aktivität heute", g, first.get(self.today), None, "timestamp", "mdi:weather-sunset-up")
        wd = [hod(first[d]) for d in self.past if d in first and self.weekday(d)]
        we = [hod(first[d]) for d in self.past if d in first and not self.weekday(d)]
        self.add("first_activity_weekday", "Typischer Start (werktags)", g, fmt_hm(med(wd)), None, "time", "mdi:alarm", attrs={"stunden": med(wd), "tage": len(wd)})
        self.add("first_activity_weekend", "Typischer Start (Wochenende)", g, fmt_hm(med(we)), None, "time", "mdi:alarm-snooze", attrs={"stunden": med(we), "tage": len(we)})
        early = [d for d in self.past if d in first and hod(first[d]) < 6]
        self.add("early_days", "Frühaufsteher-Tage (vor 6 Uhr)", g, len(early), "Tage", "count", "mdi:weather-night-partly-cloudy")
        # Letzte Aktivität am Abend (bis day_start_hour des Folgetags)
        last: dict[date, datetime] = {}
        for t in ev:
            base = t.date() if t.hour >= cfg.day_start_hour else t.date() - timedelta(days=1)
            if t.hour >= 18 or t.hour < cfg.day_start_hour:
                last[base] = t
        self._last = last
        y = last.get(self.yesterday)
        self.add("last_activity_yesterday", "Letzte Aktivität gestern Abend", g, y, None, "timestamp", "mdi:weather-night")
        lv = [hod(last[d], d) for d in self.past if d in last]
        self.add("last_activity_typ", "Typische letzte Aktivität", g, fmt_hm(med(lv)), None, "time", "mdi:bed-clock", attrs={"stunden": med(lv)})
        owl = [d for d in self.past if d in last and hod(last[d], d) >= 24]
        self.add("owl_days", "Nachteulen-Tage (nach Mitternacht)", g, len(owl), "Tage", "count", "mdi:owl")
        # Nacht (0 bis day_start_hour)
        night = Counter(t.date() for t in ev if t.hour < cfg.day_start_hour)
        self.add("night_activity_last", "Nächtliche Bewegungen letzte Nacht", g, night.get(self.today, 0), None, "count", "mdi:weather-night")
        self.add("night_activity_avg", "Nächtliche Bewegungen Ø", g, avg(night.get(d, 0) for d in self.past), None, "number", "mdi:weather-night")
        quiet = [d for d in self.past if night.get(d, 0) == 0]
        self.add("quiet_nights", "Ruhige Nächte", g, len(quiet), "Nächte", "count", "mdi:sleep")
        # Profile
        hrs = Counter(t.hour for t in ev if self.data_start <= t.date() < self.today)
        wds = Counter(t.date().weekday() for t in ev if self.data_start <= t.date() < self.today)
        nwd = Counter(d.weekday() for d in self.past)
        wd_avg = {i: wds.get(i, 0) / nwd[i] for i in range(7) if nwd.get(i)}
        grid = Counter((t.date().weekday(), t.hour) for t in ev if self.data_start <= t.date() < self.today)
        heat = [[round(grid.get((w, h), 0) / nwd[w], 1) if nwd.get(w) else 0 for h in range(24)] for w in range(7)]
        self.add("busiest_hour", "Aktivste Stunde", g, f"{hrs.most_common(1)[0][0]:02d} Uhr" if hrs else None, None, "text", "mdi:chart-bell-curve",
                 attrs={"bewegungen_pro_stunde": [hrs.get(i, 0) for i in range(24)], "heatmap": heat})
        if wd_avg:
            bw = max(wd_avg, key=wd_avg.get)
            qw = min(wd_avg, key=wd_avg.get)
            self.add("busiest_weekday", "Aktivster Wochentag", g, WEEKDAYS_DE[bw], None, "text", "mdi:calendar-star",
                     attrs={"bewegungen_pro_wochentag": {WEEKDAYS_DE[i]: round(v, 1) for i, v in wd_avg.items()}})
            self.add("quietest_weekday", "Ruhigster Wochentag", g, WEEKDAYS_DE[qw], None, "text", "mdi:calendar-blank")
        self.check("Erste Aktivität", "first", {d: hod(first[d]) if d in first else None for d in self.days}, "", fmt_hm)
        self.check("Bewegungen", "act", {d: float(by_day.get(d, 0)) for d in self.days}, "")
        self.check("Nächtliche Bewegungen", "night", {d: float(night.get(d, 0)) for d in self.days}, "")

    # -- Bettzeit ----------------------------------------------------------
    def bedtime(self) -> None:
        cfg = self.cfg
        g = "Haushalt"
        bed: dict[date, float] = {}
        src = None
        if cfg.bedtime_light:
            src = "Licht"
            s = self.h(cfg.bedtime_light)
            for i in range(1, len(s)):
                t, st = s[i]
                if st == "off" and s[i - 1][1] == "on" and (t - s[i - 1][0]).total_seconds() > 60:
                    if t.hour >= 20 or t.hour < cfg.day_start_hour:
                        base = t.date() if t.hour >= cfg.day_start_hour else t.date() - timedelta(days=1)
                        bed[base] = hod(t, base)
        elif getattr(self, "_last", None):
            src = "Bewegung"
            bed = {d: hod(t, d) for d, t in self._last.items()}
        if not bed:
            return
        for d in self.days:
            self.daily[d]["Bettzeit"] = fmt_hm(bed.get(d))
        self.add("bedtime_yesterday", "Bettzeit gestern", g, fmt_hm(bed.get(self.yesterday)), None, "time", "mdi:bed",
                 attrs={"quelle": src, "stunden": bed.get(self.yesterday)})
        vals = [bed[d] for d in self.past if d in bed]
        self.add("bedtime_typ", "Typische Bettzeit", g, fmt_hm(med(vals)), None, "time", "mdi:bed-clock",
                 attrs={"quelle": src,
                        "vor_arbeitstagen": fmt_hm(med(bed[d] for d in self.past if d in bed and d.weekday() in (6, 0, 1, 2, 3))),
                        "vor_freien_tagen": fmt_hm(med(bed[d] for d in self.past if d in bed and d.weekday() in (4, 5)))})
        if len(vals) >= 3:
            self.add("bedtime_spread", "Schwankung der Bettzeit", g, round(pstdev(vals) * 60), "min", "duration", "mdi:sine-wave",
                     attrs={"hinweis": "Standardabweichung; klein = regelmässig"})
        first = getattr(self, "_first", {})
        wake = []
        for d in self.past:
            nd = d + timedelta(days=1)
            if d in bed and nd in first:
                wake.append(hod(first[nd], d) - bed[d])
        rest = [w for w in wake if 2 < w < 16]
        self.add("night_rest", "Nachtruhe Ø (Bettzeit bis Start)", g, round(mean(rest), 2) if rest else None, "h", "duration", "mdi:power-sleep",
                 attrs={"naechte": len(rest)})
        awake = [bed[d] - hod(first[d]) for d in self.past if d in bed and d in first]
        self.add("awake_window", "Wachfenster Ø", g, round(mean(awake), 2) if awake else None, "h", "duration", "mdi:sun-clock")
        self.check("Bettzeit", "bed", {d: bed.get(d) for d in self.days}, "", fmt_hm)

    # -- Türen -------------------------------------------------------------
    def doors(self) -> None:
        if not self.cfg.doors:
            return
        g = "Haushalt"
        opens: list[datetime] = []
        long_open = 0
        for e in self.cfg.doors:
            s = self.h(e)
            opens += transitions_to(s, lambda x: x == "on" or x == "open", self.start)
            for a, b, _ in intervals(s, lambda x: x in ("on", "open"), self.start, self.now):
                if (b - a).total_seconds() > 300:
                    long_open += 1
        by = Counter(t.date() for t in opens)
        for d in self.days:
            self.daily[d]["Türöffnungen"] = by.get(d, 0)
        hrs = Counter(t.hour for t in opens)
        self.add("door_today", "Türöffnungen heute", g, by.get(self.today, 0), None, "count", "mdi:door-open", attrs={"spalte": "Türöffnungen"})
        self.add("door_avg", "Türöffnungen Ø pro Tag", g, avg((by.get(d, 0) for d in self.past), 1), None, "number", "mdi:door",
                 attrs={"pro_stunde": [hrs.get(i, 0) for i in range(24)],
                        "rekord": max(((by.get(d, 0), d) for d in self.past), default=(0, None))[0]})
        self.add("door_long_open", "Tür länger als 5 min offen", g, long_open, "mal", "count", "mdi:door-open")
        self.check("Türöffnungen", "door", {d: float(by.get(d, 0)) for d in self.days}, "")

    # -- Schlösser ---------------------------------------------------------
    def locks(self, empty) -> None:
        if not self.cfg.locks:
            return
        g = "Haushalt"
        unl = []
        for e in self.cfg.locks:
            unl += intervals(self.h(e), lambda x: x in ("unlocked", "open", "opening", "unlocking", "jammed"), self.start, self.now)
        ud = per_day(unl, self.tz)
        self.add("unlocked_today", "Unverriegelt heute", g, hours(ud.get(self.today, 0)), "h", "duration", "mdi:lock-open-variant")
        self.add("unlocked_avg", "Unverriegelt Ø pro Tag", g, avg(hours(ud.get(d, 0)) for d in self.past), "h", "duration", "mdi:lock-open-variant-outline")
        if empty is not None:
            risky = []
            for a, b, _ in unl:
                for ea, eb, _ in empty:
                    ov = (min(b, eb) - max(a, ea)).total_seconds()
                    if ov > 120:
                        risky.append(max(a, ea))
                        break
            self.add("unlocked_empty", "Unverriegelt bei leerer Wohnung", g, len(risky), "mal", "count", "mdi:shield-alert-outline",
                     attrs={"zeitpunkte": [t.isoformat() for t in risky[-10:]]})
        locks_n = Counter()
        for e in self.cfg.locks:
            for t in transitions_to(self.h(e), lambda x: x == "locked", self.start):
                locks_n[t.date()] += 1
        self.add("lock_avg", "Abschliessen Ø pro Tag", g, avg((locks_n.get(d, 0) for d in self.past), 1), None, "number", "mdi:lock")

    # -- Licht -------------------------------------------------------------
    def lights(self, empty) -> None:
        if not self.cfg.lights:
            return
        g = "Licht"
        tot: dict[date, float] = defaultdict(float)
        per_light: dict[str, float] = {}
        all_iv = []
        for e in self.cfg.lights:
            iv = intervals(self.h(e), lambda x: x == "on", self.start, self.now)
            all_iv += iv
            for d, v in per_day(iv, self.tz).items():
                tot[d] += v
            per_light[self.name(e)] = sum((b - a).total_seconds() for a, b, _ in iv if a.date() < self.today)
        for d in self.days:
            self.daily[d]["Lichtstunden"] = hours(tot.get(d, 0))
        self.add("light_today", "Lichtstunden heute", g, hours(tot.get(self.today, 0)), "h", "duration", "mdi:lightbulb-on", attrs={"spalte": "Lichtstunden"})
        self.add("light_avg", "Lichtstunden Ø pro Tag", g, avg(hours(tot.get(d, 0)) for d in self.past), "h", "duration", "mdi:lightbulb-on-outline",
                 attrs={"pro_stunde_summe_h": [hours(v) for v in per_hour(all_iv)]})
        top = sorted(per_light.items(), key=lambda kv: -kv[1])
        self.add("light_top", "Meistgenutztes Licht", g, top[0][0] if top and top[0][1] > 0 else None, None, "text", "mdi:lightbulb-group",
                 attrs={"stunden_pro_licht": {k: hours(v) for k, v in top}})
        if empty is not None:
            wasted = 0.0
            wasted_today = 0.0
            forgot = 0
            for a, b, _ in all_iv:
                ov_tot = 0.0
                for ea, eb, _ in empty:
                    ov = (min(b, eb) - max(a, ea)).total_seconds()
                    if ov > 0:
                        ov_tot += ov
                        if max(a, ea).date() == self.today:
                            wasted_today += ov
                wasted += ov_tot
                if ov_tot > 900:
                    forgot += 1
            self.add("light_empty_today", "Licht bei leerer Wohnung heute", g, hours(wasted_today), "h", "duration", "mdi:lightbulb-alert-outline")
            self.add("light_empty_total", f"Licht bei leerer Wohnung ({self.cfg.days} Tage)", g, hours(wasted), "h", "duration", "mdi:lightbulb-alert")
            self.add("light_forgotten", "Licht vergessen (>15 min, niemand da)", g, forgot, "mal", "count", "mdi:lightbulb-question")
        self.check("Lichtstunden", "light", {d: hours(tot.get(d, 0)) for d in self.days}, "h")

    # -- Nutzung (beliebige Geräte) ---------------------------------------
    def usage(self) -> None:
        for e in self.cfg.usage:
            s = self.h(e)
            n = self.name(e)
            g = f"Nutzung {n}"
            k = slug(e)
            iv = intervals(s, is_active, self.start, self.now)
            # Sitzungen: Pausen < 2 min zusammenfassen, Sitzung ≥ 1 min
            sess: list[list[datetime]] = []
            for a, b, _ in iv:
                if sess and (a - sess[-1][1]).total_seconds() < 120:
                    sess[-1][1] = b
                else:
                    sess.append([a, b])
            sess = [x for x in sess if (x[1] - x[0]).total_seconds() >= 60]
            ud = per_day(iv, self.tz)
            for d in self.days:
                self.daily[d][f"{n} h"] = hours(ud.get(d, 0))
            sd = Counter(a.date() for a, _ in sess)
            used_days = [d for d in self.past if ud.get(d, 0) > 60]
            starts = [hod(a) for a, _ in sess if a.date() < self.today]
            dur = [(b - a).total_seconds() / 60 for a, b in sess]
            hrs = per_hour(iv)
            last_use = max((b for _, b in sess), default=None)
            active_now = bool(s) and is_active(s[-1][1])
            self.add(f"{k}_today", "Nutzung heute", g, hours(ud.get(self.today, 0)), "h", "duration", "mdi:timer-outline",
                     attrs={"spalte": f"{n} h", **({"person": self.owner(e)} if self.owner(e) else {}),
                            "sitzungen_heute": sd.get(self.today, 0), "aktiv": active_now,
                            "zuletzt": None if active_now or last_use is None else last_use.isoformat()})
            self.add(f"{k}_avg", f"Nutzung Ø pro Tag", g, avg(hours(ud.get(d, 0)) for d in self.past), "h", "duration", "mdi:timer-sand",
                     attrs={"tage_genutzt": len(used_days), "von_tagen": len(self.past),
                            "summe_h": hours(sum(ud.get(d, 0) for d in self.past)),
                            "pro_stunde_summe_h": [hours(v) for v in hrs]})
            self.add(f"{k}_sessions", "Sitzungen Ø pro Tag", g, avg((sd.get(d, 0) for d in self.past), 1), None, "number", "mdi:counter",
                     attrs={"dauer_median_min": round(median(dur), 1) if dur else None})
            self.add(f"{k}_typical_start", "Übliche Startzeit", g, fmt_hm(med(starts)), None, "time", "mdi:clock-outline",
                     attrs={"meistgenutzte_stunde": max(range(24), key=lambda i: hrs[i]) if any(hrs) else None})
            if sess:
                la, lb = max(sess, key=lambda x: x[1] - x[0])
                self.add(f"{k}_longest", "Längste Sitzung", g, round((lb - la).total_seconds() / 60), "min", "duration", "mdi:timer-alert-outline",
                         attrs={"beginn": la.isoformat()})
            self.check(f"{n} Nutzung", f"{k}_use", {d: hours(ud.get(d, 0)) for d in self.days}, "h")

    # -- Ereignisse (Tasten, Szenen, Skripte) -----------------------------
    def events(self) -> None:
        if not self.cfg.events:
            return
        g = "Ereignisse"
        total = Counter()
        for e in self.cfg.events:
            ev = transitions_to(self.h(e), lambda x: x not in UNAVAILABLE and x.lower() not in ("off", "idle"), self.start)
            by = Counter(t.date() for t in ev)
            total.update(by)
            n = self.name(e)
            hrs = Counter(t.hour for t in ev)
            self.add(f"{slug(e)}_count_avg", f"{n} Ø pro Tag", g, avg((by.get(d, 0) for d in self.past), 1), None, "number", "mdi:gesture-tap-button",
                     attrs={"heute": by.get(self.today, 0), "gesamt": sum(v for d, v in by.items() if d < self.today),
                            "zuletzt": ev[-1].isoformat() if ev else None,
                            "haeufigste_stunde": hrs.most_common(1)[0][0] if hrs else None})
        self.add("events_today", "Ereignisse heute", g, total.get(self.today, 0), None, "count", "mdi:gesture-tap")
        self.add("events_avg", "Ereignisse Ø pro Tag", g, avg((total.get(d, 0) for d in self.past), 1), None, "number", "mdi:gesture-tap")

    # -- Messwerte (Tagesmittel) ------------------------------------------
    def _daily_numeric(self, e: str, how: str) -> dict[date, float]:
        s = self.h(e)
        res: dict[date, float] = {}
        if how == "last":
            for t, st in s:
                v = to_float(st)
                if v is not None and t >= self.start:
                    res[t.date()] = v
            return res
        # zeitgewichteter Mittelwert pro Tag
        acc: dict[date, list[float]] = defaultdict(lambda: [0.0, 0.0])
        for a, b, st in intervals(s, lambda x: to_float(x) is not None, self.start, self.now):
            v = to_float(st)
            for d, sec in per_day([(a, b)], self.tz).items():
                acc[d][0] += v * sec
                acc[d][1] += sec
        return {d: w / sec for d, (w, sec) in acc.items() if sec > 0}

    def _numeric_metrics(self, e: str, series: dict[date, float], group: str, label: str) -> None:
        k = slug(e)
        person = self.owner(e)
        if person:
            # Zugeordnete Werte gehören zur Person: eigene Gruppe und Spalte «Jonas Schritte»
            group = f"Person {person}"
            n_disp = self.label(e)
            n = f"{person} {n_disp}" if not n_disp.lower().startswith(person.split()[0].lower()) else n_disp
        else:
            n = n_disp = self.label(e)
        p7 = [series[d] for d in self.past7 if d in series]
        pp = [series[d] for d in self.prev7 if d in series]
        pa = [series[d] for d in self.past if d in series]
        a7, ap = (mean(p7) if p7 else None), (mean(pp) if pp else None)
        trend = round(100 * (a7 - ap) / abs(ap), 1) if a7 is not None and ap not in (None, 0) else None
        nd = 0 if pa and max(abs(x) for x in pa) >= 100 else 2
        unit = self.inp.units.get(e)
        mx = max(((v, d) for d, v in series.items() if d < self.today), default=None)
        mn = min(((v, d) for d, v in series.items() if d < self.today), default=None)
        extra = {"person": person} if person else {}
        self.add(f"{k}_avg7", f"{n_disp} Ø 7 Tage", group, round(a7, nd) if a7 is not None else None, unit, "number", "mdi:chart-line",
                 attrs={"spalte": n, "tageswert": label, "vorwoche": round(ap, nd) if ap is not None else None, "trend_prozent": trend, **extra})
        self.add(f"{k}_avg", f"{n_disp} Ø {self.cfg.days} Tage", group, round(mean(pa), nd) if pa else None, unit, "number", "mdi:chart-bell-curve-cumulative",
                 attrs={"tageswert": label,
                        "hoechster_tag": {"wert": round(mx[0], nd), "datum": mx[1].isoformat()} if mx else None,
                        "tiefster_tag": {"wert": round(mn[0], nd), "datum": mn[1].isoformat()} if mn else None,
                        "tage": len(pa)})
        self.add(f"{k}_trend", f"{n_disp} Trend zur Vorwoche", group, trend, "%", "percent", "mdi:trending-up", attrs=dict(extra))
        for d in self.days:
            if d in series:
                self.daily[d][n] = round(series[d], nd)

    def measurements(self) -> None:
        for e in self.cfg.measurements:
            self._numeric_metrics(e, self._daily_numeric(e, "mean"), "Messwerte", "Tagesmittel")

    def daily_values(self) -> None:
        for e in self.cfg.daily_values:
            self._numeric_metrics(e, self._daily_numeric(e, "last"), "Tageswerte", "letzter Wert des Tages")

    # -- Zähler -------------------------------------------------------------
    def counters(self) -> None:
        for e in self.cfg.counters:
            last = self._daily_numeric(e, "last")
            # Stand zu Beginn des Fensters
            start_v = None
            for t, st in self.h(e):
                if t <= self.start and to_float(st) is not None:
                    start_v = to_float(st)
            delta: dict[date, float] = {}
            prev = start_v
            for d in self.days:
                if d in last:
                    if prev is not None:
                        dv = last[d] - prev
                        delta[d] = dv if dv >= 0 else last[d]  # Zähler-Reset
                    prev = last[d]
                elif prev is not None:
                    delta[d] = 0.0
            n = self.name(e)
            k = slug(e)
            unit = self.inp.units.get(e)
            vals = [delta.get(d, 0.0) for d in self.past]
            nd = 0 if vals and max(vals) >= 100 else 2
            week = sum(delta.get(self.today - timedelta(days=i), 0.0) for i in range(self.today.weekday() + 1))
            self.add(f"{k}_today", f"{n} heute", "Zähler", round(delta.get(self.today, 0.0), nd), unit, "number", "mdi:counter", attrs={"spalte": f"{n} Δ"})
            self.add(f"{k}_week", f"{n} diese Woche", "Zähler", round(week, nd), unit, "number", "mdi:calendar-week")
            self.add(f"{k}_avg", f"{n} Ø pro Tag", "Zähler", round(mean(vals), nd) if vals else None, unit, "number", "mdi:chart-bar",
                     attrs={"summe": round(sum(vals), nd), "tage_mit_zuwachs": sum(1 for v in vals if v > 0),
                            "rekord": max(((round(v, nd), d.isoformat()) for d, v in delta.items() if d < self.today), default=None)})
            for d in self.days:
                self.daily[d][f"{n} Δ"] = round(delta.get(d, 0.0), nd)

    # -- Schlaf aus zugeordneten Uhren ---------------------------------------
    def _times(self, e: str) -> list[datetime]:
        """Zeitstempel-Zustände (z. B. Einschlafzeit der Uhr) als lokale Zeiten."""
        out = []
        for _, st in self.h(e):
            if st in UNAVAILABLE:
                continue
            try:
                t = datetime.fromisoformat(st.replace("Z", "+00:00"))
            except ValueError:
                continue
            if t.tzinfo is None:
                t = t.replace(tzinfo=self.tz)
            t = t.astimezone(self.tz)
            if t.date() >= self.start.date() - timedelta(days=1):
                out.append(t)
        return out

    def sleep(self) -> None:
        for pid, src in self.cfg.sleep.items():
            pname = self.name(pid)
            g = f"Person {pname}"
            k = slug(pid)
            bed: dict[date, float] = {}   # Nacht auf Tag D: Stunden relativ zu D 00:00 (negativ = vor Mitternacht)
            wake: dict[date, float] = {}
            if src.get("bed"):
                for t in self._times(src["bed"]):
                    d = t.date() + timedelta(days=1) if t.hour >= 12 else t.date()
                    bed[d] = hod(t) - (24 if t.hour >= 12 else 0)
            if src.get("wake"):
                for t in self._times(src["wake"]):
                    if t.hour < 16:
                        wake[t.date()] = hod(t)
            if not bed and not wake:
                continue
            dur_h = {d: wake[d] - bed[d] for d in bed if d in wake and 2 < wake[d] - bed[d] < 16}
            for d in self.days:
                if d in bed:
                    self.daily[d][f"{pname} Schlaf von"] = fmt_hm(bed[d] % 24)
                if d in wake:
                    self.daily[d][f"{pname} Schlaf bis"] = fmt_hm(wake[d])
                if d in dur_h:
                    self.daily[d][f"{pname} Schlaf h"] = round(dur_h[d], 2)
            nights = [d for d in self.days if self.data_start <= d <= self.today]
            work = [d for d in nights if d.weekday() < 5]     # Nacht vor einem Werktag
            free = [d for d in nights if d.weekday() >= 5]
            mb = med(bed[d] for d in nights if d in bed)
            mw = med(wake[d] for d in nights if d in wake)
            last = self.today if self.today in bed or self.today in wake else None
            self.add(f"{k}_sleep_last", "Letzte Nacht", g,
                     f"{fmt_hm(bed[last] % 24) if last in bed else '?'}–{fmt_hm(wake[last]) if last in wake else '?'}" if last else None,
                     None, "text", "mdi:sleep",
                     attrs={"dauer_h": round(dur_h[last], 2) if last in dur_h else None, "person": pname})
            self.add(f"{k}_sleep_bed", "Einschlafen typisch", g, fmt_hm(mb % 24) if mb is not None else None, None, "time", "mdi:bed-clock",
                     attrs={"vor_werktagen": fmt_hm((med(bed[d] for d in work if d in bed) or 0) % 24) if any(d in bed for d in work) else None,
                            "vor_freien_tagen": fmt_hm((med(bed[d] for d in free if d in bed) or 0) % 24) if any(d in bed for d in free) else None,
                            "person": pname, "spalte": f"{pname} Schlaf von"})
            self.add(f"{k}_sleep_wake", "Aufwachen typisch", g, fmt_hm(mw) if mw is not None else None, None, "time", "mdi:weather-sunset-up",
                     attrs={"werktags": fmt_hm(med(wake[d] for d in work if d in wake)),
                            "wochenende": fmt_hm(med(wake[d] for d in free if d in wake)),
                            "person": pname, "spalte": f"{pname} Schlaf bis"})
            d7 = [dur_h[d] for d in self.days[-7:] if d in dur_h]
            dall = [dur_h[d] for d in nights if d in dur_h]
            self.add(f"{k}_sleep_avg7", "Schlaf Ø 7 Nächte", g, round(mean(d7), 2) if d7 else None, "h", "duration", "mdi:power-sleep",
                     attrs={"person": pname, "spalte": f"{pname} Schlaf h"})
            self.add(f"{k}_sleep_avg", f"Schlaf Ø {self.cfg.days} Nächte", g, round(mean(dall), 2) if dall else None, "h", "duration", "mdi:power-sleep",
                     attrs={"person": pname, "naechte": len(dall),
                            "kuerzeste": round(min(dall), 2) if dall else None, "laengste": round(max(dall), 2) if dall else None})
            if len(dall) >= 3:
                bv = [bed[d] for d in nights if d in bed]
                self.add(f"{k}_sleep_spread", "Schwankung Einschlafzeit", g, round(pstdev(bv) * 60) if len(bv) >= 3 else None, "min", "duration",
                         "mdi:sine-wave", attrs={"person": pname})
            self.check(f"{pname} Schlaf", f"{k}_sleep", {d: dur_h.get(d) for d in self.days}, "h")

    # -- Auffälligkeiten ----------------------------------------------------
    def anomalies(self) -> list[dict[str, Any]]:
        out = []
        for label, key, val, ref, unit in self.anomaly_checks:
            z = zscore(val, ref)
            if z is None or abs(z) < 2:
                continue
            fmt = self._fmts.get(key)
            show = (lambda x: fmt(x)) if fmt else (lambda x: f"{round(x, 1)}{(' ' + unit) if unit else ''}")
            out.append({
                "key": key,
                "kennzahl": label,
                "gestern": show(val),
                "ueblich": show(mean(ref)),
                "richtung": "höher/später" if z > 0 else "tiefer/früher",
                "z": round(z, 1),
                "text": f"{label}: {show(val)} (sonst Ø {show(mean(ref))})",
            })
        out.sort(key=lambda a: -abs(a["z"]))
        return out

    # -- Zusammenfassung ----------------------------------------------------
    def summary(self, anomalies) -> None:
        try:
            from .stories import dlong, dur
        except ImportError:  # eigenständig getestet
            from stories import dlong, dur  # type: ignore[no-redef]
        facts = []
        first = getattr(self, "_first", {})
        last = getattr(self, "_last", {})
        if first:
            d, t = min(((d, t) for d, t in first.items() if self.data_start <= d < self.today), key=lambda x: hod(x[1]), default=(None, None))
            if d:
                facts.append(f"Am frühesten ging es am {dlong(d)} los, schon um {fmt_hm(hod(t))}.")
        if last:
            d, t = max(((d, t) for d, t in last.items() if self.data_start <= d < self.today), key=lambda x: hod(x[1], x[0]), default=(None, None))
            if d:
                facts.append(f"Am längsten wach wart ihr am {dlong(d)}, bis {fmt_hm(hod(t, d))}.")
        for key, tmpl in [("Bewegungen", "Am meisten los war am {d} mit {v} Bewegungen."),
                          ("Türöffnungen", "Die Tür ging am {d} am häufigsten auf, {v}-mal."),
                          ("Lichtstunden", "Am meisten Licht brannte am {d}, zusammen {h}."),
                          ("Wohnung leer h", "Am längsten leer stand die Wohnung am {d}, {h} lang.")]:
            vals = [(v, d) for d, row in self.daily.items() if self.data_start <= d < self.today and (v := row.get(key)) is not None]
            if vals:
                v, d = max(vals)
                if v:
                    facts.append(tmpl.format(d=dlong(d), v=v, h=dur(v)))
        for p in self.cfg.persons:
            pn = self.name(p)
            vals = [(v, d) for d, row in self.daily.items() if self.data_start <= d < self.today and (v := row.get(f"{pn} zuhause h")) is not None]
            if vals:
                v, d = max(vals)
                facts.append(f"{pn} war am {dlong(d)} am längsten zuhause, {dur(v)}.")
        for m in self.metrics:
            if m.key.endswith("_longest") and m.value:
                facts.append(f"Die längste Sitzung mit {m.group.replace('Nutzung ', '')} dauerte {dur(m.value / 60)}.")
        table = [{"datum": d.isoformat(), **{k: v for k, v in row.items() if v is not None}}
                 for d, row in sorted(self.daily.items()) if d >= self.data_start]
        self.add("summary", "Zusammenfassung", "Haushalt", len(self.past), "Tage", "count", "mdi:chart-box-outline",
                 attrs={"zeitraum_von": max(self.start.date(), self.data_start).isoformat(), "zeitraum_bis": self.today.isoformat(),
                        "rekorde": facts, "auffaelligkeiten_gestern": [a["text"] for a in anomalies],
                        "tage": table}, big_attrs=True)


def analyze(cfg: Config, inp: Inputs) -> dict[str, Any]:
    return Analyzer(cfg, inp).run()
