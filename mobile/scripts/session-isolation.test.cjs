const {test} = require('node:test'), assert = require('node:assert/strict'), path = require('node:path');
const {harness, deferred, flush, text} = require('./component-harness.cjs');
const session = (id, token = id) => ({user: {id}, access_token: token});
function fixture() {
  const initial = deferred(); let notify;
  const backHandlers = new Set();
  const mocks = {
    './src/lib/supabase': {supabase: {auth: {getSession: () => initial.promise, onAuthStateChange(fn) {notify = fn; return {data: {listener: null, subscription: {unsubscribe() {}}}};}, startAutoRefresh() {}, stopAutoRefresh() {}}}},
    './src/theme': {palette: () => ({})}, 'expo-status-bar': {StatusBar: 'StatusBar'},
    'react-native-safe-area-context': {SafeAreaProvider: 'SafeAreaProvider', SafeAreaView: 'SafeAreaView'},
    'react-native': {
      StyleSheet: {create: x => x}, useColorScheme: () => 'light',
      View: 'View', Text: 'Text', Pressable: 'Pressable',
      AppState: {addEventListener: () => ({remove() {}})},
      BackHandler: {addEventListener(_event, fn) {backHandlers.add(fn); return {remove() {backHandlers.delete(fn);}};},},
    },
  };
  for (const name of ['Login','Today','Learn','Lesson','SpanishLesson','PackageLesson','Feedback','Review','Reading','SpanishReading','Listening','Profile','Achievements','History','Diagnostic','Writing','Interaction','Practice']) mocks['./src/components/'+name+'Screen'] = {[name+'Screen']: name+'Screen'};
  const h = harness(path.join(__dirname, '../App.tsx'), mocks); h.render({}, h.exports.default);
  const safeArea = () => h.tree.props.children;
  const screen = () => safeArea().props.children[1];
  const activeScreen = (learner) => learner.tree.props.children[0].props.children;
  const pressBack = () => {
    for (const fn of Array.from(backHandlers).reverse()) {
      if (fn()) return true;
    }
    return false;
  };
  return {h, initial, safeArea, screen, activeScreen, pressBack, notify: next => {notify('SIGNED_IN', next); h.render();}};
}
test('account changes remount navigation, while token refresh keeps the same learner route', () => {
  const {h, notify, screen, activeScreen} = fixture(); notify(session('A'));
  const first = screen(); assert.equal(first.key, 'A');
  const learner = h.instance(); learner.render(first.props, first.type);
  activeScreen(learner).props.onOpenLesson({course_id: 'pl', activity_id: 'lesson-A'}); learner.render(); assert.equal(activeScreen(learner).type, 'LessonScreen');
  notify(session('A', 'refreshed')); const refreshed = screen(); assert.equal(refreshed.key, first.key);
  learner.render(refreshed.props, refreshed.type); assert.equal(activeScreen(learner).type, 'LessonScreen'); assert.equal(activeScreen(learner).props.session.access_token, 'refreshed');
  notify(session('B')); const second = screen(); assert.notEqual(second.key, first.key); learner.unmount();
  const next = h.instance(); next.render(second.props, second.type); assert.equal(activeScreen(next).type, 'TodayScreen'); assert.equal(activeScreen(next).props.session.user.id, 'B');
});
test('logout removes learner navigation even when the same account signs in again', () => {
  const {h, notify, screen, activeScreen} = fixture(); notify(session('A')); const node = screen(), learner = h.instance(); learner.render(node.props, node.type);
  activeScreen(learner).props.onOpenProfile(); learner.render(); assert.equal(activeScreen(learner).type, 'ProfileScreen');
  notify(null); assert.equal(screen().type, 'LoginScreen'); learner.unmount();
  notify(session('A')); const fresh = h.instance(); fresh.render(screen().props, screen().type); assert.equal(activeScreen(fresh).type, 'TodayScreen');
});
test('a late initial session cannot replace a newer auth event', async () => {
  const {h, notify, initial, screen} = fixture(); notify(session('B')); initial.resolve({data: {session: session('A')}}); await flush(); h.render(); assert.equal(screen().key, 'B');
  const loggedOut = fixture(); loggedOut.notify(null); loggedOut.initial.resolve({data: {session: session('A')}}); await flush(); loggedOut.h.render(); assert.equal(loggedOut.screen().type, 'LoginScreen');
});
test('session bootstrap failure does not leave login stuck loading', async () => {
  const {h, initial, screen} = fixture(); initial.reject(Error('secure storage unavailable')); await flush(); h.render(); assert.equal(screen().props.booting, false);
});
test('App wraps content in SafeAreaProvider and SafeAreaView', () => {
  const {h, safeArea} = fixture();
  assert.equal(h.tree.type, 'SafeAreaProvider');
  assert.equal(safeArea().type, 'SafeAreaView');
});
test('Practice sub-screens return to Practice, Today sub-screens return to Today, and BackHandler navigates back to root', () => {
  const {h, notify, screen, activeScreen, pressBack} = fixture(); notify(session('A'));
  const learner = h.instance(); learner.render(screen().props, screen().type);
  assert.equal(activeScreen(learner).type, 'TodayScreen');
  assert.equal(pressBack(), false);

  // Today -> Review -> close returns to Today
  activeScreen(learner).props.onOpenReview(); learner.render(); assert.equal(activeScreen(learner).type, 'ReviewScreen');
  activeScreen(learner).props.onClose(); learner.render(); assert.equal(activeScreen(learner).type, 'TodayScreen');

  // Today -> Practice -> Review -> close returns to Practice
  activeScreen(learner).props.onOpenPractice(); learner.render(); assert.equal(activeScreen(learner).type, 'PracticeScreen');
  activeScreen(learner).props.onOpen('review'); learner.render(); assert.equal(activeScreen(learner).type, 'ReviewScreen');
  activeScreen(learner).props.onClose(); learner.render(); assert.equal(activeScreen(learner).type, 'PracticeScreen');

  // Practice -> Reading -> Lesson -> hardware back unwinds Lesson -> Reading -> Practice -> Today -> exit
  activeScreen(learner).props.onOpen('reading'); learner.render(); assert.equal(activeScreen(learner).type, 'ReadingScreen');
  activeScreen(learner).props.onOpenLesson('read-comp-1'); learner.render(); assert.equal(activeScreen(learner).type, 'LessonScreen');
  assert.equal(pressBack(), true); learner.render(); assert.equal(activeScreen(learner).type, 'ReadingScreen');
  assert.equal(pressBack(), true); learner.render(); assert.equal(activeScreen(learner).type, 'PracticeScreen');
  assert.equal(pressBack(), true); learner.render(); assert.equal(activeScreen(learner).type, 'TodayScreen');
  assert.equal(pressBack(), false);
  learner.unmount();
});

test('Today opens the referenced course even when activity IDs match', () => {
  const {h, notify, screen, activeScreen} = fixture(); notify(session('A'));
  const learner = h.instance(); learner.render(screen().props, screen().type);
  activeScreen(learner).props.onOpenLesson({course_id: 'es', activity_id: 'shared-id'}); learner.render();
  assert.equal(activeScreen(learner).type, 'SpanishLessonScreen');
  assert.equal(activeScreen(learner).props.lessonId, 'shared-id');
  assert.equal(activeScreen(learner).props.fromToday, true);
  activeScreen(learner).props.onClose(); learner.render();
  assert.equal(activeScreen(learner).type, 'TodayScreen');
  activeScreen(learner).props.onOpenLesson({course_id: 'pl', activity_id: 'shared-id'}); learner.render();
  assert.equal(activeScreen(learner).type, 'LessonScreen');
});

test('next Spanish drill opens with a typed key, and back returns to Today', () => {
  const {h, notify, screen, activeScreen, pressBack} = fixture(); notify(session('A'));
  const learner = h.instance(); learner.render(screen().props, screen().type);
  activeScreen(learner).props.onOpenLesson({course_id: 'es', activity_id: 'cafe'}); learner.render();
  activeScreen(learner).props.onOpenNext({course_id: 'es', kind: 'drill', lesson_id: 'cafe',
    activity_id: 'int-cafe-phrase-builder', variant: 'phrase_builder'}); learner.render();
  assert.equal(activeScreen(learner).type, 'SpanishInteractiveScreen');
  assert.equal(activeScreen(learner).props.initialExerciseKey, 'cafe:phrase_builder');
  assert.equal(pressBack(), true); learner.render();
  assert.equal(activeScreen(learner).type, 'TodayScreen');
});

test('Polish repeat opens the same lesson in a fresh screen instance', () => {
  const {h, notify, screen, activeScreen} = fixture(); notify(session('A'));
  const learner = h.instance(); learner.render(screen().props, screen().type);
  activeScreen(learner).props.onOpenLesson({course_id: 'pl', activity_id: 'grammar'}); learner.render();
  const initial = activeScreen(learner);
  initial.props.onOpenNext({course_id: 'pl', activity_id: 'grammar', kind: 'lesson', repeat: true}); learner.render();
  assert.equal(activeScreen(learner).props.lessonId, 'grammar');
  assert.notEqual(activeScreen(learner).key, initial.key);
});

test('reading continuation keeps the original tab and rejects a different course', () => {
  const {h, notify, screen, activeScreen, pressBack} = fixture(); notify(session('A'));
  const learner = h.instance(); learner.render(screen().props, screen().type);
  const target = {course_id: 'es', activity_id: 'reading-a1-cafe', kind: 'reading'};
  activeScreen(learner).props.onOpenPractice(); learner.render();
  activeScreen(learner).props.onOpen('spanish-exercises'); learner.render();
  activeScreen(learner).props.onOpenReading(target); learner.render();
  assert.equal(activeScreen(learner).type, 'SpanishReadingScreen');
  assert.equal(activeScreen(learner).props.activityId, target.activity_id);
  assert.equal(pressBack(), true); learner.render();
  assert.equal(activeScreen(learner).type, 'PracticeScreen');

  assert.equal(pressBack(), true); learner.render();
  activeScreen(learner).props.onOpenLesson({course_id: 'pl', activity_id: 'grammar'}); learner.render();
  activeScreen(learner).props.onOpenNext(target); learner.render();
  assert.equal(activeScreen(learner).type, 'LessonScreen');
  activeScreen(learner).props.onOpenNext({...target, course_id: 'pl'}); learner.render();
  assert.equal(activeScreen(learner).type, 'ReadingScreen');
  assert.equal(activeScreen(learner).props.activityId, target.activity_id);
  activeScreen(learner).props.onClose(); learner.render();
  assert.equal(activeScreen(learner).type, 'TodayScreen');
});

test('history from progress pins the displayed course and returns to progress', () => {
  const {h, notify, screen, activeScreen, pressBack} = fixture(); notify(session('A'));
  const learner = h.instance(); learner.render(screen().props, screen().type);
  activeScreen(learner).props.onOpenReview('es'); learner.render();
  activeScreen(learner).props.onOpenHistory('es'); learner.render();
  assert.equal(activeScreen(learner).type, 'HistoryScreen');
  assert.equal(activeScreen(learner).props.course, 'es');
  assert(pressBack()); learner.render();
  assert.equal(activeScreen(learner).type, 'ReviewScreen');
  assert.equal(activeScreen(learner).props.course, 'es');
  activeScreen(learner).props.onClose(); learner.render();
  assert.equal(activeScreen(learner).type, 'TodayScreen');
});

test('package course routes stay owner-scoped and cannot continue into PL/ES', () => {
  const {h, notify, screen, activeScreen, pressBack}=fixture(); notify(session('A'));
  const current=screen(), learner=h.instance(); learner.render(current.props,current.type);
  activeScreen(learner).props.onCourseNavigationMode("package"); learner.render();
  assert.equal(learner.tree.props.children[1], false);
  activeScreen(learner).props.onOpenPackageLesson({kind:'package',course_id:'it-demo',activity_id:'start'});
  learner.render();
  assert.equal(activeScreen(learner).type,'PackageLessonScreen');
  activeScreen(learner).props.onOpenNext({course_id:'es',activity_id:'start'}); learner.render();
  assert.equal(activeScreen(learner).props.activity.course_id,'it-demo');
  assert.equal(pressBack(),true);learner.render();
  assert.equal(activeScreen(learner).type,'TodayScreen');
  activeScreen(learner).props.onOpenPackageLesson({kind:'package',course_id:'it-demo',activity_id:'start'});
  learner.render();notify(session('B'));learner.unmount();
  const next=screen(), replacement=h.instance();replacement.render(next.props,next.type);
  assert.equal(activeScreen(replacement).type,'TodayScreen');
});

test('B1 exam navigation requires Polish confirmation and stays hidden across profile course changes', () => {
  const {h, notify, screen, activeScreen, pressBack} = fixture(); notify(session('A'));
  const learner = h.instance(); learner.render(screen().props, screen().type);
  const mode = next => { activeScreen(learner).props.onCourseNavigationMode(next); learner.render(); };
  const tabs = () => learner.tree.props.children[1]?.props?.children ?? [];
  const labels = () => tabs().map(text);
  const noExam = () => assert.deepEqual(Array.from(labels()), ['Сегодня', 'Учиться', 'Практика']);
  const exam = () => tabs().find(tab => text(tab) === 'Экзамен B1');
  noExam();
  mode('es'); noExam();
  mode('pl');
  assert.equal(exam().props.accessibilityRole, 'tab');
  exam().props.onPress(); learner.render();
  assert.equal(activeScreen(learner).type, 'ExamB1Screen');
  activeScreen(learner).props.onOpen('listening'); learner.render();
  assert.equal(activeScreen(learner).props.onlyLevel, 'B1');
  assert(pressBack()); learner.render();
  assert.equal(activeScreen(learner).type, 'ExamB1Screen');
  assert(pressBack()); learner.render();

  activeScreen(learner).props.onOpenProfile(); learner.render();
  const profile = activeScreen(learner);
  profile.props.onCourseSwitchPending(true);
  assert(pressBack()); learner.render();
  profile.props.onClose(); learner.render();
  assert.equal(activeScreen(learner).type, 'ProfileScreen');
  profile.props.onCourseSwitchPending(false);
  profile.props.onClose(); learner.render();
  noExam();
  mode('es'); noExam();
  mode(null); noExam();
  mode('pl'); assert(exam());
  mode('package'); assert.equal(learner.tree.props.children[1], false);
  mode(null); assert.equal(learner.tree.props.children[1], false);
  mode('es'); noExam();
  learner.unmount();
});
