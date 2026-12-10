import { useCallback, useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import type { Session } from '@supabase/supabase-js';
import { answerPackageLesson, loadPackageLesson, loadPackageNext, type PackageActivity, type PackageAnswer, type PackageLesson, type PackageNext } from '../lib/api';
import { t } from '../lib/locale';
import type { Colors } from '../theme';

export function PackageLessonScreen({ activity, session, colors, onClose, onOpenNext }: {
  activity: PackageActivity; session: Session; colors: Colors; onClose: () => void; onOpenNext: (activity: PackageActivity) => void;
}) {
  const { course_id, activity_id } = activity;
  const token = session.access_token;
  const generation = useRef(0);
  const submitLock = useRef(false);
  const [lesson, setLesson] = useState<PackageLesson | null>(null);
  const [answer, setAnswer] = useState<PackageAnswer | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const [next, setNext] = useState<PackageNext | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [checkingNext, setCheckingNext] = useState(false);
  const [error, setError] = useState('');
  const [nextError, setNextError] = useState('');
  const loadNext = useCallback(async (id: number) => {
    setNextError(''); setCheckingNext(true);
    try {
      const result = await loadPackageNext({ course_id, activity_id }, token);
      if (id === generation.current) setNext(result);
    } catch {
      if (id === generation.current) setNextError(t("Не удалось выполнить запрос."));
    } finally { if (id === generation.current) setCheckingNext(false); }
  }, [course_id, activity_id, token]);
  const load = useCallback(async () => {
    const id = ++generation.current;
    submitLock.current = false;
    setLoading(true); setSubmitting(false); setCheckingNext(false);
    setError(''); setNextError(''); setLesson(null); setSelected(null); setAnswer(null); setNext(null);
    try {
      const result = await loadPackageLesson({ course_id, activity_id }, token);
      if (id !== generation.current) return;
      setLesson(result);
      if (result.completed) void loadNext(id);
    } catch {
      if (id === generation.current) setError(t("Не удалось выполнить запрос."));
    } finally { if (id === generation.current) setLoading(false); }
  }, [course_id, activity_id, token, loadNext]);
  useEffect(() => {
    void load();
    return () => { generation.current++; };
  }, [load]);
  const complete = lesson?.completed === true || answer?.completion_saved === true;
  async function submit() {
    if (!lesson || selected === null || answer || complete || submitLock.current) return;
    const id = generation.current;
    submitLock.current = true; setSubmitting(true); setError('');
    try {
      const result = await answerPackageLesson(lesson, selected, token);
      if (id !== generation.current) return;
      setAnswer(result);
      if (result.completion_saved) void loadNext(id);
    } catch {
      if (id === generation.current) setError(t("Не удалось выполнить запрос."));
    } finally {
      if (id === generation.current) { submitLock.current = false; setSubmitting(false); }
    }
  }
  const action = (label: string, onPress: () => void, disabled = false) => <Pressable
    accessibilityRole="button" disabled={disabled} onPress={onPress}
    style={[styles.tap, { borderColor: colors.primary, opacity: disabled ? .5 : 1 }]}>
    <Text style={{ color: colors.primary, fontWeight: '800' }}>{label}</Text>
  </Pressable>;
  return <ScrollView contentContainerStyle={styles.page}>
    {action(t("Вернуться к плану"), onClose)}
    {loading && <ActivityIndicator color={colors.primary} />}
    {lesson && <><Text style={{ color: colors.muted }}>{lesson.level}</Text>
      <Text accessibilityRole="header" style={[styles.title, { color: colors.text }]}>{lesson.title}</Text>
    </>}
    {error && <View style={styles.group}><Text accessibilityRole="alert" style={{ color: colors.danger }}>{error}</Text>
      {action(t("Повторить"), () => void (lesson ? submit() : load()))}
    </View>}
    {lesson && !complete && <View style={styles.group}>
      <Text style={{ color: colors.text, fontSize: 17, fontWeight: '800' }}>{lesson.question.prompt}</Text>
      {lesson.question.options.map((label, index) => <Pressable key={index} accessibilityRole="radio"
        accessibilityState={{ checked: selected === index, disabled: submitting || !!answer }}
        onPress={() => setSelected(index)} disabled={submitting || !!answer}
        style={[styles.tap, { borderColor: selected === index ? colors.primary : colors.border, backgroundColor: colors.surface }]}>
        <Text style={{ color: colors.text }}>{label}</Text>
      </Pressable>)}
      {!answer && action(t("Проверить"), () => void submit(), selected === null || submitting)}
      {answer && <><Text accessibilityLiveRegion="polite" style={{ color: colors.muted }}>{answer.explanation}</Text>
        {action(t("Повторить"), () => { setAnswer(null); setError(''); setSelected(null); })}
      </>}
    </View>}
    {complete && <View style={styles.group}>
      <Text accessibilityLiveRegion="polite" style={{ fontSize: 19, fontWeight: '800', color: colors.success }}>{t("Урок завершён")}</Text>
      {!!answer?.explanation && <Text style={{ color: colors.muted }}>{answer.explanation}</Text>}
      {checkingNext && <ActivityIndicator color={colors.primary} />}
      {nextError && <><Text accessibilityRole="alert" style={{ color: colors.danger }}>{nextError}</Text>
        {action(t("Повторить"), () => void loadNext(generation.current), checkingNext)}</>}
      {next && action(`${t("Следующий урок")} · ${next.title}`, () => onOpenNext(next))}
    </View>}
  </ScrollView>;
}
const styles = StyleSheet.create({
  page: { padding: 20, paddingBottom: 38, gap: 12 },
  group: { gap: 8 }, title: { fontSize: 28, fontWeight: '900' },
  tap: { minHeight: 44, justifyContent: 'center', borderWidth: 1, borderRadius: 12, padding: 12 },
});
