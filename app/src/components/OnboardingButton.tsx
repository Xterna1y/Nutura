import { useNavigation } from '@react-navigation/native';

import { missingQuestions } from '../domain/onboarding';
import { useText } from '../i18n';
import type { TabProps } from '../navigation';
import { useDraft } from '../state/draft';
import { Button } from './ui';

/** The next step in the questions: start, continue where the caregiver stopped, or check the answers. */
export function OnboardingButton() {
  const { t } = useText();
  const navigation = useNavigation<TabProps<'Home'>['navigation']>();
  const answers = useDraft((s) => s.answers);
  const next = missingQuestions(answers)[0];

  if (Object.keys(answers).length === 0) {
    return <Button label={t('home.start')} onPress={() => navigation.navigate('BeforeQuestions')} />;
  }
  return next ? (
    <Button label={t('home.resume')} onPress={() => navigation.navigate('Question', { id: next.id })} />
  ) : (
    <Button label={t('home.edit')} onPress={() => navigation.navigate('Review')} />
  );
}
