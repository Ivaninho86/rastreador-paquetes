import React, { useEffect, useState } from 'react';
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
import { generateQuiz, evaluateQuiz, QuizQuestion, QuizResult, setAuthToken } from '../../utils/api';

export default function QuizScreen() {
  const { protocolId } = useLocalSearchParams<{ protocolId: string }>();
  const router = useRouter();
  const { token, language, refreshUser } = useAuth();
  
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [quizId, setQuizId] = useState<string | null>(null);
  const [questions, setQuestions] = useState<QuizQuestion[]>([]);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [results, setResults] = useState<{
    score: number;
    passed: boolean;
    total: number;
    correct: number;
    details: QuizResult[];
  } | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (token && protocolId) {
      setAuthToken(token);
      loadQuiz();
    }
  }, [token, protocolId]);

  const loadQuiz = async () => {
    try {
      setError(null);
      const data = await generateQuiz(protocolId!, language, 5);
      setQuizId(data.quiz_id);
      setQuestions(data.questions);
    } catch (error: any) {
      console.error('Error generating quiz:', error);
      setError(error.response?.data?.detail || 'Error generating quiz');
    } finally {
      setLoading(false);
    }
  };

  const handleSelectAnswer = (questionId: string, optionIndex: number) => {
    setAnswers((prev) => ({ ...prev, [questionId]: optionIndex }));
  };

  const handleNext = () => {
    if (currentIndex < questions.length - 1) {
      setCurrentIndex(currentIndex + 1);
    }
  };

  const handlePrevious = () => {
    if (currentIndex > 0) {
      setCurrentIndex(currentIndex - 1);
    }
  };

  const handleSubmit = async () => {
    if (Object.keys(answers).length < questions.length) {
      Alert.alert(
        t('error', language),
        language === 'es' ? 'Por favor responde todas las preguntas' : 'Por favor responda todas as perguntas'
      );
      return;
    }

    setSubmitting(true);
    try {
      const answersList = Object.entries(answers).map(([questionId, selectedIndex]) => ({
        question_id: questionId,
        selected_index: selectedIndex,
      }));

      const result = await evaluateQuiz(quizId!, answersList);
      setResults({
        score: result.score_percentage,
        passed: result.passed,
        total: result.total_questions,
        correct: result.correct_answers,
        details: result.results,
      });
      await refreshUser();
    } catch (error) {
      Alert.alert(t('error', language), language === 'es' ? 'Error al evaluar' : 'Erro ao avaliar');
    } finally {
      setSubmitting(false);
    }
  };

  const handleRetry = () => {
    setLoading(true);
    setQuizId(null);
    setQuestions([]);
    setCurrentIndex(0);
    setAnswers({});
    setResults(null);
    loadQuiz();
  };

  if (loading) {
    return (
      <SafeAreaView style={styles.container}>
        <Stack.Screen options={{ title: t('quiz', language) }} />
        <View style={styles.loadingContainer}>
          <View style={styles.loadingIcon}>
            <Ionicons name="sparkles" size={40} color="#2563EB" />
          </View>
          <Text style={styles.loadingTitle}>{t('generating_quiz', language)}</Text>
          <ActivityIndicator size="large" color="#2563EB" style={{ marginTop: 20 }} />
        </View>
      </SafeAreaView>
    );
  }

  if (error) {
    return (
      <SafeAreaView style={styles.container}>
        <Stack.Screen options={{ title: t('quiz', language) }} />
        <View style={styles.errorContainer}>
          <Ionicons name="alert-circle" size={48} color="#EF4444" />
          <Text style={styles.errorText}>{error}</Text>
          <TouchableOpacity style={styles.retryButton} onPress={loadQuiz}>
            <Text style={styles.retryText}>{t('try_again', language)}</Text>
          </TouchableOpacity>
        </View>
      </SafeAreaView>
    );
  }

  if (results) {
    return (
      <SafeAreaView style={styles.container}>
        <Stack.Screen options={{ title: t('your_score', language) }} />
        <ScrollView contentContainerStyle={styles.resultsContainer}>
          {/* Score Circle */}
          <View style={[styles.scoreCircle, { borderColor: results.passed ? '#16A34A' : '#EF4444' }]}>
            <Text style={[styles.scoreNumber, { color: results.passed ? '#16A34A' : '#EF4444' }]}>
              {results.score}%
            </Text>
            <Text style={styles.scoreLabel}>
              {results.passed ? t('passed', language) : t('failed', language)}
            </Text>
          </View>

          {/* Stats */}
          <View style={styles.statsRow}>
            <View style={styles.statItem}>
              <Ionicons name="checkmark-circle" size={24} color="#16A34A" />
              <Text style={styles.statValue}>{results.correct}</Text>
              <Text style={styles.statLabel}>
                {language === 'es' ? 'Correctas' : 'Corretas'}
              </Text>
            </View>
            <View style={styles.statItem}>
              <Ionicons name="close-circle" size={24} color="#EF4444" />
              <Text style={styles.statValue}>{results.total - results.correct}</Text>
              <Text style={styles.statLabel}>
                {language === 'es' ? 'Incorrectas' : 'Incorretas'}
              </Text>
            </View>
          </View>

          {/* Results Details */}
          <View style={styles.detailsContainer}>
            <Text style={styles.detailsTitle}>
              {language === 'es' ? 'Detalle de Respuestas' : 'Detalhe das Respostas'}
            </Text>
            {results.details.map((detail, index) => (
              <View key={detail.question_id} style={styles.resultCard}>
                <View style={styles.resultHeader}>
                  <View style={[
                    styles.resultIcon,
                    { backgroundColor: detail.is_correct ? '#DCFCE7' : '#FEE2E2' }
                  ]}>
                    <Ionicons 
                      name={detail.is_correct ? 'checkmark' : 'close'} 
                      size={16} 
                      color={detail.is_correct ? '#16A34A' : '#EF4444'} 
                    />
                  </View>
                  <Text style={styles.resultQuestion} numberOfLines={2}>
                    {index + 1}. {detail.question}
                  </Text>
                </View>
                {!detail.is_correct && (
                  <View style={styles.correctAnswerBox}>
                    <Text style={styles.correctAnswerLabel}>
                      {language === 'es' ? 'Respuesta correcta:' : 'Resposta correta:'}
                    </Text>
                    <Text style={styles.correctAnswerText}>
                      {detail.options[detail.correct_index]}
                    </Text>
                  </View>
                )}
              </View>
            ))}
          </View>

          {/* Action Buttons */}
          <View style={styles.actionButtons}>
            <TouchableOpacity style={styles.retryQuizButton} onPress={handleRetry}>
              <Ionicons name="refresh" size={20} color="#2563EB" />
              <Text style={styles.retryQuizText}>{t('retry_quiz', language)}</Text>
            </TouchableOpacity>
            <TouchableOpacity 
              style={styles.backButton} 
              onPress={() => router.push(`/protocol/${protocolId}`)}
            >
              <Ionicons name="arrow-back" size={20} color="#FFFFFF" />
              <Text style={styles.backButtonText}>{t('back_to_protocol', language)}</Text>
            </TouchableOpacity>
          </View>
        </ScrollView>
      </SafeAreaView>
    );
  }

  const currentQuestion = questions[currentIndex];
  const selectedAnswer = answers[currentQuestion?.id];
  const allAnswered = Object.keys(answers).length === questions.length;

  return (
    <SafeAreaView style={styles.container}>
      <Stack.Screen options={{ title: t('quiz', language) }} />
      
      {/* Progress Bar */}
      <View style={styles.progressContainer}>
        <View style={styles.progressBar}>
          <View 
            style={[
              styles.progressFill, 
              { width: `${((currentIndex + 1) / questions.length) * 100}%` }
            ]} 
          />
        </View>
        <Text style={styles.progressText}>
          {t('question', language)} {currentIndex + 1} {t('of', language)} {questions.length}
        </Text>
      </View>

      {/* Question */}
      <ScrollView contentContainerStyle={styles.questionContainer}>
        <Text style={styles.questionText}>{currentQuestion?.question}</Text>

        {/* Options */}
        <View style={styles.optionsContainer}>
          {currentQuestion?.options.map((option, index) => (
            <TouchableOpacity
              key={index}
              style={[
                styles.optionButton,
                selectedAnswer === index && styles.optionButtonSelected,
              ]}
              onPress={() => handleSelectAnswer(currentQuestion.id, index)}
            >
              <View style={[
                styles.optionCircle,
                selectedAnswer === index && styles.optionCircleSelected,
              ]}>
                <Text style={[
                  styles.optionLetter,
                  selectedAnswer === index && styles.optionLetterSelected,
                ]}>
                  {String.fromCharCode(65 + index)}
                </Text>
              </View>
              <Text style={[
                styles.optionText,
                selectedAnswer === index && styles.optionTextSelected,
              ]}>
                {option}
              </Text>
            </TouchableOpacity>
          ))}
        </View>
      </ScrollView>

      {/* Navigation Buttons */}
      <View style={styles.navigationButtons}>
        <TouchableOpacity
          style={[styles.navButton, currentIndex === 0 && styles.navButtonDisabled]}
          onPress={handlePrevious}
          disabled={currentIndex === 0}
        >
          <Ionicons name="chevron-back" size={24} color={currentIndex === 0 ? '#CBD5E1' : '#2563EB'} />
        </TouchableOpacity>

        {currentIndex < questions.length - 1 ? (
          <TouchableOpacity
            style={[styles.navButton, styles.navButtonPrimary]}
            onPress={handleNext}
          >
            <Ionicons name="chevron-forward" size={24} color="#FFFFFF" />
          </TouchableOpacity>
        ) : (
          <TouchableOpacity
            style={[styles.submitButton, !allAnswered && styles.submitButtonDisabled]}
            onPress={handleSubmit}
            disabled={submitting || !allAnswered}
          >
            {submitting ? (
              <ActivityIndicator color="#FFFFFF" />
            ) : (
              <>
                <Text style={styles.submitButtonText}>{t('submit_answers', language)}</Text>
                <Ionicons name="checkmark-circle" size={20} color="#FFFFFF" />
              </>
            )}
          </TouchableOpacity>
        )}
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
    padding: 40,
  },
  loadingIcon: {
    width: 80,
    height: 80,
    borderRadius: 40,
    backgroundColor: '#EFF6FF',
    justifyContent: 'center',
    alignItems: 'center',
    marginBottom: 20,
  },
  loadingTitle: {
    fontSize: 18,
    fontWeight: '600',
    color: '#0F172A',
    textAlign: 'center',
  },
  errorContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    padding: 40,
  },
  errorText: {
    fontSize: 16,
    color: '#EF4444',
    marginTop: 16,
    marginBottom: 24,
    textAlign: 'center',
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
  progressContainer: {
    padding: 20,
    paddingBottom: 10,
  },
  progressBar: {
    height: 6,
    backgroundColor: '#E2E8F0',
    borderRadius: 3,
    overflow: 'hidden',
    marginBottom: 8,
  },
  progressFill: {
    height: '100%',
    backgroundColor: '#2563EB',
    borderRadius: 3,
  },
  progressText: {
    fontSize: 13,
    color: '#64748B',
    fontWeight: '500',
  },
  questionContainer: {
    padding: 20,
    paddingBottom: 120,
  },
  questionText: {
    fontSize: 20,
    fontWeight: '600',
    color: '#0F172A',
    lineHeight: 28,
    marginBottom: 24,
  },
  optionsContainer: {
    gap: 12,
  },
  optionButton: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#FFFFFF',
    borderRadius: 14,
    padding: 16,
    borderWidth: 2,
    borderColor: '#E2E8F0',
  },
  optionButtonSelected: {
    backgroundColor: '#EFF6FF',
    borderColor: '#2563EB',
  },
  optionCircle: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: '#F1F5F9',
    justifyContent: 'center',
    alignItems: 'center',
    marginRight: 14,
  },
  optionCircleSelected: {
    backgroundColor: '#2563EB',
  },
  optionLetter: {
    fontSize: 15,
    fontWeight: '700',
    color: '#64748B',
  },
  optionLetterSelected: {
    color: '#FFFFFF',
  },
  optionText: {
    flex: 1,
    fontSize: 15,
    color: '#334155',
    lineHeight: 22,
  },
  optionTextSelected: {
    color: '#0F172A',
    fontWeight: '500',
  },
  navigationButtons: {
    position: 'absolute',
    bottom: 0,
    left: 0,
    right: 0,
    flexDirection: 'row',
    justifyContent: 'space-between',
    padding: 20,
    paddingBottom: 34,
    backgroundColor: '#FFFFFF',
    borderTopWidth: 1,
    borderTopColor: '#E2E8F0',
  },
  navButton: {
    width: 56,
    height: 56,
    borderRadius: 28,
    backgroundColor: '#F1F5F9',
    justifyContent: 'center',
    alignItems: 'center',
  },
  navButtonDisabled: {
    backgroundColor: '#F8FAFC',
  },
  navButtonPrimary: {
    backgroundColor: '#2563EB',
  },
  submitButton: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: '#16A34A',
    borderRadius: 14,
    padding: 16,
    marginLeft: 12,
    gap: 8,
  },
  submitButtonDisabled: {
    backgroundColor: '#94A3B8',
  },
  submitButtonText: {
    fontSize: 16,
    fontWeight: '600',
    color: '#FFFFFF',
  },
  // Results styles
  resultsContainer: {
    padding: 20,
    paddingBottom: 40,
  },
  scoreCircle: {
    width: 160,
    height: 160,
    borderRadius: 80,
    borderWidth: 8,
    justifyContent: 'center',
    alignItems: 'center',
    alignSelf: 'center',
    marginVertical: 24,
    backgroundColor: '#FFFFFF',
  },
  scoreNumber: {
    fontSize: 48,
    fontWeight: '800',
  },
  scoreLabel: {
    fontSize: 16,
    fontWeight: '600',
    color: '#64748B',
    marginTop: 4,
  },
  statsRow: {
    flexDirection: 'row',
    justifyContent: 'center',
    gap: 40,
    marginBottom: 32,
  },
  statItem: {
    alignItems: 'center',
  },
  statValue: {
    fontSize: 24,
    fontWeight: '700',
    color: '#0F172A',
    marginTop: 8,
  },
  statLabel: {
    fontSize: 13,
    color: '#64748B',
    marginTop: 4,
  },
  detailsContainer: {
    marginBottom: 24,
  },
  detailsTitle: {
    fontSize: 18,
    fontWeight: '700',
    color: '#0F172A',
    marginBottom: 16,
  },
  resultCard: {
    backgroundColor: '#FFFFFF',
    borderRadius: 14,
    padding: 16,
    marginBottom: 12,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.03,
    shadowRadius: 4,
    elevation: 1,
  },
  resultHeader: {
    flexDirection: 'row',
    alignItems: 'flex-start',
  },
  resultIcon: {
    width: 28,
    height: 28,
    borderRadius: 14,
    justifyContent: 'center',
    alignItems: 'center',
    marginRight: 12,
    marginTop: 2,
  },
  resultQuestion: {
    flex: 1,
    fontSize: 14,
    color: '#334155',
    lineHeight: 20,
  },
  correctAnswerBox: {
    backgroundColor: '#F0FDF4',
    borderRadius: 10,
    padding: 12,
    marginTop: 12,
  },
  correctAnswerLabel: {
    fontSize: 12,
    fontWeight: '600',
    color: '#16A34A',
    marginBottom: 4,
  },
  correctAnswerText: {
    fontSize: 14,
    color: '#166534',
    lineHeight: 20,
  },
  actionButtons: {
    gap: 12,
  },
  retryQuizButton: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: '#EFF6FF',
    borderRadius: 14,
    padding: 16,
    gap: 8,
  },
  retryQuizText: {
    fontSize: 16,
    fontWeight: '600',
    color: '#2563EB',
  },
  backButton: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: '#2563EB',
    borderRadius: 14,
    padding: 16,
    gap: 8,
  },
  backButtonText: {
    fontSize: 16,
    fontWeight: '600',
    color: '#FFFFFF',
  },
});
