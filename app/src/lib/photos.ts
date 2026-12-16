import { File as DeviceFile } from 'expo-file-system';
import type { ImagePickerAsset } from 'expo-image-picker';

/** This Expo version no longer accepts React Native's old { uri, name, type } objects in FormData. */
export function toUploadFile(photo: ImagePickerAsset): Blob {
  // In a browser the picker returns a real File. On a phone it is opened from its path.
  return photo.file ?? (new DeviceFile(photo.uri) as unknown as Blob);
}
