import { useState } from 'react';

import { ApiError, api } from '../api/client';
import { Body, Button, Card, Heading, Notice, Screen } from '../components/ui';
import { categoryLabel } from '../domain/codes';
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
import { useResults } from '../state/results';
import { useSession } from '../state/session';

export function ReviewScreen({ navigation }: ScreenProps<'Review'>) {
  const { t, label } = useText();
  const { answers, inputModes, approvedSuggestions } = useDraft();
  const create = useResults((s) => s.create);
  const handle = useSession((s) => s.handle);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const missing = missingQuestions(answers);
  const approved = [...new Set([...soughtCategories(answers), ...approvedSuggestions])];

  const save = async () => {
    setBusy(true);
    setError('');
    try {
      const saved = await api.saveProfile(buildProfile(answers, inputModes));
      await create(saved.profile_version_id, approved);
      navigation.popTo('Tabs', { screen: 'ForYou' });
    } catch (e) {
      const code = handle(e);
      const field = e instanceof ApiError ? e.fields[0]?.code : undefined;
      const fallback = t(`errors.${code}`, { defaultValue: t('errors.UNKNOWN') });
      setError(field ? t(`errors.${field}`, { defaultValue: fallback }) : fallback);
      setBusy(false);
    }
  };

  return (
    <Screen
      footer={
        <>
          {error ? <Notice error>{error}</Notice> : null}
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
      {missing.length ? <Notice>{t('review.finish')}</Notice> : null}
      {wantsSuggestions(answers) ? (
        <Card>
          <Body muted>{t('review.types')}</Body>
          <Body>{approved.map((c) => label(categoryLabel(c))).join(', ') || t('review.missing')}</Body>
          <Button kind="plain" label={t('common.change')} onPress={() => navigation.navigate('Suggestions')} />
        </Card>
      ) : null}
      {visibleQuestions(answers).map((q) => {
        const value = answers[q.field];
        const codes = Array.isArray(value) ? value : value ? [value] : [];
        const shown = codes.map((c) => {
          const option = q.options.find((o) => o.code === c);
          return option ? label(option.label) : c;
        });
        const empty = q.required ? `! ${t('review.missing')}` : t('review.skipped');
        return (
          <Card key={q.id}>
            <Body muted>{label(q.title)}</Body>
            <Body>{isAnswered(q, answers) ? shown.join(', ') : empty}</Body>
            <Button
              kind="plain"
              label={t('common.change')}
              onPress={() => navigation.push('Question', { id: q.id, fromReview: true })}
            />
          </Card>
        );
      })}
    </Screen>
  );
}
