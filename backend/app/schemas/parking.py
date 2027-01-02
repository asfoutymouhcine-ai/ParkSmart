from datetime import time
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class PlaceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    numero: str
    disponible: bool | None = None


class ParkingSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nom: str
    adresse: str
    quartier: str
    tarif_horaire: Decimal = Field(ge=0)


class ParkingDetail(ParkingSummary):
    latitude: Decimal | None
    longitude: Decimal | None
    heure_ouverture: time | None
    heure_fermeture: time | None
    capacite: int


class ParkingPlaces(BaseModel):
    parking_id: int
    date_debut: str | None = None
    date_fin: str | None = None
    places: list[PlaceRead]
    disponibles: list[PlaceRead] | None = None
