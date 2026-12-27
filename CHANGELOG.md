# Changelog

## 0.1.4 - 2026-12-27

- Trim the documentation shipped with the root module. Runtime behavior and public APIs are unchanged.
- Run the five moonpug callback tests in the adapter package on all four CI targets.
- Retire past benchmark runs, judging materials and the standalone API snapshot comparison script. The [0.1.3 benchmark archive](https://github.com/LP-XXX/moonmo/tree/af3c23b03e64e73e7b486ca86a80159749146e98/bench) preserves the historical data.

## 0.1.3 - 2026-12-27

- Keep `Catalog` abstract for moonc 1.0.0-rc3. Strict UTF-8 decoding still reports the byte offset of invalid input without relying on the visibility of a core error constructor.
- Check every unfolded `Content-Type` header. A non-UTF-8 declaration now fails even when a later header declares UTF-8.
- Document the registry and workspace setup, default plural rule and missing-slot errors in both READMEs. The root module is the only release artifact. The file and moonpug adapters and 35 generated plural-rule sample tests stay in the repository.
- Check the compiler version, run `moon check --deny-warn` and build the native target in CI.

## 0.1.2 - 2026-12-12

- Updated the bilingual installation guides and fixed links to files outside the root archive. The file loader and moonpug adapter remain local workspace modules.

## 0.1.1

- Published the [root module](https://mooncakes.io/docs/LP-XXX/moonmo@0.1.1) after the project rename from LP-XXX/moongettext.

## Changes between 0.1.0 and 0.1.2

- Expanded the corpus to 36 PO files across 29 languages, with three GNU MO layouts, 17,612 Python reference rows and 34 strict policy checks per target. Added seeded random catalogs, mutation checks and deterministic property tests. See [differential checks](docs/oracle-diff.md).
- Added Node.js 24 support, GNU runtime comparisons, interoperability tests and a [standalone consumer check](docs/consumer-verification.md). Documented dependency and translation sources in [third-party notices](THIRD_PARTY_NOTICES.md).
- Cached the singular translation selected from plural entries. Added a 100,000-message benchmark for native, wasm and wasm-gc.
- Added the native lookup command, Wasm demo, multilingual checklist, scoreboard and duration converter. Published an English README, [tutorial](docs/tutorial.md), [API reference](docs/api.md) and [contribution guide](CONTRIBUTING.md).

The [earlier changelog](https://github.com/LP-XXX/moonmo/blob/af3c23b03e64e73e7b486ca86a80159749146e98/CHANGELOG.md) records individual development rounds and measurements.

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
| `86c1c58`, `8bd37f1`, `a6ba3ef` | Added six-step PowerShell and Bash judging demos, API and defense notes, and clean-clone acceptance. The tagged release passed 70 tests per target and 792 query rows. |
