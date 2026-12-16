/** Onboarding answers, kept on the phone so closing the app loses nothing. Cleared on sign out. */
import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import type { InputModes } from '../domain/onboarding';
import type { Answers } from '../domain/rules';

type Draft = {
  answers: Answers;
  inputModes: InputModes;
  /** Suggested types the caregiver has agreed to. */
  approvedSuggestions: string[];
  answer: (field: string, value: string | string[] | undefined, mode?: 'VOICE' | 'TAP') => void;
  setApprovedSuggestions: (codes: string[]) => void;
  clear: () => void;
};

const empty = { answers: {}, inputModes: {}, approvedSuggestions: [] };

export const useDraft = create<Draft>()(
  persist(
    (set) => ({
      ...empty,
      answer: (field, value, mode = 'TAP') =>
        set((s) => ({
          answers: { ...s.answers, [field]: value },
          inputModes: { ...s.inputModes, [field]: mode },
        })),
      setApprovedSuggestions: (approvedSuggestions) => set({ approvedSuggestions }),
      clear: () => set(empty),
    }),
    { name: 'nutura.draft', storage: createJSONStorage(() => AsyncStorage) },
  ),
);
