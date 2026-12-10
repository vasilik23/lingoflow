import { useCallback, useEffect, useRef, useState } from 'react';
import { AppState, BackHandler, Pressable, StyleSheet, Text, useColorScheme, View } from 'react-native';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';
import type { Session } from '@supabase/supabase-js';
import { StatusBar } from 'expo-status-bar';

import { LoginScreen } from './src/components/LoginScreen';
import { TodayScreen, type CourseNavigationMode } from './src/components/TodayScreen';
import { LearnScreen } from './src/components/LearnScreen';
import { LessonScreen } from './src/components/LessonScreen';
import { PackageLessonScreen } from './src/components/PackageLessonScreen';
import { SpanishLessonScreen } from './src/components/SpanishLessonScreen';
import { FeedbackScreen } from './src/components/FeedbackScreen';
import { ReviewScreen } from './src/components/ReviewScreen';
import { ReadingScreen } from './src/components/ReadingScreen';
import { SpanishReadingScreen } from './src/components/SpanishReadingScreen';
import { ListeningScreen } from './src/components/ListeningScreen';
import { ProfileScreen } from './src/components/ProfileScreen';
import { AchievementsScreen } from './src/components/AchievementsScreen';
import { HistoryScreen } from './src/components/HistoryScreen';
import { DiagnosticScreen } from './src/components/DiagnosticScreen';
import { WritingScreen } from './src/components/WritingScreen';
import { InteractionScreen } from './src/components/InteractionScreen';
import { PracticeScreen, type PracticeSectionId } from './src/components/PracticeScreen';
import { ExamB1Screen, ExamGrammarScreen, type ExamSkill } from './src/components/ExamB1Screen';
import { SpanishInteractiveScreen } from './src/components/SpanishInteractiveScreen';
import { t } from './src/lib/locale';
import type { CourseLessonRef, NextCourseMaterial, PackageActivity, PackageLaunch, ReviewCourse } from './src/lib/api';
import { supabase } from './src/lib/supabase';
import { palette, type Colors } from './src/theme';

type PrimaryTab = 'today' | 'learn' | 'practice' | 'exam';
type ScreenId = PrimaryTab | 'feedback' | 'review' | 'reading' | 'listening' | 'profile' | 'achievements' | 'history' | 'diagnostic' | 'writing' | 'interaction' | 'spanish-exercises' | 'grammar';

const PRIMARY_TABS: { id: PrimaryTab; label: string }[] = [
  { id: 'today', label: 'Сегодня' },
  { id: 'learn', label: 'Учиться' },
  { id: 'practice', label: 'Практика' },
  { id: 'exam', label: 'Экзамен B1' },
];

export default function App() {
  const dark = useColorScheme() === 'dark';
  const colors = palette(dark);
  const [session, setSession] = useState<Session | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let mounted = true, authChanged = false;
    void supabase.auth.getSession().then(({ data }) => {
      if (mounted && !authChanged) { setSession(data.session); setLoading(false); }
    }).catch(() => { if (mounted && !authChanged) setLoading(false); });
    const { data: listener } = supabase.auth.onAuthStateChange((_event, next) => {
      authChanged = true;
      if (mounted) { setSession(next); setLoading(false); }
    });
    const appState = AppState.addEventListener('change', (state) => {
      if (state === 'active') supabase.auth.startAutoRefresh();
      else supabase.auth.stopAutoRefresh();
    });
    supabase.auth.startAutoRefresh();
    return () => {
      mounted = false; listener.subscription.unsubscribe(); appState.remove(); supabase.auth.stopAutoRefresh();
    };
  }, []);

  return (
    <SafeAreaProvider>
      <SafeAreaView style={[styles.shell, { backgroundColor: colors.background }]}>
        <StatusBar style={dark ? 'light' : 'dark'} />
        {session ? <LearnerScreens key={session.user.id} session={session} colors={colors} /> : <LoginScreen colors={colors} booting={loading} />}
      </SafeAreaView>
    </SafeAreaProvider>
  );
}

// Owner-bound state survives token refresh, and is destroyed on logout/account change.
function LearnerScreens({ session, colors }: { session: Session; colors: Colors }) {
  const [lessonLaunch, setLessonLaunch] = useState<{ lessonId: string; stepIndex: number; score: number } | null>(null);
  const [courseNavigationMode, setCourseNavigationMode] = useState<CourseNavigationMode>(null);
  const courseSwitchPending = useRef(false);
  const resolveCourseNavigation = useCallback((mode: CourseNavigationMode) => {
    // Don't expose legacy tabs while a package course is refreshing.
    setCourseNavigationMode(previous => mode ?? (previous === 'package' ? 'package' : null));
  }, []);
  const [packageActivity, setPackageActivity] = useState<PackageActivity | null>(null);
  const [spanishLessonId, setSpanishLessonId] = useState<string | null>(null);
  const [drillKey, setDrillKey] = useState<string | null>(null);
  const [readingLaunch, setReadingLaunch] = useState<CourseLessonRef | null>(null);
  const [reviewCourse, setReviewCourse] = useState<'active' | ReviewCourse>('active');
  const [historyCourse, setHistoryCourse] = useState<'active' | ReviewCourse>('active');
  const [historyFromReview, setHistoryFromReview] = useState(false);
  const polishLaunchKey = useRef(0);
  const [screen, setScreen] = useState<ScreenId>('today');
  const [returnScreen, setReturnScreen] = useState<PrimaryTab>('today');

  function openTab(tab: PrimaryTab) {
    if (tab === 'exam' && courseNavigationMode !== 'pl') return;
    setReturnScreen(tab);
    setScreen(tab);
    setDrillKey(null);
    setReadingLaunch(null);
  }

  function openFromToday(next: ScreenId) {
    setReturnScreen('today');
    setScreen(next);
  }

  function openFromLearn(next: ScreenId) {
    setReturnScreen('learn');
    setScreen(next);
  }

  function openFromPractice(next: PracticeSectionId) {
    if (next === 'review') setReviewCourse('active');
    if (next === 'history') { setHistoryCourse('active'); setHistoryFromReview(false); }
    setReturnScreen('practice');
    setScreen(next);
  }

  function openFromExam(next: ExamSkill) {
    setReturnScreen('exam');
    setScreen(next);
  }

  function closeProfile() {
    if (courseSwitchPending.current) return;
    resolveCourseNavigation(null);
    openTab('today');
  }

  function closeChildScreen() {
    if (screen === 'history' && historyFromReview) {
      setHistoryFromReview(false);
      setScreen('review');
      return;
    }
    setScreen(returnScreen);
    setDrillKey(null);
    setReadingLaunch(null);
    setReturnScreen('today');
  }

  useEffect(() => {
    const subscription = BackHandler.addEventListener('hardwareBackPress', () => {
      if (lessonLaunch) {
        setLessonLaunch(null);
        return true;
      }
      if (packageActivity) {
        setPackageActivity(null);
        return true;
      }
      if (spanishLessonId) {
        setSpanishLessonId(null);
        return true;
      }
      if (screen === 'history' && historyFromReview) {
        setHistoryFromReview(false);
        setScreen('review');
        return true;
      }
      if (screen === 'profile') {
        closeProfile();
        return true;
      }
      if (screen === 'today') return false;
      if (screen === 'learn' || screen === 'practice' || screen === 'exam' || screen === 'feedback') {
        openTab('today');
        return true;
      }
      setScreen(returnScreen);
      setDrillKey(null);
      setReadingLaunch(null);
      setReturnScreen('today');
      return true;
    });
    return () => subscription.remove();
  }, [lessonLaunch, packageActivity, spanishLessonId, screen, returnScreen, historyFromReview, resolveCourseNavigation]);

  const tabs = PRIMARY_TABS.filter(tab => tab.id !== 'exam' || courseNavigationMode === 'pl');
  const showTabBar = courseNavigationMode !== 'package' && !lessonLaunch && !packageActivity
    && !spanishLessonId && tabs.some(tab => tab.id === screen);
  const examLevel = returnScreen === 'exam' ? 'B1' : undefined;
  const openLesson = (lessonId: string) => {
    polishLaunchKey.current++;
    setLessonLaunch({ lessonId, stepIndex: 0, score: 0 });
  };
  const openTodayLesson = ({ course_id, activity_id }: CourseLessonRef) => {
    if (course_id === 'es') setSpanishLessonId(activity_id);
    else if (course_id === 'pl') openLesson(activity_id);
  };

  const openReadingFrom = (target: NextCourseMaterial, origin: PrimaryTab) => {
    if (target.kind !== 'reading' || !target.activity_id.startsWith('reading-')) return;
    setLessonLaunch(null);
    setSpanishLessonId(null);
    setDrillKey(null);
    setReadingLaunch(target);
    setReturnScreen(origin);
    setScreen('reading');
  };

  const openNextPolish = (target: NextCourseMaterial) => {
    if (target.course_id !== 'pl') return;
    if (target.kind === 'lesson') openLesson(target.activity_id);
    else if (target.kind === 'reading') openReadingFrom(target, screen === 'learn' ? 'learn' : 'today');
  };
  const openNextSpanish = (target: NextCourseMaterial) => {
    if (target.course_id !== 'es') return;
    if (target.kind === 'lesson') setSpanishLessonId(target.activity_id);
    else if (target.kind === 'reading') openReadingFrom(target, screen === 'learn' ? 'learn' : 'today');
    else if (target.kind === 'drill' && target.lesson_id === spanishLessonId) {
      setSpanishLessonId(null);
      setDrillKey(`${target.lesson_id}:${target.variant}`);
      if (screen === 'learn') openFromLearn('spanish-exercises');
      else openFromToday('spanish-exercises');
    }
  };

  const childProps = { session, colors, onClose: closeChildScreen };
  const backToToday = () => openTab('today');

  const openPackageLesson = (launch: PackageLaunch) => {
    if (launch.kind === 'package' && launch.course_id !== 'pl' && launch.course_id !== 'es')
      setPackageActivity({ course_id: launch.course_id, activity_id: launch.activity_id });
  };

  function renderScreen() {
    if (packageActivity) return <PackageLessonScreen key={`${packageActivity.course_id}:${packageActivity.activity_id}`}
      session={session} colors={colors} activity={packageActivity} onClose={() => setPackageActivity(null)}
      onOpenNext={next => { if (next.course_id === packageActivity.course_id) setPackageActivity(next); }} />;
    if (lessonLaunch) return <LessonScreen key={`${lessonLaunch.lessonId}:${polishLaunchKey.current}`} {...lessonLaunch} session={session} colors={colors} onOpenNext={screen === 'today' || screen === 'learn' ? openNextPolish : undefined} onClose={() => setLessonLaunch(null)} />;
    if (spanishLessonId) return <SpanishLessonScreen key={spanishLessonId} lessonId={spanishLessonId} session={session} colors={colors} fromToday={screen === 'today'} onOpenNext={openNextSpanish} onClose={() => setSpanishLessonId(null)} />;

    switch (screen) {
      case 'today': return <TodayScreen session={session} colors={colors} onOpenLesson={openTodayLesson} onOpenPackageLesson={openPackageLesson} onCourseNavigationMode={resolveCourseNavigation} onResumeLesson={setLessonLaunch} onOpenFeedback={() => openFromToday('feedback')} onOpenReview={(course) => { setReviewCourse(course ?? 'active'); openFromToday('review'); }} onOpenProfile={() => {
        resolveCourseNavigation(null);
        openFromToday('profile');
      }} onOpenPractice={() => openTab('practice')} onOpenSpanishPractice={() => openFromToday('spanish-exercises')} />;
      case 'learn': return <LearnScreen key={session.user.id} session={session} colors={colors} onOpenLesson={openLesson} onOpenSpanishLesson={setSpanishLessonId} onOpenReading={() => openFromLearn('reading')} />;
      case 'practice': return <PracticeScreen key={session.user.id} session={session} colors={colors} onClose={backToToday} onOpen={openFromPractice} />;
      case 'exam': return <ExamB1Screen colors={colors} onOpen={openFromExam} />;
      case 'grammar': return <ExamGrammarScreen colors={colors} onClose={closeChildScreen} onOpenLesson={openLesson} />;
      case 'spanish-exercises': return <SpanishInteractiveScreen key={drillKey || 'list'} {...childProps} initialExerciseKey={drillKey} onOpenReading={(target) => { if (target.course_id === 'es') openReadingFrom(target, returnScreen); }} />;
      case 'feedback': return <FeedbackScreen {...childProps} onClose={backToToday} />;
      case 'review': return <ReviewScreen {...childProps} course={reviewCourse} fromPractice={returnScreen === 'practice'}
        onOpenHistory={(course) => { setHistoryCourse(course); setHistoryFromReview(true); setScreen('history'); }} />;
      case 'reading': return readingLaunch?.course_id === 'es'
        ? <SpanishReadingScreen key={readingLaunch.activity_id} {...childProps} activityId={readingLaunch.activity_id} />
        : <ReadingScreen key={readingLaunch?.activity_id || 'library'} {...childProps} initialLevel={examLevel} activityId={readingLaunch?.activity_id} onOpenLesson={openLesson} />;
      case 'listening': return <ListeningScreen {...childProps} onlyLevel={examLevel} />;
      case 'profile': return <ProfileScreen {...childProps}
        onCourseSwitchPending={pending => { courseSwitchPending.current = pending; }}
        onClose={closeProfile} />;
      case 'achievements': return <AchievementsScreen {...childProps} />;
      case 'history': return <HistoryScreen {...childProps} course={historyCourse} />;
      case 'diagnostic': return <DiagnosticScreen {...childProps} />;
      case 'writing': return <WritingScreen {...childProps} onlyLevel={examLevel} />;
      case 'interaction': return <InteractionScreen {...childProps} onlyLevel={examLevel} />;
    }
  }

  return (
    <View style={styles.shell}>
      <View style={styles.content}>{renderScreen()}</View>
      {showTabBar && (
        <View style={[styles.tabBar, { backgroundColor: colors.surface, borderColor: colors.border }]}>
          {tabs.map((tab) => {
            const active = screen === tab.id;
            return (
              <Pressable
                key={tab.id}
                accessibilityRole="tab"
                accessibilityState={{ selected: active }}
                onPress={() => openTab(tab.id)}
                style={[styles.tabItem, active && { backgroundColor: colors.primary }]}
              >
                <Text style={[styles.tabLabel, { color: active ? colors.onPrimary : colors.text }]}>{t(tab.label)}</Text>
              </Pressable>
            );
          })}
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  shell: { flex: 1 },
  content: { flex: 1 },
  tabBar: { flexDirection: 'row', borderTopWidth: 1, paddingHorizontal: 12, paddingVertical: 8, gap: 8 },
  tabItem: { flex: 1, minHeight: 42, borderRadius: 14, alignItems: 'center', justifyContent: 'center' },
  tabLabel: { fontSize: 14, fontWeight: '800', textAlign: 'center' },
});
