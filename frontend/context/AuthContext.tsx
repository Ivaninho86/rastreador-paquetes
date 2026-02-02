import React, { createContext, useContext, useState, useEffect, ReactNode } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import axios from 'axios';
import Constants from 'expo-constants';

const API_URL = Constants.expoConfig?.extra?.EXPO_PUBLIC_BACKEND_URL || 
                process.env.EXPO_PUBLIC_BACKEND_URL || 
                'https://onboarding-lang.preview.emergentagent.com';

interface User {
  id: string;
  email: string;
  name: string;
  language: string;
  is_premium: boolean;
  created_at: string;
  completed_protocols: string[];
  test_scores: Record<string, number>;
}

interface AuthContextType {
  user: User | null;
  token: string | null;
  isLoading: boolean;
  isInitialized: boolean;
  language: string;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, name: string, language: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
  setLanguage: (lang: string) => Promise<void>;
  updatePremiumStatus: (isPremium: boolean) => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isInitialized, setIsInitialized] = useState(false);
  const [language, setLanguageState] = useState('es');

  useEffect(() => {
    loadStoredAuth();
  }, []);

  const loadStoredAuth = async () => {
    try {
      const [storedToken, storedLang] = await Promise.all([
        AsyncStorage.getItem('auth-token'),
        AsyncStorage.getItem('user-language')
      ]);
      
      if (storedLang) {
        setLanguageState(storedLang);
      }

      if (storedToken) {
        setToken(storedToken);
        // Validate token by fetching user
        try {
          const response = await axios.get(`${API_URL}/api/auth/me`, {
            headers: { Authorization: `Bearer ${storedToken}` }
          });
          setUser(response.data);
          if (response.data.language) {
            setLanguageState(response.data.language);
          }
        } catch (error) {
          // Token invalid, clear it
          await AsyncStorage.removeItem('auth-token');
          setToken(null);
        }
      }
    } catch (error) {
      console.error('Error loading auth:', error);
    } finally {
      setIsInitialized(true);
    }
  };

  const login = async (email: string, password: string) => {
    setIsLoading(true);
    try {
      const response = await axios.post(`${API_URL}/api/auth/login`, {
        email,
        password
      });
      
      const { access_token, user: userData } = response.data;
      
      await AsyncStorage.setItem('auth-token', access_token);
      setToken(access_token);
      setUser(userData);
      if (userData.language) {
        setLanguageState(userData.language);
        await AsyncStorage.setItem('user-language', userData.language);
      }
    } catch (error: any) {
      const message = error.response?.data?.detail || 'Login failed';
      throw new Error(message);
    } finally {
      setIsLoading(false);
    }
  };

  const register = async (email: string, password: string, name: string, lang: string) => {
    setIsLoading(true);
    try {
      const response = await axios.post(`${API_URL}/api/auth/register`, {
        email,
        password,
        name,
        language: lang
      });
      
      const { access_token, user: userData } = response.data;
      
      await AsyncStorage.setItem('auth-token', access_token);
      await AsyncStorage.setItem('user-language', lang);
      setToken(access_token);
      setUser(userData);
      setLanguageState(lang);
    } catch (error: any) {
      const message = error.response?.data?.detail || 'Registration failed';
      throw new Error(message);
    } finally {
      setIsLoading(false);
    }
  };

  const logout = async () => {
    await AsyncStorage.removeItem('auth-token');
    setToken(null);
    setUser(null);
  };

  const refreshUser = async () => {
    if (!token) return;
    try {
      const response = await axios.get(`${API_URL}/api/auth/me`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setUser(response.data);
    } catch (error) {
      console.error('Error refreshing user:', error);
    }
  };

  const setLanguage = async (lang: string) => {
    setLanguageState(lang);
    await AsyncStorage.setItem('user-language', lang);
  };

  const updatePremiumStatus = (isPremium: boolean) => {
    if (user) {
      setUser({ ...user, is_premium: isPremium });
    }
  };

  return (
    <AuthContext.Provider value={{
      user,
      token,
      isLoading,
      isInitialized,
      language,
      login,
      register,
      logout,
      refreshUser,
      setLanguage,
      updatePremiumStatus
    }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}
