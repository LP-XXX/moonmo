#!/usr/bin/env python3
"""Compare the generated public-API snapshots of the five public packages.

Each side must be an independent checkout of this repository where
``moon info --frozen . mo plural fs adapters/moonpug`` has already produced
``pkg.generated.mbti`` for exactly these five packages.  The script is read
only: it never runs ``moon`` and never writes to either checkout.

The five packages, their snapshot paths and their declared package IDs are
locked below.  Generated files of private, test and example packages are not
part of the comparison and cannot stand in for these five packages.

Exit status:
  0  both sides provide the five snapshots and every byte is identical
  1  a snapshot is missing, empty, declares the wrong package ID, or differs
  2  command-line usage error (argparse)
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import sys
from pathlib import Path

PACKAGES = (
    ("pkg.generated.mbti", "LP-XXX/moonmo"),
    ("mo/pkg.generated.mbti", "LP-XXX/moonmo/mo"),
    ("plural/pkg.generated.mbti", "LP-XXX/moonmo/plural"),
    ("fs/pkg.generated.mbti", "LP-XXX/moonmo/fs"),
    ("adapters/moonpug/pkg.generated.mbti", "LP-XXX/moonmo/adapters/moonpug"),
)

SIDES = ("base", "candidate")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def package_id(data: bytes) -> str | None:
    """Return the package ID declared by a generated .mbti file, if any."""
    for raw in data.splitlines():
        line = raw.decode("utf-8", "replace").strip()
        if line.startswith("package "):
            value = line[len("package "):].strip()
            if len(value) >= 2 and value[0] == '"' and value[-1] == '"':
                return value[1:-1]
            return value
    return None


def read_snapshot(root: Path, relative: str, expected: str, problems: list[str]) -> bytes | None:
    path = root / relative
    label = path.as_posix()
    if not path.is_file():
        problems.append(f"missing file: {label}")
        print(f"FAIL {relative} ({expected}): missing file {label}")
        return None
    data = path.read_bytes()
    if not data:
        problems.append(f"empty file: {label}")
        print(f"FAIL {relative} ({expected}): empty file {label}")
        return None
    declared = package_id(data)
    if declared != expected:
        problems.append(f"package ID mismatch: {label}: {declared!r} != {expected!r}")
        print(
            f"FAIL {relative}: package ID mismatch in {label}: "
            f"declared {declared!r}, expected {expected!r}"
        )
        return None
    print(f"ok   {relative} ({expected}): {len(data)} bytes sha256={sha256(data)} {label}")
    return data


def first_byte_difference(base: bytes, candidate: bytes) -> int | None:
    for index, (left, right) in enumerate(zip(base, candidate)):
        if left != right:
            return index
    if len(base) != len(candidate):
        return min(len(base), len(candidate))
    return None


def report_text_difference(relative: str, expected: str, base: bytes, candidate: bytes) -> None:
    base_lines = base.decode("utf-8", "replace").splitlines(keepends=True)
    candidate_lines = candidate.decode("utf-8", "replace").splitlines(keepends=True)
    diff = list(
        difflib.unified_diff(
            base_lines,
            candidate_lines,
            fromfile=f"base/{relative}",
            tofile=f"candidate/{relative}",
            n=2,
        )
    )
    if diff:
        print(f"--- line difference for {relative} ({expected}) ---")
        for line in diff:
            sys.stdout.write(line if line.endswith("\n") else line + "\n")
    else:
        print(f"--- no textual line difference for {relative} ({expected}) ---")
    offset = first_byte_difference(base, candidate)
    if offset is not None:
        left = base[offset:offset + 1].hex() or "<eof>"
        right = candidate[offset:offset + 1].hex() or "<eof>"
        print(
            f"first differing byte at offset {offset}: base={left} "
            f"candidate={right} (base {len(base)} bytes, candidate {len(candidate)} bytes)"
        )


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, type=Path, help="baseline checkout directory")
    parser.add_argument(
        "--candidate", required=True, type=Path, help="candidate checkout directory"
    )
    args = parser.parse_args(argv)

    roots = {"base": args.base.resolve(), "candidate": args.candidate.resolve()}
    for side in SIDES:
        if not roots[side].is_dir():
            print(f"FAIL {side} directory does not exist: {roots[side]}")
            return 1
    print(f"base:      {roots['base']}")
    print(f"candidate: {roots['candidate']}")

    problems: list[str] = []
    snapshots: dict[str, dict[str, bytes]] = {side: {} for side in SIDES}
    for relative, expected in PACKAGES:
        for side in SIDES:
            data = read_snapshot(roots[side], relative, expected, problems)
            if data is not None:
                snapshots[side][relative] = data

    mismatches = 0
    for relative, expected in PACKAGES:
        base = snapshots["base"].get(relative)
        candidate = snapshots["candidate"].get(relative)
        if base is None or candidate is None:
            continue
        if base == candidate:
            continue
        mismatches += 1
        problems.append(f"content differs: {relative} ({expected})")
        print(f"FAIL {relative} ({expected}): content differs")
        report_text_difference(relative, expected, base, candidate)

    print(
        "summary: "
        f"{len(PACKAGES)} locked package(s), "
        f"{len(snapshots['base']) + len(snapshots['candidate'])}/{len(PACKAGES) * 2} "
        f"snapshot files read, {mismatches} content mismatch(es), "
        f"{len(problems) - mismatches} structural problem(s)"
    )
    if problems:
        for problem in problems:
            print(f"PROBLEM: {problem}")
        print("result: FAIL")
        return 1
    print("result: PASS (5/5 packages byte-identical)")
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="backslashreplace")
    raise SystemExit(main(sys.argv[1:]))
