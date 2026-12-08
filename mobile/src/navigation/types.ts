/** Navigation param lists shared across screens. */
import type { EventType } from '../db/schema';
import type { Fix } from '../services/geo';

export type RootStackParamList = {
  Home: undefined;
  CameraCapture: {
    eventType: EventType;
    fix: Fix;
  };
  History: undefined;
};
