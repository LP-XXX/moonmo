# moonmo

[中文](README.md)

moonmo reads GNU gettext `.mo` files in MoonBit apps and looks up translations by message, context and count.

## Features

- Load little- or big-endian MO 0.0 catalogs from `Bytes` with UTF-8 support.
- Translate the same word, such as `Open`, differently in a menu and a status bar.
- Select plural forms using the catalog’s `Plural-Forms` rule.
- Fall back to the source text or check whether a translation exists.

The core is pure MoonBit and has no external dependencies. Python is only used for testing and verification.

## Installation

Run `moon add LP-XXX/moonmo` in an existing project, or start a new app with these commands.

```sh
moon new myapp
cd myapp
moon add LP-XXX/moonmo
```

Replace the contents of `cmd/main/moon.pkg` with the following.

```moonbit
import {
  "LP-XXX/moonmo",
}

pkgtype(kind: "executable")
```

## Minimal example

An empty catalog lets you try the fallback behavior without a `.mo` file.
Replace the contents of `cmd/main/main.mbt` with this code.

```moonbit
fn main {
  let cat = @moonmo.Catalog::empty()
  println(cat.gettext("Open"))
  for n in [1UL, 2UL] {
    let unit = cat.ngettext("file", "files", n)
    println("\{n} \{unit}")
  }
}
```

Run the app from `myapp`.

```sh
moon run --target wasm-gc cmd/main
```

Output

```text
Open
1 file
2 files
```

Once you have a `.mo` file, read it into `Bytes` and load it with `@moonmo.Catalog::from_bytes(bytes)`. The lookups stay the same.

## Examples

Run `moon run --target wasm-gc examples/demo` from the repository root to see two French translations of `Open`, or browse the [other examples](https://github.com/LP-XXX/moonmo/tree/main/examples).

## API at a glance

[Tutorial](https://github.com/LP-XXX/moonmo/blob/main/docs/tutorial.md) · [Full API reference](https://github.com/LP-XXX/moonmo/blob/main/docs/api.md) (both in Chinese)

| Method | Purpose |
| --- | --- |
| `Catalog::from_bytes` / `Catalog::empty` | Load a catalog or create an empty one |
| `gettext` / `pgettext` | Look up a message, optionally by context |
| `ngettext` / `npgettext` | Choose a plural form by `UInt64` count, optionally by context |
| `try_gettext` / `try_pgettext` | Distinguish a missing message (`None`) from an empty translation (`Some("")`) |
| `try_ngettext_checked` / `try_npgettext_checked` | Look up a plural translation and raise on rule errors or missing forms |
| `metadata()` / `plural_rule()` | Inspect the catalog header and plural rule |

## Development

With `moonc 1.0.0-rc3` or later, run `moon test --target native` from the repository root.
[CI](https://github.com/LP-XXX/moonmo/actions/workflows/ci.yml) covers native, wasm, wasm-gc and js.

Run `moon bench --target native --release examples/todo` from the repository root to time loading the French catalog from memory and looking up a hit with `gettext("Checklist")` separately.

## License

[Apache-2.0](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)
