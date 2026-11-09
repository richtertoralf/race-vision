"use strict";
/* Shared part of the monitor page: video stage, region editor, file picker and
   templates. One page serves the capture (/monitor, page script monitor.js) and
   the offline test-run comparison (/testlauf, testlauf.js); elements with
   data-page belong to one of them only. Calculations live in capture-logic.js.

   State ownership
     editor   the edited capture configuration and the editor interaction.
              Only this file changes it; pages replace the configuration with
              useConfig() and may read everything else.
     media    what the stage shows. Pages may replace media.video (description
              of the shown source); tracks change through showTracks().
     latest   request numbers that let slow responses be ignored.

   The page script calls startStage(hooks) with:
     page                 "monitor" or "testlauf"
     canEdit()            editing allowed now
     lockedHint           notice when editing is not allowed
     render()             refresh page state after a stage change
     beforeSelect(), afterSelect()   around choosing a video file
     mediaMoved(t, force) the shown file position changed (overlays); t is null
                          while the player seeks
     remote(), remoteMedia(change)   media is driven by the server session */

const hooks = {
  canEdit: () => false,
  lockedHint: "",
  render() {},
  beforeSelect() {},
  afterSelect() {},
  mediaMoved() {},
  remote: () => false,
  async remoteMedia() {},
};

const editor = {
  config: neutralConfig(),
  selectedId: null, // id of the selected area
  vertex: null, // index of the selected polygon corner
  mode: null, // "polygon" while drawing a new area, "insert" while adding a corner
  draft: [], // corners of the polygon being drawn
  drag: null, // pointer drag in progress: {kind, index, start, original}
};

const media = {
  video: null, // probed file or session picture: width, height, status, duration, fps, …
  tracks: [], // person boxes drawn over the picture
  pendingSeek: null, // position to apply once the player knows the file
};

// Every loader takes a new number; a response whose number is no longer the
// latest is dropped, so a slow answer cannot overwrite a newer choice.
const latest = { image: 0, selection: 0, browse: 0 };

let templateDeletePending = false;

const SVG_NS = "http://www.w3.org/2000/svg";
const GROUP_LABELS = {
  "start-live": "Startkamera · Originalbilder",
  "course-live": "Streckenkamera · Originalbilder",
  "finish-live": "Zielkamera · Originalbilder",
  "master-program": "Programmvideo · mit LPE-Grafiken, getrennte Segmente; Lücken möglich",
};

// ---------------------------------------------------------------- small helpers

const api = (route, data) => request(`/api/v1/capture/${route}`, data);

function note(text, error = false) {
  $("notice").textContent = text;
  $("notice").title = text;
  $("notice").classList.toggle("error", error);
}

/** Wrap an event handler so that a failure is shown as notice instead of lost. */
const safely =
  (handler) =>
  async (...args) => {
    try {
      await handler(...args);
    } catch (error) {
      note(error.message, true);
    }
  };

const selectedArea = () => editor.config.areas.find((area) => area.id === editor.selectedId);

/** Source pixels of the shown picture. */
function frameSize() {
  return {
    width: media.video?.width || $("frame").naturalWidth,
    height: media.video?.height || $("frame").naturalHeight,
  };
}

function frameAspect() {
  const { width, height } = frameSize();
  return width / height;
}

// ---------------------------------------------------------------- editor state changes

/** Replace the edited configuration; selection and unfinished drawing are discarded. */
function useConfig(config, { keepSelection = false } = {}) {
  const keep = keepSelection && config.areas.some((area) => area.id === editor.selectedId);
  editor.config = config;
  editor.selectedId = keep ? editor.selectedId : config.areas[0]?.id;
  editor.vertex = null;
  editor.mode = null;
  editor.draft = [];
  editor.drag = null;
  sync();
}

function selectArea(id) {
  editor.selectedId = id;
  editor.vertex = null;
  sync();
}

/** Show person boxes over the picture. */
function showTracks(tracks) {
  media.tracks = tracks;
  draw();
}

/** Start choosing what the stage shows; returns the number to check later with isLatestSelection(). */
function beginSelection() {
  return ++latest.selection;
}

const isLatestSelection = (selection) => selection === latest.selection;

// ---------------------------------------------------------------- drawing

function svgElement(tag, attributes) {
  const element = document.createElementNS(SVG_NS, tag);
  for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
  return element;
}

/** Create an SVG element in the overlay. */
function svg(tag, attributes) {
  const element = svgElement(tag, attributes);
  $("overlay").append(element);
  return element;
}

function pointerPosition(event) {
  return pointerToFrame(event.clientX, event.clientY, $("overlay").getBoundingClientRect());
}

/** Redraw the overlay: areas, the polygon being drawn and person boxes. */
function draw() {
  fitStage();
  $("overlay").replaceChildren();
  drawArrowMarker();
  for (const area of editor.config.areas) drawArea(area);
  if (editor.draft.length) {
    svg("polyline", {
      points: svgPoints(editor.draft),
      fill: "none",
      stroke: "#fff",
      "stroke-width": 3,
    });
  }
  const frame = frameSize();
  for (const track of media.tracks) drawTrack(track, frame);
}

function drawArrowMarker() {
  const marker = svgElement("marker", {
    id: "arrow",
    viewBox: "0 0 10 10",
    refX: 8,
    refY: 5,
    markerWidth: 6,
    markerHeight: 6,
    orient: "auto-start-reverse",
  });
  marker.append(svgElement("path", { d: "M 0 0 L 10 5 L 0 10 z", fill: "#7bdeff" }));
  svg("defs", {}).append(marker);
}

function drawArea(area) {
  const isSelected = area.id === editor.selectedId;
  if (area.id !== WHOLE_FRAME_ID) {
    svg("polygon", {
      points: svgPoints(area.polygon),
      fill: area.enabled ? "#2aa9a522" : "#88888811",
      stroke: isSelected ? "#7bdeff" : "#96a8bb",
      "stroke-width": 3,
      "stroke-dasharray": area.enabled ? "" : "8 6",
      "data-area": area.id,
    });
  }
  for (const kind of ["direction", "line"]) {
    if (!area[kind]) continue;
    const [from, to] = area[kind];
    svg("line", {
      x1: from[0] * 1000,
      y1: from[1] * 1000,
      x2: to[0] * 1000,
      y2: to[1] * 1000,
      stroke: kind === "line" ? "#f9c86a" : "#7bdeff",
      "stroke-width": 4,
      "marker-end": kind === "direction" ? "url(#arrow)" : "",
      "data-area": area.id,
    });
  }
  if (area.direction) {
    const head = arrowHead(area.direction, frameAspect());
    if (head)
      svg("polygon", { points: svgPoints(head), fill: "#7bdeff", "pointer-events": "none" });
  }
  if (isSelected) drawHandles(area);
}

/** Draggable corner handles of the selected area. */
function drawHandles(area) {
  const handles = [
    ["polygon", area.id === WHOLE_FRAME_ID ? null : area.polygon],
    ["direction", area.direction],
    ["line", area.line],
  ];
  for (const [kind, points] of handles) {
    if (!points) continue;
    points.forEach((point, index) => {
      svg("circle", {
        cx: point[0] * 1000,
        cy: point[1] * 1000,
        r: 8,
        fill: kind === "polygon" && editor.vertex === index ? "#fff" : "#172432",
        stroke: kind === "line" ? "#f9c86a" : "#7bdeff",
        "stroke-width": 3,
        "data-area": area.id,
        "data-kind": kind,
        "data-index": index,
      });
    });
  }
}

/** Person box, label and movement vector of one track. Box coordinates are source pixels. */
function drawTrack(track, frame) {
  const [x1, y1, x2, y2] = track.bbox;
  const decision = track.decision || {};
  const color = trackColor(decision.relevance);
  svg("rect", {
    class: "personBox",
    x: (x1 / frame.width) * 1000,
    y: (y1 / frame.height) * 1000,
    width: ((x2 - x1) / frame.width) * 1000,
    height: ((y2 - y1) / frame.height) * 1000,
    fill: "none",
    stroke: color,
    "stroke-width": 2,
    "pointer-events": "none",
  });
  drawTrackLabel(track, color, frame);
  if (decision.velocity && decision.point) {
    // Velocity is in frame heights per second; the line shows half a second.
    const [x, y] = decision.point;
    const [vx, vy] = decision.velocity;
    svg("line", {
      x1: x * 1000,
      y1: y * 1000,
      x2: (x + ((vx * frame.height) / frame.width) * 0.5) * 1000,
      y2: (y + vy * 0.5) * 1000,
      stroke: color,
      "stroke-width": 3,
      "pointer-events": "none",
    });
  }
}

// Label sizes are screen pixels, independent of source resolution or SVG stretching.
function drawTrackLabel(track, color, frame) {
  const stage = $("stage").getBoundingClientRect();
  if (!stage.width || !stage.height) return;
  const hasBib = track.bib?.leader != null;
  const confirmed = track.bib?.status === "plausible";

  const title = svgElement("title", {});
  title.textContent = trackTitle(track);
  const background = svgElement("rect", {
    class: "trackLabelBackground",
    fill: "#101722",
    "fill-opacity": 0.94,
    stroke: color,
    rx: 4,
  });
  const label = svgElement("text", { class: "trackLabel", x: 5, y: hasBib ? 24 : 18 });
  const main = svgElement("tspan", { class: hasBib ? "trackBib" : "trackMeta", fill: color });
  main.textContent = hasBib ? `BIB ${track.bib.leader}` : `T${track.track_id}`;
  label.append(main);
  if (hasBib) {
    const meta = svgElement("tspan", { class: "trackMeta", fill: "#fff" });
    meta.textContent = `  T${track.track_id} ${confirmed ? "✓" : "?"}`;
    label.append(meta);
  }
  const group = svg("g", { "pointer-events": "none", class: "trackAnnotation" });
  group.append(title, background, label);

  // The text size is known only once the label is in the document.
  const size = { width: label.getBBox().width + 10, height: hasBib ? 32 : 25 };
  background.setAttribute("width", size.width);
  background.setAttribute("height", size.height);
  const { x, y, scale } = labelPlacement(track.bbox, frame, stage, size);
  group.setAttribute(
    "transform",
    `translate(${(x / stage.width) * 1000} ${(y / stage.height) * 1000}) ` +
      `scale(${(scale * 1000) / stage.width} ${(scale * 1000) / stage.height})`,
  );
}

function fitStage() {
  const space = $("videoSpace");
  if (!space) return;
  const { width, height } = frameSize();
  const size = fitSize(space.clientWidth, space.clientHeight, (width || 1280) / (height || 720));
  $("stage").style.width = size.width + "px";
  $("stage").style.height = size.height + "px";
}

// ---------------------------------------------------------------- editor panel

/** Show the editor state in the panel, redraw and let the page update. */
function sync() {
  renderAreaList();
  renderAreaForm(selectedArea());
  $("motionWindow").value = editor.config.motion_window;
  $("minObservation").value = editor.config.min_observation;
  $("maxGap").value = editor.config.max_gap;
  $("editHint").textContent = setupHint(editor.config);
  draw();
  hooks.render();
}

function renderAreaList() {
  $("areas").replaceChildren();
  for (const area of drawnAreas(editor.config)) {
    const button = el("button", `${area.enabled ? "●" : "○"} ${area.name}`, $("areas"));
    button.classList.toggle("selected", area.id === editor.selectedId);
    button.onclick = () => selectArea(area.id);
  }
}

function renderAreaForm(area) {
  $("areaForm").hidden = !area || area.id === WHOLE_FRAME_ID;
  $("directionEnabled").checked = !!area?.direction;
  $("finishArea").disabled = editor.draft.length < 3;
  $("removePoint").disabled = !canRemoveCorner(area);
  // Without an area the rule fields show the defaults of a new area.
  $("angle").value = area ? area.angle_tolerance : 60;
  $("speedEnabled").checked = !!area?.speed;
  $("speedMin").value = area?.speed?.min ?? 0;
  $("speedMax").value = area?.speed?.max ?? 0.3;
  $("stationary").checked = !!area?.stationary;
  $("stationaryMax").value = area ? area.stationary_max : 0.02;
  $("lineEnabled").checked = !!area?.line;
  if (area) {
    $("areaName").value = area.name;
    $("areaEnabled").checked = area.enabled;
  }
}

const canRemoveCorner = (area) => !!area && editor.vertex !== null && area.polygon.length > 3;

/** Enable the editor controls exactly when the page allows editing. */
function lockEditor() {
  const locked = !hooks.canEdit();
  const area = selectedArea();
  templateControls();
  $("newArea").disabled = locked;
  $("finishArea").disabled = locked || editor.draft.length < 3;
  $("finishArea").hidden = editor.mode !== "polygon";
  $("insertPoint").disabled = locked || !area;
  $("deleteArea").disabled = locked || !area;
  $("removePoint").disabled = locked || !canRemoveCorner(area);
  $("directionEnabled").disabled = locked;
  $("wholeImage").disabled = locked;
  for (const input of document.querySelectorAll("#regionEditor input,#expertSettings input")) {
    input.disabled = locked;
  }
}

// ---------------------------------------------------------------- pointer editing

function onOverlayPointerDown(event) {
  if (!hooks.canEdit()) {
    note(hooks.lockedHint, true);
    return;
  }
  $("player").pause();
  const point = pointerPosition(event);
  if (editor.mode === "polygon") {
    editor.draft.push(point);
    sync();
    return;
  }
  const area = selectedArea();
  if (editor.mode === "insert" && area) {
    insertCorner(area, point);
    return;
  }
  startDrag(event, point);
}

function insertCorner(area, point) {
  const index = nearestEdge(area.polygon, point) + 1;
  area.polygon.splice(index, 0, point);
  editor.vertex = index;
  editor.mode = null;
  sync();
}

/** Grab an area (move) or one of its handles. */
function startDrag(event, point) {
  const id = event.target.dataset.area;
  if (!id) return;
  editor.selectedId = id;
  const kind = event.target.dataset.kind;
  const index = Number(event.target.dataset.index);
  editor.vertex = kind === "polygon" ? index : null;
  editor.drag = {
    kind: kind || "move",
    index,
    start: point,
    original: structuredClone(selectedArea()),
  };
  $("overlay").setPointerCapture(event.pointerId);
  sync();
}

function onOverlayPointerMove(event) {
  const drag = editor.drag;
  if (!drag) return;
  const point = pointerPosition(event);
  const area = selectedArea();
  if (drag.kind === "move") {
    const [dx, dy] = clampShift(
      areaPoints(drag.original),
      point[0] - drag.start[0],
      point[1] - drag.start[1],
    );
    for (const key of ["polygon", "direction", "line"]) {
      if (drag.original[key]) area[key] = translatePoints(drag.original[key], dx, dy);
    }
  } else {
    area[drag.kind][drag.index] = point;
    if (drag.kind === "direction") matchSpeedToArrow(area);
  }
  draw();
}

/** A speed rule follows the arrow length while the arrow is edited. */
function matchSpeedToArrow(area) {
  if (area.speed && area.direction) area.speed = speedFromArrow(area.direction, frameAspect());
}

$("overlay").addEventListener("pointerdown", onOverlayPointerDown);
$("overlay").addEventListener("pointermove", onOverlayPointerMove);
$("overlay").addEventListener("pointerup", () => {
  editor.drag = null;
  sync();
});
$("overlay").addEventListener("pointercancel", () => {
  editor.drag = null;
});

// ---------------------------------------------------------------- editor buttons and fields

function newAreaId() {
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), (byte) =>
    byte.toString(16).padStart(2, "0"),
  ).join("");
}

$("newArea").onclick = () => {
  $("player").pause();
  editor.mode = "polygon";
  editor.draft = [];
  $("finishArea").hidden = false;
  note("Eckpunkte im Bild anklicken, dann Polygon abschließen.");
};

$("finishArea").onclick = () => {
  if (editor.draft.length < 3) return;
  // A direction set for the whole frame carries over to the first drawn area.
  const config = editor.config;
  const inherited = config.areas.find((area) => area.id === WHOLE_FRAME_ID)?.direction;
  config.areas = drawnAreas(config);
  const id = newAreaId();
  config.areas.push(
    newArea(id, `Bereich ${config.areas.length + 1}`, editor.draft, inherited || null),
  );
  editor.selectedId = id;
  editor.draft = [];
  editor.mode = null;
  sync();
};

$("wholeImage").onclick = () => {
  // Drop all areas; a set direction is kept for the whole frame.
  const direction = selectedArea()?.direction;
  const config = neutralConfig();
  if (direction) config.areas = [wholeFrameArea(direction)];
  useConfig(config);
};

$("insertPoint").onclick = () => {
  if (!selectedArea()) return;
  editor.mode = "insert";
  note("Neue Position an einer Polygonkante anklicken.");
};

$("removePoint").onclick = () => {
  const area = selectedArea();
  if (!canRemoveCorner(area)) return;
  area.polygon.splice(editor.vertex, 1);
  editor.vertex = null;
  sync();
};

$("deleteArea").onclick = () => {
  editor.config.areas = editor.config.areas.filter((area) => area.id !== editor.selectedId);
  editor.selectedId = editor.config.areas[0]?.id;
  sync();
};

for (const id of ["areaName", "areaEnabled", "angle", "speedMin", "speedMax", "stationaryMax"]) {
  $(id).onchange = () => {
    const area = selectedArea();
    if (!area) return;
    area.name = $("areaName").value;
    area.enabled = $("areaEnabled").checked;
    area.angle_tolerance = Number($("angle").value);
    area.stationary_max = Number($("stationaryMax").value);
    if (area.speed)
      area.speed = { min: Number($("speedMin").value), max: Number($("speedMax").value) };
    sync();
  };
}

/** The area a rule toggle applies to: the selected one, else a new whole-frame area. */
function ruleTarget() {
  let area = selectedArea();
  if (!area) {
    area = wholeFrameArea();
    editor.config.areas.push(area);
    editor.selectedId = area.id;
  }
  return area;
}

// Direction and speed exclude "stationary" and vice versa.
$("directionEnabled").onchange = () => {
  const area = ruleTarget();
  area.direction = $("directionEnabled").checked
    ? [
        [0.35, 0.5],
        [0.6, 0.5],
      ]
    : null;
  if (area.direction) area.stationary = false;
  sync();
};

$("speedEnabled").onchange = () => {
  const area = ruleTarget();
  area.speed = $("speedEnabled").checked ? { min: 0, max: 0.3 } : null;
  if (area.speed) {
    area.stationary = false;
    matchSpeedToArrow(area);
  }
  sync();
};

$("stationary").onchange = () => {
  const area = ruleTarget();
  area.stationary = $("stationary").checked;
  if (area.stationary) {
    area.direction = null;
    area.speed = null;
  }
  sync();
};

$("lineEnabled").onchange = () => {
  const area = ruleTarget();
  area.line = $("lineEnabled").checked
    ? [
        [0.3, 0.65],
        [0.7, 0.65],
      ]
    : null;
  sync();
};

for (const [id, key] of [
  ["motionWindow", "motion_window"],
  ["minObservation", "min_observation"],
  ["maxGap", "max_gap"],
]) {
  $(id).onchange = () => {
    editor.config[key] = Number($(id).value);
  };
}

// ---------------------------------------------------------------- still image and player

/** Show a still image from the API instead of the player. */
async function image(url) {
  releasePlayer();
  const requestNumber = ++latest.image;
  const response = await fetch(url);
  if (!response.ok) throw Error((await response.json()).error);
  const blob = await response.blob();
  if (requestNumber !== latest.image) return;
  const old = $("frame").src;
  $("frame").src = URL.createObjectURL(blob);
  await $("frame").decode();
  if (old.startsWith("blob:")) URL.revokeObjectURL(old);
  draw();
}

/** Stop and unload the player and show the still image again. */
function releasePlayer() {
  media.pendingSeek = null;
  const player = $("player");
  player.pause();
  if (player.hasAttribute("src")) {
    player.removeAttribute("src");
    player.load();
  }
  player.hidden = true;
  $("frame").hidden = false;
}

function timeDisplay(seconds) {
  $("previewTime").value = seconds.toFixed(3);
  $("videoSeek").value = seconds;
  $("imageTime").textContent = `Video +${seconds.toFixed(2)} s`;
}

/** The player with the selected file loaded, shown instead of the still image. */
function playerSource() {
  if (!media.video || media.video.status !== "video") {
    throw Error("Zuerst ein verwendbares Video auswählen.");
  }
  const player = $("player");
  if (!player.hasAttribute("src")) {
    player.src = `/api/v1/capture/video?path=${encodeURIComponent($("sourcePath").value)}`;
    player.load();
  }
  ++latest.image; // a still image still loading must not replace the player
  $("frame").hidden = true;
  player.hidden = false;
  hooks.mediaMoved(Number($("previewTime").value), true);
  return player;
}

/** Move the player to a position; before the metadata is known the position is applied later. */
function setPlayerPosition(player, seconds) {
  if (player.readyState >= 1) player.currentTime = seconds;
  else media.pendingSeek = seconds;
}

async function seekVideo(seconds) {
  if (hooks.remote()) {
    const end = (media.video?.duration ?? Infinity) - 0.001;
    await hooks.remoteMedia({ seek: clamp(seconds, 0, end) });
    return;
  }
  const player = playerSource();
  player.pause();
  const target = clamp(seconds, 0, media.video.duration - 0.001);
  setPlayerPosition(player, target);
  timeDisplay(target);
}

$("playPause").onclick = safely(async () => {
  if (hooks.remote()) {
    await hooks.remoteMedia({ toggle: true });
    return;
  }
  const player = playerSource();
  if (!player.paused) {
    player.pause();
    return;
  }
  setPlayerPosition(player, Number($("previewTime").value));
  await player.play();
});

const player = $("player");
player.onplay = () => {
  $("playPause").textContent = "Pause";
};
player.onpause = () => {
  $("playPause").textContent = "Wiedergabe";
};
player.ontimeupdate = () => {
  if (player.hidden || media.pendingSeek !== null) return;
  timeDisplay(player.currentTime);
  hooks.mediaMoved(player.currentTime);
};
player.onseeking = () => {
  media.tracks = [];
  hooks.mediaMoved(null);
  draw();
};
player.onseeked = () => {
  hooks.mediaMoved(player.currentTime, true);
};
player.onloadedmetadata = () => {
  if (media.pendingSeek !== null) {
    player.currentTime = media.pendingSeek;
    media.pendingSeek = null;
  }
  draw();
};
player.onerror = () => {
  if (!player.hasAttribute("src")) return;
  note(
    "Originalvideo kann im Browser nicht abgespielt werden (Datei/Codec oder Segment beschädigt). " +
      "Standbild laden bzw. anderes Segment wählen; keine automatische Umkodierung.",
    true,
  );
};

$("videoSeek").oninput = safely(() => seekVideo(Number($("videoSeek").value)));
for (const [id, direction] of [
  ["previousFrame", -1],
  ["nextFrame", 1],
]) {
  $(id).onclick = safely(() =>
    seekVideo(Number($("previewTime").value) + direction / (media.video?.fps || 30)),
  );
}
window.addEventListener("pagehide", releasePlayer);

// ---------------------------------------------------------------- choosing a file

async function selectVideo(path) {
  hooks.beforeSelect();
  const selection = beginSelection();
  ++latest.image;
  releasePlayer();
  media.video = null;
  $("sourcePath").value = path;
  $("sourceInfo").textContent = "Videospuren werden geprüft …";
  $("playerControls").hidden = true;
  $("playerHint").hidden = true;

  const info = await api(`info?path=${encodeURIComponent(path)}`);
  if (!isLatestSelection(selection)) return;
  useConfig(neutralConfig());
  media.video = info;
  $("sourcePath").value = info.path;
  hooks.afterSelect();

  const usable = info.status === "video";
  $("previewTime").value = 0;
  $("videoSeek").max = info.duration;
  $("videoSeek").value = 0;
  $("preview").disabled = !usable;
  $("sourceInfo").textContent = videoSummary(info);
  $("playerControls").hidden = !usable;
  $("playerHint").hidden = !usable;
  hooks.render();

  if (usable) {
    await preview();
    if (isLatestSelection(selection))
      note("Video ausgewählt. Neutrale Einrichtung: gesamtes Bild und alle Richtungen.");
  } else {
    $("frame").removeAttribute("src");
    $("imageTime").textContent = "Kein Videobild";
    draw();
    note($("sourceInfo").textContent, true);
  }
}

/** Show a still image of the selected file at the position in the time field. */
async function preview() {
  const selection = latest.selection;
  if (!$("sourcePath").value) throw Error("Zuerst ein Video auswählen.");
  const seconds = Number($("previewTime").value);
  media.tracks = [];
  await image(
    `/api/v1/capture/frame.jpg?path=${encodeURIComponent($("sourcePath").value)}&time=${seconds}`,
  );
  if (!isLatestSelection(selection)) return;
  timeDisplay(seconds);
  hooks.mediaMoved(seconds, true);
}

async function browse(path) {
  const requestNumber = ++latest.browse;
  const listing = await api(`files?path=${encodeURIComponent(path)}`);
  if (requestNumber !== latest.browse) return;
  $("directory").value = listing.path;
  $("groupInfo").textContent =
    GROUP_LABELS[listing.path.split("/").pop()] ||
    "Aufnahmen einzeln auswählen. Dateinamen und Aufnahmegruppen bleiben erhalten.";
  $("up").onclick = safely(() => browse(listing.parent ?? "."));
  const files = renderFileList(listing.entries);
  await probeFiles(files, requestNumber);
}

/** Buttons for folders and files; returns the files with their status badge. */
function renderFileList(entries) {
  $("files").replaceChildren();
  const files = [];
  for (const entry of entries) {
    const label = `${entry.directory ? "📁 " : "▶ "}${entry.name}`;
    const button = el("button", label, $("files"));
    button.setAttribute("aria-label", label);
    button.onclick = safely(() => (entry.directory ? browse(entry.path) : selectVideo(entry.path)));
    if (entry.directory) {
      if (GROUP_LABELS[entry.name]) el("small", GROUP_LABELS[entry.name], button);
    } else {
      files.push({
        entry,
        badge: el("span", "Videospuren werden geprüft …", button, "file-status"),
      });
    }
  }
  return files;
}

/** Fill the badges with file metadata: at most three requests at a time; changing folders stops it. */
async function probeFiles(files, requestNumber) {
  const queue = [...files];
  const worker = async () => {
    while (queue.length && requestNumber === latest.browse) {
      const { entry, badge } = queue.shift();
      try {
        const badgeInfo = fileBadge(await api(`info?path=${encodeURIComponent(entry.path)}`));
        badge.textContent = badgeInfo.text;
        badge.classList.toggle("segment-warning", badgeInfo.warning);
      } catch (error) {
        badge.textContent = `⚠ ${error.message}`;
      }
    }
  };
  await Promise.all(Array.from({ length: Math.min(3, queue.length) }, worker));
}

$("browse").onclick = safely(() => browse($("directory").value));
$("preview").onclick = safely(async () => {
  if (hooks.remote()) await seekVideo(Number($("previewTime").value));
  else await preview();
});

// ---------------------------------------------------------------- templates

/** Reload the template list; returns the capture status that carries it. */
async function configs() {
  const status = await api("status");
  const previous = $("configs").value;
  $("configs").replaceChildren();
  for (const name of status.configs) el("option", name, $("configs")).value = name;
  if (status.configs.includes(previous)) $("configs").value = previous;
  templateControls();
  return status;
}

function templateControls() {
  const hasTemplate = !!$("configs").value;
  $("deleteTemplate").disabled = templateDeletePending || !hasTemplate;
  $("load").disabled = !hooks.canEdit() || !hasTemplate;
  $("save").disabled = !hooks.canEdit();
}

$("configs").onchange = templateControls;

$("deleteTemplate").onclick = safely(async () => {
  const name = $("configs").value;
  if (!name || templateDeletePending) return;
  if (
    !window.confirm(
      `Vorlage „${name}“ löschen? Aktive Bereiche und frühere Ergebnisse bleiben erhalten.`,
    )
  ) {
    return;
  }
  templateDeletePending = true;
  templateControls();
  try {
    await api("config/delete", { name });
    await configs();
    note(`Vorlage „${name}“ gelöscht. Aktuelle Bereiche und Ergebnisse bleiben unverändert.`);
  } finally {
    templateDeletePending = false;
    templateControls();
  }
});

$("save").onclick = safely(async () => {
  const path = $("sourceKind").value === "file" ? $("sourcePath").value : undefined;
  await api("config", { name: $("configName").value, config: editor.config, path });
  await configs();
  $("configs").value = $("configName").value;
  note("Konfiguration gespeichert.");
});

$("load").onclick = safely(async () => {
  const config = await api(`config?name=${encodeURIComponent($("configs").value)}`);
  $("configName").value = $("configs").value;
  useConfig(config);
  note("Vorlage geladen. Wirksam erst beim Starten oder Fortsetzen.");
});

// ---------------------------------------------------------------- start

window.addEventListener("resize", draw);
$("frame").addEventListener("load", () => {
  fitStage();
  hooks.render();
});
new ResizeObserver(fitStage).observe($("videoSpace"));

async function startStage(page) {
  Object.assign(hooks, page);
  for (const node of document.querySelectorAll("[data-page]"))
    node.hidden = node.dataset.page !== page.page;
  document.body.dataset.page = page.page;
  hooks.render();
  const status = await configs();
  for (const root of status.video_roots || [status.video_root])
    el("option", root, $("videoRoots")).value = root;
  $("videoRoots").onchange = safely(() => browse($("videoRoots").value));
  useConfig(structuredClone(status.active));
  try {
    await browse(".");
  } catch (error) {
    note(`Videoverzeichnis noch nicht verfügbar: ${error.message}`, true);
  }
  return status;
}

// The page script follows the route; both share the functions above.
(() => {
  const script = document.createElement("script");
  script.src = location.pathname.startsWith("/testlauf")
    ? "/monitor/testlauf.js"
    : "/monitor/monitor.js";
  document.body.append(script);
})();
