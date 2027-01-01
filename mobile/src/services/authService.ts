import { toByteArray } from 'base64-js';

import type {
  User,
  RegisterRequest,
  LoginRequest,
  LoginResponse,
  UpdateProfileRequest,
} from '../types/auth';

const API_URL = process.env.EXPO_PUBLIC_API_URL
  ?.trim()
  .replace(/\/+$/, '');

function getUrl(path: string): string {
  if (!API_URL) {
    throw new Error('Adresse API non configurée.');
  }

  return `${API_URL}${path}`;
}

export class AuthApiError extends Error {
  constructor(readonly status: number, message: string) {
    super(message);
  }
}

// Seul le serveur authentifie le JWT.
export function tokenExpiresAt(token: string): number {
  try {
    const payload = token.split('.')[1];
    if (!payload) return 0;

    const padded = payload.padEnd(Math.ceil(payload.length / 4) * 4, '=');
    const claims = JSON.parse(new TextDecoder().decode(toByteArray(padded)));
    return Number.isSafeInteger(claims?.exp) ? claims.exp * 1000 : 0;
  } catch {
    return 0;
  }
}

async function checkResponse(response: Response): Promise<void> {
  if (!response.ok) {
    const error = await response.json().catch(() => null);

    throw new AuthApiError(
      response.status,
      typeof error?.detail === 'string'
        ? error.detail
        : `Erreur HTTP ${response.status}`
    );
  }
}

export async function register(
  data: RegisterRequest
): Promise<User> {
  const response = await fetch(getUrl('/auth/register'), {
    method: 'POST',

    headers: {
      'Content-Type': 'application/json',
    },

    body: JSON.stringify(data),
  });

  await checkResponse(response);

  return response.json();
}

export async function login(
  data: LoginRequest
): Promise<LoginResponse> {
  const response = await fetch(getUrl('/auth/login'), {
    method: 'POST',

    headers: {
      'Content-Type': 'application/json',
    },

    body: JSON.stringify(data),
  });

  await checkResponse(response);

  return response.json();
}

export async function getProfile(
  token: string
): Promise<User> {
  const response = await fetch(getUrl('/auth/me'), {
    method: 'GET',

    headers: {
      Authorization: `Bearer ${token}`,
    },
  });

  await checkResponse(response);

  return response.json();
}

export async function updateProfile(
  token: string,
  data: UpdateProfileRequest
): Promise<User> {
  const response = await fetch(getUrl('/auth/me'), {
    method: 'PATCH',

    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },

    body: JSON.stringify(data),
  });

  await checkResponse(response);

  return response.json();
}

export async function logout(
  token: string
): Promise<void> {
  const response = await fetch(getUrl('/auth/logout'), {
    method: 'POST',

    headers: {
      Authorization: `Bearer ${token}`,
    },
  });

  await checkResponse(response);
}
