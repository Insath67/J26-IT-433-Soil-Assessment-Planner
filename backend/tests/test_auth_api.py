import os
import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from bson import ObjectId
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pymongo.errors import DuplicateKeyError

from app.features.auth import service as auth_service
from app.features.auth.schemas import UserResponse, UserRole
from app.features.auth.security import (
    hash_password,
    make_access_token,
    refresh_cookie_secure,
)
from app import database
from app.main import app
from app.features.soil_health.schemas import SoilSample


ORIGIN = "http://localhost:5173"
PASSWORD = "a-long-and-secure-password"


class AuthenticationApiTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(
            os.environ,
            {
                "AUTH_JWT_SECRET": "test-auth-secret-with-at-least-32-characters",
                "AUTH_COOKIE_SECURE": "false",
                "FRONTEND_ORIGINS": ORIGIN,
            },
        )
        self.env.start()
        self.addCleanup(self.env.stop)

        self.users = MagicMock()
        self.sessions = MagicMock()
        self.users_patch = patch.object(
            auth_service, "get_users_collection", return_value=self.users
        )
        self.sessions_patch = patch.object(
            auth_service, "get_auth_sessions_collection", return_value=self.sessions
        )
        self.users_patch.start()
        self.sessions_patch.start()
        self.addCleanup(self.users_patch.stop)
        self.addCleanup(self.sessions_patch.stop)

    def request(self, method, path, **kwargs):
        with patch("app.main.setup_database"):
            with TestClient(app) as client:
                return getattr(client, method)(path, **kwargs)

    def test_registration_assigns_default_role_and_never_returns_hash(self):
        self.users.insert_one.return_value.inserted_id = ObjectId()
        response = self.request(
            "post",
            "/api/auth/register",
            json={"email": "Farmer@example.com", "password": PASSWORD},
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["role"], "user")
        self.assertEqual(response.json()["email"], "farmer@example.com")
        self.assertNotIn("password_hash", response.json())
        inserted = self.users.insert_one.call_args.args[0]
        self.assertEqual(inserted["email"], "farmer@example.com")
        self.assertNotEqual(inserted["password_hash"], PASSWORD)
        self.assertTrue(inserted["password_hash"].startswith("$argon2id$"))

    def test_registration_rejects_client_supplied_role(self):
        response = self.request(
            "post",
            "/api/auth/register",
            json={
                "email": "admin@example.com",
                "password": PASSWORD,
                "role": "admin",
            },
        )
        self.assertEqual(response.status_code, 422)
        self.users.insert_one.assert_not_called()

    def test_login_issues_short_access_token_and_httponly_refresh_cookie(self):
        user = {
            "_id": ObjectId(),
            "email": "farmer@example.com",
            "password_hash": hash_password(PASSWORD),
            "role": "user",
            "status": "active",
            "created_at": datetime.now(timezone.utc),
        }
        self.users.find_one.return_value = user
        self.sessions.insert_one.return_value.inserted_id = ObjectId()

        response = self.request(
            "post",
            "/api/auth/login",
            json={"email": "FARMER@example.com", "password": PASSWORD},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["token_type"], "bearer")
        self.assertEqual(response.json()["expires_in"], 900)
        self.assertTrue(response.cookies.get("soil_refresh"))
        cookie = response.headers["set-cookie"].lower()
        self.assertIn("httponly", cookie)
        self.assertIn("path=/api/auth", cookie)
        self.assertNotIn("password_hash", response.json()["user"])

    def test_duplicate_registration_returns_conflict(self):
        self.users.insert_one.side_effect = DuplicateKeyError("duplicate email")
        response = self.request(
            "post",
            "/api/auth/register",
            json={"email": "farmer@example.com", "password": PASSWORD},
        )
        self.assertEqual(response.status_code, 409)

    def test_bad_password_returns_generic_unauthorized(self):
        self.users.find_one.return_value = {
            "_id": ObjectId(),
            "email": "farmer@example.com",
            "password_hash": hash_password(PASSWORD),
            "role": "user",
            "status": "active",
        }
        response = self.request(
            "post",
            "/api/auth/login",
            json={"email": "farmer@example.com", "password": "wrong-password"},
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["detail"], "Email or password is incorrect.")
        self.sessions.insert_one.assert_not_called()

    def test_refresh_rotates_cookie_and_logout_remains_origin_checked(self):
        user_id = ObjectId()
        user = {
            "_id": user_id,
            "email": "farmer@example.com",
            "password_hash": hash_password(PASSWORD),
            "role": "user",
            "status": "active",
            "created_at": datetime.now(timezone.utc),
        }
        family_id = "test-family"
        self.users.find_one.return_value = user
        self.sessions.insert_one.return_value.inserted_id = ObjectId()
        self.sessions.find_one_and_update.return_value = {
            "user_id": user_id,
            "family_id": family_id,
        }
        raw_refresh = "existing-refresh-token"

        with patch("app.main.setup_database"):
            with TestClient(app) as client:
                client.cookies.set("soil_refresh", raw_refresh, path="/api/auth")
                response = client.post(
                    "/api/auth/refresh", headers={"Origin": ORIGIN}
                )
                self.assertEqual(response.status_code, 200)
                self.assertNotEqual(response.cookies.get("soil_refresh"), raw_refresh)

                logout = client.post("/api/auth/logout", headers={"Origin": ORIGIN})

        self.assertEqual(logout.status_code, 200)
        self.assertEqual(logout.json(), {"status": "success"})
        self.sessions.update_many.assert_called()

    def test_refresh_reuse_revokes_the_token_family(self):
        self.sessions.find_one_and_update.return_value = None
        self.sessions.find_one.return_value = {
            "family_id": "reused-family",
            "status": "rotated",
        }
        with patch("app.main.setup_database"):
            with TestClient(app) as client:
                client.cookies.set(
                    "soil_refresh", "replayed-refresh-token", path="/api/auth"
                )
                response = client.post(
                    "/api/auth/refresh", headers={"Origin": ORIGIN}
                )

        self.assertEqual(response.status_code, 401)
        self.sessions.update_many.assert_called_once()

    def test_role_dependency_rejects_non_admin_user(self):
        from app.features.auth.dependencies import require_roles

        dependency = require_roles(UserRole.ADMIN)
        user = UserResponse(
            id=str(ObjectId()),
            email="farmer@example.com",
            role=UserRole.USER,
            created_at=__import__("datetime").datetime.now(
                __import__("datetime").timezone.utc
            ),
        )
        with self.assertRaises(HTTPException) as context:
            dependency(user=user)
        self.assertEqual(context.exception.status_code, 403)

    def test_current_user_endpoint_requires_and_returns_authenticated_profile(self):
        user_id = ObjectId()
        family_id = "current-user-family"
        self.users.find_one.return_value = {
            "_id": user_id,
            "email": "farmer@example.com",
            "role": "user",
            "status": "active",
            "created_at": datetime.now(timezone.utc),
        }
        self.sessions.find_one.return_value = {"family_id": family_id}
        token = make_access_token(str(user_id), family_id)

        unauthorized = self.request("get", "/api/auth/me")
        authorized = self.request(
            "get",
            "/api/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )

        self.assertEqual(unauthorized.status_code, 401)
        self.assertEqual(authorized.status_code, 200)
        self.assertEqual(authorized.json()["email"], "farmer@example.com")
        self.assertEqual(authorized.json()["role"], "user")

    def test_refresh_rejects_untrusted_origin(self):
        response = self.request(
            "post",
            "/api/auth/refresh",
            headers={"Origin": "https://not-allowed.example"},
        )
        self.assertEqual(response.status_code, 403)

    def test_invalid_cookie_security_setting_fails_explicitly(self):
        with patch.dict(os.environ, {"AUTH_COOKIE_SECURE": "maybe"}):
            with self.assertRaises(RuntimeError):
                refresh_cookie_secure()

    def test_soil_sample_ingestion_stays_public(self):
        sample = SoilSample(
            sampleId="KG-AUTH-TEST",
            sensorData={"ph": 6.4, "nitrogen": 42, "phosphorus": 28, "potassium": 55},
        )
        with patch(
            "app.features.soil_health.router.service.save_sample",
            return_value=sample,
        ):
            response = self.request(
                "post",
                "/api/soil-health/samples",
                json=sample.model_dump(mode="json"),
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["sampleId"], "KG-AUTH-TEST")

    def test_auth_indexes_are_added_without_removing_soil_indexes(self):
        soil_collection = MagicMock()
        users_collection = MagicMock()
        sessions_collection = MagicMock()
        db = MagicMock()
        db.__getitem__.side_effect = {
            "soil_samples": soil_collection,
            "users": users_collection,
            "auth_sessions": sessions_collection,
        }.__getitem__

        with patch("app.database.get_database", return_value=db):
            database.setup_database()

        soil_collection.create_index.assert_any_call("sampleId", unique=True)
        soil_collection.create_index.assert_any_call("timestamp")
        users_collection.create_index.assert_called_once_with("email", unique=True)
        sessions_collection.create_index.assert_any_call("token_hash", unique=True)
        sessions_collection.create_index.assert_any_call(
            "expires_at", expireAfterSeconds=0
        )


if __name__ == "__main__":
    unittest.main()
