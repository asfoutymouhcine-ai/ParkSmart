"""Depuis backend, avec Docker démarré : python -m unittest discover -s tests -v"""

import asyncio
import os
import secrets
import subprocess
import time
import unittest
from threading import Barrier
from unittest.mock import patch

import bcrypt
from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from psycopg.errors import UniqueViolation
from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.session import get_engine
from app.main import app
from app.models import User
from app.schemas.user import UserCreate
from app.services.auth import register_user


REGISTER = "/auth/register"
VALID = {
    "nom": "  Abdrrahmane   El Idrissi  ",
    "email": "  Etudiant@Example.COM ",
    "password": "  MotDémo42!  ",
}


class RegistrationTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        # Un PostgreSQL neuf par exécution, sans volume ni identifiants du projet.
        password = secrets.token_hex(24)
        container = subprocess.check_output(
            [
                "docker", "run", "--rm", "-d", "-p", "127.0.0.1::5432",
                "-e", "POSTGRES_DB=parksmart_bf01_test", "-e", "POSTGRES_PASSWORD",
                "postgres:16",
            ],
            env={**os.environ, "POSTGRES_PASSWORD": password},
            text=True,
        ).strip()
        cls.addClassCleanup(
            subprocess.run, ["docker", "stop", container],
            check=True, stdout=subprocess.DEVNULL,
        )
        address = subprocess.check_output(
            ["docker", "port", container, "5432/tcp"], text=True
        ).strip()
        port = int(address.split(":")[-1])
        url = f"postgresql+psycopg://postgres:{password}@127.0.0.1:{port}/parksmart_bf01_test"
        cls.enterClassContext(patch.dict(os.environ, DATABASE_URL=url))
        get_settings.cache_clear()
        get_engine.cache_clear()
        cls.addClassCleanup(get_settings.cache_clear)
        cls.addClassCleanup(get_engine.cache_clear)
        cls.engine = get_engine()
        cls.addClassCleanup(cls.engine.dispose)
        if cls.engine.url != make_url(url):
            raise RuntimeError("La base active ne correspond pas au conteneur de test.")

        for _ in range(60):
            try:
                with cls.engine.connect():
                    break
            except OperationalError:
                time.sleep(0.5)
        else:
            raise TimeoutError("PostgreSQL de test indisponible.")
        command.upgrade(Config("alembic.ini"), "head")

    async def asyncSetUp(self):
        self.client = await self.enterAsyncContext(
            AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
        )

    def get_registered_user(self, db: Session, user_id: int) -> User:
        user = db.get(User, user_id)
        if user is None:
            self.fail(f"Utilisateur {user_id} introuvable après inscription.")
        return user

    async def test_registration_and_password_hash(self):
        response = await self.client.post(REGISTER, json=VALID)
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(set(data), {"id", "nom", "email"})
        self.assertIsInstance(data["id"], int)
        self.assertEqual(data["nom"], "Abdrrahmane El Idrissi")
        self.assertEqual(data["email"], "etudiant@example.com")
        with Session(self.engine) as db:
            user = self.get_registered_user(db, data["id"])
            self.assertEqual(user.email, data["email"])
            self.assertTrue(
                bcrypt.checkpw(VALID["password"].encode(), user.password_hash.encode())
            )
            self.assertNotIn(user.password_hash, response.text)

    async def test_duplicate_email_and_uppercase(self):
        account = {**VALID, "email": "doublon@example.com"}
        first = await self.client.post(REGISTER, json=account)
        self.assertEqual(first.status_code, 201)
        for email in (account["email"], account["email"].upper()):
            response = await self.client.post(REGISTER, json={**account, "email": email})
            self.assertEqual(response.status_code, 409)
            self.assertEqual(
                response.json(), {"detail": "Cette adresse e-mail est déjà utilisée."}
            )

    async def test_invalid_fields(self):
        for field, value in [
            ("email", "invalide"),
            ("email", "a" * 250 + "@example.com"),
            ("nom", ""),
            ("nom", "  \t "),
            ("nom", " A "),
            ("nom", "a" * 101),
            ("password", "Secret7"),
            ("password", "x" * 73),
            ("password", "é" * 36 + "a"),
        ]:
            with self.subTest(field=field, length=len(value)):
                await self.assert_invalid({**VALID, field: value})

    async def test_missing_fields(self):
        for field in VALID:
            with self.subTest(field=field):
                await self.assert_invalid({k: v for k, v in VALID.items() if k != field})

    async def assert_invalid(self, payload):
        response = await self.client.post(REGISTER, json=payload)
        self.assertEqual(response.status_code, 422)
        self.assertEqual(set(response.json()), {"detail"})
        self.assertIsInstance(response.json()["detail"], str)
        self.assertNotIn("password", response.text)
        if "password" in payload:
            self.assertNotIn(payload["password"], response.text)

    async def test_malformed_json_is_private(self):
        for body in (b'{"password":"SecretJson!",', b'{"password":"\xff"}', b""):
            response = await self.client.post(
                REGISTER, content=body, headers={"Content-Type": "application/json"}
            )
            self.assertEqual(response.status_code, 422)
            self.assertEqual(response.json(), {"detail": "Données JSON invalides."})

    async def test_unicode_exactly_72_bytes(self):
        account = {**VALID, "email": "unicode@example.com", "password": "é" * 36}
        response = await self.client.post(REGISTER, json=account)
        self.assertEqual(response.status_code, 201)

    async def test_minimum_lengths_and_random_salt(self):
        hashes = []
        for email in ("sel1@example.com", "sel2@example.com"):
            account = {"nom": "Li", "email": email, "password": "12345678"}
            response = await self.client.post(REGISTER, json=account)
            self.assertEqual(response.status_code, 201)
            with Session(self.engine) as db:
                user = self.get_registered_user(db, response.json()["id"])
                hashes.append(user.password_hash)
        self.assertNotEqual(hashes[0], hashes[1])

    async def test_concurrent_registration(self):
        account = {**VALID, "email": "simultane@example.com"}
        barrier = Barrier(2, timeout=10)

        def synchronized_hash(password):
            # Les deux SELECT doivent finir avant la première insertion.
            barrier.wait()
            return hash_password(password)

        with patch("app.services.auth.hash_password", synchronized_hash):
            responses = await asyncio.gather(
                self.client.post(REGISTER, json=account),
                self.client.post(REGISTER, json=account),
            )
        self.assertCountEqual([r.status_code for r in responses], [201, 409])
        with Session(self.engine) as db:
            ids = db.scalars(select(User.id).where(User.email == account["email"])).all()
            self.assertEqual(len(ids), 1)

    def test_primary_key_conflict_rolls_back_without_email_error(self):
        with Session(self.engine) as db:
            data = UserCreate.model_validate({**VALID, "email": "cle@example.com"})
            user = register_user(db, data)
            db.expunge(user)
            db.add(User(
                id=user.id, nom="Test", email="autre@example.com",
                password_hash=user.password_hash,
            ))
            with self.assertRaises(IntegrityError) as error:
                register_user(db, data)
            original_error = error.exception.orig
            if not isinstance(original_error, UniqueViolation):
                self.fail("PostgreSQL devait signaler une violation d’unicité.")
            self.assertEqual(original_error.diag.constraint_name, "utilisateurs_pkey")
            self.assertFalse(db.in_transaction())

    async def test_swagger(self):
        self.assertEqual((await self.client.get("/docs")).status_code, 200)
        schema = (await self.client.get("/openapi.json")).json()
        operation = schema["paths"][REGISTER]["post"]
        self.assertTrue({"201", "409", "422"} <= operation["responses"].keys())
        public_fields = schema["components"]["schemas"]["UserResponse"]["properties"]
        self.assertEqual(set(public_fields), {"id", "nom", "email"})

    async def test_health(self):
        response = await self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})
