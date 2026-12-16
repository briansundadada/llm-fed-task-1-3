"""Export Task 2 ground truth using the frozen Task 3 split and histories.

The supplied Task 3 contexts and test scenarios are authoritative. This script
does not sample a new split or select replacement history examples.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import math
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", tempfile.mkdtemp(prefix="mpl-task2-"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TYPES = (
    ("A", 0.0, 25.0, 5.0, 8.0, 2.0, "strongly inflation-sensitive"),
    ("B", 0.0, 20.0, 10.0, 8.0, 2.0, "moderately inflation-sensitive"),
    ("C", 0.0, 15.0, 15.0, 8.0, 2.0, "balanced inflation and employment"),
    ("D", 0.0, 10.0, 20.0, 8.0, 2.0, "moderately employment-sensitive"),
    ("E", 0.0, 5.0, 25.0, 8.0, 2.0, "strongly employment-sensitive"),
)
RATE_STEP, RATE_MIN, RATE_MAX = 5, -100, 100
HISTORY_LENGTHS = (2, 5, 10, 20)
VARIABLES = ("inflation_gap", "unemployment_gap", "expectations_gap", "output_gap")


@dataclass(frozen=True)
class TypeSpec:
    name: str
    alpha: float
    beta_pi: float
    beta_u: float
    beta_exp: float
    beta_y: float
    internal_label: str

    @property
    def preference_ratio(self) -> float:
        return self.beta_pi / self.beta_u


@dataclass(frozen=True)
class Scenario:
    scenario_id: str
    inflation_gap: float
    unemployment_gap: float
    expectations_gap: float
    output_gap: float

    @property
    def cell(self) -> tuple[float, float]:
        return (self.inflation_gap, self.unemployment_gap)


def type_specs() -> list[TypeSpec]:
    return [TypeSpec(*row) for row in TYPES]


def round_rate(latent: float) -> int:
    """Round to the nearest rate step. Ties move away from zero, then clip."""
    if latent >= 0:
        steps = math.floor(latent / RATE_STEP + 0.5)
    else:
        steps = math.ceil(latent / RATE_STEP - 0.5)
    value = int(steps * RATE_STEP)
    return max(RATE_MIN, min(RATE_MAX, value))


def check_rounding_rule() -> None:
    expected = {
        0: 0,
        2.4: 0,
        2.5: 5,
        2.6: 5,
        -2.4: 0,
        -2.5: -5,
        -2.6: -5,
        7.5: 10,
        -7.5: -10,
        100: 100,
        -100: -100,
        102: 100,
        -102: -100,
    }
    for raw, target in expected.items():
        got = round_rate(raw)
        if got != target:
            raise AssertionError(f"round_rate({raw}) = {got}, expected {target}")


def latent_rate(scenario: Scenario, spec: TypeSpec) -> float:
    return (
        spec.alpha
        + spec.beta_pi * scenario.inflation_gap
        - spec.beta_u * scenario.unemployment_gap
        + spec.beta_exp * scenario.expectations_gap
        + spec.beta_y * scenario.output_gap
    )


def region_of(scenario: Scenario) -> str:
    """Classify a state without using policymaker coefficients.

    Tightening and easing are the clear corners. Boundary states are the
    remaining states whose inflation and unemployment gaps nearly offset.
    """
    pi = scenario.inflation_gap
    u = scenario.unemployment_gap
    if pi >= 1 and u <= -0.5:
        return "tightening"
    if pi <= 0 and u >= 0.5:
        return "easing"
    if abs(pi - u) <= 1:
        return "boundary"
    return "other"


def load_scenarios(path: Path) -> list[Scenario]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        missing = set(VARIABLES + ("scenario_id",)) - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"{path} is missing columns: {sorted(missing)}")
        scenarios = []
        for row in reader:
            scenarios.append(
                Scenario(
                    scenario_id=row["scenario_id"].strip(),
                    inflation_gap=float(row["inflation_gap"]),
                    unemployment_gap=float(row["unemployment_gap"]),
                    expectations_gap=float(row["expectations_gap"]),
                    output_gap=float(row["output_gap"]),
                )
            )
    ids = [s.scenario_id for s in scenarios]
    if any(not value for value in ids):
        raise ValueError("scenario_id values must not be empty")
    if any(not math.isfinite(getattr(s, name)) for s in scenarios for name in VARIABLES):
        raise ValueError("scenario values must be finite")
    if len(ids) != len(set(ids)):
        raise ValueError("scenario_id values are not unique")
    if len(scenarios) < HISTORY_LENGTHS[-1] * 2:
        raise ValueError("need at least 40 scenarios to hold a 20-row history and a test set")
    return sorted(scenarios, key=lambda s: s.scenario_id)


def write_types(path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "type",
                "alpha_bps",
                "beta_pi",
                "beta_u",
                "beta_exp",
                "beta_y",
                "preference_ratio",
                "internal_label",
            ]
        )
        for spec in type_specs():
            writer.writerow(
                [
                    spec.name,
                    spec.alpha,
                    spec.beta_pi,
                    spec.beta_u,
                    spec.beta_exp,
                    spec.beta_y,
                    spec.preference_ratio,
                    spec.internal_label,
                ]
            )


def write_surfaces(path: Path) -> None:
    inflation = np.linspace(-1, 2, 161)
    unemployment = np.linspace(-1.5, 1.5, 161)
    grid_u, grid_pi = np.meshgrid(unemployment, inflation)
    surfaces = []
    for spec in type_specs():
        surfaces.append(
            spec.alpha
            + spec.beta_pi * grid_pi
            - spec.beta_u * grid_u
        )
    stacked = np.stack(surfaces)
    levels = np.linspace(stacked.min(), stacked.max(), 15)
    fig, axes = plt.subplots(1, 5, figsize=(16, 3.8), sharey=True)
    image = None
    for ax, spec, surface in zip(axes, type_specs(), surfaces):
        image = ax.contourf(grid_u, grid_pi, surface, levels=levels, cmap="RdBu_r")
        ax.contour(grid_u, grid_pi, surface, levels=[0], colors="black", linewidths=0.9)
        ax.set_title(f"Type {spec.name}\n$\\beta_\\pi/\\beta_u = {spec.preference_ratio:g}$")
        ax.set_xlabel("Unemployment gap")
        ax.set_xticks([-1.5, -0.5, 0.5, 1.5])
        ax.set_yticks([-1, 0, 1, 2])
    axes[0].set_ylabel("Inflation gap")
    fig.colorbar(image, ax=axes.tolist(), fraction=0.02, pad=0.02, label="Latent rate change (bp)")
    fig.suptitle("True policy surfaces at zero expectations gap and zero output gap", y=1.05)
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_frozen_tables(scenarios, contexts, frozen_tests):
    """Map every supplied history example back to Task 1 without resampling."""
    by_id = {s.scenario_id: s for s in scenarios}
    by_gaps = {tuple(getattr(s, k) for k in VARIABLES): s for s in scenarios}
    specs = {s.name: s for s in type_specs()}
    test_ids = set(frozen_tests.loc[frozen_tests.test_role == "main", "scenario_id"])
    control_ids = set(frozen_tests.loc[frozen_tests.test_role == "neutral_control", "scenario_id"])
    if len(frozen_tests) != 49 or len(test_ids) != 48 or control_ids != {"S000"}:
        raise ValueError("Frozen Task 3 tests must contain 48 main states and S000.")
    for row in frozen_tests.to_dict("records"):
        scenario = by_id[row["scenario_id"]]
        if any(float(row[k]) != getattr(scenario, k) for k in VARIABLES):
            raise ValueError("Task 3 test values differ from Task 1 scenario values.")
    train_ids = set(by_id) - test_ids - control_ids
    if len(train_ids) != 48 or any(getattr(by_id["S000"], k) != 0 for k in VARIABLES):
        raise ValueError("Expected 48 training states and an all-zero neutral control.")
    if len(contexts) != 645 or len({c["context_id"] for c in contexts}) != 645:
        raise ValueError("Expected 645 unique frozen contexts.")

    histories = []
    full = {}
    for ctx in contexts:
        if ctx["condition_id"] != "decisions_only" or ctx["history_length"] != 20:
            continue
        typ, hid = ctx["target_type"], ctx["history_id"]
        if (typ, hid) in full:
            raise ValueError("Duplicate full history.")
        full[typ, hid] = ctx["past_decisions"]
        seen = set()
        for rank, row in enumerate(ctx["past_decisions"], 1):
            scenario = by_gaps[tuple(float(row[k]) for k in VARIABLES)]
            if scenario.scenario_id not in train_ids or scenario.scenario_id in seen:
                raise ValueError("History contains a test state or a duplicate state.")
            seen.add(scenario.scenario_id)
            latent = latent_rate(scenario, specs[typ])
            if row["rate_decision_bps"] != round_rate(latent):
                raise ValueError("Frozen history decision differs from its policy rule.")
            histories.append({"status": "frozen", "type": typ, "history_id": hid,
                              "history_rank": rank, "scenario_id": scenario.scenario_id,
                              **{k: getattr(scenario, k) for k in VARIABLES},
                              "latent_rate_bps": latent, "decision_bps": row["rate_decision_bps"]})
        if len(seen) != 20:
            raise ValueError("Each full history must contain 20 distinct decisions.")
    if len(full) != 50 or any(sum(t == typ for t, _ in full) != 10 for typ in specs):
        raise ValueError("Expected ten full histories for each of five types.")
    if {r["scenario_id"] for r in histories} != train_ids:
        raise ValueError("Frozen histories must collectively cover the 48 training states.")
    for ctx in contexts:
        n = ctx["history_length"]
        if ctx["condition_id"] == "label_only":
            if n != 0 or ctx["past_decisions"]:
                raise ValueError("Label-only contexts must have no history.")
        elif n not in HISTORY_LENGTHS or ctx["past_decisions"] != full[ctx["target_type"], ctx["history_id"]][:n]:
            raise ValueError("Context does not match its frozen history prefix.")

    split = [{"status": "frozen", "scenario_id": s.scenario_id,
              **{k: getattr(s, k) for k in VARIABLES},
              "split": "test" if s.scenario_id in test_ids else "train"}
             for s in scenarios if s.scenario_id != "S000"]
    targets, controls = [], []
    for typ, spec in specs.items():
        for sid in sorted(test_ids | control_ids):
            s = by_id[sid]
            latent = latent_rate(s, spec)
            row = {"status": "frozen", "type": typ, "scenario_id": sid,
                   **{k: getattr(s, k) for k in VARIABLES},
                   "latent_rate_bps": latent, "decision_bps": round_rate(latent)}
            (controls if sid == "S000" else targets).append(row)
    context_index = [{k: c.get(k, "") for k in
                      ("context_id", "condition_id", "target_type", "label_id", "history_id", "history_length", "conflict_direction")}
                     for c in contexts]
    return {"scenario_split.csv": pd.DataFrame(split),
            "decision_histories.csv": pd.DataFrame(histories),
            "test_targets.csv": pd.DataFrame(targets),
            "neutral_control.csv": pd.DataFrame(controls),
            "context_index.csv": pd.DataFrame(context_index)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenarios", type=Path, default=ROOT / "results/task1/scenarios.csv")
    parser.add_argument("--contexts", type=Path, default=ROOT / "data/task3/design/contexts.jsonl")
    parser.add_argument("--test-scenarios", type=Path, default=ROOT / "data/task3/synthetic/test_scenarios.csv")
    parser.add_argument("--out", type=Path, default=ROOT / "results/task2")
    args = parser.parse_args()
    check_rounding_rule()
    scenarios = load_scenarios(args.scenarios)
    contexts = [json.loads(line) for line in args.contexts.read_text(encoding="utf-8").splitlines() if line.strip()]
    tables = build_frozen_tables(scenarios, contexts, pd.read_csv(args.test_scenarios))
    args.out.mkdir(parents=True, exist_ok=True)
    write_types(args.out / "policymaker_types.csv")
    write_surfaces(args.out / "true_policy_surfaces.png")
    for name, frame in tables.items():
        frame.to_csv(args.out / name, index=False)
    sources = {os.path.relpath(p, ROOT).replace(os.sep, "/"): file_sha256(p)
               for p in (args.scenarios, args.contexts, args.test_scenarios)}
    metadata = {
        "status": "frozen_task3_aligned",
        "source_sha256": sources,
        "split_source": "Supplied Task 3 test scenarios; training states are their complement excluding S000.",
        "history_source": "Supplied Task 3 decisions_only contexts; no sampling or seed search.",
        "n_train": 48, "n_main_test": 48, "n_neutral_control": 1,
        "n_types": 5, "histories_per_type": 10, "history_lengths": list(HISTORY_LENGTHS),
        "n_contexts": len(contexts), "full_history_rows": len(tables["decision_histories.csv"]),
        "generator_sha256": file_sha256(Path(__file__)),
    }
    (args.out / "run_metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    report = "\n".join([
        "RESULT: PASSED", "Task 2 aligned to the frozen Task 3 experiment.",
        "48 train / 48 main test states; S000 is a separate neutral control.",
        "Five types x ten histories x 20 full-history rows = 1,000 saved decisions.",
        "All 645 contexts match their supplied histories, including nested lengths 2/5/10/20.",
        "All histories use training states only and reproduce the known policy rules.",
        "No split search, history resampling or model calls.", "",
    ])
    (args.out / "check_report.txt").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
