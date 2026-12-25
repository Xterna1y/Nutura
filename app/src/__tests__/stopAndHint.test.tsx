/** The real navigation: leaving the questions early, and the reason why Next does not go on. */
import { act, fireEvent, render, screen } from '@testing-library/react-native';
import { AccessibilityInfo, StyleSheet } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import i18n from '../i18n';
import { Navigation } from '../navigation';
import { useDraft } from '../state/draft';
import { useSession } from '../state/session';
import { colors } from '../theme';

jest.mock('expo-speech', () => ({ speak: jest.fn(), stop: jest.fn(async () => undefined), maxSpeechInputLength: 4000 }));

const metrics = {
  frame: { x: 0, y: 0, width: 360, height: 740 },
  insets: { top: 24, right: 0, bottom: 48, left: 0 },
};
/** The screen in front is the last one drawn. */
const press = (label: string) => act(async () => fireEvent.press(screen.getAllByText(label).at(-1)!));

beforeEach(async () => {
  useDraft.getState().clear();
  useSession.setState({ status: 'ready' });
  await render(
    <SafeAreaProvider initialMetrics={metrics}>
      <Navigation />
    </SafeAreaProvider>,
  );
  await press('Answer the questions');
  await press('Start');
});

test('Next says what is missing, and goes on once there is an answer', async () => {
  expect(screen.queryByText('Choose an answer first.')).toBeNull();
  const announce = jest.spyOn(AccessibilityInfo, 'announceForAccessibility');
  await press('Next');
  expect(screen.getByText('Choose an answer first.')).toBeTruthy();
  expect(announce).toHaveBeenCalledWith('Choose an answer first.'); // iOS. Android reads the live region.
  await press('Day care centre');
  expect(screen.queryByText('Choose an answer first.')).toBeNull();
  await press('Next');
  expect(screen.getByText('How far away can a service be?')).toBeTruthy();
});

test('the hint names "Not sure" only where it is an option', async () => {
  await press('Day care centre');
  await press('Next');
  await press('Up to 10 km');
  await press('Next');
  await press('Next');
  expect(screen.getByText('Choose an answer first. “Not sure” is fine.')).toBeTruthy();
});

test('Stop for now keeps the answers, and Home continues at the first one missing', async () => {
  await press('Day care centre');
  await press('Next');
  await press('Stop for now');
  expect(screen.getByText('Find the right care')).toBeTruthy();
  expect(useDraft.getState().answers).toEqual({ categories_sought: ['DAY_CARE'] });
  await press('Continue answering');
  expect(screen.getByText('How far away can a service be?')).toBeTruthy();
  expect(screen.queryByText('What kind of help are you looking for?')).toBeNull();
});

test('the header shows both languages and which one is on', async () => {
  expect(screen.getAllByRole('radio', { name: 'English', checked: true }).length).toBeGreaterThan(0);
  await act(async () => fireEvent.press(screen.getAllByRole('radio', { name: 'Bahasa Melayu' }).at(-1)!));
  expect(screen.getAllByText('Berhenti dahulu').length).toBeGreaterThan(0);
  await act(() => i18n.changeLanguage('en'));
});

test('the chosen tab is bold and has a line above it, not only another colour', async () => {
  await press('Stop for now');
  const look = (name: string) => {
    let node = screen.getAllByText(name).at(-1)!;
    const { fontWeight } = StyleSheet.flatten(node.props.style);
    while (StyleSheet.flatten(node.props.style)?.borderTopWidth !== 4) node = node.parent!;
    return [fontWeight, StyleSheet.flatten(node.props.style).borderTopColor];
  };
  expect(look('Home')).toEqual(['700', colors.primary]);
  expect(look('Saved')).toEqual([undefined, 'transparent']);
  await press('Saved');
  expect(look('Saved')).toEqual(['700', colors.primary]);
  expect(look('Home')).toEqual([undefined, 'transparent']);
});
