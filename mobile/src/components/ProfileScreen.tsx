import { t } from '../lib/locale';
import { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, KeyboardAvoidingView, Linking, Platform, Pressable, ScrollView, Share, StyleSheet, Switch, Text, TextInput, View } from 'react-native';
import type { Session } from '@supabase/supabase-js';

import { deleteLearnerAccount, exportLearnerData, loadLearnerProfile, loadReminderPreferences, packageCourseOptions, updateStudyCourse, updateLearnerProfile, updateReminderPreferences, type LearnerProfile } from '../lib/api';
import { supabase } from '../lib/supabase';
import type { Colors } from '../theme';
import { PracticePreferencesCard } from './PracticePreferencesCard';

const levels = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'];
const PRIVACY_URL = 'https://lingoflow-learn.vercel.app/privacy/';

export function ProfileScreen({ session, colors, onClose, onCourseSwitchPending }: {
  session: Session; colors: Colors; onClose: () => void;
  onCourseSwitchPending?: (pending: boolean) => void;
}) {
  const [profile, setProfile] = useState<LearnerProfile | null>(null);
  const [goal, setGoal] = useState('');
  const [reminderEnabled, setReminderEnabled] = useState(false);
  const [reminderTime, setReminderTime] = useState('19:00');
  const [deliveryActive, setDeliveryActive] = useState(false);
  const courseSavingRef = useRef(false);
  const [courseSaving, setCourseSaving] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [exporting, setExporting] = useState(false);
  const [privacyNotice, setPrivacyNotice] = useState('');
  const [privacyError, setPrivacyError] = useState('');
  const [deleteStepOpen, setDeleteStepOpen] = useState(false);
  const [deletePassword, setDeletePassword] = useState('');
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState('');

  useEffect(() => {
    let mounted = true;
    Promise.all([loadLearnerProfile(session.access_token), loadReminderPreferences(session.access_token)])
      .then(([nextProfile, reminder]) => {
        if (!mounted) return;
        setProfile(nextProfile); setGoal(String(nextProfile.daily_goal_minutes));
        setReminderEnabled(reminder.preferences.daily_reminder_enabled);
        setReminderTime(reminder.preferences.reminder_time);
        setDeliveryActive(reminder.delivery_active);
      })
      .catch(() => { if (mounted) setError(t("Не удалось загрузить профиль. Проверьте соединение.")); })
      .finally(() => { if (mounted) setLoading(false); });
    return () => { mounted = false; };
  }, [session.access_token]);

  async function save() {
    if (!profile) return;
    const dailyGoal = Number(goal);
    if (!profile.display_name.trim() || profile.display_name.trim().length > 80) return setError(t("Имя должно содержать от 1 до 80 символов."));
    if (![10, 15, 30].includes(dailyGoal)) return setError(t("Выберите цель 10, 15 или 30 минут."));
    if (!/^(?:[01]\d|2[0-3]):[0-5]\d$/.test(reminderTime)) return setError(t("Введите время в формате ЧЧ:ММ, например 19:00."));
    setSaving(true); setError(''); setMessage('');
    let profileSaved = false;
    try {
      const savedProfile = await updateLearnerProfile({ ...profile, display_name: profile.display_name.trim(), daily_goal_minutes: dailyGoal }, session.access_token);
      profileSaved = true;
      const reminder = await updateReminderPreferences({ daily_reminder_enabled: reminderEnabled, reminder_time: reminderTime }, session.access_token);
      setProfile(savedProfile); setGoal(String(savedProfile.daily_goal_minutes)); setDeliveryActive(reminder.delivery_active);
      setMessage(t("Настройки сохранены."));
    } catch { setError(profileSaved ? t("Профиль сохранён, но настройку напоминаний обновить не удалось.") : t("Не удалось сохранить настройки. Попробуйте снова.")); }
    finally { setSaving(false); }
  }

  async function switchCourse(course: string) {
    if (!profile || profile.study_language === course || courseSavingRef.current || saving
        || !profile.available_study_languages?.includes(course)) return;
    courseSavingRef.current = true;
    onCourseSwitchPending?.(true);
    setCourseSaving(true); setError(''); setMessage('');
    try {
      const updated = await updateStudyCourse(course, session.access_token);
      setProfile(current => current ? { ...current, study_language: updated.study_language,
        available_study_languages: updated.available_study_languages, package_courses: updated.package_courses } : null);
      setMessage(t("Язык обучения сохранён."));
    } catch { setError(t("Не удалось переключить язык обучения.")); }
    finally {
      courseSavingRef.current = false;
      onCourseSwitchPending?.(false);
      setCourseSaving(false);
    }
  }

  async function handleExportData() {
    if (exporting) return;
    setExporting(true); setPrivacyError(''); setPrivacyNotice('');
    try {
      const snapshot = await exportLearnerData(session.access_token);
      await Share.share({
        title: t("LingoFlow — экспорт данных"),
        message: JSON.stringify(snapshot, null, 2),
      });
      setPrivacyNotice(t("Экспорт данных подготовлен."));
    } catch (reason) {
      setPrivacyError(reason instanceof Error ? reason.message : t("Не удалось экспортировать данные."));
    } finally { setExporting(false); }
  }

  async function openPrivacyPolicy() {
    setPrivacyError('');
    try {
      await Linking.openURL(PRIVACY_URL);
    } catch {
      setPrivacyError(t("Не удалось открыть политику конфиденциальности."));
    }
  }

  async function confirmDeleteAccount() {
    if (deleting) return;
    if (!deletePassword) {
      setDeleteError(t("Введите текущий пароль для подтверждения."));
      return;
    }
    setDeleting(true); setDeleteError('');
    try {
      await deleteLearnerAccount(deletePassword, session.access_token);
      try { await supabase.auth.signOut(); } catch { /* account already deleted server-side */ }
    } catch (reason) {
      setDeleteError(reason instanceof Error ? reason.message : t("Не удалось удалить аккаунт."));
    } finally { setDeleting(false); }
  }

  // The server advertises switchable courses independently of package availability.
  const packages = profile?.package_courses ? packageCourseOptions(profile) : [];
  const languages = [
    { course_id: 'pl', title: t("Польский") }, { course_id: 'es', title: t("Испанский") }, ...packages,
  ].filter(item => profile?.available_study_languages?.includes(item.course_id));
  if (loading) return <View style={styles.center}><ActivityIndicator size="large" color={colors.primary} /><Text style={{ color: colors.muted }}>{t("Загружаем профиль…")}</Text></View>;
  return <KeyboardAvoidingView behavior={Platform.OS === 'ios' ? 'padding' : undefined} style={{ flex: 1 }}><ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={styles.page}>
    <Pressable accessibilityRole="button" disabled={courseSaving} onPress={onClose}><Text style={[styles.back, { color: colors.primary }]}>{t("‹ Сегодня")}</Text></Pressable>
    <Text style={[styles.title, { color: colors.text }]}>{t("Профиль")}</Text>
    {!!error && <Text accessibilityRole="alert" style={{ color: colors.danger }}>{error}</Text>}
    {profile && <>
      {languages.length > 1 && <View style={[styles.card, { backgroundColor: colors.surface, borderColor: colors.border }]}>
        <Text accessibilityRole="header" style={[styles.cardTitle, { color: colors.text }]}>{t("Язык обучения")}</Text>
        <View accessibilityRole="radiogroup" style={styles.levels}>{languages.map(item => {
          const selected = profile.study_language === item.course_id;
          return <Pressable key={item.course_id} accessibilityRole="radio" accessibilityState={{ checked: selected, disabled: courseSaving || saving }}
            disabled={courseSaving || saving} onPress={() => void switchCourse(item.course_id)}
            style={[styles.chip, { borderColor: selected ? colors.primary : colors.border, backgroundColor: selected ? colors.selected : colors.surface }]}>
            <Text style={{ color: colors.text, fontWeight: '800' }}>{item.title}</Text>
          </Pressable>;
        })}</View>
      </View>}
      <Text style={[styles.label, { color: colors.text }]}>{t("Имя")}</Text>
      <TextInput accessibilityLabel={t("Имя")} maxLength={80} value={profile.display_name} onChangeText={(display_name) => setProfile({ ...profile, display_name })} style={[styles.input, { color: colors.text, borderColor: colors.border, backgroundColor: colors.surface }]} />
      <Text style={[styles.label, { color: colors.text }]}>{t("Уровень обучения")}</Text>
      <View accessibilityRole="radiogroup" style={styles.levels}>{levels.map((level) => <Pressable key={level} accessibilityRole="radio" accessibilityState={{ checked: profile.level === level }} onPress={() => setProfile({ ...profile, level })} style={[styles.chip, { borderColor: profile.level === level ? colors.primary : colors.border, backgroundColor: profile.level === level ? colors.surface : 'transparent' }]}><Text style={{ color: profile.level === level ? colors.primary : colors.text, fontWeight: '800' }}>{level}</Text></Pressable>)}</View>
      <Text style={[styles.label, { color: colors.text }]}>{t("Цель на день")}</Text>
      <View accessibilityRole="radiogroup" style={styles.levels}>{[10, 15, 30].map((minutes) => <Pressable key={minutes} accessibilityRole="radio" accessibilityState={{ checked: goal === String(minutes), disabled: saving }} disabled={saving} onPress={() => setGoal(String(minutes))} style={[styles.chip, { borderColor: goal === String(minutes) ? colors.primary : colors.border }]}><Text style={{ color: colors.text, fontWeight: '800' }}>{minutes} {t("минут")}</Text></Pressable>)}</View>
      <View style={[styles.card, { backgroundColor: colors.surface, borderColor: colors.border }]}>
        <View style={styles.switchRow}><View style={styles.switchCopy}><Text style={[styles.cardTitle, { color: colors.text }]}>{deliveryActive ? t("Напоминания") : t("Будущие напоминания")}</Text><Text style={[styles.copy, { color: colors.muted }]}>{t("Предпочтение: ежедневно, часовой пояс Europe/Warsaw")}</Text></View><Switch accessibilityLabel={t("Сохранить предпочтение ежедневных напоминаний")} value={reminderEnabled} onValueChange={setReminderEnabled} trackColor={{ true: colors.primary }} /></View>
        <Text style={[styles.label, { color: colors.text }]}>{t("Время")}</Text>
        <TextInput accessibilityLabel={t("Время напоминания")} editable={reminderEnabled} value={reminderTime} onChangeText={setReminderTime} placeholder="19:00" placeholderTextColor={colors.muted} maxLength={5} style={[styles.input, styles.shortInput, { color: colors.text, borderColor: colors.border, backgroundColor: colors.background, opacity: reminderEnabled ? 1 : .55 }]} />
        <Text style={[styles.notice, { color: colors.muted }]}>{deliveryActive ? t("Доставка напоминаний активна.") : t("Настройка сохраняется, но отправка push-уведомлений пока не подключена.")}</Text>
      </View>
      {!!message && <Text accessibilityRole="alert" style={{ color: colors.primary, fontWeight: '800' }}>{message}</Text>}
      <Pressable accessibilityRole="button" disabled={saving || courseSaving} onPress={save} style={({ pressed }) => [styles.button, { backgroundColor: colors.primary, opacity: saving || pressed ? .55 : 1 }]}>{saving ? <ActivityIndicator color={colors.onPrimary} /> : <Text style={[styles.buttonText, { color: colors.onPrimary }]}>{t("Сохранить")}</Text>}</Pressable>
      <PracticePreferencesCard key={session.user.id} accessToken={session.access_token} colors={colors} />
      <View style={[styles.card, { backgroundColor: colors.surface, borderColor: colors.border }]}>
        <Text style={[styles.cardTitle, { color: colors.text }]}>{t("Данные и конфиденциальность")}</Text>
        <Text style={[styles.copy, { color: colors.muted }]}>{t("Вы можете выгрузить копию всех своих данных в JSON или ознакомиться с политикой конфиденциальности.")}</Text>
        <Pressable accessibilityRole="button" disabled={exporting} onPress={handleExportData} style={({ pressed }) => [styles.secondaryButton, { borderColor: colors.primary, opacity: exporting || pressed ? .55 : 1 }]}>
          {exporting ? <ActivityIndicator color={colors.primary} /> : <Text style={[styles.secondaryButtonText, { color: colors.primary }]}>{t("Экспорт данных")}</Text>}
        </Pressable>
        <Pressable accessibilityRole="link" onPress={openPrivacyPolicy} style={styles.linkButton}>
          <Text style={[styles.linkText, { color: colors.primary }]}>{t("Политика конфиденциальности")}</Text>
        </Pressable>
        {!!privacyNotice && <Text accessibilityRole="alert" style={{ color: colors.primary, fontWeight: '800' }}>{privacyNotice}</Text>}
        {!!privacyError && <Text accessibilityRole="alert" style={{ color: colors.danger }}>{privacyError}</Text>}
      </View>
      <View style={[styles.card, { backgroundColor: colors.surface, borderColor: colors.danger }]}>
        <Text style={[styles.cardTitle, { color: colors.danger }]}>{t("Удалить аккаунт")}</Text>
        <Text style={[styles.copy, { color: colors.muted }]}>{t("Аккаунт, прогресс, словарь и история уроков будут удалены без возможности восстановления.")}</Text>
        {!deleteStepOpen ? (
          <Pressable accessibilityRole="button" onPress={() => { setDeleteStepOpen(true); setDeleteError(''); }} style={({ pressed }) => [styles.signOut, { borderColor: colors.danger, opacity: pressed ? .65 : 1 }]}>
            <Text style={{ color: colors.danger, fontWeight: '900' }}>{t("Удалить аккаунт")}</Text>
          </Pressable>
        ) : (
          <View style={styles.deleteConfirm}>
            <Text style={[styles.label, { color: colors.text }]}>{t("Подтвердите текущим паролем")}</Text>
            <TextInput accessibilityLabel={t("Пароль для подтверждения удаления")} autoCapitalize="none" autoComplete="current-password" secureTextEntry value={deletePassword} onChangeText={(value) => { setDeletePassword(value); setDeleteError(''); }} placeholder={t("Введите текущий пароль")} placeholderTextColor={colors.muted} editable={!deleting} style={[styles.input, { color: colors.text, borderColor: colors.border, backgroundColor: colors.background }]} />
            {!!deleteError && <Text accessibilityRole="alert" style={{ color: colors.danger }}>{deleteError}</Text>}
            <View style={styles.deleteActions}>
              <Pressable accessibilityRole="button" disabled={deleting} onPress={() => { setDeleteStepOpen(false); setDeletePassword(''); setDeleteError(''); }} style={({ pressed }) => [styles.cancelButton, { borderColor: colors.border, opacity: deleting || pressed ? .55 : 1 }]}>
                <Text style={{ color: colors.text, fontWeight: '800' }}>{t("Отмена")}</Text>
              </Pressable>
              <Pressable accessibilityRole="button" disabled={deleting || !deletePassword} onPress={confirmDeleteAccount} style={({ pressed }) => [styles.dangerConfirmButton, { backgroundColor: colors.danger, opacity: deleting || !deletePassword || pressed ? .55 : 1 }]}>
                {deleting ? <ActivityIndicator color={colors.onPrimary} /> : <Text style={[styles.buttonText, { color: colors.onPrimary }]}>{t("Подтвердить удаление")}</Text>}
              </Pressable>
            </View>
          </View>
        )}
      </View>
      <Pressable accessibilityRole="button" onPress={() => supabase.auth.signOut()} style={[styles.signOut, { borderColor: colors.danger }]}><Text style={{ color: colors.danger, fontWeight: '900' }}>{t("Выйти из аккаунта")}</Text></Pressable>
    </>}
  </ScrollView></KeyboardAvoidingView>;
}

const styles = StyleSheet.create({
  center: { flex: 1, justifyContent: 'center', alignItems: 'center', gap: 12 }, page: { padding: 20, paddingBottom: 44, gap: 13 }, back: { fontSize: 16, fontWeight: '800', paddingVertical: 8 }, title: { fontSize: 32, fontWeight: '900' }, label: { fontSize: 15, fontWeight: '800', marginTop: 4 }, input: { minHeight: 50, borderWidth: 1, borderRadius: 14, paddingHorizontal: 14, fontSize: 16 }, shortInput: { width: 116 }, levels: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 }, chip: { minWidth: 49, alignItems: 'center', borderWidth: 1, borderRadius: 999, paddingHorizontal: 13, paddingVertical: 10 }, card: { borderWidth: 1, borderRadius: 18, padding: 16, gap: 12, marginTop: 6 }, switchRow: { flexDirection: 'row', alignItems: 'center', gap: 12 }, switchCopy: { flex: 1, gap: 3 }, cardTitle: { fontSize: 17, fontWeight: '800' }, copy: { fontSize: 14, lineHeight: 20 }, notice: { fontSize: 12, lineHeight: 18 }, button: { minHeight: 52, borderRadius: 14, alignItems: 'center', justifyContent: 'center', marginTop: 4 }, buttonText: { fontSize: 16, fontWeight: '900' }, secondaryButton: { minHeight: 48, borderWidth: 1, borderRadius: 14, alignItems: 'center', justifyContent: 'center' }, secondaryButtonText: { fontSize: 15, fontWeight: '800' }, linkButton: { paddingVertical: 6 }, linkText: { fontSize: 14, fontWeight: '800' }, deleteConfirm: { gap: 10 }, deleteActions: { flexDirection: 'row', gap: 10 }, cancelButton: { minHeight: 48, borderWidth: 1, borderRadius: 14, paddingHorizontal: 16, alignItems: 'center', justifyContent: 'center' }, dangerConfirmButton: { flex: 1, minHeight: 48, borderRadius: 14, paddingHorizontal: 14, alignItems: 'center', justifyContent: 'center' }, signOut: { minHeight: 50, borderWidth: 1, borderRadius: 14, alignItems: 'center', justifyContent: 'center', marginTop: 4 },
});
