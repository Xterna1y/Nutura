/** Design tokens from the design system figure. Text pairs are checked to 4.5:1, borders to 3:1. */
export const colors = {
  background: '#F6F4EF',
  surface: '#FFFFFF',
  text: '#1C2430',
  muted: '#4A5563',
  border: '#6B7683',
  primary: '#0B6B6B',
  onPrimary: '#FFFFFF',
  selected: '#E3F1EF',
  notice: '#FFF4DD',
  noticeText: '#6B4500',
  attention: '#9A4A12',
  /** For delete and withdraw only. Messages about a problem use the notice colours. */
  error: '#8F1D1D',
} as const;

export const space = { xs: 4, s: 8, m: 16, l: 24, xl: 32 } as const;

/** Body text is 18 and touch targets are at least 48 high (handover section 11). */
export const font = { small: 16, body: 18, title: 22, heading: 28 } as const;
/** How far titles grow with the phone's text setting, so they still fit on two lines. Body text has no limit. */
export const GROW = { header: 1.2, title: 1.7, heading: 1.4 } as const;
export const TOUCH = 48;
/** The main button is 58 high, about 9 mm (report decision 47). */
export const MAIN_BUTTON = 58;
export const RADIUS = 12;
