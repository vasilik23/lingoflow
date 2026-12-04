const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const code = fs.readFileSync(path.join(__dirname, "learning/static/polskiflow/spanish-mission.js"), "utf8");

const target = (props = {}) => ({
  ...props, events: {}, attrs: {},
  addEventListener(name, fn) { this.events[name] = fn; },
  setAttribute(name, value) { this.attrs[name] = value; },
  dispatch(name) { this.events[name]?.(); },
});
const buttons = ["normal", "slow"].map(speed => target({dataset: {spanishSrc: `/${speed}.mp3`}}));
const controls = {hidden: true, querySelectorAll: () => buttons};
const status = {textContent: ""};
const calls = [];
let rejectNext;
const player = target({
  paused: true, error: null,
  pause() { this.paused = true; this.dispatch("pause"); },
  play() {
    this.paused = false;
    calls.push(["play", this.src]);
    if (rejectNext) {
      rejectNext = false;
      return Promise.reject(Error("media failed"));
    }
    this.dispatch("playing");
    return Promise.resolve();
  },
});
const disclosure = target({open: true});
const block = {
  closest(selector) { return selector === "details" ? disclosure : null; },
  dataset: {unavailable: "retry"},
  querySelector(name) {
    return {
      "[data-spanish-audio-controls]": controls,
      "[data-spanish-audio-status]": status,
      "[data-spanish-player]": player,
    }[name];
  },
};
const window = target({PolskiFlowAudioSession: {prepare(audio) { calls.push(["prepare", audio.src]); }}});
vm.runInNewContext(code, {
  window,
  document: {querySelectorAll: name => name === "[data-spanish-audio]" ? [block] : []},
});
(async () => {
  assert.equal(controls.hidden, false);
  buttons[0].dispatch("click");
  assert.deepEqual(calls, [["prepare", "/normal.mp3"], ["play", "/normal.mp3"]]);
  assert.equal(buttons[0].attrs["aria-pressed"], "true");
  buttons[1].dispatch("click");
  assert.deepEqual(calls.slice(-2), [["prepare", "/slow.mp3"], ["play", "/slow.mp3"]]);
  assert.equal(buttons[0].attrs["aria-pressed"], "false");
  assert.equal(buttons[1].attrs["aria-pressed"], "true");
  buttons[1].dispatch("click");
  assert.equal(player.paused, true);
  assert.equal(buttons[1].attrs["aria-pressed"], "false");
  rejectNext = true;
  buttons[0].dispatch("click");
  await Promise.resolve();
  assert.equal(status.textContent, "retry");
  assert.equal(player.paused, true);
  buttons[0].dispatch("click");
  assert.equal(status.textContent, "");
  disclosure.open = false;
  disclosure.dispatch("toggle");
  assert.equal(player.paused, true);
  assert.equal(buttons[0].attrs["aria-pressed"], "false");
  disclosure.open = true;
  buttons[0].dispatch("click");
  window.dispatch("pagehide");
  assert.equal(player.paused, true);
  assert.equal(buttons[0].attrs["aria-pressed"], "false");
})().catch(err => { console.error(err); process.exitCode = 1; });
