import { fireEvent, render, screen } from '@testing-library/react-native';
import { Linking } from 'react-native';

import { PlaceToCallCard } from '../components/PlaceToCallCard';
import { distanceText } from '../domain/reasons';
import i18n from 'i18next';
import '../i18n';

test('says the place is not verified and calls it', async () => {
  const openURL = jest.spyOn(Linking, 'openURL').mockResolvedValue(undefined);
  const place = {
    service_id: '1',
    service: {
      id: '1',
      name_en: 'Example Home',
      name_ms: 'Rumah Contoh',
      category_code: 'NURSING_HOME',
      last_verified_at: null,
      is_demo: false,
    },
    also_provides: ['DAY_CARE'],
    distance_km: 2.9,
    phone: '03-0000 0000',
  };
  await render(<PlaceToCallCard place={place} onDetails={() => undefined} />);
  expect(screen.getByText('Not verified yet. Call to check the details.')).toBeTruthy();
  expect(screen.getByText(/Nursing home, Day care · About 2.9 km/)).toBeTruthy();
  expect(screen.queryByLabelText(/Match score/)).toBeNull();
  await fireEvent.press(screen.getByText('Call 03-0000 0000'));
  expect(openURL).toHaveBeenCalledWith('tel:03-0000 0000');
});

test('does not say 0 km for a place in the same postcode', () => {
  const t = i18n.getFixedT('en');
  expect(distanceText(0, t)).toBe('In your postcode area');
  expect(distanceText(0.8, t)).toBe('About 0.8 km');
});
