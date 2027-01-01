from app.models.user import User
from app.models.revoked_token import RevokedToken  # Déclare la table pour Alembic

__all__ = ["User", "RevokedToken"]
