import { useCallback, useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Modal, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { gradeCheckpoint, listCheckpoints, loadCheckpoint, type CheckpointCourse, type CheckpointDetail, type CheckpointList, type CheckpointRef, type CheckpointResult } from '../lib/api';
import { format, t } from '../lib/locale';
import type { Colors } from '../theme';

export function CheckpointScreen({ course, level, token, colors, onClose }: {
  course: CheckpointCourse; level?: string; token: string; colors: Colors; onClose: () => void;
}) {
  const [list, setList] = useState<CheckpointList | null>(null);
  const [current, setCurrent] = useState<CheckpointRef | null>(null);
  const [detail, setDetail] = useState<CheckpointDetail | null>(null);
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [result, setResult] = useState<CheckpointResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const scroll = useRef<ScrollView>(null);
  const request = useRef(0);
  const pendingSubmit = useRef(false);
  const refresh = useCallback(async () => {
    const id = ++request.current;
    setLoading(true); setError('');
    try {
      const loaded = await listCheckpoints(course, level, token);
      if (request.current === id) setList(loaded);
    } catch (reason) {
      if (request.current === id) setError(reason instanceof Error ? reason.message : t("Не удалось выполнить запрос."));
    } finally { if (request.current === id) setLoading(false); }
  }, [course, level, token]);

  useEffect(() => {
    setCurrent(null); setDetail(null); setResult(null); setAnswers({}); setList(null); setSubmitting(false);
    void refresh();
    return () => { request.current++; pendingSubmit.current = false; };
  }, [refresh]);

  const open = async (ref: CheckpointRef) => {
    const id = ++request.current;
    setCurrent(ref); setDetail(null); setResult(null); setAnswers({}); setError(''); setLoading(true);
    try {
      const loaded = await loadCheckpoint(ref, token);
      if (request.current === id) setDetail(loaded);
    } catch (reason) {
      if (request.current === id) setError(reason instanceof Error ? reason.message : t("Не удалось выполнить запрос."));
    } finally { if (request.current === id) setLoading(false); }
  };

  const back = () => {
    request.current++;
    pendingSubmit.current = false;
    if (!current) { onClose(); return; }
    setCurrent(null); setDetail(null); setResult(null); setAnswers({}); setError(''); setLoading(false); setSubmitting(false);
  };
  const submit = async (retrySaving = false) => {
    if (!detail || (result && !(retrySaving && result.completion_status === 'unconfirmed')) || pendingSubmit.current || !detail.questions.every(q => Number.isInteger(answers[q.key]))) return;
    const id = ++request.current;
    pendingSubmit.current = true;
    setSubmitting(true); setError('');
    try {
      const graded = await gradeCheckpoint(detail, answers, token);
      if (request.current === id) {
        setResult(graded);
        if (graded.completion_status === 'saved' && graded.completed_on) {
          setList(previous => previous && ({
            ...previous,
            checkpoints: previous.checkpoints.map(item => item.unit_id === detail.unit_id
              ? { ...item, completed_on: graded.completed_on }
              : item),
          }));
        }
        scroll.current?.scrollTo({ y: 0, animated: false });
      }
    } catch (reason) {
      if (request.current === id) setError(reason instanceof Error ? reason.message : t("Не удалось выполнить запрос."));
    } finally {
      if (request.current === id) { pendingSubmit.current = false; setSubmitting(false); }
    }
  };

  const ready = !!detail?.questions.every(q => Number.isInteger(answers[q.key]));
  const surface = { backgroundColor: colors.surface, borderColor: colors.border };
  return <Modal animationType="slide" onRequestClose={back} accessibilityViewIsModal>
    <SafeAreaView style={{ flex: 1, backgroundColor: colors.background }}>
      <ScrollView ref={scroll} key={current?.unit_id ?? 'list'} contentContainerStyle={styles.page}>
        <Pressable accessibilityRole="button" onPress={back} style={styles.tap}><Text style={[styles.link, { color: colors.primary }]}>{t("Назад")}</Text></Pressable>
        <Text style={{ color: colors.primary, fontWeight: '800' }}>{course === 'es' ? t("Испанский") : t("Польский")}{list?.level ? ` · ${list.level}` : ''}</Text>
        <Text accessibilityRole="header" style={[styles.title, { color: colors.text }]}>{current?.title ?? t("Проверка блока")}</Text>
        <Text style={{ color: colors.muted }}>{t("Результат не меняет прогресс уроков.")}</Text>
        {loading && <ActivityIndicator color={colors.primary} />}
        {!!error && <View style={[styles.card, surface]}><Text accessibilityRole="alert" style={{ color: colors.danger }}>{error}</Text>
          <Pressable accessibilityRole="button" onPress={() => detail ? void submit(result?.completion_status === 'unconfirmed') : current ? void open(current) : void refresh()} style={styles.tap}><Text style={[styles.link, { color: colors.primary }]}>{t("Повторить")}</Text></Pressable>
          {detail && <Pressable accessibilityRole="button" onPress={() => void open(detail)} style={styles.tap}><Text style={[styles.link, { color: colors.primary }]}>{t("Загрузить вопросы заново")}</Text></Pressable>}
        </View>}
        {!current && list?.checkpoints.map(ref => <Pressable key={ref.unit_id} accessibilityRole="button" onPress={() => void open(ref)} style={[styles.card, surface]}>
          <Text style={[styles.heading, { color: colors.text }]}>{ref.title}</Text>
          <Text style={{ color: colors.muted }}>{format("Вопросов: {0}", ref.question_count)}</Text>
          {!!ref.completed_on && <Text style={{ color: colors.success }}>{t("Блок освоен")}</Text>}
        </Pressable>)}
        {!current && list?.completion_status === 'unconfirmed' && <Text style={{ color: colors.muted }}>{t("Сохранённые результаты пока недоступны.")}</Text>}
        {!current && list?.checkpoints.length === 0 && <Text style={{ color: colors.muted }}>{t("На этом уровне пока нет проверок блока.")}</Text>}
        {result && <View style={[styles.card, surface]}>
          <Text accessibilityLiveRegion="polite" style={[styles.heading, { color: colors.text }]}>{result.passed ? t("Блок освоен") : t("Результат")} · {result.score} / {result.total}</Text>
          {result.completion_status === 'saved' && <Text style={{ color: colors.success }}>{t("Сохранено в аккаунте.")}</Text>}
          {result.passed && result.completion_status !== 'saved' && <Text style={{ color: colors.muted }}>{result.completion_status === 'unconfirmed'
            ? t("Сохранение в аккаунте не подтверждено.") : t("Результат не сохранён.")}</Text>}
          {result.completion_status === 'unconfirmed' && <Pressable accessibilityRole="button"
            accessibilityState={{ busy: submitting, disabled: submitting }} disabled={submitting}
            onPress={() => void submit(true)} style={styles.tap}>
            <Text style={[styles.link, { color: colors.primary }]}>{t("Повторить сохранение")}</Text>
          </Pressable>}
          {!result.passed && <Pressable accessibilityRole="button" onPress={() => { setResult(null); setAnswers({}); }} style={styles.tap}><Text style={[styles.link, { color: colors.primary }]}>{t("Попробовать снова")}</Text></Pressable>}
        </View>}
        {detail?.questions.map((question, index) => {
          const feedback = result?.questions[index];
          return <View key={question.key} style={[styles.card, surface]}>
            <Text style={{ color: colors.muted }}>{question.subject}</Text>
            <Text accessibilityRole="header" style={[styles.heading, { color: colors.text }]}>{index + 1}. {question.prompt}</Text>
            {question.options.map((option, i) => {
              const selected = answers[question.key] === i;
              return <Pressable key={i} accessibilityRole="radio" accessibilityState={{ checked: selected, disabled: !!result || submitting }} disabled={!!result || submitting}
                onPress={() => setAnswers(previous => ({ ...previous, [question.key]: i }))}
                style={[styles.option, { borderColor: selected ? colors.primary : colors.border }]}>
                <Text style={{ color: colors.text }}>{selected ? '◉ ' : '○ '}{option}</Text>
              </Pressable>;
            })}
            {feedback && !feedback.correct && <Text selectable style={{ color: colors.muted }}>{format("Правильный ответ: {0}", question.options[feedback.correct_index])}</Text>}
          </View>;
        })}
        {detail && !result && <Pressable accessibilityRole="button" accessibilityState={{ disabled: !ready || submitting, busy: submitting }}
          disabled={!ready || submitting} onPress={() => void submit()}
          style={[styles.option, { backgroundColor: colors.primary, borderColor: colors.primary, opacity: ready ? 1 : .55 }]}>
          <Text style={[styles.link, { color: colors.onPrimary }]}>{t("Проверить ответы")}</Text>
        </Pressable>}
      </ScrollView>
    </SafeAreaView>
  </Modal>;
}

const styles = StyleSheet.create({
  page: { padding: 20, paddingBottom: 36, gap: 12 },
  title: { fontSize: 28, fontWeight: '900' }, heading: { fontSize: 17, fontWeight: '800' },
  tap: { minHeight: 44, justifyContent: 'center', alignSelf: 'flex-start' }, link: { fontWeight: '800' },
  card: { borderWidth: 1, borderRadius: 18, padding: 14, gap: 8 },
  option: { borderWidth: 1, borderRadius: 12, padding: 12, minHeight: 44, justifyContent: 'center' },
});
