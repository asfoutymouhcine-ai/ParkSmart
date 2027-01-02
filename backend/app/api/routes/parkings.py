from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, text
from sqlalchemy.orm import Session, selectinload

from app.db.session import get_db
from app.models.parking import Parking, Place
from app.schemas.parking import ParkingDetail, ParkingSummary, PlaceRead

router = APIRouter(prefix="/parkings", tags=["parkings"])


@router.get("", response_model=list[ParkingSummary])
def list_parkings(
    q: str | None = Query(default=None, min_length=1, description="Nom ou quartier"),
    max_tarif: Decimal | None = Query(default=None, ge=0),
    db: Session = Depends(get_db),
) -> list[Parking]:
    statement = select(Parking).order_by(Parking.nom)
    if q:
        pattern = f"%{q.strip()}%"
        statement = statement.where(Parking.nom.ilike(pattern) | Parking.quartier.ilike(pattern))
    if max_tarif is not None:
        statement = statement.where(Parking.tarif_horaire <= max_tarif)
    return list(db.scalars(statement).all())


@router.get("/{parking_id}", response_model=ParkingDetail)
def get_parking(parking_id: int, db: Session = Depends(get_db)) -> ParkingDetail:
    parking = db.scalar(
        select(Parking)
        .options(selectinload(Parking.places))
        .where(Parking.id == parking_id)
    )
    if parking is None:
        raise HTTPException(status_code=404, detail="Parking introuvable.")
    return ParkingDetail(
        id=parking.id,
        nom=parking.nom,
        adresse=parking.adresse,
        quartier=parking.quartier,
        tarif_horaire=parking.tarif_horaire,
        latitude=parking.latitude,
        longitude=parking.longitude,
        heure_ouverture=parking.heure_ouverture,
        heure_fermeture=parking.heure_fermeture,
        capacite=len(parking.places),
    )


@router.get("/{parking_id}/places", response_model=list[PlaceRead])
def list_places(
    parking_id: int,
    date_debut: datetime | None = Query(default=None),
    date_fin: datetime | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[Place] | list[dict[str, object]]:
    if (date_debut is None) != (date_fin is None):
        raise HTTPException(status_code=422, detail="date_debut et date_fin doivent être fournies ensemble.")
    if date_debut is not None and date_fin is not None and date_fin <= date_debut:
        raise HTTPException(status_code=422, detail="date_fin doit être postérieure à date_debut.")

    if db.get(Parking, parking_id) is None:
        raise HTTPException(status_code=404, detail="Parking introuvable.")
    if date_debut is not None and date_fin is not None:
        # Uses the reservations contract from the final data dictionary. Keep this read-only
        # availability check aligned with the exclusion constraint used at confirmation time.
        rows = db.execute(
            text(
                """
                SELECT p.id, p.numero,
                       NOT EXISTS (
                           SELECT 1 FROM reservations r
                           WHERE r.place_id = p.id
                             AND r.statut <> 'Annulée'
                             AND r.date_debut < :date_fin
                             AND r.date_fin > :date_debut
                       ) AS disponible
                FROM places p
                WHERE p.parking_id = :parking_id
                ORDER BY p.numero
                """
            ),
            {"parking_id": parking_id, "date_debut": date_debut, "date_fin": date_fin},
        )
        return [dict(row) for row in rows.mappings().all()]

    statement = select(Place).where(Place.parking_id == parking_id).order_by(Place.numero)
    return list(db.scalars(statement).all())
