import { t } from '../lib/locale';
import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import type { Session } from '@supabase/supabase-js';

import {
  applySpanishLessonAction,
  loadSpanishLesson,
  type SpanishLessonDetail,
} from '../lib/api';
import { playAudioOrSpeech, stopPlayback } from '../lib/audio';
import type { Colors } from '../theme';

export function SpanishLessonScreen({
  lessonId,
  session,
  colors,
  onClose,
}: {
  lessonId: string;
  session: Session;
  colors: Colors;
  onClose: () => void;
}) {
  const [lesson, setLesson] = useState<SpanishLessonDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [answers, setAnswers] = useState<Record<string, number>>({});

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
    void load();
    return () => stopPlayback();
  }, [load]);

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
        <Text style={[styles.back, { color: colors.primary }]}>{t("‹ К урокам")}</Text>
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

          {lesson.questions.map((q) => (
            <View key={q.id} style={[styles.card, { backgroundColor: colors.surface, borderColor: colors.border }]}>
              <Text style={[styles.section, { color: colors.text }]}>{q.prompt}</Text>
              {q.options.map((option, idx) => {
                const chosen = answers[q.id];
                const isSelected = chosen === idx;
                const isRight = chosen !== undefined && idx === q.correct_index;
                return (
                  <Pressable
                    key={option}
                    accessibilityRole="button"
                    onPress={() => setAnswers((cur) => ({ ...cur, [q.id]: idx }))}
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
            </View>
          ))}

          <View style={styles.controls}>
            <Pressable
              accessibilityRole="button"
              disabled={saving}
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
