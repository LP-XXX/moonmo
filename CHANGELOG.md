# Changelog

## 0.1.6 - 2026-12-28

- Recognize MIME comments around charset parameters and a leading BOM in the metadata header while preserving the original header.
- Accept either order of the two Plural-Forms assignments and keep rejecting duplicate or extra fields.
- Reject paths containing NUL in the workspace file adapter. Report checked plural errors and keep HTML on one line in the standalone consumer.
- Fix the Show examples for rc3 and add an API reference, a tutorial and two native catalog benchmarks in the repository.

## 0.1.5 - 2026-12-27

- Shorten both quick starts and remove obsolete guides and benchmark tools.
- Ship a small catalog smoke test and keep the full test suite in the repository. The public API and runtime are unchanged.

## 0.1.4 - 2026-12-27

- Reduce the documentation shipped with the root module and run the moonpug callback tests on all four targets.

## 0.1.3 - 2026-12-27

- Keep `Catalog` abstract on moonc 1.0.0-rc3 and reject conflicting non-UTF-8 declarations across all `Content-Type` headers.

## 0.1.2 - 2026-12-12

- Update both installation guides and fix links for registry users.

## 0.1.1

- Publish the root module under `LP-XXX/moonmo` after renaming it from `LP-XXX/moongettext`.

## 0.1.0

- Add MO parsing, contextual and plural lookups, file loading and moonpug integration.
