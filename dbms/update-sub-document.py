"""Embed matching business-owner records into business-licence Firestore documents."""

from __future__ import annotations

import argparse
import logging
from collections.abc import Sequence
from typing import Any

try:
    from dbms.connection import get_firestore_client
except ImportError:  # Allow running directly as `python dbms/update-sub-document.py`
    from connection import get_firestore_client

logger = logging.getLogger(__name__)

DEFAULT_LICENCES_COLLECTION = "business-licences"
DEFAULT_OWNERS_COLLECTION = "business-owners"
MAX_FIRESTORE_BATCH_SIZE = 500
DEFAULT_BATCH_SIZE = 499


def link_owners_to_licences(
    store: Any,
    licences_collection: str = DEFAULT_LICENCES_COLLECTION,
    owners_collection: str = DEFAULT_OWNERS_COLLECTION,
    batch_size: int = DEFAULT_BATCH_SIZE,
    dry_run: bool = False,
) -> int:
    """Look up each licence's owner by ACCOUNT_NUMBER and embed it under BUSINESS_OWNER."""
    if not 1 <= batch_size <= MAX_FIRESTORE_BATCH_SIZE:
        raise ValueError(
            f"batch_size must be between 1 and {MAX_FIRESTORE_BATCH_SIZE}, got {batch_size}"
        )

    licences_ref = store.collection(licences_collection)
    owners_ref = store.collection(owners_collection)

    owner_cache: dict[str, dict[str, Any] | None] = {}
    pending_updates: list[tuple[Any, dict[str, Any]]] = []
    update_count = 0

    for licence in licences_ref.stream():
        licence_data = licence.to_dict() or {}
        account_number = licence_data.get("ACCOUNT_NUMBER")
        if not account_number:
            logger.debug("Skipping licence %s with missing ACCOUNT_NUMBER", licence.id)
            continue

        cache_key = str(account_number)
        if cache_key not in owner_cache:
            matches = list(owners_ref.where("ACCOUNT_NUMBER", "==", account_number).stream())
            owner_cache[cache_key] = matches[0].to_dict() if matches else None

        owner_doc = owner_cache[cache_key]
        if owner_doc is None:
            continue

        pending_updates.append((licences_ref.document(licence.id), owner_doc))
        update_count += 1

        if len(pending_updates) >= batch_size:
            _commit_updates(store, pending_updates, dry_run=dry_run)
            pending_updates.clear()

    if pending_updates:
        _commit_updates(store, pending_updates, dry_run=dry_run)

    logger.info(
        "%s %d licence documents with BUSINESS_OWNER sub-documents",
        "Matched (dry-run)" if dry_run else "Updated",
        update_count,
    )
    return update_count


def _commit_updates(
    store: Any,
    updates: Sequence[tuple[Any, dict[str, Any]]],
    dry_run: bool = False,
) -> None:
    """Commit a batch of BUSINESS_OWNER updates to Firestore."""
    if dry_run:
        return

    batch = store.batch()
    for doc_ref, owner_doc in updates:
        batch.update(doc_ref, {"BUSINESS_OWNER": owner_doc})
    batch.commit()


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Embed matching owner records into business-licence Firestore documents."
    )
    parser.add_argument(
        "--licences-collection",
        default=DEFAULT_LICENCES_COLLECTION,
        help=f"Target licences collection (default: {DEFAULT_LICENCES_COLLECTION})",
    )
    parser.add_argument(
        "--owners-collection",
        default=DEFAULT_OWNERS_COLLECTION,
        help=f"Source owners collection (default: {DEFAULT_OWNERS_COLLECTION})",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=DEFAULT_BATCH_SIZE,
        help=f"Updates per Firestore batch commit, 1-500 (default: {DEFAULT_BATCH_SIZE})",
    )
    parser.add_argument(
        "--credentials",
        default=None,
        help="Optional path to Firebase service account JSON file",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Query and match records without writing updates to Firestore",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> None:
    """CLI entry point."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = parse_args(argv)
    store = get_firestore_client(credentials_path=args.credentials)
    link_owners_to_licences(
        store,
        licences_collection=args.licences_collection,
        owners_collection=args.owners_collection,
        batch_size=args.batch_size,
        dry_run=args.dry_run,
    )


if __name__ == "__main__":
    main()
