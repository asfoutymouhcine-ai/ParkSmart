from functools import lru_cache
from typing import Literal  # Valeurs autorisées

from pydantic import Field, PositiveInt, SecretStr  # Contraintes et secrets masqués

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,  # Masque les valeurs invalides
    )

    database_url: str | None = None
    # Aucune clé de secours.
    jwt_secret_key: SecretStr | None = Field(default=None, repr=False, exclude=True)
    jwt_algorithm: Literal["HS256"] = "HS256"  # Algorithme imposé côté serveur
    access_token_expire_minutes: PositiveInt = 30  # Durée provisoire en minutes

    cors_origins: str = (
        "http://localhost:8081,"
        "http://127.0.0.1:8081,"
        "http://localhost:19006,"
        "http://127.0.0.1:19006"
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property  # Vérification à la lecture
    def signing_key(self) -> str:
        # Seules les opérations JWT exigent la clé.
        if not self.jwt_secret_key or len(self.jwt_secret_key.get_secret_value().strip()) < 32:
            raise RuntimeError("Clé de signature JWT absente ou trop courte.")
        return self.jwt_secret_key.get_secret_value()  # Secret réservé à PyJWT

    @property  # Valeur calculée
    def access_token_seconds(self) -> int:
        return self.access_token_expire_minutes * 60  # Durée annoncée au client


@lru_cache
def get_settings() -> Settings:
    return Settings()
