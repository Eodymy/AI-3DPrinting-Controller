# src — curated controller slice

These are a clean, readable selection from the controller, chosen to show the design without the raw experiment data.

| File | What it shows |
|---|---|
| `guard.py` | The safety layer: material-aware hard limits, bounded steps, and a self-test that attacks them. Run `python guard.py --selftest`. |
| `common.py` | Shared paths and printer access. The printer address is read from the environment or a local file, never hard-coded. |
| `analyze.py` | The analysis pipeline: metrics, statistics, and every chart, rebuilt from logged data (numpy / scipy / matplotlib). |
| `make_models.py` | Generates the self-made benchmark models and their checksums. |

The complete working system lives in a private repository. Nothing here depends on the raw run data.
