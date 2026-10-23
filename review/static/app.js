"use strict";

const STATUS_BADGE = { geeignet: "✓", ungeeignet: "✗", ungeprueft: "?" };

/* Der Sichtungsgrad aus dem Ground-Truth-Review. Bewusst getrennt vom
   Videostatus geeignet/ungeeignet/ungeprueft: "geeignet + teilweise gesichtet"
   ist ein voellig normaler Zustand, und das Haekchen links bedeutet weiterhin
   "geeignet", nicht "fertig gesichtet". */
const COVERAGE_LABEL = {
  partial: "teilweise",
  complete: "vollständig",
};

function coverageText(coverage) {
  return COVERAGE_LABEL[coverage] || "nicht gesichtet";
}

const el = (id) => document.getElementById(id);

const state = {
  groups: [],
  filter: "alle",
  // Zweiter, unabhaengiger Filter. "geeignet + teilweise gesichtet" ist ein
  // normaler Zustand, deshalb duerfen sich die beiden nicht vermischen.
  coverageFilter: "alle",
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
  const statusOk = state.filter === "alle" || video.status === state.filter;
  const wanted = state.coverageFilter;
  const coverageOk =
    wanted === "alle" ||
    (wanted === "none" ? !video.coverage : video.coverage === wanted);
  return statusOk && coverageOk;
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

  // Eigene Zeile, damit der Sichtungsgrad nicht mit Laufzeit und Groesse
  // verschwimmt. Als Text, nicht nur als Farbe.
  const coverage = document.createElement("span");
  coverage.className =
    "coverage-tag" + (video.coverage ? ` is-${video.coverage}` : " is-none");
  coverage.textContent = `Sichtung: ${coverageText(video.coverage)}`;
  button.appendChild(coverage);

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
  // Trackdaten gibt es nur fuer Debugvideos; loadTrackData blendet den
  // Bereich sonst wieder aus.
  loadTrackData(path);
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

for (const button of document.querySelectorAll(".cfilter")) {
  button.addEventListener("click", () => {
    state.coverageFilter = button.dataset.coverageFilter;
    for (const other of document.querySelectorAll(".cfilter")) {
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

/* ===========================================================================
   Track Review -- menschliche Ground Truth

   Zwei Dinge sind hier wichtig und deshalb ausgeschrieben:

   1. Das Debugvideo und die Beobachtungen haben verschiedene Zeitachsen.
      Das Video laeuft mit der Detection Cadence (meist 10 fps), der
      Zeitstempel in den Daten gehoert zur Quellaufnahme. Verbunden wird
      deshalb ueber die Bildnummer: frame = round(currentTime * fps).

   2. Nicht bewertet ist kein Fehler. Die Oberflaeche zeigt "noch nicht
      bewertet" als neutralen Zustand -- keine Warnfarbe, keine Mahnung.
      Eine abgebrochene Sichtung ist der Normalfall.

   Bewusst ohne neue Tastenkuerzel: alles ist sichtbar und anklickbar.
   =========================================================================== */

const HUMAN_LABEL = {
  athlete: "Athlet",
  not_athlete: "kein Athlet",
  unclear: "unklar",
};

const ERROR_LABEL = {
  id_switch: "ID-Wechsel",
  merged: "zwei als einer",
  split: "einer zerteilt",
  wrong_box: "falsche Box",
  other: "anders",
};

const gt = {
  path: null,       // Debugvideo, zu dem Trackdaten vorliegen
  fps: 0,
  tracks: {},       // track_id -> automatische Zusammenfassung
  session: {},      // menschliche Urteile
  coverage: null,   // "partial" | "complete" | null, kommt vom Server
  evaluation: null,
  frame: -1,
  selected: null,
  pendingError: "",
  rangeStart: null,
  active: [],
  // M3a-Eignung, wie sie an der aktuellen Stelle bereits vorlag. Kommt fertig
  // gefiltert vom Server; hier wird nur dargestellt.
  bib: { available: false, active: {}, history: [] },
  bibKey: null,     // Signatur der zuletzt gezeichneten BIB-Liste
  // BIB-Localization-Smoke-Test: einmal je Lauf geladen, nicht pro Bild.
  loc: null,
  locPending: {},   // track_id -> {timestamp, regionIndex} vor dem Speichern
  spans: {},        // track_id -> [erstes Bild, letztes Bild]
  trackFilter: "alle",
  // Laufende Nummer der Bildabfrage. Eine Antwort, die zu einer aelteren
  // Abfrage gehoert, wird verworfen -- sonst ueberschreibt eine langsame
  // Antwort die Liste, waehrend das Video laengst weitergelaufen ist.
  seq: 0,
};

function gtEl(id) {
  return document.getElementById(id);
}

function gtJudgement(trackId) {
  return (gt.session.tracks || {})[String(trackId)] || null;
}

/* ------------------------------------------------------------ Laden */

async function loadTrackData(path) {
  gt.path = null;
  gt.selected = null;
  gt.frame = -1;
  gt.rangeStart = null;
  gt.bib = { available: false, active: {}, history: [] };
  gt.bibKey = null;
  gtEl("track-review").hidden = true;
  gtEl("bib-review").hidden = true;

  const res = await fetch("/api/tracks?path=" + encodeURIComponent(path));
  if (!res.ok) return;
  const data = await res.json();
  if (!data.has_tracks) return;

  gt.path = path;
  gt.fps = data.fps || 10;
  gt.tracks = data.tracks || {};
  gt.spans = {};
  for (const [id, first, last] of data.spans || []) gt.spans[id] = [first, last];
  gt.session = data.session || {};
  gt.coverage = data.coverage || null;
  gt.evaluation = data.evaluation;
  if (!gt.session.source_video && data.source_hint) {
    gt.session.source_video = data.source_hint;
  }

  gtEl("track-review").hidden = false;
  gtEl("bib-review").hidden = !data.has_bib;
  renderSourceOptions();
  renderGtChrome();
  renderAllTracks();
  refreshActive(true);
  loadLocalization();
}

function renderSourceOptions() {
  const select = gtEl("gt-source");
  const chosen = gt.session.source_video || "";
  select.textContent = "";

  const empty = document.createElement("option");
  empty.value = "";
  empty.textContent = "— nicht gesetzt —";
  select.appendChild(empty);

  for (const group of state.groups) {
    for (const video of group.videos) {
      if (video.path === gt.path) continue;
      const option = document.createElement("option");
      option.value = video.path;
      option.textContent = video.path;
      select.appendChild(option);
    }
  }
  select.value = chosen;
}

/* ---------------------------------------------------- Aktive Tracks */

function currentFrame() {
  const player = el("player");
  if (!gt.fps) return 0;
  return Math.max(0, Math.round(player.currentTime * gt.fps));
}

async function refreshActive(force = false) {
  if (!gt.path) return;
  const frame = currentFrame();
  if (!force && frame === gt.frame) return;
  gt.frame = frame;

  const seq = ++gt.seq;
  const res = await fetch(
    "/api/tracks/frame?path=" + encodeURIComponent(gt.path) + "&frame=" + frame
  );
  if (!res.ok) return;
  const data = await res.json();

  // Zwischenzeitlich wurde schon wieder weitergefragt: diese Antwort gehoert
  // zu einem Bild, das nicht mehr zu sehen ist.
  if (seq !== gt.seq) return;

  gt.active = data.observations || [];
  gt.bib = data.bib || { available: false, active: {}, history: [] };
  gtEl("gt-frame").textContent =
    `Bild ${data.frame}` +
    (data.timestamp != null ? ` · Quelle ${fmtTime(data.timestamp)}` : "");
  renderActive();
  renderBib();
}

function renderActive() {
  const list = gtEl("gt-active");
  list.textContent = "";

  if (!gt.active.length) {
    const info = document.createElement("li");
    info.className = "marks-empty";
    info.textContent = "Hier ist gerade kein Track aktiv.";
    list.appendChild(info);
    return;
  }

  for (const obs of gt.active) {
    const auto = gt.tracks[String(obs.track_id)] || {};
    const judged = gtJudgement(obs.track_id);

    const row = document.createElement("li");
    row.className =
      "gt-item" + (gt.selected === obs.track_id ? " is-current" : "");

    const pick = document.createElement("button");
    pick.type = "button";
    pick.className = "gt-pick";

    const id = document.createElement("span");
    id.className = "gt-id";
    // Dieselbe Schreibweise wie im Debugvideo: P statt ID heisst vorlaeufig.
    id.textContent = (auto.state === "confirmed" ? "ID " : "P ") + obs.track_id;
    pick.appendChild(id);

    const role = document.createElement("span");
    role.className = "gt-auto";
    const score = auto.role_score ? ` ${Math.round(auto.role_score * 100)} %` : "";
    role.textContent = `${auto.role || "?"}${score}`;
    pick.appendChild(role);

    const size = document.createElement("span");
    size.className = "gt-box";
    const height = Math.round(obs.bbox[3] - obs.bbox[1]);
    size.textContent = `${height} px`;
    pick.appendChild(size);

    const verdict = document.createElement("span");
    verdict.className = "gt-verdict" + (judged ? " is-judged" : "");
    if (judged) {
      const bits = [HUMAN_LABEL[judged.human_role] || judged.human_role];
      if (judged.track_error) bits.push(ERROR_LABEL[judged.track_error] || "Trackfehler");
      verdict.textContent = bits.join(" · ");
    } else {
      verdict.textContent = "noch nicht bewertet";
    }
    pick.appendChild(verdict);

    pick.addEventListener("click", () => selectTrack(obs.track_id));
    row.appendChild(pick);

    // Zusaetzliche Zeile: die M3a-Eignung. Die bestehende Trackzeile darueber
    // -- Kennung, Rolle, Boxhoehe, menschliches Urteil -- bleibt unberuehrt.
    const bib = bibText((gt.bib.active || {})[String(obs.track_id)], false);
    if (bib) {
      const line = document.createElement("div");
      line.className = "gt-bibline is-" + bib.kind;
      line.textContent = bib.text;
      row.appendChild(line);
    }

    list.appendChild(row);
  }
}

/* BIB-Kandidaten -------------------------------------------------------

   Das Review-Tool rechnet hier nichts. Es zeigt, was M3a bereits ermittelt
   hat, und zwar nur so weit, wie es an dieser Stelle des Videos schon
   feststand -- gefiltert wird im Server (``bibresults.at_time``).

   M3a-Eignung ist **keine** BIB-Recognition. Der Score ist die Brauchbarkeit
   eines Bildausschnitts (Groesse x Qualitaet x Schaerfe), nicht die Sicherheit
   einer gelesenen Nummer: BIB Localization und Recognition gibt es noch nicht.
   Deshalb steht an jeder Zahl, was sie ist.

   Liefert der Kern spaeter echte Ergebnisse -- track_id, source_pts, bib,
   evidence --, fuellt der Server ``recognition``, und erst dann entsteht hier
   die Zeile "BIB 128 · 95 %". */

const BIB_STAGE = {
  wartet: "BIB-Kandidat: noch keiner",
  kandidat: "BIB-Kandidat",
  verworfen: "kein BIB-Kandidat",
};

function bibPercent(value) {
  return `${Math.round(value * 100)} %`;
}

/** Text zur BIB-Eignung eines Tracks, oder null, wenn es nichts zu sagen gibt.

    ``history`` schaltet zwischen den beiden Darstellungen um: am Track steht
    der zuletzt erreichte Score, im Feld unter dem Video der ganze bisherige
    Verlauf. Beides endet beim aktuellen Zeitpunkt. */
function bibText(view, history) {
  if (!view) return null;

  // Noch nicht erreichbar: nichts fuellt dieses Feld, solange es keine
  // BIB Recognition gibt. Der Zweig steht hier, damit spaetere echte
  // Ergebnisse an genau dieser Stelle erscheinen.
  if (view.recognition) {
    const found = view.recognition;
    return {
      kind: "recognition",
      text: `BIB ${found.bib} · ${bibPercent(found.evidence)}`,
    };
  }

  if (view.stage === "aus") return null;
  const bits = [BIB_STAGE[view.stage] || view.stage];

  if (view.stage === "kandidat") {
    const scores = view.m3a_scores || [];
    const shown = history
      ? scores.map(bibPercent).join(" → ")
      : bibPercent(scores[scores.length - 1]);
    bits.push(`M3a-Score ${shown}`);
    bits.push(`Bild ${scores.length}/${view.candidate_total}`);
  }
  if (view.size_bin) bits.push(view.size_bin);
  if (view.reason) bits.push(view.reason);

  return { kind: view.stage, text: bits.join(" · ") };
}

function renderBib() {
  const list = gtEl("bib-list");
  const rows = (gt.bib && gt.bib.history) || [];

  // Die Liste waechst ueber einen Lauf auf einige hundert Zeilen. Sie wird
  // deshalb nur neu gezeichnet, wenn sich an ihr etwas geaendert hat, und
  // nicht viermal je Sekunde.
  const key = rows
    .map((row) =>
      `${row.track_id}:${row.stage}:${row.size_bin}:` +
      `${(row.m3a_scores || []).length}`)
    .join("|");
  if (key === gt.bibKey) return;
  gt.bibKey = key;

  list.textContent = "";
  if (!rows.length) {
    const info = document.createElement("li");
    info.className = "marks-empty";
    info.textContent = "Bis hier hat M3a noch keinen Track betrachtet.";
    list.appendChild(info);
    return;
  }

  for (const row of rows) {
    const bib = bibText(row, true);
    if (!bib) continue;

    const item = document.createElement("li");
    item.className = "bib-row is-" + bib.kind;

    const name = document.createElement("span");
    name.className = "gt-id";
    name.textContent = `Track ${row.track_id}`;
    item.appendChild(name);

    const text = document.createElement("span");
    text.className = "bib-text";
    text.textContent = bib.text;
    item.appendChild(text);

    list.appendChild(item);
  }
}

/* BIB Localization (Smoke-Test) -----------------------------------------

   Eigene, vom Track-Review getrennte Sichtung. Die Review-Einheit ist der
   Track, nicht das einzelne Bild -- ein Track bekommt genau einen Zustand
   (found / not_found / not_visible / unclear). Gezeigt werden nur Bilder mit
   gefundener Region oder die urspruenglichen M3-Kandidaten; die vollstaendige
   Zahl gepruefter Bilder steht daneben als Kennzahl, damit sichtbar bleibt,
   ob ein Fehlschlag an der Localization oder an der vorgelagerten
   Kandidatenauswahl liegt.

   Manuelle Urteile hier beeinflussen nichts an der automatischen Berechnung;
   sie landen ausschliesslich in ``review/localization_ground_truth.json``. */

const LOC_STATE_LABEL = {
  found: "gefunden",
  not_found: "nicht gefunden",
  not_visible: "BIB nicht sichtbar",
  unclear: "unklar",
};

async function loadLocalization() {
  gt.loc = null;
  gt.locPending = {};
  gtEl("loc-review").hidden = true;
  if (!gt.path) return;
  const res = await fetch("/api/localization?path=" + encodeURIComponent(gt.path));
  if (!res.ok) return;
  const data = await res.json();
  if (!data.available) return;
  gt.loc = data;
  gtEl("loc-review").hidden = false;
  renderLocalization();
}

function locJumpTo(t) {
  const player = el("player");
  player.currentTime = Math.max(0, t);
  player.pause();
}

function locFrameFigure(trackId, frame, review) {
  const wrap = document.createElement("span");
  wrap.className = "loc-frame";

  const img = document.createElement("img");
  img.src = "/media-m3a/" + gt.loc.scene + "/localization_crops/" + frame.crop;
  img.loading = "lazy";
  wrap.appendChild(img);

  if (frame.is_m3_candidate) {
    const tag = document.createElement("span");
    tag.className = "loc-tag";
    tag.textContent = "M3-Kandidat";
    wrap.appendChild(tag);
  }

  img.addEventListener("load", () => {
    (frame.regions || []).forEach((region, index) => {
      const [x1, y1, x2, y2] = region.bbox_crop;
      const box = document.createElement("span");
      const isHit =
        review && review.state === "found" &&
        Math.abs(review.hit_timestamp - frame.timestamp) < 0.005 &&
        review.hit_region_index === index;
      box.className = "loc-region" + (isHit ? " is-hit" : "");
      box.style.left = (x1 / img.naturalWidth) * 100 + "%";
      box.style.top = (y1 / img.naturalHeight) * 100 + "%";
      box.style.width = ((x2 - x1) / img.naturalWidth) * 100 + "%";
      box.style.height = ((y2 - y1) / img.naturalHeight) * 100 + "%";

      const score = document.createElement("span");
      score.className = "loc-score";
      score.textContent = region.detector_score.toFixed(2);
      box.appendChild(score);

      box.title = "als Treffer markieren";
      box.addEventListener("click", () => {
        gt.locPending[trackId] = { timestamp: frame.timestamp, regionIndex: index };
        renderLocalization();
      });
      wrap.appendChild(box);
    });
  });

  return wrap;
}

async function saveLocReview(trackId, state) {
  const pending = gt.locPending[trackId];
  const payload = {
    path: gt.path,
    track_id: trackId,
    state,
    hit_timestamp: state === "found" && pending ? pending.timestamp : null,
    hit_region_index: state === "found" && pending ? pending.regionIndex : null,
  };
  const res = await api("/api/localization/review", payload);
  const row = (gt.loc.population || []).find((r) => r.track_id === trackId);
  if (row) row.review = res.entry;
  renderLocalization();
}

function renderLocTrack(row) {
  const li = document.createElement("li");
  li.className = "loc-track is-" + row.tier;

  const head = document.createElement("div");
  head.className = "loc-head";

  const id = document.createElement("span");
  id.className = "gt-id";
  id.textContent = "Track " + row.track_id;
  head.appendChild(id);

  const auto = document.createElement("span");
  auto.className = "gt-auto";
  const score = row.automatic_role_score != null ? ` ${Math.round(row.automatic_role_score * 100)}%` : "";
  auto.textContent = `automatisch ${row.automatic_role || "?"}${score}`;
  head.appendChild(auto);

  if (row.human_role) {
    const human = document.createElement("span");
    human.textContent = "menschlich " + (HUMAN_LABEL[row.human_role] || row.human_role);
    head.appendChild(human);
  }

  li.appendChild(head);

  if (row.tier === "none") {
    const reason = document.createElement("div");
    reason.className = "loc-reason";
    reason.textContent =
      `kein M3-Kandidat (Candidate-Selection): ${row.bib_reason || "–"} · ` +
      `max. Personenhöhe ${Math.round(row.max_person_height_px || 0)} px`;
    li.appendChild(reason);

    if (row.peak_timestamp != null) {
      const jump = document.createElement("button");
      jump.type = "button";
      jump.className = "loc-jump";
      jump.textContent = "im Video ansehen (größte Beobachtung)";
      jump.addEventListener("click", () => locJumpTo(row.peak_timestamp));
      li.appendChild(jump);
    }
    return li;
  }

  const counts = document.createElement("div");
  counts.className = "loc-counts";
  counts.textContent =
    `${row.frames_considered} Bilder geprüft (usable_frames, nicht nur M3-Top-N) · ` +
    `${row.frames_with_region} mit gefundener Region`;
  li.appendChild(counts);

  const shown = row.frames || [];
  const frames = document.createElement("div");
  frames.className = "loc-frames";
  for (const frame of shown) {
    frames.appendChild(locFrameFigure(row.track_id, frame, row.review));
  }
  li.appendChild(frames);

  const states = document.createElement("div");
  states.className = "loc-states";
  for (const state of ["found", "not_found", "not_visible", "unclear"]) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "loc-state" + (row.review && row.review.state === state ? " is-active" : "");
    btn.dataset.state = state;
    btn.textContent = LOC_STATE_LABEL[state];
    btn.addEventListener("click", () => saveLocReview(row.track_id, state));
    states.appendChild(btn);
  }

  const better = document.createElement("label");
  better.className = "loc-better";
  const betterBox = document.createElement("input");
  betterBox.type = "checkbox";
  betterBox.checked = !!(row.review && row.review.better_timing_available);
  betterBox.addEventListener("change", () => {
    api("/api/localization/review", {
      path: gt.path,
      track_id: row.track_id,
      state: (row.review && row.review.state) || "unclear",
      better_timing_available: betterBox.checked,
    }).then((res) => {
      row.review = res.entry;
    });
  });
  better.appendChild(betterBox);
  better.append("bessere BIB-Zeitpunkte im Track sichtbar als bisherige M3-Kandidaten");
  states.appendChild(better);

  li.appendChild(states);
  return li;
}

function renderLocalization() {
  if (!gt.loc) return;
  const summary = gtEl("loc-summary");
  const e = gt.loc.evaluation;
  summary.innerHTML = "";
  const line = document.createElement("span");
  line.className = "loc-summary-line";
  line.textContent =
    `effektive Athlete-Tracks ${e.effective_total} · mit Kandidat ${e.with_candidate} ` +
    `(davon gesichtet ${e.reviewed}, offen ${e.unreviewed}) · ohne Kandidat ${e.without_candidate} ` +
    `· gefunden ${e.found} · nicht gefunden ${e.not_found} · nicht sichtbar ${e.not_visible} ` +
    `· unklar ${e.unclear} · False-Positive-Regionen ${e.false_positive_regions.length}`;
  summary.appendChild(line);

  const list = gtEl("loc-list");
  list.textContent = "";
  const rows = [...(gt.loc.population || [])].sort((a, b) => {
    if (a.tier !== b.tier) return a.tier === "candidate" ? -1 : 1;
    return a.track_id - b.track_id;
  });
  for (const row of rows) list.appendChild(renderLocTrack(row));
}

/* Alle Tracks des Laufs -------------------------------------------------

   Die Liste der gerade sichtbaren Tracks reicht nicht aus. Ein Track wie
   P 41 lebt drei Bilder -- drei Zehntelsekunden Debugvideo. Ihn durch
   Anhalten zu treffen ist Gluecksache, obwohl er im Bild deutlich ein
   Laeufer mit Startnummer ist. Ueber diese Liste ist jeder Track des Laufs
   erreichbar, unabhaengig davon, wie kurz er sichtbar war. */

function trackMatchesFilter(id, auto, judged) {
  switch (gt.trackFilter) {
    case "open": return !judged;
    case "judged": return !!judged;
    case "provisional": return auto.state !== "confirmed";
    case "confirmed": return auto.state === "confirmed";
    case "athlete": return auto.role === "athlete";
    default: return true;
  }
}

function renderAllTracks() {
  const list = gtEl("gt-all");
  list.textContent = "";

  const ids = Object.keys(gt.tracks).sort((a, b) => Number(a) - Number(b));
  let shown = 0;

  for (const id of ids) {
    const auto = gt.tracks[id];
    const judged = gtJudgement(id);
    if (!trackMatchesFilter(id, auto, judged)) continue;
    shown += 1;

    const row = document.createElement("li");
    row.className =
      "gt-item" + (String(gt.selected) === String(id) ? " is-current" : "");

    const pick = document.createElement("button");
    pick.type = "button";
    pick.className = "gt-pick gt-pick-all";

    const name = document.createElement("span");
    name.className = "gt-id";
    name.textContent = (auto.state === "confirmed" ? "ID " : "P ") + id;
    pick.appendChild(name);

    const role = document.createElement("span");
    role.className = "gt-auto";
    const score = auto.role_score ? ` ${Math.round(auto.role_score * 100)} %` : "";
    role.textContent = `${auto.role || "?"}${score}`;
    pick.appendChild(role);

    const life = document.createElement("span");
    life.className = "gt-box";
    life.textContent = `${(auto.duration || 0).toFixed(1)} s`;
    pick.appendChild(life);

    const verdict = document.createElement("span");
    verdict.className = "gt-verdict" + (judged ? " is-judged" : "");
    verdict.textContent = judged
      ? HUMAN_LABEL[judged.human_role] || judged.human_role
      : "noch nicht bewertet";
    pick.appendChild(verdict);

    pick.addEventListener("click", () => jumpToTrack(Number(id)));
    row.appendChild(pick);
    list.appendChild(row);
  }

  gtEl("gt-all-count").textContent =
    shown === ids.length
      ? `${ids.length}`
      : `${shown} von ${ids.length}`;

  if (!shown) {
    const info = document.createElement("li");
    info.className = "marks-empty";
    info.textContent = "Kein Track in dieser Auswahl.";
    list.appendChild(info);
  }
}

/** Springt zu einem Track und waehlt ihn aus.

    Angesteuert wird die Mitte seiner Lebensdauer: dort ist die Person am
    ehesten gut zu sehen, und bei einem Track ueber drei Bilder trifft man
    ueberhaupt nur so. */
async function jumpToTrack(trackId) {
  const span = gt.spans[trackId];
  if (span && gt.fps) {
    const middle = Math.round((span[0] + span[1]) / 2);
    el("player").pause();
    el("player").currentTime = middle / gt.fps;
    await refreshActive(true);
  }
  selectTrack(trackId);
}

function selectTrack(trackId) {
  gt.selected = trackId;
  const judged = gtJudgement(trackId);
  gt.pendingError = judged?.track_error || "";
  gtEl("gt-editor").hidden = false;

  const auto = gt.tracks[String(trackId)] || {};
  gtEl("gt-selected").textContent =
    `${auto.state === "confirmed" ? "ID" : "P"} ${trackId} · ` +
    `automatisch ${auto.role || "?"}` +
    (auto.role_score ? ` ${Math.round(auto.role_score * 100)} %` : "") +
    ` · ${auto.state || "?"}`;

  gtEl("gt-note").value = judged?.note || "";
  renderEditorButtons();
  renderActive();
  renderAllTracks();
}

function renderEditorButtons() {
  const judged = gt.selected == null ? null : gtJudgement(gt.selected);
  for (const button of document.querySelectorAll(".human")) {
    button.classList.toggle(
      "is-active",
      !!judged && judged.human_role === button.dataset.role
    );
  }
  for (const button of document.querySelectorAll(".trackerr")) {
    button.classList.toggle(
      "is-active",
      (button.dataset.error || "") === (gt.pendingError || "")
    );
  }
}

/* -------------------------------------------------------- Speichern */

async function saveJudgement(role) {
  if (gt.selected == null) return;
  const res = await api("/api/ground-truth/track", {
    path: gt.path,
    track_id: gt.selected,
    human_role: role,
    track_error: gt.pendingError || null,
    note: gtEl("gt-note").value,
    frame: gt.frame,
    source_video: gtEl("gt-source").value || "",
  });
  gt.session = res.session;
  await refreshEvaluation();
  renderGtChrome();
  syncCoverageInList();
  renderEditorButtons();
  renderActive();
  renderAllTracks();
}

async function clearJudgement() {
  if (gt.selected == null) return;
  const res = await api("/api/ground-truth/track/delete", {
    path: gt.path,
    track_id: gt.selected,
  });
  gt.session = res.session || {};
  gt.pendingError = "";
  gtEl("gt-note").value = "";
  await refreshEvaluation();
  renderGtChrome();
  syncCoverageInList();
  renderEditorButtons();
  renderActive();
  renderAllTracks();
}

async function reportMissingAthlete() {
  if (!gt.path) return;
  const player = el("player");
  const note = gtEl("gt-missing-note");
  const payload = {
    path: gt.path,
    t: player.currentTime,
    note: note.value.trim(),
    source_video: gtEl("gt-source").value || "",
  };
  const stamp = gt.active.length ? gt.active[0].timestamp : null;
  if (stamp != null) payload.source_t = stamp;
  const res = await api("/api/ground-truth/missing", payload);
  note.value = "";
  gt.session = res.session;
  await refreshEvaluation();
  renderGtChrome();
  syncCoverageInList();
}

async function setCoverage(coverage) {
  const res = await api("/api/ground-truth/coverage", {
    path: gt.path,
    coverage,
    source_video: gtEl("gt-source").value || "",
  });
  // Bewusst nicht optimistisch einfaerben: massgeblich ist, was der Server
  // gespeichert hat.
  gt.session = res.session;
  await refreshEvaluation();
  renderGtChrome();
  syncCoverageInList();
}

/** Traegt den gespeicherten Sichtungsgrad in die Videoliste nach.

    Ohne Neuladen: ein Wechsel von "nicht gesichtet" auf "teilweise" soll
    sofort links sichtbar sein. */
function syncCoverageInList() {
  const video = findVideo(gt.path);
  if (!video) return;
  if (video.coverage === gt.coverage) return;
  video.coverage = gt.coverage;
  renderList();
}

async function storeRange() {
  if (gt.rangeStart == null) return;
  const res = await api("/api/ground-truth/range", {
    path: gt.path,
    from: gt.rangeStart,
    to: el("player").currentTime,
  });
  gt.session = res.session;
  gt.rangeStart = null;
  renderGtChrome();
}

async function refreshEvaluation() {
  const res = await fetch("/api/tracks?path=" + encodeURIComponent(gt.path));
  if (!res.ok) return;
  const data = await res.json();
  gt.evaluation = data.evaluation;
  gt.session = data.session || {};
  gt.coverage = data.coverage || null;
}

/* ---------------------------------------------------------- Anzeige */

function renderGtChrome() {
  const judged = Object.keys(gt.session.tracks || {}).length;
  const total = Object.keys(gt.tracks).length;
  gtEl("gt-progress").textContent =
    `${judged} von ${total} Tracks bewertet · ` +
    `${(gt.session.missing_athletes || []).length} mal „Athlete fehlt“`;

  // Dreiwertig: ohne Ground-Truth-Eintrag ist *keiner* der beiden Knoepfe
  // aktiv. Ein Vorgabewert "partial" wuerde behaupten, es sei schon gesichtet
  // worden.
  const coverage = gt.coverage;
  for (const button of document.querySelectorAll(".coverage")) {
    const active = coverage !== null && button.dataset.coverage === coverage;
    button.classList.toggle("is-active", active);
    button.setAttribute("aria-pressed", active ? "true" : "false");
  }

  gtEl("gt-range-state").textContent =
    gt.rangeStart == null ? "" : `Anfang bei ${fmtTime(gt.rangeStart)}`;

  const ranges = gt.session.reviewed_ranges || [];
  gtEl("gt-ranges").textContent = ranges.length
    ? ranges.map((r) => `${fmtTime(r.from)}–${fmtTime(r.to)}`).join(" · ")
    : "noch keine Bereiche vermerkt";

  renderMissingList();
  renderEvaluation();
}

function renderMissingList() {
  const list = gtEl("gt-missing-list");
  list.textContent = "";
  const items = gt.session.missing_athletes || [];
  if (!items.length) return;

  for (const item of items) {
    const row = document.createElement("li");

    const jump = document.createElement("button");
    jump.className = "mark-time";
    jump.type = "button";
    jump.textContent = fmtTime(item.t);
    jump.addEventListener("click", () => {
      el("player").currentTime = item.t;
    });
    row.appendChild(jump);

    const text = document.createElement("span");
    text.className = "gt-missing-note";
    text.textContent = item.note || "Athlete ohne brauchbaren Track";
    row.appendChild(text);

    const del = document.createElement("button");
    del.className = "mark-del";
    del.type = "button";
    del.textContent = "×";
    del.title = "Meldung entfernen";
    del.addEventListener("click", async () => {
      const res = await api("/api/ground-truth/missing/delete", {
        path: gt.path,
        t: item.t,
      });
      gt.session = res.session || {};
      await refreshEvaluation();
      renderGtChrome();
    });
    row.appendChild(del);

    list.appendChild(row);
  }
}

function renderEvaluation() {
  const box = gtEl("gt-eval");
  box.textContent = "";
  const ev = gt.evaluation;
  if (!ev) return;

  const pct = (value) => (value == null ? "–" : `${Math.round(value * 100)} %`);
  const c = ev.counters;

  const rows = [
    [
      "Gesichtet",
      `${ev.tracks_reviewed} von ${ev.tracks_total} Tracks · ` +
        `${ev.tracks_unreviewed} noch nicht bewertet · ` +
        `Sichtung: ${coverageText(ev.coverage)}`,
    ],
    [
      "Mensch",
      `${ev.human.athlete} Athlet · ${ev.human.not_athlete} kein Athlet · ` +
        `${ev.human.unclear} unklar`,
    ],
    [
      "Gegenüberstellung",
      `richtig erkannt ${c.true_positive} · falsch als Athlet ${c.false_positive} · ` +
        `Athlet verfehlt ${c.missed_athlete} · richtig verworfen ${c.true_negative}`,
    ],
    [
      "Fehlerklassen",
      `Trackfehler ${c.track_errors} · Athlete fehlt ${ev.missing_athletes}`,
    ],
    ["Precision / Recall", `${pct(ev.precision)} / ${pct(ev.recall)}`],
  ];

  for (const [label, value] of rows) {
    const line = document.createElement("div");
    line.className = "gt-eval-row";
    const key = document.createElement("span");
    key.className = "gt-eval-key";
    key.textContent = label;
    const val = document.createElement("span");
    val.textContent = value;
    line.appendChild(key);
    line.appendChild(val);
    box.appendChild(line);
  }

  const basis = document.createElement("div");
  basis.className = "hint";
  basis.textContent = ev.basis;
  box.appendChild(basis);
}

/* ------------------------------------------------------- Verdrahtung */

for (const button of document.querySelectorAll(".human")) {
  button.addEventListener("click", () => saveJudgement(button.dataset.role));
}
for (const button of document.querySelectorAll(".trackerr")) {
  button.addEventListener("click", () => {
    gt.pendingError = button.dataset.error || "";
    renderEditorButtons();
    const judged = gt.selected == null ? null : gtJudgement(gt.selected);
    // Ein Trackfehler allein ist noch kein Urteil ueber die Person: erst wenn
    // die Person schon bewertet ist, wird er mitgespeichert.
    if (judged) saveJudgement(judged.human_role);
  });
}
for (const button of document.querySelectorAll(".coverage")) {
  button.addEventListener("click", () => setCoverage(button.dataset.coverage));
}

for (const button of document.querySelectorAll(".tfilter")) {
  button.addEventListener("click", () => {
    gt.trackFilter = button.dataset.trackFilter;
    for (const other of document.querySelectorAll(".tfilter")) {
      other.classList.toggle("is-active", other === button);
    }
    renderAllTracks();
  });
}

gtEl("gt-clear").addEventListener("click", clearJudgement);
gtEl("gt-missing").addEventListener("click", reportMissingAthlete);
gtEl("gt-missing-note").addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    event.preventDefault();
    reportMissingAthlete();
  }
});
gtEl("gt-range-start").addEventListener("click", () => {
  gt.rangeStart = el("player").currentTime;
  renderGtChrome();
});
gtEl("gt-range-end").addEventListener("click", storeRange);
gtEl("gt-source").addEventListener("change", () =>
  api("/api/ground-truth/coverage", {
    path: gt.path,
    source_video: gtEl("gt-source").value || "",
  }).then((res) => {
    gt.session = res.session;
  })
);
gtEl("gt-note").addEventListener("change", () => {
  const judged = gt.selected == null ? null : gtJudgement(gt.selected);
  if (judged) saveJudgement(judged.human_role);
});

el("player").addEventListener("timeupdate", () => refreshActive());
el("player").addEventListener("seeked", () => refreshActive(true));
// The installed live service serves its own monitor; the review stays an offline tool.
const liveMonitorLink = document.getElementById("live-monitor");
const liveMonitorUrl = new URL(window.location.href);
liveMonitorUrl.port = "8780";
liveMonitorUrl.pathname = "/monitor";
liveMonitorUrl.search = "";
liveMonitorUrl.hash = "";
liveMonitorLink.href = liveMonitorUrl.href;
