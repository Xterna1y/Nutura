/** What the API said about each photo, for the Safety check screen. Owner: Reo. */
import { ApiError } from '../api/client';
import type { Assessment } from '../api/types';

export type PhotoIssue = { index: number; problem: string | null; notes: string[] };

/** The problems behind a 422 that names photos ("photos.0"), or null for any other error. */
export function issuesFromError(error: unknown): PhotoIssue[] | null {
  if (!(error instanceof ApiError)) return null;
  const issues = error.fields.flatMap((f) => {
    const match = /^photos\.(\d+)$/.exec(f.field);
    return match ? [{ index: Number(match[1]), problem: f.code, notes: [] }] : [];
  });
  return issues.length ? issues : null;
}

/** Only the photos the caregiver should hear about: left out, or used with a note. */
export function issuesFromResult(result: Assessment): PhotoIssue[] {
  return (result.photos ?? [])
    .map((p) => ({ index: p.index, problem: p.problem ?? null, notes: p.notes ?? [] }))
    .filter((p) => p.problem || p.notes.length);
}
