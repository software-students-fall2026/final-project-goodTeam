"""Creates the PulseCheck web app."""

import os

from flask import Flask, render_template
from pymongo import MongoClient
from pymongo.errors import PyMongoError

from app import account, auth, demo, insights, monitors
from app.common import current_user


def connect_database():
    """Return the application database named in MONGO_URI."""
    client = MongoClient(os.environ["MONGO_URI"], serverSelectionTimeoutMS=5000)
    return client.get_default_database()


def render_error(error):
    """Render the friendly page for a 404, 405 or 500 error."""
    return render_template(f"{error.code}.html"), error.code


def template_user():
    """Give templates the logged-in user, or None if the lookup fails."""
    try:
        return {"current_user": current_user()}
    except PyMongoError:
        return {"current_user": None}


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

    for module in (auth, account, monitors, insights, demo):
        app.register_blueprint(module.bp)
    app.context_processor(template_user)
    for code in (404, 405, 500):
        app.register_error_handler(code, render_error)
    return app
