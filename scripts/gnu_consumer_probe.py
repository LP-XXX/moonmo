"""GNU and moonmo expectations used by gnu_diff_smoke.py."""

import struct

LOCALE = "de_DE.UTF-8"
LOCALE_DIR = "de"
HDR_UTF8 = (
    b"Project-Id-Version: t2a 1.0\n"
    b"Content-Type: text/plain; charset=UTF-8\n"
    b"Plural-Forms: nplurals=2; plural=(n != 1);\n"
)


def catalog(entries, header=HDR_UTF8, hash_size=0, hash_offset=0):
    """Write a little-endian MO with interleaved original and translation strings."""
    rows = [(b"", header), *entries]
    count = len(rows)
    base = 28 + 16 * count
    body = bytearray()
    layout = {"orig": [], "trans": [], "order": "little", "count": count}
    for original, translation in rows:
        for key, value in (("orig", original), ("trans", translation)):
            layout[key].append((len(value), base + len(body)))
            body.extend(value + b"\0")
    data = struct.pack("<7I", 0x950412DE, 0, count, 28, 28 + 8 * count,
                       hash_size, hash_offset)
    table = b"".join(struct.pack("<2I", *entry)
                     for entry in layout["orig"] + layout["trans"])
    return data + table + body + bytes(4 * hash_size), layout


def no_nul_catalog():
    data, layout = catalog([(b"ProbeKey", b"PROBE_TRANSLATED_OK")])
    length, offset = layout["trans"][1]
    end = offset + length
    return data[:end] + b"X" + data[end + 1:]


def payload_bytes(value):
    """A crafted payload is either raw bytes or (bytes, layout)."""
    return value[0] if isinstance(value, tuple) else value


def match_gnu(expect, result):
    kind = expect[0]
    if not result["supported"] or result["rc"] != 0 or result.get("timed_out"):
        return False
    if kind == "text":
        return result["text"] == expect[1].encode("utf-8")
    if kind == "category":
        if expect[1] == "no_error":
            return True
        raise ValueError(expect[1])
    return False


def normalize_pair(expect):
    """One expectation covers both sides; a pair states each side."""
    if isinstance(expect[0], tuple):
        return expect[0], expect[1]
    return expect, expect


def case_definitions():
    """B1 checks plural slot selection. B2-B8 check strict loader errors."""
    cases = []
    cases.append({
        "id": "B1",
        "payload": ("plural_ordinary", lambda: catalog(
            [(b"apple\x00apples", b"APPLE_ZERO\x00APPLE_ONE")],
            header=b"Project-Id-Version: t2a 1.0\n"
                   b"Content-Type: text/plain; charset=UTF-8\n"
                   b"Plural-Forms: nplurals=2; plural=(n == 1);\n")),
        "queries": [
            ("gettext", "apple"),
            ("ngettext", "apple", "apples", 1),
            ("ngettext", "apple", "apples", 2),
        ],
        "expect": [
            # GNU: msgstr[0]; moonmo: msgstr[plural(1)] == msgstr[1]
            (("text", "APPLE_ZERO"), ("text", "APPLE_ONE")),
            # both sides agree on the plural path
            ("text", "APPLE_ONE"),
            ("text", "APPLE_ZERO"),
        ],
    })

    cases.append({
        "id": "B2",
        "payload": ("latin1", lambda: catalog(
            [(b"Cafe", b"CAF\xe9")],
            header=b"Project-Id-Version: t2a 1.0\n"
                   b"Content-Type: text/plain; charset=ISO-8859-1\n"
                   b"Plural-Forms: nplurals=2; plural=(n != 1);\n")),
        "queries": [("gettext", "Cafe")],
        "expect": [
            (("text", "CAF\u00e9"),
             ("error", "Mo(UnsupportedCharset(")),
        ],
    })

    cases.append({
        "id": "B3",
        "payload": ("nocharset", lambda: catalog(
            [(b"Cafe", b"CAF\xe9")],
            header=b"Project-Id-Version: t2a 1.0\n"
                   b"Plural-Forms: nplurals=2; plural=(n != 1);\n")),
        "queries": [("gettext", "Cafe")],
        "expect": [
            (("category", "no_error"),
             ("error", "Mo(UnsupportedCharset(")),
        ],
    })

    cases.append({
        "id": "B4",
        "payload": ("unsorted", lambda: catalog([
            (b"Zulu", b"ZULU_T"),
            (b"Alpha", b"ALPHA_T"),
        ])),
        "queries": [("gettext", "Zulu")],
        "expect": [
            (("category", "no_error"),
             ("error", "Mo(UnsortedOriginalTable(")),
        ],
    })

    cases.append({
        "id": "B5",
        "payload": ("duplicate", lambda: catalog([
            (b"Alpha", b"ALPHA_T"),
            (b"Alpha", b"ALPHA_T2"),
        ])),
        "queries": [("gettext", "Alpha")],
        "expect": [
            (("category", "no_error"),
             ("error", "Mo(DuplicateOriginalKey(")),
        ],
    })

    cases.append({
        "id": "B6",
        "payload": ("no_nul", no_nul_catalog),
        "queries": [("gettext", "ProbeKey")],
        "expect": [
            (("text", "PROBE_TRANSLATED_OKX"),
             ("error", "Mo(MissingNulTerminator(")),
        ],
    })

    cases.append({
        "id": "B7",
        "payload": ("bad_hash", lambda: catalog(
            [(b"ProbeKey", b"PROBE_TRANSLATED_OK")],
            hash_size=1, hash_offset=0xFFFFFF)),
        "queries": [("gettext", "ProbeKey")],
        "expect": [
            (("text", "PROBE_TRANSLATED_OK"),
             ("error", "Mo(InvalidTableRange(")),
        ],
    })

    cases.append({
        "id": "B8",
        "payload": ("nplurals65", lambda: catalog(
            [(b"ProbeOne\x00ProbeMany", b"A\x00B")],
            header=b"Project-Id-Version: t2a 1.0\n"
                   b"Content-Type: text/plain; charset=UTF-8\n"
                   b"Plural-Forms: nplurals=65; plural=(n != 1);\n")),
        "queries": [("ngettext", "ProbeOne", "ProbeMany", 2)],
        "expect": [
            (("text", "B"),
             ("error", "Plural(InvalidNplurals(")),
        ],
    })
    return cases
