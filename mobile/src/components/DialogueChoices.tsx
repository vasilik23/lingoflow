import { Pressable, StyleSheet, Text, View } from 'react-native';
import type { Colors } from '../theme';

export function DialogueChoices({ options, selected, disabled, colors, onChoose }: {
  options: readonly { id: string; text: string }[];
  selected?: string;
  disabled?: boolean;
  colors: Colors;
  onChoose: (id: string) => void;
}) {
  const confirm = selected !== undefined;
  return <View style={styles.group} accessibilityRole={confirm ? "radiogroup" : undefined}>
    {options.map((option) => <Pressable key={option.id} accessibilityRole={confirm ? "radio" : "button"}
      accessibilityState={{ checked: confirm ? selected === option.id : undefined, disabled }}
      disabled={disabled} onPress={() => onChoose(option.id)} style={({ pressed }) => [styles.option, {
        borderColor: selected === option.id ? colors.primary : colors.border,
        backgroundColor: selected === option.id ? colors.selected : colors.surface,
        opacity: disabled ? 0.6 : pressed ? 0.75 : 1,
      }]}>
      <Text style={{ color: colors.text }}>{option.text}</Text>
    </Pressable>)}
  </View>;
}

const styles = StyleSheet.create({
  group: { gap: 8 },
  option: { minHeight: 48, borderWidth: 1, borderRadius: 13, padding: 13, justifyContent: 'center' },
});
