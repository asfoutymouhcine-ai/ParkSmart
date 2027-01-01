import { useState } from 'react';
import {
  Alert,
  KeyboardAvoidingView,
  Platform,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';

import AuthInput from '../components/AuthInput';
import AuthButton from '../components/AuthButton';
import { register } from '../services/authService';

type RegisterScreenProps = {
  onGoToLogin?: () => void;
};

export default function RegisterScreen({
  onGoToLogin,
}: RegisterScreenProps) {

  const [nom, setNom] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function handleRegister() {
    setError('');

    if (!nom.trim() || !email.trim() || !password || !confirmPassword) {
      setError('Veuillez remplir tous les champs.');
      return;
    }

    if (nom.trim().length < 2) {
      setError('Le nom doit contenir au moins 2 caractères.');
      return;
    }

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setError('Adresse email invalide.');
      return;
    }

    if (password.length < 8) {
      setError('Le mot de passe doit contenir au moins 8 caractères.');
      return;
    }

    if (password !== confirmPassword) {
      setError('Les mots de passe ne correspondent pas.');
      return;
    }

    try {
      setLoading(true);

      await register({
        nom: nom.trim(),
        email: email.trim().toLowerCase(),
        password,
      });

      setNom('');
      setEmail('');
      setPassword('');
      setConfirmPassword('');

      Alert.alert(
        'Inscription réussie',
        'Votre compte a été créé avec succès.',
        [
          {
            text: 'OK',
            onPress: () => onGoToLogin?.(),
          },
        ]
      );

    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Une erreur est survenue.'
      );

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

        <Text style={styles.title}>Créer un compte</Text>

        <Text style={styles.subtitle}>
          Trouvez et réservez votre place de parking facilement.
        </Text>

        <View style={styles.form}>
          <AuthInput
            label="Nom complet"
            placeholder="Votre nom complet"
            value={nom}
            onChangeText={setNom}
          />

          <AuthInput
            label="Adresse email"
            placeholder="exemple@gmail.com"
            value={email}
            onChangeText={setEmail}
            keyboardType="email-address"
          />

          <AuthInput
            label="Mot de passe"
            placeholder="8 caractères minimum"
            value={password}
            onChangeText={setPassword}
            secureTextEntry
          />

          <AuthInput
            label="Confirmer le mot de passe"
            placeholder="Confirmez votre mot de passe"
            value={confirmPassword}
            onChangeText={setConfirmPassword}
            secureTextEntry
          />

          {error ? (
            <Text style={styles.error}>{error}</Text>
          ) : null}

          <AuthButton
            title="Créer mon compte"
            onPress={handleRegister}
            loading={loading}
          />

          {onGoToLogin && (
            <View style={styles.footer}>
              <Text style={styles.footerText}>
                Déjà un compte ?{' '}
              </Text>

              <Text
                style={styles.link}
                onPress={onGoToLogin}
                accessibilityRole="button"
              >
                Se connecter
              </Text>
            </View>
          )}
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
    width: 65,
    height: 65,
    backgroundColor: '#167D68',
    borderRadius: 18,
    justifyContent: 'center',
    alignItems: 'center',
    alignSelf: 'center',
    marginBottom: 10,
  },

  logoText: {
    color: '#FFFFFF',
    fontSize: 38,
    fontWeight: '800',
  },

  brand: {
    textAlign: 'center',
    fontSize: 24,
    fontWeight: '800',
    color: '#167D68',
    marginBottom: 28,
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
    marginBottom: 25,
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