import { useFocusEffect } from '@react-navigation/native';
import { useCallback, useState } from 'react';
import { ActivityIndicator, Linking, Pressable, StyleSheet, Text, View } from 'react-native';

import { PlaceToCallCard } from '../components/PlaceToCallCard';
import { ServiceCard } from '../components/ServiceCard';
import { Body, Button, Heading, Notice, Screen, Title } from '../components/ui';
import { categoryLabel, suggestionLabel, supportContact } from '../domain/codes';
import { lowerFirst } from '../domain/reasons';
import { useText } from '../i18n';
import type { TabProps } from '../navigation';
import { useDraft } from '../state/draft';
import { useResults } from '../state/results';
import { useSession } from '../state/session';
import { colors, font, space, TOUCH } from '../theme';

export function ForYouScreen({ navigation }: TabProps<'ForYou'>) {
  const { t, label } = useText();
  const { run, loading, load, create } = useResults();
  const handle = useSession((s) => s.handle);
  const { approvedSuggestions, setApprovedSuggestions } = useDraft();
  const [tab, setTab] = useState<'confirmed' | 'unconfirmed'>('confirmed');
  const [error, setError] = useState('');

  const attempt = useCallback(
    async (work: () => Promise<void>) => {
      setError('');
      try {
        await work();
      } catch (e) {
        setError(t(`errors.${handle(e)}`, { defaultValue: t('errors.UNKNOWN') }));
      }
    },
    [handle, t],
  );
  useFocusEffect(
    useCallback(() => {
      void attempt(load);
    }, [attempt, load]),
  );

  if (!run) {
    return (
      <Screen top>
        <Heading>{t('tabs.ForYou')}</Heading>
        {error ? <Notice error>{error}</Notice> : null}
        {loading ? (
          <>
            <ActivityIndicator size="large" color={colors.primary} />
            <Body>{t('results.finding')}</Body>
          </>
        ) : error ? (
          <Button label={t('common.retry')} onPress={() => void attempt(load)} />
        ) : (
          <>
            <Body>{t('results.noRun')}</Body>
            <Button label={t('home.start')} onPress={() => navigation.navigate('BeforeQuestions')} />
          </>
        )}
      </Screen>
    );
  }

  const refresh = (categories = run.approved_categories, km?: number) =>
    void attempt(() => create(run.profile_version_id, categories, km));
  const addCategory = (code: string) => {
    setApprovedSuggestions([...new Set([...approvedSuggestions, code])]);
    refresh([...run.approved_categories, code]);
  };
  const total = run.confirmed.length + run.unconfirmed.length;
  const items = run[tab];

  return (
    <Screen top>
      <Heading>{t('tabs.ForYou')}</Heading>
      {error ? <Notice error>{error}</Notice> : null}
      {run.status === 'outdated' ? (
        <>
          <Notice>{t('results.outdated')}</Notice>
          <Button label={t('results.refresh')} busy={loading} onPress={() => refresh()} />
        </>
      ) : null}

      {total === 0 ? (
        <>
          <Title>{t('results.noMatch')}</Title>
          {run.relaxation_options.map((o) => (
            <Button
              key={`${o.type}-${o.distance_limit_km ?? o.category}`}
              kind="secondary"
              busy={loading}
              label={
                o.type === 'DISTANCE'
                  ? t('results.widen', { km: o.distance_limit_km, n: o.would_find })
                  : t('results.addType', { type: lowerFirst(label(categoryLabel(o.category!))), n: o.would_find })
              }
              onPress={() =>
                o.type === 'DISTANCE'
                  ? refresh(run.approved_categories, o.distance_limit_km!)
                  : addCategory(o.category!)
              }
            />
          ))}
          <Button
            kind="plain"
            label={t('results.support', { name: label(supportContact.name), phone: supportContact.phone })}
            onPress={() => void Linking.openURL(`tel:${supportContact.phone}`).catch(() => undefined)}
          />
        </>
      ) : (
        <>
          <View style={styles.tabs} accessibilityRole="tablist">
            {(['confirmed', 'unconfirmed'] as const).map((key) => (
              <Pressable
                key={key}
                accessibilityRole="tab"
                accessibilityState={{ selected: tab === key }}
                aria-selected={tab === key}
                onPress={() => setTab(key)}
                style={[styles.tab, tab === key && styles.tabOn]}
              >
                <Text style={[styles.tabText, tab === key && styles.tabTextOn]}>
                  {t(key === 'confirmed' ? 'results.matches' : 'results.toCheck', { n: run[key].length })}
                </Text>
              </Pressable>
            ))}
          </View>
          {tab === 'unconfirmed' ? <Body muted>{t('results.toCheckHelp')}</Body> : null}
          {items.length === 0 ? <Body>{t('results.emptyTab')}</Body> : null}
          {items.map((item) => (
            <ServiceCard
              key={item.service_id}
              item={item}
              toCheck={tab === 'unconfirmed'}
              onPress={() => navigation.navigate('ServiceDetail', { item })}
            />
          ))}
          {run.suggested_categories.length ? <Title>{t('results.alsoHelp')}</Title> : null}
          {run.suggested_categories.map((s) => (
            <View key={s.code} style={{ gap: space.xs }}>
              <Button
                kind="secondary"
                busy={loading}
                label={t('results.add', { type: lowerFirst(label(categoryLabel(s.code))) })}
                onPress={() => addCategory(s.code)}
              />
              <Body muted>{label(suggestionLabel(s.because))}</Body>
            </View>
          ))}
        </>
      )}
      {run.to_call.length ? (
        <>
          <Title>{t('results.toCall')}</Title>
          <Body muted>{t('results.toCallHelp')}</Body>
        </>
      ) : null}
      {run.to_call.map((place) => (
        <PlaceToCallCard
          key={place.service_id}
          place={place}
          onDetails={() => navigation.navigate('ServiceDetail', { item: place })}
        />
      ))}
    </Screen>
  );
}

const styles = StyleSheet.create({
  tabs: { flexDirection: 'row', borderBottomWidth: 1, borderBottomColor: colors.border },
  tab: {
    flex: 1,
    minHeight: TOUCH,
    justifyContent: 'center',
    alignItems: 'center',
    borderBottomWidth: 4,
    borderBottomColor: 'transparent',
  },
  tabOn: { borderBottomColor: colors.primary },
  tabText: { fontSize: font.body, color: colors.muted },
  tabTextOn: { color: colors.primary, fontWeight: '700' },
});
