// Address only. With a name too, Google lists other homes and adverts when it does not know the place.
export const mapsUrl = (address: string) =>
  `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(address)}`;
