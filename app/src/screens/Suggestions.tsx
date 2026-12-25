import { useState } from 'react';

import { OptionList } from '../components/OptionList';
import { Body, Button, Heading, Screen } from '../components/ui';
import { categories, categoryLabel, suggestionLabel } from '../domain/codes';
import { soughtCategories, suggestedTypes, toggle } from '../domain/onboarding';
import { useText } from '../i18n';
import type { ScreenProps } from '../navigation';
import { useDraft } from '../state/draft';

/** Nothing is ticked in advance: suggestions are never applied silently (handover section 6). */
export function SuggestionsScreen({ navigation }: ScreenProps<'Suggestions'>) {
  const { t, label } = useText();
  const { answers, approvedSuggestions, setApprovedSuggestions } = useDraft();
  const [atStart] = useState(approvedSuggestions);
  const sought = soughtCategories(answers);
  const suggested = suggestedTypes(answers).filter((s) => !sought.includes(s.category));
  // Types agreed to earlier stay in the list, so they can always be taken off again.
  const earlier = atStart.filter(
    (c) => !sought.includes(c) && !suggested.some((s) => s.category === c),
  );
  const options = suggested.length
    ? [
        ...suggested.map((s) => ({
          code: s.category,
          label: categoryLabel(s.category),
          note: label(suggestionLabel(s.because)),
        })),
        ...earlier.map((code) => ({ code, label: categoryLabel(code) })),
      ]
    : categories.filter((c) => !sought.includes(c.code));
  const chosen = approvedSuggestions.length + sought.length;

  return (
    <Screen
      footer={
        <>
          {chosen ? null : <Body muted>{t('suggest.needOne')}</Body>}
          <Button label={t('common.next')} disabled={!chosen} onPress={() => navigation.navigate('Review')} />
        </>
      }
    >
      <Heading>{t('suggest.title')}</Heading>
      <Body>{t(suggested.length ? 'suggest.body' : 'suggest.none')}</Body>
      <OptionList
        multi
        options={options}
        selected={approvedSuggestions}
        onPress={(code) => setApprovedSuggestions(toggle(approvedSuggestions, code))}
      />
    </Screen>
  );
}
