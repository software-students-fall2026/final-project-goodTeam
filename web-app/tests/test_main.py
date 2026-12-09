"""Tests for the web app."""

from datetime import datetime
from types import SimpleNamespace

import mongomock
import pytest
import requests

from app import main


@pytest.fixture(name="database")
def database_fixture():
    """Return an in-memory Mongo database."""
    return mongomock.MongoClient().db


@pytest.fixture(name="client")
def client_fixture(database):
    """Return a test client backed by the in-memory database."""
    return main.create_app(database).test_client()


def test_index_without_items(client):
    """An empty database shows a placeholder."""
    response = client.get("/")

    assert response.status_code == 200
    assert b"No items yet." in response.data


def test_index_lists_newest_first(client, database):
    """Stored items are listed, newest first."""
    database.items.insert_many(
        [
            {"message": "older", "created_at": datetime(2026, 1, 1)},
            {"message": "newer", "created_at": datetime(2026, 1, 2)},
        ]
    )

    body = client.get("/").data

    assert body.index(b"newer") < body.index(b"older")


@pytest.mark.parametrize("saved, location", [(True, "/"), (False, "/?failed=1")])
def test_add_item_redirects(client, monkeypatch, saved, location):
    """The redirect says whether the item was saved."""
    monkeypatch.setattr(main, "send_item", lambda url, message: saved)

    response = client.post("/items", data={"message": "hi"})

    assert response.headers["Location"] == location


def test_index_shows_failure(client):
    """A failed save is reported on the page."""
    assert b"could not be saved" in client.get("/?failed=1").data


@pytest.mark.parametrize("status, expected", [(201, True), (400, False)])
def test_send_item(monkeypatch, status, expected):
    """The message is posted to the API and the status is checked."""
    calls = []

    def fake_post(url, json, timeout):
        calls.append((url, json, timeout))
        return SimpleNamespace(status_code=status)

    monkeypatch.setattr(main.requests, "post", fake_post)

    assert main.send_item("http://api", "hi") is expected
    assert calls == [("http://api/items", {"message": "hi"}, 10)]


def test_send_item_unreachable(monkeypatch):
    """A connection failure counts as not saved."""

    def fail(url, json, timeout):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(main.requests, "post", fail)

    assert main.send_item("http://api", "hi") is False


def test_create_app_connects_using_mongo_uri(monkeypatch):
    """Without a database argument, MONGO_URI is used."""
    monkeypatch.setattr(main, "MongoClient", mongomock.MongoClient)
    monkeypatch.setenv("MONGO_URI", "mongodb://localhost/envdb")

    assert main.get_database().name == "envdb"
    assert main.create_app() is not None
