/* BIB-Lauf kontrollieren (/e2e) ------------------------------------------

   Shows a stored end-to-end run over its original video. Nothing is inferred
   here: person boxes and evidence come from /api/e2e/frame, track facts from
   /api/e2e/run and /api/e2e/track. The state of a track "as known at k" is
   read from the track's timeline snapshots and attempt history -- exactly
   what bib_tracks.json offers every consumer.

   Keys: Space (play/pause), Left/Right (one frame). Everything else is
   clickable. */

function el(id) { return document.getElementById(id); }

const FPS_STEP = 1 / 15;
const params = new URLSearchParams(location.search);
const view = {
  run: null,            // {name, extractor, video}
  summary: null,        // /api/e2e/run
  byId: new Map(),
  selected: null,       // /api/e2e/track result (track object)
  mediaTime: 0,
  frame: null,          // last /api/e2e/frame result
  pending: null, inflight: false,
};

/* ------------------------------------------------------------ time */

function mode() { return document.querySelector("input[name=e2e-mode]:checked").value; }

function knownAt() {
  if (mode() === "fixed") { const k = parseFloat(el("e2e-k").value); return Number.isFinite(k) ? k : null; }
  if (mode() === "delay") { const d = parseFloat(el("e2e-delay").value) || 0; return view.mediaTime + d; }
  return null;   // end of the run
}

function effectiveK() {
  const k = knownAt();
  return k === null && view.summary ? view.summary.header.as_of : k;
}

function fmt(t) { return t === null || t === undefined ? "–" : Number(t).toFixed(2) + " s"; }

/* State of a track as known at k, from its timeline snapshots and attempt history. */
function stateAt(track, k) {
  const attempts = track.attempts.history.filter((h) => h[1] <= k).length;
  let snap = null;
  for (const c of track.timeline) { if (c.known_at <= k) snap = c; else break; }
  if (!snap) return { status: attempts ? "no_reading" : "no_attempt", leader: null, candidates: [], readings: 0, attempts };
  return { status: snap.status, leader: snap.leader, candidates: snap.candidates, readings: snap.readings, attempts };
}

const STATUS_TEXT = { plausible: "plausibel", unresolved: "ungeklärt", no_reading: "ohne Lesung", no_attempt: "nie gefragt" };
const STATUS_COLOUR = { plausible: "#3ec98a", unresolved: "#d9a441", no_reading: "#98a1b0", no_attempt: "#5b6270" };
const REASON_TEXT = { query_person: "eigene Person", other_person: "andere Person", static_text: "fester Bildtext",
                      no_person: "auf keiner Person", ambiguous: "mehrdeutig" };

/* ------------------------------------------------------------ loading */

async function getJSON(url) {
  const res = await fetch(url);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || res.statusText);
  return data;
}

function api(action, extra = {}) {
  const q = new URLSearchParams({ name: view.run.name, extractor: view.run.extractor, ...extra });
  return getJSON(`/api/e2e/${action}?${q}`);
}

async function loadRuns() {
  const { runs } = await getJSON("/api/e2e/runs");
  const select = el("e2e-run");
  select.textContent = "";
  runs.forEach((r, i) => {
    const opt = document.createElement("option");
    opt.value = String(i);
    opt.textContent = `${r.name} · ${r.extractor}` + (r.missing.length ? " (Daten fehlen)" : "");
    select.appendChild(opt);
  });
  const wanted = runs.findIndex((r) => r.name === (params.get("run") || "crosslauf_0931_v1")
                                       && r.extractor === (params.get("extractor") || "doctr"));
  select.value = String(Math.max(0, wanted));
  select.onchange = () => openRun(runs[parseInt(select.value, 10)]);
  if (runs.length) await openRun(runs[Math.max(0, wanted)]);
}

async function openRun(run) {
  view.run = run;
  view.selected = null;
  el("e2e-track-panel").hidden = true;
  if (run.missing.length) {
    el("e2e-count").textContent = "Laufdaten fehlen: " + run.missing.join(", ") + " – Archiv unter artifacts/ entpacken.";
    return;
  }
  view.summary = await api("run");
  view.byId = new Map(view.summary.tracks.map((t) => [t.track_id, t]));
  const video = el("e2e-video");
  video.src = "/media/" + run.video.split("/").map(encodeURIComponent).join("/");
  renderTrackList();
  const track = parseInt(params.get("track"), 10);
  if (Number.isFinite(track)) await selectTrack(track, true);
  const t = parseFloat(params.get("t"));
  if (Number.isFinite(t)) seek(t);
}

/* ------------------------------------------------------------ video + frame */

function seek(t) {
  const video = el("e2e-video");
  video.currentTime = Math.max(0, t);
}

function onMediaTime(t) {
  view.mediaTime = t;
  requestFrame();
  renderClock();
  renderTimeline();
  renderTrackState();
}

function requestFrame() {
  if (!view.run || view.run.missing.length) return;
  view.pending = view.mediaTime;
  if (view.inflight) return;
  const t = view.pending;
  view.pending = null;
  view.inflight = true;
  const k = knownAt();
  api("frame", k === null ? { t } : { t, known_at: k })
    .then((data) => { view.frame = data; draw(); })
    .catch(() => {})
    .finally(() => { view.inflight = false; if (view.pending !== null) requestFrame(); });
}

function watchFrames() {
  const video = el("e2e-video");
  if ("requestVideoFrameCallback" in video) {
    // mediaTime is the presentation time of the frame on screen -- the same clock as the run.
    const tick = (_, meta) => { onMediaTime(meta.mediaTime); video.requestVideoFrameCallback(tick); };
    video.requestVideoFrameCallback(tick);
  } else {
    video.addEventListener("timeupdate", () => onMediaTime(video.currentTime));
  }
  video.addEventListener("seeked", () => onMediaTime(video.currentTime));
  video.addEventListener("loadedmetadata", () => { el("e2e-scrub").max = String(video.duration); resizeOverlay(); });
  video.addEventListener("play", () => { el("e2e-play").textContent = "❚❚ Pause"; });
  video.addEventListener("pause", () => { el("e2e-play").textContent = "▶ Abspielen"; });
  window.addEventListener("resize", resizeOverlay);
}

function resizeOverlay() {
  const video = el("e2e-video"), canvas = el("e2e-overlay");
  const ratio = window.devicePixelRatio || 1;
  canvas.width = video.clientWidth * ratio;
  canvas.height = video.clientHeight * ratio;
  canvas.style.width = video.clientWidth + "px";
  canvas.style.height = video.clientHeight + "px";
  draw();
}

function renderClock() {
  const f = view.frame;
  el("e2e-scrub").value = String(view.mediaTime);
  el("e2e-clock").textContent = `Medienzeit ${fmt(view.mediaTime)}` +
    (f && f.frame_time !== null ? ` · Analysebild ${fmt(f.frame_time)}` : "") +
    ` · k = ${mode() === "final" ? "Endstand " : ""}${fmt(effectiveK())}`;
}

/* ------------------------------------------------------------ overlay */

function draw() {
  const canvas = el("e2e-overlay"), video = el("e2e-video");
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  const f = view.frame;
  if (!f || !video.videoWidth) return;
  const s = canvas.width / video.videoWidth;
  const k = effectiveK();
  const box = (b) => [b[0] * s, b[1] * s, (b[2] - b[0]) * s, (b[3] - b[1]) * s];
  ctx.font = `${Math.round(12 * (window.devicePixelRatio || 1))}px sans-serif`;
  ctx.textBaseline = "bottom";

  const scene = view.summary && view.summary.header.scene;
  if (scene && el("e2e-l-scene").checked) {
    ctx.lineWidth = 1.5 * (window.devicePixelRatio || 1);
    ctx.setLineDash([6, 4]);
    ctx.strokeStyle = "rgba(255,255,255,0.55)";
    for (const zone of scene.zones || []) {
      ctx.beginPath();
      zone.polygon.forEach(([px, py], i) => (i ? ctx.lineTo(px * s, py * s) : ctx.moveTo(px * s, py * s)));
      ctx.closePath();
      ctx.stroke();
    }
    ctx.setLineDash([]);
    ctx.strokeStyle = "#ffffff";
    ctx.lineWidth = 3 * (window.devicePixelRatio || 1);
    for (const line of scene.lines || []) {
      ctx.beginPath(); ctx.moveTo(line.a[0] * s, line.a[1] * s); ctx.lineTo(line.b[0] * s, line.b[1] * s); ctx.stroke();
      ctx.fillStyle = "#ffffff";
      ctx.fillText(line.name, line.b[0] * s + 4, line.b[1] * s);
    }
  }
  if (el("e2e-l-persons").checked) {
    for (const p of f.persons) {
      const colour = STATUS_COLOUR[p.status] || "#5b6270";
      const [x, y, w, h] = box(p.bbox);
      const selected = view.selected && view.selected.track_id === p.track_id;
      ctx.lineWidth = (selected ? 4 : 2) * (window.devicePixelRatio || 1);
      ctx.strokeStyle = selected ? "#ffffff" : colour;
      ctx.strokeRect(x, y, w, h);
      if (el("e2e-l-state").checked) {
        const label = `T${p.track_id}` + (p.leader ? ` ${p.leader}${p.status === "plausible" ? " ✓" : " ?"}` : "");
        const width = ctx.measureText(label).width + 8;
        ctx.fillStyle = "rgba(0,0,0,0.7)";
        ctx.fillRect(x, y - 18 * (window.devicePixelRatio || 1), width, 18 * (window.devicePixelRatio || 1));
        ctx.fillStyle = colour;
        ctx.fillText(label, x + 4, y - 2);
      }
    }
  }
  for (const e of f.evidence) {
    const assigned = e.assigned_to !== null;
    if (assigned ? !el("e2e-l-own").checked : !el("e2e-l-raw").checked) continue;
    const [x, y, w, h] = box(e.region);
    const unknown = e.known_at > k;
    ctx.setLineDash(unknown ? [4, 3] : []);
    ctx.lineWidth = 2 * (window.devicePixelRatio || 1);
    ctx.strokeStyle = assigned ? (e.reason === "other_person" ? "#4d9fff" : "#7dffb0") : "#ef6a6a";
    ctx.strokeRect(x, y, w, h);
    ctx.setLineDash([]);
    ctx.fillStyle = ctx.strokeStyle;
    const tag = assigned ? (e.reason === "other_person" ? ` → T${e.assigned_to}` : "") : ` (${REASON_TEXT[e.reason]})`;
    ctx.fillText(`${e.text ?? "?"}${tag}${unknown ? " · ab k=" + e.known_at.toFixed(1) : ""}`, x, y - 1);
  }
}

function clickOverlay(event) {
  const f = view.frame, video = el("e2e-video");
  if (!f || !video.videoWidth) return;
  const rect = el("e2e-overlay").getBoundingClientRect();
  const x = (event.clientX - rect.left) / rect.width * video.videoWidth;
  const y = (event.clientY - rect.top) / rect.height * video.videoHeight;
  // Smallest box containing the click: the front person when boxes overlap.
  const hits = f.persons.filter((p) => x >= p.bbox[0] && x <= p.bbox[2] && y >= p.bbox[1] && y <= p.bbox[3])
    .sort((a, b) => (a.bbox[2] - a.bbox[0]) * (a.bbox[3] - a.bbox[1]) - (b.bbox[2] - b.bbox[0]) * (b.bbox[3] - b.bbox[1]));
  if (hits.length) selectTrack(hits[0].track_id, false);
}

/* ------------------------------------------------------------ track list */

function renderTrackList() {
  const filter = el("e2e-filter").value;
  const query = el("e2e-search").value.trim();
  const list = el("e2e-tracks");
  list.textContent = "";
  const rows = view.summary.tracks.filter((t) => {
    if (filter === "read" && !(t.status === "plausible" || t.status === "unresolved")) return false;
    if (filter === "crossed" && t.crossed === null) return false;
    if (["plausible", "unresolved", "no_reading"].includes(filter) && t.status !== filter) return false;
    if (query && !(String(t.track_id) === query || (t.leader || "").includes(query))) return false;
    return true;
  });
  el("e2e-count").textContent = `${rows.length} von ${view.summary.tracks.length} Tracks`;
  for (const t of rows.slice(0, 400)) {
    const li = document.createElement("li");
    li.className = "gt-item e2e-track-row" + (view.selected && view.selected.track_id === t.track_id ? " is-current" : "");
    li.innerHTML = `<span class="e2e-dot" style="background:${STATUS_COLOUR[t.status]}"></span>` +
      `<strong>T${t.track_id}</strong> <span class="e2e-mono">${t.leader ?? "–"}</span> ` +
      `<span class="hint">${STATUS_TEXT[t.status]} · ${t.first_seen.toFixed(1)}–${t.last_seen.toFixed(1)} s</span>`;
    li.addEventListener("click", () => selectTrack(t.track_id, true));
    list.appendChild(li);
  }
}

/* ------------------------------------------------------------ selected track */

async function selectTrack(id, jump) {
  const data = await api("track", { id });
  view.selected = data.track;
  el("e2e-track-panel").hidden = false;
  renderTrackPanel();
  renderTrackList();
  if (jump) seek(view.selected.presence.first_seen);
  draw();
}

/* First crossing of any scene line in running direction (scene event direction +1). */
function crossedAt(track) {
  const times = (track.scene_events || []).filter((e) => e.kind === "cross" && e.direction === 1).map((e) => e.media_time);
  return times.length ? Math.min(...times) : null;
}

function plausibleMediaTime(track) {
  if (!track.first_plausible) return null;
  const r = track.readings.find((x) => x.known_at === track.first_plausible.known_at);
  return r ? r.media_time : null;
}

function renderTrackPanel() {
  const t = view.selected;
  if (!t) return;
  el("e2e-track-title").textContent = `T${t.track_id}`;
  const p = t.presence;
  const others = t.candidates.filter((c) => c.number !== t.leader).map((c) => `${c.number} (${c.frames})`);
  el("e2e-track-facts").innerHTML =
    `<div>sichtbar ${fmt(p.first_seen)} – ${fmt(p.last_seen)} (${p.duration.toFixed(1)} s), ${p.lifecycle}, Rolle ${p.role ?? "–"}</div>` +
    `<div>Endstand: <strong>${t.leader ?? "keine Nummer"}</strong> ${STATUS_TEXT[t.status]} · ${t.attempts.count} Versuche, ${t.attempts.with_evidence} mit Evidenz</div>` +
    `<div>erste Lesung: ${t.first_reading ? `${t.first_reading.number} bei Medienzeit ${fmt(t.first_reading.media_time)}, bekannt ${fmt(t.first_reading.known_at)}` : "–"}</div>` +
    `<div>plausibel: ${t.first_plausible ? `${t.first_plausible.leader} ab Wissenszeit ${fmt(t.first_plausible.known_at)}` : "–"}</div>` +
    `<div>Linie gequert: ${crossedAt(t) === null ? "nein" : fmt(crossedAt(t))}</div>` +
    `<div>Alternativen: ${others.length ? others.join(", ") : "keine"}${t.conflicts.length ? " · Konflikt: " + t.conflicts.join(", ") : ""}</div>` +
    `<div id="e2e-state-at-k"></div>`;
  const changes = el("e2e-changes");
  changes.textContent = "";
  for (const c of t.timeline) {
    const li = document.createElement("li");
    li.className = "gt-item";
    li.textContent = `k ${c.known_at.toFixed(2)}: ${c.leader ?? "–"} ${STATUS_TEXT[c.status]} (${c.readings} Lesungen)`;
    li.addEventListener("click", () => {
      document.querySelector("input[name=e2e-mode][value=fixed]").checked = true;
      el("e2e-k").value = c.known_at.toFixed(3);
      onKnowledgeChange();
    });
    changes.appendChild(li);
  }
  const readings = el("e2e-readings");
  readings.textContent = "";
  for (const r of t.readings) {
    const li = document.createElement("li");
    li.className = "gt-item e2e-mono";
    li.textContent = `m ${r.media_time.toFixed(2)} · k ${r.known_at.toFixed(2)} · ${r.number} (${r.score.toFixed(2)})` +
      (r.reason === "other_person" ? ` von T${r.query_track_id}` : "");
    li.addEventListener("click", () => seek(r.media_time));
    readings.appendChild(li);
  }
  if (!t.readings.length) readings.innerHTML = '<li class="marks-empty">keine zugeordnete Lesung</li>';
  renderTrackState();
  renderTimeline();
}

function renderTrackState() {
  const t = view.selected, box = el("e2e-state-at-k");
  if (!t || !box) return;
  const k = effectiveK();
  const s = stateAt(t, k);
  box.innerHTML = `bei k = ${fmt(k)}: <strong style="color:${STATUS_COLOUR[s.status]}">${s.leader ?? "keine Nummer"}</strong> ` +
    `${STATUS_TEXT[s.status]} · ${s.attempts} Versuche, ${s.readings} Lesungen` +
    (s.candidates.length ? ` · Kandidaten ${s.candidates.map((c) => `${c[0]}×${c[1]}`).join(", ")}` : "");
}

function renderTimeline() {
  const t = view.selected, svg = el("e2e-timeline");
  if (!t) return;
  const p = t.presence;
  const lastKnown = Math.max(p.last_seen, ...t.attempts.history.map((h) => h[1]));
  const t0 = p.first_seen - 1, t1 = lastKnown + 1;
  const x = (v) => ((v - t0) / (t1 - t0)) * 300;
  const parts = [`<rect x="${x(p.first_seen)}" y="22" width="${x(p.last_seen) - x(p.first_seen)}" height="12" fill="#2e3542"/>`];
  for (const [m, , n] of t.attempts.history) parts.push(`<line x1="${x(m)}" x2="${x(m)}" y1="18" y2="38" stroke="${n ? "#98a1b0" : "#4a505c"}" stroke-width="1"/>`);
  for (const r of t.readings) parts.push(`<circle cx="${x(r.media_time)}" cy="28" r="3" fill="${r.number === t.leader ? "#3ec98a" : "#d9a441"}"/>`);
  if (crossedAt(t) !== null) parts.push(`<line x1="${x(crossedAt(t))}" x2="${x(crossedAt(t))}" y1="14" y2="42" stroke="#ffffff" stroke-width="2"/>`);
  if (t.first_plausible) parts.push(`<line x1="${x(t.first_plausible.known_at)}" x2="${x(t.first_plausible.known_at)}" y1="8" y2="48" stroke="#3ec98a" stroke-width="2"/>`);
  const k = effectiveK();
  if (k >= t0 && k <= t1) parts.push(`<line x1="${x(k)}" x2="${x(k)}" y1="4" y2="60" stroke="#e8d14a" stroke-width="1.5"/>`);
  if (view.mediaTime >= t0 && view.mediaTime <= t1) parts.push(`<line x1="${x(view.mediaTime)}" x2="${x(view.mediaTime)}" y1="4" y2="60" stroke="#4d9fff" stroke-width="2"/>`);
  parts.push(`<text x="2" y="62" fill="#98a1b0" font-size="8">${t0.toFixed(1)}</text><text x="298" y="62" fill="#98a1b0" font-size="8" text-anchor="end">${t1.toFixed(1)}</text>`);
  svg.innerHTML = parts.join("");
  svg.onclick = (event) => {
    const rect = svg.getBoundingClientRect();
    seek(t0 + ((event.clientX - rect.left) / rect.width) * (t1 - t0));
  };
}

function jump(kind) {
  const t = view.selected;
  if (!t) return;
  const target = { first_seen: t.presence.first_seen, last_seen: t.presence.last_seen,
                   first_reading: t.first_reading && t.first_reading.media_time,
                   first_plausible: plausibleMediaTime(t), crossed: crossedAt(t) }[kind];
  if (target !== null && target !== undefined) seek(target);
}

function onKnowledgeChange() {
  renderClock();
  renderTrackState();
  renderTimeline();
  requestFrame();
}

/* ------------------------------------------------------------ wiring */

function stepFrames(n) {
  const video = el("e2e-video");
  video.pause();
  seek(view.mediaTime + n * FPS_STEP);
}

function togglePlay() {
  const video = el("e2e-video");
  if (video.paused) video.play(); else video.pause();
}

el("e2e-play").addEventListener("click", togglePlay);
el("e2e-back").addEventListener("click", () => stepFrames(-1));
el("e2e-fwd").addEventListener("click", () => stepFrames(1));
el("e2e-scrub").addEventListener("input", (e) => seek(parseFloat(e.target.value)));
el("e2e-overlay").addEventListener("click", clickOverlay);
el("e2e-filter").addEventListener("change", renderTrackList);
el("e2e-search").addEventListener("input", renderTrackList);
el("e2e-k-now").addEventListener("click", () => {
  document.querySelector("input[name=e2e-mode][value=fixed]").checked = true;
  el("e2e-k").value = view.mediaTime.toFixed(3);
  onKnowledgeChange();
});
for (const input of document.querySelectorAll("input[name=e2e-mode]")) input.addEventListener("change", onKnowledgeChange);
el("e2e-k").addEventListener("change", onKnowledgeChange);
el("e2e-delay").addEventListener("change", onKnowledgeChange);
for (const id of ["e2e-l-persons", "e2e-l-state", "e2e-l-own", "e2e-l-raw", "e2e-l-scene"]) el(id).addEventListener("change", draw);
for (const btn of document.querySelectorAll("[data-jump]")) btn.addEventListener("click", () => jump(btn.dataset.jump));

// A focused button would also react to Space; keys belong to the video.
for (const btn of document.querySelectorAll("button")) btn.addEventListener("click", () => btn.blur());

document.addEventListener("keydown", (event) => {
  const tag = document.activeElement && document.activeElement.tagName;
  if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") return;
  if (event.ctrlKey || event.altKey || event.metaKey) return;
  if (event.key === " ") { event.preventDefault(); togglePlay(); }
  else if (event.key === "ArrowRight") { event.preventDefault(); stepFrames(1); }
  else if (event.key === "ArrowLeft") { event.preventDefault(); stepFrames(-1); }
});

watchFrames();
loadRuns().catch((err) => { el("e2e-count").textContent = "Fehler: " + err.message; });
