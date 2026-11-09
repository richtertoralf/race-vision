"use strict";
// Capture page (/monitor): interactive source, acquisition and observations. Stage and editor: stage.js.
let sessionView = false,
  sessionState = null,
  sessionEpoch = 0,
  sessionImageKey = "",
  sessionAvailable = false,
  sessionCommandPending = false;
function setSessionView(enabled) {
  sessionView = enabled;
  ++sessionEpoch;
  sessionImageKey = "";
  if (enabled) releasePlayer();
  if (enabled || overlayTracks.length) {
    overlayTracks = [];
    draw();
  }
  renderWorkflow();
}
function showSessionStatus(s) {
  sessionState = s;
  if (s.connected && s.capture_enabled) $("operationMode").value = s.mode;
  if (
    sessionView &&
    s.capture_enabled &&
    s.connected &&
    JSON.stringify(config) !== JSON.stringify(s.active)
  ) {
    config = structuredClone(s.active);
    selected = config.areas[0]?.id;
    sync();
  }
  const state = s.pending_source
    ? "Quelle wird geöffnet"
    : !s.connected
      ? "Quelle getrennt"
      : s.capture_enabled
        ? "Erfassung aktiv"
        : "Erfassung pausiert · Bild läuft weiter";
  $("sessionStatus").textContent =
    `${state} · ${s.mode === "test" ? "TEST – keine Consumer-Freigabe" : "PRODUKTIV"} · ${s.source.kind === "file" ? "Datei" : "RTSP"}: ${s.source.value}${s.config_version ? " · Regeln " + s.config_version.slice(0, 8) : ""}${s.error ? " · " + s.error : ""}`;
  $("captureResume").disabled =
    sessionCommandPending || s.busy || (!s.pending_source && s.connected && s.capture_enabled);
  $("capturePause").disabled =
    sessionCommandPending || s.busy || !s.connected || !s.capture_enabled;
  $("editRegions").disabled = $("capturePause").disabled;
  $("openSource").disabled = s.busy;
  $("disconnectSource").disabled = sessionCommandPending || s.busy;
  $("operationMode").disabled = sessionCommandPending || (s.connected && s.capture_enabled);
  lockEditor();
  $("resetSetup").disabled = sessionCommandPending || s.busy || !s.connected;
  if (sessionView) {
    $("playerControls").hidden = s.source.kind !== "file";
    $("playerHint").hidden = true;
    $("playPause").textContent = s.media_paused ? "Video fortsetzen" : "Video pausieren";
  }
  renderWorkflow();
}
async function openSession(restore) {
  const kind = $("sourceKind").value;
  const request =
    kind === "file"
      ? { kind, path: $("sourcePath").value, start: Number($("previewTime").value) }
      : { kind, url: $("rtspUrl").value };
  const response = await api("source", request);
  if (restore) {
    config = neutralConfig();
    selected = config.areas[0]?.id;
    sync();
  }
  if (kind === "file" && video) $("videoSeek").max = video.duration;
  setSessionView(true);
  showSessionStatus(response);
  $("operationMode").value = "test";
  return response;
}
$("sourceKind").onchange = () => {
  $("rtspField").hidden = $("sourceKind").value !== "rtsp";
  $("operationMode").value = "test";
  renderWorkflow();
};
$("openSource").onclick = safely(() => openSession(true));
// Ignore older poll responses while an acquisition command is awaiting acknowledgement.
async function acquisitionCommand(action) {
  if (sessionCommandPending) return;
  sessionCommandPending = true;
  ++sessionEpoch;
  showSessionStatus(sessionState);
  try {
    await action();
  } finally {
    sessionCommandPending = false;
    ++sessionEpoch;
    showSessionStatus(sessionState);
  }
}
$("captureResume").onclick = safely(() =>
  acquisitionCommand(async () => {
    if (draft.length) throw Error("Zuerst das angefangene Polygon abschließen.");
    const draftConfig = structuredClone(config),
      mode = $("operationMode").value;
    if (!sessionState?.connected) await openSession(false);
    const response = await api("acquisition/resume", { config: draftConfig, mode });
    setSessionView(true);
    showSessionStatus(response);
    $("operationMode").value = mode;
    note(
      "Einstellungen übernommen. Neuer Erfassungsabschnitt; Ergebnisse erscheinen automatisch im Bild.",
    );
  }),
);
async function pauseAcquisition(edit) {
  await acquisitionCommand(async () => {
    const response = await api("acquisition/pause", {});
    if (response.capture_enabled)
      throw Error("Erfassungspause wurde nicht bestätigt. Bitte erneut versuchen.");
    if (edit) {
      config = structuredClone(response.active);
      selected = config.areas.some((a) => a.id === selected) ? selected : config.areas[0]?.id;
      draft = [];
      mode = null;
      drag = null;
    }
    setSessionView(true);
    showSessionStatus(response);
    $("operationMode").value = response.mode;
    if (edit) sync();
    note(
      "Erfassung pausiert. Bild läuft weiter. Bereich bearbeiten, dann „Übernehmen & Erfassung fortsetzen“.",
    );
  });
  if (edit) {
    $("setupPanel").scrollTop = $("regionPanel").offsetTop - $("setupPanel").offsetTop;
    $("newArea").focus({ preventScroll: true });
  }
}
$("capturePause").onclick = safely(() => pauseAcquisition(false));
$("editRegions").onclick = safely(() => pauseAcquisition(true));
$("resetSetup").onclick = safely(async () => {
  if (
    sessionState?.capture_enabled &&
    !window.confirm(
      "Laufende Erfassung beenden und neu einrichten? Bisherige Ergebnisse bleiben erhalten.",
    )
  )
    return;
  await acquisitionCommand(async () => {
    const response = await api("acquisition/reset", {});
    config = neutralConfig();
    selected = null;
    vertex = null;
    mode = null;
    draft = [];
    drag = null;
    setSessionView(true);
    showSessionStatus(response);
    $("operationMode").value = "test";
    sync();
    note(
      "Neu eingerichtet: gesamtes Bild, alle Richtungen, Testmodus. Quelle und Videoposition bleiben erhalten.",
    );
  });
});
$("disconnectSource").onclick = safely(async () => {
  ++sessionEpoch;
  showSessionStatus(await api("disconnect", {}));
  overlayTracks = [];
  draw();
  note("Quelle geschlossen. Bisherige Abschnitte bleiben erhalten.");
});
$("returnSession").onclick = () => {
  if (sessionState) {
    config = structuredClone(sessionState.active);
    selected = config.areas[0]?.id;
    sync();
  }
  setSessionView(true);
};
async function sessionPoll() {
  const epoch = sessionEpoch;
  try {
    const packet = await api(sessionView ? "view" : "session");
    sessionAvailable = true;
    if (epoch !== sessionEpoch || sessionCommandPending) return;
    showSessionStatus(packet);
    document.dispatchEvent(new CustomEvent("capture-observations", { detail: packet }));
    if (sessionView && packet.image) {
      const key = `${packet.connection_id}/${packet.image_time}/${packet.image_run_id}`;
      video = { ...(video || {}), width: packet.width, height: packet.height, status: "video" };
      if (packet.source.kind === "file") {
        $("sourcePath").value = packet.source.value;
        video.duration = packet.source.duration;
        video.fps = packet.source.fps;
        $("videoSeek").max = video.duration;
      }
      $("player").hidden = true;
      $("frame").hidden = false;
      if (key !== sessionImageKey) {
        $("frame").src = "data:image/jpeg;base64," + packet.image;
        await $("frame").decode();
        if (epoch !== sessionEpoch) return;
        sessionImageKey = key;
      }
      overlayTracks = packet.tracks || [];
      timeDisplay(packet.image_position ?? packet.image_time);
      $("imageTime").textContent += ` · Medienzeit ${packet.image_time.toFixed(2)} s`;
      draw();
      $("overlayStatus").textContent = packet.capture_enabled
        ? `${packet.image_kind === "analysis" ? "Aktuelle Erkennung" : "Warte auf erstes Analysebild"} · Abschnitt ${packet.image_run_id?.slice(0, 8) || "—"} · ${overlayTracks.length} Personen · Bildrückstand ${Math.max(0, (packet.media_time || 0) - packet.image_time).toFixed(2)} s · ${packet.mode === "test" ? "Test" : "Produktiv"}`
        : packet.config_version
          ? "Erfassung pausiert · aktuelle Vorschau ohne alte Track-/BIB-Overlays"
          : "Quelle bereit · aktuelle Vorschau, Erfassung noch nicht gestartet";
    } else if (sessionView) {
      overlayTracks = [];
      draw();
      $("overlayStatus").textContent = packet.error || "Warte auf Quellbild";
    }
  } catch (e) {
    $("sessionStatus").textContent = `Erfassungssteuerung nicht verfügbar: ${e.message}`;
    for (const id of [
      "openSource",
      "captureResume",
      "capturePause",
      "editRegions",
      "disconnectSource",
    ])
      $(id).disabled = true;
    $("workflowState").textContent = "Dienst nicht erreichbar";
    $("nextAction").textContent = "Verbindung wird erneut geprüft. Keine Aktion wurde freigegeben.";
  } finally {
    setTimeout(sessionPoll, sessionView ? 250 : 1000);
  }
}
// Join an already running interactive source without changing its mode or configuration.
safely(async () => {
  try {
    const s = await api("session");
    sessionAvailable = true;
    showSessionStatus(s);
    if (s.source_open && !s.busy) {
      $("sourceKind").value = s.source.kind;
      $("rtspField").hidden = s.source.kind !== "rtsp";
      $("operationMode").value = s.mode;
      config = structuredClone(s.active);
      selected = config.areas[0]?.id;
      sync();
      setSessionView(true);
    }
  } catch {}
  sessionPoll();
})();

// Presentation is derived from the existing session; no duplicate acquisition state.
function canEdit() {
  const s = sessionState;
  return (
    !sessionCommandPending && !s?.busy && !(s?.connected && s.capture_enabled) && !!s?.connected
  );
}
function renderWorkflow() {
  const s = sessionState;
  const state = !s?.connected
    ? "none"
    : s.capture_enabled
      ? "running"
      : s.config_version
        ? "paused"
        : "ready";
  const previous = document.body.dataset.captureState;
  document.body.dataset.captureState = state;
  const connecting = !!s && (s.pending_source || (s.source_open && !s.connected && !s.error));
  const labels = {
    none: ["Keine Quelle", "Links eine Quelle auswählen und öffnen."],
    ready: [
      "Quelle bereit",
      "Bereich und Richtung einrichten, Modus wählen und Erfassung starten.",
    ],
    running: [
      "Erfassung läuft",
      "Personen und Startnummern beobachten. „Bereich bearbeiten“ pausiert die KI und öffnet den Editor.",
    ],
    paused: [
      "Erfassung pausiert",
      "Bereich bearbeiten, dann übernehmen und fortsetzen. Das Bild läuft weiter.",
    ],
  };
  $("sessionControls").dataset.operating =
    state === "running" ? (s.mode === "production" ? "production" : "test") : state;
  const operating = {
    none: "QUELLE GETRENNT",
    ready: "QUELLE BEREIT – Erfassung noch nicht gestartet",
    paused: "ERFASSUNG PAUSIERT – keine neuen Beobachtungen",
    running:
      s?.mode === "production"
        ? "LIVE / PRODUKTIV – API-Freigabe aktiv"
        : "TESTBETRIEB – keine API-Ausgabe",
  };
  $("workflowState").textContent = s?.busy
    ? "Testlauf läuft"
    : connecting
      ? "Quelle wird geöffnet …"
      : operating[state];
  $("operatingBadge").hidden = state !== "running";
  $("operatingBadge").textContent =
    s?.mode === "production" ? "PRODUKTIV" : "TEST · keine Weitergabe";
  $("operatingBadge").classList.toggle("production", s?.mode === "production");
  $("nextAction").textContent =
    s?.error && s?.source_open
      ? "Quelle nicht verfügbar. Adresse oder Datei prüfen; Einzelheiten unter Diagnose."
      : s?.busy
        ? "Fortschritt und Ergebnisse unter Testlauf-Vergleich."
        : labels[state][1];
  $("nextAction").title = $("nextAction").textContent;
  $("openSource").hidden = state !== "none";
  $("openSource").disabled =
    sessionCommandPending ||
    !!s?.busy ||
    connecting ||
    ($("sourceKind").value === "file" && !$("sourcePath").value);
  $("captureResume").hidden = !["ready", "paused"].includes(state);
  $("captureResume").textContent =
    state === "paused" ? "Übernehmen & Erfassung fortsetzen" : "Erfassung starten";
  $("capturePause").hidden = state !== "running";
  $("editRegions").hidden = state !== "running";
  $("returnSession").hidden = !s?.connected || sessionView;
  $("disconnectSource").hidden = !s?.source_open && !s?.connected;
  $("sourceChangeHint").hidden = !s?.connected;
  const sourceLocked = !!s?.connected;
  for (const control of document.querySelectorAll(
    "#sourceChooser input:not([readonly]),#sourceChooser select,#files button,#browse,#up",
  ))
    control.disabled = sourceLocked;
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
  $("mediaOptions").hidden =
    !(video?.status === "video") || (sessionView && s?.source.kind !== "file");
  $("emptyVideo").hidden =
    (s?.connected || !sessionView) &&
    (!!video || $("frame").src.startsWith("blob:") || $("frame").src.startsWith("data:image/jpeg"));
  if (previous !== state) {
    $("sourceChooser").open = state === "none";
    note(labels[state][1]);
  }
  $("sourceSummary").textContent = s?.connected
    ? `${s.source.kind === "file" ? s.source.value.split("/").pop() : "RTSP-Kamera"} · Quelle ändern`
    : "Quelle auswählen";
  fitStage();
}
$("openDiagnostics").onclick = () => $("diagnosticDialog").showModal();
$("closeDiagnostics").onclick = () => $("diagnosticDialog").close();
startStage({
  page: "monitor",
  canEdit,
  lockedHint: "Zum Bearbeiten eine Quelle öffnen und die Erfassung pausieren.",
  render() {
    if (sessionState) showSessionStatus(sessionState);
    else renderWorkflow();
  },
  beforeSelect() {
    setSessionView(false);
    $("sourceKind").value = "file";
    $("rtspField").hidden = true;
    $("operationMode").value = "test";
  },
  // Before a source is open the file is only a preview; overlays come from the session.
  mediaMoved() {
    if (sessionView) return;
    $("overlayStatus").textContent = "Vorschau · Quelle öffnen, um die Erfassung einzurichten.";
    if (overlayTracks.length) {
      overlayTracks = [];
      draw();
    }
  },
  remote: () => sessionView,
  async remoteMedia(change) {
    if (change.seek !== undefined) {
      ++sessionEpoch;
      overlayTracks = [];
      draw();
    }
    sessionState = await api(
      "media",
      change.toggle ? { paused: !sessionState?.media_paused } : change,
    );
  },
});

(() => {
  "use strict";

  // A read-only view of the existing event log. No recognition state is inferred here.
  const prefix = "session-";
  const MAX_HISTORY = 100000;
  const PAGE_SIZE = 50;
  const state = {
    cursor: null,
    epoch: null,
    sequence: 0,
    history: [],
    leaders: new Map(),
    page: 0,
    latest: null,
    notices: new Set(),
    trackSnapshots: new Map(),
    relevance: new Map(),
    unrestrictedRuns: new Map(),
    runContexts: new Map(),
    reviewFrames: new Map(),
    recentLimit: 30,
  };
  const sessionEl = (id) => document.getElementById(prefix + id);
  const value = (number, suffix = "") =>
    Number.isFinite(number) ? `${number.toFixed(2)}${suffix}` : "—";
  const messages = {
    starting: "Warte auf Stream",
    unreachable: "Warte auf Stream",
    disconnected: "Stream unterbrochen · Warte auf Stream",
    connected: "Quelle verbunden",
  };
  const memory = (bytes) =>
    Number.isFinite(bytes) ? `${(bytes / 1024 ** 3).toFixed(2)} GiB` : "—";

  function renderValues(id, rows) {
    const fragment = document.createDocumentFragment();
    for (const [label, text] of rows) {
      const cell = document.createElement("div");
      if (label === "RTSP-Quelladresse") cell.className = "address";
      if (label === "Letzte Verbindung (UTC)") cell.className = "connection-time";
      const dt = document.createElement("dt"),
        dd = document.createElement("dd");
      dt.textContent = label;
      dd.textContent = text;
      cell.append(dt, dd);
      fragment.appendChild(cell);
    }
    sessionEl(id).replaceChildren(fragment);
  }

  function renderConfiguration(status) {
    const source = status.source;
    // The API already masks passwords. Also hide the username in the operator display.
    let address = source.url || "—",
      protocol = "RTSP";
    try {
      if (source.kind === "file") throw new Error("local file");
      const parsed = new URL(address);
      if (parsed.username) parsed.username = "***";
      if (parsed.password) parsed.password = "***";
      if (!parsed.port) parsed.port = String(source.port || 554);
      protocol = parsed.protocol.slice(0, -1).toUpperCase();
      address = parsed.href;
    } catch {
      address = source.kind === "file" ? source.url : "Nicht verfügbar";
      protocol = source.kind === "file" ? "DATEI" : protocol;
    }
    sessionEl("config-summary").textContent =
      `Wirksame Konfiguration · ${status.profile || "kein Profil"} · ${source.stream || source.id}`;
    renderValues("configuration", [
      ["Aktives Profil", status.profile || "Kein Profil (direkte Quelle)"],
      ["Quellstream", source.stream || "—"],
      ["RTSP-Quelladresse", address],
      ["Server / Port", `${source.server || "—"} : ${source.port || "—"}`],
      ["Transport", `${protocol} über ${(source.rtsp_transport || "—").toUpperCase()}`],
      ["Verbindungsstatus", messages[source.state] || source.state],
      ["Letzte Verbindung (UTC)", source.last_connected_at || "Noch keine Verbindung"],
      ["Race-Vision-Version", status.version || "—"],
    ]);
  }

  function renderResources(status) {
    const resources = status.resources;
    if (!resources || Date.parse(status.now) / 1000 - resources.sampled_at > 5) {
      sessionEl("resources").textContent =
        "Auslastung noch nicht verfügbar oder Messwerte veraltet.";
      return;
    }
    const host = resources.host,
      process = resources.process;
    const rows = [
      ["Rechner CPU", value(host.cpu_percent, " %")],
      [
        "Rechner RAM",
        `${memory(host.memory_used_bytes)} / ${memory(host.memory_total_bytes)} · ${value(host.memory_percent, " %")}`,
      ],
      ["Race Vision CPU", value(process.cpu_percent, " %")],
      [
        "Race Vision RAM",
        `${memory(process.memory_rss_bytes)} · ${value(process.memory_percent, " %")}`,
      ],
    ];
    if (Number.isFinite(host.cpu_temperature_c))
      rows.push(["CPU-Temperatur", value(host.cpu_temperature_c, " °C")]);
    renderValues("resources", rows);
  }

  async function get(path) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 8000);
    try {
      path = path.replace("/api/v1/", "/api/v1/capture/observe/");
      const response = await fetch(path, { cache: "no-store", signal: controller.signal });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      return await response.json();
    } finally {
      clearTimeout(timer);
    }
  }

  function notice(text) {
    state.notices.add(text);
    sessionEl("history-notice").hidden = false;
    sessionEl("history-notice").textContent = [...state.notices].join(" · ");
  }

  function accept(packet) {
    if (state.epoch && packet.epoch !== state.epoch) {
      notice(
        "Dienst neu gestartet. Frühere Browserbeobachtungen bleiben erhalten; neuer Ereignis-Cursor.",
      );
      state.leaders.clear();
      state.trackSnapshots.clear();
      state.relevance.clear();
      state.unrestrictedRuns.clear();
      state.runContexts.clear();
      state.reviewFrames.clear();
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
      if (
        ![
          "bib_reading",
          "bib_candidates_changed",
          "bib_plausible",
          "run_ended",
          "track_started",
          "track_ended",
          "track_identity_reset",
        ].includes(event.type)
      )
        continue;
      const key = JSON.stringify([packet.epoch, event.run_id, event.track_id]);
      let title;
      if (event.type === "track_started") title = "Track begonnen";
      if (event.type === "track_ended") title = "Track beendet";
      if (event.type === "track_identity_reset") {
        title = "Trackidentität zurückgesetzt · frühere Lesungen bleiben in der Historie";
        state.leaders.delete(key);
      }
      if (event.type === "bib_reading") title = `Lesung ${event.number}`;
      if (event.type === "bib_plausible") title = `BIB ${event.bib} · plausible (Modellregel)`;
      if (event.type === "run_ended") title = `Erfassungsabschnitt beendet · ${event.reason}`;
      if (event.type === "bib_candidates_changed") {
        const previous = state.leaders.get(key);
        title =
          previous && previous.leader !== event.leader
            ? `Korrektur ${previous.leader ?? "—"} → ${event.leader ?? "—"} · ${event.status}`
            : `BIB ${event.leader ?? "—"} · ${event.status}`;
        if (previous && previous.leader === event.leader && previous.status !== event.status) {
          title += ` · Status ${previous.status} → ${event.status}`;
        }
        state.leaders.set(key, { leader: event.leader, status: event.status });
        if (state.leaders.size > MAX_HISTORY)
          state.leaders.delete(state.leaders.keys().next().value);
      }
      state.history.push({
        ...event,
        epoch: packet.epoch,
        title: `${event.mode === "test" ? "[TEST] " : ""}${title}`,
      });
    }
    if (state.history.length > MAX_HISTORY) {
      state.history.splice(0, state.history.length - MAX_HISTORY);
      notice(
        `Browserhistorie auf ${MAX_HISTORY} Einträge begrenzt. Frühere Meldungen liegen in den Laufdaten.`,
      );
    }
    state.cursor = packet.next;
  }

  // This projection never changes API events or recognition decisions. Capture decisions
  // may only classify the same media instant (the event API rounds to milliseconds).
  const trackKey = (run, id) => JSON.stringify([run, id]);
  const relevanceKey = (run, id, time) => JSON.stringify([run, id, Math.round(time * 1000)]);
  function rememberRelevance(run, id, decision) {
    if (!run || !Number.isFinite(decision?.media_time)) return;
    state.relevance.set(relevanceKey(run, id, decision.media_time), decision.relevance);
    if (state.relevance.size > MAX_HISTORY)
      state.relevance.delete(state.relevance.keys().next().value);
  }
  document.addEventListener("capture-observations", ({ detail: packet }) => {
    if (packet.image_kind === "analysis" && packet.image && Number.isFinite(packet.image_time)) {
      state.reviewFrames.set(
        JSON.stringify([packet.image_run_id, Math.round(packet.image_time * 1000)]),
        { image: packet.image, tracks: packet.tracks },
      );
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
    for (const row of packet.tracks || [])
      rememberRelevance(packet.image_run_id, row.track_id, row.decision);
  });

  async function pollTrackSnapshots() {
    const run = sessionState?.config_version ? sessionState.run_id : null;
    if (!run) return;
    if (!state.runContexts.has(run)) {
      const runs = await get("/api/v1/runs");
      const context = runs.runs.find((row) => row.run_id === run);
      if (context) state.runContexts.set(run, context);
      if (state.runContexts.size > MAX_HISTORY)
        state.runContexts.delete(state.runContexts.keys().next().value);
    }
    const context = state.runContexts.get(run);
    // During resume/source changes the session can briefly retain the old run ID.
    if (
      !context ||
      context.source_id !== sessionState?.source.id ||
      context.config_version !== sessionState?.config_version
    )
      return;
    if (
      Array.isArray(sessionState.active?.areas) &&
      !sessionState.active.areas.some((a) => a.enabled)
    )
      state.unrestrictedRuns.set(run, context.config_version);
    if (state.unrestrictedRuns.size > MAX_HISTORY)
      state.unrestrictedRuns.delete(state.unrestrictedRuns.keys().next().value);
    const packet = await get(`/api/v1/tracks?run_id=${encodeURIComponent(run)}`);
    if (sessionState?.run_id !== run) return;
    for (const row of packet.tracks) {
      if (row.run_id !== run) continue;
      state.trackSnapshots.set(trackKey(run, row.track_id), row);
      rememberRelevance(run, row.track_id, row.capture);
    }
    while (state.trackSnapshots.size > MAX_HISTORY)
      state.trackSnapshots.delete(state.trackSnapshots.keys().next().value);
  }

  function recentTracks(run) {
    const tracks = new Map();
    const ensure = (id) => {
      if (!tracks.has(id))
        tracks.set(id, {
          track_id: id,
          reading: null,
          decision: null,
          sequence: 0,
          updated: 0,
          resetAt: -Infinity,
        });
      return tracks.get(id);
    };
    for (const snapshot of state.trackSnapshots.values()) {
      if (
        snapshot.run_id === run &&
        state.runContexts.get(run)?.source_id === sessionState?.source.id
      )
        ensure(snapshot.track_id).snapshot = snapshot;
    }
    for (const event of state.history) {
      if (
        event.epoch !== state.epoch ||
        event.source_id !== sessionState?.source.id ||
        event.run_id !== run ||
        event.track_id == null
      )
        continue;
      const row = ensure(event.track_id);
      row.mode = event.mode;
      row.sequence = event.sequence;
      row.updated = event.known_at ?? row.updated;
      if (event.type === "track_identity_reset") {
        row.reading = null;
        row.decision = null;
        row.resetAt = event.media_time;
      }
      // Late work from an earlier identity remains auditable, but cannot label this identity.
      if (Number.isFinite(event.media_time) && event.media_time < row.resetAt) continue;
      if (event.type === "bib_reading" && event.number != null && String(event.number) !== "")
        row.reading = event;
      if (event.type === "bib_candidates_changed") row.decision = event;
      if (event.type === "bib_plausible")
        row.decision = { ...event, leader: event.bib, status: "plausible" };
    }
    for (const row of tracks.values()) {
      const snapshot = row.snapshot;
      const bib = snapshot?.bib;
      // Hydrate retained tracks when the browser joined after their events left the ring.
      if (
        bib &&
        bib.known_at != null &&
        bib.known_at >= row.resetAt &&
        (!row.decision || bib.known_at > row.decision.known_at)
      ) {
        const candidate = bib.candidates?.find((c) => c.number === bib.leader);
        row.decision = { ...bib, media_time: candidate?.last_media_time };
        row.updated = Math.max(row.updated, bib.known_at);
      }
      const decision = row.decision;
      row.number = decision?.leader ?? row.reading?.number;
      row.status = decision?.status ?? (row.reading ? "reading_only" : "no_attempt");
      row.hasReading =
        !!row.reading ||
        (decision?.status === "plausible" && decision?.leader != null) ||
        !!decision?.candidates?.length ||
        (snapshot?.readings > 0 && (bib?.known_at ?? -Infinity) >= row.resetAt);
      row.plausible = row.status === "plausible" && decision?.leader != null;
      row.time = decision?.leader != null ? decision.media_time : row.reading?.media_time;
      if (!row.hasReading) row.time = snapshot?.capture?.media_time;
      row.relevance = Number.isFinite(row.time)
        ? state.relevance.get(relevanceKey(run, row.track_id, row.time))
        : null;
      if (!row.relevance && state.unrestrictedRuns.has(run)) row.relevance = "relevant";
      row.updated ||= snapshot?.last_seen ?? 0;
      row.mode ??= sessionState?.mode;
    }
    return [...tracks.values()].sort(
      (a, b) => b.updated - a.updated || b.sequence - a.sequence || a.track_id - b.track_id,
    );
  }

  function renderRecent() {
    const list = document.getElementById("recentObservations");
    const run = sessionState?.config_version ? sessionState.run_id : null;
    const rows = run ? recentTracks(run) : [];
    const mode = document.getElementById("bibFilter").value;
    const relevantOnly = document.getElementById("relevantOnly").checked;
    const filtered = rows.filter(
      (row) =>
        (mode === "all" || (mode === "plausible" ? row.plausible : row.hasReading)) &&
        (!relevantOnly || row.relevance === "relevant"),
    );
    const expanded = new Set(
      [...list.querySelectorAll("li")]
        .filter((li) => li.querySelector("details[open]"))
        .map((li) => li.dataset.trackId),
    );
    const fragment = document.createDocumentFragment();
    for (const row of filtered.slice(0, state.recentLimit)) {
      const item = document.createElement("li"),
        title = document.createElement("strong"),
        detail = document.createElement("small");
      item.dataset.trackId = row.track_id;
      title.textContent = `${row.mode === "test" ? "TEST · " : ""}${row.number != null ? `BIB ${row.number}` : row.hasReading ? "Nummer gelesen" : "Keine Nummer gelesen"}`;
      const status = row.plausible
        ? "plausibel"
        : row.status === "unresolved"
          ? "vorläufig (unresolved)"
          : row.status === "reading_only"
            ? "Lesung · BIB-Status noch nicht verfügbar"
            : row.status;
      const relevance =
        { relevant: "relevant", irrelevant: "irrelevant", unclear: "Relevanz unklar" }[
          row.relevance
        ] || "Relevanz nicht dokumentiert";
      detail.textContent = `Track T${row.track_id} · ${status} · Bild ${value(row.time, " s")} · ${relevance}`;
      if (row.hasReading) {
        const inspect = document.createElement("button");
        inspect.className = "bibInspect";
        inspect.textContent = title.textContent;
        inspect.setAttribute(
          "aria-label",
          `BIB ${row.number ?? "Lesung"} von Track T${row.track_id} prüfen`,
        );
        inspect.onclick = () => inspectBib(run, row);
        title.replaceChildren(inspect);
      }
      item.append(title, detail);
      const diagnostic = document.createElement("details"),
        summary = document.createElement("summary"),
        explanation = document.createElement("small");
      summary.textContent = "OCR-Diagnose";
      diagnostic.open = expanded.has(String(row.track_id));
      const attempts = row.snapshot?.attempts;
      explanation.textContent = row.hasReading
        ? row.plausible
          ? "Zahlenlesung vorhanden · plausibel nach Modellregel"
          : "Zahlenlesung vorhanden, noch nicht plausibel"
        : attempts === 0
          ? "Kein OCR-Versuch dokumentiert"
          : Number.isFinite(attempts)
            ? `OCR versucht (${attempts}), keine zugeordnete Lesung`
            : "OCR-Versuche für diesen Track nicht dokumentiert";
      diagnostic.append(summary, explanation);
      item.append(diagnostic);
      if (row.reading && row.reading.number !== row.decision?.leader) {
        const reading = document.createElement("small");
        reading.textContent = `Letzte OCR-Lesung: ${row.reading.number} · Bild ${value(row.reading.media_time, " s")} · Score ${value(row.reading.score)}`;
        item.append(reading);
      }
      fragment.append(item);
    }
    const scrollTop = list.scrollTop;
    list.replaceChildren(fragment);
    if (!filtered.length)
      list.textContent =
        "Keine Tracks für diese Filter. „Alle“ und ohne Relevanzfilter zeigen auch unklare Beobachtungen.";
    list.scrollTop = scrollTop;
    document.getElementById("recentMore").hidden = filtered.length <= state.recentLimit;
    document.getElementById("recentScope").textContent = run
      ? `${sessionState?.connected && sessionState?.capture_enabled ? "Aktueller" : "Historie · letzter"} Abschnitt ${run.slice(0, 8)}`
      : "Noch keine Erfassung.";
    const unknown = rows.filter((row) => !row.relevance || row.relevance === "unclear").length;
    document.getElementById("recentFilterInfo").textContent =
      `${Math.min(filtered.length, state.recentLimit)} von ${filtered.length} passenden Tracks · ${rows.length} insgesamt${unknown ? ` · ${unknown} mit unklarer/fehlender Relevanz` : ""}`;
  }
  for (const id of ["bibFilter", "relevantOnly"])
    document.getElementById(id).addEventListener("change", () => {
      state.recentLimit = 30;
      renderRecent();
    });
  document.getElementById("recentMore").addEventListener("click", () => {
    state.recentLimit += 30;
    renderRecent();
  });

  let reviewRequest = 0;
  document.getElementById("closeBibReview").onclick = () =>
    document.getElementById("bibReview").close();
  document.getElementById("bibReview").addEventListener("close", () => {
    ++reviewRequest;
  });
  async function inspectBib(run, row) {
    const dialog = document.getElementById("bibReview"),
      select = document.getElementById("bibReviewReading");
    const source = structuredClone(sessionState.source),
      request = ++reviewRequest;
    const events = state.history.filter(
      (e) =>
        e.epoch === state.epoch &&
        e.run_id === run &&
        e.track_id === row.track_id &&
        e.media_time >= row.resetAt,
    );
    let readings = events.filter((e) => e.type === "bib_reading");
    const info = document.getElementById("bibReviewInfo"),
      canvas = document.getElementById("bibReviewCanvas");
    canvas.hidden = true;
    select.replaceChildren();
    info.textContent = "Lesungen werden geladen …";
    document.getElementById("bibReviewTitle").textContent =
      `BIB ${row.number ?? "—"} · Track T${row.track_id} prüfen`;
    const confirmations = events.filter((e) => e.type === "bib_plausible");
    document.getElementById("bibReviewState").textContent =
      `${row.snapshot?.active === false ? "Letzter gespeicherter" : "Beim Öffnen bekannter"} BIB-Stand: ${row.decision?.leader ?? "—"} · ${row.status} · bekannt ab ${value(row.decision?.known_at, " s")}. ${confirmations.length ? "Bestätigung(en): " + confirmations.map((e) => `${e.bib} ab ${value(e.known_at, " s")}`).join("; ") : "Keine separate Bestätigung im verfügbaren Ereignisverlauf."}`;
    if (!dialog.open) dialog.showModal();
    if (!readings.length) {
      try {
        const detail = await get(
          `/api/v1/tracks/${row.track_id}?run_id=${encodeURIComponent(run)}`,
        );
        readings = (detail.readings || []).filter((r) => r.media_time >= row.resetAt);
      } catch {
        /* An expired track is explicit below, never replaced by current evidence. */
      }
    }
    if (request !== reviewRequest || !dialog.open) return;
    if (!readings.length) {
      info.textContent =
        "Keine ursprüngliche OCR-Lesung mehr abrufbar. Historie/Export bzw. gespeicherte Laufdaten prüfen.";
      return;
    }
    for (const [index, reading] of readings.entries()) {
      const option = document.createElement("option");
      option.value = index;
      option.textContent = `${reading.number} · Bild ${value(reading.media_time, " s")} · OCR ${value(reading.score)}`;
      select.append(option);
    }
    let selected = readings.findLastIndex((r) => r.number === row.number);
    select.value = String(selected < 0 ? readings.length - 1 : selected);
    select.onchange = async () => {
      const token = ++reviewRequest,
        reading = readings[Number(select.value)];
      canvas.hidden = true;
      info.textContent = "Originalbild wird geladen …";
      const cached = state.reviewFrames.get(
        JSON.stringify([run, Math.round(reading.media_time * 1000)]),
      );
      let objectUrl = null;
      try {
        let imageUrl, sourceWidth, sourceHeight;
        if (cached) imageUrl = "data:image/jpeg;base64," + cached.image;
        else if (source.kind === "file") {
          const metadata = await api(`info?path=${encodeURIComponent(source.value)}`);
          sourceWidth = metadata.width;
          sourceHeight = metadata.height;
          const time = reading.media_time - (source.pts_offset || 0);
          if (!Number.isFinite(time) || time < 0) throw Error("Ungültiger Originalzeitpunkt.");
          const response = await fetch(
            `/api/v1/capture/frame.jpg?path=${encodeURIComponent(source.value)}&time=${time}`,
          );
          if (!response.ok)
            throw Error("Originalbild nicht abrufbar (Datei fehlt oder Bildlücke).");
          objectUrl = URL.createObjectURL(await response.blob());
          imageUrl = objectUrl;
        } else
          throw Error(
            "Kein gespeichertes Analysebild dieses RTSP-Zeitpunkts vorhanden. Eine Livequelle ist nicht rückspulbar; vorhandene Aufzeichnung verwenden.",
          );
        const picture = new Image();
        picture.src = imageUrl;
        await picture.decode();
        if (token !== reviewRequest || !dialog.open) return;
        canvas.width = picture.naturalWidth;
        canvas.height = picture.naturalHeight;
        const ctx = canvas.getContext("2d");
        ctx.drawImage(picture, 0, 0);
        // File previews are scaled to 1280 px; evidence coordinates refer to source pixels.
        const width = cached ? picture.naturalWidth : sourceWidth || picture.naturalWidth;
        const height = cached ? picture.naturalHeight : sourceHeight || picture.naturalHeight;
        const box = (bbox, color, label) => {
          if (!Array.isArray(bbox) || bbox.length !== 4 || !bbox.every(Number.isFinite)) return;
          const [x1, y1, x2, y2] = bbox,
            x = canvas.width / width,
            y = canvas.height / height;
          ctx.strokeStyle = color;
          ctx.fillStyle = color;
          ctx.lineWidth = 3;
          ctx.font = "18px sans-serif";
          ctx.strokeRect(x1 * x, y1 * y, (x2 - x1) * x, (y2 - y1) * y);
          ctx.fillText(label, x1 * x, Math.max(20, y1 * y - 5));
        };
        const person = cached?.tracks?.find((t) => t.track_id === row.track_id);
        if (person) box(person.bbox, "#5beba8", `T${row.track_id}`);
        box(reading.region, "#ffb64d", `OCR ${reading.number} → T${row.track_id}`);
        canvas.hidden = false;
        info.textContent = `Original-Lesung ${reading.number} · Bild ${value(reading.media_time, " s")} · bekannt ${value(reading.known_at, " s")} · Zuordnung ${reading.reason || "nicht dokumentiert"}. ${cached ? "Empfangenes Analysebild." : "Originaldatei am OCR-Zeitpunkt (Seek, nicht garantiert bildgenau)."} ${person ? "Personenbox dieses Bilds markiert." : "Keine historische Personenbox verfügbar; nur dokumentierte OCR-Fläche markiert, sofern vorhanden."}`;
      } catch (error) {
        if (token === reviewRequest) info.textContent = error.message;
      } finally {
        if (objectUrl) URL.revokeObjectURL(objectUrl);
      }
    };
    await select.onchange();
  }

  function renderHistory() {
    const list = sessionEl("observations");
    const scrollTop = list.scrollTop;
    const history = state.history.filter((row) => row.source_id === state.latest?.source.id);
    const total = history.length;
    const lastPage = Math.max(0, Math.ceil(total / PAGE_SIZE) - 1);
    state.page = sessionEl("follow").checked ? lastPage : Math.min(state.page, lastPage);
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
      const item = document.createElement("li");
      item.className = row.type;
      const title = document.createElement("strong");
      title.textContent = row.title;
      item.appendChild(title);
      const candidates = (row.candidates || [])
        .map((c) => `${c[0]}: ${c[1]} Bilder, Stütze ${value(c[2])}`)
        .join("; ");
      const lines = [
        `${row.recorded_at} · ${row.track_id === null ? "Laufende" : `Track T${row.track_id}`} · #${row.sequence}`,
        `Bild ${value(row.media_time, " s")} · bekannt ${value(row.known_at, " s")}`,
        row.type === "bib_reading"
          ? `OCR-Score ${value(row.score)} · ${row.producer} · Zuordnung ${row.reason} (Query T${row.query_track_id})`
          : candidates,
        `Abschnitt ${row.run_id} · Instanz ${row.epoch}`,
      ];
      for (const line of lines.filter(Boolean)) {
        const text = document.createElement("small");
        text.textContent = line;
        item.appendChild(text);
      }
      fragment.appendChild(item);
    }
    list.replaceChildren(fragment);
    list.scrollTop = sessionEl("follow").checked ? list.scrollHeight : scrollTop;
  }

  function renderStatus(status) {
    state.latest = status;
    const source = status.source;
    const telemetry = status.telemetry;
    // A retained telemetry row from an ended run is not current throughput.
    const current = source.connected && telemetry?.run_id === source.run_id ? telemetry : null;
    const jobs = current?.jobs;
    sessionEl("version").textContent = `v${status.version}`;
    sessionEl("connection").textContent =
      `${messages[source.state] || source.state} · ${source.id}`;
    sessionEl("source-error").hidden = !source.error;
    sessionEl("source-error").textContent = source.error || "";
    renderConfiguration(status);
    renderResources(status);
    const metrics = [
      ["Analyse", value(current?.analysis?.fps, " Bilder/s")],
      ["Quelle", value(current?.source?.fps_received, " Bilder/s")],
      ["Analyseabstand", value(current?.analysis?.lag_s, " s")],
      ["OCR-Rückstand", value(jobs?.oldest_pending_s, " s")],
      [
        "Wartende Aufträge",
        jobs ? String(Object.values(jobs.pending).reduce((a, b) => a + b, 0)) : "—",
      ],
      ["Neuverbindungen", String(source.reconnects)],
      ["Letzter Frame (UTC)", source.last_frame_at || "—"],
      ["Abschnitt", source.run_id || "Noch kein Abschnitt"],
      [
        "RTSP-Monitor",
        status.monitoring.enabled ? status.monitoring.state || "startet" : "ausgeschaltet",
      ],
    ];
    renderValues("metrics", metrics);
    const essential = document.getElementById("essentialStatus");
    essential.replaceChildren();
    for (const [label, text] of [
      [
        "Analyse",
        sessionState?.capture_enabled && sessionState?.connected
          ? value(current?.analysis?.fps, " Bilder/s")
          : "pausiert",
      ],
      ["OCR wartet", jobs ? String(Object.values(jobs.pending).reduce((a, b) => a + b, 0)) : "—"],
    ]) {
      const cell = document.createElement("div"),
        dt = document.createElement("dt"),
        dd = document.createElement("dd");
      dt.textContent = label;
      dd.textContent = text;
      cell.append(dt, dd);
      essential.append(cell);
    }
  }

  async function poll() {
    try {
      const status = await get("/api/v1/status");
      renderStatus(status);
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
      // Bound each polling turn, while still draining bursts without losing the cursor.
      for (let page = 0; page < 10; page++) {
        const packet = await get(
          `/api/v1/events?limit=1000${state.cursor ? `&since=${encodeURIComponent(state.cursor)}` : ""}`,
        );
        accept(packet);
        if (!packet.more) break;
      }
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
    const url = URL.createObjectURL(
      new Blob(
        [
          JSON.stringify(
            {
              cursor: state.cursor,
              notices: [...state.notices],
              observations: state.history,
              track_snapshots: [...state.trackSnapshots.values()],
              run_contexts: [...state.runContexts.values()],
              unrestricted_runs: [...state.unrestrictedRuns].map(([run_id, config_version]) => ({
                run_id,
                config_version,
              })),
              observed_relevance: [...state.relevance].map(([key, relevance]) => {
                const [run_id, track_id, milliseconds] = JSON.parse(key);
                return { run_id, track_id, media_time: milliseconds / 1000, relevance };
              }),
            },
            null,
            2,
          ),
        ],
        { type: "application/json" },
      ),
    );
    const link = document.createElement("a");
    link.href = url;
    link.download = "race-vision-beobachtungen.json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });
  poll();
})();
