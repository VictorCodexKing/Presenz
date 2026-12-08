/**
 * CameraCaptureScreen — live front-camera-only selfie capture.
 *
 * Anti-spoofing: this screen uses expo-camera's live preview exclusively. There is NO image
 * picker / gallery path anywhere in the app, so only a freshly captured live photo can be
 * submitted. The camera is locked to the front ('front') facing and cannot be flipped.
 *
 * Flow: capture -> recordAttendance (compress, write SQLite row as pending_sync, kick sync)
 * -> back to Home. Works fully offline; the record is queued if there is no network.
 */
import { CameraView, useCameraPermissions } from 'expo-camera';
import type { NativeStackScreenProps } from '@react-navigation/native-stack';
import React, { useRef, useState } from 'react';
import {
  ActivityIndicator,
  Alert,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';

import type { RootStackParamList } from '../navigation/types';
import { recordAttendance } from '../services/attendanceService';
import { getSession } from '../services/sqliteHelper';

type Props = NativeStackScreenProps<RootStackParamList, 'CameraCapture'>;

export function CameraCaptureScreen({ navigation, route }: Props) {
  const { eventType, fix } = route.params;
  const [permission, requestPermission] = useCameraPermissions();
  const [saving, setSaving] = useState(false);
  const cameraRef = useRef<CameraView>(null);

  if (!permission) {
    return (
      <View style={styles.center}>
        <ActivityIndicator />
      </View>
    );
  }

  if (!permission.granted) {
    return (
      <View style={styles.center}>
        <Text style={styles.msg}>Camera access is required to capture your attendance selfie.</Text>
        <TouchableOpacity style={styles.button} onPress={requestPermission}>
          <Text style={styles.buttonText}>Grant camera permission</Text>
        </TouchableOpacity>
      </View>
    );
  }

  const capture = async () => {
    if (!cameraRef.current || saving) return;
    setSaving(true);
    try {
      const photo = await cameraRef.current.takePictureAsync({ quality: 1, skipProcessing: false });
      if (!photo?.uri) throw new Error('Capture failed');

      const session = await getSession();
      if (!session) throw new Error('Session expired. Please sign in again.');

      await recordAttendance({
        userId: session.user_id,
        eventType,
        latitude: fix.latitude,
        longitude: fix.longitude,
        accuracy: fix.accuracy,
        selfieUri: photo.uri,
      });

      Alert.alert(
        'Attendance recorded',
        `${eventType} saved. It will sync automatically when online.`,
        [{ text: 'OK', onPress: () => navigation.navigate('Home') }]
      );
    } catch (e) {
      Alert.alert('Error', e instanceof Error ? e.message : 'Could not record attendance.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <View style={styles.container}>
      {/* facing is fixed to 'front'; no flip control is rendered. */}
      <CameraView ref={cameraRef} style={styles.camera} facing="front" />

      <View style={styles.overlay}>
        <Text style={styles.label}>
          {eventType === 'ARRIVAL' ? 'Check-in selfie' : 'Check-out selfie'}
        </Text>

        <TouchableOpacity
          style={[styles.shutter, saving && styles.disabled]}
          onPress={capture}
          disabled={saving}
        >
          {saving ? <ActivityIndicator color="#1b2a4a" /> : <View style={styles.shutterInner} />}
        </TouchableOpacity>

        <TouchableOpacity onPress={() => navigation.goBack()} disabled={saving}>
          <Text style={styles.cancel}>Cancel</Text>
        </TouchableOpacity>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#000' },
  center: { flex: 1, justifyContent: 'center', alignItems: 'center', padding: 24, backgroundColor: '#fff' },
  camera: { flex: 1 },
  overlay: {
    position: 'absolute',
    bottom: 0,
    width: '100%',
    paddingVertical: 28,
    alignItems: 'center',
    backgroundColor: 'rgba(0,0,0,0.35)',
  },
  label: { color: '#fff', fontSize: 16, marginBottom: 18, fontWeight: '600' },
  shutter: {
    width: 74,
    height: 74,
    borderRadius: 37,
    backgroundColor: '#fff',
    justifyContent: 'center',
    alignItems: 'center',
    borderWidth: 4,
    borderColor: '#ccd',
  },
  shutterInner: { width: 58, height: 58, borderRadius: 29, backgroundColor: '#fff' },
  disabled: { opacity: 0.6 },
  cancel: { color: '#fff', marginTop: 18, fontSize: 15 },
  msg: { textAlign: 'center', marginBottom: 20, color: '#333', fontSize: 15 },
  button: { backgroundColor: '#1b2a4a', borderRadius: 8, paddingVertical: 12, paddingHorizontal: 20 },
  buttonText: { color: '#fff', fontWeight: '600' },
});
