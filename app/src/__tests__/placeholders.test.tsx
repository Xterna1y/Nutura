import { fireEvent, render, screen } from '@testing-library/react-native';
import type { ReactElement } from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import '../i18n';
import { DiscoverScreen, SavedScreen } from '../screens/Placeholder';

const navigation = { navigate: jest.fn() };
// Only `navigate` is used, so small stand-ins are enough.
const nav = navigation as never;
const route = (name: string) => ({ key: name, name }) as never;
const metrics = { frame: { x: 0, y: 0, width: 360, height: 740 }, insets: { top: 0, right: 0, bottom: 0, left: 0 } };
const show = (screenElement: ReactElement) =>
  render(<SafeAreaProvider initialMetrics={metrics}>{screenElement}</SafeAreaProvider>);

test('Discover says it is coming soon, lists the service types and leads to results', async () => {
  await show(<DiscoverScreen navigation={nav} route={route('Discover')} />);
  expect(screen.getByText(/Coming soon/)).toBeTruthy();
  expect(screen.getByText(/Memory clinic/)).toBeTruthy();
  fireEvent.press(screen.getByText('See services for you'));
  expect(navigation.navigate).toHaveBeenCalledWith('ForYou');
});

test('Saved shows an empty list and leads to results', async () => {
  await show(<SavedScreen navigation={nav} route={route('Saved')} />);
  expect(screen.getByText('Nothing saved yet')).toBeTruthy();
  fireEvent.press(screen.getByText('See services for you'));
  expect(navigation.navigate).toHaveBeenCalledWith('ForYou');
});
