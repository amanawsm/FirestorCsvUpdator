# Security Policy

## Supported Versions

Only the latest state of the `master` branch and current dependency pins in `requirements.txt` receive security updates.

| Version | Supported |
| --- | --- |
| `master` (latest) | :white_check_mark: |
| Older commits | :x: |

## Credential & Secret Hygiene

- **Never commit** Firebase service account JSON files (`serviceCredentials.json`, `*firebase-adminsdk*.json`), `.env` files, or API keys to this repository.
- Configure credentials via `GOOGLE_APPLICATION_CREDENTIALS` or `FIREBASE_CREDENTIALS_PATH` in a local `.env` file (see `.env.example`).
- Rotate any service account key immediately if it is accidentally exposed, and use least-privilege IAM roles (e.g., `roles/datastore.user` for Firestore-only access).

## Reporting a Vulnerability

If you discover a security vulnerability in this repository or its dependencies:

1. **Do not** open a public GitHub issue with sensitive details or exploit steps.
2. Report it privately via [GitHub Security Advisories](https://github.com/amanawsm/FirestorCsvUpdator/security/advisories/new) or by contacting the maintainer directly.
3. Include a description of the issue, steps to reproduce, and any suggested remediation.

We aim to acknowledge reports within 48 hours and release a fix or mitigation as soon as possible.
