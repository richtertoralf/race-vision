"use strict";

// Run by racevision.test_live_monitor against its isolated HTTP server.
const { chromium, expect } = require(process.env.PLAYWRIGHT_MODULE);
const fs = require("node:fs");
const path = require("node:path");
const base = process.argv[2];
const version = fs.readFileSync(path.resolve(__dirname, "../VERSION"), "utf8").trim();

(async () => {
  const browser = await chromium.launch({ headless: true });
  try {
    const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
    const imageResponse = await context.request.get(`${base}/api/v1/monitor/frame.jpg`);
    expect(imageResponse.status()).toBe(200);
    const jpeg = await imageResponse.body();
    const page = await context.newPage();
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    let mode = "waiting", epoch = "e1", run = "r1", imageRun = "r1", stale = false;
    let events = [], batchSize = 2;
    const event = (sequence, type, fields = {}) => ({ sequence, type, source_id: "course", run_id: run,
      track_id: 1, media_time: 1.5, known_at: 3.5, recorded_at: "2026-10-23T10:00:03.500Z", ...fields });
    const reading = (sequence, number, score) => event(sequence, "bib_reading", { number, score,
      producer: "test-reader", reason: "query_person", query_track_id: 1 });
    const changed = (sequence, leader, status) => event(sequence, "bib_candidates_changed", {
      leader, status, candidates: [[leader, 2, 1.8]] });

    await page.route("**/api/v1/status", route => {
      if (mode === "offline") return route.abort();
      const connected = mode === "live";
      return route.fulfill({ json: { version, profile: "course01", now: new Date().toISOString(),
        resources: { sampled_at: Date.now() / 1000,
          host: { cpu_percent: 27.5, memory_used_bytes: 4 * 1024 ** 3, memory_total_bytes: 16 * 1024 ** 3,
            memory_percent: 25, cpu_temperature_c: 53.5 },
          process: { cpu_percent: 174.5, memory_rss_bytes: 1.5 * 1024 ** 3, memory_percent: 9.4 } },
        source: { id: "course", state: connected ? "connected" : "unreachable", connected,
          url: "rtsp://private-user:***@video.local:8554/course-live", server: "video.local", port: 8554,
          stream: "course-live", rtsp_transport: "tcp",
          last_connected_at: mode === "waiting" ? null : "2026-10-23T10:00:00.000Z",
          run_id: mode === "waiting" ? null : run, error: connected ? null : "404 Not Found",
          last_frame_at: connected ? new Date().toISOString() : null, reconnects: run === "r1" ? 0 : 1 },
        pipeline: { running: true, analysis_frames: connected ? 4 : 0 },
        monitoring: { enabled: true, state: connected ? "publishing" : "idle" },
        telemetry: { run_id: run, analysis: { fps: 2.5, lag_s: 0.4 }, source: { fps_received: 25 },
          jobs: { oldest_pending_s: 3.2, pending: { base: 2, follow_up: 1 } } } } });
    });
    await page.route("**/api/v1/events?*", route => {
      if (mode === "offline") return route.abort();
      const since = new URL(route.request().url()).searchParams.get("since");
      const reset = Boolean(since && !since.startsWith(`${epoch}:`));
      const after = reset || !since ? 0 : Number(since.split(":")[1]);
      const oldest = events[0]?.sequence ?? 1;
      const rows = events.filter(e => e.sequence > after).slice(0, batchSize); // Exercise pagination.
      const last = rows.at(-1)?.sequence ?? after;
      return route.fulfill({ json: { epoch, events: rows, next: `${epoch}:${last}`, reset,
        gap: Boolean(since && !reset && after + 1 < oldest), oldest_sequence: oldest,
        latest_sequence: events.at(-1)?.sequence ?? 0, more: last < (events.at(-1)?.sequence ?? 0) } });
    });
    await page.route("**/api/v1/monitor/frame.jpg", route => route.fulfill({ body: jpeg,
      contentType: "image/jpeg", headers: { "X-Race-Vision-Run": imageRun,
        "X-Race-Vision-Media-Time": "1.5", "X-Race-Vision-Rendered-At": String(Date.now() / 1000 - (stale ? 20 : 0)) } }));

    await page.goto(`${base}/monitor`);
    await expect(page.locator("#connection")).toContainText("Warte auf Stream");
    await expect(page.locator("#frame")).toBeHidden();
    await expect(page.locator("#metrics")).not.toContainText("2.50 Bilder/s");
    await expect(page.locator("#resources")).toContainText("27.50 %");
    await expect(page.locator("#resources")).toContainText("174.50 %");
    await expect(page.locator("#resources")).toContainText("4.00 GiB / 16.00 GiB");
    await expect(page.locator("#configuration")).toBeVisible();
    await expect(page.locator("#configuration")).toContainText("course01");
    await expect(page.locator("#configuration")).toContainText("course-live");
    await expect(page.locator("#configuration")).toContainText("rtsp://***:***@video.local:8554/course-live");
    await expect(page.locator("#configuration")).not.toContainText("private-user");
    await expect(page.locator("#configuration")).toContainText("RTSP über TCP");
    await expect(page.locator("#configuration")).toContainText("Noch keine Verbindung");
    await expect(page.locator("#configuration input, #configuration select, #configuration textarea")).toHaveCount(0);

    mode = "live";
    events = [event(1, "run_started", { track_id: null }), event(2, "track_started"), reading(3, "107", 0.7),
      changed(4, "107", "unresolved"), event(5, "track_ended"), reading(6, "507", 0.96),
      changed(7, "507", "plausible"), event(8, "bib_plausible", { bib: "507" })];
    await expect(page.locator("#frame")).toBeVisible();
    await expect(page.locator("#observations")).toContainText("Korrektur 107 → 507");
    await expect(page.locator("#observations")).toContainText("OCR-Score 0.96");
    await expect(page.locator("#observations")).toContainText("2 Bilder, Stütze 1.80");
    await expect(page.locator("#observations li")).toHaveCount(5);
    await expect(page.locator("#metrics")).toContainText("2.50 Bilder/s");

    mode = "lost";
    events.push(event(9, "run_ended", { track_id: null, reason: "connection closed" }));
    await expect(page.locator("#frame")).toBeHidden();
    await expect(page.locator("#resources")).toContainText("27.50 %");
    await expect(page.locator("#observations")).toContainText("connection closed");
    await expect(page.locator("#observations")).toContainText("Korrektur 107 → 507");

    mode = "live"; run = "r2";
    events.push(event(10, "run_started", { track_id: null }), reading(11, "88", 0.9), changed(12, "88", "unresolved"));
    await expect(page.locator("#image-message")).toContainText("neuen Laufs");
    await expect(page.locator("#frame")).toBeHidden();
    imageRun = "r2";
    await expect(page.locator("#frame")).toBeVisible();
    await expect(page.locator("#observations")).toContainText("BIB 88");
    await expect(page.locator("#observations")).not.toContainText("Korrektur 507 → 88");
    stale = true;
    await expect(page.locator("#image-message")).toContainText("über 10 Sekunden");
    await expect(page.locator("#frame")).toBeHidden();
    stale = false;

    mode = "offline";
    await expect(page.locator("#connection")).toContainText("Dienst nicht erreichbar");
    await expect(page.locator("#resources")).toContainText("Dienst nicht erreichbar");
    await expect(page.locator("#frame")).toBeHidden();
    await expect(page.locator("#observations")).toContainText("Lesung 107");
    mode = "live";
    events = [reading(20, "123", 0.85)];
    await expect(page.locator("#history-notice")).toContainText("Historienlücke");
    await expect(page.locator("#observations")).toContainText("Lesung 123");

    epoch = "e2"; run = "r3"; imageRun = "r3";
    events = [event(1, "run_started", { track_id: null }), reading(2, "99", 0.99)];
    await expect(page.locator("#history-notice")).toContainText("Dienst neu gestartet");
    await expect(page.locator("#observations")).toContainText("Lesung 99");
    await expect(page.locator("#observations")).toContainText("Lesung 107");

    const output = path.resolve(__dirname, "../debug/browser-monitor");
    fs.mkdirSync(output, { recursive: true });
    batchSize = 1000;
    events.push(...Array.from({ length: 290 }, (_, index) => reading(index + 3, String(2000 + index), .89)));
    await expect(page.locator("#page-count")).toContainText("von 300");
    await expect(page.locator("#observations li")).toHaveCount(50);
    const layoutResults = [];
    for (const viewport of [{ width: 1920, height: 1080 }, { width: 1366, height: 768 }]) {
      await page.setViewportSize(viewport);
      for (const hasVideo of [true, false]) {
        mode = hasVideo ? "live" : "waiting";
        await expect(page.locator("#frame"))[hasVideo ? "toBeVisible" : "toBeHidden"]();
        if (!hasVideo) await expect(page.locator("#connection")).toContainText("Warte auf Stream");
        const geometry = await page.evaluate(() => {
          const selectors = ["header", ".image-wrap", "#image-age", ".legend", "#metrics", "#resources", ".configuration",
            "#configuration .address", ".pages", ".history-head", "#export", "#connection", "#observations"];
          const outside = selectors.filter(selector => {
            const rect = document.querySelector(selector).getBoundingClientRect();
            return rect.top < 0 || rect.bottom > innerHeight + 1 || rect.left < 0 || rect.right > innerWidth + 1
              || rect.width <= 0 || rect.height <= 0;
          });
          const clippedValues = [...document.querySelectorAll("dl dd")].filter(node => {
            const rect = node.getBoundingClientRect();
            return rect.bottom > innerHeight + 1 || rect.right > innerWidth + 1
              || node.scrollWidth > node.clientWidth + 1 || node.scrollHeight > node.clientHeight + 1;
          }).map(node => node.textContent);
          const scrolling = [...document.querySelectorAll("body *")].filter(node =>
            /auto|scroll/.test(getComputedStyle(node).overflowY) && node.scrollHeight > node.clientHeight + 1
          ).map(node => node.id || node.className);
          const video = document.querySelector(".image-wrap").getBoundingClientRect();
          return { outside, clippedValues, scrolling, width: innerWidth, height: innerHeight,
            documentHeight: document.documentElement.scrollHeight, documentWidth: document.documentElement.scrollWidth,
            videoWidth: video.width, videoHeight: video.height };
        });
        expect(geometry.outside).toEqual([]);
        expect(geometry.clippedValues).toEqual([]);
        expect(geometry.documentHeight).toBeLessThanOrEqual(viewport.height + 1);
        expect(geometry.documentWidth).toBeLessThanOrEqual(viewport.width + 1);
        expect(geometry.scrolling).toEqual(["observations"]);
        expect(Math.abs(geometry.videoWidth / geometry.videoHeight - 16 / 9)).toBeLessThan(.01);
        expect(geometry.videoHeight).toBeGreaterThan(150);
        await expect(page.locator("#configuration")).toContainText("rtsp://***:***@video.local:8554/course-live");
        await expect(page.locator("#configuration")).toContainText("RTSP über TCP");
        const filename = `desktop-${viewport.width}x${viewport.height}-${hasVideo ? "live" : "waiting"}.png`;
        await page.screenshot({ path: path.join(output, filename), fullPage: true });
        layoutResults.push({ viewport, hasVideo, ...geometry });
      }
    }
    fs.writeFileSync(path.join(output, "layout-results.json"), JSON.stringify(layoutResults, null, 2));
    await page.setViewportSize({ width: 390, height: 844 });
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await page.screenshot({ path: path.join(output, "mobile.png"), fullPage: true });
    const download = page.waitForEvent("download");
    await page.locator("#export").click();
    const saved = await download;
    const exportPath = path.join(output, "observations.json");
    await saved.saveAs(exportPath);
    const exported = JSON.parse(fs.readFileSync(exportPath));
    expect(exported.observations.filter(row => row.number === "107")).toHaveLength(1);
    expect(exported.observations.filter(row => row.number === "99")).toHaveLength(1);

    // Participant lookups reuse the live page and its event cursor; all data here is synthetic.
    let participantCalls = 0, participantFailure = false;
    let participants = [{ Bib: 300, FirstName: "Sophia", LastName: "Adlung" }];
    await page.route("https://participants.example.test/start", route => {
      participantCalls++;
      return route.fulfill({ status: participantFailure ? 503 : 200,
        headers: { "access-control-allow-origin": "*" }, json: participants });
    });
    const observe = (number, track = 1) => events.push({ ...reading(events.at(-1).sequence + 1, number, .9),
      track_id: track, recorded_at: new Date().toISOString() });
    mode = "live";
    await page.setViewportSize({ width: 1366, height: 768 });
    await expect(page.locator("#frame")).toBeVisible();
    await page.locator(".participant-settings summary").click();
    await page.locator("#participant-url").fill("https://participants.example.test/start");
    await page.locator("#participant-enabled").check();
    await expect(page.locator("#participant-status")).toContainText("1 Teilnehmer");
    await expect(page.locator("#participant-auto")).toBeChecked();
    expect(participantCalls).toBe(1);
    observe("300");
    await expect(page.locator("#participant-overlay")).toHaveText("300 | Sophia Adlung");
    await expect(page.locator("#participant-overlay")).toBeVisible();
    for (const width of [1366, 390]) {
      await page.setViewportSize({ width, height: width === 390 ? 844 : 768 });
      const image = await page.locator(".image-wrap").boundingBox();
      const overlay = await page.locator("#participant-overlay").boundingBox();
      expect(overlay.x).toBeGreaterThanOrEqual(image.x);
      expect(overlay.y).toBeGreaterThanOrEqual(image.y);
      expect(overlay.x + overlay.width).toBeLessThanOrEqual(image.x + image.width);
      expect(overlay.y + overlay.height).toBeLessThanOrEqual(image.y + image.height);
      expect(overlay.x + overlay.width).toBeGreaterThan(image.x + image.width * .9);
      expect(overlay.y + overlay.height).toBeGreaterThan(image.y + image.height * .9);
      await page.screenshot({ path: path.join(output, `participant-overlay-${width}.png`), fullPage: true });
    }
    await expect(page.locator("#participant-overlay")).toBeHidden({ timeout: 5000 });
    observe("999");
    await expect(page.locator("#participant-overlay")).toHaveText("999");
    participants.push({ Bib: 999, FirstName: "Late", LastName: "Entry" });
    await page.locator("#participant-refresh").click();
    await expect(page.locator("#participant-status")).toContainText("2 Teilnehmer");
    observe("999", 2);
    await expect(page.locator("#participant-overlay")).toHaveText("999 | Late Entry");
    participantFailure = true;
    await page.locator("#participant-refresh").click();
    await expect(page.locator("#participant-status")).toContainText("Aktualisierung fehlgeschlagen");
    await expect(page.locator("#frame")).toBeVisible();
    observe("300", 3);
    await expect(page.locator("#participant-overlay")).toHaveText("300 | Sophia Adlung");
    await page.locator("#participant-enabled").uncheck();
    await expect(page.locator("#participant-overlay")).toBeHidden();
    observe("777");
    await expect(page.locator("#observations")).toContainText("Lesung 777");
    await expect(page.locator("#participant-overlay")).toBeHidden();
    participantFailure = false;
    await page.locator("#participant-enabled").check();
    await expect(page.locator("#participant-status")).toContainText("2 Teilnehmer");
    await page.locator("#participant-auto").uncheck();
    await page.reload();
    await page.locator(".participant-settings summary").click();
    await expect(page.locator("#participant-enabled")).toBeChecked();
    await expect(page.locator("#participant-auto")).not.toBeChecked();
    await expect(page.locator("#participant-url")).toHaveValue("https://participants.example.test/start");
    await expect(page.locator("#participant-status")).toContainText("2 Teilnehmer");
    const callsBefore = participantCalls;
    await page.clock.install();
    await page.clock.fastForward(300000);
    expect(participantCalls).toBe(callsBefore);
    participants.push({ Bib: 888, FirstName: "Automatic", LastName: "Entry" });
    await page.locator("#participant-auto").check();
    await page.clock.fastForward(300000);
    await expect(page.locator("#participant-status")).toContainText("3 Teilnehmer");
    expect(participantCalls).toBe(callsBefore + 1);
    const overlayDownload = page.waitForEvent("download");
    await page.locator("#export").click();
    const overlayExport = path.join(output, "observations-with-overlay.json");
    await (await overlayDownload).saveAs(overlayExport);
    const afterOverlay = JSON.parse(fs.readFileSync(overlayExport));
    expect(Object.keys(afterOverlay).sort()).toEqual(["cursor", "notices", "observations"]);
    expect(afterOverlay.observations.some(row => row.number === "300")).toBe(true);
    expect(afterOverlay.observations.every(row => !("participant_name" in row))).toBe(true);
    expect(errors).toEqual([]);
    console.log("Browser monitor: lifecycle, export, desktop/mobile layout and participant overlay with refresh, persistence and outages OK");
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
