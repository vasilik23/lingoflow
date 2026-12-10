import { useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text } from 'react-native';
import { loadCourseCatalog, type CatalogLesson } from '../lib/api';
import { t } from '../lib/locale';
import type { Colors } from '../theme';

const skills = [
  ['listening', t("Аудирование")], ['reading', t("Чтение")], ['grammar', t("Грамматика")],
  ['writing', t("Письмо")], ['interaction', t("Говорение")],
] as const;
export type ExamSkill = typeof skills[number][0];

export function ExamB1Screen({ colors, onOpen }: { colors: Colors; onOpen: (skill: ExamSkill) => void }) {
  return <ScrollView contentContainerStyle={styles.page}>
    <Text accessibilityRole="header" style={[styles.title, { color: colors.text }]}>{t('Экзамен B1')}</Text>
    <Text style={{ color: colors.muted }}>{t('Практика пяти навыков польского языка')}</Text>
    {skills.map(([id, label]) => <Action key={id} colors={colors} label={t(label)} onPress={() => onOpen(id)} />)}
  </ScrollView>;
}

export function ExamGrammarScreen({ colors, onClose, onOpenLesson }: { colors: Colors; onClose: () => void; onOpenLesson: (id: string) => void }) {
  const [lessons, setLessons] = useState<CatalogLesson[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    let mounted = true;
    setFailed(false);
    void loadCourseCatalog().then((catalog) => {
      const course = catalog.find((item) => item.level === 'B1');
      const terms = course?.topics?.flatMap((topic) => topic.lessons) ?? course?.lessons ?? [];
      if (mounted) setLessons(terms.filter((lesson) => lesson.kind === 'grammar'));
    }).catch(() => { if (mounted) setFailed(true); });
    return () => { mounted = false; };
  }, [retry]);
  return <ScrollView contentContainerStyle={styles.page}>
    <Action label={t('‹ Назад')} colors={colors} onPress={onClose} />
    <Text accessibilityRole="header" style={[styles.title, { color: colors.text }]}>{t('Грамматика')} · B1</Text>
    {failed ? <><Text accessibilityRole="alert" style={{ color: colors.danger }}>{t('Не удалось загрузить задания.')}</Text>
      <Action label={t('Повторить')} colors={colors} onPress={() => setRetry((value) => value + 1)} /></>
      : !lessons ? <ActivityIndicator color={colors.primary} /> : <>
        {!lessons.length && <Text style={{ color: colors.muted }}>{t('Нет заданий на этом уровне.')}</Text>}
        {lessons.map((lesson) => <Action key={lesson.id} label={lesson.title} colors={colors} onPress={() => onOpenLesson(lesson.id)} />)}
      </>}
  </ScrollView>;
}

function Action({ label, colors, onPress }: { label: string; colors: Colors; onPress: () => void }) {
  return <Pressable accessibilityRole="button" onPress={onPress} style={[styles.action, { borderColor: colors.border, backgroundColor: colors.surface }]}>
    <Text style={{ color: colors.text }}>{label}</Text>
  </Pressable>;
}

const styles = StyleSheet.create({
  page: { padding: 20, paddingBottom: 40, gap: 12 },
  title: { fontSize: 28, fontWeight: '800' },
  action: { minHeight: 44, justifyContent: 'center', borderWidth: 1, borderRadius: 12, padding: 12 },
});
