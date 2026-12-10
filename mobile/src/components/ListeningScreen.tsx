import { format, t } from '../lib/locale';
import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import type { Session } from '@supabase/supabase-js';

import { checkListeningAnswer, loadListening, type ListeningAnswer, type ListeningExercise } from '../lib/api';
import { playAudioOrSpeech, stopPlayback } from '../lib/audio';
import { RequestGate } from '../lib/request-gate';
import type { Colors } from '../theme';

const speeds = [0.75, 1, 1.15] as const;

export function ListeningScreen({ session, colors, onClose, onlyLevel }: { session: Session; colors: Colors; onClose: () => void; onlyLevel?: string }) {
  const [items, setItems] = useState<ListeningExercise[]>([]); const [exercise, setExercise] = useState<ListeningExercise | null>(null);
  const [speed, setSpeed] = useState<number>(1); const [speaking, setSpeaking] = useState(false);
  const [showTranscript, setShowTranscript] = useState(false);
  const [answers, setAnswers] = useState<Record<string, ListeningAnswer>>({}); const [loading, setLoading] = useState(true); const [error, setError] = useState('');
  const [requests] = useState(() => new RequestGate());
  const load = useCallback(async () => { requests.invalidate(); setLoading(true); setError(''); try { const rows = await loadListening(session.access_token); setItems(rows.filter((item) => item.delivery === 'device_tts' && (!onlyLevel || item.level === onlyLevel))); } catch { setError(t("Не удалось загрузить аудирование.")); } finally { setLoading(false); } }, [session.access_token, requests, onlyLevel]);
  useEffect(() => { void load(); return () => { requests.invalidate(); stopPlayback(); }; }, [load, requests]);

  function speak(text: string, mediaPath?: string | null) {
    playAudioOrSpeech({
      mediaPath,
      fallbackText: text,
      language: 'pl-PL',
      rate: speed,
      onStart: () => setSpeaking(true),
      onDone: () => setSpeaking(false),
      onError: (msg) => { setSpeaking(false); setError(msg); },
    });
  }
  async function answer(questionId: string, selectedIndex: number) {
    if (!exercise || answers[questionId]) return;
    const ticket = requests.begin(); if (ticket === null) return;
    setLoading(true); setError('');
    try {
      const result = await checkListeningAnswer(exercise.id, questionId, selectedIndex, session.access_token);
      if (requests.isCurrent(ticket)) setAnswers((current) => ({ ...current, [questionId]: result }));
    } catch { if (requests.isCurrent(ticket)) setError(t("Ответ не проверился. Попробуйте снова.")); }
    finally { if (requests.finish(ticket)) setLoading(false); }
  }
  function leaveExercise() { requests.invalidate(); stopPlayback(); setExercise(null); setAnswers({}); setError(''); setLoading(false); setSpeaking(false); setShowTranscript(false); }
  function choose(item: ListeningExercise) { requests.invalidate(); setLoading(false); stopPlayback(); setExercise(item); setAnswers({}); setError(''); setSpeaking(false); setShowTranscript(false); }

  if (!exercise) return <ScrollView contentContainerStyle={styles.page}><Pressable accessibilityRole="button" onPress={onClose}><Text style={[styles.back, { color: colors.primary }]}>{t("‹ Сегодня")}</Text></Pressable><Text style={[styles.title, { color: colors.text }]}>{t("Аудирование")}</Text><Text style={[styles.copy, { color: colors.muted }]}>{t("Связные оригинальные записи с озвучкой Piper (или системным польским голосом в резерве).")}</Text>{loading ? <ActivityIndicator color={colors.primary} /> : items.map((item) => <Pressable accessibilityRole="button" key={item.id} onPress={() => choose(item)} style={[styles.item, { backgroundColor: colors.surface, borderColor: colors.border }]}><Text style={[styles.itemTitle, { color: colors.text }]}>{item.title}</Text><Text style={[styles.level, { color: colors.primary }]}>{item.level} · {item.questions.length} {t("задания")}{item.media?.full ? ' · Piper' : ''}</Text></Pressable>)}{!loading && !items.length && !error && <Text style={{ color: colors.muted }}>{t("Упражнения пока недоступны.")}</Text>}{!!error && <Text accessibilityRole="alert" style={{ color: colors.danger }}>{error}</Text>}</ScrollView>;

  return <ScrollView contentContainerStyle={styles.page}>
    <Pressable accessibilityRole="button" onPress={leaveExercise}><Text style={[styles.back, { color: colors.primary }]}>{t("‹ Все упражнения")}</Text></Pressable><Text style={[styles.level, { color: colors.primary }]}>{exercise.level} · {exercise.media?.full ? 'PIPER AUDIO PL‑PL' : 'SYSTEMOWY GŁOS PL‑PL'}</Text><Text style={[styles.title, { color: colors.text }]}>{exercise.title}</Text>
    <View style={styles.controls}><Pressable accessibilityRole="button" onPress={() => speaking ? (stopPlayback(), setSpeaking(false)) : speak(exercise.transcript, exercise.media?.full)} style={[styles.play, { backgroundColor: colors.primary }]}><Text style={[styles.playText, { color: colors.onPrimary }]}>{speaking ? t("■ Стоп") : t("▶ Весь текст")}</Text></Pressable>{speeds.map((rate) => <Pressable key={rate} accessibilityRole="button" accessibilityState={{ selected: speed === rate }} onPress={() => setSpeed(rate)} style={[styles.speed, { borderColor: speed === rate ? colors.primary : colors.border }]}><Text style={{ color: speed === rate ? colors.primary : colors.text, fontWeight: '800' }}>{rate}×</Text></Pressable>)}</View>
    <Text style={[styles.section, { color: colors.text }]}>{t("Фрагменты")}</Text>{exercise.fragments.map((fragment, index) => <Pressable accessibilityRole="button" key={fragment.id} onPress={() => speak(fragment.transcript, fragment.audio_path)} style={[styles.fragment, { borderColor: colors.border }]}><Text style={{ color: colors.primary, fontWeight: '900' }}>▶ {index + 1}</Text><Text style={{ color: colors.text, flex: 1 }}>{showTranscript ? fragment.transcript : format("Фрагмент {0}", index + 1)}</Text></Pressable>)}
    <View style={[styles.transcript, { backgroundColor: colors.surface, borderColor: colors.border }]}>
      <View style={styles.transcriptHeader}>
        <Text style={[styles.transcriptTitle, { color: colors.text }]}>{t("Транскрипт")}</Text>
        <Pressable accessibilityRole="button" accessibilityState={{ expanded: showTranscript }} onPress={() => setShowTranscript((visible) => !visible)} style={[styles.toggleButton, { borderColor: colors.primary }]}>
          <Text style={[styles.toggleText, { color: colors.primary }]}>{showTranscript ? t("Скрыть текст") : t("Показать текст")}</Text>
        </Pressable>
      </View>
      {showTranscript ? <Text style={[styles.transcriptText, { color: colors.text }]}>{exercise.transcript}</Text> : <Text style={[styles.copy, { color: colors.muted }]}>{t("Текст скрыт, чтобы сначала проверить понимание на слух.")}</Text>}
    </View>
    <Text style={[styles.section, { color: colors.text }]}>{t("Проверка понимания")}</Text>{exercise.questions.map((question) => <View key={question.id} style={[styles.question, { borderColor: colors.border }]}><Text style={[styles.questionTitle, { color: colors.text }]}>{question.prompt}</Text>{question.options.map((option, index) => <Pressable key={option} accessibilityRole="button" disabled={!!answers[question.id] || loading} onPress={() => answer(question.id, index)} style={[styles.option, { borderColor: answers[question.id]?.correct_index === index ? colors.success : colors.border }]}><Text style={{ color: colors.text }}>{option}</Text></Pressable>)}{answers[question.id] && <View accessibilityRole="alert"><Text style={{ color: answers[question.id].correct ? colors.success : colors.danger, fontWeight: '900' }}>{answers[question.id].correct ? t("Верно") : t("Неверно")}</Text><Text style={{ color: colors.muted }}>{answers[question.id].explanation}</Text></View>}</View>)}
    {!!error && <Text accessibilityRole="alert" style={{ color: colors.danger }}>{error}</Text>}<Text style={[styles.note, { color: colors.muted }]}>{t("Качество и доступность голоса зависят от устройства. На iPhone выключите беззвучный режим, если звука нет.")}</Text>
  </ScrollView>;
}

const styles = StyleSheet.create({
  page: { padding: 20, paddingBottom: 40, gap: 14 }, back: { fontSize: 15, fontWeight: '800', paddingVertical: 8 }, title: { fontSize: 30, lineHeight: 38, fontWeight: '900' }, copy: { fontSize: 15, lineHeight: 22 }, item: { borderWidth: 1, borderRadius: 18, padding: 17, gap: 5 }, itemTitle: { fontSize: 18, fontWeight: '800' }, level: { fontSize: 12, fontWeight: '900', letterSpacing: .4 }, controls: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 }, play: { minHeight: 46, borderRadius: 13, paddingHorizontal: 18, alignItems: 'center', justifyContent: 'center' }, playText: { fontWeight: '900' }, speed: { minHeight: 46, minWidth: 58, borderWidth: 1, borderRadius: 13, alignItems: 'center', justifyContent: 'center' }, section: { fontSize: 20, fontWeight: '900', marginTop: 5 }, fragment: { flexDirection: 'row', borderWidth: 1, borderRadius: 14, padding: 14, gap: 12, alignItems: 'flex-start' }, transcript: { borderWidth: 1, borderRadius: 18, padding: 18, gap: 10 }, transcriptHeader: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: 10 }, transcriptTitle: { fontSize: 20, fontWeight: '900' }, toggleButton: { borderWidth: 1, borderRadius: 11, paddingHorizontal: 12, paddingVertical: 8 }, toggleText: { fontSize: 13, fontWeight: '800' }, transcriptText: { fontSize: 17, lineHeight: 27 }, question: { borderWidth: 1, borderRadius: 18, padding: 16, gap: 10 }, questionTitle: { fontSize: 17, fontWeight: '800', lineHeight: 24 }, option: { minHeight: 48, borderWidth: 1, borderRadius: 12, padding: 13, justifyContent: 'center' }, note: { fontSize: 12, lineHeight: 18 },
});
