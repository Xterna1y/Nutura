import { render, screen } from '@testing-library/react-native';

import type { ResultItem } from '../api/types';
import { ServiceCard } from '../components/ServiceCard';
import '../i18n';

const item: ResultItem = {
  service_id: '1',
  service: {
    id: '1',
    name_en: 'Example Day Care',
    name_ms: 'Jagaan Contoh',
    category_code: 'DAY_CARE',
    last_verified_at: '2026-12-01',
    is_demo: true,
  },
  rank: 1,
  display_score: 86,
  base_score: 0.864,
  boost: 0,
  distance_km: 4.2,
  reasons: [
    { code: 'MATCHED_CATEGORY', params: { category: 'DAY_CARE' } },
    { code: 'MATCHED_LANGUAGE', params: { languages: ['MANDARIN'] } },
    { code: 'UNKNOWN_ACCESS', params: {} },
  ],
};

test('shows everything the handover asks for on a card', async () => {
  await render(<ServiceCard item={item} toCheck onPress={() => undefined} />);
  expect(screen.getByText('Example Day Care')).toBeTruthy();
  expect(screen.getByText(/Day care · About 4.2 km/)).toBeTruthy();
  expect(screen.getByLabelText('Match score 86 out of 100')).toBeTruthy();
  expect(screen.getByText(/Wheelchair access not confirmed/)).toBeTruthy();
  expect(screen.getByText(/Speaks Mandarin/)).toBeTruthy();
  expect(screen.getByText(/Details checked 1 Dec 2026 · Demo data/)).toBeTruthy();
  expect(screen.queryByText(/%/)).toBeNull();
});
