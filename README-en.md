# moonmo

[![CI](https://github.com/LP-XXX/moonmo/actions/workflows/ci.yml/badge.svg)](https://github.com/LP-XXX/moonmo/actions/workflows/ci.yml)
[![license](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

[中文版](README.md)

`moonmo` loads GNU gettext `.mo` catalogs and looks up translations by message, context and count. The core is pure MoonBit with no third-party dependencies. `mo` parses the bytes, `plural` selects plural forms and `Catalog` handles lookup and fallback. Python is used only for tests and benchmarks. Their size can make Python rank first on GitHub. Both the runtime and demo run without Python.

## Run the repository demo

Use `moonc >= 1.0.0-rc3`. The first run needs registry access or a cached copy of moonpug for the demo. GNU gettext and Node.js are optional here.

```sh
git clone https://github.com/LP-XXX/moonmo.git
cd moonmo
moon run --target wasm-gc examples/demo
```

The demo runs steps 1 through 4. In step 2 the same `Open` gets two translations depending on context.

```text
menu / Open -> Ouvrir la carte
status / Open -> Carte ouverte
```

## Independent consumer setup

The checkout and the installation example both target [**0.1.3** on Mooncakes](https://mooncakes.io/api/v0/manifest/LP-XXX/moonmo/0.1.3). Compared with 0.1.2, the module hides the internal representation of `Catalog`, fixes the rc3 strict-check warning and validates every repeated `Content-Type` header. See [Mooncakes](https://mooncakes.io/docs/LP-XXX/moonmo) for available versions and use `moon tree` to check which one resolved.

### Install from the registry

Start outside the checkout and any other workspace. `moon add` updates `myapp/moon.mod` for you.

```sh
moon new myapp
cd myapp
moon add LP-XXX/moonmo
moon tree
```

For this release, expect `LP-XXX/moonmo@0.1.3` from the registry.

### Run the minimal example

Keep the application's `moon.mod`. Replace the contents of the **root package** file `myapp/moon.pkg` with the first block and create or replace `main.mbt` alongside it with the second. Leave the separate `cmd/main` package from the template alone.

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

Run the root package from `myapp`.

```sh
moon run --target wasm-gc .
```

The empty catalog falls back to the source text. The strict lookup returns `None`. Expect two lines.

```text
Open
true
```

### French contextual lookup (function fragment)

Add this function to `main.mbt` and call it from `main` with your own `Bytes`. Read a catalog with your application's file API or embed [fr_le.mo](https://github.com/LP-XXX/moonmo/blob/main/fixtures/mo/fr_le.mo) from the checkout. The registry package excludes this fixture.

```moonbit
fn menu_label(bytes : Bytes) -> String raise @moonmo.GettextError {
  let cat = @moonmo.Catalog::from_bytes(bytes)
  cat.pgettext("menu", "Open")
}
```

To reproduce the French translation, copy `fixtures/mo/fr_le.mo` to `myapp/fr_le.mo` and append these embed rules to the root `moon.pkg`.

```moonbit
rule(
  name: "embed-fr",
  command: ":embed --binary --name fr -i $input -o $output",
)

dev_build(
  rule: "embed-fr",
  input: "fr_le.mo",
  output: "fr_generated.mbt",
)
```

Keep `menu_label` and replace the previous `fn main` with this entry point. Run `moon run --target wasm-gc .` again to print `Ouvrir la carte`.

```moonbit
fn main {
  println(try! menu_label(fr))
}
```

### Use a local checkout instead

Skip `moon add` for this route. Run `git clone https://github.com/LP-XXX/moonmo.git` and `moon new myapp` in the same empty directory. Create `moon.work` in that common parent. Paths are relative to this file. Adjust `moonmo` if you renamed the checkout.

```text
members = ["./myapp", "./moonmo", "./moonmo/fs"]
```

Preserve `name`, `version` and the other fields in `myapp/moon.mod`. Append these module imports, merging them into any existing `import` block. The last entry is optional unless you use the file adapter.

```text
import {
  "LP-XXX/moonmo@0.1.3",
  "LP-XXX/moonmo/fs@0.1.1",
}
```

Run `moon tree` inside `myapp`. Expect `LP-XXX/moonmo@0.1.3` and, if imported, `LP-XXX/moonmo/fs@0.1.1`, both marked `local`. Follow the minimal example above to set up and run the root package. To use `fs`, also import `"LP-XXX/moonmo/fs"` in `moon.pkg` and call `@fs.load_catalog_from_file(path)`.

`fs` and `adapters/moonpug` are workspace-only modules. The root archive includes core sources, unit tests and documentation. Adapters, examples, fixtures, 35 generated plural-rule sample tests, maintenance and benchmark scripts stay in the repository. Check the file list with `moon package --list` at the repository root.

## Scope and errors

`Catalog::from_bytes` reads little- and big-endian GNU MO revision 0.0. Loading validates offsets, key order, charset and plural header syntax. Catalogs must be UTF-8, or pure 7-bit ASCII if no charset is declared. Any `Content-Type` declaring a different charset fails the load.

The plural rule comes from `Plural-Forms` and defaults to the two-form rule `n != 1` when absent. An entry with too few forms can still load. `try_ngettext_checked` and `try_npgettext_checked` raise `PluralFormOutOfRange` only when a lookup selects a missing slot. `ngettext` and `npgettext` fall back to the source in that case.

The core takes `Bytes` and reads no files or environment variables. Compile PO with external tools and let your application select the language and catalog path. Wasm runs are verified with moonrun. Browser use remains untested.

## Example programs

All six repository examples use checked-in MO files. See [Examples](https://github.com/LP-XXX/moonmo/blob/main/examples/README.md) for sources and supported targets.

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

## Maintainer regression

From the checkout root run `bash scripts/verify_all.sh` or `.\scripts\verify_all.ps1` for a quick check. This requires a native C toolchain. After the demo, steps 5 and 6 compare native and wasm-gc query output byte for byte and test native, wasm and wasm-gc. A successful summary starts with `SUMMARY: 6/6 steps PASS`. Check for `live Oracle: PASS` at the end too. Without Python 3 the live comparison reports `live Oracle: SKIP`.

For the additional root checks, builds, JS suite, interoperability matrix, GNU differential and example output checks, CI uses Python 3.13, Node.js 24 and GNU gettext with `msgfmt` on PATH. Run `sudo locale-gen de_DE.UTF-8` on Ubuntu for the GNU smoke test. On Windows the smoke test looks for `libintl-8.dll` next to `msgfmt` by default.

```bash
moon check --deny-warn
moon fmt --check
moon build --target native
moon build --target js
moon test --target native
moon test --target wasm
moon test --target wasm-gc
moon test --target js
python -B interop/verify_interop.py matrix --msgfmt msgfmt
python -B scripts/gnu_diff_smoke.py --smoke
python -B scripts/verify_examples.py --no-msgfmt
python -B scripts/verify_examples.py --msgfmt msgfmt
python -B bench/audit.py
```

The example checks use the committed catalogs first and then catalogs rebuilt with `msgfmt` in a temporary directory. Run `bench/audit.py` in a full-history clone. It checks relative documentation links and local Git references offline. It does not fetch external links or execute examples.

## Verification

These historical results are from a clean checkout of `01363d4` on 2026-12-09. See [CI](https://github.com/LP-XXX/moonmo/actions/workflows/ci.yml) for recent runs.

| Target | Tests | Of which the five public packages | Query output |
| --- | --- | --- | --- |
| native | 143/143 | 114 | 17,646 rows |
| wasm | 143/143 | 114 | 17,646 rows |
| wasm-gc | 143/143 | 114 | 17,646 rows |
| js (Node.js 24) | 143/143 | 114 | 17,646 rows |

This baseline had 143 workspace tests. The five public packages accounted for 114 (root 27, `mo` 23, `plural` 55, `fs` 2, `adapters/moonpug` 7). The rest belonged to `fixtures` (24), `fs/oracle` (1) and `examples` (4). The native and wasm-gc query outputs were byte-identical (1,751,652 bytes).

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

## GNU and Python semantics

When GNU msgfmt compiles a PO file, empty untranslated entries disappear from the MO. If an MO does keep a zero-length translation, `try_gettext` returns `Some("")` and the convenience API returns the empty string; fallback covers misses and convenience plural lookups with a rule error or a missing slot, and source plurals select the singular form by `n == 1`. A plain lookup that hits a plural entry follows Python and takes the `plural(1)` slot (GNU libintl takes slot 0), falling back to slot 0 when that index is invalid or the slot is missing. The full contract is in the [frozen spec](SPEC.md).

To check your own catalog, run `python scripts/verify_external_mo.py --mo /path/to/catalog.mo` (use `--po` for a PO file); the script verifies entry by entry in a temporary directory and your translation assets stay on your machine.

## Contest and judging

This project is an entry in the December 2026 MoonBit Hackathon. See the [evidence index](docs/evidence-index.md) for the judging summary, historical CI runs, benchmark data and outreach records.

## Documentation

[Examples](https://github.com/LP-XXX/moonmo/blob/93554fdd0e908d71b395b144a73e55a681011305/examples/README.md) · [Tutorial](docs/tutorial.md) · [API reference](docs/api.md) · [Judging record](docs/submission-check.md) · [Evidence index](docs/evidence-index.md) · [Design decisions (ADRs)](docs/DESIGN_DECISIONS.md) · [Defense notes](docs/defense-notes.md) · [Contributing](CONTRIBUTING.md) · [Frozen spec](SPEC.md)

## Sources and license

This runtime was independently implemented using the [GNU MO format](https://www.gnu.org/software/gettext/manual/html_node/MO-Files.html), [GNU plural forms](https://www.gnu.org/software/gettext/manual/html_node/Plural-forms.html) and observable [Python gettext](https://docs.python.org/3/library/gettext.html) behavior. Project code and the test messages and translations written here use [Apache-2.0](LICENSE). See [third-party notices](THIRD_PARTY_NOTICES.md) for plural-rule sources and license references.
