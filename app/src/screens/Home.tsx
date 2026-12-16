import { LanguageButton } from '../components/LanguageButton';
import { Body, Button, Heading, Screen } from '../components/ui';
import { missingQuestions } from '../domain/onboarding';
import { useText } from '../i18n';
import type { TabProps } from '../navigation';
import { useDraft } from '../state/draft';
import { useSession } from '../state/session';

export function HomeScreen({ navigation }: TabProps<'Home'>) {
  const { t } = useText();
  const answers = useDraft((s) => s.answers);
  const leave = useSession((s) => s.leave);
  const started = Object.keys(answers).length > 0;
  const next = missingQuestions(answers)[0];

  return (
    <Screen top>
      <Heading>{t('home.title')}</Heading>
      <Body>{t('signIn.intro')}</Body>
      {!started ? (
        <Button label={t('home.start')} onPress={() => navigation.navigate('BeforeQuestions')} />
      ) : next ? (
        <Button label={t('home.resume')} onPress={() => navigation.navigate('Question', { id: next.id })} />
      ) : (
        <Button label={t('home.edit')} onPress={() => navigation.navigate('Review')} />
      )}
      <Button kind="secondary" label={t('home.safety')} onPress={() => navigation.navigate('Safety')} />
      <LanguageButton />
      <Button kind="plain" label={t('signIn.signOut')} onPress={() => void leave()} />
    </Screen>
  );
}
