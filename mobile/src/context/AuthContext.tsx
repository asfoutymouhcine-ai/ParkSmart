import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from 'react';
import { AppState } from 'react-native';

import * as SecureStore from 'expo-secure-store';

import {
  AuthApiError,
  getProfile,
  logout,
  tokenExpiresAt,
  updateProfile,
} from '../services/authService';

import type {
  User,
  LoginResponse,
} from '../types/auth';

const TOKEN_KEY = 'parksmart_token';

type AuthContextType = {
  user: User | null;
  token: string | null;
  loading: boolean;
  isAuthenticated: boolean;
  signIn: (data: LoginResponse) => Promise<void>;
  signOut: () => Promise<void>;
  editProfile: (nom: string) => Promise<void>;
};

const AuthContext = createContext<AuthContextType | undefined>(
  undefined
);

type AuthProviderProps = {
  children: ReactNode;
};

export function AuthProvider({ children }: AuthProviderProps) {

  const [user, setUser] = useState<User | null>(null);

  const [token, setToken] = useState<string | null>(null);

  const [loading, setLoading] = useState(true);

  const clearSession = useCallback(async () => {
    setUser(null);
    setToken(null);

    await SecureStore.deleteItemAsync(TOKEN_KEY);
  }, []);

  const expireSession = useCallback(() => {
    return clearSession().catch(() => {
      console.warn('Suppression du jeton local impossible.');
    });
  }, [clearSession]);

  useEffect(() => {
    let active = true;

    async function restoreSession() {
      try {
        const savedToken = await SecureStore.getItemAsync(TOKEN_KEY);

        if (active && savedToken) {
          if (tokenExpiresAt(savedToken) <= Date.now()) {
            await expireSession();
            return;
          }

          const profile = await getProfile(savedToken);
          if (!active) return;

          setToken(savedToken);
          setUser(profile);
        }
      } catch (error) {
        if (!active) return;
        if (error instanceof AuthApiError && error.status === 401) {
          await expireSession();
          return;
        }

        setUser(null);
        setToken(null);
      } finally {
        if (active) setLoading(false);
      }
    }

    void restoreSession();
    return () => { active = false; };
  }, [expireSession]);

  useEffect(() => {
    if (!token) return;

    const expiresAt = tokenExpiresAt(token);
    let timer: ReturnType<typeof setTimeout>;

    function checkExpiry() {
      clearTimeout(timer);
      const remaining = expiresAt - Date.now();
      if (remaining <= 0) {
        void expireSession();
        return;
      }
      // Respecte la limite du minuteur.
      timer = setTimeout(checkExpiry, Math.min(remaining, 2_147_483_647));
    }

    checkExpiry();
    const subscription = AppState.addEventListener('change', (state) => {
      if (state === 'active') checkExpiry();
    });
    return () => {
      clearTimeout(timer);
      subscription.remove();
    };
  }, [token, expireSession]);

  async function signIn(data: LoginResponse): Promise<void> {

    await SecureStore.setItemAsync(
      TOKEN_KEY,
      data.access_token
    );

    setToken(data.access_token);
    setUser(data.user);
  }

  async function signOut(): Promise<void> {
    try {
      if (token) {
        await logout(token);
      }
    } catch (error) {
      // Un jeton refusé est déjà inutilisable.
      if (!(error instanceof AuthApiError && error.status === 401)) throw error;
    } finally {
      await clearSession();
    }
  }

  async function editProfile(nom: string): Promise<void> {

    if (!token) {
      throw new Error('Utilisateur non connecté.');
    }

    try {
      const updatedUser = await updateProfile(token, {
        nom: nom.trim(),
      });

      setUser(updatedUser);
    } catch (error) {
      if (error instanceof AuthApiError && error.status === 401) {
        await expireSession();
      }
      throw error;
    }
  }

  const isAuthenticated = user !== null && token !== null;

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        loading,
        isAuthenticated,
        signIn,
        signOut,
        editProfile,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextType {

  const context = useContext(AuthContext);

  if (context === undefined) {
    throw new Error(
      'useAuth doit être utilisé dans AuthProvider.'
    );
  }

  return context;
}
