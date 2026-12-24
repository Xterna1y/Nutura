import { fireEvent, render, screen } from '@testing-library/react-native';

import { api } from '../api/client';
import { PlacePhoto } from '../components/PlacePhoto';
import '../i18n';

const photo = { url: 'https://example.com/p.jpg', credits: [{ name: 'Aina', url: 'https://example.com/aina' }] };

test('shows the photo with its credit and Google Maps', async () => {
  jest.spyOn(api, 'photo').mockResolvedValue(photo);
  const onOpen = jest.fn();
  await render(<PlacePhoto serviceId="1" name="Example Home" onOpen={onOpen} />);
  expect(await screen.findByLabelText('Photo of Example Home')).toBeTruthy();
  expect(screen.getByText('Google Maps')).toBeTruthy();
  await fireEvent.press(screen.getByText('Photo: Aina'));
  expect(onOpen).toHaveBeenCalledWith('https://example.com/aina');
});

test.each([
  ['no photo', () => Promise.resolve(null)],
  ['a fault', () => Promise.reject(new Error('offline'))],
])('shows nothing after %s', async (_, answer) => {
  const asked = jest.spyOn(api, 'photo').mockImplementation(answer);
  await render(<PlacePhoto serviceId="1" name="Example Home" onOpen={jest.fn()} />);
  expect(asked).toHaveBeenCalled();
  expect(screen.queryByText('Google Maps')).toBeNull();
});
