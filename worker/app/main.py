"""Runs the worker: checks the due monitors every few seconds until stopped."""

import logging
import os
import signal
import threading
from datetime import datetime, timezone

from pymongo import MongoClient
from pymongo.errors import PyMongoError

from app.runner import ensure_indexes, run_once

SECONDS_BETWEEN_ROUNDS = 10

logger = logging.getLogger(__name__)


def get_database():
    """Return the application database named in MONGO_URI."""
    client = MongoClient(os.environ["MONGO_URI"], serverSelectionTimeoutMS=5000)
    return client.get_default_database()


def run_until_stopped(database, stop):
    """Run a round, wait and repeat; a database error only skips that round."""
    while not stop.is_set():
        try:
            run_once(database, datetime.now(timezone.utc))
        except PyMongoError:
            logger.exception("Database error, trying again next round")
        stop.wait(SECONDS_BETWEEN_ROUNDS)


def main():
    """Connect, create the indexes and check monitors until SIGTERM or SIGINT."""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    database = get_database()
    ensure_indexes(database)
    logger.info("Worker started")
    run_until_stopped(database, stop)
    logger.info("Worker stopped")


if __name__ == "__main__":
    main()
