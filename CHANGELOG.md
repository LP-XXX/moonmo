# Changelog

## 0.1.3 - 2026-12-27

- Keep `Catalog` abstract for moonc 1.0.0-rc3. Strict UTF-8 decoding still reports the byte offset of invalid input without relying on the visibility of a core error constructor.
- Check every unfolded `Content-Type` header. A non-UTF-8 declaration now fails even when a later header declares UTF-8.
- Document the registry and workspace setup, default plural rule and missing-slot errors in both READMEs. The root module is the only release artifact. The file and moonpug adapters and 35 generated plural-rule sample tests stay in the repository.
- Check the compiler version, run `moon check --deny-warn` and build the native target in CI.

## 0.1.2 - 2026-12-12

- Updated both installation guides and the defense notes (T11). Fixed 20 links to examples, interoperability checks and supporting evidence outside the 52-file root archive by pinning their source pages.
- This release covers only `LP-XXX/moonmo`. The file loader and moonpug adapter remain local workspace modules. Public interfaces are unchanged. The archive includes the Apache-2.0 license and third-party notices and excludes translation assets.

### Incremental compliance audit and ecosystem verification (T0-R … T9)

- Audited the increment from `aa0351c876deb827486aebed5b0618fcb5407469` to `dce9c398244310b724c3adf0aba0c3d737727aca`: 28 paths (16 added, 12 modified). Six asset classes were checked against the tracked manifests and the 51-file root package listing (16 root files, 14 `docs/`, 9 `mo/`, 12 `plural/`); `python -B bench/audit.py` exits 0.
- Added a standalone consumer outside the publisher workspace (`examples/consumer_check` plus `scripts/verify_consumer.py`) and documented it in `docs/consumer-verification.md`. The check refuses a dirty checkout and verifies the core, `fs`, moonpug and fallback paths.
- Added a black-box GNU gettext calibration probe and a differential smoke (`scripts/gnu_consumer_probe.py`, `scripts/gnu_diff_smoke.py`). The workflow runs the differential smoke directly, and that script reuses the probe's helper functions. Both call the installed GNU tools as external programs; on Windows the smoke test loads the installed `libintl-8.dll` into the Python process through `ctypes`.
- Added deterministic property tests for binary, charset, endianness and lookup behaviour, and for Plural-Forms and plural lookup.
- Added `scripts/check_public_api.py` with frozen `.mbti` snapshots for the five public packages, and extended the examples audit with cross-platform output and PO regeneration checks.
- Extended `THIRD_PARTY_NOTICES.md` with the seven upstream interoperability catalogs, the module dependency licenses, the external tools and runtimes, and the comparison library used by `bench/` and `interop/`.
- Aligned the bilingual READMEs, `SPEC.md`, `docs/api.md`, `docs/tutorial.md` and `docs/oracle-diff.md` with the verified API and clean-room walkthrough.

### Native lookup profile (T5)

- Recorded the native plain-lookup profile at `d0a9da94a4a656815c2741c4781872bb4ffd05ac` (`bench/current_profile/`): 20-process baseline median 22.497964 ns/op (confirmation run 23.304284 ns/op), isolated AB/BA paired saving 5.546632 ns/op with 10/10 same-direction pairs, a mechanism opportunity estimate of 24.65 % and 23.80 % against those baselines.
- These windows ran on a host with an external game client active. The quiet-host rerun stays pending, so the axis 2 trigger recommendation remains `PENDING` and T6 was not started.

### Outreach snapshot (T9)

- Refreshed `docs/evidence-index.md` with the check at 2026-12-11 23:26 (UTC+08:00): the three adoption invitations are still open with no maintainer replies, the interoperability matrix share is listed separately and is not counted as an invitation, the five adoption tiers are physically separated, and `T9-B` is recorded as `NOT_TRIGGERED`.
- The five-tier section states the actual state of tiers 4 and 5: no third-party rerun receipt and no upstream adoption were observed.

### Version status

- Root package `0.1.0` is published on Mooncakes and has the Git tag `v0.1.0`.
- Root package `0.1.1` is published on Mooncakes ([0.1.1](https://mooncakes.io/docs/LP-XXX/moonmo@0.1.1)); the version bump is `a6e2ab9`. Neither the local repository nor `origin` carries a `v0.1.1` Git tag, and this changelog does not invent one.
- Unfinished or untriggered work stays explicit: T5 axis 2 `PENDING`, T6 not triggered, T7 optional and not done, `T9-B = NOT_TRIGGERED`.

### Root module packaging

- Scoped the root archive to the runtime, its unit tests and documentation. The adapters are separate modules. The source checkout retains the examples and validation corpus.
- Updated the project metadata in the original catalogs. Query coverage remains 17,612 GNUTranslations comparisons and 34 SPEC policy checks per target.

### Polish round 6

- Froze local CODE_SHA `0056b627e4c9828c79dff291a16f2212df0377cf`. All four target suites passed 107/107. The six interoperability cells and the seven external catalogs passed. [Verification record](docs/polish6-baseline.md)
- Added Node.js 24 support for five public packages, precise malformed-input assertions, and a reproducible local judging entry.

### Project rename

- LP-XXX/moongettext was renamed to LP-XXX/moonmo during the same hackathon season. The independent implementation is unchanged.

### Polish round 5

- Pinned the round 5 historical CODE_SHA [fb030f6](https://github.com/LP-XXX/moonmo/commit/fb030f6c9a3059d5387b1d7fe502037ab168b7ae) and its toolchain in the [submission record](docs/submission-check.md). The bilingual READMEs now link the five season changes to their commits.
- Reran the 29-language, 36-PO, 140-fixture corpus. Each target passed 17,612 Python comparisons and 34 SPEC checks. Seed 20261203 produced 3,000 catalogs, 111,772 query comparisons and 382,720 mutations (96,000 + 286,720), with zero panics.
- Rechecked the archived 100,000-message benchmark (native / wasm / wasm-gc): round 4 construction 143.11 / 133.86 / 89.23 ms and singular hits 1,039.48 / 869.96 / 812.14 ns/query. The submission record also gives the separately timed round 5 run.
- Verified an external moonpug 0.2.1 consumer with 16 final render assertions per target. The pinned checkout remained byte-identical.
- Reproduced the scoreboard in five commands from GitHub in 3.3671 s, and in 3.5899 s with Python and msgfmt hidden. Both clean checkouts passed 105/105 on each target. All warning and formatting gates passed.

### Polish round 1

- Added seeded GNUTranslations differential testing and systematic mutation checks for every MO fixture on native, wasm and wasm-gc.
- Added Arabic, Czech, Japanese, Korean, Lithuanian and Slovenian catalogs in three layouts. At the end of round 1 the checked-in query plan covered 65 fixtures and 2,988 rows.
- Measured construction, memory and lookup costs for 100,000 messages. Ordinary lookup now reuses the selected singular translation of a plural entry. [Benchmark](docs/perf.md)
- Documented the public API and added a native lookup command and a standalone Wasm demonstration.

### Polish round 2

- Added 8 PO catalogs and 24 GNU MO files for 6 new languages plus Russian and Polish rule variants. The 8 catalogs add 4,560 rows per target. The full plan covers 89 fixtures, 7,514 Python oracle rows and 34 SPEC policy rows. [Rule sources](https://github.com/LP-XXX/moonmo/blob/main/fixtures/README.md)
- Checked 1,000 seeded random catalogs against 36,999 Python answers per target. Each target also handled 8,000 random and 45,568 systematic mutations with identical per-frame acceptance or rejection diagnostics. [Differential results](docs/oracle-diff.md)
- Added a runnable English, Chinese and French checklist with embedded catalogs, user-supplied tasks, completion marks and translated remaining counts. [Judging verification entry](README.md#参赛与评审)
- Measured release wasm and wasm-gc on the existing 100,000-message benchmark in eight fresh processes each. [Wasm measurements](docs/perf.md#wasm-on-the-same-100000-message-workload)
- Reproduced the earlier `moon fmt --check` failure on an isolated copy of `f43b300` using Moon 0.1.20261126. The formatter showed real differences, including a missing final newline in `moon.mod` and line wrapping in the generated plural tests. Moon also printed `failed to execute` for Git's no-index diff when the text differed. The round-1 fix in `f06ffa3` passed with a fresh build directory. The round-2 clean clone also passed, including on Windows with Git's LF/CRLF warnings.
- Verified 85/85 tests on each of native, wasm and wasm-gc from a local clean clone. The default and all three explicit targets passed `moon check --deny-warn`.

### Polish round 3

- Added eight book catalogs for Arabic, Lithuanian, Latvian, Romanian, Czech, Slovak, Slovenian and Croatian. Four are new languages. The 24 GNU MO files add 4,560 Python comparison rows per target. The full suite covers 21 languages and 12,108 rows including 34 SPEC policy rows. [Differential report](docs/oracle-diff.md)
- Compared 2,000 seeded catalogs against 74,152 Python answers per target. Each backend processed 32,000 random byte mutations and 115,712 systematic mutations with identical per-input outcomes and zero panics.
- Published a full English README and matching performance summaries. Added a five-step tutorial covering compilation, loading, plural selection, switching catalogs and missing-key fallback. All six Bash blocks, including the optional GNU msgfmt command, produced the documented output in a clean local clone. [English README](README-en.md) · [Tutorial](docs/tutorial.md)
- Added a runnable English, French and Czech football scoreboard with embedded catalogs, goal events and translated match outcomes. Two tests cover scoring, invalid inputs and localized results. [Example](https://github.com/LP-XXX/moonmo/blob/main/examples/scoreboard/main.mbt)
- Verified 95/95 tests on native, wasm and wasm-gc, the default and three explicit warning-denying checks, and the repository formatting check.

### Polish round 4

- Expanded from 21 to 29 languages with Turkish, Breton, German, Spanish, Italian, Portuguese, Dutch and Finnish. Kept the independent four-slot Welsh day catalog. The nine day POs add 27 GNU MO files and 5,538 Python rows per target. Breton selects slots 4, 3 and 0 around one million. [Rules and sources](https://github.com/LP-XXX/moonmo/blob/main/fixtures/README.md)
- Verified 17,612 GNUTranslations rows and 34 SPEC policy rows per target. Seed 20261203 yielded 111,772 Python comparisons over 3,000 additional random catalogs. Each backend handled 96,000 random byte mutations and 286,720 distinct per-fixture mutations with identical per-input results and zero panics. [Differential report](docs/oracle-diff.md)
- Measured native, wasm and wasm-gc on the round-2 100,000-message workload in one interleaved eight-run session. Native median construction took 143.11 ms and singular-key lookup took 1,039.48 ns/query. [Cross-target medians](docs/perf.md)
- Added a [contribution guide](CONTRIBUTING.md) and an [API reference](docs/api.md) covering the five public packages in SPEC v1.1.
- Added a [trilingual duration converter](https://github.com/LP-XXX/moonmo/blob/main/examples/duration/main.mbt) with embedded catalogs and independent plural lookup for both units. All three targets built and ran the demo, passed 105/105 tests and passed warning-denying checks. The default warning check and repository formatting check also passed.
- On Moon/moonrun 0.1.20261126 for Windows, a CLI usage error exits with code 2 on all three targets. The wasm-gc toolchain sends the application's `eprintln` usage line to stdout. This reproduced in both the converter and the existing scoreboard via `moon run`, and in the converter under direct `moonrun`. Native and plain wasm send it to stderr.

## v0.1.0

| Commits | Delivered |
| --- | --- |
| `fe15f55`, `f98d43d`, `71f656b`, `120584e` | Established the MoonBit project, Apache-2.0 license and three-target CI. Verified the moonpug callback and froze SPEC v1.1. |
| `6527ee3`, `4e91931` | Added original multilingual PO/MO fixtures, three GNU layouts and a review of upstream translation provenance. |
| `ce5198f`, `8c8f2e4`, `649b203` | Implemented revision 0.0 parsing, descriptor and terminator checks, key ordering, strict encoding validation, metadata and binary-search lookups. |
| `55f8b8b`, `348b79a`, `8ca8ff0` | Added the GNU plural lexer, bounded parser and unsigned short-circuit evaluator with four locale sample suites. |
| `816bdd7`, `029afe5` | Connected contextual and plural lookups to Catalog, preserved empty translations and exercised the SPEC error contracts. |
| `355a15e`, `b2014f1` | Isolated file loading and added fixed and switchable moonpug translators. |
| `828bdc5`, `f0b5413`, `ffbe6ec` | Added the Python oracle, cross-target byte comparison, boundary checks and external-catalog verification. |
| `86c1c58`, `8bd37f1`, `a6ba3ef` | Added six-step PowerShell and Bash judging demos, API and defense notes, and clean-clone acceptance. The tagged release passed 70 tests per target and 792 query rows. [Release acceptance](docs/acceptance-v0.1.0.md) |
