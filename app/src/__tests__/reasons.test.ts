import type { Reason } from '../api/types';
import { suggestionLabel } from '../domain/codes';
import { reasonKind, reasonText, truthful } from '../domain/reasons';
import i18n from '../i18n';

const reason = (code: string, params = {}) => ({ code, params }) as Reason;
const english = (r: Reason) => reasonText(r, i18n.getFixedT('en'), 'en');

test.each(['HOME_CONCERN', 'BOOST_HOME_CONCERN'])('the home check reason reads the same as %s', (code) => {
  expect(reasonKind(reason(code))).toBe('boost');
  expect(english(reason(code, { points: 8 }))).toBe('Suggested because of your home check (+8 points)');
  expect(english(reason(code))).toBe('Suggested because of your home check');
  expect(suggestionLabel(code).en).toBe('Suggested because of your home check');
});

test('values are filled in, in both languages', () => {
  const r = reason('MATCHED_LANGUAGE', { languages: ['MALAY', 'TAMIL'] });
  expect(english(r)).toBe('Speaks Bahasa Melayu, Tamil');
  expect(reasonText(r, i18n.getFixedT('ms'), 'ms')).toBe('Bertutur Bahasa Melayu, Tamil');
  expect(english(reason('UNKNOWN_COST_UNIT', { unit: 'per_day' }))).toMatch(/Charged per day/);
});

test('a code with no sentence never reaches the screen', () => {
  expect(english(reason('SOMETHING_NEW'))).toBe('See the provider details');
});

test('distance is not a fit when the service is further than the caregiver chose', () => {
  const near = reason('MATCHED_DISTANCE', { km: 14 });
  const far = reason('RELAXED_DISTANCE', { km: 10 });
  expect(truthful([near])).toEqual([near]);
  expect(truthful([near, far])).toEqual([far]);
  expect(reasonKind(far)).toBe('relaxed');
});
