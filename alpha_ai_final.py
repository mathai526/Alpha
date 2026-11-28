"""Lightweight, explainable football estimates for ALPHA AI.

This is a heuristic model, not machine learning and not a guarantee of results.
"""
from dataclasses import dataclass
import math


@dataclass
class Team:
    name: str
    scored: int
    conceded: int
    btts: int
    venue_btts: float
    form: list


class AlphaAIv2:
    @staticmethod
    def _form_factor(form):
        points = {"W": 3, "D": 1, "L": 0}
        return sum(points.get(item, 1) for item in form) / max(1, len(form))

    @staticmethod
    def _poisson(lam, goals):
        return math.exp(-lam) * (lam ** goals) / math.factorial(goals)

    def _match_probabilities(self, home, away, home_xg, away_xg):
        home_win = draw = away_win = 0.0
        for hg in range(11):
            ph = self._poisson(home_xg, hg)
            for ag in range(11):
                probability = ph * self._poisson(away_xg, ag)
                if hg > ag:
                    home_win += probability
                elif hg == ag:
                    draw += probability
                else:
                    away_win += probability
        return home_win, draw, away_win

    def predict_btts(self, home, away):
        """Estimate BTTS probability and expected goals from recent team inputs."""
        home_attack = home.scored / 5
        away_defence = away.conceded / 5
        away_attack = away.scored / 5
        home_defence = home.conceded / 5

        # Blend each team's recent attack with its opponent's recent defence.
        home_xg = max(0.15, min(5.0, 0.62 * home_attack + 0.38 * away_defence))
        away_xg = max(0.15, min(5.0, 0.62 * away_attack + 0.38 * home_defence))
        home_xg *= 0.94 + 0.12 * (self._form_factor(home.form) / 3)
        away_xg *= 0.94 + 0.12 * (self._form_factor(away.form) / 3)
        home_xg = round(max(0.15, min(5.0, home_xg)), 2)
        away_xg = round(max(0.15, min(5.0, away_xg)), 2)

        poisson_btts = (1 - math.exp(-home_xg)) * (1 - math.exp(-away_xg))
        recent_btts = (home.btts / 5 + away.btts / 5) / 2
        venue_btts = (home.venue_btts + away.venue_btts) / 2
        probability = max(0.02, min(0.98, 0.60 * poisson_btts + 0.25 * recent_btts + 0.15 * venue_btts))
        confidence = "High" if abs(probability - 0.5) >= 0.20 else "Medium" if abs(probability - 0.5) >= 0.10 else "Low"
        if probability >= 0.56:
            pick = "BTTS — Yes"
        elif probability <= 0.44:
            pick = "BTTS — No"
        else:
            pick = "No clear edge — pass"
        return probability, confidence, pick, home_xg, away_xg

    def predict_winner_safe(self, home, away):
        """Return the double-chance outcome with the greater estimated coverage."""
        home_xg = max(0.15, min(5.0, 0.62 * home.scored / 5 + 0.38 * away.conceded / 5))
        away_xg = max(0.15, min(5.0, 0.62 * away.scored / 5 + 0.38 * home.conceded / 5))
        home_prob, draw_prob, away_prob = self._match_probabilities(home, away, home_xg, away_xg)
        if home_prob + draw_prob >= draw_prob + away_prob:
            return f"1X — {home.name} or Draw"
        return f"X2 — {away.name} or Draw"

    @staticmethod
    def stake_advice(confidence, bankroll):
        """A conservative illustrative cap; never treat it as financial advice."""
        amount = bankroll * 0.005 if confidence == "High" else bankroll * 0.0025 if confidence == "Medium" else 0
        if amount <= 0:
            return "No suggested stake — confidence is low."
        return f"Illustrative maximum: {amount:.2f} (0.5% max; estimates are not guarantees)."


CSV_FILE = __import__("os").environ.get("ALPHA_CSV_FILE", "data/results.csv")
CSV_HEADERS = ["date", "match", "pick", "odds", "stake", "result", "profit", "notes", "source"]


def init_tracker():
    """Ensure the CSV tracker exists with a header row."""
    import csv
    import os

    parent = os.path.dirname(CSV_FILE)
    if parent:
        os.makedirs(parent, exist_ok=True)
    if not os.path.exists(CSV_FILE) or os.path.getsize(CSV_FILE) == 0:
        with open(CSV_FILE, "w", newline="", encoding="utf-8") as file:
            csv.writer(file).writerow(CSV_HEADERS)
