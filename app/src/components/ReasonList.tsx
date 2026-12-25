import { View } from 'react-native';

import type { Reason } from '../api/types';
import { reasonKind, reasonText } from '../domain/reasons';
import { useText } from '../i18n';
import { space } from '../theme';
import { Body } from './ui';

const MARKS: Record<string, string> = { boost: '+', matched: '✓', unmet: '–', relaxed: '–', unknown: '?', ask: '?' };

export function ReasonList({ reasons }: { reasons: Reason[] }) {
  const { t, language } = useText();
  return (
    <View style={{ gap: space.xs }}>
      {reasons.map((r, i) => (
        <Body key={`${r.code}-${i}`}>
          {MARKS[reasonKind(r)] ?? '•'} {reasonText(r, t, language)}
        </Body>
      ))}
    </View>
  );
}
