import { fireEvent, render, screen } from '@testing-library/react-native';
import { Linking } from 'react-native';

import { api } from '../api/client';
import '../i18n';
import { ServiceDetailScreen } from '../screens/ServiceDetail';

const item = {
  service_id: '1',
  service: {
    id: '1',
    name_en: 'Example Home',
    name_ms: 'Rumah Contoh',
    category_code: 'NURSING_HOME',
    last_verified_at: '2026-12-01',
    is_demo: false,
  },
  rank: 1,
  display_score: 80,
  base_score: 0.8,
  boost: 0,
  distance_km: 4.2,
  reasons: [],
};

async function show(detail: Record<string, unknown>, shown: object = item) {
  const full = { ...item.service, description_en: 'A home.', provider_name: 'Example', unknown_fields: [], photos: [], ...detail };
  jest.spyOn(api, 'service').mockResolvedValue(full as never);
  const props = { route: { params: { item: shown } } } as unknown as Parameters<typeof ServiceDetailScreen>[0];
  await render(<ServiceDetailScreen {...props} />);
  await screen.findByText('A home.');
}

test('opens the address in Google Maps', async () => {
  const openURL = jest.spyOn(Linking, 'openURL').mockResolvedValue(undefined);
  await show({ address: 'No. 6 & 8, Jalan U12/1A, 40170 Shah Alam', home_based: false });
  await fireEvent.press(screen.getByText('Open in Google Maps'));
  expect(openURL).toHaveBeenCalledWith(
    'https://www.google.com/maps/search/?api=1&query=No.%206%20%26%208%2C%20Jalan%20U12%2F1A%2C%2040170%20Shah%20Alam',
  );
});

test.each([
  { address: null, home_based: false },
  { address: '1 Jalan Pejabat', home_based: true },
])('has no map button without a place to visit: %o', async (detail) => {
  await show(detail);
  expect(screen.queryByText('Open in Google Maps')).toBeNull();
});

test.each([
  ['per_month', 1],
  ['free', 0],
])('asks about an unconfirmed subsidy unless the service is free: %s', async (cost_unit, times) => {
  await show({ address: null, home_based: false, cost_unit, unknown_fields: ['subsidy_accepted'] });
  expect(screen.queryAllByText('? subsidy')).toHaveLength(times);
});

test('shows no score or reasons for a place nobody has verified', async () => {
  const place = {
    service_id: '1',
    service: { ...item.service, last_verified_at: null },
    also_provides: [],
    distance_km: 4.2,
    phone: '03-0000 0000',
  };
  await show({ address: null, home_based: false, unknown_fields: ['step_free'] }, place);
  expect(screen.getByText('Not verified yet. Call to check the details.')).toBeTruthy();
  expect(screen.queryByLabelText(/Match score/)).toBeNull();
  expect(screen.queryByText('Why this suggestion')).toBeNull();
});
