import React, { useEffect, useState, useCallback } from 'react';
import {
  View,
  Text,
  StyleSheet,
  SafeAreaView,
  ScrollView,
  TouchableOpacity,
  ActivityIndicator,
  Alert,
} from 'react-native';
import { useLocalSearchParams, useRouter, Stack } from 'expo-router';
import { Ionicons } from '@expo/vector-icons';
import { useAuth } from '../../context/AuthContext';
import { t } from '../../utils/translations';
import { getProtocol, markProtocolComplete, Protocol, setAuthToken } from '../../utils/api';

export default function ProtocolDetailScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const { user, token, language, refreshUser } = useAuth();
  const [protocol, setProtocol] = useState<Protocol | null>(null);
  const [loading, setLoading] = useState(true);
  const [marking, setMarking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (token && id) {
      setAuthToken(token);
      fetchProtocol();
    }
  }, [token, id]);

  const fetchProtocol = async () => {
    try {
      setError(null);
      const data = await getProtocol(id!);
      setProtocol(data);
    } catch (error: any) {
      if (error.response?.status === 403) {
        setError('premium');
      } else {
        setError('general');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleMarkComplete = async () => {
    if (!id) return;
    setMarking(true);
    try {
      await markProtocolComplete(id);
      await refreshUser();
      Alert.alert(
        language === 'es' ? '¡Completado!' : 'Completo!',
        language === 'es' ? 'Protocolo marcado como completado' : 'Protocolo marcado como completo'
      );
    } catch (error) {
      Alert.alert(t('error', language), language === 'es' ? 'Error al marcar' : 'Erro ao marcar');
    } finally {
      setMarking(false);
    }
  };

  const handleStartQuiz = () => {
    router.push(`/quiz/${id}`);
  };

  const isCompleted = user?.completed_protocols?.includes(id || '') || false;

  const title = protocol ? (language === 'pt' ? protocol.title_pt : protocol.title) : '';
  const content = protocol ? (language === 'pt' ? protocol.content_pt : protocol.content) : '';

  // Parse markdown-like content
  const renderContent = useCallback(() => {
    if (!content) return null;
    
    const lines = content.split('\n');
    return lines.map((line, index) => {
      if (line.startsWith('# ')) {
        return <Text key={index} style={styles.h1}>{line.substring(2)}</Text>;
      } else if (line.startsWith('## ')) {
        return <Text key={index} style={styles.h2}>{line.substring(3)}</Text>;
      } else if (line.startsWith('### ')) {
        return <Text key={index} style={styles.h3}>{line.substring(4)}</Text>;
      } else if (line.startsWith('- ') || line.startsWith('* ')) {
        return (
          <View key={index} style={styles.listItem}>
            <Text style={styles.bullet}>•</Text>
            <Text style={styles.listText}>{line.substring(2)}</Text>
          </View>
        );
      } else if (line.startsWith('|')) {
        // Skip table rows for simplicity - show as text
        return <Text key={index} style={styles.tableText}>{line}</Text>;
      } else if (line.match(/^\d+\.\s/)) {
        const num = line.match(/^(\d+)\.\s/);
        return (
          <View key={index} style={styles.listItem}>
            <Text style={styles.number}>{num?.[1]}.</Text>
            <Text style={styles.listText}>{line.replace(/^\d+\.\s/, '')}</Text>
          </View>
        );
      } else if (line.trim() === '') {
        return <View key={index} style={styles.spacer} />;
      } else {
        // Handle bold text (**text**)
        const parts = line.split(/\*\*(.+?)\*\*/g);
        return (
          <Text key={index} style={styles.paragraph}>
            {parts.map((part, i) => (
              i % 2 === 1 ? (
                <Text key={i} style={styles.bold}>{part}</Text>
              ) : (
                <Text key={i}>{part}</Text>
              )
            ))}
          </Text>
        );
      }
    });
  }, [content]);

  if (loading) {
    return (
      <View style={styles.loadingContainer}>
        <ActivityIndicator size="large" color="#2563EB" />
      </View>
    );
  }

  if (error === 'premium') {
    return (
      <SafeAreaView style={styles.container}>
        <Stack.Screen options={{ title: t('premium_content', language) }} />
        <View style={styles.premiumContainer}>
          <View style={styles.premiumIcon}>
            <Ionicons name="lock-closed" size={48} color="#D97706" />
          </View>
          <Text style={styles.premiumTitle}>{t('premium_required', language)}</Text>
          <Text style={styles.premiumText}>{t('upgrade_to_access', language)}</Text>
          <TouchableOpacity 
            style={styles.upgradeButton}
            onPress={() => router.push('/(tabs)/profile')}
          >
            <Ionicons name="star" size={20} color="#FFFFFF" />
            <Text style={styles.upgradeButtonText}>{t('upgrade_premium', language)}</Text>
          </TouchableOpacity>
        </View>
      </SafeAreaView>
    );
  }

  if (error || !protocol) {
    return (
      <SafeAreaView style={styles.container}>
        <View style={styles.errorContainer}>
          <Ionicons name="alert-circle" size={48} color="#EF4444" />
          <Text style={styles.errorText}>{t('error', language)}</Text>
          <TouchableOpacity style={styles.retryButton} onPress={fetchProtocol}>
            <Text style={styles.retryText}>{t('try_again', language)}</Text>
          </TouchableOpacity>
        </View>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={styles.container}>
      <Stack.Screen options={{ title }} />
      <ScrollView contentContainerStyle={styles.scrollContent}>
        {/* Header Card */}
        <View style={[styles.headerCard, { backgroundColor: protocol.color + '15' }]}>
          <View style={[styles.iconContainer, { backgroundColor: protocol.color }]}>
            <Ionicons name="document-text" size={32} color="#FFFFFF" />
          </View>
          <View style={styles.headerInfo}>
            <Text style={styles.protocolTitle}>{title}</Text>
            <Text style={styles.protocolDescription}>
              {language === 'pt' ? protocol.description_pt : protocol.description}
            </Text>
          </View>
        </View>

        {/* Status Badges */}
        <View style={styles.badgeRow}>
          {isCompleted && (
            <View style={styles.completedBadge}>
              <Ionicons name="checkmark-circle" size={18} color="#16A34A" />
              <Text style={styles.completedText}>{t('completed', language)}</Text>
            </View>
          )}
          {user?.test_scores?.[id!] !== undefined && (
            <View style={styles.scoreBadge}>
              <Ionicons name="trophy" size={18} color="#F59E0B" />
              <Text style={styles.scoreText}>{user.test_scores[id!]}%</Text>
            </View>
          )}
        </View>

        {/* Content */}
        <View style={styles.contentContainer}>
          {renderContent()}
        </View>
      </ScrollView>

      {/* Bottom Action Buttons */}
      <View style={styles.bottomActions}>
        {!isCompleted && (
          <TouchableOpacity
            style={styles.completeButton}
            onPress={handleMarkComplete}
            disabled={marking}
          >
            {marking ? (
              <ActivityIndicator color="#16A34A" />
            ) : (
              <>
                <Ionicons name="checkmark-circle-outline" size={20} color="#16A34A" />
                <Text style={styles.completeButtonText}>{t('mark_complete', language)}</Text>
              </>
            )}
          </TouchableOpacity>
        )}
        <TouchableOpacity style={styles.quizButton} onPress={handleStartQuiz}>
          <Ionicons name="help-circle" size={20} color="#FFFFFF" />
          <Text style={styles.quizButtonText}>{t('take_test', language)}</Text>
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
  loadingContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: '#F8FAFC',
  },
  scrollContent: {
    padding: 20,
    paddingBottom: 120,
  },
  headerCard: {
    flexDirection: 'row',
    alignItems: 'center',
    borderRadius: 16,
    padding: 16,
    marginBottom: 16,
  },
  iconContainer: {
    width: 64,
    height: 64,
    borderRadius: 16,
    justifyContent: 'center',
    alignItems: 'center',
    marginRight: 16,
  },
  headerInfo: {
    flex: 1,
  },
  protocolTitle: {
    fontSize: 20,
    fontWeight: '700',
    color: '#0F172A',
    marginBottom: 4,
  },
  protocolDescription: {
    fontSize: 14,
    color: '#64748B',
  },
  badgeRow: {
    flexDirection: 'row',
    gap: 12,
    marginBottom: 20,
  },
  completedBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#DCFCE7',
    paddingHorizontal: 12,
    paddingVertical: 8,
    borderRadius: 20,
    gap: 6,
  },
  completedText: {
    fontSize: 13,
    fontWeight: '600',
    color: '#16A34A',
  },
  scoreBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#FEF3C7',
    paddingHorizontal: 12,
    paddingVertical: 8,
    borderRadius: 20,
    gap: 6,
  },
  scoreText: {
    fontSize: 13,
    fontWeight: '600',
    color: '#D97706',
  },
  contentContainer: {
    backgroundColor: '#FFFFFF',
    borderRadius: 16,
    padding: 20,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.03,
    shadowRadius: 4,
    elevation: 1,
  },
  h1: {
    fontSize: 22,
    fontWeight: '700',
    color: '#0F172A',
    marginBottom: 16,
    marginTop: 8,
  },
  h2: {
    fontSize: 18,
    fontWeight: '700',
    color: '#1E293B',
    marginBottom: 12,
    marginTop: 20,
  },
  h3: {
    fontSize: 16,
    fontWeight: '600',
    color: '#334155',
    marginBottom: 8,
    marginTop: 16,
  },
  paragraph: {
    fontSize: 15,
    color: '#475569',
    lineHeight: 24,
    marginBottom: 8,
  },
  bold: {
    fontWeight: '700',
    color: '#0F172A',
  },
  listItem: {
    flexDirection: 'row',
    marginBottom: 8,
    paddingRight: 16,
  },
  bullet: {
    fontSize: 15,
    color: '#2563EB',
    marginRight: 8,
    fontWeight: '700',
  },
  number: {
    fontSize: 15,
    color: '#2563EB',
    marginRight: 8,
    fontWeight: '700',
    minWidth: 20,
  },
  listText: {
    flex: 1,
    fontSize: 15,
    color: '#475569',
    lineHeight: 22,
  },
  tableText: {
    fontSize: 13,
    color: '#64748B',
    fontFamily: 'monospace',
    marginBottom: 2,
  },
  spacer: {
    height: 12,
  },
  bottomActions: {
    position: 'absolute',
    bottom: 0,
    left: 0,
    right: 0,
    flexDirection: 'row',
    padding: 20,
    paddingBottom: 34,
    backgroundColor: '#FFFFFF',
    borderTopWidth: 1,
    borderTopColor: '#E2E8F0',
    gap: 12,
  },
  completeButton: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: '#DCFCE7',
    borderRadius: 14,
    padding: 16,
    gap: 8,
  },
  completeButtonText: {
    fontSize: 14,
    fontWeight: '600',
    color: '#16A34A',
  },
  quizButton: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: '#2563EB',
    borderRadius: 14,
    padding: 16,
    gap: 8,
  },
  quizButtonText: {
    fontSize: 14,
    fontWeight: '600',
    color: '#FFFFFF',
  },
  premiumContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    padding: 40,
  },
  premiumIcon: {
    width: 100,
    height: 100,
    borderRadius: 50,
    backgroundColor: '#FEF3C7',
    justifyContent: 'center',
    alignItems: 'center',
    marginBottom: 24,
  },
  premiumTitle: {
    fontSize: 22,
    fontWeight: '700',
    color: '#0F172A',
    marginBottom: 8,
    textAlign: 'center',
  },
  premiumText: {
    fontSize: 15,
    color: '#64748B',
    textAlign: 'center',
    marginBottom: 24,
  },
  upgradeButton: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#2563EB',
    paddingHorizontal: 24,
    paddingVertical: 14,
    borderRadius: 14,
    gap: 8,
  },
  upgradeButtonText: {
    fontSize: 16,
    fontWeight: '600',
    color: '#FFFFFF',
  },
  errorContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    padding: 40,
  },
  errorText: {
    fontSize: 18,
    color: '#EF4444',
    marginTop: 16,
    marginBottom: 24,
  },
  retryButton: {
    backgroundColor: '#2563EB',
    paddingHorizontal: 24,
    paddingVertical: 12,
    borderRadius: 12,
  },
  retryText: {
    fontSize: 15,
    fontWeight: '600',
    color: '#FFFFFF',
  },
});
