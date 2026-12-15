"""Tests for the worker service."""

import mongomock
import pytest

from app import main


@pytest.fixture(name="database")
def database_fixture():
    """Return an in-memory Mongo database."""
    return mongomock.MongoClient().db


@pytest.fixture(name="client")
def client_fixture(database):
    """Return a test client backed by the in-memory database."""
    return main.create_app(database).test_client()


def test_health(client):
    """The health endpoint reports ok."""
    assert client.get("/health").get_json() == {"status": "ok"}


def test_create_item_saves_trimmed_message(client, database):
    """A valid item is stored with a timestamp."""
    response = client.post("/items", json={"message": "  hello "})

    assert response.status_code == 201
    item = database.items.find_one()
    assert item["message"] == "hello"
    assert "created_at" in item
    assert response.get_json() == {"id": str(item["_id"])}


@pytest.mark.parametrize("payload", [None, [], {}, {"message": " "}, {"message": 1}])
def test_create_item_rejects_bad_payload(client, database, payload):
    """A missing or empty message is rejected and nothing is stored."""
    response = client.post("/items", json=payload)

    assert response.status_code == 400
    assert database.items.count_documents({}) == 0


def test_create_app_connects_using_mongo_uri(monkeypatch):
    """Without a database argument, MONGO_URI is used."""
    monkeypatch.setattr(main, "MongoClient", mongomock.MongoClient)
    monkeypatch.setenv("MONGO_URI", "mongodb://localhost/envdb")

    assert main.get_database().name == "envdb"
    assert main.create_app() is not None


def test_main_registers_signal_handlers_and_stops(monkeypatch):
    """The idle loop handles SIGTERM and SIGINT and exits once stopped."""
    handlers = {}
    monkeypatch.setattr(
        main.signal,
        "signal",
        lambda number, handler: handlers.update({number: handler}),
    )
    stop = main.threading.Event()
    stop.set()

    main.main(stop)

    assert set(handlers) == {main.signal.SIGTERM, main.signal.SIGINT}


def test_signal_handler_sets_stop_event(monkeypatch):
    """A termination signal sets the stop event."""
    handlers = {}
    monkeypatch.setattr(
        main.signal,
        "signal",
        lambda number, handler: handlers.update({number: handler}),
    )
    stop = main.threading.Event()
    stop.set()
    main.main(stop)
    stop.clear()

    handlers[main.signal.SIGTERM](main.signal.SIGTERM, None)

    assert stop.is_set()
