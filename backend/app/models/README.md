# Modèles ParkSmart

`Parking` and `Place` implement the final cahier des charges data dictionary. Parking capacity is derived from its places, and each place number is unique within its parking.

The period-aware `GET /parkings/{id}/places` response uses the reservations table contract (`place_id`, `date_debut`, `date_fin`, `statut`) and treats `Annulée` reservations as non-blocking. Coordinate that enum spelling with the reservations owner before creating the shared migration.

Alembic setup and migrations are owned by the project coordinator. Import `app.models` in Alembic's environment so these models are registered in `Base.metadata`.
