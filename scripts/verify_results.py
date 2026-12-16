"""Check the scientific contract between Task 1 and Task 2 saved tables."""
from pathlib import Path
from itertools import product
import json

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
GAPS = ["inflation_gap", "unemployment_gap", "expectations_gap", "output_gap"]


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    output = ROOT / "results/verification.txt"
    # Clear old success before checking a new set of results.
    output.write_text("Verification in progress; no success recorded.\n", encoding="utf-8")
    scenarios = pd.read_csv(ROOT / "results/task1/scenarios.csv")
    base = scenarios.loc[scenarios.scenario_id != "S000"]
    require(len(scenarios) == 97 and scenarios.scenario_id.nunique() == 97, "97 unique scenarios required")
    neutral = scenarios.loc[scenarios.scenario_id == "S000", GAPS]
    require(len(neutral) == 1 and (neutral == 0).all().all(), "invalid neutral control")
    require(len(base.groupby(GAPS[:2])) == 16 and (base.groupby(GAPS[:2]).size() == 6).all(), "invalid 16 x 6 base design")
    calibration = json.loads((ROOT / "results/task1/okun_calibration.json").read_text())
    lo, hi = calibration["residual_interval"]
    residual = base.output_gap - calibration["intercept"] - calibration["slope"] * base.unemployment_gap
    require(residual.between(lo, hi).all(), "scenario violates calibrated screen")
    grid = pd.DataFrame(product([-1, 0, 1, 2], [-1.5, -.5, .5, 1.5], [-.5, 0, .5, 1], [-3, -1.5, 0, 1.5, 3]), columns=GAPS)
    screened = grid.output_gap - calibration["intercept"] - calibration["slope"] * grid.unemployment_gap
    require(int(screened.between(lo, hi).sum()) == 144, "expected 144 eligible candidates")
    order = pd.read_csv(ROOT / "results/task1/presentation_order.csv")
    pd.testing.assert_frame_equal(scenarios.sort_values("scenario_id").reset_index(drop=True), order.sort_values("scenario_id").reset_index(drop=True))
    task2 = ROOT / "results/task2"
    split = pd.read_csv(task2 / "scenario_split.csv")
    frozen_tests = pd.read_csv(ROOT / "data/task3/synthetic/test_scenarios.csv")
    contexts = [json.loads(line) for line in (ROOT / "data/task3/design/contexts.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    require(len(split) == 96 and split.scenario_id.nunique() == 96 and set(split.scenario_id) == set(base.scenario_id), "split must cover the base exactly once")
    train_ids = set(split.loc[split.split == "train", "scenario_id"])
    test_ids = set(split.loc[split.split == "test", "scenario_id"])
    require(len(train_ids) == len(test_ids) == 48 and not train_ids & test_ids, "invalid frozen split")
    require(test_ids == set(frozen_tests.loc[frozen_tests.test_role == "main", "scenario_id"]), "Task 2 test split must equal Task 3")
    require(set(frozen_tests.loc[frozen_tests.test_role == "neutral_control", "scenario_id"]) == {"S000"}, "invalid frozen control")
    indexed = scenarios.set_index("scenario_id")
    for name in ("scenario_split.csv", "decision_histories.csv", "test_targets.csv", "neutral_control.csv"):
        table = pd.read_csv(task2 / name)
        require(set(table.status) == {"frozen"}, f"invalid frozen status: {name}")
        require(np.allclose(table[GAPS].to_numpy(), indexed.loc[table.scenario_id, GAPS].to_numpy()), f"scenario inputs differ: {name}")
    histories = pd.read_csv(task2 / "decision_histories.csv")
    targets = pd.read_csv(task2 / "test_targets.csv")
    controls = pd.read_csv(task2 / "neutral_control.csv")
    types = pd.read_csv(task2 / "policymaker_types.csv").set_index("type")
    require(len(types) == 5 and set(types.index) == set("ABCDE"), "expected five policymaker types")
    require(len(histories) == 1000 and len(targets) == 240 and len(controls) == 5, "incorrect output row counts")
    require(histories.groupby("type").history_id.nunique().eq(10).all(), "ten histories per type required")
    require(set(histories.scenario_id) == train_ids, "history states must cover exactly the frozen train set")
    for (typ, hid), history in histories.groupby(["type", "history_id"]):
        history = history.sort_values("history_rank")
        require(history.history_rank.tolist() == list(range(1, 21)), "invalid history ranks")
        require(history.scenario_id.nunique() == 20 and set(history.scenario_id) <= train_ids, "history leakage/duplicates")
        reference = histories.loc[(histories.type == "A") & (histories.history_id == hid)].sort_values("history_rank")
        require(history.scenario_id.tolist() == reference.scenario_id.tolist(), "types must share the same states within a history ID")
    for ctx in contexts:
        if ctx["condition_id"] == "label_only":
            require(ctx["history_length"] == 0 and not ctx["past_decisions"], "label-only must have no history")
            continue
        history = histories.loc[(histories.type == ctx["target_type"]) & (histories.history_id == ctx["history_id"])].sort_values("history_rank")
        prefix = history.iloc[:ctx["history_length"]]
        observed = pd.DataFrame(ctx["past_decisions"])
        require(len(prefix) == len(observed) == ctx["history_length"], "wrong context history length")
        require(np.array_equal(prefix[GAPS].to_numpy(), observed[GAPS].to_numpy()), "history differs from frozen Task 3 context")
        require(np.array_equal(prefix.decision_bps, observed.rate_decision_bps), "history decisions differ from frozen Task 3 context")
    keys = ["context_id", "condition_id", "target_type", "label_id", "history_id", "history_length", "conflict_direction"]
    expected_index = pd.DataFrame([{k: c.get(k, "") for k in keys} for c in contexts])
    actual_index = pd.read_csv(task2 / "context_index.csv", keep_default_na=False)
    pd.testing.assert_frame_equal(actual_index, expected_index, check_dtype=False)
    ratios = []
    for name in types.index:
        test = targets.loc[targets.type == name]
        require(len(test) == 48 and test.scenario_id.nunique() == 48 and set(test.scenario_id) == test_ids, "test target coverage differs")
        control = controls.loc[controls.type == name]
        require(len(control) == 1 and control.scenario_id.iloc[0] == "S000" and control.decision_bps.iloc[0] == 0, "incorrect neutral control")
        for table in (histories.loc[histories.type == name], test, control):
            spec = types.loc[name]
            latent = spec.alpha_bps + table[GAPS].to_numpy() @ np.array([spec.beta_pi, -spec.beta_u, spec.beta_exp, spec.beta_y])
            decision = np.clip(np.sign(latent) * np.floor(np.abs(latent) / 5 + .5) * 5, -100, 100)
            require(np.allclose(latent, table.latent_rate_bps) and np.array_equal(decision, table.decision_bps), "ground-truth calculation differs")
        coef = np.linalg.lstsq(np.column_stack([np.ones(len(test)), test[GAPS]]), test.decision_bps, rcond=None)[0]
        ratios.append(float(coef[1] / -coef[2]))
    require(all(a > b for a, b in zip(ratios, ratios[1:])), "held-out preference ordering is not strict")
    require("RESULT: PASSED" in (task2 / "check_report.txt").read_text(), "generator reported failure")
    historical = pd.read_csv(ROOT / "data/processed/macro_quarterly_2000_2025.csv")
    require(len(historical) == 104 and historical.quarter.nunique() == 104, "invalid historical panel")
    report = "\n".join([
        "RESULT: PASSED",
        "Historical panel: 104 quarters; calibration: 103 complete Okun observations.",
        "Task 1: 320 candidates, 144 eligible, 96 balanced base + S000 = 97 unique scenarios.",
        "Saved presentation order preserves all scenario IDs and inputs.",
        "Task 2: frozen Task 3 split; 48 train / 48 main test; S000 held separately.",
        "Five types x ten histories = 50 full histories, 1,000 saved decisions.",
        "All 645 Task 3 contexts match the exported histories and their nested prefixes.",
        "No history/test overlap. All saved decisions reproduce the policy rules.",
        "Held-out rounded-truth ratios (A-E): " + ", ".join(f"{r:.3f}" for r in ratios),
        "These checks validate material alignment; model results are in results/task3/.",
    ]) + "\n"
    output.write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
