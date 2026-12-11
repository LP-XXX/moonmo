# Native plain-lookup profile at `d0a9da94a4a656815c2741c4781872bb4ffd05ac` (T5FIX2 round)

Measurement-only profile of the frozen `native / simple / query_plain` cell.
No production file changed: `bench/inputs.py`, `bench/PROTOCOL.md`,
`bench/runner.py`, `bench/queries.json` and the fixtures stay byte-identical.

Toolchain: **Windows moon 0.1.20261126 (ccd306a 2026-11-26)**, moonc `v1.0.0-rc1+3c0520448`,
Python 3.13.5, Node v24.15.0, Core i9-13980HX, balanced power plan `381b4222-f694-41f0-9685-ff5bb260df2e`.
Host-specific numbers; they must not be transferred to the Linux CI toolchain
(`moon 0.1.20261207`).

**Provenance of the timing numbers.** The W2 baseline, the W4 AB/BA pairs and the
W5 guardrail below are the **frozen T5FIX measurements** (`T5FIX/02_*`, `T5FIX/03_microbench_*`,
`T5FIX/05_*`). T5FIX2 did not re-run any timing: it re-ran the gate suite and the
script acceptance probes only. Those windows ran on a host with an external game
client at 150–194 % CPU (process CPU, so above one logical CPU); the per-window
load snapshots are archived in `T5FIX/02_current_sha_bench*.log`,
`T5FIX/03_microbench_summary.json` and `T5FIX/05_wasm_guardrail_benchmark.log`.
The absolute values therefore describe this host in those windows, not a quiet
machine, and no claim is made that the external load cancels between windows.

## 1. Entry point, protocol and output ownership

`profile_native.py` (this directory) launches one fresh worker per observation:

```
bench/_build/native/release/build/LP-XXX/moonmo/bench/driver/driver.exe \
    time moonmo query_plain <repo>/fixtures/mo/fr_le.mo <repo>/bench/queries.json 8246915
```

* the worker performs the frozen warm-up and times exactly one batch;
* a process is rejected on a non-zero exit, a `batch_ops` mismatch, or a
  checksum mismatch (the expected checksum is derived from the frozen per-key
  UTF-16 lengths: `(batch_ops/5) * 80`);
* `--batch-ops` must be a positive multiple of the frozen five-query cycle;
* `<label>_raw.jsonl` and `<label>_summary.json` are both **claimed atomically with
  `O_CREAT | O_EXCL` before the first worker starts**. A second process pointed at
  the same directory and label fails immediately and cannot truncate the first
  run's files; an existing run is never overwritten. If a worker fails midway, the
  raw file keeps every completed row and the summary records
  `{"status": "failed", "rows_written": N, "error": …}` instead of statistics;
* the three acceptance probes (serial repeat, concurrent same-label start, mid-run
  failure) are archived as `T5FIX2/03_profile_guard_probes.log` with their own
  stdout/stderr streams and SHA-256 values.

Inputs (hash-checked per row): `fixtures/mo/fr_le.mo` = 507 B,
`80848374c09801e73c18d3697a0c67b73ffaf0954db14c033fe9703c2139c0ad`;
`bench/queries.json` =
`ae26f3fe083901b129e2caf06e3af151e0b2bbd03ffaf023037f5c88d350d3a4`.

Worker binary (single artefact for C inspection, sampling and timing):

| field | value |
| --- | --- |
| path | `…/T5FIX/work/base_repo/bench/_build/native/release/build/LP-XXX/moonmo/bench/driver/driver.exe` |
| bytes | 1 969 664 |
| SHA-256 | `78d1ca32528b054ed871cf79702c67fc185a5c36564bcbaf6535ad457dac5513` |

The build required one working-copy-only driver patch: `bench/driver/main.mbt:98`
`rest.to_array()` → `rest.to_owned()`, because this toolchain reports a
deprecated-call warning that would otherwise trip the T5 stop rule.

## 2. Baseline: two 20-process runs (one recorded confirmation)

The first run's `load_after` snapshot showed an external burst (a game client at
157.8 % CPU). Per the frozen rule the run was kept and exactly one confirmation
run was recorded; both are reported.

| statistic | run 1 (18:11) | confirmation (18:14) |
| --- | ---: | ---: |
| n | 20 | 20 |
| min | 21.475170 | 21.471326 |
| P25 | 22.127323 | 22.502542 |
| median | **22.497964** | **23.304284** |
| P75 | 23.155726 | 23.620348 |
| IQR | 1.028403 | 1.117806 |
| P90 | 23.576556 | 24.337367 |
| P95 | 24.142989 | 24.541107 |
| max | 24.167583 | 28.030627 |
| mean | 22.691974 | 23.307697 |
| stdev (ddof=1) | 0.744557 | 1.358850 |
| CV (%) | 3.281145 | 5.830046 |
| MAD | 0.570438 | 0.552079 |

Quantiles use linear interpolation (R-7). Both runs were taken while the
external burst was active, so neither is a quiet-machine baseline; the
confirmation is the slower of the two.

For contrast only (T5 round, same host): median `22.756358 ns/op`, CV `4.862 %`,
computed from `T5/02_current_sha_bench_*` — not used as this round's evidence.

## 3. Source and generated-code facts

`catalog.mbt` at the measured SHA: load-time decode (85–121), `find` (124–141),
`is_ascii` (144–151), `compare_key_ascii` (154–165), `find_ascii` (168–184),
`try_gettext` (189–200) dispatching on `is_ascii`, `gettext` (205–207).

Generated C for this build: `driver.c` 16029442 bytes,
337949 lines, SHA-256 `280dc064d66cb06f2fa006a420674e847713895779753a2484dc5513af1f4fa0`.

| symbol fragment | `driver.c` lines | lines |
| --- | --- | --- |
| `…_2dXXX6moonmo7Catalog12try__gettext` | 248994–249058 | 65 |
| `…_2dXXX6moonmo7Catalog7gettext` | 248975–248992 | 18 |
| `…_2dXXX6moonmo7Catalog11find__ascii` | 249060–249126 | 67 |
| `…_2dXXX6moonmo7Catalog4find` | 249188–249268 | 81 |
| `…_2dXXX6moonmo9is__ascii` | 249165–249186 | 22 |
| `…_2dXXX6moonmo19compare__key__ascii` | 249128–249163 | 36 |

`try__gettext` contains a call to `is__ascii` before dispatching to
`find__ascii`/`find`, and `is__ascii` is a separate function in the generated C.
**Whether the C compiler inlines that call in the machine code was not
measured**; only the function and its call sites are established here. The same
dump shows the `Translation?` option box being matched and released; it is
recorded as an observation only and is **not** quantified.

## 4. Sampling policy

`wpr` and `xperf` exist on this host, but no sampling share is published: the
measured intervals are far below what event-based sampling can attribute to a
22.8 ns operation, and the release binary carries no symbol path, so a captured
trace could not be resolved to catalog-level frames. `xperf -a stats` is not a
valid action in this toolkit and is not used. **No CPU-time figure is claimed in
this document**: an earlier per-process and total worker-CPU estimate had no
CPU-time evidence and has been removed. Attribution therefore relies on the
isolated AB/BA comparison.

## 5. Isolated AB/BA mechanism comparison

Arms: `scan` = replica of `catalog.mbt:144-151` over the frozen five-key cycle;
`flag` = the same loop reading a precomputed `Bool`. 10 pairs, alternating AB/BA
(5 + 5), 20 fresh processes, 8 246 915 ops per batch, identical checksums.
Sources, driver, definition and raw data are archived in
`T5FIX/03_microbench_archive/`.

| arm | median ns/op | IQR | CV (%) |
| --- | ---: | ---: | ---: |
| `scan` | 7.449846 | 0.521853 | 4.675 |
| `flag` | 2.028504 | 0.168918 | 4.481 |

Paired saving `scan − flag` (unrounded): median **5.546632 ns/op**,
IQR 0.479391, min 5.073121, max 6.062437,
signs **10 / 0 / 0**.

Relative to the two baselines this is a **mechanism opportunity estimate** of
24.65 % (run 1) and 23.80 % (confirmation). It is not a statistical or physical
upper bound on a real whole-path gain: the replica may be inlined differently in
the library build, the comparison does not include the search itself or the
load-time cost of any precomputed flag, and the two ratios share one microbench
numerator measured in a single load window.

## 6. Guardrail baseline

`scripts/benchmark.py --target native --target wasm --target wasm-gc --runs 5`
(100 000-message catalog, unrelated to the 507 B fixture), ns/op medians. The
targets are `native`, `wasm` (the plain wasm backend) and `wasm-gc`; "plain" is
not a separate target.

| backend | ordinary | plural | missing | build ms | peak MiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| native | 845.688 | 1067.964 | 174.919 | 108.483 | 43.301 |
| wasm | 2201.714 | 2204.798 | 442.405 | 324.420 | 16.848 |
| wasm-gc | 1762.505 | 1735.807 | 206.621 | 177.406 | 16.844 |

Five descriptive rounds per backend cannot separate a 3 % regression; the
retraction threshold for that needs its own pre-registered noise criterion.

## 7. Semantics that the candidate change must preserve

* Missing key → `None` from the `try_*` API, and the convenience API falls back
  to the `msgid`.
* Explicit empty translation → hit, `Some("")`; never treated as a miss.
* The special key `msgid == ""` is the metadata header: `try_gettext("")` returns
  **`Some(raw_header)` when a header entry exists** (`SPEC.md:160`); `gettext("")`
  returns the raw header text. Business code should use `metadata()` instead.
* Context keys `msgctxt\u0004msgid` and their prefix semantics are unchanged.
* Non-ASCII queries must keep going through the byte-order `lexical_compare`
  path.

## 8. Reading the result, and what T6 must settle first

The only separable mechanism identified is the per-lookup ASCII classification
that precedes the binary search. Its isolated marginal cost is 5.546632 ns/op
with a perfect paired sign count, but the whole-path gain of removing it is
unproven.

Before any T6 implementation, two specification questions must be settled (this
document does not decide them):

1. **String domain.** Source and generated code show that an unpaired UTF-16
   surrogate currently reaches `find` via `is_ascii` → non-ASCII and is then
   passed to the UTF-8 encoder; the native path can panic on an invalid surrogate
   pair while the JS path substitutes U+FFFD. T6 must first freeze the domain
   (valid Unicode scalar sequences vs. arbitrary UTF-16 unit sequences) and the
   per-target behaviour for unpaired high/low surrogates, mixed surrogates and
   valid supplementary-plane characters — including whether a miss, a panic or a
   replacement wins, and how the convenience API falls back.
2. **Degradation path.** An "all keys ASCII" shortcut must preserve whichever
   behaviour is frozen above; a directory with no non-ASCII keys must not turn a
   native panic into a miss by accident.

Only after those contracts exist should the candidate change (precompute "all
keys are ASCII" at load time and skip the per-query classification when true) be
implemented and measured under the T6 protocol.
