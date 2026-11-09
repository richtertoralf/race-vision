"use strict";
/* Test-run comparison page (/testlauf): offline replay of a video section with
   variant A/B, stored results, overlays and visual review. Stage and editor:
   stage.js; calculations: capture-logic.js.

   State ownership
     testRuns   the run list, the shown result and the last comparison; only
                this file changes it.
     overlay    person boxes of a stored run over the playing video
                (RunOverlay); it alone requests analysis samples. */

document.title = "Race Vision · Testlauf-Vergleich";

const testRuns = {
  all: [], // every stored test run, newest first
  shown: null, // result shown in the result panel (/result)
  comparison: null, // last A/B comparison (/compare)
  lastJobKey: "", // id/state of the current job; the list reloads when it changes
};

/** Stored runs that belong to the selected file and can be shown as overlay. */
const overlayCandidates = () =>
  runsForFile(testRuns.all, $("sourcePath").value, media.video?.bytes);

/** Position shown on the stage: the player while it is visible, else the still image. */
const shownPosition = () =>
  $("player").hidden ? Number($("previewTime").value) : $("player").currentTime;

// ---------------------------------------------------------------- overlay of a stored run

/**
 * Person boxes of a stored test run over the playing video. Owns the overlay
 * selection list and the overlay status line. At most one sample request is in
 * flight; its answer is used only if neither the run nor the position was
 * changed meanwhile (epoch).
 */
class RunOverlay {
  constructor() {
    this.epoch = 0; // increases whenever pending answers become useless
    this.busy = false; // a sample request is in flight
    this.run = null; // shown run, an entry of testRuns.all
    this.sample = null; // last analysis sample of that run
    this.explicitOff = false; // the operator chose "no analysis" for this file
    this.lastRequest = 0; // performance.now() of the last request
    this.lastTarget = null; // file position of the last request
  }

  /** No run, no samples, an empty selection list. */
  clear() {
    this.epoch++;
    this.run = null;
    this.sample = null;
    this.explicitOff = false;
    this.lastRequest = 0;
    this.lastTarget = null;
    showTracks([]);
    this.fillList([]);
    $("overlayStatus").textContent = "Keine Analyse ausgewählt.";
  }

  fillList(runs) {
    $("overlayRun").replaceChildren();
    el("option", "Keine Analyse / nur Original", $("overlayRun")).value = "";
    for (const run of runs) el("option", overlayRunLabel(run), $("overlayRun")).value = run.id;
  }

  /** Show the run with this id (empty: none) from the start. */
  select(id) {
    this.epoch++;
    this.run = overlayCandidates().find((run) => run.id === id) || null;
    this.sample = null;
    this.lastRequest = 0;
    this.lastTarget = null;
    $("overlayRun").value = this.run?.id || "";
    showTracks([]);
  }

  /**
   * Offer the runs of the selected file. The shown run stays selected; otherwise
   * the newest is chosen unless the operator switched the overlay off
   * (`auto` overrides that after choosing a new file).
   */
  offer(auto = false) {
    const runs = overlayCandidates();
    const shownId = this.run?.id;
    this.fillList(runs);
    if (shownId && runs.some((run) => run.id === shownId)) {
      this.run = runs.find((run) => run.id === shownId); // refreshed state, same samples
      $("overlayRun").value = shownId;
    } else if (runs.length && (auto || !this.explicitOff)) {
      this.select(runs[0].id);
    } else {
      this.select("");
    }
    this.update(Number($("previewTime").value));
  }

  /** Show the boxes and status for a position from the sample at hand; no request. */
  paint(seconds) {
    const view = overlayView(this.run, this.sample, seconds, overlayCandidates().length > 0);
    $("overlayStatus").textContent = view.status;
    // Redraw only on a change; this runs on every animation frame during playback.
    if (view.tracks !== media.tracks && (media.tracks.length || view.tracks.length))
      showTracks(view.tracks);
  }

  /** Paint, and fetch the sample for this position when one is due. */
  async update(seconds, force = false) {
    this.paint(seconds);
    const run = this.run;
    if (!run || !inRunSection(run, seconds) || this.busy) return;
    const now = performance.now();
    const due = sampleRequestDue(run, seconds, {
      force,
      now,
      lastRequest: this.lastRequest,
      lastTarget: this.lastTarget,
      hasSample: !!this.sample,
    });
    if (!due) return;

    const epoch = this.epoch;
    this.busy = true;
    this.lastRequest = now;
    this.lastTarget = seconds;
    try {
      const sample = await api(`sample?id=${run.id}&time=${seconds + run.source_start}`);
      if (epoch !== this.epoch) return;
      this.sample = sample;
      this.paint(shownPosition());
    } catch (error) {
      if (epoch !== this.epoch) return;
      this.sample = null;
      showTracks([]);
      $("overlayStatus").textContent = `Analysedaten nicht verfügbar: ${error.message}`;
    } finally {
      this.busy = false;
      // The run or position changed while waiting: ask again for the current one.
      if (epoch !== this.epoch && this.run) this.update(Number($("previewTime").value), true);
    }
  }

  /** Drop answers still on their way (seeking, a stored result being loaded). */
  cancelPending() {
    this.epoch++;
  }

  /** The player seeks: the sample at hand no longer fits. */
  invalidate() {
    this.sample = null;
    this.cancelPending();
  }

  /** Show a sample fetched by the result panel. */
  showSample(sample) {
    this.sample = sample;
    showTracks(sample.tracks || []);
  }
}

const overlay = new RunOverlay();

$("overlayRun").onchange = () => {
  overlay.explicitOff = !$("overlayRun").value;
  overlay.select($("overlayRun").value);
  overlay.update(Number($("previewTime").value), true);
};

$("overlayStart").onclick = safely(async () => {
  if (!overlay.run) throw Error("Zuerst einen Testlauf auswählen.");
  await seekVideo(overlay.run.start);
});

// Follow the displayed media clock; RunOverlay keeps the request rate bounded.
function overlayTick() {
  const player = $("player");
  if (!player.hidden && !player.seeking && media.pendingSeek === null)
    overlay.update(player.currentTime);
  requestAnimationFrame(overlayTick);
}
requestAnimationFrame(overlayTick);

// ---------------------------------------------------------------- starting a test run

$("useTime").onclick = () => {
  $("runStart").value = $("previewTime").value;
};

$("start").onclick = safely(async () => {
  const session = await api("session");
  const question =
    "Testlauf-Vergleich starten und die interaktive Quelle beenden? Bisherige Ergebnisse bleiben erhalten.";
  if (session.connected && !window.confirm(question)) return;
  $("player").pause();
  if (!$("sourcePath").value) throw Error("Zuerst ein Video auswählen.");
  await api("start", {
    path: $("sourcePath").value,
    config: editor.config,
    mode: $("runMode").value,
    start: Number($("runStart").value),
    duration: Number($("runDuration").value),
  });
  note("Testlauf gestartet. Für die Erfassung die Quelle anschließend im Monitor wieder öffnen.");
});

$("cancel").onclick = safely(async () => {
  await api("cancel", {});
  note("Abbruch angefordert; laufende Inferenz wird beendet.");
});

// ---------------------------------------------------------------- run list and result panel

function table(parent, headers, rows) {
  const tableElement = el("table", undefined, parent);
  const head = el("tr", undefined, tableElement);
  for (const header of headers) el("th", header, head);
  for (const row of rows) {
    const tr = el("tr", undefined, tableElement);
    for (const value of row) el("td", value === null ? "—" : String(value), tr);
  }
}

/** A verdict list, an evidence field and a save button; `save(verdict, note)` stores them. */
function reviewControls(parent, options, review, placeholder, saveLabel, save) {
  const verdict = el("select", undefined, parent);
  for (const [value, label] of options) el("option", label, verdict).value = value;
  verdict.value = review?.verdict || "unclear";
  const evidence = el("input", undefined, parent);
  evidence.placeholder = placeholder;
  evidence.value = review?.note || "";
  el("button", saveLabel, parent).onclick = safely(() => save(verdict.value, evidence.value));
}

async function loadRuns() {
  const listing = await api("runs");
  testRuns.all = listing.runs.sort((a, b) => b.created_at.localeCompare(a.created_at));
  for (const id of ["runA", "runB"]) {
    const previous = $(id).value;
    $(id).replaceChildren();
    for (const run of testRuns.all) el("option", runListLabel(run), $(id)).value = run.id;
    if (testRuns.all.some((run) => run.id === previous)) $(id).value = previous;
  }
  if (!$("runB").value && testRuns.all[1]) $("runB").value = testRuns.all[1].id;
  overlay.offer();
}

/** Show a stored run: its video, configuration, tables, messages and first analysis picture. */
async function showRun(id) {
  const selection = beginSelection();
  overlay.clear();
  releasePlayer();
  const run = await api(`result?id=${id}`);
  if (!isLatestSelection(selection)) return;
  const info = await api(`info?path=${encodeURIComponent(run.path)}`);
  if (!isLatestSelection(selection)) return;

  testRuns.shown = run;
  media.video = info;
  useConfig(structuredClone(run.comparison_config));
  $("sourcePath").value = run.path;
  overlay.offer();
  overlay.select(run.id);

  $("playerControls").hidden = false;
  $("playerHint").hidden = false;
  $("preview").disabled = false;
  $("videoSeek").max = info.duration;
  $("previewTime").value = run.start;
  $("runStart").value = run.start;
  $("runDuration").value = run.duration;

  $("metrics").replaceChildren();
  table($("metrics"), ["Kennzahl", "Wert"], metricRows(run));
  $("tracks").replaceChildren();
  table(
    $("tracks"),
    ["Track", "Bereich", "Relevanz im Verlauf", "Linienereignisse"],
    trackRows(run),
  );

  // The result slider runs in media time of the analysed section.
  $("resultTime").min = run.source_start + run.start;
  $("resultTime").max = Number($("resultTime").min) + run.duration;
  $("resultTime").value = $("resultTime").min;
  renderMessages(run);
  await resultFrame(Number($("resultTime").value));
}

/** Show the stored analysis picture nearest to a media time, with its boxes. */
async function resultFrame(mediaTime) {
  const run = testRuns.shown;
  if (!run) return;
  const selection = latest.selection;
  const stillShown = () => isLatestSelection(selection) && testRuns.shown?.id === run.id;
  overlay.cancelPending();
  const sample = await api(`sample?id=${run.id}&time=${mediaTime}`);
  if (!stillShown()) return;
  overlay.showSample(sample);
  if (sample.media_time === undefined) return;

  const position = Math.max(0, sample.media_time - run.source_start);
  await image(`/api/v1/capture/frame.jpg?path=${encodeURIComponent(run.path)}&time=${position}`);
  if (!stillShown()) return;
  $("imageTime").textContent = `Medienzeit ${sample.media_time.toFixed(3)} s · ${run.variant}`;
  $("previewTime").value = position;
  $("videoSeek").value = $("previewTime").value;
  $("overlayStatus").textContent =
    `Gespeicherter Testlauf ${run.id.slice(0, 8)} · ${run.variant} · Analysebild ${sample.media_time.toFixed(3)} s`;
}

const MESSAGE_VERDICTS = [
  ["unclear", "Unklar / ungeprüft"],
  ["correct", "Visuell korrekt und richtige Person"],
  ["false", "Visuell falsch"],
];

/** BIB messages of the shown run with their visual review. */
function renderMessages(run) {
  $("messages").replaceChildren();
  for (const message of run.messages) {
    const row = el("div", undefined, $("messages"), "message");
    el(
      "strong",
      `BIB ${message.number} · Track ${message.track_id} · ${message.media_time.toFixed(3)} s`,
      row,
    );
    el("button", "Bild ansehen", row).onclick = safely(() => resultFrame(message.media_time));
    reviewControls(
      row,
      MESSAGE_VERDICTS,
      run.reviews?.[message.id],
      "Sichtbeleg: Nummer, Trägerperson, Zeit / Unsicherheit",
      "Urteil speichern",
      async (verdict, evidence) => {
        await api("review", {
          run_id: run.id,
          event_id: message.id,
          verdict,
          reviewer: $("reviewer").value,
          note: evidence,
        });
        note("Urteil mit Herkunft gespeichert. Keine automatische Gesamtquote.");
      },
    );
  }
}

const LOSS_VERDICTS = [
  ["unclear", "Vergleich unklar"],
  ["lost", "Richtige Meldung in B verloren"],
  ["retained", "Richtige Meldung in B erhalten"],
];

function renderComparison(comparison) {
  const container = $("comparison");
  container.replaceChildren();
  el("p", comparison.warning, container);
  table(container, ["Kennzahl", "A", "B"], comparisonRows(comparison.a, comparison.b));
  table(
    container,
    ["In B zeitlich nicht wiedergefunden", "Referenzurteil", "Einordnung"],
    missingRows(comparison.missing_candidates),
  );
  el(
    "p",
    `Visuell bestätigte verlorene richtige Meldungen: ${comparison.verified_lost_correct_messages}`,
    container,
  );

  // Messages of A confirmed as correct can be checked for loss in B.
  for (const message of comparison.a.messages) {
    if (comparison.a.reviews[message.id]?.verdict !== "correct") continue;
    const row = el("div", undefined, container, "message");
    el(
      "strong",
      `Richtige Referenz: ${message.number} / T${message.track_id} / ${message.media_time.toFixed(2)} s`,
      row,
    );
    reviewControls(
      row,
      LOSS_VERDICTS,
      comparison.loss_reviews[message.id],
      "Visueller Abgleich derselben Person in beiden Läufen",
      "Vergleichsurteil speichern",
      async (verdict, evidence) => {
        await api("review_loss", {
          a: comparison.a.id,
          b: comparison.b.id,
          event_id: message.id,
          verdict,
          reviewer: $("reviewer").value,
          note: evidence,
        });
        note("Vergleichsurteil gespeichert; Vergleich neu laden aktualisiert die Zählung.");
      },
    );
  }
}

$("resultTime").onchange = safely(() => resultFrame(Number($("resultTime").value)));
$("refreshRuns").onclick = safely(loadRuns);
$("showRun").onclick = safely(() => showRun($("runA").value));
$("compare").onclick = safely(async () => {
  testRuns.comparison = await api(`compare?a=${$("runA").value}&b=${$("runB").value}`);
  renderComparison(testRuns.comparison);
});

$("download").onclick = () => {
  if (!testRuns.shown) return;
  const json = JSON.stringify(testRuns.comparison || testRuns.shown, null, 2);
  const link = el("a");
  link.href = URL.createObjectURL(new Blob([json], { type: "application/json" }));
  link.download = "race-vision-ergebnis.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
};

// ---------------------------------------------------------------- job status

/** Show the job state once a second; reload the run list when the job changes. */
async function pollJob() {
  try {
    const status = await api("status");
    const job = status.current;
    $("jobStatus").textContent = jobStatusText(status);
    $("progress").value = job?.progress || 0;
    const jobActive = !!job && ["running", "queued"].includes(job.state);
    $("start").disabled = media.video?.status !== "video" || status.busy || jobActive;
    const key = `${job?.id}/${job?.state}`;
    if (key !== testRuns.lastJobKey) {
      testRuns.lastJobKey = key;
      await loadRuns();
    }
  } catch (error) {
    $("jobStatus").textContent = `Verbindung: ${error.message}`;
  }
  setTimeout(pollJob, 1000);
}

// ---------------------------------------------------------------- start

const hasVideo = () => media.video?.status === "video";

startStage({
  page: "testlauf",
  canEdit: hasVideo,
  lockedHint: "Zuerst ein verwendbares Video auswählen.",
  render() {
    lockEditor();
    $("overlay").toggleAttribute("hidden", !hasVideo());
    $("mediaOptions").hidden = !hasVideo();
    $("emptyVideo").hidden = !!media.video || $("frame").src.startsWith("blob:");
    fitStage();
  },
  beforeSelect() {
    testRuns.shown = null;
    overlay.clear();
  },
  afterSelect() {
    overlay.offer(true);
    $("runStart").value = 0;
  },
  mediaMoved(seconds, force) {
    if (seconds === null) overlay.invalidate();
    else overlay.update(seconds, force);
  },
})
  .then(async () => {
    await loadRuns();
    pollJob();
  })
  .catch((error) => note(error.message, true));
