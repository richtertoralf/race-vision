"use strict";
/* Shared frame of the judgement page. One page serves two kinds of human
   judgement on a fixed list of items: BIB boxes on crops (/annotate, mode
   script annotate.js) and the blinded track questions (/holdout-review, mode
   script holdout_review.js). The frame owns the item list, position, pager,
   jump, note field and arrow keys; the mode renders and saves an item.

   A mode calls startJudge({ name, title, load(), show(), isOpen(item),
   allDone, nextOpenLabel, hint, jumpHint, findKey(text), onKey(key),
   allowShift, saveNote(), clear() }). */

const judge = { items: [], index: 0, mode: null };

function current() {
  return judge.items[judge.index] || null;
}

function goTo(index) {
  if (index < 0 || index >= judge.items.length) return;
  judge.index = index;
  judge.mode.show();
}

function nextOpen() {
  const n = judge.items.length;
  for (let step = 1; step <= n; step++) {
    const i = (judge.index + step) % n;
    if (judge.mode.isOpen(judge.items[i])) return goTo(i);
  }
  alert(judge.mode.allDone);
}

/** A plain number is the position shown to the user (1-based); other text is a mode key. */
function jumpTo(text) {
  const value = text.trim();
  const index = /^\d+$/.test(value) ? Number(value) - 1 : (judge.mode.findKey ? judge.mode.findKey(value) : -1);
  if (index < 0 || index >= judge.items.length) {
    alert("Nicht in der Liste gefunden: " + value);
    return;
  }
  goTo(index);
}

function startJudge(mode) {
  judge.mode = mode;
  document.title = mode.title + " – race-vision review";
  $("judge-title").textContent = mode.title;
  for (const node of document.querySelectorAll("[data-mode]")) {
    if (node.dataset.mode === mode.name) node.hidden = false;
  }
  $("judge-side").classList.toggle("single", mode.name !== "annotate");
  $("judge-jump-hint").textContent = mode.jumpHint || "";
  $("judge-next-open").textContent = mode.nextOpenLabel;
  if (mode.hint) $("shortcut-hint").textContent = mode.hint;
  $("judge-prev").addEventListener("click", () => goTo(judge.index - 1));
  $("judge-next").addEventListener("click", () => goTo(judge.index + 1));
  $("judge-next-open").addEventListener("click", nextOpen);
  $("judge-clear").addEventListener("click", () => mode.clear && mode.clear());
  $("judge-jump-go").addEventListener("click", () => jumpTo($("judge-jump").value));
  $("judge-jump").addEventListener("keydown", (event) => {
    if (event.key === "Enter") { event.preventDefault(); jumpTo($("judge-jump").value); }
  });
  $("judge-note").addEventListener("change", () => mode.saveNote());
  document.addEventListener("keydown", (event) => {
    if (ignoreKey(event, mode.allowShift)) return;
    if (event.shiftKey && event.key !== "?") return;
    const key = event.key.toLowerCase();
    const handled = key === "arrowright" ? (goTo(judge.index + 1), true)
      : key === "arrowleft" ? (goTo(judge.index - 1), true)
      : current() && mode.onKey ? mode.onKey(key) : false;
    if (handled) {
      event.preventDefault();
      // A focused button or fold would otherwise also react to Space.
      if (document.activeElement && document.activeElement !== document.body) document.activeElement.blur();
    }
  });
  mode.load();
}

// The mode script follows the route; both share the functions above.
(() => {
  const script = document.createElement("script");
  script.src = location.pathname.startsWith("/holdout-review") ? "/static/holdout_review.js" : "/static/annotate.js";
  document.body.append(script);
})();
