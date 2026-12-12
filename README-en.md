# moonmo

[![CI](https://github.com/LP-XXX/moonmo/actions/workflows/ci.yml/badge.svg)](https://github.com/LP-XXX/moonmo/actions/workflows/ci.yml)
[![license](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

[中文版](README.md)

`moonmo` is a GNU gettext `.mo` **runtime** written in pure MoonBit: load a compiled MO catalog and look up ordinary, contextual, and plural messages. It is runtime-only — no PO parsing or compilation toolchain. This is an independent implementation, written against the public GNU gettext format specification and observable behavior. `YanFangNie/moongettext` in the same ecosystem is a full toolkit including the PO toolchain; the two projects differ in scope, and the interoperability and performance figures below were measured directly against it.

See [Mooncakes](https://mooncakes.io/docs/LP-XXX/moonmo) for available root module versions. Check the resolved version and source with `moon tree --json`. Use the local workspace for `fs` and `adapters/moonpug`.

## Scope and non-goals

In scope: parsing GNU MO revision 0.0 (little- and big-endian), strict load-time validation, ordinary/contextual/plural lookups with source-text fallback, a `try_*` family that tells "missing" apart from "explicitly empty", a self-contained `Plural-Forms` lexer, parser and evaluator, and two optional adapters (file loading, moonpug callback). The core takes only `Bytes`; it reads no files and looks at no environment variables.

Out of scope: no PO parsing, and no replacement for GNU msgfmt or any PO-to-MO compiler; no format other than MO (JSON, XLIFF, …); no bundled ICU/CLDR plural tables — plural semantics come only from the catalog's `Plural-Forms` header; no language negotiation, locale path conventions, or translation content management, which belong to the caller and the `fs` package; no browser or front-end runtime promise — this project is verified on MoonBit's native, wasm, wasm-gc and the js backend under Node.js 24, and Wasm artifacts are loaded by moonrun or a host, not verified in a browser.

## Three ways to run it

The three entry points are independent. The requirements column lists what that entry point needs; expected output is standard output only; failure conditions are reasons to stop and investigate.

| Entry | Requirements and platform | Command | Expected output | Failure conditions |
| --- | --- | --- | --- | --- |
| ① Shortest judge demo | MoonBit toolchain (measured here with `moon 0.1.20261126`); no Python, GNU gettext or Node needed; any platform that runs native or wasm-gc | `moon run --target wasm-gc examples/demo` | Four sections, `[1/6]` through `[4/6]`, including `PASS: missing falls back; an empty hit stays empty` and `PASS: the compiled template followed the active catalog`; exit code 0 | Missing or mismatched toolchain; neither a reachable registry nor a local cache on the first dependency resolution; any `PASS` line missing |
| ② Independent consumer | MoonBit toolchain; the registry route needs mooncakes.io or a local cache, the local route needs a checkout of this repository | See the two routes below | `Open` and `true`; on the local route run `moon tree` inside the consumer member directory (`cd myapp && moon tree` or `moon -C myapp tree`), which prints `LP-XXX/moonmo -> LP-XXX/moonmo@0.1.2 (local …)` | `moon add` cannot resolve the version; a wrong `moon.work` member path (reports `failed to resolve workspace member` or `Failed to find moon.mod`); `moon.mod` does not import the module with a version (reports `containing module is not imported`); the consuming `moon.pkg` does not import `LP-XXX/moonmo` |
| ③ Maintainer quick regression | MoonBit toolchain; `scripts/oracle_diff.py` needs only Python 3 (that step degrades to `SKIP` when absent) and no GNU msgfmt; the script runs the native, wasm and wasm-gc targets only, with no js target, interoperability matrix or GNU differential smoke (the full command set is under "Maintainer regression" below) | `bash scripts/verify_all.sh` or `.\scripts\verify_all.ps1` | The last line starts with `SUMMARY: 6/6 steps PASS` | Any `moon` command exits non-zero; the native and wasm-gc query output files differ; Python is available and the live differential is non-zero |

### Independent consumer setup

Registry route, starting from an empty project:

```sh
moon new myapp && cd myapp
moon add LP-XXX/moonmo          # default resolution; use LP-XXX/moonmo@0.1.2 to request that version
```

Local route, to consume an unpublished checkout: list the checkout as a `moon.work` member of the consumer (the paths in `members` are relative to the `moon.work` file itself, so adjust the depth when the consumer does not sit next to the checkout). When the module is also a workspace member, the local source is used (the version itself does not change resolution, though the major version still has to be legal):

```text
members = ["./myapp", "../moongettext", "../moongettext/fs"]
```

Both routes need two layers of imports, and either one missing fails the build: the module import in `moon.mod`, plus the package import in the consumer's `moon.pkg` (with only the latter: `Import LP-XXX/moonmo/... exists in global environment, but its containing module is not imported by ...`). On the registry route `moon add` writes `moon.mod` for you; on the local route you write it yourself, and `import` only accepts the versioned form (`moon.mod only supports versioned registry dependencies in import`). Under member resolution the version itself does not change the result (`0.2.0` works too), but the major version still has to be legal: `9.9.9` is rejected with `requires a /v9 suffix`.

```text
// myapp/moon.mod
import {
  "LP-XXX/moonmo@0.1.2",
  "LP-XXX/moonmo/fs@0.1.1",   // only needed when you use the file adapter
}
```

Then compile and run:

```moonbit
// myapp/moon.pkg
import {
  "LP-XXX/moonmo",
}
pkgtype(kind: "executable")
```

```moonbit
// myapp/main.mbt
fn main {
  let cat = @moonmo.Catalog::empty()
  println(cat.gettext("Open"))             // missing -> source-text fallback
  println(cat.try_gettext("Open") is None) // missing -> None
}
```

```text
Open
true
```

The registry route cannot reach `fs`: like `adapters/moonpug` it is not published on its own, and `moon add LP-XXX/moonmo/fs` reports `Module LP-XXX/moonmo/fs not found in registry`. The root package takes only `Bytes`, so to run a real catalog on the registry route, embed the `.mo` bytes in the program (`Catalog::from_bytes`) or read them into `Bytes` with your own file API; the program above uses `Catalog::empty()` and only demonstrates source-text fallback.

**Distribution boundary**: the root module's archive is defined by the `.moonignore` at the repository root. It admits the root package sources, `mo/`, `plural/`, `docs/`, the READMEs, CONTRIBUTING, SPEC, CHANGELOG and the licence and third-party notices; `fs` and `adapters/moonpug` are separate modules that are not published on their own to the registry, so they can only be brought in from a checkout as workspace members, and they are not inside the root archive; nor are `examples/`, `fixtures/`, `bench/` or `scripts/`. Check it with `moon package --list`, which lists exactly the files that would go into the archive.

### Maintainer regression

`scripts/verify_all.sh` (or `.ps1`) is the three-target quick six-step regression entry: it runs the demo program, generates a full query output with native and another with wasm-gc and compares them byte for byte, then runs the native, wasm and wasm-gc suites, and finally runs the live differential `scripts/oracle_diff.py --check` when Python 3 is available (the script itself never calls `msgfmt`). It does not cover the js target, the interoperability matrix or the GNU differential smoke, so it cannot replace the full maintainer regression. The individual commands:

```bash
moon test --target native
moon test --target wasm
moon test --target wasm-gc
moon check --deny-warn       # each target can take --target as well
moon fmt --check
```

The full maintainer regression adds the js target, the interoperability matrix, the GNU differential smoke and the six-example verification on top of the quick one, and needs Node.js 24 and GNU msgfmt (the `--no-msgfmt` example check needs neither):

```bash
moon test --target js                 # needs Node.js 24
python -B interop/verify_interop.py   # interoperability matrix
python -B scripts/gnu_diff_smoke.py   # GNU differential smoke, needs GNU msgfmt
python -B bench/audit.py              # relative-link and assertion consistency audit
python -B scripts/verify_examples.py --no-msgfmt       # full-output assertions for the six examples, no msgfmt
python -B scripts/verify_examples.py --msgfmt msgfmt   # re-run against catalogs regenerated in a temporary directory
```

Both `verify_examples.py` commands are documented in [Examples](https://github.com/LP-XXX/moonmo/blob/93554fdd0e908d71b395b144a73e55a681011305/examples/README.md): the first asserts the complete standard output of every case against the committed catalogs, and the second copies the checkout to a system temporary directory, recompiles the catalogs from their PO sources with `msgfmt` and requires identical runtime output. It writes nothing inside the repository, so `git status --porcelain` is still empty afterwards.

## Features

- Reads MO revision 0.0, little- or big-endian; the core takes only `Bytes`, no file-system dependency;
- `gettext`, `pgettext`, `ngettext`, and `npgettext` lookups, plus a `try_*` family that distinguishes "missing" from an explicitly empty translation;
- A self-contained `Plural-Forms` lexer, parser, and evaluator — nothing is delegated to the host language;
- Strict load-time validation (offsets, ordering, charset, plural slots, …) with specific error types instead of silent acceptance;
- Accepts UTF-8 catalogs, or pure 7-bit ASCII when no charset is declared;
- Zero-dependency core; separate modules provide file loading (`LP-XXX/moonmo/fs`) and a moonpug template-engine adapter (`LP-XXX/moonmo/adapters/moonpug`);
- The same 143 tests pass on native, wasm, wasm-gc and js (js needs Node.js 24);

## Installation

```bash
moon add LP-XXX/moonmo
```

Add this to the `moon.pkg` of the consuming package:

```moonbit
import {
  "LP-XXX/moonmo",
}
```

## Minimal example

This function takes caller-provided French MO bytes and returns a contextual translation. Passing `fixtures/mo/fr_le.mo` yields `Ouvrir la carte`:

```moonbit
fn menu_label(bytes : Bytes) -> String raise @moonmo.GettextError {
  let cat = @moonmo.Catalog::from_bytes(bytes)
  cat.pgettext("menu", "Open")
}
```

When the runtime can read files, `load_catalog_from_file(path)` in the `fs` module does the same job. Note that `fs` and `adapters/moonpug` are separate modules that are not published on their own to the registry, so they can only be brought in from a checkout, using the local route under “Independent consumer setup” above. For a quick look, run `moon run --target wasm-gc examples/demo`, the “shortest judge demo” above.

## Example programs

The repository ships six official library examples — **official library examples, not external third-party adoption** — and every translation comes from a real GNU MO catalog. All six run against the `.mo` files committed to the repository, so GNU `msgfmt` is not needed to run them; it is only needed to recompile a catalog after editing its PO source, or for the regeneration check in the maintainer regression above. Per-example module ownership, assets, target support and the one-shot verification are indexed in [Examples](https://github.com/LP-XXX/moonmo/blob/93554fdd0e908d71b395b144a73e55a681011305/examples/README.md).

```sh
moon run --target wasm-gc examples/demo        # byte orders, context, missing vs empty, four plural systems, moonpug template
moon run --target wasm-gc examples/wasm        # six plural slots of a big-endian Arabic catalog
moon run --target wasm-gc examples/todo        # to-do list in English, Chinese, French
moon run --target wasm-gc examples/scoreboard  # football scoreboard in English, French, Czech
moon run --target wasm-gc examples/duration    # duration formatting, plural forms follow the count
moon run --target native examples/lookup -- fixtures/mo/fr_le.mo Open --context menu
```

`demo` and `wasm` pass on native, wasm, wasm-gc and the Node.js 24 js backend. `todo`, `scoreboard`, `duration` and `lookup` take command-line arguments, and Node's `process.argv` carries one extra script path that the other backends do not, so they are verified on native, wasm and wasm-gc only.

## API at a glance

| Entry point | Convention |
| --- | --- |
| `Catalog::from_bytes` / `Catalog::empty` | Build a read-only catalog from MO bytes, or an empty catalog for source-text fallback |
| `gettext` / `pgettext` | Look up by message ID, or by context + message ID; missing entries return the source text |
| `ngettext` / `npgettext` | Pass singular source, plural source, and a `UInt64` count; the contextual form takes a context too |
| `try_gettext` / `try_pgettext` | Return `String?` directly, distinguishing missing from explicitly empty |
| `try_ngettext_checked` / `try_npgettext_checked` | Need only the singular key and count, context optional; evaluation failures raise specific errors |
| `metadata()` / `plural_rule()` / `len()` | Inspect the structured header, the compiled plural rule, or the entry count (which includes the stored metadata header) |
| `mo.parse_mo` / `plural.parse_expr` / `PluralRule::parse` | Inspect an MO layout, parse an expression, or parse a full plural declaration on their own |
| `make_translator` / `make_switchable_translator` | Connect a fixed or switchable catalog reference to moonpug's `translate` callback |

The two lookup families treat "missing" and "explicitly empty" differently. Step 2 of `examples/demo` prints exactly this contrast:

```text
  Untranslated -> None -> Untranslated
  blank -> Some("") -> ""
```

`try_gettext` returns `None` for a missing entry and `Some("")` for an explicitly empty translation; the convenience `gettext` falls back to the source text when the entry is missing and returns the empty string when the translation is empty. The same distinction applies to `try_pgettext` and to `try_ngettext_checked` / `try_npgettext_checked`. The `Some("")` above is the Debug form; printing the same value with the default `println` (`Show`) yields `Some()`, so write `\{Repr(x)}` when you want the quotes.

See the [tutorial](docs/tutorial.md) and the [API reference](docs/api.md) for the fields, the error taxonomy and the adapters.

## Architecture

The file adapter and the template adapter both call the root package. The root package uses `mo` to validate and read catalogs and `plural` to build and evaluate plural rules; the two lower-level packages are independent of each other.

```mermaid
flowchart LR
    fs["fs · file → Bytes"] --> catalog
    pug["adapters/moonpug · translate callback"] --> catalog
    catalog["Catalog · lookup and fallback"] --> mo["mo · binary validation and metadata"]
    catalog --> plural["plural · lexing, parsing, evaluation"]
```

## Verification

```bash
moon test --target native
moon test --target wasm
moon test --target wasm-gc
moon test --target js
moon check --deny-warn
moon fmt --check
```

Results (re-measured 2026-12-09 in a clean working tree at `01363d4`, the baseline of this documentation update):

| Target | Tests | Of which the five public packages | Query output |
| --- | --- | --- | --- |
| native | 143/143 | 114 | 17,646 rows |
| wasm | 143/143 | 114 | 17,646 rows |
| wasm-gc | 143/143 | 114 | 17,646 rows |
| js (Node.js 24) | 143/143 | 114 | 17,646 rows |

How to read the counts: 143 is every test in the whole workspace, split by package into the root package 27, `mo` 23, `plural` 55, `fs` 2, `adapters/moonpug` 7, `fixtures` 24, `fs/oracle` 1 and `examples` 4. The 114 counts only the five public packages (the first five numbers), which is the figure to compare with when someone quotes a "public package" pass count — so the workspace total 143 and the public-package number 114 are not the same number; they differ by `fixtures`, `fs/oracle` and `examples`, none of which ships in the archive. All four targets report identical counts; no test runs on only one backend.

The query-output column comes from `moon run --target native fs/oracle -- fixtures <out.json>`; the native and wasm-gc files are byte-identical (1,751,652 bytes), measured here. The wasm and js row counts come from the full gate record on the same baseline.

The gate on the same baseline also checked:

- Interoperability matrix: with GNU msgfmt and `YanFangNie/moongettext` 0.1.1 as the two producers, six parties cross-check 190/190 entries identically;
- Upstream real catalogs: 7 MO files from Sphinx, Spyder and Django, 76 queries, zero differences from Python;
- Mutation testing: a fixed seed generated 3,000 random catalogs and 382,720 mutants (96,000 + 286,720); three targets agree throughout, with zero panics.

Details: [differential method and summary](docs/oracle-diff.md), [interoperability record](https://github.com/LP-XXX/moonmo/blob/93554fdd0e908d71b395b144a73e55a681011305/interop/README.md), [evidence index](docs/evidence-index.md).

## Performance

Paired timing against `YanFangNie/moongettext` 0.1.1 on the same machine and workload (10 pairs per cell):

- Plural queries: this library is stably faster on both native and wasm-gc (10/0/0);
- Plain queries: after one targeted optimization round, native shows no stable winner (6/0/4) and wasm-gc is stably faster here (9/0/1); before the optimization, the other library was stably faster on both backends;
- Whole-page rendering: the round-7 first measurement resolved no stable difference (7/0/3); after the optimization, the re-measurement is stably faster here (native 9/0/1, wasm-gc 10/0/0). The page is a self-built adapter page — the moonpug 0.2.1 release ships no example page, so it was assembled from its five adapter test blocks; both sides share the same template and render entry, and outputs are byte-identical.

Raw data and reproduction steps: [performance record](docs/perf.md) and the [opt1 re-measurement report](docs/perf-opt1-2026-12-03.md).

T5 isolated the pre-query ASCII classification with an AB/BA comparison: paired median **5.546632 ns/op** (10/10 same direction), a **24.65% / 23.80%** mechanism opportunity estimate against the 22.497964 and 23.304284 ns/op baselines (not an upper bound). Axis 2 stays `PENDING`: the quiet-host W2/W4 rerun, the string-domain and unpaired-surrogate contract, and the 3% guardrail criterion are all still open. [T5 profile](https://github.com/LP-XXX/moonmo/blob/93554fdd0e908d71b395b144a73e55a681011305/bench/current_profile/native_lookup_profile.md) · [Design decisions](docs/DESIGN_DECISIONS.md)

## GNU and Python semantics

When GNU msgfmt compiles an original PO file, empty untranslated entries disappear from the MO. If an MO does keep a zero-length translation, `try_gettext` returns `Some("")` and the convenience API returns the empty string; fallback happens only for missing entries, or when a convenience plural lookup hits an evaluation error, and source plurals select the singular form by `n == 1`. A plain lookup that hits a plural entry follows Python and takes the `plural(1)` slot (GNU libintl takes slot 0), falling back to slot 0 when that index is invalid or the slot is missing. The full contract is in the [frozen spec](SPEC.md).

To check your own catalog, run `python scripts/verify_external_mo.py --mo /path/to/catalog.mo` (use `--po` for a PO file); the script verifies entry by entry in a temporary directory and your translation assets stay on your machine.

## Contest and judging

This project is an entry in the December 2026 season of the MoonBit Hackathon. The shortest judge demo is `moon run --target wasm-gc examples/demo`, which needs neither Python, GNU gettext nor Node. A one-page judging summary, the verification script, and all evidence (commit SHAs, CI runs, raw benchmark data, outreach records) are collected in the [evidence index](docs/evidence-index.md). The maintainer's one command runs the six-step verification; counting the live differential as PASS needs Python 3.13 (the interoperability matrix and the GNU differential smoke need GNU msgfmt as well):

```powershell
.\scripts\verify_all.ps1   # Windows
```

```bash
bash scripts/verify_all.sh # Linux / macOS / Git Bash
```

On success the last line starts with `SUMMARY: 6/6 steps PASS`. Minimal migration invitations were sent to three real projects — MoPress, HexEditor, and tokencalc-mbt (see the evidence index) — and the interoperability matrix was shared in [YanFangNie/moongettext #2](https://github.com/YanFangNie/moongettext/issues/2#issuecomment-7376408526).

## Documentation

[Examples](https://github.com/LP-XXX/moonmo/blob/93554fdd0e908d71b395b144a73e55a681011305/examples/README.md) · [Tutorial](docs/tutorial.md) · [API reference](docs/api.md) · [Judging record](docs/submission-check.md) · [Evidence index](docs/evidence-index.md) · [Design decisions (ADRs)](docs/DESIGN_DECISIONS.md) · [Defense notes](docs/defense-notes.md) · [Contributing](CONTRIBUTING.md) · [Frozen spec](SPEC.md)

## Sources

The format, plural expressions, and reference lookup behavior follow the GNU gettext manual and the Python standard library; no code was copied from GNU gettext or any other existing implementation. [GNU MO files](https://www.gnu.org/software/gettext/manual/html_node/MO-Files.html) · [GNU plural forms](https://www.gnu.org/software/gettext/manual/html_node/Plural-forms.html) · [Python gettext](https://docs.python.org/3/library/gettext.html)

## License

Project code and the checked-in PO/MO test assets are under [Apache-2.0](LICENSE). Upstream versions, file paths, and audit decisions are recorded in the [third-party notices](THIRD_PARTY_NOTICES.md).
