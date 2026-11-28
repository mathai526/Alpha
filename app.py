import csv
import math
import os
import threading
from datetime import datetime, timezone

from flask import Flask, redirect, render_template, request, url_for

from alpha_ai_final import AlphaAIv2, Team, CSV_FILE, init_tracker

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
init_tracker()
ai = AlphaAIv2()
_csv_lock = threading.Lock()


def get_stats():
    """Return tracker entries and safely computed overall performance metrics."""
    rows = []
    if os.path.exists(CSV_FILE):
        try:
            with open(CSV_FILE, newline="", encoding="utf-8") as file:
                rows = list(csv.DictReader(file))
        except (OSError, csv.Error):
            rows = []

    settled_rows = []
    for row in rows:
        if row.get("result") not in {"WON", "LOST"}:
            continue
        try:
            row_profit = float(row.get("profit") or "")
            row_stake = float(row.get("stake") or "")
        except (TypeError, ValueError):
            continue
        if not math.isfinite(row_profit) or not math.isfinite(row_stake) or row_stake <= 0:
            continue
        settled_rows.append((row, row_profit, row_stake))

    wins = sum(row.get("result") == "WON" for row, _, _ in settled_rows)
    profit = math.fsum(row_profit for _, row_profit, _ in settled_rows)
    staked = math.fsum(row_stake for _, _, row_stake in settled_rows)
    win_rate = round(wins / len(settled_rows) * 100, 1) if settled_rows else 0
    roi = round(profit / staked * 100, 1) if staked else 0
    return rows, win_rate, roi, len(settled_rows), profit


def page(result=None, error=None, values=None, status=200):
    rows, win_rate, roi, settled, profit = get_stats()
    return render_template(
        "index.html", rows=rows[::-1][:20], win_rate=win_rate, roi=roi,
        settled=settled, total_profit=profit, result=result, error=error,
        values=values or {},
    ), status


def parse_team(form, prefix, label):
    name = form.get(f"{prefix}_name", "").strip()
    if not name or len(name) > 60:
        raise ValueError(f"Enter a {label} team name (up to 60 characters).")

    def number(field, title, low, high, integer=False):
        raw = form.get(f"{prefix}_{field}", "").strip()
        try:
            value = int(raw) if integer else float(raw)
        except (TypeError, ValueError):
            raise ValueError(f"{label} {title} must be a number.")
        if not math.isfinite(value) or not low <= value <= high:
            raise ValueError(f"{label} {title} must be between {low} and {high}.")
        return value

    scored = number("scored", "goals scored in the last five", 0, 50, True)
    conceded = number("conceded", "goals conceded in the last five", 0, 50, True)
    btts = number("btts", "BTTS count", 0, 5, True)
    venue = number("venue", "venue BTTS rate", 0, 1)
    form_text = form.get(f"{prefix}_form", "").upper().replace(" ", "")
    form = form_text.split(",")
    if len(form) != 5 or any(item not in {"W", "D", "L"} for item in form):
        raise ValueError(f"Enter {label} form as five comma-separated W, D, or L results.")
    return Team(name, scored, conceded, btts, venue, form)


@app.get("/")
def home():
    return page()


@app.post("/predict")
def predict():
    form = request.form
    try:
        home_team = parse_team(form, "h", "home")
        away_team = parse_team(form, "a", "away")
        bankroll = float(form.get("bankroll", "1000") or 1000)
        if not math.isfinite(bankroll) or not 0 < bankroll <= 1_000_000_000:
            raise ValueError("Bankroll must be greater than 0 and no more than 1,000,000,000.")

        probability, confidence, pick, home_xg, away_xg = ai.predict_btts(home_team, away_team)
        safe = ai.predict_winner_safe(home_team, away_team)
        result = {
            "match": f"{home_team.name} vs {away_team.name}",
            "xg": f"{home_xg} – {away_xg}",
            "prob": round(probability * 100),
            "conf": confidence,
            "pick": pick,
            "safe": safe,
            "stake": ai.stake_advice(confidence, bankroll),
        }
        return page(result=result, values=form)
    except (ValueError, TypeError, OverflowError) as exc:
        return page(error=str(exc), values=form, status=400)


@app.post("/add")
def add():
    form = request.form
    match = form.get("match", "").strip()
    pick = form.get("pick", "").strip()
    result = form.get("result", "").upper()
    if not match or len(match) > 120 or not pick or len(pick) > 120:
        return page(error="Enter a match and pick (up to 120 characters each).", status=400)
    if result not in {"WON", "LOST"}:
        return page(error="Choose WON or LOST for the settled result.", status=400)

    try:
        odds = float(form.get("odds", ""))
        stake = float(form.get("stake", ""))
        profit = float(form.get("profit", ""))
    except (TypeError, ValueError):
        return page(error="Odds, stake, and profit must be valid numbers.", status=400)
    if not all(math.isfinite(value) for value in (odds, stake, profit)) or not (
        1 <= odds <= 10000 and 0 < stake <= 1_000_000_000 and abs(profit) <= 1_000_000_000
    ):
        return page(error="Check the limits: odds 1–10,000, stake greater than 0, and profit within ±1,000,000,000.", status=400)

    with _csv_lock:
        init_tracker()
        with open(CSV_FILE, "a", newline="", encoding="utf-8") as file:
            csv.writer(file).writerow([
                datetime.now(timezone.utc).strftime("%Y-%m-%d"), match, pick,
                odds, stake, result, profit, "", "",
            ])
    return redirect(url_for("home"), code=303)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.errorhandler(413)
def request_too_large(_error):
    return page(error="The submitted form is too large.", status=413)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
