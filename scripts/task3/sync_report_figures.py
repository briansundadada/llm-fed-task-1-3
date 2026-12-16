#!/usr/bin/env python3
"""
Synchronize the five canonical PNG figures from the approved Word report
into results/task3/historical/figures.

This is a presentation-asset sync only:
- Does NOT call DeepSeek or any API.
- Does NOT rerun scoring or change Excel values.
- Does NOT modify report text or conclusions.
- The report is the source of truth for the final displayed figure versions.
"""
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "docs/task3/historical_robustness.docx"
FIGURES = ROOT / "results/task3/historical/figures"

MAPPING = {
    "image1.png": "Robustness_distribution_comparison.png",
    "image2.png": "Robustness_benchmark_comparison.png",
    "image3.png": "Robustness_MAE_by_condition.png",
    "image4.png": "Robustness_preference_recovery.png",
    "image5.png": "Robustness_label_influence.png",
}

FIGURES.mkdir(parents=True, exist_ok=True)
with ZipFile(REPORT) as archive:
    for source, target in MAPPING.items():
        data = archive.read(f"word/media/{source}")
        (FIGURES / target).write_bytes(data)
print("Synchronized 5 report figures. No API calls or analysis rerun.")
