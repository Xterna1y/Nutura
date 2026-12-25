import { ApiError, api } from '../api/client';
import type { Run } from '../api/types';
import { useDraft } from '../state/draft';
import { resultsAfterSave, useResults } from '../state/results';

test('remembers an accepted wider distance until a new search is made without it', async () => {
  jest.spyOn(api, 'recommend').mockResolvedValue({} as Run);
  await useResults.getState().create('v1', [], 20);
  expect(useResults.getState().relaxedKm).toBe(20);
  await useResults.getState().create('v2', []);
  expect(useResults.getState().relaxedKm).toBeUndefined();
});

test('the first save searches by itself, a later save waits for a refresh', async () => {
  const recommend = jest.spyOn(api, 'recommend').mockResolvedValue({ profile_version_id: 'v1' } as Run);
  recommend.mockClear();
  const current = jest.spyOn(api, 'currentRun').mockRejectedValue(new ApiError(404, 'NOT_FOUND', ''));
  await resultsAfterSave('v1', ['DAY_CARE']);
  expect(recommend).toHaveBeenCalledWith('v1', ['DAY_CARE'], undefined);
  expect(useDraft.getState().unsearched).toBeUndefined();

  recommend.mockClear();
  current.mockResolvedValue({ profile_version_id: 'v1', status: 'outdated' } as Run);
  await resultsAfterSave('v2', ['RESPITE']);
  expect(recommend).not.toHaveBeenCalled();
  expect(useDraft.getState().unsearched).toEqual({ versionId: 'v2', approved: ['RESPITE'] });
});
