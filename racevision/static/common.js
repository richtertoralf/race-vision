"use strict";
// Shared helpers for the live monitor and the review pages. Plain script, no
// framework and no build step; loaded before the page script.

const $ = (id) => document.getElementById(id);

/** Create an element; text, parent and class names are optional. */
function el(tag, text, parent, className) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  if (className) node.className = className;
  if (parent) parent.append(node);
  return node;
}

/** GET without payload, POST JSON with payload; rejects with the server's error text. */
async function request(url, payload) {
  const options = payload === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  };
  const res = await fetch(url, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || res.statusText || String(res.status));
  return data;
}

function fmtTime(seconds) {
  if (!isFinite(seconds) || seconds < 0) return "--:--";
  const pad = (n) => String(n).padStart(2, "0");
  const s = Math.floor(seconds % 60), m = Math.floor(seconds / 60) % 60, h = Math.floor(seconds / 3600);
  return h > 0 ? `${h}:${pad(m)}:${pad(s)}` : `${pad(m)}:${pad(s)}`;
}

/** Share of value in total as a CSS percentage, clamped to 0..100 %. */
function pct(value, total) {
  return Math.max(0, Math.min(100, (value / total) * 100)) + "%";
}

/** Append a label and, if given, its keyboard key. */
function withKey(node, text, key) {
  node.append(text);
  if (!key) return;
  node.append(" ", el("kbd", key));
}

/** True when a page shortcut must not fire: typing in a field or a modifier is held. */
function ignoreKey(event, allowShift = false) {
  const t = event.target;
  if (t instanceof HTMLElement && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.isContentEditable)) return true;
  return event.ctrlKey || event.metaKey || event.altKey || (!allowShift && event.shiftKey);
}
