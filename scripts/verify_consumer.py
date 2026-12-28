#!/usr/bin/env python3
"""Verify the standalone consumer that lives outside the publisher workspace.

R6 note: 官方仓外独立消费者验证（非发布者 `moon.work` 成员；本地源码通过消费者
自建临时 `moon.work` 解析），非外部第三方采用。
Official standalone consumer verification outside the publisher workspace, not
external third-party adoption.

What the run proves, and what it deliberately does not:

* `examples/consumer_check/` is committed inside the publisher checkout but is
  *not* a member of the publisher `moon.work`. This script exports the core
  module, its `fs` and `adapters/moonpug` submodules and the fixtures from the
  Git-tracked content of the captured candidate SHA (`git archive <sha>`,
  filtered) into a temporary directory outside the repository, so the publisher
  `moon.work` plays no part in the build. The consumer then writes its own
  temporary `moon.work` that resolves those three modules by local path.
* `moon tree --json` is asserted by structure, not by text: the three direct
  local edges must be `source.kind == "local"` and resolve to exactly
  `<tmp>/moonmo-dep`, `<tmp>/moonmo-dep/fs`, `<tmp>/moonmo-dep/adapters/moonpug`.
  `workspace_member: true` in that JSON describes the consumer's own temporary
  workspace; the publisher `moon.work` is untouched and never contains the
  consumer.
* Nine invocations cover the five contract scenarios and three regressions.
  Every stdout is compared exactly (after normalising CRLF to LF) against an
  expectation derived from the committed fixtures, so a real translation, an
  explicit empty translation and a source-text fallback can never be confused.
  Cases 1-3 must leave `stderr` byte-empty; cases 4, 5a and 5b must report
  `FsLoadError::IoError` / `FsLoadError::CatalogError` with the caller's
  relative path and the inner variant. Cases 6a and 6b report query errors
  while still rendering fallbacks. Case 7 keeps multiline HTML on one line.
* All inputs come from committed fixtures. Case 7 substitutes an equal-length
  string in the temporary French catalog. No msgfmt is required.

Exit codes: 0 on success, 1 on any assertion failure, 2 on a usage error, an
unusable `moon`, or an evidence directory inside the publisher repository.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONSUMER_DIR = ROOT / "examples" / "consumer_check"
CONSUMER_FILES = ("moon.mod", "moon.pkg", "main.mbt")
CONSUMER_ARCHIVE = "examples/consumer_check/"

# Every input of the verification is read from `git archive <candidate SHA>`,
# never from the working tree, so the recorded candidate SHA always names the
# content that was actually consumed.  Paths below are archive-relative.
LOCALE_SOURCES = {
    "fr.mo": "fixtures/mo/fr_le.mo",
    "zh.mo": "fixtures/mo/zh_le.mo",
    "explicit_empty.mo": "fixtures/malformed/explicit_empty_le.mo",
    "short_header.mo": "fixtures/malformed/short_header.mo",
    "charset_gbk.mo": "fixtures/malformed/charset_gbk.mo",
    "missing_form.mo": "fixtures/malformed/missing_form.mo",
    "division_by_zero.mo": "fixtures/malformed/division_by_zero.mo",
    "multiline.mo": "fixtures/mo/fr_le.mo",
}

# Tracked content that the temporary dependency tree is allowed to contain.
EXPORT_PREFIXES = ("mo/", "plural/", "fs/", "adapters/moonpug/", "fixtures/")
EXPORT_ROOT_FILES = ("moon.mod", "moon.pkg")

LOCAL_MODULES = (
    ("LP-XXX/moonmo", "moonmo-dep"),
    ("LP-XXX/moonmo/fs", "moonmo-dep/fs"),
    ("LP-XXX/moonmo/adapters/moonpug", "moonmo-dep/adapters/moonpug"),
)

# Paths that must not appear in the publisher checkout because of this run.
WATCHED_PATHS = (
    "interop/.mooncakes",
    "examples/consumer_check/_build",
    "examples/consumer_check/.mooncakes",
    "examples/consumer_check/pkg.generated.mbti",
)

ENV = dict(os.environ)
ENV["PYTHONIOENCODING"] = "utf-8"
ENV["PYTHONDONTWRITEBYTECODE"] = "1"
ENV.setdefault("NO_COLOR", "1")


class Failure(Exception):
    """A verification assertion did not hold."""


def require(condition: object, message: str) -> None:
    if not condition:
        raise Failure(message)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def normalize(text: str) -> str:
    return text.replace("\r\n", "\n")


def inside_repo(path: Path) -> bool:
    resolved = path.resolve()
    return resolved == ROOT or ROOT in resolved.parents


def model(**overrides: object) -> dict:
    base = {
        "ready": None,
        "menu": None,
        "status": None,
        "blank": None,
        "untranslated": None,
        "lamp": (None, None, None),
    }
    base.update(overrides)
    return base


def option_repr(hit):
    return "None" if hit is None else f"Some({lookup_repr(hit, '')})"


def lookup_repr(hit, msgid):
    value = hit if hit is not None else msgid
    return "[" + value.replace("\\", "\\\\").replace("\r", "\\r").replace("\n", "\\n") + "]"


def expected_html(source: str, hits: dict) -> str:
    def cell(key, msgid):
        hit = hits[key]
        return hit if hit is not None else msgid

    parts = [
        f'<section data-source="{source}">',
        f'<h1 data-k="ready">{cell("ready", "Ready")}</h1>',
        f'<a data-k="menu">{cell("menu", "Open")}</a>',
        f'<span data-k="status">{cell("status", "Open")}</span>',
    ]
    for index in (0, 1, 2):
        hit = hits["lamp"][index]
        msgid = "lamp" if index == 1 else "lamps"
        parts.append(
            f'<span data-k="plural{index}">{hit if hit is not None else msgid}</span>'
        )
    parts.append(f'<span data-k="blank">{cell("blank", "blank")}</span>')
    parts.append(f'<span data-k="missing">{cell("untranslated", "Untranslated")}</span>')
    parts.append("</section>")
    return "".join(parts).replace("\r", "&#13;").replace("\n", "&#10;")


def expected_stdout(case: dict) -> str:
    hits = case["model"]
    lines = [
        "consumer_check requested={0} resolved={1} source={2} reason={3}".format(
            case["locale"], case["resolved"], case["source"], case["reason"]
        ),
        f'cli try_gettext(Ready) = {option_repr(hits["ready"])}',
        f'cli gettext(Ready) = {lookup_repr(hits["ready"], "Ready")}',
        f'cli try_pgettext(menu,Open) = {option_repr(hits["menu"])}',
        f'cli pgettext(menu,Open) = {lookup_repr(hits["menu"], "Open")}',
        f'cli pgettext(status,Open) = {lookup_repr(hits["status"], "Open")}',
    ]
    for n in (0, 1, 2):
        hit = hits["lamp"][n]
        msgid = "lamp" if n == 1 else "lamps"
        checked = "Error" if n in case["stderr"].get("counts", ()) else option_repr(hit)
        lines.append(f"cli try_ngettext_checked(lamp,{n}) = {checked}")
        lines.append(f"cli ngettext(lamp,lamps,{n}) = {lookup_repr(hit, msgid)}")
    lines.extend(
        [
            f'cli try_gettext(blank) = {option_repr(hits["blank"])}',
            f'cli gettext(blank) = {lookup_repr(hits["blank"], "blank")}',
            f'cli try_gettext(Untranslated) = {option_repr(hits["untranslated"])}',
            f'cli gettext(Untranslated) = {lookup_repr(hits["untranslated"], "Untranslated")}',
            f"html {expected_html(case['source'], hits)}",
        ]
    )
    return "\n".join(lines) + "\n"


FRENCH = model(
    ready="Lanterne prête 🏮",
    menu="Ouvrir la carte",
    status="Carte ouverte",
    lamp=("lanterne", "lanterne", "lanternes"),
)
CHINESE = model(
    ready="灯笼就绪 🏮",
    menu="打开地图",
    status="地图已打开",
    lamp=("盏灯笼", "盏灯笼", "盏灯笼"),
)
EXPLICIT_EMPTY = model(blank="", lamp=("first", "", "third"))
EMPTY_CATALOG = model()


def direct_case(case_id: str, label: str, hits: dict, stderr: dict, distinction: str):
    return {
        "id": case_id,
        "title": label,
        "argv": ["--file", f"locales/{label}.mo", "--locale", label],
        "locale": label,
        "resolved": label,
        "source": "direct",
        "reason": "none",
        "model": hits,
        "stderr": stderr,
        "fixture": f"{label}.mo",
        "distinction": distinction,
    }


CASES = (
    {
        "id": "1-language-exact-hit",
        "title": "language exact hit",
        "argv": ["--locale-dir", "locales", "--locale", "fr"],
        "locale": "fr",
        "resolved": "fr",
        "source": "exact",
        "reason": "none",
        "model": FRENCH,
        "stderr": {"kind": "empty"},
        "fixture": "fr.mo",
        "distinction": "real French translation and French n>1 plural",
    },
    {
        "id": "2-regional-fallback",
        "title": "regional fallback",
        "argv": ["--locale-dir", "locales", "--locale", "zh_CN"],
        "locale": "zh_CN",
        "resolved": "zh",
        "source": "regional-fallback",
        "reason": "none",
        "model": CHINESE,
        "stderr": {"kind": "empty"},
        "fixture": "zh.mo",
        "distinction": "Chinese translation reached through the base language",
    },
    {
        "id": "3-explicit-empty-kept",
        "title": "explicit empty translation kept",
        "argv": ["--file", "locales/explicit_empty.mo", "--locale", "explicit-empty"],
        "locale": "explicit-empty",
        "resolved": "explicit-empty",
        "source": "direct",
        "reason": "none",
        "model": EXPLICIT_EMPTY,
        "stderr": {"kind": "empty"},
        "fixture": "explicit_empty.mo",
        "distinction": "Some([])/[] for an explicit empty hit, [msgid] only on a miss",
    },
    {
        "id": "4-missing-file-fallback",
        "title": "missing file falls back",
        "argv": ["--file", "locales/missing.mo", "--locale", "missing-file"],
        "locale": "missing-file",
        "resolved": "none",
        "source": "fallback-empty",
        "reason": "io-error",
        "model": EMPTY_CATALOG,
        "stderr": {
            "kind": "io",
            "path": "locales/missing.mo",
        },
        "fixture": None,
        "distinction": "empty catalog, so every lookup falls back to the source text",
    },
    {
        "id": "5a-truncated-mo-fallback",
        "title": "truncated MO falls back",
        "argv": ["--file", "locales/short_header.mo", "--locale", "bad-truncated"],
        "locale": "bad-truncated",
        "resolved": "none",
        "source": "fallback-empty",
        "reason": "catalog-error",
        "model": EMPTY_CATALOG,
        "stderr": {
            "kind": "catalog",
            "path": "locales/short_header.mo",
            "detail": "Mo(TruncatedHeader(actual_len=27))",
        },
        "fixture": "short_header.mo",
        "distinction": "catalog error, source text again, no panic",
    },
    {
        "id": "5b-unsupported-charset-fallback",
        "title": "unsupported charset falls back",
        "argv": ["--file", "locales/charset_gbk.mo", "--locale", "bad-charset"],
        "locale": "bad-charset",
        "resolved": "none",
        "source": "fallback-empty",
        "reason": "catalog-error",
        "model": EMPTY_CATALOG,
        "stderr": {
            "kind": "catalog",
            "path": "locales/charset_gbk.mo",
            "detail": 'Mo(UnsupportedCharset(declared="GBK"))',
        },
        "fixture": "charset_gbk.mo",
        "distinction": "catalog error, source text again, no panic",
    },
    direct_case(
        "6a-missing-form",
        "missing_form",
        model(lamp=("one", "many", None)),
        {"kind": "query", "counts": (2,), "error": "PluralFormOutOfRange"},
        "only n=2 fails, the two successful hits survive",
    ),
    direct_case(
        "6b-division-by-zero",
        "division_by_zero",
        model(),
        {"kind": "query", "counts": (0, 1, 2), "error": "Plural(DivisionByZero)"},
        "checked failures are distinct from misses, CLI and HTML use source plurals",
    ),
    direct_case(
        "7-multiline",
        "multiline",
        dict(FRENCH, ready="Lanter\\\r\nprête 🏮"),
        {"kind": "empty"},
        "escaped CLI text and one HTML line with CR and LF character references",
    ),
)

CONSUMER_WORK = (
    'members = [\n  ".",\n  "../moonmo-dep",\n  "../moonmo-dep/fs",\n'
    '  "../moonmo-dep/adapters/moonpug",\n]\n'
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Verify the standalone consumer outside the publisher workspace."
        )
    )
    parser.add_argument(
        "--moon",
        default="moon",
        help="moon executable to use (default: the one on PATH)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=900.0,
        help="per-command timeout in seconds (default: 900)",
    )
    parser.add_argument(
        "--evidence-dir",
        default=None,
        help="directory outside the repository for raw artifacts",
    )
    parser.add_argument(
        "--keep-temp",
        action="store_true",
        help="keep the temporary consumer tree for inspection",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="echo every command and its captured output",
    )
    parser.add_argument(
        "--wasm-gc",
        action="store_true",
        help="also run scenarios 1-3 and 7 on wasm-gc and compare stdout with native",
    )
    return parser


class Runner:
    def __init__(self, options: argparse.Namespace) -> None:
        self.moon = options.moon
        self.timeout = options.timeout
        self.verbose = options.verbose
        self.wasm_gc = options.wasm_gc
        self.keep_temp = options.keep_temp
        self.commands: list = []
        self.case_records: list = []
        self.notes: list = []
        self.candidate_sha = ""
        self.command_artifacts = None

    def say(self, message: str) -> None:
        print(message)

    def command(self, argv, cwd, label, expect_exit=0) -> subprocess.CompletedProcess:
        started = time.time()
        if self.verbose:
            print(f"$ (cwd={cwd}) {' '.join(str(part) for part in argv)}")
        try:
            proc = subprocess.run(
                [str(part) for part in argv],
                cwd=str(cwd),
                capture_output=True,
                timeout=self.timeout,
                env=ENV,
            )
        except FileNotFoundError as exc:
            raise Failure(f"cannot run {argv[0]}: {exc}") from exc
        except subprocess.TimeoutExpired as exc:
            raise Failure(
                f"timed out after {self.timeout}s: {' '.join(map(str, argv))}"
            ) from exc
        elapsed = round(time.time() - started, 3)
        stdout_path = None
        stderr_path = None
        if self.command_artifacts is not None:
            self.command_artifacts.mkdir(parents=True, exist_ok=True)
            stdout_file = self.command_artifacts / f"{label}.stdout.bin"
            stderr_file = self.command_artifacts / f"{label}.stderr.bin"
            stdout_file.write_bytes(proc.stdout)
            stderr_file.write_bytes(proc.stderr)
            stdout_path = str(stdout_file)
            stderr_path = str(stderr_file)
        record = {
            "candidate_sha": self.candidate_sha,
            "label": label,
            "cwd": str(cwd),
            "argv": [str(part) for part in argv],
            "expected_exit": expect_exit,
            "actual_exit": proc.returncode,
            "duration_sec": elapsed,
            "stdout_path": stdout_path,
            "stdout_sha256": sha256_bytes(proc.stdout),
            "stderr_path": stderr_path,
            "stderr_sha256": sha256_bytes(proc.stderr),
            "passed": proc.returncode == expect_exit,
        }
        self.commands.append(record)
        if self.verbose:
            print(f"  exit={proc.returncode} in {elapsed}s")
            if proc.stdout:
                print("  stdout:", proc.stdout.decode("utf-8", "backslashreplace")[:2000])
            if proc.stderr:
                print("  stderr:", proc.stderr.decode("utf-8", "backslashreplace")[:2000])
        return proc


def validate_moon(runner: Runner) -> str:
    try:
        proc = subprocess.run(
            [runner.moon, "--version"],
            capture_output=True,
            timeout=runner.timeout,
            env=ENV,
        )
    except FileNotFoundError:
        raise Failure(f"moon executable not found: {runner.moon}")
    except OSError as exc:
        raise Failure(f"moon executable not usable: {runner.moon}: {exc}")
    except subprocess.TimeoutExpired:
        raise Failure(f"moon --version timed out: {runner.moon}")
    if proc.returncode != 0:
        raise Failure(
            f"moon --version failed ({proc.returncode}): "
            f"{proc.stderr.decode('utf-8', 'backslashreplace').strip()}"
        )
    return proc.stdout.decode("utf-8", "backslashreplace").strip()


def snapshot_repository(runner: Runner, label: str = "snapshot-repository") -> dict:
    proc = runner.command(
        ["git", "-C", str(ROOT), "status", "--porcelain"],
        ROOT,
        label,
    )
    require(proc.returncode == 0, "git status failed in the publisher checkout")
    return {
        "status": proc.stdout.decode("utf-8", "backslashreplace"),
        "watched": {path: (ROOT / path).exists() for path in WATCHED_PATHS},
    }


def exported(entry: str) -> bool:
    if entry in EXPORT_ROOT_FILES:
        return True
    if "/" not in entry and entry.endswith(".mbt"):
        return True
    if entry.startswith(CONSUMER_ARCHIVE):
        return True
    return entry.startswith(EXPORT_PREFIXES)


def export_dependency_tree(
    runner: Runner, dep_dir: Path, source_dir: Path, commit: str
) -> dict:
    """Extract the tracked content of the captured commit; the working tree is
    never read and the symbolic `HEAD` is never used."""
    require(
        len(commit) == 40 and all(ch in "0123456789abcdef" for ch in commit),
        f"the captured candidate SHA is not a full 40-hex commit: {commit!r}",
    )
    resolved = runner.command(
        ["git", "-C", str(ROOT), "rev-parse", f"{commit}^{{commit}}"],
        ROOT,
        "git-rev-parse-candidate",
    )
    require(
        resolved.returncode == 0
        and resolved.stdout.decode("utf-8").strip() == commit,
        f"the captured candidate SHA {commit} does not name a commit",
    )
    proc = runner.command(
        ["git", "-C", str(ROOT), "archive", "--format=tar", commit],
        ROOT,
        "git-archive-candidate",
    )
    require(
        proc.returncode == 0,
        f"git archive {commit} failed: "
        + proc.stderr.decode("utf-8", "backslashreplace").strip(),
    )
    dependency_files = 0
    consumer_files = {}
    # git writes the commit id into the archive's global PAX header; Python's
    # tarfile hides that pseudo-member, so read the identifier from the bytes.
    pax_match = re.search(rb"comment=([0-9a-fA-F]{40})\n", proc.stdout)
    pax_commit = pax_match.group(1).decode("ascii") if pax_match else None
    require(
        pax_commit is not None,
        "the archive carries no pax commit identifier",
    )
    require(
        pax_commit == commit,
        f"the archive commit identifier {pax_commit!r} is not the captured "
        f"SHA {commit!r}",
    )
    with tarfile.open(fileobj=io.BytesIO(proc.stdout)) as archive:
        for member in archive.getmembers():
            if not member.isfile() or not exported(member.name):
                continue
            payload = archive.extractfile(member).read()
            if member.name.startswith(CONSUMER_ARCHIVE):
                target = source_dir / member.name
                consumer_files[member.name[len(CONSUMER_ARCHIVE):]] = sha256_bytes(
                    payload
                )
            else:
                target = dep_dir / member.name
                dependency_files += 1
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(payload)
    require(dependency_files > 0, "git archive produced no usable tracked content")
    require(
        not (dep_dir / "moon.work").exists(),
        "the dependency export must not carry the publisher moon.work",
    )
    require(
        (dep_dir / "moon.mod").is_file() and (dep_dir / "fs" / "moon.mod").is_file(),
        "the dependency export is missing a module manifest",
    )
    for name in CONSUMER_FILES:
        require(
            name in consumer_files,
            f"the archive has no examples/consumer_check/{name}",
        )
    return {
        "files": dependency_files,
        "path": str(dep_dir),
        "archived_sha": commit,
        "pax_commit": pax_commit,
        "source": f"git archive {commit}",
        "consumer_files": consumer_files,
    }


def stage_consumer(
    runner: Runner, consumer_dir: Path, dep_dir: Path, source_dir: Path
) -> dict:
    """Stage the consumer and its locales from the archived commit content."""
    archived_consumer = source_dir / CONSUMER_ARCHIVE
    digests = {}
    for name in CONSUMER_FILES:
        source = archived_consumer / name
        require(source.is_file(), f"missing archived consumer file: {source}")
        shutil.copyfile(source, consumer_dir / name)
        digests[name] = sha256_bytes(source.read_bytes())
    (consumer_dir / "moon.work").write_text(
        CONSUMER_WORK, encoding="utf-8", newline="\n"
    )
    locales = consumer_dir / "locales"
    locales.mkdir()
    locale_digests = {}
    for name, relative in LOCALE_SOURCES.items():
        source = dep_dir / relative
        require(source.is_file(), f"missing archived fixture: {source}")
        payload = source.read_bytes()
        if name == "multiline.mo":
            # Keep all MO offsets valid while exercising a literal backslash and CRLF.
            payload = payload.replace(b"Lanterne ", b"Lanter\\\r\n", 1)
        (locales / name).write_bytes(payload)
        locale_digests[name] = sha256_bytes(payload)
    require(
        not (locales / "zh_CN.mo").exists(),
        "scenario 2 requires that locales/zh_CN.mo does not exist",
    )
    require(
        (locales / "zh.mo").is_file(),
        "scenario 2 requires that locales/zh.mo exists",
    )
    require(
        not (locales / "missing.mo").exists(),
        "scenario 4 requires that locales/missing.mo does not exist",
    )
    return {
        "locales": locale_digests,
        "locale_sources": dict(LOCALE_SOURCES),
        "consumer_file_sha256": digests,
        "path": str(consumer_dir),
        "source": "git archive candidate commit",
    }


def check_show_examples(runner: Runner, consumer_dir: Path, dep_dir: Path) -> int:
    """Compile the actual inline Show examples with their documented types."""
    probe = consumer_dir / "show_examples"
    probe.mkdir()
    imports, functions = [], []
    pattern = re.compile(r"/// Example: `([^`\n]+)`\.\npub impl Show for (\w+) ")
    for sub in ("", "mo", "plural", "fs"):
        alias = sub or "moonmo"
        imports.append(f'  "LP-XXX/moonmo{"/" + sub if sub else ""}",')
        for source in sorted((dep_dir / sub).glob("*.mbt")):
            for expr, name in pattern.findall(source.read_text(encoding="utf-8")):
                functions.append(
                    f"pub fn show_{len(functions)}(value : @{alias}.{name}) -> String {{ {expr} }}"
                )
    require(len(functions) == 14, f"expected 14 Show examples, found {len(functions)}")
    (probe / "moon.pkg").write_text("\n".join(["import {", *imports, "}"]), encoding="utf-8")
    (probe / "examples.mbt").write_text("\n".join(functions), encoding="utf-8")
    check = runner.command(
        [runner.moon, "check", "--deny-warn", probe.name], consumer_dir, "show-examples"
    )
    require(check.returncode == 0, check.stderr.decode("utf-8", "replace"))
    return len(functions)


def check_dependency_graph(tree_bytes: bytes, tmp: Path, evidence: Path) -> dict:
    (evidence / "moon-tree.json").write_bytes(tree_bytes)
    try:
        data = json.loads(tree_bytes.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise Failure(f"moon tree --json did not produce JSON: {exc}")
    require(
        data.get("status") == "success",
        f"moon tree reported status={data.get('status')!r}",
    )
    modules = data["modules"]
    root_index = data["root"]
    require(
        modules[root_index]["name"] == "consumer/check",
        f"tree root is {modules[root_index]['name']!r}, expected consumer/check",
    )
    direct = {}
    for edge in data["edges"]:
        if edge["from"] == root_index:
            direct[modules[edge["to"]]["name"]] = modules[edge["to"]]
    summary = {"root": "consumer/check", "local": {}, "registry": {}}
    for name, relative in LOCAL_MODULES:
        require(name in direct, f"no direct dependency edge for {name}")
        module = direct[name]
        source = module["source"]
        require(
            source.get("kind") == "local",
            f"{name} resolves through {source.get('kind')!r}, expected local",
        )
        actual = Path(source["path"]).resolve()
        expected = (tmp / relative).resolve()
        require(
            actual == expected,
            f"{name} resolves to {actual}, expected the exported copy {expected}",
        )
        require(
            not inside_repo(actual),
            f"{name} still resolves inside the publisher checkout: {actual}",
        )
        require(
            module.get("workspace_member") is True,
            f"{name} is not a member of the consumer's temporary workspace",
        )
        summary["local"][name] = {
            "kind": "local",
            "path": str(actual),
            "workspace_member": True,
        }
    for name in ("moonbitstack/moonpug",):
        require(name in direct, f"no direct dependency edge for {name}")
        module = direct[name]
        require(
            module["source"].get("kind") == "registry",
            f"{name} does not resolve through the registry",
        )
        require(
            module.get("workspace_member") is False,
            f"{name} is unexpectedly a workspace member",
        )
        summary["registry"][name] = {
            "kind": "registry",
            "version": module["version"],
        }
    fs_index = next(
        index
        for index, module in enumerate(modules)
        if module["name"] == "LP-XXX/moonmo/fs"
    )
    transitive = [
        edge
        for edge in data["edges"]
        if edge["from"] == fs_index and edge["name"] == "moonbitlang/x"
    ]
    require(
        len(transitive) == 1,
        "LP-XXX/moonmo/fs does not pull moonbitlang/x exactly once",
    )
    x_module = modules[transitive[0]["to"]]
    require(
        x_module["source"].get("kind") == "registry",
        "moonbitlang/x does not resolve through the registry",
    )
    summary["registry"]["moonbitlang/x"] = {
        "kind": "registry",
        "version": x_module["version"],
        "via": "LP-XXX/moonmo/fs",
    }
    summary["note"] = (
        "workspace_member: true describes the consumer's own temporary "
        "workspace; the publisher moon.work is unchanged and has no consumer"
    )
    return summary


def check_stderr(case: dict, stderr: bytes, evidence: Path, case_dir: Path) -> str:
    """Check query diagnostics and the exact single-line load errors."""
    spec = case["stderr"]
    raw = normalize(stderr.decode("utf-8", "backslashreplace"))
    if spec["kind"] == "empty":
        require(
            stderr == b"",
            f"{case['id']}: stderr must be byte-empty, got {raw!r}",
        )
        return "empty"
    if spec["kind"] == "query":
        # A structured error can span several lines in the debug formatter.
        reports = raw.split("consumer_check: ")
        require(
            reports[0] == "" and len(reports) == len(spec["counts"]) + 1,
            f"{case['id']}: wrong number of query errors: {raw!r}",
        )
        for n, report in zip(spec["counts"], reports[1:]):
            expected = f'try_ngettext_checked(lamp,{n}) error={spec["error"]}'
            require(report.startswith(expected), f"{case['id']}: unexpected error: {report!r}")
        return "query-error"
    lines = raw.split("\n")
    require(
        raw.endswith("\n") and len(lines) == 2,
        f"{case['id']}: stderr must be exactly one line, got {raw!r}",
    )
    line = lines[0]
    if spec["kind"] == "io":
        prefix = "consumer_check: error=FsLoadError::IoError path="
        marker = " detail="
        require(
            line.startswith(prefix),
            f"{case['id']}: stderr is not an IoError report: {raw!r}",
        )
        path, separator, detail = line[len(prefix):].partition(marker)
        require(
            separator == marker,
            f"{case['id']}: stderr has no detail field: {raw!r}",
        )
        require(
            path == spec["path"],
            f"{case['id']}: stderr path {path!r} is not exactly the caller path "
            f"{spec['path']!r}",
        )
        require(
            detail.strip() != "",
            f"{case['id']}: stderr carries an empty I/O detail: {raw!r}",
        )
        require(
            "CatalogError" not in line,
            f"{case['id']}: an I/O failure must not mention CatalogError: {raw!r}",
        )
        return "io-error"
    expected = (
        "consumer_check: error=FsLoadError::CatalogError path="
        f"{spec['path']} detail={spec['detail']}"
    )
    require(
        line == expected,
        f"{case['id']}: stderr is not the exact expected report\n"
        f"--- expected ---\n{expected}\n--- actual ---\n{line}",
    )
    return "catalog-error"


def execute_case(
    runner: Runner,
    consumer_dir: Path,
    evidence: Path,
    target: str,
    case: dict,
    native_stdout: dict,
    expected_override=None,
    case_id_suffix: str = "",
    probe: bool = False,
    raise_on_failure: bool = True,
) -> dict:
    """Run one case and archive it *before* asserting, so failures survive."""
    cases_dir = evidence / f"cases-{target}"
    cases_dir.mkdir(parents=True, exist_ok=True)
    dir_for_case = cases_dir / f"{case['id']}{case_id_suffix}"
    dir_for_case.mkdir(parents=True, exist_ok=True)
    argv = [
        runner.moon,
        "run",
        "--target",
        target,
        ".",
        "--",
        *case["argv"],
    ]
    started = time.time()
    proc = runner.command(
        argv, consumer_dir, f"case-{target}-{case['id']}{case_id_suffix}"
    )
    elapsed = round(time.time() - started, 3)
    (dir_for_case / "stdout.bin").write_bytes(proc.stdout)
    (dir_for_case / "stderr.bin").write_bytes(proc.stderr)
    (dir_for_case / "stdout.txt").write_text(
        normalize(proc.stdout.decode("utf-8", "backslashreplace")),
        encoding="utf-8",
        newline="\n",
    )
    (dir_for_case / "stderr.txt").write_text(
        normalize(proc.stderr.decode("utf-8", "backslashreplace")),
        encoding="utf-8",
        newline="\n",
    )
    record = {
        "candidate_sha": runner.candidate_sha,
        "target": target,
        "input_id": case["id"],
        "probe": probe,
        "title": case["title"],
        "locale": case["locale"],
        "resolved": case["resolved"],
        "source": case["source"],
        "reason": case["reason"],
        "fixture": case["fixture"],
        "fixture_sha256": case["fixture_sha256"],
        "cwd": str(consumer_dir),
        "argv": case["argv"],
        "expected_exit": 0,
        "actual_exit": proc.returncode,
        "duration_sec": elapsed,
        "stdout_path": str(dir_for_case / "stdout.bin"),
        "stdout_sha256": sha256_bytes(proc.stdout),
        "stderr_path": str(dir_for_case / "stderr.bin"),
        "stderr_sha256": sha256_bytes(proc.stderr),
        "distinction": case["distinction"],
        "passed": False,
    }
    meta_path = dir_for_case / "meta.json"

    def archive() -> None:
        meta_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")

    # The artifact and the structured record exist before any assertion runs:
    # a failing case is archived and indexed instead of disappearing.
    archive()
    runner.case_records.append(record)
    try:
        require(
            proc.returncode == 0,
            f"{case['id']} ({target}) exited {proc.returncode}: "
            f"{normalize(proc.stderr.decode('utf-8', 'backslashreplace'))}",
        )
        if target == "native":
            expected = (
                expected_override
                if expected_override is not None
                else expected_stdout(case)
            )
            actual = normalize(proc.stdout.decode("utf-8", "backslashreplace"))
            (dir_for_case / "expected.txt").write_text(
                expected, encoding="utf-8", newline="\n"
            )
            require(
                actual == expected,
                f"{case['id']}: stdout differs from the expected transcript\n"
                f"--- expected ---\n{expected}--- actual ---\n{actual}",
            )
            record["stderr_contract"] = check_stderr(
                case, proc.stderr, evidence, dir_for_case
            )
        else:
            require(
                case["id"] in native_stdout,
                f"{case['id']} has no native baseline to compare against",
            )
            require(
                normalize(proc.stdout.decode("utf-8", "backslashreplace"))
                == normalize(
                    native_stdout[case["id"]].decode("utf-8", "backslashreplace")
                ),
                f"{case['id']}: {target} stdout differs from native after "
                "CRLF normalisation",
            )
            record["stderr_contract"] = "not asserted for this target"
            record["matches_native_stdout"] = True
        record["passed"] = True
    except Failure as exc:
        record["failure"] = str(exc)
        if raise_on_failure:
            raise
    finally:
        archive()
    return record


def run_cases(
    runner: Runner,
    consumer_dir: Path,
    evidence: Path,
    target: str,
    case_subset,
    native_stdout: dict,
) -> None:
    for case in case_subset:
        execute_case(runner, consumer_dir, evidence, target, case, native_stdout)
        runner.say(f"  PASS {case['id']} ({target})")


def run_contract_probes(
    runner: Runner,
    consumer_dir: Path,
    evidence: Path,
    native_stdout: dict,
) -> dict:
    """Negative controls: prove the contract rejects wrong inputs."""
    probe_dir = evidence / "contract-probes"
    probe_dir.mkdir(parents=True, exist_ok=True)
    results: dict = {"stderr_contract": [], "invalid_invocation": []}
    catalog_case = next(case for case in CASES if case["id"].startswith("5a"))
    io_case = next(case for case in CASES if case["id"].startswith("4-"))
    genuine = (
        b"consumer_check: error=FsLoadError::CatalogError "
        b"path=locales/short_header.mo detail=Mo(TruncatedHeader(actual_len=27))\n"
    )
    control = check_stderr(catalog_case, genuine, evidence, probe_dir)
    (probe_dir / "genuine-catalog.stderr.bin").write_bytes(genuine)
    require(control == "catalog-error", "the genuine 5a stderr was rejected")
    results["stderr_contract"].append(
        {"input": "genuine-5a", "expected": "accepted", "accepted": True}
    )
    mutations = {
        "5a-path-suffix-bak": (
            catalog_case,
            b"consumer_check: error=FsLoadError::CatalogError "
            b"path=locales/short_header.mo.bak "
            b"detail=Mo(TruncatedHeader(actual_len=27))\n",
        ),
        "5a-wrong-actual-len": (
            catalog_case,
            b"consumer_check: error=FsLoadError::CatalogError "
            b"path=locales/short_header.mo "
            b"detail=Mo(TruncatedHeader(actual_len=127))\n",
        ),
        "5a-token-only-substring": (
            catalog_case,
            b"consumer_check: error=FsLoadError::CatalogError "
            b"path=short_header.mo detail=TruncatedHeader 27\n",
        ),
        "5a-io-instead-of-catalog": (
            catalog_case,
            b"consumer_check: error=FsLoadError::IoError "
            b"path=locales/short_header.mo detail=No such file or directory\n",
        ),
        "5a-two-lines": (
            catalog_case,
            genuine + b"consumer_check: extra line\n",
        ),
        "4-path-suffix-bak": (
            io_case,
            b"consumer_check: error=FsLoadError::IoError "
            b"path=locales/missing.mo.bak detail=No such file or directory\n",
        ),
        "4-claims-catalog-error": (
            io_case,
            b"consumer_check: error=FsLoadError::IoError "
            b"path=locales/missing.mo detail=CatalogError\n",
        ),
    }
    for name, (case, payload) in mutations.items():
        (probe_dir / f"{name}.stderr.bin").write_bytes(payload)
        entry = {"input": name, "expected": "rejected"}
        try:
            check_stderr(case, payload, evidence, probe_dir)
        except Failure as exc:
            entry["accepted"] = False
            entry["reason"] = str(exc)
        else:
            entry["accepted"] = True
            entry["reason"] = "the contract accepted a mutated report"
        results["stderr_contract"].append(entry)
        require(
            entry["accepted"] is False,
            f"stderr contract probe {name!r} was not rejected",
        )

    failing_case = CASES[0]
    mutated_expectation = expected_stdout(failing_case).replace(
        "Lanterne prête", "Lanterne prete", 1
    )
    record = execute_case(
        runner,
        consumer_dir,
        evidence,
        "native",
        failing_case,
        native_stdout,
        expected_override=mutated_expectation,
        case_id_suffix="-probe-mutated-expectation",
        probe=True,
        raise_on_failure=False,
    )
    require(
        record["passed"] is False,
        "a mutated expectation must not pass, but the probe case passed",
    )
    failure_text = record.get("failure", "")
    meta_path = (
        evidence
        / "cases-native"
        / "1-language-exact-hit-probe-mutated-expectation"
        / "meta.json"
    )
    require(meta_path.is_file(), "a failing case did not archive meta.json")
    require(
        record in runner.case_records,
        "a failing case did not enter the case index",
    )
    require(
        failure_text != "",
        "the failing case did not record why it failed",
    )
    results["failing_case"] = {
        "meta_path": str(meta_path),
        "stdout_path": record["stdout_path"],
        "stderr_path": record["stderr_path"],
        "in_case_index": True,
        "passed": False,
        "failure": failure_text,
    }

    # A real non-zero exit of the case process must be archived too: the probe
    # above keeps the process exit at 0 and only mutates the expectation.
    nonzero_case = dict(next(case for case in CASES if case["id"].startswith("4-")))
    nonzero_case["argv"] = list(nonzero_case["argv"]) + ["--bogus"]
    nonzero_suffix = "-probe-nonzero-exit"
    nonzero = execute_case(
        runner,
        consumer_dir,
        evidence,
        "native",
        nonzero_case,
        native_stdout,
        case_id_suffix=nonzero_suffix,
        probe=True,
        raise_on_failure=False,
    )
    nonzero_dir = evidence / "cases-native" / f"{nonzero_case['id']}{nonzero_suffix}"
    nonzero_label = f"case-native-{nonzero_case['id']}{nonzero_suffix}"
    nonzero_commands = [c for c in runner.commands if c["label"] == nonzero_label]
    require(
        nonzero["actual_exit"] == 2,
        f"the non-zero probe case exited {nonzero['actual_exit']}, expected 2",
    )
    require(nonzero["passed"] is False, "the non-zero probe case claims success")
    require(
        (nonzero_dir / "meta.json").is_file(),
        "the non-zero probe did not archive meta.json",
    )
    for artifact in ("stdout.bin", "stderr.bin"):
        require(
            (nonzero_dir / artifact).is_file(),
            f"the non-zero probe did not archive {artifact}",
        )
    require(
        len(nonzero_commands) == 1,
        "the non-zero probe has no command record",
    )
    require(
        nonzero_commands[0]["actual_exit"] == 2
        and nonzero_commands[0]["stdout_path"]
        and nonzero_commands[0]["stderr_path"],
        "the non-zero probe command record is incomplete",
    )
    require(
        Path(nonzero_commands[0]["stdout_path"]).is_file()
        and Path(nonzero_commands[0]["stderr_path"]).is_file(),
        "the non-zero probe raw streams are missing",
    )
    results["nonzero_exit_case"] = {
        "case_dir": str(nonzero_dir),
        "command_label": nonzero_label,
        "actual_exit": nonzero["actual_exit"],
        "passed": nonzero["passed"],
        "in_case_index": nonzero in runner.case_records,
        "stdout_sha256": nonzero["stdout_sha256"],
        "stderr_sha256": nonzero["stderr_sha256"],
        "failure": nonzero.get("failure", "")[:200],
    }

    invocations = (
        ("empty-locale", ["--locale-dir", "locales", "--locale", ""]),
        (
            "repeated-locale",
            ["--locale-dir", "locales", "--locale", "fr", "--locale", "zh_CN"],
        ),
        (
            "repeated-file",
            ["--file", "locales/fr.mo", "--file", "locales/zh.mo", "--locale", "x"],
        ),
        ("empty-file", ["--file", "", "--locale", "x"]),
        (
            "both-modes",
            ["--locale-dir", "locales", "--file", "locales/fr.mo", "--locale", "fr"],
        ),
        ("unknown-option", ["--bogus"]),
        (
            "option-as-locale-value",
            ["--file", "locales/fr.mo", "--locale", "--bogus"],
        ),
        ("option-as-file-value", ["--file", "--bogus", "--locale", "fr"]),
        (
            "next-known-option-as-value",
            ["--file", "--locale", "--locale", "fr"],
        ),
        ("trailing-locale-no-value", ["--file", "locales/fr.mo", "--locale"]),
    )
    for name, argv in invocations:
        proc = runner.command(
            [
                runner.moon,
                "run",
                "--target",
                "native",
                ".",
                "--",
                *argv,
            ],
            consumer_dir,
            f"probe-invocation-{name}",
            expect_exit=2,
        )
        stderr_text = normalize(proc.stderr.decode("utf-8", "backslashreplace"))
        results["invalid_invocation"].append(
            {
                "input": name,
                "argv": argv,
                "actual_exit": proc.returncode,
                "stdout_empty": proc.stdout == b"",
                "stderr": stderr_text,
            }
        )
        require(
            proc.returncode == 2,
            f"invalid invocation {name!r} exited {proc.returncode}, expected 2",
        )
        require(
            proc.stdout == b"",
            f"invalid invocation {name!r} wrote to stdout",
        )
        require(
            "invalid arguments" in stderr_text
            and "usage: consumer_check" in stderr_text,
            f"invalid invocation {name!r} lacks a reason or the usage line: "
            f"{stderr_text!r}",
        )

    # Check that the same command rejects an injected warning.
    injected = consumer_dir / "deny_warn_probe.mbt"
    injected.write_text(
        "///|\nfn deny_warn_probe_value() -> Unit {\n  let unused_value = 1\n}\n",
        encoding="utf-8",
        newline="\n",
    )
    try:
        deny_warn = runner.command(
            [
                runner.moon,
                "check",
                "--deny-warn",
                "--target",
                "native",
                ".",
            ],
            consumer_dir,
            "probe-deny-warn",
            expect_exit=1,
        )
    finally:
        injected.unlink(missing_ok=True)
    deny_text = normalize(deny_warn.stderr.decode("utf-8", "backslashreplace"))
    results["deny_warn_probe"] = {
        "injected": "deny_warn_probe.mbt (unused function and variable)",
        "actual_exit": deny_warn.returncode,
        "warnings_escalated": deny_warn.returncode != 0,
        "mentions_unused_value": "unused_value" in deny_text,
        "stderr_excerpt": deny_text[:600],
    }
    require(
        deny_warn.returncode != 0,
        "an injected warning passed with --deny-warn",
    )
    require(
        "unused_value" in deny_text,
        f"the deny-warn probe failed for an unexpected reason: {deny_text!r}",
    )
    (probe_dir / "deny-warn-probe.stderr.bin").write_bytes(deny_warn.stderr)
    (probe_dir / "deny-warn-probe.stdout.bin").write_bytes(deny_warn.stdout)
    (probe_dir / "summary.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf-8"
    )
    return results


def parse_options(argv) -> argparse.Namespace:
    parser = build_parser()
    return parser.parse_args(argv)


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
        sys.stderr.reconfigure(encoding="utf-8", errors="backslashreplace")
    options = parse_options(argv)
    runner = Runner(options)

    try:
        moon_version = validate_moon(runner)
    except Failure as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    # Every input comes from `git archive` of the captured candidate SHA, so the
    # run only makes sense on a clean checkout: otherwise the recorded SHA would
    # not describe the content a reader could reproduce.  A dirty tree is a
    # usage error.
    try:
        head_probe = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
            capture_output=True,
            env=ENV,
            timeout=options.timeout,
        )
        status_probe = subprocess.run(
            ["git", "-C", str(ROOT), "status", "--porcelain"],
            capture_output=True,
            env=ENV,
            timeout=options.timeout,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"ERROR: cannot read the checkout state: {exc}", file=sys.stderr)
        return 2
    if head_probe.returncode != 0 or status_probe.returncode != 0:
        print("ERROR: git cannot describe the publisher checkout", file=sys.stderr)
        return 2
    runner.candidate_sha = head_probe.stdout.decode("utf-8").strip()
    dirty = status_probe.stdout.decode("utf-8", "backslashreplace")
    if dirty.strip() != "":
        print(
            "ERROR: the publisher checkout has uncommitted changes. Every input "
            "is taken from `git archive` of the captured candidate SHA, so a "
            "dirty tree is not the content named by that SHA; commit or stash "
            "first:\n" + dirty,
            file=sys.stderr,
        )
        return 2

    temp_root = Path(tempfile.mkdtemp(prefix="moonmo-consumer-verify-"))
    if inside_repo(temp_root):
        shutil.rmtree(temp_root, ignore_errors=True)
        print(
            f"ERROR: the temporary directory {temp_root} is inside {ROOT}",
            file=sys.stderr,
        )
        return 2
    if options.evidence_dir is None:
        evidence = temp_root / "evidence"
        evidence.mkdir()
    else:
        evidence = Path(options.evidence_dir)
        if not evidence.is_absolute():
            evidence = Path.cwd() / evidence
        evidence = evidence.resolve()
        if inside_repo(evidence):
            shutil.rmtree(temp_root, ignore_errors=True)
            print(
                f"ERROR: --evidence-dir must be outside the repository: {evidence}",
                file=sys.stderr,
            )
            return 2
        evidence.mkdir(parents=True, exist_ok=True)

    failures: list = []
    runner.command_artifacts = evidence / "commands"
    summary: dict = {
        "tool": "verify_consumer.py",
        "r6_note": (
            "official standalone consumer verification outside the publisher "
            "workspace, not external third-party adoption"
        ),
        "root": str(ROOT),
        "temporary": str(temp_root),
        "evidence": str(evidence),
        "moon": str(runner.moon),
        "moon_version": moon_version,
        "candidate_sha": runner.candidate_sha,
        "input_source": f"git archive {runner.candidate_sha}",
        "checkout_clean_at_start": True,
        "wasm_gc_requested": bool(options.wasm_gc),
        "cases": runner.case_records,
        "commands": runner.commands,
    }

    try:
        head = runner.command(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"], ROOT, "candidate-sha"
        )
        require(head.returncode == 0, "git rev-parse HEAD failed")
        require(
            head.stdout.decode("utf-8").strip() == runner.candidate_sha,
            "HEAD does not match the captured candidate SHA",
        )
        summary["candidate_sha"] = runner.candidate_sha

        work_text = (ROOT / "moon.work").read_text(encoding="utf-8")
        require(
            "consumer_check" not in work_text,
            "the publisher moon.work lists the consumer; it must stay a "
            "non-member and resolve through the consumer's own temporary "
            "moon.work",
        )
        summary["publisher_moon_work_has_consumer"] = False

        before = snapshot_repository(runner, "snapshot-repository-before")
        summary["repository_before"] = before
        polluted = [path for path, present in before["watched"].items() if present]
        require(
            not polluted,
            "the publisher checkout is already polluted: "
            + ", ".join(polluted)
            + " (remove it and rerun)",
        )

        dep_dir = temp_root / "moonmo-dep"
        dep_dir.mkdir()
        source_dir = temp_root / "archive"
        summary["dependency_export"] = export_dependency_tree(
            runner, dep_dir, source_dir, runner.candidate_sha
        )
        # The export is pinned to the captured SHA, so a concurrent commit
        # cannot change what was archived; this check only reports that it
        # happened.
        after_export = runner.command(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
            ROOT,
            "candidate-sha-after-export",
        )
        require(
            after_export.returncode == 0
            and after_export.stdout.decode("utf-8").strip()
            == runner.candidate_sha,
            "HEAD changed while the verification was running",
        )

        consumer_dir = temp_root / "consumer_check"
        consumer_dir.mkdir()
        staged = stage_consumer(runner, consumer_dir, dep_dir, source_dir)
        summary["staged"] = staged
        for case in CASES:
            if case["fixture"] is None:
                case["fixture_sha256"] = None
            else:
                case["fixture_sha256"] = staged["locales"][case["fixture"]]

        runner.say("resolving the dependency graph")
        tree = runner.command(
            [runner.moon, "tree", "--json"], consumer_dir, "moon-tree"
        )
        require(
            tree.returncode == 0,
            "moon tree --json failed: "
            + normalize(tree.stderr.decode("utf-8", "backslashreplace")),
        )
        summary["dependency_graph"] = check_dependency_graph(
            tree.stdout, temp_root, evidence
        )

        runner.say("formatting and type checking the consumer")
        fmt = runner.command(
            [runner.moon, "fmt", "--check", "."], consumer_dir, "consumer-fmt"
        )
        (evidence / "consumer-fmt.stdout.txt").write_bytes(fmt.stdout)
        (evidence / "consumer-fmt.stderr.txt").write_bytes(fmt.stderr)
        require(
            fmt.returncode == 0,
            "moon fmt --check . failed: "
            + normalize(fmt.stderr.decode("utf-8", "backslashreplace")),
        )
        targets = ["native"] + (["wasm-gc"] if options.wasm_gc else [])
        for target in targets:
            check = runner.command(
                [
                    runner.moon,
                    "check",
                    "--deny-warn",
                    "--target",
                    target,
                    ".",
                ],
                consumer_dir,
                f"consumer-check-{target}",
            )
            (evidence / f"consumer-check-{target}.stdout.txt").write_bytes(check.stdout)
            (evidence / f"consumer-check-{target}.stderr.txt").write_bytes(check.stderr)
            require(
                check.returncode == 0,
                "moon check --deny-warn "
                f"--target {target} . failed: "
                + normalize(check.stderr.decode("utf-8", "backslashreplace")),
            )
        build = runner.command(
            [
                runner.moon,
                "build",
                "--target",
                "native",
                ".",
            ],
            consumer_dir,
            "consumer-build-native",
        )
        require(
            build.returncode == 0,
            "moon build --target native . failed: "
            + normalize(build.stderr.decode("utf-8", "backslashreplace")),
        )

        runner.say("running the contract scenarios and regressions")
        native_stdout: dict = {}
        run_cases(runner, consumer_dir, evidence, "native", CASES, native_stdout)
        for record in runner.case_records:
            path = Path(record["stdout_path"])
            native_stdout[record["input_id"]] = path.read_bytes()
        if options.wasm_gc:
            # rc3 eprintln falls back to stdout on wasm-gc.
            subset = tuple(case for case in CASES if case["stderr"]["kind"] == "empty")
            run_cases(
                runner, consumer_dir, evidence, "wasm-gc", subset, native_stdout
            )
        summary["cases"] = runner.case_records

        usage = runner.command(
            [
                runner.moon,
                "run",
                "--target",
                "native",
                ".",
                "--",
                "--bogus",
            ],
            consumer_dir,
            "consumer-usage-error",
            expect_exit=2,
        )
        require(
            usage.returncode == 2,
            f"invalid arguments exit {usage.returncode}, expected 2",
        )
        require(
            usage.stdout == b"",
            "invalid arguments must not write to stdout",
        )
        require(
            b"usage: consumer_check" in usage.stderr,
            "invalid arguments must print the usage line on stderr",
        )
        summary["usage_error"] = True

        runner.say("running the contract probes")
        summary["contract_probes"] = run_contract_probes(
            runner, consumer_dir, evidence, native_stdout
        )
        runner.say("type checking the Show documentation examples")
        summary["show_examples"] = check_show_examples(runner, consumer_dir, dep_dir)
    except Failure as exc:
        failures.append(str(exc))
    except (OSError, subprocess.SubprocessError) as exc:
        failures.append(f"unexpected error: {exc}")
    finally:
        try:
            after = snapshot_repository(runner, "snapshot-repository-after")
        except Failure as exc:
            after = None
            failures.append(str(exc))
        summary["repository_after"] = after
        if after is not None:
            if after["status"] != summary.get("repository_before", {}).get("status"):
                failures.append(
                    "the publisher working tree changed during the run: "
                    f"{after['status']!r} (was "
                    f"{summary.get('repository_before', {}).get('status')!r})"
                )
            for path, present in after["watched"].items():
                if present and not summary.get("repository_before", {}).get(
                    "watched", {}
                ).get(path):
                    failures.append(f"ignored path appeared in the checkout: {path}")
        summary["cases"] = runner.case_records
        summary["commands"] = runner.commands
        summary["failures"] = failures
        summary["passed"] = not failures
        (evidence / "summary.json").write_text(
            json.dumps(summary, indent=2) + "\n", encoding="utf-8"
        )
        with (evidence / "commands.jsonl").open("w", encoding="utf-8", newline="\n") as handle:
            for record in runner.commands:
                handle.write(json.dumps(record) + "\n")
        with (evidence / "cases.jsonl").open("w", encoding="utf-8", newline="\n") as handle:
            for record in runner.case_records:
                handle.write(json.dumps(record) + "\n")
        if options.keep_temp:
            print(f"temporary tree kept at {temp_root}")
        else:
            shutil.rmtree(temp_root, ignore_errors=True)

    local_modules = ", ".join(name for name, _ in LOCAL_MODULES)
    official = [record for record in runner.case_records if not record.get("probe")]
    probes = [record for record in runner.case_records if record.get("probe")]
    if failures:
        for message in failures:
            print(f"FAIL: {message}", file=sys.stderr)
        print(
            f"SUMMARY: consumer FAIL ({len(official)} case(s) recorded, "
            f"{len(probes)} probe case(s))",
            file=sys.stderr,
        )
        print("RESULT: FAIL")
        return 1
    print(
        "SUMMARY: consumer PASS "
        f"({len(official)} case run(s), {len(probes)} probe case(s) archived, "
        f"local modules: {local_modules}, "
        f"wasm-gc {'run' if options.wasm_gc else 'not requested'})"
    )
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
