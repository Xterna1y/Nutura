import { ApiError } from '../api/client';
import type { Assessment } from '../api/types';
import { issuesFromError, issuesFromResult } from '../domain/photos';

test('a 422 that names photos gives one problem for each', () => {
  const error = new ApiError(422, 'VALIDATION_FAILED', '', [
    { field: 'photos.0', code: 'TOO_DARK' },
    { field: 'photos.2', code: 'BLURRY' },
  ]);
  expect(issuesFromError(error)).toEqual([
    { index: 0, problem: 'TOO_DARK', notes: [] },
    { index: 2, problem: 'BLURRY', notes: [] },
  ]);
});

test('other errors are not photo problems', () => {
  expect(issuesFromError(new ApiError(422, 'VALIDATION_FAILED', '', [{ field: 'room_type', code: 'X' }]))).toBeNull();
  expect(issuesFromError(new Error('offline'))).toBeNull();
});

test('a result lists only photos that were left out or have a note', () => {
  const result = {
    photos: [
      { index: 0, problem: 'TOO_DARK', notes: [] },
      { index: 1, problem: null, notes: [] },
      { index: 2, problem: null, notes: ['PERSON'] },
    ],
  } as unknown as Assessment;
  expect(issuesFromResult(result).map((p) => p.index)).toEqual([0, 2]);
});
