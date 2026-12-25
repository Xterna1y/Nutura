/** The same evaluator as api/app/domain/rules.py. Both must pass contracts/fixtures/suggestions.cases.json. */
export type Condition =
  | { any_of: Condition[] }
  | { field: string; in?: string[]; has?: string[]; not_subset_of?: string[] };
export type Answers = Record<string, string | string[] | undefined>;
export type SuggestionRule = { code: string; when: Condition[] | null; categories: string[] };

export function holds(condition: Condition, answers: Answers): boolean {
  if ('any_of' in condition) return condition.any_of.some((c) => holds(c, answers));
  const value = answers[condition.field];
  if (condition.has) return Array.isArray(value) && value.some((v) => condition.has!.includes(v));
  if (condition.in) return typeof value === 'string' && condition.in.includes(value);
  const list = Array.isArray(value) ? value : [];
  return list.length === 0 || list.some((v) => !condition.not_subset_of?.includes(v));
}

export function suggest(answers: Answers, rules: SuggestionRule[]): { category: string; because: string }[] {
  const found = new Map<string, string>();
  for (const rule of rules) {
    if (!rule.when?.every((c) => holds(c, answers))) continue;
    for (const category of rule.categories) {
      if (!found.has(category)) found.set(category, rule.code);
    }
  }
  return [...found].map(([category, because]) => ({ category, because }));
}
