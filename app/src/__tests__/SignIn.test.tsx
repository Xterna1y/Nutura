import { act, fireEvent, render, screen } from '@testing-library/react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import '../i18n';
import { SignInScreen } from '../screens/SignIn';

const press = (label: string) => act(async () => fireEvent.press(screen.getByRole('button', { name: label })));

test('a wrong code is explained, and the message does not follow the caregiver back to the email', async () => {
  await render(
    <SafeAreaProvider initialMetrics={{ frame: { x: 0, y: 0, width: 360, height: 740 }, insets: { top: 0, right: 0, bottom: 0, left: 0 } }}>
      <SignInScreen />
    </SafeAreaProvider>,
  );
  await act(async () => fireEvent.changeText(screen.getByLabelText('Your email'), 'a@example.com'));
  await press('Send me a code');
  await act(async () => fireEvent.changeText(screen.getByLabelText('6-digit code'), '12345x'));
  await press('Sign in');
  expect(screen.getByText(/That code did not work/)).toBeTruthy();
  await press('Back');
  expect(screen.getByLabelText('Your email')).toBeTruthy();
  expect(screen.queryByText(/That code did not work/)).toBeNull();
});
