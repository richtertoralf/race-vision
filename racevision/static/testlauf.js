"use strict";
// Test-run comparison page (/testlauf): offline replay of a video section with
// variant A/B, stored results, overlays and visual review. Stage and editor: stage.js.
document.title = "Race Vision · Testlauf-Vergleich";
let result = null,
  currentCompare = null,
  lastRunState = "",
  loadedRuns = [];
let overlayRun = null,
  overlayEpoch = 0,
  overlayBusy = false,
  overlayLastRequest = 0,
  overlaySample = null,
  overlayExplicitOff = false,
  overlayLastTarget = null;
function resetOverlay() {
  ++overlayEpoch;
  overlayRun = null;
  media.tracks = [];
  overlaySample = null;
  overlayExplicitOff = false;
  overlayLastRequest = 0;
  overlayLastTarget = null;
  $("overlayRun").replaceChildren();
  el("option", "Keine Analyse / nur Original", $("overlayRun")).value = "";
  $("overlayStatus").textContent = "Keine Analyse ausgewählt.";
}
function matchingRuns() {
  return loadedRuns.filter(
    (r) =>
      r.path === $("sourcePath").value &&
      ["completed", "running", "cancelled", "interrupted", "failed"].includes(r.state) &&
      r.source_stat?.size === media.video?.bytes,
  );
}
function setOverlayRun(id) {
  ++overlayEpoch;
  overlayRun = loadedRuns.find((r) => r.id === id && matchingRuns().includes(r)) || null;
  overlaySample = null;
  media.tracks = [];
  overlayLastRequest = 0;
  overlayLastTarget = null;
  $("overlayRun").value = overlayRun?.id || "";
  draw();
}
function chooseOverlayRuns(auto = false) {
  const rows = matchingRuns(),
    old = overlayRun?.id;
  $("overlayRun").replaceChildren();
  el("option", "Keine Analyse / nur Original", $("overlayRun")).value = "";
  for (const r of rows) {
    const o = el(
      "option",
      `${r.variant === "reference" ? "A: Referenz" : "B: konfiguriert"} · ${r.start.toFixed(1)}–${(r.start + r.duration).toFixed(1)} s · ${r.state} · ${r.id.slice(0, 8)}`,
      $("overlayRun"),
    );
    o.value = r.id;
  }
  if (old && rows.some((r) => r.id === old)) {
    overlayRun = rows.find((r) => r.id === old);
    $("overlayRun").value = old;
  } else if (rows.length && (auto || !overlayExplicitOff)) setOverlayRun(rows[0].id);
  else setOverlayRun("");
  updateOverlay(Number($("previewTime").value));
}
function paintOverlay(t) {
  const previous = media.tracks,
    r = overlayRun;
  media.tracks = [];
  const redraw = () => {
    if (previous !== media.tracks && (previous.length || media.tracks.length)) draw();
  };
  if (!r) {
    $("overlayStatus").textContent = matchingRuns().length
      ? "Overlay ausgeschaltet."
      : "Für diese Datei liegen keine passenden Analyseergebnisse vor. Testlauf starten, um Personen und BIBs auszuwerten.";
    redraw();
    return;
  }
  const mediaTime = t + r.source_start,
    tolerance = Math.min(0.5, 1 / Math.max(1, r.analysis_hz));
  if (t < r.start || t >= r.start + r.duration) {
    $("overlayStatus").textContent =
      `Außerhalb des analysierten Abschnitts ${r.start.toFixed(1)}–${(r.start + r.duration).toFixed(1)} s · Testlauf ${r.id.slice(0, 8)}`;
  } else if (overlaySample && Math.abs(overlaySample.media_time - mediaTime) <= tolerance) {
    media.tracks = overlaySample.tracks || [];
    $("overlayStatus").textContent =
      `${r.variant === "reference" ? "Referenz" : "Konfiguriert"} ${r.id.slice(0, 8)} · Analysebild ${overlaySample.media_time.toFixed(3)} s · ${media.tracks.length} Personen · gespeicherte OCR, keine neue Inferenz`;
  } else
    $("overlayStatus").textContent =
      `Keine zeitnahen Analysedaten an dieser Position · Testlauf ${r.id.slice(0, 8)}${r.state === "running" ? " (wird noch verarbeitet)" : ""}`;
  redraw();
}
async function updateOverlay(t, force = false) {
  paintOverlay(t);
  const r = overlayRun;
  if (!r || t < r.start || t >= r.start + r.duration || overlayBusy) return;
  const now = performance.now(),
    interval = Math.max(200, 1000 / Math.max(1, r.analysis_hz));
  if (
    !force &&
    (now - overlayLastRequest < interval ||
      (r.state !== "running" &&
        overlaySample &&
        overlayLastTarget !== null &&
        Math.abs(t - overlayLastTarget) < 0.001))
  )
    return;
  const epoch = overlayEpoch;
  overlayBusy = true;
  overlayLastRequest = now;
  overlayLastTarget = t;
  try {
    const sample = await api(`sample?id=${r.id}&time=${t + r.source_start}`);
    if (epoch !== overlayEpoch) return;
    overlaySample = sample;
    paintOverlay($("player").hidden ? Number($("previewTime").value) : $("player").currentTime);
  } catch (e) {
    if (epoch === overlayEpoch) {
      overlaySample = null;
      media.tracks = [];
      draw();
      $("overlayStatus").textContent = `Analysedaten nicht verfügbar: ${e.message}`;
    }
  } finally {
    overlayBusy = false;
    if (epoch !== overlayEpoch && overlayRun) updateOverlay(Number($("previewTime").value), true);
  }
}
$("overlayRun").onchange = () => {
  overlayExplicitOff = !$("overlayRun").value;
  setOverlayRun($("overlayRun").value);
  updateOverlay(Number($("previewTime").value), true);
};
$("overlayStart").onclick = safely(async () => {
  if (!overlayRun) throw Error("Zuerst einen Testlauf auswählen.");
  await seekVideo(overlayRun.start);
});
// Render against the displayed media clock. Only one bounded-rate HTTP request may be pending.
function overlayTick() {
  if (!$("player").hidden && !$("player").seeking && media.pendingSeek === null)
    updateOverlay($("player").currentTime);
  requestAnimationFrame(overlayTick);
}
requestAnimationFrame(overlayTick);
$("useTime").onclick = () => {
  $("runStart").value = $("previewTime").value;
};
$("start").onclick = safely(async () => {
  if (
    (await api("session")).connected &&
    !window.confirm(
      "Testlauf-Vergleich starten und die interaktive Quelle beenden? Bisherige Ergebnisse bleiben erhalten.",
    )
  )
    return;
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
for (const id of ["cancel"])
  $(id).onclick = safely(async () => {
    await api(id, {});
    note(
      {
        pause: "Live pausiert.",
        resume: "Live wird fortgesetzt.",
        cancel: "Abbruch angefordert; laufende Inferenz wird beendet.",
      }[id],
    );
  });
function table(parent, headers, rows) {
  const t = el("table", undefined, parent),
    head = el("tr", undefined, t);
  headers.forEach((h) => el("th", h, head));
  for (const row of rows) {
    const tr = el("tr", undefined, t);
    row.forEach((v) => el("td", v === null ? "—" : String(v), tr));
  }
}
function metricRows(r) {
  const m = r.metrics || {};
  return [
    ["Status", r.state],
    ["Variante", r.variant],
    ["Tracks", m.tracks],
    ["Analysebilder", m.frames],
    ["OCR ausgeführt", m.ocr_executed],
    ["Basisaufträge vermieden", m.avoided_base],
    ["Laufzeit s", m.wall_s?.toFixed(2)],
    ["Prozess-CPU s", m.process_cpu_s?.toFixed(2)],
    ["CPU-Auslastung (100 % = ein Kern)", m.process_cpu_percent?.toFixed(1)],
    ["Kindprozess-CPU s", m.child_cpu_s?.toFixed(2)],
    [
      "RAM Prozess (Stichprobe MiB)",
      m.sampled_peak_rss_bytes ? (m.sampled_peak_rss_bytes / 1048576).toFixed(1) : null,
    ],
    [
      "RAM mit Kindprozessen (Stichprobe MiB)",
      m.sampled_process_tree_peak_rss_bytes
        ? (m.sampled_process_tree_peak_rss_bytes / 1048576).toFixed(1)
        : null,
    ],
    ["Queue Maximum", m.max_queue],
    ["Queue Wartezeit p95 s", m.queue_wait_wall_s?.p95?.toFixed(3)],
    ["Bild → OCR p95 s", m.capture_to_ocr_wall_s?.p95?.toFixed(3)],
    ["Geprüfte Meldungen", JSON.stringify(r.quality_counts || {})],
    [
      "Tracks innerhalb / außerhalb",
      `${m.classification_tracks?.inside ?? 0} / ${m.classification_tracks?.outside ?? 0}`,
    ],
    [
      "Tracks relevant / irrelevant / unklar",
      `${m.classification_tracks?.relevant ?? 0} / ${m.classification_tracks?.irrelevant ?? 0} / ${m.classification_tracks?.unclear ?? 0}`,
    ],
    ["Personendetektion s", m.pipeline?.detect_seconds?.toFixed(3)],
    ["Tracking s", m.pipeline?.track_seconds?.toFixed(3)],
    ["Bildauswahl / Sicherung s", m.selection_s?.toFixed(3)],
    ["OCR s", m.ocr_s?.toFixed(3)],
    ["Queue am Ende", JSON.stringify(m.pending_end || {})],
    ["Auftragsausgänge", JSON.stringify(m.job_outcomes || {})],
    ["Verdrängte Reserven", m.reserve_evicted],
    ["Fehler", r.error || "—"],
  ];
}
async function runs() {
  const j = await api("runs");
  loadedRuns = j.runs.sort((a, b) => b.created_at.localeCompare(a.created_at));
  for (const id of ["runA", "runB"]) {
    const old = $(id).value;
    $(id).replaceChildren();
    for (const r of loadedRuns) {
      const o = el(
        "option",
        `${r.created_at} · ${r.variant} · ${r.state} · ${r.id.slice(0, 8)}`,
        $(id),
      );
      o.value = r.id;
    }
    if (loadedRuns.some((r) => r.id === old)) $(id).value = old;
  }
  if (!$("runB").value && loadedRuns[1]) $("runB").value = loadedRuns[1].id;
  chooseOverlayRuns();
}
async function resultFrame(t) {
  if (!result) return;
  const serial = latest.selection,
    id = result.id;
  ++overlayEpoch;
  const s = await api(`sample?id=${id}&time=${t}`);
  if (!isLatestSelection(serial) || result?.id !== id) return;
  media.tracks = s.tracks || [];
  overlaySample = s;
  if (s.media_time !== undefined) {
    await image(
      `/api/v1/capture/frame.jpg?path=${encodeURIComponent(result.path)}&time=${Math.max(0, s.media_time - result.source_start)}`,
    );
    if (!isLatestSelection(serial) || result?.id !== id) return;
    $("imageTime").textContent = `Medienzeit ${s.media_time.toFixed(3)} s · ${result.variant}`;
    $("previewTime").value = Math.max(0, s.media_time - result.source_start);
    $("videoSeek").value = $("previewTime").value;
    $("overlayStatus").textContent =
      `Gespeicherter Testlauf ${result.id.slice(0, 8)} · ${result.variant} · Analysebild ${s.media_time.toFixed(3)} s`;
  }
}
async function showRun(id) {
  const serial = beginSelection();
  resetOverlay();
  releasePlayer();
  const next = await api(`result?id=${id}`);
  if (!isLatestSelection(serial)) return;
  const info = await api(`info?path=${encodeURIComponent(next.path)}`);
  if (!isLatestSelection(serial)) return;
  result = next;
  media.video = info;
  useConfig(structuredClone(result.comparison_config));
  $("sourcePath").value = result.path;
  chooseOverlayRuns();
  setOverlayRun(result.id);
  $("playerControls").hidden = false;
  $("playerHint").hidden = false;
  $("preview").disabled = false;
  $("videoSeek").max = media.video.duration;
  $("previewTime").value = result.start;
  $("runStart").value = result.start;
  $("runDuration").value = result.duration;
  $("metrics").replaceChildren();
  table($("metrics"), ["Kennzahl", "Wert"], metricRows(result));
  $("tracks").replaceChildren();
  table(
    $("tracks"),
    ["Track", "Bereich", "Relevanz im Verlauf", "Linienereignisse"],
    Object.values(result.tracks).map((t) => [
      t.track_id,
      `${t.inside ? "innen " : ""}${t.outside ? "außen" : ""}`,
      t.states.join(", "),
      t.crossings.length,
    ]),
  );
  $("resultTime").min = result.source_start + result.start;
  $("resultTime").max = Number($("resultTime").min) + result.duration;
  $("resultTime").value = $("resultTime").min;
  renderMessages();
  await resultFrame(Number($("resultTime").value));
}
function renderMessages() {
  $("messages").replaceChildren();
  for (const e of result.messages) {
    const d = el("div", undefined, $("messages"));
    d.className = "message";
    el("strong", `BIB ${e.number} · Track ${e.track_id} · ${e.media_time.toFixed(3)} s`, d);
    const see = el("button", "Bild ansehen", d);
    see.onclick = safely(() => resultFrame(e.media_time));
    const verdict = el("select", undefined, d);
    for (const [value, label] of [
      ["unclear", "Unklar / ungeprüft"],
      ["correct", "Visuell korrekt und richtige Person"],
      ["false", "Visuell falsch"],
    ]) {
      const o = el("option", label, verdict);
      o.value = value;
    }
    verdict.value = result.reviews?.[e.id]?.verdict || "unclear";
    const input = el("input", undefined, d);
    input.placeholder = "Sichtbeleg: Nummer, Trägerperson, Zeit / Unsicherheit";
    input.value = result.reviews?.[e.id]?.note || "";
    const save = el("button", "Urteil speichern", d);
    save.onclick = safely(async () => {
      await api("review", {
        run_id: result.id,
        event_id: e.id,
        verdict: verdict.value,
        reviewer: $("reviewer").value,
        note: input.value,
      });
      note("Urteil mit Herkunft gespeichert. Keine automatische Gesamtquote.");
    });
  }
}
$("resultTime").onchange = safely(() => resultFrame(Number($("resultTime").value)));
$("refreshRuns").onclick = safely(runs);
$("showRun").onclick = safely(() => showRun($("runA").value));
$("compare").onclick = safely(async () => {
  currentCompare = await api(`compare?a=${$("runA").value}&b=${$("runB").value}`);
  $("comparison").replaceChildren();
  el("p", currentCompare.warning, $("comparison"));
  const a = metricRows(currentCompare.a),
    b = metricRows(currentCompare.b);
  table(
    $("comparison"),
    ["Kennzahl", "A", "B"],
    a.map((r, i) => [r[0], r[1], b[i][1]]),
  );
  table(
    $("comparison"),
    ["In B zeitlich nicht wiedergefunden", "Referenzurteil", "Einordnung"],
    currentCompare.missing_candidates.map((e) => [
      `${e.number} / T${e.track_id} / ${e.media_time.toFixed(2)} s`,
      e.reference_review?.verdict || "unklar",
      "Verlustkandidat: physische Zuordnung visuell prüfen",
    ]),
  );
  el(
    "p",
    `Visuell bestätigte verlorene richtige Meldungen: ${currentCompare.verified_lost_correct_messages}`,
    $("comparison"),
  );
  for (const e of currentCompare.a.messages) {
    if (currentCompare.a.reviews[e.id]?.verdict !== "correct") continue;
    const d = el("div", undefined, $("comparison"));
    d.className = "message";
    el(
      "strong",
      `Richtige Referenz: ${e.number} / T${e.track_id} / ${e.media_time.toFixed(2)} s`,
      d,
    );
    const verdict = el("select", undefined, d);
    for (const [v, label] of [
      ["unclear", "Vergleich unklar"],
      ["lost", "Richtige Meldung in B verloren"],
      ["retained", "Richtige Meldung in B erhalten"],
    ]) {
      const o = el("option", label, verdict);
      o.value = v;
    }
    verdict.value = currentCompare.loss_reviews[e.id]?.verdict || "unclear";
    const evidence = el("input", undefined, d);
    evidence.placeholder = "Visueller Abgleich derselben Person in beiden Läufen";
    evidence.value = currentCompare.loss_reviews[e.id]?.note || "";
    const save = el("button", "Vergleichsurteil speichern", d);
    save.onclick = safely(async () => {
      await api("review_loss", {
        a: currentCompare.a.id,
        b: currentCompare.b.id,
        event_id: e.id,
        verdict: verdict.value,
        reviewer: $("reviewer").value,
        note: evidence.value,
      });
      note("Vergleichsurteil gespeichert; Vergleich neu laden aktualisiert die Zählung.");
    });
  }
});
$("download").onclick = () => {
  if (!result) return;
  const a = el("a");
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(currentCompare || result, null, 2)], { type: "application/json" }),
  );
  a.download = "race-vision-ergebnis.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
async function poll() {
  try {
    const s = await api("status"),
      r = s.current;
    $("jobStatus").textContent = r
      ? `${r.state} · ${r.variant || ""} · ${r.frames ?? 0} Bilder · ${r.ocr ?? 0} OCR ${r.error || r.message || ""}`
      : `Kein Vergleichsauftrag · ${s.ready ? "Modelle bereit" : "Modelle werden bereitgestellt"}`;
    $("progress").value = r?.progress || 0;
    $("start").disabled =
      media.video?.status !== "video" || s.busy || (!!r && ["running", "queued"].includes(r.state));
    const key = `${r?.id}/${r?.state}`;
    if (key !== lastRunState) {
      lastRunState = key;
      await runs();
    }
  } catch (e) {
    $("jobStatus").textContent = `Verbindung: ${e.message}`;
  }
  setTimeout(poll, 1000);
}
startStage({
  page: "testlauf",
  canEdit: () => media.video?.status === "video",
  lockedHint: "Zuerst ein verwendbares Video auswählen.",
  render() {
    lockEditor();
    $("overlay").toggleAttribute("hidden", media.video?.status !== "video");
    $("mediaOptions").hidden = media.video?.status !== "video";
    $("emptyVideo").hidden = !!media.video || $("frame").src.startsWith("blob:");
    fitStage();
  },
  beforeSelect() {
    result = null;
    resetOverlay();
  },
  afterSelect() {
    chooseOverlayRuns(true);
    $("runStart").value = 0;
  },
  mediaMoved(t, force) {
    if (t === null) {
      overlaySample = null;
      ++overlayEpoch;
    } else updateOverlay(t, force);
  },
})
  .then(async () => {
    await runs();
    poll();
  })
  .catch((e) => note(e.message, true));
