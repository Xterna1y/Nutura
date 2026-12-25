import { fireEvent, render, screen } from '@testing-library/react-native';

import { OptionList } from '../components/OptionList';
import '../i18n';

const options = [
  { code: 'YES', label: { en: 'Yes', ms: 'Ya' } },
  { code: 'NO', label: { en: 'No', ms: 'Tidak' }, note: 'They had a recent fall' },
];

test.each([
  ['radio', false],
  ['checkbox', true],
] as const)('a screen reader hears the answer, the role and the state of a %s', async (role, multi) => {
  const onPress = jest.fn();
  await render(<OptionList options={options} selected={['YES']} multi={multi} onPress={onPress} />);
  expect(screen.getByRole(role, { name: 'Yes', checked: true })).toBeTruthy();
  await fireEvent.press(screen.getByRole(role, { name: 'No. They had a recent fall', checked: false }));
  expect(onPress).toHaveBeenCalledWith('NO');
});
