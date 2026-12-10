const assert = require('node:assert/strict');
const { join } = require('node:path');
const { test } = require('node:test');
const { harness, button, flush, text } = require('./component-harness.cjs');

const lib = name => join(__dirname, '../src/lib', name + '.ts');
const component = name => join(__dirname, '../src/components', name + '.tsx');

test('native UI follows Polish and English phone locales and keeps Russian support', () => {
  const messages = harness(lib('messages')).exports;
  for (const [locale, expected, tab] of [['pl-PL', 'pl', 'Dzisiaj'], ['en-GB', 'en', 'Today'], ['ru-RU', 'ru', 'Сегодня']]) {
    const labels = harness(lib('locale'), {
      './messages': messages,
      $globals: { Intl: { DateTimeFormat: () => ({ resolvedOptions: () => ({ locale }) }) } },
    }).exports;
    assert.equal(labels.uiLanguage(), expected);
    assert.equal(labels.t('Сегодня'), tab);
    assert.match(labels.format('Объём: {0} из {1} слов', 42, 75), /42.*75/);
  }
});

test('B1 shows five skills and routes to the selected native practice', () => {
  const ui = harness(component('ExamB1Screen'), { '../lib/api': {} });
  const opened = [];
  ui.render({ colors: {}, onOpen: item => opened.push(item) }, ui.exports.ExamB1Screen);
  for (const name of ['Аудирование', 'Чтение', 'Грамматика', 'Письмо', 'Говорение']) button(ui.tree, name).onPress();
  assert.deepEqual(opened, ['listening', 'reading', 'grammar', 'writing', 'interaction']);
});

test('Spanish catalogue renders all three formats and saves only a correct completed attempt', async () => {
  const common = { title: 'Café', lesson_id: 'cafe', level: 'A1', completed: false };
  const items = [
    { ...common, kind: 'phrase_builder', payload: { title: 'Builder', parts: [[1, 'favor'], [0, 'Por']] } },
    { ...common, kind: 'listening_gap', payload: { title: 'Listening', before: 'Por ', after: '.', choices: ['favor', 'nada'], answer_index: 0 } },
    { ...common, kind: 'roleplay', payload: { title: 'Dialogue', goal: 'Respond', flow: { nodes: { start: { line: 'Hola', choices: [{ label: 'Buenos días', target: 'done' }] }, done: { line: 'Gracias', choices: [], result: 'success' } }, results: { success: 'Great', miss: 'Try again' } } } },
  ];
  const saved = [];
  const ui = harness(component('SpanishInteractiveScreen'), {
    '../lib/api': { loadSpanishInteractive: async () => items, completeSpanishInteractive: async row => saved.push(row.kind) },
    '../lib/audio': { stopPlayback() {}, playAudioOrSpeech() {} },
    '../lib/request-gate': harness(lib('request-gate')).exports,
  });
  ui.render({ session: { access_token: 'fixture' }, colors: {}, onClose() {} }, ui.exports.SpanishInteractiveScreen);
  await flush(); ui.render();
  for (const title of ['Builder', 'Listening', 'Dialogue']) assert.ok(button(ui.tree, `A1 · Café\n${title}`));
  const active = ui.instance();
  active.render({ exercise: items[0], session: { access_token: 'fixture' }, colors: {}, onSaved() {} }, ui.exports.Exercise);
  button(active.tree, 'Por').onPress(); active.render();
  button(active.tree, 'favor').onPress(); active.render();
  button(active.tree, 'Проверить').onPress(); active.render();
  const save = button(active.tree, 'Сохранить результат').onPress;
  save(); save(); await flush(); active.render();
  assert.deepEqual(saved, ['phrase_builder']);
  assert.match(text(active.tree), /Задание выполнено/);
});
