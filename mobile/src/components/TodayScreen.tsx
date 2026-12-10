import { format, t } from '../lib/locale';
import { useCallback, useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from 'react-native';
import type { Session } from '@supabase/supabase-js';
import { loadBootstrap, loadLatestDraft, type ActiveBootstrapData, type CourseLessonRef, type PackageLaunch, type ReviewCourse } from '../lib/api';
import type { Colors } from '../theme';

export type CourseNavigationMode = 'pl' | 'es' | 'package' | null;

export function TodayScreen({ session, colors, onOpenLesson, onResumeLesson, onOpenFeedback, onOpenReview, onOpenProfile, onOpenPractice, onOpenSpanishPractice, onOpenPackageLesson, onCourseNavigationMode }: { session: Session; colors: Colors; onOpenLesson: (lesson: CourseLessonRef) => void; onOpenPackageLesson?: (launch: PackageLaunch) => void; onCourseNavigationMode?: (mode: CourseNavigationMode) => void; onResumeLesson: (launch: { lessonId: string; stepIndex: number; score: number }) => void; onOpenFeedback: () => void; onOpenReview: (course?: ReviewCourse) => void; onOpenProfile: () => void; onOpenPractice: () => void; onOpenSpanishPractice?: () => void }) {
  const [data, setData] = useState<ActiveBootstrapData | null>(null); const [loading, setLoading] = useState(true); const [error, setError] = useState('');
  const version = useRef(0);
  const refresh = useCallback(async () => {
    const current = ++version.current;
    setLoading(true); setError('');
    onCourseNavigationMode?.(null);
    try {
      const result = await loadBootstrap(session.access_token);
      if (current === version.current) {
        setData(result);
        // Only a scoped server response can confirm which course owns navigation.
        onCourseNavigationMode?.('course_kind' in result ? 'package' : result.course_id ?? null);
      }
    } catch (reason) {
      if (current === version.current) {
        setData(null);
        setError(reason instanceof Error ? reason.message : t("Не удалось загрузить план."));
      }
    } finally { if (current === version.current) setLoading(false); }
  }, [session.access_token, onCourseNavigationMode]);
  useEffect(() => {
    void refresh();
    return () => { version.current++; };
  }, [refresh]);
  if (data && 'course_kind' in data) {
    const task = data.today.tasks[0];
    return <ScrollView contentContainerStyle={styles.page} refreshControl={<RefreshControl refreshing={loading} onRefresh={refresh} tintColor={colors.primary} />}>
      <View style={styles.header}>
        <Text accessibilityRole="header" style={[styles.title, { color: colors.text }]}>{t("Сегодня")}</Text>
        <Pressable accessibilityRole="button" accessibilityLabel={t("Открыть профиль")} onPress={onOpenProfile}
          style={[styles.profileButton, { backgroundColor: colors.surface, borderColor: colors.border }]}>
          <Text style={[styles.profileIcon, { color: colors.text }]}>👤</Text>
        </Pressable>
      </View>
      <Text style={[styles.greeting, { color: colors.text }]}>{data.profile.course_title} · {data.profile.level}</Text>
      {task ? <Pressable accessibilityRole="button" onPress={() => onOpenPackageLesson?.({ kind: 'package', ...task.activity })}
        style={[styles.resume, { backgroundColor: colors.surface, borderColor: colors.primary }]}>
        <Text style={[styles.meta, { color: colors.primary }]}>{t("Следующий урок")}</Text>
        <Text style={[styles.taskTitle, { color: colors.text }]}>{task.title}</Text>
        <Text style={[styles.taskCopy, { color: colors.muted }]}>{task.description}</Text>
      </Pressable> : <Text style={[styles.taskCopy, { color: colors.muted }]}>{t("Все уроки пройдены.")}</Text>}
      <Text style={[styles.sub, { color: colors.muted }]}>{format("Пройдено уроков: {0}", data.progress.completed_lesson_count)}</Text>
    </ScrollView>;
  }
  const spanishTask = data?.course_id === 'es' ? data.today.tasks[0] : undefined;
  const spanishActivity = spanishTask?.activity;
  if (!data && loading) return <View style={styles.center}><ActivityIndicator size="large" color={colors.primary} /><Text style={{ color: colors.muted }}>{t("Загружаем план…")}</Text></View>;
  return <ScrollView contentContainerStyle={styles.page} refreshControl={<RefreshControl refreshing={loading} onRefresh={refresh} tintColor={colors.primary} />}>
    <View style={styles.header}><View><Text style={[styles.eyebrow, { color: colors.primary }]}>LINGOFLOW</Text><Text style={[styles.title, { color: colors.text }]}>{t("Сегодня")}</Text></View><View style={styles.headerActions}><Pressable accessibilityRole="button" accessibilityLabel={t("Открыть практику")} onPress={data?.course_id === 'es' ? onOpenSpanishPractice : onOpenPractice} style={[styles.profileButton, { backgroundColor: colors.surface, borderColor: colors.border }]}><Text style={[styles.profileIcon, { color: colors.text }]}>◫</Text></Pressable><Pressable accessibilityRole="button" accessibilityLabel={t("Открыть профиль")} onPress={onOpenProfile} style={[styles.profileButton, { backgroundColor: colors.surface, borderColor: colors.border }]}><Text style={[styles.profileIcon, { color: colors.text }]}>👤</Text></Pressable></View></View>
    {!!error && <View style={[styles.alert, { borderColor: colors.danger }]}><Text accessibilityRole="alert" style={{ color: colors.danger }}>{error}</Text><Pressable onPress={refresh}><Text style={[styles.link, { color: colors.primary }]}>{t("Повторить")}</Text></Pressable></View>}
    {data?.course_id === 'es' && <>
      <Text style={[styles.greeting, { color: colors.text }]}>{t("Испанский")}{data.profile.level ? ` · ${data.profile.level}` : ''}</Text>
      {typeof data.progress.streak_days === 'number' && <Text style={[styles.sub, { color: colors.muted }]}>
        {format("Серия: {0} дн.", data.progress.streak_days)}
        {data.progress.streak_freeze_used === true ? ` · ${t("Заморозка сохранила серию")}` : ''}
      </Text>}
      {!!data.today.due_review_count && <Pressable accessibilityRole="button" onPress={() => onOpenReview('es')}
        style={[styles.task, { backgroundColor: colors.surface, borderColor: colors.border }]}>
        <Text style={[styles.taskTitle, { color: colors.primary }]}>{format("Повторить · {0}", data.today.due_review_count)}</Text>
      </Pressable>}
      {spanishTask && spanishActivity?.course_id === 'es' && spanishActivity.activity_id === spanishTask.id
        ? <Pressable accessibilityRole="button" onPress={() => onOpenLesson(spanishActivity)} style={[styles.resume, { backgroundColor: colors.surface, borderColor: colors.primary }]}>
            <Text style={[styles.meta, { color: colors.primary }]}>{t("Следующий урок")}</Text>
            <Text style={[styles.taskTitle, { color: colors.text }]}>{spanishTask.title}</Text>
            <Text style={[styles.taskCopy, { color: colors.muted }]}>{spanishTask.description}</Text>
          </Pressable>
        : <Text style={[styles.taskCopy, { color: colors.muted }]}>{spanishTask ? t("Не удалось загрузить план.") : t("Все уроки пройдены.")}</Text>}
      <Text style={[styles.sub, { color: colors.muted }]}>{format("Пройдено уроков: {0}", data.progress.completed_lesson_count)}</Text>
    </>}
    {data && data.course_id !== 'es' && <><Text style={[styles.greeting, { color: colors.text }]}>{t("Привет,")} {data.profile.display_name}</Text><Text style={[styles.sub, { color: colors.muted }]}>{t("Уровень")} {data.profile.level} {t("· серия")} {data.progress.streak_days} {t("дн.")}</Text>
      <View style={[styles.goal, { backgroundColor: colors.surface }]}><Text style={[styles.goalLabel, { color: colors.muted }]}>{t("План на сегодня")}</Text><Text style={[styles.goalValue, { color: colors.text }]}>{typeof data.today.completed_estimated_minutes === 'number' ? format("~{0} / {1} мин", data.today.completed_estimated_minutes, data.today.estimated_minutes ?? 0) : format("{0} / {1} заданий", data.today.completed_count, data.today.task_count)}</Text><Text style={[styles.goalLabel, { color: colors.muted }]}>{typeof data.today.completed_estimated_minutes === 'number' ? t("Оценочная длительность, не время по таймеру") : t("Задания выполнены")}</Text><View style={[styles.track, { backgroundColor: colors.border }]}><View style={[styles.fill, { backgroundColor: colors.primary, width: `${data.today.progress_percent}%` }]} /></View></View>
      <Text style={{ color: colors.muted }}>{t("Цель на день ·")} {data.profile.daily_goal_minutes} {t("минут")}</Text>
      {data.today.resume && <Pressable accessibilityRole="button" onPress={async () => { setError(''); try { const draft = await loadLatestDraft(session.access_token); if (draft && draft.lesson_id === data.today.resume?.lesson_id) onResumeLesson({ lessonId: draft.lesson_id, stepIndex: draft.step_index, score: draft.score }); } catch { setError(t("Не удалось загрузить сохранённую позицию.")); } }} style={[styles.resume, { backgroundColor: colors.surface, borderColor: colors.primary }]}><Text style={[styles.taskTitle, { color: colors.text }]}>{t("Продолжить:")} {data.today.resume.title}</Text><Text style={[styles.taskCopy, { color: colors.muted }]}>{t("С шага")} {data.today.resume.step}</Text><Text style={[styles.meta, { color: colors.primary }]}>{t("Вернуться к уроку →")}</Text></Pressable>}
      <Text style={[styles.sectionTitle, { color: colors.text }]}>{t("План")}</Text>
      {data.today.tasks.map((task) => <Pressable accessibilityRole="button" onPress={() => {
        if ((task.plan_type === 'dictionary-review' || task.kind === 'dictionary-review')) { onOpenReview('pl'); return; }
        if (!task.activity) { if (!data.course_id) onOpenLesson({ course_id: 'pl', activity_id: task.id }); return; }
        if (task.activity.course_id === 'pl' && task.activity.activity_id === task.id) onOpenLesson(task.activity);
      }} key={`${task.plan_type}:${task.id}`} style={({ pressed }) => [styles.task, { backgroundColor: colors.surface, borderColor: colors.border, opacity: pressed ? .7 : 1 }]}><Text style={styles.emoji}>{task.emoji || '📘'}</Text><View style={styles.taskBody}><Text style={[styles.taskTitle, { color: colors.text }]}>{task.completed ? '✓ ' : ''}{task.title}</Text><Text style={[styles.taskCopy, { color: colors.muted }]}>{task.reinforcement_reason || task.description}</Text><Text style={[styles.meta, { color: colors.primary }]}>{(task.plan_type === 'dictionary-review' || task.kind === 'dictionary-review') ? t("Повторить слова →") : format("{0} мин. · Открыть", task.minutes)}</Text></View></Pressable>)}
      <Pressable accessibilityRole="button" onPress={onOpenFeedback} style={[styles.feedbackLink, { borderColor: colors.border }]}><Text style={[styles.taskTitle, { color: colors.text }]}>{t("Обратная связь")}</Text><Text style={[styles.taskCopy, { color: colors.muted }]}>{t("Сообщить о проблеме или предложить идею")}</Text></Pressable>
      <Text style={[styles.boundary, { color: colors.muted }]}>{t("План, уроки, серверная проверка и синхронизация результата доступны. Авторизованный offline-кэш пока не включён.")}</Text></>}
  </ScrollView>;
}
const styles = StyleSheet.create({
  center: { flex: 1, justifyContent: 'center', alignItems: 'center', gap: 12 }, page: { padding: 20, paddingBottom: 40, gap: 12 }, header: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }, eyebrow: { fontSize: 12, fontWeight: '900', letterSpacing: 1 }, title: { fontSize: 36, fontWeight: '900' }, link: { fontWeight: '800', paddingVertical: 10 }, greeting: { fontSize: 22, fontWeight: '800', marginTop: 10 }, sub: { fontSize: 15 },
  goal: { borderRadius: 22, padding: 20, marginVertical: 8 }, goalLabel: { fontWeight: '700' }, goalValue: { fontSize: 34, fontWeight: '900', marginVertical: 4 }, track: { height: 7, borderRadius: 10 }, fill: { height: 7, borderRadius: 10 }, sectionTitle: { fontSize: 20, fontWeight: '800', marginTop: 6 },
  task: { flexDirection: 'row', borderWidth: 1, borderRadius: 18, padding: 16, gap: 12 }, readingLink: { flexDirection: 'row', borderWidth: 1, borderRadius: 18, padding: 16, gap: 12 }, resume: { borderWidth: 2, borderRadius: 18, padding: 16, gap: 5 }, feedbackLink: { borderWidth: 1, borderRadius: 18, padding: 16, gap: 4, marginTop: 8 }, emoji: { fontSize: 25 }, taskBody: { flex: 1, gap: 4 }, taskTitle: { fontSize: 17, fontWeight: '800' }, taskCopy: { fontSize: 14, lineHeight: 20 }, meta: { fontSize: 13, fontWeight: '800' }, alert: { borderWidth: 1, borderRadius: 14, padding: 14 }, boundary: { fontSize: 12, lineHeight: 18, marginTop: 8 },
  headerActions: { flexDirection: 'row', gap: 8 }, profileButton: { width: 48, height: 48, borderWidth: 1, borderRadius: 24, alignItems: 'center', justifyContent: 'center' }, profileIcon: { fontSize: 22 },
});
