"use strict";

// A read-only view of the existing event log. No recognition state is inferred here.
const MAX_HISTORY = 100000;
const PAGE_SIZE = 50;
const state = { cursor: null, epoch: null, sequence: 0, history: [], leaders: new Map(),
  page: 0, latest: null, imageUrl: null, clockOffset: 0, notices: new Set() };
const el = id => document.getElementById(id);
const value = (number, suffix = "") => Number.isFinite(number) ? `${number.toFixed(2)}${suffix}` : "—";
const messages = { starting: "Warte auf Stream", unreachable: "Warte auf Stream", disconnected: "Stream unterbrochen · Warte auf Stream", connected: "Quelle verbunden" };
const memory = bytes => Number.isFinite(bytes) ? `${(bytes / 1024 ** 3).toFixed(2)} GiB` : "—";

// Profiles keep event-specific URLs and JSON parsing out of the display lifecycle.
const PARTICIPANT_PROFILES = {
  sparkassenlaufcup2026: {
    url: "https://api.raceresult.com/376529/XU3W9SLZ5OZZ5AXDWTVJJNAKQ6JHSJ5X?selectorResult=11",
    parse(data) {
      // Verified JSON: [{ Bib: 300, FirstName: "Sophia", LastName: "Adlung", ... }].
      if (!Array.isArray(data)) throw new Error("Expected a participant array");
      const names = new Map();
      for (const row of data) {
        if (!row || typeof row !== "object" || typeof row.FirstName !== "string" || typeof row.LastName !== "string"
          || !(typeof row.Bib === "string" || (Number.isSafeInteger(row.Bib) && row.Bib >= 0))) {
          throw new Error("Expected Bib, FirstName and LastName in each participant");
        }
        const bib = String(row.Bib).trim();
        if (!/^\d+$/.test(bib)) throw new Error("Expected a numeric participant Bib");
        const name = [row.FirstName.trim(), row.LastName.trim()].filter(Boolean).join(" ");
        if (names.has(bib) && names.get(bib) !== name) throw new Error(`Ambiguous participant Bib: ${bib}`);
        names.set(bib, name);
      }
      return names;
    }
  }
};
const PARTICIPANT_STORAGE = "racevision.participant-overlay.v1";
const PARTICIPANT_REFRESH_MS = 5 * 60 * 1000;
const participantOverlay = { settings: null, names: new Map(), updatedAt: null, error: "",
  storageWarning: "", request: null, refreshTimer: null, hideTimer: null, lastBibs: new Map() };

function loadParticipantSettings() {
  const defaults = { enabled: false, profile: "sparkassenlaufcup2026", auto: true,
    url: PARTICIPANT_PROFILES.sparkassenlaufcup2026.url };
  try {
    const saved = JSON.parse(localStorage.getItem(PARTICIPANT_STORAGE));
    if (!saved || !Object.hasOwn(PARTICIPANT_PROFILES, saved.profile)) return defaults;
    return { enabled: saved.enabled === true, profile: saved.profile, auto: saved.auto !== false,
      url: typeof saved.url === "string" ? saved.url : PARTICIPANT_PROFILES[saved.profile].url };
  } catch { return defaults; }
}

function renderParticipantStatus() {
  const overlay = participantOverlay;
  const updated = overlay.updatedAt ? `Letzte Aktualisierung: ${new Date(overlay.updatedAt).toLocaleString("de-DE")}`
    : "Noch keine erfolgreiche Aktualisierung";
  const mode = !overlay.settings.enabled ? "Ausgeschaltet" : overlay.request ? "Lädt …" : overlay.error;
  el("participant-status").textContent = [`${overlay.names.size} Teilnehmer`, updated, mode, overlay.storageWarning].filter(Boolean).join(" · ");
  el("participant-refresh").disabled = !overlay.settings.enabled || Boolean(overlay.request);
  el("participant-auto").disabled = !overlay.settings.enabled;
}

function hideParticipantOverlay() {
  clearTimeout(participantOverlay.hideTimer);
  participantOverlay.hideTimer = null;
  el("participant-overlay").hidden = true;
  el("participant-bib").textContent = "";
  el("participant-name").textContent = "";
}

function cancelParticipantRequest() {
  const request = participantOverlay.request;
  participantOverlay.request = null;
  if (request) {
    clearTimeout(request.timeout);
    request.controller.abort();
  }
}

function refreshParticipants() {
  const overlay = participantOverlay;
  if (!overlay.settings.enabled || overlay.request) return overlay.request?.promise;
  let url;
  try {
    url = new URL(overlay.settings.url);
    if (!["http:", "https:"].includes(url.protocol) || url.username || url.password) throw new Error("Invalid participant URL");
  } catch {
    overlay.error = "Bitte eine gültige HTTP(S)-API-URL eingeben.";
    renderParticipantStatus();
    return;
  }
  const profile = PARTICIPANT_PROFILES[overlay.settings.profile];
  const request = { controller: new AbortController(), timeout: null, promise: null };
  overlay.request = request;
  overlay.error = "";
  request.timeout = setTimeout(() => request.controller.abort(), 15000);
  renderParticipantStatus();
  // Never await this in the live image/event polling loop.
  request.promise = (async () => {
    try {
      const response = await fetch(url.href, { mode: "cors", credentials: "omit", cache: "no-store",
        signal: request.controller.signal });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const names = profile.parse(await response.json());
      if (overlay.request !== request) return;
      overlay.names = names;
      overlay.updatedAt = Date.now();
    } catch (error) {
      if (overlay.request !== request) return;
      const reason = error.name === "AbortError" ? "Zeitüberschreitung" : error instanceof TypeError
        ? "Netzwerk oder CORS prüfen" : error.message;
      overlay.error = `Aktualisierung fehlgeschlagen (${reason}). Letzte erfolgreiche Liste bleibt erhalten.`;
    } finally {
      clearTimeout(request.timeout);
      if (overlay.request === request) {
        overlay.request = null;
        renderParticipantStatus();
      }
    }
  })();
  return request.promise;
}

function scheduleParticipantRefresh() {
  clearInterval(participantOverlay.refreshTimer);
  participantOverlay.refreshTimer = null;
  if (participantOverlay.settings.enabled && participantOverlay.settings.auto) {
    participantOverlay.refreshTimer = setInterval(refreshParticipants, PARTICIPANT_REFRESH_MS);
  }
}

function changeParticipantSettings() {
  const overlay = participantOverlay;
  const previous = overlay.settings;
  const profile = el("participant-profile").value;
  if (profile !== previous.profile) el("participant-url").value = PARTICIPANT_PROFILES[profile].url;
  overlay.settings = { enabled: el("participant-enabled").checked, profile,
    url: el("participant-url").value.trim(), auto: el("participant-auto").checked };
  try {
    localStorage.setItem(PARTICIPANT_STORAGE, JSON.stringify(overlay.settings));
    overlay.storageWarning = "";
  } catch { overlay.storageWarning = "Einstellungen konnten im Browser nicht gespeichert werden."; }
  const sourceChanged = previous.profile !== profile || previous.url !== overlay.settings.url;
  if (sourceChanged || !overlay.settings.enabled) {
    cancelParticipantRequest();
    hideParticipantOverlay();
    overlay.lastBibs.clear();
  }
  if (sourceChanged) {
    // A different race must not display names from the previous source.
    overlay.names = new Map();
    overlay.updatedAt = null;
    overlay.error = "";
  }
  scheduleParticipantRefresh();
  renderParticipantStatus();
  if (overlay.settings.enabled && (!previous.enabled || sourceChanged)) void refreshParticipants();
}

function showParticipant(event, epoch) {
  const overlay = participantOverlay;
  if (!overlay.settings.enabled || event.type !== "bib_reading" || event.number == null) return;
  const bib = String(event.number);
  // Retained history is not a new live observation. Use the existing server clock offset.
  const age = Date.now() + state.clockOffset - Date.parse(event.recorded_at);
  if (!bib || !Number.isFinite(age) || age < -3000 || age > 3000 || el("frame").hidden
    || (state.latest && event.run_id !== state.latest.source.run_id)) return;
  const key = JSON.stringify([epoch, event.run_id, event.track_id]);
  if (overlay.lastBibs.get(key) === bib) return;
  overlay.lastBibs.set(key, bib);
  if (overlay.lastBibs.size > MAX_HISTORY) overlay.lastBibs.delete(overlay.lastBibs.keys().next().value);
  hideParticipantOverlay();
  el("participant-bib").textContent = bib;
  const name = overlay.names.get(bib);
  el("participant-name").textContent = name ? ` | ${name}` : "";
  el("participant-overlay").hidden = false;
  overlay.hideTimer = setTimeout(hideParticipantOverlay, 3000);
}

function initParticipantOverlay() {
  const overlay = participantOverlay;
  overlay.settings = loadParticipantSettings();
  for (const profile of Object.keys(PARTICIPANT_PROFILES)) {
    const option = document.createElement("option");
    option.value = profile; option.textContent = profile;
    el("participant-profile").appendChild(option);
  }
  el("participant-profile").value = overlay.settings.profile;
  el("participant-enabled").checked = overlay.settings.enabled;
  el("participant-url").value = overlay.settings.url;
  el("participant-auto").checked = overlay.settings.auto;
  for (const id of ["participant-enabled", "participant-profile", "participant-url", "participant-auto"]) {
    el(id).addEventListener("change", changeParticipantSettings);
  }
  el("participant-refresh").addEventListener("click", () => void refreshParticipants());
  window.addEventListener("pagehide", () => {
    clearInterval(overlay.refreshTimer);
    overlay.refreshTimer = null;
    cancelParticipantRequest();
    hideParticipantOverlay();
  });
  window.addEventListener("pageshow", event => {
    if (event.persisted) {
      scheduleParticipantRefresh();
      if (overlay.settings.enabled) void refreshParticipants();
    }
  });
  scheduleParticipantRefresh();
  renderParticipantStatus();
  if (overlay.settings.enabled) void refreshParticipants();
}

function renderValues(id, rows) {
  const fragment = document.createDocumentFragment();
  for (const [label, text] of rows) {
    const cell = document.createElement("div");
    if (label === "RTSP-Quelladresse") cell.className = "address";
    if (label === "Letzte Verbindung (UTC)") cell.className = "connection-time";
    const dt = document.createElement("dt"), dd = document.createElement("dd");
    dt.textContent = label; dd.textContent = text;
    cell.append(dt, dd); fragment.appendChild(cell);
  }
  el(id).replaceChildren(fragment);
}

function renderConfiguration(status) {
  const source = status.source;
  // The API already masks passwords. Also hide the username in the operator display.
  let address = source.url || "—", protocol = "RTSP";
  try {
    const parsed = new URL(address);
    if (parsed.username) parsed.username = "***";
    if (parsed.password) parsed.password = "***";
    if (!parsed.port) parsed.port = String(source.port || 554);
    protocol = parsed.protocol.slice(0, -1).toUpperCase();
    address = parsed.href;
  } catch { address = "Nicht verfügbar"; }
  el("config-summary").textContent = `Wirksame Konfiguration · ${status.profile || "kein Profil"} · ${source.stream || source.id}`;
  renderValues("configuration", [
    ["Aktives Profil", status.profile || "Kein Profil (direkte Quelle)"],
    ["Quellstream", source.stream || "—"],
    ["RTSP-Quelladresse", address],
    ["Server / Port", `${source.server || "—"} : ${source.port || "—"}`],
    ["Transport", `${protocol} über ${(source.rtsp_transport || "—").toUpperCase()}`],
    ["Verbindungsstatus", messages[source.state] || source.state],
    ["Letzte Verbindung (UTC)", source.last_connected_at || "Noch keine Verbindung"],
    ["Race-Vision-Version", status.version || "—"]
  ]);
}

function renderResources(status) {
  const resources = status.resources;
  if (!resources || (Date.parse(status.now) / 1000 - resources.sampled_at) > 5) {
    el("resources").textContent = "Auslastung noch nicht verfügbar oder Messwerte veraltet.";
    return;
  }
  const host = resources.host, process = resources.process;
  const rows = [
    ["Rechner CPU", value(host.cpu_percent, " %")],
    ["Rechner RAM", `${memory(host.memory_used_bytes)} / ${memory(host.memory_total_bytes)} · ${value(host.memory_percent, " %")}`],
    ["Race Vision CPU", value(process.cpu_percent, " %")],
    ["Race Vision RAM", `${memory(process.memory_rss_bytes)} · ${value(process.memory_percent, " %")}`]
  ];
  if (Number.isFinite(host.cpu_temperature_c)) rows.push(["CPU-Temperatur", value(host.cpu_temperature_c, " °C")]);
  renderValues("resources", rows);
}

async function get(path, binary = false) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 8000);
  try {
    const response = await fetch(path, { cache: "no-store", signal: controller.signal });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return binary ? { blob: await response.blob(), headers: response.headers } : await response.json();
  } finally { clearTimeout(timer); }
}

function notice(text) {
  state.notices.add(text);
  el("history-notice").hidden = false;
  el("history-notice").textContent = [...state.notices].join(" · ");
}

function accept(packet) {
  if (state.epoch && packet.epoch !== state.epoch) {
    notice("Dienst neu gestartet. Frühere Browserbeobachtungen bleiben erhalten; neuer Ereignis-Cursor.");
    state.leaders.clear();
  }
  if (packet.gap || ((!state.cursor || packet.reset) && packet.oldest_sequence > 1)) {
    notice("Historienlücke: ältere Ereignisse sind nicht mehr in der API. Vollständige Laufdaten liegen in events.jsonl.");
    state.leaders.clear();
  }
  if (packet.epoch !== state.epoch) state.sequence = 0;
  state.epoch = packet.epoch;
  for (const event of packet.events) {
    if (event.sequence <= state.sequence) continue;
    state.sequence = event.sequence;
    showParticipant(event, packet.epoch);
    if (!["bib_reading", "bib_candidates_changed", "bib_plausible", "run_ended"].includes(event.type)) continue;
    const key = JSON.stringify([packet.epoch, event.run_id, event.track_id]);
    let title;
    if (event.type === "bib_reading") title = `Lesung ${event.number}`;
    if (event.type === "bib_plausible") title = `BIB ${event.bib} · plausible (Modellregel)`;
    if (event.type === "run_ended") title = `Verbindung beendet · ${event.reason}`;
    if (event.type === "bib_candidates_changed") {
      const previous = state.leaders.get(key);
      title = previous && previous.leader !== event.leader
        ? `Korrektur ${previous.leader ?? "—"} → ${event.leader ?? "—"} · ${event.status}`
        : `BIB ${event.leader ?? "—"} · ${event.status}`;
      if (previous && previous.leader === event.leader && previous.status !== event.status) {
        title += ` · Status ${previous.status} → ${event.status}`;
      }
      state.leaders.set(key, { leader: event.leader, status: event.status });
      if (state.leaders.size > MAX_HISTORY) state.leaders.delete(state.leaders.keys().next().value);
    }
    state.history.push({ ...event, epoch: packet.epoch, title });
  }
  if (state.history.length > MAX_HISTORY) {
    state.history.splice(0, state.history.length - MAX_HISTORY);
    notice(`Browserhistorie auf ${MAX_HISTORY} Einträge begrenzt. Frühere Meldungen liegen in den Laufdaten.`);
  }
  state.cursor = packet.next;
}

function renderHistory() {
  const list = el("observations");
  const scrollTop = list.scrollTop;
  const total = state.history.length;
  const lastPage = Math.max(0, Math.ceil(total / PAGE_SIZE) - 1);
  state.page = el("follow").checked ? lastPage : Math.min(state.page, lastPage);
  const first = state.page * PAGE_SIZE;
  el("previous").disabled = state.page === 0;
  el("next").disabled = state.page >= lastPage;
  el("page-count").textContent = total ? `${first + 1}–${Math.min(first + PAGE_SIZE, total)} von ${total}` : "0 Beobachtungen";
  if (!total) return;
  const fragment = document.createDocumentFragment();
  for (const row of state.history.slice(first, first + PAGE_SIZE)) {
    const item = document.createElement("li");
    item.className = row.type;
    const title = document.createElement("strong");
    title.textContent = row.title;
    item.appendChild(title);
    const candidates = (row.candidates || []).map(c => `${c[0]}: ${c[1]} Bilder, Stütze ${value(c[2])}`).join("; ");
    const lines = [
      `${row.recorded_at} · ${row.track_id === null ? "Laufende" : `Track T${row.track_id}`} · #${row.sequence}`,
      `Bild ${value(row.media_time, " s")} · bekannt ${value(row.known_at, " s")}`,
      row.type === "bib_reading" ? `OCR-Score ${value(row.score)} · ${row.producer} · Zuordnung ${row.reason} (Query T${row.query_track_id})` : candidates,
      `Run ${row.run_id} · Instanz ${row.epoch}`
    ];
    for (const line of lines.filter(Boolean)) {
      const text = document.createElement("small");
      text.textContent = line;
      item.appendChild(text);
    }
    fragment.appendChild(item);
  }
  list.replaceChildren(fragment);
  list.scrollTop = el("follow").checked ? list.scrollHeight : scrollTop;
}

function hideImage(message) {
  hideParticipantOverlay();
  el("frame").hidden = true;
  el("image-message").hidden = false;
  el("image-message").textContent = message;
  if (state.imageUrl) URL.revokeObjectURL(state.imageUrl);
  state.imageUrl = null;
  el("frame").removeAttribute("src");
}

function renderStatus(status) {
  state.latest = status;
  state.clockOffset = Date.parse(status.now) - Date.now();
  const source = status.source;
  const telemetry = status.telemetry;
  // A retained telemetry row from an ended run is not current throughput.
  const current = source.connected && telemetry?.run_id === source.run_id ? telemetry : null;
  const jobs = current?.jobs;
  el("version").textContent = `v${status.version}`;
  el("connection").textContent = `${messages[source.state] || source.state} · ${source.id}`;
  el("source-error").hidden = !source.error;
  el("source-error").textContent = source.error || "";
  renderConfiguration(status);
  renderResources(status);
  const metrics = [
    ["Analyse", value(current?.analysis?.fps, " Bilder/s")],
    ["Quelle", value(current?.source?.fps_received, " Bilder/s")],
    ["Analyseabstand", value(current?.analysis?.lag_s, " s")],
    ["OCR-Rückstand", value(jobs?.oldest_pending_s, " s")],
    ["Wartende Aufträge", jobs ? String(Object.values(jobs.pending).reduce((a, b) => a + b, 0)) : "—"],
    ["Neuverbindungen", String(source.reconnects)],
    ["Letzter Frame (UTC)", source.last_frame_at || "—"],
    ["Lauf", source.run_id || "Noch kein Lauf"],
    ["RTSP-Monitor", status.monitoring.enabled ? status.monitoring.state || "startet" : "ausgeschaltet"]
  ];
  renderValues("metrics", metrics);
}

async function updateImage(status) {
  if (!status.source.connected || !status.monitoring.enabled) {
    hideImage(!status.source.connected ? "Warte auf Stream. Die Historie bleibt erhalten." : "Livebild ausgeschaltet. In race-vision.yml monitoring.enabled aktivieren.");
    el("image-age").textContent = "Kein aktuelles Livebild";
    return;
  }
  try {
    const { blob, headers } = await get("/api/v1/monitor/frame.jpg", true);
    if (headers.get("X-Race-Vision-Run") !== state.latest.source.run_id) {
      hideImage("Warte auf das erste Bild des neuen Laufs."); return;
    }
    const renderedAt = Number(headers.get("X-Race-Vision-Rendered-At"));
    const age = Math.max(0, (Date.now() + state.clockOffset) / 1000 - renderedAt);
    const mediaTime = Number(headers.get("X-Race-Vision-Media-Time"));
    if (age > 10) {
      hideImage("Kein neues Analysebild seit über 10 Sekunden.");
    } else {
      const previous = state.imageUrl;
      state.imageUrl = URL.createObjectURL(blob);
      el("frame").src = state.imageUrl;
      el("frame").hidden = false;
      el("image-message").hidden = true;
      if (previous) URL.revokeObjectURL(previous);
    }
    el("image-age").textContent = `Analysiertes Bild ${value(mediaTime, " s")} · Bildalter ${value(age, " s")}`;
  } catch {
    hideImage("Warte auf ein aktuelles Monitorbild.");
    el("image-age").textContent = "Kein aktuelles Livebild";
  }
}

async function poll() {
  try {
    const status = await get("/api/v1/status");
    renderStatus(status);
    await updateImage(status);
  } catch {
    el("connection").textContent = "Dienst nicht erreichbar · erneuter Versuch folgt";
    el("resources").textContent = "Keine aktuellen Messwerte · Dienst nicht erreichbar";
    el("metrics").textContent = "Keine aktuelle Analysetelemetrie";
    hideImage("Verbindung zum Dienst unterbrochen. Frühere Beobachtungen bleiben erhalten.");
    el("image-age").textContent = "Kein aktuelles Livebild";
  }
  try {
    // Bound each polling turn, while still draining bursts without losing the cursor.
    for (let page = 0; page < 10; page++) {
      const packet = await get(`/api/v1/events?limit=1000${state.cursor ? `&since=${encodeURIComponent(state.cursor)}` : ""}`);
      accept(packet);
      if (!packet.more) break;
    }
    el("event-error").hidden = true;
    renderHistory();
  } catch {
    el("event-error").hidden = false;
    el("event-error").textContent = "Ereignisse vorübergehend nicht erreichbar. Der nächste Abruf setzt am letzten Cursor fort.";
  }
  setTimeout(poll, 1000);
}

el("previous").addEventListener("click", () => { el("follow").checked = false; state.page--; renderHistory(); });
el("next").addEventListener("click", () => { el("follow").checked = false; state.page++; renderHistory(); });
el("follow").addEventListener("change", renderHistory);
el("export").addEventListener("click", () => {
  const url = URL.createObjectURL(new Blob([JSON.stringify({ cursor: state.cursor, notices: [...state.notices], observations: state.history }, null, 2)], { type: "application/json" }));
  const link = document.createElement("a");
  link.href = url; link.download = "race-vision-beobachtungen.json"; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
initParticipantOverlay();
poll();
