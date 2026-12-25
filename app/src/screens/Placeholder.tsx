import { Body, Heading, Screen } from '../components/ui';
import { useText } from '../i18n';
import type { TabProps } from '../navigation';

/** Discover and Saved are placeholders for the demo (handover section 11). */
export function PlaceholderScreen({ route }: TabProps<'Discover' | 'Saved'>) {
  const { t } = useText();
  return (
    <Screen top>
      <Heading>{t(`tabs.${route.name}`)}</Heading>
      <Body>{t('common.soon')}</Body>
    </Screen>
  );
}
