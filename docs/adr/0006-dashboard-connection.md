# ADR 6: The dashboard reaches the API through its own server and polls once a second

**Status:** accepted
**Date:** 29 November 2026

## Context
Phase D connects the clinician dashboard (ADR 2) to the API (ADR 4). Three questions had to be settled. Where does the sign-in token live in the browser (R5)? How does the dashboard learn about new readings and alerts quickly enough to be "live" (R2, R4)? How does the browser reach the API in development and in containers (R11)? The API must stay the only place that decides who may see which patient.

## Options considered
**Token storage.**
1. The browser calls the API directly and keeps the bearer token in session storage. This is simple, but any script injected into the page could read the token and use it elsewhere.
2. The dashboard's own server signs in on the browser's behalf and keeps the token in an httpOnly, SameSite=Strict cookie. Page code cannot read the token, and other sites cannot send it. This is the backend-for-frontend pattern.

**Updates.**
1. Poll `GET /feed?after=<cursor>` every second.
2. Server-sent events.
3. WebSockets.

**Routing.**
1. Call the API's address from the browser, which needs CORS.
2. Send every call to the dashboard's own origin (`/api/...`) and forward it from there.

## Decision
- **Token storage:** option 2. `dashboard/src/app/api/[...path]/route.ts` stores the token in the cookie `smartvitals_session`, limited to the path `/api`. It forwards only an allowed list of clinician routes. Anything else, including the device endpoint `POST /readings`, gets 404. A request whose `Origin` is another site gets 403, and every call times out after 10 seconds. The API still checks every token and every patient.
- **Updates:** polling once a second, with a cursor. On start the dashboard loads each patient's latest 200 readings, together with a cursor, from `GET /feed/recent`. Each poll then returns the new readings, the open alerts and each patient's feed counts. When an open alert disappears from a poll, the dashboard fetches the alert list once to learn how the alert ended.
- **Routing:** option 2. The browser sees one origin. The API's address (`SMARTVITALS_API_URL`) is read only on the dashboard's server.

## Evidence
- A reading arrives every 3 seconds per patient, and the API stores it a median 0.7 s after it is taken (ADR 4). Polling once a second therefore shows it about 1 to 2 seconds after it is taken. One clinician's poll returns about 7 readings.
- Checks on 29 November (T23): a request without a cookie got 401, a request from another origin got 403, and `/api/readings` got 404. Signing in returned the clinician details but not the token, and set the cookie as `HttpOnly` with path `/api`. Opening `P002` as Dr Okafor got 403. After signing out, requests got 401.
- If the API goes away, polls fail. The dashboard then shows a banner and backs off from 1 to 10 seconds between tries. Patients turn Delayed and then Offline instead of showing stale values as live. Next.js's own guidance recommends a route handler when a proxy must authenticate with the backend (Next.js Backend-for-Frontend guide).

## Consequences
- **Better:** the token is out of reach of page scripts and other sites. There is no CORS set-up. The API need not be exposed to the browser, so in Docker only the dashboard's port is required. Polling is easy to test, and a lost poll costs nothing because the next one carries on from the cursor.
- **Worse:** every call takes one extra hop through the dashboard's server. Polling sends requests even when nothing has changed: about one a second per open dashboard, which is trivial for three clinicians but wasteful for a whole trust. At that scale, server-sent events from the API would replace polling, with the same cursor. The cookie is marked Secure only when the request arrived over HTTPS, so a real deployment must put TLS in front of the dashboard (A24).
