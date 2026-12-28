import { useState } from 'react';
import { StatusBar } from 'expo-status-bar';
import {
  ActivityIndicator,
  Pressable,
  SafeAreaView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { getHealthStatus } from './src/services/api';

type HealthState =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'success' }
  | { status: 'error'; message: string };

export default function App() {
  const [healthState, setHealthState] = useState<HealthState>({ status: 'idle' });

  async function checkBackend() {
    setHealthState({ status: 'loading' });

    try {
      await getHealthStatus();
      setHealthState({ status: 'success' });
    } catch (error) {
      setHealthState({
        status: 'error',
        message: error instanceof Error ? error.message : 'Une erreur inconnue est survenue.',
      });
    }
  }

  return (
    <SafeAreaView style={styles.safeArea}>
      <View style={styles.container}>
        <View style={styles.heading}>
          <Text style={styles.eyebrow}>PARKSMART</Text>
          <Text style={styles.title}>Connexion au serveur</Text>
          <Text style={styles.description}>
            Vérifiez que l’application mobile peut joindre l’API ParkSmart.
          </Text>
        </View>

        <View style={styles.card} accessibilityLiveRegion="polite">
          {healthState.status === 'loading' ? (
            <View style={styles.resultRow}>
              <ActivityIndicator color="#167D68" />
              <Text style={styles.resultText}>Vérification en cours…</Text>
            </View>
          ) : healthState.status === 'success' ? (
            <Text style={styles.successText}>Serveur connecté</Text>
          ) : healthState.status === 'error' ? (
            <Text style={styles.errorText}>{healthState.message}</Text>
          ) : (
            <Text style={styles.resultText}>Appuyez pour tester GET /health.</Text>
          )}
        </View>

        <Pressable
          accessibilityRole="button"
          disabled={healthState.status === 'loading'}
          onPress={checkBackend}
          style={({ pressed }) => [
            styles.button,
            pressed && styles.buttonPressed,
            healthState.status === 'loading' && styles.buttonDisabled,
          ]}
        >
          <Text style={styles.buttonText}>
            {healthState.status === 'error' ? 'Réessayer' : 'Tester la connexion'}
          </Text>
        </Pressable>
      </View>
      <StatusBar style="dark" />
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safeArea: {
    flex: 1,
    backgroundColor: '#F3F7F6',
  },
  container: {
    flex: 1,
    justifyContent: 'center',
    paddingHorizontal: 24,
  },
  heading: {
    marginBottom: 28,
  },
  eyebrow: {
    color: '#167D68',
    fontSize: 13,
    fontWeight: '700',
    letterSpacing: 1.5,
    marginBottom: 10,
  },
  title: {
    color: '#172B27',
    fontSize: 28,
    fontWeight: '700',
    marginBottom: 10,
  },
  description: {
    color: '#5B6B67',
    fontSize: 16,
    lineHeight: 23,
  },
  card: {
    backgroundColor: '#FFFFFF',
    borderColor: '#DCE8E4',
    borderRadius: 14,
    borderWidth: 1,
    justifyContent: 'center',
    minHeight: 86,
    padding: 18,
  },
  resultRow: {
    alignItems: 'center',
    flexDirection: 'row',
    gap: 12,
  },
  resultText: {
    color: '#455752',
    fontSize: 15,
  },
  successText: {
    color: '#167D68',
    fontSize: 15,
    fontWeight: '600',
  },
  errorText: {
    color: '#A12B2B',
    fontSize: 15,
    lineHeight: 22,
  },
  button: {
    alignItems: 'center',
    backgroundColor: '#167D68',
    borderRadius: 12,
    marginTop: 18,
    paddingHorizontal: 20,
    paddingVertical: 16,
  },
  buttonPressed: {
    backgroundColor: '#116653',
  },
  buttonDisabled: {
    opacity: 0.65,
  },
  buttonText: {
    color: '#FFFFFF',
    fontSize: 16,
    fontWeight: '700',
  },
});
