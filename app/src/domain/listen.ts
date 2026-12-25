/** One spoken answer: opens the microphone, keeps the time limits and hands back the words. */
import { requireOptionalNativeModule } from 'expo';
import { Platform } from 'react-native';

import { TIMING } from './voice';

type Library = typeof import('expo-speech-recognition');
type Problem = 'noSpeech' | 'error' | 'denied' | 'unavailable';
export type Heard = { text: string } | { problem: Problem };
export type Listening = { finish: () => void; cancel: () => void };

/** Expo Go and browsers do not have this module, and the library throws when it loads without it. */
const recogniser = requireOptionalNativeModule('ExpoSpeechRecognition')
  ? // eslint-disable-next-line @typescript-eslint/no-require-imports
    (require('expo-speech-recognition') as Library).ExpoSpeechRecognitionModule
  : null;
export const canListen = recogniser !== null;

const PROBLEMS: Record<string, Problem> = {
  'no-speech': 'noSpeech',
  'speech-timeout': 'noSpeech',
  // Permission is already given here, so this means the phone has no offline speech for the language.
  'not-allowed': 'unavailable',
  'language-not-supported': 'unavailable',
  'service-not-allowed': 'unavailable',
  network: 'unavailable',
};
/** How long to wait for the last words after the microphone stops. */
const LAST_WORDS_MS = 3000;

export function listen(
  lang: string,
  hints: string[],
  on: { started: () => void; stopped: () => void; heard: (result: Heard) => void },
): Listening {
  const mic = recogniser!;
  let earlier = '';
  let current = '';
  let problem: Problem = 'noSpeech';
  let finishing = false;
  let closed = false;
  let opened = false;
  let quiet: ReturnType<typeof setTimeout> | undefined;
  let limit: ReturnType<typeof setTimeout> | undefined;
  const events: { remove: () => void }[] = [];

  const close = () => {
    closed = true;
    clearTimeout(quiet);
    clearTimeout(limit);
    events.forEach((e) => e.remove());
  };
  const settle = (given?: Problem) => {
    if (closed) return;
    close();
    const text = `${earlier} ${current}`.trim();
    // Agreed server fallback goes here, before a problem is reported (docs/DECISIONS.md).
    on.heard(!given && text ? { text } : { problem: given ?? problem });
  };
  const finish = () => {
    if (closed || finishing) return;
    finishing = true;
    clearTimeout(quiet);
    clearTimeout(limit);
    limit = setTimeout(settle, LAST_WORDS_MS);
    on.stopped();
    mic.stop();
  };

  const begin = async () => {
    const { granted } = await mic.requestMicrophonePermissionsAsync();
    if (closed) return;
    if (!granted) return settle('denied');
    // Sound stays on the phone. Android can promise that only from version 13.
    if (Platform.OS === 'android' && (Platform.Version < 33 || !mic.supportsOnDeviceRecognition())) {
      return settle('unavailable');
    }
    events.push(
      mic.addListener('speechstart', () => clearTimeout(quiet)),
      mic.addListener('result', ({ isFinal, results }) => {
        const words = results[0]?.transcript.trim();
        if (!words) return;
        // Some phones repeat the earlier words in each result and some send only the new ones.
        if (earlier && words.startsWith(earlier)) earlier = '';
        current = words;
        if (isFinal) {
          earlier = `${earlier} ${words}`.trim();
          current = '';
        }
        if (finishing) return;
        clearTimeout(quiet);
        quiet = setTimeout(finish, TIMING.silenceMs);
      }),
      mic.addListener('error', ({ error }) => {
        problem = PROBLEMS[error] ?? 'error';
        // Android can fetch the missing language itself, so voice works next time.
        if (error === 'language-not-supported' && Platform.OS === 'android') {
          mic.androidTriggerOfflineModelDownload({ locale: lang }).catch(() => undefined);
        }
        finish();
      }),
      mic.addListener('end', () => settle()),
    );
    opened = true;
    mic.start({
      lang,
      interimResults: true,
      continuous: true,
      requiresOnDeviceRecognition: true,
      contextualStrings: hints,
    });
    quiet = setTimeout(finish, TIMING.noSpeechMs);
    limit = setTimeout(finish, TIMING.maxMs);
    on.started();
  };
  begin().catch(() => settle('unavailable'));

  return {
    finish,
    cancel: () => {
      if (closed) return;
      close();
      // Android reports an end for a session that never started, and the next attempt would take it.
      if (opened) mic.abort();
    },
  };
}
