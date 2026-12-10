import { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import type { Session } from '@supabase/supabase-js';
import { checkSpanishPhrase, completeSpanishInteractive, loadLessonContinuation, loadSpanishInteractive, type NextCourseMaterial, type SpanishInteractive } from '../lib/api';
import { playAudioOrSpeech, stopPlayback } from '../lib/audio';
import { t } from '../lib/locale';
import { RequestGate } from '../lib/request-gate';
import { PhraseBuilder } from './PhraseBuilder';
import type { Colors } from '../theme';

const exerciseKey = (exercise: SpanishInteractive) => `${exercise.lesson_id}:${exercise.kind}`;

type ScreenProps = { session: Session; colors: Colors; onClose: () => void };

export function SpanishInteractiveScreen({ session, colors, onClose, initialExerciseKey, onOpenReading }: ScreenProps & { initialExerciseKey?: string | null; onOpenReading?: (target: NextCourseMaterial) => void }) {
  const [exercises, setExercises] = useState<SpanishInteractive[] | null>(null);
  const [selected, setSelected] = useState<SpanishInteractive | null>(null);
  const [level, setLevel] = useState('');
  const [failed, setFailed] = useState(false);
  const [retry, setRetry] = useState(0);
  const openedInitial = useRef(false);
  useEffect(() => {
    let mounted = true;
    setFailed(false);
    setExercises(null);
    void loadSpanishInteractive(session.access_token).then((list) => {
      if (!mounted) return;
      setExercises(list);
      if (initialExerciseKey && !openedInitial.current) {
        setSelected(list.find(item => exerciseKey(item) === initialExerciseKey) ?? null);
        openedInitial.current = true;
      }
    }).catch(() => { if (mounted) setFailed(true); });
    return () => { mounted = false; };
  }, [session.access_token, retry, initialExerciseKey]);

  const levels = [...new Set((exercises ?? []).map((exercise) => exercise.level))];
  const visible = (exercises ?? []).filter((exercise) => !level || exercise.level === level);
  return <ScrollView contentContainerStyle={styles.page}>
    <Choice label={t('‹ Назад')} colors={colors} onPress={selected ? () => setSelected(null) : onClose} />
    <Text accessibilityRole="header" style={[styles.title, { color: colors.text }]}>{t('Упражнения по испанскому')}</Text>
    {selected ? <Exercise key={exerciseKey(selected)} exercise={selected} session={session} colors={colors} onOpenReading={onOpenReading}
      onSaved={() => setExercises((list) => list?.map((row) => exerciseKey(row) === exerciseKey(selected) ? { ...row, completed: true } : row) ?? null)} /> : <>
      {failed ? <><Text accessibilityRole="alert" style={{ color: colors.danger }}>{t('Не удалось загрузить задания.')}</Text>
        <Choice label={t('Повторить')} colors={colors} onPress={() => setRetry((value) => value + 1)} /></>
        : !exercises ? <ActivityIndicator color={colors.primary} /> : <>
          <View style={styles.row}>{['', ...levels].map((item) => <Choice key={item} label={item || t('Все уровни')} colors={colors} selected={level === item} onPress={() => setLevel(item)} />)}</View>
          {!visible.length && <Text style={{ color: colors.muted }}>{t('Нет заданий на этом уровне.')}</Text>}
          {visible.map((row) => <Choice key={exerciseKey(row)} colors={colors} onPress={() => setSelected(row)}
            label={`${row.level} · ${row.title}\n${row.payload.title}${row.completed ? ` · ${t('✓ Выполнено')}` : ''}`} />)}
        </>}
    </>}
  </ScrollView>;
}

export function Exercise({ exercise, session, colors, onSaved, onOpenReading }: Omit<ScreenProps, 'onClose'> & { exercise: SpanishInteractive; onSaved: () => void; onOpenReading?: (target: NextCourseMaterial) => void }) {
  const [order, setOrder] = useState<number[]>([]);
  const [phraseFeedback, setPhraseFeedback] = useState('');
  const [choice, setChoice] = useState<number | null>(null);
  const [nodeId, setNodeId] = useState('start');
  const [result, setResult] = useState<'success' | 'miss' | null>(null);
  const [saved, setSaved] = useState(exercise.completed);
  const [status, setStatus] = useState<'idle' | 'saving' | 'failed'>('idle');
  const [reading, setReading] = useState<NextCourseMaterial | null>(null);
  const [audioFailed, setAudioFailed] = useState(false);
  const [requests] = useState(() => new RequestGate());
  useEffect(() => {
    setStatus('idle');
    return () => { requests.invalidate(); stopPlayback(); };
  }, [requests, session.access_token]);

  const { payload } = exercise;
  const flow = exercise.kind === 'roleplay' ? exercise.payload.flow : null;
  const node = flow?.nodes[nodeId];
  const correct = result === 'success' || node?.result === 'success';

  const canOpenReading = Boolean(onOpenReading);
  useEffect(() => {
    if (!saved || !correct || !canOpenReading) return;
    let active = true;
    setReading(null);
    void loadLessonContinuation('es', exercise.lesson_id, session.access_token)
      .then((target) => { if (active && target?.kind === 'reading') setReading(target); })
      .catch(() => { /* An optional recommendation does not undo a saved drill. */ });
    return () => { active = false; };
  }, [saved, correct, canOpenReading, exercise.lesson_id, session.access_token]);

  function reset() {
    setOrder([]); setPhraseFeedback(''); setChoice(null); setNodeId('start'); setResult(null); setStatus('idle');
    setReading(null); setAudioFailed(false); stopPlayback();
  }
  async function checkPhrase() {
    if (exercise.kind !== 'phrase_builder' || correct || order.length !== exercise.payload.parts.length) return;
    const ticket = requests.begin();
    if (ticket === null) return;
    setStatus('saving');
    try {
      const feedback = await checkSpanishPhrase(exercise.lesson_id, order, session.access_token);
      if (!requests.isCurrent(ticket)) return;
      setPhraseFeedback(feedback.explanation);
      setResult(feedback.correct ? 'success' : 'miss');
      setStatus('idle');
      if (feedback.correct) { setSaved(true); onSaved(); }
    } catch { if (requests.isCurrent(ticket)) setStatus('failed'); }
    finally { requests.finish(ticket); }
  }
  async function save() {
    if (!correct || saved) return;
    const ticket = requests.begin();
    if (ticket === null) return;
    setStatus('saving');
    try {
      await completeSpanishInteractive(exercise, session.access_token);
      if (!requests.isCurrent(ticket)) return;
      setSaved(true); setStatus('idle'); onSaved();
    } catch { if (requests.isCurrent(ticket)) setStatus('failed'); }
    finally { requests.finish(ticket); }
  }

  return <>
    <Text style={[styles.title, { color: colors.text }]}>{exercise.title}</Text>
    <Text style={{ color: colors.text }}>{payload.title}</Text>
    <Text style={{ color: colors.muted }}>{exercise.kind === 'roleplay' ? exercise.payload.goal : payload.instructions}</Text>
    {exercise.kind === 'phrase_builder' && <>
      <PhraseBuilder parts={exercise.payload.parts.map(([, part]) => part)} order={order} colors={colors}
        disabled={correct || status === 'saving'} onToggle={(index) => {
          setResult(null);
          setPhraseFeedback('');
          setStatus('idle');
          setOrder((current) => current.includes(index) ? current.filter((value) => value !== index) : [...current, index]);
        }} />
      <Choice label={t('Проверить')} colors={colors} disabled={correct || status === 'saving' || order.length !== exercise.payload.parts.length}
        onPress={() => { void checkPhrase(); }} />
    </>}
    {exercise.kind === 'listening_gap' && <>
      <Choice label={t('Слушать')} colors={colors} onPress={() => {
        setAudioFailed(false);
        playAudioOrSpeech({ mediaPath: exercise.audio_url, language: 'es-ES', onError: () => setAudioFailed(true),
          fallbackText: exercise.transcript ?? `${exercise.payload.before}${exercise.payload.choices[exercise.payload.answer_index]}${exercise.payload.after}` });
      }} />
      {audioFailed && <Text accessibilityRole="alert" style={{ color: colors.danger }}>{t('Не удалось воспроизвести запись.')}</Text>}
      <Text style={{ color: colors.text }}>{`${exercise.payload.before}${correct ? exercise.payload.choices[exercise.payload.answer_index] : '___'}${exercise.payload.after}`}</Text>
      {exercise.payload.choices.map((word, index) => <Choice key={word} label={word} colors={colors} selected={choice === index} disabled={correct}
        onPress={() => { setChoice(index); setResult(null); }} />)}
      <Choice label={t('Проверить')} colors={colors} disabled={correct || choice === null}
        onPress={() => setResult(choice === exercise.payload.answer_index ? 'success' : 'miss')} />
    </>}
    {node && <><Text style={{ color: colors.text }}>{node.line}</Text>
      {node.choices.map((item) => <Choice key={item.label} label={item.label} colors={colors} onPress={() => setNodeId(item.target)} />)}
      {node.result && <Text accessibilityLiveRegion="polite" style={{ color: colors.text }}>{flow?.results[node.result]}</Text>}
    </>}
    {result && <Text accessibilityLiveRegion="polite" style={{ color: colors.text }}>{exercise.kind === 'phrase_builder' ? phraseFeedback : correct ? payload.correct : payload.wrong}</Text>}
    {exercise.kind !== 'phrase_builder' && correct && !saved && <Choice label={t('Сохранить результат')} colors={colors} disabled={status === 'saving'} onPress={() => void save()} />}
    {correct && saved && <Text accessibilityLiveRegion="polite" style={{ color: colors.success }}>{t('Задание выполнено.')}</Text>}
    {correct && saved && reading && onOpenReading && <Choice label={`${t("К чтению")} · ${reading.title}`} colors={colors} onPress={() => onOpenReading(reading)} />}
    {status === 'failed' && <Text accessibilityRole="alert" style={{ color: colors.danger }}>{t(exercise.kind === 'phrase_builder' ? 'Не удалось проверить ответ. Попробуйте снова.' : 'Не удалось сохранить результат.')}</Text>}
    <Choice label={t('Начать заново')} colors={colors} disabled={status === 'saving'} onPress={reset} />
  </>;
}

function Choice({ label, colors, onPress, selected, disabled }: { label: string; colors: Colors; onPress: () => void; selected?: boolean; disabled?: boolean }) {
  return <Pressable accessibilityRole="button" accessibilityState={{ selected, disabled }} disabled={disabled} onPress={onPress}
    style={[styles.choice, { borderColor: selected ? colors.primary : colors.border, backgroundColor: colors.surface, opacity: disabled ? 0.6 : 1 }]}>
    <Text style={{ color: colors.text }}>{label}</Text>
  </Pressable>;
}

const styles = StyleSheet.create({
  page: { padding: 20, paddingBottom: 40, gap: 12 },
  title: { fontSize: 26, fontWeight: '800' },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  choice: { minHeight: 44, justifyContent: 'center', borderWidth: 1, borderRadius: 12, padding: 10 },
});
