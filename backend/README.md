# Backend ParkSmart

API FastAPI préparée pour PostgreSQL avec SQLAlchemy. L’endpoint `GET /health`
est autonome et ne nécessite pas de connexion à la base de données.

Le backend initialise automatiquement les tables `parkings`, `places` et
`reservations` au démarrage Docker. Une petite liste de parkings de démonstration
est créée uniquement si la base est vide.

## Installation sous Windows (PowerShell)

Depuis la racine du dépôt :

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Modifiez `DATABASE_URL` dans `.env` pour correspondre à votre installation
PostgreSQL. L’API et `/health` peuvent démarrer sans PostgreSQL configuré;
les accès futurs à la base lèveront une erreur explicite si `DATABASE_URL`
n’est pas renseignée.

## Démarrage et vérification

```powershell
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Dans un autre terminal :

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

Réponse attendue : `status` vaut `ok`.

## Contrat disponibilité

Une réservation active occupe une place quand les intervalles se chevauchent :
`date_debut < date_fin_demandée` et `date_fin > date_debut_demandée`.
Les réservations dont le statut est `Annulée` sont ignorées. Les statuts utilisés
par les autres modules peuvent donc être ajoutés sans modifier l’endpoint de
consultation.
# ParkSmart API

## Parking catalog

- `GET /parkings?q=Maarif&max_tarif=10` searches by parking name or neighborhood and can cap the hourly rate.
- `GET /parkings/{id}` returns the parking details and capacity counted from its registered places.
- `GET /parkings/{id}/places` returns numbered places.
- `GET /parkings/{id}/places?date_debut=2027-01-02T14:00:00%2B01:00&date_fin=2027-01-02T16:00:00%2B01:00` also marks each place as available for the full interval.

The interval-aware route depends on the shared `reservations` table contract and the status value `Annulée`; align those names with the reservations owner before integration.
