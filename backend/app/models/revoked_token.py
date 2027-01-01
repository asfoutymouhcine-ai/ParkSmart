from sqlalchemy import BigInteger, String  # Horodatage et texte
from sqlalchemy.orm import Mapped, mapped_column  # Attributs liés aux colonnes

from app.db.base import Base  # Base commune des modèles


class RevokedToken(Base):  # Jeton déconnecté avant expiration
    __tablename__ = "jetons_revoques"  # Table PostgreSQL

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)  # Empreinte unique
    expires_at: Mapped[int] = mapped_column(BigInteger, index=True)  # Expiration en secondes Unix
