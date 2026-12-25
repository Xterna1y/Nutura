import cases from '@contracts/fixtures/suggestions.cases.json';
import example from '@contracts/fixtures/example_profile.json';

import { questions, suggestionRules } from '../domain/codes';
import { buildProfile, missingQuestions, toggle, visibleQuestions } from '../domain/onboarding';
import { suggest, type Answers } from '../domain/rules';

const { area, schema_version: _version, input_modes: _modes, ...rest } = example;
const answers = { ...rest, postcode: area.postcode, distance_limit_km: 'KM_10' } as unknown as Answers;
const ids = (a: Answers) => visibleQuestions(a).map((q) => q.id);

test.each(cases)('suggestions: $name', ({ answers: given, expected }) => {
  expect(suggest(given as Answers, suggestionRules).map((s) => s.category)).toEqual(expected);
});

test('the answers build the handover example profile', () => {
  expect(missingQuestions(answers)).toEqual([]);
  expect(buildProfile(answers, { distance_limit_km: 'VOICE' })).toEqual(example);
});

test('questions appear only when they apply', () => {
  expect(ids(answers)).toHaveLength(questions.length);
  expect(ids({ ...answers, categories_sought: ['MEMORY_CLINIC'] })).not.toContain('Q4');
  const worried: Answers = { ...answers, diagnosis_status: 'WORRIED' };
  expect(ids(worried)).not.toEqual(expect.arrayContaining(['Q15', 'Q16']));
  // A memory clinic needs a referral letter, so Q15 is asked even without a diagnosis.
  expect(ids({ ...worried, categories_sought: ['MEMORY_CLINIC'] })).toContain('Q15');
  expect(buildProfile(worried, {})).not.toHaveProperty('referral_status');
});

test('"Suggest for me" clears the other choices and is never saved as a category', () => {
  expect(toggle(['DAY_CARE'], 'SUGGEST')).toEqual(['SUGGEST']);
  expect(toggle(['SUGGEST'], 'DAY_CARE')).toEqual(['DAY_CARE']);
  expect(buildProfile({ ...answers, categories_sought: ['SUGGEST'] }, {}).categories_sought).toEqual([]);
});
