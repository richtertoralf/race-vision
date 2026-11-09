/* Holdout-Review: mode of the judgement page (judge.js) --------------------

   Eine feste, verblindete Stichprobe von Tracks wird Schritt fuer Schritt
   beurteilt; Liste, Blaettern, Sprung und Bemerkung gehoeren judge.js. Der Server
   schickt weder Schicht, automatische Rolle noch Segment mit. Die
   Groessenleiter erscheint nur, wenn die BIB derselben Person im besten Bild
   mindestens sichtbar war. */


const hr = {
  questions: {},
  ladderOptions: {},
  usableBib: [],
  large: 0,       // Index des gross gezeigten Bildes
  shown: -1,      // Position, fuer die hr.large gilt
  progress: {},
};

const MEDIA = "/media-holdout-review/";

function answers(item) {
  return (item.judgement && item.judgement.answers) || {};
}


/* ------------------------------------------------------------ Laden */

async function load() {
  const res = await fetch("/api/holdout-review");
  const data = await res.json();
  if (!data.available) {
    $("ann-body").textContent =
      "Keine Stichprobe gefunden unter " + (data.directory || "?") +
      " – zuerst review/holdout_review_sample.py ausführen.";
    return;
  }
  judge.items = data.items;
  hr.questions = data.questions;
  hr.ladderOptions = data.ladder_options;
  hr.usableBib = data.usable_bib;
  hr.progress = data.progress;
  // Direktlink wie bei der Annotation: /holdout-review?item=<szene>/track-NNNN
  const wanted = new URLSearchParams(location.search).get("item");
  const linked = wanted ? judge.items.findIndex((i) => i.item_id === wanted) : -1;
  const open = judge.items.findIndex(isOpen);
  goTo(linked >= 0 ? linked : Math.max(0, open));
}

/* ------------------------------------------------------------ Anzeige */

function boxDiv(box, width, height, className, label) {
  const [x1, y1, x2, y2] = box;
  const div = el("div", undefined, undefined, className);
  div.style.left = (100 * x1 / width) + "%";
  div.style.top = (100 * y1 / height) + "%";
  div.style.width = (100 * (x2 - x1) / width) + "%";
  div.style.height = (100 * (y2 - y1) / height) + "%";
  if (label) {
    const tag = el("span", label, div);
  }
  return div;
}

function figure(src, width, height, boxes, caption, onClick, extraClass) {
  const fig = el("figure", undefined, undefined, "hr-figure" + (extraClass ? " " + extraClass : ""));
  const wrap = el("div", undefined, undefined, "hr-img-wrap");
  const img = el("img");
  img.src = MEDIA + src;
  img.alt = "";
  img.draggable = false;
  wrap.appendChild(img);
  for (const b of boxes) wrap.appendChild(boxDiv(b.box, width, height, b.className, b.label));
  fig.appendChild(wrap);
  if (caption) {
    const cap = el("figcaption", caption, fig);
  }
  if (onClick) fig.addEventListener("click", onClick);
  return fig;
}

function frameSize(frame) {
  const [x1, y1, x2, y2] = frame.crop_bbox;
  return [x2 - x1, y2 - y1];
}

function frameCaption(frame) {
  return `t=${frame.timestamp.toFixed(1)} s · ${Math.round(frame.height_px)} px · ` +
    `${(100 * frame.height_ratio).toFixed(1).replace(".", ",")} %`;
}

function renderFrames(item) {
  const row = $("hr-frames");
  row.textContent = "";
  item.frames.forEach((frame, i) => {
    const [w, h] = frameSize(frame);
    row.appendChild(figure(
      frame.file, w, h, [{ box: frame.person_in_crop, className: "hr-person" }],
      frameCaption(frame), () => { hr.large = i; renderLarge(item); renderFrames(item); },
      i === hr.large ? "is-active" : "",
    ));
  });
  if (!item.frames.length) row.textContent = "Keine Bilder für diesen Track gefunden.";
}

function renderLarge(item) {
  const wrap = $("hr-large-wrap");
  wrap.textContent = "";
  const frame = item.frames[hr.large];
  if (!frame) return;
  const [w, h] = frameSize(frame);
  const fig = figure(
    frame.file, w, h, [{ box: frame.person_in_crop, className: "hr-person" }],
    frameCaption(frame) + " · Originalausschnitt " + w + "×" + h + " px", null, "hr-large",
  );
  // Groesse explizit setzen statt object-fit: so bleibt die Personenbox exakt
  // deckungsgleich, auch wenn ein kleiner Ausschnitt vergroessert wird.
  const scale = Math.min(($("ann-stage").clientWidth - 8) / w, 0.45 * window.innerHeight / h);
  const img = fig.querySelector("img");
  img.style.width = Math.floor(w * scale) + "px";
  img.style.height = Math.floor(h * scale) + "px";
  wrap.appendChild(fig);
}

function ladderUnlocked(item) {
  const a = answers(item);
  return item.ladder.length > 0 && a.person === "athlete" && hr.usableBib.includes(a.bib);
}

function renderLadder(item) {
  const section = $("hr-ladder");
  const row = $("hr-ladder-frames");
  row.textContent = "";
  section.hidden = !ladderUnlocked(item);
  if (section.hidden) return;
  const given = answers(item).ladder || {};
  for (const frame of item.ladder) {
    const [w, h] = frameSize(frame);
    const fig = figure(
      frame.file, w, h, [{ box: frame.person_in_crop, className: "hr-person" }],
      `${frame.band} % · ` + frameCaption(frame), null, "hr-ladder-fig",
    );
    const group = el("div", undefined, undefined, "loc-states");
    for (const [value, text] of Object.entries(hr.ladderOptions)) {
      const btn = el("button");
      btn.type = "button";
      btn.className = "loc-state" + (given[frame.id] === value ? " is-active hr-on" : "");
      btn.textContent = text;
      btn.addEventListener("click", () => answerLadder(frame.id, value));
      group.appendChild(btn);
    }
    fig.appendChild(group);
    row.appendChild(fig);
  }
}

function renderQuestions(item) {
  const wrap = $("hr-questions");
  wrap.textContent = "";
  const a = answers(item);
  for (const [key, spec] of Object.entries(hr.questions)) {
    // Abhaengige Fragen nur zeigen, wenn ihre Bedingung erfuellt ist.
    const when = spec.when || {};
    if (Object.entries(when).some(([other, allowed]) => !allowed.includes(a[other]))) continue;
    const field = el("div", undefined, undefined, "field");
    const label = el("label");
    const needed = spec.required && Object.entries(spec.required_if || {})
      .every(([other, allowed]) => allowed.includes(a[other]));
    label.textContent = spec.label + (needed ? "" : " (optional)");
    field.appendChild(label);
    const group = el("div", undefined, undefined, "loc-states");
    for (const [value, text] of Object.entries(spec.options)) {
      const btn = el("button");
      btn.type = "button";
      btn.className = "loc-state" + (a[key] === value ? " is-active hr-on" : "");
      btn.textContent = text;
      btn.addEventListener("click", () => answer(key, value));
      group.appendChild(btn);
    }
    field.appendChild(group);
    wrap.appendChild(field);
  }
  // Die Leiter steht unter der grossen Ansicht und ist leicht zu uebersehen.
  if (ladderUnlocked(item)) {
    const given = a.ladder || {};
    const open = item.ladder.filter((f) => !given[f.id]).length;
    if (open > 0) {
      const field = el("div", `Größenleiter: ${open} von ${item.ladder.length} Bildern noch offen. `, undefined, "field hr-ladder-open");
      const btn = el("button");
      btn.type = "button";
      btn.className = "status";
      btn.textContent = "zur Größenleiter";
      btn.addEventListener("click", () => $("hr-ladder").scrollIntoView({ behavior: "smooth" }));
      field.appendChild(btn);
      wrap.appendChild(field);
    }
  }
}

function renderProgress() {
  const p = hr.progress;
  $("ann-progress").textContent =
    `Track ${judge.index + 1} von ${judge.items.length} · vollständig beurteilt ${p.complete} · ` +
    `angefangen ${p.started - p.complete} · offen ${p.open}`;
}

function show() {
  const item = current();
  if (!item) return;
  if (hr.shown !== judge.index) { hr.large = 0; hr.shown = judge.index; }
  hr.large = Math.min(hr.large, Math.max(0, item.frames.length - 1));
  const j = item.judgement;
  const context = $("hr-context");
  context.textContent =
    `${item.source} · ${item.width}×${item.height}` + (j && !j.complete ? " · Urteil unvollständig" : "") + " · ";
  // Kurzer Blick ins Video fuer unklare Faelle: zwei Sekunden vor dem
  // ersten gezeigten Bild, im nativen Player des Browsers.
  const t = Math.max(0, (item.frames[0] ? item.frames[0].timestamp : 0) - 2);
  const link = el("a");
  link.href = "/media/" + item.video.split("/").map(encodeURIComponent).join("/") + "#t=" + t.toFixed(1);
  link.target = "_blank";
  link.rel = "noopener";
  link.textContent = "Videostelle öffnen";
  context.appendChild(link);
  $("judge-note").value = (j && j.note) || "";
  renderFrames(item);
  renderLarge(item);
  renderQuestions(item);
  renderLadder(item);
  renderProgress();
}

/* ------------------------------------------------------------ Speichern */

async function save(item, newAnswers) {
  try {
    const res = await request("/api/holdout-review/judge", {
      item_id: item.item_id, answers: newAnswers, note: $("judge-note").value,
    });
    item.judgement = res.judgement;
    hr.progress = res.progress;
  } catch (err) {
    alert("Speichern fehlgeschlagen: " + err.message);
  }
  show();
}

function answer(key, value) {
  const item = current();
  if (!item) return;
  const next = { ...answers(item) };
  next[key] = next[key] === value ? null : value;
  save(item, next);
}

function answerLadder(frameId, value) {
  const item = current();
  if (!item) return;
  const next = { ...answers(item) };
  const ladder = { ...(next.ladder || {}) };
  ladder[frameId] = ladder[frameId] === value ? null : value;
  next.ladder = ladder;
  save(item, next);
}

function isOpen(item) {
  return !(item.judgement && item.judgement.complete);
}

async function clear() {
  const item = current();
  if (!item || !item.judgement) return;
  if (!confirm("Urteil für diesen Track zurücksetzen?")) return;
  try {
    const res = await request("/api/holdout-review/clear", { item_id: item.item_id });
    item.judgement = null;
    hr.progress = res.progress;
  } catch (err) {
    alert("Zurücksetzen fehlgeschlagen: " + err.message);
  }
  show();
}

window.addEventListener("resize", () => {
  const item = current();
  if (item) renderLarge(item);
});

startJudge({
  name: "holdout", title: "Holdout-Review", load, show, isOpen, clear,
  saveNote: () => { const item = current(); if (item) save(item, answers(item)); },
  findKey: (id) => judge.items.findIndex((i) => i.item_id === id),
  allDone: "Alle Tracks sind vollständig beurteilt.", nextOpenLabel: "nächster offener Track",
  hint: "←/→: Track zurück/vor · alles andere per Klick",
  jumpHint: "Tracknummer oder Item-ID; als Link: /holdout-review?item=<szene>/track-NNNN",
});
