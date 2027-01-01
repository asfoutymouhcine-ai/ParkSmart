import re  # Format de l’identifiant
from datetime import datetime, timedelta, timezone  # Date, durée et fuseau

import bcrypt
import jwt  # Signature et vérification PyJWT

from app.core.config import get_settings  # Configuration partagée


def hash_password(password: str) -> str:
    password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
    return password_hash.decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    # Refuse les valeurs non textuelles.
    if not isinstance(password, str) or not isinstance(password_hash, str):
        return False
    try:
        raw = password.encode("utf-8")  # Conserve la saisie exacte
        if not raw or len(raw) > 72:  # Limite bcrypt en octets
            return False
        # checkpw compare avec le hachage enregistré.
        return bcrypt.checkpw(raw, password_hash.encode("ascii"))
    except (ValueError, TypeError):  # Encodage ou hachage invalide
        return False


def create_access_token(user_id: int) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)  # Instant de référence UTC
    lifetime = timedelta(seconds=settings.access_token_seconds)  # Durée de validité
    claims = {  # Données signées du JWT
        "sub": str(user_id),  # Identifiant sous forme textuelle
        "iat": now,  # Date de création
        "exp": now + lifetime,  # Date d’expiration
    }
    # encode signe avec la clé locale.
    return jwt.encode(claims, settings.signing_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> int:
    settings = get_settings()
    try:
        # decode vérifie signature et dates.
        claims = jwt.decode(
            token,
            settings.signing_key,
            algorithms=[settings.jwt_algorithm],  # Choix exclusif du serveur
            options={"require": ["sub", "iat", "exp"]},  # Champs obligatoires
        )
    except (TypeError, ValueError, OverflowError):
        # Certaines dates sont illisibles.
        raise jwt.InvalidTokenError("JWT invalide.") from None

    issued, expires = claims["iat"], claims["exp"]  # Création et expiration
    # Secondes entières, dans l’ordre chronologique.
    if type(issued) is not int or type(expires) is not int or not 0 <= issued < expires:
        raise jwt.InvalidTokenError("Dates JWT invalides.")

    subject = claims["sub"]  # Identifiant signé
    # Entier positif sans signe ni zéro initial.
    # fullmatch contrôle la chaîne entière.
    if not isinstance(subject, str) or not re.fullmatch(r"[1-9][0-9]{0,9}", subject):
        raise jwt.InvalidTokenError("Identifiant JWT invalide.")
    user_id = int(subject)  # Conversion après validation
    if user_id > 2_147_483_647:  # Maximum du type INTEGER PostgreSQL
        raise jwt.InvalidTokenError("Identifiant JWT hors limites.")
    return user_id
