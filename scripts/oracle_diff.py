"""Regenerate the golden queries, or check both GNUTranslations and moonmo."""

import argparse
import gettext
import json
import re
import struct
import subprocess
import tempfile
from pathlib import Path

from build_fixtures import malformed_images
from plural_samples import BOOK_FIXTURES, CAT_FIXTURES, DAY_FIXTURES, SAMPLES

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"
GOLDEN = FIXTURES / "oracle" / "golden.json"
TARGETS = ("native", "wasm-gc", "wasm")
QUERY_ERRORS = {
    "division_by_zero": "DivisionByZero",
    "modulo_by_zero": "DivisionByZero",
    "invalid_index": "InvalidPluralIndex",
    "missing_form": "PluralFormOutOfRange",
}


def metadata(catalog):
    headers = catalog.info()
    rule = headers.get("plural-forms")
    return {
        "headers": headers, "language": headers.get("language"),
        "charset": catalog.charset(), "plural_forms_raw": rule,
        "nplurals": int(re.search(r"\bnplurals\s*=\s*(\d+)", rule)[1]) if rule else 2,
        "raw_header": catalog.gettext(""),
    }


def queries(fixture):
    msg, plural = ("cat", "cats") if fixture in CAT_FIXTURES else ("lamp", "lamps")
    if fixture in BOOK_FIXTURES:
        msg, plural = "book", "books"
    if fixture in DAY_FIXTURES:
        msg, plural = "{n} day", "{n} days"
    yield ["metadata"]
    for key in ("", "Ready", "Open", "Untranslated", "blank", "absent", msg):
        yield ["gettext", key]
    for ctx, key in (("menu", "Open"), ("status", "Open"), ("other", "Open"),
                     ("inventory", msg), ("", "Ready")):
        yield ["pgettext", ctx, key]
    for n in SAMPLES.get(fixture, (0, 1, 2, 5)):
        yield ["ngettext", msg, plural, n]
        yield ["npgettext", "inventory", msg, plural, n]
        yield ["ngettext", "missing", "missing plural", n]
        yield ["npgettext", "other", msg, plural, n]


def python_rows(path, reject_at_load):
    file = path.relative_to(FIXTURES).as_posix()

    def row(query, value, **provenance):
        return {"file": file, "query": query, "value": value, **provenance}

    with path.open("rb") as stream:
        try:
            catalog = gettext.GNUTranslations(stream)
        except (OSError, ValueError, LookupError, struct.error):
            if file not in reject_at_load:
                raise
            catalog = None
    if file in reject_at_load:
        yield row(["load"], False, python=catalog is not None)
        return
    yield row(["load"], True)
    if path.parent == FIXTURES / "malformed" and path.stem in QUERY_ERRORS:
        yield row(["metadata"], metadata(catalog))
        # These rules load, but checked queries fail for a specific count.
        for method, args in (("ngettext", ["lamp", "lamps", 2]),
                             ("npgettext", ["ctx", "lamp", "lamps", 2])):
            try:
                observed = getattr(catalog, method)(*args)
            except ZeroDivisionError:
                observed = {"error": "ZeroDivisionError"}
            yield row(["checked_" + method, *args], QUERY_ERRORS[path.stem], python=observed)
        return
    for query in queries(path.stem.rsplit("_", 1)[0]):
        method, *args = query
        value = metadata(catalog) if method == "metadata" else getattr(catalog, method)(*args)
        yield row(query, value)


def reference():
    reject = {f"malformed/{name}.mo" for name, _ in malformed_images()
              if name not in QUERY_ERRORS}
    paths = sorted(FIXTURES.rglob("*.mo"))
    names = {p.relative_to(FIXTURES).as_posix() for p in paths}
    required = reject | {f"malformed/{name}.mo" for name in QUERY_ERRORS}
    required.update(f"malformed/explicit_empty_{order}.mo" for order in ("le", "be"))
    required.update(f"mo/{po.stem}_{layout}.mo" for po in (FIXTURES / "po").glob("*.po")
                    for layout in ("le", "be", "nohash"))
    if required - names:
        raise ValueError(f"Missing fixtures: {sorted(required - names)}")
    return [row for path in paths for row in python_rows(path, reject)]


def run_target(target, output, fixtures=FIXTURES):
    subprocess.run(["moon", "run", "--target", target, "fs/oracle", "--",
                    str(fixtures), str(output)], cwd=ROOT, check=True)


def differences(expected, actual, label):
    count = 0
    for i in range(max(len(expected), len(actual))):
        want = expected[i] if i < len(expected) else "<extra row>"
        got = actual[i] if i < len(actual) else "<missing row>"
        if json.dumps(want, sort_keys=True) != json.dumps(got, sort_keys=True):
            count += 1
            if count <= 5:
                print(f"{label} row {i + 1}: expected {want!r}, got {got!r}")
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="read-only golden and runtime check")
    parser.add_argument("--target", choices=(*TARGETS, "js"), action="append",
                        help="repeatable; defaults to native and wasm-gc")
    args = parser.parse_args()
    rows = reference()
    if not args.check:
        if args.target:
            parser.error("--target requires --check")
        GOLDEN.parent.mkdir(exist_ok=True)
        lines = (json.dumps(row, ensure_ascii=False) for row in rows)
        GOLDEN.write_text("[\n" + ",\n".join(lines) + "\n]\n", encoding="utf-8", newline="\n")
        return
    diffs = differences(rows, json.loads(GOLDEN.read_text(encoding="utf-8")), "golden")
    comparable = [row for row in rows if "python" not in row]
    print(f"{len({row['file'] for row in rows})} fixtures, {len(comparable)} Oracle rows, "
          f"{len(rows) - len(comparable)} strict policy rows")
    expected = [{k: row[k] for k in ("file", "query", "value")} for row in rows]
    with tempfile.TemporaryDirectory() as directory:
        for target in args.target or TARGETS[:2]:
            output = Path(directory) / f"{target}.json"
            run_target(target, output)
            count = differences(expected, json.loads(output.read_bytes()), target)
            print(f"{target}: {len(rows)} rows, {count} diffs")
            diffs += count
    print(f"ORACLE DIFF: {'FAIL' if diffs else 'PASS'} ({diffs} diffs)")
    return int(bool(diffs))


if __name__ == "__main__":
    raise SystemExit(main())
