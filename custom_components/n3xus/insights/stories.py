"""Persönliche Rückblicke als fliessender Text.

Aus den berechneten Kennzahlen entsteht pro Person und für den Haushalt ein
kurzer Brief in wenigen Absätzen. Jeder Satz erscheint nur, wenn die nötigen
Daten da sind; Zahlen sind in die Sätze eingebaut, es gibt keine Aufzählungen.
"""

from __future__ import annotations

from datetime import datetime
import re
from typing import TYPE_CHECKING, Any

try:
    from .analysis import slug
except ImportError:  # eigenständig getestet
    from analysis import slug  # type: ignore[no-redef]

if TYPE_CHECKING:
    from .analysis import Analyzer, Metric


# --------------------------------------------------------------------------
# Formulierhilfen
# --------------------------------------------------------------------------

def num(v: float | int | None, nd: int = 1) -> str:
    """Zahl im Schweizer Format: 8'420 bzw. 14.5."""
    if v is None:
        return "–"
    if abs(v) >= 1000 or nd == 0:
        return f"{round(v):,}".replace(",", "'")
    s = f"{v:.{nd}f}"
    return s.rstrip("0").rstrip(".") if "." in s else s


def dur(h: float | None) -> str:
    """Stunden in Worten: «3 Stunden 20 Minuten», «gut 7 Stunden», «45 Minuten»."""
    if h is None:
        return "–"
    if h >= 36:
        days, rest = divmod(h, 24)
        days = int(days)
        if rest >= 18:
            return f"knapp {days + 1} Tage"
        if rest >= 9:
            return f"{days}½ Tage" if days > 1 else "anderthalb Tage"
        return f"gut {days} Tage" if rest >= 3 else f"{days} Tage"
    m = int(round(h * 60))
    if m < 60:
        return f"{m} Minuten" if m != 1 else "eine Minute"
    hh, mm = divmod(m, 60)
    if mm < 8:
        return "eine Stunde" if hh == 1 else f"{hh} Stunden"
    if mm > 52:
        return f"knapp {hh + 1} Stunden"
    if 23 <= mm <= 37:
        return f"{'anderthalb' if hh == 1 else f'{hh}½'} Stunden"
    return f"{'gut eine Stunde' if hh == 1 else f'gut {hh} Stunden'}" if mm < 23 else f"knapp {hh + 1} Stunden"


def times(n: float | None) -> str:
    if n is None:
        return ""
    r = round(n)
    return {0: "kaum", 1: "einmal", 2: "zweimal", 3: "dreimal", 4: "viermal"}.get(r, f"{num(n)}-mal")


def join(items: list[str]) -> str:
    items = [i for i in items if i]
    if not items:
        return ""
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " und " + items[-1]


def b(s: str) -> str:
    """Hervorhebung (wird im Dashboard farbig dargestellt)."""
    return f"**{s}**"


MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]
DAYS = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]


def dlong(d) -> str:
    """«Mittwoch, 2. Dezember»"""
    return f"{DAYS[d.weekday()]}, {d.day}. {MONTHS[d.month - 1]}"


def clock(t: datetime | None) -> str | None:
    return t.strftime("%H:%M") if t else None


def sentence(*parts: str) -> str:
    s = " ".join(p for p in parts if p).strip()
    return (s[0].upper() + s[1:]) if s else ""


# --------------------------------------------------------------------------
# Auffälligkeiten als Satz
# --------------------------------------------------------------------------

def anomaly_phrase(an: dict[str, Any], du: bool) -> str:
    key, up = an.get("key", ""), an["z"] > 0
    val, usual = an["gestern"], an["ueblich"]
    you = "du" if du else "ihr"
    if key.endswith("_home"):
        return f"{'warst ' + you if du else 'wart ihr'} mit {val} {'ungewöhnlich lange' if up else 'deutlich weniger'} zuhause (sonst etwa {usual})"
    if key.endswith("_dep"):
        return f"{'bist ' + you if du else 'seid ihr'} erst um {val} aufgebrochen statt wie meist um {usual}" if up else f"{'bist ' + you if du else 'seid ihr'} schon um {val} los, früher als die üblichen {usual}"
    if key == "first":
        return f"begann der Tag erst um {val}" if up else f"begann der Tag schon um {val}"
    if key == "bed":
        return f"ging das Licht erst um {val} aus" if up else f"ging das Licht schon um {val} aus"
    if key == "empty":
        return f"stand die Wohnung {val} leer, sonst eher {usual}" if up else f"war fast immer jemand da"
    if key == "act":
        return f"war mit {val} Bewegungen {'viel mehr' if up else 'viel weniger'} los als sonst"
    if key == "night":
        return f"war die Nacht mit {val} Bewegungen unruhiger als üblich" if up else "war die Nacht ruhiger als sonst"
    if key == "door":
        return f"ging die Tür {val}-mal auf, {'deutlich öfter' if up else 'seltener'} als sonst"
    if key == "light":
        return f"brannte das Licht insgesamt {val}, {'mehr' if up else 'weniger'} als üblich"
    if key.endswith("_sleep"):
        return f"{'hast' if du else 'habt ihr'} mit {val} {'ungewöhnlich lange' if up else 'deutlich kürzer'} geschlafen (sonst etwa {usual})"
    if key.endswith("_use"):
        name = an["kennzahl"].replace(" Nutzung", "")
        return f"lief {name} {'mit ' + val + ' auffällig lange' if up else 'kaum'}"
    return f"lag {an['kennzahl']} bei {val} statt bei etwa {usual}"


# --------------------------------------------------------------------------
# Texte
# --------------------------------------------------------------------------

class StoryWriter:
    def __init__(self, a: Analyzer, anomalies: list[dict[str, Any]]) -> None:
        self.a = a
        self.anomalies = anomalies
        self.by_key: dict[str, Metric] = {m.key: m for m in a.metrics}

    def v(self, key: str):
        m = self.by_key.get(key)
        return m.value if m else None

    def at(self, key: str, attr: str):
        m = self.by_key.get(key)
        return m.attrs.get(attr) if m else None

    def belongs(self, entity_id: str, pname: str, pid: str | None = None) -> bool:
        """Gehört die Entität zur Person? Zuordnung zuerst, sonst Vorname im Namen."""
        owners = self.a.cfg.owners
        if entity_id in owners:
            return pid is not None and owners[entity_id] == pid or (pid is None and self.a.name(owners[entity_id]) == pname)
        first = re.sub(r"[^a-zäöü]", "", pname.lower().split()[0]) if pname else ""
        if len(first) < 3:
            return False
        return first in (entity_id + " " + self.a.name(entity_id)).lower()

    def short(self, entity_id: str, pname: str | None = None) -> str:
        """Gerätename ohne Vornamen: «Jonas Zahnbürste» -> «Zahnbürste»."""
        n = self.a.label(entity_id)
        if pname:
            first = pname.split()[0]
            n = re.sub(rf"^{re.escape(first)}s?\s+", "", n, flags=re.I)
        return n

    # Artikel und Verben für bekannte Werte
    _PHRASES = {
        "Schritte": "kommst du auf {v} Schritte",
        "Stockwerke": "steigst du {v} Stockwerke",
        "Intensitätsminuten": "sammelst du {v} Intensitätsminuten",
        "Aktive Zeit": "bist du {d} aktiv",
        "Schlafdauer": "schläfst du {d}",
    }
    _ARTICLE = {"Body Battery": "deine", "HRV": "deine", "Sauerstoffsättigung": "deine", "Stress": "dein Stresslevel"}

    def value_phrase(self, e: str, v: float, trend: float | None, pname: str) -> str:
        label = self.short(e, pname)
        unit = self.a.inp.units.get(e) or ""
        tr = ""
        if trend is not None and abs(trend) >= 3:
            tr = f" ({num(abs(trend), 0)} % {'mehr' if trend > 0 else 'weniger'} als in der Vorwoche)"
        dval = dur(v / 60) if unit == "min" else dur(v) if unit == "h" else None
        shown = num(v) + ("" if unit in ("", "steps", "level", "Schritte", "min", "h") else (unit if unit == "%" else " " + unit))
        if label in self._PHRASES:
            return self._PHRASES[label].format(v=b(num(v)), d=b(dval or shown)) + tr
        art = self._ARTICLE.get(label, "dein")
        name = "" if " " in art else f" {label}"
        verb = "liegen" if label.endswith(("minuten", "Stockwerke")) else "liegt"
        return f"{art}{name} {verb} bei {b(dval or shown)}{tr}"

    # -- Person -----------------------------------------------------------
    def person(self, pid: str) -> None:
        a = self.a
        k = slug(pid)
        pname = a.name(pid)
        first = pname.split()[0] if pname else pname
        series = a.h(pid)
        now_state = series[-1][1] if series else None
        home_today = self.v(f"{k}_home_today")
        trips_today = self.v(f"{k}_trips_today") or 0
        dep, ret = self.v(f"{k}_first_departure_today"), self.v(f"{k}_last_return_today")
        paras: list[str] = []

        # Absatz 1: heute
        if trips_today == 0 and now_state == "home":
            head = "Ein Tag zuhause"
            p1 = f"Heute bist du noch nicht aus dem Haus gegangen und warst bisher {b(dur(home_today))} zuhause."
        elif trips_today == 0:
            head = "Unterwegs"
            p1 = "Du bist gerade unterwegs."
        else:
            where = now_state if now_state not in (None, "home", "not_home") else None
            p1 = f"Heute bist du um {b(clock(dep))} aus dem Haus" if dep else "Heute warst du unterwegs"
            if now_state == "home" and ret:
                p1 += f" und um {b(clock(ret))} wieder heimgekommen"
                head = "Wieder zuhause"
            elif where:
                p1 += f" und bist gerade bei {b(where)}"
                head = f"Gerade bei {where}"
            elif now_state != "home":
                p1 += " und bist noch unterwegs"
                head = "Unterwegs"
            else:
                head = "Wieder zuhause"
            p1 += "."
            p1 += f" Insgesamt warst du heute {times(trips_today)} weg und {dur(home_today)} zuhause."
        mine = [x for x in self.anomalies if x["kennzahl"].startswith(pname)]
        if mine:
            p1 += " Gestern war übrigens anders als sonst: Du " + join([anomaly_phrase(x, True).replace("warst du", "warst").replace("bist du", "bist") for x in mine]) + "."
        paras.append(p1)

        # Absatz 2: Rhythmus und Woche
        p2 = []
        dep_t, ret_t, commute = self.v(f"{k}_departure_typ"), self.v(f"{k}_return_typ"), self.v(f"{k}_commute")
        if dep_t and ret_t:
            s = f"An Werktagen brichst du meistens gegen {b(dep_t)} auf und bist um {b(ret_t)} wieder da"
            s += f"; bis zum ersten Ziel brauchst du in der Regel {num(commute, 0)} Minuten." if commute else "."
            p2.append(s)
        a7, aa = self.v(f"{k}_home_avg7"), self.v(f"{k}_home_avg")
        if a7 is not None and aa is not None:
            d = a7 - aa
            cmp = "ungefähr so viel wie sonst" if abs(d) < 0.25 else f"{dur(abs(d))} {'mehr' if d > 0 else 'weniger'} als im längeren Schnitt"
            p2.append(f"In den letzten sieben Tagen warst du im Mittel {b(dur(a7))} am Tag zuhause, {cmp}.")
        wk, we = self.at(f"{k}_home_avg", "werktags"), self.at(f"{k}_home_avg", "wochenende")
        days_home = self.v(f"{k}_days_home")
        if wk is not None and we is not None:
            s = f"Unter der Woche sind es {dur(wk)}, am Wochenende {dur(we)}"
            if days_home:
                s += f", und an {'einem Tag' if days_home == 1 else f'{days_home} Tagen'} hast du die Wohnung gar nicht verlassen"
            p2.append(s + ".")
        if p2:
            paras.append(" ".join(p2))

        # Absatz 3: Orte
        places = self.at(f"{k}_top_place", "stunden_pro_ort") or {}
        p3 = []
        if places:
            top = list(places.items())[:3]
            z0, h0 = top[0]
            s = f"Ausser Haus verbringst du die meiste Zeit bei {b(z0)}, insgesamt {dur(h0)}"
            if len(top) > 1:
                s += ", danach folgen " + join([f"{z} mit {dur(h)}" for z, h in top[1:]])
            p3.append(s + ".")
        longest = self.by_key.get(f"{k}_longest_trip")
        if longest and longest.value:
            try:
                t0 = datetime.fromisoformat(longest.attrs["von"])
                if longest.value >= 24:
                    p3.append(f"Am längsten unterwegs warst du ab {dlong(t0.date())}: {dur(longest.value)} am Stück.")
                else:
                    p3.append(f"Am längsten unterwegs warst du am {dlong(t0.date())}, mit {dur(longest.value)}.")
            except (KeyError, ValueError):
                pass
        best = max(((val, d) for d, row in a.daily.items() if a.data_start <= d < a.today
                    and (val := row.get(f"{pname} zuhause h")) is not None), default=None)
        if best and best[0] > 0:
            p3.append(f"Den ruhigsten Tag hattest du am {dlong(best[1])}: {dur(best[0])} zuhause.")
        if p3:
            paras.append(" ".join(p3))

        # Absatz: Schlaf laut Uhr
        bed_t, wake_t = self.v(f"{k}_sleep_bed"), self.v(f"{k}_sleep_wake")
        s7, sall = self.v(f"{k}_sleep_avg7"), self.v(f"{k}_sleep_avg")
        if bed_t or wake_t:
            ps = []
            if bed_t and wake_t:
                ps.append(f"Laut deiner Uhr schläfst du meistens von {b(bed_t)} bis {b(wake_t)}")
            elif bed_t:
                ps.append(f"Laut deiner Uhr schläfst du meistens um {b(bed_t)} ein")
            else:
                ps.append(f"Laut deiner Uhr wachst du meistens um {b(wake_t)} auf")
            if s7:
                ps[-1] += f", in den letzten Nächten im Schnitt {b(dur(s7))}"
                if sall and abs(s7 - sall) >= 0.25:
                    ps[-1] += f", {dur(abs(s7 - sall))} {'mehr' if s7 > sall else 'weniger'} als sonst"
            ps[-1] += "."
            vf = self.at(f"{k}_sleep_bed", "vor_freien_tagen")
            vw = self.at(f"{k}_sleep_bed", "vor_werktagen")
            ww, we = self.at(f"{k}_sleep_wake", "werktags"), self.at(f"{k}_sleep_wake", "wochenende")
            def mins(t):
                h, m_ = t.split(":")
                v = int(h) * 60 + int(m_)
                return v + 1440 if v < 12 * 60 else v
            if vf and vw and mins(vf) - mins(vw) >= 20:
                ps.append(f"Vor freien Tagen wird es mit {vf} später" + (f", dafür schläfst du am Wochenende bis {we}." if we and ww and mins(we) - mins(ww) >= 20 else "."))
            elif we and ww and (int(we[:2]) * 60 + int(we[3:])) - (int(ww[:2]) * 60 + int(ww[3:])) >= 20:
                ps.append(f"Am Wochenende gönnst du dir mehr Schlaf und stehst erst um {we} auf.")
            last = self.v(f"{k}_sleep_last")
            ld = self.at(f"{k}_sleep_last", "dauer_h")
            if last and ld:
                verdict = ""
                if sall:
                    verdict = " – eine eher kurze Nacht" if ld < sall - 0.75 else (" – mehr als sonst" if ld > sall + 0.75 else "")
                ps.append(f"Letzte Nacht waren es {dur(ld)} ({last}){verdict}.")
            paras.append(" ".join(ps))

        # Absatz 4: eigene Geräte und Werte als Sätze
        p4 = []
        for e in a.cfg.usage:
            if not self.belongs(e, pname, pid):
                continue
            ek = slug(e)
            avgu, start, sess = self.v(f"{ek}_avg"), self.v(f"{ek}_typical_start"), self.v(f"{ek}_sessions")
            if not avgu:
                continue
            name = self.short(e, pname)
            s = f"Deine {name}" if name.lower().endswith(("e", "ung", "bürste")) else f"Dein {name}"
            if sess and round(sess) == 0:
                s += f" kommt nur an einzelnen Tagen zum Einsatz, im Schnitt {dur(avgu)} pro Tag"
            elif sess and avgu < 0.5:
                s += f" kommt etwa {times(sess)} täglich zum Einsatz, zusammen rund {dur(avgu)}"
            else:
                s += f" läuft im Schnitt {dur(avgu)} pro Tag"
            s += f", meistens ab {start}." if start else "."
            p4.append(s)
        vals = []
        for e in a.cfg.daily_values + a.cfg.measurements:
            if not self.belongs(e, pname, pid):
                continue
            ek = slug(e)
            a7v = self.v(f"{ek}_avg7")
            if a7v is None:
                continue
            vals.append(self.value_phrase(e, a7v, self.v(f"{ek}_trend"), pname))
        if vals:
            p4.append(sentence("im Wochenschnitt " + vals[0]) + (", " + join(vals[1:]) if len(vals) > 1 else "") + ".")
        if p4:
            paras.append(" ".join(p4))

        a.add(f"{k}_story", "Persönlicher Rückblick", f"Person {pname}", head[:255], None, "text", "mdi:account-voice",
              attrs={"text": "\n\n".join(paras), "vorname": first})

    # -- Haushalt ---------------------------------------------------------
    def household(self) -> None:
        a = self.a
        paras: list[str] = []

        # Absatz 1: Tagesrhythmus
        p = []
        sw, se, bt = self.v("first_activity_weekday"), self.v("first_activity_weekend"), self.v("bedtime_typ")
        if sw:
            s = f"Bei euch beginnt der Tag unter der Woche meist um {b(sw)}"
            s += f", am Wochenende lasst ihr es mit {b(se)} etwas ruhiger angehen." if se and se > sw else (f", am Wochenende um {se}." if se and se != sw else ".")
            p.append(s)
        if bt:
            vf = self.at("bedtime_typ", "vor_freien_tagen")
            s = f"Abends geht das Licht typischerweise um {b(bt)} aus"
            s += f", vor freien Tagen wird es mit {vf} deutlich später" if vf and vf != bt else ""
            spread = self.v("bedtime_spread")
            if spread is not None:
                s += ". " + ("Dabei seid ihr bemerkenswert regelmässig." if spread < 30 else "Die Zeiten sind ziemlich regelmässig." if spread < 60 else "Wann genau, ist allerdings recht unterschiedlich.")
            else:
                s += "."
            p.append(s)
        rest, win = self.v("night_rest"), self.v("awake_window")
        if rest:
            p.append(f"Zwischen Licht aus und dem ersten Schritt am Morgen liegen im Schnitt {b(dur(rest))}" + (f", wach seid ihr also {dur(win)} am Tag." if win else "."))
        if p:
            paras.append(" ".join(p))

        # Absatz 2: gestern und Auffälliges
        row = a.daily.get(a.yesterday, {})
        y = []
        by = self.v("bedtime_yesterday")
        if row.get("Bewegungen") is not None:
            y.append(f"{row['Bewegungen']} Bewegungen")
        if row.get("Türöffnungen") is not None:
            y.append(f"{row['Türöffnungen']} Türöffnungen")
        s = ""
        if y:
            s = "Gestern zählte das Haus " + join(y)
            if row.get("Wohnung leer h"):
                s += f", leer war die Wohnung {dur(row['Wohnung leer h'])}"
            s += f", und um {by} ging das Licht aus." if by else "."
        if self.anomalies:
            s += (" " if s else "") + "Dabei fiel einiges aus dem Rahmen: Gestern " + join([anomaly_phrase(x, False) for x in self.anomalies[:3]]) + "."
        elif s:
            s += " Ein ganz gewöhnlicher Tag also."
        if s:
            paras.append(s)

        # Absatz 3: Nächte, Lebendigkeit, Zusammensein
        p = []
        quiet, owl, early, n = self.v("quiet_nights"), self.v("owl_days"), self.v("early_days"), len(a.past)
        if quiet is not None and n:
            s = f"{'Keine' if quiet == 0 else ('Nur ' + str(quiet) if quiet < n / 3 else str(quiet))} von {n} Nächten {'war' if quiet == 1 else 'waren'} ganz ruhig"
            extras = []
            if owl:
                extras.append(f"an {owl} Abenden war nach Mitternacht noch etwas los")
            if early:
                extras.append(f"an {early} Tagen ging es schon vor sechs Uhr los")
            s += (", " + join(extras)) if extras else ""
            p.append(s + ".")
        bh, bw = self.v("busiest_hour"), self.v("busiest_weekday")
        if bh and bw:
            p.append(f"Am lebhaftesten ist es um {b(bh)}, und der {b(bw)} ist euer aktivster Tag.")
        tog, emp = self.v("household_together_avg"), self.v("household_empty_avg")
        if tog is not None:
            p.append(f"Alle zusammen zuhause seid ihr im Schnitt {b(dur(tog))} am Tag" + (f", ganz leer steht die Wohnung {dur(emp)}." if emp is not None else "."))
        elif emp is not None:
            p.append(f"Im Schnitt steht die Wohnung {dur(emp)} am Tag leer.")
        if p:
            paras.append(" ".join(p))

        # Absatz 4: Geräte, Sicherheit, Rekorde
        p = []
        dev = []
        for e in a.cfg.usage:
            ek = slug(e)
            avgu = self.v(f"{ek}_avg")
            if avgu and avgu >= 0.1 and not any(self.belongs(e, a.name(x), x) for x in a.cfg.persons):
                start = self.v(f"{ek}_typical_start")
                dev.append((avgu, a.name(e), start))
        if dev:
            dev.sort(reverse=True)
            (h0, n0, s0), rest_dev = dev[0], dev[1:4]
            s = f"Am meisten läuft bei euch {b(n0)}, {dur(h0)} am Tag" + (f" und meistens ab {s0}" if s0 else "")
            if rest_dev:
                s += ", gefolgt von " + join([f"{n} mit {dur(h)}" for h, n, _ in rest_dev])
            p.append(s + ".")
        hints = []
        if self.v("unlocked_empty"):
            hints.append(f"{times(self.v('unlocked_empty'))} war die Tür unverriegelt, obwohl niemand da war")
        if self.v("light_forgotten"):
            hints.append(f"{times(self.v('light_forgotten'))} brannte Licht in der leeren Wohnung")
        if hints:
            p.append(sentence(join(hints)) + ".")
        elif self.v("unlocked_empty") == 0 and self.v("light_forgotten") == 0:
            p.append("Beim Gehen ist zuverlässig alles zu und aus.")
        rec = []
        first = getattr(a, "_first", {})
        if first:
            d, t = min(((d, t) for d, t in first.items() if a.data_start <= d < a.today), key=lambda x: x[1].hour * 60 + x[1].minute, default=(None, None))
            if d:
                rec.append(f"am frühesten ging es am {dlong(d)} schon um {clock(t)} los")
        busiest = max(((r.get("Bewegungen"), d) for d, r in a.daily.items() if a.data_start <= d < a.today and r.get("Bewegungen") is not None), default=None)
        if busiest:
            rec.append(f"am meisten los war am {dlong(busiest[1])} mit {busiest[0]} Bewegungen")
        if rec:
            p.append(sentence(join(rec)) + ".")
        if p:
            paras.append(" ".join(p))

        head = "Ein gewöhnlicher Tag" if not self.anomalies else "Gestern war etwas anders"
        a.add("household_story", "Rückblick", "Haushalt", head, None, "text", "mdi:home-heart",
              attrs={"text": "\n\n".join(paras)})


def write_stories(a: Analyzer, anomalies: list[dict[str, Any]]) -> None:
    w = StoryWriter(a, anomalies)
    for p in a.cfg.persons:
        w.person(p)
    w.household()
