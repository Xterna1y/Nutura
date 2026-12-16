import { useState } from 'react';

import { LanguageButton } from '../components/LanguageButton';
import { Body, Button, Heading, Notice, Screen } from '../components/ui';
import { useText } from '../i18n';
import { useSession } from '../state/session';

export function ConsentScreen() {
  const { t } = useText();
  const { giveConsent, leave, handle } = useSession();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const agree = async () => {
    setBusy(true);
    setError('');
    try {
      await giveConsent();
    } catch (e) {
      setError(t(`errors.${handle(e)}`, { defaultValue: t('errors.UNKNOWN') }));
      setBusy(false);
    }
  };

  return (
    <Screen
      top
      footer={
        <>
          <Button label={t('consent.agree')} busy={busy} onPress={agree} />
          <Button kind="plain" label={t('consent.decline')} onPress={() => void leave()} />
        </>
      }
    >
      <LanguageButton />
      <Heading>{t('consent.title')}</Heading>
      <Body>{t('consent.body')}</Body>
      <Body>{t('consent.limits')}</Body>
      {error ? <Notice error>{error}</Notice> : null}
    </Screen>
  );
}
