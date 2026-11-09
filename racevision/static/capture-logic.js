"use strict";
/* Pure functions of the capture pages (/monitor, /testlauf).

   Everything here takes its inputs as parameters and returns a result: no DOM,
   no network, no shared variables. The page scripts call these functions and
   apply the results to the page. Loaded as a plain script before stage.js; the
   export at the end exists only for the Node unit tests
   (racevision/test_capture_logic.cjs).

   Coordinates of the region editor are normalized to the frame: 0..1 in both
   axes, origin top left. The SVG overlay uses a 0..1000 viewBox. */

// ---------------------------------------------------------------- general

function clamp(value, min, max) {
  return Math.max(min, Math.min(max, value));
}

// ---------------------------------------------------------------- capture configuration

/** Id of the area that stands for "whole frame" when only a direction is set. */
const WHOLE_FRAME_ID = "whole-frame-direction";

/** Configuration without areas: whole frame, all directions. */
function neutralConfig() {
  return { version: 1, areas: [], motion_window: 1, min_observation: 0.3, max_gap: 1 };
}

/** A capture area with the default rules. */
function newArea(id, name, polygon, direction = null) {
  return {
    id,
    name,
    enabled: true,
    polygon,
    direction,
    angle_tolerance: 60,
    speed: null,
    stationary: false,
    stationary_max: 0.02,
    line: null,
  };
}

/** The area covering the whole frame; carries rules when no polygon is drawn. */
function wholeFrameArea(direction = null) {
  const corners = [
    [0, 0],
    [1, 0],
    [1, 1],
    [0, 1],
  ];
  return newArea(WHOLE_FRAME_ID, "Gesamtes Bild", corners, direction);
}

/** Areas drawn by the operator (the whole-frame carrier is not one of them). */
function drawnAreas(config) {
  return config.areas.filter((area) => area.id !== WHOLE_FRAME_ID);
}

/** One-line summary of the setup shown under the editor. */
function setupHint(config) {
  const region = drawnAreas(config).length ? "Bereich eingerichtet" : "Gesamtes Bild";
  const direction = config.areas.some((area) => area.direction)
    ? "Richtungsprüfung eingerichtet"
    : "alle Richtungen";
  return `${region} · ${direction}. Wird beim Start automatisch übernommen.`;
}

// ---------------------------------------------------------------- editor geometry

/** Normalized frame position of a pointer event inside the overlay rectangle. */
function pointerToFrame(clientX, clientY, rect) {
  return [
    clamp((clientX - rect.left) / rect.width, 0, 1),
    clamp((clientY - rect.top) / rect.height, 0, 1),
  ];
}

/** SVG "points" attribute for normalized points. */
function svgPoints(points) {
  return points.map((point) => point.map((value) => value * 1000).join(",")).join(" ");
}

/** Index of the polygon edge (from corner i to i+1) closest to a point. */
function nearestEdge(polygon, point) {
  let best = Infinity;
  let index = 0;
  polygon.forEach((start, i) => {
    const end = polygon[(i + 1) % polygon.length];
    const dx = end[0] - start[0];
    const dy = end[1] - start[1];
    // Position of the closest point on the edge, 0 = start, 1 = end.
    const along = clamp(
      ((point[0] - start[0]) * dx + (point[1] - start[1]) * dy) / (dx * dx + dy * dy),
      0,
      1,
    );
    const distance = Math.hypot(point[0] - start[0] - along * dx, point[1] - start[1] - along * dy);
    if (distance < best) {
      best = distance;
      index = i;
    }
  });
  return index;
}

/** All points of an area: polygon corners, direction arrow and counting line. */
function areaPoints(area) {
  return [...area.polygon, ...(area.direction || []), ...(area.line || [])];
}

/** Limit a shift so that every point stays inside the frame. */
function clampShift(points, dx, dy) {
  const xs = points.map((point) => point[0]);
  const ys = points.map((point) => point[1]);
  return [
    clamp(dx, -Math.min(...xs), 1 - Math.max(...xs)),
    clamp(dy, -Math.min(...ys), 1 - Math.max(...ys)),
  ];
}

function translatePoints(points, dx, dy) {
  return points.map((point) => [point[0] + dx, point[1] + dy]);
}

/**
 * Speed range that matches the drawn direction arrow: half to one and a half
 * arrow lengths per second. `aspect` is frame width / height, so the length is
 * measured in frame heights regardless of the frame shape.
 */
function speedFromArrow(direction, aspect) {
  const [from, to] = direction;
  const length = Math.hypot((to[0] - from[0]) * aspect, to[1] - from[1]);
  return { min: +(length * 0.5).toFixed(3), max: +(length * 1.5).toFixed(3) };
}

/** Triangle drawn at 82 % of the direction arrow, or null for a zero-length arrow. */
function arrowHead(direction, aspect) {
  const [from, to] = direction;
  const dx = (to[0] - from[0]) * aspect;
  const dy = to[1] - from[1];
  const length = Math.hypot(dx, dy);
  if (!length) return null;
  const tip = [from[0] + 0.82 * (to[0] - from[0]), from[1] + 0.82 * (to[1] - from[1])];
  const back = [tip[0] - ((dx / length) * 0.035) / aspect, tip[1] - (dy / length) * 0.035];
  const normalX = ((-dy / length) * 0.015) / aspect;
  const normalY = (dx / length) * 0.015;
  return [tip, [back[0] + normalX, back[1] + normalY], [back[0] - normalX, back[1] - normalY]];
}

/** Largest stage size with the frame's aspect ratio that fits into the free space. */
function fitSize(spaceWidth, spaceHeight, ratio) {
  const width = Math.max(1, Math.min(spaceWidth, spaceHeight * ratio));
  return { width, height: width / ratio };
}

// ---------------------------------------------------------------- track overlay

const RELEVANCE_COLORS = { relevant: "#5beba8", unclear: "#ffd65d", irrelevant: "#ff8888" };

function trackColor(relevance) {
  return RELEVANCE_COLORS[relevance] || "#ccc";
}

/** Tooltip of a track label. */
function trackTitle(track) {
  const hasBib = track.bib?.leader != null;
  const confirmed = track.bib?.status === "plausible";
  const bib = hasBib
    ? `BIB ${track.bib.leader} · ${confirmed ? "plausibel (Modellregel)" : "vorläufig"}`
    : "keine BIB";
  return `T${track.track_id} · ${bib} · ${track.decision?.relevance || "Relevanz unbekannt"}`;
}

/**
 * Screen position of a track label in stage pixels. The label sits above the
 * person box if there is room, otherwise at its top edge, and is shrunk only
 * when the stage is smaller than the label.
 */
function labelPlacement(bbox, frame, stage, label) {
  const scale = Math.min(1, stage.width / label.width, stage.height / label.height);
  const width = label.width * scale;
  const height = label.height * scale;
  const x = clamp((bbox[0] / frame.width) * stage.width, 0, stage.width - width);
  const top = (bbox[1] / frame.height) * stage.height;
  const preferred = top >= height + 3 ? top - height - 3 : top;
  return { x, y: clamp(preferred, 0, stage.height - height), scale };
}

// ---------------------------------------------------------------- video files

/** Description of a probed video file for the source panel. */
function videoSummary(info) {
  if (info.status !== "video") {
    const kind =
      info.status === "audio_only" ? "Nur Ton / keine Videobilder" : "Segment nicht verwendbar";
    return `${kind} · ${info.warning}`;
  }
  const audio =
    info.audio.map((track) => track.codec + " " + track.channels + " Kanäle").join(", ") ||
    "keiner";
  return (
    `${info.width} × ${info.height} · ${info.video_codec} · ${info.fps.toFixed(2)} Bilder/s (Mittel)` +
    ` · ${info.duration.toFixed(2)} s · Ton: ${audio} · Original unverändert. ${info.warning}`
  );
}

/** Badge text of a file in the file list and whether it needs a warning style. */
function fileBadge(info) {
  if (info.status === "video") {
    const gaps = info.warning ? " · ⚠ Bildlücken / Tonüberhang möglich" : "";
    return {
      text: `${info.duration.toFixed(1)} s · ${info.width}×${info.height} · ${info.video_codec}${gaps}`,
      warning: !!info.warning,
    };
  }
  const text =
    info.status === "audio_only" ? "⚠ Nur Ton / keine Videobilder" : "⚠ Datei nicht verwendbar";
  return { text, warning: true };
}

// ---------------------------------------------------------------- test-run comparison

const OVERLAY_STATES = ["completed", "running", "cancelled", "interrupted", "failed"];

/** Stored runs of exactly this file (same path and size) that can be shown as overlay. */
function runsForFile(runs, path, bytes) {
  return runs.filter(
    (run) =>
      run.path === path && OVERLAY_STATES.includes(run.state) && run.source_stat?.size === bytes,
  );
}

/** Whether a file position lies in the analysed section of a run. */
function inRunSection(run, seconds) {
  return seconds >= run.start && seconds < run.start + run.duration;
}

const runSection = (run) => `${run.start.toFixed(1)}–${(run.start + run.duration).toFixed(1)} s`;

function overlayRunLabel(run) {
  const variant = run.variant === "reference" ? "A: Referenz" : "B: konfiguriert";
  return `${variant} · ${runSection(run)} · ${run.state} · ${run.id.slice(0, 8)}`;
}

function runListLabel(run) {
  return `${run.created_at} · ${run.variant} · ${run.state} · ${run.id.slice(0, 8)}`;
}

/**
 * Boxes and status line of the run overlay at a file position. A sample is used
 * when its media time is within one analysis interval (at most 0.5 s).
 */
function overlayView(run, sample, seconds, hasCandidates) {
  if (!run) {
    const status = hasCandidates
      ? "Overlay ausgeschaltet."
      : "Für diese Datei liegen keine passenden Analyseergebnisse vor. Testlauf starten, um Personen und BIBs auszuwerten.";
    return { tracks: [], status };
  }
  const id = run.id.slice(0, 8);
  if (!inRunSection(run, seconds)) {
    return {
      tracks: [],
      status: `Außerhalb des analysierten Abschnitts ${runSection(run)} · Testlauf ${id}`,
    };
  }
  const tolerance = Math.min(0.5, 1 / Math.max(1, run.analysis_hz));
  if (sample && Math.abs(sample.media_time - (seconds + run.source_start)) <= tolerance) {
    const tracks = sample.tracks || [];
    const variant = run.variant === "reference" ? "Referenz" : "Konfiguriert";
    return {
      tracks,
      status:
        `${variant} ${id} · Analysebild ${sample.media_time.toFixed(3)} s · ${tracks.length} Personen` +
        " · gespeicherte OCR, keine neue Inferenz",
    };
  }
  const running = run.state === "running" ? " (wird noch verarbeitet)" : "";
  return {
    tracks: [],
    status: `Keine zeitnahen Analysedaten an dieser Position · Testlauf ${id}${running}`,
  };
}

/**
 * Whether the overlay should request the sample for a position: at most once per
 * analysis interval (at least 200 ms), and never again for the same position of
 * a finished run, whose results no longer change.
 */
function sampleRequestDue(run, seconds, { force, now, lastRequest, lastTarget, hasSample }) {
  if (force) return true;
  const interval = Math.max(200, 1000 / Math.max(1, run.analysis_hz));
  if (now - lastRequest < interval) return false;
  const samePosition = lastTarget !== null && Math.abs(seconds - lastTarget) < 0.001;
  return !(run.state !== "running" && hasSample && samePosition);
}

const mebibytes = (bytes) => (bytes ? (bytes / 1048576).toFixed(1) : null);

/** Key figures of a run as [label, value] rows; missing values stay undefined. */
function metricRows(run) {
  const m = run.metrics || {};
  const tracks = m.classification_tracks;
  return [
    ["Status", run.state],
    ["Variante", run.variant],
    ["Tracks", m.tracks],
    ["Analysebilder", m.frames],
    ["OCR ausgeführt", m.ocr_executed],
    ["Basisaufträge vermieden", m.avoided_base],
    ["Laufzeit s", m.wall_s?.toFixed(2)],
    ["Prozess-CPU s", m.process_cpu_s?.toFixed(2)],
    ["CPU-Auslastung (100 % = ein Kern)", m.process_cpu_percent?.toFixed(1)],
    ["Kindprozess-CPU s", m.child_cpu_s?.toFixed(2)],
    ["RAM Prozess (Stichprobe MiB)", mebibytes(m.sampled_peak_rss_bytes)],
    ["RAM mit Kindprozessen (Stichprobe MiB)", mebibytes(m.sampled_process_tree_peak_rss_bytes)],
    ["Queue Maximum", m.max_queue],
    ["Queue Wartezeit p95 s", m.queue_wait_wall_s?.p95?.toFixed(3)],
    ["Bild → OCR p95 s", m.capture_to_ocr_wall_s?.p95?.toFixed(3)],
    ["Geprüfte Meldungen", JSON.stringify(run.quality_counts || {})],
    ["Tracks innerhalb / außerhalb", `${tracks?.inside ?? 0} / ${tracks?.outside ?? 0}`],
    [
      "Tracks relevant / irrelevant / unklar",
      `${tracks?.relevant ?? 0} / ${tracks?.irrelevant ?? 0} / ${tracks?.unclear ?? 0}`,
    ],
    ["Personendetektion s", m.pipeline?.detect_seconds?.toFixed(3)],
    ["Tracking s", m.pipeline?.track_seconds?.toFixed(3)],
    ["Bildauswahl / Sicherung s", m.selection_s?.toFixed(3)],
    ["OCR s", m.ocr_s?.toFixed(3)],
    ["Queue am Ende", JSON.stringify(m.pending_end || {})],
    ["Auftragsausgänge", JSON.stringify(m.job_outcomes || {})],
    ["Verdrängte Reserven", m.reserve_evicted],
    ["Fehler", run.error || "—"],
  ];
}

/** Rows label / A / B of two runs. */
function comparisonRows(a, b) {
  const rowsB = metricRows(b);
  return metricRows(a).map(([label, value], index) => [label, value, rowsB[index][1]]);
}

function trackRows(run) {
  return Object.values(run.tracks).map((track) => [
    track.track_id,
    `${track.inside ? "innen " : ""}${track.outside ? "außen" : ""}`,
    track.states.join(", "),
    track.crossings.length,
  ]);
}

/** Messages of A that B did not reproduce in time. */
function missingRows(candidates) {
  return candidates.map((message) => [
    `${message.number} / T${message.track_id} / ${message.media_time.toFixed(2)} s`,
    message.reference_review?.verdict || "unklar",
    "Verlustkandidat: physische Zuordnung visuell prüfen",
  ]);
}

function jobStatusText(status) {
  const job = status.current;
  if (!job) {
    return `Kein Vergleichsauftrag · ${status.ready ? "Modelle bereit" : "Modelle werden bereitgestellt"}`;
  }
  return (
    `${job.state} · ${job.variant || ""} · ${job.frames ?? 0} Bilder · ${job.ocr ?? 0} OCR ` +
    `${job.error || job.message || ""}`
  );
}

// ---------------------------------------------------------------- capture session (/monitor)

/** Workflow step of the interactive session: none, ready, running or paused. */
function captureState(session) {
  if (!session?.connected) return "none";
  if (session.capture_enabled) return "running";
  return session.config_version ? "paused" : "ready";
}

/** Editing is allowed on an open source while the acquisition is paused and no command waits. */
function sessionCanEdit(session, commandPending) {
  return !commandPending && !!session?.connected && !session.busy && !session.capture_enabled;
}

/** What the operator should do next in each workflow step. */
const NEXT_STEP = {
  none: "Links eine Quelle auswählen und öffnen.",
  ready: "Bereich und Richtung einrichten, Modus wählen und Erfassung starten.",
  running:
    "Personen und Startnummern beobachten. „Bereich bearbeiten“ pausiert die KI und öffnet den Editor.",
  paused: "Bereich bearbeiten, dann übernehmen und fortsetzen. Das Bild läuft weiter.",
};

/** Texts and flags of the workflow header for a session (or null before the first answer). */
function workflowView(session) {
  const state = captureState(session);
  const production = session?.mode === "production";
  const connecting =
    !!session &&
    !!(session.pending_source || (session.source_open && !session.connected && !session.error));
  const operatingText = {
    none: "QUELLE GETRENNT",
    ready: "QUELLE BEREIT – Erfassung noch nicht gestartet",
    paused: "ERFASSUNG PAUSIERT – keine neuen Beobachtungen",
    running: production
      ? "LIVE / PRODUKTIV – API-Freigabe aktiv"
      : "TESTBETRIEB – keine API-Ausgabe",
  };
  let headline = operatingText[state];
  if (connecting) headline = "Quelle wird geöffnet …";
  if (session?.busy) headline = "Testlauf läuft";

  let nextStep = NEXT_STEP[state];
  if (session?.busy) nextStep = "Fortschritt und Ergebnisse unter Testlauf-Vergleich.";
  if (session?.error && session?.source_open) {
    nextStep = "Quelle nicht verfügbar. Adresse oder Datei prüfen; Einzelheiten unter Diagnose.";
  }

  let sourceSummary = "Quelle auswählen";
  if (session?.connected) {
    const name =
      session.source.kind === "file" ? session.source.value.split("/").pop() : "RTSP-Kamera";
    sourceSummary = `${name} · Quelle ändern`;
  }
  return {
    state,
    connecting,
    headline,
    nextStep,
    // Header colour: test or production while running, otherwise the step.
    operating: state === "running" ? (production ? "production" : "test") : state,
    production,
    badge: production ? "PRODUKTIV" : "TEST · keine Weitergabe",
    sourceSummary,
  };
}

function sessionPhase(session) {
  if (session.pending_source) return "Quelle wird geöffnet";
  if (!session.connected) return "Quelle getrennt";
  if (session.capture_enabled) return "Erfassung aktiv";
  return "Erfassung pausiert · Bild läuft weiter";
}

/** Status line of the session panel. */
function sessionStatusLine(session) {
  const mode = session.mode === "test" ? "TEST – keine Consumer-Freigabe" : "PRODUKTIV";
  const source = `${session.source.kind === "file" ? "Datei" : "RTSP"}: ${session.source.value}`;
  const rules = session.config_version ? " · Regeln " + session.config_version.slice(0, 8) : "";
  const error = session.error ? " · " + session.error : "";
  return `${sessionPhase(session)} · ${mode} · ${source}${rules}${error}`;
}

/** Which session buttons are disabled; a pending command or a test run blocks them. */
function sessionButtonsDisabled(session, commandPending) {
  const blocked = !!(commandPending || session.busy);
  const capturing = !!(session.connected && session.capture_enabled);
  return {
    captureResume: blocked || (!session.pending_source && capturing),
    capturePause: blocked || !capturing,
    disconnectSource: blocked,
    operationMode: !!commandPending || capturing,
    resetSetup: blocked || !session.connected,
  };
}

/** Status line under the live picture. */
function liveOverlayStatus(packet) {
  if (!packet.capture_enabled) {
    return packet.config_version
      ? "Erfassung pausiert · aktuelle Vorschau ohne alte Track-/BIB-Overlays"
      : "Quelle bereit · aktuelle Vorschau, Erfassung noch nicht gestartet";
  }
  const picture =
    packet.image_kind === "analysis" ? "Aktuelle Erkennung" : "Warte auf erstes Analysebild";
  const section = packet.image_run_id?.slice(0, 8) || "—";
  const persons = (packet.tracks || []).length;
  // How far the shown analysis picture lags behind the newest source picture.
  const lag = Math.max(0, (packet.media_time || 0) - packet.image_time).toFixed(2);
  const mode = packet.mode === "test" ? "Test" : "Produktiv";
  return `${picture} · Abschnitt ${section} · ${persons} Personen · Bildrückstand ${lag} s · ${mode}`;
}

// ---------------------------------------------------------------- observations (/monitor)

/** Two decimals with an optional unit; "—" for a missing value. */
function formatNumber(number, suffix = "") {
  return Number.isFinite(number) ? `${number.toFixed(2)}${suffix}` : "—";
}

function formatMemory(bytes) {
  return Number.isFinite(bytes) ? `${(bytes / 1024 ** 3).toFixed(2)} GiB` : "—";
}

/** Total number of waiting OCR jobs, or "—" without telemetry. */
function pendingJobCount(jobs) {
  return jobs ? String(Object.values(jobs.pending).reduce((sum, count) => sum + count, 0)) : "—";
}

/**
 * Source address for the operator display. The API already masks passwords;
 * the user name is hidden here too and the default RTSP port is spelled out.
 */
function displayAddress(source) {
  if (source.kind === "file") return { address: source.url, protocol: "DATEI" };
  try {
    const parsed = new URL(source.url || "—");
    if (parsed.username) parsed.username = "***";
    if (parsed.password) parsed.password = "***";
    if (!parsed.port) parsed.port = String(source.port || 554);
    return { address: parsed.href, protocol: parsed.protocol.slice(0, -1).toUpperCase() };
  } catch {
    return { address: "Nicht verfügbar", protocol: "RTSP" };
  }
}

/** Event types shown in the observation history. */
const HISTORY_EVENTS = [
  "bib_reading",
  "bib_candidates_changed",
  "bib_plausible",
  "run_ended",
  "track_started",
  "track_ended",
  "track_identity_reset",
];

/**
 * History title of an event. `previous` is the last known BIB leader and status
 * of the same track, so that a change can be shown as correction.
 */
function eventTitle(event, previous) {
  const titles = {
    track_started: () => "Track begonnen",
    track_ended: () => "Track beendet",
    track_identity_reset: () =>
      "Trackidentität zurückgesetzt · frühere Lesungen bleiben in der Historie",
    bib_reading: () => `Lesung ${event.number}`,
    bib_plausible: () => `BIB ${event.bib} · plausible (Modellregel)`,
    run_ended: () => `Erfassungsabschnitt beendet · ${event.reason}`,
    bib_candidates_changed: () => {
      if (previous && previous.leader !== event.leader) {
        return `Korrektur ${previous.leader ?? "—"} → ${event.leader ?? "—"} · ${event.status}`;
      }
      let title = `BIB ${event.leader ?? "—"} · ${event.status}`;
      if (previous && previous.status !== event.status)
        title += ` · Status ${previous.status} → ${event.status}`;
      return title;
    },
  };
  return `${event.mode === "test" ? "[TEST] " : ""}${titles[event.type]()}`;
}

/** Text lines below a history entry. */
function historyLines(row) {
  const candidates = (row.candidates || [])
    .map(
      (candidate) =>
        `${candidate[0]}: ${candidate[1]} Bilder, Stütze ${formatNumber(candidate[2])}`,
    )
    .join("; ");
  const track = row.track_id === null ? "Laufende" : `Track T${row.track_id}`;
  const detail =
    row.type === "bib_reading"
      ? `OCR-Score ${formatNumber(row.score)} · ${row.producer} · Zuordnung ${row.reason} (Query T${row.query_track_id})`
      : candidates;
  return [
    `${row.recorded_at} · ${track} · #${row.sequence}`,
    `Bild ${formatNumber(row.media_time, " s")} · bekannt ${formatNumber(row.known_at, " s")}`,
    detail,
    `Abschnitt ${row.run_id} · Instanz ${row.epoch}`,
  ].filter(Boolean);
}

/** Key of a capture relevance decision; the event API rounds media times to milliseconds. */
function relevanceKey(run, trackId, time) {
  return JSON.stringify([run, trackId, Math.round(time * 1000)]);
}

/** Fold one event of a track into its row of the recent-observations list. */
function applyTrackEvent(row, event) {
  row.mode = event.mode;
  row.sequence = event.sequence;
  row.updated = event.known_at ?? row.updated;
  if (event.type === "track_identity_reset") {
    row.reading = null;
    row.decision = null;
    row.resetAt = event.media_time;
  }
  // Late work from an earlier identity remains auditable, but cannot label this identity.
  if (Number.isFinite(event.media_time) && event.media_time < row.resetAt) return;
  if (event.type === "bib_reading" && event.number != null && String(event.number) !== "")
    row.reading = event;
  if (event.type === "bib_candidates_changed") row.decision = event;
  if (event.type === "bib_plausible")
    row.decision = { ...event, leader: event.bib, status: "plausible" };
}

/** Derive the shown fields of a row from its events, track snapshot and relevance decisions. */
function completeTrackRow(row, run, { relevance, unrestrictedRuns, mode }) {
  const snapshot = row.snapshot;
  const bib = snapshot?.bib;
  // Hydrate retained tracks when the browser joined after their events left the ring.
  const snapshotIsNewer =
    bib &&
    bib.known_at != null &&
    bib.known_at >= row.resetAt &&
    (!row.decision || bib.known_at > row.decision.known_at);
  if (snapshotIsNewer) {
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
    ? relevance.get(relevanceKey(run, row.track_id, row.time))
    : null;
  // Without enabled areas every person counts as relevant.
  if (!row.relevance && unrestrictedRuns.has(run)) row.relevance = "relevant";
  row.updated ||= snapshot?.last_seen ?? 0;
  row.mode ??= mode;
}

/**
 * Tracks of one capture section for the recent-observations list, newest
 * first. A read-only projection of events and track snapshots of the current
 * service instance and source; nothing here changes a recognition decision.
 */
function projectRecentTracks(run, observed) {
  const { history, snapshots, runContexts, epoch, sourceId } = observed;
  const tracks = new Map();
  const rowFor = (id) => {
    if (!tracks.has(id)) {
      tracks.set(id, {
        track_id: id,
        reading: null,
        decision: null,
        sequence: 0,
        updated: 0,
        resetAt: -Infinity,
      });
    }
    return tracks.get(id);
  };
  for (const snapshot of snapshots.values()) {
    if (snapshot.run_id === run && runContexts.get(run)?.source_id === sourceId)
      rowFor(snapshot.track_id).snapshot = snapshot;
  }
  for (const event of history) {
    const ofThisTrackList =
      event.epoch === epoch &&
      event.source_id === sourceId &&
      event.run_id === run &&
      event.track_id != null;
    if (ofThisTrackList) applyTrackEvent(rowFor(event.track_id), event);
  }
  for (const row of tracks.values()) completeTrackRow(row, run, observed);
  return [...tracks.values()].sort(
    (a, b) => b.updated - a.updated || b.sequence - a.sequence || a.track_id - b.track_id,
  );
}

/** Rows matching the BIB filter ("all", "plausible", else: with reading) and the relevance filter. */
function filterRecent(rows, bibFilter, relevantOnly) {
  return rows.filter((row) => {
    const bibMatches =
      bibFilter === "all" || (bibFilter === "plausible" ? row.plausible : row.hasReading);
    return bibMatches && (!relevantOnly || row.relevance === "relevant");
  });
}

const RELEVANCE_LABELS = {
  relevant: "relevant",
  irrelevant: "irrelevant",
  unclear: "Relevanz unklar",
};

/** Texts of one entry of the recent-observations list. */
function recentRowText(row) {
  let number = "Keine Nummer gelesen";
  if (row.hasReading) number = "Nummer gelesen";
  if (row.number != null) number = `BIB ${row.number}`;

  let status = row.status;
  if (row.status === "reading_only") status = "Lesung · BIB-Status noch nicht verfügbar";
  if (row.status === "unresolved") status = "vorläufig (unresolved)";
  if (row.plausible) status = "plausibel";

  const relevance = RELEVANCE_LABELS[row.relevance] || "Relevanz nicht dokumentiert";

  const attempts = row.snapshot?.attempts;
  let diagnosis = "OCR-Versuche für diesen Track nicht dokumentiert";
  if (Number.isFinite(attempts)) diagnosis = `OCR versucht (${attempts}), keine zugeordnete Lesung`;
  if (attempts === 0) diagnosis = "Kein OCR-Versuch dokumentiert";
  if (row.hasReading) {
    diagnosis = row.plausible
      ? "Zahlenlesung vorhanden · plausibel nach Modellregel"
      : "Zahlenlesung vorhanden, noch nicht plausibel";
  }

  // A newer OCR reading that differs from the BIB decision is shown separately.
  const reading =
    row.reading && row.reading.number !== row.decision?.leader
      ? `Letzte OCR-Lesung: ${row.reading.number} · Bild ${formatNumber(row.reading.media_time, " s")} · Score ${formatNumber(row.reading.score)}`
      : null;

  return {
    title: `${row.mode === "test" ? "TEST · " : ""}${number}`,
    detail: `Track T${row.track_id} · ${status} · Bild ${formatNumber(row.time, " s")} · ${relevance}`,
    diagnosis,
    reading,
  };
}

/** Line in the BIB review dialog: decision known when the dialog opened and separate confirmations. */
function bibReviewState(row, confirmations) {
  const origin = row.snapshot?.active === false ? "Letzter gespeicherter" : "Beim Öffnen bekannter";
  const decision = `${row.decision?.leader ?? "—"} · ${row.status} · bekannt ab ${formatNumber(row.decision?.known_at, " s")}`;
  const confirmed = confirmations.length
    ? "Bestätigung(en): " +
      confirmations
        .map((event) => `${event.bib} ab ${formatNumber(event.known_at, " s")}`)
        .join("; ")
    : "Keine separate Bestätigung im verfügbaren Ereignisverlauf.";
  return `${origin} BIB-Stand: ${decision}. ${confirmed}`;
}

/** Content of the observation export file. */
function observationExport(state) {
  return {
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
  };
}

// ---------------------------------------------------------------- Node unit tests

if (typeof module === "object") {
  module.exports = {
    clamp,
    WHOLE_FRAME_ID,
    neutralConfig,
    newArea,
    wholeFrameArea,
    drawnAreas,
    setupHint,
    pointerToFrame,
    svgPoints,
    nearestEdge,
    areaPoints,
    clampShift,
    translatePoints,
    speedFromArrow,
    arrowHead,
    fitSize,
    trackColor,
    trackTitle,
    labelPlacement,
    videoSummary,
    fileBadge,
    runsForFile,
    inRunSection,
    overlayRunLabel,
    runListLabel,
    overlayView,
    sampleRequestDue,
    metricRows,
    comparisonRows,
    trackRows,
    missingRows,
    jobStatusText,
    captureState,
    sessionCanEdit,
    NEXT_STEP,
    workflowView,
    sessionStatusLine,
    sessionButtonsDisabled,
    liveOverlayStatus,
    formatNumber,
    formatMemory,
    pendingJobCount,
    displayAddress,
    HISTORY_EVENTS,
    eventTitle,
    historyLines,
    relevanceKey,
    projectRecentTracks,
    filterRecent,
    recentRowText,
    bibReviewState,
    observationExport,
  };
}
