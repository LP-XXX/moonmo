# Translation asset notices

The test messages and translations in moonmo's PO and MO fixtures were
written for this project and are licensed under [Apache-2.0](LICENSE).
The plural rules include verbatim upstream `Plural-Forms` header values.
The [fixture inventory](https://github.com/LP-XXX/moonmo/blob/main/fixtures/README.md)
maps the rules to their catalogs, including the original examples for
which no external source was recorded.

## Plural rule references

| Fixture stems | Reference and attribution |
| --- | --- |
| `ru_variant`, `uk`, `pl_variant`, `ga` | GNU gettext-runtime, gettext-tools and GNU libiconv catalogs in the [gettext 1.0 and libiconv 1.19 distribution](https://github.com/mlocati/gettext-iconv-windows/releases/tag/v1.0-v1.19) |
| `cy`, `mt`, `lt_book`, `cs_book`, `sk` | Babel Team, [Babel 2.16.0 plural table](https://github.com/python-babel/babel/blob/v2.16.0/babel/messages/plurals.py), [BSD-3-Clause](https://github.com/python-babel/babel/blob/v2.16.0/LICENSE) |
| `is`, `mk`, `ar_book`, `lv`, `ro`, `sl_book`, `hr` | Sphinx team, [Sphinx 8.2.3 locale catalogs](https://github.com/sphinx-doc/sphinx/tree/v8.2.3/sphinx/locale), [BSD-2-Clause](https://github.com/sphinx-doc/sphinx/blob/v8.2.3/LICENSE.rst) |
| `cy_day`, `tr_day` | [shared-mime-info 2.4 Welsh PO](https://sources.debian.org/src/shared-mime-info/2.4-5/po/cy.po/) and [GNU sed 4.2.2 Turkish PO](https://sources.debian.org/src/sed/4.2.2-4/po/tr.po/) |
| `de_day`, `nl_day`, `fi_day`, `es_day`, `it_day`, `pt_day`, `br_day` | Buddies of Budgie, [budgie-desktop PO headers](https://github.com/BuddiesOfBudgie/budgie-desktop/tree/20e03f79b8f8ee9e7215b55dd4a397f3b4b3101a/po). These headers refer to the package license. See [LICENSE](https://github.com/BuddiesOfBudgie/budgie-desktop/blob/20e03f79b8f8ee9e7215b55dd4a397f3b4b3101a/LICENSE) and the [Breton header](https://github.com/BuddiesOfBudgie/budgie-desktop/blob/20e03f79b8f8ee9e7215b55dd4a397f3b4b3101a/po/br.po#L1-L22) for the five-slot rule. |

The project uses these numeric rules as parser inputs. It does not import
the upstream message catalogs or their translations. Upstream notices apply
to the respective sources. The repository also records rule values in
`plural/samples_test.mbt` via `scripts/plural_samples.py`. Version 0.1.2
included this generated test in the root archive. The 0.1.3 packaging rules
exclude it as well as the PO and MO fixtures. The repository still runs the
full sample suite.

## MoonBit documentation review

On 2026-12-03 we reviewed the complete upstream license and the Chinese
introduction catalog at commit `e4a1be7ccb856ddae35d021ce61a6612730bba55`
of [moonbitlang/moonbit-docs](https://github.com/moonbitlang/moonbit-docs/tree/e4a1be7ccb856ddae35d021ce61a6612730bba55).

- The upstream license reserves copyright on prose added before July 4,
  2024. Prose added on or after that date is licensed under CC BY-SA 4.0.
  Apache-2.0 covers code examples, snippets and website code.
  [Full upstream license](https://github.com/moonbitlang/moonbit-docs/blob/e4a1be7ccb856ddae35d021ce61a6612730bba55/LICENSE.md)
- The target PO credits International Digital Economy Academy, 2026. Its
  header refers to the MoonBit package license and contains placeholders
  for the translator and revision date. The October 2026 template
  creation date does not establish when each source passage was added.
  [Target PO header](https://github.com/moonbitlang/moonbit-docs/blob/e4a1be7ccb856ddae35d021ce61a6612730bba55/next/locales/zh_CN/LC_MESSAGES/language/introduction.po#L1-L19)

As recorded in [SPEC §6.3](SPEC.md), the reviewed evidence does not establish
redistribution rights for the entire translated catalog. The repository
therefore excludes this documentation catalog.

To check a local copy of the upstream PO with GNU `msgfmt`, Python 3 and
MoonBit installed, run the following from the moonmo repository.

```sh
python scripts/verify_external_mo.py --po /path/to/moonbit-docs/next/locales/zh_CN/LC_MESSAGES/language/introduction.po
```

The script compiles the PO in a temporary directory and compares every
compiled entry with Python's `GNUTranslations` using the local moonmo
reader and public Catalog lookups. It checks stored slots, contextual lookups
and sampled plural counts. Counts refer to compiled entries because msgfmt
omits untranslated and fuzzy entries by default. Use `--mo /path/to/catalog.mo`
to check a precompiled local file without msgfmt.

## Interoperability catalogs (external copies, not redistributed)

Separately from the MoonBit documentation catalog above, the interoperability
matrix uses seven real `.mo` catalogs from three upstream releases. They have
explicit permissive licenses, and the repository still keeps them outside the
repository and outside the published package. `interop/upstream/MANIFEST.json`
records source, release, license and SHA-256; the checked-in
`interop/upstream/SUMMARY.json` contains only the desensitized comparison
summary.

| Catalog | Upstream release | License | Bytes | SHA-256 |
| --- | --- | --- | ---: | --- |
| `sphinx/ja/LC_MESSAGES/sphinx.mo` | sphinx-8.2.3-py313h827c3e9_0.conda | BSD-2-Clause | 79,200 | `fc320e81ad699b800f37cd914e89b1679ca243b841f5195c71f5c9649e9fd43f` |
| `sphinx/fr/LC_MESSAGES/sphinx.mo` | sphinx-8.2.3-py313h827c3e9_0.conda | BSD-2-Clause | 97,642 | `91b3f7b3e6a764e08397c034f474e8c701c09b9c82d43d66fe615026a2b5d8f0` |
| `sphinx/pl/LC_MESSAGES/sphinx.mo` | sphinx-8.2.3-py313h827c3e9_0.conda | BSD-2-Clause | 27,555 | `a8fb5039f8da76ee334b9eb91b0885cbd0d80e5e1e4ff923addb1768a8e5dd1f` |
| `spyder/de/LC_MESSAGES/spyder.mo` | spyder-6.0.7-py313haa95532_1.conda | MIT | 184,400 | `e0881c7e90046fa2708b062af8c19ad4e438a163a5eee47dfae84e5a23644622` |
| `spyder/zh_CN/LC_MESSAGES/spyder.mo` | spyder-6.0.7-py313haa95532_1.conda | MIT | 184,329 | `1ac4528e47482c7f53c20d8ab37558c39dea8731823ba9eeaec5c12cae4e18d0` |
| `django/de/LC_MESSAGES/django.mo` | django-5.2.8-py3-none-any.whl | BSD-3-Clause | 29,046 | `8a82eaa6cc61030c6e75c7dcd28547cedb9c0a7736db88385bb9a11650b02ab1` |
| `django/ru/LC_MESSAGES/django.mo` | django-5.2.8-py3-none-any.whl | BSD-3-Clause | 38,784 | `d76f34242dc538154255a2bb044fe2aeedb1624018acdc49fb425838d47330b0` |

The license conclusion above for the MoonBit documentation catalog does not
apply to these seven files: those are BSD-2-Clause, MIT and BSD-3-Clause
upstream artifacts. They are nevertheless not committed and not packaged, and
the interoperability scripts accept their location as an external input.

## Module dependencies

Direct dependencies are declared in the tracked module and package manifests.
Each entry gives the basis for its license identification.

| Manifest | Direct dependencies | Purpose | License basis |
| --- | --- | --- | --- |
| `fs/moon.mod` | `LP-XXX/moonmo@0.1.1`, `moonbitlang/x@0.5.7` | filesystem helpers for the optional `fs` module | `moonbitlang/x` declares `license = "Apache-2.0"` in its `moon.mod` and carries an Apache-2.0 header in `fs/fs.mbt`; the package has no top-level `LICENSE` file, so none is cited |
| `adapters/moonpug/moon.mod` | `LP-XXX/moonmo@0.1.1`, `moonbitstack/moonpug@0.2.1` | moonpug adapter backend | `LICENSE` in the resolved package, Apache License 2.0 |
| `bench/moon.mod` | `LP-XXX/moonmo@0.1.1`, `YanFangNie/moongettext@0.1.1`, `moonbitlang/x@0.5.7`, `moonbitstack/moonpug@0.2.1` | benchmark workspace | same license basis as the entries above and below |
| `interop/moon.mod` and `interop/moon.mod.json` | `LP-XXX/moonmo@0.1.1`, `YanFangNie/moongettext@0.1.1`, `moonbitlang/x@0.5.7` (the two manifests agree; neither imports moonpug) | interoperability workspace | same license basis; `moongettext` carries a `LICENSE` with the Apache License 2.0 text |
| `examples/consumer_check/moon.mod` | `LP-XXX/moonmo@0.1.1`, `LP-XXX/moonmo/fs@0.1.1`, `LP-XXX/moonmo/adapters/moonpug@0.1.1`, `moonbitstack/moonpug@0.2.1` | standalone consumer check | same license basis |
| `examples/demo/moon.mod` | `LP-XXX/moonmo@0.1.1`, `LP-XXX/moonmo/adapters/moonpug@0.1.1`, `moonbitstack/moonpug@0.2.1` | demonstration application | same license basis |
| `examples/lookup/moon.mod` | `LP-XXX/moonmo/fs@0.1.1` | lookup example using the `fs` module | same license basis |
| `spikes/moonpug_check/moon.mod` | `moonbitstack/moonpug@0.2.1` | isolated moonpug spike; imports no moonmo module | `LICENSE` in the resolved moonpug package |

## Benchmark and interoperability comparison library

`YanFangNie/moongettext@0.1.1` is used as a comparison library by
`bench/moon.mod` and `interop/moon.mod` (and is mirrored in
`interop/moon.mod.json`). Its resolved package carries a `LICENSE` file with the
Apache License 2.0 text and declares `license = "Apache-2.0"`. It is not part
of the `moonmo` package, its source is not merged into the published module,
and the root archive contains no file from it.

## External tools and runtimes

These are development and test environments only. They are invoked as separate
programs (or loaded as host system libraries) and no code from them is copied
into the repository or the published package.

| Tool | How it is used | License basis | Distribution |
| --- | --- | --- | --- |
| GNU gettext tools (GNU gettext-tools 1.0, `msgfmt`) | `scripts/gnu_consumer_probe.py` runs the `msgfmt`, `gettext` and `ngettext` executables; `scripts/gnu_diff_smoke.py`, `scripts/verify_examples.py` and `interop/verify_interop.py` take the `msgfmt` path as an argument | GNU gettext-tools license; used strictly as an external black-box program | not distributed with the package |
| `libintl-8.dll` (Windows) and the host C library (Linux) | `scripts/gnu_diff_smoke.py` loads the installed `libintl-8.dll` through Python `ctypes` on Windows and uses the host C library on Linux | host system library terms | never copied or linked into the published artifacts |
| Python standard library (3.13.5) | oracle comparison, fixture generation and automation scripts | Python Software Foundation License | development environment only |
| Node.js 24.15.0 | `moon test --target js`, `moon build --target js` and the JavaScript example checks | upstream runtime license | development environment only |

## Babel 2.16.0 notice

```text
Copyright (c) 2013-2024 by the Babel Team, see AUTHORS for more information.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions
are met:

 1. Redistributions of source code must retain the above copyright
    notice, this list of conditions and the following disclaimer.
 2. Redistributions in binary form must reproduce the above copyright
    notice, this list of conditions and the following disclaimer in
    the documentation and/or other materials provided with the
    distribution.
 3. Neither the name of the copyright holder nor the names of its
    contributors may be used to endorse or promote products derived
    from this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS
"AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT
LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR
A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT
HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL,
SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT
LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE,
DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY
THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
(INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```

## Sphinx 8.2.3 notice

```text
License for Sphinx
==================

Unless otherwise indicated, all code in the Sphinx project is licenced under the
two clause BSD licence below.

Copyright (c) 2007-2025 by the Sphinx team (see AUTHORS file).
All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are
met:

* Redistributions of source code must retain the above copyright
  notice, this list of conditions and the following disclaimer.

* Redistributions in binary form must reproduce the above copyright
  notice, this list of conditions and the following disclaimer in the
  documentation and/or other materials provided with the distribution.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS
"AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT
LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR
A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT
HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL,
SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT
LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE,
DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY
THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
(INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```
