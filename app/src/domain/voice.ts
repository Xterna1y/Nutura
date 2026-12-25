/**
 * Voice rules for one question (handover section 7), kept apart from the speech library so they can
 * be tested. Start again with `initialVoice` on every new question.
 */
import type { Interpretation } from '../api/types';

/** Report decision 36: 5 s with no speech is a failed try; stop 2 s after the last word. */
export const TIMING = { noSpeechMs: 5000, silenceMs: 2000, maxMs: 10000 } as const;
export const MAX_FAILED = 2;
const MAX_CHOICES = 3;

export type VoiceState = {
  step: 'idle' | 'listening' | 'recognising' | 'confirm' | 'choose' | 'retry' | 'tapOnly';
  failed: number;
  /** Codes to read back (confirm) or to offer (choose). */
  codes: string[];
  /** Why voice is off, when it is not because of failed attempts. */
  notice?: 'denied' | 'unavailable';
};

export type VoiceEvent =
  | { type: 'start' }
  | { type: 'stopped' }
  | { type: 'heard'; result: Interpretation }
  | { type: 'noSpeech' }
  | { type: 'error' }
  | { type: 'saidNo' }
  | { type: 'tapInstead' }
  | { type: 'denied' }
  | { type: 'unavailable' };

export const initialVoice: VoiceState = { step: 'idle', failed: 0, codes: [] };

function fail(state: VoiceState): VoiceState {
  const failed = state.failed + 1;
  return { step: failed >= MAX_FAILED ? 'tapOnly' : 'retry', failed, codes: [] };
}

export function voiceReducer(state: VoiceState, event: VoiceEvent): VoiceState {
  if (state.step === 'tapOnly') return state;
  switch (event.type) {
    case 'start':
      return { ...state, step: 'listening', codes: [] };
    case 'stopped':
      return { ...state, step: 'recognising' };
    case 'heard': {
      const { confidence, option_codes, alternatives, command } = event.result;
      // "Repeat" and "back" are handled by the screen and are not failed attempts.
      if (command) return { ...state, step: 'idle', codes: [] };
      if (confidence < 0.6 || option_codes.length === 0) return fail(state);
      const closest = [...option_codes, ...alternatives].slice(0, MAX_CHOICES);
      // One unsure answer has nothing to choose between, so it is read back like a sure one.
      if (confidence < 0.85 && closest.length > 1) return { ...state, step: 'choose', codes: closest };
      return { ...state, step: 'confirm', codes: option_codes };
    }
    case 'noSpeech':
    case 'error':
    case 'saidNo':
      return fail(state);
    // None of these count as a failed attempt.
    case 'tapInstead':
      return { ...state, step: 'idle', codes: [] };
    case 'denied':
    case 'unavailable':
      return { ...state, step: 'tapOnly', codes: [], notice: event.type };
  }
}
