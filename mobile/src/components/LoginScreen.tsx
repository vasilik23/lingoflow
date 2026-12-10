import { t } from '../lib/locale';
import { useState } from 'react';
import { ActivityIndicator, KeyboardAvoidingView, Linking, Platform, Pressable, StyleSheet, Text, TextInput, View } from 'react-native';
import { supabase } from '../lib/supabase';
import type { Colors } from '../theme';

const REGISTER_URL = 'https://lingoflow-learn.vercel.app/register/';
const FORGOT_PASSWORD_URL = 'https://lingoflow-learn.vercel.app/forgot-password/';
const PRIVACY_URL = 'https://lingoflow-learn.vercel.app/privacy/';

export function LoginScreen({ colors, booting }: { colors: Colors; booting: boolean }) {
  const [email, setEmail] = useState(''); const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false); const [error, setError] = useState('');
  async function signIn() {
    if (!email.trim() || !password) return setError(t("Введите email и пароль."));
    setSubmitting(true); setError('');
    const { error: authError } = await supabase.auth.signInWithPassword({ email: email.trim(), password });
    if (authError) setError(t("Не удалось войти. Проверьте данные и соединение."));
    setSubmitting(false);
  }
  async function openExternal(url: string) {
    try {
      await Linking.openURL(url);
    } catch {
      setError(t("Не удалось открыть ссылку."));
    }
  }
  return <KeyboardAvoidingView behavior={Platform.OS === 'ios' ? 'padding' : undefined} style={styles.center}>
    <View style={[styles.card, { backgroundColor: colors.surface, borderColor: colors.border }]}>
      <Text style={[styles.brand, { color: colors.primary }]}>LingoFlow</Text>
      <Text style={[styles.title, { color: colors.text }]}>{t("Продолжим польский?")}</Text>
      <Text style={[styles.copy, { color: colors.muted }]}>{t("Войдите, чтобы продолжить обучение с персональным планом и прогрессом.")}</Text>
      <Text style={[styles.label, { color: colors.text }]}>Email</Text>
      <TextInput accessibilityLabel="Email" autoCapitalize="none" autoComplete="email" keyboardType="email-address" value={email} onChangeText={setEmail} style={[styles.input, { color: colors.text, borderColor: colors.border }]} />
      <Text style={[styles.label, { color: colors.text }]}>{t("Пароль")}</Text>
      <TextInput accessibilityLabel={t("Пароль")} autoCapitalize="none" autoComplete="current-password" secureTextEntry value={password} onChangeText={setPassword} onSubmitEditing={signIn} style={[styles.input, { color: colors.text, borderColor: colors.border }]} />
      {!!error && <Text accessibilityRole="alert" style={[styles.error, { color: colors.danger }]}>{error}</Text>}
      <Pressable accessibilityRole="button" disabled={booting || submitting} onPress={signIn} style={({ pressed }) => [styles.button, { backgroundColor: colors.primary, opacity: pressed || booting || submitting ? 0.65 : 1 }]}>
        {booting || submitting ? <ActivityIndicator color={colors.onPrimary} /> : <Text style={[styles.buttonText, { color: colors.onPrimary }]}>{t("Войти")}</Text>}
      </Pressable>
      <View style={styles.links}>
        <Pressable accessibilityRole="link" onPress={() => void openExternal(REGISTER_URL)} style={styles.linkButton}>
          <Text style={[styles.linkText, { color: colors.primary }]}>{t("Создать аккаунт")}</Text>
        </Pressable>
        <Pressable accessibilityRole="link" onPress={() => void openExternal(FORGOT_PASSWORD_URL)} style={styles.linkButton}>
          <Text style={[styles.linkText, { color: colors.primary }]}>{t("Забыли пароль?")}</Text>
        </Pressable>
      </View>
      <Pressable accessibilityRole="link" onPress={() => void openExternal(PRIVACY_URL)} style={styles.privacyLink}>
        <Text style={[styles.privacyText, { color: colors.muted }]}>{t("Политика конфиденциальности")}</Text>
      </Pressable>
      <Text style={[styles.note, { color: colors.muted }]}>{t("Сессия хранится в защищённом хранилище устройства. Service-role ключ приложению не нужен.")}</Text>
    </View>
  </KeyboardAvoidingView>;
}

const styles = StyleSheet.create({
  center: { flex: 1, justifyContent: 'center', padding: 20 }, card: { borderWidth: 1, borderRadius: 24, padding: 24, gap: 10 }, brand: { fontSize: 16, fontWeight: '800' },
  title: { fontSize: 30, fontWeight: '800', marginTop: 4 }, copy: { fontSize: 16, lineHeight: 23, marginBottom: 12 }, label: { fontSize: 14, fontWeight: '700', marginTop: 4 },
  input: { borderWidth: 1, borderRadius: 12, minHeight: 48, paddingHorizontal: 14, fontSize: 16 }, error: { lineHeight: 20 },
  button: { minHeight: 50, borderRadius: 14, alignItems: 'center', justifyContent: 'center', marginTop: 8 }, buttonText: { fontSize: 16, fontWeight: '800' },
  links: { flexDirection: 'row', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12, marginTop: 6 }, linkButton: { paddingVertical: 6 }, linkText: { fontSize: 14, fontWeight: '700' },
  privacyLink: { paddingVertical: 4 }, privacyText: { fontSize: 13, fontWeight: '600', textDecorationLine: 'underline' },
  note: { fontSize: 12, lineHeight: 18, marginTop: 4 },
});
