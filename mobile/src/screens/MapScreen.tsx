
import { useRef, useState } from 'react';
import {
  ActivityIndicator,
  Pressable,
  SafeAreaView,
  StyleSheet,
  Text,
  View,
} from 'react-native';

import MapView, { Marker, Region } from 'react-native-maps';
import * as Location from 'expo-location';

const CASABLANCA_REGION: Region = {
  latitude: 33.5731,
  longitude: -7.5898,
  latitudeDelta: 0.05,
  longitudeDelta: 0.05,
};
type Parking = {
  id: number;
  name: string;
  latitude: number;
  longitude: number;
};

const MOCK_PARKINGS: Parking[] = [
  {
    id: 1,
    name: 'Parking Centre-ville',
    latitude: 33.5890,
    longitude: -7.6114,
  },
  {
    id: 2,
    name: 'Parking Maarif',
    latitude: 33.5830,
    longitude: -7.6350,
  },
  {
    id: 3,
    name: 'Parking Anfa',
    latitude: 33.5950,
    longitude: -7.6500,
  },
];

export default function MapScreen() {
  const mapRef = useRef<MapView | null>(null);

  const [region, setRegion] = useState<Region>(CASABLANCA_REGION);
  const [location, setLocation] =
    useState<Location.LocationObject | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function getUserLocation() {
    setLoading(true);
    setError(null);

    try {
      // 1. Demander l'autorisation GPS
      const permission =
        await Location.requestForegroundPermissionsAsync();

      if (permission.status !== 'granted') {
        setError('Autorisation de localisation refusée.');
        return;
      }

      // 2. Récupérer la position actuelle
      const currentLocation =
        await Location.getCurrentPositionAsync({
          accuracy: Location.Accuracy.Balanced,
        });

      setLocation(currentLocation);

      // 3. Centrer la carte sur la position GPS
      const newRegion: Region = {
        latitude: currentLocation.coords.latitude,
        longitude: currentLocation.coords.longitude,
        latitudeDelta: 0.01,
        longitudeDelta: 0.01,
      };

      setRegion(newRegion);
      mapRef.current?.animateToRegion(newRegion, 1000);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Impossible de récupérer votre position.',
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <SafeAreaView style={styles.container}>
      <MapView
        ref={mapRef}
        style={styles.map}
        initialRegion={CASABLANCA_REGION}
        
      >
               {location && (
          <Marker
            coordinate={{
              latitude: location.coords.latitude,
              longitude: location.coords.longitude,
            }}
            title="Ma position"
            description="Vous êtes ici"
            pinColor="red"
          />
        )}

        {MOCK_PARKINGS.map((parking) => (
          <Marker
            key={parking.id}
            coordinate={{
              latitude: parking.latitude,
              longitude: parking.longitude,
            }}
            title={parking.name}
            description="Parking de test"
            pinColor="green"
          />
        ))}
      </MapView>

      <View style={styles.header}>
        <Text style={styles.title}>ParkSmart</Text>
        <Text style={styles.subtitle}>
          Trouvez votre stationnement
        </Text>
      </View>

      <View style={styles.bottomCard}>
        {error && <Text style={styles.error}>{error}</Text>}

        <Pressable
          style={styles.button}
          onPress={getUserLocation}
          disabled={loading}
        >
          {loading ? (
            <ActivityIndicator color="#FFFFFF" />
          ) : (
            <Text style={styles.buttonText}>
              Utiliser ma position GPS
            </Text>
          )}
        </Pressable>

        <Text style={styles.info}>
          {location
            ? 'Votre position a été récupérée.'
            : 'La carte est centrée sur Casablanca.'}
        </Text>
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#FFFFFF',
  },
  map: {
    flex: 1,
  },
  header: {
    position: 'absolute',
    top: 15,
    left: 16,
    right: 16,
    padding: 16,
    backgroundColor: '#FFFFFF',
    borderRadius: 14,
    elevation: 4,
  },
  title: {
    fontSize: 23,
    fontWeight: '700',
    color: '#167D68',
  },
  subtitle: {
    fontSize: 14,
    color: '#5B6B67',
    marginTop: 4,
  },
  bottomCard: {
    position: 'absolute',
    bottom: 20,
    left: 16,
    right: 16,
    padding: 16,
    backgroundColor: '#FFFFFF',
    borderRadius: 14,
    elevation: 5,
  },
  button: {
    backgroundColor: '#167D68',
    padding: 16,
    borderRadius: 10,
    alignItems: 'center',
  },
  buttonText: {
    color: '#FFFFFF',
    fontSize: 16,
    fontWeight: '700',
  },
  info: {
    textAlign: 'center',
    color: '#5B6B67',
    marginTop: 12,
  },
  error: {
    color: '#A12B2B',
    marginBottom: 12,
    textAlign: 'center',
  },
});
