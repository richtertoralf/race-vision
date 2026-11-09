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

function fmtSize(bytes) {
  const mb = bytes / 1048576;
  return mb >= 1024 ? `${(mb / 1024).toFixed(1)} GB` : `${Math.round(mb)} MB`;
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
    $("workspace").hidden = true;
    $("empty").hidden = false;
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
  const list = $("videolist");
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

    const heading = el("div", group.name, list, "group-name");

    for (const video of shown) {
      state.visible.push(video.path);
      list.appendChild(renderItem(video));
    }
  }

  if (!state.visible.length) {
    const info = el("div", undefined, undefined, "marks-empty");
    info.style.padding = "14px 16px";
    info.textContent = total
      ? "Keine Videos in diesem Filter."
      : "Keine Videodateien gefunden.";
    list.appendChild(info);
  }

  $("counts").textContent =
    `${total} Videos · ${tally.geeignet} geeignet · ` +
    `${tally.ungeeignet} ungeeignet · ${tally.ungeprueft} ungeprüft`;
}

function renderItem(video) {
  const button = el("button", undefined, undefined, "item" + (video.path === state.current ? " is-current" : ""));
  button.type = "button";
  button.dataset.path = video.path;

  const badge = el("span", STATUS_BADGE[video.status] || "?", button, `badge ${video.status}`);

  const name = el("span", video.name.replace(/\.[^.]+$/, ""), button, "name");

  const sub = el("span", undefined, undefined, "sub");
  const bits = [];
  if (video.subdir) bits.push(video.subdir);
  if (video.duration) bits.push(fmtTime(video.duration));
  bits.push(fmtSize(video.size));
  if (video.marks.length) bits.push(`${video.marks.length} Marken`);
  sub.textContent = bits.join(" · ");
  button.appendChild(sub);

  // Eigene Zeile, damit der Sichtungsgrad nicht mit Laufzeit und Groesse
  // verschwimmt. Als Text, nicht nur als Farbe.
  const coverage = el("span");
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
    const player = $("player");
    player.src = "/media/" + path.split("/").map(encodeURIComponent).join("/");
    player.load();
    player.playbackRate = 1;
    updateRateUI();
  }

  $("empty").hidden = true;
  $("workspace").hidden = false;
  renderList();
  renderPanel();
  // Trackdaten gibt es nur fuer Debugvideos; loadTrackData blendet den
  // Bereich sonst wieder aus.
  loadTrackData(path);
}

function renderPanel() {
  const video = findVideo(state.current);
  if (!video) return;

  $("title").textContent = video.path;
  const bits = [];
  if (video.duration) bits.push(`Laufzeit ${fmtTime(video.duration)}`);
  bits.push(fmtSize(video.size));
  bits.push(new Date(video.mtime * 1000).toLocaleString("de-DE"));
  $("subtitle").textContent = bits.join(" · ");

  for (const button of document.querySelectorAll(".status")) {
    button.classList.toggle("is-active", button.dataset.status === video.status);
  }

  const note = $("note");
  if (document.activeElement !== note) note.value = video.note || "";

  renderMarks(video);
}

function renderMarks(video) {
  const list = $("marks");
  list.textContent = "";

  if (!video.marks.length) {
    const info = el("li", "Noch keine Zeitmarken.", list, "marks-empty");
    return;
  }

  for (const mark of video.marks) {
    const row = el("li");

    const jump = el("button", undefined, undefined, "mark-time");
    jump.type = "button";
    jump.textContent = fmtTime(mark.t);
    jump.title = "Video an diese Stelle setzen";
    jump.addEventListener("click", () => {
      const player = $("player");
      player.currentTime = mark.t;
      player.focus();
    });
    row.appendChild(jump);

    const note = el("input", undefined, undefined, "mark-note");
    note.type = "text";
    note.value = mark.note || "";
    note.placeholder = "Bemerkung …";
    note.addEventListener("change", async () => {
      await request("/api/marks/update", {
        path: video.path,
        t: mark.t,
        note: note.value,
      });
      mark.note = note.value;
    });
    row.appendChild(note);

    const del = el("button", undefined, undefined, "mark-del");
    del.type = "button";
    del.title = "Zeitmarke löschen";
    del.textContent = "×";
    del.addEventListener("click", async () => {
      const res = await request("/api/marks/delete", { path: video.path, t: mark.t });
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
  const res = await request("/api/review", { path: video.path, status });
  applyEntry(video, res.entry);
}

let noteTimer = null;

function scheduleNoteSave() {
  clearTimeout(noteTimer);
  $("note-state").textContent = "…";
  noteTimer = setTimeout(saveNote, 600);
}

async function saveNote() {
  const video = findVideo(state.current);
  if (!video) return;
  const value = $("note").value;
  const res = await request("/api/review", { path: video.path, note: value });
  applyEntry(video, res.entry);
  $("note-state").textContent = "gespeichert";
  setTimeout(() => {
    if ($("note-state").textContent === "gespeichert") $("note-state").textContent = "";
  }, 1500);
}

async function addMark() {
  const video = findVideo(state.current);
  if (!video) return;
  const input = $("mark-note");
  const res = await request("/api/marks/add", {
    path: video.path,
    t: $("player").currentTime,
    note: input.value.trim(),
  });
  input.value = "";
  applyEntry(video, res.entry);
}

function setRate(rate) {
  const player = $("player");
  player.playbackRate = Math.min(16, Math.max(0.25, rate));
  updateRateUI();
}

function updateRateUI() {
  const rate = $("player").playbackRate;
  for (const button of document.querySelectorAll(".rate")) {
    button.classList.toggle("is-active", Number(button.dataset.rate) === rate);
  }
  const badge = $("rate-badge");
  badge.hidden = rate === 1;
  badge.textContent = `${rate}×`;
}

function step(seconds) {
  const player = $("player");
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


document.addEventListener("keydown", (event) => {
  // In Eingabefeldern bleibt die Browser-Standardbedienung unangetastet.
  if (ignoreKey(event)) return;
  if (!state.current) return;

  const player = $("player");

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

$("note").addEventListener("input", scheduleNoteSave);
$("note").addEventListener("blur", () => {
  clearTimeout(noteTimer);
  saveNote();
});

$("add-mark").addEventListener("click", addMark);
$("mark-note").addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    event.preventDefault();
    addMark();
  }
});

$("player").addEventListener("ratechange", updateRateUI);
$("reload").addEventListener("click", () => loadVideos());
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
  spans: {},        // track_id -> [erstes Bild, letztes Bild]
  trackFilter: "alle",
  // Laufende Nummer der Bildabfrage. Eine Antwort, die zu einer aelteren
  // Abfrage gehoert, wird verworfen -- sonst ueberschreibt eine langsame
  // Antwort die Liste, waehrend das Video laengst weitergelaufen ist.
  seq: 0,
};


function gtJudgement(trackId) {
  return (gt.session.tracks || {})[String(trackId)] || null;
}

/* ------------------------------------------------------------ Laden */

async function loadTrackData(path) {
  gt.path = null;
  gt.selected = null;
  gt.frame = -1;
  gt.rangeStart = null;
  $("track-review").hidden = true;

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

  $("track-review").hidden = false;
  renderSourceOptions();
  renderGtChrome();
  renderAllTracks();
  refreshActive(true);
}

function renderSourceOptions() {
  const select = $("gt-source");
  const chosen = gt.session.source_video || "";
  select.textContent = "";

  const empty = el("option");
  empty.value = "";
  empty.textContent = "— nicht gesetzt —";
  select.appendChild(empty);

  for (const group of state.groups) {
    for (const video of group.videos) {
      if (video.path === gt.path) continue;
      const option = el("option");
      option.value = video.path;
      option.textContent = video.path;
      select.appendChild(option);
    }
  }
  select.value = chosen;
}

/* ---------------------------------------------------- Aktive Tracks */

function currentFrame() {
  const player = $("player");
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
  $("gt-frame").textContent =
    `Bild ${data.frame}` +
    (data.timestamp != null ? ` · Quelle ${fmtTime(data.timestamp)}` : "");
  renderActive();
}

function renderActive() {
  const list = $("gt-active");
  list.textContent = "";

  if (!gt.active.length) {
    const info = el("li", "Hier ist gerade kein Track aktiv.", list, "marks-empty");
    return;
  }

  for (const obs of gt.active) {
    const auto = gt.tracks[String(obs.track_id)] || {};
    const judged = gtJudgement(obs.track_id);

    const row = el("li");
    row.className =
      "gt-item" + (gt.selected === obs.track_id ? " is-current" : "");

    const pick = el("button");
    pick.type = "button";
    pick.className = "gt-pick";

    const id = el("span", undefined, undefined, "gt-id");
    // Dieselbe Schreibweise wie im Debugvideo: P statt ID heisst vorlaeufig.
    id.textContent = (auto.state === "confirmed" ? "ID " : "P ") + obs.track_id;
    pick.appendChild(id);

    const role = el("span", undefined, undefined, "gt-auto");
    const score = auto.role_score ? ` ${Math.round(auto.role_score * 100)} %` : "";
    role.textContent = `${auto.role || "?"}${score}`;
    pick.appendChild(role);

    const size = el("span", undefined, undefined, "gt-box");
    const height = Math.round(obs.bbox[3] - obs.bbox[1]);
    size.textContent = `${height} px`;
    pick.appendChild(size);

    const verdict = el("span", undefined, undefined, "gt-verdict" + (judged ? " is-judged" : ""));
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

    list.appendChild(row);
  }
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
  const list = $("gt-all");
  list.textContent = "";

  const ids = Object.keys(gt.tracks).sort((a, b) => Number(a) - Number(b));
  let shown = 0;

  for (const id of ids) {
    const auto = gt.tracks[id];
    const judged = gtJudgement(id);
    if (!trackMatchesFilter(id, auto, judged)) continue;
    shown += 1;

    const row = el("li");
    row.className =
      "gt-item" + (String(gt.selected) === String(id) ? " is-current" : "");

    const pick = el("button");
    pick.type = "button";
    pick.className = "gt-pick gt-pick-all";

    const name = el("span", (auto.state === "confirmed" ? "ID " : "P ") + id, pick, "gt-id");

    const role = el("span", undefined, undefined, "gt-auto");
    const score = auto.role_score ? ` ${Math.round(auto.role_score * 100)} %` : "";
    role.textContent = `${auto.role || "?"}${score}`;
    pick.appendChild(role);

    const life = el("span", `${(auto.duration || 0).toFixed(1)} s`, pick, "gt-box");

    const verdict = el("span", undefined, undefined, "gt-verdict" + (judged ? " is-judged" : ""));
    verdict.textContent = judged
      ? HUMAN_LABEL[judged.human_role] || judged.human_role
      : "noch nicht bewertet";
    pick.appendChild(verdict);

    pick.addEventListener("click", () => jumpToTrack(Number(id)));
    row.appendChild(pick);
    list.appendChild(row);
  }

  $("gt-all-count").textContent =
    shown === ids.length
      ? `${ids.length}`
      : `${shown} von ${ids.length}`;

  if (!shown) {
    const info = el("li", "Kein Track in dieser Auswahl.", list, "marks-empty");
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
    $("player").pause();
    $("player").currentTime = middle / gt.fps;
    await refreshActive(true);
  }
  selectTrack(trackId);
}

function selectTrack(trackId) {
  gt.selected = trackId;
  const judged = gtJudgement(trackId);
  gt.pendingError = judged?.track_error || "";
  $("gt-editor").hidden = false;

  const auto = gt.tracks[String(trackId)] || {};
  $("gt-selected").textContent =
    `${auto.state === "confirmed" ? "ID" : "P"} ${trackId} · ` +
    `automatisch ${auto.role || "?"}` +
    (auto.role_score ? ` ${Math.round(auto.role_score * 100)} %` : "") +
    ` · ${auto.state || "?"}`;

  $("gt-note").value = judged?.note || "";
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
  const res = await request("/api/ground-truth/track", {
    path: gt.path,
    track_id: gt.selected,
    human_role: role,
    track_error: gt.pendingError || null,
    note: $("gt-note").value,
    frame: gt.frame,
    source_video: $("gt-source").value || "",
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
  const res = await request("/api/ground-truth/track/delete", {
    path: gt.path,
    track_id: gt.selected,
  });
  gt.session = res.session || {};
  gt.pendingError = "";
  $("gt-note").value = "";
  await refreshEvaluation();
  renderGtChrome();
  syncCoverageInList();
  renderEditorButtons();
  renderActive();
  renderAllTracks();
}

async function reportMissingAthlete() {
  if (!gt.path) return;
  const player = $("player");
  const note = $("gt-missing-note");
  const payload = {
    path: gt.path,
    t: player.currentTime,
    note: note.value.trim(),
    source_video: $("gt-source").value || "",
  };
  const stamp = gt.active.length ? gt.active[0].timestamp : null;
  if (stamp != null) payload.source_t = stamp;
  const res = await request("/api/ground-truth/missing", payload);
  note.value = "";
  gt.session = res.session;
  await refreshEvaluation();
  renderGtChrome();
  syncCoverageInList();
}

async function setCoverage(coverage) {
  const res = await request("/api/ground-truth/coverage", {
    path: gt.path,
    coverage,
    source_video: $("gt-source").value || "",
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
  const res = await request("/api/ground-truth/range", {
    path: gt.path,
    from: gt.rangeStart,
    to: $("player").currentTime,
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
  $("gt-progress").textContent =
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

  $("gt-range-state").textContent =
    gt.rangeStart == null ? "" : `Anfang bei ${fmtTime(gt.rangeStart)}`;

  const ranges = gt.session.reviewed_ranges || [];
  $("gt-ranges").textContent = ranges.length
    ? ranges.map((r) => `${fmtTime(r.from)}–${fmtTime(r.to)}`).join(" · ")
    : "noch keine Bereiche vermerkt";

  renderMissingList();
  renderEvaluation();
}

function renderMissingList() {
  const list = $("gt-missing-list");
  list.textContent = "";
  const items = gt.session.missing_athletes || [];
  if (!items.length) return;

  for (const item of items) {
    const row = el("li");

    const jump = el("button", undefined, undefined, "mark-time");
    jump.type = "button";
    jump.textContent = fmtTime(item.t);
    jump.addEventListener("click", () => {
      $("player").currentTime = item.t;
    });
    row.appendChild(jump);

    const text = el("span", item.note || "Athlete ohne brauchbaren Track", row, "gt-missing-note");

    const del = el("button", undefined, undefined, "mark-del");
    del.type = "button";
    del.textContent = "×";
    del.title = "Meldung entfernen";
    del.addEventListener("click", async () => {
      const res = await request("/api/ground-truth/missing/delete", {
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
  const box = $("gt-eval");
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
    const line = el("div", undefined, undefined, "gt-eval-row");
    const key = el("span", label, undefined, "gt-eval-key");
    const val = el("span", value);
    line.appendChild(key);
    line.appendChild(val);
    box.appendChild(line);
  }

  const basis = el("div", ev.basis, box, "hint");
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

$("gt-clear").addEventListener("click", clearJudgement);
$("gt-missing").addEventListener("click", reportMissingAthlete);
$("gt-missing-note").addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    event.preventDefault();
    reportMissingAthlete();
  }
});
$("gt-range-start").addEventListener("click", () => {
  gt.rangeStart = $("player").currentTime;
  renderGtChrome();
});
$("gt-range-end").addEventListener("click", storeRange);
$("gt-source").addEventListener("change", () =>
  request("/api/ground-truth/coverage", {
    path: gt.path,
    source_video: $("gt-source").value || "",
  }).then((res) => {
    gt.session = res.session;
  })
);
$("gt-note").addEventListener("change", () => {
  const judged = gt.selected == null ? null : gtJudgement(gt.selected);
  if (judged) saveJudgement(judged.human_role);
});

$("player").addEventListener("timeupdate", () => refreshActive());
$("player").addEventListener("seeked", () => refreshActive(true));
// The installed live service serves its own monitor; the review stays an offline tool.
const liveMonitorLink = document.getElementById("live-monitor");
const liveMonitorUrl = new URL(window.location.href);
liveMonitorUrl.port = "8780";
liveMonitorUrl.pathname = "/monitor";
liveMonitorUrl.search = "";
liveMonitorUrl.hash = "";
liveMonitorLink.href = liveMonitorUrl.href;
