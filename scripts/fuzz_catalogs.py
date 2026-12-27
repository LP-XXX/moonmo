"""Differential-test seeded revision-0 catalogs and classify byte mutations."""
import argparse
import filecmp
import gettext
import io
import json
from pathlib import Path
import random
import struct
import subprocess
import tempfile

from build_fixtures import image
from oracle_diff import ROOT, TARGETS, differences, run_target

SEED = 20261203


def random_catalog(rng, index):
    slots = rng.randint(1, 6)
    rule = f"nplurals={slots}; plural=n%{slots};"
    fields = ["Content-Type: text/plain; charset=UTF-8", f"Plural-Forms: {rule}",
              f"Language: fuzz-{index}", f"X-Note: seed corpus\n line {index}"]
    rng.shuffle(fields)
    newline = rng.choice(["\n", "\r\n"])
    header = newline.join(fields).replace("corpus\n ", "corpus" + newline + " ") + newline
    entries = [(b"", header.encode())]
    queries = [["gettext", ""], ["gettext", "absent"], ["pgettext", "missing", "absent"],
               ["ngettext", "absent", "missing plural", 0],
               ["npgettext", "missing", "absent", "missing plural", 1]]
    for i in range(rng.randrange(21)):
        msg = f"{rng.choice(['id', 'é', '月', '🏮'])}-{i}"
        ctx = rng.choice([None, "", "menu", "索引"])
        plain = ["gettext", msg] if ctx is None else ["pgettext", ctx, msg]
        queries.append(plain)
        key = msg if ctx is None else ctx + "\x04" + msg
        plural = rng.choice([True, False])
        values = [rng.choice(["", f"译-{j}-{i}", f"row\n{j}", "🏮" * rng.randint(1, 8)])
                  for j in range(slots if plural else 1)]
        if i == 0 and index % 20 == 0:
            values[-1] = "長" * 4096
        if plural:
            key += "\0" + msg + "s"
            for n in range(slots + 1):
                queries.append(["ngettext" if ctx is None else "npgettext",
                                *plain[1:], msg + "s", n])
        entries.append((key.encode(), "\0".join(values).encode()))
    binary = image(sorted(entries), rng.choice(["<", ">"]))
    oracle = gettext.GNUTranslations(io.BytesIO(binary))
    return binary, [(q, getattr(oracle, q[0])(*q[1:])) for q in queries]


def random_mutation(rng, binary):
    pos = rng.randrange(len(binary))
    return binary[:pos] + bytes([binary[pos] ^ rng.randint(1, 255)]) + binary[pos + 1:]


def write_frame(stream, binary):
    stream.write(struct.pack("<I", len(binary)))
    stream.write(binary)


def run_mutations(target, bundle, count):
    report = bundle.with_suffix(f".{target}.out")
    reference = bundle.with_suffix(".reference")
    subprocess.run(["moon", "run", "--target", target, "fs/mutations", "--",
                    str(bundle), str(count), str(report)], cwd=ROOT, check=True)
    if reference.exists():
        if not filecmp.cmp(reference, report, shallow=False):
            raise SystemExit(f"{target}: per-frame mutation outcomes differ")
        print(f"{target}: {count} per-frame outcomes match the reference", flush=True)
    else:
        report.replace(reference)
        print(f"{target}: saved {count} reference outcomes", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--catalogs", type=int, default=3000)
    parser.add_argument("--target", choices=TARGETS, action="append")
    args = parser.parse_args()
    if args.catalogs < 1:
        parser.error("positive catalog count required")
    rng = random.Random(args.seed)
    extra_mutations = random.Random(f'{args.seed}:extra')
    round_three_mutations = random.Random(f"{args.seed}:round3")
    streams = ((rng, 4), (extra_mutations, 4), (round_three_mutations, 8),
               (random.Random(f"{args.seed}:round4"), 16))
    edits_per_catalog = sum(edits for _, edits in streams)
    rows = []
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        (root / "oracle").mkdir()
        bundle = root / "mutations.bin"
        with bundle.open("wb") as stream:
            for idx in range(args.catalogs):
                name = f"{idx}.mo"
                binary, answers = random_catalog(rng, idx)
                (root / name).write_bytes(binary)
                rows.extend(dict(file=name, query=q, value=v) for q, v in answers)
                # Preserve the original catalog stream and its first four edits.
                for source, edits in streams:
                    for _ in range(edits):
                        write_frame(stream, random_mutation(source, binary))
        (root / "oracle/golden.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
        for target in args.target or TARGETS:
            output = root / f"{target}.json"
            run_target(target, output, root)
            if differences(rows, json.loads(output.read_bytes()), target):
                raise SystemExit(f"{target}: differential failed, seed={args.seed}")
            print(f"{target}: seed={args.seed}, {args.catalogs} catalogs, {len(rows)} rows, 0 diffs",
                  flush=True)
            run_mutations(target, bundle, edits_per_catalog * args.catalogs)


if __name__ == "__main__":
    main()
