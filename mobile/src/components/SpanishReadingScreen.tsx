import { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import type { Session } from '@supabase/supabase-js';

import { checkCourseReading, loadCourseReading, type ReadingQuizResult, type SpanishCourseReading } from '../lib/api';
import { playAudioOrSpeech, stopPlayback } from '../lib/audio';
import { t } from '../lib/locale';
import type { Colors } from '../theme';

export function SpanishReadingScreen({ activityId, session, colors, onClose }: {
  activityId: string; session: Session; colors: Colors; onClose: () => void;
}) {
  const [text, setText] = useState<SpanishCourseReading | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [loadError, setLoadError] = useState(false);
  const [error, setError] = useState('');
  const [audioError, setAudioError] = useState('');
  const [playing, setPlaying] = useState(false);
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [result, setResult] = useState<ReadingQuizResult | null>(null);
  const [sending, setSending] = useState(false);
  const busy = useRef(false);
  const mounted = useRef(false);
  const ref = { course_id: 'es' as const, activity_id: activityId };
  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; stopPlayback(); };
  }, []);
  useEffect(() => {
    let active = true;
    setLoadError(false);
    loadCourseReading({ course_id: 'es', activity_id: activityId }, session.access_token)
      .then((value) => { if (active) setText(value); })
      .catch(() => { if (active) setLoadError(true); });
    return () => { active = false; };
  }, [activityId, attempt, session.access_token]);

  const complete = Boolean(text?.questions.every((q) => Number.isInteger(answers[q.id])));
  async function check() {
    if (!text || !complete || busy.current) return;
    busy.current = true;
    setSending(true);
    setError('');
    try {
      const feedback = await checkCourseReading(ref, answers, session.access_token);
      if (mounted.current) {
        setResult(feedback);
        if (feedback.completion_saved) setText((current) => current && { ...current, completed: true });
      }
    } catch {
      if (mounted.current) setError(t("Не удалось проверить ответы. Попробуй ещё раз."));
    } finally {
      busy.current = false;
      if (mounted.current) setSending(false);
    }
  }

  function play(speed: 'normal' | 'slow') {
    if (!text) return;
    setAudioError('');
    playAudioOrSpeech({
      mediaPath: text.audio[speed], fallbackText: text.paragraphs.join(' '),
      language: 'es-ES', speechRate: speed === 'slow' ? 0.72 : 1,
      onStart: () => setPlaying(true), onDone: () => setPlaying(false), onError: setAudioError,
    });
  }

  return <ScrollView contentContainerStyle={styles.page}>
    <Button label={t("Назад")} colors={colors} onPress={onClose} />
    {!text && (loadError
      ? <><Text accessibilityRole="alert" style={{ color: colors.danger }}>{t("Не удалось открыть текст.")}</Text><Button label={t("Попробовать ещё раз")} colors={colors} onPress={() => setAttempt((n) => n + 1)} /></>
      : <ActivityIndicator color={colors.primary} />)}
    {text && <>
      <Text style={{ color: colors.primary }}>{text.level} · {text.minutes} {t("мин.")}{text.completed ? ' · ✓' : ''}</Text>
      <Text accessibilityRole="header" style={[styles.title, { color: colors.text }]}>{text.title_es}</Text>
      <Text style={{ color: colors.muted }}>{text.title}</Text>
      <View style={styles.audio}>
        <Button label={t("Слушать")} colors={colors} onPress={() => play('normal')} />
        <Button label={t("Медленно")} colors={colors} onPress={() => play('slow')} />
        {playing && <Button label={t("Остановить")} colors={colors} onPress={() => { stopPlayback(); setPlaying(false); }} />}
      </View>
      {!!audioError && <Text accessibilityRole="alert" style={{ color: colors.danger }}>{audioError}</Text>}
      {text.paragraphs.map((paragraph, i) => <Text key={i} style={[styles.paragraph, { color: colors.text }]}>{paragraph}</Text>)}
      {!!text.glossary.length && <View style={[styles.card, { borderColor: colors.border }]}>
        <Text accessibilityRole="header" style={[styles.heading, { color: colors.text }]}>{t("Слова из текста")}</Text>
        {text.glossary.map(({ term, translation }) => <Text key={term} style={{ color: colors.text }}>{term} · {translation}</Text>)}
      </View>}
      {result ? <View accessibilityLiveRegion="polite" style={[styles.card, { borderColor: colors.border }]}>
        <Text accessibilityRole="header" style={[styles.heading, { color: colors.text }]}>{result.completion_saved ? t("Текст пройден") : t("Попробовать ещё раз")} · {result.score}/{result.total}</Text>
        {result.results.filter((item) => !item.is_correct).map((item) => <View key={item.id} style={styles.question}>
          <Text style={[styles.heading, { color: colors.text }]}>{item.prompt}</Text>
          <Text style={{ color: colors.danger }}>{item.selected_text}</Text>
          <Text style={{ color: colors.primary }}>{item.correct_text}</Text>
          <Text style={{ color: colors.muted }}>{item.explanation}</Text>
        </View>)}
        <Button label={t(result.passed ? "Назад" : "Попробовать ещё раз")} colors={colors} primary onPress={result.passed ? onClose : () => { setAnswers({}); setResult(null); }} />
      </View> : <>
        <Text accessibilityRole="header" style={[styles.heading, { color: colors.text }]}>{t("Проверить понимание")}</Text>
        {text.questions.map((question) => <View key={question.id} style={[styles.card, { borderColor: colors.border }]}>
          <Text style={[styles.heading, { color: colors.text }]}>{question.prompt}</Text>
          {question.options.map((option, i) => <Button key={i} label={option} selected={answers[question.id] === i}
            colors={colors} disabled={sending} onPress={() => setAnswers((current) => ({ ...current, [question.id]: i }))} />)}
        </View>)}
        {!!error && <Text accessibilityRole="alert" style={{ color: colors.danger }}>{error}</Text>}
        <Button label={t("Проверить ответы")} colors={colors} primary disabled={!complete || sending} onPress={() => { void check(); }} />
        {sending && <ActivityIndicator color={colors.primary} />}
      </>}
    </>}
  </ScrollView>;
}

function Button({ label, colors, onPress, selected, primary, disabled }: {
  label: string; colors: Colors; onPress: () => void; selected?: boolean; primary?: boolean; disabled?: boolean;
}) {
  return <Pressable onPress={onPress} disabled={disabled} accessibilityRole={selected === undefined ? "button" : "radio"}
    accessibilityState={{ disabled, checked: selected }}
    style={({ pressed }) => [styles.button, {
      backgroundColor: primary || selected ? colors.primary : colors.surface,
      borderColor: selected ? colors.primary : colors.border, opacity: disabled ? 0.55 : pressed ? 0.75 : 1,
    }]}><Text style={{ color: primary || selected ? colors.onPrimary : colors.text, fontWeight: '700' }}>{label}</Text></Pressable>;
}
const styles = StyleSheet.create({
  page: { padding: 20, paddingBottom: 44, gap: 14 },
  title: { fontSize: 28, lineHeight: 34, fontWeight: '800' },
  paragraph: { fontSize: 18, lineHeight: 28 },
  audio: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  question: { gap: 6 },
  heading: { fontSize: 17, fontWeight: '700' },
  card: { padding: 14, gap: 10, borderWidth: 1, borderRadius: 16 },
  button: { minHeight: 44, padding: 12, justifyContent: 'center', borderWidth: 1, borderRadius: 12 },
});
