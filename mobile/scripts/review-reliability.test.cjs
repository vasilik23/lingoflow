const {test}=require('node:test'),assert=require('node:assert/strict'),path=require('node:path');
const {harness,nodes,text,button,deferred,flush}=require('./component-harness.cjs');
function fixture(){const loads=[],grades=[];const h=harness(path.join(__dirname,'../src/components/ReviewScreen.tsx'),{
 '../lib/request-gate':harness(path.join(__dirname,'../src/lib/request-gate.ts')).exports,
 '../lib/api':{loadCourseProgress(){const d=deferred();loads.push(d);return d.promise;},gradeCourseReview(...args){const d=deferred();grades.push({...d,args});return d.promise;}}
});const props={session:{access_token:'token-A'},colors:{},onClose(){}};h.render(props,h.exports.ReviewScreen);return {h,props,loads,grades};}
const row=id=>({id,prompt:id,answer:'Translation '+id,context:'',course_id:'pl',due_on:null,reviewed_at:null});
const snapshot=(cards,course='pl')=>({cards,course_id:course,progress:{completed_lesson_count:3},due_count:cards.length});
const ack=id=>({word_id:id,quality:'good',next_review_date:'2026-10-22',review_version:'2026-10-21T12:00:00Z'});
const good=h=>nodes(h.tree).find(n=>n.type==='Pressable'&&text(n).startsWith('Хорошо')).props;
async function loaded(f){f.loads[0].resolve(snapshot([row('A'),row('B'),row('C')]));await flush();f.h.render();button(f.h.tree,'Показать перевод').onPress();f.h.render();}
test('rapid grade taps send one request and advance only one card',async()=>{const f=fixture();await loaded(f);const press=good(f.h).onPress;press();press();assert.equal(f.grades.length,1);f.grades[0].resolve(ack('A'));await flush();f.h.render();assert(text(f.h.tree).includes('B'));assert(!text(f.h.tree).includes('Translation B'));});
test('initial failure is an error with retry, never an empty success',async()=>{const f=fixture();f.loads[0].reject(Error('offline'));await flush();f.h.render();assert(!text(f.h.tree).includes('На сегодня всё'));button(f.h.tree,'Повторить загрузку').onPress();assert.equal(f.loads.length,2);f.loads[1].resolve(snapshot([]));await flush();f.h.render();assert(text(f.h.tree).includes('На сегодня всё'));});
test('uncertain save requires queue refresh and cannot resubmit an old grade',async()=>{const f=fixture();await loaded(f);good(f.h).onPress();f.grades[0].reject(Error('lost acknowledgement'));await flush();f.h.render();assert(good(f.h).disabled);button(f.h.tree,'Обновить очередь').onPress();f.loads[1].resolve(snapshot([row('B')]));await flush();f.h.render();assert(text(f.h.tree).includes('B'));assert(!text(f.h.tree).includes('Translation B'));assert.equal(f.grades.length,1);});
test('token refresh invalidates old grade and never drops a new queue card',async()=>{const f=fixture();await loaded(f);good(f.h).onPress();f.h.render({...f.props,session:{access_token:'token-B'}});f.loads[1].resolve(snapshot([row('B'),row('C')]));await flush();f.h.render();f.grades[0].resolve(ack('A'));await flush();f.h.render();assert(text(f.h.tree).includes('B'));assert(!text(f.h.tree).includes('Translation B'));});
test('stale initial load cannot replace a newer token queue',async()=>{const f=fixture();f.h.render({...f.props,session:{access_token:'token-B'}});f.loads[1].resolve(snapshot([row('B')]));await flush();f.h.render();f.loads[0].resolve(snapshot([row('A')]));await flush();f.h.render();assert(text(f.h.tree).includes('B'));assert(!text(f.h.tree).includes('Translation B'));});
function apiFixture(){const calls=[];let reply;const api=harness(path.join(__dirname,'../src/lib/api.ts'),{'./config':{config:{apiBaseUrl:'https://fixture.invalid'}},$globals:{fetch:async(url,options)=>{calls.push({url,options});return {ok:true,json:async()=>({data:reply})};}}}).exports;return {api,calls,set:next=>reply=next};}
test('review API sends an explicit nullable snapshot and validates matching receipts',async()=>{const f=apiFixture();f.set({word_id:'A',quality:'good',next_review_date:'2026-10-22'});await f.api.gradeSm2Review('A','good','owner-token',null);assert.deepEqual(JSON.parse(f.calls[0].options.body),{quality:'good',expected_reviewed_at:null});for(const bad of [null,{}, {word_id:'B',quality:'good',next_review_date:'2026-10-22'}, {word_id:'A',quality:'easy',next_review_date:'2026-10-22'}]){f.set(bad);await assert.rejects(f.api.gradeSm2Review('A','good','owner-token',null));}const count=f.calls.length;await assert.rejects(f.api.gradeSm2Review('A','good','owner-token',undefined));assert.equal(f.calls.length,count);});
test('review queue must include a usable nullable snapshot',async()=>{const f=apiFixture();for(const version of [undefined,true,'invalid']){f.set({reviews:[{id:'A',last_reviewed_at:version}]});await assert.rejects(f.api.loadSm2Reviews('owner-token'));}for(const version of [null,'2026-10-21T12:00:00Z']){f.set({reviews:[{id:'A',last_reviewed_at:version}]});assert.equal((await f.api.loadSm2Reviews('owner-token')).reviews[0].last_reviewed_at,version);}});

test('Spanish queue hides the answer until reveal and uses only its two ratings', async () => {
  const f=fixture();
  const card={course_id:'es',id:'vocab-cafe-0',prompt:'Кофе',answer:'Café',context:'Venue',due_on:'2026-12-10',reviewed_on:null};
  f.loads[0].resolve(snapshot([card],'es')); await flush(); f.h.render();
  assert.match(text(f.h.tree), /Испанский · Прогресс/);
  assert.doesNotMatch(text(f.h.tree), /Café|Вспомнил/);
  button(f.h.tree,'Показать ответ').onPress(); f.h.render();
  assert.match(text(f.h.tree), /Café/);
  assert.doesNotMatch(text(f.h.tree), /Хорошо|Легко/);
  const tap=button(f.h.tree,'Вспомнил').onPress;
  tap();tap();assert.equal(f.grades.length,1);
  assert.deepEqual(f.grades[0].args, [card,'recalled','token-A']);
  f.grades[0].resolve({});await flush();f.h.render();
  assert.match(text(f.h.tree), /Повторение завершено/);
});

test('Spanish grade uses the card version and rejects wrong-course receipts', async () => {
  const f=apiFixture(), card={id:'vocab-cafe-0',prompt:'Coffee',answer:'Café',context:'',due_on:'2026-12-10',reviewed_on:null};
  f.set(snapshot([card],'es'));
  const loaded=await f.api.loadCourseProgress('owner-token','es');
  assert.equal(loaded.cards[0].course_id,'es');
  assert.match(f.calls[0].url,/courses\/es\/progress\/$/);
  await assert.rejects(f.api.loadCourseProgress('owner-token','pl'));
  const good={activity:{course_id:'es',activity_id:card.id},reviewed_on:'2026-12-10',next_review_date:'2026-12-13'};
  f.set(good);await f.api.gradeCourseReview(loaded.cards[0],'recalled','owner-token');
  assert.deepEqual(JSON.parse(f.calls.at(-1).options.body),{rating:'recalled',expected_due_on:'2026-12-10',expected_reviewed_on:null});
  f.set({...good,activity:{...good.activity,course_id:'pl'}});
  await assert.rejects(f.api.gradeCourseReview(loaded.cards[0],'hard','owner-token'));
});
