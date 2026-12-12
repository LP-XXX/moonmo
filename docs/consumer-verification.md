# Standalone consumer verification outside the publisher workspace

> **R6 integrity statement.** This document records an **official standalone
> consumer verification outside the publisher workspace (the consumer is not a
> member of the publisher `moon.work`; its local sources are resolved through a
> temporary `moon.work` that the consumer creates for itself). It is not
> external third-party adoption.**
> 官方仓外独立消费者验证（非发布者 `moon.work` 成员；本地源码通过消费者自建临时
> `moon.work` 解析），非外部第三方采用。

The verification exists so that a reader can tell, from machine-checked output
alone, whether `LP-XXX/moonmo` together with its `fs` and `adapters/moonpug`
submodules can be consumed from outside the publisher repository, using only
the frozen public API, and whether the three states a localized program has to
keep apart stay distinguishable: a real translation, an explicit empty
translation, and a fallback to the source text.

## 1. Goal, workspace boundary and one-command rerun

The consumer module lives at [../examples/consumer_check/main.mbt](https://github.com/LP-XXX/moonmo/blob/93554fdd0e908d71b395b144a73e55a681011305/examples/consumer_check/main.mbt)
(three files: `moon.mod`, `moon.pkg`, `main.mbt`), committed in this checkout
but **not** listed in the publisher `moon.work`, and with no `moon.work` of its
own in Git. A single command reproduces the whole verification:

```console
python -B scripts/verify_consumer.py
```

What that command does, in order (the implementation is
[../scripts/verify_consumer.py](https://github.com/LP-XXX/moonmo/blob/93554fdd0e908d71b395b144a73e55a681011305/scripts/verify_consumer.py)):

1. Creates a temporary directory outside the repository and refuses to run if
   the temporary directory or `--evidence-dir` resolves inside the checkout.
2. Requires a **clean** checkout: every input is read from `git archive` of the
   captured candidate SHA, so an uncommitted working tree would not be the
   content the recorded SHA names. A dirty checkout exits 2 with an explanation
   before anything is built.
3. Exports the **Git-tracked** content of that SHA only (the full SHA captured at
   start-up is passed to `git archive`, never the symbolic `HEAD`; the archive's
   `pax_global_header` commit identifier is checked against it, and a later
   `HEAD` re-read only reports that a concurrent commit happened). The export is
   filtered to the root module, `mo/`, `plural/`, `fs/`, `adapters/moonpug/`,
   `fixtures/` and `examples/consumer_check/` and lands in `<tmp>/moonmo-dep` and
   `<tmp>/archive`. Neither the publisher `moon.work` nor anything untracked,
   ignored or built is exported.
4. Copies the three consumer files from that archive export into
   `<tmp>/consumer_check`, writes the consumer's own temporary `moon.work`
   there, and stages five committed `.mo` fixtures from the same export into
   `<tmp>/consumer_check/locales`.
5. Asserts the dependency graph by structure with `moon tree --json`: the three
   direct local edges (`LP-XXX/moonmo`, `LP-XXX/moonmo/fs`,
   `LP-XXX/moonmo/adapters/moonpug`) must have `source.kind == "local"` and
   resolve to exactly `<tmp>/moonmo-dep`, `<tmp>/moonmo-dep/fs` and
   `<tmp>/moonmo-dep/adapters/moonpug` — never to this checkout — and the
   registry edges must stay registry edges.
6. Runs `moon fmt --check .`, then every compiling step with the same single
   alert exemption — `moon check --deny-warn --warn-list=-alert_visibility
   --target native .`, `moon build --warn-list=-alert_visibility --target native
   .`, and each `moon run --warn-list=-alert_visibility --target <t> .` — scoped
   to the consumer package, then the fixed invocations described in section 3.
   Exempting the alert at *compile* time is what keeps the case `stderr`
   byte-empty: on toolchains that emit `alert_visibility` for the pattern match
   on the core `Malformed` enum in `mo/utf8.mbt` (a dependency this verification
   cannot change), an unflagged `moon run` would write that warning into the
   captured `stderr` of scenarios 1-3. Every other warning is still escalated to
   an error under `--deny-warn`, and the probe in step 8 proves it.
7. Compares every `stdout` byte stream character for character after
   normalising CRLF to LF. `stderr` is checked per case: scenarios 5a and 5b
   must equal one complete fixed diagnostic line (caller path and inner variant
   included), scenario 4 must be a single `IoError` line whose category and
   caller path are exact while the system `detail` text follows the platform,
   and scenarios 1-3 must be byte-empty. A report with a different path suffix
   or a different `actual_len` is rejected.
8. Runs negative-control probes: mutated `stderr` reports must be rejected; a
   case whose expected `stdout` is deliberately mutated must fail *and* still
   archive its `meta.json` and case record; a real non-zero exit (an extra
   `--bogus` makes the case process exit 2) must also leave its `meta.json`,
   case record, command record and raw streams behind; and every invalid
   invocation — empty value, repeated option, both modes at once, unknown
   option, trailing option without a value, and an option in the value position
   (`--locale --bogus`, `--file --bogus`, `--file --locale`) — must exit 2 with
   a reason on `stderr` and nothing on `stdout`. It also injects an unrelated
   `unused_value` warning into the staged package and requires the same
   `--deny-warn` command line to fail, so the single exempted alert category
   cannot turn into a general pass.
9. Re-reads `git status --porcelain` plus a fixed list of ignored paths
   (`interop/.mooncakes`, `examples/consumer_check/_build`,
   `examples/consumer_check/.mooncakes`,
   `examples/consumer_check/pkg.generated.mbti`) and fails if anything changed.

`workspace_member: true` in that JSON describes the **consumer's own temporary
workspace**; the publisher `moon.work` stays byte-identical to the baseline and
never lists the consumer. The script never looks for `msgfmt`, and it consumes
only fixtures that are already committed.

## 2. Three boundaries, kept apart

### (a) Root package archive (measured here)

The root `.moonignore` starts from `/*` and lets through the root module
sources, `mo/`, `plural/`, the top-level notice and licence files and `!/docs/`
(while excluding `pkg.generated.mbti`, `/docs/perf-round7.md` and
`/docs/perf-round7-q4.md`). `moon package --list` therefore shows that the root
archive contains **no** `fs/`, `adapters/moonpug/`, `examples/`, `scripts/` or
`fixtures/`, so a reader of the published root archive alone cannot rebuild
this consumer: [../examples/consumer_check/main.mbt](https://github.com/LP-XXX/moonmo/blob/93554fdd0e908d71b395b144a73e55a681011305/examples/consumer_check/main.mbt),
[../scripts/verify_consumer.py](https://github.com/LP-XXX/moonmo/blob/93554fdd0e908d71b395b144a73e55a681011305/scripts/verify_consumer.py), `fixtures/` and
both adapter submodules come from a Git checkout.

This document itself is new in the candidate commit and reaches the archive
through `!/docs/` in [../.moonignore](https://github.com/LP-XXX/moonmo/blob/93554fdd0e908d71b395b144a73e55a681011305/.moonignore). It is **not** claimed to
be part of any previously published version; it appears in a root package built
from this candidate commit onwards.

### (b) Registry installability of the two adapter submodules (not measured here)

`moon package --list` describes the root archive only. It says nothing about
whether `LP-XXX/moonmo/fs` and `LP-XXX/moonmo/adapters/moonpug` are separately
installable from the mooncakes registry, and **T8 does not verify that online
property**: this verification exercises local sources for all three modules.
An up-to-date registry statement would need a per-module registry query log that
distinguishes a definite "not found" from a network failure and from a stale
index.

Historical record, quoted with its own module, date and source: the T3 clean-room
walkthrough (`stranger_walkthrough.md`, 2026-12-09, baseline `7c90521`) observed
`moon add LP-XXX/moonmo/fs` returning `Module 'LP-XXX/moonmo/fs' not found in
registry`. That walkthrough did not probe `LP-XXX/moonmo/adapters/moonpug`.

### (c) Third-party dependency source and cache (measured here)

`moon tree --json` reports `moonbitstack/moonpug@0.2.1` (direct edge) and
`moonbitlang/x@0.5.7` (transitive, pulled in by `LP-XXX/moonmo/fs`) with
`source.kind = "registry"` and `workspace_member: false`. In this run both were
resolved from the machine's global Moon cache (`Using cached ...` on stderr).
This evidence therefore does **not** support a cold-cache, fully offline or
remote-download claim; an isolated cold-cache run is a separate task. The
verification also does not cover browsers, further language tags or
production-grade permission-error classification.

## 3. Five contract scenarios

Every row below is a fixed invocation with a fixed exit code; the numbers are
inputs, never tunables. An invocation that is not one of the two fixed forms —
an empty value, a repeated option, both modes at once, an unknown option — exits
2 with a reason and the usage line on `stderr` and writes nothing to `stdout`.
The R6 tag of this document applies to this table as
well: **official standalone consumer verification outside the publisher
workspace, not external third-party adoption.**

| # | Input | Fixture | Exit | `stderr` | How the three states stay apart |
| --- | --- | --- | :-: | --- | --- |
| 1 | `--locale-dir locales --locale fr` | `fixtures/mo/fr_le.mo` as `locales/fr.mo` | 0 | byte-empty | Real French translation: `Ready` renders `Lanterne prête 🏮`, `menu/Open` `Ouvrir la carte`, `status/Open` `Carte ouverte`, and the plural selects French forms `lanterne` (n=0, n=1) / `lanternes` (n=2), which differs from the English `lamps` a fallback would produce. `blank` and `Untranslated` stay source text. |
| 2 | `--locale-dir locales --locale zh_CN` | `fixtures/mo/zh_le.mo` as `locales/zh.mo`, with `locales/zh_CN.mo` asserted absent beforehand | 0 | byte-empty | Real Chinese translation reached through the base language: `灯笼就绪 🏮`, `打开地图`, `地图已打开`, one plural form `盏灯笼` for n=0,1,2. The header line reports `resolved=zh source=regional-fallback`, so the fallback is stated rather than silent. |
| 3 | `--file locales/explicit_empty.mo --locale explicit-empty` | `fixtures/malformed/explicit_empty_le.mo` | 0 | byte-empty | Explicit empty translation kept: `try_gettext("blank") = Some([])` and `gettext("blank") = []` (never `[blank]`), `try_ngettext_checked("lamp",1) = Some([])` and `ngettext(lamp,lamps,1) = []`, while `Untranslated` is `None` / `[Untranslated]`. The HTML keeps `<span data-k="blank"></span>` and `<span data-k="plural1"></span>` empty against `<span data-k="plural0">first</span>` and `<span data-k="plural2">third</span>`. |
| 4 | `--file locales/missing.mo --locale missing-file` | none; `locales/missing.mo` asserted absent | 0 | one line starting `consumer_check: error=FsLoadError::IoError path=locales/missing.mo detail=`; no `CatalogError` | Source-text fallback from `@moonmo.Catalog::empty()`: `Ready`, `Open`, `Open`, plural `lamps`/`lamp`/`lamps`, `blank`, `Untranslated`; the header reports `source=fallback-empty reason=io-error`. |
| 5a | `--file locales/short_header.mo --locale bad-truncated` | `fixtures/malformed/short_header.mo` | 0 | exactly `consumer_check: error=FsLoadError::CatalogError path=locales/short_header.mo detail=Mo(TruncatedHeader(actual_len=27))` | Same source-text rendering as case 4 with `reason=catalog-error`; the program falls back instead of panicking. |
| 5b | `--file locales/charset_gbk.mo --locale bad-charset` | `fixtures/malformed/charset_gbk.mo` | 0 | exactly `consumer_check: error=FsLoadError::CatalogError path=locales/charset_gbk.mo detail=Mo(UnsupportedCharset(declared="GBK"))` | Same source-text rendering as case 4 with `reason=catalog-error`; the program falls back instead of panicking. |

Rendering covers both surfaces: the CLI lines call the infallible public API
itself — `catalog.gettext`, `catalog.pgettext` for both contexts, and
`catalog.ngettext` for n=0,1,2 — and, directly beside each, the matching checked
query (`try_gettext`, `try_pgettext`, `try_ngettext_checked`), so neither family
can stand in for the other. One `html ` line is a real `@pug.html` compilation
through `@adapter.make_translator` rendered with `{% trans %}` blocks that carry
`menu/Open`, `status/Open`, three plural nodes, `blank` and `Untranslated`.
`Some("")` is never printed with the default `Show` form, which would collapse it
into `Some()`; the checked queries print `None` or `Some([text])`, and the
infallible ones print `[text]`.

The five scenarios share one deliberate demo policy in directory mode: try the
exact tag, then the base language, and rewrite an I/O miss into a regional
fallback. The public `FsLoadError::IoError` means "the read failed", not "the
file does not exist", so that policy is only sound for a caller that already
knows the exact-tag file is missing — which case 2 asserts before it runs. A
catalog error is never retried against a second candidate.

`native` runs all six cases; `wasm-gc` is optional (`--wasm-gc`) and, when
enabled, re-runs cases 1-3 and requires their `stdout` to equal `native`
character for character **after normalising CRLF to LF**. Every case prints 17
lines: the Windows `native` build ends each one with CRLF while `moonrun` emits
LF, so the raw byte hashes differ by exactly those 17 line endings although the
normalised text is identical. In the archived run all six `native` cases passed
and cases 1-3 passed again on `wasm-gc` under that comparison. A Wasm run's
`stderr` is not split from the runtime's own stream in general, so the `stderr`
separation assertions are made on `native` only.

## 4. Real integration friction

1. **Distribution and packaging boundary.** The root archive excludes `fs/`,
   `adapters/moonpug/`, `scripts/` and `fixtures/`, and the two adapter
   submodules are separate modules. A consumer therefore needs a checkout (or a
   workspace) rather than the published archive alone. Relatedly, a module
   directory placed inside this checkout but outside `moon.work` is resolved by
   `moon` against the registry for the sibling submodules and fails with
   `module was not found in the registry`; the consumer must bring its own
   workspace, which is exactly what the script builds.
2. **Documentation can mitigate.** The `moon.mod` `import` block only accepts
   versioned dependencies, so resolving local sources requires a workspace and
   the documented shape of that temporary `moon.work`. The `fs` API also needs
   its `IoError` semantics stated plainly: it covers any read failure, which is
   why this consumer's regional fallback is a demo policy and not a general
   locale negotiator.
3. **SPEC v1.1 defects.** None found in this run: `Catalog::empty()` behaves as
   specified for an empty directory, an explicit empty translation stays empty,
   and both malformed catalogs surface as typed errors rather than panics.

## 5. Audit discipline

Every relative link above is written relative to `docs/` and points only at
files that Git tracks. The only commit identifier quoted in this document is the
already reachable baseline `2809745f90563dab8935876271026ce9736e2e9f`; the
candidate commit's own SHA and its CI run identifier belong to the signed
archive, not to a document inside the change.
