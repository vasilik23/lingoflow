const {test} = require('node:test'), assert = require('node:assert/strict'), path = require('node:path');
const {harness, button, nodes, text, deferred, flush} = require('./component-harness.cjs');

test('LessonScreen renders grammar theory sections and toggles visibility cleanly', async () => {
  const api = {
    loadLesson: async () => ({
      lesson: {id: 'a1-grammar', kind: 'grammar', title: 'Грамматика: глагол być'},
      theory: {
        title: 'Спряжение глагола być',
        sections: [
          ['Единственное число', 'ja jestem, ty jesteś, on/ona jest.'],
          ['Множественное число', 'my jesteśmy, wy jesteście, oni/one są.'],
        ],
      },
      steps: [{position: 0, type: 'choice', prompt: 'Wybierz formę', options: ['jestem', 'jesteś']}],
      step_count: 1,
    }),
    saveLessonDraft: async () => {},
    saveLessonResult: async () => {},
    checkAnswer: async () => ({correct: true, explanation: 'OK'}),
    deleteLessonDraft: async () => {},
  };
  const factory = harness(path.join(__dirname, '../src/lib/lesson-result.ts')).exports;
  const h = harness(path.join(__dirname, '../src/components/LessonScreen.tsx'), {'../lib/api': api, '../lib/lesson-result': factory});
  h.render({lessonId: 'a1-grammar', stepIndex: 0, score: 0, session: {access_token: 'tok'}, colors: {}, onClose() {}}, h.exports.LessonScreen);
  await flush(); h.render();

  const initialText = text(h.tree);
  assert(initialText.includes('Спряжение глагола być'));
  assert(initialText.includes('Единственное число'));
  assert(initialText.includes('ja jestem, ty jesteś, on/ona jest.'));
  assert(initialText.includes('Множественное число'));

  button(h.tree, 'Скрыть теорию').onPress(); h.render();
  const collapsedText = text(h.tree);
  assert(collapsedText.includes('Спряжение глагола być'));
  assert(!collapsedText.includes('ja jestem, ty jesteś, on/ona jest.'));

  button(h.tree, 'Показать теорию').onPress(); h.render();
  assert(text(h.tree).includes('ja jestem, ty jesteś, on/ona jest.'));
});

test('ListeningScreen hides transcript and fragment text by default and resets on exercise switch', async () => {
  const exercises = [
    {
      id: 'ex-1', title: 'W kawiarni', level: 'A1', delivery: 'device_tts',
      transcript: 'Poproszę czarną kawę bez cukru.',
      fragments: [{id: 'f1', transcript: 'Poproszę czarną kawę.'}],
      questions: [{id: 'q1', prompt: 'Co zamawia gość?', options: ['Kawę', 'Herbatę']}],
    },
    {
      id: 'ex-2', title: 'Na dworcu', level: 'A2', delivery: 'device_tts',
      transcript: 'Pociąg do Krakowa odjeżdża z peronu drugiego.',
      fragments: [{id: 'f2', transcript: 'Z peronu drugiego.'}],
      questions: [{id: 'q2', prompt: 'Skąd odjeżdża pociąg?', options: ['Peron 2', 'Peron 5']}],
    },
  ];
  const h = harness(path.join(__dirname, '../src/components/ListeningScreen.tsx'), {
    '../lib/request-gate': harness(path.join(__dirname, '../src/lib/request-gate.ts')).exports,
    '../lib/api': {loadListening: async () => exercises, checkListeningAnswer: async () => ({question_id: 'q1', correct: true, correct_index: 0, explanation: 'OK'})},
    '../lib/audio': {stopPlayback() {}, playAudioOrSpeech() { return 'tts'; }},
  });
  h.render({session: {access_token: 'tok'}, colors: {}, onClose() {}}, h.exports.ListeningScreen);
  await flush(); h.render();

  nodes(h.tree).find(n => n.type === 'Pressable' && text(n).startsWith('W kawiarni')).props.onPress();
  h.render();
  assert(!text(h.tree).includes('Poproszę czarną kawę bez cukru.'));
  assert(!text(h.tree).includes('Poproszę czarną kawę.'));
  assert(text(h.tree).includes('Фрагмент 1'));

  button(h.tree, 'Показать текст').onPress(); h.render();
  assert(text(h.tree).includes('Poproszę czarną kawę bez cukru.'));
  assert(text(h.tree).includes('Poproszę czarną kawę.'));

  button(h.tree, 'Скрыть текст').onPress(); h.render();
  assert(!text(h.tree).includes('Poproszę czarną kawę bez cukru.'));

  button(h.tree, 'Показать текст').onPress(); h.render();
  button(h.tree, '‹ Все упражнения').onPress(); h.render();
  nodes(h.tree).find(n => n.type === 'Pressable' && text(n).startsWith('Na dworcu')).props.onPress();
  h.render();
  assert(!text(h.tree).includes('Pociąg do Krakowa odjeżdża z peronu drugiego.'));
  assert(button(h.tree, 'Показать текст'));
});

test('PracticeScreen exposes course progress and review', async () => {
  const opened = [];
  const h = harness(path.join(__dirname, '../src/components/PracticeScreen.tsx'), {
    '../lib/api': {loadPracticePreferences: async () => ({preferences: {exclude_remote_work: false}, configured: false, recommendation: null})},
  });
  h.render({session: {access_token: 'tok'}, colors: {}, onClose() {}, onOpen: id => opened.push(id)}, h.exports.PracticeScreen);
  await flush(); h.render();

  const reviewCard = nodes(h.tree).find(n => n.type === 'Pressable' && text(n).includes('Прогресс и повторения'));
  assert(reviewCard, 'Expected Прогресс и повторения card in PracticeScreen');
  reviewCard.props.onPress();
  assert.deepEqual(opened, ['review']);
});

test('API helpers match DELETE /api/v1/me/account/ and GET /api/v1/me/export/ contracts', async () => {
  const calls = [];
  let nextResponse = {ok: true, status: 200, json: async () => ({data: {}})};
  const api = harness(path.join(__dirname, '../src/lib/api.ts'), {
    './config': {config: {apiBaseUrl: 'https://fixture.invalid'}},
    $globals: {
      fetch: async (url, options) => {
        calls.push({url, options});
        return nextResponse;
      },
    },
  }).exports;

  // Export contract
  nextResponse = {ok: true, status: 200, json: async () => ({data: {schema_version: '2.3', account: {email: 'u@example.com'}, progress: []}})};
  const exported = await api.exportLearnerData('tok-1');
  assert.equal(exported.schema_version, '2.3');
  assert.equal(calls[0].url, 'https://fixture.invalid/api/v1/me/export/');
  assert.equal(calls[0].options.method, 'GET');
  assert.equal(calls[0].options.headers.Authorization, 'Bearer tok-1');

  // Account deletion validation before network
  await assert.rejects(api.deleteLearnerAccount('', 'tok-1'), /пароль/i);
  assert.equal(calls.length, 1);

  // Wrong password -> 403
  nextResponse = {ok: false, status: 403, json: async () => ({error: {code: 'password_verification_failed'}})};
  await assert.rejects(api.deleteLearnerAccount('wrong-pass', 'tok-1'), /Неверный пароль/);
  assert.equal(calls[1].url, 'https://fixture.invalid/api/v1/me/account/');
  assert.equal(calls[1].options.method, 'DELETE');
  assert.equal(calls[1].options.headers['Content-Type'], 'application/json');
  assert.deepEqual(JSON.parse(calls[1].options.body), {password: 'wrong-pass'});

  // Unconfirmed payload rejected
  nextResponse = {ok: true, status: 200, json: async () => ({data: {deleted: false}})};
  await assert.rejects(api.deleteLearnerAccount('good-pass', 'tok-1'), /не подтвердил/);

  // Confirmed deletion
  nextResponse = {ok: true, status: 200, json: async () => ({data: {deleted: true}})};
  assert.equal((await api.deleteLearnerAccount('good-pass', 'tok-1')).deleted, true);
});

test('ProfileScreen exports data, opens privacy policy, and requires two-step password confirmation to delete account', async () => {
  const shared = [], openedUrls = [], deletedCalls = [];
  let signedOut = 0;
  const h = harness(path.join(__dirname, '../src/components/ProfileScreen.tsx'), {
    '../lib/api': {
      loadLearnerProfile: async () => ({display_name: 'Anna', level: 'A2', daily_goal_lessons: 2, daily_goal_minutes: 15}),
      loadReminderPreferences: async () => ({preferences: {daily_reminder_enabled: false, reminder_time: '19:00', timezone: 'Europe/Warsaw'}, delivery_active: false}),
      updateLearnerProfile: async p => p,
      updateReminderPreferences: async p => ({preferences: {...p, timezone: 'Europe/Warsaw'}, delivery_active: false}),
      exportLearnerData: async () => ({schema_version: '2.3', account: {email: 'anna@example.com'}}),
      deleteLearnerAccount: async (password, token) => { deletedCalls.push({password, token}); return {deleted: true}; },
    },
    '../lib/supabase': {supabase: {auth: {signOut: async () => { signedOut += 1; }}}},
    './PracticePreferencesCard': {PracticePreferencesCard: 'PracticePreferencesCard'},
    'react-native': {
      StyleSheet: {create: x => x}, Platform: {OS: 'ios'},
      View: 'View', Text: 'Text', ScrollView: 'ScrollView', Pressable: 'Pressable',
      ActivityIndicator: 'ActivityIndicator', TextInput: 'TextInput', KeyboardAvoidingView: 'KeyboardAvoidingView', Switch: 'Switch',
      Share: {share: async payload => { shared.push(payload); return {action: 'sharedAction'}; }},
      Linking: {openURL: async url => { openedUrls.push(url); }},
    },
  });
  h.render({session: {user: {id: 'u1'}, access_token: 'tok-profile'}, colors: {}, onClose() {}}, h.exports.ProfileScreen);
  await flush(); h.render();

  // Export data
  await button(h.tree, 'Экспорт данных').onPress();
  await flush(); h.render();
  assert.equal(shared.length, 1);
  assert(shared[0].message.includes('"schema_version": "2.3"'));

  // Privacy link
  await button(h.tree, 'Политика конфиденциальности').onPress();
  assert.deepEqual(openedUrls, ['https://lingoflow-learn.vercel.app/privacy/']);

  // Two-step account deletion
  assert.throws(() => button(h.tree, 'Подтвердить удаление'), /Missing button/);
  button(h.tree, 'Удалить аккаунт').onPress(); h.render();
  assert.equal(button(h.tree, 'Подтвердить удаление').disabled, true);

  const pwInput = nodes(h.tree).find(n => n.type === 'TextInput' && n.props.accessibilityLabel === 'Пароль для подтверждения удаления');
  assert(pwInput);
  pwInput.props.onChangeText('my-secret-pass'); h.render();
  assert.equal(button(h.tree, 'Подтвердить удаление').disabled, false);

  await button(h.tree, 'Подтвердить удаление').onPress();
  await flush(); h.render();
  assert.deepEqual(deletedCalls, [{password: 'my-secret-pass', token: 'tok-profile'}]);
  assert.equal(signedOut, 1);
});

test('LoginScreen includes registration, password reset, and privacy links without legacy beta copy', async () => {
  const openedUrls = [];
  const h = harness(path.join(__dirname, '../src/components/LoginScreen.tsx'), {
    '../lib/supabase': {supabase: {auth: {signInWithPassword: async () => ({error: null})}}},
    'react-native': {
      StyleSheet: {create: x => x}, Platform: {OS: 'ios'},
      View: 'View', Text: 'Text', Pressable: 'Pressable', ActivityIndicator: 'ActivityIndicator',
      TextInput: 'TextInput', KeyboardAvoidingView: 'KeyboardAvoidingView',
      Linking: {openURL: async url => { openedUrls.push(url); }},
    },
  });
  h.render({colors: {}, booting: false}, h.exports.LoginScreen);

  assert(!text(h.tree).includes('Первый мобильный клиент'));
  await button(h.tree, 'Создать аккаунт').onPress();
  await button(h.tree, 'Забыли пароль?').onPress();
  await button(h.tree, 'Политика конфиденциальности').onPress();
  assert.deepEqual(openedUrls, [
    'https://lingoflow-learn.vercel.app/register/',
    'https://lingoflow-learn.vercel.app/forgot-password/',
    'https://lingoflow-learn.vercel.app/privacy/',
  ]);
});

test('Profile holds navigation until a course change succeeds or fails', async () => {
  const requests = [], pending = [];
  const h = harness(path.join(__dirname, '../src/components/ProfileScreen.tsx'), {
    '../lib/api': {
      loadLearnerProfile: async () => ({display_name: 'Anna', level: 'A2', daily_goal_minutes: 15,
        study_language: 'pl', available_study_languages: ['pl', 'es']}),
      loadReminderPreferences: async () => ({preferences: {daily_reminder_enabled: false, reminder_time: '19:00'}}),
      updateStudyCourse(course) { const result = deferred(); requests.push({course, ...result}); return result.promise; },
    },
    '../lib/supabase': {},
    './PracticePreferencesCard': {PracticePreferencesCard: 'PracticePreferencesCard'},
  });
  const clickCourse = label => nodes(h.tree).find(n => n.props.accessibilityRole === 'radio' && text(n).includes(label)).props;
  h.render({session: {user: {id: 'u1'}, access_token: 'fixture'}, colors: {}, onClose() {},
    onCourseSwitchPending: value => pending.push(value)}, h.exports.ProfileScreen);
  await flush(); h.render();
  clickCourse('Испанский').onPress(); h.render();
  assert.equal(requests[0].course, 'es');
  assert.equal(button(h.tree, '‹ Сегодня').disabled, true);
  requests[0].resolve({study_language: 'es', available_study_languages: ['pl', 'es']});
  await flush(); h.render();
  assert.equal(clickCourse('Испанский').accessibilityState.checked, true);
  assert.equal(button(h.tree, '‹ Сегодня').disabled, false);
  clickCourse('Польский').onPress(); h.render();
  requests[1].reject(Error('offline'));
  await flush(); h.render();
  assert.equal(clickCourse('Испанский').accessibilityState.checked, true);
  assert.equal(button(h.tree, '‹ Сегодня').disabled, false);
  assert.deepEqual(pending, [true, false, true, false]);
});
