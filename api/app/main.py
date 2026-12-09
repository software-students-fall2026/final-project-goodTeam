"""API service that writes dummy items to MongoDB."""

import os
from datetime import datetime, timezone

from flask import Flask, jsonify, request
from pymongo import MongoClient


def get_database():
    """Return the application database named in MONGO_URI."""
    client = MongoClient(os.environ["MONGO_URI"], serverSelectionTimeoutMS=5000)
    return client.get_default_database()


def create_app(database=None):
    """Create the Flask app."""
    app = Flask(__name__)
    database = database if database is not None else get_database()

    @app.get("/health")
    def health():
        return jsonify(status="ok")

    @app.post("/items")
    def create_item():
        payload = request.get_json(silent=True)
        message = payload.get("message") if isinstance(payload, dict) else None
        if not isinstance(message, str) or not message.strip():
            return jsonify(error="message is required"), 400
        result = database.items.insert_one(
            {"message": message.strip(), "created_at": datetime.now(timezone.utc)}
        )
        return jsonify(id=str(result.inserted_id)), 201

    return app
