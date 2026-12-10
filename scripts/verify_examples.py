#!/usr/bin/env python3
"""Run every example in ``examples/`` end to end, with and without GNU msgfmt.

Stage 1 (``--no-msgfmt``) drives the six examples with the MO catalogs that are
committed to the repository and asserts the *complete* standard output of every
case byte for byte, after normalising CRLF to LF. Nothing in that stage looks
for or invokes ``msgfmt``, so a machine without GNU gettext passes.

Stage 2 (``--msgfmt PATH``) resolves ``PATH`` first, then runs stage 1, then
copies the checkout to a temporary directory outside the repository, recompiles
every example and fixture catalog from its PO source with ``PATH`` *inside that
copy*, runs the identical cases against the regenerated catalogs and requires
the runtime output to be unchanged. Committed MO files are never rewritten, and
the stage fails if ``git status --porcelain`` differs between its start and its
end, so the working tree and the five public ``pkg.generated.mbti`` snapshots
stay untouched.

Catalogs regenerated in stage 2:

* the nine PO sources shipped with the examples,
  ``examples/{todo,scoreboard,duration}/locale/*.po``, compiled little-endian to
  match the committed catalogs;
* the six fixture catalogs used by the demo, wasm and lookup examples, with the
  endianness ``scripts/build_fixtures.py`` uses:
  ``fixtures/po/{en,fr,ru,pl}.po`` -> ``fixtures/mo/{en,fr,ru,pl}_le.mo`` (LE),
  ``fixtures/po/fr.po`` -> ``fixtures/mo/fr_be.mo`` (BE), and
  ``fixtures/po/ar.po`` -> ``fixtures/mo/ar_be.mo`` (BE).

``fixtures/malformed/explicit_empty_le.mo`` is deliberately *not* regenerated:
GNU ``msgfmt`` omits an entry whose ``msgstr`` is empty, so that catalog cannot
be produced from a PO file at all. ``scripts/build_fixtures.py`` synthesises it
byte for byte, and stage 2 asserts that the copy still carries those exact bytes.

Error paths (usage errors, missing catalog) are asserted on the native host
only: ``moon run`` delivers a wasm or wasm-gc program's standard error on its own
standard output, and the host errno wording differs per target, so those streams
are not comparable across targets. Every success case is asserted on each target
the example supports, with one expectation, which is what proves the targets
agree.

Only ``moon``, ``msgfmt`` and (for the clean-tree guard) ``git`` are executed.
No shell is involved, so the same script runs on Windows and Linux.

Exit status: 0 when every run passes, 1 when a run or an assertion fails, 2 for
a usage error such as an unresolvable ``--msgfmt``.
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

MAGIC_LITTLE = b"\xde\x12\x04\x95"
MAGIC_BIG = b"\x95\x04\x12\xde"

NO_OUTPUT = ""

EXPECT_DEMO = """\
[1/6] Read two GNU msgfmt catalogs
  LE: revision 0.0, 6 entries, UTF-8, nplurals=2; plural=(n > 1);
  BE: revision 0.0, 6 entries, UTF-8, nplurals=2; plural=(n > 1);
  PASS: both byte orders loaded
[2/6] Look up ordinary, contextual, missing and empty messages
  Ready -> Lanterne prête 🏮
  menu / Open -> Ouvrir la carte
  status / Open -> Carte ouverte
  Untranslated -> None -> Untranslated
  blank -> Some("") -> ""
  PASS: missing falls back; an empty hit stays empty
[3/6] Plural forms for lamp (index and translation)
  n | en | fr | ru | pl
  0 | 1: lanterns | 0: lanterne | 2: фонарей | 2: latarni
  1 | 0: lantern | 0: lanterne | 0: фонарь | 0: latarnia
  2 | 1: lanterns | 1: lanternes | 1: фонаря | 1: latarnie
  5 | 1: lanterns | 1: lanternes | 2: фонарей | 2: latarni
  11 | 1: lanterns | 1: lanternes | 2: фонарей | 2: latarni
  21 | 1: lanterns | 1: lanternes | 0: фонарь | 2: latarni
  PASS: French zero and Russian/Polish 21 select the expected forms
[4/6] Render one compiled moonpug template in two languages
  en: Lantern ready 🏮 | lanterns
  ru: Фонарь готов 🏮 | фонаря
  PASS: the compiled template followed the active catalog
"""

EXPECT_WASM = """\
[1/2] Loaded embedded big-endian Arabic catalog
  n=0 slot=0 🏮 صفر
  n=1 slot=1 🏮 واحد
  n=2 slot=2 🏮 اثنان
  n=3 slot=3 🏮 قليل
  n=11 slot=4 🏮 كثير
  n=100 slot=5 🏮 آخر
[2/2] PASS: selected all six slots
"""

EXPECT_TODO_DEFAULT = """\
Checklist
[ ] README.md
[ ] CHANGELOG.md
[x] LICENSE
2 tasks left

任务清单
[ ] README.md
[ ] CHANGELOG.md
[x] LICENSE
剩余 2 项任务

Liste de tâches
[ ] README.md
[ ] CHANGELOG.md
[x] LICENSE
2 tâches restantes
"""

EXPECT_TODO_FR_ZERO = """\
Liste de tâches
[x] README.md
0 tâche restante
"""

EXPECT_TODO_EN_ONE = """\
Checklist
[ ] README.md
[x] LICENSE
1 task left
"""

EXPECT_TODO_ZH_TWO = """\
任务清单
[ ] README.md
[ ] CHANGELOG.md
剩余 2 项任务
"""

EXPECT_SCOREBOARD_DEFAULT = """\
Scoreboard
Home · 2 goals
Away · 1 goal
Home wins

Tableau des scores
Domicile · 2 buts
Extérieur · 1 but
Victoire à domicile

Výsledková tabule
Domácí · 2 góly
Hosté · 1 gól
Domácí vítězí
"""

EXPECT_SCOREBOARD_CS_ONE_FIVE = """\
Výsledková tabule
Domácí · 1 gól
Hosté · 5 gólů
Hosté vítězí
"""

EXPECT_SCOREBOARD_CS_TWO_NIL = """\
Výsledková tabule
Domácí · 2 góly
Hosté · 0 gólů
Domácí vítězí
"""

EXPECT_SCOREBOARD_FR_ZERO_ONE = """\
Tableau des scores
Domicile · 0 but
Extérieur · 1 but
Victoire à l’extérieur
"""

EXPECT_SCOREBOARD_FR_ONE_ONE = """\
Tableau des scores
Domicile · 1 but
Extérieur · 1 but
Match nul
"""

EXPECT_DURATION_DEFAULT = """\
Duration · 2 hours · 5 minutes
时长 · 2 小时 · 5 分钟
Durée · 2 heures · 5 minutes
"""

EXPECT_DURATION_FR_ONE = """\
Durée · 0 heure · 1 minute
"""

EXPECT_DURATION_EN_60 = """\
Duration · 1 hour · 0 minutes
"""

EXPECT_DURATION_ZH_125 = """\
时长 · 2 小时 · 5 分钟
"""

EXPECT_DURATION_FR_ZERO = """\
Durée · 0 heure · 0 minute
"""

EXPECT_LOOKUP_HIT = """\
Lanterne prête 🏮
"""

EXPECT_LOOKUP_CONTEXT_MENU = """\
Ouvrir la carte
"""

EXPECT_LOOKUP_CONTEXT_STATUS = """\
Carte ouverte
"""

EXPECT_LOOKUP_MISSING_KEY = """\
Untranslated
"""

# A stored translation that is an empty string prints one newline; the message
# id itself must not leak into the output, so this is not EXPECT_LOOKUP_MISSING_KEY.
EXPECT_LOOKUP_EXPLICIT_EMPTY = "\n"


@dataclass(frozen=True)
class Case:
    """One command line and the complete output it has to produce."""

    name: str
    example: str
    target: str
    args: tuple[str, ...]
    expected_stdout: str
    expected_exit: int = 0
    expected_stderr: tuple[str, ...] = ()

    @property
    def label(self) -> str:
        return f"{self.name} @ {self.target}"

    def command(self, moon: str) -> list[str]:
        argv = [moon, "run", "--target", self.target, "examples/" + self.example]
        if self.args:
            argv.append("--")
            argv.extend(self.args)
        return argv


def expand(
    name: str,
    example: str,
    targets: tuple[str, ...],
    args: list[str],
    expected_stdout: str,
    expected_exit: int = 0,
    expected_stderr: tuple[str, ...] = (),
) -> list[Case]:
    """One case per target, so every target is asserted against the same text."""
    return [
        Case(
            name=name,
            example=example,
            target=target,
            args=tuple(args),
            expected_stdout=expected_stdout,
            expected_exit=expected_exit,
            expected_stderr=expected_stderr,
        )
        for target in targets
    ]


def build_cases(include_js: bool) -> list[Case]:
    """Every run stage 1 performs, in report order."""
    # demo and wasm only embed catalogs and print; they need no command-line
    # arguments, so they are the examples that also run on the js backend.
    embedded = ("native", "wasm", "wasm-gc") + (("js",) if include_js else ())
    suite = ("native", "wasm-gc")
    # lookup reads its arguments the way the other three do, so it runs on the
    # three hosts whose argv starts with the program name; on Node the process
    # argv starts with the Node executable and the script path instead.
    lookup_targets = ("native", "wasm", "wasm-gc")
    # Error paths: see the "error paths" note in the module docstring.
    native = ("native",)
    cases: list[Case] = []
    cases += expand("demo/default", "demo", embedded, [], EXPECT_DEMO)
    cases += expand("wasm/default", "wasm", embedded, [], EXPECT_WASM)
    cases += expand("todo/default", "todo", suite, [], EXPECT_TODO_DEFAULT)
    cases += expand(
        "todo/fr-zero", "todo", suite, ["fr", "--done", "README.md"], EXPECT_TODO_FR_ZERO
    )
    cases += expand(
        "todo/en-one", "todo", suite, ["en", "README.md", "--done", "LICENSE"], EXPECT_TODO_EN_ONE
    )
    cases += expand(
        "todo/zh-two", "todo", suite, ["zh", "README.md", "CHANGELOG.md"], EXPECT_TODO_ZH_TWO
    )
    cases += expand(
        "todo/usage",
        "todo",
        native,
        ["de"],
        NO_OUTPUT,
        expected_exit=2,
        expected_stderr=("usage: todo [en|zh|fr",),
    )
    cases += expand("scoreboard/default", "scoreboard", suite, [], EXPECT_SCOREBOARD_DEFAULT)
    cases += expand(
        "scoreboard/cs-one-five",
        "scoreboard",
        suite,
        ["cs", "home", "away", "away", "away", "away", "away"],
        EXPECT_SCOREBOARD_CS_ONE_FIVE,
    )
    cases += expand(
        "scoreboard/cs-two-nil",
        "scoreboard",
        suite,
        ["cs", "home", "home"],
        EXPECT_SCOREBOARD_CS_TWO_NIL,
    )
    cases += expand(
        "scoreboard/fr-zero-one",
        "scoreboard",
        suite,
        ["fr", "away"],
        EXPECT_SCOREBOARD_FR_ZERO_ONE,
    )
    cases += expand(
        "scoreboard/fr-one-one",
        "scoreboard",
        suite,
        ["fr", "home", "away"],
        EXPECT_SCOREBOARD_FR_ONE_ONE,
    )
    cases += expand(
        "scoreboard/usage",
        "scoreboard",
        native,
        ["cs", "home", "draw"],
        NO_OUTPUT,
        expected_exit=2,
        expected_stderr=("usage: scoreboard [en|fr|cs",),
    )
    cases += expand("duration/default", "duration", suite, [], EXPECT_DURATION_DEFAULT)
    cases += expand("duration/fr-one", "duration", suite, ["fr", "1"], EXPECT_DURATION_FR_ONE)
    cases += expand("duration/en-60", "duration", suite, ["en", "60"], EXPECT_DURATION_EN_60)
    cases += expand("duration/zh-125", "duration", suite, ["zh", "125"], EXPECT_DURATION_ZH_125)
    cases += expand("duration/fr-zero", "duration", suite, ["fr", "0"], EXPECT_DURATION_FR_ZERO)
    cases += expand(
        "duration/usage",
        "duration",
        native,
        ["fr", "abc"],
        NO_OUTPUT,
        expected_exit=2,
        expected_stderr=("usage: duration [en|zh|fr MINUTES]",),
    )
    cases += expand(
        "lookup/hit",
        "lookup",
        lookup_targets,
        ["fixtures/mo/fr_le.mo", "Ready"],
        EXPECT_LOOKUP_HIT,
    )
    cases += expand(
        "lookup/context-menu",
        "lookup",
        lookup_targets,
        ["fixtures/mo/fr_le.mo", "Open", "--context", "menu"],
        EXPECT_LOOKUP_CONTEXT_MENU,
    )
    cases += expand(
        "lookup/context-status",
        "lookup",
        lookup_targets,
        ["fixtures/mo/fr_le.mo", "Open", "--context", "status"],
        EXPECT_LOOKUP_CONTEXT_STATUS,
    )
    cases += expand(
        "lookup/missing-key",
        "lookup",
        lookup_targets,
        ["fixtures/mo/fr_le.mo", "Untranslated"],
        EXPECT_LOOKUP_MISSING_KEY,
    )
    cases += expand(
        "lookup/explicit-empty",
        "lookup",
        lookup_targets,
        ["fixtures/malformed/explicit_empty_le.mo", "blank"],
        EXPECT_LOOKUP_EXPLICIT_EMPTY,
    )
    cases += expand(
        "lookup/missing-file",
        "lookup",
        native,
        ["fixtures/mo/does_not_exist.mo", "Ready"],
        NO_OUTPUT,
        expected_exit=1,
        expected_stderr=("IoError", "fixtures/mo/does_not_exist.mo"),
    )
    cases += expand(
        "lookup/usage",
        "lookup",
        native,
        ["fixtures/mo/fr_le.mo"],
        NO_OUTPUT,
        expected_exit=2,
        expected_stderr=("usage: lookup CATALOG.mo MSGID [--context CONTEXT]",),
    )
    return cases


@dataclass
class Outcome:
    """What one run actually did."""

    stage: str
    label: str
    example: str
    target: str
    command: str
    ok: bool
    exit_code: int | None
    expected_exit: int
    seconds: float
    stdout: str
    stderr: str
    problems: list[str] = field(default_factory=list)


def normalise(text: str) -> str:
    """Compare output as text, with one line ending on every platform."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def decode(data: bytes) -> str:
    return normalise(data.decode("utf-8", "backslashreplace"))


def child_env() -> dict[str, str]:
    environment = dict(os.environ)
    environment["NO_COLOR"] = "1"
    return environment


def diff_text(expected: str, actual: str) -> str:
    lines = list(
        difflib.unified_diff(
            expected.splitlines(keepends=True),
            actual.splitlines(keepends=True),
            fromfile="expected",
            tofile="actual",
            n=2,
        )
    )
    rendered = [line.rstrip("\n") for line in lines[:40]]
    if len(lines) > 40:
        rendered.append("... diff truncated")
    return "\n".join(rendered)


def run_case(case: Case, moon: str, cwd: Path, timeout: float, stage: str) -> Outcome:
    argv = case.command(moon)
    started = time.monotonic()
    try:
        completed = subprocess.run(
            argv,
            cwd=str(cwd),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            env=child_env(),
        )
    except subprocess.TimeoutExpired:
        return Outcome(
            stage=stage,
            label=case.label,
            example=case.example,
            target=case.target,
            command=" ".join(argv),
            ok=False,
            exit_code=None,
            expected_exit=case.expected_exit,
            seconds=time.monotonic() - started,
            stdout=NO_OUTPUT,
            stderr="",
            problems=[f"timed out after {timeout:.0f}s"],
        )
    except OSError as error:
        return Outcome(
            stage=stage,
            label=case.label,
            example=case.example,
            target=case.target,
            command=" ".join(argv),
            ok=False,
            exit_code=None,
            expected_exit=case.expected_exit,
            seconds=time.monotonic() - started,
            stdout=NO_OUTPUT,
            stderr="",
            problems=[f"could not start {moon}: {error}"],
        )
    seconds = time.monotonic() - started
    stdout = decode(completed.stdout)
    stderr = decode(completed.stderr)
    problems: list[str] = []
    if completed.returncode != case.expected_exit:
        problems.append(
            f"exit code {completed.returncode}, expected {case.expected_exit}"
        )
    if stdout != case.expected_stdout:
        problems.append("stdout differs\n" + diff_text(case.expected_stdout, stdout))
    for needle in case.expected_stderr:
        if needle not in stderr:
            problems.append(
                f"stderr does not mention {needle!r}; it was:\n{stderr.strip()}"
            )
    return Outcome(
        stage=stage,
        label=case.label,
        example=case.example,
        target=case.target,
        command=" ".join(argv),
        ok=not problems,
        exit_code=completed.returncode,
        expected_exit=case.expected_exit,
        seconds=seconds,
        stdout=stdout,
        stderr=stderr,
        problems=problems,
    )


def report(outcome: Outcome, verbose: bool) -> None:
    if verbose:
        print(f"     $ {outcome.command}", flush=True)
    status = "ok  " if outcome.ok else "FAIL"
    print(f"  {status} {outcome.label:<28} {outcome.seconds:5.2f}s", flush=True)
    for problem in outcome.problems:
        for line in problem.splitlines():
            print(f"       {line}", flush=True)


def run_stage(
    stage: str,
    cases: list[Case],
    moon: str,
    cwd: Path,
    timeout: float,
    verbose: bool,
) -> list[Outcome]:
    print(f"== {stage} ==", flush=True)
    print(f"   checkout: {cwd}", flush=True)
    outcomes: list[Outcome] = []
    current = ""
    for case in cases:
        if case.example != current:
            current = case.example
            print(f"   [{current}]", flush=True)
        outcome = run_case(case, moon, cwd, timeout, stage)
        report(outcome, verbose)
        outcomes.append(outcome)
    return outcomes


COPY_IGNORE = shutil.ignore_patterns(
    ".git",
    "_build",
    "target",
    "node_modules",
    ".openseek",
    "__pycache__",
    "*.pyc",
    "*_generated.mbt",
    "pkg.generated.mbti",
)

EXAMPLES_WITH_PO = ("todo", "scoreboard", "duration")

FIXTURE_CATALOGS = (
    ("en", "le", "little"),
    ("fr", "le", "little"),
    ("ru", "le", "little"),
    ("pl", "le", "little"),
    ("fr", "be", "big"),
    ("ar", "be", "big"),
)

SYNTHETIC_FIXTURE = Path("fixtures") / "malformed" / "explicit_empty_le.mo"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def regeneration_plan(work: Path) -> list[tuple[Path, Path, str]]:
    """Every (PO source, MO target, endianness) stage 2 rebuilds inside the copy."""
    plan: list[tuple[Path, Path, str]] = []
    for example in EXAMPLES_WITH_PO:
        for source in sorted((work / "examples" / example / "locale").glob("*.po")):
            plan.append((source, source.with_suffix(".mo"), "little"))
    for stem, suffix, endianness in FIXTURE_CATALOGS:
        plan.append(
            (
                work / "fixtures" / "po" / f"{stem}.po",
                work / "fixtures" / "mo" / f"{stem}_{suffix}.mo",
                endianness,
            )
        )
    return plan


def regenerate(work: Path, msgfmt: Path, timeout: float) -> list[str]:
    """Recompile every catalog from its PO source inside ``work``."""
    synthetic = work / SYNTHETIC_FIXTURE
    if not synthetic.is_file():
        raise SystemExit(f"error: the copy is missing {SYNTHETIC_FIXTURE.as_posix()}")
    synthetic_before = sha256(synthetic.read_bytes())
    rebuilt: list[str] = []
    for source, target, endianness in regeneration_plan(work):
        if not source.is_file():
            raise SystemExit(f"error: missing PO source {source}")
        argv = [
            str(msgfmt),
            f"--endianness={endianness}",
            "-o",
            str(target),
            str(source),
        ]
        try:
            completed = subprocess.run(
                argv,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=timeout,
                env=child_env(),
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise SystemExit(f"error: could not run {msgfmt}: {error}") from error
        if completed.returncode != 0:
            detail = decode(completed.stderr).strip() or decode(completed.stdout).strip()
            raise SystemExit(
                f"error: {msgfmt} failed for {source} "
                f"(exit {completed.returncode}): {detail}"
            )
        data = target.read_bytes()
        magic = MAGIC_LITTLE if endianness == "little" else MAGIC_BIG
        if data[:4] != magic:
            raise SystemExit(
                f"error: {target} does not start with the {endianness}-endian MO magic"
            )
        relative = target.relative_to(work).as_posix()
        committed = ROOT / relative
        if committed.is_file():
            note = "identical to committed" if committed.read_bytes() == data else "differs from committed"
        else:
            note = "new in the copy"
        rebuilt.append(f"{relative} {len(data)}B sha256={sha256(data)} {note}")
        print(
            f"   rebuilt {relative:<44} {len(data):>5} bytes, {note}",
            flush=True,
        )
    if sha256(synthetic.read_bytes()) != synthetic_before:
        raise SystemExit(
            f"error: {SYNTHETIC_FIXTURE.as_posix()} changed; it is synthetic and "
            "must stay exactly as committed"
        )
    print(
        f"   kept    {SYNTHETIC_FIXTURE.as_posix():<44} (synthetic, not a msgfmt output)",
        flush=True,
    )
    return rebuilt


def git_status() -> str | None:
    """The tracked working tree state, or ``None`` when git is unavailable."""
    if shutil.which("git") is None:
        return None
    try:
        completed = subprocess.run(
            ["git", "-C", str(ROOT), "status", "--porcelain"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=180,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if completed.returncode != 0:
        return None
    return decode(completed.stdout)


def stage_two(
    cases: list[Case],
    moon: str,
    msgfmt: Path,
    timeout: float,
    verbose: bool,
    keep_temp: bool,
) -> tuple[list[Outcome], list[str], list[str]]:
    """Copy, regenerate, rerun. Returns (outcomes, rebuilt catalogs, problems)."""
    problems: list[str] = []
    tree_before = git_status()
    work = Path(tempfile.mkdtemp(prefix="moonmo-examples-regen-"))
    outcomes: list[Outcome] = []
    rebuilt: list[str] = []
    try:
        try:
            shutil.copytree(ROOT, work, dirs_exist_ok=True, ignore=COPY_IGNORE)
        except (OSError, shutil.Error) as error:
            return [], [], [f"could not copy the checkout to {work}: {error}"]
        rebuilt = regenerate(work, msgfmt, timeout)
        outcomes = run_stage(
            "stage 2: catalogs regenerated with GNU msgfmt",
            cases,
            moon,
            work,
            timeout,
            verbose,
        )
    finally:
        if keep_temp:
            print(f"   kept temporary copy: {work}", flush=True)
        else:
            shutil.rmtree(work, ignore_errors=True)
    tree_after = git_status()
    if tree_before is not None and tree_after is not None and tree_before != tree_after:
        problems.append(
            "the working tree changed while the examples were verified\n"
            + (tree_after.strip() or "(no entries)")
        )
    return outcomes, rebuilt, problems


def save_evidence(directory: Path, name: str, outcomes: list[Outcome]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    payload = [asdict(outcome) for outcome in outcomes]
    (directory / f"{name}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    with (directory / f"{name}.txt").open("w", encoding="utf-8", newline="\n") as stream:
        for outcome in outcomes:
            status = "ok  " if outcome.ok else "FAIL"
            stream.write(f"{status} {outcome.label} {outcome.seconds:.2f}s\n")
            for problem in outcome.problems:
                for line in problem.splitlines():
                    stream.write(f"       {line}\n")
    if any(not outcome.ok for outcome in outcomes):
        raw = directory / name
        raw.mkdir(exist_ok=True)
        for outcome in outcomes:
            if outcome.ok:
                continue
            stem = outcome.label.replace("/", "-").replace(" ", "").replace("@", "-")
            with (raw / f"{stem}.stdout.txt").open(
                "w", encoding="utf-8", newline="\n"
            ) as stream:
                stream.write(outcome.stdout)


def resolve_msgfmt(value: str) -> Path:
    candidate = Path(value)
    if candidate.is_file():
        return candidate.resolve()
    found = shutil.which(value)
    if found is not None:
        return Path(found).resolve()
    print(
        f"error: msgfmt not found: {value!r}. Stage 2 regenerates the catalogs "
        "from their PO sources and is never skipped silently; install GNU "
        "gettext, or use --no-msgfmt for the committed-catalog checks only.",
        file=sys.stderr,
    )
    raise SystemExit(2)


def summarise(stage: str, outcomes: list[Outcome], seconds: float) -> tuple[int, int]:
    passed = sum(1 for outcome in outcomes if outcome.ok)
    print(
        f"{stage}: {passed}/{len(outcomes)} runs passed in {seconds:.1f}s",
        flush=True,
    )
    return passed, len(outcomes)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Verify the six programs in examples/ against the committed MO "
            "catalogs and, with GNU msgfmt, against catalogs regenerated in a "
            "temporary copy of the checkout."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  python -B scripts/verify_examples.py --no-msgfmt\n"
            "  python -B scripts/verify_examples.py --msgfmt msgfmt\n"
            "  python -B scripts/verify_examples.py --msgfmt msgfmt --js\n"
        ),
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--no-msgfmt",
        action="store_true",
        help="run stage 1 only; nothing probes for or invokes GNU msgfmt",
    )
    group.add_argument(
        "--msgfmt",
        metavar="PATH",
        help="run stage 1, then regenerate every catalog with this msgfmt inside a "
        "temporary copy and require identical output",
    )
    parser.add_argument(
        "--js",
        action="store_true",
        help="also run the js-target cases of demo and wasm (needs Node.js 24)",
    )
    parser.add_argument(
        "--moon",
        default="moon",
        metavar="PATH",
        help="MoonBit CLI to run (default: moon)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=600.0,
        metavar="SECONDS",
        help="per-process timeout (default: 600)",
    )
    parser.add_argument(
        "--evidence-dir",
        type=Path,
        metavar="DIR",
        help="write per-run JSON and text summaries, plus any failing output, to DIR",
    )
    parser.add_argument(
        "--keep-temp",
        action="store_true",
        help="keep the temporary copy used by stage 2 for inspection",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="print every command before running it",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="backslashreplace")
    arguments = build_parser().parse_args(argv)

    if not (ROOT / "moon.work").is_file() or not (ROOT / "examples").is_dir():
        print(f"error: {ROOT} is not a checkout of this repository", file=sys.stderr)
        return 2

    # Resolved before any run so a bad --msgfmt fails immediately instead of
    # after stage 1 has finished.
    msgfmt = resolve_msgfmt(arguments.msgfmt) if arguments.msgfmt is not None else None

    cases = build_cases(arguments.js)
    examples = sorted({case.example for case in cases})
    runs = len(cases)
    print(
        f"verify_examples: {runs} runs over {len(examples)} examples "
        f"({', '.join(examples)})",
        flush=True,
    )

    started = time.monotonic()
    stage_one = run_stage(
        "stage 1: committed MO catalogs, no msgfmt",
        cases,
        arguments.moon,
        ROOT,
        arguments.timeout,
        arguments.verbose,
    )
    stage_one_seconds = time.monotonic() - started
    stage_one_passed, stage_one_total = summarise(
        "stage 1", stage_one, stage_one_seconds
    )

    stage_two_outcomes: list[Outcome] = []
    stage_two_seconds = 0.0
    rebuilt: list[str] = []
    tree_problems: list[str] = []
    if msgfmt is not None:
        started = time.monotonic()
        stage_two_outcomes, rebuilt, tree_problems = stage_two(
            cases,
            arguments.moon,
            msgfmt,
            arguments.timeout,
            arguments.verbose,
            arguments.keep_temp,
        )
        stage_two_seconds = time.monotonic() - started
        stage_two_passed, stage_two_total = summarise(
            "stage 2", stage_two_outcomes, stage_two_seconds
        )
        for problem in tree_problems:
            print(f"FAIL stage 2 check\n       {problem}", flush=True)

    if arguments.evidence_dir is not None:
        save_evidence(arguments.evidence_dir, "stage1", stage_one)
        if msgfmt is not None:
            save_evidence(arguments.evidence_dir, "stage2", stage_two_outcomes)
            (arguments.evidence_dir / "rebuilt-catalogs.txt").write_text(
                "".join(f"{line}\n" for line in rebuilt), encoding="utf-8"
            )

    failed = [outcome for outcome in stage_one if not outcome.ok]
    failed += [outcome for outcome in stage_two_outcomes if not outcome.ok]
    ok = not failed and not tree_problems

    summary = (
        f"SUMMARY: examples {'PASS' if ok else 'FAIL'}"
        f" | stage1 {stage_one_passed}/{stage_one_total} runs {stage_one_seconds:.1f}s"
    )
    if msgfmt is not None:
        summary += (
            f" | stage2 {stage_two_passed}/{stage_two_total} runs "
            f"{stage_two_seconds:.1f}s | {len(rebuilt)} catalogs rebuilt with {msgfmt}"
        )
    print(summary, flush=True)

    if not ok:
        print("", flush=True)
        print("FAILURES", flush=True)
        for outcome in failed:
            print(f"  {outcome.stage} / {outcome.label}", flush=True)
            for problem in outcome.problems:
                for line in problem.splitlines():
                    print(f"       {line}", flush=True)
        for problem in tree_problems:
            print("  working tree", flush=True)
            for line in problem.splitlines():
                print(f"       {line}", flush=True)
    print(f"RESULT: {'PASS' if ok else 'FAIL'}", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
