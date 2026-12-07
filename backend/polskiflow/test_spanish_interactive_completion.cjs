const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const staticDir = path.join(__dirname, "learning/static/polskiflow");
const builderCode = fs.readFileSync(path.join(staticDir, "spanish-phrase-builder.js"), "utf8");
const gapCode = fs.readFileSync(path.join(staticDir, "spanish-listening-gap.js"), "utf8");
const roleplayCode = fs.readFileSync(path.join(staticDir, "spanish-roleplay.js"), "utf8");

function makeEventTarget(extra = {}) {
  return {
    events: {},
    attributes: {},
    dataset: {},
    addEventListener(name, fn) {
      (this.events[name] ||= []).push(fn);
    },
    dispatch(name, event = {}) {
      for (const fn of this.events[name] || []) fn(event);
    },
    setAttribute(name, val) {
      this.attributes[name] = String(val);
    },
    focus() {},
    ...extra,
  };
}

// 1. Phrase builder retries after a failed POST and deduplicates pending and saved completions.
testPhraseBuilder();
async function testPhraseBuilder() {
  const calls = [];
  const selected = { children: [], append(el) { el.parentElement = selected; this.children.push(el); } };
  const choices = {
    children: [],
    insertBefore(el) { el.parentElement = choices; },
    querySelectorAll() { return parts; },
  };
  const parts = [
    makeEventTarget({ dataset: { phrasePart: "1" }, parentElement: choices }),
    makeEventTarget({ dataset: { phrasePart: "0" }, parentElement: choices }),
  ];
  const check = makeEventTarget({ disabled: true });
  const reset = makeEventTarget({ disabled: true });
  const status = makeEventTarget({ textContent: "" });
  const root = makeEventTarget({
    hidden: true,
    dataset: {
      completeUrl: "/practice/es/interactive/cafe/phrase_builder/complete/",
      phraseCorrect: "Correct!",
      phraseWrong: "Wrong!",
    },
    querySelector(sel) {
      return {
        "[data-phrase-choices]": choices,
        "[data-phrase-selected]": selected,
        "[data-phrase-check]": check,
        "[data-phrase-reset]": reset,
        "[data-phrase-status]": status,
      }[sel] || null;
    },
  });

  vm.runInNewContext(builderCode, {
    fetch(url, opts) {
      calls.push({ url, opts });
      if (calls.length === 1) return Promise.reject(new Error("offline"));
      return Promise.resolve({ ok: calls.length > 2 });
    },
    document: {
      cookie: "csrftoken=cookie-token-123",
      querySelector: () => null,
      querySelectorAll: (sel) => (sel === "[data-phrase-builder]" ? [root] : []),
    },
  });

  // Wrong order first: part 1 then part 0.
  parts[0].dispatch("click");
  parts[1].dispatch("click");
  check.dispatch("click");
  assert.equal(status.dataset.result, "wrong");
  assert.equal(calls.length, 0);

  // Reset and pick right order: part 0 (parts[1]) then part 1 (parts[0]).
  selected.children = [];
  reset.dispatch("click");
  parts[1].dispatch("click");
  parts[0].dispatch("click");
  check.dispatch("click");
  assert.equal(status.dataset.result, "correct");
  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, "/practice/es/interactive/cafe/phrase_builder/complete/");
  assert.equal(calls[0].opts.method, "POST");
  assert.equal(calls[0].opts.credentials, "same-origin");
  assert.equal(calls[0].opts.headers["X-CSRFToken"], "cookie-token-123");

  assert.equal(calls[0].opts.keepalive, true);
  check.dispatch("click");
  assert.equal(calls.length, 1);
  await new Promise(resolve => setImmediate(resolve));
  check.dispatch("click");
  assert.equal(calls.length, 2);
  await new Promise(resolve => setImmediate(resolve));
  check.dispatch("click");
  assert.equal(calls.length, 3);
  await new Promise(resolve => setImmediate(resolve));
  check.dispatch("click");
  assert.equal(calls.length, 3);
}

// 2. Listening gap fires POST on correct answer using hidden csrfmiddlewaretoken input, not on wrong.
{
  const calls = [];
  const wrongRadio = makeEventTarget({
    value: "0",
    checked: false,
    labels: [{ querySelector: () => ({ textContent: "caja" }) }],
  });
  const rightRadio = makeEventTarget({
    value: "1",
    checked: false,
    labels: [{ querySelector: () => ({ textContent: "bolsa" }) }],
  });
  const word = { textContent: "____" };
  const reader = { lang: "ru", textContent: "blank" };
  const check = makeEventTarget({ disabled: true });
  const status = makeEventTarget({ textContent: "" });
  const root = makeEventTarget({
    hidden: true,
    dataset: {
      completeUrl: "/practice/es/interactive/a2-yesterday/listening_gap/complete/",
      gapAnswer: "1",
      gapCorrect: "Right!",
      gapWrong: "Wrong!",
      gapBlank: "blank",
    },
    querySelector(sel) {
      return {
        "[data-gap-word]": word,
        "[data-gap-reader]": reader,
        "[data-gap-check]": check,
        "[data-gap-status]": status,
      }[sel] || null;
    },
    querySelectorAll(sel) {
      return sel === 'input[type="radio"]' ? [wrongRadio, rightRadio] : [];
    },
  });

  vm.runInNewContext(gapCode, {
    fetch(url, opts) {
      calls.push({ url, opts });
      throw new Error("sync failure");
    },
    document: {
      cookie: "",
      querySelector: (sel) => (sel === 'input[name="csrfmiddlewaretoken"]' ? { value: "input-csrf-456" } : null),
      querySelectorAll: (sel) => (sel === "[data-listening-gap]" ? [root] : []),
    },
  });

  wrongRadio.checked = true;
  wrongRadio.dispatch("change");
  check.dispatch("click");
  assert.equal(status.dataset.result, "wrong");
  assert.equal(calls.length, 0);

  wrongRadio.checked = false;
  rightRadio.checked = true;
  rightRadio.dispatch("change");
  check.dispatch("click");
  assert.equal(status.dataset.result, "correct");
  assert.equal(word.textContent, "bolsa");
  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, "/practice/es/interactive/a2-yesterday/listening_gap/complete/");
  assert.equal(calls[0].opts.headers["X-CSRFToken"], "input-csrf-456");
}

// 3. Roleplay fires POST only on 'success' ending, NOT on 'miss' ending.
{
  const calls = [];
  const choiceButtons = [];
  const flow = {
    nodes: {
      start: {
        line: "Hola",
        choices: [
          { label: "Miss reply", target: "miss_end" },
          { label: "Good reply", target: "ok_end" },
        ],
      },
      miss_end: { line: "Adiós", choices: [], result: "miss" },
      ok_end: { line: "Perfecto", choices: [], result: "success" },
    },
    results: { success: "Done!", miss: "Try again" },
  };
  const history = { items: [], append(el) { this.items.push(el); }, replaceChildren() { this.items = []; } };
  const replies = { hidden: false };
  const choices = {
    replaceChildren() { choiceButtons.length = 0; },
    append(btn) { choiceButtons.push(btn); },
  };
  const status = makeEventTarget({ textContent: "" });
  const restart = makeEventTarget({ hidden: true });
  const root = makeEventTarget({
    hidden: true,
    dataset: {
      completeUrl: "/practice/es/interactive/shopping/roleplay/complete/",
      roleplayYou: "You",
      roleplayPartner: "Partner",
    },
    querySelector(sel) {
      return {
        'script[type="application/json"]': { textContent: JSON.stringify(flow) },
        "[data-roleplay-turns]": history,
        "[data-roleplay-replies]": replies,
        "[data-roleplay-choices]": choices,
        "[data-roleplay-status]": status,
        "[data-roleplay-restart]": restart,
      }[sel] || null;
    },
  });

  vm.runInNewContext(roleplayCode, {
    fetch(url, opts) {
      calls.push({ url, opts });
      return Promise.resolve({ ok: true });
    },
    document: {
      cookie: "csrftoken=rp-token-789",
      createElement() {
        return makeEventTarget({ append() {} });
      },
      querySelector: () => null,
      querySelectorAll: (sel) => (sel === "[data-spanish-roleplay]" ? [root] : []),
    },
  });

  // Choose miss path first -> no POST.
  choiceButtons[0].dispatch("click");
  assert.equal(status.dataset.result, "wrong");
  assert.equal(calls.length, 0);

  // Restart and choose success path -> POST fires once.
  restart.dispatch("click");
  choiceButtons[1].dispatch("click");
  assert.equal(status.dataset.result, "correct");
  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, "/practice/es/interactive/shopping/roleplay/complete/");
  assert.equal(calls[0].opts.method, "POST");
  assert.equal(calls[0].opts.credentials, "same-origin");
  assert.equal(calls[0].opts.headers["X-CSRFToken"], "rp-token-789");
}
