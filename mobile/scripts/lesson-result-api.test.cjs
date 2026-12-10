const {test} = require('node:test'), assert = require('node:assert/strict'), path = require('node:path');
const {harness} = require('./component-harness.cjs');
const {createLessonResult} = harness(path.join(__dirname, '../src/lib/lesson-result.ts')).exports;
test('result API requires a matching created/duplicate receipt', async () => {
  const event = createLessonResult('lesson', 3, 2, 'attempt-id'), calls = []; let reply;
  const {saveLessonResult} = harness(path.join(__dirname, '../src/lib/api.ts'), {'./config': {config: {apiBaseUrl: 'https://fixture.invalid'}}, $globals: {fetch: async (url, options) => {calls.push({url, options}); return {ok: true, json: async () => ({data: reply})};}}}).exports;
  for (const wrong of [null, {}, {event_id: 'other', status: 'created'}, {event_id: event.event_id, status: 'conflict'}]) {reply = wrong; await assert.rejects(saveLessonResult(event, 'owner-token'), /не подтвердил/);}
  for (const status of ['created', 'duplicate']) {reply = {event_id: event.event_id, status}; assert.equal((await saveLessonResult(event, 'owner-token')).status, status);}
  assert(calls.every(call => call.options.body === JSON.stringify(event)), 'every retry sends the same complete payload');
  assert(calls.every(call => call.options.headers.Authorization === 'Bearer owner-token'));
  assert.equal(event.plan_date, event.completed_at.slice(0, 10));
});

test('Today negotiates scoped data and never treats legacy Spanish preference as Polish', async () => {
  let reply;
  const {loadBootstrap} = harness(path.join(__dirname, '../src/lib/api.ts'), {
    './config': {config: {apiBaseUrl: 'https://fixture.invalid'}},
    $globals: {fetch: async (url, options) => {
      assert.equal(url, 'https://fixture.invalid/api/v1/me/bootstrap/?course=active');
      assert.equal(options.headers.Authorization, 'Bearer owner-token');
      return {ok: true, json: async () => ({data: reply})};
    }},
  }).exports;
  reply = {profile: {study_language: 'es'}, today: {tasks: []}};
  await assert.rejects(loadBootstrap('owner-token'), /Не удалось загрузить план/);
  reply = {profile: {study_language: 'pl'}, today: {tasks: []}};
  assert.equal(await loadBootstrap('owner-token'), reply);
  reply = {course_id: 'fr', profile: {study_language: 'fr'}, today: {tasks: []}};
  await assert.rejects(loadBootstrap('owner-token'), /Не удалось загрузить план/);
  reply = {course_id: 'es', profile: {study_language: 'es'}, today: {course_id: 'es', tasks: []}};
  assert.equal(await loadBootstrap('owner-token'), reply);
});

test('continuation accepts only the confirmed result and same-course next activity', async () => {
  let reply;
  const {loadLessonContinuation} = harness(path.join(__dirname, '../src/lib/api.ts'), {
    './config': {config: {apiBaseUrl: 'https://fixture.invalid'}},
    $globals: {fetch: async (url, options) => {
      assert.equal(url, 'https://fixture.invalid/api/v1/courses/es/activities/cafe/continuation/');
      assert.equal(options.method, 'GET');
      return {ok: true, json: async () => ({data: reply})};
    }},
  }).exports;
  const next = {course_id: 'es', activity_id: 'int-cafe-phrase-builder', kind: 'drill', title: 'Build', repeat: false,
    lesson_id: 'cafe', variant: 'phrase_builder'};
  const base = {activity: {course_id: 'es', activity_id: 'cafe'}, status: 'completed', next};
  for (const invalid of [{...base, status: 'incomplete'}, {...base, activity: {...base.activity, activity_id: 'another'}},
      {...base, next: {...next, course_id: 'pl'}}, {...base, next: {...next, lesson_id: 'other'}},
      {...base, next: {...next, variant: 'unsupported'}}, {...base, next: null}]) {
    reply = invalid;
    assert.equal(await loadLessonContinuation('es', 'cafe', 'owner-token'), null);
  }
  reply = base;
  assert.equal(await loadLessonContinuation('es', 'cafe', 'owner-token'), next);
});

test('package contract only accepts known-shaped, course-scoped data and confirmed completion', async () => {
  const ref = {course_id:'fr-demo',activity_id:'start'};
  const task = {id:'start',title:'Bonjour',description:'Choice',activity:ref};
  const today = {course_kind:'package',course_id:'fr-demo',
    profile:{study_language:'fr-demo',level:'A1',course_title:'French fixture'},
    progress:{completed_lesson_count:0},today:{course_id:'fr-demo',level:'A1',tasks:[task]}};
  const lesson = {activity:ref,title:'Bonjour',level:'A1',completed:false,question:{prompt:'Bonjour?',options:['Salut','Merci']}};
  const next = {kind:'lesson',course_id:'fr-demo',activity_id:'later',title:'Later',repeat:false};
  const calls = []; let reply;
  const api = harness(path.join(__dirname, '../src/lib/api.ts'), {
    './config': {config: {apiBaseUrl: 'https://fixture.invalid'}},
    $globals: {fetch: async (url, options) => {
      calls.push({url, options}); return {ok: true, json: async () => ({data: reply})};
    }},
  }).exports;
  reply = today;
  assert.equal(await api.loadBootstrap('owner-token'), today);
  reply = {...today,today:{...today.today,tasks:[{...task,activity:{course_id:'es',activity_id:'start'}}]}};
  await assert.rejects(api.loadBootstrap('owner-token'), /Не удалось загрузить план/);
  reply = {profile:{study_language:'fr-demo'},today:{tasks:[]}};
  await assert.rejects(api.loadBootstrap('owner-token'), /Не удалось загрузить план/);

  reply = lesson;
  assert.equal(await api.loadPackageLesson(ref, 'owner-token'), lesson);
  reply = {activity:ref,correct:true,correct_index:0,explanation:'Good',completion_saved:false};
  await assert.rejects(api.answerPackageLesson(lesson,0,'owner-token'), /неполный ответ/);
  reply.completion_saved = true;
  assert.equal(await api.answerPackageLesson(lesson,0,'owner-token'), reply);
  assert.equal(calls.at(-1).options.body,'{"position":0,"selected_index":0}');
  assert.match(calls.at(-1).url,/\/courses\/fr-demo\/activities\/start\/answer\/$/);
  reply = {activity:ref,status:'completed',next:{...next,course_id:'es'}};
  await assert.rejects(api.loadPackageNext(ref,'owner-token'), /неполный ответ/);
  reply.next = next;
  assert.equal(await api.loadPackageNext(ref,'owner-token'), next);

  reply = {profile:{study_language:'fr-demo',available_study_languages:['pl','fr-demo'],
    package_courses:[{course_id:'fr-demo',title:'French fixture',level:'A1'},{course_id:'es',title:'Duplicate',level:'A1'}]}};
  const saved = await api.updateStudyCourse('fr-demo','owner-token');
  assert.equal(calls.at(-1).options.body,'{"study_language":"fr-demo"}');
  assert.equal(api.packageCourseOptions(saved).length,1);
  assert(calls.every(call=>call.options.headers.Authorization==='Bearer owner-token'));
});
