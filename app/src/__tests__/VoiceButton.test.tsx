import { act, fireEvent, render, screen } from '@testing-library/react-native';
import { AccessibilityInfo, AppState, Platform } from 'react-native';

import { ApiError, api } from '../api/client';
import { VoiceButton } from '../components/VoiceButton';
import { questions } from '../domain/codes';
import '../i18n';

type Listener = (event: unknown) => void;
const mockListeners: Record<string, Listener> = {};
jest.mock('expo', () => ({ ...jest.requireActual('expo'), requireOptionalNativeModule: () => ({}) }));
jest.mock('expo-speech-recognition', () => ({
  ExpoSpeechRecognitionModule: {
    requestMicrophonePermissionsAsync: jest.fn(async () => ({ granted: true })),
    supportsOnDeviceRecognition: () => true,
    addListener: (name: string, listener: Listener) => {
      mockListeners[name] = listener;
      return { remove: () => delete mockListeners[name] };
    },
    androidTriggerOfflineModelDownload: jest.fn(async () => undefined),
    start: jest.fn(),
    stop: jest.fn(),
    abort: jest.fn(),
  },
}));
jest.mock('expo-speech', () => ({ speak: jest.fn(), stop: jest.fn(async () => undefined), maxSpeechInputLength: 4000 }));
jest.mock('@react-navigation/native', () => ({
  ...jest.requireActual('@react-navigation/native'),
  useFocusEffect: (effect: () => void) => jest.requireActual('react').useEffect(effect, [effect]),
}));

const mic = jest.requireMock('expo-speech-recognition').ExpoSpeechRecognitionModule;
const question = questions.find((q) => q.id === 'Q7')!;
const onAnswer = jest.fn();
const onCommand = jest.fn();
const onListening = jest.fn();
const ui = (selected: string[] = [], q = question) => (
  <VoiceButton question={q} selected={selected} onAnswer={onAnswer} onCommand={onCommand} onListening={onListening} />
);
const answered = (option_codes: string[], confidence: number, alternatives: string[] = []) =>
  jest.spyOn(api, 'interpret').mockResolvedValue({ option_codes, confidence, alternatives });
const emit = (name: string, event: unknown = null) => act(async () => mockListeners[name]?.(event));
const wait = (ms: number) => act(async () => jest.advanceTimersByTime(ms));
const press = (label: string) => act(async () => fireEvent.press(screen.getByText(label)));
const say = (transcript: string) => emit('result', { isFinal: false, results: [{ transcript }] });

beforeEach(() => {
  jest.useFakeTimers();
  jest.clearAllMocks();
});
afterEach(() => jest.useRealTimers());

test('stops 2 s after the last word and saves only what the caregiver confirms', async () => {
  const interpret = answered(['WHEELCHAIR'], 0.9);
  await render(ui());
  await press('Speak your answer');
  expect(mic.start).toHaveBeenCalledWith(expect.objectContaining({ requiresOnDeviceRecognition: true }));
  await say('she uses');
  await wait(1900);
  await say('she uses a wheelchair');
  await wait(1900);
  expect(mic.stop).not.toHaveBeenCalled();
  await wait(200);
  expect(mic.stop).toHaveBeenCalledTimes(1);
  await emit('end');
  expect(interpret).toHaveBeenCalledWith('Q7', 'she uses a wheelchair', 'en');
  expect(screen.getByText('We will save: Uses a wheelchair')).toBeTruthy();
  expect(onAnswer).not.toHaveBeenCalled();
  await press('Yes, save it');
  expect(onAnswer).toHaveBeenCalledWith(['WHEELCHAIR']);
});

test('5 s of silence twice turns voice off for the question', async () => {
  await render(ui());
  for (let i = 0; i < 2; i++) {
    await press('Speak your answer');
    await wait(4900);
    expect(mic.stop).toHaveBeenCalledTimes(i);
    await wait(200);
    await emit('end');
  }
  expect(screen.getByText('Please tap your answer')).toBeTruthy();
  expect(screen.queryByText('Speak your answer')).toBeNull();
});

test('never listens for more than 10 s, and copes with a phone that sends no end event', async () => {
  answered(['WHEELCHAIR'], 0.9);
  await render(ui());
  await press('Speak your answer');
  for (let i = 0; i < 10; i++) {
    await say('well');
    await wait(1000);
  }
  expect(mic.stop).toHaveBeenCalledTimes(1);
  await wait(3000);
  expect(screen.getByText('Is this right?')).toBeTruthy();
});

test('an unsure answer offers the closest ones', async () => {
  answered(['WHEELCHAIR'], 0.7, ['MOSTLY_BED']);
  await render(ui());
  await press('Speak your answer');
  await say('chair');
  await emit('end');
  await press('Mostly in bed');
  expect(onAnswer).toHaveBeenCalledWith(['MOSTLY_BED']);
});

test('a refused microphone is explained and is not a failed try', async () => {
  mic.requestMicrophonePermissionsAsync.mockResolvedValueOnce({ granted: false });
  await render(ui());
  await press('Speak your answer');
  expect(mic.start).not.toHaveBeenCalled();
  expect(screen.getByText(/allow the microphone in Settings/)).toBeTruthy();
});

test.each([
  ['the phone has no offline speech', () => emit('error', { error: 'language-not-supported' })],
  [
    'the API cannot be reached',
    async () => {
      jest.spyOn(api, 'interpret').mockRejectedValue(new ApiError(0, 'OFFLINE', ''));
      await say('wheelchair');
    },
  ],
])('says voice is not available when %s', async (_, happens) => {
  await render(ui());
  await press('Speak your answer');
  await happens();
  await emit('end');
  expect(screen.getByText(/Voice is not available/)).toBeTruthy();
});

test('tapping an answer or leaving the question closes the microphone', async () => {
  const view = await render(ui());
  await press('Speak your answer');
  await view.rerender(ui(['WHEELCHAIR']));
  expect(mic.abort).toHaveBeenCalledTimes(1);
  await press('Speak your answer');
  await view.unmount();
  expect(mic.abort).toHaveBeenCalledTimes(2);
});

test.each([
  [31, 0],
  [34, 1],
])('Android %i keeps the sound on the phone or offers tapping only', async (version, starts) => {
  jest.replaceProperty(Platform, 'OS', 'android' as never);
  jest.spyOn(Platform, 'Version', 'get').mockReturnValue(version as never);
  await render(ui());
  await press('Speak your answer');
  expect(mic.start).toHaveBeenCalledTimes(starts);
  await emit('error', { error: 'language-not-supported' });
  await emit('end');
  expect(mic.androidTriggerOfflineModelDownload).toHaveBeenCalledTimes(starts);
  expect(screen.getByText(/Voice is not available/)).toBeTruthy();
  jest.restoreAllMocks();
});

test('reads back only what will be saved', async () => {
  answered(['WEEKEND', 'FLEXIBLE'], 0.9);
  await render(ui([], questions.find((q) => q.id === 'Q4')!));
  await press('Speak your answer');
  await say('weekends, I am flexible');
  await emit('end');
  expect(screen.getByText('We will save: Flexible or not sure')).toBeTruthy();
  await press('Yes, save it');
  expect(onAnswer).toHaveBeenCalledWith(['FLEXIBLE']);
});

test('says when the microphone is open, also when it goes away while open', async () => {
  const view = await render(ui());
  await press('Speak your answer');
  expect(onListening).toHaveBeenLastCalledWith(true);
  await view.unmount();
  expect(onListening).toHaveBeenLastCalledWith(false);
});

test('an iPhone screen reader hears what will be saved', async () => {
  const announce = jest.spyOn(AccessibilityInfo, 'announceForAccessibility');
  answered(['WHEELCHAIR'], 0.9);
  await render(ui());
  await press('Speak your answer');
  await say('wheelchair');
  await emit('end');
  expect(announce).toHaveBeenCalledWith('We will save: Uses a wheelchair');
});

test('the microphone closes when the app goes to the background', async () => {
  const watch = jest.spyOn(AppState, 'addEventListener');
  await render(ui());
  await press('Speak your answer');
  await act(async () => watch.mock.calls.at(-1)![1]('background'));
  expect(mic.abort).toHaveBeenCalledTimes(1);
  expect(screen.queryByText('I have finished')).toBeNull();
});
