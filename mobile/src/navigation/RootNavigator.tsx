/**
 * RootNavigator — initializes the DB, restores any cached session (enabling offline launch),
 * then shows either the login flow or the authenticated attendance stack.
 */
import { NavigationContainer } from '@react-navigation/native';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import React, { useEffect, useState } from 'react';
import { ActivityIndicator, View } from 'react-native';

import { initDatabase } from '../db/database';
import { CameraCaptureScreen } from '../screens/CameraCaptureScreen';
import { HistoryScreen } from '../screens/HistoryScreen';
import { HomeScreen } from '../screens/HomeScreen';
import { LoginScreen } from '../screens/LoginScreen';
import { restoreSession } from '../services/authService';
import type { CachedSession } from '../services/sqliteHelper';
import type { RootStackParamList } from './types';

const Stack = createNativeStackNavigator<RootStackParamList>();

export function RootNavigator() {
  const [ready, setReady] = useState(false);
  const [session, setSession] = useState<CachedSession | null>(null);

  useEffect(() => {
    (async () => {
      await initDatabase();
      setSession(await restoreSession());
      setReady(true);
    })();
  }, []);

  if (!ready) {
    return (
      <View style={{ flex: 1, justifyContent: 'center', alignItems: 'center' }}>
        <ActivityIndicator size="large" />
      </View>
    );
  }

  if (!session) {
    return <LoginScreen onSignedIn={setSession} />;
  }

  return (
    <NavigationContainer>
      <Stack.Navigator>
        <Stack.Screen name="Home" options={{ title: 'Presenz' }}>
          {(props) => (
            <HomeScreen
              {...props}
              session={session}
              onSignedOut={() => setSession(null)}
            />
          )}
        </Stack.Screen>
        <Stack.Screen
          name="CameraCapture"
          component={CameraCaptureScreen}
          options={{ title: 'Capture selfie', headerShown: false }}
        />
        <Stack.Screen
          name="History"
          component={HistoryScreen}
          options={{ title: 'Attendance history' }}
        />
      </Stack.Navigator>
    </NavigationContainer>
  );
}
