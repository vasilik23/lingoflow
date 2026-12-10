import { Pressable, StyleSheet, Text, View } from 'react-native';
import { format, t } from '../lib/locale';
import type { Colors } from '../theme';

export function PhraseBuilder({ parts, order, disabled, colors, onToggle, onReset }: {
  parts: readonly string[];
  order: readonly number[];
  disabled?: boolean;
  colors: Colors;
  onToggle: (index: number) => void;
  onReset?: () => void;
}) {
  const part = (index: number, placed: boolean) => <Pressable key={index} accessibilityRole="button"
    accessibilityLabel={format(placed ? "Убрать «{0}»" : "Добавить «{0}»", parts[index])}
    disabled={disabled} onPress={() => onToggle(index)}
    style={[styles.token, { borderColor: placed ? colors.primary : colors.border, backgroundColor: colors.surface, opacity: disabled ? 0.75 : 1 }]}>
    <Text style={{ color: colors.text }}>{parts[index]}</Text>
  </Pressable>;
  return <View style={styles.builder}>
    <Text style={[styles.label, { color: colors.muted }]}>{t("Твоя фраза")}</Text>
    <View style={[styles.placed, { borderColor: colors.border }]}>
      {order.length > 0 ? order.map((index) => part(index, true))
        : <Text style={{ color: colors.muted }}>{t("Выбери части фразы по порядку.")}</Text>}
    </View>
    <View style={styles.bank}>{parts.map((_, index) => !order.includes(index) && part(index, false))}</View>
    {onReset && !disabled && order.length > 0 && <Pressable accessibilityRole="button" onPress={onReset} style={styles.reset}>
      <Text style={{ color: colors.primary, fontWeight: '700' }}>{t("Сбросить")}</Text>
    </Pressable>}
  </View>;
}

const styles = StyleSheet.create({
  builder: { gap: 8 },
  label: { fontWeight: '700' },
  bank: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  placed: { minHeight: 54, flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 6, padding: 6, borderWidth: 1, borderRadius: 12 },
  token: { minHeight: 44, justifyContent: 'center', borderWidth: 1, borderRadius: 11, paddingHorizontal: 10, paddingVertical: 6 },
  reset: { minHeight: 44, justifyContent: 'center', alignSelf: 'flex-start', paddingHorizontal: 8 },
});
