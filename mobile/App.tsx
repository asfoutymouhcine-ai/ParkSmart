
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
import MapScreen from './src/screens/MapScreen';

type HealthState =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'success' }
  | { status: 'error'; message: string };

export default function App() {
  const [healthState, setHealthState] = useState<HealthState>({
    status: 'idle',
  });
  const [showMap, setShowMap] = useState(false);

  async function checkBackend() {
    setHealthState({ status: 'loading' });

    try {
      await getHealthStatus();
      setHealthState({ status: 'success' });
    } catch (error) {
      setHealthState({
        status: 'error',
        message:
          error instanceof Error
            ? error.message
            : 'Une erreur inconnue est survenue.',
      });
    }
  }

  if (showMap) {
    return (
      <>
        <MapScreen />
        <Pressable
          style={styles.backButton}
          onPress={() => setShowMap(false)}
        >
          <Text style={styles.backButtonText}>Retour</Text>
        </Pressable>
        <StatusBar style="dark" />
      </>
    );
  }

  return (
    <SafeAreaView style={styles.safeArea}>
      <View style={styles.container}>
        <View style={styles.heading}>
          <Text style={styles.eyebrow}>PARKSMART</Text>
          <Text style={styles.title}>Connexion au serveur</Text>
          <Text style={styles.description}>
            Vérifiez que l'application mobile peut joindre l'API ParkSmart.
          </Text>
        </View>

        <View style={styles.card} accessibilityLiveRegion="polite">
          {healthState.status === 'loading' ? (
            <View style={styles.resultRow}>
              <ActivityIndicator color="#167D68" />
              <Text style={styles.resultText}>Vérification en cours...</Text>
            </View>
          ) : healthState.status === 'success' ? (
            <Text style={styles.successText}>Serveur connecté</Text>
          ) : healthState.status === 'error' ? (
            <Text style={styles.errorText}>{healthState.message}</Text>
          ) : (
            <Text style={styles.resultText}>
              Appuyez pour tester GET /health.
            </Text>
          )}
        </View>

        <Pressable
          accessibilityRole="button"
          disabled={healthState.status === 'loading'}
          onPress={checkBackend}
          style={styles.button}
        >
          <Text style={styles.buttonText}>Tester la connexion</Text>
        </Pressable>

        <Pressable
          accessibilityRole="button"
          onPress={() => setShowMap(true)}
          style={[styles.button, styles.mapButton]}
        >
          <Text style={styles.buttonText}>Afficher la carte GPS</Text>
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
  mapButton: {
    backgroundColor: '#245B9E',
  },
  buttonText: {
    color: '#FFFFFF',
    fontSize: 16,
    fontWeight: '700',
  },
  backButton: {
    position: 'absolute',
    top: 55,
    left: 20,
    backgroundColor: '#FFFFFF',
    paddingHorizontal: 18,
    paddingVertical: 12,
    borderRadius: 10,
    elevation: 5,
  },
  backButtonText: {
    color: '#167D68',
    fontWeight: '700',
  },
});
