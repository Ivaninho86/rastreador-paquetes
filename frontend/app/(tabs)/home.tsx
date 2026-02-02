import React, { useEffect, useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  SafeAreaView,
  ScrollView,
  TouchableOpacity,
  ActivityIndicator,
  RefreshControl,
} from 'react-native';
import { useRouter } from 'expo-router';
import { Ionicons } from '@expo/vector-icons';
import { useAuth } from '../../context/AuthContext';
import { t } from '../../utils/translations';
import { getProtocols, Protocol, setAuthToken } from '../../utils/api';

export default function HomeScreen() {
  const router = useRouter();
  const { user, token, language } = useAuth();
  const [protocols, setProtocols] = useState<Protocol[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    if (token) {
      setAuthToken(token);
      fetchProtocols();
    }
  }, [token]);

  const fetchProtocols = async () => {
    try {
      const data = await getProtocols();
      setProtocols(data);
    } catch (error) {
      console.error('Error fetching protocols:', error);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  const onRefresh = () => {
    setRefreshing(true);
    fetchProtocols();
  };

  const completedCount = user?.completed_protocols?.length || 0;
  const totalCount = protocols.length;
  const progressPercentage = totalCount > 0 ? (completedCount / totalCount) * 100 : 0;

  const quickAccessProtocols = protocols.filter(p => !p.is_premium_only).slice(0, 3);

  const getCategoryIcon = (category: string) => {
    const icons: Record<string, string> = {
      resuscitation: 'heart',
      triage: 'list',
      critical_care: 'pulse',
      neurology: 'fitness',
      trauma: 'medkit',
      cardiology: 'heart-circle',
      airway: 'cloud',
    };
    return icons[category] || 'document';
  };

  if (loading) {
    return (
      <View style={styles.loadingContainer}>
        <ActivityIndicator size="large" color="#2563EB" />
      </View>
    );
  }

  return (
    <SafeAreaView style={styles.container}>
      <ScrollView
        contentContainerStyle={styles.scrollContent}
        refreshControl={
          <RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor="#2563EB" />
        }
      >
        {/* Header */}
        <View style={styles.header}>
          <View>
            <Text style={styles.welcomeText}>{t('welcome', language)},</Text>
            <Text style={styles.userName}>{user?.name || 'Usuario'}</Text>
          </View>
          <View style={styles.headerBadge}>
            {user?.is_premium ? (
              <View style={styles.premiumBadge}>
                <Ionicons name="star" size={14} color="#F59E0B" />
                <Text style={styles.premiumText}>PRO</Text>
              </View>
            ) : (
              <View style={styles.freeBadge}>
                <Text style={styles.freeText}>FREE</Text>
              </View>
            )}
          </View>
        </View>

        {/* Progress Card */}
        <View style={styles.progressCard}>
          <View style={styles.progressHeader}>
            <Ionicons name="trophy" size={24} color="#F59E0B" />
            <Text style={styles.progressTitle}>{t('your_progress', language)}</Text>
          </View>
          <View style={styles.progressStats}>
            <Text style={styles.progressNumber}>{completedCount}/{totalCount}</Text>
            <Text style={styles.progressLabel}>{t('protocols_completed', language)}</Text>
          </View>
          <View style={styles.progressBarContainer}>
            <View style={[styles.progressBar, { width: `${progressPercentage}%` }]} />
          </View>
        </View>

        {/* Quick Access */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>{t('quick_access', language)}</Text>
          {quickAccessProtocols.map((protocol) => (
            <TouchableOpacity
              key={protocol.id}
              style={styles.quickAccessCard}
              onPress={() => router.push(`/protocol/${protocol.id}`)}
            >
              <View style={[styles.protocolIcon, { backgroundColor: protocol.color + '20' }]}>
                <Ionicons name={getCategoryIcon(protocol.category) as any} size={24} color={protocol.color} />
              </View>
              <View style={styles.protocolInfo}>
                <Text style={styles.protocolTitle}>
                  {language === 'pt' ? protocol.title_pt : protocol.title}
                </Text>
                <Text style={styles.protocolDescription} numberOfLines={1}>
                  {language === 'pt' ? protocol.description_pt : protocol.description}
                </Text>
              </View>
              <Ionicons name="chevron-forward" size={20} color="#94A3B8" />
            </TouchableOpacity>
          ))}
        </View>

        {/* Continue Learning CTA */}
        <TouchableOpacity
          style={styles.ctaButton}
          onPress={() => router.push('/(tabs)/protocols')}
        >
          <Ionicons name="book" size={24} color="#FFFFFF" />
          <Text style={styles.ctaText}>{t('continue_learning', language)}</Text>
          <Ionicons name="arrow-forward" size={20} color="#FFFFFF" />
        </TouchableOpacity>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#F8FAFC',
  },
  loadingContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: '#F8FAFC',
  },
  scrollContent: {
    padding: 20,
    paddingBottom: 100,
  },
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 24,
    marginTop: 8,
  },
  welcomeText: {
    fontSize: 14,
    color: '#64748B',
  },
  userName: {
    fontSize: 24,
    fontWeight: '700',
    color: '#0F172A',
  },
  headerBadge: {
    marginLeft: 'auto',
  },
  premiumBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#FEF3C7',
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 20,
    gap: 4,
  },
  premiumText: {
    fontSize: 12,
    fontWeight: '700',
    color: '#D97706',
  },
  freeBadge: {
    backgroundColor: '#E2E8F0',
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 20,
  },
  freeText: {
    fontSize: 12,
    fontWeight: '600',
    color: '#64748B',
  },
  progressCard: {
    backgroundColor: '#FFFFFF',
    borderRadius: 20,
    padding: 20,
    marginBottom: 24,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.05,
    shadowRadius: 8,
    elevation: 2,
  },
  progressHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    marginBottom: 16,
  },
  progressTitle: {
    fontSize: 16,
    fontWeight: '600',
    color: '#0F172A',
  },
  progressStats: {
    flexDirection: 'row',
    alignItems: 'baseline',
    gap: 8,
    marginBottom: 12,
  },
  progressNumber: {
    fontSize: 32,
    fontWeight: '700',
    color: '#2563EB',
  },
  progressLabel: {
    fontSize: 14,
    color: '#64748B',
  },
  progressBarContainer: {
    height: 8,
    backgroundColor: '#E2E8F0',
    borderRadius: 4,
    overflow: 'hidden',
  },
  progressBar: {
    height: '100%',
    backgroundColor: '#2563EB',
    borderRadius: 4,
  },
  section: {
    marginBottom: 24,
  },
  sectionTitle: {
    fontSize: 18,
    fontWeight: '700',
    color: '#0F172A',
    marginBottom: 16,
  },
  quickAccessCard: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#FFFFFF',
    borderRadius: 16,
    padding: 16,
    marginBottom: 12,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.03,
    shadowRadius: 4,
    elevation: 1,
  },
  protocolIcon: {
    width: 48,
    height: 48,
    borderRadius: 12,
    justifyContent: 'center',
    alignItems: 'center',
    marginRight: 14,
  },
  protocolInfo: {
    flex: 1,
  },
  protocolTitle: {
    fontSize: 15,
    fontWeight: '600',
    color: '#0F172A',
    marginBottom: 4,
  },
  protocolDescription: {
    fontSize: 13,
    color: '#64748B',
  },
  ctaButton: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: '#2563EB',
    borderRadius: 16,
    padding: 18,
    gap: 10,
    shadowColor: '#2563EB',
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.3,
    shadowRadius: 8,
    elevation: 4,
  },
  ctaText: {
    fontSize: 16,
    fontWeight: '600',
    color: '#FFFFFF',
  },
});
