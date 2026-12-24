import { useCallback, useEffect, useState } from 'react';
import { Linking } from 'react-native';

import { api } from '../api/client';
import type { ServiceDetail } from '../api/types';
import { ProvenanceTag } from '../components/ProvenanceTag';
import { ReasonList } from '../components/ReasonList';
import { ScoreBadge } from '../components/ScoreBadge';
import { ServicePhotos } from '../components/ServicePhotos';
import { Body, Button, Card, Heading, Notice, Screen, Title } from '../components/ui';
import { categoryLabel } from '../domain/codes';
import { mapsUrl } from '../domain/maps';
import { distanceText, reasonKind } from '../domain/reasons';
import { useText } from '../i18n';
import type { ScreenProps } from '../navigation';
import { useSession } from '../state/session';

export function ServiceDetailScreen({ route }: ScreenProps<'ServiceDetail'>) {
  const { item } = route.params;
  // A place to call has no score or reasons.
  const match = 'display_score' in item ? item : null;
  const reasons = match?.reasons ?? [];
  const { t, label } = useText();
  const handle = useSession((s) => s.handle);
  const [detail, setDetail] = useState<ServiceDetail | null>(null);
  const [error, setError] = useState('');

  const load = useCallback(() => {
    api
      .service(item.service_id)
      .then((d) => {
        setDetail(d);
        setError('');
      })
      .catch((e) => setError(`errors.${handle(e)}`));
  }, [handle, item.service_id]);
  useEffect(load, [load]);

  const open = (url: string) =>
    void Linking.openURL(url).catch(() => setError('service.cannotOpen'));
  const kinds = (...wanted: string[]) => reasons.filter((r) => wanted.includes(reasonKind(r)));
  const why = kinds('boost', 'matched', 'unmet');
  const toAsk = kinds('unknown', 'ask');
  // Skip what the reasons above already say. Anything else unknown is still worth asking about.
  const covered = new Set<unknown>(
    reasons.flatMap((r) => [
      (r.params as { capability?: string } | undefined)?.capability,
      { UNKNOWN_LANGUAGE: 'languages', UNKNOWN_COST: 'cost', UNKNOWN_ACCESS: 'step_free', UNKNOWN_SCHEDULE: 'schedule', UNKNOWN_SUBSIDY: 'subsidy_accepted' }[r.code],
    ]),
  );
  if (detail?.cost_unit === 'free') covered.add('subsidy_accepted');
  const alsoAsk = (detail?.unknown_fields ?? []).filter((f) => !f.startsWith('rule_') && !covered.has(f));

  return (
    <Screen
      footer={
        detail && (detail.phone || detail.whatsapp) ? (
          <>
            {detail.phone ? (
              <Button label={t('service.call')} onPress={() => open(`tel:${detail.phone}`)} />
            ) : null}
            {detail.whatsapp ? (
              <Button
                kind="secondary"
                label={t('service.whatsapp')}
                onPress={() => open(`https://wa.me/${detail.whatsapp!.replace(/\D/g, '')}`)}
              />
            ) : null}
          </>
        ) : null
      }
    >
      <Heading>{label({ en: item.service.name_en, ms: item.service.name_ms })}</Heading>
      <Body muted>
        {label(categoryLabel(item.service.category_code))} · {distanceText(item.distance_km, t)}
      </Body>
      {detail ? (
        <ServicePhotos
          photos={detail.photos}
          category={detail.category_code}
          name={label({ en: detail.name_en, ms: detail.name_ms })}
          onOpen={open}
        />
      ) : null}
      {match ? <ScoreBadge score={match.display_score} /> : null}
      <ProvenanceTag date={item.service.last_verified_at} isDemo={item.service.is_demo} />
      {error ? (
        <>
          <Notice error>{t(error, { defaultValue: t('errors.UNKNOWN') })}</Notice>
          {detail ? null : <Button kind="secondary" label={t('common.retry')} onPress={load} />}
        </>
      ) : null}
      {detail ? (
        <>
          {/* TODO(Thomas): provider descriptions are English only for now. */}
          <Body>{detail.description_en}</Body>
          <Body muted>{t('service.by', { name: detail.provider_name })}</Body>
          {detail.address && !detail.home_based ? (
            <>
              <Body>{detail.address}</Body>
              <Button
                kind="secondary"
                label={t('service.maps')}
                onPress={() => open(mapsUrl(detail.address!))}
              />
            </>
          ) : null}
        </>
      ) : null}
      {match ? (
        <Card>
          <Title>{t('service.why')}</Title>
          <ReasonList reasons={why} />
        </Card>
      ) : null}
      {toAsk.length || alsoAsk.length ? (
        <Card>
          <Title>{t('service.check')}</Title>
          <ReasonList reasons={toAsk} />
          {alsoAsk.length ? <Body>? {alsoAsk.map((f) => t(`capability.${f}`)).join(', ')}</Body> : null}
        </Card>
      ) : null}
    </Screen>
  );
}
