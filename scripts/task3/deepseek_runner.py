#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Task 3 DeepSeek runner with full API-response diagnostics and safe resume."""
import argparse, csv, gzip, json, os, sys, time, socket
import urllib.request, urllib.error
from pathlib import Path

ENDPOINT = "https://api.deepseek.com/chat/completions"
MODEL = "deepseek-flash"
ROOT = Path(__file__).resolve().parents[2]
FIELDS = ["request_id", "context_id", "condition_id", "target_type", "history_id",
          "history_length", "scenario_id", "quarter", "model", "predicted_bps",
          "raw_response", "status", "error"]

def parse_prediction(content):
    if not content or not content.strip():
        return None
    text = content.strip()
    if text.startswith("```"):
        text = text.replace("```json", "").replace("```", "").strip()
    obj = json.loads(text)
    x = obj.get("rate_decision_bps")
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return None
    if int(x) != x:
        return None
    x = int(x)
    return x if -100 <= x <= 100 and x % 5 == 0 else None

def call_api(api_key, messages, timeout):
    body = {
        "model": MODEL, "messages": messages, "temperature": 0,
        # This task requires only one numeric JSON decision, not a written rationale.
        # Disable the default thinking mode so reasoning tokens cannot consume the
        # entire output budget before the required JSON answer is emitted.
        "thinking": {"type": "disabled"},
        "max_tokens": 512, "response_format": {"type": "json_object"},
        "stream": False
    }
    req = urllib.request.Request(
        ENDPOINT, data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}",
                 "Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    payload = json.loads(raw.decode("utf-8"))
    choices = payload.get("choices") or []
    if not choices:
        raise RuntimeError("API response has no choices. Full response: " + json.dumps(payload, ensure_ascii=False)[:3000])
    choice = choices[0]
    msg = choice.get("message") or {}
    content = msg.get("content")
    reasoning = msg.get("reasoning_content")
    meta = {
        "returned_model": payload.get("model"),
        "finish_reason": choice.get("finish_reason"),
        "content": content,
        "reasoning_content": reasoning,
        "usage": payload.get("usage"),
        "response_id": payload.get("id"),
    }
    return content, payload.get("model", MODEL), meta, payload

def append_csv(path, row):
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists() or path.stat().st_size == 0
    with path.open("a", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new: w.writeheader()
        w.writerow(row); f.flush()

def append_jsonl(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")
        f.flush()

def load_completed(path):
    done = set()
    if path.exists():
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if r.get("status") == "ok" and r.get("predicted_bps", "") != "":
                    done.add(r.get("request_id", ""))
    return done

def make_row(rec, model, pred="", raw="", status="error", error=""):
    return {k: rec.get(k, "") for k in
            ["request_id", "context_id", "condition_id", "target_type",
             "history_id", "history_length", "scenario_id", "quarter"]} | {
            "model": model, "predicted_bps": pred, "raw_response": raw,
            "status": status, "error": error}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--requests", default=str(ROOT / "data/task3/design/historical_requests.jsonl.gz"))
    ap.add_argument("--out", default=str(ROOT / "outputs/task3/api/empirical_deepseek_responses.csv"))
    ap.add_argument("--limit", type=int, default=1)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--timeout", type=int, default=90)
    ap.add_argument("--max-retries", type=int, default=2)
    ap.add_argument("--sleep", type=float, default=1.0)
    args = ap.parse_args()

    key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if not key:
        sys.exit("DEEPSEEK_API_KEY is not set in this terminal.")
    reqpath, outpath = Path(args.requests), Path(args.out)
    if not reqpath.exists():
        sys.exit(f"Request file not found: {reqpath}")
    errpath = outpath.with_name(outpath.stem + "_errors.csv")
    debugpath = outpath.with_name("deepseek_api_debug.jsonl")

    completed = load_completed(outpath)
    pending = []
    open_requests = gzip.open if reqpath.suffix == ".gz" else open
    with open_requests(reqpath, "rt", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rec = json.loads(line)
                if rec.get("request_id") not in completed:
                    pending.append(rec)
    if not args.all:
        pending = pending[:max(0, args.limit)]
    if not pending:
        print(f"No pending requests. Valid predictions: {len(completed)}")
        return

    print(f"Pending: {len(pending)} | already valid: {len(completed)}", flush=True)
    print(f"Model: {MODEL} | timeout: {args.timeout}s | output: {outpath}", flush=True)
    print("Diagnostic log: " + str(debugpath), flush=True)

    attempted = successes = failures = 0
    for i, rec in enumerate(pending, 1):
        attempted += 1
        print(f"\n[{i}/{len(pending)}] Sending {rec.get('request_id')} ...", flush=True)
        status, content, used_model, error, pred = "error", "", MODEL, "", ""
        last_meta, last_payload = {}, {}
        for attempt in range(args.max_retries + 1):
            try:
                content, used_model, last_meta, last_payload = call_api(key, rec["messages"], args.timeout)
                append_jsonl(debugpath, {"request_id": rec.get("request_id"),
                    "http_result": "received", "api_meta": last_meta,
                    "full_response": last_payload})
                print("  API response received.", flush=True)
                print("  finish_reason:", last_meta.get("finish_reason"), flush=True)
                print("  content:", repr(last_meta.get("content")), flush=True)
                print("  reasoning_content present:", bool(last_meta.get("reasoning_content")), flush=True)
                if last_meta.get("finish_reason") == "length":
                    error = "finish_reason=length: output token limit reached; response is incomplete."
                    break
                pred = parse_prediction(content or "")
                if pred is None:
                    error = ("Empty message.content. See deepseek_api_debug.jsonl; "
                             "finish_reason=" + str(last_meta.get("finish_reason")) +
                             "; reasoning_content_present=" + str(bool(last_meta.get("reasoning_content"))))
                    break
                status = "ok"
                break
            except urllib.error.HTTPError as e:
                detail = e.read().decode("utf-8", "replace")[:2000]
                error = f"HTTP {e.code}: {detail}"
                append_jsonl(debugpath, {"request_id": rec.get("request_id"), "http_error": error})
                print("  " + error, flush=True)
                if e.code in (400, 401, 402, 403):
                    break
                if e.code not in (408, 409, 425, 429, 500, 502, 503, 504):
                    break
            except (TimeoutError, socket.timeout) as e:
                error = f"Timeout after {args.timeout}s: {type(e).__name__}"
                append_jsonl(debugpath, {"request_id": rec.get("request_id"), "exception": error})
            except urllib.error.URLError as e:
                error = f"Network error: {e}"
                append_jsonl(debugpath, {"request_id": rec.get("request_id"), "exception": error})
            except Exception as e:
                error = f"{type(e).__name__}: {e}"
                append_jsonl(debugpath, {"request_id": rec.get("request_id"), "exception": error})
                break
            if attempt < args.max_retries:
                wait = min(20, 2 ** attempt)
                print(f"  Retry {attempt+1}/{args.max_retries} after {wait}s: {error}", flush=True)
                time.sleep(wait)

        raw_for_csv = content if content is not None else ""
        row = make_row(rec, used_model, pred if status == "ok" else "",
                       raw_for_csv, status, error)
        if status == "ok":
            append_csv(outpath, row); successes += 1
            print(f"  SUCCESS: predicted_bps={pred}; saved.", flush=True)
        else:
            append_csv(errpath, row); failures += 1
            print("  FAILED:", error, flush=True)
            print("  Full API diagnostics saved to:", debugpath, flush=True)
            if error.startswith(("HTTP 400:", "HTTP 401:", "HTTP 402:", "HTTP 403:")):
                print("  Fatal request/account error; stopping batch.", flush=True)
                break
        if args.sleep: time.sleep(args.sleep)

    print("\nSummary: attempted={}, valid={}, failed={}, total_valid={}".format(
        attempted, successes, failures, len(load_completed(outpath))), flush=True)
    print("Do not launch --all until the diagnostic log confirms a valid response.", flush=True)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nInterrupted. Completed rows remain saved; rerun to resume.", flush=True)
