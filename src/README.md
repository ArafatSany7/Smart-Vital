# src/

Code shared by the simulator, the notebooks and the API, so every part applies the same rules.

| File | What it does |
|---|---|
| `rules.py` | The points rule from the course notebook: points per vital, and Normal / Warning / Critical |
| `news2.py` | NEWS2 (Royal College of Physicians, 2017) from the four parameters we measure (pulse, SpO2 scale 1, systolic pressure, temperature), used only for comparison |
| `cleaning.py` | The ingest check: rejects physically impossible values (the same limits as the dashboard) |
| `features.py` | The model's inputs: the latest reading plus recent-history features per patient, using only current and earlier readings |
| `model.py` | Turns the model's probabilities into a label, with a lower threshold for Critical |
| `alerting.py` | One alert per Critical episode, closed after three Normal readings; a dropout never counts as recovery |

In a notebook inside `notebooks/`, add the project folder to the path first:

```python
import sys
sys.path.append("..")
from src.cleaning import check_range
```

Tests: `tests/` (run `pytest` from the project folder).
