from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.parking import Place


class Reservation(Base):
    """Shared reservation shape used by parking availability checks."""

    __tablename__ = "reservations"
    __table_args__ = (
        Index("ix_reservations_place_interval", "place_id", "date_debut", "date_fin"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    place_id: Mapped[int] = mapped_column(ForeignKey("places.id", ondelete="CASCADE"), nullable=False)
    date_debut: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    date_fin: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    statut: Mapped[str] = mapped_column(String(24), nullable=False, default="Confirmée")

    place: Mapped["Place"] = relationship()
