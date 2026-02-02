import React, { useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  SafeAreaView,
  ScrollView,
  TouchableOpacity,
  Alert,
  ActivityIndicator,
} from 'react-native';
import { useRouter } from 'expo-router';
import { Ionicons } from '@expo/vector-icons';
import { useAuth } from '../../context/AuthContext';
import { t } from '../../utils/translations';
import { updateSubscription, setAuthToken } from '../../utils/api';

export default function ProfileScreen() {
  const router = useRouter();
  const { user, token, language, setLanguage, logout, updatePremiumStatus, refreshUser } = useAuth();
  const [updating, setUpdating] = useState(false);

  const handleUpgrade = async () => {
    if (!token) return;
    setAuthToken(token);
    setUpdating(true);
    try {
      const result = await updateSubscription('upgrade');
      updatePremiumStatus(result.is_premium);
      Alert.alert(
        language === 'es' ? '¡Felicidades!' : 'Parabéns!',
        language === 'es' ? 'Ahora eres usuario Premium' : 'Agora você é usuário Premium'
      );
    } catch (error) {
      Alert.alert(t('error', language), language === 'es' ? 'Error al actualizar' : 'Erro ao atualizar');
    } finally {
      setUpdating(false);
    }
  };

  const handleDowngrade = async () => {
    Alert.alert(
      language === 'es' ? 'Cancelar Suscripción' : 'Cancelar Assinatura',
      language === 'es' ? '¿Estás seguro de que quieres cancelar?' : 'Tem certeza que deseja cancelar?',
      [
        { text: language === 'es' ? 'No' : 'Não', style: 'cancel' },
        {
          text: language === 'es' ? 'Sí, cancelar' : 'Sim, cancelar',
          style: 'destructive',
          onPress: async () => {
            if (!token) return;
            setAuthToken(token);
            setUpdating(true);
            try {
              const result = await updateSubscription('downgrade');
              updatePremiumStatus(result.is_premium);
            } catch (error) {
              Alert.alert(t('error', language), language === 'es' ? 'Error al cancelar' : 'Erro ao cancelar');
            } finally {
              setUpdating(false);
            }
          },
        },
      ]
    );
  };

  const handleLanguageChange = async (newLang: string) => {
    await setLanguage(newLang);
  };

  const handleLogout = () => {
    Alert.alert(
      t('logout', language),
      language === 'es' ? '¿Estás seguro de que quieres cerrar sesión?' : 'Tem certeza que deseja sair?',
      [
        { text: language === 'es' ? 'No' : 'Não', style: 'cancel' },
        {
          text: language === 'es' ? 'Sí' : 'Sim',
          style: 'destructive',
          onPress: async () => {
            await logout();
            router.replace('/onboarding');
          },
        },
      ]
    );
  };

  const testScoreEntries = Object.entries(user?.test_scores || {});
  const bestScore = testScoreEntries.length > 0 
    ? Math.max(...testScoreEntries.map(([_, score]) => score))
    : 0;

  return (
    <SafeAreaView style={styles.container}>
      <ScrollView contentContainerStyle={styles.scrollContent}>
        {/* Profile Header */}
        <View style={styles.profileHeader}>
          <View style={styles.avatarContainer}>
            <Ionicons name="person" size={40} color="#FFFFFF" />
          </View>
          <Text style={styles.userName}>{user?.name || 'Usuario'}</Text>
          <Text style={styles.userEmail}>{user?.email}</Text>
          {user?.is_premium ? (
            <View style={styles.premiumBadge}>
              <Ionicons name="star" size={14} color="#D97706" />
              <Text style={styles.premiumText}>Premium</Text>
            </View>
          ) : (
            <View style={styles.freeBadge}>
              <Text style={styles.freeText}>{t('free_plan', language)}</Text>
            </View>
          )}
        </View>

        {/* Statistics */}
        <View style={styles.statsContainer}>
          <View style={styles.statCard}>
            <Ionicons name="checkmark-circle" size={24} color="#16A34A" />
            <Text style={styles.statNumber}>{user?.completed_protocols?.length || 0}</Text>
            <Text style={styles.statLabel}>
              {language === 'es' ? 'Completados' : 'Completos'}
            </Text>
          </View>
          <View style={styles.statCard}>
            <Ionicons name="trophy" size={24} color="#F59E0B" />
            <Text style={styles.statNumber}>{bestScore}%</Text>
            <Text style={styles.statLabel}>{t('best_score', language)}</Text>
          </View>
          <View style={styles.statCard}>
            <Ionicons name="document-text" size={24} color="#2563EB" />
            <Text style={styles.statNumber}>{testScoreEntries.length}</Text>
            <Text style={styles.statLabel}>Tests</Text>
          </View>
        </View>

        {/* Subscription Section */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>{t('subscription', language)}</Text>
          <View style={styles.subscriptionCard}>
            <View style={styles.subscriptionInfo}>
              <Ionicons 
                name={user?.is_premium ? 'star' : 'star-outline'} 
                size={24} 
                color={user?.is_premium ? '#D97706' : '#64748B'} 
              />
              <View style={styles.subscriptionText}>
                <Text style={styles.subscriptionPlan}>
                  {user?.is_premium ? t('premium_plan', language) : t('free_plan', language)}
                </Text>
                <Text style={styles.subscriptionDescription}>
                  {user?.is_premium 
                    ? (language === 'es' ? 'Acceso a todos los protocolos' : 'Acesso a todos os protocolos')
                    : (language === 'es' ? 'Protocolos limitados' : 'Protocolos limitados')
                  }
                </Text>
              </View>
            </View>
            {updating ? (
              <ActivityIndicator color="#2563EB" />
            ) : user?.is_premium ? (
              <TouchableOpacity style={styles.cancelButton} onPress={handleDowngrade}>
                <Text style={styles.cancelButtonText}>{t('cancel_subscription', language)}</Text>
              </TouchableOpacity>
            ) : (
              <TouchableOpacity style={styles.upgradeButton} onPress={handleUpgrade}>
                <Ionicons name="star" size={18} color="#FFFFFF" />
                <Text style={styles.upgradeButtonText}>{t('upgrade_premium', language)}</Text>
              </TouchableOpacity>
            )}
          </View>
          <Text style={styles.mockNote}>
            {language === 'es' 
              ? '* Suscripción simulada para MVP'
              : '* Assinatura simulada para MVP'}
          </Text>
        </View>

        {/* Language Section */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>{t('language_settings', language)}</Text>
          <View style={styles.languageContainer}>
            <TouchableOpacity
              style={[styles.languageOption, language === 'es' && styles.languageOptionActive]}
              onPress={() => handleLanguageChange('es')}
            >
              <Text style={[styles.languageText, language === 'es' && styles.languageTextActive]}>
                Español
              </Text>
              {language === 'es' && <Ionicons name="checkmark" size={20} color="#2563EB" />}
            </TouchableOpacity>
            <TouchableOpacity
              style={[styles.languageOption, language === 'pt' && styles.languageOptionActive]}
              onPress={() => handleLanguageChange('pt')}
            >
              <Text style={[styles.languageText, language === 'pt' && styles.languageTextActive]}>
                Português
              </Text>
              {language === 'pt' && <Ionicons name="checkmark" size={20} color="#2563EB" />}
            </TouchableOpacity>
          </View>
        </View>

        {/* Logout */}
        <TouchableOpacity style={styles.logoutButton} onPress={handleLogout}>
          <Ionicons name="log-out-outline" size={22} color="#EF4444" />
          <Text style={styles.logoutText}>{t('logout', language)}</Text>
        </TouchableOpacity>

        {/* Version */}
        <Text style={styles.version}>UP! Medical Protocols v2026.1</Text>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#F8FAFC',
  },
  scrollContent: {
    padding: 20,
    paddingBottom: 100,
  },
  profileHeader: {
    alignItems: 'center',
    marginBottom: 24,
    marginTop: 8,
  },
  avatarContainer: {
    width: 88,
    height: 88,
    borderRadius: 44,
    backgroundColor: '#2563EB',
    justifyContent: 'center',
    alignItems: 'center',
    marginBottom: 16,
    shadowColor: '#2563EB',
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.3,
    shadowRadius: 8,
    elevation: 4,
  },
  userName: {
    fontSize: 24,
    fontWeight: '700',
    color: '#0F172A',
    marginBottom: 4,
  },
  userEmail: {
    fontSize: 15,
    color: '#64748B',
    marginBottom: 12,
  },
  premiumBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#FEF3C7',
    paddingHorizontal: 16,
    paddingVertical: 8,
    borderRadius: 20,
    gap: 6,
  },
  premiumText: {
    fontSize: 14,
    fontWeight: '700',
    color: '#D97706',
  },
  freeBadge: {
    backgroundColor: '#E2E8F0',
    paddingHorizontal: 16,
    paddingVertical: 8,
    borderRadius: 20,
  },
  freeText: {
    fontSize: 14,
    fontWeight: '600',
    color: '#64748B',
  },
  statsContainer: {
    flexDirection: 'row',
    gap: 12,
    marginBottom: 24,
  },
  statCard: {
    flex: 1,
    backgroundColor: '#FFFFFF',
    borderRadius: 16,
    padding: 16,
    alignItems: 'center',
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.03,
    shadowRadius: 4,
    elevation: 1,
  },
  statNumber: {
    fontSize: 24,
    fontWeight: '700',
    color: '#0F172A',
    marginTop: 8,
  },
  statLabel: {
    fontSize: 12,
    color: '#64748B',
    marginTop: 4,
  },
  section: {
    marginBottom: 24,
  },
  sectionTitle: {
    fontSize: 16,
    fontWeight: '600',
    color: '#0F172A',
    marginBottom: 12,
  },
  subscriptionCard: {
    backgroundColor: '#FFFFFF',
    borderRadius: 16,
    padding: 20,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.03,
    shadowRadius: 4,
    elevation: 1,
  },
  subscriptionInfo: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 16,
  },
  subscriptionText: {
    marginLeft: 14,
  },
  subscriptionPlan: {
    fontSize: 16,
    fontWeight: '600',
    color: '#0F172A',
  },
  subscriptionDescription: {
    fontSize: 13,
    color: '#64748B',
    marginTop: 2,
  },
  upgradeButton: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: '#2563EB',
    borderRadius: 12,
    padding: 14,
    gap: 8,
  },
  upgradeButtonText: {
    fontSize: 15,
    fontWeight: '600',
    color: '#FFFFFF',
  },
  cancelButton: {
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: '#FEE2E2',
    borderRadius: 12,
    padding: 14,
  },
  cancelButtonText: {
    fontSize: 15,
    fontWeight: '600',
    color: '#DC2626',
  },
  mockNote: {
    fontSize: 11,
    color: '#94A3B8',
    textAlign: 'center',
    marginTop: 8,
    fontStyle: 'italic',
  },
  languageContainer: {
    backgroundColor: '#FFFFFF',
    borderRadius: 16,
    overflow: 'hidden',
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.03,
    shadowRadius: 4,
    elevation: 1,
  },
  languageOption: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    padding: 16,
    borderBottomWidth: 1,
    borderBottomColor: '#F1F5F9',
  },
  languageOptionActive: {
    backgroundColor: '#EFF6FF',
  },
  languageText: {
    fontSize: 15,
    color: '#334155',
  },
  languageTextActive: {
    color: '#2563EB',
    fontWeight: '600',
  },
  logoutButton: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: '#FEE2E2',
    borderRadius: 14,
    padding: 16,
    gap: 10,
    marginTop: 8,
  },
  logoutText: {
    fontSize: 16,
    fontWeight: '600',
    color: '#EF4444',
  },
  version: {
    fontSize: 12,
    color: '#94A3B8',
    textAlign: 'center',
    marginTop: 24,
  },
});
