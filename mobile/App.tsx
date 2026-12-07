import { useEffect, useState } from 'react';
import { AppState, BackHandler, Pressable, StyleSheet, Text, useColorScheme, View } from 'react-native';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';
import type { Session } from '@supabase/supabase-js';
import { StatusBar } from 'expo-status-bar';

import { LoginScreen } from './src/components/LoginScreen';
import { TodayScreen } from './src/components/TodayScreen';
import { LearnScreen } from './src/components/LearnScreen';
import { LessonScreen } from './src/components/LessonScreen';
import { SpanishLessonScreen } from './src/components/SpanishLessonScreen';
import { FeedbackScreen } from './src/components/FeedbackScreen';
import { ReviewScreen } from './src/components/ReviewScreen';
import { ReadingScreen } from './src/components/ReadingScreen';
import { ListeningScreen } from './src/components/ListeningScreen';
import { ProfileScreen } from './src/components/ProfileScreen';
import { AchievementsScreen } from './src/components/AchievementsScreen';
import { HistoryScreen } from './src/components/HistoryScreen';
import { DiagnosticScreen } from './src/components/DiagnosticScreen';
import { WritingScreen } from './src/components/WritingScreen';
import { InteractionScreen } from './src/components/InteractionScreen';
import { PracticeScreen, type PracticeSectionId } from './src/components/PracticeScreen';
import { supabase } from './src/lib/supabase';
import { palette, type Colors } from './src/theme';

type PrimaryTab = 'today' | 'learn' | 'practice';
type ScreenId = PrimaryTab | 'feedback' | 'review' | 'reading' | 'listening' | 'profile' | 'achievements' | 'history' | 'diagnostic' | 'writing' | 'interaction';

const PRIMARY_TABS: { id: PrimaryTab; label: string }[] = [
  { id: 'today', label: 'Сегодня' },
  { id: 'learn', label: 'Учиться' },
  { id: 'practice', label: 'Практика' },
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
  const [spanishLessonId, setSpanishLessonId] = useState<string | null>(null);
  const [screen, setScreen] = useState<ScreenId>('today');
  const [returnScreen, setReturnScreen] = useState<PrimaryTab>('today');

  function openTab(tab: PrimaryTab) {
    setReturnScreen(tab);
    setScreen(tab);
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
    setReturnScreen('practice');
    setScreen(next);
  }

  function closeChildScreen() {
    setScreen(returnScreen);
    setReturnScreen('today');
  }

  useEffect(() => {
    const subscription = BackHandler.addEventListener('hardwareBackPress', () => {
      if (lessonLaunch) {
        setLessonLaunch(null);
        return true;
      }
      if (spanishLessonId) {
        setSpanishLessonId(null);
        return true;
      }
      if (screen === 'today') return false;
      if (screen === 'learn' || screen === 'practice' || screen === 'feedback' || screen === 'profile') {
        openTab('today');
        return true;
      }
      setScreen(returnScreen);
      setReturnScreen('today');
      return true;
    });
    return () => subscription.remove();
  }, [lessonLaunch, spanishLessonId, screen, returnScreen]);

  const showTabBar = !lessonLaunch && !spanishLessonId && (screen === 'today' || screen === 'learn' || screen === 'practice');

  const content = lessonLaunch
    ? <LessonScreen key={lessonLaunch.lessonId} {...lessonLaunch} session={session} colors={colors} onClose={() => setLessonLaunch(null)} />
    : spanishLessonId
      ? <SpanishLessonScreen key={spanishLessonId} lessonId={spanishLessonId} session={session} colors={colors} onClose={() => setSpanishLessonId(null)} />
      : screen === 'feedback'
        ? <FeedbackScreen session={session} colors={colors} onClose={() => openTab('today')} />
        : screen === 'learn'
          ? <LearnScreen key={session.user.id} session={session} colors={colors} onOpenLesson={(lessonId) => setLessonLaunch({ lessonId, stepIndex: 0, score: 0 })} onOpenSpanishLesson={setSpanishLessonId} onOpenReading={() => openFromLearn('reading')} />
          : screen === 'practice'
            ? <PracticeScreen key={session.user.id} session={session} colors={colors} onClose={() => openTab('today')} onOpen={openFromPractice} />
            : screen === 'review'
              ? <ReviewScreen session={session} colors={colors} onClose={closeChildScreen} />
              : screen === 'reading'
                ? <ReadingScreen session={session} colors={colors} onClose={closeChildScreen} onOpenLesson={(lessonId) => setLessonLaunch({ lessonId, stepIndex: 0, score: 0 })} />
                : screen === 'listening'
                  ? <ListeningScreen session={session} colors={colors} onClose={closeChildScreen} />
                  : screen === 'profile'
                    ? <ProfileScreen session={session} colors={colors} onClose={() => openTab('today')} />
                    : screen === 'achievements'
                      ? <AchievementsScreen session={session} colors={colors} onClose={closeChildScreen} />
                      : screen === 'history'
                        ? <HistoryScreen session={session} colors={colors} onClose={closeChildScreen} />
                        : screen === 'diagnostic'
                          ? <DiagnosticScreen session={session} colors={colors} onClose={closeChildScreen} />
                          : screen === 'writing'
                            ? <WritingScreen session={session} colors={colors} onClose={closeChildScreen} />
                            : screen === 'interaction'
                              ? <InteractionScreen session={session} colors={colors} onClose={closeChildScreen} />
                              : <TodayScreen session={session} colors={colors} onOpenLesson={(lessonId) => setLessonLaunch({ lessonId, stepIndex: 0, score: 0 })} onResumeLesson={setLessonLaunch} onOpenFeedback={() => openFromToday('feedback')} onOpenReview={() => openFromToday('review')} onOpenProfile={() => openFromToday('profile')} onOpenPractice={() => openTab('practice')} />;

  return (
    <View style={styles.shell}>
      <View style={styles.content}>{content}</View>
      {showTabBar && (
        <View style={[styles.tabBar, { backgroundColor: colors.surface, borderColor: colors.border }]}>
          {PRIMARY_TABS.map((tab) => {
            const active = screen === tab.id;
            return (
              <Pressable
                key={tab.id}
                accessibilityRole="tab"
                accessibilityState={{ selected: active }}
                onPress={() => openTab(tab.id)}
                style={[styles.tabItem, active && { backgroundColor: colors.primary }]}
              >
                <Text style={[styles.tabLabel, { color: active ? colors.onPrimary : colors.text }]}>{tab.label}</Text>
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
  tabLabel: { fontSize: 14, fontWeight: '800' },
});
