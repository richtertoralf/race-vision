"use strict";

const STATUS_BADGE = { geeignet: "✓", ungeeignet: "✗", ungeprueft: "?" };

const el = (id) => document.getElementById(id);

const state = {
  groups: [],
  filter: "alle",
  current: null, // Pfad des gewählten Videos
  visible: [], // Pfade der aktuell sichtbaren Videos
};

/* ------------------------------------------------------------ Hilfsmittel */

function fmtTime(seconds) {
  if (!isFinite(seconds) || seconds < 0) return "--:--";
  const s = Math.floor(seconds % 60);
  const m = Math.floor(seconds / 60) % 60;
  const h = Math.floor(seconds / 3600);
  const pad = (n) => String(n).padStart(2, "0");
  return h > 0 ? `${h}:${pad(m)}:${pad(s)}` : `${pad(m)}:${pad(s)}`;
}

function fmtSize(bytes) {
  const mb = bytes / 1048576;
  return mb >= 1024 ? `${(mb / 1024).toFixed(1)} GB` : `${Math.round(mb)} MB`;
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

function findVideo(path) {
  for (const group of state.groups) {
    const hit = group.videos.find((v) => v.path === path);
    if (hit) return hit;
  }
  return null;
}

/* ------------------------------------------------------------ Videoliste */

async function loadVideos(keepCurrent = true) {
  const res = await fetch("/api/videos");
  const data = await res.json();
  state.groups = data.groups;
  renderList();
  if (keepCurrent && state.current && findVideo(state.current)) {
    renderPanel();
  } else if (!findVideo(state.current)) {
    state.current = null;
    el("workspace").hidden = true;
    el("empty").hidden = false;
  }
}

function matchesFilter(video) {
  return state.filter === "alle" || video.status === state.filter;
}

function renderList() {
  const list = el("videolist");
  list.textContent = "";
  state.visible = [];

  let total = 0;
  const tally = { geeignet: 0, ungeeignet: 0, ungeprueft: 0 };

  for (const group of state.groups) {
    const shown = group.videos.filter(matchesFilter);
    for (const video of group.videos) {
      total += 1;
      tally[video.status] = (tally[video.status] || 0) + 1;
    }
    if (!shown.length) continue;

    const heading = document.createElement("div");
    heading.className = "group-name";
    heading.textContent = group.name;
    list.appendChild(heading);

    for (const video of shown) {
      state.visible.push(video.path);
      list.appendChild(renderItem(video));
    }
  }

  if (!state.visible.length) {
    const info = document.createElement("div");
    info.className = "marks-empty";
    info.style.padding = "14px 16px";
    info.textContent = total
      ? "Keine Videos in diesem Filter."
      : "Keine Videodateien gefunden.";
    list.appendChild(info);
  }

  el("counts").textContent =
    `${total} Videos · ${tally.geeignet} geeignet · ` +
    `${tally.ungeeignet} ungeeignet · ${tally.ungeprueft} ungeprüft`;
}

function renderItem(video) {
  const button = document.createElement("button");
  button.className = "item" + (video.path === state.current ? " is-current" : "");
  button.type = "button";
  button.dataset.path = video.path;

  const badge = document.createElement("span");
  badge.className = `badge ${video.status}`;
  badge.textContent = STATUS_BADGE[video.status] || "?";
  button.appendChild(badge);

  const name = document.createElement("span");
  name.className = "name";
  name.textContent = video.name.replace(/\.[^.]+$/, "");
  button.appendChild(name);

  const sub = document.createElement("span");
  sub.className = "sub";
  const bits = [];
  if (video.subdir) bits.push(video.subdir);
  if (video.duration) bits.push(fmtTime(video.duration));
  bits.push(fmtSize(video.size));
  if (video.marks.length) bits.push(`${video.marks.length} Marken`);
  sub.textContent = bits.join(" · ");
  button.appendChild(sub);

  button.addEventListener("click", () => selectVideo(video.path));
  return button;
}

/* --------------------------------------------------------------- Auswahl */

function selectVideo(path) {
  const video = findVideo(path);
  if (!video) return;

  const changed = state.current !== path;
  state.current = path;

  if (changed) {
    const player = el("player");
    player.src = "/media/" + path.split("/").map(encodeURIComponent).join("/");
    player.load();
    player.playbackRate = 1;
    updateRateUI();
  }

  el("empty").hidden = true;
  el("workspace").hidden = false;
  renderList();
  renderPanel();
}

function renderPanel() {
  const video = findVideo(state.current);
  if (!video) return;

  el("title").textContent = video.path;
  const bits = [];
  if (video.duration) bits.push(`Laufzeit ${fmtTime(video.duration)}`);
  bits.push(fmtSize(video.size));
  bits.push(new Date(video.mtime * 1000).toLocaleString("de-DE"));
  el("subtitle").textContent = bits.join(" · ");

  for (const button of document.querySelectorAll(".status")) {
    button.classList.toggle("is-active", button.dataset.status === video.status);
  }

  const note = el("note");
  if (document.activeElement !== note) note.value = video.note || "";

  renderMarks(video);
}

function renderMarks(video) {
  const list = el("marks");
  list.textContent = "";

  if (!video.marks.length) {
    const info = document.createElement("li");
    info.className = "marks-empty";
    info.textContent = "Noch keine Zeitmarken.";
    list.appendChild(info);
    return;
  }

  for (const mark of video.marks) {
    const row = document.createElement("li");

    const jump = document.createElement("button");
    jump.className = "mark-time";
    jump.type = "button";
    jump.textContent = fmtTime(mark.t);
    jump.title = "Video an diese Stelle setzen";
    jump.addEventListener("click", () => {
      const player = el("player");
      player.currentTime = mark.t;
      player.focus();
    });
    row.appendChild(jump);

    const note = document.createElement("input");
    note.className = "mark-note";
    note.type = "text";
    note.value = mark.note || "";
    note.placeholder = "Bemerkung …";
    note.addEventListener("change", async () => {
      await api("/api/marks/update", {
        path: video.path,
        t: mark.t,
        note: note.value,
      });
      mark.note = note.value;
    });
    row.appendChild(note);

    const del = document.createElement("button");
    del.className = "mark-del";
    del.type = "button";
    del.title = "Zeitmarke löschen";
    del.textContent = "×";
    del.addEventListener("click", async () => {
      const res = await api("/api/marks/delete", { path: video.path, t: mark.t });
      applyEntry(video, res.entry);
    });
    row.appendChild(del);

    list.appendChild(row);
  }
}

function applyEntry(video, entry) {
  video.status = entry.status || "ungeprueft";
  video.note = entry.note || "";
  video.marks = entry.marks || [];
  renderList();
  renderPanel();
}

/* ---------------------------------------------------------- Interaktion */

async function setStatus(status) {
  const video = findVideo(state.current);
  if (!video) return;
  const res = await api("/api/review", { path: video.path, status });
  applyEntry(video, res.entry);
}

let noteTimer = null;

function scheduleNoteSave() {
  clearTimeout(noteTimer);
  el("note-state").textContent = "…";
  noteTimer = setTimeout(saveNote, 600);
}

async function saveNote() {
  const video = findVideo(state.current);
  if (!video) return;
  const value = el("note").value;
  const res = await api("/api/review", { path: video.path, note: value });
  applyEntry(video, res.entry);
  el("note-state").textContent = "gespeichert";
  setTimeout(() => {
    if (el("note-state").textContent === "gespeichert") el("note-state").textContent = "";
  }, 1500);
}

async function addMark() {
  const video = findVideo(state.current);
  if (!video) return;
  const input = el("mark-note");
  const res = await api("/api/marks/add", {
    path: video.path,
    t: el("player").currentTime,
    note: input.value.trim(),
  });
  input.value = "";
  applyEntry(video, res.entry);
}

function setRate(rate) {
  const player = el("player");
  player.playbackRate = Math.min(16, Math.max(0.25, rate));
  updateRateUI();
}

function updateRateUI() {
  const rate = el("player").playbackRate;
  for (const button of document.querySelectorAll(".rate")) {
    button.classList.toggle("is-active", Number(button.dataset.rate) === rate);
  }
  const badge = el("rate-badge");
  badge.hidden = rate === 1;
  badge.textContent = `${rate}×`;
}

function step(seconds) {
  const player = el("player");
  if (!isFinite(player.duration)) return;
  player.currentTime = Math.min(
    player.duration,
    Math.max(0, player.currentTime + seconds)
  );
}

/* --------------------------------------------------------- Tastaturkürzel */

/* Bewusst nur vier: Leertaste, Pfeil links, Pfeil rechts und M.
   Alles andere läuft über sichtbare Bedienelemente oder die Controls des
   Videoplayers. */

function isTyping(target) {
  return (
    target instanceof HTMLElement &&
    (target.tagName === "INPUT" ||
      target.tagName === "TEXTAREA" ||
      target.isContentEditable)
  );
}

document.addEventListener("keydown", (event) => {
  // In Eingabefeldern bleibt die Browser-Standardbedienung unangetastet.
  if (isTyping(event.target)) return;
  if (event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
  if (!state.current) return;

  const player = el("player");

  switch (event.key) {
    case " ":
      event.preventDefault();
      player.paused ? player.play() : player.pause();
      break;
    case "ArrowLeft":
      event.preventDefault();
      step(-5);
      break;
    case "ArrowRight":
      event.preventDefault();
      step(5);
      break;
    case "m":
    case "M":
      event.preventDefault();
      addMark();
      break;
    default:
      break;
  }
});

/* ------------------------------------------------------------------ Start */

for (const button of document.querySelectorAll(".filter")) {
  button.addEventListener("click", () => {
    state.filter = button.dataset.filter;
    for (const other of document.querySelectorAll(".filter")) {
      other.classList.toggle("is-active", other === button);
    }
    renderList();
  });
}

for (const button of document.querySelectorAll(".status")) {
  button.addEventListener("click", () => setStatus(button.dataset.status));
}

for (const button of document.querySelectorAll(".rate")) {
  button.addEventListener("click", () => setRate(Number(button.dataset.rate)));
}

el("note").addEventListener("input", scheduleNoteSave);
el("note").addEventListener("blur", () => {
  clearTimeout(noteTimer);
  saveNote();
});

el("add-mark").addEventListener("click", addMark);
el("mark-note").addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    event.preventDefault();
    addMark();
  }
});

el("player").addEventListener("ratechange", updateRateUI);
el("reload").addEventListener("click", () => loadVideos());
loadVideos();
