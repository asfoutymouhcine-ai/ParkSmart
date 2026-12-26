# Backend ParkSmart

API FastAPI préparée pour PostgreSQL avec SQLAlchemy. L’endpoint `GET /health`
est autonome et ne nécessite pas de connexion à la base de données.

Les dossiers `app/models`, `app/schemas` et `app/services` réservent les espaces
pour les utilisateurs, parkings, places et réservations. Leurs propriétés ne
sont pas définies tant que la documentation UML correspondante n’est pas fournie.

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
