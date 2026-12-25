import type { MatchingProfile } from '../api/types';
import { questions, suggestionRules, type Question } from './codes';
import { holds, suggest, type Answers } from './rules';

/** Choosing one of these clears the other answers to the same question. */
const EXCLUSIVE = ['SUGGEST', 'ANY', 'FLEXIBLE'];
export type InputModes = Record<string, 'VOICE' | 'TAP'>;

export function visibleQuestions(answers: Answers): Question[] {
  return questions.filter((q) => (q.visible_when ?? []).every((c) => holds(c, answers)));
}

export function isAnswered(q: Question, answers: Answers): boolean {
  const value = answers[q.field];
  if (q.type === 'postcode') return typeof value === 'string' && /^\d{5}$/.test(value);
  return Array.isArray(value) ? value.length > 0 : value !== undefined;
}

export function missingQuestions(answers: Answers): Question[] {
  return visibleQuestions(answers).filter((q) => q.required && !isAnswered(q, answers));
}

export function toggle(selected: string[], code: string): string[] {
  if (selected.includes(code)) return selected.filter((c) => c !== code);
  if (EXCLUSIVE.includes(code)) return [code];
  return [...selected.filter((c) => !EXCLUSIVE.includes(c)), code];
}

/** Spoken answers join the ones already chosen, unless an exclusive answer replaces them as it does by tap. */
export const add = (selected: string[], codes: string[]) =>
  codes.reduce((all, code) => (all.includes(code) ? all : toggle(all, code)), selected);

export const wantsSuggestions = (answers: Answers) =>
  (answers.categories_sought ?? []).includes('SUGGEST');

export const soughtCategories = (answers: Answers): string[] =>
  ((answers.categories_sought as string[] | undefined) ?? []).filter((c) => c !== 'SUGGEST');

export const suggestedTypes = (answers: Answers) => suggest(answers, suggestionRules);

/** Turns the draft into the matching profile (handover 5.1). Answers to hidden questions are left out. */
export function buildProfile(answers: Answers, modes: InputModes): MatchingProfile {
  const profile: Record<string, unknown> = { schema_version: '1.0' };
  const input_modes: InputModes = {};
  for (const q of visibleQuestions(answers)) {
    const value = answers[q.field];
    if (value === undefined) continue;
    if (modes[q.field]) input_modes[q.field] = modes[q.field]!;
    if (q.type === 'postcode') profile.area = { postcode: value };
    else profile[q.field] = q.options.find((o) => o.code === value)?.value ?? value;
  }
  return {
    ...profile,
    categories_sought: soughtCategories(answers),
    input_modes,
  } as unknown as MatchingProfile;
}
