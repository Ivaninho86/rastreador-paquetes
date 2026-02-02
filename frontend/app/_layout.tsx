import React, { useEffect } from 'react';
import { Stack, useRouter, useSegments } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { AuthProvider, useAuth } from '../context/AuthContext';
import { View, ActivityIndicator, StyleSheet, TouchableOpacity } from 'react-native';
import { Ionicons } from '@expo/vector-icons';

function RootLayoutNav() {
  const { user, isInitialized, token } = useAuth();
  const segments = useSegments();
  const router = useRouter();

  useEffect(() => {
    if (!isInitialized) return;

    const inAuthGroup = segments[0] === '(auth)';
    const inOnboarding = segments[0] === 'onboarding';
    const inTabs = segments[0] === '(tabs)';

    if (!user && !inAuthGroup && !inOnboarding) {
      // Not logged in, go to onboarding
      router.replace('/onboarding');
    } else if (user && (inAuthGroup || inOnboarding)) {
      // Logged in, go to main app
      router.replace('/(tabs)/home');
    }
  }, [user, segments, isInitialized]);

  if (!isInitialized) {
    return (
      <View style={styles.loadingContainer}>
        <ActivityIndicator size="large" color="#2563EB" />
      </View>
    );
  }

  return (
    <>
      <StatusBar style="dark" />
      <Stack screenOptions={{ headerShown: false }}>
        <Stack.Screen name="onboarding" />
        <Stack.Screen name="(auth)" />
        <Stack.Screen name="(tabs)" />
        <Stack.Screen 
          name="protocol/[id]" 
          options={{ 
            headerShown: true, 
            title: 'Protocolo',
            headerTintColor: '#2563EB',
            headerStyle: { backgroundColor: '#F8FAFC' },
            headerBackTitle: '',
            headerBackVisible: true,
            headerLeft: () => (
              <TouchableOpacity 
                onPress={() => router.back()} 
                style={{ marginLeft: 8, padding: 8 }}
              >
                <Ionicons name="arrow-back" size={24} color="#2563EB" />
              </TouchableOpacity>
            ),
          }} 
        />
        <Stack.Screen 
          name="quiz/[protocolId]" 
          options={{ 
            headerShown: true, 
            title: 'Test',
            headerTintColor: '#2563EB',
            headerStyle: { backgroundColor: '#F8FAFC' },
            headerBackTitle: '',
            headerBackVisible: true,
            headerLeft: () => (
              <TouchableOpacity 
                onPress={() => router.back()} 
                style={{ marginLeft: 8, padding: 8 }}
              >
                <Ionicons name="arrow-back" size={24} color="#2563EB" />
              </TouchableOpacity>
            ),
          }} 
        />
      </Stack>
    </>
  );
}

export default function RootLayout() {
  return (
    <AuthProvider>
      <RootLayoutNav />
    </AuthProvider>
  );
}

const styles = StyleSheet.create({
  loadingContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: '#F8FAFC',
  },
});
