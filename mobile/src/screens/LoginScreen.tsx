import { useState } from 'react';
import {
  KeyboardAvoidingView,
  Platform,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';

import AuthInput from '../components/AuthInput';
import AuthButton from '../components/AuthButton';
import { login } from '../services/authService';
import type { LoginResponse } from '../types/auth';

type LoginScreenProps = {
  onGoToRegister: () => void;
  onLoginSuccess: (data: LoginResponse) => Promise<void>;
};

export default function LoginScreen({
  onGoToRegister,
  onLoginSuccess,
}: LoginScreenProps) {

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function handleLogin() {
    setError('');

    if (!email.trim() || !password) {
      setError('Veuillez remplir tous les champs.');
      return;
    }

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setError('Adresse email invalide.');
      return;
    }

    try {
      setLoading(true);

      const response = await login({
        email: email.trim().toLowerCase(),
        password,
      });

      await onLoginSuccess(response);

    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Connexion impossible.'
      );

      setPassword('');

    } finally {
      setLoading(false);
    }
  }

  return (
    <KeyboardAvoidingView
      style={styles.container}
      behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
    >
      <ScrollView
        contentContainerStyle={styles.content}
        keyboardShouldPersistTaps="handled"
        showsVerticalScrollIndicator={false}
      >
        <View style={styles.logo}>
          <Text style={styles.logoText}>P</Text>
        </View>

        <Text style={styles.brand}>ParkSmart</Text>

        <Text style={styles.title}>Bon retour !</Text>

        <Text style={styles.subtitle}>
          Connectez-vous pour réserver votre place de parking.
        </Text>

        <View style={styles.form}>

          <AuthInput
            label="Adresse email"
            placeholder="exemple@gmail.com"
            value={email}
            onChangeText={setEmail}
            keyboardType="email-address"
          />

          <AuthInput
            label="Mot de passe"
            placeholder="Votre mot de passe"
            value={password}
            onChangeText={setPassword}
            secureTextEntry
          />

          {error ? (
            <Text style={styles.error}>{error}</Text>
          ) : null}

          <AuthButton
            title="Se connecter"
            onPress={handleLogin}
            loading={loading}
          />

          <View style={styles.footer}>
            <Text style={styles.footerText}>
              Pas encore de compte ?{' '}
            </Text>

            <Text
              style={styles.link}
              onPress={onGoToRegister}
              accessibilityRole="button"
            >
              S’inscrire
            </Text>
          </View>

        </View>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#F3F7F6',
  },

  content: {
    flexGrow: 1,
    justifyContent: 'center',
    paddingHorizontal: 24,
    paddingTop: 60,
    paddingBottom: 40,
  },

  logo: {
    width: 75,
    height: 75,
    backgroundColor: '#167D68',
    borderRadius: 20,
    justifyContent: 'center',
    alignItems: 'center',
    alignSelf: 'center',
    marginBottom: 12,
  },

  logoText: {
    color: '#FFFFFF',
    fontSize: 42,
    fontWeight: '800',
  },

  brand: {
    textAlign: 'center',
    fontSize: 26,
    fontWeight: '800',
    color: '#167D68',
    marginBottom: 40,
  },

  title: {
    fontSize: 28,
    fontWeight: '700',
    color: '#172B27',
    marginBottom: 8,
  },

  subtitle: {
    fontSize: 15,
    color: '#64748B',
    lineHeight: 22,
    marginBottom: 28,
  },

  form: {
    width: '100%',
  },

  error: {
    color: '#DC2626',
    backgroundColor: '#FEE2E2',
    padding: 12,
    borderRadius: 10,
    marginBottom: 10,
    fontSize: 14,
  },

  footer: {
    flexDirection: 'row',
    justifyContent: 'center',
    marginTop: 24,
    flexWrap: 'wrap',
  },

  footerText: {
    color: '#64748B',
    fontSize: 15,
  },

  link: {
    color: '#167D68',
    fontWeight: '700',
    fontSize: 15,
  },
});