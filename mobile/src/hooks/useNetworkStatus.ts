/**
 * useNetworkStatus — tracks connectivity via @react-native-community/netinfo and triggers
 * the sync queue on the offline→online transition. Also exposes `online` for the UI banner.
 *
 * Sync is also kicked on app foregrounding by the caller (App/Home) so queued records flush
 * even if connectivity never actually toggled while backgrounded.
 */
import NetInfo from '@react-native-community/netinfo';
import { useEffect, useRef, useState } from 'react';

import { runSync } from '../services/syncQueue';

export function useNetworkStatus() {
  const [online, setOnline] = useState<boolean>(true);
  const wasOnline = useRef<boolean>(true);

  useEffect(() => {
    const unsubscribe = NetInfo.addEventListener((state) => {
      const isOnline = Boolean(state.isConnected && state.isInternetReachable !== false);
      setOnline(isOnline);

      // Fire sync only on a rising edge (offline -> online).
      if (isOnline && !wasOnline.current) {
        void runSync();
      }
      wasOnline.current = isOnline;
    });

    // Prime current state once on mount.
    void NetInfo.fetch().then((state) => {
      const isOnline = Boolean(state.isConnected && state.isInternetReachable !== false);
      setOnline(isOnline);
      wasOnline.current = isOnline;
      if (isOnline) void runSync();
    });

    return () => unsubscribe();
  }, []);

  return { online };
}
