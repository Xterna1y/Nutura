/** Problems that only show on a real phone: the bottom navigation bar, and an API it cannot reach. */
import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import { NavigationContainer } from '@react-navigation/native';
import { act, fireEvent, render, screen } from '@testing-library/react-native';
import type { ReactNode } from 'react';
import { StyleSheet, Text } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { api, type ApiError } from '../api/client';
import { Screen } from '../components/ui';
import i18n from '../i18n';
import { ConsentScreen } from '../screens/Consent';
import { space } from '../theme';

const BAR = 48; // Android's three-button navigation bar
const metrics = {
  frame: { x: 0, y: 0, width: 360, height: 800 },
  insets: { top: 24, right: 0, bottom: BAR, left: 0 },
};

const show = (ui: ReactNode) => render(<SafeAreaProvider initialMetrics={metrics}>{ui}</SafeAreaProvider>);

/** Bottom padding of the footer (or of the scrolling part) that holds this text. */
function bottomPadding(text: string) {
  let node = screen.getByText(text).parent;
  while (node) {
    const style = StyleSheet.flatten(node.props.contentContainerStyle ?? node.props.style);
    if (style?.paddingBottom !== undefined) return style.paddingBottom;
    node = node.parent;
  }
  return undefined;
}

const WithFooter = () => (
  <Screen footer={<Text>agree</Text>}>
    <Text>content</Text>
  </Screen>
);
const NoFooter = () => (
  <Screen>
    <Text>content</Text>
  </Screen>
);

function InTabs({ of }: { of: () => ReactNode }) {
  const Tab = createBottomTabNavigator();
  return (
    <NavigationContainer>
      <Tab.Navigator screenOptions={{ headerShown: false }}>
        <Tab.Screen name="Only" component={of} />
      </Tab.Navigator>
    </NavigationContainer>
  );
}

test('a screen with no header has the language switch, and it works', async () => {
  await show(
    <Screen top>
      <Text>content</Text>
    </Screen>,
  );
  expect(screen.getByRole('radio', { name: 'English', checked: true })).toBeTruthy();
  await fireEvent.press(screen.getByRole('radio', { name: 'Bahasa Melayu' }));
  expect(i18n.language).toBe('ms');
  expect(await screen.findByRole('radio', { name: 'Bahasa Melayu', checked: true })).toBeTruthy();
  await act(() => i18n.changeLanguage('en'));
});

test('outside the tabs, the last part of the screen clears the navigation bar', async () => {
  await show(<WithFooter />);
  expect(bottomPadding('agree')).toBe(space.m + BAR);
  await show(<NoFooter />);
  expect(bottomPadding('content')).toBe(space.m + BAR);
});

test('the consent buttons clear the navigation bar, and the caregiver is asked about the person', async () => {
  await show(<ConsentScreen />);
  expect(bottomPadding('No, sign out')).toBe(space.m + BAR);
  expect(screen.getByText(/you confirm that you help care for this person/)).toBeTruthy();
});

test('inside the tabs, the tab bar already clears it, so there is no second gap', async () => {
  await show(<InTabs of={WithFooter} />);
  expect(bottomPadding('agree')).toBe(space.m);
  await show(<InTabs of={NoFooter} />);
  expect(bottomPadding('content')).toBe(space.m);
});

test('a request that never answers ends as OFFLINE', async () => {
  jest.useFakeTimers();
  const fetchSpy = jest.spyOn(globalThis, 'fetch').mockImplementation(
    (_url, init) =>
      new Promise((_resolve, reject) => init?.signal?.addEventListener('abort', () => reject(new Error('aborted')))),
  );
  try {
    const failure = api.setConsent('general', true).catch((e: ApiError) => e);
    await jest.advanceTimersByTimeAsync(15_000);
    expect(await failure).toMatchObject({
      code: 'OFFLINE',
      message: expect.stringMatching(/^Cannot reach http:\/\/.+:8000$/),
    });
  } finally {
    fetchSpy.mockRestore();
    jest.useRealTimers();
  }
});
