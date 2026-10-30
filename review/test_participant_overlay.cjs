"use strict";

// Offline browser-script tests; no DOM package, server, camera or network required.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const source = fs.readFileSync(path.join(__dirname, "../racevision/static/monitor.js"), "utf8");
const STORAGE = "racevision.participant-overlay.v1";
const endpoint = "https://participants.example.test/list";
const settings = (extra = {}) => ({ enabled: true, auto: true, profile: "sparkassenlaufcup2026", url: endpoint, ...extra });
const flush = async () => { for (let n = 0; n < 20; n++) await Promise.resolve(); };

function browser(saved = null) {
  let now = Date.parse("2026-10-25T10:00:00Z"), timerId = 0;
  const timers = new Map(), elements = new Map(), listeners = new Map(), storage = new Map();
  const requests = [], responses = [];
  if (saved !== null) storage.set(STORAGE, typeof saved === "string" ? saved : JSON.stringify(saved));
  const element = id => {
    if (!elements.has(id)) elements.set(id, { hidden: true, textContent: "", value: "", checked: false,
      disabled: false, children: [], listeners: new Map(), appendChild(child) { this.children.push(child); },
      addEventListener(type, callback) { this.listeners.set(type, callback); },
      replaceChildren(...children) { this.children = children; }, removeAttribute() {} });
    return elements.get(id);
  };
  const clock = (callback, delay, repeat = false) => {
    const id = ++timerId; timers.set(id, { callback, due: now + delay, repeat: repeat ? delay : 0 }); return id;
  };
  const context = vm.createContext({
    document: { getElementById: element, createElement: () => element(Symbol()), createDocumentFragment: () => element(Symbol()) },
    window: { addEventListener: (type, callback) => listeners.set(type, callback) },
    localStorage: { getItem: key => storage.get(key) ?? null, setItem: (key, value) => storage.set(key, value) },
    URL, AbortController, Blob, TypeError, console,
    Date: class extends Date { constructor(...args) { super(...(args.length ? args : [now])); } static now() { return now; } },
    setTimeout: (callback, delay) => clock(callback, delay), clearTimeout: id => timers.delete(id),
    setInterval: (callback, delay) => clock(callback, delay, true), clearInterval: id => timers.delete(id),
    fetch: (url, options) => {
      // Hold the original live poll independently of participant requests.
      if (url.startsWith("/")) return new Promise(() => {});
      requests.push({ url, options });
      const response = responses.shift();
      if (typeof response === "function") return response(options);
      if (response instanceof Error) return Promise.reject(response);
      return Promise.resolve({ ok: true, json: async () => response ?? [] });
    }
  });
  vm.runInContext(source, context);
  const run = code => vm.runInContext(code, context);
  const change = (id, property, value) => { element(id)[property] = value; element(id).listeners.get("change")(); };
  const advance = async milliseconds => {
    const end = now + milliseconds;
    while (true) {
      const next = [...timers].filter(([, timer]) => timer.due <= end).sort((a, b) => a[1].due - b[1].due)[0];
      if (!next) break;
      const [id, timer] = next;
      now = timer.due;
      if (timer.repeat) timer.due += timer.repeat; else timers.delete(id);
      timer.callback(); await flush();
    }
    now = end; await flush();
  };
  const reading = (number, extra = {}) => ({ sequence: 1, type: "bib_reading", number, run_id: "r1", track_id: 1,
    recorded_at: new Date(now).toISOString(), ...extra });
  const show = event => { context.testEvent = event; run('showParticipant(testEvent, "epoch1")'); };
  return { run, context, element, change, advance, reading, show, storage, responses, requests, listeners, timers };
}

test("disabled by default, automatic refresh selected, no participant request", async () => {
  const b = browser(); await flush();
  assert.equal(b.element("participant-enabled").checked, false);
  assert.equal(b.element("participant-auto").checked, true);
  assert.equal(b.element("participant-refresh").disabled, true);
  assert.equal(b.requests.length, 0);
  assert.match(b.element("participant-status").textContent, /0 Teilnehmer/);
});

test("sparkassenlaufcup2026 parses the verified response shape and keeps bibs exact", () => {
  const b = browser();
  b.context.payload = [
    { ID: 7, Bib: 300, FirstName: "Sophia", LastName: "Adlung", Contest: "1 km" },
    { ID: 415, Bib: 303, FirstName: "Johannes", LastName: "Bräuer", "AgeGroup.Name": "M8" },
    { Bib: "00300", FirstName: "  Synthetic  ", LastName: " Runner " },
    { Bib: "0", FirstName: "", LastName: "" }
  ];
  const before = JSON.stringify(b.context.payload);
  const names = b.run("PARTICIPANT_PROFILES.sparkassenlaufcup2026.parse(payload)");
  assert.equal(names.size, 4);
  assert.equal(names.get("300"), "Sophia Adlung");
  assert.equal(names.get("303"), "Johannes Bräuer");
  assert.equal(names.get("00300"), "Synthetic Runner");
  assert.equal(names.get("0"), "");
  assert.equal(JSON.stringify(b.context.payload), before);
});

test("incompatible payloads and ambiguous duplicate bibs are rejected", () => {
  const b = browser();
  const row = { Bib: 300, FirstName: "Test", LastName: "Runner" };
  for (const payload of [null, {}, { data: [row] }, [[300, "Test Runner"]], [null],
    [{ Bib: 300, Name: "Test Runner" }], [{ ...row, Bib: -1 }], [{ ...row, Bib: 3.5 }],
    [{ ...row, Bib: "" }], [{ ...row, Bib: "3e2" }], [{ ...row, FirstName: null }],
    [row, { ...row, LastName: "Other" }]]) {
    b.context.payload = payload;
    assert.throws(() => b.run("PARTICIPANT_PROFILES.sparkassenlaufcup2026.parse(payload)"));
  }
  b.context.payload = [row, { ...row, Bib: "300" }];
  assert.equal(b.run("PARTICIPANT_PROFILES.sparkassenlaufcup2026.parse(payload).size"), 1);
});

test("enabling loads immediately, settings persist, reload loads immediately", async () => {
  const b = browser(); b.responses.push([{ Bib: "300", FirstName: "Test Runner", LastName: "" }]);
  b.change("participant-url", "value", endpoint);
  b.change("participant-enabled", "checked", true); await flush();
  assert.equal(b.requests.length, 1);
  assert.equal(b.requests[0].options.mode, "cors");
  assert.equal(b.requests[0].options.credentials, "omit");
  assert.match(b.element("participant-status").textContent, /1 Teilnehmer.*Letzte Aktualisierung/);
  const next = browser(b.storage.get(STORAGE)); await flush();
  assert.equal(next.element("participant-enabled").checked, true);
  assert.equal(next.element("participant-url").value, endpoint);
  assert.equal(next.requests.length, 1);
});

test("five minute refresh includes late registrations, changes and removals", async () => {
  const b = browser(settings()); await flush();
  b.responses.push([{ Bib: "300", FirstName: "New Runner", LastName: "" }, { Bib: "301", FirstName: "Late Entry", LastName: "" }]);
  await b.advance(299999); assert.equal(b.requests.length, 1);
  await b.advance(1); assert.equal(b.requests.length, 2);
  assert.equal(b.run('participantOverlay.names.get("301")'), "Late Entry");
  b.responses.push([{ Bib: "300", FirstName: "Changed Name", LastName: "" }]);
  await b.advance(300000);
  assert.equal(b.run('participantOverlay.names.get("300")'), "Changed Name");
  assert.equal(b.run('participantOverlay.names.has("301")'), false);
});

test("failed refresh retains the last successful list and timestamp, then recovers", async () => {
  const b = browser(settings()); await flush();
  b.responses.push([{ Bib: "300", FirstName: "Test Runner", LastName: "" }]);
  await b.run("refreshParticipants()"); const updated = b.run("participantOverlay.updatedAt");
  b.responses.push(new TypeError("Failed to fetch"));
  await b.advance(300000);
  assert.equal(b.run('participantOverlay.names.get("300")'), "Test Runner");
  assert.equal(b.run("participantOverlay.updatedAt"), updated);
  assert.match(b.element("participant-status").textContent, /CORS.*Letzte erfolgreiche Liste/);
  b.responses.push([]); await b.run("refreshParticipants()");
  assert.equal(b.run("participantOverlay.names.size"), 0);
  assert.equal(b.run("participantOverlay.error"), "");
});

test("HTTP errors, malformed JSON and parser errors preserve previous names", async () => {
  const b = browser(settings()); await flush();
  b.responses.push([{ Bib: "300", FirstName: "Keep Me", LastName: "" }]); await b.run("refreshParticipants()");
  for (const response of [() => ({ ok: false, status: 503 }),
    () => ({ ok: true, json: async () => { throw new SyntaxError("Invalid JSON"); } }),
    () => ({ ok: true, json: async () => ({ unexpected: [] }) })]) {
    b.responses.push(response); await b.run("refreshParticipants()");
    assert.equal(b.run('participantOverlay.names.get("300")'), "Keep Me");
    assert.match(b.element("participant-status").textContent, /Aktualisierung fehlgeschlagen/);
  }
});

test("manual requests coalesce and disabling aborts, stops interval and hides overlay", async () => {
  const b = browser(settings()); await flush();
  let resolve;
  b.responses.push(() => new Promise(done => { resolve = done; }));
  b.run("refreshParticipants()"); b.run("refreshParticipants()");
  assert.equal(b.requests.length, 2);
  assert.equal(b.element("participant-refresh").disabled, true);
  b.change("participant-enabled", "checked", false);
  assert.equal(b.requests.at(-1).options.signal.aborted, true);
  assert.equal(b.run("participantOverlay.refreshTimer"), null);
  assert.equal(b.element("participant-overlay").hidden, true);
  resolve({ ok: true, json: async () => ([{ Bib: "999", FirstName: "Stale", LastName: "" }]) }); await flush();
  assert.equal(b.run('participantOverlay.names.has("999")'), false);
  await b.advance(600000); assert.equal(b.requests.length, 2);
  b.responses.push([{ Bib: "300", FirstName: "Back Again", LastName: "" }]);
  b.change("participant-enabled", "checked", true); await flush();
  assert.equal(b.requests.length, 3);
  assert.equal(b.run('participantOverlay.names.get("300")'), "Back Again");
});

test("automatic refresh can be disabled independently of manual refresh", async () => {
  const b = browser(settings()); await flush();
  b.change("participant-auto", "checked", false);
  await b.advance(600000); assert.equal(b.requests.length, 1);
  b.element("participant-refresh").listeners.get("click")(); await flush();
  assert.equal(b.requests.length, 2);
  assert.equal(JSON.parse(b.storage.get(STORAGE)).auto, false);
});

test("changing source cancels old response and clears names of the previous race", async () => {
  const b = browser(settings()); await flush();
  b.responses.push([{ Bib: "300", FirstName: "Previous Race", LastName: "" }]); await b.run("refreshParticipants()");
  let resolve;
  b.responses.push(() => new Promise(done => { resolve = done; })); b.run("refreshParticipants()");
  const oldRequest = b.requests.at(-1);
  b.responses.push([{ Bib: "301", FirstName: "Next Race", LastName: "" }]);
  b.change("participant-url", "value", "https://participants.example.test/next"); await flush();
  resolve({ ok: true, json: async () => ([{ Bib: "300", FirstName: "Obsolete", LastName: "" }]) }); await flush();
  assert.equal(oldRequest.options.signal.aborted, true);
  assert.equal(b.run('participantOverlay.names.has("300")'), false);
  assert.equal(b.run('participantOverlay.names.get("301")'), "Next Race");
});

test("another profile can provide its own URL and completely different parser", async () => {
  const b = browser(settings()); await flush();
  b.run('PARTICIPANT_PROFILES.nextRace = { url: "https://next.example.test/start", parse: data => new Map(data.entries.map(row => [row.code, row.label])) }');
  b.responses.push({ entries: [{ code: "300", label: "Next Profile" }] });
  b.change("participant-profile", "value", "nextRace"); await flush();
  assert.equal(b.element("participant-url").value, "https://next.example.test/start");
  assert.equal(b.requests.at(-1).url, "https://next.example.test/start");
  assert.equal(b.run('participantOverlay.names.get("300")'), "Next Profile");
  assert.equal(JSON.parse(b.storage.get(STORAGE)).profile, "nextRace");
});

test("known and unknown bibs display as text for three seconds; duplicate readings do not extend", async () => {
  const b = browser(settings()); await flush(); b.element("frame").hidden = false;
  b.responses.push([{ Bib: "300", FirstName: "<img src=x onerror=alert(1)>", LastName: "" }]); await b.run("refreshParticipants()");
  b.show(b.reading("300"));
  assert.equal(b.element("participant-bib").textContent, "300");
  assert.equal(b.element("participant-name").textContent, " | <img src=x onerror=alert(1)>");
  assert.equal(b.element("participant-overlay").hidden, false);
  await b.advance(2000); b.show(b.reading("300"));
  await b.advance(999); assert.equal(b.element("participant-overlay").hidden, false);
  await b.advance(1); assert.equal(b.element("participant-overlay").hidden, true);
  b.show(b.reading("999"));
  assert.equal(b.element("participant-bib").textContent, "999");
  assert.equal(b.element("participant-name").textContent, "");
  await b.advance(3000); assert.equal(b.element("participant-overlay").hidden, true);
});

test("late registration is displayed on the next observation, including during an API outage", async () => {
  const b = browser(settings()); await flush(); b.element("frame").hidden = false;
  b.show(b.reading("300")); assert.equal(b.element("participant-name").textContent, "");
  b.responses.push([{ Bib: 300, FirstName: "Sophia", LastName: "Adlung" }]);
  await b.advance(300000);
  b.show(b.reading("300", { track_id: 2 }));
  assert.equal(b.element("participant-name").textContent, " | Sophia Adlung");
  b.responses.push(new TypeError("Offline")); await b.run("refreshParticipants()");
  b.show(b.reading("300", { track_id: 3 }));
  assert.equal(b.element("participant-name").textContent, " | Sophia Adlung");
  assert.equal(b.element("participant-overlay").hidden, false);
});

test("new observations replace the previous overlay and restart its display timer", async () => {
  const b = browser(settings()); await flush(); b.element("frame").hidden = false;
  b.show(b.reading("300")); await b.advance(2000);
  b.show(b.reading("301")); await b.advance(1000);
  assert.equal(b.element("participant-bib").textContent, "301");
  assert.equal(b.element("participant-overlay").hidden, false);
  await b.advance(2000); assert.equal(b.element("participant-overlay").hidden, true);
  b.show(b.reading("301", { track_id: 2 }));
  assert.equal(b.element("participant-overlay").hidden, false);
});

test("disabled module, retained history and absent stream produce no overlay", async () => {
  const b = browser(settings()); await flush();
  b.show(b.reading("300")); assert.equal(b.element("participant-overlay").hidden, true);
  b.element("frame").hidden = false;
  b.show(b.reading("301", { recorded_at: "2026-10-24T00:00:00Z" }));
  assert.equal(b.element("participant-overlay").hidden, true);
  b.change("participant-enabled", "checked", false);
  b.show(b.reading("302")); assert.equal(b.element("participant-overlay").hidden, true);
});

test("a reading skipped without an image does not suppress the next visible reading", async () => {
  const b = browser(settings()); await flush();
  b.show(b.reading("300"));
  assert.equal(b.element("participant-overlay").hidden, true);
  b.element("frame").hidden = false;
  b.show(b.reading("300"));
  assert.equal(b.element("participant-overlay").hidden, false);
});

test("both tracking lifecycles allow readings, while BIB votes and plausibility do not repeat them", async () => {
  const b = browser(settings()); await flush(); b.element("frame").hidden = false;
  for (const [track_id, lifecycle] of [[1, "provisional"], [2, "confirmed"]]) {
    b.show({ type: "track_started", track_id, lifecycle });
    b.show(b.reading("300", { track_id }));
    assert.equal(b.element("participant-overlay").hidden, false);
    await b.advance(3000);
    b.show({ ...b.reading("300", { track_id }), type: "bib_candidates_changed", leader: "300", status: "plausible" });
    b.show({ ...b.reading("300", { track_id }), type: "bib_plausible", bib: "300" });
    assert.equal(b.element("participant-overlay").hidden, true);
  }
});

test("existing event cursor and history receive unmodified bibs; duplicate packets are ignored", async () => {
  const b = browser(settings()); await flush(); b.element("frame").hidden = false;
  const packet = { epoch: "epoch1", events: [b.reading("999")], oldest_sequence: 1, next: "epoch1:1" };
  const original = JSON.stringify(packet); b.context.packet = packet;
  b.run("accept(packet)"); b.run("accept(packet)");
  assert.equal(JSON.stringify(packet), original);
  assert.equal(b.run("state.history.length"), 1);
  assert.equal(b.run("state.history[0].number"), "999");
  assert.equal(b.run("state.cursor"), "epoch1:1");
  b.run('hideImage("Warte auf Stream")');
  assert.equal(b.element("participant-overlay").hidden, true);
});

test("observations from another run never appear over the current image", async () => {
  const b = browser(settings()); await flush(); b.element("frame").hidden = false;
  b.run('state.latest = { source: { run_id: "current" } }');
  b.show(b.reading("300")); assert.equal(b.element("participant-overlay").hidden, true);
  b.show(b.reading("301", { run_id: "current" }));
  assert.equal(b.element("participant-overlay").hidden, false);
});

test("invalid URL and blocked or corrupt localStorage never break the monitor", async () => {
  const b = browser("not JSON"); await flush();
  assert.equal(b.element("participant-enabled").checked, false);
  b.change("participant-url", "value", "javascript:alert(1)");
  b.run('localStorage.setItem = () => { throw new Error("Blocked"); }');
  b.change("participant-enabled", "checked", true); await flush();
  assert.equal(b.requests.length, 0);
  assert.match(b.element("participant-status").textContent, /gültige HTTP.*nicht gespeichert/);
});

test("pagehide cleans up and back-forward cache restore reloads the enabled list", async () => {
  const b = browser(settings()); await flush();
  b.listeners.get("pagehide")();
  assert.equal(b.run("participantOverlay.refreshTimer"), null);
  assert.equal(b.run("participantOverlay.request"), null);
  b.listeners.get("pageshow")({ persisted: true }); await flush();
  assert.equal(b.requests.length, 2);
  assert.notEqual(b.run("participantOverlay.refreshTimer"), null);
});

test("a hanging request times out and a later manual refresh recovers", async () => {
  const b = browser(settings()); await flush();
  b.responses.push(options => new Promise((resolve, reject) => options.signal.addEventListener("abort", () => {
    const error = new Error("Aborted"); error.name = "AbortError"; reject(error);
  })));
  b.run("refreshParticipants()"); await b.advance(15000);
  assert.match(b.element("participant-status").textContent, /Zeitüberschreitung/);
  assert.equal(b.element("participant-refresh").disabled, false);
  b.responses.push([{ Bib: "300", FirstName: "Recovered", LastName: "" }]); await b.run("refreshParticipants()");
  assert.equal(b.run('participantOverlay.names.get("300")'), "Recovered");
});
