/** Design tokens. TODO(Thomas): replace the colours with the ones from the Figma file. */
export const colors = {
  background: '#F6F8F7',
  surface: '#FFFFFF',
  text: '#16302B',
  muted: '#4C625C',
  border: '#8CA09A',
  primary: '#0B5D4E',
  onPrimary: '#FFFFFF',
  selected: '#DDEFEA',
  notice: '#FFF1D6',
  noticeText: '#5A3B00',
  error: '#A3211B',
} as const;

export const space = { xs: 4, s: 8, m: 16, l: 24, xl: 32 } as const;

/** Body text is 18 and touch targets are at least 48 high (handover section 11). */
export const font = { small: 16, body: 18, title: 22, heading: 28 } as const;
export const TOUCH = 48;
export const RADIUS = 12;
