from __future__ import annotations

from datetime import time
from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String, Time, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Parking(Base):
    __tablename__ = "parkings"

    id: Mapped[int] = mapped_column(primary_key=True)
    nom: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    adresse: Mapped[str] = mapped_column(String(255), nullable=False)
    quartier: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    heure_ouverture: Mapped[time | None] = mapped_column(Time)
    heure_fermeture: Mapped[time | None] = mapped_column(Time)
    tarif_horaire: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)

    places: Mapped[list[Place]] = relationship(
        back_populates="parking", cascade="all, delete-orphan", order_by="Place.numero"
    )


class Place(Base):
    __tablename__ = "places"
    __table_args__ = (UniqueConstraint("parking_id", "numero", name="uq_places_parking_numero"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    parking_id: Mapped[int] = mapped_column(ForeignKey("parkings.id", ondelete="CASCADE"), nullable=False)
    numero: Mapped[str] = mapped_column(String(24), nullable=False)

    parking: Mapped[Parking] = relationship(back_populates="places")
