/** Small shared pieces: screen frame, text, buttons and notices. */
import { BottomTabBarHeightContext } from '@react-navigation/bottom-tabs';
import { useContext, useEffect, type PropsWithChildren, type ReactNode } from 'react';
import {
  AccessibilityInfo,
  ActivityIndicator,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import type { TextInputProps } from 'react-native';
import { SafeAreaView, useSafeAreaInsets } from 'react-native-safe-area-context';

import i18n, { useText, type Language } from '../i18n';
import { colors, font, GROW, MAIN_BUTTON, RADIUS, space, TOUCH } from '../theme';

/** `footer` stays visible below the scrolling part. Set `top` on screens with no header: it adds the language switch (FR-04). */
export function Screen({ children, footer, top }: PropsWithChildren<{ footer?: ReactNode; top?: boolean }>) {
  const insets = useSafeAreaInsets();
  // Android draws the app under its own navigation bar. In the tabs, the tab bar already makes room for it.
  const inTabs = useContext(BottomTabBarHeightContext) !== undefined;
  const bottom = space.m + (inTabs ? 0 : insets.bottom);
  return (
    <SafeAreaView style={styles.screen} edges={top ? ['top', 'left', 'right'] : ['left', 'right']}>
      <ScrollView
        contentContainerStyle={[styles.content, !footer && { paddingBottom: bottom }]}
        keyboardShouldPersistTaps="handled"
      >
        {top ? (
          <View style={{ alignSelf: 'flex-end' }}>
            <LanguageSwitch />
          </View>
        ) : null}
        {children}
      </ScrollView>
      {footer ? <View style={[styles.footer, { paddingBottom: bottom }]}>{footer}</View> : null}
    </SafeAreaView>
  );
}

/** Each language is named in itself, so these are not in en.json and ms.json. */
const LANGUAGES: { code: Language; short: string; name: string }[] = [
  { code: 'en', short: 'EN', name: 'English' },
  { code: 'ms', short: 'BM', name: 'Bahasa Melayu' },
];

/** Shows both languages and which one is on. It does not grow with the text setting, so it fits a header. */
export function LanguageSwitch() {
  const { t, language } = useText();
  return (
    <View accessibilityRole="radiogroup" accessibilityLabel={t('common.language')} style={{ flexDirection: 'row' }}>
      {LANGUAGES.map(({ code, short, name }, i) => {
        const on = code === language;
        return (
          <Pressable
            key={code}
            accessibilityRole="radio"
            accessibilityLabel={name}
            accessibilityState={{ checked: on }}
            aria-checked={on}
            onPress={() => void i18n.changeLanguage(code)}
            style={[styles.language, i ? styles.languageEnd : styles.languageStart, on && styles.languageOn]}
          >
            <Text allowFontScaling={false} style={[styles.languageText, on && { color: colors.onPrimary }]}>
              {short}
            </Text>
          </Pressable>
        );
      })}
    </View>
  );
}

export function Heading({ children }: PropsWithChildren) {
  return (
    <Text accessibilityRole="header" maxFontSizeMultiplier={GROW.heading} style={styles.heading}>
      {children}
    </Text>
  );
}

export function Title({ children }: PropsWithChildren) {
  return (
    <Text accessibilityRole="header" maxFontSizeMultiplier={GROW.title} style={styles.title}>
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
  /** The main button of the screen, at its full height even when it is not filled. */
  main?: boolean;
  /** A header has a fixed height, so its text can grow only a little. */
  inHeader?: boolean;
};

export function Button({ label, onPress, kind = 'primary', disabled, busy, main, inHeader }: ButtonProps) {
  const off = disabled || busy;
  const color = kind === 'primary' ? colors.onPrimary : colors.primary;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled: !!off, busy: !!busy }}
      disabled={off}
      onPress={onPress}
      style={({ pressed }) => [
        styles.button,
        styles[kind],
        main && { minHeight: MAIN_BUTTON },
        inHeader && { paddingHorizontal: space.s },
        (off || pressed) && { opacity: 0.6 },
      ]}
    >
      {busy ? <ActivityIndicator color={color} /> : null}
      <Text maxFontSizeMultiplier={inHeader ? GROW.header : undefined} style={[styles.buttonText, { color }]}>
        {label}
      </Text>
    </Pressable>
  );
}

/** Errors look like any other notice, because the words say what went wrong. A screen reader hears them at once. */
export function Notice({ children, error }: PropsWithChildren<{ error?: boolean }>) {
  const words = [children].flat().join('');
  useEffect(() => {
    // iOS has no live regions. Android reads the notice by itself.
    if (Platform.OS === 'ios') AccessibilityInfo.announceForAccessibility(words);
  }, [words]);
  return (
    <View
      accessibilityRole={error ? 'alert' : undefined}
      accessibilityLiveRegion={error ? 'assertive' : 'polite'}
      style={styles.notice}
    >
      <Text style={[styles.body, { color: colors.noticeText }]}>{children}</Text>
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
  language: {
    width: TOUCH,
    height: TOUCH,
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 1.5,
    borderColor: colors.primary,
    backgroundColor: colors.surface,
  },
  languageStart: { borderTopLeftRadius: TOUCH / 2, borderBottomLeftRadius: TOUCH / 2 },
  languageEnd: { borderTopRightRadius: TOUCH / 2, borderBottomRightRadius: TOUCH / 2 },
  languageOn: { backgroundColor: colors.primary },
  languageText: { fontSize: font.small, fontWeight: '700', color: colors.primary },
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
  primary: { backgroundColor: colors.primary, minHeight: MAIN_BUTTON },
  secondary: { backgroundColor: colors.surface, borderWidth: 1.5, borderColor: colors.primary },
  plain: {},
  buttonText: { fontSize: font.body, fontWeight: '600', textAlign: 'center', flexShrink: 1 },
  notice: {
    backgroundColor: colors.notice,
    borderRadius: RADIUS,
    borderWidth: 1.5,
    borderColor: colors.attention,
    padding: space.m,
  },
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
