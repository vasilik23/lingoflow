import { t } from '../lib/locale';
import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from 'react-native';
import type { Session } from '@supabase/supabase-js';

import {
  loadCourseCatalog,
  loadSpanishOverview,
  type CatalogCourse,
  type SpanishOverview,
} from '../lib/api';
import type { Colors } from '../theme';
import { CheckpointScreen } from './CheckpointScreen';

const LEVELS = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'] as const;

export function LearnScreen({
  session,
  colors,
  onOpenLesson,
  onOpenSpanishLesson,
  onOpenReading,
}: {
  session: Session;
  colors: Colors;
  onOpenLesson: (lessonId: string) => void;
  onOpenSpanishLesson: (lessonId: string) => void;
  onOpenReading: () => void;
}) {
  const [courseLang, setCourseLang] = useState<'pl' | 'es'>('pl');
  const [selectedLevel, setSelectedLevel] = useState<string>('A1');
  const [checkpointContext, setCheckpointContext] = useState<{ course: 'pl' | 'es'; level?: string } | null>(null);
  const [catalog, setCatalog] = useState<CatalogCourse[]>([]);
  const [spanish, setSpanish] = useState<SpanishOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const refresh = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      if (courseLang === 'pl') {
        const courses = await loadCourseCatalog();
        setCatalog(courses);
      } else {
        setSpanish(await loadSpanishOverview(session.access_token));
      }
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : t("Не удалось загрузить каталог."));
    } finally {
      setLoading(false);
    }
  }, [courseLang, session.access_token]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const activeCourse = catalog.find((item) => item.level === selectedLevel) ?? catalog[0];
  const topics = activeCourse?.topics ?? [];

  return (
    <ScrollView
      contentContainerStyle={styles.page}
      refreshControl={<RefreshControl refreshing={loading} onRefresh={refresh} tintColor={colors.primary} />}
    >
      <Text style={[styles.eyebrow, { color: colors.primary }]}>LINGOFLOW</Text>
      <Text style={[styles.title, { color: colors.text }]}>{t("Учиться")}</Text>

      <View style={styles.segmentRow}>
        {(['pl', 'es'] as const).map((code) => (
          <Pressable
            key={code}
            accessibilityRole="button"
            accessibilityState={{ selected: courseLang === code }}
            onPress={() => setCourseLang(code)}
            style={[
              styles.segment,
              {
                backgroundColor: courseLang === code ? colors.primary : colors.surface,
                borderColor: courseLang === code ? colors.primary : colors.border,
              },
            ]}
          >
            <Text style={[styles.segmentText, { color: courseLang === code ? colors.onPrimary : colors.text }]}>
              {code === 'pl' ? t("Польский A1–C2") : t("Испанский A1–B2")}
            </Text>
          </Pressable>
        ))}
      </View>

      {!!error && (
        <View style={[styles.alert, { borderColor: colors.danger }]}>
          <Text accessibilityRole="alert" style={{ color: colors.danger }}>{error}</Text>
          <Pressable onPress={refresh}><Text style={[styles.link, { color: colors.primary }]}>{t("Повторить")}</Text></Pressable>
        </View>
      )}

      {loading && <ActivityIndicator color={colors.primary} style={{ marginVertical: 16 }} />}

      {courseLang === 'pl' && !loading && (
        <>
          <View style={styles.levelRow}>
            {LEVELS.map((level) => (
              <Pressable
                key={level}
                accessibilityRole="button"
                accessibilityState={{ selected: selectedLevel === level }}
                onPress={() => setSelectedLevel(level)}
                style={[
                  styles.levelChip,
                  {
                    backgroundColor: selectedLevel === level ? colors.primary : colors.surface,
                    borderColor: selectedLevel === level ? colors.primary : colors.border,
                  },
                ]}
              >
                <Text style={{ color: selectedLevel === level ? colors.onPrimary : colors.text, fontWeight: '800' }}>{level}</Text>
              </Pressable>
            ))}
          </View>

          <Pressable accessibilityRole="button"
            onPress={() => setCheckpointContext({ course: 'pl', level: selectedLevel })}
            style={[styles.card, { backgroundColor: colors.surface, borderColor: colors.border }]}>
            <Text style={[styles.cardTitle, { color: colors.text }]}>{t("Проверка блока")}</Text>
            <Text style={[styles.cardCopy, { color: colors.muted }]}>{t("Короткая проверка по темам курса.")}</Text>
          </Pressable>

          <Pressable
            accessibilityRole="button"
            onPress={onOpenReading}
            style={[styles.card, { backgroundColor: colors.surface, borderColor: colors.border }]}
          >
            <Text style={[styles.cardTitle, { color: colors.text }]}>{t("Библиотека чтения")}</Text>
            <Text style={[styles.cardCopy, { color: colors.muted }]}>{t("Тексты A1–C2 с озвучкой, словарём и вопросами.")}</Text>
            <Text style={[styles.meta, { color: colors.primary }]}>{t("Открыть чтение →")}</Text>
          </Pressable>

          {topics.map((topic) => (
            <View key={topic.id} style={[styles.topicCard, { backgroundColor: colors.surface, borderColor: colors.border }]}>
              <Text style={[styles.cardTitle, { color: colors.text }]}>{topic.title}</Text>
              {!!topic.description && <Text style={[styles.cardCopy, { color: colors.muted }]}>{topic.description}</Text>}
              {topic.lessons.map((lesson) => (
                <Pressable
                  key={lesson.id}
                  accessibilityRole="button"
                  onPress={() => onOpenLesson(lesson.id)}
                  style={[styles.lessonRow, { borderColor: colors.border }]}
                >
                  <Text style={[styles.lessonTitle, { color: colors.text }]}>{lesson.title}</Text>
                  <Text style={[styles.meta, { color: colors.primary }]}>{lesson.kind} →</Text>
                </Pressable>
              ))}
            </View>
          ))}
        </>
      )}

      {courseLang === 'es' && !loading && spanish && (
        <>
          <Pressable accessibilityRole="button"
            onPress={() => setCheckpointContext({ course: 'es' })}
            style={[styles.card, { backgroundColor: colors.surface, borderColor: colors.border }]}>
            <Text style={[styles.cardTitle, { color: colors.text }]}>{t("Проверка блока")}</Text>
            <Text style={[styles.cardCopy, { color: colors.muted }]}>{t("Короткая проверка по темам курса.")}</Text>
          </Pressable>
          <View style={[styles.card, { backgroundColor: colors.surface, borderColor: colors.border }]}>
            <Text style={[styles.cardTitle, { color: colors.text }]}>{t("Прогресс испанского")}</Text>
            <Text style={[styles.cardCopy, { color: colors.muted }]}>{t("Уроки:")} {spanish.completed_lesson_count} / {spanish.lesson_count} {t("· Интерактив:")} {spanish.interactive_completed_count} / {spanish.interactive_count}
            </Text>
          </View>

          {spanish.lessons.map((lesson) => (
            <Pressable
              key={lesson.id}
              accessibilityRole="button"
              onPress={() => onOpenSpanishLesson(lesson.id)}
              style={[styles.card, { backgroundColor: colors.surface, borderColor: colors.border }]}
            >
              <Text style={[styles.meta, { color: colors.primary }]}>
                {lesson.level}{lesson.state.completed ? t(" · ✓ Пройден") : ''}{lesson.state.review_due ? t(" · К повторению") : ''}
              </Text>
              <Text style={[styles.cardTitle, { color: colors.text }]}>{lesson.title}</Text>
              <Text style={[styles.cardCopy, { color: colors.muted }]}>{lesson.summary}</Text>
            </Pressable>
          ))}
        </>
      )}
      {checkpointContext && <CheckpointScreen {...checkpointContext} token={session.access_token} colors={colors}
        onClose={() => setCheckpointContext(null)} />}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  page: { padding: 20, paddingBottom: 40, gap: 12 },
  eyebrow: { fontSize: 12, fontWeight: '900', letterSpacing: 1 },
  title: { fontSize: 34, fontWeight: '900' },
  segmentRow: { flexDirection: 'row', gap: 8 },
  segment: { flex: 1, minHeight: 44, borderWidth: 1, borderRadius: 14, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 10 },
  segmentText: { fontSize: 14, fontWeight: '800' },
  levelRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  levelChip: { minHeight: 38, minWidth: 48, borderWidth: 1, borderRadius: 12, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 12 },
  card: { borderWidth: 1, borderRadius: 18, padding: 16, gap: 5 },
  topicCard: { borderWidth: 1, borderRadius: 18, padding: 16, gap: 10 },
  cardTitle: { fontSize: 17, fontWeight: '800' },
  cardCopy: { fontSize: 14, lineHeight: 20 },
  lessonRow: { borderTopWidth: 1, paddingTop: 10, flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: 8 },
  lessonTitle: { fontSize: 15, fontWeight: '700', flex: 1 },
  meta: { fontSize: 13, fontWeight: '800' },
  alert: { borderWidth: 1, borderRadius: 14, padding: 14 },
  link: { fontWeight: '800', paddingVertical: 8 },
});
