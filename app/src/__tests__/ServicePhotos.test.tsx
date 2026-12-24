import { fireEvent, render, screen } from '@testing-library/react-native';

import { ServicePhotos } from '../components/ServicePhotos';
import '../i18n';

const photos = [
  { url: 'https://www.home.example/front.jpg', page_url: 'https://www.home.example/gallery', shows: 'outside' as const },
  { url: 'https://www.home.example/bed.jpg', page_url: 'https://www.home.example/rooms', shows: 'room' as const },
];
const drawing = 'Drawing only. We do not have a photo of this place yet.';

async function show(list: typeof photos) {
  const onOpen = jest.fn();
  await render(<ServicePhotos photos={list} category="NURSING_HOME" name="Example Home" onOpen={onOpen} />);
  return onOpen;
}

test('steps through the photos and credits the website', async () => {
  const onOpen = await show(photos);
  expect(screen.getByLabelText('Photo of Example Home: Outside')).toBeTruthy();
  await fireEvent.press(screen.getByLabelText('Next photo'));
  expect(screen.getByText('Bedroom, 2 of 2')).toBeTruthy();
  await fireEvent.press(screen.getByText('Photo: home.example'));
  expect(onOpen).toHaveBeenCalledWith('https://www.home.example/rooms');
  await fireEvent.press(screen.getByLabelText('Next photo'));
  expect(screen.getByText('Outside, 1 of 2')).toBeTruthy();
});

test('skips a photo that does not load, then shows the drawing', async () => {
  await show(photos);
  await fireEvent(screen.getByLabelText('Photo of Example Home: Outside'), 'error');
  expect(screen.queryByLabelText('Next photo')).toBeNull();
  await fireEvent(screen.getByLabelText('Photo of Example Home: Bedroom'), 'error');
  expect(screen.getByText(drawing)).toBeTruthy();
});

test('shows the drawing when there are no photos', async () => {
  await show([]);
  expect(screen.getByText(drawing)).toBeTruthy();
});
