const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const template = fs.readFileSync(path.join(__dirname, "../templates/spanish_reading_detail.html"), "utf8");
const code = template.match(/<script>([\s\S]*?)<\/script>/)[1];

function element(extra = {}) {
  return {
    hidden: false, textContent: "", disabled: false, events: {}, attrs: {},
    addEventListener(name, fn) { this.events[name] = fn; },
    setAttribute(name, val) { this.attrs[name] = val; },
    getAttribute(name) { return this.attrs[name]; },
    fire(name) { this.events[name]?.(); },
    ...extra,
  };
}

function fixture({api = true, voices = [], inResult = false, failCancel = false, voiceLocale = "es-ES"} = {}) {
  const toggle = element();
  const label = element({textContent: "Listen"});
  const status = element({hidden: true});
  const group = element();
  const speeds = ["1", "0.85"].map(rate => element({attrs: {"data-es-speech-rate": rate}}));
  const controls = {
    "[data-es-speech-toggle]": toggle, "[data-es-speech-label]": label,
    "[data-es-speech-status]": status, ".spanish-reading-rate": group,
  };
  const reread = inResult ? element({open: false}) : null;
  const root = element({
    hidden: true,
    attrs: {"data-voice-locale": voiceLocale, "data-unavailable": "Audio unavailable", "data-stop-label": "Stop", "data-play-label": "Listen"},
    closest: () => reread, querySelector: k => controls[k], querySelectorAll: () => speeds,
  });
  const queued = [];
  let cancels = 0;
  let fail = false;
  const window = element();
  if (api) {
    window.SpeechSynthesisUtterance = function(text) { this.text = text; };
    window.speechSynthesis = {
      getVoices: () => voices,
      cancel() { cancels++; if (failCancel) throw Error("cancel"); },
      speak(u) { if (fail) throw Error("speak"); queued.push(u); },
    };
  }
  const textBox = {querySelectorAll: () => [{textContent: "Un texto"}, {textContent: "en español."}]};
  vm.runInNewContext(code, {window, document: {querySelector: s =>
    s === "[data-es-speech-player]" ? root : s === "[data-es-speech-text]" ? textBox : null}});
  return {toggle, label, status, group, speeds, reread, root, queued, window,
    fail: () => { fail = true; }, cancels: () => cancels};
}

const unsupported = fixture({api: false});
assert.equal(unsupported.root.hidden, false);
assert.equal(unsupported.toggle.hidden, true);
assert.equal(unsupported.group.hidden, true);
assert.equal(unsupported.status.textContent, "Audio unavailable");

const spanish = {lang: "es-ES"}, latinAmerican = {lang: "es-MX"}, english = {lang: "en-US"};
const regular = fixture({voices: [english, latinAmerican, spanish]});
regular.toggle.fire("click");
assert.equal(regular.queued[0].voice, spanish);
assert.equal(regular.queued[0].text, "Un texto en español.");
assert.equal(regular.queued[0].rate, 1);
assert.equal(regular.label.textContent, "Stop");
regular.toggle.fire("click");
assert.equal(regular.label.textContent, "Listen");
regular.queued[0].onerror(); // A cancelled utterance may emit a late event.
assert.equal(regular.status.hidden, true);
regular.speeds[1].fire("click");
regular.toggle.fire("click");
assert.equal(regular.queued[1].rate, 0.85);
regular.queued[1].onerror();
assert.equal(regular.label.textContent, "Listen");
assert.equal(regular.status.hidden, false);
assert.equal(regular.speeds[1].disabled, false);
regular.toggle.fire("click");
assert.equal(regular.status.hidden, true);
regular.queued[2].onend();
assert.equal(regular.label.textContent, "Listen");

const result = fixture({voices: [english, latinAmerican], inResult: true});
result.reread.open = true;
result.toggle.fire("click");
assert.equal(result.queued[0].voice, latinAmerican);
assert.equal(result.queued[0].lang, "es-MX");
result.reread.open = false;
result.reread.fire("toggle");
assert.equal(result.label.textContent, "Listen");
assert.equal(result.cancels(), 2);
result.reread.open = true;
result.speeds[1].fire("click");
result.toggle.fire("click");
assert.equal(result.queued[1].rate, 0.85);
result.window.fire("pagehide");
assert.equal(result.label.textContent, "Listen");

const fallback = fixture({failCancel: true});
fallback.toggle.fire("click");
assert.equal(fallback.queued[0].voice, undefined);
assert.equal(fallback.queued[0].lang, "es-ES");
fallback.toggle.fire("click");
fallback.fail();
fallback.toggle.fire("click");
assert.equal(fallback.label.textContent, "Listen");
assert.equal(fallback.status.hidden, false);
console.log("Spanish reader speech: voice selection, normal/slow, errors, stop, and reread passed");

const regional = fixture({voices: [english, spanish, latinAmerican], voiceLocale: "es-MX"});
regional.toggle.fire("click");
assert.equal(regional.queued[0].voice, latinAmerican);
const browserDefault = fixture({voices: [english], voiceLocale: "es-MX"});
browserDefault.toggle.fire("click");
assert.equal(browserDefault.queued[0].voice, undefined);
assert.equal(browserDefault.queued[0].lang, "es-MX");
