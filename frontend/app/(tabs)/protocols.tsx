import React, { useEffect, useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  SafeAreaView,
  ScrollView,
  TouchableOpacity,
  ActivityIndicator,
  TextInput,
  RefreshControl,
} from 'react-native';
import { useRouter } from 'expo-router';
import { Ionicons } from '@expo/vector-icons';
import { useAuth } from '../../context/AuthContext';
import { t } from '../../utils/translations';
import { getProtocols, Protocol, setAuthToken } from '../../utils/api';

const CATEGORIES = [
  { id: 'all', label_es: 'Todos', label_pt: 'Todos' },
  { id: 'resuscitation', label_es: 'Resucitación', label_pt: 'Ressuscitação' },
  { id: 'triage', label_es: 'Triaje', label_pt: 'Triagem' },
  { id: 'critical_care', label_es: 'Cuidados Críticos', label_pt: 'Cuidados Críticos' },
  { id: 'neurology', label_es: 'Neurología', label_pt: 'Neurologia' },
  { id: 'trauma', label_es: 'Trauma', label_pt: 'Trauma' },
  { id: 'cardiology', label_es: 'Cardiología', label_pt: 'Cardiologia' },
  { id: 'airway', label_es: 'Vía Aérea', label_pt: 'Via Aérea' },
];

export default function ProtocolsScreen() {
  const router = useRouter();
  const { user, token, language } = useAuth();
  const [protocols, setProtocols] = useState<Protocol[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedCategory, setSelectedCategory] = useState('all');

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

  const filteredProtocols = protocols.filter((protocol) => {
    const title = language === 'pt' ? protocol.title_pt : protocol.title;
    const description = language === 'pt' ? protocol.description_pt : protocol.description;
    const matchesSearch = title.toLowerCase().includes(searchQuery.toLowerCase()) ||
                          description.toLowerCase().includes(searchQuery.toLowerCase());
    const matchesCategory = selectedCategory === 'all' || protocol.category === selectedCategory;
    return matchesSearch && matchesCategory;
  });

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

  const isCompleted = (protocolId: string) => {
    return user?.completed_protocols?.includes(protocolId) || false;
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
      {/* Header */}
      <View style={styles.header}>
        <Text style={styles.headerTitle}>{t('all_protocols', language)}</Text>
      </View>

      {/* Search Bar */}
      <View style={styles.searchContainer}>
        <Ionicons name="search" size={20} color="#94A3B8" style={styles.searchIcon} />
        <TextInput
          style={styles.searchInput}
          placeholder={t('search_protocols', language)}
          placeholderTextColor="#94A3B8"
          value={searchQuery}
          onChangeText={setSearchQuery}
        />
        {searchQuery.length > 0 && (
          <TouchableOpacity onPress={() => setSearchQuery('')}>
            <Ionicons name="close-circle" size={20} color="#94A3B8" />
          </TouchableOpacity>
        )}
      </View>

      {/* Category Filter */}
      <ScrollView
        horizontal
        showsHorizontalScrollIndicator={false}
        contentContainerStyle={styles.categoriesContainer}
      >
        {CATEGORIES.map((category) => (
          <TouchableOpacity
            key={category.id}
            style={[
              styles.categoryChip,
              selectedCategory === category.id && styles.categoryChipActive,
            ]}
            onPress={() => setSelectedCategory(category.id)}
          >
            <Text
              style={[
                styles.categoryChipText,
                selectedCategory === category.id && styles.categoryChipTextActive,
              ]}
            >
              {language === 'pt' ? category.label_pt : category.label_es}
            </Text>
          </TouchableOpacity>
        ))}
      </ScrollView>

      {/* Protocols List */}
      <ScrollView
        contentContainerStyle={styles.protocolsList}
        refreshControl={
          <RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor="#2563EB" />
        }
      >
        {filteredProtocols.map((protocol) => (
          <TouchableOpacity
            key={protocol.id}
            style={styles.protocolCard}
            onPress={() => router.push(`/protocol/${protocol.id}`)}
          >
            <View style={[styles.protocolIcon, { backgroundColor: protocol.color + '20' }]}>
              <Ionicons name={getCategoryIcon(protocol.category) as any} size={28} color={protocol.color} />
            </View>
            <View style={styles.protocolContent}>
              <View style={styles.protocolHeader}>
                <Text style={styles.protocolTitle} numberOfLines={1}>
                  {language === 'pt' ? protocol.title_pt : protocol.title}
                </Text>
                {protocol.is_premium_only && !user?.is_premium && (
                  <View style={styles.premiumTag}>
                    <Ionicons name="lock-closed" size={12} color="#D97706" />
                    <Text style={styles.premiumTagText}>PRO</Text>
                  </View>
                )}
              </View>
              <Text style={styles.protocolDescription} numberOfLines={2}>
                {language === 'pt' ? protocol.description_pt : protocol.description}
              </Text>
              <View style={styles.protocolFooter}>
                {isCompleted(protocol.id) && (
                  <View style={styles.completedBadge}>
                    <Ionicons name="checkmark-circle" size={14} color="#16A34A" />
                    <Text style={styles.completedText}>{t('completed', language)}</Text>
                  </View>
                )}
                {user?.test_scores?.[protocol.id] !== undefined && (
                  <View style={styles.scoreBadge}>
                    <Ionicons name="trophy" size={14} color="#F59E0B" />
                    <Text style={styles.scoreText}>{user.test_scores[protocol.id]}%</Text>
                  </View>
                )}
              </View>
            </View>
            <Ionicons name="chevron-forward" size={20} color="#CBD5E1" />
          </TouchableOpacity>
        ))}

        {filteredProtocols.length === 0 && (
          <View style={styles.emptyState}>
            <Ionicons name="search" size={48} color="#CBD5E1" />
            <Text style={styles.emptyText}>
              {language === 'es' ? 'No se encontraron protocolos' : 'Nenhum protocolo encontrado'}
            </Text>
          </View>
        )}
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
  header: {
    paddingHorizontal: 20,
    paddingTop: 16,
    paddingBottom: 8,
  },
  headerTitle: {
    fontSize: 28,
    fontWeight: '700',
    color: '#0F172A',
  },
  searchContainer: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#FFFFFF',
    marginHorizontal: 20,
    marginVertical: 12,
    paddingHorizontal: 16,
    height: 50,
    borderRadius: 14,
    borderWidth: 1,
    borderColor: '#E2E8F0',
  },
  searchIcon: {
    marginRight: 12,
  },
  searchInput: {
    flex: 1,
    fontSize: 16,
    color: '#0F172A',
  },
  categoriesContainer: {
    paddingHorizontal: 20,
    paddingBottom: 16,
    gap: 8,
  },
  categoryChip: {
    paddingHorizontal: 16,
    paddingVertical: 10,
    borderRadius: 20,
    backgroundColor: '#FFFFFF',
    marginRight: 8,
    borderWidth: 1,
    borderColor: '#E2E8F0',
  },
  categoryChipActive: {
    backgroundColor: '#2563EB',
    borderColor: '#2563EB',
  },
  categoryChipText: {
    fontSize: 14,
    fontWeight: '500',
    color: '#64748B',
  },
  categoryChipTextActive: {
    color: '#FFFFFF',
  },
  protocolsList: {
    padding: 20,
    paddingTop: 0,
    paddingBottom: 100,
  },
  protocolCard: {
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
    width: 56,
    height: 56,
    borderRadius: 14,
    justifyContent: 'center',
    alignItems: 'center',
    marginRight: 14,
  },
  protocolContent: {
    flex: 1,
  },
  protocolHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    marginBottom: 4,
  },
  protocolTitle: {
    flex: 1,
    fontSize: 16,
    fontWeight: '600',
    color: '#0F172A',
  },
  premiumTag: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#FEF3C7',
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: 8,
    gap: 4,
  },
  premiumTagText: {
    fontSize: 10,
    fontWeight: '700',
    color: '#D97706',
  },
  protocolDescription: {
    fontSize: 13,
    color: '#64748B',
    lineHeight: 18,
  },
  protocolFooter: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    marginTop: 8,
  },
  completedBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
  },
  completedText: {
    fontSize: 12,
    color: '#16A34A',
    fontWeight: '500',
  },
  scoreBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
  },
  scoreText: {
    fontSize: 12,
    color: '#F59E0B',
    fontWeight: '600',
  },
  emptyState: {
    alignItems: 'center',
    paddingTop: 60,
  },
  emptyText: {
    marginTop: 16,
    fontSize: 16,
    color: '#94A3B8',
  },
});
