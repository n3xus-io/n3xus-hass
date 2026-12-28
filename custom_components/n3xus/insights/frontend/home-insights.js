/*
 * Home Insights – persönliches Dashboard
 *
 * «custom:home-insights-card»  mit chart:
 *   story    persönlicher Rückblick mit Begrüssung (Farbverlauf nach Tageszeit)
 *   stats    grosse Kennzahlen mit Mini-Verlauf
 *   daily    Tagesverlauf (Balken, Linie mit Fläche), Durchschnittslinie, heute hervorgehoben
 *   hours    24-Stunden-Profil mit markierter Spitze
 *   heatmap  Wochentag × Uhrzeit
 *   window   Wachfenster pro Tag (erste Aktivität bis Bettzeit)
 *   sleep    Schlaf pro Nacht laut Uhr (person: Vorname)
 *   bars     Rangliste, z. B. Orte oder Lampen
 *   records  Rekorde und Auffälliges als Text
 *   table    Tagebuch
 * «custom:home-insights»  Dashboard-Vorlage, die alles automatisch zusammenstellt.
 *
 * Keine externen Bibliotheken; Farben folgen dem aktiven Theme.
 */

const VERSION = "1.4.0";

/* ---------------- Hilfen ---------------- */

const esc = (v) =>
  String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

const fmt = (v, nd = 1) => {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return "–";
  v = Number(v);
  if (Math.abs(v) >= 1000) return Math.round(v).toLocaleString("de-CH");
  const r = Math.round(v * 10 ** nd) / 10 ** nd;
  return String(r);
};

const hhmm = (h) => {
  if (h === null || h === undefined || Number.isNaN(h)) return "–";
  const m = Math.round(h * 60) % 1440;
  return `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
};

/* 7.33 -> «7 h 20» */
const hdur = (h) => {
  if (h === null || h === undefined || Number.isNaN(Number(h))) return "–";
  const m = Math.round(Number(h) * 60);
  if (m < 60) return `${m} min`;
  const hh = Math.floor(m / 60), mm = m % 60;
  return mm ? `${hh} h ${String(mm).padStart(2, "0")}` : `${hh} h`;
};

const toHours = (s, nextDay = false) => {
  if (!s || typeof s !== "string" || !s.includes(":")) return null;
  const [h, m] = s.split(":").map(Number);
  let v = h + m / 60;
  if (nextDay && h < 12) v += 24;
  return v;
};

const median = (a) => {
  const s = a.filter((x) => x !== null && x !== undefined && !Number.isNaN(x)).sort((p, q) => p - q);
  if (!s.length) return null;
  const m = Math.floor(s.length / 2);
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
};

const WD = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
const WDL = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"];
const C = [
  "var(--hi-c0, var(--primary-color, #4f7cff))",
  "var(--hi-c1, #ff8a4c)",
  "var(--hi-c2, #9b6bff)",
  "var(--hi-c3, #22b07d)",
  "var(--hi-c4, #ef4f8b)",
];
const dayShort = (iso) => {
  const d = new Date(iso + "T12:00:00");
  return `${WD[(d.getDay() + 6) % 7]} ${d.getDate()}.`;
};
const dayLong = (iso) => {
  const d = new Date(iso + "T12:00:00");
  return `${WDL[(d.getDay() + 6) % 7]}, ${d.getDate()}.${d.getMonth() + 1}.`;
};
const isWeekend = (iso) => [0, 6].includes(new Date(iso + "T12:00:00").getDay());
const todayIso = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};

let UID = 0;

/* Stimmung nach Tageszeit für den Begrüssungsbereich */
const mood = (h = new Date().getHours()) => {
  if (h >= 5 && h < 11) return { g: "Guten Morgen", a: "#d9663f", b: "#b8437d", c: "#f2b36b" };
  if (h >= 11 && h < 14) return { g: "Hallo", a: "#2f6fd6", b: "#1f9fb5", c: "#7fd3e8" };
  if (h >= 14 && h < 18) return { g: "Schönen Nachmittag", a: "#2a7bc9", b: "#5a56c9", c: "#9fc3ff" };
  if (h >= 18 && h < 23) return { g: "Guten Abend", a: "#3b3f9e", b: "#7b3fa8", c: "#c79bff" };
  return { g: "Gute Nacht", a: "#1c2443", b: "#3a2f6b", c: "#7f8fd1" };
};

/* Mini-Markdown: **fett** und Absätze; alles andere als Text */
const prose = (t) =>
  esc(t)
    .split(/\n{2,}/)
    .map((p) => `<p>${p.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/\n/g, "<br>")}</p>`)
    .join("");

const STYLE = `
  :host { display:block; }
  ha-card { padding: 18px 20px 18px; overflow: hidden; position: relative; }
  .hd { display:flex; align-items:baseline; justify-content:space-between; gap:12px; margin-bottom: 10px; }
  h2 { margin: 0; font-size: 1.02rem; font-weight: 600; letter-spacing: .01em; }
  .sub { color: var(--secondary-text-color); font-size: .8rem; margin-top: 2px; }
  .badge { font-size: .75rem; color: var(--secondary-text-color); white-space: nowrap; }
  svg { display:block; width:100%; height:auto; overflow: visible; }
  svg text { fill: var(--secondary-text-color); font-size: 11px; font-family: inherit; }
  svg .lbl { fill: var(--primary-text-color); font-weight: 600; font-size: 11px; }
  .gl { stroke: var(--divider-color, rgba(127,127,127,.18)); }
  .avg { stroke: var(--primary-text-color); stroke-opacity: .45; stroke-dasharray: 4 4; }
  .legend { display:flex; gap:14px; flex-wrap:wrap; font-size:.78rem; color: var(--secondary-text-color); margin-top:10px; }
  .sw { display:inline-block; width:10px; height:10px; border-radius:3px; margin-right:6px; vertical-align:-1px; }
  .empty { color: var(--secondary-text-color); padding: 8px 0; font-size: .9rem; }
  .tip { position:absolute; pointer-events:none; z-index:5; padding:6px 10px; border-radius:8px; font-size:.78rem;
         background: var(--card-background-color, #fff); color: var(--primary-text-color);
         box-shadow: 0 6px 24px rgba(0,0,0,.18); border: 1px solid var(--divider-color, rgba(127,127,127,.2));
         white-space: nowrap; opacity:0; transition: opacity .12s; }
  .tip.on { opacity: 1; }
  [data-tip] { cursor: default; }
  [data-tip]:hover { filter: brightness(1.12); }
  @media (prefers-reduced-motion: no-preference) {
    .anim .grow { transform-box: fill-box; transform-origin: bottom; animation: hi-grow .7s cubic-bezier(.2,.8,.2,1) both; }
    .anim .growx { transform-box: fill-box; transform-origin: left; animation: hi-growx .7s cubic-bezier(.2,.8,.2,1) both; }
    .anim .fade { animation: hi-fade .6s ease-out both; }
    .anim .draw { stroke-dasharray: 2000; stroke-dashoffset: 2000; animation: hi-draw 1.2s ease-out forwards; }
  }
  @keyframes hi-grow { from { transform: scaleY(0); } }
  @keyframes hi-growx { from { transform: scaleX(0); } }
  @keyframes hi-fade { from { opacity: 0; transform: translateY(4px); } }
  @keyframes hi-draw { to { stroke-dashoffset: 0; } }

  /* Begrüssung */
  ha-card.hero { padding: 0; color: #fff; border: none; }
  .hero-bg { position:absolute; inset:0; }
  .hero-in { position:relative; padding: 26px 28px 24px; }
  .hero-top { display:flex; align-items:center; gap:14px; margin-bottom: 14px; }
  .avatar { width:46px; height:46px; border-radius:50%; display:grid; place-items:center; font-size:1.25rem; font-weight:600;
            background: rgba(255,255,255,.2); box-shadow: inset 0 0 0 1px rgba(255,255,255,.35); flex: none; }
  .greet { font-size: 1.85rem; font-weight: 300; letter-spacing: -.015em; line-height: 1.15; }
  .pill { display:inline-block; margin-top: 4px; background: rgba(255,255,255,.18); border-radius: 999px; padding: 3px 11px;
          font-size: .78rem; letter-spacing: .02em; box-shadow: inset 0 0 0 1px rgba(255,255,255,.25); }
  .story p { font-size: 1.02rem; line-height: 1.68; margin: 0 0 .85em; max-width: 72ch; color: rgba(255,255,255,.93); }
  .story p:last-child { margin-bottom: 0; }
  .story strong { font-weight: 600; color:#fff; background: rgba(255,255,255,.16); padding: 0 .3em; border-radius: 5px; white-space: nowrap; }
  .meta { margin-top: 16px; font-size: .74rem; color: rgba(255,255,255,.7); letter-spacing: .02em; }
  .hero-grid { display:grid; grid-template-columns: minmax(0,1fr); gap: 24px; }
  .hero-grid.wide { grid-template-columns: minmax(0,1fr) 250px; align-items: start; }
  .glass { display:flex; flex-direction:column; gap:10px; }
  .gl-tile { border-radius: 14px; padding: 12px 14px; background: rgba(255,255,255,.13); box-shadow: inset 0 0 0 1px rgba(255,255,255,.2);
             backdrop-filter: blur(6px); }
  .gl-tile .k { font-size: .66rem; text-transform: uppercase; letter-spacing: .08em; color: rgba(255,255,255,.75); }
  .gl-tile .v { font-size: 1.55rem; font-weight: 300; letter-spacing: -.02em; margin-top: 2px; white-space: nowrap; overflow:hidden; text-overflow: ellipsis; }
  .gl-tile .v small { font-size: .8rem; opacity: .8; margin-left: 2px; }
  .hero-grid:not(.wide) .glass { flex-direction: row; flex-wrap: wrap; }
  .hero-grid:not(.wide) .gl-tile { flex: 1 1 140px; }

  /* Kennzahlen */
  .stats { display:grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; }
  .stat { border-radius: 12px; padding: 12px 14px 10px; background: var(--secondary-background-color, rgba(127,127,127,.06));
          position: relative; overflow:hidden; min-width:0; }
  .stat .k { font-size: .68rem; text-transform: uppercase; letter-spacing: .07em; color: var(--secondary-text-color);
             white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .stat .v { font-size: 1.75rem; font-weight: 300; letter-spacing: -.02em; margin: 4px 0 2px; font-variant-numeric: tabular-nums;
             white-space: nowrap; overflow:hidden; text-overflow: ellipsis; }
  .stat .v small { font-size: .85rem; font-weight: 400; color: var(--secondary-text-color); margin-left: 2px; }
  .stat .s { font-size: .74rem; color: var(--secondary-text-color); white-space: nowrap; overflow:hidden; text-overflow: ellipsis; }
  .stat .s b { font-weight: 600; color: var(--primary-text-color); }
  .stat svg.spark { margin-top: 6px; height: 28px; }

  /* Rangliste */
  .rank { display:flex; flex-direction:column; gap: 9px; }
  .row .top { display:flex; justify-content:space-between; gap:10px; font-size:.86rem; margin-bottom: 4px; }
  .row .top span:first-child { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
  .row .top span:last-child { color: var(--secondary-text-color); font-variant-numeric: tabular-nums; white-space:nowrap; }
  .track { height: 8px; border-radius: 99px; background: var(--secondary-background-color, rgba(127,127,127,.1)); overflow:hidden; }
  .fill { height:100%; border-radius: 99px; }

  /* Text-Karte */
  .records p { margin: 0; line-height: 1.65; font-size: .95rem; }
  .records .warn { color: var(--warning-color, #e08a00); }

  /* Tabelle */
  .tw { overflow:auto; border-radius: 10px; }
  table { border-collapse: collapse; width: 100%; font-size: .82rem; font-variant-numeric: tabular-nums; }
  th, td { padding: 7px 9px; text-align: right; white-space: nowrap; }
  th:first-child, td:first-child { text-align: left; }
  th { color: var(--secondary-text-color); font-weight: 600; font-size: .72rem; text-transform: uppercase; letter-spacing: .05em;
       position: sticky; top: 0; background: var(--card-background-color); border-bottom: 1px solid var(--divider-color, rgba(127,127,127,.2)); }
  tbody tr:nth-child(even) td { background: var(--secondary-background-color, rgba(127,127,127,.05)); }
  tr.today td { font-weight: 600; }
  tr.we td:first-child { color: ${C[1]}; }
`;

/* ---------------- Karte ---------------- */

class HomeInsightsCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._uid = `hi${++UID}`;
    this._ro = new ResizeObserver(() => this._render(true));
    this._animated = false;
  }

  setConfig(config) {
    if (!config || !config.chart) throw new Error("«chart» fehlt (story, stats, daily, hours, heatmap, window, bars, records, table)");
    this._config = config;
    this._last = null;
    this._render(true);
  }

  connectedCallback() {
    this._ro.observe(this);
    this._render(true);
    if (this._config?.chart === "story") this._tick = setInterval(() => this._render(true), 10 * 60 * 1000);
  }

  disconnectedCallback() {
    this._ro.disconnect();
    clearInterval(this._tick);
  }

  set hass(hass) {
    this._hass = hass;
    this._render(false);
  }

  getCardSize() {
    return { story: 6, stats: 2, heatmap: 4, table: 8, records: 3, bars: 3, sleep: 5 }[this._config?.chart] ?? 4;
  }

  getGridOptions() {
    return { columns: "full", rows: "auto" };
  }

  static getStubConfig() {
    return { chart: "daily", columns: ["Bewegungen"], title: "Bewegungen pro Tag" };
  }

  /* -- Daten -- */
  _find(key) {
    return Object.values(this._hass?.states || {}).find((s) => s.attributes?.insights_key === key) || null;
  }

  _entity() {
    const c = this._config;
    if (!this._hass) return null;
    if (c.entity) return this._hass.states[c.entity] || null;
    return this._find(c.key || "summary");
  }

  _summary() {
    return this._find("summary");
  }

  _rows(days) {
    const s = this._summary();
    return (s?.attributes?.tage || []).slice(-(days || 30));
  }

  /* -- Zeichnen -- */
  _render(force) {
    if (!this.shadowRoot || !this._config || !this._hass) return;
    const st = this._entity();
    const sm = this._summary();
    const sig = `${st?.last_updated}|${sm?.last_updated}|${this._config.chart === "stats" ? (this._config.items || []).map((i) => this._hass.states[i.entity]?.last_updated).join() : ""}`;
    const measured = this.getBoundingClientRect ? this.getBoundingClientRect().width : 0;
    if (!measured && this._drawnOnce) return;
    const w = Math.max(260, Math.floor((measured || this.clientWidth || 420) - 40));
    if (!force && sig === this._last && w === this._lastW) return;
    this._last = sig;
    this._lastW = w;
    this._drawnOnce = true;

    const c = this._config;
    let body;
    try {
      body = this[`_${c.chart}`](st, w);
    } catch (e) {
      body = `<div class="empty">Diagramm konnte nicht gezeichnet werden: ${esc(e.message)}</div>`;
    }
    const anim = !this._animated && measured > 0;
    if (anim) this._animated = true;
    if (c.chart === "story") {
      this.shadowRoot.innerHTML = `<style>${STYLE}</style>${body}`;
      return;
    }
    const head = c.title || c.subtitle ? `<div class="hd"><div>${c.title ? `<h2>${esc(c.title)}</h2>` : ""}${c.subtitle ? `<div class="sub">${esc(c.subtitle)}</div>` : ""}</div>${this._badge || ""}</div>` : "";
    this.shadowRoot.innerHTML = `<style>${STYLE}</style><ha-card class="${anim ? "anim" : ""}">${head}${body}<div class="tip"></div></ha-card>`;
    this._badge = "";
    this._wireTips();
  }

  _wireTips() {
    const card = this.shadowRoot.querySelector("ha-card");
    const tip = this.shadowRoot.querySelector(".tip");
    if (!card || !tip) return;
    const move = (e) => {
      const t = e.target.closest?.("[data-tip]");
      if (!t) return tip.classList.remove("on");
      tip.textContent = t.getAttribute("data-tip");
      const r = card.getBoundingClientRect();
      let x = e.clientX - r.left + 12, y = e.clientY - r.top - 34;
      tip.classList.add("on");
      const tw = tip.offsetWidth;
      if (x + tw > r.width - 6) x = e.clientX - r.left - tw - 12;
      tip.style.left = `${Math.max(4, x)}px`;
      tip.style.top = `${Math.max(4, y)}px`;
    };
    card.addEventListener("pointermove", move);
    card.addEventListener("pointerleave", () => tip.classList.remove("on"));
  }

  _grad(id, color, vertical = true, from = 0.95, to = 0.35) {
    return `<linearGradient id="${id}" x1="0" y1="0" x2="${vertical ? 0 : 1}" y2="${vertical ? 1 : 0}"><stop offset="0" stop-color="${color}" stop-opacity="${from}"/><stop offset="1" stop-color="${color}" stop-opacity="${to}"/></linearGradient>`;
  }

  /* Begrüssung mit persönlichem Text */
  _story(st) {
    const c = this._config;
    if (!st) return `<ha-card><div class="empty" style="padding:16px">Noch kein Rückblick vorhanden.</div></ha-card>`;
    const m = mood();
    const name = c.name || st.attributes.vorname || "";
    const greet = name ? `${m.g}, ${esc(name)}` : esc(m.g);
    const initial = name ? esc(name[0].toUpperCase()) : "⌂";
    const sm = this._summary();
    const since = sm?.attributes?.zeitraum_von ? new Date(sm.attributes.zeitraum_von + "T12:00:00").toLocaleDateString("de-CH", { day: "numeric", month: "long" }) : null;
    const upd = new Date(st.last_updated).toLocaleTimeString("de-CH", { hour: "2-digit", minute: "2-digit" });
    const bg = `radial-gradient(120% 140% at 100% 0%, ${m.c}55 0%, transparent 55%), radial-gradient(90% 120% at 0% 100%, ${m.b}cc 0%, transparent 60%), linear-gradient(135deg, ${m.a} 0%, ${m.b} 100%)`;
    return `<ha-card class="hero"><div class="hero-bg" style="background:${bg}"></div>
      <div class="hero-in">
        <div class="hero-top"><div class="avatar">${initial}</div>
          <div><div class="greet">${greet}</div><span class="pill">${esc(st.state)}</span></div></div>
        <div class="hero-grid ${this._lastW > 720 && (c.highlights || []).length ? "wide" : ""}">
          <div><div class="story">${prose(st.attributes.text || "")}</div>
          <div class="meta">Aktualisiert um ${esc(upd)}${since ? ` · ausgewertet seit ${esc(since)}` : ""}</div></div>
          ${(c.highlights || []).length ? `<div class="glass">${c.highlights.map((h) => this._glass(h)).join("")}</div>` : ""}
        </div>
      </div></ha-card>`;
  }

  _value(s) {
    const a = s.attributes || {};
    const unit = ["steps", "level", "Schritte"].includes(a.unit_of_measurement) ? "" : a.unit_of_measurement || "";
    if (s.entity_id.startsWith("binary_sensor.")) return [s.state === "on" ? "Ja" : "Nein", ""];
    if (["unknown", "unavailable", ""].includes(s.state)) return ["–", ""];
    if (a.device_class === "timestamp") return [new Date(s.state).toLocaleTimeString("de-CH", { hour: "2-digit", minute: "2-digit" }), ""];
    if (unit === "h") return [hdur(Number(s.state)), ""];
    if (unit === "min" && Number(s.state) >= 90) return [hdur(Number(s.state) / 60), ""];
    if (!Number.isNaN(Number(s.state))) return [fmt(Number(s.state)), unit];
    return [s.state, ""];
  }

  _glass(h) {
    const s = this._hass.states[h.entity];
    if (!s) return "";
    const [v, u] = this._value(s);
    return `<div class="gl-tile"><div class="k">${esc(h.name || s.attributes.friendly_name || "")}</div><div class="v">${esc(v)}${u ? `<small>${esc(u)}</small>` : ""}</div></div>`;
  }

  /* Grosse Kennzahlen */
  _stats() {
    const items = this._config.items || [];
    const rows = this._rows(14);
    const out = items.map((it, i) => {
      const s = this._hass.states[it.entity];
      if (!s) return "";
      const a = s.attributes || {};
      const unit = a.unit_of_measurement || "";
      const [val, small] = this._value(s);
      let sub = it.sub || "";
      if (it.compare && this._hass.states[it.compare]) {
        const cmp = Number(this._hass.states[it.compare].state);
        const cur = Number(s.state);
        if (!Number.isNaN(cmp) && !Number.isNaN(cur) && cmp > 0) {
          const d = cur - cmp;
          sub = `Ø <b>${unit === "h" ? hdur(cmp) : fmt(cmp)}</b> · ${d >= 0 ? "+" : "−"}${unit === "h" ? hdur(Math.abs(d)) : fmt(Math.abs(d))}`;
        }
      }
      let spark = "";
      if (it.column && rows.length > 2) {
        const vs = rows.map((r) => (typeof r[it.column] === "string" ? toHours(r[it.column], it.column === "Bettzeit") : Number(r[it.column] ?? NaN)));
        const ok = vs.filter((v) => v !== null && !Number.isNaN(v));
        if (ok.length > 1) {
          const W = 160, H = 28, lo = Math.min(...ok), hi = Math.max(...ok), span = hi - lo || 1;
          const pts = vs.map((v, j) => (v === null || Number.isNaN(v) ? null : [(j / (vs.length - 1)) * W, H - 3 - ((v - lo) / span) * (H - 6)])).filter(Boolean);
          const id = `${this._uid}s${i}`;
          const color = C[it.color ?? 0];
          spark = `<svg class="spark" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">${`<defs>${this._grad(id, color, true, 0.35, 0)}</defs>`}
            <path d="M${pts[0][0]},${H} L${pts.map((p) => p.join(",")).join(" L")} L${pts[pts.length - 1][0]},${H} Z" fill="url(#${id})"/>
            <polyline class="draw" points="${pts.map((p) => p.join(",")).join(" ")}" fill="none" stroke="${color}" stroke-width="1.8" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>
            <circle cx="${pts[pts.length - 1][0]}" cy="${pts[pts.length - 1][1]}" r="2.6" fill="${color}"/></svg>`;
        }
      }
      const label = it.name || a.friendly_name?.replace(/^(Haushalt|Person \S+|Licht|Nutzung \S+)\s+/, "") || s.entity_id;
      return `<div class="stat fade" style="animation-delay:${i * 60}ms"><div class="k" title="${esc(label)}">${esc(label)}</div><div class="v">${esc(val)}${small ? `<small>${esc(small)}</small>` : ""}</div><div class="s">${sub}</div>${spark}</div>`;
    });
    return `<div class="stats">${out.join("")}</div>`;
  }

  /* Tagesverlauf */
  _daily(st, W) {
    const rows = this._rows(this._config.days || 30);
    const cols = (this._config.columns || []).filter((c) => rows.some((r) => r[c] !== undefined));
    if (!rows.length || !cols.length) return `<div class="empty">Noch keine Tageswerte.</div>`;
    const unit = this._config.unit || "";
    const isH = unit === "h";
    const show = (v) => (isH ? hdur(v) : `${fmt(v)}${unit ? " " + unit : ""}`);
    const H = 190, m = { t: 14, r: 34, b: 24, l: 34 };
    const vals = rows.flatMap((r) => cols.map((c) => Number(r[c]) || 0));
    const raw = Math.max(1e-9, ...vals);
    const mag = 10 ** Math.floor(Math.log10(raw));
    const max = [1, 2, 2.5, 5, 10].map((f) => f * mag).find((v) => v >= raw) || raw;
    const iw = W - m.l - m.r, ih = H - m.t - m.b;
    const step = iw / rows.length;
    const y = (v) => m.t + ih - (v / max) * ih;
    const today = todayIso();
    let defs = "", g = "";
    [0, 0.5, 1].forEach((f) => {
      const v = max * f;
      g += `<line class="gl" x1="${m.l}" x2="${W - m.r}" y1="${y(v)}" y2="${y(v)}"/><text x="${m.l - 6}" y="${y(v) + 4}" text-anchor="end">${isH ? fmt(v, 0) + " h" : fmt(v, max < 4 ? 1 : 0)}</text>`;
    });
    let marks = "";
    const line = this._config.style === "line";
    cols.forEach((c, ci) => {
      const color = C[(this._config.color ?? ci) % 5];
      const id = `${this._uid}g${ci}`;
      defs += this._grad(id, color, true, line ? 0.32 : 1, line ? 0 : 0.55);
      if (line) {
        const pts = rows.map((r, i) => (r[c] === undefined ? null : [m.l + step * (i + 0.5), y(Number(r[c]) || 0), r])).filter(Boolean);
        if (pts.length) {
          marks += `<path class="fade" d="M${pts[0][0]},${m.t + ih} L${pts.map((p) => `${p[0]},${p[1]}`).join(" L")} L${pts[pts.length - 1][0]},${m.t + ih} Z" fill="url(#${id})"/>`;
          marks += `<polyline class="draw" points="${pts.map((p) => `${p[0]},${p[1]}`).join(" ")}" fill="none" stroke="${color}" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>`;
          pts.forEach((p) => (marks += `<circle cx="${p[0]}" cy="${p[1]}" r="${p[2].datum === today ? 4.5 : 3}" fill="var(--card-background-color,#fff)" stroke="${color}" stroke-width="2" data-tip="${esc(dayLong(p[2].datum))} · ${esc(c.replace(/ h$| Δ$/, ""))}: ${esc(show(Number(p[2][c]) || 0))}"/>`));
        }
      } else {
        const gw = step * 0.72, bw = Math.max(2, gw / cols.length - (cols.length > 1 ? 2 : 0));
        rows.forEach((r, i) => {
          if (r[c] === undefined) return;
          const v = Number(r[c]) || 0;
          const x = m.l + step * i + (step - gw) / 2 + (bw + (cols.length > 1 ? 2 : 0)) * ci;
          const isT = r.datum === today;
          marks += `<rect class="grow" style="animation-delay:${i * 18}ms" x="${x}" y="${y(v)}" width="${bw}" height="${Math.max(0, m.t + ih - y(v))}" rx="${Math.min(5, bw / 2)}" fill="url(#${id})" ${isT ? `fill-opacity=".45" stroke="${color}" stroke-dasharray="3 2"` : ""} data-tip="${esc(dayLong(r.datum))}${isT ? " (bis jetzt)" : ""} · ${esc(c.replace(/ h$| Δ$/, ""))}: ${esc(show(v))}"/>`;
        });
      }
    });
    // Durchschnitt ohne heute
    if (cols.length === 1) {
      const past = rows.filter((r) => r.datum !== today && r[cols[0]] !== undefined).map((r) => Number(r[cols[0]]) || 0);
      if (past.length > 2) {
        const av = past.reduce((p, q) => p + q, 0) / past.length;
        marks += `<line class="avg" x1="${m.l}" x2="${W - m.r}" y1="${y(av)}" y2="${y(av)}"/><text class="lbl" x="${W - m.r + 4}" y="${y(av) + 4}">Ø</text>`;
        this._badge = `<div class="badge">Ø ${esc(show(av))}</div>`;
      }
    }
    const every = Math.ceil(rows.length / Math.max(1, Math.floor(iw / 46)));
    const xl = rows.map((r, i) => ((i % every === 0 && (rows.at(-1).datum !== today || (rows.length - 1 - i) * step > 42)) || r.datum === today ? `<text x="${m.l + step * (i + 0.5)}" y="${H - 6}" text-anchor="middle" ${r.datum === today ? 'class="lbl"' : ""}>${r.datum === today ? "heute" : esc(dayShort(r.datum))}</text>` : "")).join("");
    const legend = cols.length > 1 ? `<div class="legend">${cols.map((c, i) => `<span><i class="sw" style="background:${C[i % 5]}"></i>${esc(c.replace(/ zuhause h$/, "").replace(/ h$| Δ$/, ""))}</span>`).join("")}</div>` : "";
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(this._config.title || "Tagesverlauf")}"><defs>${defs}</defs>${g}${marks}${xl}</svg>${legend}`;
  }

  /* 24-Stunden-Profil */
  _hours(st, W) {
    const attr = this._config.attribute || "bewegungen_pro_stunde";
    const v = st?.attributes?.[attr];
    if (!Array.isArray(v) || v.length !== 24 || !v.some((x) => x > 0)) return `<div class="empty">Noch kein Stundenprofil.</div>`;
    const unit = this._config.unit || "";
    const H = 160, m = { t: 22, r: 4, b: 22, l: 4 };
    const iw = W - m.l - m.r, ih = H - m.t - m.b, step = iw / 24;
    const max = Math.max(...v);
    const peak = v.indexOf(max);
    const id = `${this._uid}h`, idp = `${this._uid}hp`;
    let s = `<defs>${this._grad(id, C[0], true, 0.9, 0.35)}${this._grad(idp, C[1], true, 1, 0.55)}</defs>`;
    for (let i = 0; i < 24; i += 6) s += `<rect x="${m.l + i * step}" y="${m.t}" width="${step * 6}" height="${ih}" fill="${i === 0 || i === 18 ? "rgba(90,90,160,.06)" : "transparent"}"/>`;
    v.forEach((x, i) => {
      const h = Math.max(x > 0 ? 2 : 0, (x / max) * ih);
      s += `<rect class="grow" style="animation-delay:${i * 15}ms" x="${m.l + i * step + 1.5}" y="${m.t + ih - h}" width="${step - 3}" height="${h}" rx="${Math.min(4, step / 3)}" fill="url(#${i === peak ? idp : id})" data-tip="${String(i).padStart(2, "0")}–${String((i + 1) % 24).padStart(2, "0")} Uhr: ${esc(unit === "h" ? hdur(x) : fmt(x) + (unit ? " " + unit : ""))}"/>`;
      if (i % (W < 420 ? 6 : 3) === 0) s += `<text x="${m.l + i * step + step / 2}" y="${H - 6}" text-anchor="middle">${String(i).padStart(2, "0")}</text>`;
    });
    s += `<text class="lbl" x="${Math.min(W - 60, Math.max(30, m.l + peak * step + step / 2))}" y="${m.t - 8}" text-anchor="middle">Spitze ${String(peak).padStart(2, "0")} Uhr</text>`;
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Stundenprofil">${s}</svg>`;
  }

  /* Heatmap Wochentag × Uhrzeit */
  _heatmap(st, W) {
    const grid = st?.attributes?.[this._config.attribute || "heatmap"];
    if (!Array.isArray(grid) || grid.length !== 7) return `<div class="empty">Noch keine Heatmap.</div>`;
    const m = { t: 4, l: 26, b: 40 };
    const cell = (W - m.l - 2) / 24;
    const ch = Math.min(cell, 30);
    const H = m.t + ch * 7 + m.b;
    const flat = grid.flat();
    const max = Math.max(1e-9, ...flat);
    let best = [0, 0];
    grid.forEach((r, w) => r.forEach((v, h) => { if (v > grid[best[0]][best[1]]) best = [w, h]; }));
    let s = "";
    grid.forEach((row, w) => {
      s += `<text x="0" y="${m.t + w * ch + ch / 2 + 4}" ${w >= 5 ? `style="fill:${C[1]}"` : ""}>${WD[w]}</text>`;
      row.forEach((v, h) => {
        const op = v <= 0 ? 0.06 : 0.14 + 0.86 * Math.pow(v / max, 0.6);
        const isB = w === best[0] && h === best[1] && v > 0;
        s += `<rect class="fade" style="animation-delay:${(w * 24 + h) * 3}ms" x="${m.l + h * cell + 1.2}" y="${m.t + w * ch + 1.2}" width="${Math.max(1, cell - 2.4)}" height="${Math.max(1, ch - 2.4)}" rx="${Math.min(5, ch / 4)}" fill="${C[0]}" fill-opacity="${op.toFixed(2)}" ${isB ? `stroke="${C[1]}" stroke-width="2"` : ""} data-tip="${WDL[w]}, ${String(h).padStart(2, "0")} Uhr: Ø ${fmt(v)} Bewegungen"/>`;
      });
    });
    for (let h = 0; h < 24; h += W < 420 ? 6 : 3) s += `<text x="${m.l + h * cell + cell / 2}" y="${m.t + ch * 7 + 14}" text-anchor="middle">${String(h).padStart(2, "0")}</text>`;
    const gid = `${this._uid}hm`;
    const lx = W - 150, ly = H - 12;
    s += `<defs><linearGradient id="${gid}"><stop offset="0" stop-color="${C[0]}" stop-opacity=".08"/><stop offset="1" stop-color="${C[0]}" stop-opacity="1"/></linearGradient></defs>
      <text x="${lx - 6}" y="${ly + 4}" text-anchor="end">ruhig</text><rect x="${lx}" y="${ly - 5}" width="100" height="10" rx="5" fill="url(#${gid})"/><text x="${lx + 106}" y="${ly + 4}">lebhaft</text>
      <text x="0" y="${ly + 4}"><tspan class="lbl">${WDL[best[0]]}, ${String(best[1]).padStart(2, "0")} Uhr</tspan> ist am lebhaftesten</text>`;
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Aktivität nach Wochentag und Stunde">${s}</svg>`;
  }

  /* Wachfenster */
  _window(st, W) {
    const rows = this._rows(this._config.days || 14);
    if (!rows.some((r) => r["Erste Aktivität"] || r["Bettzeit"])) return `<div class="empty">Braucht Bewegungsmelder oder ein Licht für die Bettzeit.</div>`;
    const rh = 22, m = { t: 6, r: 10, b: 24, l: 58 };
    const H = m.t + m.b + rh * rows.length;
    const x0 = 4, x1 = 28;
    const x = (h) => m.l + ((h - x0) / (x1 - x0)) * (W - m.l - m.r);
    const id = `${this._uid}w`, idw = `${this._uid}ww`;
    let s = `<defs><linearGradient id="${id}" x1="0" x2="1"><stop offset="0" stop-color="#ffb74d"/><stop offset=".45" stop-color="${C[0]}"/><stop offset="1" stop-color="#5b3fbf"/></linearGradient>
      <linearGradient id="${idw}" x1="0" x2="1"><stop offset="0" stop-color="#ffcc80"/><stop offset=".45" stop-color="${C[1]}"/><stop offset="1" stop-color="#b0459a"/></linearGradient></defs>`;
    [6, 9, 12, 15, 18, 21, 24].forEach((h) => (s += `<line class="gl" x1="${x(h)}" x2="${x(h)}" y1="${m.t}" y2="${H - m.b}"/>${W > 420 || h % 6 === 0 ? `<text x="${x(h)}" y="${H - 7}" text-anchor="middle">${String(h % 24).padStart(2, "0")}</text>` : ""}`));
    const starts = [], beds = [];
    rows.forEach((r, i) => {
      const yy = m.t + i * rh;
      const we = isWeekend(r.datum);
      s += `<text x="0" y="${yy + rh / 2 + 4}" ${we ? `style="fill:${C[1]}"` : ""}>${esc(dayShort(r.datum))}</text>`;
      const a = toHours(r["Erste Aktivität"]);
      const b = toHours(r["Bettzeit"], true);
      if (a !== null) starts.push(a);
      if (b !== null) beds.push(b);
      if (a !== null && b !== null && b > a) {
        s += `<rect class="growx" style="animation-delay:${i * 30}ms" x="${x(a)}" y="${yy + 4}" width="${x(b) - x(a)}" height="${rh - 8}" rx="${(rh - 8) / 2}" fill="url(#${we ? idw : id})" data-tip="${esc(dayLong(r.datum))}: wach ${esc(r["Erste Aktivität"])} – ${esc(r["Bettzeit"])} (${esc(hdur(b - a))})"/>`;
      } else if (a !== null || b !== null) {
        const p = a ?? b;
        s += `<circle cx="${x(p)}" cy="${yy + rh / 2}" r="5" fill="${C[a !== null ? 0 : 2]}" data-tip="${esc(dayLong(r.datum))}: ${a !== null ? "Start " + esc(r["Erste Aktivität"]) : "Licht aus " + esc(r["Bettzeit"])}"/>`;
      }
    });
    const ms = median(starts), mb = median(beds);
    if (ms !== null) s += `<line class="avg" x1="${x(ms)}" x2="${x(ms)}" y1="${m.t}" y2="${H - m.b}"/>`;
    if (mb !== null) s += `<line class="avg" x1="${x(mb)}" x2="${x(mb)}" y1="${m.t}" y2="${H - m.b}"/>`;
    this._badge = ms !== null && mb !== null ? `<div class="badge">typisch ${hhmm(ms)} – ${hhmm(mb)}</div>` : "";
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Wachfenster pro Tag">${s}</svg>
      <div class="legend"><span><i class="sw" style="background:linear-gradient(90deg,#ffb74d,${C[0]},#5b3fbf)"></i>Werktag</span><span><i class="sw" style="background:linear-gradient(90deg,#ffcc80,${C[1]},#b0459a)"></i>Wochenende</span><span>gestrichelt: typische Zeiten</span></div>`;
  }

  /* Schlaf pro Nacht (aus einer zugeordneten Uhr) */
  _sleep(st, W) {
    const p = this._config.person || "";
    const cb = `${p} Schlaf von`, cw = `${p} Schlaf bis`, cd = `${p} Schlaf h`;
    const rows = this._rows(this._config.days || 14);
    if (!rows.some((r) => r[cb] || r[cw])) return `<div class="empty">Noch keine Schlafdaten.</div>`;
    const rh = 22, m = { t: 6, r: 10, b: 24, l: 74 };
    const H = m.t + m.b + rh * rows.length;
    const x0 = -4, x1 = 12; // 20:00 am Vorabend bis 12:00
    const x = (h) => m.l + ((h - x0) / (x1 - x0)) * (W - m.l - m.r);
    const rel = (s) => { const v = toHours(s); return v === null ? null : v >= 12 ? v - 24 : v; };
    const id = `${this._uid}sl`;
    let s = `<defs><linearGradient id="${id}" x1="0" x2="1"><stop offset="0" stop-color="#3b3f9e"/><stop offset=".6" stop-color="#7b3fa8"/><stop offset="1" stop-color="#ffb26b"/></linearGradient></defs>`;
    [-4, -2, 0, 2, 4, 6, 8, 10, 12].forEach((h) => (s += `<line class="gl" x1="${x(h)}" x2="${x(h)}" y1="${m.t}" y2="${H - m.b}"/>${W > 460 || h % 4 === 0 ? `<text x="${x(h)}" y="${H - 7}" text-anchor="middle">${String((h + 24) % 24).padStart(2, "0")}</text>` : ""}`));
    s += `<rect x="${x(0) - 0.5}" y="${m.t}" width="1" height="${H - m.t - m.b}" fill="var(--secondary-text-color)" opacity=".35"/>`;
    const beds = [], wakes = [], durs = [];
    rows.forEach((r, i) => {
      const yy = m.t + i * rh;
      const b = rel(r[cb]), w = r[cw] ? toHours(r[cw]) : null;
      const d = typeof r[cd] === "number" ? r[cd] : b !== null && w !== null ? w - b : null;
      if (b !== null) beds.push(b);
      if (w !== null) wakes.push(w);
      if (d !== null) durs.push(d);
      const we = isWeekend(r.datum);
      s += `<text x="0" y="${yy + rh / 2 + 4}" ${we ? `style="fill:${C[1]}"` : ""}>auf ${esc(dayShort(r.datum))}</text>`;
      if (b !== null && w !== null && w > b) {
        s += `<rect class="growx" style="animation-delay:${i * 30}ms" x="${x(b)}" y="${yy + 4}" width="${x(w) - x(b)}" height="${rh - 8}" rx="${(rh - 8) / 2}" fill="url(#${id})" data-tip="Nacht auf ${esc(dayLong(r.datum))}: ${esc(r[cb])} – ${esc(r[cw])} · ${esc(hdur(d))}"/>`;
        if (W > 520 && d !== null) s += `<text class="lbl" x="${x(w) + 6}" y="${yy + rh / 2 + 4}" style="font-weight:500">${esc(hdur(d))}</text>`;
      }
    });
    const mb = median(beds), mw = median(wakes), md = median(durs);
    if (mb !== null) s += `<line class="avg" x1="${x(mb)}" x2="${x(mb)}" y1="${m.t}" y2="${H - m.b}"/>`;
    if (mw !== null) s += `<line class="avg" x1="${x(mw)}" x2="${x(mw)}" y1="${m.t}" y2="${H - m.b}"/>`;
    this._badge = md !== null ? `<div class="badge">typisch ${hhmm((mb + 24) % 24)} – ${hhmm(mw)} · ${hdur(md)}</div>` : "";
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Schlaf pro Nacht">${s}</svg>`;
  }

  /* Rangliste */
  _bars(st) {
    const attr = this._config.attribute || "stunden_pro_ort";
    const obj = st?.attributes?.[attr];
    const items = obj && typeof obj === "object" ? Object.entries(obj).filter(([, v]) => typeof v === "number" && v > 0).sort((p, q) => q[1] - p[1]).slice(0, this._config.limit || 6) : [];
    if (!items.length) return `<div class="empty">Noch keine Daten.</div>`;
    const max = items[0][1], total = items.reduce((p, [, v]) => p + v, 0);
    const unit = this._config.unit ?? "h";
    const color = C[(this._config.color ?? 0) % 5];
    return `<div class="rank">${items
      .map(([k, v], i) => `<div class="row fade" style="animation-delay:${i * 70}ms" data-tip="${esc(k)}: ${esc(unit === "h" ? hdur(v) : fmt(v))} · ${fmt((100 * v) / total, 0)} %">
        <div class="top"><span>${esc(k)}</span><span>${esc(unit === "h" ? hdur(v) : fmt(v) + (unit ? " " + unit : ""))}</span></div>
        <div class="track"><div class="fill growx" style="width:${((100 * v) / max).toFixed(1)}%;background:linear-gradient(90deg, ${color}, color-mix(in srgb, ${color} 55%, transparent))"></div></div></div>`)
      .join("")}</div>`;
  }

  /* Rekorde und Auffälliges als Text */
  _records() {
    const s = this._summary();
    const rec = s?.attributes?.rekorde || [];
    const an = s?.attributes?.auffaelligkeiten_gestern || [];
    if (!rec.length && !an.length) return `<div class="empty">Noch keine Rekorde.</div>`;
    const lower = (t) => t.charAt(0).toLowerCase() + t.slice(1);
    let p = "";
    if (an.length) p += `<p class="warn">Gestern fiel auf: ${esc(an.map(lower).join("; "))}.</p>`;
    if (rec.length) p += `<p>${esc(rec.slice(0, 6).map((t) => t.replace(/\.+$/, ".")).join(" "))}</p>`;
    return `<div class="records">${p}</div>`;
  }

  /* Tagebuch */
  _table() {
    const rows = this._rows(this._config.days || 90).slice().reverse();
    if (!rows.length) return `<div class="empty">Noch keine Tage.</div>`;
    const cols = this._config.columns || [...new Set(rows.flatMap((r) => Object.keys(r)))].filter((k) => k !== "datum");
    const today = todayIso();
    const cell = (c, v) => (v === undefined || v === null ? "" : / h$/.test(c) && typeof v === "number" ? hdur(v) : typeof v === "number" ? fmt(v) : esc(v));
    return `<div class="tw" style="max-height:${this._config.height || 520}px"><table><thead><tr><th>Tag</th>${cols.map((c) => `<th>${esc(c.replace(/ h$/, ""))}</th>`).join("")}</tr></thead><tbody>${rows
      .map((r) => `<tr class="${r.datum === today ? "today" : ""} ${isWeekend(r.datum) ? "we" : ""}"><td>${r.datum === today ? "Heute" : esc(dayLong(r.datum))}</td>${cols.map((c) => `<td>${cell(c, r[c])}</td>`).join("")}</tr>`)
      .join("")}</tbody></table></div>`;
  }
}

if (!customElements.get("home-insights-card")) customElements.define("home-insights-card", HomeInsightsCard);
window.customCards = window.customCards || [];
if (!window.customCards.find((c) => c.type === "home-insights-card")) {
  window.customCards.push({
    type: "home-insights-card",
    name: "Home Insights",
    description: "Persönlicher Rückblick, Kennzahlen, Tagesverlauf, Stundenprofil, Heatmap, Wachfenster, Orte und Tagebuch.",
    preview: false,
  });
}

/* ---------------- Dashboard-Vorlage ---------------- */

class HomeInsightsStrategy extends HTMLElement {
  static async generate(config, hass) {
    const all = Object.values(hass.states).filter((s) => s.attributes && s.attributes.insights_key);
    const byKey = {}, groups = {};
    for (const s of all) {
      byKey[s.attributes.insights_key] = s.entity_id;
      (groups[s.attributes.insights_group] = groups[s.attributes.insights_group] || []).push(s);
    }
    const E = (k) => byKey[k];
    if (!E("summary")) {
      return { title: "Insights", views: [{ title: "Insights", cards: [{ type: "markdown", content: "## Home Insights\nNoch keine Daten. Nach der ersten Berechnung erscheint hier dein persönliches Dashboard." }] }] };
    }
    const card = (c) => ({ type: "custom:home-insights-card", ...c });
    const clean = (a) => a.filter(Boolean);
    const sec = (cards, span = 3, heading) => {
      const cs = clean(cards);
      if (!cs.length) return null;
      return { type: "grid", column_span: span, cards: heading ? [{ type: "heading", heading, heading_style: "subtitle" }, ...cs] : cs };
    };
    const inGroup = (g, suffix) => (groups[g] || []).find((s) => s.attributes.insights_key.endsWith(suffix))?.entity_id;
    const cols = new Set((hass.states[E("summary")]?.attributes?.tage || []).flatMap((r) => Object.keys(r)));
    const has = (c) => cols.has(c);
    const stat = (entity, extra = {}) => (entity ? { entity, ...extra } : null);
    const statsCard = (items) => {
      const it = clean(items);
      return it.length ? card({ chart: "stats", items: it }) : null;
    };

    const persons = Object.keys(groups).filter((g) => g.startsWith("Person ")).map((g) => g.slice(7)).sort();
    const usage = Object.keys(groups).filter((g) => g.startsWith("Nutzung ")).sort();
    const first = (p) => p.split(" ")[0].toLowerCase().replace(/[^a-zäöü]/g, "");
    const owned = (txt, p) => first(p).length >= 3 && txt.toLowerCase().includes(first(p));
    const view = (title, path, icon, sections) => ({ title, path, icon, type: "sections", max_columns: 3, dense_section_placement: true, sections: clean(sections) });

    /* Übersicht */
    const homeCols = persons.map((p) => `${p} zuhause h`).filter(has);
    const overview = view("Zuhause", "zuhause", "mdi:home-heart", [
      sec([E("household_story") && card({ chart: "story", entity: E("household_story"), highlights: clean([
        stat(E("household_together_avg"), { name: "Alle zusammen, Ø" }),
        stat(E("household_empty_avg"), { name: "Wohnung leer, Ø" }),
        stat(E("quiet_nights"), { name: "Ruhige Nächte" }),
      ]) })]),
      sec([
        statsCard([
          stat(E("first_activity_weekday"), { name: "Start werktags", column: "Erste Aktivität" }),
          stat(E("bedtime_typ"), { name: "Bettzeit", column: "Bettzeit", color: 2 }),
          stat(E("night_rest"), { name: "Nachtruhe" }),
          stat(E("door_today"), { name: "Tür heute", column: "Türöffnungen", compare: E("door_avg"), color: 2 }),
          stat(E("household_empty_today"), { name: "Heute leer", column: "Wohnung leer h", compare: E("household_empty_avg"), color: 1 }),
          stat(E("activity_today"), { name: "Bewegungen heute", column: "Bewegungen", compare: E("activity_avg") }),
        ]),
      ]),
      sec([(has("Erste Aktivität") || has("Bettzeit")) && card({ chart: "window", title: "Wachfenster", subtitle: "Von der ersten Bewegung bis Licht aus" })], 2),
      sec([
        E("busiest_hour") && card({ chart: "hours", entity: E("busiest_hour"), title: "Euer Tag", subtitle: "Bewegungen nach Uhrzeit" }),
        card({ chart: "records", title: "Bemerkenswert" }),
      ], 1),
      sec([E("busiest_hour") && card({ chart: "heatmap", entity: E("busiest_hour"), title: "Wann bei euch etwas los ist", subtitle: "Durchschnitt pro Wochentag und Stunde" })]),
      sec([homeCols.length && card({ chart: "daily", columns: homeCols, unit: "h", title: "Zeit zuhause", subtitle: "Stunden pro Tag" })], 2),
      sec([has("Wohnung leer h") && card({ chart: "daily", columns: ["Wohnung leer h"], unit: "h", title: "Wohnung leer", color: 1 })], 1),
    ]);

    /* Personen */
    const personViews = persons.map((p) => {
      const g = `Person ${p}`;
      const k = (s) => inGroup(g, s);
      const assigned = (u) => (groups[u] || []).some((s) => s.attributes.person === p);
      const ownUsage = usage.filter((u) => assigned(u) || (!(groups[u] || []).some((s) => s.attributes.person) && owned(u, p)));
      // Werte der Person: zugeordnet (Gruppe der Person) oder mit Vornamen im Namen
      const ownVals = [
        ...(groups[g] || []).filter((s) => s.attributes.insights_key.endsWith("_avg7") && s.attributes.spalte && !s.attributes.insights_key.endsWith("_sleep_avg7") && !s.attributes.insights_key.endsWith("_home_avg7")),
        ...["Tageswerte", "Messwerte"].flatMap((vg) => (groups[vg] || []).filter((s) => s.attributes.insights_key.endsWith("_avg7") && owned(s.attributes.spalte || "", p))),
      ];
      const hasSleep = has(`${p} Schlaf von`) || has(`${p} Schlaf bis`);
      const placesOk = k("_top_place") && Object.keys(hass.states[k("_top_place")]?.attributes?.stunden_pro_ort || {}).length;
      return view(p.split(" ")[0], `person-${first(p) || "x"}`, "mdi:account-heart", [
        sec([k("_story") && card({ chart: "story", entity: k("_story"), highlights: clean([
          stat(k("_home_avg7"), { name: "Zuhause, Ø 7 Tage" }),
          k("_sleep_avg7") ? stat(k("_sleep_avg7"), { name: "Schlaf, Ø 7 Nächte" }) : stat(k("_trips_avg"), { name: "Wege pro Tag" }),
          k("_sleep_last") ? stat(k("_sleep_last"), { name: "Letzte Nacht" }) : stat(k("_places"), { name: "Verschiedene Orte" }),
        ]) })]),
        sec([
          statsCard([
            stat(k("_home_today"), { name: "Heute zuhause", column: `${p} zuhause h`, compare: k("_home_avg") }),
            stat(k("_departure_typ"), { name: "Aufbruch werktags" }),
            stat(k("_return_typ"), { name: "Heimkehr werktags", color: 2 }),
            stat(k("_home_share"), { name: "Zuhause-Anteil" }),
            stat(k("_top_place"), { name: "Häufigster Ort", color: 1 }),
          ]),
        ]),
        sec([has(`${p} zuhause h`) && card({ chart: "daily", columns: [`${p} zuhause h`], unit: "h", title: "Zeit zuhause", subtitle: "Stunden pro Tag" })], placesOk ? 2 : 3),
        sec([placesOk && card({ chart: "bars", entity: k("_top_place"), attribute: "stunden_pro_ort", title: "Deine Orte", subtitle: "Zeit ausser Haus", color: 1 })], 1),
        sec([hasSleep && card({ chart: "sleep", person: p, title: "Dein Schlaf", subtitle: "Laut Uhr, pro Nacht" })], 2),
        sec([hasSleep && statsCard([
          stat(k("_sleep_bed"), { name: "Einschlafen", column: `${p} Schlaf von`, color: 2 }),
          stat(k("_sleep_wake"), { name: "Aufwachen", column: `${p} Schlaf bis`, color: 1 }),
          stat(k("_sleep_avg"), { name: "Schlaf Ø", column: `${p} Schlaf h` }),
          stat(k("_sleep_spread"), { name: "Schwankung" }),
        ])], 1),
        sec([ownVals.length && statsCard(ownVals.map((s, i) => stat(s.entity_id, { name: s.attributes.spalte.replace(new RegExp("^" + p.split(" ")[0] + "s?\\s+", "i"), ""), column: s.attributes.spalte, color: i % 5 })))], 3),
        ...ownUsage.map((u) => sec([has(`${u.slice(8)} h`) && card({ chart: "daily", columns: [`${u.slice(8)} h`], unit: "h", title: u.slice(8), subtitle: "Nutzung pro Tag", color: 2 })], 1)),
        ...ownVals.map((s) => sec([has(s.attributes.spalte) && card({ chart: "daily", columns: [s.attributes.spalte], unit: ["min", "steps", "level"].includes(s.attributes.unit_of_measurement) ? "" : s.attributes.unit_of_measurement || "", title: s.attributes.spalte.replace(new RegExp("^" + p.split(" ")[0] + "s?\\s+", "i"), ""), style: "line", color: 3 })], 1)),
      ]);
    });

    /* Geräte */
    const devices = usage.map((u) => {
      const name = u.slice(8);
      const k = (s) => inGroup(u, s);
      return sec([
        statsCard([stat(k("_today"), { name: "Heute", column: `${name} h`, compare: k("_avg") }), stat(k("_typical_start"), { name: "Meist ab" }), stat(k("_longest"), { name: "Längste Sitzung", color: 1 })]),
        has(`${name} h`) && card({ chart: "daily", columns: [`${name} h`], unit: "h", days: 21 }),
        k("_avg") && card({ chart: "hours", entity: k("_avg"), attribute: "pro_stunde_summe_h", unit: "h" }),
      ], 1, name);
    });

    /* Werte */
    const values = ["Tageswerte", "Messwerte", "Zähler"].flatMap((vg) =>
      (groups[vg] || [])
        .filter((s) => /_(avg7|today)$/.test(s.attributes.insights_key) && s.attributes.spalte)
        .sort((a, b) => (a.attributes.spalte > b.attributes.spalte ? 1 : -1))
        .map((s) => {
          const base = s.attributes.insights_key.replace(/_(avg7|today)$/, "");
          const title = s.attributes.spalte.replace(/ Δ$/, "");
          return sec([
            statsCard([stat(s.entity_id, { name: vg === "Zähler" ? "Heute" : "Ø 7 Tage", column: s.attributes.spalte }), stat(E(`${base}_avg`), { name: "Ø Zeitraum" }), stat(E(`${base}_trend`) || E(`${base}_week`), { name: vg === "Zähler" ? "Diese Woche" : "Trend", color: 1 })]),
            has(s.attributes.spalte) && card({ chart: "daily", columns: [s.attributes.spalte], unit: hass.states[s.entity_id]?.attributes?.unit_of_measurement || "", style: vg === "Zähler" ? "bars" : "line", color: 3 }),
          ], 1, title);
        })
    );

    /* Haus */
    const house = [
      sec([
        statsCard([stat(E("light_today"), { name: "Licht heute", column: "Lichtstunden", compare: E("light_avg") }), stat(E("light_empty_total"), { name: "Licht ohne jemand" }), stat(E("light_forgotten"), { name: "Vergessen", color: 1 })]),
        E("light_top") && card({ chart: "bars", entity: E("light_top"), attribute: "stunden_pro_licht", title: "Meistgenutzte Lichter" }),
        E("light_avg") && card({ chart: "hours", entity: E("light_avg"), attribute: "pro_stunde_summe_h", unit: "h", title: "Licht über den Tag" }),
      ], 1, "Licht"),
      sec([
        statsCard([stat(E("door_today"), { name: "Tür heute", column: "Türöffnungen", compare: E("door_avg") }), stat(E("unlocked_avg"), { name: "Unverriegelt Ø" }), stat(E("unlocked_empty"), { name: "Offen & leer", color: 1 })]),
        E("door_avg") && card({ chart: "hours", entity: E("door_avg"), attribute: "pro_stunde", title: "Türöffnungen nach Uhrzeit" }),
      ], 1, "Tür und Schloss"),
      sec([statsCard((groups["Ereignisse"] || []).map((s) => stat(s.entity_id)))], 1, "Tasten und Szenen"),
    ];

    const views = [overview, ...personViews];
    if (clean(devices).length) views.push(view("Geräte", "geraete", "mdi:television-classic", devices));
    if (clean(values).length) views.push(view("Werte", "werte", "mdi:heart-pulse", values));
    if (clean(house).length) views.push(view("Haus", "haus", "mdi:home-lightbulb", house));
    views.push({ title: "Tagebuch", path: "tagebuch", icon: "mdi:notebook-outline", type: "panel", cards: [card({ chart: "table", title: "Jeder Tag in Zahlen", subtitle: "Neuester Tag oben", height: 2000 })] });
    return { title: config.title || "Insights", views };
  }
}

if (!customElements.get("ll-strategy-dashboard-home-insights")) customElements.define("ll-strategy-dashboard-home-insights", HomeInsightsStrategy);

console.info(`%c HOME-INSIGHTS %c ${VERSION} `, "background:linear-gradient(90deg,#4f7cff,#9b6bff);color:#fff;border-radius:3px 0 0 3px;padding:2px 6px", "background:#333;color:#fff;border-radius:0 3px 3px 0;padding:2px 6px");
