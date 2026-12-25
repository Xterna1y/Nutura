import AsyncStorage from '@react-native-async-storage/async-storage';

import { useDraft } from '../state/draft';

test('a draft from before the income bands changed is dropped, and a new one is kept', async () => {
  const saved = (version: number, income_band: string) =>
    AsyncStorage.setItem('nutura.draft', JSON.stringify({ state: { answers: { income_band } }, version }));
  await saved(0, 'B40');
  await useDraft.persist.rehydrate();
  expect(useDraft.getState().answers).toEqual({});
  await saved(1, 'RM5000_OR_LESS');
  await useDraft.persist.rehydrate();
  expect(useDraft.getState().answers).toEqual({ income_band: 'RM5000_OR_LESS' });
});
