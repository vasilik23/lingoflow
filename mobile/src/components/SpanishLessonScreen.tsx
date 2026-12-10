import { t } from '../lib/locale';
import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import type { Session } from '@supabase/supabase-js';

import {
  applySpanishLessonAction,
  checkAnswer,
  loadSpanishLesson,
  loadLessonContinuation,
  type AnswerResult,
  type NextCourseMaterial,
  type SpanishLessonDetail,
} from '../lib/api';
import { playAudioOrSpeech, stopPlayback } from '../lib/audio';
import { RequestGate } from '../lib/request-gate';
import type { Colors } from '../theme';

export function SpanishLessonScreen({
  lessonId,
  session,
  colors,
  onClose,
  fromToday = false,
  onOpenNext,
}: {
  lessonId: string;
  session: Session;
  colors: Colors;
  onClose: () => void;
  fromToday?: boolean;
  onOpenNext?: (target: NextCourseMaterial) => void;
}) {
  const [lesson, setLesson] = useState<SpanishLessonDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [nextMaterial, setNextMaterial] = useState<NextCourseMaterial | null>(null);
  const [answers, setAnswers] = useState<Record<string, { selected: number; result: AnswerResult }>>({});
  const [checking, setChecking] = useState(false);
  const [answerRequests] = useState(() => new RequestGate());

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      setLesson(await loadSpanishLesson(lessonId, session.access_token));
    } catch {
      setError(t("Не удалось загрузить урок испанского."));
    } finally {
      setLoading(false);
    }
  }, [lessonId, session.access_token]);

  useEffect(() => {
    setChecking(false);
    void load();
    return () => { answerRequests.invalidate(); stopPlayback(); };
  }, [load, answerRequests]);

  const completed = Boolean(lesson?.state.completed);
  const canOpenNext = Boolean(onOpenNext);
  useEffect(() => {
    if (!completed || !canOpenNext) return;
    let active = true;
    void loadLessonContinuation('es', lessonId, session.access_token).then(target => {
      if (active) setNextMaterial(target);
    }).catch(() => { /* The saved result remains valid if the next step cannot load. */ });
    return () => { active = false; };
  }, [completed, canOpenNext, lessonId, session.access_token]);

  async function submitAnswer(questionId: string, position: number, selected: number) {
    if (!lesson) return;
    const ticket = answerRequests.begin();
    if (ticket === null) return;
    setChecking(true);
    setError('');
    try {
      const result = await checkAnswer(lesson.id, position, { selected_index: selected }, session.access_token, 'es');
      if (answerRequests.isCurrent(ticket)) setAnswers((current) => ({ ...current, [questionId]: { selected, result } }));
    } catch {
      if (answerRequests.isCurrent(ticket)) setError(t("Не удалось проверить ответ."));
    } finally {
      if (answerRequests.finish(ticket)) setChecking(false);
    }
  }

  async function runAction(action: 'finish' | 'save' | 'unsave' | 'review') {
    if (!lesson || saving) return;
    setSaving(true);
    setError('');
    try {
      const nextState = await applySpanishLessonAction(lesson.id, action, session.access_token);
      setLesson((current) => (current ? { ...current, state: nextState } : current));
    } catch {
      setError(t("Не удалось сохранить прогресс урока."));
    } finally {
      setSaving(false);
    }
  }

  return (
    <ScrollView contentContainerStyle={styles.page}>
      <Pressable accessibilityRole="button" onPress={onClose}>
        <Text style={[styles.back, { color: colors.primary }]}>{fromToday ? t("‹ Сегодня") : t("‹ К урокам")}</Text>
      </Pressable>

      {loading && <ActivityIndicator color={colors.primary} />}
      {!!error && <Text accessibilityRole="alert" style={{ color: colors.danger }}>{error}</Text>}

      {lesson && (
        <>
          <Text style={[styles.level, { color: colors.primary }]}>{lesson.level} · ESPAÑOL</Text>
          <Text style={[styles.title, { color: colors.text }]}>{lesson.title}</Text>
          <Text style={[styles.copy, { color: colors.muted }]}>{lesson.summary}</Text>

          <View style={[styles.card, { backgroundColor: colors.surface, borderColor: colors.border }]}>
            <Text style={[styles.section, { color: colors.text }]}>{t("Диалог")}</Text>
            {lesson.dialogue.map((line, idx) => (
              <Text key={idx} style={[styles.dialogueLine, { color: colors.text }]}>{line}</Text>
            ))}
            <View style={styles.controls}>
              <Pressable
                accessibilityRole="button"
                onPress={() =>
                  playAudioOrSpeech({
                    mediaPath: lesson.audio.dialogue_normal,
                    fallbackText: lesson.dialogue.join(' '),
                    language: 'es-ES',
                  })
                }
                style={[styles.play, { backgroundColor: colors.primary }]}
              >
                <Text style={[styles.playText, { color: colors.onPrimary }]}>{t("▶ Слушать (1×)")}</Text>
              </Pressable>
              <Pressable
                accessibilityRole="button"
                onPress={() =>
                  playAudioOrSpeech({
                    mediaPath: lesson.audio.dialogue_slow,
                    fallbackText: lesson.dialogue.join(' '),
                    language: 'es-ES',
                    speechRate: 0.8,
                  })
                }
                style={[styles.secondaryBtn, { borderColor: colors.border }]}
              >
                <Text style={{ color: colors.text, fontWeight: '800' }}>{t("▶ Медленно")}</Text>
              </Pressable>
            </View>
          </View>

          {!!lesson.grammar_note && (
            <View style={[styles.card, { backgroundColor: colors.surface, borderColor: colors.border }]}>
              <Text style={[styles.section, { color: colors.text }]}>{t("Грамматика")}</Text>
              <Text style={[styles.copy, { color: colors.text }]}>{lesson.grammar_note}</Text>
            </View>
          )}

          {lesson.vocab.length > 0 && (
            <View style={[styles.card, { backgroundColor: colors.surface, borderColor: colors.border }]}>
              <Text style={[styles.section, { color: colors.text }]}>{t("Фразы урока")}</Text>
              {lesson.vocab.map((entry, idx) => (
                <Text key={idx} style={[styles.copy, { color: colors.text }]}>
                  <Text style={{ fontWeight: '800' }}>{entry.phrase}</Text> — {entry.translation}
                </Text>
              ))}
            </View>
          )}

          {lesson.questions.map((q, position) => (
            <View key={q.id} style={[styles.card, { backgroundColor: colors.surface, borderColor: colors.border }]}>
              <Text style={[styles.section, { color: colors.text }]}>{q.prompt}</Text>
              {q.options.map((option, idx) => {
                const answer = answers[q.id];
                const isSelected = answer?.selected === idx;
                const isRight = answer?.result.correct_index === idx;
                return (
                  <Pressable
                    key={option}
                    accessibilityRole="button"
                    accessibilityState={{ selected: isSelected, disabled: checking }}
                    disabled={checking}
                    onPress={() => void submitAnswer(q.id, position, idx)}
                    style={[
                      styles.option,
                      {
                        borderColor: isRight ? colors.success : isSelected ? colors.danger : colors.border,
                      },
                    ]}
                  >
                    <Text style={{ color: colors.text }}>{option}</Text>
                  </Pressable>
                );
              })}
              {answers[q.id] && (
                <Text accessibilityLiveRegion="polite" style={{ color: colors.text }}>
                  {answers[q.id].result.correct ? t("Верно") : t("Неверно")}. {answers[q.id].result.explanation}
                </Text>
              )}
            </View>
          ))}

          <View style={styles.controls}>
            <Pressable
              accessibilityRole="button"
              disabled={saving || checking || lesson.state.completed}
              onPress={() => void runAction('finish')}
              style={[styles.play, { backgroundColor: colors.primary }]}
            >
              <Text style={[styles.playText, { color: colors.onPrimary }]}>
                {lesson.state.completed ? t("✓ Урок пройден") : t("Завершить урок")}
              </Text>
            </Pressable>
            <Pressable
              accessibilityRole="button"
              disabled={saving}
              onPress={() => void runAction(lesson.state.saved_for_review ? 'unsave' : 'save')}
              style={[styles.secondaryBtn, { borderColor: colors.border }]}
            >
              <Text style={{ color: colors.text, fontWeight: '800' }}>
                {lesson.state.saved_for_review ? t("Убрать из повторений") : t("В повторение")}
              </Text>
            </Pressable>
          </View>
          {lesson.state.completed && nextMaterial && onOpenNext && (
            <Pressable accessibilityRole="button" onPress={() => onOpenNext(nextMaterial)} style={[styles.play, { backgroundColor: colors.primary }]}>
              <Text style={[styles.playText, { color: colors.onPrimary }]}>
                {`${t(nextMaterial.kind === 'drill' ? "К тренажёру" : nextMaterial.kind === 'reading' ? "К чтению" : "Следующий урок")} · ${nextMaterial.title}`}
              </Text>
            </Pressable>
          )}
          {fromToday && lesson.state.completed && (
            <Pressable accessibilityRole="button" onPress={onClose} style={[styles.secondaryBtn, { borderColor: colors.border }]}>
              <Text style={{ color: colors.primary, fontWeight: '800' }}>{t("К плану")}</Text>
            </Pressable>
          )}
        </>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  page: { padding: 20, paddingBottom: 40, gap: 14 },
  back: { fontSize: 15, fontWeight: '800', paddingVertical: 8 },
  level: { fontSize: 12, fontWeight: '900', letterSpacing: 0.6 },
  title: { fontSize: 28, lineHeight: 34, fontWeight: '900' },
  copy: { fontSize: 15, lineHeight: 22 },
  card: { borderWidth: 1, borderRadius: 18, padding: 16, gap: 10 },
  section: { fontSize: 18, fontWeight: '800' },
  dialogueLine: { fontSize: 16, lineHeight: 24, fontWeight: '600' },
  controls: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  play: { minHeight: 46, borderRadius: 13, paddingHorizontal: 16, alignItems: 'center', justifyContent: 'center' },
  playText: { fontWeight: '900' },
  secondaryBtn: { minHeight: 46, borderWidth: 1, borderRadius: 13, paddingHorizontal: 14, alignItems: 'center', justifyContent: 'center' },
  option: { minHeight: 46, borderWidth: 1, borderRadius: 12, padding: 12, justifyContent: 'center' },
});
