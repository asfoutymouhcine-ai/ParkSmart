export type User = {
  id: number;
  nom: string;
  email: string;
};

export type RegisterRequest = {
  nom: string;
  email: string;
  password: string;
};

export type LoginRequest = {
  email: string;
  password: string;
};

export type LoginResponse = {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
};

export type UpdateProfileRequest = {
  nom: string;
};