import { useState } from 'react';

import { ApiError, api } from '../api/client';
import { ListenButton } from '../components/ListenButton';
import { Body, Button, Card, Heading, Notice, Screen } from '../components/ui';
import { categoryLabel, type Question } from '../domain/codes';
import {
  buildProfile,
  isAnswered,
  missingQuestions,
  soughtCategories,
  visibleQuestions,
  wantsSuggestions,
} from '../domain/onboarding';
import { useText } from '../i18n';
import type { ScreenProps } from '../navigation';
import { useDraft } from '../state/draft';
import { resultsAfterSave } from '../state/results';
import { useSession } from '../state/session';

export function ReviewScreen({ navigation }: ScreenProps<'Review'>) {
  const { t, label } = useText();
  const { answers, inputModes, approvedSuggestions } = useDraft();
  const handle = useSession((s) => s.handle);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const missing = missingQuestions(answers);
  const approved = [...new Set([...soughtCategories(answers), ...approvedSuggestions])];

  const answerText = (q: Question) => {
    const value = answers[q.field];
    if (!isAnswered(q, answers)) return q.required ? `! ${t('review.missing')}` : t('review.skipped');
    return [value]
      .flat()
      .map((c) => {
        const option = q.options.find((o) => o.code === c);
        return option ? label(option.label) : c;
      })
      .join(', ');
  };
  const spoken = visibleQuestions(answers)
    .map((q) => `${label(q.title)} ${answerText(q)}`)
    .join('. ');

  const save = async () => {
    setBusy(true);
    setError('');
    try {
      const saved = await api.saveProfile(buildProfile(answers, inputModes));
      await resultsAfterSave(saved.profile_version_id, approved);
      navigation.popTo('Tabs', { screen: 'ForYou' });
    } catch (e) {
      const code = handle(e);
      const wrong = e instanceof ApiError ? e.fields[0] : undefined;
      const fallback = t(`errors.${code}`, { defaultValue: t('errors.UNKNOWN') });
      const about = wrong && visibleQuestions(answers).find((q) => q.field === wrong.field);
      const message = wrong ? t(`errors.${wrong.code}`, { defaultValue: fallback }) : fallback;
      setError(about ? `${label(about.title)} ${message}` : message);
      setBusy(false);
    }
  };

  return (
    <Screen
      footer={
        <>
          {error ? <Notice error>{`${error} ${t('review.kept')}`}</Notice> : null}
          <Button
            label={t('review.save')}
            busy={busy}
            disabled={missing.length > 0 || approved.length === 0}
            onPress={save}
          />
        </>
      }
    >
      <Heading>{t('review.title')}</Heading>
      {missing.length || !approved.length ? <Notice>{t('review.finish')}</Notice> : null}
      <ListenButton text={spoken} />
      {wantsSuggestions(answers) || approvedSuggestions.length ? (
        <Card>
          <Body muted>{t('review.types')}</Body>
          <Body>{approved.map((c) => label(categoryLabel(c))).join(', ') || `! ${t('review.missing')}`}</Body>
          <Button kind="plain" label={t('common.change')} onPress={() => navigation.navigate('Suggestions')} />
        </Card>
      ) : null}
      {visibleQuestions(answers).map((q) => (
        <Card key={q.id}>
          <Body muted>{label(q.title)}</Body>
          <Body>{answerText(q)}</Body>
          <Button
            kind="plain"
            label={t('common.change')}
            onPress={() => navigation.push('Question', { id: q.id, fromReview: true })}
          />
        </Card>
      ))}
    </Screen>
  );
}
