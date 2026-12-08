/** Small colored pill showing a record's sync status in the history list. */
import React from 'react';
import { StyleSheet, Text, View } from 'react-native';

import type { SyncStatus } from '../db/schema';

const LABEL: Record<SyncStatus, string> = {
  pending_sync: 'Pending',
  synced: 'Synced',
  failed: 'Failed',
};

const COLOR: Record<SyncStatus, string> = {
  pending_sync: '#8a5a00',
  synced: '#1c6b2e',
  failed: '#8a1c1c',
};

export function SyncStatusPill({ status }: { status: SyncStatus }) {
  return (
    <View style={[styles.pill, { backgroundColor: COLOR[status] }]}>
      <Text style={styles.text}>{LABEL[status]}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  pill: { borderRadius: 10, paddingVertical: 2, paddingHorizontal: 8, alignSelf: 'flex-start' },
  text: { color: '#fff', fontSize: 11, fontWeight: '600' },
});
