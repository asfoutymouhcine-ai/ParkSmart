from psycopg.errors import UniqueViolation
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import User
from app.schemas.user import UserCreate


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
