import { Body, Screen } from '../components/ui';
import { useText } from '../i18n';

/** Discover and Saved are placeholders for the demo (handover section 11). */
export function PlaceholderScreen() {
  const { t } = useText();
  return (
    <Screen top>
      <Body>{t('common.soon')}</Body>
    </Screen>
  );
}
