/* BIB-Box-Annotation ------------------------------------------------------

   Eigenstaendige Seite, kein Teil der Video-Sichtung: hier wird eine flache
   Arbeitsliste von M3-Crop-Bildern Schritt fuer Schritt annotiert, nicht ein
   Video an einer Zeitstelle betrachtet. Deshalb ein eigenes kleines Skript
   statt eines weiteren Panels in app.js.

   Boxen werden in unskalierten, Crop-lokalen Pixelkoordinaten gespeichert --
   dieselbe Konvention wie ueberall sonst im Projekt (crop_bbox etc.).
   Automatische Detektorregionen werden hier nirgends geladen oder
   angezeigt. */

function el(id) {
  return document.getElementById(id);
}

const STATE_LABEL = {
  boxes: "Box(en) gesetzt",
  no_bib_visible: "kein BIB sichtbar",
  unclear: "unklar",
};

const ann = {
  images: [],
  index: 0,
  progress: {},
  boxes: [],       // aktuelle Boxen des sichtbaren Bildes, im Bearbeiten
  selected: null,  // Index in ann.boxes
  drag: null,      // {mode: "new"|"move"|"resize", ...}
};

function current() {
  return ann.images[ann.index] || null;
}

async function api(path, payload) {
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const info = await res.json().catch(() => ({}));
    throw new Error(info.error || res.statusText);
  }
  return res.json();
}

/* ------------------------------------------------------------ Sonderfaelle
   Fest verdrahtete Liste bekannter offener/strittiger Faelle aus der
   fachlichen Bestandsaufnahme -- keine Heuristik, damit sie nicht durch
   erneutes Annotieren verschwinden oder sich verschieben. */

const SPECIAL_CASES = [
  { label: "Track 2911 (offen)",
    key: "m2.1-full-rollski-oederan/track-2911/01_t02125.220.jpg" },
  { label: "Duplikat 1a: C Track 133",
    key: "m2.1-C-rollski-publikum/track-0133/01_t01296.140.jpg" },
  { label: "Duplikat 1b: full Track 1962",
    key: "m2.1-full-rollski-oederan/track-1962/01_t01296.140.jpg" },
  { label: "Duplikat 2a: C Track 134",
    key: "m2.1-C-rollski-publikum/track-0134/01_t01296.540.jpg" },
  { label: "Duplikat 2b: full Track 1963",
    key: "m2.1-full-rollski-oederan/track-1963/01_t01296.540.jpg" },
  { label: "Duplikat 3a: C Track 136",
    key: "m2.1-C-rollski-publikum/track-0136/01_t01295.540.jpg" },
  { label: "Duplikat 3b: full Track 1965",
    key: "m2.1-full-rollski-oederan/track-1965/01_t01295.540.jpg" },
  { label: "Track 3092, Bild 1 (schmal)",
    key: "m2.1-full-rollski-oederan/track-3092/01_t02330.730.jpg" },
  { label: "Track 3092, Bild 2 (schmal)",
    key: "m2.1-full-rollski-oederan/track-3092/02_t02330.830.jpg" },
];

function renderSpecialCases() {
  const wrap = el("ann-special-cases");
  wrap.textContent = "";
  for (const { label, key } of SPECIAL_CASES) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "status";
    btn.textContent = label;
    btn.addEventListener("click", () => jumpToKey(key));
    wrap.appendChild(btn);
  }
}

/* ------------------------------------------------------------ Laden */

async function load() {
  const res = await fetch("/api/annotation/worklist");
  const data = await res.json();
  if (!data.available) {
    el("ann-body").textContent = "Keine Arbeitsliste gefunden (review/annotation_worklist.json).";
    return;
  }
  ann.images = data.images;
  ann.progress = data.progress;
  renderSpecialCases();

  const wantedKey = new URLSearchParams(location.search).get("key");
  const jumpIndex = wantedKey ? ann.images.findIndex((img) => img.key === wantedKey) : -1;
  if (jumpIndex >= 0) {
    ann.index = jumpIndex;
  } else {
    ann.index = ann.images.findIndex((img) => !img.annotation);
    if (ann.index < 0) ann.index = 0;
  }
  showCurrent();
}

function jumpToKey(key) {
  const index = ann.images.findIndex((img) => img.key === key);
  if (index < 0) {
    alert("Bild nicht in der Arbeitsliste gefunden: " + key);
    return;
  }
  ann.index = index;
  showCurrent();
  history.replaceState(null, "", "/annotate?key=" + encodeURIComponent(key));
}

function showCurrent() {
  const image = current();
  ann.selected = null;
  ann.boxes = image && image.annotation ? image.annotation.boxes.map((b) => ({ ...b })) : [];
  renderProgress();
  renderContext();
  renderStates();
  renderBoxList();
  el("ann-note").value = (image && image.annotation && image.annotation.note) || "";
  loadImage();
}

function renderProgress() {
  const p = ann.progress;
  const image = current();
  const n = image ? ann.index + 1 : 0;
  el("ann-progress").textContent =
    `Bild ${n}/${ann.images.length} · ${p.boxes || 0} mit Box · ` +
    `${p.no_bib_visible || 0} kein BIB · ${p.unclear || 0} unklar · ${p.open || 0} offen`;
}

function renderContext() {
  const image = current();
  if (!image) return;
  el("ann-context").textContent =
    `${image.scene} · Track ${image.track_id} · t=${image.timestamp.toFixed(3)} s` +
    (image.forced_hard_case ? " · bekannter Schwierigkeitsfall" : "");
}

/* ------------------------------------------------------------ Zustand */

function renderStates() {
  const wrap = el("ann-states");
  wrap.textContent = "";
  const image = current();
  const activeState = image && image.annotation ? image.annotation.state : null;
  for (const state of ["no_bib_visible", "unclear"]) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "loc-state" + (activeState === state ? " is-active" : "");
    btn.dataset.state = state;
    btn.textContent = STATE_LABEL[state];
    btn.addEventListener("click", () => setImageState(state));
    wrap.appendChild(btn);
  }
  const hint = document.createElement("span");
  hint.className = "hint";
  hint.textContent = activeState === "boxes" ? " (Boxen gesetzt)" : "";
  wrap.appendChild(hint);
}

async function setImageState(state) {
  const image = current();
  if (!image) return;
  ann.boxes = [];
  renderBoxes();
  renderBoxList();
  const entry = await api("/api/annotation/box", {
    key: image.key, scene: image.scene, track_id: image.track_id,
    timestamp: image.timestamp, frame: image.frame, state, boxes: [],
  });
  image.annotation = entry.entry;
  ann.progress = await refreshProgress();
  renderProgress();
  renderStates();
}

async function saveBoxes() {
  const image = current();
  if (!image) return;
  if (ann.boxes.length === 0) {
    // Alle Boxen entfernt: das Bild ist damit wieder unannotiert, nicht
    // automatisch "kein BIB sichtbar" -- das muss ausdruecklich geklickt
    // werden.
    await fetch("/api/annotation/clear", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ key: image.key }),
    });
    image.annotation = null;
  } else {
    const entry = await api("/api/annotation/box", {
      key: image.key, scene: image.scene, track_id: image.track_id,
      timestamp: image.timestamp, frame: image.frame, state: "boxes",
      boxes: ann.boxes,
    });
    image.annotation = entry.entry;
  }
  ann.progress = await refreshProgress();
  renderProgress();
  renderStates();
  renderBoxList();
}

async function refreshProgress() {
  const res = await fetch("/api/annotation/worklist");
  const data = await res.json();
  return data.progress;
}

/* ------------------------------------------------------------ Bild + Boxen */

function loadImage() {
  const image = current();
  const img = el("ann-image");
  if (!image) {
    img.removeAttribute("src");
    return;
  }
  img.src = "/media-m3a/" + image.scene + "/" + image.crop;
  img.onload = () => renderBoxes();
}

function renderBoxes() {
  const overlay = el("ann-overlay");
  overlay.textContent = "";
  const img = el("ann-image");
  if (!img.naturalWidth) return;
  ann.boxes.forEach((box, index) => overlay.appendChild(boxElement(box, index)));
}

function pct(value, total) {
  return Math.max(0, Math.min(100, (value / total) * 100)) + "%";
}

function boxElement(box, index) {
  const img = el("ann-image");
  const w = img.naturalWidth, h = img.naturalHeight;
  const div = document.createElement("div");
  div.className = "loc-region ann-box" + (ann.selected === index ? " is-hit" : "");
  div.style.left = pct(box.x1, w);
  div.style.top = pct(box.y1, h);
  div.style.width = pct(box.x2 - box.x1, w);
  div.style.height = pct(box.y2 - box.y1, h);
  div.dataset.index = String(index);

  div.addEventListener("mousedown", (event) => {
    if (event.target !== div) return; // Griffe behandeln sich selbst
    event.stopPropagation();
    ann.selected = index;
    renderBoxes();
    renderBoxList();
    startDrag(event, { mode: "move", index, startBox: { ...box } });
  });

  if (ann.selected === index) {
    for (const handle of ["nw", "ne", "sw", "se"]) {
      const grip = document.createElement("span");
      grip.className = "ann-handle ann-handle-" + handle;
      grip.addEventListener("mousedown", (event) => {
        event.stopPropagation();
        startDrag(event, { mode: "resize", index, corner: handle, startBox: { ...box } });
      });
      div.appendChild(grip);
    }
    const del = document.createElement("button");
    del.type = "button";
    del.className = "ann-delete";
    del.textContent = "×";
    del.title = "Box löschen";
    del.addEventListener("mousedown", (event) => event.stopPropagation());
    del.addEventListener("click", (event) => {
      event.stopPropagation();
      deleteBox(index);
    });
    div.appendChild(del);
  }
  return div;
}

function toNatural(clientX, clientY) {
  const img = el("ann-image");
  const rect = img.getBoundingClientRect();
  const px = (clientX - rect.left) / rect.width;
  const py = (clientY - rect.top) / rect.height;
  return {
    x: Math.max(0, Math.min(img.naturalWidth, px * img.naturalWidth)),
    y: Math.max(0, Math.min(img.naturalHeight, py * img.naturalHeight)),
  };
}

function startDrag(event, drag) {
  const start = toNatural(event.clientX, event.clientY);
  ann.drag = { ...drag, startPoint: start };
  window.addEventListener("mousemove", onDragMove);
  window.addEventListener("mouseup", onDragEnd);
}

function onDragMove(event) {
  if (!ann.drag) return;
  const point = toNatural(event.clientX, event.clientY);
  const { mode, index, startBox, startPoint, corner } = ann.drag;
  const dx = point.x - startPoint.x;
  const dy = point.y - startPoint.y;

  if (mode === "new") {
    ann.boxes[index] = normaliseBox(startPoint.x, startPoint.y, point.x, point.y);
  } else if (mode === "move") {
    const w = startBox.x2 - startBox.x1;
    const h = startBox.y2 - startBox.y1;
    const img = el("ann-image");
    let x1 = startBox.x1 + dx;
    let y1 = startBox.y1 + dy;
    x1 = Math.max(0, Math.min(img.naturalWidth - w, x1));
    y1 = Math.max(0, Math.min(img.naturalHeight - h, y1));
    ann.boxes[index] = { ...startBox, x1, y1, x2: x1 + w, y2: y1 + h };
  } else if (mode === "resize") {
    let { x1, y1, x2, y2 } = startBox;
    if (corner.includes("n")) y1 = point.y; else y2 = point.y;
    if (corner.includes("w")) x1 = point.x; else x2 = point.x;
    ann.boxes[index] = normaliseBox(x1, y1, x2, y2, startBox.target_track);
  }
  renderBoxes();
}

function normaliseBox(x1, y1, x2, y2, targetTrack) {
  return {
    x1: Math.min(x1, x2), y1: Math.min(y1, y2),
    x2: Math.max(x1, x2), y2: Math.max(y1, y2),
    target_track: targetTrack ?? null,
  };
}

function onDragEnd() {
  window.removeEventListener("mousemove", onDragMove);
  window.removeEventListener("mouseup", onDragEnd);
  if (!ann.drag) return;
  const wasNew = ann.drag.mode === "new";
  const index = ann.drag.index;
  ann.drag = null;

  const box = ann.boxes[index];
  const tooSmall = !box || box.x2 - box.x1 < 3 || box.y2 - box.y1 < 3;
  if (wasNew && tooSmall) {
    ann.boxes.splice(index, 1);
    ann.selected = null;
    renderBoxes();
    renderBoxList();
    return;
  }
  if (wasNew) ann.selected = index;
  renderBoxes();
  renderBoxList();
  saveBoxes();
}

function deleteBox(index) {
  ann.boxes.splice(index, 1);
  ann.selected = null;
  renderBoxes();
  renderBoxList();
  saveBoxes();
}

function renderBoxList() {
  el("ann-box-count").textContent = ann.boxes.length ? `(${ann.boxes.length})` : "";
  const list = el("ann-box-list");
  list.textContent = "";
  if (!ann.boxes.length) {
    const info = document.createElement("li");
    info.className = "marks-empty";
    info.textContent = "Keine Box gezeichnet.";
    list.appendChild(info);
    return;
  }
  ann.boxes.forEach((box, index) => {
    const li = document.createElement("li");
    li.className = "gt-item";
    const row = document.createElement("div");
    row.className = "gt-row";

    const label = document.createElement("span");
    label.textContent = `Box ${index + 1} · ${Math.round(box.x2 - box.x1)}×${Math.round(box.y2 - box.y1)} px`;
    row.appendChild(label);

    const del = document.createElement("button");
    del.type = "button";
    del.className = "gt-ghost";
    del.textContent = "löschen";
    del.addEventListener("click", () => deleteBox(index));
    row.appendChild(del);

    li.appendChild(row);
    list.appendChild(li);
  });
}

/* ------------------------------------------------------------ Navigation */

function goTo(delta) {
  const next = ann.index + delta;
  if (next < 0 || next >= ann.images.length) return;
  ann.index = next;
  showCurrent();
}

el("ann-overlay").addEventListener("mousedown", (event) => {
  if (event.target !== el("ann-overlay")) return; // Box/Griff behandeln sich selbst
  ann.selected = null;
  const index = ann.boxes.length;
  ann.boxes.push({ x1: 0, y1: 0, x2: 0, y2: 0, target_track: null });
  startDrag(event, { mode: "new", index, startBox: null });
});

el("ann-prev").addEventListener("click", () => goTo(-1));
el("ann-next").addEventListener("click", () => goTo(1));
el("ann-jump-go").addEventListener("click", () => jumpToKey(el("ann-jump-key").value.trim()));
el("ann-jump-key").addEventListener("keydown", (event) => {
  if (event.key === "Enter") { event.preventDefault(); jumpToKey(el("ann-jump-key").value.trim()); }
});

document.addEventListener("keydown", (event) => {
  const tag = document.activeElement && document.activeElement.tagName;
  if (tag === "INPUT" || tag === "TEXTAREA") return;
  if (event.ctrlKey || event.altKey || event.metaKey || event.shiftKey) return;
  if (event.key === "ArrowRight") { event.preventDefault(); goTo(1); }
  else if (event.key === "ArrowLeft") { event.preventDefault(); goTo(-1); }
  else if (event.key === "Delete" && ann.selected != null) {
    event.preventDefault();
    deleteBox(ann.selected);
  }
});

el("ann-note").addEventListener("change", () => {
  const image = current();
  if (!image || !image.annotation) return;
  api("/api/annotation/box", {
    key: image.key, scene: image.scene, track_id: image.track_id,
    timestamp: image.timestamp, frame: image.frame,
    state: image.annotation.state, boxes: image.annotation.boxes,
    note: el("ann-note").value,
  }).then((res) => { image.annotation = res.entry; });
});

load();
