import { Pressable, StyleSheet, Text, View } from 'react-native';

import type { ResultItem } from '../api/types';
import { categoryLabel } from '../domain/codes';
import { distanceText, reasonKind } from '../domain/reasons';
import { useText } from '../i18n';
import { colors, font, RADIUS, space } from '../theme';
import { ProvenanceTag } from './ProvenanceTag';
import { ReasonList } from './ReasonList';
import { ScoreBadge } from './ScoreBadge';

type Props = { item: ResultItem; toCheck: boolean; onPress: () => void };

export function ServiceCard({ item, toCheck, onPress }: Props) {
  const { t, label } = useText();
  const { service } = item;
  // The type and distance are already on the card, so the two reasons say something new.
  // They are used only when there is nothing else to fill the two places.
  // The tag at the bottom already says when a service is not verified.
  const shown = item.reasons.filter((r) => reasonKind(r) !== 'info' && r.code !== 'UNKNOWN_VERIFICATION');
  const repeated = shown.filter((r) => ['MATCHED_CATEGORY', 'MATCHED_DISTANCE'].includes(r.code));
  const rest = shown.filter((r) => !repeated.includes(r));
  // On "To check", lead with what is not confirmed.
  const first = toCheck ? rest.filter((r) => reasonKind(r) === 'unknown') : [];
  const reasons = [...new Set([...first, ...rest, ...repeated])].slice(0, 2);
  return (
    <Pressable accessibilityRole="button" onPress={onPress} style={styles.card}>
      <Text style={styles.name}>{label({ en: service.name_en, ms: service.name_ms })}</Text>
      <Text style={styles.meta}>
        {label(categoryLabel(service.category_code))} · {distanceText(item.distance_km, t)}
      </Text>
      <ScoreBadge score={item.display_score} />
      <ReasonList reasons={reasons} />
      <View>
        <ProvenanceTag date={service.last_verified_at} isDemo={service.is_demo} />
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: colors.surface,
    borderRadius: RADIUS,
    borderWidth: 1,
    borderColor: colors.border,
    padding: space.m,
    gap: space.s,
  },
  name: { fontSize: font.title, fontWeight: '600', color: colors.text },
  meta: { fontSize: font.small, color: colors.muted },
});
