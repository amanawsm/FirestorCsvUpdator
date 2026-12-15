<div align="center">

# FirestorCsvUpdator

**Batch-ingest CSV datasets into Google Cloud Firestore and link related NoSQL documents with Python.**

[![CI](https://github.com/amanawsm/FirestorCsvUpdator/actions/workflows/ci.yml/badge.svg)](https://github.com/amanawsm/FirestorCsvUpdator/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Firebase Admin SDK](https://img.shields.io/badge/firebase--admin-7.8%2B-FFCA28?logo=firebase&logoColor=black)](https://firebase.google.com/docs/admin/setup)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Security Policy](https://img.shields.io/badge/Security-Policy-blue.svg)](SECURITY.md)

</div>

---

## Overview

**FirestorCsvUpdator** is a lightweight Python CLI toolkit for transforming flat CSV datasets into structured Google Cloud Firestore collections and enriching documents with embedded sub-documents.

It ships with two sample Chicago business datasets in [`data-subsets/`](data-subsets/) and demonstrates practical NoSQL patterns:

- **Sparse Document Modeling** — Empty CSV cells are omitted so Firestore documents store only meaningful fields.
- **Nested Object Grouping** — Flat columns like `OWNER_FIRST_NAME`, `OWNER_LAST_NAME`, `ADDRESS`, `CITY`, `STATE`, and `ZIP_CODE` are automatically grouped under `OWNER_FULL_NAME` and `BUSINESS_ADDRESS`.
- **Automatic Timestamp Parsing** — ISO-8601 date strings (`YYYY-MM-DDTHH:MM:SS`) are converted into timezone-aware UTC `datetime` objects.
- **Firestore Batch Commits** — Writes and updates are chunked into batches of up to 499 operations (staying safely under Firestore's 500-operation batch limit).
- **Cached Sub-Document Linking** — Matches `business-licences` to `business-owners` by `ACCOUNT_NUMBER` using an in-memory lookup cache and batched updates.
- **Dry-Run Validation** — Parse and validate CSV schemas and document IDs locally before touching Firestore.

---

## Project Structure

```text
FirestorCsvUpdator/
├── .github/
│   ├── workflows/ci.yml        # Automated pytest + pip-audit CI
│   └── dependabot.yml          # Weekly dependency & action security updates
├── data-subsets/
│   ├── business-licences-subset-utf-8.csv
│   └── business-owners-subset-utf-8.csv
├── dbms/
│   ├── __init__.py
│   ├── connection.py           # Credential resolution & Firestore client setup
│   ├── write-csv.py            # Batch CSV-to-Firestore uploader CLI
│   └── update-sub-document.py  # Embeds matching owner records into licences
├── tests/
│   └── test_dbms.py            # Unit tests with mocked Firestore client
├── .env.example                # Environment variable template
├── .gitignore
├── LICENSE                     # MIT License
├── pyproject.toml
├── requirements.txt
└── SECURITY.md
```

---

## Quickstart

### 1. Create a virtual environment & install dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

### 2. Configure Firebase credentials

Create a Firebase service account key in the **Firebase Console** (`Project Settings → Service Accounts → Generate new private key`), save it locally (outside Git tracking), and configure `.env`:

```bash
cp .env.example .env
# Edit .env and point GOOGLE_APPLICATION_CREDENTIALS to your JSON key file
```

> [!CAUTION]
> Never commit `serviceCredentials.json`, `.env`, or any private key file to version control. Both `.gitignore` and `SECURITY.md` are configured to help prevent accidental leaks.

### 3. Verify your Firestore connection

```bash
python dbms/connection.py
```

---

## Usage

### Upload a CSV file to Firestore

Validate locally first with `--dry-run`:

```bash
python dbms/write-csv.py --dry-run
```

Upload the default `business-licences` dataset:

```bash
python dbms/write-csv.py
```

Upload `business-owners` or any custom CSV collection:

```bash
python dbms/write-csv.py \
  --csv data-subsets/business-owners-subset-utf-8.csv \
  --collection business-owners \
  --id-field ACCOUNT_NUMBER
```

<details>
<summary>All <code>write-csv.py</code> CLI options</summary>

| Flag | Default | Description |
| --- | --- | --- |
| `--csv` | `data-subsets/business-licences-subset-utf-8.csv` | Path to the input UTF-8 CSV file |
| `--collection` | `business-licences` | Target Firestore collection name |
| `--id-field` | Auto (`ID` / `ACCOUNT_NUMBER`) | Normalized `UPPER_SNAKE_CASE` column to use as document ID |
| `--batch-size` | `499` | Operations per Firestore batch commit (`1`–`500`) |
| `--credentials` | Env / `serviceCredentials.json` | Optional path to service account JSON |
| `--dry-run` | `false` | Parse and validate CSV without writing to Firestore |

</details>

### Link owner sub-documents into licences

Embed each matching `business-owners` record under `BUSINESS_OWNER` on every `business-licences` document:

```bash
python dbms/update-sub-document.py
```

Supports `--licences-collection`, `--owners-collection`, `--batch-size`, `--credentials`, and `--dry-run`.

---

## Development & Security

Run the test suite locally:

```bash
pip install pytest pip-audit
pytest -v
pip-audit -r requirements.txt
```

- **Automated CI**: Every push and pull request runs `pytest` across Python `3.11`, `3.12`, and `3.13`, plus `pip-audit` vulnerability scanning.
- **Dependabot**: Weekly automated checks for `pip` and `github-actions` updates.
- **Security Reporting**: See [SECURITY.md](SECURITY.md) for responsible disclosure and credential hygiene guidelines.

---

## License

This project is licensed under the **MIT License** — see [LICENSE](LICENSE) for details.
