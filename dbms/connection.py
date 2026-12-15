"""Firebase Admin & Firestore connection helpers.

Credentials are resolved from environment variables or a local service account
JSON file—never hardcoded in source control.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

import firebase_admin
from dotenv import load_dotenv
from firebase_admin import credentials, firestore

logger = logging.getLogger(__name__)

DEFAULT_CREDENTIALS_FILE = "serviceCredentials.json"


def resolve_credentials_path(
    credentials_path: str | Path | None = None,
) -> Path:
    """Resolve and validate the path to the Firebase service account JSON file.

    Resolution order:
    1. Explicit ``credentials_path`` argument
    2. ``FIREBASE_CREDENTIALS_PATH`` environment variable
    3. ``GOOGLE_APPLICATION_CREDENTIALS`` environment variable
    4. ``./serviceCredentials.json`` in the current working directory
    """
    load_dotenv()

    candidate = (
        credentials_path
        or os.getenv("FIREBASE_CREDENTIALS_PATH")
        or os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
        or DEFAULT_CREDENTIALS_FILE
    )
    resolved = Path(candidate).expanduser().resolve()

    if not resolved.is_file():
        raise FileNotFoundError(
            f"Firebase service account file not found at '{resolved}'. "
            "Set GOOGLE_APPLICATION_CREDENTIALS or FIREBASE_CREDENTIALS_PATH "
            "in your environment or .env file."
        )

    return resolved


def get_firestore_client(
    credentials_path: str | Path | None = None,
    project_id: str | None = None,
):
    """Initialize Firebase Admin (if needed) and return a Firestore client."""
    if not firebase_admin._apps:
        resolved_path = resolve_credentials_path(credentials_path)
        cred = credentials.Certificate(str(resolved_path))

        effective_project_id = project_id or os.getenv("FIREBASE_PROJECT_ID")
        options = {"projectId": effective_project_id} if effective_project_id else None

        firebase_admin.initialize_app(cred, options=options)
        logger.info("Initialized Firebase Admin SDK using credentials at %s", resolved_path)

    return firestore.client()


def main() -> None:
    """Verify that Firestore credentials are valid and a client can be created."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    client = get_firestore_client()
    logger.info("Connected to Firestore project: %s", client.project)


if __name__ == "__main__":
    main()
