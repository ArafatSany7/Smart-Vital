# models/

Saved models and their description files, written by the notebooks. Rebuild them by running the notebooks (see the main README).

| File | Model | Written by |
|---|---|---|
| `first_model.joblib`, `first_model.json` | Random forest on the latest reading (ADR 1). About 10 MB, compressed | `notebooks/01_first_model.ipynb` |
| `vitals_model.joblib`, `vitals_model.json` | **The model the API uses:** gradient boosting on the latest reading plus recent history, Critical threshold 0.2 (ADR 3). About 320 KB | `notebooks/02_model_comparison.ipynb` |

Each `.json` file lists the input features in order, the labels and an example; `vitals_model.json` also holds the Critical threshold and the history windows the API must use. GitHub refuses files over 100 MB and warns above 50 MB, so keep big models out of the repository.
