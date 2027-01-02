from datetime import time
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.parking import Parking, Place


def seed_demo_data(session: Session) -> None:
    """Insert a small local catalog once, so the API is usable after first boot."""
    if session.scalar(select(Parking.id).limit(1)) is not None:
        return

    demo_parkings = [
        Parking(
            nom="ParkSmart Maarif",
            adresse="Boulevard Bir Anzarane, Casablanca",
            quartier="Maarif",
            latitude=Decimal("33.585000"),
            longitude=Decimal("-7.632000"),
            heure_ouverture=time(0, 0),
            heure_fermeture=time(23, 59),
            tarif_horaire=Decimal("6.00"),
            places=[Place(numero=f"A-{number:02d}") for number in range(1, 11)],
        ),
        Parking(
            nom="ParkSmart Centre Ville",
            adresse="Rue Mohammed V, Casablanca",
            quartier="Centre Ville",
            latitude=Decimal("33.589000"),
            longitude=Decimal("-7.611000"),
            heure_ouverture=time(6, 0),
            heure_fermeture=time(23, 0),
            tarif_horaire=Decimal("8.00"),
            places=[Place(numero=f"B-{number:02d}") for number in range(1, 7)],
        ),
    ]
    session.add_all(demo_parkings)
    session.commit()
