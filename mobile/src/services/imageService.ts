/**
 * Selfie post-processing.
 *
 * Compresses the live capture (resize to max width, re-encode JPEG at target quality) and
 * moves it into the app's private cache directory under a per-user/event filename so the
 * sync queue can delete it by path after a confirmed upload.
 */
import * as FileSystem from 'expo-file-system';
import * as ImageManipulator from 'expo-image-manipulator';

import { IMAGE_COMPRESSION } from '../config';

const SELFIE_DIR = `${FileSystem.cacheDirectory}selfies/`;

async function ensureDir(): Promise<void> {
  const info = await FileSystem.getInfoAsync(SELFIE_DIR);
  if (!info.exists) {
    await FileSystem.makeDirectoryAsync(SELFIE_DIR, { intermediates: true });
  }
}

/**
 * Compress + persist a captured photo. Returns the local cache path to store on the
 * attendance_logs row.
 */
export async function processSelfie(
  sourceUri: string,
  clientEventId: string
): Promise<string> {
  await ensureDir();

  const manipulated = await ImageManipulator.manipulateAsync(
    sourceUri,
    [{ resize: { width: IMAGE_COMPRESSION.maxWidth } }],
    {
      compress: IMAGE_COMPRESSION.quality,
      format: ImageManipulator.SaveFormat.JPEG,
    }
  );

  const dest = `${SELFIE_DIR}${clientEventId}.jpg`;
  await FileSystem.moveAsync({ from: manipulated.uri, to: dest });
  return dest;
}
