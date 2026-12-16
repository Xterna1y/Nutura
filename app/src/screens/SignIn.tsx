import { useState } from 'react';

import { LanguageButton } from '../components/LanguageButton';
import { Body, Button, Field, Heading, Notice, Screen } from '../components/ui';
import { useText } from '../i18n';
import { isDevAuth, sendCode, verifyCode } from '../lib/auth';
import { useSession } from '../state/session';

export function SignInScreen() {
  const { t } = useText();
  const restore = useSession((s) => s.restore);
  const [email, setEmail] = useState('');
  const [code, setCode] = useState('');
  const [step, setStep] = useState<'email' | 'code'>('email');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const run = async (work: () => Promise<void>, failure: string) => {
    setBusy(true);
    setError('');
    try {
      await work();
    } catch {
      setError(failure);
    } finally {
      setBusy(false);
    }
  };

  if (step === 'email') {
    return (
      <Screen top>
        <LanguageButton />
        <Heading>{t('signIn.title')}</Heading>
        <Body>{t('signIn.intro')}</Body>
        <Field
          label={t('signIn.email')}
          value={email}
          onChangeText={setEmail}
          keyboardType="email-address"
          autoCapitalize="none"
          autoComplete="email"
        />
        {error ? <Notice error>{error}</Notice> : null}
        <Button
          label={t('signIn.send')}
          busy={busy}
          disabled={!/^\S+@\S+\.\S+$/.test(email.trim())}
          onPress={() =>
            run(async () => {
              await sendCode(email.trim());
              setStep('code');
            }, t('signIn.sendFailed'))
          }
        />
      </Screen>
    );
  }
  return (
    <Screen top>
      <Heading>{t('signIn.codeTitle')}</Heading>
      <Body>{isDevAuth ? t('signIn.devNote') : t('signIn.codeIntro', { email: email.trim() })}</Body>
      <Field
        label={t('signIn.code')}
        value={code}
        onChangeText={setCode}
        keyboardType="number-pad"
        autoComplete="one-time-code"
        maxLength={6}
      />
      {error ? <Notice error>{error}</Notice> : null}
      <Button
        label={t('signIn.verify')}
        busy={busy}
        disabled={code.length !== 6}
        onPress={() =>
          run(async () => {
            await verifyCode(email.trim(), code);
            await restore();
          }, t('signIn.wrongCode'))
        }
      />
      <Button kind="plain" label={t('common.back')} onPress={() => setStep('email')} />
    </Screen>
  );
}
