#!/usr/bin/env python3
"""T2B GNU differential and three-target parity, bounded and reproducible."""

import argparse
from collections import Counter
import ctypes
import gettext
from hashlib import sha256
import io
import json
import locale
import os
from pathlib import Path
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time

from fuzz_catalogs import write_frame
from gnu_consumer_probe import LOCALE, LOCALE_DIR, case_definitions, match_gnu, normalize_pair, payload_bytes
from mutate_fixtures import mutants
from oracle_diff import FIXTURES, ROOT

TARGETS = ("native", "wasm", "wasm-gc")
SEED = 20261208
PROFILES = {"smoke": (6, 8, 66), "deep": (20, 50, 1060)}
LAYOUTS = (("le", "little", "<"), ("be", "big", ">"), ("nohash", "little", "<"))
PO_NAMES = ("en", "ja", "fr", "pl", "ga", "ru")
COUNTS = (0, 1, 2, 3, 4, 5, 6, 7, 10, 11, 12, 14, 19, 20, 21, 22,
          25, 99, 100, 101, 102, 111, 112, 121)
MARKER = "T2B-calibration"
EMPTY = "T2B-explicit-empty"
FALLBACK = "T2B-absent"
ERROR = re.compile(r"^(Mo|Plural)\(\s*(\w+)(?=[(,)\s])")
OUTCOME_SEPARATOR = re.compile(r"\n(?=OK(?:\n|$)|(?:Mo|Plural)\()")


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")


class Batch:
    def __init__(self, limit):
        self.limit = limit
        self.started = time.monotonic()
        self.processes = Counter()

    def elapsed(self):
        return time.monotonic() - self.started

    def remaining(self):
        left = 60 - self.elapsed()
        if left <= 0:
            raise TimeoutError("60-second batch budget exhausted")
        return left

    def run(self, kind, argv, *, cwd=ROOT, env=None):
        if sum(self.processes.values()) >= self.limit:
            raise RuntimeError(f"{self.limit}-process budget exhausted")
        timeout = self.remaining()
        self.processes[kind] += 1
        result = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, timeout=timeout)
        if result.returncode:
            raise RuntimeError(
                f"{kind} rc={result.returncode}: {list(map(str, argv))!r}\n"
                f"stdout={result.stdout[-4000:]!r}\nstderr={result.stderr[-4000:]!r}"
            )
        return result.stdout


def build_drivers(batch):
    """Build only the two drivers this module owns, inside the root workspace.

    The queries run through fs/oracle, so no build ever enters the optional
    interop module, and no third-party dependency archive is installed into
    the checkout.  The build is not pinned with --frozen: a pristine clone has
    no modules directory yet, and the gate has to run there, so moon resolves
    the manifest-pinned workspace dependencies itself.
    """
    drivers = {}
    for target in TARGETS:
        paths = {}
        output = batch.run("build", ["moon", "build", "--output-json",
                                     "--target", target, "fs/oracle", "fs/mutations"],
                           cwd=ROOT)
        for line in output.splitlines():
            if not line.startswith(b"{"):
                continue
            row = json.loads(line)
            if row.get("$message_type") == "artifact":
                name = row["package"].rsplit("/", 1)[-1]
                if row["target_backend"] != target or name in paths:
                    raise ValueError(f"unexpected build artifact: {row}")
                paths[name] = Path(row["path"])
        if paths.keys() != {"oracle", "mutations"}:
            raise ValueError(f"incomplete build artifacts for {target}: {paths}")
        drivers[target] = {name: [path] if target == "native" else ["moonrun", path]
                           for name, path in paths.items()}
    return drivers


def gnu_worker(plan_path, dll):
    """One isolated GNU runtime process handles all queries for a catalog."""
    plan = json.loads(Path(plan_path).read_bytes())
    if os.name == "nt":
        library = Path(dll).resolve(strict=True)
        dll_directory = os.add_dll_directory(str(library.parent))
        runtime = ctypes.CDLL(str(library))
        prefix = "libintl_"
        set_locale = runtime.libintl_setlocale
        set_locale.argtypes = (ctypes.c_int, ctypes.c_char_p)
        set_locale.restype = ctypes.c_char_p
        effective = set_locale(0, b"")  # MSVCRT LC_ALL
        version = f"{library.name} ABI version {ctypes.c_int.in_dll(runtime, 'libintl_version').value:#x}"
    else:
        runtime = ctypes.CDLL(None)
        prefix = ""
        runtime.gnu_get_libc_version.restype = ctypes.c_char_p
        version = "GNU libc " + runtime.gnu_get_libc_version().decode("ascii")
        effective = locale.setlocale(locale.LC_ALL, "").encode()
    if not effective or effective in (b"C", b"POSIX"):
        raise RuntimeError(f"GNU locale unavailable: {effective!r}")

    def api(name, result, *args):
        function = getattr(runtime, prefix + name)
        function.argtypes, function.restype = args, result
        return function

    text = ctypes.c_char_p
    domain = plan["domain"].encode("ascii")
    directory = str(Path(plan_path).parent)
    if os.name == "nt":
        bind = api("wbindtextdomain", ctypes.c_wchar_p, text, ctypes.c_wchar_p)
    else:
        directory = os.fsencode(directory)
        bind = api("bindtextdomain", text, text, text)
    codeset = api("bind_textdomain_codeset", text, text, text)
    singular = api("dgettext", ctypes.c_void_p, text, text)
    plural = api("dngettext", ctypes.c_void_p, text, text, text, ctypes.c_ulong)
    if not bind(domain, directory) or codeset(domain, b"UTF-8") != b"UTF-8":
        raise RuntimeError(f"GNU domain or UTF-8 binding failed for {domain!r}")

    values = []
    for method, *args in plan["queries"]:
        context = args.pop(0) if method in ("pgettext", "npgettext") else None
        msgid = args[0].encode()
        key = ctypes.create_string_buffer(msgid if context is None else context.encode() + b"\x04" + msgid)
        if method in ("ngettext", "npgettext"):
            fallback_plural = ctypes.create_string_buffer(args[1].encode())
            pointer = plural(domain, key, fallback_plural, args[2])
        else:
            pointer = singular(domain, key)
        if not pointer:
            raise RuntimeError(f"GNU returned a null pointer for {method}")
        # GNU contextual lookup returns the supplied composite key on a singular miss.
        value = msgid if context is not None and pointer == ctypes.addressof(key) else ctypes.string_at(pointer)
        values.append(value.hex())
    print(json.dumps({"backend": version, "locale": effective.decode("ascii"), "values": values}))
    if os.name == "nt":
        dll_directory.close()


def gnu_query(batch, root, domain, queries, dll):
    plan = root / f"{domain}.gnu.json"
    dump(plan, {"domain": domain, "queries": queries})
    env = {key: value for key, value in os.environ.items()
           if not key.startswith("LC_") and key not in ("LANGUAGE", "OUTPUT_CHARSET", "LOCPATH")}
    env.update(LC_ALL=LOCALE, LANGUAGE=LOCALE_DIR)
    output = batch.run("GNU batch", [sys.executable, "-B", __file__, "--gnu-worker", plan, dll], env=env)
    result = json.loads(output)
    values = [bytes.fromhex(value) for value in result["values"]]
    if len(values) != len(queries):
        raise ValueError(f"incomplete GNU output for {domain}")
    return values, result["backend"], result["locale"]


def explicit_empty(data, endian):
    """Retain the msgfmt hash and original key while making msgstr zero bytes."""
    _, revision, count, orig, trans, hash_size, _ = struct.unpack_from(endian + "7I", data)
    if revision != 0:
        raise ValueError(f"unexpected msgfmt MO revision {revision}")
    for index in range(count):
        length, offset = struct.unpack_from(endian + "2I", data, orig + index * 8)
        if data[offset:offset + length] == EMPTY.encode():
            image = bytearray(data)
            entry = trans + index * 8
            size, start = struct.unpack_from(endian + "2I", image, entry)
            if not size:
                raise ValueError("missing nonempty msgfmt placeholder")
            struct.pack_into(endian + "I", image, entry, 0)
            image[start] = 0
            return bytes(image), hash_size
    raise ValueError("msgfmt dropped the explicit-empty placeholder")


def make_catalog(batch, msgfmt, root, path, number, size, rng):
    name = PO_NAMES[number % len(PO_NAMES)]
    layout, byte_order, endian = LAYOUTS[(number + number // len(PO_NAMES)) % len(LAYOUTS)]
    token = f"T2B-译-{rng.getrandbits(64):016x}"
    context_token = token + "-menu"
    # Extend the checked-in legal PO templates, retaining their plural rules and translations.
    po = (FIXTURES / "po" / f"{name}.po").read_text(encoding="utf-8")
    po += f'\nmsgid "{MARKER}"\nmsgstr "{token}"\n'
    po += f'\nmsgctxt "menu"\nmsgid "{MARKER}"\nmsgstr "{context_token}"\n'
    po += f'\nmsgid "{EMPTY}"\nmsgstr "t2b-explicit-empty-placeholder"\n'
    source = root / f"{path.stem}.po"
    source.write_text(po, encoding="utf-8", newline="\n")
    flags = ["--no-hash"] if layout == "nohash" else []
    batch.run("msgfmt compile", [msgfmt, f"--endianness={byte_order}", *flags, "-o", path, source])
    data, hash_size = explicit_empty(path.read_bytes(), endian)
    if bool(hash_size) != (layout != "nohash"):
        raise ValueError(f"{path.stem}: incorrect hash layout")
    path.write_bytes(data)

    catalog = gettext.GNUTranslations(io.BytesIO(data))
    if catalog.plural(1) != 0:
        raise ValueError(f"{name}: expected the registered A-class plural rule")
    msg = "cat" if name == "ga" else "lamp"
    counts = rng.sample(COUNTS, 1 + (size - 8) // 2)
    queries = [["gettext", MARKER], ["pgettext", "menu", MARKER], ["gettext", EMPTY],
               ["pgettext", "missing", FALLBACK], ["ngettext", MARKER, MARKER + "s", 1],
               ["ngettext", MARKER, MARKER + "s", 2]]
    for n in counts:
        fallback = msg if n == 1 else msg + "s"
        if (catalog.ngettext(msg, msg + "s", n) == fallback
                or catalog.npgettext("inventory", msg, msg + "s", n) == fallback):
            raise ValueError(f"{name}: generated plural query misses the PO entry at n={n}")
        queries.extend([["ngettext", msg, msg + "s", n],
                        ["npgettext", "inventory", msg, msg + "s", n]])
    b_rows = {4: (token, MARKER), 5: (token, MARKER + "s")}
    # Known values guard against common fallbacks and prove the explicit empty is exercised.
    known = {0: token, 1: context_token, 2: "", 3: FALLBACK}
    return data, source, queries, b_rows, known, f"{name}/{layout}"


def bridge_query(batch, drivers, path, queries, root):
    """Ask every target for the same queries through fs/oracle's public lookups."""
    dump(root / f"{path.stem}.bridge.json", queries)
    fixtures = root / "bridge"
    (fixtures / "oracle").mkdir(parents=True, exist_ok=True)
    (fixtures / "catalogs").mkdir(parents=True, exist_ok=True)
    relative = f"catalogs/{path.name}"
    shutil.copyfile(path, fixtures / relative)
    dump(fixtures / "oracle" / "golden.json",
         [{"file": relative, "query": query, "value": None} for query in queries])
    answers = {}
    for target, commands in drivers.items():
        output = root / f"{path.stem}.{target}.json"
        batch.run(f"{target} bridge", [*commands["oracle"], fixtures, output])
        rows = json.loads(output.read_bytes())
        if type(rows) is not list:
            raise ValueError(f"{target}/{path.stem}: invalid bridge output")
        values = [row.get("value") if type(row) is dict else None for row in rows]
        if len(values) != len(queries) or any(type(value) is not str for value in values):
            raise ValueError(f"{target}/{path.stem}: invalid bridge output")
        answers[target] = values
    return answers


def save_case(evidence, path, details, source=None):
    repro = evidence / "repro"
    repro.mkdir(exist_ok=True)
    shutil.copyfile(path, repro / path.name)
    if source is not None:
        shutil.copyfile(source, repro / source.name)
    dump(repro / "failure.json", details)


def checked_o1(batch, drivers, root, cases, streams, evidence):
    oracle = root / "oracle"
    oracle.mkdir()
    rows = [{"file": path.relative_to(root).as_posix(),
             "query": ["checked_ngettext", MARKER, MARKER + "s", n], "value": None}
            for path in cases for n in (1, 2)]
    dump(oracle / "golden.json", rows)
    for target, commands in drivers.items():
        output = root / f"checked.{target}.json"
        try:
            batch.run(f"{target} checked", [*commands["oracle"], root, output])
        except (RuntimeError, subprocess.SubprocessError) as exc:
            repro = evidence / "repro"
            shutil.copytree(root / LOCALE_DIR, repro / LOCALE_DIR)
            (repro / "oracle").mkdir()
            shutil.copyfile(oracle / "golden.json", repro / "oracle/golden.json")
            dump(repro / "failure.json", {"target": target, "error": str(exc)})
            raise
        actual = json.loads(output.read_bytes())
        if actual != rows:
            index = next((i for i, (a, b) in enumerate(zip(actual, rows)) if a != b), min(len(actual), len(rows)))
            row = rows[min(index, len(rows) - 1)]
            save_case(evidence, root / row["file"],
                      {"target": target, "expected": row, "actual": actual[index:index + 1]})
            raise ValueError(f"{target}: checked O1 failed at row {index}")
        streams[target].extend([row["file"], row["query"], "none"] for row in actual)
    return len(rows)


def outcome_summary(counts):
    """Split one per-frame outcome Counter into a machine-checkable distribution."""
    rejected = {variant: count for variant, count in sorted(counts.items())
                if variant != "OK"}
    return {"accepted": counts.get("OK", 0), "rejected": sum(rejected.values()),
            "error_variants": rejected, "distinct_error_variants": len(rejected)}


def mutation_parity(batch, drivers, root, frames, streams, evidence, label="mutations"):
    bundle = root / f"{label}.bin"
    with bundle.open("wb") as stream:
        for _, data, _ in frames:
            write_frame(stream, data)
    outputs = {}
    for target, commands in drivers.items():
        output = root / f"{label}.{target}.txt"
        try:
            stdout = batch.run(f"{target} mutations", [*commands["mutations"], bundle, str(len(frames)), output])
        except (RuntimeError, subprocess.SubprocessError) as exc:
            marker = re.search(r"frame (\d+):", str(exc))
            if marker and int(marker[1]) < len(frames):
                index = int(marker[1])
                label, data, expected = frames[index]
                path = root / "mutation.mo"
                path.write_bytes(data)
                save_case(evidence, path, {"target": target, "label": label, "frame": index,
                                          "expected": expected, "error": str(exc)})
            else:
                save_case(evidence, bundle, {"target": target, "frames": [row[0] for row in frames],
                                             "error": str(exc)})
            raise
        print(f"{target}: {stdout.decode().strip()}", flush=True)
        outcomes = OUTCOME_SEPARATOR.split(output.read_text(encoding="utf-8"))
        if len(outcomes) != len(frames):
            save_case(evidence, bundle, {"target": target, "frames": [row[0] for row in frames]})
            shutil.copyfile(output, evidence / "repro" / output.name)
            raise ValueError(f"{target}: incomplete mutation output")
        outputs[target] = outcomes

    counts = Counter()
    for index, (label, data, expected) in enumerate(frames):
        actual = {}
        for target, outcomes in outputs.items():
            value = outcomes[index]
            error = ERROR.match(value)
            actual[target] = "OK" if value == "OK" else ".".join(error.groups()) if error else value
        unique = set(actual.values())
        if (len(unique) != 1 or (expected is not None and unique != {expected})
                or any(value != "OK" and not ERROR.match(outputs[target][index])
                       for target, value in actual.items())):
            path = root / "mutation.mo"
            path.write_bytes(data)
            save_case(evidence, path, {"label": label, "frame": index, "expected": expected,
                                      "actual": {target: values[index] for target, values in outputs.items()}})
            raise ValueError(f"mutation outcome at frame {index} ({label}): {actual}")
        counts.update(unique)
        for target, value in actual.items():
            streams[target].append([label, sha256(data).hexdigest(), value])
    return counts


def validate(args, batch, root, evidence, stats):
    catalog_count, query_count, _ = PROFILES[args.profile]
    rng = random.Random(SEED)
    msgfmt = shutil.which(args.msgfmt)
    if msgfmt is None:
        raise FileNotFoundError(f"GNU msgfmt not found: {args.msgfmt}")
    producer = batch.run("msgfmt version", [msgfmt, "--version"]).splitlines()[0]
    if b"GNU gettext" not in producer:
        raise ValueError(f"unexpected producer: {producer!r}")
    stats["producer"] = producer.decode("utf-8", "replace")
    dll = ""
    if os.name == "nt":
        dll = args.libintl or str(Path(msgfmt).with_name("libintl-8.dll"))
    drivers = build_drivers(batch)
    streams = {target: [] for target in TARGETS}
    directory = root / LOCALE_DIR / "LC_MESSAGES"
    directory.mkdir(parents=True)
    values, backend, effective = gnu_query(batch, root, "not-installed", [["gettext", MARKER]], dll)
    if values != [MARKER.encode()]:
        raise ValueError("GNU unloaded-domain negative control failed")
    stats["backend"] = backend
    stats["locale"] = effective
    print(f"seed={SEED} profile={args.profile} catalogs={catalog_count} queries/catalog={query_count}")
    print(f"producer={producer.decode()} backend={backend} locale={effective} negative_control=PASS", flush=True)
    cases, frames = [], []
    for i in range(catalog_count):
        path = directory / f"t2b-{i:02}.mo"
        data, source, queries, b_rows, known, layout = make_catalog(
            batch, msgfmt, root, path, i, query_count, rng)
        identity = sha256(data).hexdigest()
        details = {"seed": SEED, "catalog": layout, "sha256": identity}
        try:
            gnu, version, active = gnu_query(batch, root, path.stem, queries, dll)
            if (version, active) != (backend, effective) or gnu[0] != known[0].encode():
                stats["gnu_unloaded"] += 1
                details.update(query=queries[0], gnu_hex=gnu[0].hex(), expected=known[0])
                raise ValueError("GNU did not load the current catalog")
            stats["gnu_loaded"] += 1
            details.update(stage="three-target bridge")
            answers = bridge_query(batch, drivers, path, queries, root)
            stats["moonmo_loaded"] += 1
            for j, query in enumerate(queries):
                actual = {target: values[j] for target, values in answers.items()}
                details.update(index=j, query=query, gnu_hex=gnu[j].hex(), moonmo=actual)
                common = j not in b_rows
                if common:
                    stats["a_compared"] += 1
                    expected = known[j].encode() if j in known else gnu[j]
                    match = gnu[j] == expected and all(value.encode() == expected for value in actual.values())
                else:
                    gnu_expected, moonmo_expected = b_rows[j]
                    match = gnu[j] == gnu_expected.encode() and all(value == moonmo_expected for value in actual.values())
                if not match:
                    raise ValueError(f"{path.stem} {query}: unexpected A/B result")
                if not common:
                    stats["b_gnu_validated"] += 1
                for target, value in actual.items():
                    streams[target].append([path.stem, identity, query, "OK", sha256(value.encode()).hexdigest()])
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
            if stats["gnu_loaded"] + stats["gnu_unloaded"] == i:
                stats["gnu_unloaded"] += 1
            if details.get("stage") == "three-target bridge" and stats["moonmo_loaded"] == i:
                stats["moonmo_incomplete"] += 1
            save_case(evidence, path, {**details, "error": str(exc)}, source)
            raise
        cases.append(path)
        frames.extend((f"{path.stem}/{j}", variant, None)
                      for j, variant in enumerate(mutants(data, str(SEED) + ":" + path.stem, 16)))
        print(f"{path.stem} {layout} SHA-256={identity}", flush=True)

    # Retain the signed B1 and strict-rejection cases as distinct expectations.
    strict_count, strict_frames = 0, []
    for case in case_definitions():
        if case["id"] not in {"B1", "B2", "B3", "B4", "B5", "B6", "B7", "B8"}:
            continue
        tag = case["id"]
        data = payload_bytes(case["payload"][1]())
        path = directory / f"t2b-{tag.lower()}.mo"
        path.write_bytes(data)
        queries = case["queries"]
        try:
            gnu, _, _ = gnu_query(batch, root, path.stem, queries, dll)
            for j, expected in enumerate(case["expect"]):
                gnu_expected, moonmo_expected = normalize_pair(expected)
                if not match_gnu(gnu_expected, {"text": gnu[j], "rc": 0, "supported": True}):
                    raise ValueError(f"{tag}: GNU expectation {gnu_expected!r}, got {gnu[j]!r}")
                if tag != "B1":
                    error = ERROR.match(moonmo_expected[1])
                    strict_frames.append((tag, data, ".".join(error.groups())))
                    strict_count += 1
            if tag == "B1":
                answers = bridge_query(batch, drivers, path, queries, root)
                for j, expected in enumerate(case["expect"]):
                    _, (_, wanted) = normalize_pair(expected)
                    for target, values in answers.items():
                        if values[j] != wanted:
                            raise ValueError(f"{tag}/{target}: expected {wanted!r}, got {values[j]!r}")
                        streams[target].append([tag, sha256(data).hexdigest(), queries[j], "OK",
                                                sha256(values[j].encode()).hexdigest()])
                stats["b_gnu_validated"] += 1  # The two plural controls verify both paths.
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
            save_case(evidence, path, {"case": tag, "queries": queries, "error": str(exc)})
            raise

    stats["generated_mutant_frames"] = len(frames)
    stats["mutation_outcomes"] = mutation_parity(batch, drivers, root, frames, streams, evidence)
    stats["strict_b_frames"] = len(strict_frames)
    stats["strict_b_outcomes"] = mutation_parity(batch, drivers, root, strict_frames, streams,
                                                 evidence, "strict-b")
    stats["generated_mutant_summary"] = outcome_summary(stats["mutation_outcomes"])
    stats["strict_b_summary"] = outcome_summary(stats["strict_b_outcomes"])
    stats["b_gnu_validated"] += strict_count
    stats["o1_checked"] = checked_o1(batch, drivers, root, cases, streams, evidence)
    if stats["a_compared"] != catalog_count * (query_count - 2):
        raise ValueError("GNU common-contract denominator is zero or incomplete")
    digests = {}
    for target, stream in streams.items():
        document = {"seed": SEED, "profile": args.profile, "records": stream}
        output = evidence / f"{args.profile}.{target}.json"
        dump(output, document)
        digests[target] = sha256(output.read_bytes()).hexdigest()
        print(f"{target}: {len(stream)} normalized rows, SHA-256={digests[target]}")
    stats["target_sha256"] = digests
    if not streams["native"] or any(stream != streams["native"] for stream in streams.values()):
        raise ValueError("three-target normalized summaries differ")
    stats["parity_rows"] = len(streams["native"])


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--gnu-worker":
        if os.name == "nt":
            ctypes.windll.kernel32.SetErrorMode(3)
        gnu_worker(*sys.argv[2:])
        return 0
    parser = argparse.ArgumentParser(description=__doc__)
    profiles = parser.add_mutually_exclusive_group(required=True)
    for profile in PROFILES:
        profiles.add_argument("--" + profile, dest="profile", action="store_const", const=profile)
    parser.add_argument("--msgfmt", default="msgfmt")
    parser.add_argument("--libintl", help="GNU libintl DLL on Windows; defaults to libintl-8.dll beside msgfmt")
    parser.add_argument("--evidence-dir", type=Path, default=Path(tempfile.gettempdir()) / "moonmo-t2b-evidence")
    args = parser.parse_args()
    evidence = args.evidence_dir.resolve()
    if evidence.is_relative_to(ROOT):
        parser.error("evidence must be outside the checkout")
    evidence.mkdir(parents=True, exist_ok=True)
    stats = dict(profile=args.profile, seed=SEED, gnu_loaded=0, gnu_unloaded=0,
                 moonmo_loaded=0, moonmo_incomplete=0, a_compared=0, b_gnu_validated=0, o1_checked=0,
                 parity_rows=0, unexplained=0)
    batch = Batch(PROFILES[args.profile][2])
    try:
        with tempfile.TemporaryDirectory(prefix="moonmo-t2b-") as temp:
            validate(args, batch, Path(temp).resolve(), evidence, stats)
        batch.remaining()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        stats.update(unexplained=1, error=str(exc))
        print(f"FAIL: {exc}", file=sys.stderr, flush=True)
    stats.update(seconds=round(batch.elapsed(), 3), process_count=sum(batch.processes.values()),
                 processes=batch.processes, process_limit=batch.limit, batch_timeout_s=60)
    dump(evidence / f"{args.profile}.summary.json", stats)
    print(json.dumps(stats, sort_keys=True), flush=True)
    if stats["unexplained"]:
        return 1
    print(f"PASS: {stats['a_compared']} GNU common-contract comparisons, 0 unexplained differences; "
          f"native/wasm/wasm-gc summaries 100% equal ({stats['parity_rows']} rows each).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
