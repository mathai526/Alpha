# ALPHA — Football Match Insights

A small, responsive Flask app for football match estimates and settled-pick tracking. It estimates expected goals, BTTS probability, and a double-chance outcome from user-entered recent form and team statistics.

> **Important:** The included model is a transparent heuristic, not machine learning, independently validated, or a guarantee of results. Predictions are informational only. Sports betting involves risk; never stake money you cannot afford to lose.

## Run locally

Requires Python 3.10+.

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Open <http://127.0.0.1:5000>.

## Run tests

```bash
python -m unittest discover -s tests -v
```

## Deploy on Render

1. Push this repository to GitHub and create a Render **Web Service** from it.
2. Set **Build Command** to `pip install -r requirements.txt`.
3. Set **Start Command** to `gunicorn app:app` (also provided in `Procfile`).
4. If you want tracked results to survive redeploys, attach a persistent disk and set `ALPHA_CSV_FILE` to a file path on that disk, for example `/var/data/results.csv`.

The default tracker path is `data/results.csv`. Container filesystems may be ephemeral; configure persistent storage for durable history. The tracker is a lightweight CSV and is intended for a single small deployment, not concurrent/high-volume use.
CSV files under `data/` are ignored by Git so locally tracked results are not accidentally committed.

## Inputs

- Goals scored and conceded: total across the team's last five matches.
- BTTS count: number of those five matches in which both teams scored (0–5).
- Venue BTTS rate: decimal from 0 to 1 (for example, 0.80 means 80%).
- Form: exactly five comma-separated `W`, `D`, or `L` values, oldest first.
- Tracker profit/loss: enter **net** profit or loss, not the payout amount.

## Routes

- `/` — dashboard and tracker
- `/predict` — prediction form (POST)
- `/add` — save a settled result (POST)
- `/health` — basic health check

## Project files

- `app.py` — Flask routes, input validation, and tracker statistics
- `alpha_ai_final.py` — heuristic model and CSV tracker initialization
- `templates/index.html` — responsive interface
