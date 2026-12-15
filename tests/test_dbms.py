"""Unit tests for the Firestore CSV uploader and sub-document linker."""

from __future__ import annotations

import importlib.util
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from dbms.connection import resolve_credentials_path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_module(name: str, relative_path: str):
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / relative_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


write_csv = _load_module("write_csv", "dbms/write-csv.py")
update_sub_doc = _load_module("update_sub_doc", "dbms/update-sub-document.py")


def test_normalize_header():
    assert write_csv.normalize_header("  Owner First Name ") == "OWNER_FIRST_NAME"
    assert write_csv.normalize_header("zip code") == "ZIP_CODE"


def test_parse_value():
    parsed = write_csv.parse_value("2000-12-18T00:00:00")
    assert parsed == datetime(2000, 12, 18, 0, 0, 0, tzinfo=timezone.utc)
    assert write_csv.parse_value("not-a-timestamp") == "not-a-timestamp"
    assert write_csv.parse_value("2000-99-99T00:00:00") == "2000-99-99T00:00:00"


def test_row_to_document_groups_name_and_address():
    headers = ["ID", "OWNER_FIRST_NAME", "OWNER_LAST_NAME", "CITY", "STATE", "EMPTY_COL"]
    row = ["123", "ADA", "LOVELACE", "CHICAGO", "IL", ""]
    doc = write_csv.row_to_document(headers, row)

    assert doc == {
        "ID": "123",
        "OWNER_FULL_NAME": {"OWNER_FIRST_NAME": "ADA", "OWNER_LAST_NAME": "LOVELACE"},
        "BUSINESS_ADDRESS": {"CITY": "CHICAGO", "STATE": "IL"},
    }


def test_load_sample_csv_subsets():
    owners = write_csv.load_csv_documents(REPO_ROOT / "data-subsets/business-owners-subset-utf-8.csv")
    licences = write_csv.load_csv_documents(REPO_ROOT / "data-subsets/business-licences-subset-utf-8.csv")

    assert len(owners) == 22
    assert "OWNER_FULL_NAME" in owners[0]
    assert "ACCOUNT_NUMBER" in owners[0]

    assert len(licences) == 133
    assert "BUSINESS_ADDRESS" in licences[0]
    assert "ID" in licences[0]


def test_batch_iterable_validation():
    assert list(write_csv.batch_iterable([1, 2, 3, 4, 5], batch_size=2)) == [[1, 2], [3, 4], [5]]
    with pytest.raises(ValueError):
        list(write_csv.batch_iterable([1, 2], batch_size=0))
    with pytest.raises(ValueError):
        list(write_csv.batch_iterable([1, 2], batch_size=501))


def test_upload_documents_batches_and_commits():
    mock_store = MagicMock()
    mock_batch = MagicMock()
    mock_store.batch.return_value = mock_batch

    docs = [{"ID": "a1", "NAME": "One"}, {"ID": "a2", "NAME": "Two"}]
    count = write_csv.upload_documents(mock_store, docs, "business-licences", batch_size=1)

    assert count == 2
    assert mock_store.batch.call_count == 2
    assert mock_batch.set.call_count == 2
    assert mock_batch.commit.call_count == 2


def test_link_owners_to_licences_caches_owner_lookups():
    licence_1 = MagicMock()
    licence_1.id = "lic-1"
    licence_1.to_dict.return_value = {"ACCOUNT_NUMBER": "1001"}

    licence_2 = MagicMock()
    licence_2.id = "lic-2"
    licence_2.to_dict.return_value = {"ACCOUNT_NUMBER": "1001"}

    licence_missing = MagicMock()
    licence_missing.id = "lic-3"
    licence_missing.to_dict.return_value = {}

    owner_match = MagicMock()
    owner_match.to_dict.return_value = {"ACCOUNT_NUMBER": "1001", "LEGAL_NAME": "ACME LLC"}

    licences_col = MagicMock()
    licences_col.stream.return_value = [licence_1, licence_2, licence_missing]

    owners_col = MagicMock()
    owners_col.where.return_value.stream.return_value = [owner_match]

    mock_store = MagicMock()
    mock_store.collection.side_effect = lambda name: (
        licences_col if name == "business-licences" else owners_col
    )
    mock_batch = MagicMock()
    mock_store.batch.return_value = mock_batch

    updated = update_sub_doc.link_owners_to_licences(mock_store, batch_size=499)

    assert updated == 2
    # Owner query should only run once for ACCOUNT_NUMBER "1001" thanks to caching
    owners_col.where.assert_called_once_with("ACCOUNT_NUMBER", "==", "1001")
    assert mock_batch.update.call_count == 2
    mock_batch.commit.assert_called_once()


def test_resolve_credentials_path_missing(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        resolve_credentials_path(tmp_path / "nonexistent.json")
