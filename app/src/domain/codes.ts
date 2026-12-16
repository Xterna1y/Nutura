/** Typed access to contracts/codes. Never write a code's label anywhere else. */
import categories from '@contracts/codes/categories.json';
import concerns from '@contracts/codes/concerns.json';
import options from '@contracts/codes/options.json';
import reasons from '@contracts/codes/reasons.json';
import rooms from '@contracts/codes/rooms.json';
import suggestions from '@contracts/codes/suggestions.json';
import support from '@contracts/codes/support_contact.json';

import type { Label } from '../i18n';
import type { Condition, SuggestionRule } from './rules';

export type Option = { code: string; label: Label; value?: string | number };
export type Question = {
  id: string;
  part: 'A' | 'B';
  field: string;
  type: 'single' | 'multi' | 'postcode';
  title: Label;
  help?: Label;
  required: boolean;
  voice: boolean;
  options: Option[];
  visible_when?: Condition[];
};
type Coded = { code: string; label: Label };

export const questions = options.questions as unknown as Question[];
export const suggestionRules = suggestions as (SuggestionRule & Coded)[];
export const supportContact = support;
export { categories, concerns, rooms };
export const reasonTable = new Map(reasons.map((r) => [r.code, r]));

const unknown = (code: string): Label => ({ en: code, ms: code });
const finder = (list: Coded[]) => {
  const table = new Map(list.map((x) => [x.code, x.label]));
  return (code: string): Label => table.get(code) ?? unknown(code);
};
export const categoryLabel = finder(categories);
export const concernLabel = finder(concerns);
export const suggestionLabel = finder(suggestions);
export const languageLabel = finder(questions.find((q) => q.field === 'languages')?.options ?? []);
