const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const directory = path.join(__dirname, 'learning/static/polskiflow');
function catalog(lang) {
  const window = {};
  const context = {window, document: {documentElement: {lang}}};
  vm.runInNewContext(fs.readFileSync(path.join(directory, 'i18n-runtime-pl.js'), 'utf8'), context);
  vm.runInNewContext(fs.readFileSync(path.join(directory, 'i18n-runtime-en.js'), 'utf8'), context);
  vm.runInNewContext(fs.readFileSync(path.join(directory, 'i18n.js'), 'utf8'), context);
  return window.PolskiFlowI18n.t;
}
const pl = catalog('pl'), ru = catalog('ru');
assert.equal(pl`Слов: ${12} · ориентир ${50}–${80} · ${'minimum'}`, 'Słów: 12 · wskazówka 50–80 · minimum');
assert.equal(pl`Уникальный текст ${'<script>'}`, 'Уникальный текст <script>');
assert.equal(ru`Осталось ${3} минут.`, 'Осталось 3 минут.');
console.log('Polish and Russian browser catalogues and interpolation: PASS');

const en = catalog('en');
assert.equal(en`Слов: ${12} · ориентир ${50}–${80} · ${'minimum'}`, 'Words: 12 · target 50–80 · minimum');

// Exercise the actual compact runtime assets and dynamic manifest keys.
const dynamic = JSON.parse(fs.readFileSync(path.join(__dirname, 'localization/browser_messages.json'), 'utf8'));
for (const lang of ['pl', 'en']) {
  const name = lang === 'pl' ? 'Polish' : 'English';
  const runtimeWindow = {};
  const context = {window: runtimeWindow, document: {documentElement: {lang}}};
  vm.runInNewContext(fs.readFileSync(path.join(directory, `i18n-runtime-${lang}.js`), 'utf8'), context);
  vm.runInNewContext(fs.readFileSync(path.join(directory, 'i18n.js'), 'utf8'), context);
  const runtime = runtimeWindow[`PolskiFlow${name}Messages`];
  for (const key of dynamic) {
    assert.ok(runtime[key], `${lang}: missing dynamic key ${key}`);
    assert.equal(runtimeWindow.PolskiFlowI18n.t(key), runtime[key]);
  }
  const t = runtimeWindow.PolskiFlowI18n.t;
  assert.equal(t`Слов: ${12} · ориентир ${50}–${80} · ${'minimum'}`,
    lang === 'pl' ? 'Słów: 12 · wskazówka 50–80 · minimum' : 'Words: 12 · target 50–80 · minimum');
}
console.log('Runtime catalogues preserve dynamic messages: PASS');
