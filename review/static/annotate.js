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

// Annotation set from the URL; empty means the original BIB dataset list.
const SET = new URLSearchParams(location.search).get("set") || "";

const ann = {
  schema: {},
  imagePrefix: "/media-m3a/",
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
    body: JSON.stringify({ ...payload, set: SET }),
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
  const res = await fetch("/api/annotation/worklist?set=" + encodeURIComponent(SET));
  const data = await res.json();
  if (!data.available) {
    el("ann-body").textContent = SET
      ? "Keine Arbeitsliste für diesen Annotationssatz gefunden."
      : "Keine Arbeitsliste gefunden (review/annotation_worklist.json).";
    return;
  }
  ann.images = data.images;
  ann.progress = data.progress;
  ann.schema = data.schema || {};
  ann.imagePrefix = data.image_prefix || "/media-m3a/";
  renderSetName();
  renderSets(data.set_progress || {});
  el("ann-guide").hidden = !(ann.schema.require_owner || ann.schema.require_readability);
  if (SET) {
    // The hard cases refer to the original list only.
    el("ann-special-cases").closest(".field").hidden = true;
    // The set description is long; it sits in the collapsible guide, not above the image.
    el("ann-subtitle").hidden = true;
    if (data.meta && data.meta.description) {
      el("ann-set-description").textContent = data.meta.description;
      el("ann-set-description").hidden = false;
    }
  } else {
    renderSpecialCases();
  }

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
  // A plain number is the image number shown in the header ("Bild N", 1-based).
  const index = /^\d+$/.test(key)
    ? (Number(key) >= 1 && Number(key) <= ann.images.length ? Number(key) - 1 : -1)
    : ann.images.findIndex((img) => img.key === key);
  if (index < 0) {
    alert("Bild nicht in der Arbeitsliste gefunden: " + key);
    return;
  }
  ann.index = index;
  showCurrent();
  history.replaceState(null, "", "/annotate?" + (SET ? "set=" + encodeURIComponent(SET) + "&" : "") +
    "key=" + encodeURIComponent(ann.images[index].key));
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
  renderTags();
  renderShortcutHint();
  loadImage();
}

function renderProgress() {
  const p = ann.progress;
  const image = current();
  const n = image ? ann.index + 1 : 0;
  el("ann-progress").textContent =
    `Satz ${SET || ORIGINAL_SET_LABEL} · ${doneCount(p)}/${p.total || 0} fertig · Bild ${n}/${ann.images.length} · ${p.boxes || 0} mit Box · ` +
    `${p.no_bib_visible || 0} kein BIB · ${p.unclear || 0} unklar · ${p.open || 0} offen` +
    ("incomplete" in p ? ` · ${p.incomplete} unvollständig` : "");
}

function renderContext() {
  const image = current();
  if (!image) return;
  el("ann-context").textContent = SET
    // Sets are blinded: no scene, source, split or stratum on screen.
    ? (isPair(image)
      ? `Bild ${ann.index + 1} · Vergleichsbild: Sind A und B dieselbe Person? Boxen sind nicht nötig.`
      : `Bild ${ann.index + 1} · Personenhöhe ${Math.round(image.height_px || 0)} px`)
    : `${image.scene} · Track ${image.track_id} · t=${image.timestamp.toFixed(3)} s` +
      (image.forced_hard_case ? " · bekannter Schwierigkeitsfall" : "");
  renderMissing();
}

function renderMissing() {
  // Name every attribute the set's schema still needs, right under the image.
  const box = el("ann-missing");
  if (!box) return;
  const missing = [];
  const image = current();
  if (SET && isPair(image) && !currentTag(image, (image.annotation && image.annotation.note) || "")) {
    missing.push("Vergleichsbild: G gleiche Person · V verschiedene Personen · U unklar");
  }
  ann.boxes.forEach((b, i) => {
    if (ann.schema.require_owner && b.target_track == null) missing.push(`Box ${i + 1}: Zielperson oder andere Person?`);
    if (ann.schema.require_readability && b.target_track === true && b.readable == null) {
      missing.push(`Box ${i + 1}: lesbar oder nicht lesbar?`);
    }
    if (ann.schema.require_number && b.readable === true && !b.number) missing.push(`Box ${i + 1}: Nummer eintragen`);
  });
  box.textContent = missing.length ? "Noch offen – " + missing.join(" · ") : "";
  box.hidden = !missing.length;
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
    // On comparison images the keys belong to the pair choice (U = unklar there).
    withKey(btn, STATE_LABEL[state], SET && isPair(image) ? null : STATE_KEYS[state]);
    btn.addEventListener("click", () => setImageState(state));
    wrap.appendChild(btn);
  }
  const hint = document.createElement("span");
  hint.className = "hint";
  hint.textContent = activeState === "boxes" ? " (Boxen gesetzt)" : "";
  wrap.appendChild(hint);
  if (image && image.person_in_crop) {
    const flag = document.createElement("button");
    flag.type = "button";
    const flagged = Boolean(image.annotation && image.annotation.box_error);
    flag.className = "loc-state" + (flagged ? " is-active" : "");
    flag.dataset.state = "unclear";
    flag.textContent = "Personenbox fehlerhaft";
    flag.title = "Die gestrichelte Box umfasst nicht im Wesentlichen eine Person";
    flag.disabled = !(image.annotation);
    flag.addEventListener("click", () => toggleBoxError());
    wrap.appendChild(flag);
  }
  renderTags();
}

async function toggleBoxError() {
  const image = current();
  if (!image || !image.annotation) return;
  const res = await api("/api/annotation/box", {
    key: image.key, scene: image.scene, track_id: image.track_id,
    timestamp: image.timestamp, frame: image.frame, state: image.annotation.state,
    boxes: image.annotation.boxes, note: image.annotation.note || "",
    box_error: !image.annotation.box_error,
  });
  image.annotation = res.entry;
  renderStates();
}

// The stored note goes along with every save: the server replaces the whole entry,
// and the note carries the role tag (A/K/?) or the pair decision.
function currentNote() {
  const image = current();
  return (image && image.annotation && image.annotation.note) || "";
}

function currentBoxError() {
  const image = current();
  return image && image.annotation && image.annotation.box_error ? true : null;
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
    note: currentNote(), box_error: currentBoxError(),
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
      body: JSON.stringify({ key: image.key, set: SET }),
    });
    image.annotation = null;
  } else {
    const entry = await api("/api/annotation/box", {
      key: image.key, scene: image.scene, track_id: image.track_id,
      timestamp: image.timestamp, frame: image.frame, state: "boxes",
      boxes: ann.boxes, note: currentNote(), box_error: currentBoxError(),
    });
    image.annotation = entry.entry;
  }
  ann.progress = await refreshProgress();
  renderProgress();
  renderStates();
  renderBoxList();
}

async function refreshProgress() {
  const res = await fetch("/api/annotation/worklist?set=" + encodeURIComponent(SET));
  const data = await res.json();
  renderSets(data.set_progress || {});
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
  img.src = ann.imagePrefix + image.scene + "/" + image.crop;
  img.onload = () => { fitImage(); renderBoxes(); };
}

// Largest size that fits the free space below the image top and the stage width,
// keeping the aspect ratio: no page scrolling and no letterbox around the image.
// The reserve leaves room for the "Noch offen" line that appears while boxes are incomplete.
function fitImage() {
  const img = el("ann-image");
  if (!img.naturalWidth) return;
  el("ann-body").scrollTop = 0; // measure from the unscrolled layout
  const below = el("ann-context").offsetHeight + el("ann-missing").offsetHeight +
    el("shortcut-hint").offsetHeight + 64;
  const freeH = window.innerHeight - img.getBoundingClientRect().top - below;
  const freeW = el("ann-stage").clientWidth - 2;
  const scale = Math.min(freeH / img.naturalHeight, freeW / img.naturalWidth);
  img.style.height = Math.max(240, Math.floor(img.naturalHeight * scale)) + "px";
}

window.addEventListener("resize", () => { fitImage(); renderBoxes(); });

function renderBoxes() {
  const overlay = el("ann-overlay");
  overlay.textContent = "";
  const img = el("ann-image");
  if (!img.naturalWidth) return;
  const image = current();
  if (image && image.person_in_crop) {
    // The tracked person whose BIB counts as "Zielperson"; not editable.
    const [x1, y1, x2, y2] = image.person_in_crop;
    const person = document.createElement("div");
    person.className = "ann-person";
    person.style.left = pct(x1, img.naturalWidth);
    person.style.top = pct(y1, img.naturalHeight);
    person.style.width = pct(x2 - x1, img.naturalWidth);
    person.style.height = pct(y2 - y1, img.naturalHeight);
    overlay.appendChild(person);
  }
  ann.boxes.forEach((box, index) => overlay.appendChild(boxElement(box, index)));
}

function pct(value, total) {
  return Math.max(0, Math.min(100, (value / total) * 100)) + "%";
}

function boxElement(box, index) {
  const img = el("ann-image");
  const w = img.naturalWidth, h = img.naturalHeight;
  const div = document.createElement("div");
  const owner = box.target_track === true ? " ann-target" : box.target_track === false ? " ann-other" : "";
  div.className = "loc-region ann-box" + owner + (ann.selected === index ? " is-hit" : "");
  div.style.left = pct(box.x1, w);
  div.style.top = pct(box.y1, h);
  div.style.width = pct(box.x2 - box.x1, w);
  div.style.height = pct(box.y2 - box.y1, h);
  div.dataset.index = String(index);

  // Number badge, the same as on the list entry; inside the box when it touches the top edge.
  const badge = document.createElement("span");
  badge.className = "ann-box-label";
  badge.textContent = String(index + 1);
  if (box.y1 < 0.06 * h) { badge.style.bottom = "auto"; badge.style.top = "0"; badge.style.marginBottom = "0"; }
  div.appendChild(badge);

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
    ann.boxes[index] = normaliseBox(x1, y1, x2, y2, startBox.target_track, startBox.readable);
  }
  renderBoxes();
}

function normaliseBox(x1, y1, x2, y2, targetTrack, readable) {
  const box = {
    x1: Math.min(x1, x2), y1: Math.min(y1, y2),
    x2: Math.max(x1, x2), y2: Math.max(y1, y2),
    target_track: targetTrack ?? null,
  };
  if (readable !== undefined && readable !== null) box.readable = readable;
  return box;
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
  renderMissing();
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
    li.className = "gt-item" + (ann.selected === index ? " is-selected" : "");
    const row = document.createElement("div");
    row.className = "gt-row";
    // Clicking the entry selects the box in the image (and the other way round).
    row.addEventListener("click", () => {
      ann.selected = index;
      renderBoxes();
      renderBoxList();
    });

    const owner = box.target_track === true ? " ann-target" : box.target_track === false ? " ann-other" : "";
    const badge = document.createElement("span");
    badge.className = "ann-item-label" + owner;
    badge.textContent = String(index + 1);
    const label = document.createElement("span");
    label.textContent = `Box ${Math.round(box.x2 - box.x1)}×${Math.round(box.y2 - box.y1)} px`;
    row.append(badge, label);

    const del = document.createElement("button");
    del.type = "button";
    del.className = "gt-ghost";
    del.textContent = "löschen";
    del.addEventListener("click", (event) => { event.stopPropagation(); deleteBox(index); });
    row.appendChild(del);
    li.appendChild(row);

    if (ann.schema.require_owner) {
      li.appendChild(radioGroup(`owner-${index}`, "Startnummer gehört zu:",
        [["Zielperson", true, "Z"], ["andere Person", false, "O"]],
        box.target_track, (value) => setOwner(index, value), false));
    }
    if (ann.schema.require_readability) {
      li.appendChild(radioGroup(`readable-${index}`, "Nummer lesbar?",
        [["ja, alle Ziffern sicher", true, "L"], ["nein", false, "X"]],
        box.readable, (value) => setReadable(index, value), box.target_track !== true));
    }
    if (ann.schema.require_number && box.readable === true) {
      li.appendChild(numberField(index, box.number || ""));
    }
    list.appendChild(li);
  });
}

// Typed digits are data entry, not a shortcut; Enter or leaving the field saves.
function numberField(index, value) {
  const wrap = document.createElement("label");
  wrap.className = "ann-number" + (value ? "" : " is-open");
  wrap.append("Nummer: ");
  const input = document.createElement("input");
  input.type = "text";
  input.inputMode = "text";
  input.value = value;
  input.placeholder = "z. B. 507, ?49 oder 81/87";
  const hint = document.createElement("span");
  hint.className = "ann-number-hint";
  input.addEventListener("keydown", (event) => { if (event.key === "Enter") input.blur(); });
  input.addEventListener("change", () => {
    const text = input.value.trim();
    if (text && !/^(?=[\d?]*\d)[\d?]{1,5}(\/(?=[\d?]*\d)[\d?]{1,5})*$/.test(text)) {
      // Shown inline and not saved; the typed text stays for correction.
      hint.textContent = "Ziffern und ? für eine unbekannte Ziffer; Alternativen mit /. Mindestens eine Ziffer je Alternative.";
      return;
    }
    setNumber(index, text);
  });
  wrap.append(input, hint);
  return wrap;
}

function setNumber(index, value) {
  const box = ann.boxes[index];
  if (value) box.number = value; else delete box.number;
  renderBoxList();
  saveBoxes();
}

// Real radio buttons so the choice is ticked, never typed. Focus is dropped
// after a pick: a focused radio would swallow the ←/→ image navigation.
function radioGroup(name, title, choices, current, onPick, disabled) {
  const group = document.createElement("fieldset");
  group.className = "ann-radio" + (!disabled && current == null ? " is-open" : "");
  group.disabled = disabled;
  const legend = document.createElement("legend");
  legend.textContent = disabled ? `${title} (nur bei Zielperson)` : title;
  group.appendChild(legend);
  for (const [text, value, key] of choices) {
    const label = document.createElement("label");
    const input = document.createElement("input");
    input.type = "radio";
    input.name = name;
    input.checked = current === value;
    input.addEventListener("change", () => { input.blur(); onPick(value); });
    label.append(input);
    withKey(label, text, key);
    group.appendChild(label);
  }
  return group;
}

function setOwner(index, value) {
  const box = ann.boxes[index];
  box.target_track = box.target_track === value ? null : value;
  if (box.target_track !== true) { delete box.readable; delete box.number; }
  renderBoxes();
  renderBoxList();
  saveBoxes();
}

function setReadable(index, value) {
  const box = ann.boxes[index];
  if (box.readable === value) delete box.readable; else box.readable = value;
  if (box.readable !== true) delete box.number;
  renderBoxList();
  return saveBoxes();
}

const ORIGINAL_SET_LABEL = "BIB-Datensatz (Standard)";

function renderSetName() {
  const name = SET || ORIGINAL_SET_LABEL;
  el("ann-set-name").textContent = "– " + name;
  document.title = name + " – BIB-Box-Annotation";
}

// Done = annotated and complete under the set's schema.
function doneCount(p) {
  return (p.total || 0) - (p.open || 0) - (p.incomplete || 0);
}

// Set bar above the footer: every set with its progress, a click switches set.
function renderSets(setProgress) {
  const bar = el("ann-setbar");
  bar.textContent = "";
  for (const [name, p] of Object.entries(setProgress)) {
    const done = doneCount(p);
    const finished = done === p.total;
    const link = document.createElement("a");
    link.href = "/annotate" + (name ? "?set=" + encodeURIComponent(name) : "");
    link.className = "ann-set" + (name === SET ? " is-current" : "") + (finished ? " is-finished" : "");
    link.title = `${p.total} Bilder · ${done} fertig · ${p.open || 0} offen` +
      ("incomplete" in p ? ` · ${p.incomplete} unvollständig` : "");
    const title = document.createElement("span");
    title.className = "ann-set-title";
    title.textContent = (finished ? "✓ " : "") + (name || ORIGINAL_SET_LABEL);
    const count = document.createElement("span");
    count.className = "ann-set-count";
    count.textContent = `${done}/${p.total}`;
    const meter = document.createElement("span");
    meter.className = "ann-set-meter";
    const fill = document.createElement("span");
    fill.style.width = (p.total ? (100 * done) / p.total : 0) + "%";
    meter.appendChild(fill);
    const head = document.createElement("span");
    head.className = "ann-set-head";
    head.append(title, count);
    link.append(head, meter);
    bar.appendChild(link);
  }
}

function isOpen(image) {
  const a = image.annotation;
  if (!a) return true;
  if (a.complete === false) return true;
  return false;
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
el("ann-next-open").addEventListener("click", () => {
  const n = ann.images.length;
  for (let step = 1; step <= n; step++) {
    const i = (ann.index + step) % n;
    if (isOpen(ann.images[i])) { ann.index = i; showCurrent(); return; }
  }
  alert("Alle Bilder sind vollständig annotiert.");
});
el("ann-next").addEventListener("click", () => goTo(1));
el("ann-jump-go").addEventListener("click", () => jumpToKey(el("ann-jump-key").value.trim()));
el("ann-jump-key").addEventListener("keydown", (event) => {
  if (event.key === "Enter") { event.preventDefault(); jumpToKey(el("ann-jump-key").value.trim()); }
});

/* ------------------------------------------------------------ Tastenkuerzel
   Every key is written on its button and in the line at the bottom, which
   changes with the image kind (single image or comparison image). */

const STATE_KEYS = { no_bib_visible: "N", unclear: "U" };
const TAG_KEYS = { A: "A", K: "K", "?": "?", gleich: "G", verschieden: "V", unklar: "U" };

function withKey(node, text, key) {
  node.append(text);
  if (!key) return;
  const kbd = document.createElement("kbd");
  kbd.textContent = key;
  node.append(" ", kbd);
}

function renderShortcutHint() {
  const image = current();
  const parts = ["←/→ Bild zurück/vor", "Leertaste nächstes offenes Bild"];
  if (SET && isPair(image)) {
    parts.push("G gleiche Person", "V verschiedene Personen", "U unklar");
  } else {
    parts.push("N kein BIB sichtbar", "U unklar");
    if (SET) parts.push("A/K/? Athlet/in, kein Athlet, unklar");
    if (ann.schema.require_owner) {
      parts.push("Box (ausgewählt oder einzige): Z Zielperson, O andere Person, " +
        "L lesbar → Nummer tippen + Enter, X nicht lesbar");
    }
    parts.push("Entf Box löschen");
  }
  el("shortcut-hint").textContent = parts.join(" · ");
}

// The box a key acts on: the selected one, else the only one.
function keyBoxIndex() {
  if (ann.selected != null && ann.boxes[ann.selected]) return ann.selected;
  return ann.boxes.length === 1 ? 0 : null;
}

function focusNumber(index) {
  const item = el("ann-box-list").children[index];
  const input = item && item.querySelector(".ann-number input");
  if (input) input.focus();
}

function onShortcut(key) {
  const image = current();
  if (!image) return false;
  if (key === "arrowright") goTo(1);
  else if (key === "arrowleft") goTo(-1);
  else if (key === " ") el("ann-next-open").click();
  else if (key === "delete" && ann.selected != null) deleteBox(ann.selected);
  else if (SET && isPair(image)) {
    const tag = { g: "gleich", v: "verschieden", u: "unklar" }[key];
    if (!tag) return false;
    setTag(tag);
  } else if (key === "n" || key === "u") {
    // Same as the button: the state replaces drawn boxes, so ask first.
    if (ann.boxes.length && !confirm("Gezeichnete Boxen verwerfen?")) return true;
    setImageState(key === "n" ? "no_bib_visible" : "unclear");
  } else if (SET && (key === "a" || key === "k" || key === "?")) {
    if (image.annotation) setTag(key.toUpperCase());
  } else if (ann.schema.require_owner && ["z", "o", "l", "x"].includes(key)) {
    const index = keyBoxIndex();
    if (index == null) return true;
    const box = ann.boxes[index];
    if (key === "z" && box.target_track !== true) setOwner(index, true);
    else if (key === "o" && box.target_track !== false) setOwner(index, false);
    else if ((key === "l" || key === "x") && box.target_track === true) {
      const readable = key === "l";
      // Saving redraws the box list, so the number field gets focus afterwards.
      const saved = box.readable !== readable ? setReadable(index, readable) : null;
      if (readable && ann.schema.require_number) Promise.resolve(saved).then(() => focusNumber(index));
    }
  } else return false;
  return true;
}

document.addEventListener("keydown", (event) => {
  const tag = document.activeElement && document.activeElement.tagName;
  if (tag === "INPUT" || tag === "TEXTAREA") return;
  if (event.ctrlKey || event.altKey || event.metaKey) return;
  // Shift is only allowed for "?", which needs it on most layouts.
  if (event.shiftKey && event.key !== "?") return;
  if (onShortcut(event.key.toLowerCase())) {
    event.preventDefault();
    // A focused button or fold would otherwise also react to Space.
    if (document.activeElement && document.activeElement !== document.body) document.activeElement.blur();
  }
});

// Einordnung per Knopf: schreibt ein Kürzel an den Anfang der Bemerkung, der übrige Text bleibt erhalten.
// Einzelbild: Rolle der Zielperson A (Athlet/in) / K (kein Athlet) / ? (unklar).
// Vergleichsbild (ohne Zielperson-Box): gleich / verschieden / unklar; es zählt das erste dieser Wörter.
const ROLE_TAGS = [["A", "Athlet/in"], ["K", "kein Athlet"], ["?", "unklar"]];
const PAIR_TAGS = [["gleich", "gleiche Person"], ["verschieden", "verschiedene Personen"], ["unklar", "unklar"]];
const ROLE_RE = /^\s*([AK?])(?=$|[\s,:;\-–])[\s,:;\-–]*/i;
const PAIR_RE = /^\s*(gleich|verschieden|unklar)[a-zäöü]*[\s,:;\-–]*/i;

function isPair(image) { return image && !image.person_in_crop; }

function currentTag(image, note) {
  if (isPair(image)) {
    const m = note.toLowerCase().match(/unklar|verschieden|gleich|selbe/);
    return m ? (m[0] === "selbe" ? "gleich" : m[0]) : null;
  }
  const m = note.match(ROLE_RE);
  return m ? m[1].toUpperCase() : null;
}

function renderTags() {
  const wrap = el("ann-tags");
  wrap.textContent = "";
  const image = current();
  if (!image) return;
  const pair = isPair(image);
  el("ann-tags-label").textContent = pair ? "A und B: dieselbe Person?" : "Zielperson";
  const note = (image.annotation && image.annotation.note) || "";
  const active = currentTag(image, note);
  for (const [tag, label] of pair ? PAIR_TAGS : ROLE_TAGS) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "loc-state" + (active === tag ? " is-active" : "");
    withKey(btn, label, TAG_KEYS[tag]);
    btn.disabled = !pair && !image.annotation;
    btn.addEventListener("click", () => setTag(tag));
    wrap.appendChild(btn);
  }
  if (!pair && !image.annotation) {
    const hint = document.createElement("span");
    hint.className = "hint";
    hint.textContent = " erst Box setzen oder „kein BIB sichtbar“";
    wrap.appendChild(hint);
  }
}

async function setTag(tag) {
  const image = current();
  if (!image) return;
  const pair = isPair(image);
  const note = (image.annotation && image.annotation.note) || "";
  const rest = note.replace(pair ? PAIR_RE : ROLE_RE, "").trim();
  const next = rest ? tag + " - " + rest : tag;
  const state = image.annotation ? image.annotation.state : "no_bib_visible";
  const res = await api("/api/annotation/box", {
    key: image.key, scene: image.scene, track_id: image.track_id,
    timestamp: image.timestamp, frame: image.frame, state: state,
    boxes: image.annotation ? image.annotation.boxes : [], note: next, box_error: currentBoxError(),
  });
  image.annotation = res.entry;
  el("ann-note").value = next;
  renderStates();
  renderTags();
  // A pair image is completed by its tag alone, so the counts change here too.
  ann.progress = await refreshProgress();
  renderProgress();
  renderMissing();
}

el("ann-note").addEventListener("change", () => {
  const image = current();
  if (!image || !image.annotation) return;
  api("/api/annotation/box", {
    key: image.key, scene: image.scene, track_id: image.track_id,
    timestamp: image.timestamp, frame: image.frame,
    state: image.annotation.state, boxes: image.annotation.boxes,
    note: el("ann-note").value, box_error: currentBoxError(),
  }).then(async (res) => {
    image.annotation = res.entry;
    renderTags();
    renderMissing();
    // A typed decision word completes a comparison image as well.
    ann.progress = await refreshProgress();
    renderProgress();
  });
});

load();
