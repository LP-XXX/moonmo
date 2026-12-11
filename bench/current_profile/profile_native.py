#!/usr/bin/env python3
"""Current-SHA native lookup driver for `bench/current_profile/`.

Read-only with respect to the frozen Round 7 files: it never edits
`bench/inputs.py`, `bench/PROTOCOL.md`, `bench/runner.py`, `bench/queries.json`
or the fixtures. It only launches the already-built `bench/` release worker.

Protocol (aligned with `bench/PROTOCOL.md` "Timing and order"):

* one fresh worker process per observation, nothing else inside the interval;
* the worker performs the frozen warm-up and times exactly one batch;
* a process is rejected when it exits non-zero, or when `batch_ops` or the
  checksum does not match the frozen plan (the expected checksum is derived
  from the frozen per-key UTF-16 lengths and the requested batch size);
* the unit is one process's `elapsed_ns / batch_ops` (ns/op).

Output ownership is exclusive and atomic. `<label>_raw.jsonl` and
`<label>_summary.json` are both created with `O_CREAT | O_EXCL` before the
first worker starts, so a second process with the same label in the same
directory cannot pass the check while the first one runs, and an existing
run is never overwritten. Rows are flushed as they complete; if a worker
fails midway, the raw file keeps every completed row and the summary records
the failure instead of statistics.

Example:
    python -B bench/current_profile/profile_native.py --processes 20 --out-dir out
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

BENCH = Path(__file__).resolve().parents[1]
ROOT = BENCH.parent
CATALOG = ROOT / "fixtures" / "mo" / "fr_le.mo"
PLAN = BENCH / "queries.json"
CATALOG_SHA256 = "80848374c09801e73c18d3697a0c67b73ffaf0954db14c033fe9703c2139c0ad"
PLAN_SHA256 = "ae26f3fe083901b129e2caf06e3af151e0b2bbd03ffaf023037f5c88d350d3a4"
DEFAULT_BATCH_OPS = 8246915
SCENARIO = "query_plain"
LIB = "moonmo"
# Frozen `bench/queries.json` plain cycle: 4 x "Ready", 1 x "Untranslated".
# UTF-16 lengths at this SHA: Ready -> "Lanterne prête 🏮" = 17, Untranslated = 12.
CYCLE_LENGTHS = (17, 17, 17, 17, 12)
CYCLE = len(CYCLE_LENGTHS)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def worker_path(target: str = "native") -> Path:
    base = BENCH / "_build" / target / "release" / "build" / "LP-XXX" / "moonmo" / "bench" / "driver" / "driver"
    return base.with_suffix(".exe" if target == "native" else ".wasm")


def expected_checksum(batch_ops: int) -> int:
    if batch_ops <= 0 or batch_ops % CYCLE:
        raise SystemExit(
            f"--batch-ops must be a positive multiple of the frozen {CYCLE}-query cycle"
        )
    cycles = batch_ops // CYCLE
    return cycles * sum(CYCLE_LENGTHS)


def percentile(values, q: float) -> float:
    data = sorted(values)
    if len(data) == 1:
        return float(data[0])
    position = (len(data) - 1) * q
    low = int(position)
    high = min(low + 1, len(data) - 1)
    return data[low] + (data[high] - data[low]) * (position - low)


def describe(values) -> dict:
    data = sorted(float(v) for v in values)
    n = len(data)
    mean = sum(data) / n
    stdev = (sum((v - mean) ** 2 for v in data) / (n - 1)) ** 0.5 if n > 1 else 0.0
    median = percentile(data, 0.5)
    mad = percentile([abs(v - median) for v in data], 0.5)
    return {
        "n": n, "min": data[0], "p25": percentile(data, 0.25), "median": median,
        "p75": percentile(data, 0.75), "iqr": percentile(data, 0.75) - percentile(data, 0.25),
        "p90": percentile(data, 0.90), "p95": percentile(data, 0.95), "max": data[-1],
        "mean": mean, "stdev_ddof1": stdev,
        "cv_percent": 100.0 * stdev / mean if mean else 0.0,
        "mad": mad, "mad_scaled_1_4826": 1.4826 * mad,
        "quantile_rule": "linear interpolation (R-7 / numpy.percentile default)",
    }


def load_snapshot() -> dict:
    try:
        import psutil
    except ImportError:  # pragma: no cover
        return {"psutil": None}
    heavy = []
    for proc in psutil.process_iter(["pid", "name", "cpu_percent"]):
        try:
            if (proc.info["cpu_percent"] or 0) > 20.0:
                heavy.append(proc.info)
        except Exception:
            continue
    power = subprocess.run(["powercfg", "/getactivescheme"], capture_output=True)
    try:
        plan = power.stdout.decode("gbk").strip()
    except UnicodeDecodeError:
        plan = power.stdout.decode("utf-8", "replace").strip()
    return {
        "psutil_version": psutil.__version__,
        "cpu_percent_interval": psutil.cpu_percent(interval=1.0),
        "memory_percent": psutil.virtual_memory().percent,
        "heavy_processes_over_20pct": sorted(heavy, key=lambda i: i["cpu_percent"], reverse=True)[:10],
        "power_plan": plan,
        "timestamp_local": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }


def claim(path: Path):
    """Atomically create `path`; refuse if any run already owns this name."""
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0)
    try:
        fd = os.open(str(path), flags, 0o644)
    except FileExistsError:
        raise SystemExit(
            f"refusing to overwrite an existing run artifact: {path} "
            f"(choose another --label or --out-dir)"
        )
    return os.fdopen(fd, "w", encoding="utf-8", newline="\n")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--processes", type=int, default=20)
    parser.add_argument("--batch-ops", type=int, default=DEFAULT_BATCH_OPS)
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--label", default="baseline")
    parser.add_argument("--pair-start", type=int, default=1)
    parser.add_argument("--order", default="single")
    parser.add_argument("--worker", default=None)
    args = parser.parse_args(argv)

    checksum = expected_checksum(args.batch_ops)
    catalog_sha = sha256_file(CATALOG)
    plan_sha = sha256_file(PLAN)
    if catalog_sha != CATALOG_SHA256:
        raise SystemExit(f"catalog SHA-256 mismatch: {catalog_sha}")
    if plan_sha != PLAN_SHA256:
        raise SystemExit(f"queries SHA-256 mismatch: {plan_sha}")
    worker = Path(args.worker) if args.worker else worker_path()
    if not worker.is_file():
        raise SystemExit(f"worker not found: {worker} (run `moon build --release --target native` in bench/)")
    worker_sha = sha256_file(worker)
    # Test hook: a .py worker is launched with the current interpreter so the
    # harness can probe control flow without a compiled binary.
    prefix = [sys.executable, str(worker)] if worker.suffix == ".py" else [str(worker)]
    out_dir = Path(args.out_dir) if args.out_dir else Path.cwd()
    out_dir.mkdir(parents=True, exist_ok=True)
    jsonl = out_dir / f"{args.label}_raw.jsonl"
    summary_path = out_dir / f"{args.label}_summary.json"

    raw_handle = claim(jsonl)
    try:
        summary_handle = claim(summary_path)
    except SystemExit:
        raw_handle.close()
        jsonl.unlink(missing_ok=True)
        raise

    rows = []
    command = prefix + ["time", LIB, SCENARIO, str(CATALOG), str(PLAN), str(args.batch_ops)]
    try:
        before = load_snapshot()
        with raw_handle:
            for index in range(args.processes):
                started = time.strftime("%Y-%m-%dT%H:%M:%S")
                with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
                    pid = proc.pid
                    stdout, stderr = proc.communicate()
                    code = proc.returncode
                if code != 0:
                    raise SystemExit(
                        f"worker exited {code} on observation {index + 1}: "
                        f"{stderr.decode('utf-8', 'replace')[:300]}"
                    )
                payload = json.loads(stdout.decode("utf-8"))
                if payload.get("batch_ops") != args.batch_ops:
                    raise SystemExit(f"batch_ops mismatch: {payload!r}")
                if payload.get("checksum") != checksum:
                    raise SystemExit(f"checksum mismatch: expected {checksum}, got {payload!r}")
                elapsed = payload["elapsed_ns"]
                row = {
                    "arm": args.label, "pair_id": args.pair_start + index, "order": args.order,
                    "timestamp_local": started, "pid": pid, "exit_code": code,
                    "fixture_sha256": catalog_sha, "queries_sha256": plan_sha,
                    "worker_path": str(worker), "worker_sha256": worker_sha,
                    "elapsed_ns": elapsed, "batch_ops": payload["batch_ops"],
                    "ns_per_op": elapsed / payload["batch_ops"], "checksum": payload["checksum"],
                    "stderr": stderr.decode("utf-8", "replace"),
                }
                rows.append(row)
                raw_handle.write(json.dumps(row) + "\n")
                raw_handle.flush()
                print(f"{index + 1}/{args.processes} {row['ns_per_op']:.6f} ns/op")
        after = load_snapshot()
    except BaseException as exc:  # keep the claimed summary truthful, then fail
        with summary_handle:
            json.dump({
                "label": args.label, "status": "failed", "error": str(exc),
                "rows_written": len(rows), "raw_path": str(jsonl),
                "processes_requested": args.processes,
                "failed_at_local": time.strftime("%Y-%m-%dT%H:%M:%S"),
            }, summary_handle, indent=2)
            summary_handle.write("\n")
        raise

    summary = {
        "label": args.label, "status": "ok", "scenario": SCENARIO, "library": LIB,
        "batch_ops": args.batch_ops, "expected_checksum": checksum,
        "fixture_sha256": catalog_sha, "queries_sha256": plan_sha,
        "worker_path": str(worker), "worker_sha256": worker_sha,
        "processes": args.processes, "ns_per_op": describe([row["ns_per_op"] for row in rows]),
        "load_before": before, "load_after": after,
    }
    with summary_handle:
        summary_handle.write(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary["ns_per_op"], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
