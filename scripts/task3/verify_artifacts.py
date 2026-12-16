#!/usr/bin/env python3
"""Read-only integrity and coverage checks for the supplied Task 3 artifacts."""
import csv
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]


def sha256(stream):
    digest = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b''):
        digest.update(block)
    return digest.hexdigest()


def read_csv(relative):
    with (ROOT / relative).open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def main():
    manifest = json.loads((ROOT / 'docs/task3/file_manifest.json').read_text(encoding='utf-8'))
    for item in manifest['files']:
        path = ROOT / item['destination']
        with path.open('rb') as stream:
            assert sha256(stream) == item['stored_sha256'], f'Changed destination: {path}'
        if item['action'] == 'lossless_gzip':
            with gzip.open(path, 'rb') as stream:
                original = sha256(stream)
        elif item['action'] == 'authorized_update':
            # Current bytes are checked above; source hashes retain the audit trail
            # for explicitly requested metadata, unit-label and report updates.
            assert item.get('update_note'), f'Missing update description: {path}'
            continue
        elif 'original_copy' in item:
            with (ROOT / item['original_copy']).open('rb') as stream:
                original = sha256(stream)
        else:
            original = item['stored_sha256']
        assert original == item['original_sha256'], f'Original bytes not preserved: {path}'
    print(f'PASS: {len(manifest["files"])} source records checked, including authorized updates and lossless gzip.')

    prompts = json.loads((ROOT / 'data/task3/design/prompts.json').read_text(encoding='utf-8'))
    assert prompts['status'] == 'frozen_completed_experiments'

    contexts = [json.loads(line) for line in
                (ROOT / 'data/task3/design/contexts.jsonl').read_text(encoding='utf-8').splitlines() if line.strip()]
    context_ids = {r['context_id'] for r in contexts}
    assert len(context_ids) == len(contexts) == 645
    assert Counter(r['condition_id'] for r in contexts) == {
        'decisions_only': 200, 'aligned': 200, 'conflict': 240, 'label_only': 5}
    scenarios = read_csv('data/task3/design/historical_scenarios_with_truth.csv')
    assert len(scenarios) == 75
    expected = {f'{ctx}__{s["scenario_id"]}' for ctx in context_ids for s in scenarios}
    with gzip.open(ROOT / 'data/task3/design/historical_requests.jsonl.gz', 'rt', encoding='utf-8') as stream:
        counts = Counter(json.loads(line)['request_id'] for line in stream if line.strip())
    assert set(counts) == expected and set(counts.values()) == {1}

    responses = read_csv('data/task3/historical/responses.csv')
    by_request = read_csv('results/task3/historical/empirical_deepseek_scored_by_request.csv')
    template = read_csv('data/task3/design/historical_response_template.csv')
    for label, rows in [('responses', responses), ('scored requests', by_request), ('template', template)]:
        assert len(rows) == len(expected) and {r['request_id'] for r in rows} == expected, label
    predictions = {r['request_id']: int(r['predicted_bps']) for r in responses}
    assert all(r['status'] == 'ok' for r in responses)
    assert all(-100 <= value <= 100 and value % 5 == 0 for value in predictions.values())
    assert all(float(r['predicted_bps']) == predictions[r['request_id']] for r in by_request)
    by_type = read_csv('results/task3/historical/empirical_deepseek_scored_by_type.csv')
    assert len(by_type) == 49875
    assert len({(r['request_id'], r['target_type']) for r in by_type}) == len(by_type)
    for row in by_type:
        assert float(row['predicted_bps']) == predictions[row['request_id']]
        assert float(row['true_bps']) == float(row[f'true_{row["target_type"]}_bps'])
        assert float(row['abs_error_bps']) == abs(float(row['predicted_bps']) - float(row['true_bps']))
    print('PASS: 645 contexts x 75 historical quarters = 48,375 unique valid responses; scored tables agree.')

    synthetic = read_csv('data/task3/synthetic/responses.csv')
    selected = [r for r in synthetic if r['selected_for_analysis'].lower() in ('1', 'true')]
    tests = read_csv('data/task3/synthetic/test_scenarios.csv')
    expected_synthetic = {f'{ctx}__{s["scenario_id"]}' for ctx in context_ids for s in tests}
    assert len(tests) == 49 and len(synthetic) == 31625 and len(selected) == 31605
    assert len({r['request_id'] for r in selected}) == len(selected)
    assert {r['request_id'] for r in selected} == expected_synthetic
    print('PASS: 31,625 synthetic attempt records retain 31,605 selected unique answers over 49 test states.')

    figures = {
        'image1.png': 'Robustness_distribution_comparison.png',
        'image2.png': 'Robustness_benchmark_comparison.png',
        'image3.png': 'Robustness_MAE_by_condition.png',
        'image4.png': 'Robustness_preference_recovery.png',
        'image5.png': 'Robustness_label_influence.png',
    }
    with ZipFile(ROOT / 'docs/task3/historical_robustness.docx') as report:
        for source, target in figures.items():
            assert report.read('word/media/' + source) == (ROOT / 'results/task3/historical/figures' / target).read_bytes()
    print('PASS: all five published figures are byte-identical to the final Word report assets.')
    print('All Task 3 artifact checks passed. No files changed; no model calls made.')


if __name__ == '__main__':
    main()
