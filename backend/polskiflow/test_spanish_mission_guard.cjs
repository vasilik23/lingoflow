const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const code = fs.readFileSync(path.join(__dirname, "learning/static/polskiflow/spanish-mission.js"), "utf8");

const target = (props = {}) => ({
  ...props,
  events: {},
  addEventListener(name, fn) {
    (this.events[name] ||= []).push(fn);
  },
  dispatch(name, event = {}) {
    for (const fn of this.events[name] || []) fn(event);
  },
});

const store = new Map();
let focused = 0;
const draft = target({
  value: "",
  dataset: { spanishDraft: "lingoflow.es.owner.cafe" },
  focus() { focused++; },
});
const notice = { hidden: true, textContent: "", dataset: {} };
const receipt = "a".repeat(32);
const field = { value: "" };
const button = { textContent: "Finish lesson" };
const form = target({
  dataset: { emptyNotice: "Box is empty", finishAnyway: "Finish without writing", offlineNotice: "You're offline" },
  querySelector(selector) {
    return {
      "[data-spanish-finish-notice]": notice,
      'button[type="submit"]': button,
      '[name="finish_receipt"]': field,
    }[selector] || null;
  },
});

const listeners = {};
const window = {
  navigator: { onLine: true },
  addEventListener(name, callback) { listeners[name] = callback; },
  crypto: { randomUUID: () => receipt },
  sessionStorage: {
    getItem: (k) => store.has(k) ? store.get(k) : null,
    setItem: (k, v) => store.set(k, v),
    removeItem: (k) => store.delete(k),
  },
};

vm.runInNewContext(code, {
  window,
  document: {
    querySelector: (sel) => sel === "[data-spanish-draft]" ? draft : null,
    querySelectorAll: (sel) => ({
      "[data-spanish-draft]": [draft],
      "[data-spanish-finish-form]": [form],
    }[sel] || []),
  },
});

// 1. First submit on empty draft is intercepted with status notice & focus.
let prevented = false;
form.dispatch("submit", { preventDefault() { prevented = true; } });
assert.equal(prevented, true);
assert.equal(notice.hidden, false);
assert.equal(notice.textContent, "Box is empty");
assert.equal(button.textContent, "Finish without writing");
assert.equal(focused, 1);

// 2. Typing clears the warning and restores the original button text.
draft.value = "Un te, por favor.";
draft.dispatch("input");
assert.equal(notice.hidden, true);
assert.equal(notice.textContent, "");
assert.equal(button.textContent, "Finish lesson");
assert.equal(store.get("lingoflow.es.owner.cafe"), "Un te, por favor.");

// An offline tap stays on the draft and must not issue a completion receipt.
window.navigator.onLine = false;
prevented = false;
form.dispatch("submit", { preventDefault() { prevented = true; } });
assert.equal(prevented, true);
assert.equal(notice.textContent, "You're offline");
assert.equal(field.value, "");
assert.equal(store.has(draft.dataset.spanishDraft + ".finish"), false);
assert.equal(draft.value, "Un te, por favor.");
window.navigator.onLine = true;
listeners.online();
assert.equal(notice.hidden, true);
assert.equal(notice.textContent, "");

// 3. Submitting with text passes through cleanly.
prevented = false;
form.dispatch("submit", { preventDefault() { prevented = true; } });
assert.equal(prevented, false);

// 4. Clearing text re-arms the guard, and a second submit lets learner skip.
draft.value = "   ";
draft.dispatch("input");
prevented = false;
form.dispatch("submit", { preventDefault() { prevented = true; } });
assert.equal(prevented, true);
assert.equal(notice.hidden, false);
prevented = false;
form.dispatch("submit", { preventDefault() { prevented = true; } });
assert.equal(prevented, false);

const key = draft.dataset.spanishDraft;
assert.equal(field.value, receipt);
assert.equal(store.get(key + ".finish"), receipt);
const marker = { dataset: { spanishFinishDraft: key } };
const renderDone = (hash) => vm.runInNewContext(code, {
  window: {
    ...window,
    location: { pathname: "/lesson/", search: "?phase=done", hash },
    history: { replaceState() {} },
  },
  document: {
    querySelectorAll: (selector) => selector === "[data-spanish-finish-draft]" ? [marker] : [],
  },
});
renderDone("");
assert.equal(store.get(key), "   ");
renderDone("#finished-" + "b".repeat(32));
assert.equal(store.get(key), "   ");
renderDone("#finished-" + receipt);
assert.equal(store.has(key), false);
assert.equal(store.has(key + ".finish"), false);

draft.value = "Otro borrador.";
draft.dispatch("input");
renderDone("#finished-" + receipt);
assert.equal(store.get(key), "Otro borrador.");


function draftFixture(sessionStorage) {
  const box = target({ value: "", dataset: { spanishDraft: key } });
  const state = { dataset: { savedLabel: "Saved", unavailableLabel: "Copy your answer" } };
  vm.runInNewContext(code, {
    window: { sessionStorage },
    document: {
      querySelector: (sel) => sel === "[data-spanish-draft-status]" ? state : null,
      querySelectorAll: (sel) => sel === "[data-spanish-draft]" ? [box] : [],
    },
  });
  return { box, state };
}
const restored = draftFixture(window.sessionStorage);
assert.equal(restored.box.value, "Otro borrador.");
assert.equal(restored.state.textContent, "Saved");
const blocked = draftFixture({ getItem() { return null; }, removeItem() {}, setItem() { throw Error("blocked"); } });
blocked.box.value = "Mi respuesta";
blocked.box.dispatch("input");
assert.equal(blocked.box.value, "Mi respuesta");
assert.equal(blocked.state.textContent, "Copy your answer");
const missing = draftFixture(null);
missing.box.value = "Otro texto";
missing.box.dispatch("input");
assert.equal(missing.state.textContent, "Copy your answer");
