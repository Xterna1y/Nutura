import { useFocusEffect } from '@react-navigation/native';
import * as Speech from 'expo-speech';
import { useCallback, useState } from 'react';
import { Platform } from 'react-native';

import { useText, type Language } from '../i18n';
import { Button } from './ui';

export const SPEECH_LOCALE = { en: 'en-US', ms: 'ms-MY' } as const;

/** On Android expo-speech takes a bare language code. With a region it uses the phone's own language instead. */
export const speak = (text: string, language: Language, options?: Speech.SpeechOptions) =>
  Speech.speak(text.slice(0, Speech.maxSpeechInputLength), {
    ...options,
    language: Platform.OS === 'android' ? language : SPEECH_LOCALE[language],
  });

/** Reads aloud text that is already on the screen, on request (FR-36). Stops when the screen is left. */
export function ListenButton({ text, disabled }: { text: string; disabled?: boolean }) {
  const { t, language } = useText();
  const [speaking, setSpeaking] = useState(false);
  useFocusEffect(useCallback(() => () => void Speech.stop(), []));

  const press = () => {
    void Speech.stop();
    if (speaking) return setSpeaking(false);
    const done = () => setSpeaking(false);
    setSpeaking(true);
    speak(text, language, { onDone: done, onStopped: done, onError: done });
  };
  return (
    <Button kind="plain" disabled={disabled} label={t(speaking ? 'listen.stop' : 'listen.start')} onPress={press} />
  );
}
