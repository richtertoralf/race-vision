"use strict";
/* Capture page (/monitor): interactive source, acquisition and observations.
   Stage and editor: stage.js; calculations: capture-logic.js.

   This file has two parts:
     1. Capture session: source, acquisition commands and the live picture.
     2. Observations and diagnostics (read-only view of the event log), below.

   State ownership
     session   the interactive capture session as last reported by the server
               and how the page shows it. Only part 1 changes it; part 2 reads
               session.state. The workflow display (none/ready/running/paused)
               is always derived from session.state, never stored separately. */

const session = {
  state: null, // last session packet from the server (/session, /view or a command answer)
  view: false, // the stage shows the live session picture instead of a file preview
  epoch: 0, // increases whenever poll answers already on their way become stale
  imageKey: "", // identity of the shown session picture; an unchanged picture is not decoded again
  commandPending: false, // a source or acquisition command waits for its answer
};

// ---------------------------------------------------------------- session state

/** Show the live session picture (true) or a file preview (false). */
function setSessionView(enabled) {
  session.view = enabled;
  ++session.epoch;
  session.imageKey = "";
  if (enabled) releasePlayer();
  if (enabled || media.tracks.length) showTracks([]);
  renderWorkflow();
}

/** Take over a session packet from the server and show it. */
function receiveSession(packet) {
  session.state = packet;
  // While capturing, the editor shows the rules the server applies.
  const capturing = packet.connected && packet.capture_enabled;
  if (
    session.view &&
    capturing &&
    JSON.stringify(editor.config) !== JSON.stringify(packet.active)
  ) {
    useConfig(structuredClone(packet.active));
  }
  renderSession();
}

const canEdit = () => sessionCanEdit(session.state, session.commandPending);

// ---------------------------------------------------------------- display

/** Status line, button states and layout for the current session state. */
function renderSession() {
  const s = session.state;
  if (!s) {
    renderWorkflow();
    return;
  }
  if (s.connected && s.capture_enabled) $("operationMode").value = s.mode;
  $("sessionStatus").textContent = sessionStatusLine(s);
  const disabled = sessionButtonsDisabled(s, session.commandPending);
  $("captureResume").disabled = disabled.captureResume;
  $("capturePause").disabled = disabled.capturePause;
  $("editRegions").disabled = disabled.capturePause;
  $("disconnectSource").disabled = disabled.disconnectSource;
  $("operationMode").disabled = disabled.operationMode;
  $("resetSetup").disabled = disabled.resetSetup;
  lockEditor();
  if (session.view) {
    // The session drives the media: only a file source can be paused or moved.
    $("playerControls").hidden = s.source.kind !== "file";
    $("playerHint").hidden = true;
    $("playPause").textContent = s.media_paused ? "Video fortsetzen" : "Video pausieren";
  }
  renderWorkflow();
}

/** Show the workflow step: which panels and buttons are visible and what to do next. */
function renderWorkflow() {
  const s = session.state;
  const view = workflowView(s);
  const state = view.state;
  const previousState = document.body.dataset.captureState;
  document.body.dataset.captureState = state;

  $("sessionControls").dataset.operating = view.operating;
  $("workflowState").textContent = view.headline;
  $("operatingBadge").hidden = state !== "running";
  $("operatingBadge").textContent = view.badge;
  $("operatingBadge").classList.toggle("production", view.production);
  $("nextAction").textContent = view.nextStep;
  $("nextAction").title = view.nextStep;

  const fileMissing = $("sourceKind").value === "file" && !$("sourcePath").value;
  $("openSource").hidden = state !== "none";
  $("openSource").disabled = session.commandPending || !!s?.busy || view.connecting || fileMissing;
  $("captureResume").hidden = !["ready", "paused"].includes(state);
  $("captureResume").textContent =
    state === "paused" ? "Übernehmen & Erfassung fortsetzen" : "Erfassung starten";
  $("capturePause").hidden = state !== "running";
  $("editRegions").hidden = state !== "running";
  $("returnSession").hidden = !s?.connected || session.view;
  $("disconnectSource").hidden = !s?.source_open && !s?.connected;
  $("sourceChangeHint").hidden = !s?.connected;

  // An open source cannot be changed; close it first.
  const sourceLocked = !!s?.connected;
  const sourceControls =
    "#sourceChooser input:not([readonly]),#sourceChooser select,#files button,#browse,#up";
  for (const control of document.querySelectorAll(sourceControls)) control.disabled = sourceLocked;
  if (sourceLocked) $("sourceKind").value = s.source.kind;

  // Persisted geometry is meaningful only on an open source.
  $("overlay").toggleAttribute("hidden", !s?.connected);
  $("regionPanel").hidden = state === "none";
  $("regionLocked").hidden = state !== "running";
  $("regionEditor").hidden = state === "running";
  $("resetSetup").hidden = state === "none";
  $("directionPanel").hidden = state === "none";
  $("filePicker").hidden = $("sourceKind").value !== "file";
  $("rtspField").hidden = $("sourceKind").value !== "rtsp";

  const sessionShowsFile = session.view && s?.source.kind !== "file";
  $("mediaOptions").hidden = media.video?.status !== "video" || sessionShowsFile;
  const frameSrc = $("frame").src;
  const pictureShown =
    !!media.video || frameSrc.startsWith("blob:") || frameSrc.startsWith("data:image/jpeg");
  $("emptyVideo").hidden = (s?.connected || !session.view) && pictureShown;

  if (previousState !== state) {
    $("sourceChooser").open = state === "none";
    note(NEXT_STEP[state]);
  }
  $("sourceSummary").textContent = view.sourceSummary;
  fitStage();
}

/** Show the session's live picture with its person boxes. */
async function showSessionPicture(packet, epoch) {
  if (!packet.image) {
    showTracks([]);
    $("overlayStatus").textContent = packet.error || "Warte auf Quellbild";
    return;
  }
  media.video = {
    ...(media.video || {}),
    width: packet.width,
    height: packet.height,
    status: "video",
  };
  if (packet.source.kind === "file") {
    $("sourcePath").value = packet.source.value;
    media.video.duration = packet.source.duration;
    media.video.fps = packet.source.fps;
    $("videoSeek").max = media.video.duration;
  }
  $("player").hidden = true;
  $("frame").hidden = false;
  const key = `${packet.connection_id}/${packet.image_time}/${packet.image_run_id}`;
  if (key !== session.imageKey) {
    $("frame").src = "data:image/jpeg;base64," + packet.image;
    await $("frame").decode();
    if (epoch !== session.epoch) return;
    session.imageKey = key;
  }
  timeDisplay(packet.image_position ?? packet.image_time);
  $("imageTime").textContent += ` · Medienzeit ${packet.image_time.toFixed(2)} s`;
  showTracks(packet.tracks || []);
  $("overlayStatus").textContent = liveOverlayStatus(packet);
}

function showServiceUnavailable(error) {
  $("sessionStatus").textContent = `Erfassungssteuerung nicht verfügbar: ${error.message}`;
  for (const id of [
    "openSource",
    "captureResume",
    "capturePause",
    "editRegions",
    "disconnectSource",
  ]) {
    $(id).disabled = true;
  }
  $("workflowState").textContent = "Dienst nicht erreichbar";
  $("nextAction").textContent = "Verbindung wird erneut geprüft. Keine Aktion wurde freigegeben.";
}

// ---------------------------------------------------------------- polling

/** Fetch the session (4×/s while the live picture is shown, else 1×/s). */
async function pollSession() {
  const epoch = session.epoch;
  try {
    const packet = await api(session.view ? "view" : "session");
    // A command or view change since the request makes this answer stale.
    if (epoch !== session.epoch || session.commandPending) return;
    receiveSession(packet);
    document.dispatchEvent(new CustomEvent("capture-observations", { detail: packet }));
    if (session.view) await showSessionPicture(packet, epoch);
  } catch (error) {
    showServiceUnavailable(error);
  } finally {
    setTimeout(pollSession, session.view ? 250 : 1000);
  }
}

// ---------------------------------------------------------------- source and acquisition commands

async function openSession(restore) {
  const kind = $("sourceKind").value;
  const source =
    kind === "file"
      ? { kind, path: $("sourcePath").value, start: Number($("previewTime").value) }
      : { kind, url: $("rtspUrl").value };
  const response = await api("source", source);
  if (restore) useConfig(neutralConfig());
  if (kind === "file" && media.video) $("videoSeek").max = media.video.duration;
  setSessionView(true);
  receiveSession(response);
  $("operationMode").value = "test";
  return response;
}

/**
 * Run one acquisition command at a time. Poll answers that arrive meanwhile
 * are ignored (epoch), so they cannot show the state from before the command.
 */
async function acquisitionCommand(action) {
  if (session.commandPending) return;
  session.commandPending = true;
  ++session.epoch;
  renderSession();
  try {
    await action();
  } finally {
    session.commandPending = false;
    ++session.epoch;
    renderSession();
  }
}

async function pauseAcquisition(edit) {
  await acquisitionCommand(async () => {
    const response = await api("acquisition/pause", {});
    if (response.capture_enabled)
      throw Error("Erfassungspause wurde nicht bestätigt. Bitte erneut versuchen.");
    setSessionView(true);
    receiveSession(response);
    $("operationMode").value = response.mode;
    if (edit) useConfig(structuredClone(response.active), { keepSelection: true });
    note(
      "Erfassung pausiert. Bild läuft weiter. Bereich bearbeiten, dann „Übernehmen & Erfassung fortsetzen“.",
    );
  });
  if (edit) {
    $("setupPanel").scrollTop = $("regionPanel").offsetTop - $("setupPanel").offsetTop;
    $("newArea").focus({ preventScroll: true });
  }
}

$("sourceKind").onchange = () => {
  $("rtspField").hidden = $("sourceKind").value !== "rtsp";
  $("operationMode").value = "test";
  renderWorkflow();
};

$("openSource").onclick = safely(() => openSession(true));

$("captureResume").onclick = safely(() =>
  acquisitionCommand(async () => {
    if (editor.draft.length) throw Error("Zuerst das angefangene Polygon abschließen.");
    const config = structuredClone(editor.config);
    const mode = $("operationMode").value;
    if (!session.state?.connected) await openSession(false);
    const response = await api("acquisition/resume", { config, mode });
    setSessionView(true);
    receiveSession(response);
    $("operationMode").value = mode;
    note(
      "Einstellungen übernommen. Neuer Erfassungsabschnitt; Ergebnisse erscheinen automatisch im Bild.",
    );
  }),
);

$("capturePause").onclick = safely(() => pauseAcquisition(false));
$("editRegions").onclick = safely(() => pauseAcquisition(true));

$("resetSetup").onclick = safely(async () => {
  const question =
    "Laufende Erfassung beenden und neu einrichten? Bisherige Ergebnisse bleiben erhalten.";
  if (session.state?.capture_enabled && !window.confirm(question)) return;
  await acquisitionCommand(async () => {
    const response = await api("acquisition/reset", {});
    setSessionView(true);
    receiveSession(response);
    $("operationMode").value = "test";
    useConfig(neutralConfig());
    note(
      "Neu eingerichtet: gesamtes Bild, alle Richtungen, Testmodus. Quelle und Videoposition bleiben erhalten.",
    );
  });
});

$("disconnectSource").onclick = safely(async () => {
  ++session.epoch;
  receiveSession(await api("disconnect", {}));
  showTracks([]);
  note("Quelle geschlossen. Bisherige Abschnitte bleiben erhalten.");
});

$("returnSession").onclick = () => {
  if (session.state) useConfig(structuredClone(session.state.active));
  setSessionView(true);
};

$("openDiagnostics").onclick = () => $("diagnosticDialog").showModal();
$("closeDiagnostics").onclick = () => $("diagnosticDialog").close();

// ---------------------------------------------------------------- start

// Join an already running interactive source without changing its mode or configuration.
(async () => {
  try {
    const s = await api("session");
    receiveSession(s);
    if (s.source_open && !s.busy) {
      $("sourceKind").value = s.source.kind;
      $("rtspField").hidden = s.source.kind !== "rtsp";
      $("operationMode").value = s.mode;
      useConfig(structuredClone(s.active));
      setSessionView(true);
    }
  } catch {
    // pollSession() reports an unreachable service.
  }
  pollSession();
})();

startStage({
  page: "monitor",
  canEdit,
  lockedHint: "Zum Bearbeiten eine Quelle öffnen und die Erfassung pausieren.",
  render: renderSession,
  beforeSelect() {
    setSessionView(false);
    $("sourceKind").value = "file";
    $("rtspField").hidden = true;
    $("operationMode").value = "test";
  },
  // Before a source is open the file is only a preview; overlays come from the session.
  mediaMoved() {
    if (session.view) return;
    $("overlayStatus").textContent = "Vorschau · Quelle öffnen, um die Erfassung einzurichten.";
    if (media.tracks.length) showTracks([]);
  },
  remote: () => session.view,
  async remoteMedia(change) {
    if (change.seek !== undefined) {
      ++session.epoch;
      showTracks([]);
    }
    const body = change.toggle ? { paused: !session.state?.media_paused } : change;
    session.state = await api("media", body);
  },
});

// ---------------------------------------------------------------- 2. observations and diagnostics

/* A read-only view of the existing event log, track snapshots and service
   status. No recognition state is inferred here. The closure keeps this
   state private; it reads the capture session only through session.state. */
(() => {
  "use strict";

  const MAX_HISTORY = 100000; // bound of every browser-side collection
  const PAGE_SIZE = 50;
  const RECENT_STEP = 30;

  const state = {
    cursor: null, // event API cursor of the next poll
    epoch: null, // service instance the cursor belongs to
    sequence: 0, // last accepted event sequence
    history: [], // accepted events with their title, oldest first
    leaders: new Map(), // last BIB leader/status per [epoch, run, track], to detect corrections
    page: 0, // shown history page
    latest: null, // last service status
    notices: new Set(), // explanations of gaps and restarts, shown above the history
    trackSnapshots: new Map(), // track rows of /tracks per [run, track]
    relevance: new Map(), // capture relevance per [run, track, media ms]
    unrestrictedRuns: new Map(), // runs without enabled areas -> their config version
    runContexts: new Map(), // run descriptions of /runs per run id
    reviewFrames: new Map(), // received analysis pictures per [run, media ms], for BIB review
    recentLimit: RECENT_STEP, // entries shown in the recent-observations list
  };
  let reviewRequest = 0; // number of the current BIB review request; older ones are dropped

  const sessionEl = (id) => document.getElementById("session-" + id);
  const CONNECTION_TEXTS = {
    starting: "Warte auf Stream",
    unreachable: "Warte auf Stream",
    disconnected: "Stream unterbrochen · Warte auf Stream",
    connected: "Quelle verbunden",
  };
  const trackKey = (run, id) => JSON.stringify([run, id]);
  const frameKey = (run, mediaTime) => JSON.stringify([run, Math.round(mediaTime * 1000)]);

  /** Drop the oldest entries of a map until it holds at most `limit`. */
  function trimOldest(map, limit = MAX_HISTORY) {
    while (map.size > limit) map.delete(map.keys().next().value);
  }

  /** Run of the current or last capture section, or null before the first one. */
  const currentRun = () => (session.state?.config_version ? session.state.run_id : null);

  // ---------------------------------------------------------------- data access

  /** GET from the observation API (8 s timeout, never cached). */
  async function get(path) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 8000);
    try {
      const url = path.replace("/api/v1/", "/api/v1/capture/observe/");
      const response = await fetch(url, { cache: "no-store", signal: controller.signal });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      return await response.json();
    } finally {
      clearTimeout(timer);
    }
  }

  /** Read new events, at most ten pages per turn so a burst cannot block the page. */
  async function pollEvents() {
    for (let page = 0; page < 10; page++) {
      const since = state.cursor ? `&since=${encodeURIComponent(state.cursor)}` : "";
      const packet = await get(`/api/v1/events?limit=1000${since}`);
      accept(packet);
      if (!packet.more) break;
    }
  }

  async function pollTrackSnapshots() {
    const run = currentRun();
    if (!run) return;
    if (!state.runContexts.has(run)) {
      const runs = await get("/api/v1/runs");
      const context = runs.runs.find((row) => row.run_id === run);
      if (context) state.runContexts.set(run, context);
      trimOldest(state.runContexts);
    }
    const context = state.runContexts.get(run);
    // During resume/source changes the session can briefly retain the old run ID.
    const current = session.state;
    if (
      !context ||
      context.source_id !== current?.source.id ||
      context.config_version !== current?.config_version
    ) {
      return;
    }
    if (
      Array.isArray(current.active?.areas) &&
      !current.active.areas.some((area) => area.enabled)
    ) {
      state.unrestrictedRuns.set(run, context.config_version);
    }
    trimOldest(state.unrestrictedRuns);
    const packet = await get(`/api/v1/tracks?run_id=${encodeURIComponent(run)}`);
    if (session.state?.run_id !== run) return;
    for (const row of packet.tracks) {
      if (row.run_id !== run) continue;
      state.trackSnapshots.set(trackKey(run, row.track_id), row);
      rememberRelevance(run, row.track_id, row.capture);
    }
    trimOldest(state.trackSnapshots);
  }

  // ---------------------------------------------------------------- state updates

  function notice(text) {
    state.notices.add(text);
    sessionEl("history-notice").hidden = false;
    sessionEl("history-notice").textContent = [...state.notices].join(" · ");
  }

  /** Take over one page of events; restarts and gaps are reported, never hidden. */
  function accept(packet) {
    if (state.epoch && packet.epoch !== state.epoch) {
      notice(
        "Dienst neu gestartet. Frühere Browserbeobachtungen bleiben erhalten; neuer Ereignis-Cursor.",
      );
      for (const map of [
        state.leaders,
        state.trackSnapshots,
        state.relevance,
        state.unrestrictedRuns,
        state.runContexts,
        state.reviewFrames,
      ]) {
        map.clear();
      }
    }
    if (packet.gap || ((!state.cursor || packet.reset) && packet.oldest_sequence > 1)) {
      notice(
        "Historienlücke: ältere Ereignisse sind nicht mehr in der API. Vollständige Laufdaten liegen in events.jsonl.",
      );
      state.leaders.clear();
    }
    if (packet.epoch !== state.epoch) state.sequence = 0;
    state.epoch = packet.epoch;
    for (const event of packet.events) {
      if (event.sequence <= state.sequence) continue;
      state.sequence = event.sequence;
      if (HISTORY_EVENTS.includes(event.type)) addToHistory(event, packet.epoch);
    }
    if (state.history.length > MAX_HISTORY) {
      state.history.splice(0, state.history.length - MAX_HISTORY);
      notice(
        `Browserhistorie auf ${MAX_HISTORY} Einträge begrenzt. Frühere Meldungen liegen in den Laufdaten.`,
      );
    }
    state.cursor = packet.next;
  }

  function addToHistory(event, epoch) {
    const key = JSON.stringify([epoch, event.run_id, event.track_id]);
    if (event.type === "track_identity_reset") state.leaders.delete(key);
    const title = eventTitle(event, state.leaders.get(key));
    if (event.type === "bib_candidates_changed") {
      state.leaders.set(key, { leader: event.leader, status: event.status });
      trimOldest(state.leaders);
    }
    state.history.push({ ...event, epoch, title });
  }

  // This projection never changes API events or recognition decisions. Capture decisions
  // may only classify the same media instant.
  function rememberRelevance(run, id, decision) {
    if (!run || !Number.isFinite(decision?.media_time)) return;
    state.relevance.set(relevanceKey(run, id, decision.media_time), decision.relevance);
    trimOldest(state.relevance);
  }

  /** Keep received analysis pictures (at most 32 or 16 MiB) for the BIB review. */
  function rememberReviewFrame(packet) {
    state.reviewFrames.set(frameKey(packet.image_run_id, packet.image_time), {
      image: packet.image,
      tracks: packet.tracks,
    });
    // Reuse received analysis pictures; do not start another decoder or inference.
    let bytes = [...state.reviewFrames.values()].reduce(
      (sum, frame) => sum + frame.image.length,
      0,
    );
    while (state.reviewFrames.size > 32 || bytes > 16 * 1024 * 1024) {
      const oldest = state.reviewFrames.keys().next().value;
      bytes -= state.reviewFrames.get(oldest).image.length;
      state.reviewFrames.delete(oldest);
    }
  }

  // Every session packet of part 1 passes through here.
  document.addEventListener("capture-observations", ({ detail: packet }) => {
    if (packet.image_kind === "analysis" && packet.image && Number.isFinite(packet.image_time)) {
      rememberReviewFrame(packet);
    }
    for (const row of packet.tracks || [])
      rememberRelevance(packet.image_run_id, row.track_id, row.decision);
  });

  // ---------------------------------------------------------------- service status

  /** Label/value pairs as a definition list. */
  function renderValues(element, rows) {
    const fragment = document.createDocumentFragment();
    for (const [label, text] of rows) {
      const cell = el("div", undefined, fragment);
      if (label === "RTSP-Quelladresse") cell.className = "address";
      if (label === "Letzte Verbindung (UTC)") cell.className = "connection-time";
      el("dt", label, cell);
      el("dd", text, cell);
    }
    element.replaceChildren(fragment);
  }

  function renderConfiguration(status) {
    const source = status.source;
    const { address, protocol } = displayAddress(source);
    sessionEl("config-summary").textContent =
      `Wirksame Konfiguration · ${status.profile || "kein Profil"} · ${source.stream || source.id}`;
    renderValues(sessionEl("configuration"), [
      ["Aktives Profil", status.profile || "Kein Profil (direkte Quelle)"],
      ["Quellstream", source.stream || "—"],
      ["RTSP-Quelladresse", address],
      ["Server / Port", `${source.server || "—"} : ${source.port || "—"}`],
      ["Transport", `${protocol} über ${(source.rtsp_transport || "—").toUpperCase()}`],
      ["Verbindungsstatus", CONNECTION_TEXTS[source.state] || source.state],
      ["Letzte Verbindung (UTC)", source.last_connected_at || "Noch keine Verbindung"],
      ["Race-Vision-Version", status.version || "—"],
    ]);
  }

  function renderResources(status) {
    const resources = status.resources;
    const stale = !resources || Date.parse(status.now) / 1000 - resources.sampled_at > 5;
    if (stale) {
      sessionEl("resources").textContent =
        "Auslastung noch nicht verfügbar oder Messwerte veraltet.";
      return;
    }
    const { host, process } = resources;
    const rows = [
      ["Rechner CPU", formatNumber(host.cpu_percent, " %")],
      [
        "Rechner RAM",
        `${formatMemory(host.memory_used_bytes)} / ${formatMemory(host.memory_total_bytes)} · ${formatNumber(host.memory_percent, " %")}`,
      ],
      ["Race Vision CPU", formatNumber(process.cpu_percent, " %")],
      [
        "Race Vision RAM",
        `${formatMemory(process.memory_rss_bytes)} · ${formatNumber(process.memory_percent, " %")}`,
      ],
    ];
    if (Number.isFinite(host.cpu_temperature_c))
      rows.push(["CPU-Temperatur", formatNumber(host.cpu_temperature_c, " °C")]);
    renderValues(sessionEl("resources"), rows);
  }

  function renderStatus(status) {
    state.latest = status;
    const source = status.source;
    // A retained telemetry row from an ended run is not current throughput.
    const telemetry =
      source.connected && status.telemetry?.run_id === source.run_id ? status.telemetry : null;
    const jobs = telemetry?.jobs;
    sessionEl("version").textContent = `v${status.version}`;
    sessionEl("connection").textContent =
      `${CONNECTION_TEXTS[source.state] || source.state} · ${source.id}`;
    sessionEl("source-error").hidden = !source.error;
    sessionEl("source-error").textContent = source.error || "";
    renderConfiguration(status);
    renderResources(status);
    renderValues(sessionEl("metrics"), [
      ["Analyse", formatNumber(telemetry?.analysis?.fps, " Bilder/s")],
      ["Quelle", formatNumber(telemetry?.source?.fps_received, " Bilder/s")],
      ["Analyseabstand", formatNumber(telemetry?.analysis?.lag_s, " s")],
      ["OCR-Rückstand", formatNumber(jobs?.oldest_pending_s, " s")],
      ["Wartende Aufträge", pendingJobCount(jobs)],
      ["Neuverbindungen", String(source.reconnects)],
      ["Letzter Frame (UTC)", source.last_frame_at || "—"],
      ["Abschnitt", source.run_id || "Noch kein Abschnitt"],
      [
        "RTSP-Monitor",
        status.monitoring.enabled ? status.monitoring.state || "startet" : "ausgeschaltet",
      ],
    ]);
    const capturing = session.state?.capture_enabled && session.state?.connected;
    renderValues(document.getElementById("essentialStatus"), [
      ["Analyse", capturing ? formatNumber(telemetry?.analysis?.fps, " Bilder/s") : "pausiert"],
      ["OCR wartet", pendingJobCount(jobs)],
    ]);
  }

  // ---------------------------------------------------------------- recent observations

  function renderRecent() {
    const list = document.getElementById("recentObservations");
    const run = currentRun();
    const rows = run
      ? projectRecentTracks(run, {
          history: state.history,
          snapshots: state.trackSnapshots,
          runContexts: state.runContexts,
          relevance: state.relevance,
          unrestrictedRuns: state.unrestrictedRuns,
          epoch: state.epoch,
          sourceId: session.state?.source.id,
          mode: session.state?.mode,
        })
      : [];
    const filtered = filterRecent(
      rows,
      document.getElementById("bibFilter").value,
      document.getElementById("relevantOnly").checked,
    );
    // Keep opened diagnosis sections open across the refresh.
    const expanded = new Set(
      [...list.querySelectorAll("li")]
        .filter((item) => item.querySelector("details[open]"))
        .map((item) => item.dataset.trackId),
    );
    const fragment = document.createDocumentFragment();
    for (const row of filtered.slice(0, state.recentLimit)) {
      fragment.append(recentItem(run, row, expanded.has(String(row.track_id))));
    }
    const scrollTop = list.scrollTop;
    list.replaceChildren(fragment);
    if (!filtered.length) {
      list.textContent =
        "Keine Tracks für diese Filter. „Alle“ und ohne Relevanzfilter zeigen auch unklare Beobachtungen.";
    }
    list.scrollTop = scrollTop;

    document.getElementById("recentMore").hidden = filtered.length <= state.recentLimit;
    const scope =
      session.state?.connected && session.state?.capture_enabled
        ? "Aktueller"
        : "Historie · letzter";
    document.getElementById("recentScope").textContent = run
      ? `${scope} Abschnitt ${run.slice(0, 8)}`
      : "Noch keine Erfassung.";
    const unknown = rows.filter((row) => !row.relevance || row.relevance === "unclear").length;
    const unknownText = unknown ? ` · ${unknown} mit unklarer/fehlender Relevanz` : "";
    document.getElementById("recentFilterInfo").textContent =
      `${Math.min(filtered.length, state.recentLimit)} von ${filtered.length} passenden Tracks · ` +
      `${rows.length} insgesamt${unknownText}`;
  }

  /** One entry of the recent-observations list. */
  function recentItem(run, row, expanded) {
    const text = recentRowText(row);
    const item = el("li");
    item.dataset.trackId = row.track_id;
    const title = el("strong", text.title, item);
    if (row.hasReading) {
      const inspect = el("button", text.title, undefined, "bibInspect");
      inspect.setAttribute(
        "aria-label",
        `BIB ${row.number ?? "Lesung"} von Track T${row.track_id} prüfen`,
      );
      inspect.onclick = () => inspectBib(run, row);
      title.replaceChildren(inspect);
    }
    el("small", text.detail, item);
    const diagnostic = el("details", undefined, item);
    diagnostic.open = expanded;
    el("summary", "OCR-Diagnose", diagnostic);
    el("small", text.diagnosis, diagnostic);
    if (text.reading) el("small", text.reading, item);
    return item;
  }

  for (const id of ["bibFilter", "relevantOnly"]) {
    document.getElementById(id).addEventListener("change", () => {
      state.recentLimit = RECENT_STEP;
      renderRecent();
    });
  }
  document.getElementById("recentMore").addEventListener("click", () => {
    state.recentLimit += RECENT_STEP;
    renderRecent();
  });

  // ---------------------------------------------------------------- BIB review dialog

  document.getElementById("closeBibReview").onclick = () =>
    document.getElementById("bibReview").close();
  document.getElementById("bibReview").addEventListener("close", () => {
    ++reviewRequest;
  });

  /** Open the review of a track's BIB: its original OCR readings on the original picture. */
  async function inspectBib(run, row) {
    const dialog = document.getElementById("bibReview");
    const select = document.getElementById("bibReviewReading");
    const info = document.getElementById("bibReviewInfo");
    const canvas = document.getElementById("bibReviewCanvas");
    // The source is fixed when the dialog opens; a later source change must not mix pictures.
    const source = structuredClone(session.state.source);
    const request = ++reviewRequest;
    const events = state.history.filter(
      (event) =>
        event.epoch === state.epoch &&
        event.run_id === run &&
        event.track_id === row.track_id &&
        event.media_time >= row.resetAt,
    );

    canvas.hidden = true;
    select.replaceChildren();
    info.textContent = "Lesungen werden geladen …";
    document.getElementById("bibReviewTitle").textContent =
      `BIB ${row.number ?? "—"} · Track T${row.track_id} prüfen`;
    const confirmations = events.filter((event) => event.type === "bib_plausible");
    document.getElementById("bibReviewState").textContent = bibReviewState(row, confirmations);
    if (!dialog.open) dialog.showModal();

    const readings = await originalReadings(run, row, events);
    if (request !== reviewRequest || !dialog.open) return;
    if (!readings.length) {
      info.textContent =
        "Keine ursprüngliche OCR-Lesung mehr abrufbar. Historie/Export bzw. gespeicherte Laufdaten prüfen.";
      return;
    }
    for (const [index, reading] of readings.entries()) {
      const label = `${reading.number} · Bild ${formatNumber(reading.media_time, " s")} · OCR ${formatNumber(reading.score)}`;
      el("option", label, select).value = index;
    }
    // Start with the latest reading of the shown number.
    const matching = readings.findLastIndex((reading) => reading.number === row.number);
    select.value = String(matching < 0 ? readings.length - 1 : matching);
    select.onchange = () => showReading(run, row, source, readings[Number(select.value)]);
    await select.onchange();
  }

  /** OCR readings of the track since its last identity reset: from the history, else from the track API. */
  async function originalReadings(run, row, events) {
    const readings = events.filter((event) => event.type === "bib_reading");
    if (readings.length) return readings;
    try {
      const detail = await get(`/api/v1/tracks/${row.track_id}?run_id=${encodeURIComponent(run)}`);
      return (detail.readings || []).filter((reading) => reading.media_time >= row.resetAt);
    } catch {
      // An expired track is explicit in the dialog, never replaced by current evidence.
      return [];
    }
  }

  /**
   * Picture for a reading: a received analysis picture, else the original file at
   * the OCR time. A live RTSP source cannot be rewound. Box coordinates refer to
   * `width` × `height` source pixels.
   */
  async function evidencePicture(run, source, reading) {
    const cached = state.reviewFrames.get(frameKey(run, reading.media_time));
    if (cached) return { url: "data:image/jpeg;base64," + cached.image, cached };
    if (source.kind !== "file") {
      throw Error(
        "Kein gespeichertes Analysebild dieses RTSP-Zeitpunkts vorhanden. Eine Livequelle ist nicht rückspulbar; vorhandene Aufzeichnung verwenden.",
      );
    }
    const metadata = await api(`info?path=${encodeURIComponent(source.value)}`);
    const time = reading.media_time - (source.pts_offset || 0);
    if (!Number.isFinite(time) || time < 0) throw Error("Ungültiger Originalzeitpunkt.");
    const response = await fetch(
      `/api/v1/capture/frame.jpg?path=${encodeURIComponent(source.value)}&time=${time}`,
    );
    if (!response.ok) throw Error("Originalbild nicht abrufbar (Datei fehlt oder Bildlücke).");
    return {
      url: URL.createObjectURL(await response.blob()),
      objectUrl: true,
      width: metadata.width,
      height: metadata.height,
    };
  }

  async function showReading(run, row, source, reading) {
    const dialog = document.getElementById("bibReview");
    const info = document.getElementById("bibReviewInfo");
    const canvas = document.getElementById("bibReviewCanvas");
    const token = ++reviewRequest;
    canvas.hidden = true;
    info.textContent = "Originalbild wird geladen …";
    let evidence = null;
    try {
      evidence = await evidencePicture(run, source, reading);
      const picture = new Image();
      picture.src = evidence.url;
      await picture.decode();
      if (token !== reviewRequest || !dialog.open) return;
      const person = evidence.cached?.tracks?.find((track) => track.track_id === row.track_id);
      drawEvidence(canvas, picture, evidence, [
        person && [person.bbox, "#5beba8", `T${row.track_id}`],
        [reading.region, "#ffb64d", `OCR ${reading.number} → T${row.track_id}`],
      ]);
      canvas.hidden = false;
      const pictureText = evidence.cached
        ? "Empfangenes Analysebild."
        : "Originaldatei am OCR-Zeitpunkt (Seek, nicht garantiert bildgenau).";
      const personText = person
        ? "Personenbox dieses Bilds markiert."
        : "Keine historische Personenbox verfügbar; nur dokumentierte OCR-Fläche markiert, sofern vorhanden.";
      info.textContent =
        `Original-Lesung ${reading.number} · Bild ${formatNumber(reading.media_time, " s")} · ` +
        `bekannt ${formatNumber(reading.known_at, " s")} · Zuordnung ${reading.reason || "nicht dokumentiert"}. ` +
        `${pictureText} ${personText}`;
    } catch (error) {
      if (token === reviewRequest) info.textContent = error.message;
    } finally {
      if (evidence?.objectUrl) URL.revokeObjectURL(evidence.url);
    }
  }

  /** Draw the picture and labelled boxes ([bbox, color, label] or empty entries). */
  function drawEvidence(canvas, picture, evidence, boxes) {
    canvas.width = picture.naturalWidth;
    canvas.height = picture.naturalHeight;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(picture, 0, 0);
    // File previews are scaled to 1280 px; evidence coordinates refer to source pixels.
    const width = evidence.cached ? picture.naturalWidth : evidence.width || picture.naturalWidth;
    const height = evidence.cached
      ? picture.naturalHeight
      : evidence.height || picture.naturalHeight;
    const scaleX = canvas.width / width;
    const scaleY = canvas.height / height;
    for (const box of boxes) {
      if (!box) continue;
      const [bbox, color, label] = box;
      if (!Array.isArray(bbox) || bbox.length !== 4 || !bbox.every(Number.isFinite)) continue;
      const [x1, y1, x2, y2] = bbox;
      ctx.strokeStyle = color;
      ctx.fillStyle = color;
      ctx.lineWidth = 3;
      ctx.font = "18px sans-serif";
      ctx.strokeRect(x1 * scaleX, y1 * scaleY, (x2 - x1) * scaleX, (y2 - y1) * scaleY);
      ctx.fillText(label, x1 * scaleX, Math.max(20, y1 * scaleY - 5));
    }
  }

  // ---------------------------------------------------------------- observation history

  function renderHistory() {
    const list = sessionEl("observations");
    const scrollTop = list.scrollTop;
    const history = state.history.filter((row) => row.source_id === state.latest?.source.id);
    const total = history.length;
    const lastPage = Math.max(0, Math.ceil(total / PAGE_SIZE) - 1);
    const follow = sessionEl("follow").checked;
    state.page = follow ? lastPage : Math.min(state.page, lastPage);
    const first = state.page * PAGE_SIZE;
    sessionEl("previous").disabled = state.page === 0;
    sessionEl("next").disabled = state.page >= lastPage;
    sessionEl("page-count").textContent = total
      ? `${first + 1}–${Math.min(first + PAGE_SIZE, total)} von ${total}`
      : "0 Beobachtungen";
    if (!total) {
      list.textContent = "Noch keine BIB-Beobachtungen für diese Quelle.";
      return;
    }
    const fragment = document.createDocumentFragment();
    for (const row of history.slice(first, first + PAGE_SIZE)) {
      const item = el("li", undefined, fragment, row.type);
      el("strong", row.title, item);
      for (const line of historyLines(row)) el("small", line, item);
    }
    list.replaceChildren(fragment);
    list.scrollTop = follow ? list.scrollHeight : scrollTop;
  }

  sessionEl("previous").addEventListener("click", () => {
    sessionEl("follow").checked = false;
    state.page--;
    renderHistory();
  });
  sessionEl("next").addEventListener("click", () => {
    sessionEl("follow").checked = false;
    state.page++;
    renderHistory();
  });
  sessionEl("follow").addEventListener("change", renderHistory);
  sessionEl("export").addEventListener("click", () => {
    const json = JSON.stringify(observationExport(state), null, 2);
    const url = URL.createObjectURL(new Blob([json], { type: "application/json" }));
    const link = el("a");
    link.href = url;
    link.download = "race-vision-beobachtungen.json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });

  // ---------------------------------------------------------------- polling

  /** Status, track snapshots and events once a second; each part fails on its own. */
  async function poll() {
    try {
      renderStatus(await get("/api/v1/status"));
    } catch {
      sessionEl("connection").textContent = "Dienst nicht erreichbar · erneuter Versuch folgt";
      sessionEl("resources").textContent = "Keine aktuellen Messwerte · Dienst nicht erreichbar";
      sessionEl("metrics").textContent = "Keine aktuelle Analysetelemetrie";
    }
    try {
      await pollTrackSnapshots();
    } catch {
      notice(
        "Trackdetails vorübergehend nicht erreichbar; fehlende Relevanz wird nicht geschätzt.",
      );
    }
    try {
      await pollEvents();
      sessionEl("event-error").hidden = true;
      renderHistory();
      renderRecent();
    } catch {
      sessionEl("event-error").hidden = false;
      sessionEl("event-error").textContent =
        "Ereignisse vorübergehend nicht erreichbar. Der nächste Abruf setzt am letzten Cursor fort.";
    }
    setTimeout(poll, 1000);
  }

  poll();
})();
