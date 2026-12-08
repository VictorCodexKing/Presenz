/** Thin banner shown while the device is offline or has pending records to sync. */
import React from 'react';
import { StyleSheet, Text, View } from 'react-native';

interface Props {
  online: boolean;
  pendingCount: number;
}

export function OfflineBanner({ online, pendingCount }: Props) {
  if (online && pendingCount === 0) return null;

  const text = !online
    ? `Offline — attendance is saved locally${pendingCount ? ` (${pendingCount} pending)` : ''}`
    : `Syncing ${pendingCount} pending record${pendingCount === 1 ? '' : 's'}…`;

  return (
    <View style={[styles.banner, online ? styles.syncing : styles.offline]}>
      <Text style={styles.text}>{text}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  banner: { paddingVertical: 8, paddingHorizontal: 12, width: '100%' },
  offline: { backgroundColor: '#8a1c1c' },
  syncing: { backgroundColor: '#8a5a00' },
  text: { color: '#fff', fontSize: 13, textAlign: 'center', fontWeight: '500' },
});
