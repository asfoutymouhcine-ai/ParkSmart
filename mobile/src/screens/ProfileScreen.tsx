import { useState } from 'react';

import {
  Alert,
  KeyboardAvoidingView,
  Platform,
  ScrollView,
  StyleSheet,
  Text,
  View,
  Pressable,
} from 'react-native';

import { useAuth } from '../context/AuthContext';
import AuthInput from '../components/AuthInput';
import AuthButton from '../components/AuthButton';

export default function ProfileScreen() {

  const { user, editProfile, signOut } = useAuth();

  const [nom, setNom] = useState(user?.nom ?? '');
  const [editing, setEditing] = useState(false);
  const [loading, setLoading] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);
  const [error, setError] = useState('');

  async function handleUpdate() {
    setError('');

    if (nom.trim().length < 2 || nom.trim().length > 100) {
      setError('Le nom doit contenir entre 2 et 100 caractères.');
      return;
    }

    try {
      setLoading(true);

      await editProfile(nom);

      setEditing(false);

      Alert.alert(
        'Succès',
        'Votre profil a été modifié avec succès.'
      );

    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Modification impossible.'
      );

    } finally {
      setLoading(false);
    }
  }

  function handleCancel() {
    setNom(user?.nom ?? '');
    setEditing(false);
    setError('');
  }

  function handleLogout() {
    Alert.alert(
      'Déconnexion',
      'Voulez-vous vraiment vous déconnecter ?',
      [
        {
          text: 'Annuler',
          style: 'cancel',
        },
        {
          text: 'Déconnexion',
          style: 'destructive',

          onPress: async () => {
            try {
              setLoggingOut(true);

              await signOut();

            } catch {
              Alert.alert(
                'Attention',
                'La déconnexion complète n’a pas pu être confirmée.'
              );

            } finally {
              setLoggingOut(false);
            }
          },
        },
      ]
    );
  }

  if (!user) {
    return null;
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
        <Text style={styles.title}>Mon profil</Text>

        <View style={styles.avatar}>
          <Text style={styles.avatarText}>
            {user.nom.charAt(0).toUpperCase()}
          </Text>
        </View>

        <Text style={styles.name}>{user.nom}</Text>

        <Text style={styles.email}>{user.email}</Text>

        <View style={styles.card}>

          <Text style={styles.cardTitle}>
            Informations personnelles
          </Text>

          {editing ? (
            <>
              <AuthInput
                label="Nom complet"
                placeholder="Votre nouveau nom"
                value={nom}
                onChangeText={setNom}
              />

              {error ? (
                <Text style={styles.error}>{error}</Text>
              ) : null}

              <AuthButton
                title="Enregistrer"
                onPress={handleUpdate}
                loading={loading}
              />

              <Pressable
                onPress={handleCancel}
                disabled={loading}
                style={styles.cancelButton}
                accessibilityRole="button"
              >
                <Text style={styles.cancelText}>
                  Annuler
                </Text>
              </Pressable>
            </>
          ) : (
            <>
              <Text style={styles.label}>Nom complet</Text>

              <Text style={styles.value}>{user.nom}</Text>

              <View style={styles.separator} />

              <Text style={styles.label}>Adresse email</Text>

              <Text style={styles.value}>{user.email}</Text>

              <View style={styles.separator} />

              <AuthButton
                title="Modifier mon profil"
                onPress={() => {
                  setNom(user.nom);
                  setEditing(true);
                }}
                disabled={loggingOut}
              />
            </>
          )}
        </View>

        <Pressable
          style={styles.logoutButton}
          onPress={handleLogout}
          disabled={loggingOut || loading}
          accessibilityRole="button"
        >
          <Text style={styles.logoutText}>
            {loggingOut ? 'Déconnexion...' : 'Se déconnecter'}
          </Text>
        </Pressable>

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
    paddingHorizontal: 24,
    paddingTop: 65,
    paddingBottom: 40,
  },

  title: {
    fontSize: 28,
    fontWeight: '700',
    color: '#172B27',
    marginBottom: 35,
  },

  avatar: {
    width: 100,
    height: 100,
    borderRadius: 50,
    backgroundColor: '#167D68',
    justifyContent: 'center',
    alignItems: 'center',
    alignSelf: 'center',
    marginBottom: 15,
  },

  avatarText: {
    color: '#FFFFFF',
    fontSize: 42,
    fontWeight: '700',
  },

  name: {
    fontSize: 23,
    fontWeight: '700',
    color: '#172B27',
    textAlign: 'center',
    marginBottom: 5,
  },

  email: {
    fontSize: 15,
    color: '#64748B',
    textAlign: 'center',
    marginBottom: 30,
  },

  card: {
    backgroundColor: '#FFFFFF',
    borderRadius: 18,
    padding: 20,
    borderWidth: 1,
    borderColor: '#DCE8E4',
  },

  cardTitle: {
    fontSize: 18,
    fontWeight: '700',
    color: '#172B27',
    marginBottom: 24,
  },

  label: {
    fontSize: 13,
    color: '#64748B',
    marginBottom: 6,
  },

  value: {
    fontSize: 16,
    fontWeight: '500',
    color: '#172B27',
  },

  separator: {
    height: 1,
    backgroundColor: '#E2E8F0',
    marginVertical: 18,
  },

  error: {
    color: '#DC2626',
    fontSize: 14,
    marginBottom: 10,
  },

  cancelButton: {
    alignItems: 'center',
    paddingVertical: 15,
  },

  cancelText: {
    color: '#64748B',
    fontWeight: '600',
    fontSize: 16,
  },

  logoutButton: {
    backgroundColor: '#FEE2E2',
    borderRadius: 12,
    borderWidth: 1,
    borderColor: '#FECACA',
    alignItems: 'center',
    paddingVertical: 16,
    marginTop: 25,
  },

  logoutText: {
    color: '#DC2626',
    fontWeight: '700',
    fontSize: 16,
  },
});