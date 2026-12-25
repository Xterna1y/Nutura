import { act, fireEvent, render, screen } from '@testing-library/react-native';
import * as Speech from 'expo-speech';
import { Platform } from 'react-native';

import { ListenButton, speak } from '../components/ListenButton';
import '../i18n';

jest.mock('expo-speech', () => ({ speak: jest.fn(), stop: jest.fn(async () => undefined), maxSpeechInputLength: 4000 }));
jest.mock('@react-navigation/native', () => ({
  ...jest.requireActual('@react-navigation/native'),
  useFocusEffect: (effect: () => void) => jest.requireActual('react').useEffect(effect, [effect]),
}));

test('reads aloud on request, and stops on a second press or when the screen is left', async () => {
  const view = await render(<ListenButton text="Hello" />);
  expect(Speech.speak).not.toHaveBeenCalled();
  await act(async () => fireEvent.press(screen.getByText('Listen')));
  expect(Speech.speak).toHaveBeenCalledWith('Hello', expect.objectContaining({ language: 'en-US' }));
  await act(async () => fireEvent.press(screen.getByText('Stop reading')));
  expect(screen.getByText('Listen')).toBeTruthy();
  expect(Speech.speak).toHaveBeenCalledTimes(1);
  jest.mocked(Speech.stop).mockClear();
  await view.unmount();
  expect(Speech.stop).toHaveBeenCalledTimes(1);
});

test.each([
  ['android', 'ms'],
  ['ios', 'ms-MY'],
])('on %s the voice is asked for as %s', (os, language) => {
  const platform = jest.replaceProperty(Platform, 'OS', os as never);
  speak('Helo', 'ms');
  expect(Speech.speak).toHaveBeenLastCalledWith('Helo', { language });
  platform.restore();
});
