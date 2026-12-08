/**
 * LoginScreen — corporate credential sign-in.
 *
 * Online sign-in persists tokens + session + geofence for later offline launch. If the
 * device is offline but a cached session exists, the user is taken straight in (handled by
 * the navigator via restoreSession); this screen only needs to handle the online path.
 */
import React, { useState } from 'react';
import {
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';

import { ApiError } from '../services/apiClient';
import { signIn } from '../services/authService';
import type { CachedSession } from '../services/sqliteHelper';

interface Props {
  onSignedIn: (session: CachedSession) => void;
}

export function LoginScreen({ onSignedIn }: Props) {
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async () => {
    setError(null);
    if (!identifier.trim() || !password) {
      setError('Enter your email/username and password.');
      return;
    }
    setLoading(true);
    try {
      const { session } = await signIn(identifier.trim(), password);
      onSignedIn(session);
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) {
        setError('Invalid credentials.');
      } else {
        setError('Could not sign in. Check your connection and try again.');
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <KeyboardAvoidingView
      style={styles.container}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
    >
      <Text style={styles.title}>Presenz</Text>
      <Text style={styles.subtitle}>Trinity Technologies Attendance</Text>

      <TextInput
        style={styles.input}
        placeholder="Email or username"
        autoCapitalize="none"
        autoCorrect={false}
        value={identifier}
        onChangeText={setIdentifier}
        editable={!loading}
      />
      <TextInput
        style={styles.input}
        placeholder="Password"
        secureTextEntry
        value={password}
        onChangeText={setPassword}
        editable={!loading}
      />

      {error ? <Text style={styles.error}>{error}</Text> : null}

      <TouchableOpacity
        style={[styles.button, loading && styles.buttonDisabled]}
        onPress={submit}
        disabled={loading}
      >
        {loading ? (
          <ActivityIndicator color="#fff" />
        ) : (
          <Text style={styles.buttonText}>Sign in</Text>
        )}
      </TouchableOpacity>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, justifyContent: 'center', padding: 24, backgroundColor: '#fff' },
  title: { fontSize: 32, fontWeight: '700', textAlign: 'center', color: '#1b2a4a' },
  subtitle: { fontSize: 14, textAlign: 'center', color: '#667', marginBottom: 32 },
  input: {
    borderWidth: 1,
    borderColor: '#ccd',
    borderRadius: 8,
    paddingHorizontal: 14,
    paddingVertical: 12,
    fontSize: 16,
    marginBottom: 14,
  },
  button: {
    backgroundColor: '#1b2a4a',
    borderRadius: 8,
    paddingVertical: 14,
    alignItems: 'center',
    marginTop: 8,
  },
  buttonDisabled: { opacity: 0.6 },
  buttonText: { color: '#fff', fontSize: 16, fontWeight: '600' },
  error: { color: '#8a1c1c', marginBottom: 8, textAlign: 'center' },
});
