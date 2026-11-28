# ADR 2: Build the clinician dashboard with Next.js and React

**Status:** accepted
**Date:** 12 November 2026

## Context
The brief needs a clinician-facing dashboard (R4, R5, R8, R10) that is easy to use in a live clinical setting. It must show live readings for many patients, raise Critical alerts that cannot be missed, chart trends over time, refuse other clinicians' patients and let a clinician set thresholds per patient. It must keep working when readings are missing or late (R9).

## Options considered
- **Streamlit** (Python): fast to build next to the notebook, but each interaction reruns the script. That makes live updates every few seconds, alert toasts and per-patient dialogs awkward, and the look is hard to change.
- **Plotly Dash** (Python): better callbacks than Streamlit and good charts, but live multi-patient updates, keyboard accessibility and custom alert behaviour still need a lot of workarounds.
- **Next.js with React and TypeScript**: a full web framework. It handles live state, accessible components, routing per patient and page transitions well, but it is a separate language from the Python model and needs its own build and tests.

## Decision
Next.js 16 with React 19 and TypeScript, in `dashboard/`. Supporting libraries: Tailwind CSS (styling), Base UI (accessible dialog, sliders, menu), Zustand (state), Recharts and Liveline (charts), Sonner (alert toasts), and Vitest (tests). The clinical logic (scoring, validation, alert episodes, threshold edits) is kept in pure functions in `src/lib/vitals/`, with no React in them, so it is tested directly and can move behind the API later.

## Evidence
- 113 unit tests pass (`npm test`), covering R1, R4, R5, R9 and R10 behaviour.
- The dashboard updates 20 patients every 3 seconds, raises one alert per Critical episode, escalates unacknowledged alerts and handles six kinds of sensor fault.
- Text contrast is at least 4.5:1 in both themes, everything works by keyboard, and reduced-motion settings are respected (see `dashboard/README.md`).

## Consequences
- **Better:** a responsive, accessible interface that clinicians can use without training; clear separation between interface and clinical logic; a production-style stack.
- **Worse:** two languages in one system (Python for the model and API, TypeScript for the dashboard). The scoring rule exists in both, so the API must become the single source of truth for classification, and the dashboard must read the model's verdict from the API rather than score readings itself.
