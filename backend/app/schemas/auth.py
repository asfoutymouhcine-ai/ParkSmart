# EmailStr valide l’adresse, SecretStr masque la saisie.
from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator

from app.schemas.user import UserResponse  # Profil public déjà défini


class LoginRequest(BaseModel):  # Corps JSON de connexion
    model_config = ConfigDict(hide_input_in_errors=True)  # Masque les entrées invalides

    email: EmailStr = Field(max_length=255)  # Même limite qu’à l’inscription
    password: SecretStr = Field(min_length=1)  # Aucun nettoyage du mot de passe

    @field_validator("email", mode="before")  # Avant validation du format
    @classmethod  # Méthode du schéma
    def normalize_email(cls, value: object) -> object:
        # strip enlève les espaces périphériques.
        # lower uniformise la casse.
        return value.strip().lower() if isinstance(value, str) else value


class TokenResponse(BaseModel):  # Informations du jeton
    access_token: str = Field(repr=False)  # Jeton masqué dans les traces
    token_type: str = "bearer"  # Schéma de l’en-tête Authorization
    expires_in: int  # Durée en secondes


class LoginResponse(TokenResponse):  # Hérite des champs du jeton
    user: UserResponse  # Seulement id, nom et email


class LoginError(BaseModel):  # Format public des erreurs
    detail: str  # Message en français
