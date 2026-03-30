"""
Tests for authentication (login, register, logout).

TDD: Written before the auth blueprint to define expected behaviour.
"""

import pytest
from models import db, User


class TestRegister:
    def test_register_page_loads(self, client):
        """GET /auth/register returns 200."""
        resp = client.get("/auth/register")
        assert resp.status_code == 200

    def test_register_creates_user(self, app, client):
        """POST /auth/register with valid data creates a user and logs in."""
        resp = client.post("/auth/register", data={
            "username": "newuser",
            "password": "secret123",
        }, follow_redirects=True)
        assert resp.status_code == 200

        with app.app_context():
            user = User.query.filter_by(username="newuser").first()
            assert user is not None

    def test_register_rejects_short_password(self, client):
        """Passwords shorter than 6 chars are rejected."""
        resp = client.post("/auth/register", data={
            "username": "newuser",
            "password": "abc",
        }, follow_redirects=True)
        assert b"at least 6 characters" in resp.data

    def test_register_rejects_duplicate_username(self, app, client):
        """Duplicate usernames are rejected."""
        with app.app_context():
            user = User(username="taken")
            user.set_password("secret123")
            db.session.add(user)
            db.session.commit()

        resp = client.post("/auth/register", data={
            "username": "taken",
            "password": "secret123",
        }, follow_redirects=True)
        assert b"already taken" in resp.data


class TestLogin:
    def test_login_page_loads(self, client):
        """GET /auth/login returns 200."""
        resp = client.get("/auth/login")
        assert resp.status_code == 200

    def test_login_with_valid_credentials(self, app, client):
        """Valid credentials log the user in and redirect to dashboard."""
        with app.app_context():
            user = User(username="alice")
            user.set_password("correct")
            db.session.add(user)
            db.session.commit()

        resp = client.post("/auth/login", data={
            "username": "alice",
            "password": "correct",
        }, follow_redirects=True)
        assert resp.status_code == 200

    def test_login_with_bad_password(self, app, client):
        """Invalid password shows an error."""
        with app.app_context():
            user = User(username="alice")
            user.set_password("correct")
            db.session.add(user)
            db.session.commit()

        resp = client.post("/auth/login", data={
            "username": "alice",
            "password": "wrong",
        }, follow_redirects=True)
        assert b"Invalid" in resp.data


class TestLogout:
    def test_logout_redirects_to_login(self, auth_client):
        """Logging out redirects to the login page."""
        resp = auth_client.get("/auth/logout", follow_redirects=True)
        assert resp.status_code == 200


class TestProtectedRoutes:
    def test_dashboard_requires_login(self, client):
        """Unauthenticated users are redirected from the dashboard."""
        resp = client.get("/")
        assert resp.status_code == 302  # redirect to login
