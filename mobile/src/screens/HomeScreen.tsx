/**
 * HomeScreen — the attendance hub.
 *
 * Tapping ARRIVAL or DEPARTURE runs the geofence check first. Only when the fix passes
 * (inside radius + good accuracy) does it navigate to the camera. This enforces the
 * "geofence gate before camera" rule from the spec.
 */
import type { NativeStackScreenProps } from '@react-navigation/native-stack';
import React, { useCallback, useEffect, useState } from 'react';
import {
  Alert,
  AppState,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';

import { OfflineBanner } from '../components/OfflineBanner';
import type { EventType } from '../db/schema';
import { useGeofence } from '../hooks/useGeofence';
import { useNetworkStatus } from '../hooks/useNetworkStatus';
import type { RootStackParamList } from '../navigation/types';
import { signOut } from '../services/authService';
import { getPendingCount, type CachedSession } from '../services/sqliteHelper';
import { runSync } from '../services/syncQueue';

type Props = NativeStackScreenProps<RootStackParamList, 'Home'> & {
  session: CachedSession;
  onSignedOut: () => void;
};

export function HomeScreen({ navigation, session, onSignedOut }: Props) {
  const { online } = useNetworkStatus();
  const { checking, check } = useGeofence();
  const [pending, setPending] = useState(0);
  const [refreshing, setRefreshing] = useState(false);

  const refreshPending = useCallback(async () => {
    setPending(await getPendingCount());
  }, []);

  useEffect(() => {
    void refreshPending();
    // Kick sync + refresh counts whenever the app returns to the foreground.
    const sub = AppState.addEventListener('change', (next) => {
      if (next === 'active') {
        void runSync().then(refreshPending);
      }
    });
    return () => sub.remove();
  }, [refreshPending]);

  const onRefresh = useCallback(async () => {
    setRefreshing(true);
    await runSync();
    await refreshPending();
    setRefreshing(false);
  }, [refreshPending]);

  const startEvent = async (eventType: EventType) => {
    const result = await check();
    if (!result) return; // permission/geofence error already surfaced by hook state
    if (!result.evaluation.allowed) {
      Alert.alert('Cannot check in', result.evaluation.message);
      return;
    }
    navigation.navigate('CameraCapture', { eventType, fix: result.fix });
  };

  return (
    <View style={styles.container}>
      <OfflineBanner online={online} pendingCount={pending} />

      <ScrollView
        contentContainerStyle={styles.content}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} />}
      >
        <Text style={styles.greeting}>Signed in as</Text>
        <Text style={styles.user}>{session.email ?? session.user_id}</Text>
        <Text style={styles.role}>{session.role}</Text>

        <TouchableOpacity
          style={[styles.eventButton, styles.arrival, checking && styles.disabled]}
          onPress={() => startEvent('ARRIVAL')}
          disabled={checking}
        >
          <Text style={styles.eventText}>{checking ? 'Checking location…' : 'Check in (ARRIVAL)'}</Text>
        </TouchableOpacity>

        <TouchableOpacity
          style={[styles.eventButton, styles.departure, checking && styles.disabled]}
          onPress={() => startEvent('DEPARTURE')}
          disabled={checking}
        >
          <Text style={styles.eventText}>{checking ? 'Checking location…' : 'Check out (DEPARTURE)'}</Text>
        </TouchableOpacity>

        <TouchableOpacity style={styles.link} onPress={() => navigation.navigate('History')}>
          <Text style={styles.linkText}>View attendance history</Text>
        </TouchableOpacity>

        <TouchableOpacity
          style={styles.link}
          onPress={async () => {
            await signOut();
            onSignedOut();
          }}
        >
          <Text style={[styles.linkText, styles.signOut]}>Sign out</Text>
        </TouchableOpacity>
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#fff' },
  content: { padding: 24, alignItems: 'center' },
  greeting: { color: '#889', marginTop: 16 },
  user: { fontSize: 18, fontWeight: '600', color: '#1b2a4a' },
  role: { color: '#667', textTransform: 'capitalize', marginBottom: 32 },
  eventButton: {
    width: '100%',
    borderRadius: 12,
    paddingVertical: 22,
    alignItems: 'center',
    marginBottom: 16,
  },
  arrival: { backgroundColor: '#1c6b2e' },
  departure: { backgroundColor: '#1b2a4a' },
  disabled: { opacity: 0.6 },
  eventText: { color: '#fff', fontSize: 18, fontWeight: '700' },
  link: { marginTop: 18 },
  linkText: { color: '#2a5bd7', fontSize: 15 },
  signOut: { color: '#8a1c1c' },
});
