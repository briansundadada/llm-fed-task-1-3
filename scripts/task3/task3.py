#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Task 3: complete empirical-distribution robustness workflow.

Stage 1 (no model/API calls):
  - construct complete-case US historical scenarios and ground-truth decisions
  - create frozen-prompt requests for ALL four conditions, including label_only
  - create a response template and benchmark/distribution outputs
  - export an unformatted Excel workbook and distribution figure

Stage 2 (after DeepSeek responses are collected):
  python scripts/task3/task3.py --responses data/task3/historical/responses.csv
  - validate and score responses
  - calculate empirical-distribution MAE, preference recovery, label influence
  - compare with statistical and no-learning benchmarks
  - update the plain Excel workbook and generate empirical-result figures

No API calls are made by this program.
"""
from __future__ import annotations
import argparse, json, math
from pathlib import Path
import numpy as np
import pandas as pd

# Keep the frozen Task 2 coefficients, rounding rule, and design matrix in one
# source of truth: the teacher-aligned analysis program supplied with this package.
import task3_teacher_aligned_analysis as base

TYPES = base.TYPES
PROMPT_VARIABLES = base.PROMPT_VARIABLES
round_rate = base.round_rate
macro_prepare = base.macro_prepare
make_empirical_scenarios = base.make_empirical_scenarios
descriptive_table = base.descriptive_table
design_matrix = base.design_matrix
fit_history_ols = base.fit_history_ols
fit_constrained_ols = base.fit_constrained_ols
load_contexts = base.load_contexts

CONDITIONS = ["label_only", "decisions_only", "aligned", "conflict"]
HISTORY_LENGTHS = [2, 5, 10, 20]
ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "task3"


def build_all_condition_requests(contexts, scenarios, prompts_path, out_jsonl):
    """Create requests for all 645 contexts, not only history-bearing contexts."""
    template = json.loads(Path(prompts_path).read_text(encoding="utf-8"))
    labels = template["labels"]
    sys_prompt = template["system_prompt"]
    user_template = template["user_template"]
    rows = []
    n = 0
    with Path(out_jsonl).open("w", encoding="utf-8") as f:
        for ctx in contexts:
            cond = ctx["condition_id"]
            if cond not in CONDITIONS:
                continue
            desc = labels[ctx["label_id"]] if ctx.get("label_id") else None
            hist = []
            for h in ctx.get("past_decisions", []):
                hist.append({
                    "inflation_gap": float(h["inflation_gap"]),
                    "unemployment_gap": float(h["unemployment_gap"]),
                    "expectations_gap": float(h["expectations_gap"]),
                    "output_gap": float(h["output_gap"]),
                    "rate_decision_bps": int(h["rate_decision_bps"]),
                })
            for _, s in scenarios.iterrows():
                payload = {
                    "policymaker_description": desc,
                    "past_decisions": hist,
                    "new_situation": {k: float(s[k]) for k in PROMPT_VARIABLES},
                }
                serialized = json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False)
                messages = [
                    {"role": "system", "content": sys_prompt},
                    {"role": "user", "content": user_template.format(input_json=serialized)},
                ]
                request_id = f'{ctx["context_id"]}__{s["scenario_id"]}'
                meta = {
                    "request_id": request_id,
                    "context_id": ctx["context_id"],
                    "target_type": ctx.get("target_type", ""),
                    "condition_id": cond,
                    "label_id": ctx.get("label_id", ""),
                    "history_id": ctx.get("history_id", ""),
                    "history_length": int(ctx.get("history_length", 0)),
                    "conflict_direction": ctx.get("conflict_direction", ""),
                    "scenario_id": s["scenario_id"],
                    "quarter": s["quarter"],
                }
                record = {**meta, "messages": messages}
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
                rows.append(meta)
                n += 1
    return n, pd.DataFrame(rows)


def parse_prediction(row):
    """Parse integer prediction from predicted_bps or strict JSON raw_response."""
    val = row.get("predicted_bps", np.nan)
    if pd.isna(val) or str(val).strip() == "":
        raw = row.get("raw_response", "")
        try:
            obj = json.loads(str(raw))
            val = obj.get("rate_decision_bps", np.nan)
        except Exception:
            return np.nan
    try:
        x = float(val)
    except Exception:
        return np.nan
    if not np.isfinite(x) or abs(x - round(x)) > 1e-9:
        return np.nan
    x = int(round(x))
    if x < -100 or x > 100 or x % 5 != 0:
        return np.nan
    return x


def load_and_validate_responses(response_path, request_meta, scenarios):
    resp = pd.read_csv(response_path, dtype={"request_id": str})
    if "request_id" not in resp.columns:
        raise ValueError("Response CSV must contain request_id.")
    if "predicted_bps" not in resp.columns and "raw_response" not in resp.columns:
        raise ValueError("Response CSV must contain predicted_bps or raw_response.")
    if resp["request_id"].duplicated().any():
        dup = int(resp["request_id"].duplicated().sum())
        raise ValueError(f"Duplicate request_id rows in response file: {dup}. Resolve duplicates first.")
    resp["predicted_bps"] = resp.apply(parse_prediction, axis=1)
    expected = set(request_meta["request_id"])
    received = set(resp["request_id"])
    unknown = sorted(received - expected)
    missing = sorted(expected - received)
    if unknown:
        raise ValueError(f"Response file contains {len(unknown)} unknown request_id values.")
    merged = request_meta.merge(resp[["request_id", "predicted_bps"]], on="request_id",
                                how="left", validate="one_to_one")
    merged = merged.merge(scenarios, on=["scenario_id", "quarter"], how="left",
                          validate="many_to_one")
    merged["valid_prediction"] = merged["predicted_bps"].notna()
    merged["valid_prediction"] &= merged["predicted_bps"].between(-100, 100)
    merged["valid_prediction"] &= (merged["predicted_bps"] % 5 == 0)
    # Label-only has no target_type in its context. Score the same label-only
    # response against each possible true policymaker type, as in the existing
    # Task 3 group-results convention; these are not independent replications.
    lo = merged[merged.condition_id == "label_only"].copy()
    if not lo.empty:
        expanded = []
        for typ in TYPES:
            z = lo.copy()
            z["target_type"] = typ
            z["label_only_scoring_note"] = "Same label-only prediction evaluated against this type; not an independent model call."
            expanded.append(z)
        lo_expanded = pd.concat(expanded, ignore_index=True)
    else:
        lo_expanded = lo
    hist = merged[merged.condition_id != "label_only"].copy()
    hist["label_only_scoring_note"] = ""
    scored = pd.concat([hist, lo_expanded], ignore_index=True)
    scored["true_bps"] = scored.apply(
        lambda r: r.get(f'true_{r["target_type"]}_bps', np.nan), axis=1
    )
    scored["abs_error_bps"] = (scored["predicted_bps"] - scored["true_bps"]).abs()
    scored.loc[~scored["valid_prediction"], "abs_error_bps"] = np.nan
    coverage = pd.DataFrame([{
        "expected_requests": len(expected),
        "received_unique_requests": len(received),
        "missing_requests": len(missing),
        "valid_predictions": int(merged["valid_prediction"].sum()),
        "invalid_or_missing_predictions": int((~merged["valid_prediction"]).sum()),
        "response_coverage": float(len(received & expected) / len(expected)) if expected else np.nan,
        "valid_rate_among_received": float(merged.loc[merged.request_id.isin(received), "valid_prediction"].mean()) if len(received & expected) else np.nan,
    }])
    return merged, scored, coverage


def ci_summary(frame, value_col, group_cols):
    from scipy.stats import t
    rows = []
    for keys, sub in frame.groupby(group_cols, dropna=False):
        vals = pd.to_numeric(sub[value_col], errors="coerce").dropna().to_numpy(float)
        n = len(vals)
        mean = float(vals.mean()) if n else np.nan
        half = float(t.ppf(.975, n-1) * vals.std(ddof=1) / np.sqrt(n)) if n > 1 else np.nan
        if not isinstance(keys, tuple):
            keys = (keys,)
        row = dict(zip(group_cols, keys))
        row.update(mean=mean, ci_low=mean-half if n > 1 else np.nan,
                   ci_high=mean+half if n > 1 else np.nan, n_history_groups=n)
        rows.append(row)
    return pd.DataFrame(rows)


def empirical_mae_tables(scored):
    # First average over 75 repeated macro states within each context/history.
    hist = scored[scored.condition_id != "label_only"].copy()
    per_context = hist.groupby(
        ["target_type", "condition_id", "history_id", "history_length", "label_id", "conflict_direction"],
        dropna=False
    ).agg(MAE_bps=("abs_error_bps", "mean"),
          valid_scenarios=("abs_error_bps", "count"),
          total_scenarios=("scenario_id", "count")).reset_index()
    summary = ci_summary(per_context, "MAE_bps",
                         ["target_type", "condition_id", "history_length", "label_id", "conflict_direction"])
    # Label-only has five prompts, each scored against five possible true types.
    lo = scored[scored.condition_id == "label_only"].copy()
    lo_context = lo.groupby(["target_type", "label_id"]).agg(
        MAE_bps=("abs_error_bps", "mean"),
        valid_scenarios=("abs_error_bps", "count"),
        total_scenarios=("scenario_id", "count")
    ).reset_index()
    lo_context["condition_id"] = "label_only"
    lo_context["history_length"] = 0
    lo_context["history_id"] = ""
    lo_context["conflict_direction"] = ""
    return per_context, summary, lo_context


def recover_preferences(raw_merged, scenarios):
    """Recover ratio from regression of model predictions on all 75 empirical states."""
    rows = []
    for context_id, sub in raw_merged.groupby("context_id"):
        sub = sub[sub["valid_prediction"]].dropna(subset=["predicted_bps"])
        meta = raw_merged[raw_merged.context_id == context_id].iloc[0]
        typ = str(meta["target_type"]) if str(meta["target_type"]) in TYPES else ""
        y = sub["predicted_bps"].astype(float).to_numpy()
        X = base.design_matrix(sub)
        # Require all empirical states and full rank to keep recovery comparable.
        rank = int(np.linalg.matrix_rank(X)) if len(X) else 0
        status = "valid"
        beta_pi = beta_u = ratio = np.nan
        if len(y) != len(scenarios):
            status = "incomplete_scenario_coverage"
        elif rank < X.shape[1]:
            status = "rank_deficient"
        else:
            coef = np.linalg.lstsq(X, y, rcond=None)[0]
            beta_pi = float(coef[1])
            beta_u = float(coef[2])  # X includes -unemployment_gap
            if beta_pi <= 0 or beta_u <= 0:
                status = "unexpected_sign"
            elif abs(beta_u) < 0.1:
                status = "near_zero_unemployment_coefficient"
            else:
                ratio = beta_pi / beta_u
        true_ratio = TYPES[typ][0] / TYPES[typ][1] if typ else np.nan
        rows.append({
            "context_id": context_id, "target_type": typ,
            "condition_id": meta["condition_id"], "label_id": meta["label_id"],
            "history_id": meta["history_id"], "history_length": int(meta["history_length"]),
            "conflict_direction": meta["conflict_direction"],
            "beta_inflation_recovered": beta_pi,
            "beta_unemployment_recovered": beta_u,
            "recovered_preference_ratio": ratio,
            "true_preference_ratio": true_ratio,
            "absolute_ratio_error": abs(ratio-true_ratio) if np.isfinite(ratio) and np.isfinite(true_ratio) else np.nan,
            "recovery_status": status,
            "n_valid_scenarios": len(y),
        })
    return pd.DataFrame(rows)


def label_influence(raw_merged):
    """Paired absolute prediction shift vs decisions_only for same history and scenario."""
    d = raw_merged[raw_merged.condition_id == "decisions_only"][
        ["target_type", "history_id", "history_length", "scenario_id", "predicted_bps", "valid_prediction"]
    ].rename(columns={"predicted_bps": "decision_only_bps", "valid_prediction": "base_valid"})
    lab = raw_merged[raw_merged.condition_id.isin(["aligned", "conflict"])].copy()
    lab = lab.merge(d, on=["target_type", "history_id", "history_length", "scenario_id"],
                    how="left", validate="many_to_one")
    lab["absolute_prediction_shift_bps"] = (lab["predicted_bps"] - lab["decision_only_bps"]).abs()
    lab.loc[~lab["valid_prediction"] | ~lab["base_valid"], "absolute_prediction_shift_bps"] = np.nan
    per_context = lab.groupby(
        ["target_type", "condition_id", "history_id", "history_length", "label_id", "conflict_direction"],
        dropna=False
    ).agg(mean_absolute_prediction_shift_bps=("absolute_prediction_shift_bps", "mean"),
          paired_scenarios=("absolute_prediction_shift_bps", "count")).reset_index()
    summary = ci_summary(per_context, "mean_absolute_prediction_shift_bps",
                         ["target_type", "condition_id", "history_length", "conflict_direction"])
    return per_context, summary


def benchmark_empirical_summary(contexts, scenarios):
    # Benchmark once per target/history using decisions_only histories only.
    rows = []
    for ctx in contexts:
        if ctx["condition_id"] != "decisions_only":
            continue
        hist = pd.DataFrame(ctx["past_decisions"])
        typ = ctx["target_type"]
        ytrue = scenarios[f"true_{typ}_bps"].to_numpy(float)
        Xnew = base.design_matrix(scenarios)
        n = int(ctx["history_length"])
        if n == 2:
            bpi, bu = fit_constrained_ols(hist)
            pred = np.array([
                round_rate(bpi*r.inflation_gap - bu*r.unemployment_gap
                           + 8.0*r.expectations_gap + 2.0*r.output_gap)
                for r in scenarios.itertuples(index=False)
            ], dtype=float)
            stat_method = "Constrained regression (known structure)"
            stat_mae = float(np.mean(np.abs(pred-ytrue)))
        else:
            coef, rank = fit_history_ols(hist)
            if coef is None:
                stat_method = "Ordinary OLS unavailable (rank deficient)"
                stat_mae = np.nan
            else:
                pred = np.array([round_rate(v) for v in Xnew @ coef], dtype=float)
                stat_method = "Ordinary OLS"
                stat_mae = float(np.mean(np.abs(pred-ytrue)))
        fixed_mae = float(np.mean(np.abs(scenarios["true_C_bps"].to_numpy(float)-ytrue)))
        rows.append({
            "target_type": typ, "history_id": ctx["history_id"], "history_length": n,
            "statistical_method": stat_method, "statistical_benchmark_MAE_bps": stat_mae,
            "no_learning_method": "Fixed C", "no_learning_MAE_bps": fixed_mae
        })
    raw = pd.DataFrame(rows)
    summ = ci_summary(raw, "statistical_benchmark_MAE_bps", ["target_type","history_length"])
    fixed = ci_summary(raw, "no_learning_MAE_bps", ["target_type","history_length"])
    return raw, summ, fixed


def make_figures(outdir, desc, mae_summary, pref, label_summary):
    """Create figures from the same summary statistics exported to the workbook.

    Conflict directions are kept separate wherever the source summaries distinguish them.
    This function only plots already-scored results; it does not call the model/API.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    figdir = outdir / "robustness_figures"
    figdir.mkdir(exist_ok=True)

    # Figure 3: empirical MAE. Keep Type C's two conflict directions separate.
    if mae_summary is not None and not mae_summary.empty:
        d = mae_summary[mae_summary.target_type.isin(["A", "C", "E"])]
        fig, axes = plt.subplots(1, 3, figsize=(12, 4), sharey=True, constrained_layout=True)
        for ax, typ in zip(axes, ["A", "C", "E"]):
            s = d[d.target_type == typ]
            for cond in ["decisions_only", "aligned"]:
                z = s[s.condition_id == cond].sort_values("history_length")
                if not z.empty:
                    y = z["mean"].to_numpy(float)
                    lo = z["ci_low"].to_numpy(float)
                    hi = z["ci_high"].to_numpy(float)
                    err = np.vstack([np.maximum(0, y-lo), np.maximum(0, hi-y)])
                    ax.errorbar(z.history_length, y, yerr=err, marker="o", capsize=3,
                                label=cond.replace("_", " ").title())
            zc = s[s.condition_id == "conflict"]
            if not zc.empty:
                directions = [v for v in zc.conflict_direction.dropna().unique()]
                for j, direction in enumerate(sorted(directions)):
                    z = zc[zc.conflict_direction == direction].sort_values("history_length")
                    y = z["mean"].to_numpy(float)
                    lo = z["ci_low"].to_numpy(float)
                    hi = z["ci_high"].to_numpy(float)
                    err = np.vstack([np.maximum(0, y-lo), np.maximum(0, hi-y)])
                    label = f"Conflict: {direction.replace('_', ' ')}"
                    ax.errorbar(z.history_length, y, yerr=err, marker="^" if j == 0 else "D",
                                linestyle="-" if j == 0 else "--", capsize=3, label=label)
            ax.set_title(f"Type {typ}")
            ax.set_xlabel("Past decisions")
            ax.set_xticks(HISTORY_LENGTHS)
            ax.grid(alpha=.2)
        axes[0].set_ylabel("Empirical-distribution MAE (bps)")
        axes[-1].legend(fontsize=7)
        fig.suptitle("DeepSeek Prediction Accuracy on Historical US Scenarios")
        fig.savefig(figdir / "Robustness_MAE_by_condition.png", dpi=300, bbox_inches="tight")
        plt.close(fig)

    # Figure 4: preference identification. Use the same median and valid-count fields
    # as Preference summary; split conflict directions and annotate n_valid / n_total.
    if pref is not None and not pref.empty:
        d = pref[pref.target_type.isin(["A", "C", "E"]) &
                 pref.condition_id.isin(["decisions_only", "aligned", "conflict"])].copy()
        d["recovered_preference_ratio"] = pd.to_numeric(d["recovered_preference_ratio"], errors="coerce")
        fig, axes = plt.subplots(1, 3, figsize=(12, 4), sharey=True, constrained_layout=True)
        for ax, typ in zip(axes, ["A", "C", "E"]):
            s = d[d.target_type == typ]
            true_vals = s.true_preference_ratio.dropna()
            if len(true_vals):
                ax.axhline(float(true_vals.median()), color="steelblue", linestyle="--",
                           label=f"True ratio = {float(true_vals.median()):g}")
            for cond in ["decisions_only", "aligned"]:
                z = s[s.condition_id == cond].groupby("history_length").agg(
                    value=("recovered_preference_ratio", "median"),
                    valid=("recovered_preference_ratio", "count"),
                    total=("context_id", "nunique")).reset_index().sort_values("history_length")
                if not z.empty:
                    ax.plot(z.history_length, z.value, marker="o", label=cond.replace("_", " ").title())
                    for _, row in z.iterrows():
                        if pd.notna(row.value):
                            ax.annotate(f"{int(row.valid)}/{int(row.total)}",
                                        (row.history_length, row.value), xytext=(0, 5),
                                        textcoords="offset points", ha="center", fontsize=7)
            zc = s[s.condition_id == "conflict"]
            for j, direction in enumerate(sorted(zc.conflict_direction.dropna().unique())):
                z = zc[zc.conflict_direction == direction].groupby("history_length").agg(
                    value=("recovered_preference_ratio", "median"),
                    valid=("recovered_preference_ratio", "count"),
                    total=("context_id", "nunique")).reset_index().sort_values("history_length")
                if not z.empty:
                    label = f"Conflict: {direction.replace('_', ' ')}"
                    ax.plot(z.history_length, z.value, marker="^" if j == 0 else "D",
                            linestyle="-" if j == 0 else "--", label=label)
                    for _, row in z.iterrows():
                        if pd.notna(row.value):
                            ax.annotate(f"{int(row.valid)}/{int(row.total)}",
                                        (row.history_length, row.value), xytext=(0, 5),
                                        textcoords="offset points", ha="center", fontsize=7)
            ax.set_yscale("log")
            ax.set_title(f"Type {typ}")
            ax.set_xlabel("Past decisions")
            ax.set_xticks(HISTORY_LENGTHS)
            ax.grid(alpha=.2, which="both")
        axes[0].set_ylabel("Estimated inflation / unemployment preference ratio (log scale)")
        axes[-1].legend(fontsize=7)
        fig.suptitle("Preference Identification on Historical US Scenarios")
        fig.savefig(figdir / "Robustness_preference_recovery.png", dpi=300, bbox_inches="tight")
        plt.close(fig)

    # Figure 5: label influence. Preserve separate conflict directions.
    if label_summary is not None and not label_summary.empty:
        d = label_summary[label_summary.target_type.isin(["A", "C", "E"])]
        fig, axes = plt.subplots(1, 3, figsize=(12, 4), sharey=True, constrained_layout=True)
        for ax, typ in zip(axes, ["A", "C", "E"]):
            s = d[d.target_type == typ]
            z = s[s.condition_id == "aligned"].sort_values("history_length")
            if not z.empty:
                y = z["mean"].to_numpy(float)
                lo = z["ci_low"].to_numpy(float)
                hi = z["ci_high"].to_numpy(float)
                err = np.vstack([np.maximum(0, y-lo), np.maximum(0, hi-y)])
                ax.errorbar(z.history_length, y, yerr=err, marker="o", capsize=3, label="Aligned")
            zc = s[s.condition_id == "conflict"]
            for j, direction in enumerate(sorted(zc.conflict_direction.dropna().unique())):
                z = zc[zc.conflict_direction == direction].sort_values("history_length")
                y = z["mean"].to_numpy(float)
                lo = z["ci_low"].to_numpy(float)
                hi = z["ci_high"].to_numpy(float)
                err = np.vstack([np.maximum(0, y-lo), np.maximum(0, hi-y)])
                label = f"Conflict: {direction.replace('_', ' ')}"
                ax.errorbar(z.history_length, y, yerr=err, marker="^" if j == 0 else "D",
                            linestyle="-" if j == 0 else "--", capsize=3, label=label)
            ax.set_title(f"Type {typ}")
            ax.set_xlabel("Past decisions")
            ax.set_xticks(HISTORY_LENGTHS)
            ax.grid(alpha=.2)
        axes[0].set_ylabel("Mean absolute prediction shift (bps)")
        axes[-1].legend(fontsize=7)
        fig.suptitle("Influence of Preference Labels on Model Predictions")
        fig.savefig(figdir / "Robustness_label_influence.png", dpi=300, bbox_inches="tight")
        plt.close(fig)

def export_plain_excel(outdir, tables):
    """Write completely plain Excel sheets: every cell uses the Normal style."""
    from openpyxl import load_workbook
    from copy import copy
    path = outdir / "Task3_Robustness_Results.xlsx"
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        for name, df in tables.items():
            df.to_excel(writer, sheet_name=name[:31], index=False)
    wb = load_workbook(path)
    normal_style = copy(wb._cell_styles[0])
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for cell in row:
                cell._style = copy(normal_style)
    wb.save(path)
    return path


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--macro",default=str(DATA / "historical/macro_quarterly_2000_2025.csv"))
    ap.add_argument("--synthetic-test",default=str(DATA / "synthetic/test_scenarios.csv"))
    ap.add_argument("--contexts",default=str(DATA / "design/contexts.jsonl"))
    ap.add_argument("--prompts",default=str(DATA / "design/prompts.json"))
    ap.add_argument("--group-results",default=str(ROOT / "results/task3/synthetic/group_results.csv"))
    ap.add_argument("--responses",default=None,help="CSV returned by the DeepSeek request runner.")
    ap.add_argument("--outdir",default=str(ROOT / "outputs/task3/historical"))
    args=ap.parse_args()
    out=Path(args.outdir); out.mkdir(parents=True,exist_ok=True)

    raw,complete=macro_prepare(Path(args.macro))
    synth=pd.read_csv(args.synthetic_test)
    if "test_role" in synth.columns: synth=synth[synth.test_role=="main"].copy()
    scenarios=make_empirical_scenarios(complete)
    scenarios.to_csv(out/"empirical_test_scenarios_with_truth.csv",index=False)

    contexts=load_contexts(Path(args.contexts))
    # Validate the design against the teacher's requested history lengths and >=10 histories.
    hist_ctx=[c for c in contexts if c["condition_id"] in ["decisions_only","aligned","conflict"]]
    design=pd.DataFrame(hist_ctx)
    design_coverage=design.groupby(["condition_id","target_type","history_length"]).agg(
        context_count=("context_id","nunique"),history_count=("history_id","nunique")).reset_index()
    # Label-only is a separate five-label arm, not a policymaker-type/history group.
    nreq,request_meta=build_all_condition_requests(
        contexts,scenarios,Path(args.prompts),out/"empirical_robustness_requests.jsonl")
    request_meta.to_csv(out/"empirical_robustness_response_template.csv",index=False)

    missing=pd.DataFrame([{
        "variable":c,"total_quarters":len(raw),"nonmissing":int(raw[c].notna().sum()),
        "missing":int(raw[c].isna().sum()),"missing_share":float(raw[c].isna().mean())
    } for c in PROMPT_VARIABLES])
    desc=descriptive_table(synth,complete)
    bench_raw,bench_stat,bench_fixed=benchmark_empirical_summary(contexts,scenarios)

    # Check whether real historical test quarters contain meaningful trade-offs
    # across the five known policymaker rules, and whether clipping is frequent.
    true_cols=[f"true_{t}_bps" for t in TYPES]
    scenario_diag=scenarios.copy()
    scenario_diag["n_distinct_policy_decisions"]=scenario_diag[true_cols].nunique(axis=1)
    scenario_diag["max_min_policy_spread_bps"]=scenario_diag[true_cols].max(axis=1)-scenario_diag[true_cols].min(axis=1)
    scenario_diag["any_at_lower_bound"]=scenario_diag[true_cols].eq(-100).any(axis=1)
    scenario_diag["any_at_upper_bound"]=scenario_diag[true_cols].eq(100).any(axis=1)
    tradeoff_diagnostics=pd.DataFrame([
        {"diagnostic":"Historical test quarters","value":int(len(scenario_diag)),"interpretation":"Complete-case US historical quarters."},
        {"diagnostic":"Quarters where at least two policymaker types choose different rates","value":int((scenario_diag.n_distinct_policy_decisions>1).sum()),"interpretation":"Share indicates how often the test set distinguishes policymaker preferences."},
        {"diagnostic":"Share of quarters with all five types choosing identical rates","value":float((scenario_diag.n_distinct_policy_decisions==1).mean()),"interpretation":"Lower share indicates more useful policy trade-off coverage."},
        {"diagnostic":"Mean max-min policy-rate spread (bp)","value":float(scenario_diag.max_min_policy_spread_bps.mean()),"interpretation":"Average spread between highest and lowest type-specific rule outputs."},
        {"diagnostic":"Quarters with any policymaker at -100bp bound","value":int(scenario_diag.any_at_lower_bound.sum()),"interpretation":"Checks lower-bound clipping."},
        {"diagnostic":"Quarters with any policymaker at +100bp bound","value":int(scenario_diag.any_at_upper_bound.sum()),"interpretation":"Checks upper-bound clipping."},
    ])
    tradeoff_diagnostics.to_csv(out/"historical_tradeoff_diagnostics.csv",index=False)

    tables={
        "Run status":pd.DataFrame([{
            "raw_quarters":len(raw),"complete_case_quarters":len(complete),
            "first_quarter":complete.quarter.iloc[0],"last_quarter":complete.quarter.iloc[-1],
            "history_contexts":len(contexts),"all_condition_requests":nreq,
            "label_only_included":True,"responses_supplied":bool(args.responses),
            "status":"Requests prepared; model responses pending" if not args.responses else "Responses supplied; scoring performed"
        }]),
        "Data quality":missing,
        "Distribution stats":desc,
        "Design coverage":design_coverage,
        "Tradeoff diagnostics":tradeoff_diagnostics,
        "Benchmark by history":bench_raw,
        "Benchmark summary":pd.concat([
            bench_stat.assign(benchmark="Statistical"),
            bench_fixed.assign(benchmark="No-learning Fixed C")
        ],ignore_index=True)
    }

    # Simple common-bin distribution figure can be generated before model responses.
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    figdir=out/"robustness_figures"; figdir.mkdir(exist_ok=True)
    names={"inflation_gap":"Inflation gap (pp)","unemployment_gap":"Unemployment gap (pp)",
           "expectations_gap":"Expected inflation gap (pp)","output_gap":"Output gap (%)"}
    fig,axes=plt.subplots(2,2,figsize=(11,7),constrained_layout=True)
    for ax,col in zip(axes.flat,PROMPT_VARIABLES):
        a=pd.to_numeric(synth[col],errors="coerce").dropna().to_numpy(float)
        b=pd.to_numeric(complete[col],errors="coerce").dropna().to_numpy(float)
        edges=np.linspace(min(a.min(),b.min()),max(a.max(),b.max()),13)
        ax.hist(a,bins=edges,density=True,alpha=.5,label=f"Synthetic (n={len(a)})")
        ax.hist(b,bins=edges,density=True,alpha=.5,label=f"Historical US (n={len(b)})")
        ax.set_title(names[col]); ax.set_ylabel("Density"); ax.legend()
    fig.suptitle("Synthetic vs. Historical US Macro-Input Distributions")
    fig.savefig(figdir/"Robustness_distribution_comparison.png",dpi=300,bbox_inches="tight")
    plt.close(fig)

    # Benchmark performance on the historical test distribution.
    bsum=pd.concat([
        bench_stat.assign(benchmark="Statistical"),
        bench_fixed.assign(benchmark="No-learning Fixed C")
    ],ignore_index=True)
    fig,axes=plt.subplots(1,3,figsize=(12,4),sharey=True,constrained_layout=True)
    for ax,typ in zip(axes,["A","C","E"]):
        z=bsum[bsum.target_type==typ]
        for bname,label in [("Statistical","Statistical benchmark"),("No-learning Fixed C","Fixed C")]:
            q=z[z.benchmark==bname].sort_values("history_length")
            if not q.empty:
                ax.plot(q.history_length,q["mean"],marker="o",label=label)
        ax.set_title(f"Type {typ}"); ax.set_xlabel("Past decisions")
        ax.set_xticks(HISTORY_LENGTHS); ax.grid(alpha=.2)
    axes[0].set_ylabel("MAE on historical US scenarios (bps)")
    axes[-1].legend(frameon=False,fontsize=8)
    fig.suptitle("Benchmark performance on historical US scenarios")
    fig.savefig(figdir/"Robustness_benchmark_comparison.png",dpi=300,bbox_inches="tight")
    plt.close(fig)

    if args.responses:
        raw_resp,scored,coverage=load_and_validate_responses(args.responses,request_meta,scenarios)
        raw_resp.to_csv(out/"empirical_deepseek_scored_by_request.csv",index=False)
        scored.to_csv(out/"empirical_deepseek_scored_by_type.csv",index=False)
        per_ctx,mae_summary,lo_mae=empirical_mae_tables(scored)
        pref=recover_preferences(raw_resp,scenarios)
        pref_summary=pref[pref.condition_id!="label_only"].groupby(
            ["target_type","condition_id","history_length","conflict_direction"],dropna=False
        ).agg(
            median_recovered_ratio=("recovered_preference_ratio","median"),
            median_true_ratio=("true_preference_ratio","median"),
            median_absolute_ratio_error=("absolute_ratio_error","median"),
            valid_recoveries=("recovered_preference_ratio","count"),
            total_contexts=("context_id","nunique")
        ).reset_index()
        label_context,label_summary=label_influence(raw_resp)
        # Direct comparison for the behavior-learning condition: DeepSeek vs the
        # two Task 3 benchmarks on identical target types, histories and test quarters.
        ds_decisions = per_ctx[per_ctx.condition_id == "decisions_only"].copy()
        direct_compare = ds_decisions.merge(
            bench_raw, on=["target_type", "history_id", "history_length"],
            how="left", validate="one_to_one"
        )
        tables.update({
            "Response coverage":coverage,
            "Empirical MAE by group":per_ctx,
            "Empirical MAE summary":mae_summary,
            "DeepSeek vs benchmarks":direct_compare,
            "Label-only MAE":lo_mae,
            "Preference by context":pref,
            "Preference summary":pref_summary,
            "Label shift by group":label_context,
            "Label shift summary":label_summary
        })
        make_figures(out,desc,mae_summary,pref,label_summary)
        tables["Response validation"]=pd.DataFrame([{
            "note":"MAE is averaged over 75 historical quarters within each history context; confidence intervals use history contexts, not quarter rows.",
            "label_only_note":"Each label-only output is evaluated against each possible true policymaker type. This is a shared label-only model call, not five independent calls.",
            "preference_note":"Preference ratios are recovered by OLS of the model's predictions on the four empirical macro gaps; invalid signs or near-zero unemployment coefficients are flagged, not silently repaired.",
            "label_effect_note":"Label influence is the paired absolute prediction shift relative to Decisions Only for the same target type, history ID and quarter.",
        }])
    else:
        tables["Response status"]=pd.DataFrame([{
            "status":"Not complete",
            "detail":"The script has created requests for all four conditions. Submit the JSONL requests to the same DeepSeek model/settings, save request_id and predicted_bps (or raw_response), then rerun with --responses.",
            "requests":nreq
        }])

    xlsx=export_plain_excel(out,tables)
    metadata={
        "raw_quarters":int(len(raw)),"complete_case_quarters":int(len(complete)),
        "first_complete_quarter":str(complete.quarter.iloc[0]),
        "last_complete_quarter":str(complete.quarter.iloc[-1]),
        "contexts_in_source":int(len(contexts)),
        "contexts_by_condition":{str(k):int(v) for k,v in pd.Series([c["condition_id"] for c in contexts]).value_counts().items()},
        "requests_created":int(nreq),"includes_label_only":True,
        "responses_supplied":bool(args.responses),
        "excel":"Task3_Robustness_Results.xlsx",
        "excel_formatting":"None; plain data tables only."
    }
    (out/"run_metadata.json").write_text(json.dumps(metadata,indent=2),encoding="utf-8")
    print(json.dumps(metadata,indent=2))
    print(f"Excel: {xlsx.resolve()}")
    print(f"Requests: {(out/'empirical_robustness_requests.jsonl').resolve()}")
    print(f"Response template: {(out/'empirical_robustness_response_template.csv').resolve()}")
    print(f"Figures: {figdir.resolve()}")


if __name__=="__main__":
    main()
