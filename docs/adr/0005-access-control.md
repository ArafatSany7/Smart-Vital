# ADR 5: Server-side sign-in, patient-level access control and an access log

**Status:** accepted
**Date:** 28 November 2026

## Context
R5 requires patient data to be stored securely and access-controlled: clinicians may only view their own patients. R7 requires due regard for UK GDPR, under which health data is special category data. The dashboard's sign-in was a mock that ran in the browser, so it showed the intended behaviour but secured nothing.

## Options considered
- JSON Web Tokens, which are signed and need no server lookup, against random tokens stored on the server, which need a lookup but can be revoked.
- Password hashing: bcrypt or argon2, which add a dependency, against scrypt from Python's standard library.
- For a patient who is not yours: answer 404 for a patient who does not exist and 403 for someone else's, or answer the same for both.

## Decision
- **Sign-in:** `POST /auth/login` checks the password against a **scrypt** hash with a random salt per clinician (`app/security.py`). A wrong password and an unknown email get the same answer, and an unknown email still runs a dummy hash, so the response does not reveal which accounts exist.
- **Sessions:** a random 256-bit token, stored only as its SHA-256 hash, valid for 8 hours and deleted at sign-out. A stolen database does not reveal live tokens.
- **Access control in one place:** every patient route goes through `own_patient`, which refuses with **HTTP 403 "This patient is not on your list"** unless the patient is assigned to the signed-in clinician. A patient that does not exist gets exactly the same answer. Alerts, the live feed and thresholds are filtered the same way, and only the assigned clinician can acknowledge an alert or change a threshold.
- **Access log:** every view, change, sign-in and refusal is recorded with who, which patient, what and when (`access_log` table).
- **Devices** need a key (`X-Device-Key`) to post readings over HTTP. Secrets live in `.env`, which git ignores; `.env.example` shows the names.

## Evidence
`tests/test_api.py`:
- Each clinician sees only their own 20 patients, with no overlap.
- Another clinician's patient is refused with 403 on every route, and a patient that does not exist gets the same answer.
- Refusals are logged.
- A wrong password and an unknown email get identical answers.
- Requests without a valid token get 401, and signing out ends the session.
- Readings need the device key.
- Another clinician cannot acknowledge an alert.
- A threshold change records who made it and when.

## Consequences
- **Better:** access control is now enforced by the server, not just shown by the browser. It can be audited, sessions can be revoked, and passwords and tokens are never stored in plain text.
- **Worse:**
  - The demo accounts share one demo password.
  - There is no account lockout or rate limiting, no multi-factor sign-in and no roles beyond "clinician".
  - There is no encryption at rest beyond the operating system's.
  - The access log is in the same database it audits.
  - A real deployment would use the trust's single sign-on or NHS Care Identity Service, rate limits, and an append-only audit store.
