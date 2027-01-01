import secrets  # Identifiants éphémères des tests
import time  # Horodatages en secondes
from unittest.mock import patch  # Remplacements temporaires

import bcrypt  # Contrôle du travail bcrypt
import jwt  # Vérification indépendante des jetons
from fastapi import Depends, FastAPI  # Application réservée aux tests
from httpx import ASGITransport, AsyncClient  # Appels HTTP en mémoire
from pydantic import SecretStr  # Masquage des secrets
from sqlalchemy.orm import Session  # Accès à la base isolée

from app.api.deps import get_current_user  # Dépendance à tester
from app.core.config import get_settings  # Paramètres de test
# Création et lecture des JWT, vérification bcrypt.
from app.core.security import create_access_token, decode_access_token, verify_password
from app.models import User  # Utilisateur enregistré
from app.schemas.user import UserCreate, UserResponse  # Entrée et sortie publiques
from app.services.auth import register_user  # Inscription BF01 réelle
from tests.postgres import PostgresTestCase  # Conteneur PostgreSQL temporaire


LOGIN = "/auth/login"  # Route publique testée
EMAIL = "connexion@example.com"  # Adresse fictive
PRIVATE = "/private"  # Route protégée temporaire
protected_app = FastAPI()  # Indépendante de l’application ParkSmart


@protected_app.get(PRIVATE)  # Route strictement réservée aux tests
def private_route(user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(user)  # Vérifie l’identité retournée


class LoginTests(PostgresTestCase):
    @classmethod  # Une fois pour la classe
    def setUpClass(cls) -> None:
        super().setUpClass()  # Démarre PostgreSQL et Alembic
        cls.password = " " + secrets.token_urlsafe(24) + " "  # Espaces significatifs
        with Session(cls.engine) as db:
            # Crée un compte via BF01.
            data = UserCreate(nom="Étudiant", email=EMAIL, password=SecretStr(cls.password))
            cls.user_id = register_user(db, data).id

    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()  # Client de l’API réelle
        self.private = await self.enterAsyncContext(  # Fermeture automatique du client
            AsyncClient(transport=ASGITransport(app=protected_app), base_url="http://test")
        )
        self.credentials = {"email": EMAIL, "password": self.password}  # Identifiants valides

    def claims(self) -> dict[str, object]:  # Données de référence à signer
        now = int(time.time())  # Instant UTC de référence
        return {"sub": str(self.user_id), "iat": now, "exp": now + 1800}

    async def assert_rejected(self, token: str) -> None:
        # Vérifie le refus par la dépendance.
        response = await self.private.get(PRIVATE, headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.headers["www-authenticate"], "Bearer")  # Type attendu
        self.assertFalse(token in response.text)  # Aucun renvoi du jeton

    async def test_login_and_protected_access(self):
        # await attend la réponse HTTP.
        response = await self.client.post(LOGIN, json=self.credentials)
        self.assertEqual(response.status_code, 200)  # Connexion acceptée
        data = response.json()  # Décode le corps JSON
        # Contrat public exact de BF02.
        self.assertEqual(set(data), {"access_token", "token_type", "expires_in", "user"})
        self.assertEqual(data["token_type"], "bearer")
        self.assertEqual(data["expires_in"], 1800)
        self.assertEqual(data["user"], {"id": self.user_id, "nom": "Étudiant", "email": EMAIL})
        self.assertFalse(self.password in response.text)
        self.assertNotIn("password", response.text)  # Inclut aussi password_hash
        # Présente le jeton à la route protégée.
        headers = {"Authorization": "Bearer " + data["access_token"]}
        private = await self.private.get(PRIVATE, headers=headers)
        self.assertEqual(private.status_code, 200)
        self.assertEqual(private.json(), data["user"])

    async def test_email_normalization(self):
        # Remplace uniquement l’adresse.
        payload = {**self.credentials, "email": "  " + EMAIL.upper() + "  "}
        response = await self.client.post(LOGIN, json=payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["user"]["email"], EMAIL)

    async def test_wrong_password_preserves_spaces(self):
        # Seul le test retire les espaces.
        payload = {**self.credentials, "password": self.password.strip()}
        with patch("app.services.auth.create_access_token") as sign:
            response = await self.client.post(LOGIN, json=payload)
            sign.assert_not_called()  # Aucun JWT en échec
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json(), {"detail": "Email ou mot de passe incorrect."})

    async def test_unknown_email_still_checks_bcrypt(self):
        payload = {**self.credentials, "email": "inconnu@example.com"}
        # wraps exécute la vraie comparaison.
        with patch("app.core.security.bcrypt.checkpw", wraps=bcrypt.checkpw) as check:
            response = await self.client.post(LOGIN, json=payload)
        self.assertEqual(check.call_count, 1)
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json(), {"detail": "Email ou mot de passe incorrect."})

    async def test_invalid_or_missing_fields(self):
        # Un champ incorrect par essai.
        for payload in (
            {**self.credentials, "email": "invalide"},
            {"password": self.password},
            {"email": EMAIL},
            {"email": EMAIL, "password": ""},
            {"email": EMAIL, "password": 123},
        ):
            response = await self.client.post(LOGIN, json=payload)
            self.assertEqual(response.status_code, 422)
            self.assertEqual(set(response.json()), {"detail"})
            self.assertNotIn("password", response.text)
            self.assertFalse(self.password in response.text)
            self.assertNotIn("72 octets", response.text)  # Aucun message BF01

    async def test_invalid_json_is_private(self):
        # JSON tronqué, corps illisible ou vide.
        broken = '{"password":"' + self.password + '",'
        for body in (broken.encode(), b"\xff", b""):
            response = await self.client.post(
                LOGIN, content=body, headers={"Content-Type": "application/json"}
            )
            self.assertEqual(response.status_code, 422)
            self.assertEqual(response.json(), {"detail": "Données JSON invalides."})

    async def test_validation_before_database_access(self):
        # Simule une configuration PostgreSQL absente.
        with patch("app.db.session.get_engine", side_effect=RuntimeError) as engine:
            invalid = await self.client.post(LOGIN, json={})
            self.assertEqual(invalid.status_code, 422)
            engine.assert_not_called()  # Aucune connexion pour une saisie invalide
            valid = await self.client.post(LOGIN, json=self.credentials)
            self.assertEqual(valid.status_code, 500)
            self.assertEqual(valid.json(), {"detail": "Impossible de se connecter."})

    def test_password_verification_rejects_invalid_input(self):
        with Session(self.engine) as db:
            user = db.get(User, self.user_id)  # Compte créé au démarrage
            if user is None:
                self.fail("Compte de test introuvable.")
            self.assertTrue(verify_password(self.password, user.password_hash))
            self.assertFalse(verify_password("é" * 37, user.password_hash))  # 74 octets
            self.assertFalse(verify_password("", user.password_hash))
            self.assertFalse(verify_password(self.password, "invalide"))

    async def test_jwt_signature_and_claims(self):
        start = int(time.time())  # Début de la requête
        response = await self.client.post(LOGIN, json=self.credentials)
        data = response.json()
        token = data["access_token"]
        # PyJWT contrôle la signature avec la clé de test.
        payload = jwt.decode(token, get_settings().signing_key, algorithms=["HS256"])
        self.assertEqual(set(payload), {"sub", "iat", "exp"})  # Aucune donnée privée
        self.assertEqual(payload["sub"], str(self.user_id))
        self.assertIs(type(payload["iat"]), int)  # Horodatage entier
        self.assertIs(type(payload["exp"]), int)
        self.assertTrue(start <= payload["iat"] <= int(time.time()))
        self.assertEqual(payload["exp"] - payload["iat"], data["expires_in"])
        self.assertEqual(decode_access_token(token), self.user_id)

    async def test_configurable_lifetime(self):
        # Modifie seulement les paramètres de test.
        with patch.object(get_settings(), "access_token_expire_minutes", 5):
            data = (await self.client.post(LOGIN, json=self.credentials)).json()
        payload = jwt.decode(data["access_token"], get_settings().signing_key, algorithms=["HS256"])
        self.assertEqual(data["expires_in"], 300)
        self.assertEqual(payload["exp"] - payload["iat"], 300)

    async def test_missing_or_weak_key_fails_closed(self):
        # Refuse toute signature sans clé robuste.
        for key in (None, SecretStr(secrets.token_hex(4))):
            with patch.object(get_settings(), "jwt_secret_key", key):
                response = await self.client.post(LOGIN, json=self.credentials)
            self.assertEqual(response.status_code, 500)
            self.assertEqual(response.json(), {"detail": "Impossible de se connecter."})

    async def test_expired_token(self):
        # Expiration déjà passée.
        now = int(time.time())
        claims = {"sub": str(self.user_id), "iat": now - 90, "exp": now - 30}
        await self.assert_rejected(jwt.encode(claims, get_settings().signing_key, algorithm="HS256"))

    async def test_modified_token(self):
        # Change la signature du jeton de test.
        content, signature = create_access_token(self.user_id).rsplit(".", 1)
        first = "A" if signature[0] != "A" else "B"
        await self.assert_rejected(content + "." + first + signature[1:])

    async def test_missing_required_claims(self):
        for name in ("exp", "iat", "sub"):
            with self.subTest(missing=name):  # Identifie le champ manquant
                claims = self.claims()
                del claims[name]  # Retire un champ obligatoire
                token = jwt.encode(claims, get_settings().signing_key, algorithm="HS256")
                await self.assert_rejected(token)

    async def test_invalid_subject(self):
        # Valeurs impossibles pour un identifiant.
        for subject in ("", "-1", "0", "01", "abc", "2147483648", 1):
            with self.subTest(subject=subject):
                claims = {**self.claims(), "sub": subject}
                token = jwt.encode(claims, get_settings().signing_key, algorithm="HS256")
                await self.assert_rejected(token)

    async def test_invalid_dates(self):
        for dates in ({"iat": int(time.time()) + 300}, {"iat": []}, {"exp": "invalide"}):
            claims = {**self.claims(), **dates}  # Dates futures ou mal formées
            token = jwt.encode(claims, get_settings().signing_key, algorithm="HS256")
            await self.assert_rejected(token)

    async def test_other_signing_key(self):
        # Même contenu, autre clé.
        token = jwt.encode(self.claims(), secrets.token_urlsafe(48), algorithm="HS256")
        await self.assert_rejected(token)

    async def test_disallowed_algorithm(self):
        # Même clé, algorithme non autorisé.
        token = jwt.encode(self.claims(), get_settings().signing_key, algorithm="HS384")
        await self.assert_rejected(token)

    async def test_missing_or_malformed_authorization(self):
        # En-tête absent, incorrect ou incomplet.
        for headers in ({}, {"Authorization": "Basic test"}, {"Authorization": "Bearer"}):
            response = await self.private.get(PRIVATE, headers=headers)
            self.assertEqual(response.status_code, 401)
            self.assertEqual(response.headers["www-authenticate"], "Bearer")
        # Chaîne unique sans structure JWT.
        await self.assert_rejected(secrets.token_urlsafe(24))

    async def test_deleted_user(self):
        # Supprime uniquement le compte temporaire.
        with Session(self.engine) as db:
            data = UserCreate(
                nom="Test", email="supprime@example.com", password=SecretStr(self.password)
            )
            user = register_user(db, data)
            token = create_access_token(user.id)
            db.delete(user)  # Programme la suppression
            db.commit()  # Rend la suppression effective
        await self.assert_rejected(token)

    async def test_swagger_and_health(self):
        self.assertEqual((await self.client.get("/docs")).status_code, 200)
        schema = (await self.client.get("/openapi.json")).json()
        operation = schema["paths"][LOGIN]["post"]  # Contrat OpenAPI
        self.assertTrue({"200", "401", "422", "500"} <= operation["responses"].keys())
        self.assertNotIn(PRIVATE, schema["paths"])  # Route absente en production
        health = await self.client.get("/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json(), {"status": "ok"})
