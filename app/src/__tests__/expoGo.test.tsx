import { render, screen } from '@testing-library/react-native';

import { VoiceButton } from '../components/VoiceButton';
import { questions } from '../domain/codes';
import '../i18n';

// Expo Go has no speech module, and the real library throws when it is loaded there.
jest.mock('expo', () => ({ ...jest.requireActual('expo'), requireOptionalNativeModule: () => null }));
jest.mock('expo-speech-recognition', () => {
  throw new Error("Cannot find native module 'ExpoSpeechRecognition'");
});

test('without the speech module the app still loads and voice is hidden', async () => {
  await render(
    <VoiceButton question={questions[0]!} selected={[]} onAnswer={jest.fn()} onCommand={jest.fn()} onListening={jest.fn()} />,
  );
  expect(screen.queryByText('Speak your answer')).toBeNull();
});
