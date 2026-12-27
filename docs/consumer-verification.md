# Standalone consumer verification

From a clean Git checkout with a native C toolchain and Python, run

```sh
python -B scripts/verify_consumer.py
```

The [verifier](https://github.com/LP-XXX/moonmo/blob/main/scripts/verify_consumer.py) exports the current commit with `git archive` and stages the [consumer](https://github.com/LP-XXX/moonmo/blob/main/examples/consumer_check/main.mbt) in a temporary directory outside the checkout. It rejects a dirty checkout to keep the inputs reproducible.

The consumer has its own `moon.work`. The verifier checks with `moon tree --json` that the root module, `fs` and the moonpug adapter resolve to the exported sources. The dependencies `moonbitstack/moonpug` and `moonbitlang/x` resolve from the registry and may use a local cache. To test installation of the published root module, follow the [registry example](../README-en.md#install-from-the-registry).

The script checks formatting, treats compiler warnings as errors, builds the consumer and compares native output with the expected text and diagnostics. Negative controls check that altered output and an injected warning fail verification. Add `--wasm-gc` to compare cases 1–3 against native after normalizing line endings.

## Five scenarios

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
