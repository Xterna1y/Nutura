import { useState } from 'react';
import { AccessibilityInfo, Platform } from 'react-native';

import { ListenButton, speak } from '../components/ListenButton';
import { OptionList } from '../components/OptionList';
import { Body, Button, Field, Heading, Notice, Screen } from '../components/ui';
import { VoiceButton } from '../components/VoiceButton';
import { questions } from '../domain/codes';
import { add, isAnswered, toggle, visibleQuestions, wantsSuggestions } from '../domain/onboarding';
import { useText } from '../i18n';
import type { ScreenProps } from '../navigation';
import { useDraft } from '../state/draft';

export function QuestionScreen({ navigation, route }: ScreenProps<'Question'>) {
  const { t, label, language } = useText();
  const { answers, answer } = useDraft();
  const [missed, setMissed] = useState(false);
  const [micOpen, setMicOpen] = useState(false);
  const question = questions.find((q) => q.id === route.params.id)!;
  const visible = visibleQuestions(answers);
  const position = visible.findIndex((q) => q.id === question.id);
  const group = visible.filter((q) => (q.step === 5) === (question.step === 5));
  const progress =
    question.step === 5
      ? t('question.optional', { n: group.indexOf(question) + 1, total: group.length })
      : t('question.progress', { n: group.indexOf(question) + 1, total: group.length });
  const value = answers[question.field];
  const selected = Array.isArray(value) ? value : value ? [value] : [];
  const multi = question.type === 'multi';

  const spoken = [
    label(question.title),
    question.help ? label(question.help) : '',
    multi ? t('question.multi') : '',
    ...question.options.map((o) => label(o.label)),
  ]
    .filter(Boolean)
    .join('. ');

  const answered = isAnswered(question, answers);
  const hint =
    question.type === 'postcode'
      ? 'question.firstPostcode'
      : question.options.some((o) => o.code === 'NOT_SURE')
        ? 'question.firstNotSure'
        : 'question.first';

  const askFirst = () => {
    // The notice announces itself when it appears. This repeats it when Next is pressed again.
    if (missed && Platform.OS === 'ios') AccessibilityInfo.announceForAccessibility(t(hint));
    setMissed(true);
  };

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
          {missed && !answered ? <Notice>{t(hint)}</Notice> : null}
          {/* Outlined until there is an answer, so only one button is filled at a time (report 4.5.3). */}
          <Button
            main
            kind={answered ? 'primary' : 'secondary'}
            label={t('common.next')}
            onPress={answered ? next : askFirst}
          />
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
      {question.step === 5 ? null : (
        <Body muted>{t('question.step', { n: question.step, name: t(`question.step${question.step}`) })}</Body>
      )}
      <Body muted>{progress}</Body>
      <Heading>{label(question.title)}</Heading>
      {question.help ? <Body muted>{label(question.help)}</Body> : null}
      {multi ? <Body muted>{t('question.multi')}</Body> : null}
      <ListenButton text={spoken} disabled={micOpen} />
      {question.voice ? (
        <VoiceButton
          question={question}
          selected={selected}
          onAnswer={(codes) => answer(question.field, multi ? add(selected, codes) : codes[0], 'VOICE')}
          onCommand={(command) => (command === 'BACK' ? navigation.goBack() : speak(spoken, language))}
          onListening={setMicOpen}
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
