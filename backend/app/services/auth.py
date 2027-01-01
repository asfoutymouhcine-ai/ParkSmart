from secrets import token_urlsafe  # Texte aléatoire pour le leurre
from time import time  # Heure Unix actuelle

from psycopg.errors import UniqueViolation
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert  # Insertion propre à PostgreSQL
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings  # Durée du jeton
from app.core.security import create_access_token, verify_password  # Vérification et signature
from app.core.security import VerifiedToken, hash_password
from app.models import RevokedToken, User
from app.schemas.auth import LoginRequest, LoginResponse  # Contrat de connexion
from app.schemas.user import UserCreate
from app.schemas.user import UserResponse  # Champs publics uniquement


class EmailAlreadyUsedError(Exception):
    pass


def register_user(db: Session, data: UserCreate) -> User:
    try:
        existing_id = db.scalar(select(User.id).where(User.email == data.email))
        if existing_id is not None:
            raise EmailAlreadyUsedError

        user = User(
            nom=data.nom,
            email=data.email,
            password_hash=hash_password(data.password.get_secret_value()),
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    except IntegrityError as exc:
        db.rollback()
        # Une inscription concurrente peut avoir validé le même email après le SELECT.
        if (
            isinstance(exc.orig, UniqueViolation)
            and exc.orig.diag.table_name == "utilisateurs"
            and exc.orig.diag.constraint_name == "utilisateurs_email_key"
        ):
            raise EmailAlreadyUsedError from None
        raise
    except Exception:
        db.rollback()
        raise


# Hachage factice calculé une seule fois.
DUMMY_PASSWORD_HASH = hash_password(token_urlsafe(32))


class InvalidCredentialsError(Exception):
    # Même erreur pour les deux causes.
    pass


def authenticate_user(db: Session, data: LoginRequest) -> LoginResponse:
    # scalar récupère l’utilisateur ou None.
    user = db.scalar(select(User).where(User.email == data.email))
    # Même travail bcrypt pour une adresse inconnue.
    stored_hash = user.password_hash if user is not None else DUMMY_PASSWORD_HASH
    valid = verify_password(data.password.get_secret_value(), stored_hash)
    if user is None or not valid:
        raise InvalidCredentialsError  # Aucun indice sur le compte

    # Seule une connexion validée produit un JWT.
    return LoginResponse(
        access_token=create_access_token(user.id),  # Signe l’identifiant
        expires_in=get_settings().access_token_seconds,  # Durée en secondes
        user=UserResponse.model_validate(user),  # Exclut le hachage
    )


def revoke_token(db: Session, token: VerifiedToken) -> None:
    try:
        # Retire uniquement les révocations expirées.
        db.execute(delete(RevokedToken).where(RevokedToken.expires_at <= int(time())))
        statement = insert(RevokedToken).values(
            token_hash=token.token_hash,  # Aucun JWT en clair
            expires_at=token.expires_at,  # Expiration initiale du JWT
        )
        # Deux déconnexions simultanées restent compatibles.
        db.execute(statement.on_conflict_do_nothing(index_elements=["token_hash"]))
        db.commit()  # Rend la révocation persistante
    except Exception:
        db.rollback()  # Annule toute la transaction
        raise  # Transmet l’échec à la route
