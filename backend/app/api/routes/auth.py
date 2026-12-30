from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.db.session import get_db
from app.schemas.user import RegistrationError, UserCreate, UserResponse
from app.services.auth import EmailAlreadyUsedError, register_user


VALIDATION_MESSAGES = {
    "nom": "Le nom est obligatoire et doit contenir entre 2 et 100 caractères.",
    "email": "Saisissez une adresse e-mail valide de 255 caractères maximum.",
    "password": (
        "Le mot de passe doit contenir au moins 8 caractères "
        "et ne pas dépasser 72 octets en UTF-8."
    ),
}


class RegistrationRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def handle(request: Request) -> Response:
            try:
                return await handler(request)
            except RequestValidationError as exc:
                # Les erreurs brutes peuvent contenir tout le corps, mot de passe inclus.
                field = exc.errors()[0]["loc"][-1]
                message = VALIDATION_MESSAGES.get(field, "Données JSON invalides.")
                raise HTTPException(status_code=422, detail=message) from None
            except StarletteHTTPException as exc:
                # Un corps illisible peut être rejeté avant la validation Pydantic.
                if exc.status_code != 400:
                    raise
                raise HTTPException(status_code=422, detail="Données JSON invalides.") from None

        return handle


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
