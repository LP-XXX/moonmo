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
`plural/samples_test.mbt` via `scripts/plural_samples.py`.

## Development dependencies

The optional workspace modules use `moonbitlang/x@0.5.7` for file access and
`moonbitstack/moonpug@0.2.1` for templates. The interoperability tests use
`YanFangNie/moongettext@0.1.1` as a comparison library. All three declare
Apache-2.0 and are separate from the published core.

The [interoperability manifest](https://github.com/LP-XXX/moonmo/blob/main/interop/upstream/MANIFEST.json)
lists the source, license and checksum for each Sphinx, Spyder and Django
catalog used in CI. These catalogs stay outside the repository and package.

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
