import { OnboardingButton } from '../components/OnboardingButton';
import { Body, Button, Card, Heading, Screen, Title } from '../components/ui';
import { useText } from '../i18n';
import type { TabProps } from '../navigation';
import { useSession } from '../state/session';

export function HomeScreen({ navigation }: TabProps<'Home'>) {
  const { t } = useText();
  const leave = useSession((s) => s.leave);

  return (
    <Screen top>
      <Heading>{t('home.title')}</Heading>
      <Body>{t('signIn.intro')}</Body>
      <OnboardingButton />
      <Card>
        <Title>{t('home.safetyTitle')}</Title>
        <Body>{t('home.safetyBody')}</Body>
        <Button kind="secondary" label={t('home.safety')} onPress={() => navigation.navigate('Safety')} />
      </Card>
      <Button kind="plain" label={t('signIn.signOut')} onPress={() => void leave()} />
    </Screen>
  );
}
