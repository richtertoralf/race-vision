// Unit tests for the pure functions of the capture pages (racevision/static/capture-logic.js).
// Run: node --test racevision/test_capture_logic.cjs (also run by test_capture_logic.py).
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const logic = require("./static/capture-logic.js");

const close = (actual, expected, epsilon = 1e-9) =>
  assert.ok(Math.abs(actual - expected) < epsilon, `${actual} != ${expected}`);

test("new areas carry the default rules", () => {
  const area = logic.newArea("a", "Bereich 1", [[0, 0], [1, 0], [1, 1]]);
  assert.deepEqual(area, {
    id: "a", name: "Bereich 1", enabled: true, polygon: [[0, 0], [1, 0], [1, 1]], direction: null,
    angle_tolerance: 60, speed: null, stationary: false, stationary_max: 0.02, line: null,
  });
  const whole = logic.wholeFrameArea([[0.1, 0.5], [0.9, 0.5]]);
  assert.equal(whole.id, logic.WHOLE_FRAME_ID);
  assert.deepEqual(whole.polygon, [[0, 0], [1, 0], [1, 1], [0, 1]]);
  assert.deepEqual(whole.direction, [[0.1, 0.5], [0.9, 0.5]]);
});

test("neutral configurations are independent copies", () => {
  const first = logic.neutralConfig();
  first.areas.push("x");
  assert.deepEqual(logic.neutralConfig().areas, []);
});

test("setup hint names region and direction", () => {
  const config = logic.neutralConfig();
  assert.equal(logic.setupHint(config), "Gesamtes Bild · alle Richtungen. Wird beim Start automatisch übernommen.");
  config.areas.push(logic.wholeFrameArea([[0, 0], [1, 0]]));
  assert.equal(logic.setupHint(config), "Gesamtes Bild · Richtungsprüfung eingerichtet. Wird beim Start automatisch übernommen.");
  config.areas.push(logic.newArea("b", "B", [[0, 0], [1, 0], [1, 1]]));
  assert.ok(logic.setupHint(config).startsWith("Bereich eingerichtet"));
  assert.deepEqual(logic.drawnAreas(config).map((area) => area.id), ["b"]);
});

test("pointer positions are normalized and clamped to the frame", () => {
  const rect = { left: 100, top: 50, width: 200, height: 100 };
  assert.deepEqual(logic.pointerToFrame(150, 75, rect), [0.25, 0.25]);
  assert.deepEqual(logic.pointerToFrame(0, 500, rect), [0, 1]);
});

test("svg points scale to the 0..1000 view box", () => {
  assert.equal(logic.svgPoints([[0, 0.5], [1, 0.25]]), "0,500 1000,250");
});

test("nearest edge finds the edge to split", () => {
  const square = [[0, 0], [1, 0], [1, 1], [0, 1]];
  assert.equal(logic.nearestEdge(square, [0.5, 0.05]), 0);
  assert.equal(logic.nearestEdge(square, [0.95, 0.5]), 1);
  assert.equal(logic.nearestEdge(square, [0.5, 0.9]), 2);
  assert.equal(logic.nearestEdge(square, [0.02, 0.6]), 3);
});

test("moving an area keeps all points inside the frame", () => {
  const area = { polygon: [[0.2, 0.2], [0.6, 0.2], [0.6, 0.5]], direction: [[0.3, 0.3], [0.9, 0.3]], line: null };
  const points = logic.areaPoints(area);
  assert.equal(points.length, 5);
  const [dx, dy] = logic.clampShift(points, 0.5, -0.5);
  close(dx, 0.1);
  close(dy, -0.2);
  assert.deepEqual(logic.clampShift(points, 0.05, 0.1), [0.05, 0.1]);
  assert.deepEqual(logic.translatePoints([[0.1, 0.2]], 0.1, 0.1).map((p) => p.map((v) => +v.toFixed(6))), [[0.2, 0.3]]);
});

test("speed range follows the arrow length in frame heights", () => {
  // 16:9 frame, arrow over 0.45 frame widths = 0.8 frame heights.
  assert.deepEqual(logic.speedFromArrow([[0.1, 0.5], [0.55, 0.5]], 16 / 9), { min: 0.4, max: 1.2 });
  assert.deepEqual(logic.speedFromArrow([[0.5, 0.2], [0.5, 0.6]], 2), { min: 0.2, max: 0.6 });
});

test("arrow head sits at 82 % of the arrow", () => {
  assert.equal(logic.arrowHead([[0.5, 0.5], [0.5, 0.5]], 1), null);
  const [tip, left, right] = logic.arrowHead([[0, 0.5], [1, 0.5]], 1);
  close(tip[0], 0.82);
  close(tip[1], 0.5);
  close(left[0], 0.785);
  close(right[0], 0.785);
  close(left[1], 0.515);
  close(right[1], 0.485);
});

test("stage size keeps the aspect ratio inside the free space", () => {
  const wide = logic.fitSize(1600, 600, 16 / 9);
  close(wide.width, 1066.6666666, 1e-6);
  close(wide.height, 600);
  assert.deepEqual(logic.fitSize(800, 900, 2), { width: 800, height: 400 });
  assert.equal(logic.fitSize(0, 0, 2).width, 1);
});

test("track colors and titles", () => {
  assert.equal(logic.trackColor("relevant"), "#5beba8");
  assert.equal(logic.trackColor(undefined), "#ccc");
  assert.equal(logic.trackTitle({ track_id: 3 }), "T3 · keine BIB · Relevanz unbekannt");
  assert.equal(
    logic.trackTitle({ track_id: 4, bib: { leader: 17, status: "plausible" }, decision: { relevance: "relevant" } }),
    "T4 · BIB 17 · plausibel (Modellregel) · relevant",
  );
  assert.equal(logic.trackTitle({ track_id: 5, bib: { leader: 0, status: "unresolved" } }), "T5 · BIB 0 · vorläufig · Relevanz unbekannt");
});

test("track labels go above the box when there is room", () => {
  const frame = { width: 1000, height: 500 };
  const stage = { width: 500, height: 250 };
  const label = { width: 60, height: 25 };
  assert.deepEqual(logic.labelPlacement([100, 200, 200, 400], frame, stage, label), { x: 50, y: 72, scale: 1 });
  // No room above: at the top edge of the box; right edge clamps into the stage.
  assert.deepEqual(logic.labelPlacement([990, 10, 1000, 100], frame, stage, label), { x: 440, y: 5, scale: 1 });
  // A stage narrower than the label shrinks it.
  assert.equal(logic.labelPlacement([0, 0, 1, 1], frame, { width: 30, height: 250 }, label).scale, 0.5);
});

test("video summaries", () => {
  const info = {
    status: "video", width: 1280, height: 720, video_codec: "h264", fps: 25, duration: 12.345,
    audio: [{ codec: "aac", channels: 2 }], warning: "",
  };
  assert.equal(
    logic.videoSummary(info),
    "1280 × 720 · h264 · 25.00 Bilder/s (Mittel) · 12.35 s · Ton: aac 2 Kanäle · Original unverändert. ",
  );
  assert.ok(logic.videoSummary({ ...info, audio: [] }).includes("Ton: keiner"));
  assert.equal(logic.videoSummary({ status: "audio_only", warning: "w" }), "Nur Ton / keine Videobilder · w");
  assert.equal(logic.videoSummary({ status: "broken", warning: "w" }), "Segment nicht verwendbar · w");
});

test("file badges", () => {
  const info = { status: "video", width: 1280, height: 720, video_codec: "h264", duration: 3.04, warning: "" };
  assert.deepEqual(logic.fileBadge(info), { text: "3.0 s · 1280×720 · h264", warning: false });
  assert.deepEqual(logic.fileBadge({ ...info, warning: "gap" }), {
    text: "3.0 s · 1280×720 · h264 · ⚠ Bildlücken / Tonüberhang möglich", warning: true,
  });
  assert.deepEqual(logic.fileBadge({ status: "audio_only" }), { text: "⚠ Nur Ton / keine Videobilder", warning: true });
  assert.deepEqual(logic.fileBadge({ status: "unusable" }), { text: "⚠ Datei nicht verwendbar", warning: true });
});

// ---------------------------------------------------------------- test-run comparison

const storedRun = (overrides = {}) => ({
  id: "abcdef0123456789", path: "/v/a.mp4", state: "completed", variant: "reference", source_stat: { size: 42 },
  start: 10, duration: 5, source_start: 100, analysis_hz: 4, created_at: "2026-11-01T10:00:00", ...overrides,
});

test("overlay candidates are runs of exactly this file", () => {
  const runs = [
    storedRun({ id: "a" }),
    storedRun({ id: "b", path: "/v/other.mp4" }),
    storedRun({ id: "c", source_stat: { size: 43 } }),
    storedRun({ id: "d", state: "queued" }),
    storedRun({ id: "e", state: "running" }),
  ];
  assert.deepEqual(logic.runsForFile(runs, "/v/a.mp4", 42).map((run) => run.id), ["a", "e"]);
});

test("run section and labels", () => {
  const run = storedRun();
  assert.equal(logic.inRunSection(run, 10), true);
  assert.equal(logic.inRunSection(run, 15), false);
  assert.equal(logic.inRunSection(run, 9.99), false);
  assert.equal(logic.overlayRunLabel(run), "A: Referenz · 10.0–15.0 s · completed · abcdef01");
  assert.equal(logic.overlayRunLabel(storedRun({ variant: "configured" })).slice(0, 15), "B: konfiguriert");
  assert.equal(logic.runListLabel(run), "2026-11-01T10:00:00 · reference · completed · abcdef01");
});

test("overlay view uses a sample only within one analysis interval", () => {
  const run = storedRun();
  const tracks = [{ track_id: 1 }, { track_id: 2 }];
  const sample = { media_time: 112, tracks };
  // Position 12 s in the file = media time 112 s; 4 Hz -> tolerance 0.25 s.
  const near = logic.overlayView(run, sample, 12.2, true);
  assert.equal(near.tracks, tracks);
  assert.equal(near.status, "Referenz abcdef01 · Analysebild 112.000 s · 2 Personen · gespeicherte OCR, keine neue Inferenz");
  const far = logic.overlayView(run, sample, 12.3, true);
  assert.deepEqual(far.tracks, []);
  assert.equal(far.status, "Keine zeitnahen Analysedaten an dieser Position · Testlauf abcdef01");
  assert.ok(logic.overlayView({ ...run, state: "running" }, null, 12, true).status.endsWith("(wird noch verarbeitet)"));
  assert.equal(logic.overlayView(run, sample, 20, true).status, "Außerhalb des analysierten Abschnitts 10.0–15.0 s · Testlauf abcdef01");
  assert.equal(logic.overlayView(null, null, 12, true).status, "Overlay ausgeschaltet.");
  assert.ok(logic.overlayView(null, null, 12, false).status.startsWith("Für diese Datei liegen keine"));
});

test("sample requests are rate limited and not repeated for finished runs", () => {
  const run = storedRun();
  const base = { force: false, now: 1000, lastRequest: 0, lastTarget: null, hasSample: false };
  assert.equal(logic.sampleRequestDue(run, 12, base), true);
  // 4 Hz -> 250 ms interval.
  assert.equal(logic.sampleRequestDue(run, 12, { ...base, lastRequest: 800 }), false);
  assert.equal(logic.sampleRequestDue(run, 12, { ...base, lastRequest: 800, force: true }), true);
  const samePosition = { ...base, lastTarget: 12, hasSample: true };
  assert.equal(logic.sampleRequestDue(run, 12, samePosition), false);
  assert.equal(logic.sampleRequestDue({ ...run, state: "running" }, 12, samePosition), true);
  assert.equal(logic.sampleRequestDue({ ...run, analysis_hz: 50 }, 12, { ...base, lastRequest: 850 }), false);
});

test("metric rows keep labels and formats", () => {
  const run = storedRun({
    metrics: {
      tracks: 11, frames: 8, wall_s: 1.234, sampled_peak_rss_bytes: 1048576 * 2.5,
      classification_tracks: { inside: 3, outside: 9, relevant: 2 }, queue_wait_wall_s: { p95: 0.12345 },
    },
    quality_counts: { ok: 1 },
  });
  const rows = Object.fromEntries(logic.metricRows(run));
  assert.equal(logic.metricRows(run).length, 26);
  assert.equal(rows["Tracks"], 11);
  assert.equal(rows["Laufzeit s"], "1.23");
  assert.equal(rows["RAM Prozess (Stichprobe MiB)"], "2.5");
  assert.equal(rows["RAM mit Kindprozessen (Stichprobe MiB)"], null);
  assert.equal(rows["Queue Wartezeit p95 s"], "0.123");
  assert.equal(rows["Tracks innerhalb / außerhalb"], "3 / 9");
  assert.equal(rows["Tracks relevant / irrelevant / unklar"], "2 / 0 / 0");
  assert.equal(rows["Geprüfte Meldungen"], '{"ok":1}');
  assert.equal(rows["Prozess-CPU s"], undefined);
  assert.equal(rows["Fehler"], "—");
  assert.deepEqual(logic.metricRows({ state: "failed", variant: "x", error: "boom" }).at(-1), ["Fehler", "boom"]);
});

test("comparison, track and missing rows", () => {
  const a = storedRun({ metrics: { tracks: 3 } });
  const b = storedRun({ variant: "configured", metrics: { tracks: 5 } });
  const rows = logic.comparisonRows(a, b);
  assert.deepEqual(rows[1], ["Variante", "reference", "configured"]);
  assert.deepEqual(rows[2], ["Tracks", 3, 5]);
  const tracks = { 7: { track_id: 7, inside: true, outside: true, states: ["relevant", "unclear"], crossings: [1] } };
  assert.deepEqual(logic.trackRows({ tracks }), [[7, "innen außen", "relevant, unclear", 1]]);
  assert.deepEqual(logic.missingRows([{ number: 12, track_id: 3, media_time: 4.567 }]), [
    ["12 / T3 / 4.57 s", "unklar", "Verlustkandidat: physische Zuordnung visuell prüfen"],
  ]);
});

test("job status text", () => {
  assert.equal(logic.jobStatusText({ current: null, ready: true }), "Kein Vergleichsauftrag · Modelle bereit");
  assert.equal(logic.jobStatusText({ ready: false }), "Kein Vergleichsauftrag · Modelle werden bereitgestellt");
  assert.equal(
    logic.jobStatusText({ current: { state: "running", variant: "pair", frames: 4 } }),
    "running · pair · 4 Bilder · 0 OCR ",
  );
});

// ---------------------------------------------------------------- capture session

const liveSession = (overrides = {}) => ({
  connected: true, capture_enabled: false, config_version: null, busy: false, mode: "test",
  source_open: true, pending_source: null, error: null, source: { kind: "file", value: "/v/lauf.mp4" }, ...overrides,
});

test("capture state follows connection, acquisition and stored rules", () => {
  assert.equal(logic.captureState(null), "none");
  assert.equal(logic.captureState(liveSession({ connected: false })), "none");
  assert.equal(logic.captureState(liveSession()), "ready");
  assert.equal(logic.captureState(liveSession({ capture_enabled: true })), "running");
  assert.equal(logic.captureState(liveSession({ config_version: "v1" })), "paused");
});

test("editing needs an open, paused source and no pending command", () => {
  assert.equal(logic.sessionCanEdit(liveSession(), false), true);
  assert.equal(logic.sessionCanEdit(liveSession(), true), false);
  assert.equal(logic.sessionCanEdit(liveSession({ capture_enabled: true }), false), false);
  assert.equal(logic.sessionCanEdit(liveSession({ busy: true }), false), false);
  assert.equal(logic.sessionCanEdit(liveSession({ connected: false }), false), false);
  assert.equal(logic.sessionCanEdit(null, false), false);
});

test("workflow header texts", () => {
  const none = logic.workflowView(null);
  assert.equal(none.state, "none");
  assert.equal(none.headline, "QUELLE GETRENNT");
  assert.equal(none.nextStep, logic.NEXT_STEP.none);
  assert.equal(none.sourceSummary, "Quelle auswählen");
  assert.equal(none.connecting, false);

  const running = logic.workflowView(liveSession({ capture_enabled: true, mode: "production" }));
  assert.equal(running.headline, "LIVE / PRODUKTIV – API-Freigabe aktiv");
  assert.equal(running.operating, "production");
  assert.equal(running.badge, "PRODUKTIV");
  assert.equal(running.sourceSummary, "lauf.mp4 · Quelle ändern");
  assert.equal(logic.workflowView(liveSession({ capture_enabled: true })).operating, "test");
  assert.equal(logic.workflowView(liveSession({ config_version: "v" })).operating, "paused");

  const connecting = logic.workflowView(liveSession({ connected: false, source_open: true }));
  assert.equal(connecting.connecting, true);
  assert.equal(connecting.headline, "Quelle wird geöffnet …");
  // A test run outranks connecting; a source error outranks the test-run hint.
  const busy = logic.workflowView(liveSession({ connected: false, busy: true }));
  assert.equal(busy.headline, "Testlauf läuft");
  assert.equal(busy.nextStep, "Fortschritt und Ergebnisse unter Testlauf-Vergleich.");
  const failed = logic.workflowView(liveSession({ connected: false, busy: true, error: "x" }));
  assert.ok(failed.nextStep.startsWith("Quelle nicht verfügbar"));
  assert.equal(logic.workflowView(liveSession({ source: { kind: "rtsp", value: "r" } })).sourceSummary, "RTSP-Kamera · Quelle ändern");
});

test("session status line", () => {
  assert.equal(logic.sessionStatusLine(liveSession()), "Erfassung pausiert · Bild läuft weiter · TEST – keine Consumer-Freigabe · Datei: /v/lauf.mp4");
  assert.equal(
    logic.sessionStatusLine(liveSession({ capture_enabled: true, mode: "production", config_version: "0123456789", error: "kaputt" })),
    "Erfassung aktiv · PRODUKTIV · Datei: /v/lauf.mp4 · Regeln 01234567 · kaputt",
  );
  assert.ok(logic.sessionStatusLine(liveSession({ connected: false })).startsWith("Quelle getrennt"));
  assert.ok(logic.sessionStatusLine(liveSession({ pending_source: {} })).startsWith("Quelle wird geöffnet"));
});

test("session buttons", () => {
  assert.deepEqual(logic.sessionButtonsDisabled(liveSession(), false), {
    captureResume: false, capturePause: true, disconnectSource: false, operationMode: false, resetSetup: false,
  });
  assert.deepEqual(logic.sessionButtonsDisabled(liveSession({ capture_enabled: true }), false), {
    captureResume: true, capturePause: false, disconnectSource: false, operationMode: true, resetSetup: false,
  });
  const pending = logic.sessionButtonsDisabled(liveSession(), true);
  assert.ok(Object.values(pending).every(Boolean));
  assert.equal(logic.sessionButtonsDisabled(liveSession({ capture_enabled: true, pending_source: {} }), false).captureResume, false);
  assert.equal(logic.sessionButtonsDisabled(liveSession({ connected: false }), false).resetSetup, true);
});

test("live overlay status", () => {
  const packet = {
    capture_enabled: true, image_kind: "analysis", image_run_id: "run123456789", tracks: [{}, {}],
    media_time: 10.5, image_time: 10.2, mode: "test",
  };
  assert.equal(logic.liveOverlayStatus(packet), "Aktuelle Erkennung · Abschnitt run12345 · 2 Personen · Bildrückstand 0.30 s · Test");
  assert.equal(
    logic.liveOverlayStatus({ ...packet, image_kind: "preview", image_run_id: null, tracks: undefined, media_time: 0, mode: "production" }),
    "Warte auf erstes Analysebild · Abschnitt — · 0 Personen · Bildrückstand 0.00 s · Produktiv",
  );
  assert.ok(logic.liveOverlayStatus({ capture_enabled: false, config_version: "v" }).startsWith("Erfassung pausiert"));
  assert.ok(logic.liveOverlayStatus({ capture_enabled: false }).startsWith("Quelle bereit"));
});
