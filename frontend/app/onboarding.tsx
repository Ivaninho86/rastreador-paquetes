import React, { useState, useEffect } from 'react';
import { View, Text, TouchableOpacity, StyleSheet, SafeAreaView } from 'react-native';
import { useRouter } from 'expo-router';
import AsyncStorage from '@react-native-async-storage/async-storage';
import * as Localization from 'expo-localization';
import { Ionicons } from '@expo/vector-icons';
import { t } from '../utils/translations';
import { useAuth } from '../context/AuthContext';

export default function OnboardingScreen() {
  const router = useRouter();
  const { setLanguage } = useAuth();
  const [lang, setLang] = useState('es');

  useEffect(() => {
    // Detect device language
    const deviceLang = Localization.getLocales()[0]?.languageCode;
    if (deviceLang === 'pt') {
      setLang('pt');
    }
  }, []);

  const startApp = async () => {
    await setLanguage(lang);
    await AsyncStorage.setItem('has-seen-onboarding', 'true');
    router.replace('/(auth)/login');
  };

  return (
    <SafeAreaView style={styles.container}>
      <View style={styles.content}>
        {/* Logo Section */}
        <View style={styles.logoSection}>
          <View style={styles.logoContainer}>
            <Ionicons name="medkit" size={50} color="#FFFFFF" />
          </View>
          <Text style={styles.logoText}>UP!</Text>
          <Text style={styles.title}>{t('onboarding_title', lang)}</Text>
          <Text style={styles.subtitle}>{t('onboarding_subtitle', lang)}</Text>
        </View>

        {/* Features */}
        <View style={styles.featuresContainer}>
          <View style={styles.featureRow}>
            <View style={[styles.featureIcon, { backgroundColor: '#EEF2FF' }]}>
              <Ionicons name="book-outline" size={24} color="#4F46E5" />
            </View>
            <Text style={styles.featureText}>
              {lang === 'es' ? 'Protocolos actualizados 2026' : 'Protocolos atualizados 2026'}
            </Text>
          </View>
          <View style={styles.featureRow}>
            <View style={[styles.featureIcon, { backgroundColor: '#FEF3C7' }]}>
              <Ionicons name="bulb-outline" size={24} color="#D97706" />
            </View>
            <Text style={styles.featureText}>
              {lang === 'es' ? 'Tests con Inteligencia Artificial' : 'Testes com Inteligência Artificial'}
            </Text>
          </View>
          <View style={styles.featureRow}>
            <View style={[styles.featureIcon, { backgroundColor: '#DCFCE7' }]}>
              <Ionicons name="ribbon-outline" size={24} color="#16A34A" />
            </View>
            <Text style={styles.featureText}>
              {lang === 'es' ? 'Certificados de competencia' : 'Certificados de competência'}
            </Text>
          </View>
        </View>

        {/* Language Selection */}
        <View style={styles.languageSection}>
          <Text style={styles.languageLabel}>{t('select_language', lang)}</Text>
          <View style={styles.languageButtons}>
            <TouchableOpacity
              style={[styles.langButton, lang === 'es' && styles.langButtonActive]}
              onPress={() => setLang('es')}
            >
              <Text style={[styles.langButtonText, lang === 'es' && styles.langButtonTextActive]}>
                Español
              </Text>
            </TouchableOpacity>
            <TouchableOpacity
              style={[styles.langButton, lang === 'pt' && styles.langButtonActive]}
              onPress={() => setLang('pt')}
            >
              <Text style={[styles.langButtonText, lang === 'pt' && styles.langButtonTextActive]}>
                Português
              </Text>
            </TouchableOpacity>
            <TouchableOpacity
              style={[styles.langButton, lang === 'en' && styles.langButtonActive]}
              onPress={() => setLang('en')}
            >
              <Text style={[styles.langButtonText, lang === 'en' && styles.langButtonTextActive]}>
                English
              </Text>
            </TouchableOpacity>
          </View>
        </View>

        {/* Start Button */}
        <TouchableOpacity style={styles.startButton} onPress={startApp}>
          <Text style={styles.startButtonText}>{t('start_free', lang)}</Text>
          <Ionicons name="arrow-forward" size={20} color="#FFFFFF" />
        </TouchableOpacity>
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#F8FAFC',
  },
  content: {
    flex: 1,
    padding: 24,
    justifyContent: 'space-between',
  },
  logoSection: {
    alignItems: 'center',
    marginTop: 40,
  },
  logoContainer: {
    width: 100,
    height: 100,
    borderRadius: 30,
    backgroundColor: '#2563EB',
    justifyContent: 'center',
    alignItems: 'center',
    marginBottom: 16,
    shadowColor: '#2563EB',
    shadowOffset: { width: 0, height: 8 },
    shadowOpacity: 0.3,
    shadowRadius: 16,
    elevation: 8,
  },
  logoText: {
    fontSize: 48,
    fontWeight: '900',
    color: '#2563EB',
    fontStyle: 'italic',
  },
  title: {
    fontSize: 24,
    fontWeight: '700',
    color: '#0F172A',
    marginTop: 8,
    textAlign: 'center',
  },
  subtitle: {
    fontSize: 16,
    color: '#64748B',
    marginTop: 8,
    textAlign: 'center',
    paddingHorizontal: 20,
  },
  featuresContainer: {
    backgroundColor: '#FFFFFF',
    borderRadius: 16,
    padding: 20,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.05,
    shadowRadius: 8,
    elevation: 2,
  },
  featureRow: {
    flexDirection: 'row',
    alignItems: 'center',
    marginVertical: 12,
  },
  featureIcon: {
    width: 48,
    height: 48,
    borderRadius: 12,
    justifyContent: 'center',
    alignItems: 'center',
    marginRight: 16,
  },
  featureText: {
    flex: 1,
    fontSize: 15,
    color: '#334155',
    fontWeight: '500',
  },
  languageSection: {
    backgroundColor: '#F1F5F9',
    borderRadius: 16,
    padding: 20,
  },
  languageLabel: {
    fontSize: 12,
    fontWeight: '600',
    color: '#94A3B8',
    textAlign: 'center',
    marginBottom: 16,
    textTransform: 'uppercase',
    letterSpacing: 1,
  },
  languageButtons: {
    flexDirection: 'row',
    justifyContent: 'center',
    gap: 8,
    flexWrap: 'wrap',
  },
  langButton: {
    paddingHorizontal: 20,
    paddingVertical: 12,
    borderRadius: 12,
    backgroundColor: '#E2E8F0',
    minWidth: 90,
    alignItems: 'center',
  },
  langButtonActive: {
    backgroundColor: '#2563EB',
  },
  langButtonText: {
    fontSize: 15,
    fontWeight: '600',
    color: '#64748B',
  },
  langButtonTextActive: {
    color: '#FFFFFF',
  },
  startButton: {
    flexDirection: 'row',
    backgroundColor: '#0F172A',
    height: 60,
    borderRadius: 16,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.2,
    shadowRadius: 8,
    elevation: 4,
    marginBottom: 20,
  },
  startButtonText: {
    color: '#FFFFFF',
    fontSize: 17,
    fontWeight: '700',
  },
});
