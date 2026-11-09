"use strict";
/* Shared part of the monitor page: video stage, geometry editor, file picker
   and templates. One page serves the capture (/monitor, page script
   monitor.js) and the offline test-run comparison (/testlauf, testlauf.js);
   elements with data-page belong to one of them only. The page script calls
   startStage(hooks) with:
     canEdit()            editing allowed now
     lockedHint           notice when editing is not allowed
     render()             refresh page state after a stage change
     beforeSelect(), afterSelect()   around choosing a video file
     mediaMoved(t,force)  the shown file position changed (overlays)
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
const NS = "http://www.w3.org/2000/svg";
const neutralConfig = () => ({
  version: 1,
  areas: [],
  motion_window: 1,
  min_observation: 0.3,
  max_gap: 1,
});
let config = neutralConfig();
const wholeFrameId = "whole-frame-direction";
let selected = null,
  vertex = null,
  mode = null,
  draft = [],
  drag = null,
  video = null,
  overlayTracks = [];
let imageSerial = 0,
  selectionSerial = 0,
  browseSerial = 0,
  pendingSeek = null,
  templateDeletePending = false;
const area = () => config.areas.find((a) => a.id === selected);
const note = (text, error = false) => {
  $("notice").textContent = text;
  $("notice").title = text;
  $("notice").classList.toggle("error", error);
};
const api = (route, data) => request(`/api/v1/capture/${route}`, data);
const safely =
  (fn) =>
  async (...args) => {
    try {
      await fn(...args);
    } catch (e) {
      note(e.message, true);
    }
  };
function svg(tag, attrs) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  $("overlay").append(e);
  return e;
}
function xy(e) {
  const r = $("overlay").getBoundingClientRect();
  return [
    Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)),
    Math.max(0, Math.min(1, (e.clientY - r.top) / r.height)),
  ];
}
function draw() {
  fitStage();
  $("overlay").replaceChildren();
  const defs = svg("defs", {});
  const marker = document.createElementNS(NS, "marker");
  for (const [k, v] of Object.entries({
    id: "arrow",
    viewBox: "0 0 10 10",
    refX: 8,
    refY: 5,
    markerWidth: 6,
    markerHeight: 6,
    orient: "auto-start-reverse",
  }))
    marker.setAttribute(k, v);
  const tip = document.createElementNS(NS, "path");
  tip.setAttribute("d", "M 0 0 L 10 5 L 0 10 z");
  tip.setAttribute("fill", "#7bdeff");
  marker.append(tip);
  defs.append(marker);
  for (const a of config.areas) {
    if (a.id !== wholeFrameId)
      svg("polygon", {
        points: a.polygon.map((p) => p.map((v) => v * 1000).join(",")).join(" "),
        fill: a.enabled ? "#2aa9a522" : "#88888811",
        stroke: a.id === selected ? "#7bdeff" : "#96a8bb",
        "stroke-width": 3,
        "stroke-dasharray": a.enabled ? "" : "8 6",
        "data-area": a.id,
      });
    for (const kind of ["direction", "line"]) {
      if (!a[kind]) continue;
      const [p, q] = a[kind];
      svg("line", {
        x1: p[0] * 1000,
        y1: p[1] * 1000,
        x2: q[0] * 1000,
        y2: q[1] * 1000,
        stroke: kind === "line" ? "#f9c86a" : "#7bdeff",
        "stroke-width": 4,
        "marker-end": kind === "direction" ? "url(#arrow)" : "",
        "data-area": a.id,
      });
    }
    if (a.direction) {
      const [p, q] = a.direction,
        aspect =
          (video?.width || $("frame").naturalWidth) / (video?.height || $("frame").naturalHeight),
        dx = (q[0] - p[0]) * aspect,
        dy = q[1] - p[1],
        len = Math.hypot(dx, dy);
      if (len) {
        const tip = [p[0] + 0.82 * (q[0] - p[0]), p[1] + 0.82 * (q[1] - p[1])],
          back = [tip[0] - ((dx / len) * 0.035) / aspect, tip[1] - (dy / len) * 0.035],
          nx = ((-dy / len) * 0.015) / aspect,
          ny = (dx / len) * 0.015;
        svg("polygon", {
          points: [tip, [back[0] + nx, back[1] + ny], [back[0] - nx, back[1] - ny]]
            .map((v) => v.map((n) => n * 1000).join(","))
            .join(" "),
          fill: "#7bdeff",
          "pointer-events": "none",
        });
      }
    }
    if (a.id === selected) {
      for (const [k, points] of [
        ["polygon", a.id === wholeFrameId ? null : a.polygon],
        ["direction", a.direction],
        ["line", a.line],
      ])
        if (points)
          points.forEach((p, i) =>
            svg("circle", {
              cx: p[0] * 1000,
              cy: p[1] * 1000,
              r: 8,
              fill: k === "polygon" && vertex === i ? "#fff" : "#172432",
              stroke: k === "line" ? "#f9c86a" : "#7bdeff",
              "stroke-width": 3,
              "data-area": a.id,
              "data-kind": k,
              "data-index": i,
            }),
          );
    }
  }
  if (draft.length)
    svg("polyline", {
      points: draft.map((p) => p.map((v) => v * 1000).join(",")).join(" "),
      fill: "none",
      stroke: "#fff",
      "stroke-width": 3,
    });
  const w = video?.width || $("frame").naturalWidth,
    h = video?.height || $("frame").naturalHeight;
  for (const t of overlayTracks) {
    const [x1, y1, x2, y2] = t.bbox,
      d = t.decision || {},
      c = { relevant: "#5beba8", unclear: "#ffd65d", irrelevant: "#ff8888" }[d.relevance] || "#ccc";
    svg("rect", {
      class: "personBox",
      x: (x1 / w) * 1000,
      y: (y1 / h) * 1000,
      width: ((x2 - x1) / w) * 1000,
      height: ((y2 - y1) / h) * 1000,
      fill: "none",
      stroke: c,
      "stroke-width": 2,
      "pointer-events": "none",
    });
    drawTrackLabel(t, c, w, h);
    if (d.velocity && d.point) {
      const [p, q] = d.point,
        [vx, vy] = d.velocity;
      svg("line", {
        x1: p * 1000,
        y1: q * 1000,
        x2: (p + ((vx * h) / w) * 0.5) * 1000,
        y2: (q + vy * 0.5) * 1000,
        stroke: c,
        "stroke-width": 3,
        "pointer-events": "none",
      });
    }
  }
}
// Label sizes are screen pixels, independent of source resolution or SVG stretching.
function drawTrackLabel(track, color, width, height) {
  const stage = $("stage").getBoundingClientRect();
  if (!stage.width || !stage.height) return;
  const group = svg("g", { "pointer-events": "none", class: "trackAnnotation" });
  const title = document.createElementNS(NS, "title");
  const hasBib = track.bib?.leader != null,
    confirmed = track.bib?.status === "plausible";
  title.textContent = `T${track.track_id} · ${hasBib ? `BIB ${track.bib.leader} · ${confirmed ? "plausibel (Modellregel)" : "vorläufig"}` : "keine BIB"} · ${track.decision?.relevance || "Relevanz unbekannt"}`;
  const background = document.createElementNS(NS, "rect");
  for (const [k, v] of Object.entries({
    class: "trackLabelBackground",
    fill: "#101722",
    "fill-opacity": 0.94,
    stroke: color,
    rx: 4,
  }))
    background.setAttribute(k, v);
  const label = document.createElementNS(NS, "text");
  label.setAttribute("class", "trackLabel");
  label.setAttribute("x", 5);
  label.setAttribute("y", hasBib ? 24 : 18);
  const bib = document.createElementNS(NS, "tspan");
  bib.setAttribute("class", hasBib ? "trackBib" : "trackMeta");
  bib.setAttribute("fill", color);
  bib.textContent = hasBib ? `BIB ${track.bib.leader}` : `T${track.track_id}`;
  label.append(bib);
  if (hasBib) {
    const meta = document.createElementNS(NS, "tspan");
    meta.setAttribute("class", "trackMeta");
    meta.setAttribute("fill", "#fff");
    meta.textContent = `  T${track.track_id} ${confirmed ? "✓" : "?"}`;
    label.append(meta);
  }
  group.append(title, background, label);
  const box = label.getBBox(),
    labelWidth = box.width + 10,
    labelHeight = hasBib ? 32 : 25;
  background.setAttribute("width", labelWidth);
  background.setAttribute("height", labelHeight);
  const scale = Math.min(1, stage.width / labelWidth, stage.height / labelHeight);
  const x = Math.max(
    0,
    Math.min(stage.width - labelWidth * scale, (track.bbox[0] / width) * stage.width),
  );
  const top = (track.bbox[1] / height) * stage.height;
  const y = Math.max(
    0,
    Math.min(
      stage.height - labelHeight * scale,
      top >= labelHeight * scale + 3 ? top - labelHeight * scale - 3 : top,
    ),
  );
  group.setAttribute(
    "transform",
    `translate(${(x / stage.width) * 1000} ${(y / stage.height) * 1000}) scale(${(scale * 1000) / stage.width} ${(scale * 1000) / stage.height})`,
  );
}
function sync() {
  const a = area();
  $("areas").replaceChildren();
  config.areas
    .filter((a) => a.id !== wholeFrameId)
    .forEach((a) => {
      const b = el("button", `${a.enabled ? "●" : "○"} ${a.name}`, $("areas"));
      b.classList.toggle("selected", a.id === selected);
      b.onclick = () => {
        selected = a.id;
        vertex = null;
        sync();
      };
    });
  $("areaForm").hidden = !a || a.id === wholeFrameId;
  $("directionEnabled").checked = !!a?.direction;
  $("finishArea").disabled = draft.length < 3;
  $("removePoint").disabled = !a || vertex === null || a.polygon.length <= 3;
  if (a) {
    $("areaName").value = a.name;
    $("areaEnabled").checked = a.enabled;
    $("directionEnabled").checked = !!a.direction;
    $("angle").value = a.angle_tolerance;
    $("speedEnabled").checked = !!a.speed;
    $("speedMin").value = a.speed?.min ?? 0;
    $("speedMax").value = a.speed?.max ?? 0.3;
    $("stationary").checked = a.stationary;
    $("stationaryMax").value = a.stationary_max;
    $("lineEnabled").checked = !!a.line;
  } else {
    for (const id of ["speedEnabled", "stationary", "lineEnabled"]) $(id).checked = false;
    $("angle").value = 60;
    $("stationaryMax").value = 0.02;
    $("speedMin").value = 0;
    $("speedMax").value = 0.3;
  }
  $("motionWindow").value = config.motion_window;
  $("minObservation").value = config.min_observation;
  $("maxGap").value = config.max_gap;
  $("editHint").textContent =
    `${config.areas.some((a) => a.id !== wholeFrameId) ? "Bereich eingerichtet" : "Gesamtes Bild"} · ${config.areas.some((a) => a.direction) ? "Richtungsprüfung eingerichtet" : "alle Richtungen"}. Wird beim Start automatisch übernommen.`;
  draw();
  hooks.render();
}
function arrowSpeed(a) {
  if (a.speed && a.direction) {
    const [p, q] = a.direction,
      r = (video?.width || $("frame").naturalWidth) / (video?.height || $("frame").naturalHeight);
    const length = Math.hypot((q[0] - p[0]) * r, q[1] - p[1]);
    a.speed = { min: +(length * 0.5).toFixed(3), max: +(length * 1.5).toFixed(3) };
  }
}
$("overlay").addEventListener("pointerdown", (e) => {
  if (!hooks.canEdit()) {
    note(hooks.lockedHint, true);
    return;
  }
  $("player").pause();
  const p = xy(e);
  if (mode === "polygon") {
    draft.push(p);
    sync();
    return;
  }
  const a = area();
  if (mode === "insert" && a) {
    let best = Infinity,
      index = 0;
    a.polygon.forEach((q, i) => {
      const r = a.polygon[(i + 1) % a.polygon.length],
        dx = r[0] - q[0],
        dy = r[1] - q[1],
        f = Math.max(
          0,
          Math.min(1, ((p[0] - q[0]) * dx + (p[1] - q[1]) * dy) / (dx * dx + dy * dy)),
        ),
        d = Math.hypot(p[0] - q[0] - f * dx, p[1] - q[1] - f * dy);
      if (d < best) {
        best = d;
        index = i;
      }
    });
    a.polygon.splice(index + 1, 0, p);
    vertex = index + 1;
    mode = null;
    sync();
    return;
  }
  const id = e.target.dataset.area;
  if (!id) return;
  selected = id;
  const target = area(),
    kind = e.target.dataset.kind,
    index = Number(e.target.dataset.index);
  vertex = kind === "polygon" ? index : null;
  drag = { kind: kind || "move", index, p, original: structuredClone(target) };
  $("overlay").setPointerCapture(e.pointerId);
  sync();
});
$("overlay").addEventListener("pointermove", (e) => {
  if (!drag) return;
  const p = xy(e),
    a = area();
  if (drag.kind === "move") {
    let dx = p[0] - drag.p[0],
      dy = p[1] - drag.p[1];
    const all = [
      ...drag.original.polygon,
      ...(drag.original.direction || []),
      ...(drag.original.line || []),
    ];
    dx = Math.max(
      -Math.min(...all.map((p) => p[0])),
      Math.min(1 - Math.max(...all.map((p) => p[0])), dx),
    );
    dy = Math.max(
      -Math.min(...all.map((p) => p[1])),
      Math.min(1 - Math.max(...all.map((p) => p[1])), dy),
    );
    for (const k of ["polygon", "direction", "line"])
      if (drag.original[k]) a[k] = drag.original[k].map((q) => [q[0] + dx, q[1] + dy]);
  } else {
    a[drag.kind][drag.index] = p;
    if (drag.kind === "direction") arrowSpeed(a);
  }
  draw();
});
$("overlay").addEventListener("pointerup", () => {
  drag = null;
  sync();
});
$("overlay").addEventListener("pointercancel", () => {
  drag = null;
});
$("newArea").onclick = () => {
  $("player").pause();
  mode = "polygon";
  draft = [];
  $("finishArea").hidden = false;
  note("Eckpunkte im Bild anklicken, dann Polygon abschließen.");
};
$("finishArea").onclick = () => {
  if (draft.length < 3) return;
  const inherited = config.areas.find((a) => a.id === wholeFrameId)?.direction;
  config.areas = config.areas.filter((a) => a.id !== wholeFrameId);
  const id = Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) =>
    b.toString(16).padStart(2, "0"),
  ).join("");
  config.areas.push({
    id,
    name: `Bereich ${config.areas.length + 1}`,
    enabled: true,
    polygon: draft,
    direction: inherited || null,
    angle_tolerance: 60,
    speed: null,
    stationary: false,
    stationary_max: 0.02,
    line: null,
  });
  selected = id;
  draft = [];
  mode = null;
  sync();
};
$("wholeImage").onclick = () => {
  const direction = area()?.direction;
  config = neutralConfig();
  selected = null;
  if (direction) {
    config.areas = [
      {
        id: wholeFrameId,
        name: "Gesamtes Bild",
        enabled: true,
        polygon: [
          [0, 0],
          [1, 0],
          [1, 1],
          [0, 1],
        ],
        direction,
        angle_tolerance: 60,
        speed: null,
        stationary: false,
        stationary_max: 0.02,
        line: null,
      },
    ];
    selected = wholeFrameId;
  }
  mode = null;
  draft = [];
  sync();
};
$("insertPoint").onclick = () => {
  if (area()) {
    mode = "insert";
    note("Neue Position an einer Polygonkante anklicken.");
  }
};
$("removePoint").onclick = () => {
  if (area() && vertex !== null && area().polygon.length > 3) {
    area().polygon.splice(vertex, 1);
    vertex = null;
    sync();
  }
};
$("deleteArea").onclick = () => {
  config.areas = config.areas.filter((a) => a.id !== selected);
  selected = config.areas[0]?.id;
  sync();
};
for (const id of ["areaName", "areaEnabled", "angle", "speedMin", "speedMax", "stationaryMax"]) {
  $(id).onchange = () => {
    const a = area();
    if (!a) return;
    a.name = $("areaName").value;
    a.enabled = $("areaEnabled").checked;
    a.angle_tolerance = Number($("angle").value);
    a.stationary_max = Number($("stationaryMax").value);
    if (a.speed) a.speed = { min: Number($("speedMin").value), max: Number($("speedMax").value) };
    sync();
  };
}
function ensureWholeImageArea() {
  let a = area();
  if (!a) {
    a = {
      id: wholeFrameId,
      name: "Gesamtes Bild",
      enabled: true,
      polygon: [
        [0, 0],
        [1, 0],
        [1, 1],
        [0, 1],
      ],
      direction: null,
      angle_tolerance: 60,
      speed: null,
      stationary: false,
      stationary_max: 0.02,
      line: null,
    };
    config.areas.push(a);
    selected = a.id;
  }
  return a;
}
$("directionEnabled").onchange = () => {
  const a = ensureWholeImageArea();
  a.direction = $("directionEnabled").checked
    ? [
        [0.35, 0.5],
        [0.6, 0.5],
      ]
    : null;
  if (a.direction) a.stationary = false;
  sync();
};
$("speedEnabled").onchange = () => {
  const a = ensureWholeImageArea();
  a.speed = $("speedEnabled").checked ? { min: 0, max: 0.3 } : null;
  if (a.speed) {
    a.stationary = false;
    arrowSpeed(a);
  }
  sync();
};
$("stationary").onchange = () => {
  const a = ensureWholeImageArea();
  a.stationary = $("stationary").checked;
  if (a.stationary) {
    a.direction = null;
    a.speed = null;
  }
  sync();
};
$("lineEnabled").onchange = () => {
  const a = ensureWholeImageArea();
  a.line = $("lineEnabled").checked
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
])
  $(id).onchange = () => {
    config[key] = Number($(id).value);
  };
async function image(url) {
  releasePlayer();
  const serial = ++imageSerial;
  const response = await fetch(url);
  if (!response.ok) throw Error((await response.json()).error);
  const blob = await response.blob();
  if (serial !== imageSerial) return;
  const old = $("frame").src;
  $("frame").src = URL.createObjectURL(blob);
  await $("frame").decode();
  if (old.startsWith("blob:")) URL.revokeObjectURL(old);
  draw();
}
const groupLabels = {
  "start-live": "Startkamera · Originalbilder",
  "course-live": "Streckenkamera · Originalbilder",
  "finish-live": "Zielkamera · Originalbilder",
  "master-program": "Programmvideo · mit LPE-Grafiken, getrennte Segmente; Lücken möglich",
};
function releasePlayer() {
  pendingSeek = null;
  const p = $("player");
  p.pause();
  if (p.hasAttribute("src")) {
    p.removeAttribute("src");
    p.load();
  }
  p.hidden = true;
  $("frame").hidden = false;
}
function timeDisplay(t) {
  $("previewTime").value = t.toFixed(3);
  $("videoSeek").value = t;
  $("imageTime").textContent = `Video +${t.toFixed(2)} s`;
}
function playerSource() {
  if (!video || video.status !== "video") throw Error("Zuerst ein verwendbares Video auswählen.");
  const p = $("player");
  if (!p.hasAttribute("src")) {
    p.src = `/api/v1/capture/video?path=${encodeURIComponent($("sourcePath").value)}`;
    p.load();
  }
  ++imageSerial;
  $("frame").hidden = true;
  p.hidden = false;
  hooks.mediaMoved(Number($("previewTime").value), true);
  return p;
}
async function seekVideo(t) {
  if (hooks.remote()) {
    await hooks.remoteMedia({
      seek: Math.max(0, Math.min((video?.duration ?? Infinity) - 0.001, t)),
    });
    return;
  }
  const p = playerSource();
  p.pause();
  const target = Math.max(0, Math.min(video.duration - 0.001, t));
  if (p.readyState >= 1) p.currentTime = target;
  else pendingSeek = target;
  timeDisplay(target);
}
$("playPause").onclick = safely(async () => {
  if (hooks.remote()) {
    await hooks.remoteMedia({ toggle: true });
    return;
  }
  const p = playerSource();
  if (p.paused) {
    const t = Number($("previewTime").value);
    if (p.readyState >= 1) p.currentTime = t;
    else pendingSeek = t;
    await p.play();
  } else p.pause();
});
$("player").onplay = () => {
  $("playPause").textContent = "Pause";
};
$("player").onpause = () => {
  $("playPause").textContent = "Wiedergabe";
};
$("player").ontimeupdate = () => {
  if (!$("player").hidden && pendingSeek === null) {
    timeDisplay($("player").currentTime);
    hooks.mediaMoved($("player").currentTime);
  }
};
$("player").onseeking = () => {
  overlayTracks = [];
  hooks.mediaMoved(null);
  draw();
};
$("player").onseeked = () => {
  hooks.mediaMoved($("player").currentTime, true);
};
$("player").onloadedmetadata = () => {
  if (pendingSeek !== null) {
    $("player").currentTime = pendingSeek;
    pendingSeek = null;
  }
  draw();
};
$("player").onerror = () => {
  if ($("player").hasAttribute("src"))
    note(
      "Originalvideo kann im Browser nicht abgespielt werden (Datei/Codec oder Segment beschädigt). Standbild laden bzw. anderes Segment wählen; keine automatische Umkodierung.",
      true,
    );
};
$("videoSeek").oninput = safely(() => seekVideo(Number($("videoSeek").value)));
for (const [id, sign] of [
  ["previousFrame", -1],
  ["nextFrame", 1],
])
  $(id).onclick = safely(() =>
    seekVideo(Number($("previewTime").value) + sign / (video?.fps || 30)),
  );
window.addEventListener("pagehide", releasePlayer);
async function selectVideo(path) {
  hooks.beforeSelect();
  const serial = ++selectionSerial;
  ++imageSerial;
  releasePlayer();
  video = null;
  $("sourcePath").value = path;
  $("sourceInfo").textContent = "Videospuren werden geprüft …";
  $("playerControls").hidden = true;
  $("playerHint").hidden = true;
  const info = await api(`info?path=${encodeURIComponent(path)}`);
  if (serial !== selectionSerial) return;
  config = neutralConfig();
  selected = config.areas[0]?.id;
  sync();
  video = info;
  $("sourcePath").value = info.path;
  hooks.afterSelect();
  $("previewTime").value = 0;
  $("videoSeek").max = video.duration;
  $("videoSeek").value = 0;
  const usable = video.status === "video";
  $("preview").disabled = !usable;
  $("sourceInfo").textContent = usable
    ? `${video.width} × ${video.height} · ${video.video_codec} · ${video.fps.toFixed(2)} Bilder/s (Mittel) · ${video.duration.toFixed(2)} s · Ton: ${video.audio.map((a) => a.codec + " " + a.channels + " Kanäle").join(", ") || "keiner"} · Original unverändert. ${video.warning}`
    : `${video.status === "audio_only" ? "Nur Ton / keine Videobilder" : "Segment nicht verwendbar"} · ${video.warning}`;
  $("playerControls").hidden = !usable;
  $("playerHint").hidden = !usable;
  hooks.render();
  if (usable) {
    await preview();
    if (serial === selectionSerial)
      note("Video ausgewählt. Neutrale Einrichtung: gesamtes Bild und alle Richtungen.");
  } else {
    $("frame").removeAttribute("src");
    $("imageTime").textContent = "Kein Videobild";
    draw();
    note($("sourceInfo").textContent, true);
  }
}
async function browse(path) {
  const serial = ++browseSerial,
    j = await api(`files?path=${encodeURIComponent(path)}`);
  if (serial !== browseSerial) return;
  $("directory").value = j.path;
  $("groupInfo").textContent =
    groupLabels[j.path.split("/").pop()] ||
    "Aufnahmen einzeln auswählen. Dateinamen und Aufnahmegruppen bleiben erhalten.";
  $("up").onclick = safely(() => browse(j.parent ?? "."));
  $("files").replaceChildren();
  const pending = [];
  for (const entry of j.entries) {
    const label = `${entry.directory ? "📁 " : "▶ "}${entry.name}`,
      b = el("button", label, $("files"));
    b.setAttribute("aria-label", label);
    b.onclick = safely(() => (entry.directory ? browse(entry.path) : selectVideo(entry.path)));
    if (entry.directory) {
      if (groupLabels[entry.name]) el("small", groupLabels[entry.name], b);
    } else {
      const badge = el("span", "Videospuren werden geprüft …", b);
      badge.className = "file-status";
      pending.push({ entry, badge });
    }
  }
  // Bounded metadata requests; changing folders stops scheduling old entries.
  await Promise.all(
    Array.from({ length: Math.min(3, pending.length) }, async () => {
      while (pending.length && serial === browseSerial) {
        const { entry, badge } = pending.shift();
        try {
          const m = await api(`info?path=${encodeURIComponent(entry.path)}`);
          badge.textContent =
            m.status === "video"
              ? `${m.duration.toFixed(1)} s · ${m.width}×${m.height} · ${m.video_codec}${m.warning ? " · ⚠ Bildlücken / Tonüberhang möglich" : ""}`
              : m.status === "audio_only"
                ? "⚠ Nur Ton / keine Videobilder"
                : "⚠ Datei nicht verwendbar";
          badge.classList.toggle("segment-warning", m.status !== "video" || !!m.warning);
        } catch (e) {
          badge.textContent = `⚠ ${e.message}`;
        }
      }
    }),
  );
}
async function preview() {
  const serial = selectionSerial;
  if (!$("sourcePath").value) throw Error("Zuerst ein Video auswählen.");
  const t = Number($("previewTime").value);
  overlayTracks = [];
  await image(
    `/api/v1/capture/frame.jpg?path=${encodeURIComponent($("sourcePath").value)}&time=${t}`,
  );
  if (serial === selectionSerial) {
    timeDisplay(t);
    hooks.mediaMoved(t, true);
  }
}
$("browse").onclick = safely(() => browse($("directory").value));
$("preview").onclick = safely(async () => {
  if (hooks.remote()) await seekVideo(Number($("previewTime").value));
  else await preview();
});
async function configs() {
  const s = await api("status"),
    old = $("configs").value;
  $("configs").replaceChildren();
  for (const name of s.configs) {
    const o = el("option", name, $("configs"));
    o.value = name;
  }
  if (s.configs.includes(old)) $("configs").value = old;
  templateControls();
  return s;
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
  )
    return;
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
  await api("config", {
    name: $("configName").value,
    config,
    path: $("sourceKind").value === "file" ? $("sourcePath").value : undefined,
  });
  await configs();
  $("configs").value = $("configName").value;
  note("Konfiguration gespeichert.");
});
$("load").onclick = safely(async () => {
  config = await api(`config?name=${encodeURIComponent($("configs").value)}`);
  selected = config.areas[0]?.id;
  $("configName").value = $("configs").value;
  mode = null;
  draft = [];
  sync();
  note("Vorlage geladen. Wirksam erst beim Starten oder Fortsetzen.");
});
/** Enable the editor controls exactly when the page allows editing. */
function lockEditor() {
  const editingLocked = !hooks.canEdit();
  templateControls();
  $("newArea").disabled = editingLocked;
  $("finishArea").disabled = editingLocked || draft.length < 3;
  $("finishArea").hidden = mode !== "polygon";
  for (const id of ["insertPoint", "deleteArea"]) $(id).disabled = editingLocked || !area();
  $("removePoint").disabled =
    editingLocked || !area() || vertex === null || area().polygon.length <= 3;
  $("directionEnabled").disabled = editingLocked;
  $("wholeImage").disabled = editingLocked;
  for (const element of document.querySelectorAll("#regionEditor input,#expertSettings input"))
    element.disabled = editingLocked;
}
function fitStage() {
  const space = $("videoSpace"),
    stage = $("stage");
  if (!space) return;
  const ratio =
    (video?.width || $("frame").naturalWidth || 1280) /
    (video?.height || $("frame").naturalHeight || 720);
  const width = Math.max(1, Math.min(space.clientWidth, space.clientHeight * ratio));
  stage.style.width = width + "px";
  stage.style.height = width / ratio + "px";
}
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
  const s = await configs();
  for (const root of s.video_roots || [s.video_root]) {
    const o = el("option", root, $("videoRoots"));
    o.value = root;
  }
  $("videoRoots").onchange = safely(() => browse($("videoRoots").value));
  config = structuredClone(s.active);
  selected = config.areas[0]?.id;
  sync();
  try {
    await browse(".");
  } catch (e) {
    note(`Videoverzeichnis noch nicht verfügbar: ${e.message}`, true);
  }
  return s;
}
// The page script follows the route; both share the functions above.
(() => {
  const script = document.createElement("script");
  script.src = location.pathname.startsWith("/testlauf")
    ? "/monitor/testlauf.js"
    : "/monitor/monitor.js";
  document.body.append(script);
})();
