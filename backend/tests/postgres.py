import os
import secrets
import subprocess
import time
import unittest
from unittest.mock import patch  # Isole la configuration des tests

from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError

from app.core.config import get_settings
from app.db.session import get_engine
from app.main import app


class PostgresTestCase(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        # Un PostgreSQL neuf par exécution, sans volume ni identifiants du projet.
        password = secrets.token_hex(24)
        container = subprocess.check_output(
            [
                "docker", "run", "--rm", "-d", "-p", "127.0.0.1::5432",
                "-e", "POSTGRES_DB=parksmart_auth_test", "-e", "POSTGRES_PASSWORD",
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
        url = f"postgresql+psycopg://postgres:{password}@127.0.0.1:{port}/parksmart_auth_test"
        cls.enterClassContext(patch.dict(
            os.environ,
            DATABASE_URL=url,  # Base locale temporaire
            JWT_SECRET_KEY=secrets.token_urlsafe(48),  # Clé de test éphémère
            JWT_ALGORITHM="HS256",  # Algorithme du test
            ACCESS_TOKEN_EXPIRE_MINUTES="30",  # Durée fixe des tests
        ))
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
