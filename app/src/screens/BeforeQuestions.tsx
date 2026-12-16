import { Body, Button, Heading, Screen } from '../components/ui';
import { useText } from '../i18n';
import type { ScreenProps } from '../navigation';

export function BeforeQuestionsScreen({ navigation }: ScreenProps<'BeforeQuestions'>) {
  const { t } = useText();
  return (
    <Screen
      footer={<Button label={t('before.start')} onPress={() => navigation.replace('Question', { id: 'A1' })} />}
    >
      <Heading>{t('before.title')}</Heading>
      <Body>{t('before.body')}</Body>
      <Body>{t('before.saved')}</Body>
    </Screen>
  );
}
