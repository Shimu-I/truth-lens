"use strict";

/* ---------- helpers ---------- */
const $ = (s) => document.querySelector(s);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const LAYERS = ["stream", "image", "inference", "resource"];
const LAYER_NAME = { stream: "Stream", image: "Image", inference: "Inference", resource: "Resources", other: "Other" };
const CATEGORY = {
  STREAM_UNAVAILABLE: "Stream unavailable", POSSIBLE_FROZEN_STREAM: "Possible frozen stream",
  FRAME_DELIVERY_DELAY: "Frame delivery delay", IMAGE_BRIGHTNESS_DEGRADED: "Image brightness degraded",
  IMAGE_BLUR_SUSPECTED: "Image blur suspected", INFERENCE_SERVICE_UNAVAILABLE: "Inference service unavailable",
  INFERENCE_LATENCY_ELEVATED: "Inference latency elevated", RESOURCE_PRESSURE: "Resource pressure",
};
const STATE = { DETECTED: "Detected", INVESTIGATING: "Investigating", RECOVERING: "Recovering", RESOLVED: "Resolved" };
const SEV = { HIGH: "High", MEDIUM: "Medium", LOW: "Low" };
const cat = (c) => CATEGORY[c] || c;
const fmtT = (t) => (t === null || t === undefined ? "n/a" : `${Number(t).toFixed(1)} s`);
const fmtWall = (t) => (t ? new Date(t * 1000).toLocaleString() : "unknown");
const num = (v, d = 3) => (v === null || v === undefined ? "n/a" : Number(v).toFixed(d));

function sevIcon(sev) {
  const c = "currentColor";
  const body = sev === "HIGH" ? `<circle cx="6" cy="6" r="5" fill="${c}"/>`
    : sev === "MEDIUM" ? `<circle cx="6" cy="6" r="5" fill="none" stroke="${c}" stroke-width="1.5"/><path d="M6 1a5 5 0 0 1 0 10z" fill="${c}"/>`
    : `<circle cx="6" cy="6" r="4.25" fill="none" stroke="${c}" stroke-width="1.5"/>`;
  return `<span class="sev"><svg viewBox="0 0 12 12" aria-hidden="true">${body}</svg>${esc(SEV[sev] || sev)}</span>`;
}
const simTag = (sim) => (sim ? ' <span class="tag">Simulated</span>' : "");

class ApiError extends Error { constructor(msg, down) { super(msg); this.down = !!down; } }
async function api(path) {
  let res;
  try { res = await fetch(path, { headers: { Accept: "application/json" } }); }
  catch (e) { throw new ApiError("Can't reach the API.", true); }
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try { const j = await res.json(); if (j.detail) detail = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail); } catch (_) {}
    throw new ApiError(detail, res.status >= 500);
  }
  return res.json();
}

/* ---------- state, banner, connection ---------- */
const state = { runs: [], runId: null, timer: null, filters: {} };
function banner(html, warn) { $("#banner").innerHTML = html ? `<div class="banner${warn ? " warn" : ""}">${html}</div>` : ""; }
function setConn(ok) { const c = $("#conn"); c.textContent = ok ? "API connected" : "API unreachable"; c.classList.toggle("bad", !ok); }
function showError(err, retry) {
  setConn(!err.down);
  banner(`<p><strong>${err.down ? "Can't reach the data." : "The request failed."}</strong> ${esc(err.message)}</p>` +
    `<p class="small">${err.down ? "Check that <code>python -m app.web</code> is still running and the database file still exists." : "Check the filters and try again."}</p>` +
    `<p><button id="retry" type="button">Retry</button></p>`);
  $("#retry").onclick = retry;
}
const emptyNoRuns = () => `<h1>No runs yet</h1><p class="empty">Nothing has been recorded in this database. Start a run with <code>python -m app.run --source &lt;video file&gt;</code>, then reload this page.</p>`;

/* ---------- lane timeline (SVG) ---------- */
function niceStep(span) { for (const s of [1, 2, 5, 10, 15, 20, 30, 60, 120, 300, 600]) if (span / s <= 9) return s; return 1200; }

function laneTimeline(items, opts = {}) {
  const W = 900, padL = 104, padR = 28, top = 8, laneH = 46, axisH = 34, barH = 15;
  const maxT = Math.max(10, ...items.flatMap((i) => [i.start_ts, i.end_ts || 0, i.resolved_ts || 0]));
  const t0 = opts.t0 ?? 0, t1 = opts.t1 ?? maxT * 1.06;
  const H = top + LAYERS.length * laneH + axisH;
  const x = (t) => padL + ((Math.min(Math.max(t, t0), t1) - t0) / (t1 - t0)) * (W - padL - padR);
  let g = "";
  const step = niceStep(t1 - t0);
  for (let t = Math.ceil(t0 / step) * step; t <= t1; t += step) {
    g += `<line class="tick" x1="${x(t)}" x2="${x(t)}" y1="${top}" y2="${H - axisH + 4}"/><text x="${x(t)}" y="${H - 10}" text-anchor="middle">${t} s</text>`;
  }
  LAYERS.forEach((layer, li) => {
    const y = top + li * laneH;
    g += `<line class="rule" x1="${padL}" x2="${W - padR}" y1="${y + laneH}" y2="${y + laneH}"/>`;
    g += `<text class="lane-label" x="0" y="${y + laneH / 2 + 5}">${LAYER_NAME[layer]}</text>`;
    const mine = items.filter((i) => i.layer === layer).sort((a, b) => a.start_ts - b.start_ts);
    const rowEnd = [-Infinity, -Infinity];
    mine.forEach((inc) => {
      const end = inc.ongoing ? t1 : (inc.end_ts ?? inc.start_ts);
      const row = inc.start_ts >= rowEnd[0] ? 0 : 1;
      rowEnd[row] = end;
      const by = y + 6 + row * (barH + 4);
      const bx = x(inc.start_ts), bw = Math.max(4, x(end) - bx);
      const dim = opts.highlight && opts.highlight !== inc.id ? " dim" : "";
      const label = `${cat(inc.category)}, ${SEV[inc.severity]} severity, ${STATE[inc.state]}, from ${fmtT(inc.start_ts)}${inc.ongoing ? "" : ` to ${fmtT(inc.end_ts)}`}`;
      let shape = `<rect x="${bx}" y="${by}" width="${bw}" height="${barH}" class="${layer}-fill"/>`;
      if (inc.ongoing) shape += `<polygon points="${bx + bw},${by - 2} ${bx + bw + 8},${by + barH / 2} ${bx + bw},${by + barH + 2}" class="${layer}-fill"/>`;
      let rec = "";
      if (!inc.ongoing && inc.end_ts != null && inc.resolved_ts != null) {
        rec = `<rect class="recovery" x="${x(inc.end_ts)}" y="${by}" width="${Math.max(2, x(inc.resolved_ts) - x(inc.end_ts))}" height="${barH}"/>`;
      }
      let dots = "";
      if (opts.dots) for (const tr of inc.transitions || []) dots += `<circle class="dot" cx="${x(tr.ts)}" cy="${by + barH / 2}" r="4"><title>${esc(STATE[tr.state])} at ${fmtT(tr.ts)}</title></circle>`;
      const href = `#/incident/${encodeURIComponent(inc.run_id)}/${encodeURIComponent(inc.id)}`;
      g += `<g class="${dim.trim()}"><a href="${href}" aria-label="${esc(label)}"><title>${esc(label)}</title>${shape}${rec}</a>${dots}</g>`;
    });
  });
  return `<div class="scroll"><svg class="lanes" viewBox="0 0 ${W} ${H}" role="img" aria-label="Incident timeline by layer">${g}</svg></div>` +
    `<p class="legend">Time in seconds on the run's own timeline. A bar with an arrow is still active. On a narrow screen, scroll the chart sideways. A dashed outline after a bar is the recovery check window.</p>`;
}

/* ---------- shared fragments ---------- */
function incidentRow(i) {
  const when = i.ongoing ? `<span class="ongoing">${esc(STATE[i.state])}</span>, since ${fmtT(i.start_ts)}` : `Resolved, ${fmtT(i.start_ts)} to ${fmtT(i.end_ts)}`;
  return `<li><a class="row" href="#/incident/${encodeURIComponent(i.run_id)}/${encodeURIComponent(i.id)}">` +
    `<span class="bar l-${esc(i.layer)}" aria-hidden="true"></span>` +
    `<span><span class="title">${esc(cat(i.category))}</span>${simTag(i.simulated)}<br><span class="sub">${esc(LAYER_NAME[i.layer] || i.layer)} layer, ${esc(i.id)}</span></span>` +
    `<span class="right">${sevIcon(i.severity)}<br>${when}</span></a></li>`;
}
const incidentList = (list, empty) => (list.length ? `<ul class="rows">${list.map(incidentRow).join("")}</ul>` : `<p class="empty">${empty}</p>`);
function runLine(r) {
  if (!r) return "";
  const bits = [r.metadata_missing ? "run details missing" : `${r.mode} playback`, r.detector === "none" ? "no detector" : `detector ${r.detector}`];
  return `Run ${esc(r.run_id)}: ${esc(r.source)}, ${esc(bits.join(", "))}${simTag(r.simulated)}`;
}

/* ---------- pages ---------- */
async function pageOverview() {
  const o = await api("/api/overview" + (state.runId ? `?run_id=${encodeURIComponent(state.runId)}` : ""));
  if (!o.run) return emptyNoRuns();
  const r = o.run;
  banner(o.stale ? `<p><strong>No update for over 30 seconds.</strong> This run is marked as running but nothing has been written since ${esc(fmtWall(r.updated_at))}.</p><p class="small">The runner may have stopped. Check the terminal where <code>python -m app.run</code> was started.</p>` : "", true);
  state.layerStatus = Object.fromEntries(LAYERS.map((l) => [l, o.layers[l].status]));
  const stateText = (l) => {
    const s = o.layers[l];
    if (s.status === "incident") return `${s.ongoing} active incident${s.ongoing > 1 ? "s" : ""}`;
    if (s.status === "not_monitored") return "Not monitored in this run";
    if (s.status === "unknown") return "Unknown, run details missing";
    return s.resolved ? `No active incident (${s.resolved} resolved)` : "No active incident";
  };
  const strip = LAYERS.map((l) => `<div class="layer ${l}${o.layers[l].status === "incident" ? " incident" : ""}"><div class="name">${LAYER_NAME[l]}</div><div class="state">${esc(stateText(l))}</div></div>`).join("") +
    `<div class="layer pred"><div class="name">Predictions</div><div class="state">Not evaluated live</div></div>`;
  const status = r.status === "running" ? `running, last update ${esc(fmtWall(r.updated_at))}` : r.status === "finished" ? `finished ${esc(fmtWall(r.updated_at))}` : "status unknown";
  return `<h1>Overview</h1><p class="lede">${runLine(r)}. ${status}.</p>` +
    `<div class="layers" role="group" aria-label="State of each layer">${strip}</div>` +
    `<h2>Pipeline view</h2><div class="scene3d tall" id="ov3d"><p class="empty">Loading the 3D view…</p></div><p class="small muted scene-cap" data-cap></p>` +
    `<p class="small muted">Infrastructure and input checks run continuously. Whether predictions are correct needs labelled data and is not measured here.</p>` +
    `<h2>${r.status === "finished" ? "Still active when the run ended" : "Active incidents"}</h2>${incidentList(o.active, r.status === "finished" ? "Nothing was still active when the run ended." : "No active incidents.")}` +
    `<h2>Recent incidents</h2>${incidentList(o.recent, "No resolved incidents in this run.")}`;
}

function durationFor(runId) {
  const r = state.runs.find((x) => x.run_id === runId);
  return r && r.duration_s ? { t1: Math.max(r.duration_s, 10) * 1.02 } : {};
}
async function pageIncidents() {
  const f = state.filters;
  if (f.run_id === undefined) f.run_id = state.runId || "";
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(f)) if (v !== "" && v !== undefined) q.set(k, v);
  const data = await api("/api/incidents?" + q);
  const list = data.incidents;
  const sel = (id, label, opts, cur) => `<label>${label}<select id="${id}">${opts.map(([v, t]) => `<option value="${esc(v)}"${String(cur ?? "") === v ? " selected" : ""}>${esc(t)}</option>`).join("")}</select></label>`;
  const filters = `<div class="filters" role="search" aria-label="Filter incidents">` +
    sel("f-run", "Run", [["", "All runs"], ...state.runs.map((r) => [r.run_id, r.run_id])], f.run_id) +
    sel("f-category", "Category", [["", "All"], ...Object.entries(CATEGORY)], f.category) +
    sel("f-severity", "Severity", [["", "All"], ["HIGH", "High"], ["MEDIUM", "Medium"], ["LOW", "Low"]], f.severity) +
    sel("f-state", "State", [["", "All"], ...Object.entries(STATE)], f.state) +
    sel("f-simulated", "Origin", [["", "All"], ["true", "Simulated"], ["false", "Real"]], f.simulated) +
    `<label>Starts after (s)<input id="f-after" type="number" step="any" value="${esc(f.start_after ?? "")}"></label>` +
    `<label>Starts before (s)<input id="f-before" type="number" step="any" value="${esc(f.start_before ?? "")}"></label>` +
    `<button class="plain" id="f-clear" type="button">Clear filters</button></div>`;
  const body = list.length
    ? laneTimeline(list, durationFor(f.run_id)) + `<h2>${list.length} incident${list.length > 1 ? "s" : ""}</h2>` + incidentList([...list].reverse(), "")
    : `<p class="empty">No incidents match these filters. <button class="plain" id="f-clear2" type="button">Clear filters</button></p>`;
  return `<h1>Incidents</h1><p class="lede">One lane per layer. Pick the layer that failed and check that the others stayed clear.</p>${filters}${body}`;
}
function bindIncidents() {
  const map = { "f-run": "run_id", "f-category": "category", "f-severity": "severity", "f-state": "state", "f-simulated": "simulated", "f-after": "start_after", "f-before": "start_before" };
  for (const [id, key] of Object.entries(map)) {
    const el = $("#" + id); if (!el) continue;
    el.onchange = () => { state.filters[key] = el.value; render(); };
  }
  const clear = () => { state.filters = { run_id: "" }; render(); };
  for (const id of ["#f-clear", "#f-clear2"]) { const b = $(id); if (b) b.onclick = clear; }
}

async function pageIncident(runId, id) {
  const d = await api(`/api/incidents/${encodeURIComponent(runId)}/${encodeURIComponent(id)}`);
  setRun(d.run_id);
  const rep = d.report;
  const simBanner = d.simulated ? `<div class="warnbox"><strong>Simulated.</strong> This incident comes from a fault that was injected on purpose. It is not a naturally occurring failure.</div>` : "";
  const tl = laneTimeline([{ ...d, transitions: d.transitions }], { highlight: d.id, dots: true, t0: Math.max(0, d.start_ts - 5), t1: Math.max(d.resolved_ts || 0, d.end_ts || 0, ...d.transitions.map((t) => t.ts)) + 5 });
  const steps = d.transitions.map((t, i) => `<li>${esc(STATE[t.state])} at ${fmtT(t.ts)}${i === 0 && Math.abs(d.start_ts - t.ts) > 0.05 ? ` <span class="muted">(the condition began at ${fmtT(d.start_ts)} and was confirmed after the persistence window)</span>` : ""}</li>`).join("");
  const li = (a) => (a && a.length ? `<ul>${a.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : "<p>None recorded.</p>");
  let recovery;
  if (d.state === "RESOLVED") recovery = `<p><span class="verified">Recovery verified at ${fmtT(d.resolved_ts)}.</span> The condition cleared at ${fmtT(d.end_ts)} and stayed clear for the whole check window with no new trigger.</p>`;
  else if (d.state === "RECOVERING") recovery = `<p>The condition has cleared. The check window is still running, so recovery is not verified yet.</p>`;
  else recovery = `<p><span class="ongoing">Not recovered.</span> The condition is still active or has not stayed clear for the check window.</p>`;
  const prose = rep
    ? `<div class="prose"><h3>What we observed</h3>${li(rep.facts)}<h3>Leading hypothesis</h3><p>${esc(rep.leading_hypothesis)}</p>` +
      `<h3>Other explanations</h3>${li(rep.alternatives)}<h3>What we don't know yet</h3>${li(rep.missing_evidence)}` +
      `<h3>Next test</h3><p>${esc(rep.next_test)}</p><h3>Recovery</h3>${recovery}</div>`
    : `<p class="empty">No diagnostic report was stored for this incident.</p>`;
  let cmp = "";
  if (d.baseline_comparison) {
    const c = d.baseline_comparison, max = Math.max(c.baseline, c.measured) || 1;
    const lab = c.metric === "brightness" ? "Brightness (mean grey level, 0 to 255)" : "Sharpness (brightness-normalised)";
    cmp = `<h2>Baseline against measured</h2><p class="lede">${lab}. Only the baseline and the value that triggered the incident were recorded, not a full series.</p>` +
      `<div class="compare"><span>Baseline</span><div class="meter"><span style="width:${(c.baseline / max) * 100}%"></span></div><span>${num(c.baseline, 2)}</span>` +
      `<span>Measured</span><div class="meter"><span style="width:${(c.measured / max) * 100}%"></span></div><span>${num(c.measured, 2)}</span></div>` +
      `<p class="small muted">Measured is ${num(c.ratio * 100, 0)}% of baseline.</p>`;
  }
  const detail = (o) => Object.entries(o.detail || {}).map(([k, v]) => `${esc(k)}: ${esc(typeof v === "object" ? JSON.stringify(v) : v)}`).join(", ") || "none";
  const sym = d.symptoms.length ? `<div class="scroll"><table><thead><tr><th>Observation</th><th class="num">Time</th><th>Measurements</th></tr></thead><tbody>${d.symptoms.map((s) => `<tr><td>${esc(s.kind)}</td><td class="num">${fmtT(s.ts)}</td><td>${detail(s)}</td></tr>`).join("")}</tbody></table></div>` : `<p class="empty">No observations recorded.</p>`;
  const rec = d.recovery_evidence.length ? `<h3>Recovery evidence</h3><div class="scroll"><table><thead><tr><th>Observation</th><th class="num">Time</th><th>Measurements</th></tr></thead><tbody>${d.recovery_evidence.map((s) => `<tr><td>${esc(s.kind)}</td><td class="num">${fmtT(s.ts)}</td><td>${detail(s)}</td></tr>`).join("")}</tbody></table></div>` : "";
  const logs = d.log_excerpts.length ? d.log_excerpts.map((l) => `<div class="logline" title="${esc(JSON.stringify(l))}">${esc(l.level)} ${esc(l.message)}${l.context && l.context.at_ts !== undefined ? ` (at ${fmtT(l.context.at_ts)})` : ""}</div>`).join("") : `<p class="empty">No log lines were stored for this incident.</p>`;
  const samples = d.image_samples.length
    ? `<p class="small muted">Shrunk copies saved when the incident opened.${d.simulated ? " This run is simulated, so these images include the injected fault." : ""} They may show people; delete the run to remove them.</p><div class="samples">${d.image_samples.map((m) => `<figure><img src="${esc(m.url)}" alt="${esc(m.label)}" loading="lazy"><figcaption>${esc(m.label)}${m.ts !== null && m.ts !== undefined ? ` (${fmtT(m.ts)})` : ""}</figcaption></figure>`).join("")}</div>`
    : `<p class="empty">No image samples were saved for this incident (older run, or saving was turned off with <code>--no-samples</code>).</p>`;
  return `<p class="small"><a href="#/incidents">All incidents</a></p>` +
    `<h1>${esc(cat(d.category))}${simTag(d.simulated)}</h1>` +
    `<p class="lede">${esc(d.id)} in run ${esc(d.run_id)}. ${sevIcon(d.severity)}, ${d.ongoing ? `<span class="ongoing">${esc(STATE[d.state])}</span>` : "Resolved"}, ${esc(LAYER_NAME[d.layer] || d.layer)} layer.</p>` +
    simBanner + `<p><a class="btn" href="/api/incidents/${encodeURIComponent(runId)}/${encodeURIComponent(id)}/report.md" download>Export report</a></p>` +
    tl + `<ol class="steps">${steps}</ol>` + `<h2>Diagnosis</h2>` + prose + cmp +
    `<h2>Observations</h2>${sym}${rec}` +
    `<h2>Log excerpts</h2><p class="small muted">Log times are wall-clock; incident times are on the run's timeline.</p>${logs}` +
    `<h2>Image samples</h2>` + samples;
}

function fBar(label, f1, ci) {
  const lo = ci ? ci[0] : f1, hi = ci ? ci[1] : f1;
  return `<span>${esc(label)}</span><svg viewBox="0 0 200 16" preserveAspectRatio="none" role="img" aria-label="F1 ${num(f1)} (95% interval ${num(lo)} to ${num(hi)})">` +
    `<rect x="0" y="3" width="${f1 * 200}" height="10" fill="var(--ink)"/>` +
    `<line x1="${lo * 200}" x2="${hi * 200}" y1="8" y2="8" stroke="var(--alert)" stroke-width="2" vector-effect="non-scaling-stroke"/>` +
    `<line x1="${lo * 200}" x2="${lo * 200}" y1="3" y2="13" stroke="var(--alert)" stroke-width="2" vector-effect="non-scaling-stroke"/>` +
    `<line x1="${hi * 200}" x2="${hi * 200}" y1="3" y2="13" stroke="var(--alert)" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>` +
    `<span class="fnum">F1 ${num(f1, 2)} (${num(lo, 2)} to ${num(hi, 2)})</span>`;
}

async function pagePerformance() {
  const [res, runs] = await Promise.all([api("/api/results"), api("/api/runs")]);
  const live = runs.runs.length
    ? `<div class="scroll"><table><thead><tr><th>Run</th><th>Source</th><th>Mode</th><th>Detector</th><th class="num">Frames</th><th class="num">Inference mean / p95 (ms)</th><th>Status</th></tr></thead><tbody>` +
      runs.runs.map((r) => { const inf = r.summary && r.summary.inference; return `<tr><td>${esc(r.run_id)}${simTag(r.simulated)}</td><td>${esc(r.source)}</td><td>${esc(r.mode)}</td><td>${esc(r.detector)}</td><td class="num">${r.summary ? esc(r.summary.frames) : "n/a"}</td><td class="num">${inf ? `${num(inf.mean_latency_s * 1000, 1)} / ${num(inf.p95_latency_s * 1000, 1)}` : "n/a"}</td><td>${esc(r.status)}</td></tr>`; }).join("") + `</tbody></table></div>`
    : `<p class="empty">No runs recorded yet.</p>`;
  let bench = `<p class="empty">No benchmark results yet. Run <code>python -m evaluation.benchmark</code> to create them.</p>`;
  if (res.benchmark) {
    const b = res.benchmark.data, ff = b.fault_free, y = b.overhead.yolo;
    const rows = Object.entries(b.faults).map(([n, s]) => { const d = s.detection_delay_s, rc = s.recovery_latency_s; return `<tr><td>${esc(n)}</td><td class="num">${s.detected}/${s.trials}</td><td class="num">${s.correct_single_incident}/${s.trials}</td><td class="num">${s.resolved === null ? "never ends" : `${s.resolved}/${s.trials}`}</td><td class="num">${num(d.median)} / ${num(d.max)}</td><td class="num">${rc ? `${num(rc.median)} / ${num(rc.max)}` : "n/a"}</td></tr>`; }).join("");
    const ov = ["640x360", "1280x720"].map((k) => `<tr><td>${k}</td><td class="num">${num(b.overhead[k].stream_health_ms.mean)}</td><td class="num">${num(b.overhead[k].quality_ms.mean)}</td><td class="num">${num(b.overhead[k].both_ms.mean)} / ${num(b.overhead[k].both_ms.p95)}</td></tr>`).join("");
    bench = `<div class="warnbox"><strong>Benchmark, not live data.</strong> Fault trials use <strong>simulated</strong> faults on <strong>synthetic</strong> frames with a virtual clock. Overhead timing is real, measured once on one machine (${esc(b.environment.cpu_count)} CPUs, Python ${esc(b.environment.python)}). Generated ${esc(fmtWall(res.benchmark.modified))}.</div>` +
      `<h3>Fault detection, 10 trials each</h3><div class="scroll"><table><thead><tr><th>Scenario</th><th class="num">Detected</th><th class="num">One correct incident</th><th class="num">Resolved</th><th class="num">Delay median / max (s)</th><th class="num">Recovery median / max (s)</th></tr></thead><tbody>${rows}</tbody></table></div>` +
      `<p>Fault-free input: <strong>${ff.false_alarms} false alarms</strong> in ${ff.simulated_seconds} simulated seconds. That says nothing about a real camera.</p>` +
      `<h3>Monitoring cost per frame (ms)</h3><div class="scroll"><table><thead><tr><th>Frame size</th><th class="num">Stream mean</th><th class="num">Quality mean</th><th class="num">Both mean / p95</th></tr></thead><tbody>${ov}</tbody></table></div>` +
      (y ? `<p>YOLO11n on CPU: mean ${num(y.mean, 1)} ms, p95 ${num(y.p95, 1)} ms (${y.n} calls).</p>` : "");
  }
  let det = `<p class="empty">No detector evaluation yet. Run <code>python -m evaluation.detection_eval</code>.</p>`;
  if (res.detection) {
    const p = res.detection.data;
    const bars = Object.entries(p.results).map(([n, r]) => fBar(n, r.overall.f1, r.f1_ci95)).join("");
    const rows = Object.entries(p.results).map(([n, r]) => `<tr><td>${esc(n)}</td><td class="num">${num(r.overall.precision)}</td><td class="num">${num(r.overall.recall)}</td><td class="num">${num(r.person.f1)}</td></tr>`).join("");
    det = `<div class="warnbox"><strong>Leakage warning.</strong> The images come from COCO train2017, which the model was pretrained on. Absolute numbers are optimistic. Compare conditions with each other only. Darkening and blur are synthetic.</div>` +
      `<p class="lede">${esc(p.eval)} evaluation images, ${esc(p.eval_gt_boxes)} labelled boxes, confidence threshold ${esc(p.chosen_conf)} chosen on ${esc(p.dev)} separate dev images.</p>` +
      `<div class="fbar">${bars}</div><p class="legend">Bar is F1; red line is the 95% interval from resampling images.</p>` +
      `<div class="scroll"><table><thead><tr><th>Condition</th><th class="num">Precision</th><th class="num">Recall</th><th class="num">Person F1</th></tr></thead><tbody>${rows}</tbody></table></div>`;
  }
  return `<h1>Performance</h1><p class="lede">Live run measurements and benchmark results are kept apart on purpose.</p>` +
    `<h2>Live runs</h2>${live}<h2>Benchmark results</h2>${bench}<h2>Detector evaluation</h2>${det}`;
}

async function pageConfig() {
  const c = await api("/api/config");
  return `<h1>Configuration</h1><p class="lede">The defaults every monitor uses. Change them with command-line options or in code; editing here is not available yet.</p>` +
    c.groups.map((g) => `<h2>${esc(g.title)}</h2><div class="scroll"><table><thead><tr><th>Setting</th><th class="num">Value</th><th>Unit</th><th>What it does</th></tr></thead><tbody>` +
      g.settings.map((s) => `<tr><td><code>${esc(s.name)}</code></td><td class="num">${s.value === null ? "set per run" : esc(s.value)}</td><td>${esc(s.unit)}</td><td>${esc(s.meaning)}</td></tr>`).join("") + `</tbody></table></div>`).join("");
}

/* ---------- router ---------- */
function parseRoute() {
  const h = location.hash.replace(/^#\/?/, "");
  const parts = h.split("/").map(decodeURIComponent);
  return { name: parts[0] || "home", args: parts.slice(1) };
}
let renderToken = 0;

// ---- 3D pipeline view (Three.js, loaded only when a page needs it) ----
state.scenes = {};
let p3dPromise = null;
function loadPipeline3D() {
  if (window.Pipeline3D) return Promise.resolve(window.Pipeline3D);
  if (!p3dPromise) p3dPromise = new Promise((resolve, reject) => {
    const s = document.createElement("script");
    s.src = "/static/vendor/pipeline3d.js";
    s.onload = () => resolve(window.Pipeline3D);
    s.onerror = () => { p3dPromise = null; reject(new Error("3D view could not be loaded")); };
    document.head.appendChild(s);
  });
  return p3dPromise;
}
function disposeScenes() {
  for (const k of Object.keys(state.scenes)) { try { state.scenes[k].inst.destroy(); } catch (e) { /* already gone */ } delete state.scenes[k]; }
}
const SCENE_HINT = "Drag to rotate. Hover, tap or press Tab on a part to see what it does.";
async function attachScene(key, slotId, status, onSelect, hint) {
  const slot = document.getElementById(slotId);
  if (!slot) return;
  const cap = slot.parentElement.querySelector("[data-cap]");
  const say = (t) => { if (cap) cap.textContent = t; };
  const existing = state.scenes[key];
  if (existing) {                                   // a background refresh replaced the page: keep the live scene
    slot.replaceWith(existing.slot);
    existing.slot.parentElement.querySelector("[data-cap]") && (existing.cap = existing.slot.parentElement.querySelector("[data-cap]"));
    existing.inst.update(status);
    return;
  }
  try {
    const P = await loadPipeline3D();
    if (!slot.isConnected) return;                  // the user already left this page
    slot.replaceChildren();
    const inst = P.mount(slot, {
      status, onSelect,
      onHover: (id, desc) => { const c = (state.scenes[key] && state.scenes[key].cap) || cap; if (c) c.textContent = desc || hint; },
    });
    state.scenes[key] = { inst, slot, cap };
    slot.classList.add("is-3d");
    say(hint);
  } catch (err) {
    say("The 3D view needs WebGL, which is not available here. The page works without it.");
  }
}

async function render(refresh = false) {
  const token = ++renderToken;
  clearInterval(state.timer);
  const { name, args } = parseRoute();
  if (!refresh) disposeScenes();
  const view = $("#view");
  const SITE = ["home", "features", "how", "start", "manual", "about"];
  const SECTION = { features: "features", how: "how", start: "start" };
  const isApp = !SITE.includes(name) && ["overview", "incidents", "incident", "performance", "config"].includes(name);
  const tab = name === "incident" ? "incidents" : name;
  document.body.dataset.mode = isApp ? "app" : "site";
  $("#appbar").hidden = !isApp;
  document.querySelectorAll("[data-nav]").forEach((a) => {
    const on = a.dataset.nav === (isApp ? "dashboard" : name);
    if (on) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  document.querySelectorAll("[data-tab]").forEach((a) => (a.dataset.tab === tab ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
  if (SITE.includes(name)) {            // static pages: no API calls
    banner("");
    view.innerHTML = name === "manual" ? MANUAL : name === "about" ? ABOUT : HOME;
    const titles = { manual: "User guide", about: "About" };
    document.title = titles[name] ? titles[name] + " | When the Camera Lies" : "When the Camera Lies";
    if (SECTION[name]) document.getElementById(SECTION[name]).scrollIntoView(); else if (!refresh) window.scrollTo(0, 0);
    if (document.getElementById("hero3d")) {
      const pin = (id) => { const d = { source: "Frames come in from a video file or a live camera stream.", stream: "Stream health: gaps, a stalled stream, frozen video, delayed delivery.", image: "Image quality: pictures that become too dark or blurred.", inference: "Inference service: failed or slow detector calls.", resource: "Machine resources: high CPU and memory use.", engine: "Groups symptoms into one incident per problem and checks recovery.", reports: "A short report per incident: facts, likely cause, alternatives, next test.", store: "A database that the dashboard reads. It never changes it." }; const c = document.querySelector("[data-cap]"); if (c && d[id]) c.textContent = d[id]; };
      attachScene("hero", "hero3d", null, pin, "Example flow, not live data. " + SCENE_HINT);
    }
    return;
  }
  document.title = "Dashboard | When the Camera Lies";
  if (!refresh) view.textContent = "Loading…";   // a background refresh keeps what is on screen
  try {
    if (refresh || !state.runs.length) await loadRuns();
    let html;
    if (name === "overview") html = await pageOverview();
    else if (name === "incidents") html = await pageIncidents();
    else if (name === "incident") html = await pageIncident(args[0], args[1]);
    else if (name === "performance") html = await pagePerformance();
    else if (name === "config") html = await pageConfig();
    else html = `<h1>Page not found</h1><p class="empty">There is no page called "${esc(name)}". Go back to the <a href="#/">home page</a>.</p>`;
    if (token !== renderToken) return;
    if (name !== "overview") banner("");
    setConn(true);
    view.innerHTML = html;
    if (name === "incidents") bindIncidents();
    if (name === "overview") {
      state.timer = setInterval(() => render(true), 5000);
      const go = { source: "#/manual", stream: "#/incidents", image: "#/incidents", inference: "#/incidents", resource: "#/incidents", engine: "#/incidents", reports: "#/incidents", store: "#/performance" };
      attachScene("ov", "ov3d", state.layerStatus, (id) => { location.hash = go[id] || "#/incidents"; },
        "Colours show this run: red is an active incident, faded is not monitored. The moving dots show the direction of data, not how much. Click a part to open the related page. " + SCENE_HINT);
    }
  } catch (err) {
    if (token !== renderToken) return;
    if (!refresh) view.textContent = "";
    showError(err instanceof ApiError ? err : new ApiError(String(err.message || err), true), () => render());
  }
}

async function loadRuns() {
  const data = await api("/api/runs");
  state.runs = data.runs;
  const sel = $("#run-select");
  sel.innerHTML = state.runs.length ? state.runs.map((r) => `<option value="${esc(r.run_id)}">${esc(r.run_id)}${r.simulated ? " (simulated)" : ""}</option>`).join("") : `<option>No runs</option>`;
  if (!state.runId || !state.runs.some((r) => r.run_id === state.runId)) state.runId = state.runs.length ? state.runs[0].run_id : null;
  sel.value = state.runId || "";
  updateRunMeta();
}
function updateRunMeta() {
  const r = state.runs.find((x) => x.run_id === state.runId);
  $("#run-meta").textContent = r ? `${r.source}${r.fps ? `, ${Number(r.fps).toFixed(0)} fps` : ""}` : "";
}
function setRun(id) {          // keep the top bar in step with the run being viewed
  if (!id || state.runId === id) return;
  state.runId = id; $("#run-select").value = id; updateRunMeta();
}

$("#run-select").addEventListener("change", (e) => { state.runId = e.target.value; state.filters = {}; loadRuns().then(render); });
window.addEventListener("hashchange", () => { window.scrollTo(0, 0); render(); });
document.querySelector(".skip").addEventListener("click", (e) => { e.preventDefault(); $("#view").focus(); });
document.addEventListener("click", (e) => {   // in-page jumps (manual contents) without breaking hash routing
  const a = e.target.closest("[data-goto]");
  if (!a) return;
  e.preventDefault();
  const go = () => { const t = document.getElementById(a.dataset.goto); if (t) { t.scrollIntoView(); t.setAttribute("tabindex", "-1"); t.focus({ preventScroll: true }); } };
  if (parseRoute().name === "manual") go(); else { location.hash = "#/manual"; setTimeout(go, 50); }
});
render();
