"""
Shared pytest fixtures for all tests.

Creates a fresh in-memory database and Flask test client for each test function,
ensuring complete isolation between tests.
"""

import pytest
from app import create_app
from models import db, User


@pytest.fixture
def app():
    """Create a Flask app with an in-memory test database."""
    app = create_app("config.TestConfig")
    with app.app_context():
        db.create_all()
        yield app
        db.session.rollback()
        db.drop_all()


@pytest.fixture
def client(app):
    """A Flask test client for making HTTP requests."""
    return app.test_client()


@pytest.fixture
def auth_client(app, client):
    """A test client with an authenticated user session."""
    with app.app_context():
        user = User(username="testuser")
        user.set_password("testpass123")
        db.session.add(user)
        db.session.commit()

        # Log in
        client.post("/auth/login", data={
            "username": "testuser",
            "password": "testpass123",
        }, follow_redirects=True)

    return client
