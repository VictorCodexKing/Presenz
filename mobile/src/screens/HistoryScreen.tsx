/**
 * HistoryScreen — lists all local attendance logs (newest first) with their sync status.
 * Pull to refresh re-runs the sync queue and reloads the list.
 */
import React, { useCallback, useEffect, useState } from 'react';
import { FlatList, RefreshControl, StyleSheet, Text, View } from 'react-native';

import { SyncStatusPill } from '../components/SyncStatusPill';
import { getAllLogs, type AttendanceLog } from '../services/sqliteHelper';
import { runSync } from '../services/syncQueue';

export function HistoryScreen() {
  const [logs, setLogs] = useState<AttendanceLog[]>([]);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    setLogs(await getAllLogs());
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const onRefresh = useCallback(async () => {
    setRefreshing(true);
    await runSync();
    await load();
    setRefreshing(false);
  }, [load]);

  const renderItem = ({ item }: { item: AttendanceLog }) => (
    <View style={styles.row}>
      <View style={styles.rowLeft}>
        <Text style={styles.eventType}>{item.event_type}</Text>
        <Text style={styles.time}>{new Date(item.timestamp).toLocaleString()}</Text>
        <Text style={styles.coords}>
          {item.gps_latitude.toFixed(5)}, {item.gps_longitude.toFixed(5)} · ±
          {Math.round(item.accuracy)}m
        </Text>
      </View>
      <SyncStatusPill status={item.sync_status} />
    </View>
  );

  return (
    <FlatList
      style={styles.list}
      data={logs}
      keyExtractor={(l) => l.client_event_id}
      renderItem={renderItem}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} />}
      ListEmptyComponent={<Text style={styles.empty}>No attendance records yet.</Text>}
      contentContainerStyle={logs.length === 0 ? styles.emptyContainer : undefined}
    />
  );
}

const styles = StyleSheet.create({
  list: { flex: 1, backgroundColor: '#fff' },
  row: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingVertical: 14,
    paddingHorizontal: 20,
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: '#dde',
  },
  rowLeft: { flex: 1, paddingRight: 12 },
  eventType: { fontSize: 16, fontWeight: '700', color: '#1b2a4a' },
  time: { color: '#556', marginTop: 2 },
  coords: { color: '#889', fontSize: 12, marginTop: 2 },
  empty: { color: '#889', fontSize: 15 },
  emptyContainer: { flex: 1, justifyContent: 'center', alignItems: 'center' },
});
