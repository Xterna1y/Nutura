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
  /** Saved answers that no search has used yet. Kept here so a restart does not lose them. */
  unsearched?: { versionId: string; approved: string[] };
  answer: (field: string, value: string | string[] | undefined, mode?: 'VOICE' | 'TAP') => void;
  setApprovedSuggestions: (codes: string[]) => void;
  setUnsearched: (unsearched: Draft['unsearched']) => void;
  clear: () => void;
};

const empty = { answers: {}, inputModes: {}, approvedSuggestions: [], unsearched: undefined };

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
      setUnsearched: (unsearched) => set({ unsearched }),
      clear: () => set(empty),
    }),
    {
      name: 'nutura.draft',
      storage: createJSONStorage(() => AsyncStorage),
      // 1: income bands replaced B40, M40 and T20. An older draft has codes the API rejects, so it is dropped.
      version: 1,
      migrate: () => empty as unknown as Draft,
    },
  ),
);
