from fastapi import Depends, HTTPException  # Injection et erreurs HTTP
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer  # En-tête Authorization
from jwt import InvalidTokenError  # Jeton invalide ou expiré
from sqlalchemy.orm import Session  # Accès aux utilisateurs

from app.core.security import VerifiedToken, verify_access_token  # Vérification de la signature
from app.db.session import get_db  # Session de la requête
from app.models import RevokedToken, User  # Modèle de l’utilisateur


# HTTPBearer extrait le jeton sans imposer son message d’erreur.
bearer = HTTPBearer(auto_error=False)


def unauthorized() -> HTTPException:  # Refus commun aux jetons invalides
    return HTTPException(
        status_code=401,  # Authentification requise
        detail="Authentification requise ou jeton invalide.",
        headers={"WWW-Authenticate": "Bearer"},  # Schéma attendu
    )


def get_verified_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),  # Extraction automatique
) -> VerifiedToken:
    if credentials is None:  # Jeton absent ou schéma incorrect
        raise unauthorized()
    try:
        # Vérifie le JWT avant toute lecture SQL.
        return verify_access_token(credentials.credentials)
    except InvalidTokenError:
        raise unauthorized() from None  # Refus sans détail sensible
    except RuntimeError:  # Configuration JWT indisponible
        raise HTTPException(status_code=500, detail="Authentification indisponible.") from None


def get_token_user_id(
    token: VerifiedToken = Depends(get_verified_token),  # Signature et dates validées
    db: Session = Depends(get_db),  # Session de la requête
) -> int:
    if db.get(RevokedToken, token.token_hash) is not None:  # Déconnexion déjà enregistrée
        raise unauthorized()  # Refuse le jeton révoqué
    return token.user_id  # Identité encore autorisée


def get_current_user(
    user_id: int = Depends(get_token_user_id),  # Identifiant déjà vérifié
    db: Session = Depends(get_db),  # Session PostgreSQL
) -> User:
    user = db.get(User, user_id)  # Recherche par clé primaire
    if user is None:  # Compte supprimé entre-temps
        raise unauthorized()
    return user  # Utilisateur authentifié
