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
  return [clamp((clientX - rect.left) / rect.width, 0, 1), clamp((clientY - rect.top) / rect.height, 0, 1)];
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
    const along = clamp(((point[0] - start[0]) * dx + (point[1] - start[1]) * dy) / (dx * dx + dy * dy), 0, 1);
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
    const kind = info.status === "audio_only" ? "Nur Ton / keine Videobilder" : "Segment nicht verwendbar";
    return `${kind} · ${info.warning}`;
  }
  const audio = info.audio.map((track) => track.codec + " " + track.channels + " Kanäle").join(", ") || "keiner";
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
  const text = info.status === "audio_only" ? "⚠ Nur Ton / keine Videobilder" : "⚠ Datei nicht verwendbar";
  return { text, warning: true };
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
  };
}
