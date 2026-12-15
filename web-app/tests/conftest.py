"""Fixtures shared by every test in the web app."""

import mongomock
import pytest

from app import main


@pytest.fixture(name="database")
def database_fixture():
    """Return an in-memory Mongo database."""
    return mongomock.MongoClient().db


@pytest.fixture(name="app")
def app_fixture(database, monkeypatch):
    """Return the Flask app backed by the in-memory database."""
    monkeypatch.setenv("SECRET_KEY", "test-secret-key")
    return main.create_app(database)


@pytest.fixture(name="client")
def client_fixture(app):
    """Return a test client for the app."""
    return app.test_client()


@pytest.fixture(name="login")
def login_fixture():
    """Return login(client, database): create a user, log in, return the id."""

    def login(client, database, username="tester"):
        user_id = database.users.insert_one({"username": username}).inserted_id
        with client.session_transaction() as session:
            session["user_id"] = str(user_id)
        return str(user_id)

    return login
