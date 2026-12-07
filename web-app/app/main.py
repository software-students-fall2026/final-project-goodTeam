"""Web app that lists items and asks the API service to add them."""

import os

import requests
from flask import Flask, redirect, render_template, request, url_for
from pymongo import MongoClient


def get_database():
    """Return the application database named in MONGO_URI."""
    client = MongoClient(os.environ["MONGO_URI"], serverSelectionTimeoutMS=5000)
    return client.get_default_database()


def send_item(api_url, message):
    """Ask the API to store a message and return whether it succeeded."""
    try:
        response = requests.post(
            f"{api_url}/items", json={"message": message}, timeout=10
        )
    except requests.RequestException:
        return False
    return response.status_code == 201


def create_app(database=None):
    """Create the Flask app."""
    app = Flask(__name__)
    database = database if database is not None else get_database()
    api_url = os.environ.get("API_URL", "http://localhost:8000")

    @app.get("/")
    def index():
        items = database.items.find().sort("created_at", -1).limit(10)
        return render_template(
            "index.html", items=list(items), failed="failed" in request.args
        )

    @app.post("/items")
    def add_item():
        if send_item(api_url, request.form.get("message", "")):
            return redirect(url_for("index"))
        return redirect(url_for("index", failed=1))

    return app
