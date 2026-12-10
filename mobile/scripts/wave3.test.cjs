const assert = require('node:assert/strict');
const { join } = require('node:path');
const { test } = require('node:test');
const { harness, button, deferred, flush, text } = require('./component-harness.cjs');

const lib = name => join(__dirname, '../src/lib', name + '.ts');
const component = name => join(__dirname, '../src/components', name + '.tsx');

test('a registered course uses the same native Today and choice screen independent of language code', async () => {
  const ref = {course_id:'fr-demo',activity_id:'start'};
  const lesson = {activity:ref,title:'Bonjour',level:'A1',completed:false,question:{prompt:'Bonjour?',options:['Salut','Merci']}};
  const next = {course_id:'fr-demo',activity_id:'later',title:'Later'};
  const choices = [], opened = [], continuation = deferred();
  const today = harness(component('TodayScreen'),{'../lib/api':{loadBootstrap:async()=>({
    course_kind:'package',course_id:'fr-demo',profile:{study_language:'fr-demo',course_title:'French fixture',level:'A1'},
    progress:{completed_lesson_count:0},today:{course_id:'fr-demo',tasks:[{id:'start',title:'Bonjour',description:'Choice',activity:ref}]},
  })}});
  today.render({session:{access_token:'fixture'},colors:{},onOpenPackageLesson:item=>opened.push(item)},today.exports.TodayScreen);
  await flush();today.render();
  assert.match(text(today.tree),/French fixture · A1/);
  button(today.tree,'Следующий урокBonjourChoice').onPress();
  assert.equal(opened[0].kind,'package'); assert.equal(opened[0].course_id,'fr-demo');
  const ui=harness(component('PackageLessonScreen'),{'../lib/api':{
    loadPackageLesson:async()=>lesson,
    answerPackageLesson(_lesson, index) {const result=deferred();choices.push({index,...result});return result.promise;},
    loadPackageNext:async()=>continuation.promise,
  }});
  ui.render({activity:ref,session:{access_token:'fixture'},colors:{},onOpenNext:item=>opened.push(item)},ui.exports.PackageLessonScreen);
  await flush();ui.render();
  button(ui.tree,'Merci').onPress();ui.render();
  const tap=button(ui.tree,'Проверить').onPress; tap();tap();ui.render();
  assert.equal(choices.length,1);
  choices[0].resolve({activity:ref,correct:false,correct_index:0,explanation:'Try again',completion_saved:false});
  await flush();ui.render();
  assert.match(text(ui.tree),/Try again/);assert.doesNotMatch(text(ui.tree),/Урок завершён/);
  button(ui.tree,'Повторить').onPress();ui.render();
  button(ui.tree,'Salut').onPress();ui.render();
  button(ui.tree,'Проверить').onPress();
  choices[1].resolve({activity:ref,correct:true,correct_index:0,explanation:'Great',completion_saved:true});
  await flush();ui.render();
  assert.match(text(ui.tree),/Урок завершён/);
  continuation.resolve(next);await flush();ui.render();
  button(ui.tree,'Следующий урок · Later').onPress();assert.equal(opened[1],next);
});

test('Spanish lesson uses acknowledged server feedback and lets a failed answer be retried', async () => {
  const calls = [];
  const lesson = {
    id: 'cafe', level: 'A1', title: 'Café', summary: '', dialogue: [], vocab: [],
    audio: {}, state: { completed: false, saved_for_review: false },
    questions: [{ id: 'start', prompt: 'Elige', options: ['Hola', 'Adiós'], correct_index: 0 }],
  };
  const ui = harness(component('SpanishLessonScreen'), {
    '../lib/api': {
      loadSpanishLesson: async () => lesson,
      checkAnswer(...args) { const result = deferred(); calls.push({ args, ...result }); return result.promise; },
    },
    '../lib/audio': { stopPlayback() {}, playAudioOrSpeech() {} },
    '../lib/request-gate': harness(lib('request-gate')).exports,
  });
  ui.render({ lessonId: 'cafe', session: { access_token: 'fixture' }, colors: {}, onClose() {} }, ui.exports.SpanishLessonScreen);
  await flush(); ui.render();
  const tap = button(ui.tree, 'Adiós').onPress;
  tap(); tap(); ui.render();
  assert.equal(calls.length, 1);
  assert.deepEqual(JSON.parse(JSON.stringify(calls[0].args)), ['cafe', 0, { selected_index: 1 }, 'fixture', 'es']);
  assert.equal(button(ui.tree, 'Hola').disabled, true);
  calls[0].reject(new Error('network')); await flush(); ui.render();
  assert.match(text(ui.tree), /Не удалось проверить ответ/);
  button(ui.tree, 'Adiós').onPress();
  calls[1].resolve({ correct: true, correct_index: 1, explanation: 'Server feedback' });
  await flush(); ui.render();
  assert.match(text(ui.tree), /Server feedback/);
  assert.equal(button(ui.tree, 'Adiós').accessibilityState.selected, true);
});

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

test('Spanish catalogue uses the shared phrase builder and server feedback, with retry and saved progress', async () => {
  const common = { title: 'Café', lesson_id: 'cafe', level: 'A1', completed: false };
  const items = [
    { ...common, kind: 'phrase_builder', payload: { title: 'Builder', parts: [[1, 'favor'], [0, 'Por']] } },
    { ...common, kind: 'listening_gap', payload: { title: 'Listening', before: 'Por ', after: '.', choices: ['favor', 'nada'], answer_index: 0 } },
    { ...common, kind: 'roleplay', payload: { title: 'Dialogue', goal: 'Respond', flow: { nodes: { start: { line: 'Hola', choices: [{ label: 'Buenos días', target: 'done' }] }, done: { line: 'Gracias', choices: [], result: 'success' } }, results: { success: 'Great', miss: 'Try again' } } } },
  ];
  const checks = [];
  let saved = 0;
  const ui = harness(component('SpanishInteractiveScreen'), {
    '../lib/api': {
      loadSpanishInteractive: async () => items,
      checkSpanishPhrase(...args) { const result = deferred(); checks.push({ args, ...result }); return result.promise; },
      completeSpanishInteractive() { throw new Error('Spanish phrase must use verified progress'); },
    },
    '../lib/audio': { stopPlayback() {}, playAudioOrSpeech() {} },
    '../lib/request-gate': harness(lib('request-gate')).exports,
  });
  ui.render({ session: { access_token: 'fixture' }, colors: {}, onClose() {} }, ui.exports.SpanishInteractiveScreen);
  await flush(); ui.render();
  for (const title of ['Builder', 'Listening', 'Dialogue']) assert.ok(button(ui.tree, `A1 · Café\n${title}`));
  const active = ui.instance();
  active.render({ exercise: items[0], session: { access_token: 'fixture' }, colors: {}, onSaved() { saved++; } }, ui.exports.Exercise);
  button(active.tree, 'favor').onPress(); active.render();
  button(active.tree, 'Por').onPress(); active.render();
  const tap = button(active.tree, 'Проверить').onPress;
  tap(); tap(); assert.equal(checks.length, 1);
  assert.deepEqual(JSON.parse(JSON.stringify(checks[0].args)), ['cafe', [0, 1], 'fixture']);
  checks[0].resolve({ correct: false, explanation: 'Server hint' }); await flush(); active.render();
  assert.match(text(active.tree), /Server hint/);
  assert.equal(saved, 0);
  assert.match(button(active.tree, 'favor').accessibilityLabel, /Убрать/);
  button(active.tree, 'favor').onPress(); active.render();
  button(active.tree, 'favor').onPress(); active.render();
  button(active.tree, 'Проверить').onPress();
  assert.deepEqual(JSON.parse(JSON.stringify(checks[1].args)), ['cafe', [1, 0], 'fixture']);
  checks[1].reject(new Error('offline')); await flush(); active.render();
  assert.match(text(active.tree), /Не удалось проверить ответ/);
  button(active.tree, 'Проверить').onPress();
  checks[2].resolve({ correct: true, explanation: 'Correct and saved' }); await flush(); active.render();
  assert.equal(saved, 1);
  assert.match(text(active.tree), /Задание выполнено/);
});

test('Spanish Today renders the selected course and refreshes the next activity', async () => {
  const calls = [];
  let activeId = 'cafe';
  const api = {
    loadBootstrap: async () => ({
      course_id: 'es',
      profile: {level: 'A2', study_language: 'es'},
      progress: {completed_lesson_count: Number(activeId !== 'cafe')},
      today: {tasks: [{id: activeId, title: activeId, description: 'Dialogue',
        activity: {course_id: 'es', activity_id: activeId}}]},
    }),
    loadLatestDraft: () => { throw Error('Polish draft must not be loaded'); },
  };
  const ui = harness(component('TodayScreen'), {'../lib/api': api});
  const props = {session: {access_token: 'fixture'}, colors: {}, onOpenLesson: item => calls.push(item)};
  ui.render(props, ui.exports.TodayScreen); await flush(); ui.render();
  assert.match(text(ui.tree), /Испанский · A2/);
  assert.doesNotMatch(text(ui.tree), /серия|Цель на день/);
  button(ui.tree, 'Следующий урокcafeDialogue').onPress();
  activeId = 'next';
  ui.unmount();
  const after = ui.instance(); after.render(props, ui.exports.TodayScreen); await flush(); after.render();
  button(after.tree, 'Следующий урокnextDialogue').onPress();
  assert.deepEqual(calls, [{course_id: 'es', activity_id: 'cafe'}, {course_id: 'es', activity_id: 'next'}]);
});

test('Spanish Today only offers returning to the plan after acknowledged completion', async () => {
  const lesson = {
    id: 'cafe', level: 'A1', title: 'Café', summary: '', dialogue: [], vocab: [], audio: {}, questions: [],
    state: {completed: false, saved_for_review: false},
  };
  const completion = deferred();
  let closed = 0;
  const ui = harness(component('SpanishLessonScreen'), {
    '../lib/api': {loadSpanishLesson: async () => lesson, applySpanishLessonAction: () => completion.promise},
    '../lib/audio': {stopPlayback() {}, playAudioOrSpeech() {}},
    '../lib/request-gate': harness(lib('request-gate')).exports,
  });
  const props = {lessonId: 'cafe', session: {access_token: 'fixture'}, colors: {}, fromToday: true, onClose: () => closed++};
  ui.render(props, ui.exports.SpanishLessonScreen); await flush(); ui.render();
  button(ui.tree, 'Завершить урок').onPress(); ui.render();
  assert.doesNotMatch(text(ui.tree), /К плану/);
  completion.resolve({completed: true, saved_for_review: false}); await flush(); ui.render();
  assert.equal(button(ui.tree, '✓ Урок пройден').disabled, true);
  button(ui.tree, 'К плану').onPress();
  assert.equal(closed, 1);
});

test('Spanish summary keeps its saved state while an optional next exercise loads', async () => {
  const lesson = {
    id: 'cafe', level: 'A1', title: 'Café', summary: '', dialogue: [], vocab: [], audio: {}, questions: [],
    state: {completed: true, saved_for_review: false},
  };
  const lookup = deferred();
  const next = {course_id: 'es', activity_id: 'int-cafe-phrase-builder', kind: 'drill',
    title: 'Build', repeat: false, lesson_id: 'cafe', variant: 'phrase_builder'};
  const opened = [];
  const ui = harness(component('SpanishLessonScreen'), {
    '../lib/api': {
      loadSpanishLesson: async () => lesson,
      loadLessonContinuation(...args) {
        assert.deepEqual(args, ['es', 'cafe', 'fixture']);
        return lookup.promise;
      },
    },
    '../lib/audio': {stopPlayback() {}, playAudioOrSpeech() {}},
    '../lib/request-gate': harness(lib('request-gate')).exports,
  });
  const props = {lessonId: 'cafe', session: {access_token: 'fixture'}, colors: {}, fromToday: true,
    onOpenNext: item => opened.push(item), onClose() {}};
  ui.render(props, ui.exports.SpanishLessonScreen); await flush(); ui.render();
  assert.equal(button(ui.tree, '✓ Урок пройден').disabled, true);
  assert.doesNotMatch(text(ui.tree), /К тренажёру/);
  lookup.resolve(next); await flush(); ui.render();
  button(ui.tree, 'К тренажёру · Build').onPress();
  assert.deepEqual(opened, [next]);
});

test('Spanish exercise handoff opens the specified lesson and activity format', async () => {
  const payload = {instructions: 'Try the exercise', title: 'Audio drill', choices: ['hola', 'adiós'],
    answer_index: 0, before: 'Hola, ', after: '!'};
  const rows = [
    {lesson_id: 'cafe', kind: 'listening_gap', level: 'A1', title: 'Café', completed: false, payload},
    {lesson_id: 'pharmacy', kind: 'listening_gap', level: 'A2', title: 'Farmacia', completed: false,
      payload: {...payload, title: 'Wrong session'}},
  ];
  const ui = harness(component('SpanishInteractiveScreen'), {
    '../lib/api': {loadSpanishInteractive: async () => rows, completeSpanishInteractive: async () => {}},
    '../lib/audio': {stopPlayback() {}, playAudioOrSpeech() {}},
    '../lib/request-gate': harness(lib('request-gate')).exports,
  });
  ui.render({session: {access_token: 'fixture'}, colors: {}, onClose() {}, initialExerciseKey: 'cafe:listening_gap'},
    ui.exports.SpanishInteractiveScreen);
  await flush(); ui.render();
  // Check the child props directly; the exercise itself owns a separate hook instance.
  const child = ui.tree.props.children[2];
  assert.equal(child.props.exercise, rows[0]);
});

test('Spanish course reading checks every answer, keeps choices on network failure, and confirms only a saved pass', async () => {
  const calls = [];
  let closed = 0;
  let audio;
  const content = {
    id: 'a1-cafe', level: 'A1', minutes: 2, title_es: 'En el café', title: 'В кафе',
    paragraphs: ['Un café, por favor.'], glossary: [{ term: 'café', translation: 'кофе' }],
    questions: [{ id: 'q1', prompt: 'Что заказали?', options: ['Кофе', 'Чай'] },
      { id: 'q2', prompt: 'Как попросили?', options: ['Gracias', 'Por favor'] }],
    audio: { normal: '/fixture/normal.mp3', slow: '/fixture/slow.mp3' }, completed: false,
  };
  const ui = harness(component('SpanishReadingScreen'), {
    '../lib/api': {
      async loadCourseReading(ref, token) { calls.push(['open', ref, token]); return content; },
      checkCourseReading(ref, answers, token) {
        const response = deferred(); calls.push(['check', ref, answers, token, response]); return response.promise;
      },
    },
    '../lib/audio': { stopPlayback() {}, playAudioOrSpeech(options) { audio = options; } },
  });
  const ref = { course_id: 'es', activity_id: 'reading-a1-cafe' };
  ui.render({ activityId: ref.activity_id, session: { access_token: 'fixture' }, colors: {}, onClose() { closed++; } }, ui.exports.SpanishReadingScreen);
  await flush(); ui.render();
  assert.deepEqual(JSON.parse(JSON.stringify(calls[0])), ['open', ref, 'fixture']);
  assert.match(text(ui.tree), /Un café, por favor/);
  button(ui.tree, 'Медленно').onPress();
  assert.equal(audio.mediaPath, '/fixture/slow.mp3');
  assert.equal(audio.language, 'es-ES');
  assert.equal(button(ui.tree, 'Проверить ответы').disabled, true);
  button(ui.tree, 'Кофе').onPress(); ui.render();
  assert.equal(button(ui.tree, 'Проверить ответы').disabled, true);
  button(ui.tree, 'Por favor').onPress(); ui.render();
  const tap = button(ui.tree, 'Проверить ответы').onPress;
  tap(); tap(); assert.equal(calls.length, 2);
  assert.deepEqual(JSON.parse(JSON.stringify(calls[1].slice(0, 4))), ['check', ref, { q1: 0, q2: 1 }, 'fixture']);
  calls[1][4].reject(new Error('unavailable'));
  await flush(); ui.render();
  assert.match(text(ui.tree), /Не удалось проверить ответы/);
  assert.equal(button(ui.tree, 'Кофе').accessibilityState.checked, true);
  assert.equal(button(ui.tree, 'Por favor').accessibilityState.checked, true);
  button(ui.tree, 'Проверить ответы').onPress();
  calls[2][4].resolve({ passed: true, completion_saved: true, score: 2, total: 2, results: [] });
  await flush(); ui.render();
  assert.match(text(ui.tree), /Текст пройден · 2\/2/);
  button(ui.tree, 'Назад').onPress(); assert.equal(closed, 1);
});

test('Polish lesson uses the same removable tiles and sends the final ordered slots for its existing score', async () => {
  const calls = [];
  const ui = harness(component('LessonScreen'), {
    '../lib/api': {
      async loadLesson() {
        return { lesson: { id: 'grammar', title: 'Szyk zdania' }, theory: null, steps: [
          { position: 0, type: 'sentence_builder', prompt: 'Ułóż zdanie', tokens: ['domu.', 'Wracam', 'do'] },
        ] };
      },
      async checkAnswer(...args) { calls.push(args); return { correct: true, correct_sentence: 'Wracam do domu.', explanation: 'Server feedback' }; },
    },
    '../lib/lesson-result': {},
  });
  ui.render({ lessonId:'grammar', stepIndex:0, score:0, session:{access_token:'fixture'}, colors:{}, onClose(){} }, ui.exports.LessonScreen);
  await flush(); ui.render();
  assert.equal(button(ui.tree,'Проверить').disabled,true);
  for (const token of ['domu.', 'Wracam', 'domu.', 'do', 'domu.']) {
    button(ui.tree, token).onPress(); ui.render();
  }
  assert.equal(button(ui.tree,'Проверить').disabled,false);
  button(ui.tree,'Проверить').onPress(); await flush(); ui.render();
  assert.deepEqual(JSON.parse(JSON.stringify(calls[0])), ['grammar',0,{token_order:[1,2,0]},'fixture']);
  assert.match(text(ui.tree), /Wracam do domu\./);
});

test('Spanish dialogue advances only on a server turn, retries the same branch and acknowledges a saved ending', async () => {
  const calls = [];
  let saved = 0;
  const exercise = { id:'shopping', lesson_id:'shopping', kind:'roleplay', title:'Shopping',
    payload:{title:'Dialogue',goal:'Ask the price'}, completed:false };
  const id = 'int-shopping-roleplay';
  const turn = (line, text) => ({ status:'continue', explanation:'', completion_saved:false, turn:{line,choices:[{id:'0',text}]} });
  const ui = harness(component('SpanishInteractiveScreen'), {
    '../lib/api': { completeSpanishInteractive() { throw new Error('dialogue must save on the server'); } },
    '../lib/audio': { stopPlayback() {}, playAudioOrSpeech() {} },
    '../lib/request-gate': harness(lib('request-gate')).exports,
    '../lib/interaction-api': { courseDialogue(...args) { const result=deferred();calls.push({args,...result});return result.promise; } },
  });
  const props = {exercise, session:{access_token:'token'}, colors:{}, onSaved(){saved++;}};
  ui.render(props, ui.exports.Exercise);
  assert.deepEqual(calls[0].args, ['es',id,'token']);
  calls[0].resolve(turn('Buenos días','Quisiera pan')); await flush();ui.render();
  const tap=button(ui.tree,'Quisiera pan').onPress;
  tap();tap();assert.equal(calls.length,2);
  assert.deepEqual(JSON.parse(JSON.stringify(calls[1].args)),['es',id,'token',['0']]);
  calls[1].resolve(turn('Aquí tiene','¿Cuánto cuesta?'));await flush();ui.render();
  assert.match(text(ui.tree),/Aquí tiene/);
  button(ui.tree,'¿Cuánto cuesta?').onPress();
  calls[2].reject(Error('offline'));await flush();ui.render();
  assert.match(text(ui.tree),/Не удалось продолжить диалог/);
  assert.equal(saved,0);
  button(ui.tree,'¿Cuánto cuesta?').onPress();
  assert.deepEqual(JSON.parse(JSON.stringify(calls[3].args)),['es',id,'token',['0','0']]);
  calls[3].resolve({status:'success',explanation:'You found the price',completion_saved:true,turn:{line:'Un euro',choices:[]}});
  await flush();ui.render();
  assert.equal(saved,1);
  assert.match(text(ui.tree),/Задание выполнено\./);
  button(ui.tree,'Начать заново').onPress();ui.render();
  assert.match(text(ui.tree),/Buenos días/);
  assert.doesNotMatch(text(ui.tree),/Задание выполнено\./);
});

test('Polish choice uses course dialogue, but mediation sequence keeps its existing API', async () => {
  const calls = [];
  const row = {activity:{course_id:'pl',activity_id:'reply'},status:'success',
    turn:null,explanation:'Polish feedback',completion_saved:false,correct_option_id:'yes'};
  const api = harness(lib('interaction-api'), {
    './config':{config:{apiBaseUrl:'https://example.test'}},
    $globals: {fetch: async (route, options) => {
      calls.push([route, JSON.parse(options.body), options.headers.Authorization]);
      return {ok:true,json:async()=>({data:route.includes('/dialogue/')?row:{scenario_id:'sequence',kind:'sequence',correct:true}})};
    }},
  }).exports;
  const result = await api.checkInteraction('reply',{option_id:'yes'},'token');
  assert.equal(result.explanation,'Polish feedback');
  await api.checkInteraction('sequence',{block_ids:['a','b']},'token');
  assert.deepEqual(calls, [
    ['https://example.test/api/v1/courses/pl/activities/reply/dialogue/',{choices:['yes']},'Bearer token'],
    ['https://example.test/api/v1/interaction/sequence/answer/',{block_ids:['a','b']},'Bearer token'],
  ]);
});

test('Spanish Today opens the pinned Spanish review queue even when there is no next lesson', async () => {
  const courses=[];
  const ui=harness(component('TodayScreen'),{'../lib/api':{
    loadBootstrap:async()=>({course_id:'es',profile:{study_language:'es',level:'A2'},
      progress:{completed_lesson_count:11},today:{tasks:[],due_review_count:2}}),
    loadLatestDraft(){throw new Error('Spanish does not use a Polish draft');},
  }});
  ui.render({session:{access_token:'token'},colors:{},onOpenReview:course=>courses.push(course)},ui.exports.TodayScreen);
  await flush();ui.render();
  button(ui.tree,'Повторить · 2').onPress();
  assert.deepEqual(courses,['es']);
  assert.match(text(ui.tree),/Пройдено уроков: 11/);
});

test('history replaces older date-filter responses and does not invent a score for Spanish', async () => {
  const calls = [];
  const ui = harness(component('HistoryScreen'), {'../lib/history-api':{
    loadLearningHistory(...args){const result=deferred();calls.push({args,...result});return result.promise;},
  }});
  ui.render({session:{access_token:'token'},colors:{},onClose(){},course:'es'},ui.exports.HistoryScreen);
  const list=()=>ui.tree.props.children.props;
  button(list().ListHeaderComponent,'7 дней').onPress();ui.render();
  assert.deepEqual(calls.map(x=>x.args), [['token','30',1,'es'],['token','7',1,'es']]);
  const reading={activity_id:'reading-cafe',title:'В кафе',completed_on:'2026-12-10',kind:'reading',level:'A1',score:null};
  calls[1].resolve({course_id:'es',period:'7',page:1,has_previous:false,has_next:true,completions:[reading]});await flush();ui.render();
  calls[0].resolve({course_id:'pl',period:'30',page:1,completions:[]});await flush();ui.render();
  assert.match(text(list().ListHeaderComponent),/Испанский/);
  const row=list().renderItem({item:reading});
  assert.match(text(row),/В кафе/);
  assert.match(text(row),/Чтение/);
  assert.doesNotMatch(text(row),/100%/);
  button(list().ListFooterComponent,'Далее').onPress();ui.render();
  assert.deepEqual(calls[2].args,['token','7',2,'es']);
  calls[2].resolve({course_id:'es',period:'7',page:2,has_previous:true,has_next:false,completions:[]});await flush();
  ui.render();assert.equal(button(list().ListFooterComponent,'Назад').disabled,false);
});

test('Spanish Today shows the course streak and supported freeze without inventing stats on an older API', async () => {
  for (const [progress, shown, assisted] of [
    [{ completed_lesson_count: 7 }, false, false],
    [{ completed_lesson_count: 7, streak_days: 0, streak_freeze_used: false }, true, false],
    [{ completed_lesson_count: 7, streak_days: 4, streak_freeze_used: true }, true, true],
  ]) {
    const ui = harness(component('TodayScreen'), {'../lib/api': {
      loadBootstrap: async () => ({course_id: 'es', profile: {study_language: 'es', level: 'A2'},
        progress, today: {course_id: 'es', tasks: []}}),
    }});
    ui.render({session: {access_token: 'fixture'}, colors: {}}, ui.exports.TodayScreen);
    await flush(); ui.render();
    const screen = text(ui.tree);
    assert.equal(screen.includes('Серия:'), shown);
    if (shown) assert.ok(screen.includes(`Серия: ${progress.streak_days} дн.`));
    assert.equal(screen.includes('Заморозка сохранила серию'), assisted);
  }
});

test('checkpoint keeps choices after a failed submit and ignores a late result after back', async () => {
  const ref = {course_id:'es', level:'A2', unit_id:'block', title:'Встреча', question_count:2};
  const item = { ...ref, version:'v1', questions:[
    {key:'one', prompt:'¿Cuándo?', subject:'Primero', options:['Hoy', 'Mañana']},
    {key:'two', prompt:'¿Dónde?', subject:'Segundo', options:['Aquí', 'Allí']},
  ]};
  const calls = [];
  const ui = harness(component('CheckpointScreen'), {'../lib/api': {
    listCheckpoints: async (course, level, token) => {
      assert.deepEqual([course, level, token], ['es', undefined, 'fixture']);
      return {course_id: 'es', level:'A2', checkpoints:[ref]};
    },
    loadCheckpoint: async selected => {assert.equal(selected, ref); return item;},
    gradeCheckpoint(detail, answers, token) {
      assert.equal(detail, item); assert.equal(token, 'fixture');
      assert.deepEqual(JSON.parse(JSON.stringify(answers)), {one:0, two:1});
      const result = deferred(); calls.push(result); return result.promise;
    },
  }});
  const graded = { ...ref, passed:false, score:1,total:2, questions:[
    {key:'one',correct:true,correct_index:0},{key:'two',correct:false,correct_index:0},
  ]};
  let closed = 0;
  ui.render({course:'es', token:'fixture', colors:{}, onClose:()=>closed++}, ui.exports.CheckpointScreen);
  await flush();ui.render();
  assert.match(text(ui.tree), /Испанский · A2/);
  button(ui.tree, 'ВстречаВопросов: 2').onPress(); await flush();ui.render();
  assert.equal(button(ui.tree,'Проверить ответы').disabled,true);
  button(ui.tree,'○ Hoy').onPress(); ui.render();
  button(ui.tree,'○ Allí').onPress(); ui.render();
  const tap=button(ui.tree,'Проверить ответы').onPress;
  tap();tap(); ui.render();
  assert.equal(calls.length,1);
  calls[0].reject(new Error('Сеть недоступна')); await flush();ui.render();
  assert.equal(button(ui.tree,'◉ Allí').accessibilityState.checked,true);
  button(ui.tree,'Повторить').onPress();
  calls[1].resolve(graded); await flush();ui.render();
  assert.match(text(ui.tree), /Результат · 1 \/ 2/);
  assert.match(text(ui.tree), /Правильный ответ: Aquí/);

  button(ui.tree,'Попробовать снова').onPress(); ui.render();
  button(ui.tree,'○ Hoy').onPress(); ui.render();
  button(ui.tree,'○ Allí').onPress(); ui.render();
  button(ui.tree,'Проверить ответы').onPress(); ui.render();
  ui.tree.props.onRequestClose(); ui.render();
  calls[2].resolve(graded); await flush();ui.render();
  assert.match(text(ui.tree), /Вопросов: 2/);
  assert.doesNotMatch(text(ui.tree), /Правильный ответ:/);
  button(ui.tree,'Назад').onPress();
  assert.equal(closed,1);
});

test('Learn launches the checkpoint with the displayed course and returns to it', async () => {
  const ui=harness(component('LearnScreen'),{
    './CheckpointScreen': {CheckpointScreen:'CheckpointScreen'},
    '../lib/api': {
      loadCourseCatalog:async()=>[],
      loadSpanishOverview:async()=>({lesson_count:0,completed_lesson_count:0,interactive_count:0,interactive_completed_count:0,lessons:[]}),
    },
  });
  const { nodes }=require('./component-harness.cjs');
  const current = () => nodes(ui.tree).find(n=>n.type==='CheckpointScreen')?.props;
  ui.render({session:{access_token:'fixture'},colors:{}}, ui.exports.LearnScreen);
  await flush();ui.render();
  const checkpointTitle='Проверка блокаКороткая проверка по темам курса.';
  button(ui.tree,'B2').onPress();ui.render();
  button(ui.tree,checkpointTitle).onPress();ui.render();
  assert.equal(current()?.course,'pl');assert.equal(current()?.level,'B2');
  current().onClose();ui.render();
  button(ui.tree,'Испанский A1–B2').onPress();ui.render();await flush();ui.render();
  button(ui.tree,checkpointTitle).onPress();ui.render();
  assert.equal(current()?.course,'es');assert.equal(current()?.level,undefined);
  current().onClose();ui.render();
  assert.equal(current(),undefined);
  assert.equal(button(ui.tree,'Испанский A1–B2').accessibilityState.selected,true);
});

test('checkpoint badge is shown only after account save is confirmed, and retries preserve choices', async () => {
  const ref = {course_id:'pl', level:'B2', unit_id:'block', title:'Блок 1', question_count:1, completed_on:null};
  const item = { ...ref, version:'v1', questions:[{key:'one', prompt:'Gdzie?', subject:'Temat', options:['Tu', 'Tam']}]};
  const result = { ...ref, passed:true, score:1,total:1, questions:[{key:'one',correct:true,correct_index:0}] };
  let calls = 0;
  const ui = harness(component('CheckpointScreen'), {'../lib/api': {
    listCheckpoints: async () => ({course_id:'pl',level:'B2',completion_status:'available',checkpoints:[ref]}),
    loadCheckpoint: async () => item,
    gradeCheckpoint: async (detail, answers) => {
      assert.equal(detail,item); assert.equal(answers.one,0);
      return ++calls === 1 ? {...result,completion_status:'unconfirmed'}
        : {...result,completion_status:'saved',completed_on:'2026-12-10'};
    },
  }});
  ui.render({course:'pl',level:'B2',token:'fixture', colors:{}, onClose(){}},ui.exports.CheckpointScreen);
  await flush();ui.render();
  button(ui.tree,'Блок 1Вопросов: 1').onPress();await flush();ui.render();
  button(ui.tree,'○ Tu').onPress();ui.render();
  button(ui.tree,'Проверить ответы').onPress();await flush();ui.render();
  assert.match(text(ui.tree), /Сохранение в аккаунте не подтверждено\./);
  assert.doesNotMatch(text(ui.tree), /Сохранено в аккаунте\./);
  button(ui.tree,'Повторить сохранение').onPress();await flush();ui.render();
  assert.match(text(ui.tree), /Сохранено в аккаунте\./);
  button(ui.tree,'Назад').onPress();ui.render();
  assert.match(text(ui.tree), /Блок 1Вопросов: 1Блок освоен/);
});

test('Today only reports confirmed course navigation; stale, unscoped and failed loads do not enable B1', async () => {
  const requests = [], modes = [];
  const ui = harness(component('TodayScreen'), {'../lib/api': {
    loadBootstrap() { const pending = deferred(); requests.push(pending); return pending.promise; },
  }});
  const pl = {profile: {study_language: 'pl'}, today: {tasks: []}, progress: {}};
  const es = {course_id: 'es', profile: {level: 'A2'}, today: {tasks: []}, progress: {}};
  const props = {session: {access_token: 'old'}, colors: {}, onCourseNavigationMode: value => modes.push(value)};
  ui.render(props, ui.exports.TodayScreen);
  ui.render({...props, session: {access_token: 'new'}});
  requests[1].resolve(es);
  await flush(); ui.render();
  requests[0].resolve({...pl, course_id: 'pl'});
  await flush(); ui.render();
  assert.deepEqual(modes, [null, null, 'es']);

  const refresh = () => ui.tree.props.refreshControl.props.onRefresh();
  void refresh(); requests[2].resolve(pl);
  await flush(); ui.render();
  assert.deepEqual(modes.slice(-2), [null, null]);
  void refresh(); requests[3].resolve({...pl, course_id: 'pl'});
  await flush(); ui.render();
  assert.deepEqual(modes.slice(-2), [null, 'pl']);
  void refresh(); requests[4].reject(Error('offline'));
  await flush(); ui.render();
  assert.equal(modes.at(-1), null);
  assert.match(text(ui.tree), /Не удалось загрузить план/);
});
