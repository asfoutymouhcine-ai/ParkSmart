from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator


class UserName(BaseModel):  # Règles communes du nom
    model_config = ConfigDict(hide_input_in_errors=True)

    nom: str = Field(min_length=2, max_length=100)

    @field_validator("nom", mode="before")
    @classmethod
    def normalize_name(cls, value: object) -> object:
        return " ".join(value.split()) if isinstance(value, str) else value


class UserCreate(UserName):
    email: EmailStr = Field(max_length=255)
    password: SecretStr = Field(
        min_length=8,
        max_length=72,
        description="Au moins 8 caractères et au maximum 72 octets en UTF-8.",
    )

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value

    @field_validator("password")
    @classmethod
    def check_password_size(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value().encode("utf-8")) > 72:
            raise ValueError("Le mot de passe dépasse 72 octets en UTF-8.")
        return value


class UserUpdate(UserName):  # Seul le nom change
    model_config = ConfigDict(extra="forbid")  # Refuse les champs supplémentaires


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nom: str
    email: EmailStr


class RegistrationError(BaseModel):
    detail: str


class ProfileError(BaseModel):  # Erreur publique du profil
    detail: str  # Message en français
