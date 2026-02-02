import axios from 'axios';
import Constants from 'expo-constants';

const API_URL = Constants.expoConfig?.extra?.EXPO_PUBLIC_BACKEND_URL || 
                process.env.EXPO_PUBLIC_BACKEND_URL || 
                'https://onboarding-lang.preview.emergentagent.com';

export interface Protocol {
  id: string;
  title: string;
  title_pt: string;
  description: string;
  description_pt: string;
  category: string;
  content: string;
  content_pt: string;
  is_premium_only: boolean;
  icon: string;
  color: string;
}

export interface QuizQuestion {
  id: string;
  question: string;
  options: string[];
}

export interface QuizResult {
  question_id: string;
  question: string;
  selected_index: number;
  correct_index: number;
  is_correct: boolean;
  options: string[];
}

export const apiClient = axios.create({
  baseURL: API_URL,
  timeout: 30000,
});

export function setAuthToken(token: string | null) {
  if (token) {
    apiClient.defaults.headers.common['Authorization'] = `Bearer ${token}`;
  } else {
    delete apiClient.defaults.headers.common['Authorization'];
  }
}

// Protocols API
export async function getProtocols(): Promise<Protocol[]> {
  const response = await apiClient.get('/api/protocols');
  return response.data;
}

export async function getProtocol(id: string): Promise<Protocol> {
  const response = await apiClient.get(`/api/protocols/${id}`);
  return response.data;
}

export async function markProtocolComplete(id: string): Promise<void> {
  await apiClient.post(`/api/protocols/${id}/complete`);
}

// Quiz API
export async function generateQuiz(protocolId: string, language: string, numQuestions: number = 5): Promise<{
  quiz_id: string;
  questions: QuizQuestion[];
}> {
  const response = await apiClient.post('/api/quiz/generate', {
    protocol_id: protocolId,
    language,
    num_questions: numQuestions
  });
  return response.data;
}

export async function evaluateQuiz(quizId: string, answers: { question_id: string; selected_index: number }[]): Promise<{
  quiz_id: string;
  total_questions: number;
  correct_answers: number;
  score_percentage: number;
  passed: boolean;
  results: QuizResult[];
}> {
  const response = await apiClient.post('/api/quiz/evaluate', {
    quiz_id: quizId,
    answers
  });
  return response.data;
}

// Subscription API
export async function updateSubscription(action: 'upgrade' | 'downgrade'): Promise<{ is_premium: boolean }> {
  const response = await apiClient.post('/api/subscription/update', { action });
  return response.data;
}
