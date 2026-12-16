/**
 * TODO(Thomas): connect this to expo-speech-recognition. Until then it shows nothing and every
 * question is answered by tap.
 *
 * The rules are done and tested in src/domain/voice.ts (timing, two failed tries, tap only).
 * The answer mapper is done in the API: api.interpret(question.id, transcript, 'en').
 * What is left:
 *   1. npx expo install expo-speech-recognition, then add its plugin to app.json
 *   2. make a development build, because Expo Go does not include this library
 *   3. drive voiceReducer from the recogniser's events, using TIMING
 *   4. show the steps: listening, confirm ("Is this right?"), choose, retry, tapOnly
 *   5. call onAnswer(codes) only after the caregiver says Yes
 */
import type { Question } from '../domain/codes';

type Props = { question: Question; onAnswer: (codes: string[]) => void };

export function VoiceButton(_: Props) {
  return null;
}
