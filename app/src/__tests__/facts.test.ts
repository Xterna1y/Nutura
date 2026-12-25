import type { ServiceDetail } from '../api/types';
import { serviceFacts } from '../domain/facts';
import { distanceText } from '../domain/reasons';
import i18n from '../i18n';

const service = {
  rules: [
    { attribute: 'age', operator: 'gte', value: ['60'] },
    { attribute: 'citizenship', operator: 'in', value: ['MALAYSIAN', 'PR'] },
    { attribute: 'income', operator: 'unknown', value: [] },
  ],
  cost_min: 1200,
  cost_max: 1500,
  cost_unit: 'per_month',
  schedule: ['WEEKDAY_DAY', 'H24'],
  languages: ['MALAY'],
  step_free: 'no',
} as unknown as ServiceDetail;
const facts = (changes: object = {}, language: 'en' | 'ms' = 'en') =>
  Object.fromEntries(serviceFacts({ ...service, ...changes }, i18n.getFixedT(language), language));

test('lists what is known about a service in both languages', () => {
  expect(facts()).toEqual({
    'Who can use it': 'Age: 60 and over\nCitizenship: Citizen, Permanent resident',
    Cost: 'RM1,200 to RM1,500 per month',
    'Days and times': 'Weekday daytime, 24 hours',
    'Staff languages': 'Bahasa Melayu',
    'Step-free access': 'No',
  });
  expect(facts({}, 'ms').Kos).toBe('RM1,200 hingga RM1,500 sebulan');
});

test('one price, a free service and unknown details', () => {
  expect(facts({ cost_max: 1200 }).Cost).toBe('RM1,200 per month');
  expect(facts({ cost_min: null, cost_max: null, cost_unit: 'free' }).Cost).toBe('Free');
  const unknown = { rules: [], cost_min: null, cost_max: null, cost_unit: 'unknown', schedule: [], languages: [], step_free: 'unknown' };
  expect(facts(unknown)).toEqual({});
});

test('a service in the same postcode is not "About 0 km" away', () => {
  expect(distanceText(0, i18n.getFixedT('en'))).toBe('In your postcode area');
  expect(distanceText(4.2, i18n.getFixedT('en'))).toBe('About 4.2 km');
});
