import { create } from 'zustand';

import { ApiError, api } from '../api/client';
import type { Run } from '../api/types';

type Results = {
  run: Run | null;
  loading: boolean;
  /** Reads the latest saved run. Having none yet is not an error. */
  load: () => Promise<void>;
  create: (profileVersionId: string, approved: string[], relaxedKm?: number) => Promise<void>;
  clear: () => void;
};

export const useResults = create<Results>((set) => {
  const during = async (work: () => Promise<Run | null>) => {
    set({ loading: true });
    try {
      set({ run: await work() });
    } finally {
      set({ loading: false });
    }
  };
  return {
    run: null,
    loading: false,
    load: () =>
      during(() =>
        api.currentRun().catch((e) => {
          if (e instanceof ApiError && e.status === 404) return null;
          throw e;
        }),
      ),
    create: (id, approved, relaxedKm) => during(() => api.recommend(id, approved, relaxedKm)),
    clear: () => set({ run: null }),
  };
});
