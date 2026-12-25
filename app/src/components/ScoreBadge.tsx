import { StyleSheet, Text, View } from 'react-native';

import { useText } from '../i18n';
import { colors, font } from '../theme';

/** Shown as "86 /100 match", never as a percentage (handover section 11). */
export function ScoreBadge({ score }: { score: number }) {
  const { t } = useText();
  return (
    <View accessible accessibilityLabel={t('results.scoreLabel', { score })} style={styles.row}>
      <Text style={styles.score}>{score}</Text>
      <Text style={styles.rest}>/100 {t('results.score')}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'baseline', gap: 4 },
  score: { fontSize: font.heading, fontWeight: '700', color: colors.primary },
  rest: { fontSize: font.small, color: colors.muted },
});
