/** After an edit, the old list stays until Refresh, and Refresh searches with the new answers. */
import { act, fireEvent, render, screen } from '@testing-library/react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { api } from '../api/client';
import type { Run } from '../api/types';
import '../i18n';
import { Navigation } from '../navigation';
import { useDraft } from '../state/draft';
import { useResults } from '../state/results';
import { useSession } from '../state/session';

jest.mock('expo-speech', () => ({ speak: jest.fn(), stop: jest.fn(async () => undefined), maxSpeechInputLength: 4000 }));

const run = (status: Run['status'], version: string) =>
  ({
    status,
    profile_version_id: version,
    approved_categories: ['DAY_CARE'],
    confirmed: [],
    unconfirmed: [],
    relaxation_options: [],
    suggested_categories: [],
    to_call: [],
  }) as unknown as Run;

test('Refresh uses the newest answers and types, and drops the wider distance of the old ones', async () => {
  useSession.setState({ status: 'ready' });
  useResults.setState({ relaxedKm: 20 });
  useDraft.getState().setUnsearched({ versionId: 'v2', approved: ['RESPITE'] });
  jest.spyOn(api, 'currentRun').mockResolvedValue(run('outdated', 'v1'));
  const recommend = jest.spyOn(api, 'recommend').mockResolvedValue(run('current', 'v2'));
  await render(
    <SafeAreaProvider
      initialMetrics={{ frame: { x: 0, y: 0, width: 360, height: 740 }, insets: { top: 24, right: 0, bottom: 48, left: 0 } }}
    >
      <Navigation />
    </SafeAreaProvider>,
  );
  await act(async () => fireEvent.press(screen.getAllByText('For you').at(-1)!));
  await act(async () => fireEvent.press(screen.getByText('Refresh')));
  expect(recommend).toHaveBeenCalledWith('v2', ['RESPITE'], undefined);
  expect(useDraft.getState().unsearched).toBeUndefined();
  expect(screen.queryByText('Refresh')).toBeNull();
});
