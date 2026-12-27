# moonmo fixtures

All messages and translations here were written for moonmo and are licensed under [Apache-2.0](../LICENSE). The GNU catalogs identify this project as `moonmo 0.1.0`. Historical byte-level and mutation results use the catalog headers at their recorded commits.

## Plural rule sources

The initial eleven fixtures (`en`, `zh`, `fr`, `ru`, `pl`, `ar`, `cs`, `ja`, `ko`, `lt`, `sl`) use common gettext examples. Their original fixture records do not identify an upstream file for each formula. The tables below document the 25 additional rule sources. See [third-party notices](../THIRD_PARTY_NOTICES.md) for the upstream references and attribution.

The five initial PO files cover English, Chinese, French, Russian and Polish. Each contains a UTF-8 message with an emoji, two meanings of “Open”, plain and contextual plurals, and an untranslated key. GNU msgfmt omits that untranslated key from its MO output.

Six further PO fixtures (ar, cs, ja, ko, lt, sl) isolate plain and contextual plural entries. Each rule has 27 boundary samples covering every slot. Arabic translations label the six categories so a wrong index is visible.

Eight further PO files use the word “cat”, with a plain and an inventory entry. These cover six new languages and independent Russian and Polish catalogs. Each file gets 44 counts in all three layouts (570 rows per file including metadata, ordinary lookups and misses). The tests check all slots, including adjacent thresholds and 32-bit maximum. The Russian and Ukrainian three-slot rules agree on integer counts. Polish selects its first slot only for exactly one.

| PO stem | Header source | Slots |
| --- | --- | ---: |
| ru_variant | GNU gettext-tools 1.0 distribution, Russian gettext-runtime.mo | 3 |
| uk | Same distribution, Ukrainian gettext-tools.mo | 3 |
| pl_variant | Same distribution, Polish gettext-runtime.mo | 3 |
| ga | Same distribution, Irish libiconv.mo | 5 |
| cy, mt | Babel 2.16.0, babel.messages.plurals.PLURALS for Welsh and Maltese | 5, 4 |
| is, mk | Sphinx 8.2.3, Icelandic and Macedonian sphinx.mo | 2, 2 |

Eight book catalogs (ar_book, lt_book, lv, ro, cs_book, sk, sl_book, hr) use ordinary and inventory translations. The Arabic, Latvian, Romanian, Slovenian and Croatian headers come from Sphinx 8.2.3, locale/<language>/LC_MESSAGES/sphinx.mo. Lithuanian, Czech and Slovak use the integer rules from Babel 2.16.0, babel.messages.plurals.PLURALS. Each catalog exercises every slot over 44 counts in LE, BE and hashless layouts. The four book variants supplement existing languages. Latvian, Romanian, Slovak and Croatian are new.

Nine day catalogs query ordinary and contextual translations in all three layouts. Welsh keeps an independent four-slot rule with a dedicated slot for 8 and 11. Its five-slot cat fixture selects separate slots at 1, 2, 3 and 6. Turkish uses a single slot. The existing ga, mt, uk, ja and ko fixtures already exercise their day rules. [Welsh header in shared-mime-info 2.4](https://sources.debian.org/src/shared-mime-info/2.4-5/po/cy.po/) · [Turkish header in GNU sed 4.2.2](https://sources.debian.org/src/sed/4.2.2-4/po/tr.po/)

| Day fixture | Pinned Budgie PO header | Boundary coverage |
| --- | --- | --- |
| de, nl, fi | [de.po](https://github.com/BuddiesOfBudgie/budgie-desktop/blob/20e03f79b8f8ee9e7215b55dd4a397f3b4b3101a/po/de.po) · [nl.po](https://github.com/BuddiesOfBudgie/budgie-desktop/blob/20e03f79b8f8ee9e7215b55dd4a397f3b4b3101a/po/nl.po) · [fi.po](https://github.com/BuddiesOfBudgie/budgie-desktop/blob/20e03f79b8f8ee9e7215b55dd4a397f3b4b3101a/po/fi.po) | 44 counts, two slots |
| es, it, pt | [es.po](https://github.com/BuddiesOfBudgie/budgie-desktop/blob/20e03f79b8f8ee9e7215b55dd4a397f3b4b3101a/po/es.po) · [it.po](https://github.com/BuddiesOfBudgie/budgie-desktop/blob/20e03f79b8f8ee9e7215b55dd4a397f3b4b3101a/po/it.po) · [pt.po](https://github.com/BuddiesOfBudgie/budgie-desktop/blob/20e03f79b8f8ee9e7215b55dd4a397f3b4b3101a/po/pt.po) | 47 counts, three slots including nonzero multiples of a million. Portuguese groups zero with one. |
| br | [br.po](https://github.com/BuddiesOfBudgie/budgie-desktop/blob/20e03f79b8f8ee9e7215b55dd4a397f3b4b3101a/po/br.po) | 69 counts across five slots, including the 70s and 90s exclusions. At 999,999 / 1,000,000 / 1,000,001 the selected indices are 4 / 3 / 0. |

The numerical assertions check the index even when two slots have the same translation. The fixture unit vocabulary was checked against the long duration-day patterns. [Unicode CLDR 46.1 unit data](https://github.com/unicode-org/cldr-json/tree/46.1.0/cldr-json/cldr-units-full/main)

The 25 listed `Plural-Forms` values match the reference headers after joining PO continuation lines or formatting the Babel slot count and expression. In particular, `br_day` uses the Breton formula verbatim. The test messages and translations were written for moonmo.

`scripts/plural_samples.py` reads 35 of the 36 little-endian MO files (all except `zh`) and writes the rule values and sampled indices to `plural/samples_test.mbt`. Run `python -B scripts/plural_samples.py --check` to reproduce this comparison. The 0.1.3 root archive excludes that generated test and the fixtures. Run the full suite from a Git checkout.

## Regeneration

Regenerate from the repository root with `python scripts/build_fixtures.py` or pass `--msgfmt PATH`. The committed `mo/<locale>_{le,be,nohash}.mo` were compiled directly by **GNU gettext-tools 1.0**. LE and BE include GNU hash tables. The nohash variant is little-endian.

The two valid `malformed/explicit_empty_{le,be}.mo` files are deliberately built with Python's `struct.pack`. They retain the key `blank` with a zero-length translation and the key `lamp` with an empty middle plural slot. This distinguishes a binary hit on an empty string from the omitted PO key.

## Malformed catalogs (SPEC 4.2)

Run `python scripts/build_fixtures.py --synthetic-only` to reproduce the binary edge cases with the Python standard library. The tests embed the checked-in files directly and exercise `Catalog::from_bytes` and both checked plural queries on each target.

| Input group | Fixture stems |
| --- | --- |
| Short header and bad magic | `empty_file`, `short_header`, `bad_magic` |
| Unsupported revisions | `revision_0_1`, `revision_1_0`, `revision_1_1`, `revision_2_0` |
| Table and descriptor ranges | `count_overflow`, `translation_table_oob`, `hash_table_oob`, `original_end_at_eof`, `original_end_overflow` |
| Termination, order and duplicate keys | `missing_translation_nul`, `unsorted_keys`, `duplicate_keys`, `extra_original_nul` |
| Charset and UTF-8 validation | `charset_*`, `unspecified_nonascii`, `truncated_utf8` |
| Load-time plural errors | `zero_nplurals`, `missing_assignment`, `incomplete_expression`, `nested_65` |
| Query-time plural errors | `division_by_zero`, `modulo_by_zero`, `invalid_index`, `missing_form` |

## SPEC §6.1 coverage

| Dimension | Reproducible check |
| --- | --- |
| Byte order | The catalog tests and golden plan query the same GNU PO in LE, BE and hashless layouts. |
| Query type | `queries_test.mbt` checks four APIs, the same message in different contexts, and misses in both directions. |
| Plural language | `../plural/samples_test.mbt` checks 1,332 GNUTranslations indices across thirty-five PO rule headers. Parser and evaluator tests cover one-form rules, precedence, associativity and short-circuiting. |
| Missing and empty | GNU omits the empty PO entry. The synthetic fixtures retain an empty value and an empty middle slot. Tests check strict hits, source fallbacks and the raw header. |
| Encoding | Twenty-nine languages and the reader tests exercise Unicode, ASCII-only inputs, unsupported charsets and malformed UTF-8. `boundary_test.mbt` checks a catalog over 16 MiB with 4,096 messages, 1,024 emoji per plural slot and a folded CRLF header. |
| Invalid input and numeric boundaries | The malformed suite checks concrete error variants. The large catalog is queried at UInt64 maximum. The adapter suite checks both Int32 extremes and negative template fallback. |
| Targets | Run `moon test --target` with each of `native`, `wasm`, `wasm-gc`. The golden test checks every query value. The target comparison also compares the complete native and wasm-gc output files. |
