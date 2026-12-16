import { StyleSheet, Text } from 'react-native';

import { formatDate } from '../domain/reasons';
import { useText } from '../i18n';
import { colors, font } from '../theme';

/** Every result says when its details were checked, and whether it is made-up demo data. */
export function ProvenanceTag({ date, isDemo }: { date: string; isDemo: boolean }) {
  const { t, language } = useText();
  return (
    <Text style={styles.text}>
      {t('results.checked', { date: formatDate(date, language) })}
      {isDemo ? ` · ${t('common.demo')}` : ''}
    </Text>
  );
}

const styles = StyleSheet.create({ text: { fontSize: font.small, color: colors.muted } });
