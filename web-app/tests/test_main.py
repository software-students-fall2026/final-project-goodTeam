"""Tests for the app factory."""

import mongomock
import pytest
from pymongo.errors import DuplicateKeyError

from app import main


def test_create_app_stores_database_and_secret_key(app, database):
    """The database and secret key are stored in the app config."""
    assert app.config["DATABASE"] is database
    assert app.config["SECRET_KEY"] == "test-secret-key"


@pytest.mark.parametrize("value", [None, ""])
def test_create_app_requires_secret_key(monkeypatch, database, value):
    """A missing or empty SECRET_KEY stops the app from starting."""
    monkeypatch.delenv("SECRET_KEY", raising=False)
    if value is not None:
        monkeypatch.setenv("SECRET_KEY", value)

    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        main.create_app(database)


def test_create_app_registers_every_blueprint(app):
    """Every workstream and the account settings have a blueprint registered."""
    assert set(app.blueprints) == {"auth", "account", "monitors", "insights", "demo"}


@pytest.mark.usefixtures("app")
def test_usernames_are_unique(database):
    """The unique index rejects a second user with the same name."""
    assert database.users.index_information()["username_1"]["unique"] is True
    database.users.insert_one({"username": "sam"})

    with pytest.raises(DuplicateKeyError):
        database.users.insert_one({"username": "sam"})


def test_create_app_connects_using_mongo_uri(monkeypatch):
    """Without a database argument, MONGO_URI is used."""
    monkeypatch.setattr(main, "MongoClient", mongomock.MongoClient)
    monkeypatch.setenv("MONGO_URI", "mongodb://localhost/envdb")
    monkeypatch.setenv("SECRET_KEY", "test-secret-key")

    app = main.create_app()

    assert app.config["DATABASE"].name == "envdb"


def test_create_app_twice_on_the_same_database(app, database):
    """Creating the app again is fine because the index already exists."""
    assert main.create_app(database) is not app


def test_session_cookie_is_not_sent_on_cross_site_posts(app):
    """The session cookie uses SameSite=Lax, which blocks cross-site form posts."""
    assert app.config["SESSION_COOKIE_SAMESITE"] == "Lax"
