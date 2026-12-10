import { format, t } from '../lib/locale';
import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View, ScrollView } from 'react-native';
import type { Session } from '@supabase/supabase-js';

import { gradeCourseReview, loadCourseProgress, type CourseProgressSummary, type CourseReviewCard, type ReviewCourse, type Sm2Quality } from '../lib/api';
import { RequestGate } from '../lib/request-gate';
import type { Colors } from '../theme';

const grades: { id: Sm2Quality; label: string; hint: string }[] = [
  { id: 'again', label: t("Снова"), hint: t("не вспомнил") }, { id: 'hard', label: t("Трудно"), hint: t("с подсказкой") },
  { id: 'good', label: t("Хорошо"), hint: t("вспомнил") }, { id: 'easy', label: t("Легко"), hint: t("сразу") },
];

const spanishGrades = [
  { id: 'hard' as const, label: t("Было трудно"), hint: '' },
  { id: 'recalled' as const, label: t("Вспомнил"), hint: '' },
];

export function ReviewScreen({ session, colors, onClose, onOpenHistory, course = 'active', fromPractice = false }: {
  session: Session; colors: Colors; onClose: () => void; course?: 'active' | ReviewCourse; fromPractice?: boolean; onOpenHistory?: (course: ReviewCourse) => void;
}) {
  const [queue, setQueue] = useState<CourseReviewCard[]>([]);
  const [summary, setSummary] = useState<CourseProgressSummary | null>(null);
  const [loadedCourse, setLoadedCourse] = useState<ReviewCourse | null>(null);
  const [confirmedCount, setConfirmedCount] = useState(0);
  const [revealed, setRevealed] = useState(false);
  const [ready, setReady] = useState(false);
  const [loading, setLoading] = useState(true);
  const [refreshRequired, setRefreshRequired] = useState(false);
  const [error, setError] = useState('');
  const [gate] = useState(() => new RequestGate());

  const close = () => { gate.invalidate(); onClose(); };
  const load = useCallback(async () => {
    const ticket = gate.begin();
    if (ticket === null) return;
    setLoading(true); setReady(false); setError(''); setRevealed(false);
    try {
      const data = await loadCourseProgress(session.access_token, course);
      if (!gate.isCurrent(ticket)) return;
      setQueue(data.cards);
      setSummary(data.progress); setLoadedCourse(data.course_id);
      setRefreshRequired(false); setReady(true);
    } catch {
      if (gate.isCurrent(ticket)) setError(t("Не удалось загрузить карточки для повторения."));
    } finally {
      if (gate.finish(ticket)) setLoading(false);
    }
  }, [session.access_token, gate, course]);
  useEffect(() => {
    void load();
    return () => gate.invalidate();
  }, [load, gate]);

  async function grade(quality: Sm2Quality | 'recalled') {
    const current = queue[0];
    if (!current || !revealed || refreshRequired) return;
    const ticket = gate.begin();
    if (ticket === null) return;
    setLoading(true); setError('');
    try {
      await gradeCourseReview(current, quality, session.access_token);
      if (!gate.isCurrent(ticket)) return;
      setQueue(items => items[0]?.id === current.id ? items.slice(1) : items);
      setConfirmedCount(count => count + 1); setRevealed(false);
    } catch {
      if (!gate.isCurrent(ticket)) return;
      setRefreshRequired(true);
      setError(t("Не удалось подтвердить оценку. Она могла сохраниться. Обнови очередь перед следующей оценкой."));
    } finally {
      if (gate.finish(ticket)) setLoading(false);
    }
  }

  const current = queue[0];
  const returnLabel = t(fromPractice ? "К практике" : "Вернуться в Сегодня");
  const languageLabel = loadedCourse === 'es' ? t("Испанский") : loadedCourse === 'pl' ? t("Польский") : '';
  const progress = summary && <View style={[styles.summary, { borderColor: colors.border }]}>
    <Text style={{ color: colors.primary, fontWeight: '800' }}>{languageLabel} · {t("Прогресс")}</Text>
    <Text style={{ color: colors.text }}>{format("Пройдено уроков: {0}", summary.completed_lesson_count)}</Text>
    {loadedCourse === 'es' && <Text style={{ color: colors.muted }}>{format("Текстов: {0} · Тренажёров: {1}", summary.completed_reading_count ?? 0, summary.completed_drill_count ?? 0)}</Text>}
    {loadedCourse && onOpenHistory && <Pressable accessibilityRole="button" onPress={() => onOpenHistory(loadedCourse)} style={styles.historyLink}>
      <Text style={{ color: colors.primary, fontWeight: '800' }}>{t("История обучения")}</Text>
    </Pressable>}
  </View>;
  if (!ready) return <View style={styles.center}>
    {loading ? <><ActivityIndicator size="large" color={colors.primary} /><Text style={{ color: colors.muted }}>{t("Готовим повторение…")}</Text></>
      : <><Text style={[styles.title, { color: colors.text }]}>{t("Повторение недоступно")}</Text><Text accessibilityRole="alert" style={{ color: colors.danger }}>{error}</Text><Action title={t("Повторить загрузку")} colors={colors} onPress={() => void load()} /></>}
    <Action title={returnLabel} colors={colors} onPress={close} />
  </View>;
  if (!current) return <View style={styles.center}>
    {progress}<Text style={styles.emoji}>✅</Text>
    <Text style={[styles.title, { color: colors.text }]}>{confirmedCount ? t("Повторение завершено") : t("На сегодня всё")}</Text>
    <Text style={[styles.copy, { color: colors.muted }]}>{confirmedCount ? format("Оценок подтверждено: {0}", confirmedCount) : t("Нет карточек, которые пора повторить.")}</Text>
    <Action title={returnLabel} colors={colors} onPress={close} />
  </View>;

  return <ScrollView contentContainerStyle={styles.page}>
    <View style={styles.header}><Pressable accessibilityRole="button" onPress={close}><Text style={[styles.back, { color: colors.primary }]}>{t(fromPractice ? "К практике" : "‹ Сегодня")}</Text></Pressable><Text style={{ color: colors.muted }}>{t("Осталось:")} {queue.length}</Text></View>
    {progress}
    <View style={[styles.card, { backgroundColor: colors.surface, borderColor: colors.border }]}>
      <Text style={[styles.word, { color: colors.text }]}>{current.prompt}</Text>
      {current.context ? <Text style={[styles.context, { color: colors.muted }]}>{current.context}</Text> : null}
      {revealed ? <><View style={[styles.answer, { borderTopColor: colors.border }]}><Text style={[styles.translation, { color: colors.primary }]}>{current.answer}</Text></View><Text style={[styles.prompt, { color: colors.text }]}>{t("Насколько легко вспомнилось?")}</Text><View style={styles.grades}>{(current.course_id === 'es' ? spanishGrades : grades).map(item => <Pressable key={item.id} accessibilityRole="button" accessibilityState={{ disabled: loading || refreshRequired }} disabled={loading || refreshRequired} onPress={() => grade(item.id)} style={({ pressed }) => [styles.grade, { borderColor: colors.border, opacity: pressed || loading || refreshRequired ? .55 : 1 }]}><Text style={[styles.gradeLabel, { color: colors.text }]}>{item.label}</Text>{!!item.hint && <Text style={{ color: colors.muted, fontSize: 11 }}>{item.hint}</Text>}</Pressable>)}</View></>
      : <Action title={t(current.course_id === 'es' ? "Показать ответ" : "Показать перевод")} colors={colors} onPress={() => setRevealed(true)} />}
    </View>
    {!!error && <Text accessibilityRole="alert" style={{ color: colors.danger }}>{error}</Text>}
    {refreshRequired && <Action title={t("Обновить очередь")} colors={colors} onPress={() => void load()} />}
    <Text style={[styles.note, { color: colors.muted }]}>{t("Оценка меняет дату следующего повторения. До показа ответа выбрать её нельзя.")}</Text>
  </ScrollView>;
}

function Action({ title, colors, onPress }: { title: string; colors: Colors; onPress: () => void }) {
  return <Pressable accessibilityRole="button" onPress={onPress} style={({ pressed }) => [styles.action, { backgroundColor: colors.primary, opacity: pressed ? .65 : 1 }]}><Text style={[styles.actionText, { color: colors.onPrimary }]}>{title}</Text></Pressable>;
}

const styles = StyleSheet.create({
  historyLink: { minHeight: 44, alignSelf: 'flex-start', justifyContent: 'center' }, summary: { borderWidth: 1, borderRadius: 16, padding: 14, gap: 5, alignSelf: 'stretch' }, page: { flexGrow: 1, padding: 20, gap: 16 }, center: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 28, gap: 14 }, header: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }, back: { fontSize: 16, fontWeight: '800', paddingVertical: 8 }, eyebrow: { fontSize: 12, fontWeight: '900', letterSpacing: 1 }, card: { borderWidth: 1, borderRadius: 24, padding: 22, gap: 18 }, word: { fontSize: 36, fontWeight: '900', textAlign: 'center' }, context: { fontSize: 16, lineHeight: 24, textAlign: 'center' }, answer: { borderTopWidth: 1, paddingTop: 18 }, translation: { fontSize: 24, fontWeight: '900', textAlign: 'center' }, prompt: { fontWeight: '800', textAlign: 'center' }, grades: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 }, grade: { width: '48%', minHeight: 62, borderWidth: 1, borderRadius: 13, alignItems: 'center', justifyContent: 'center' }, gradeLabel: { fontWeight: '800' }, action: { minHeight: 50, borderRadius: 14, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 18 }, actionText: { fontWeight: '900' }, note: { fontSize: 12, lineHeight: 18 }, title: { fontSize: 28, fontWeight: '900', textAlign: 'center' }, copy: { fontSize: 15, lineHeight: 22, textAlign: 'center' }, emoji: { fontSize: 50 },
});
