/**
 * Discover and Saved are placeholders for the demo (handover section 11). Both are planned for
 * Capstone II. Each says what it will do and leads back to the caregiver's results, so the demo
 * never reaches a dead end.
 */
import { View } from 'react-native';

import { Body, Button, Card, Heading, Notice, Screen, Title } from '../components/ui';
import { categories, categoryLabel } from '../domain/codes';
import { useText } from '../i18n';
import type { TabProps } from '../navigation';
import { space } from '../theme';

export function DiscoverScreen({ navigation }: TabProps<'Discover'>) {
  const { t, label } = useText();
  return (
    <Screen top>
      <Heading>{t('tabs.Discover')}</Heading>
      <Body>{t('discover.body')}</Body>
      <Notice>{t('common.comingSoon')}</Notice>
      <Card>
        <Title>{t('discover.types')}</Title>
        <View style={{ gap: space.xs }}>
          {categories.map((c) => (
            <Body key={c.code} muted>
              • {label(categoryLabel(c.code))}
            </Body>
          ))}
        </View>
      </Card>
      <Button kind="secondary" label={t('common.seeForYou')} onPress={() => navigation.navigate('ForYou')} />
    </Screen>
  );
}

export function SavedScreen({ navigation }: TabProps<'Saved'>) {
  const { t } = useText();
  return (
    <Screen top>
      <Heading>{t('tabs.Saved')}</Heading>
      <Body>{t('saved.body')}</Body>
      <Notice>{t('common.comingSoon')}</Notice>
      <Card>
        <Title>{t('saved.empty')}</Title>
        <Body muted>{t('saved.emptyBody')}</Body>
      </Card>
      <Button kind="secondary" label={t('common.seeForYou')} onPress={() => navigation.navigate('ForYou')} />
    </Screen>
  );
}
