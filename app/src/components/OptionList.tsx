import { Pressable, StyleSheet, Text, View } from 'react-native';

import { useText, type Label } from '../i18n';
import { colors, font, RADIUS, space, TOUCH } from '../theme';

type Props = {
  options: { code: string; label: Label; note?: string }[];
  selected: string[];
  multi?: boolean;
  onPress: (code: string) => void;
};

export function OptionList({ options, selected, multi, onPress }: Props) {
  const { label } = useText();
  return (
    <View style={{ gap: space.s }} accessibilityRole={multi ? undefined : 'radiogroup'}>
      {options.map((o) => {
        const on = selected.includes(o.code);
        return (
          <Pressable
            key={o.code}
            accessibilityRole={multi ? 'checkbox' : 'radio'}
            accessibilityLabel={[label(o.label), o.note].filter(Boolean).join('. ')}
            accessibilityState={{ checked: on }}
            aria-checked={on}
            onPress={() => onPress(o.code)}
            style={[styles.option, on && styles.on]}
          >
            {/* The mark means colour is never the only sign that an option is chosen. */}
            <View style={[styles.mark, { borderRadius: multi ? 6 : 14 }, on && styles.markOn]}>
              <Text allowFontScaling={false} style={styles.tick}>{on ? '✓' : ''}</Text>
            </View>
            <View style={{ flex: 1 }}>
              <Text style={styles.text}>{label(o.label)}</Text>
              {o.note ? <Text style={styles.note}>{o.note}</Text> : null}
            </View>
          </Pressable>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  option: {
    minHeight: TOUCH + 8,
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.m,
    padding: space.m,
    backgroundColor: colors.surface,
    borderRadius: RADIUS,
    borderWidth: 1.5,
    borderColor: colors.border,
  },
  on: { backgroundColor: colors.selected, borderColor: colors.primary },
  mark: {
    width: 28,
    height: 28,
    borderWidth: 2,
    borderColor: colors.border,
    alignItems: 'center',
    justifyContent: 'center',
  },
  markOn: { backgroundColor: colors.primary, borderColor: colors.primary },
  tick: { color: colors.onPrimary, fontSize: font.small, fontWeight: '700' },
  text: { fontSize: font.body, color: colors.text },
  note: { fontSize: font.small, color: colors.muted },
});
