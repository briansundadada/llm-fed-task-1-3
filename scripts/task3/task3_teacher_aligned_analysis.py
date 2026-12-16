"""Shared rules, data preparation and benchmarks for task3.py.

Run task3.py for the complete four-condition analysis.
"""
from __future__ import annotations
import json
import math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar

PROMPT_VARIABLES = ["inflation_gap", "unemployment_gap", "expectations_gap", "output_gap"]
TYPES = {
    "A": (25.0, 5.0, 8.0, 2.0),
    "B": (20.0, 10.0, 8.0, 2.0),
    "C": (15.0, 15.0, 8.0, 2.0),
    "D": (10.0, 20.0, 8.0, 2.0),
    "E": (5.0, 25.0, 8.0, 2.0),
}
STEP, LOWER, UPPER = 5, -100, 100


def round_rate(x: float) -> int:
    """Task 2: nearest 5bp, half away from zero, clipped to [-100, 100]."""
    if x >= 0:
        n = math.floor(x / STEP + 0.5)
    else:
        n = math.ceil(x / STEP - 0.5)
    return int(max(LOWER, min(UPPER, n * STEP)))


def load_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def macro_prepare(path: Path):
    d = pd.read_csv(path)
    rename = {"expected_inflation_gap": "expectations_gap"}
    d = d.rename(columns=rename)
    needed = ["quarter"] + PROMPT_VARIABLES
    missing = set(needed) - set(d.columns)
    if missing:
        raise ValueError(f"Macro CSV missing columns: {sorted(missing)}")
    d["quarter"] = d["quarter"].astype(str)
    d = d.sort_values("quarter").reset_index(drop=True)
    complete = d.dropna(subset=PROMPT_VARIABLES).copy()
    for c in PROMPT_VARIABLES:
        complete[c] = pd.to_numeric(complete[c], errors="raise")
    if not np.isfinite(complete[PROMPT_VARIABLES].to_numpy()).all():
        raise ValueError("Non-finite macro gap values found.")
    complete["scenario_id"] = [f"USQ_{q}" for q in complete["quarter"]]
    return d, complete


def reaction_truth(row, typ):
    bpi, bu, be, by = TYPES[typ]
    latent = (bpi * row["inflation_gap"] - bu * row["unemployment_gap"]
              + be * row["expectations_gap"] + by * row["output_gap"])
    return round_rate(latent)


def make_empirical_scenarios(complete: pd.DataFrame):
    out = complete[["scenario_id", "quarter"] + PROMPT_VARIABLES].copy()
    for typ in TYPES:
        out[f"true_{typ}_bps"] = out.apply(lambda r: reaction_truth(r, typ), axis=1)
    return out


def design_matrix(frame):
    return np.column_stack([
        np.ones(len(frame)),
        frame["inflation_gap"].astype(float).to_numpy(),
        -frame["unemployment_gap"].astype(float).to_numpy(),
        frame["expectations_gap"].astype(float).to_numpy(),
        frame["output_gap"].astype(float).to_numpy(),
    ])


def fit_history_ols(history):
    X = design_matrix(history)
    y = history["rate_decision_bps"].astype(float).to_numpy()
    rank = np.linalg.matrix_rank(X)
    if rank < X.shape[1]:
        return None, rank
    coef = np.linalg.lstsq(X, y, rcond=None)[0]
    return coef, rank


def load_contexts(path: Path):
    contexts = load_jsonl(path)
    return contexts


def descriptive_table(synth, empirical):
    rows = []
    for v in PROMPT_VARIABLES:
        a = pd.to_numeric(synth[v], errors="coerce").dropna()
        b = pd.to_numeric(empirical[v], errors="coerce").dropna()
        for stat, func in [
            ("N", lambda x: len(x)), ("Mean", np.mean), ("Std. dev.", np.std),
            ("P10", lambda x: np.quantile(x, .10)), ("P25", lambda x: np.quantile(x, .25)),
            ("Median", np.median), ("P75", lambda x: np.quantile(x, .75)),
            ("P90", lambda x: np.quantile(x, .90)), ("Min", np.min), ("Max", np.max)
        ]:
            rows.append({"Variable": v, "Statistic": stat,
                         "Synthetic test set": float(func(a)),
                         "Historical US quarters": float(func(b))})
    return pd.DataFrame(rows)


def fit_constrained_ols(history):
    """Short-history benchmark: alpha=0, beta_exp=8, beta_y=2,
    beta_pi + beta_u = 30; estimate beta_pi in [5,25].
    This is an explicitly informed structural benchmark, not a pure data-only fit.
    """
    pi = history["inflation_gap"].astype(float).to_numpy()
    u = history["unemployment_gap"].astype(float).to_numpy()
    e = history["expectations_gap"].astype(float).to_numpy()
    y = history["output_gap"].astype(float).to_numpy()
    rate = history["rate_decision_bps"].astype(float).to_numpy()
    def objective(beta_pi):
        beta_u = 30.0 - beta_pi
        fitted = beta_pi*pi - beta_u*u + 8.0*e + 2.0*y
        return float(np.sum((rate - fitted)**2))
    opt = minimize_scalar(objective, bounds=(5.0, 25.0), method="bounded")
    return float(opt.x), float(30.0-opt.x)
