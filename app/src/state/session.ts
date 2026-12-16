import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';

import { ApiError, api } from '../api/client';
import { getToken, signOut } from '../lib/auth';
import { useDraft } from './draft';
import { useResults } from './results';

const CONSENT_KEY = 'nutura.general-consent';

type Session = {
  status: 'loading' | 'signedOut' | 'needsConsent' | 'ready';
  restore: () => Promise<void>;
  giveConsent: () => Promise<void>;
  leave: () => Promise<void>;
  /** Sends the caregiver back a step if the API says the sign-in or consent is missing. */
  handle: (error: unknown) => string;
};

export const useSession = create<Session>((set) => ({
  status: 'loading',
  restore: async () => {
    if (!(await getToken())) return set({ status: 'signedOut' });
    set({ status: (await AsyncStorage.getItem(CONSENT_KEY)) ? 'ready' : 'needsConsent' });
  },
  giveConsent: async () => {
    await api.setConsent('general', true);
    await AsyncStorage.setItem(CONSENT_KEY, '1');
    set({ status: 'ready' });
  },
  leave: async () => {
    await signOut();
    await AsyncStorage.removeItem(CONSENT_KEY);
    useDraft.getState().clear();
    useResults.getState().clear();
    set({ status: 'signedOut' });
  },
  handle: (error) => {
    const code = error instanceof ApiError ? error.code : 'UNKNOWN';
    // The sign-in ran out. Unlike signing out, this keeps the answers on the phone.
    if (code === 'UNAUTHORIZED') {
      void signOut();
      set({ status: 'signedOut' });
    }
    if (code === 'CONSENT_REQUIRED') {
      void AsyncStorage.removeItem(CONSENT_KEY);
      set({ status: 'needsConsent' });
    }
    return code;
  },
}));
