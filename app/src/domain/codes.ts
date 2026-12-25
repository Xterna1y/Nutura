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
  /** 1 to 4 are the four steps; 5 is the optional questions offered at the end. */
  step: 1 | 2 | 3 | 4 | 5;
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
/** Today's name, and the name the team agreed on 21 December. The contracts and the API may use either. */
export const isHomeConcern = (code: string) => code === 'HOME_CONCERN' || code === 'BOOST_HOME_CONCERN';
const homeSuggestion = suggestions.find((s) => isHomeConcern(s.code))!;
const bySuggestion = finder(suggestions);
export const suggestionLabel = (code: string) =>
  isHomeConcern(code) ? homeSuggestion.label : bySuggestion(code);
export const languageLabel = finder(questions.find((q) => q.field === 'languages')?.options ?? []);
