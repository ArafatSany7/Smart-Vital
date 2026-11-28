import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from simulator.cohort import make_cohort
from simulator.faults import inject_artefacts
from simulator.vitals import TRAINING, simulate_patient
from src.cleaning import check_range

ROOT = Path(__file__).resolve().parents[1]
ARTEFACT_RATE = 0.004


def build(patients=240, minutes=180, seed=2026, scenario=TRAINING, start="2026-11-02T08:00:00"):
    rng = np.random.default_rng(seed)
    cohort, profiles = make_cohort(patients, rng)
    readings, hidden = zip(*(simulate_patient(profile, minutes, rng, scenario, start) for profile in profiles))
    raw = pd.concat(readings, ignore_index=True)
    corrupted = inject_artefacts(raw, rng, ARTEFACT_RATE)
    stored, rejected = check_range(corrupted)
    truth = pd.concat(hidden, ignore_index=True)
    truth["artefact_rejected"] = rejected.any(axis=1)
    return cohort, stored, truth


def main(argv=None):
    parser = argparse.ArgumentParser(description="Generate the Smart Vitals training dataset (simulated only).")
    parser.add_argument("--patients", type=int, default=240)
    parser.add_argument("--minutes", type=int, default=180)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--out", type=Path, default=ROOT / "data")
    args = parser.parse_args(argv)
    cohort, readings, truth = build(args.patients, args.minutes, args.seed)
    args.out.mkdir(parents=True, exist_ok=True)
    cohort.to_csv(args.out / "smart_vitals_patients.csv", index=False)
    readings.to_csv(args.out / "smart_vitals_readings.csv", index=False)
    truth.to_csv(args.out / "smart_vitals_truth.csv", index=False)
    shares = readings["status"].value_counts(normalize=True).round(3).to_dict()
    print(f"{len(cohort)} patients, {len(readings)} readings -> {args.out}")
    print("Risk groups:", cohort["risk_group"].value_counts().to_dict())
    print("Labels:", shares)


if __name__ == "__main__":
    main()
