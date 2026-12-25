import { create } from 'zustand';

import { ApiError, api } from '../api/client';
import type { Run } from '../api/types';
import { useDraft } from './draft';

type Results = {
  run: Run | null;
  loading: boolean;
  /**
   * The wider distance the caregiver accepted for this run, so the next refresh keeps it.
   * shortcut: lost when the app restarts, until the API returns it with the run.
   */
  relaxedKm?: number;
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
    create: async (id, approved, relaxedKm) => {
      await during(() => api.recommend(id, approved, relaxedKm));
      set({ relaxedKm });
      useDraft.getState().setUnsearched(undefined);
    },
    clear: () => set({ run: null, relaxedKm: undefined }),
  };
});

/** The first results start by themselves. Later ones stay, marked outdated, until the caregiver refreshes. */
export async function resultsAfterSave(versionId: string, approved: string[]) {
  useDraft.getState().setUnsearched({ versionId, approved });
  await useResults.getState().load();
  if (!useResults.getState().run) await useResults.getState().create(versionId, approved);
}
