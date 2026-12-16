/** Small shared pieces: screen frame, text, buttons and notices. */
import type { PropsWithChildren, ReactNode } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import type { TextInputProps } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { colors, font, RADIUS, space, TOUCH } from '../theme';

/** `footer` stays visible below the scrolling part. Set `top` on screens with no header. */
export function Screen({ children, footer, top }: PropsWithChildren<{ footer?: ReactNode; top?: boolean }>) {
  return (
    <SafeAreaView style={styles.screen} edges={top ? ['top', 'left', 'right'] : ['left', 'right']}>
      <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
        {children}
      </ScrollView>
      {footer ? <View style={styles.footer}>{footer}</View> : null}
    </SafeAreaView>
  );
}

export function Heading({ children }: PropsWithChildren) {
  return (
    <Text accessibilityRole="header" style={styles.heading}>
      {children}
    </Text>
  );
}

export function Title({ children }: PropsWithChildren) {
  return (
    <Text accessibilityRole="header" style={styles.title}>
      {children}
    </Text>
  );
}

export function Body({ children, muted }: PropsWithChildren<{ muted?: boolean }>) {
  return <Text style={[styles.body, muted && { color: colors.muted }]}>{children}</Text>;
}

type ButtonProps = {
  label: string;
  onPress: () => void;
  kind?: 'primary' | 'secondary' | 'plain';
  disabled?: boolean;
  busy?: boolean;
};

export function Button({ label, onPress, kind = 'primary', disabled, busy }: ButtonProps) {
  const off = disabled || busy;
  const color = kind === 'primary' ? colors.onPrimary : colors.primary;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled: !!off, busy: !!busy }}
      disabled={off}
      onPress={onPress}
      style={({ pressed }) => [styles.button, styles[kind], (off || pressed) && { opacity: 0.6 }]}
    >
      {busy ? <ActivityIndicator color={color} /> : null}
      <Text style={[styles.buttonText, { color }]}>{label}</Text>
    </Pressable>
  );
}

export function Notice({ children, error }: PropsWithChildren<{ error?: boolean }>) {
  return (
    <View accessibilityLiveRegion="polite" style={[styles.notice, error && styles.noticeError]}>
      <Text style={[styles.body, { color: error ? colors.error : colors.noticeText }]}>{children}</Text>
    </View>
  );
}

export function Card({ children }: PropsWithChildren) {
  return <View style={styles.card}>{children}</View>;
}

export function Field({ label, ...input }: TextInputProps & { label: string }) {
  return (
    <View style={{ gap: space.s }}>
      <Text style={[styles.body, { fontWeight: '600' }]}>{label}</Text>
      <TextInput accessibilityLabel={label} style={styles.input} {...input} />
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.background },
  content: { padding: space.m, gap: space.m, width: '100%', maxWidth: 640, alignSelf: 'center' },
  footer: {
    padding: space.m,
    gap: space.s,
    backgroundColor: colors.surface,
    borderTopWidth: 1,
    borderTopColor: colors.border,
  },
  heading: { fontSize: font.heading, fontWeight: '700', color: colors.text },
  title: { fontSize: font.title, fontWeight: '600', color: colors.text },
  body: { fontSize: font.body, lineHeight: 26, color: colors.text },
  button: {
    minHeight: TOUCH,
    flexDirection: 'row',
    gap: space.s,
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: RADIUS,
    paddingHorizontal: space.m,
    paddingVertical: space.s,
  },
  primary: { backgroundColor: colors.primary },
  secondary: { backgroundColor: colors.surface, borderWidth: 1.5, borderColor: colors.primary },
  plain: {},
  buttonText: { fontSize: font.body, fontWeight: '600', textAlign: 'center', flexShrink: 1 },
  notice: { backgroundColor: colors.notice, borderRadius: RADIUS, padding: space.m },
  noticeError: { backgroundColor: colors.surface, borderWidth: 1.5, borderColor: colors.error },
  card: {
    backgroundColor: colors.surface,
    borderRadius: RADIUS,
    borderWidth: 1,
    borderColor: colors.border,
    padding: space.m,
    gap: space.s,
  },
  input: {
    minHeight: TOUCH,
    backgroundColor: colors.surface,
    borderWidth: 1.5,
    borderColor: colors.border,
    borderRadius: RADIUS,
    paddingHorizontal: space.m,
    fontSize: font.body,
    color: colors.text,
  },
});
