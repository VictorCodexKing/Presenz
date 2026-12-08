/**
 * App root. Imports the crypto polyfill first (required by uuid v9 under React Native),
 * then renders the navigator within safe-area + status-bar providers.
 */
import 'react-native-get-random-values';

import { StatusBar } from 'expo-status-bar';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { RootNavigator } from './src/navigation/RootNavigator';

export default function App() {
  return (
    <SafeAreaProvider>
      <StatusBar style="dark" />
      <RootNavigator />
    </SafeAreaProvider>
  );
}
