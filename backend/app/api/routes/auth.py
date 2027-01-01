from contextlib import contextmanager  # Encadre une ressource avec with

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from jwt import PyJWTError  # Erreur de signature JWT
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.deps import get_current_user, get_verified_token  # Identifie le compte connecté
from app.core.security import VerifiedToken  # Métadonnées du JWT vérifié
from app.db.session import get_db
from app.models import User  # Utilisateur chargé en base
from app.schemas.auth import LoginError, LoginRequest, LoginResponse  # Schémas de connexion
from app.schemas.user import ProfileError, RegistrationError, UserCreate, UserResponse, UserUpdate
from app.services.auth import EmailAlreadyUsedError, register_user
from app.services.auth import InvalidCredentialsError, authenticate_user  # Vérifie les identifiants
from app.services.auth import revoke_token  # Déconnecte la session courante
from app.services.user import update_user_profile  # Enregistre le nouveau nom


VALIDATION_MESSAGES = {
    "nom": "Le nom est obligatoire et doit contenir entre 2 et 100 caractères.",
    "email": "Saisissez une adresse e-mail valide de 255 caractères maximum.",
    "password": (
        "Le mot de passe doit contenir au moins 8 caractères "
        "et ne pas dépasser 72 octets en UTF-8."
    ),
}


class AuthRoute(APIRoute):  # Filtre les erreurs sensibles
    validation_messages: dict[str, str]  # Messages propres à chaque route
    server_error: str | None = None  # Message interne facultatif

    def get_route_handler(self):
        handler = super().get_route_handler()

        async def handle(request: Request) -> Response:
            try:
                return await handler(request)
            except RequestValidationError as exc:
                # Les erreurs brutes peuvent contenir tout le corps, mot de passe inclus.
                error = exc.errors()[0]
                field = error["loc"][-1]
                message = self.validation_messages.get(error["type"])  # Type d’erreur prioritaire
                if message is None:
                    message = self.validation_messages.get(field, "Données JSON invalides.")
                raise HTTPException(status_code=422, detail=message) from None
            except StarletteHTTPException as exc:
                # Un corps illisible peut être rejeté avant la validation Pydantic.
                if exc.status_code != 400:
                    raise
                raise HTTPException(status_code=422, detail="Données JSON invalides.") from None
            except Exception:  # Couvre aussi les dépendances
                if self.server_error is None:  # Traitement habituel des autres routes
                    raise
                # Masque les détails techniques.
                raise HTTPException(status_code=500, detail=self.server_error) from None

        return handle


class RegistrationRoute(AuthRoute):
    validation_messages = VALIDATION_MESSAGES  # Conserve les messages BF01


class LoginRoute(AuthRoute):  # Messages dédiés à la connexion
    validation_messages = {
        "email": "Saisissez une adresse e-mail valide.",
        "password": "Saisissez votre mot de passe.",
    }


class ProfileRoute(AuthRoute):  # Messages propres au profil
    validation_messages = {
        "nom": VALIDATION_MESSAGES["nom"],  # Même règle qu’à l’inscription
        "extra_forbidden": "Seul le nom peut être modifié.",
    }
    server_error = "Impossible d’accéder au profil."


class LogoutRoute(AuthRoute):  # Erreurs de déconnexion
    validation_messages = {}  # Aucun corps à valider
    server_error = "Impossible de se déconnecter."


router = APIRouter(prefix="/auth", tags=["auth"], route_class=RegistrationRoute)


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        409: {"model": RegistrationError},
        422: {"model": RegistrationError},
        500: {"model": RegistrationError},
    },
)
def register(data: UserCreate, db: Session = Depends(get_db)) -> UserResponse:
    try:
        user = register_user(db, data)
    except EmailAlreadyUsedError:
        raise HTTPException(
            status_code=409, detail="Cette adresse e-mail est déjà utilisée."
        ) from None
    except SQLAlchemyError:
        raise HTTPException(
            status_code=500, detail="Impossible de créer le compte."
        ) from None
    return UserResponse.model_validate(user)


# Ce routeur hérite du préfixe /auth.
login_router = APIRouter(route_class=LoginRoute)
login_session = contextmanager(get_db)  # Réutilise le générateur de sessions


@login_router.post(  # Déclare POST /auth/login
    "/login",
    response_model=LoginResponse,  # Jeton et utilisateur public
    status_code=status.HTTP_200_OK,  # Connexion réussie
    responses={  # Documentation Swagger
        401: {"model": LoginError},  # Identifiants refusés
        422: {"model": LoginError},  # Saisie incorrecte
        500: {"model": LoginError},  # Erreur interne
    },
)
def login(data: LoginRequest) -> LoginResponse:
    try:
        # Ouvre la session après validation du JSON.
        with login_session() as db:  # Ferme aussi en cas d’erreur
            return authenticate_user(db, data)  # Vérifie puis signe
    except InvalidCredentialsError:
        # Aucune distinction entre les deux erreurs.
        raise HTTPException(status_code=401, detail="Email ou mot de passe incorrect.") from None
    except (SQLAlchemyError, PyJWTError, RuntimeError):
        # Ne divulgue aucun détail technique.
        raise HTTPException(status_code=500, detail="Impossible de se connecter.") from None


router.include_router(login_router)  # Rattache la connexion au routeur existant


profile_router = APIRouter(  # Routes protégées du profil
    route_class=ProfileRoute,  # Filtre aussi les erreurs SQL
    responses={  # Erreurs communes dans Swagger
        401: {"model": ProfileError},  # Authentification requise
        500: {"model": ProfileError},  # Erreur interne
    },
)


@profile_router.get("/me", response_model=UserResponse)  # GET consulte le profil
def get_profile(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)  # Limite les champs publics


@profile_router.patch(  # PATCH modifie partiellement le profil
    "/me",
    response_model=UserResponse,  # Exclut le hachage
    responses={422: {"model": ProfileError}},  # Nom ou champ invalide
)
def update_profile(
    data: UserUpdate,  # Nom normalisé et validé
    current_user: User = Depends(get_current_user),  # Compte identifié par JWT
    db: Session = Depends(get_db),  # Même session que get_current_user
) -> UserResponse:
    user = update_user_profile(db, current_user, data)  # Enregistre le nom
    return UserResponse.model_validate(user)  # Valide la réponse publique


router.include_router(profile_router)  # Ajoute les routes /auth/me


logout_router = APIRouter(route_class=LogoutRoute)  # Déconnexion protégée


@logout_router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,  # Succès sans contenu
    dependencies=[Depends(get_current_user)],  # Exige un compte actif
    responses={
        401: {"description": "Jeton absent, invalide, expiré ou révoqué."},
        500: {"description": "Déconnexion impossible."},
    },
)
def logout(
    token: VerifiedToken = Depends(get_verified_token),  # Réutilise la vérification
    db: Session = Depends(get_db),  # Session SQL commune
) -> None:
    revoke_token(db, token)  # Invalide uniquement ce jeton


router.include_router(logout_router)  # Ajoute POST /auth/logout
