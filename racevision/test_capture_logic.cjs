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
