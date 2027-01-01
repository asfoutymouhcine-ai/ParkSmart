import secrets  # Identifiants temporaires
import time  # Horodatage en secondes
from unittest.mock import patch  # Simulation des erreurs SQL

import jwt  # Jeton expiré de test
from httpx import Response  # Réponse reçue par le client
from sqlalchemy.exc import SQLAlchemyError  # Erreur de base de données
from sqlalchemy.orm import Session  # Lecture indépendante de PostgreSQL

from app.core.config import get_settings  # Configuration des tests
from app.core.security import create_access_token  # Signature existante de BF02
from app.models import User  # Compte enregistré
from tests.postgres import PostgresTestCase  # PostgreSQL isolé avec Alembic


ME = "/auth/me"  # Profil du compte connecté


class ProfileTests(PostgresTestCase):
    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()  # Client FastAPI de test
        self.credentials = {  # Compte distinct par test
            "email": f"profil-{secrets.token_hex(6)}@example.com",
            "password": secrets.token_urlsafe(18),
        }
        registered = await self.client.post(  # Inscription réelle BF01
            "/auth/register", json={"nom": "Amine", **self.credentials}
        )
        self.assertEqual(registered.status_code, 201)
        self.profile = registered.json()  # Profil public initial
        self.user_id = self.profile["id"]
        self.token = create_access_token(self.user_id)  # JWT du compte
        self.headers = {"Authorization": f"Bearer {self.token}"}  # En-tête HTTP

    def stored_fields(self) -> tuple[str, str, str]:
        with Session(self.engine) as db:  # Nouvelle session indépendante
            user = db.get(User, self.user_id)  # Relit la ligne enregistrée
            if user is None:
                self.fail("Compte de test introuvable.")
            return user.nom, user.email, user.password_hash

    def assert_private_data_absent(self, response: Response) -> None:
        self.assertNotIn("password", response.text)  # Inclut aussi password_hash
        self.assertNotIn("access_token", response.text)
        # Les assertions ne réaffichent aucun secret.
        self.assertFalse(self.credentials["password"] in response.text)
        self.assertFalse(self.token in response.text)
        self.assertFalse(get_settings().signing_key in response.text)

    async def assert_unauthorized(self, token: str | None) -> None:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        for response in (  # Lecture et écriture protégées
            await self.client.get(ME, headers=headers),
            await self.client.patch(ME, headers=headers, json={"nom": "Refusé"}),
        ):
            self.assertEqual(response.status_code, 401)
            self.assertEqual(response.headers["www-authenticate"], "Bearer")
            self.assertEqual(set(response.json()), {"detail"})
            self.assert_private_data_absent(response)
            if token:
                self.assertFalse(token in response.text)

    async def assert_invalid_update(self, payload: dict[str, object]) -> None:
        before = self.stored_fields()  # État avant la tentative
        response = await self.client.patch(ME, headers=self.headers, json=payload)
        self.assertEqual(response.status_code, 422)
        self.assert_private_data_absent(response)
        if set(payload) - {"nom"}:  # Détecte un champ interdit
            self.assertEqual(response.json(), {"detail": "Seul le nom peut être modifié."})
        else:
            self.assertEqual(response.json(), {
                "detail": "Le nom est obligatoire et doit contenir entre 2 et 100 caractères."
            })
        self.assertTrue(self.stored_fields() == before)  # Aucun changement en base

    async def test_get_authenticated_profile(self):
        response = await self.client.get(ME, headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assert_private_data_absent(response)
        self.assertEqual(set(response.json()), {"id", "nom", "email"})
        self.assertEqual(response.json(), self.profile)

    async def test_missing_token(self):
        await self.assert_unauthorized(None)

    async def test_invalid_token(self):
        await self.assert_unauthorized(secrets.token_urlsafe(24))  # Format JWT absent

    async def test_expired_token(self):
        now = int(time.time())  # Instant de référence
        claims = {"sub": str(self.user_id), "iat": now - 120, "exp": now - 60}
        expired = jwt.encode(claims, get_settings().signing_key, algorithm="HS256")
        await self.assert_unauthorized(expired)

    async def test_modified_token(self):
        content, signature = self.token.rsplit(".", 1)  # Sépare la signature
        first = "A" if signature[0] != "A" else "B"
        await self.assert_unauthorized(content + "." + first + signature[1:])

    async def test_deleted_user(self):
        with Session(self.engine) as db:
            user = db.get(User, self.user_id)
            if user is None:
                self.fail("Compte de test introuvable.")
            db.delete(user)  # Retire le compte temporaire
            db.commit()  # Confirme sa suppression
        await self.assert_unauthorized(self.token)  # JWT toujours signé

    async def test_update_persists_only_name(self):
        _, email, password_hash = self.stored_fields()  # Valeurs d’origine
        response = await self.client.patch(ME, headers=self.headers, json={"nom": "Nour"})
        self.assertEqual(response.status_code, 200)
        self.assert_private_data_absent(response)
        self.assertEqual(response.json(), {**self.profile, "nom": "Nour"})
        name, saved_email, saved_hash = self.stored_fields()  # Vérifie PostgreSQL
        self.assertEqual(name, "Nour")
        self.assertEqual(saved_email, email)
        self.assertTrue(saved_hash == password_hash)  # Hachage initial conservé

    async def test_normalize_spaces(self):
        response = await self.client.patch(
            ME, headers=self.headers, json={"nom": "  Salma  \t El \n Idrissi  "}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["nom"], "Salma El Idrissi")
        self.assertEqual(self.stored_fields()[0], "Salma El Idrissi")

    async def test_name_length_limits_inclusive(self):
        for name in ("Al", "É" * 100):  # Les deux limites acceptées
            response = await self.client.patch(ME, headers=self.headers, json={"nom": name})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["nom"], name)

    async def test_empty_name(self):
        await self.assert_invalid_update({"nom": ""})

    async def test_whitespace_only_name(self):
        await self.assert_invalid_update({"nom": "  \t\n  "})

    async def test_name_too_short_after_normalization(self):
        await self.assert_invalid_update({"nom": "  A  "})

    async def test_name_too_long(self):
        await self.assert_invalid_update({"nom": "A" * 101})

    async def test_missing_name(self):
        await self.assert_invalid_update({})

    async def test_non_text_name(self):
        for value in (None, 123, True, ["Amine"]):
            await self.assert_invalid_update({"nom": value})

    async def test_forbidden_email(self):
        await self.assert_invalid_update({"nom": "Nour", "email": "autre@example.com"})

    async def test_forbidden_password(self):
        await self.assert_invalid_update({"nom": "Nour", "password": self.credentials["password"]})

    async def test_forbidden_password_hash(self):
        await self.assert_invalid_update({"nom": "Nour", "password_hash": secrets.token_hex(32)})

    async def test_forbidden_id(self):
        await self.assert_invalid_update({"nom": "Nour", "id": self.user_id + 1})

    async def test_unknown_field(self):
        await self.assert_invalid_update({"nom": "Nour", "role": "admin"})

    async def test_malformed_json_is_private(self):
        malformed = '{"nom":"' + self.credentials["password"]  # JSON incomplet
        for body in (malformed.encode(), b"\xff", b""):
            response = await self.client.patch(
                ME, content=body, headers={**self.headers, "Content-Type": "application/json"}
            )
            self.assertEqual(response.status_code, 422)
            self.assert_private_data_absent(response)
            self.assertEqual(response.json(), {"detail": "Données JSON invalides."})

    async def test_accounts_are_isolated(self):
        registration = await self.client.post(  # Deuxième compte indépendant
            "/auth/register",
            json={"nom": "Sara", "email": "sara@example.com", "password": secrets.token_urlsafe(18)},
        )
        self.assertEqual(registration.status_code, 201)
        other = registration.json()
        other_headers = {"Authorization": "Bearer " + create_access_token(other["id"])}
        first = await self.client.get(ME, headers=self.headers)
        second = await self.client.get(ME, headers=other_headers)
        self.assertEqual(first.json(), self.profile)
        self.assertEqual(second.json(), other)
        # Le corps ne choisit jamais le compte.
        await self.assert_invalid_update({"id": other["id"], "nom": "Intrus"})
        changed = await self.client.patch(ME, headers=self.headers, json={"nom": "Nour"})
        self.assertEqual(changed.json(), {**self.profile, "nom": "Nour"})
        unchanged = await self.client.get(ME, headers=other_headers)
        self.assertEqual(unchanged.json(), other)  # Deuxième profil intact

    async def test_login_update_and_login_again(self):
        # asyncSetUp a inscrit le compte via BF01.
        login = await self.client.post("/auth/login", json=self.credentials)
        self.assertEqual(login.status_code, 200)
        headers = {"Authorization": "Bearer " + login.json()["access_token"]}
        before = await self.client.get(ME, headers=headers)
        self.assertEqual(before.json(), self.profile)
        expected = {**self.profile, "nom": "Amine El Idrissi"}
        changed = await self.client.patch(ME, headers=headers, json={"nom": expected["nom"]})
        self.assertEqual(changed.status_code, 200)
        self.assertEqual(changed.json(), expected)
        after = await self.client.get(ME, headers=headers)  # Réutilise le même JWT
        self.assertEqual(after.status_code, 200)
        self.assertEqual(after.json(), expected)
        again = await self.client.post("/auth/login", json=self.credentials)
        self.assertEqual(again.status_code, 200)  # Mêmes identifiants acceptés
        self.assertEqual(again.json()["user"], expected)

    async def test_database_read_error_is_private(self):
        error = SQLAlchemyError("PostgreSQL " + self.credentials["password"])
        with patch.object(Session, "get", side_effect=error):  # Échec dans get_current_user
            response = await self.client.get(ME, headers=self.headers)
        self.assertEqual(response.status_code, 500)
        self.assert_private_data_absent(response)
        self.assertEqual(response.json(), {"detail": "Impossible d’accéder au profil."})

    async def test_failed_commit_rolls_back(self):
        before = self.stored_fields()
        error = SQLAlchemyError("PostgreSQL " + self.credentials["password"])
        with (
            patch.object(Session, "commit", side_effect=error),  # Simule une erreur SQL
            patch.object(Session, "rollback", autospec=True, side_effect=Session.rollback) as rollback,
        ):
            response = await self.client.patch(ME, headers=self.headers, json={"nom": "Nour"})
            rollback.assert_called_once()  # Annulation réellement exécutée
        self.assertEqual(response.status_code, 500)
        self.assert_private_data_absent(response)
        self.assertEqual(response.json(), {"detail": "Impossible d’accéder au profil."})
        self.assertTrue(self.stored_fields() == before)

    async def test_cors_patch_authorization(self):
        origin = get_settings().cors_origin_list[0]  # Origine déjà autorisée
        response = await self.client.options(ME, headers={  # Précontrôle du navigateur
            "Origin": origin,
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "Authorization, Content-Type",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["access-control-allow-origin"], origin)
        self.assertIn("PATCH", response.headers["access-control-allow-methods"])
        self.assertIn("authorization", response.headers["access-control-allow-headers"].lower())

    async def test_swagger_bearer_and_profile_schema(self):
        self.assertEqual((await self.client.get("/docs")).status_code, 200)
        schema = (await self.client.get("/openapi.json")).json()
        components = schema["components"]  # Contrats publiés dans Swagger
        scheme = components["securitySchemes"]["HTTPBearer"]
        self.assertEqual(scheme["scheme"], "bearer")
        operations = schema["paths"][ME]
        for method in ("get", "patch"):
            operation = operations[method]
            self.assertEqual(operation["security"], [{"HTTPBearer": []}])
            self.assertTrue({"200", "401", "500"} <= operation["responses"].keys())
        self.assertIn("422", operations["patch"]["responses"])
        update = components["schemas"]["UserUpdate"]
        self.assertEqual(set(update["properties"]), {"nom"})
        self.assertEqual(update["required"], ["nom"])
        self.assertFalse(update["additionalProperties"])  # Champs supplémentaires interdits
