import type { Interpretation } from '../api/types';
import { initialVoice, voiceReducer, type VoiceEvent } from '../domain/voice';

const heard = (confidence: number, codes = ['YES'], extra: Partial<Interpretation> = {}): VoiceEvent => ({
  type: 'heard',
  result: { option_codes: codes, confidence, alternatives: [], ...extra },
});
const after = (...events: VoiceEvent[]) => events.reduce(voiceReducer, initialVoice);
const start: VoiceEvent = { type: 'start' };

test('a confident answer is read back', () => {
  expect(after(start, heard(0.9))).toMatchObject({ step: 'confirm', codes: ['YES'], failed: 0 });
});

test('a less certain answer offers a choice', () => {
  expect(after(start, heard(0.7, ['KM_10'], { alternatives: ['KM_20'] }))).toMatchObject({
    step: 'choose',
    codes: ['KM_10', 'KM_20'],
  });
});

test('an unsure answer offers 3 choices at most, and a single one is read back', () => {
  const many = heard(0.7, ['A'], { alternatives: ['B', 'C', 'D'] });
  expect(after(start, many)).toMatchObject({ step: 'choose', codes: ['A', 'B', 'C'] });
  expect(after(start, heard(0.7, ['A']))).toMatchObject({ step: 'confirm', codes: ['A'] });
});

test('two failed tries of any kind switch the question to tap', () => {
  expect(after(start, { type: 'noSpeech' })).toMatchObject({ step: 'retry', failed: 1 });
  expect(after(start, heard(0.9), { type: 'saidNo' }, start, heard(0.3))).toMatchObject({ step: 'tapOnly' });
});

test('choosing to tap, a blocked microphone and commands are not failed tries', () => {
  expect(after(start, { type: 'tapInstead' }).failed).toBe(0);
  expect(after({ type: 'denied' })).toMatchObject({ step: 'tapOnly', failed: 0, notice: 'denied' });
  expect(after(start, heard(1, [], { command: 'REPEAT' }))).toMatchObject({ step: 'idle', failed: 0 });
});
