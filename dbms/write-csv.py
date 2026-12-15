"""Batch-upload CSV records into a Google Cloud Firestore collection."""

from __future__ import annotations

import argparse
import csv
import logging
from collections.abc import Iterator, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TypeVar

try:
    from dbms.connection import get_firestore_client
except ImportError:  # Allow running directly as `python dbms/write-csv.py`
    from connection import get_firestore_client

logger = logging.getLogger(__name__)

T = TypeVar("T")

DEFAULT_CSV_PATH = "data-subsets/business-licences-subset-utf-8.csv"
DEFAULT_COLLECTION = "business-licences"
MAX_FIRESTORE_BATCH_SIZE = 500
DEFAULT_BATCH_SIZE = 499

NAME_FIELDS = frozenset({"OWNER_FIRST_NAME", "OWNER_MIDDLE_INITIAL", "OWNER_LAST_NAME"})
ADDRESS_FIELDS = frozenset({"CITY", "STATE", "ZIP_CODE", "ADDRESS"})
DEFAULT_ID_FIELDS = {
    "business-owners": "ACCOUNT_NUMBER",
    "business-licences": "ID",
}


def batch_iterable(iterable: Sequence[T], batch_size: int = DEFAULT_BATCH_SIZE) -> Iterator[Sequence[T]]:
    """Yield slices of ``iterable`` up to ``batch_size`` items (max 500 for Firestore)."""
    if not 1 <= batch_size <= MAX_FIRESTORE_BATCH_SIZE:
        raise ValueError(
            f"batch_size must be between 1 and {MAX_FIRESTORE_BATCH_SIZE}, got {batch_size}"
        )

    total = len(iterable)
    for start in range(0, total, batch_size):
        yield iterable[start : min(start + batch_size, total)]


def normalize_header(header: str) -> str:
    """Normalize a CSV column header to UPPER_SNAKE_CASE."""
    return header.strip().upper().replace(" ", "_")


def parse_value(item: str) -> Any:
    """Parse known string formats (e.g. ISO-8601 timestamps) into native Python types."""
    if len(item) == 19 and item[10] == "T":
        try:
            return datetime.strptime(item, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
        except ValueError:
            logger.warning("Could not parse timestamp value %r; keeping as string", item)
    return item


def row_to_document(
    headers: Sequence[str],
    row: Sequence[str],
    name_fields: frozenset[str] = NAME_FIELDS,
    address_fields: frozenset[str] = ADDRESS_FIELDS,
) -> dict[str, Any]:
    """Transform a single CSV row into a structured Firestore document dictionary."""
    doc: dict[str, Any] = {}

    for idx, raw_value in enumerate(row):
        if idx >= len(headers) or raw_value == "":
            continue

        field_name = headers[idx]
        value = parse_value(raw_value)

        if field_name in name_fields:
            doc.setdefault("OWNER_FULL_NAME", {})[field_name] = value
        elif field_name in address_fields:
            doc.setdefault("BUSINESS_ADDRESS", {})[field_name] = value
        else:
            doc[field_name] = value

    return doc


def load_csv_documents(file_path: str | Path) -> list[dict[str, Any]]:
    """Read a UTF-8 CSV file and convert each row into a Firestore document dict."""
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"CSV file not found: {path}")

    documents: list[dict[str, Any]] = []
    headers: list[str] = []

    with path.open(mode="r", encoding="utf-8", newline="") as csv_file:
        csv_reader = csv.reader(csv_file, delimiter=",")
        for line_number, row in enumerate(csv_reader):
            if line_number == 0:
                headers = [normalize_header(h) for h in row]
            else:
                documents.append(row_to_document(headers, row))

    logger.info("Processed %d data rows from %s", len(documents), path)
    return documents


def resolve_document_id(
    document: dict[str, Any],
    collection_name: str,
    id_field: str | None = None,
) -> str | None:
    """Determine the Firestore document ID for a record, or None for auto-ID."""
    effective_field = id_field if id_field is not None else DEFAULT_ID_FIELDS.get(collection_name)
    if effective_field is None:
        return None

    raw_id = document.get(effective_field)
    if raw_id is None or str(raw_id).strip() == "":
        raise ValueError(
            f"Missing or empty document ID field '{effective_field}' for collection '{collection_name}'"
        )
    return str(raw_id)


def upload_documents(
    store: Any,
    documents: Sequence[dict[str, Any]],
    collection_name: str,
    id_field: str | None = None,
    batch_size: int = DEFAULT_BATCH_SIZE,
    dry_run: bool = False,
) -> int:
    """Write documents to Firestore in batches and return the total count written."""
    written = 0
    collection_ref = store.collection(collection_name)

    for chunk in batch_iterable(documents, batch_size=batch_size):
        if dry_run:
            for item in chunk:
                resolve_document_id(item, collection_name, id_field=id_field)
            written += len(chunk)
            continue

        batch = store.batch()
        for item in chunk:
            doc_id = resolve_document_id(item, collection_name, id_field=id_field)
            doc_ref = collection_ref.document(doc_id) if doc_id else collection_ref.document()
            batch.set(doc_ref, item)
        batch.commit()
        written += len(chunk)

    logger.info(
        "%s %d documents into collection '%s'",
        "Validated (dry-run)" if dry_run else "Uploaded",
        written,
        collection_name,
    )
    return written


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Upload a CSV file to a Google Cloud Firestore collection in batches."
    )
    parser.add_argument(
        "--csv",
        default=DEFAULT_CSV_PATH,
        help=f"Path to the input CSV file (default: {DEFAULT_CSV_PATH})",
    )
    parser.add_argument(
        "--collection",
        default=DEFAULT_COLLECTION,
        help=f"Target Firestore collection name (default: {DEFAULT_COLLECTION})",
    )
    parser.add_argument(
        "--id-field",
        default=None,
        help="CSV column (UPPER_SNAKE_CASE) to use as the Firestore document ID",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=DEFAULT_BATCH_SIZE,
        help=f"Documents per Firestore batch commit, 1-500 (default: {DEFAULT_BATCH_SIZE})",
    )
    parser.add_argument(
        "--credentials",
        default=None,
        help="Optional path to Firebase service account JSON file",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Parse and validate CSV records without writing to Firestore",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> None:
    """CLI entry point."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = parse_args(argv)
    documents = load_csv_documents(args.csv)

    if args.dry_run:
        # Validate document IDs locally without requiring live Firestore credentials
        for doc in documents:
            resolve_document_id(doc, args.collection, id_field=args.id_field)
        logger.info(
            "Dry-run succeeded: %d documents ready for collection '%s'",
            len(documents),
            args.collection,
        )
        return

    store = get_firestore_client(credentials_path=args.credentials)
    upload_documents(
        store,
        documents,
        collection_name=args.collection,
        id_field=args.id_field,
        batch_size=args.batch_size,
    )


if __name__ == "__main__":
    main()
