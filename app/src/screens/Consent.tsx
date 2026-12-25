import { useState } from 'react';

import { ApiError } from '../api/client';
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
      const text = t(`errors.${handle(e)}`, { defaultValue: t('errors.UNKNOWN') });
      // While developing, the usual cause is the API address and not the internet, so show it.
      setError(__DEV__ && e instanceof ApiError && e.status === 0 ? `${text}\n\n${e.message}` : text);
      setBusy(false);
    }
  };

  return (
    <Screen
      top
      footer={
        <>
          {error ? <Notice error>{error}</Notice> : null}
          <Button label={t('consent.agree')} busy={busy} onPress={agree} />
          <Button kind="plain" label={t('consent.decline')} onPress={() => void leave()} />
        </>
      }
    >
      <Heading>{t('consent.title')}</Heading>
      <Body>{t('consent.body')}</Body>
      <Body>{t('consent.person')}</Body>
      <Body>{t('consent.limits')}</Body>
    </Screen>
  );
}
