import { t } from '../lib/locale';
import { randomUUID } from 'expo-crypto';
import { useCallback, useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import type { Session } from '@supabase/supabase-js';

import { checkAnswer, deleteLessonDraft, loadLesson, loadLessonContinuation, saveLessonDraft, saveLessonResult, type AnswerResult, type NativeLesson, type NextCourseMaterial, type TheorySection } from '../lib/api';
import { createLessonResult, type LessonResultPayload } from '../lib/lesson-result';
import type { Colors } from '../theme';

export function LessonScreen({ lessonId, stepIndex, score, session, colors, onClose, onOpenNext }: { lessonId: string; stepIndex: number; score: number; session: Session; colors: Colors; onClose: () => void; onOpenNext?: (target: NextCourseMaterial) => void }) {
  const [lesson, setLesson] = useState<NativeLesson | null>(null);
  const [position, setPosition] = useState(stepIndex);
  const [known, setKnown] = useState(score);
  const [selected, setSelected] = useState<number | null>(null);
  const [tokenOrder, setTokenOrder] = useState<number[]>([]);
  const [feedback, setFeedback] = useState<AnswerResult | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(true);
  const [saved, setSaved] = useState(false);
  const [nextMaterial, setNextMaterial] = useState<NextCourseMaterial | null>(null);
  const [finalKnown, setFinalKnown] = useState(0);
  const [theoryOpen, setTheoryOpen] = useState(stepIndex === 0);
  const operation = useRef(false);
  const completion = useRef<LessonResultPayload | null>(null);

  const open = useCallback(async () => {
    setBusy(true); setError('');
    try {
      const loaded = await loadLesson(lessonId, session.access_token);
      if (stepIndex < 0 || stepIndex >= loaded.steps.length || score < 0 || score > stepIndex) throw new Error(t("Черновик урока устарел. Откройте урок заново."));
      setLesson(loaded);
    }
    catch (reason) { setError(reason instanceof Error ? reason.message : t("Не удалось открыть урок.")); }
    finally { setBusy(false); }
  }, [lessonId, session.access_token, stepIndex, score]);
  useEffect(() => { void open(); }, [open]);
  const canOpenNext = Boolean(onOpenNext);
  useEffect(() => {
    if (!saved || !canOpenNext) return;
    let active = true;
    void loadLessonContinuation('pl', lessonId, session.access_token).then(target => {
      if (active) setNextMaterial(target);
    }).catch(() => { /* An optional suggestion cannot invalidate a saved result. */ });
    return () => { active = false; };
  }, [saved, canOpenNext, lessonId, session.access_token]);


  if (busy && !lesson) return <View style={styles.center}><ActivityIndicator size="large" color={colors.primary} /><Text style={{ color: colors.muted }}>{t("Открываем урок…")}</Text></View>;
  if (!lesson) return <View style={styles.center}><Text accessibilityRole="alert" style={{ color: colors.danger }}>{error}</Text><Pressable onPress={open}><Text style={{ color: colors.primary, fontWeight: '800' }}>{t("Повторить")}</Text></Pressable><Pressable onPress={onClose}><Text style={{ color: colors.primary }}>{t("Назад")}</Text></Pressable></View>;

  const step = lesson.steps[position];
  const stepCount = lesson.steps.length;
  async function submitAnswer() {
    if (!step || operation.current || feedback) return;
    operation.current = true;
    const answer = step.type === 'sentence_builder' ? { token_order: tokenOrder } : { selected_index: selected as number };
    setBusy(true); setError('');
    try {
      const result = await checkAnswer(lessonId, step.position, answer, session.access_token);
      setFeedback(result); if (result.correct) setKnown((value) => value + 1);
    } catch (reason) { setError(reason instanceof Error ? reason.message : t("Ответ не отправлен.")); }
    finally { operation.current = false; setBusy(false); }
  }
  async function advance(cardKnown?: boolean) {
    if (!step || operation.current || saved) return;
    operation.current = true;
    const nextKnown = known + (cardKnown ? 1 : 0);

    if (position + 1 < stepCount) {
      setBusy(true); setError('');
      try {
        await saveLessonDraft(lessonId, position + 1, nextKnown, session.access_token);
        setKnown(nextKnown);
        setPosition(position + 1); setSelected(null); setTokenOrder([]); setFeedback(null);
      } catch (reason) { setError(reason instanceof Error ? reason.message : t("Не удалось сохранить позицию урока.")); }
      finally { operation.current = false; setBusy(false); }
      return;
    }
    setBusy(true); setError('');
    try {
      completion.current ??= createLessonResult(lessonId, stepCount, nextKnown, randomUUID());
      await saveLessonResult(completion.current, session.access_token);
      try { await deleteLessonDraft(lessonId, session.access_token); } catch { /* completion hides stale drafts; cleanup can retry later */ }
      setFinalKnown(completion.current.cards_known); setSaved(true);
    }
    catch (reason) { setError(reason instanceof Error ? reason.message : t("Результат не сохранён.")); }
    finally { operation.current = false; setBusy(false); }
  }

  if (saved) return <View style={styles.center}><Text style={styles.doneEmoji}>🎉</Text><Text style={[styles.heading, { color: colors.text }]}>{t("Урок завершён")}</Text><Text style={{ color: colors.muted }}>{finalKnown} {t("из")} {lesson.steps.length} {t("правильных ответов")}</Text>{nextMaterial && nextMaterial.kind !== 'drill' && onOpenNext &&
    <Action title={`${t(nextMaterial.kind === 'reading' ? "К чтению" : nextMaterial.repeat ? "Повторить урок" : "Следующий урок")} · ${nextMaterial.title}`} colors={colors} onPress={() => onOpenNext(nextMaterial)} />}
    <Action title={t("Вернуться к плану")} colors={colors} onPress={onClose} /></View>;

  if (completion.current) return <View style={styles.center}>
    <Text style={[styles.heading, { color: colors.text }]}>{busy ? t("Сохраняем результат…") : t("Сохранение не подтверждено")}</Text>
    {busy ? <ActivityIndicator color={colors.primary} /> : <>
      <Text accessibilityRole="alert" style={{ color: colors.danger }}>{error}</Text>
      <Text style={{ color: colors.muted }}>{t("Повторная отправка сохранит тот же итог. Если уйти с экрана, автоматического повтора не будет.")}</Text>
      <Action title={t("Повторить сохранение")} colors={colors} onPress={() => advance()} />
    </>}
    <Action title={t("К плану")} colors={colors} secondary onPress={onClose} />
  </View>;

  const answerReady = step.type === 'sentence_builder' ? tokenOrder.length === (step.tokens?.length || 0) : selected !== null;
  const theorySections = normalizeTheorySections(lesson.theory?.sections);
  const hasTheory = Boolean(lesson.theory && (lesson.theory.title || theorySections.length > 0));
  return <ScrollView contentContainerStyle={styles.page}>
    <View style={styles.top}><Pressable accessibilityRole="button" onPress={onClose}><Text style={[styles.back, { color: colors.primary }]}>{t("‹ Сегодня")}</Text></Pressable><Text style={{ color: colors.muted }}>{position + 1} / {lesson.steps.length}</Text></View>
    <View style={[styles.progress, { backgroundColor: colors.border }]}><View style={[styles.progressFill, { backgroundColor: colors.primary, width: `${((position + 1) / lesson.steps.length) * 100}%` }]} /></View>
    <Text style={[styles.heading, { color: colors.text }]}>{lesson.lesson.title}</Text>
    {hasTheory && lesson.theory && <View style={[styles.theoryCard, { backgroundColor: colors.surface, borderColor: colors.border }]}>
      <View style={styles.theoryHeader}>
        <View style={styles.theoryHeaderText}>
          <Text style={[styles.theoryEyebrow, { color: colors.primary }]}>{t("КОРОТКАЯ ТЕОРИЯ")}</Text>
          {!!lesson.theory.title && <Text style={[styles.theoryTitle, { color: colors.text }]}>{lesson.theory.title}</Text>}
        </View>
        <Pressable accessibilityRole="button" accessibilityState={{ expanded: theoryOpen }} onPress={() => setTheoryOpen((open) => !open)} style={[styles.theoryToggle, { borderColor: colors.border }]}>
          <Text style={[styles.theoryToggleText, { color: colors.primary }]}>{theoryOpen ? t("Скрыть теорию") : t("Показать теорию")}</Text>
        </Pressable>
      </View>
      {theoryOpen && theorySections.map((section, index) => <View key={`${section.heading}-${index}`} style={[styles.theorySection, index > 0 && { borderTopWidth: 1, borderTopColor: colors.border, paddingTop: 10 }]}>
        {!!section.heading && <Text style={[styles.theorySectionTitle, { color: colors.text }]}>{section.heading}</Text>}
        {!!section.body && <Text style={[styles.theorySectionBody, { color: colors.muted }]}>{section.body}</Text>}
      </View>)}
    </View>}
    <View style={[styles.card, { backgroundColor: colors.surface, borderColor: colors.border }]}>
      {step.type === 'flashcard' ? <><Text style={[styles.word, { color: colors.text }]}>{step.polish}</Text><Text style={[styles.translation, { color: colors.primary }]}>{step.translation}</Text><Text style={[styles.example, { color: colors.muted }]}>{step.example}</Text><View style={styles.row}><Action title={t("Ещё учу")} colors={colors} grow disabled={busy} secondary onPress={() => advance(false)} /><Action title={t("Знаю")} colors={colors} grow disabled={busy} onPress={() => advance(true)} /></View></>
      : <><Text style={[styles.prompt, { color: colors.text }]}>{step.prompt}</Text>
        {step.type === 'choice' ? step.options?.map((option, index) => <Pressable key={option} disabled={busy || !!feedback} onPress={() => setSelected(index)} style={[styles.option, { borderColor: selected === index ? colors.primary : colors.border, backgroundColor: selected === index ? colors.selected : colors.surface }]}><Text style={{ color: colors.text }}>{option}</Text></Pressable>)
        : <><View style={styles.tokens}>{step.tokens?.map((token, index) => <Pressable key={`${token}-${index}`} disabled={busy || tokenOrder.includes(index) || !!feedback} onPress={() => setTokenOrder([...tokenOrder, index])} style={[styles.token, { borderColor: colors.border, opacity: tokenOrder.includes(index) ? .35 : 1 }]}><Text style={{ color: colors.text }}>{token}</Text></Pressable>)}</View><Text style={[styles.assembled, { color: colors.text }]}>{tokenOrder.map((index) => step.tokens?.[index]).join(' ') || t("Соберите предложение")}</Text>{!feedback && tokenOrder.length > 0 && <Pressable disabled={busy} onPress={() => setTokenOrder([])}><Text style={{ color: colors.primary }}>{t("Сбросить")}</Text></Pressable>}</>}
        {feedback ? <View accessibilityRole="alert" style={[styles.feedback, { borderColor: feedback.correct ? colors.success : colors.danger }]}><Text style={{ color: feedback.correct ? colors.success : colors.danger, fontWeight: '800' }}>{feedback.correct ? t("Верно") : t("Нужно поправить")}</Text><Text style={{ color: colors.text }}>{feedback.correct_sentence || feedback.explanation}</Text>{feedback.correct_sentence && <Text style={{ color: colors.muted }}>{feedback.explanation}</Text>}<Action title={position + 1 === lesson.steps.length ? t("Завершить") : t("Дальше")} colors={colors} disabled={busy} onPress={() => advance(false)} /></View>
        : <Action title={t("Проверить")} colors={colors} disabled={!answerReady || busy} onPress={submitAnswer} />}</>}
    </View>
    {!!error && <Text accessibilityRole="alert" style={{ color: colors.danger }}>{error}</Text>}
  </ScrollView>;
}

function normalizeTheorySections(sections?: TheorySection[] | null): { heading: string; body: string }[] {
  if (!Array.isArray(sections)) return [];
  const items: { heading: string; body: string }[] = [];
  for (const item of sections) {
    if (Array.isArray(item)) {
      const heading = typeof item[0] === 'string' ? item[0].trim() : '';
      const body = typeof item[1] === 'string' ? item[1].trim() : '';
      if (heading || body) items.push({ heading, body });
    } else if (typeof item === 'string') {
      const body = item.trim();
      if (body) items.push({ heading: '', body });
    } else if (item && typeof item === 'object') {
      const heading = typeof item.heading === 'string' ? item.heading.trim() : typeof item.title === 'string' ? item.title.trim() : '';
      const body = typeof item.body === 'string' ? item.body.trim() : typeof item.text === 'string' ? item.text.trim() : '';
      if (heading || body) items.push({ heading, body });
    }
  }
  return items;
}

function Action({ title, colors, onPress, secondary = false, disabled = false, grow = false }: { title: string; colors: Colors; onPress: () => void; secondary?: boolean; disabled?: boolean; grow?: boolean }) {
  return <Pressable accessibilityRole="button" disabled={disabled} onPress={onPress} style={({ pressed }) => [styles.action, { flex: grow ? 1 : undefined, backgroundColor: secondary ? 'transparent' : colors.primary, borderColor: colors.primary, opacity: pressed || disabled ? .55 : 1 }]}><Text style={{ color: secondary ? colors.primary : colors.onPrimary, fontWeight: '800' }}>{title}</Text></Pressable>;
}

const styles = StyleSheet.create({
  center: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24, gap: 14 }, page: { padding: 20, paddingBottom: 40, gap: 16 }, top: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }, back: { fontSize: 16, fontWeight: '800', paddingVertical: 8 }, progress: { height: 6, borderRadius: 8 }, progressFill: { height: 6, borderRadius: 8 }, heading: { fontSize: 28, fontWeight: '900' },
  theoryCard: { borderWidth: 1, borderRadius: 18, padding: 16, gap: 12 }, theoryHeader: { flexDirection: 'row', alignItems: 'flex-start', justifyContent: 'space-between', gap: 10 }, theoryHeaderText: { flex: 1, gap: 4 }, theoryEyebrow: { fontSize: 11, fontWeight: '900', letterSpacing: 0.8 }, theoryTitle: { fontSize: 18, fontWeight: '800', lineHeight: 24 }, theoryToggle: { borderWidth: 1, borderRadius: 10, paddingHorizontal: 10, paddingVertical: 7 }, theoryToggleText: { fontSize: 12, fontWeight: '800' }, theorySection: { gap: 4 }, theorySectionTitle: { fontSize: 15, fontWeight: '800', lineHeight: 21 }, theorySectionBody: { fontSize: 14, lineHeight: 21 },
  card: { borderWidth: 1, borderRadius: 22, padding: 20, gap: 14 }, word: { fontSize: 36, fontWeight: '900', textAlign: 'center' }, translation: { fontSize: 21, fontWeight: '800', textAlign: 'center' }, example: { fontSize: 16, lineHeight: 24, textAlign: 'center' }, prompt: { fontSize: 21, lineHeight: 29, fontWeight: '800' }, option: { borderWidth: 2, borderRadius: 14, minHeight: 50, padding: 14, justifyContent: 'center' }, row: { flexDirection: 'row', gap: 10, marginTop: 8 }, action: { minHeight: 48, paddingHorizontal: 18, borderWidth: 1, borderRadius: 14, alignItems: 'center', justifyContent: 'center' }, feedback: { borderWidth: 1, borderRadius: 14, padding: 14, gap: 8 }, tokens: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 }, token: { borderWidth: 1, borderRadius: 10, padding: 10 }, assembled: { minHeight: 48, fontSize: 17, lineHeight: 24, fontWeight: '700' }, doneEmoji: { fontSize: 52 },
});
