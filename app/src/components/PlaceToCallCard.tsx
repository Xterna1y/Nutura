import { useState } from 'react';
import { Linking } from 'react-native';

import type { PlaceToCall } from '../api/types';
import { categoryLabel } from '../domain/codes';
import { distanceText } from '../domain/reasons';
import { useText } from '../i18n';
import { ProvenanceTag } from './ProvenanceTag';
import { Body, Button, Card, Notice, Title } from './ui';

/** A place nobody has verified. It has no score, so it never looks like a match. */
export function PlaceToCallCard({ place, onDetails }: { place: PlaceToCall; onDetails: () => void }) {
  const { t, label } = useText();
  const [failed, setFailed] = useState(false);
  const { service } = place;
  const types = [service.category_code, ...place.also_provides].map((c) => label(categoryLabel(c)));
  return (
    <Card>
      <Title>{label({ en: service.name_en, ms: service.name_ms })}</Title>
      <Body muted>
        {types.join(', ')} · {distanceText(place.distance_km, t)}
      </Body>
      <ProvenanceTag date={service.last_verified_at} isDemo={service.is_demo} />
      {failed ? <Notice error>{t('service.cannotOpen')}</Notice> : null}
      <Button
        label={t('results.callNumber', { phone: place.phone })}
        onPress={() => void Linking.openURL(`tel:${place.phone}`).catch(() => setFailed(true))}
      />
      <Button kind="plain" label={t('results.details')} onPress={onDetails} />
    </Card>
  );
}
