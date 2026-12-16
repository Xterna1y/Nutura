import en from '../i18n/en.json';
import ms from '../i18n/ms.json';

const keys = (o: object, prefix = ''): string[] =>
  Object.entries(o).flatMap(([k, v]) => (typeof v === 'object' ? keys(v, `${prefix}${k}.`) : [prefix + k]));

test('English and Bahasa Melayu have the same keys', () => {
  expect(keys(ms)).toEqual(keys(en));
});
