import asyncio  # Requêtes simultanées
import secrets  # Identifiants temporaires
import time  # Secondes Unix
from datetime import datetime, timezone  # Horloge UTC
from unittest.mock import patch  # Simulations limitées au test

import jwt  # Jetons de test
from pydantic import SecretStr  # Masque le mot de passe
from sqlalchemy import func, select  # Compte les révocations
from sqlalchemy.exc import SQLAlchemyError  # Échec SQL simulé
from sqlalchemy.orm import Session  # Vérification en base

from app.core.config import get_settings  # Clé éphémère des tests
from app.core.security import create_access_token, verify_access_token  # Traitement JWT existant
from app.models import RevokedToken  # Révocation persistante
from app.schemas.user import UserCreate  # Données d’inscription
from app.services.auth import register_user  # Inscription BF01
from tests.postgres import PostgresTestCase  # PostgreSQL isolé


LOGOUT = "/auth/logout"
ME = "/auth/me"


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}  # En-tête d’authentification


class LogoutTests(PostgresTestCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()  # Applique les migrations
        cls.credentials = {"email": "logout@example.com", "password": secrets.token_urlsafe(20)}
        data = UserCreate(
            nom="Yasmine",
            email=cls.credentials["email"],
            password=SecretStr(cls.credentials["password"]),
        )
        with Session(cls.engine) as db:
            cls.user_id = register_user(db, data).id  # Compte de référence

    def revocation_count(self) -> int:
        with Session(self.engine) as db:
            return db.scalar(select(func.count()).select_from(RevokedToken)) or 0

    async def assert_rejected(self, token: str | None) -> None:
        before = self.revocation_count()
        headers = bearer(token) if token else {}
        response = await self.client.post(LOGOUT, headers=headers)
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.headers["www-authenticate"], "Bearer")
        self.assertEqual(set(response.json()), {"detail"})
        if token:
            self.assertFalse(token in response.text)  # Aucun renvoi du jeton
        self.assertEqual(self.revocation_count(), before)  # Aucune nouvelle ligne

    async def test_logout_persists_and_blocks_protected_routes(self):
        login = await self.client.post("/auth/login", json=self.credentials)
        self.assertEqual(login.status_code, 200)
        token = login.json()["access_token"]
        headers = bearer(token)
        self.assertEqual((await self.client.get(ME, headers=headers)).status_code, 200)
        response = await self.client.post(LOGOUT, headers=headers)
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.content, b"")  # Réponse vide

        self.engine.dispose()  # Ferme les connexions précédentes
        verified = verify_access_token(token)
        with Session(self.engine) as db:  # Nouvelle connexion PostgreSQL
            row = db.get(RevokedToken, verified.token_hash)
            if row is None:
                self.fail("Révocation non enregistrée.")
            self.assertEqual(len(row.token_hash), 64)
            self.assertFalse(row.token_hash == token)
            self.assertEqual(row.expires_at, verified.expires_at)

        for denied in (
            await self.client.get(ME, headers=headers),
            await self.client.patch(ME, headers=headers, json={"nom": "Refusé"}),
        ):
            self.assertEqual(denied.status_code, 401)
            self.assertFalse(token in denied.text)
        await self.assert_rejected(token)  # Déjà déconnecté
        again = await self.client.post("/auth/login", json=self.credentials)
        self.assertEqual(again.status_code, 200)
        fresh = bearer(again.json()["access_token"])  # Nouvelle session autorisée
        profile = await self.client.get(ME, headers=fresh)
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.json()["nom"], "Yasmine")

    async def test_same_second_sessions_are_independent(self):
        with patch("app.core.security.datetime") as clock:
            clock.now.return_value = datetime.now(timezone.utc)  # Même instant de signature
            first = create_access_token(self.user_id)
            second = create_access_token(self.user_id)
        self.assertTrue(first != second)
        response = await self.client.post(LOGOUT, headers=bearer(first))
        self.assertEqual(response.status_code, 204)
        other = await self.client.get(ME, headers=bearer(second))
        self.assertEqual(other.status_code, 200)  # Autre session intacte

    async def test_previous_bf02_token_can_be_revoked(self):
        now = int(time.time())
        claims = {"sub": str(self.user_id), "iat": now, "exp": now + 600}
        token = jwt.encode(claims, get_settings().signing_key, algorithm="HS256")
        response = await self.client.post(LOGOUT, headers=bearer(token))
        self.assertEqual(response.status_code, 204)
        await self.assert_rejected(token)  # Compatible sans en-tête nonce

    async def test_missing_token(self):
        await self.assert_rejected(None)

    async def test_invalid_token(self):
        await self.assert_rejected(secrets.token_urlsafe(24))

    async def test_expired_token(self):
        now = int(time.time())
        claims = {"sub": str(self.user_id), "iat": now - 120, "exp": now - 60}
        token = jwt.encode(claims, get_settings().signing_key, algorithm="HS256")
        await self.assert_rejected(token)

    async def test_wrong_signature(self):
        now = int(time.time())
        claims = {"sub": str(self.user_id), "iat": now, "exp": now + 60}
        token = jwt.encode(claims, secrets.token_urlsafe(48), algorithm="HS256")
        await self.assert_rejected(token)

    async def test_only_expired_revocations_are_removed(self):
        active = create_access_token(self.user_id)
        first = await self.client.post(LOGOUT, headers=bearer(active))
        self.assertEqual(first.status_code, 204)
        expired_hash = secrets.token_hex(32)
        with Session(self.engine) as db:  # Simule une ancienne révocation
            db.add(RevokedToken(token_hash=expired_hash, expires_at=int(time.time()) - 60))
            db.commit()
        other = create_access_token(self.user_id)
        second = await self.client.post(LOGOUT, headers=bearer(other))
        self.assertEqual(second.status_code, 204)
        with Session(self.engine) as db:
            self.assertIsNone(db.get(RevokedToken, expired_hash))
        await self.assert_rejected(active)  # Révocation encore nécessaire

    async def test_concurrent_logout(self):
        token = create_access_token(self.user_id)
        before = self.revocation_count()
        responses = await asyncio.gather(  # Deux demandes concurrentes
            self.client.post(LOGOUT, headers=bearer(token)),
            self.client.post(LOGOUT, headers=bearer(token)),
        )
        codes = [response.status_code for response in responses]
        self.assertIn(204, codes)
        self.assertTrue(set(codes) <= {204, 401})  # Aucun conflit SQL exposé
        self.assertEqual(self.revocation_count(), before + 1)
        await self.assert_rejected(token)

    async def test_failed_commit_does_not_revoke(self):
        token = create_access_token(self.user_id)
        error = SQLAlchemyError("PostgreSQL " + secrets.token_hex(12))
        with patch.object(Session, "commit", side_effect=error):
            response = await self.client.post(LOGOUT, headers=bearer(token))
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json(), {"detail": "Impossible de se déconnecter."})
        unchanged = await self.client.get(ME, headers=bearer(token))
        self.assertEqual(unchanged.status_code, 200)  # Transaction annulée

    async def test_swagger_requires_bearer(self):
        schema = (await self.client.get("/openapi.json")).json()
        operation = schema["paths"][LOGOUT]["post"]
        self.assertEqual(operation["security"], [{"HTTPBearer": []}])
        self.assertTrue({"204", "401", "500"} <= operation["responses"].keys())
