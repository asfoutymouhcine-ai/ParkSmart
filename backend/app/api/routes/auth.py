from contextlib import contextmanager  # Encadre une ressource avec with

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from jwt import PyJWTError  # Erreur de signature JWT
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.db.session import get_db
from app.schemas.auth import LoginError, LoginRequest, LoginResponse  # Schémas de connexion
from app.schemas.user import RegistrationError, UserCreate, UserResponse
from app.services.auth import EmailAlreadyUsedError, register_user
from app.services.auth import InvalidCredentialsError, authenticate_user  # Vérifie les identifiants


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

    def get_route_handler(self):
        handler = super().get_route_handler()

        async def handle(request: Request) -> Response:
            try:
                return await handler(request)
            except RequestValidationError as exc:
                # Les erreurs brutes peuvent contenir tout le corps, mot de passe inclus.
                field = exc.errors()[0]["loc"][-1]
                message = self.validation_messages.get(field, "Données JSON invalides.")
                raise HTTPException(status_code=422, detail=message) from None
            except StarletteHTTPException as exc:
                # Un corps illisible peut être rejeté avant la validation Pydantic.
                if exc.status_code != 400:
                    raise
                raise HTTPException(status_code=422, detail="Données JSON invalides.") from None

        return handle


class RegistrationRoute(AuthRoute):
    validation_messages = VALIDATION_MESSAGES  # Conserve les messages BF01


class LoginRoute(AuthRoute):  # Messages dédiés à la connexion
    validation_messages = {
        "email": "Saisissez une adresse e-mail valide.",
        "password": "Saisissez votre mot de passe.",
    }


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
