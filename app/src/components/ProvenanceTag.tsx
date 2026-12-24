import { StyleSheet, Text } from 'react-native';

import { formatDate } from '../domain/reasons';
import { useText } from '../i18n';
import { colors, font, space } from '../theme';

/** Every result says when its details were checked, if at all, and whether it is made-up demo data. */
export function ProvenanceTag({ date, isDemo }: { date: string | null; isDemo: boolean }) {
  const { t, language } = useText();
  if (!date) return <Text style={styles.unverified}>{t('results.notVerified')}</Text>;
  return (
    <Text style={styles.text}>
      {t(isDemo ? 'results.checked' : 'results.checkedOnline', { date: formatDate(date, language) })}
      {isDemo ? ` · ${t('common.demo')}` : ''}
    </Text>
  );
}

const styles = StyleSheet.create({
  text: { fontSize: font.small, color: colors.muted },
  unverified: {
    fontSize: font.small,
    fontWeight: '600',
    color: colors.noticeText,
    backgroundColor: colors.notice,
    padding: space.s,
  },
});
