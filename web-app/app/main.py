"""Creates the PulseCheck web app."""

import os

from flask import Flask
from pymongo import MongoClient

from app import auth, demo, insights, monitors
from app.common import current_user


def connect_database():
    """Return the application database named in MONGO_URI."""
    client = MongoClient(os.environ["MONGO_URI"], serverSelectionTimeoutMS=5000)
    return client.get_default_database()


def create_app(database=None):
    """Create the Flask app; SECRET_KEY must be set in the environment."""
    secret_key = os.environ.get("SECRET_KEY")
    if not secret_key:
        raise RuntimeError("SECRET_KEY is not set; add it to .env")
    app = Flask(__name__)
    app.config["SECRET_KEY"] = secret_key
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["DATABASE"] = database if database is not None else connect_database()
    app.config["DATABASE"].users.create_index("username", unique=True)

    for module in (auth, monitors, insights, demo):
        app.register_blueprint(module.bp)
    app.context_processor(lambda: {"current_user": current_user()})
    return app
