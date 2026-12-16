import { OptionList } from '../components/OptionList';
import { Body, Button, Field, Heading, Screen } from '../components/ui';
import { VoiceButton } from '../components/VoiceButton';
import { questions } from '../domain/codes';
import { isAnswered, toggle, visibleQuestions, wantsSuggestions } from '../domain/onboarding';
import { useText } from '../i18n';
import type { ScreenProps } from '../navigation';
import { useDraft } from '../state/draft';

export function QuestionScreen({ navigation, route }: ScreenProps<'Question'>) {
  const { t, label } = useText();
  const { answers, answer } = useDraft();
  const question = questions.find((q) => q.id === route.params.id)!;
  const visible = visibleQuestions(answers);
  const position = visible.findIndex((q) => q.id === question.id);
  const value = answers[question.field];
  const selected = Array.isArray(value) ? value : value ? [value] : [];
  const multi = question.type === 'multi';

  const next = () => {
    if (route.params.fromReview) return navigation.goBack();
    const following = visible[position + 1];
    if (following) return navigation.push('Question', { id: following.id });
    navigation.navigate(wantsSuggestions(answers) ? 'Suggestions' : 'Review');
  };

  return (
    <Screen
      footer={
        <>
          <Button label={t('common.next')} disabled={!isAnswered(question, answers)} onPress={next} />
          {question.required ? null : (
            <Button
              kind="plain"
              label={t('common.skip')}
              onPress={() => {
                answer(question.field, undefined);
                next();
              }}
            />
          )}
        </>
      }
    >
      <Body muted>
        {t('question.progress', { n: position + 1, total: visible.length })} · {t(`question.part${question.part}`)}
      </Body>
      <Heading>{label(question.title)}</Heading>
      {question.help ? <Body muted>{label(question.help)}</Body> : null}
      {multi ? <Body muted>{t('question.multi')}</Body> : null}
      {question.voice ? (
        <VoiceButton
          question={question}
          onAnswer={(codes) => answer(question.field, multi ? codes : codes[0], 'VOICE')}
        />
      ) : null}
      {question.type === 'postcode' ? (
        <Field
          label={t('question.postcode')}
          value={selected[0] ?? ''}
          onChangeText={(text) => answer(question.field, text.replace(/\D/g, ''))}
          keyboardType="number-pad"
          maxLength={5}
        />
      ) : (
        <OptionList
          options={question.options}
          selected={selected}
          multi={multi}
          onPress={(code) => answer(question.field, multi ? toggle(selected, code) : code)}
        />
      )}
    </Screen>
  );
}
