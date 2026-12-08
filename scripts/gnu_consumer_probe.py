#!/usr/bin/env python3
"""Black-box GNU gettext consumer calibration and three-class semantic matrix.

Purpose (T2A)
-------------
The repository's consumer-side oracle has always been Python
``gettext.GNUTranslations``.  This probe independently calibrates the *real*
GNU runtime consumer (``gettext`` / ``ngettext`` command line tools) that T0
recorded, proves that it really loaded the catalog under test (a translation
that is not the original text must come back out), and then measures the
frozen three-class judgement of ``SPEC.md`` v1.1 section 1.5 rule 6:

* A class - the common contract: ordinary, contextual, plural, contextual
  plural, missing key, explicitly empty translation, metadata key.  GNU and
  moonmo must agree byte for byte.
* B class - pre-registered, intentional differences (``plural(1) != 0``
  ordinary lookup of a plural entry; plural lookup of a singular entry;
  inputs that moonmo rejects strictly:
  non-UTF-8 charsets, tables without a NUL terminator, unsorted/duplicate
  tables, damaged hash header).  Each side must hit *its own* registered
  expectation; the two sides are never required to be equal.
* C class - malformed/out-of-range input.  moonmo must raise the precise
  typed error and all targets must agree; the GNU side is recorded for
  reference only.

Everything is a black-box call of external binaries.  No GNU source code is
copied or reimplemented here; the only binary format code below is the tiny
MO writer used to *craft* probe catalogs (documented in SPEC.md section 2.3 A,
which this repository owns).

The moonmo side is exercised through a small consumer package that the probe
generates into a temporary directory and builds with ``moon`` against the
checked-out core (a ``moon.work`` member entry), so no repository file is
touched and the working-tree code - not a registry copy - is measured.

Usage
-----
    python scripts/gnu_consumer_probe.py \
        --msgfmt <MSGFMT_BIN> --gettext <GETTEXT_BIN> --ngettext <NGETTEXT_BIN>

Exit codes: 0 all checks passed, 1 a check failed, 2 calibration blocked
(the GNU consumer never produced a non-original translation, so no GNU
comparison is meaningful).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import pathlib

PROBE_KEY = "ProbeKey"
PROBE_TRANSLATED = "PROBE_TRANSLATED_OK"
PROBE_TRANSLATED_OK = PROBE_TRANSLATED
LOCALE = "de_DE.UTF-8"
LANGUAGE = "de"
LOCALE_DIR = "de"
DOMAIN = "t2a"
QUERY_TIMEOUT = 10
BUILD_TIMEOUT = 120


# --------------------------------------------------------------------------
# logging / process helpers
# --------------------------------------------------------------------------


class Log:
    """Write the same lines to stdout and, when requested, an evidence log."""

    def __init__(self, path):
        self.lines = []
        self.fh = None
        if path:
            path = pathlib.Path(path)
            path.parent.mkdir(parents=True, exist_ok=True)
            self.fh = path.open("w", encoding="utf-8", newline="\n")

    def __call__(self, text=""):
        text = str(text)
        print(text, flush=True)
        self.lines.append(text)
        if self.fh is not None:
            self.fh.write(text + "\n")
            self.fh.flush()

    def close(self):
        if self.fh is not None:
            self.fh.close()
            self.fh = None


class PeakMem:
    """Peak working set of a child process (Windows only, best effort)."""

    def __init__(self):
        self.available = sys.platform == "win32"
        if self.available:
            import ctypes
            from ctypes import wintypes

            class PMC(ctypes.Structure):
                _fields_ = [
                    ("cb", wintypes.DWORD),
                    ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                ]

            self._ctypes = ctypes
            self._PMC = PMC
            self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            self._psapi = ctypes.WinDLL("psapi", use_last_error=True)

    def open(self, pid):
        if not self.available:
            return None
        handle = self._kernel32.OpenProcess(0x0410, False, pid)
        return handle or None

    def read(self, handle):
        if not self.available or not handle:
            return None
        pmc = self._PMC()
        pmc.cb = self._ctypes.sizeof(self._PMC)
        ok = self._psapi.GetProcessMemoryInfo(handle, self._ctypes.byref(pmc), pmc.cb)
        if not ok:
            return None
        return int(pmc.PeakWorkingSetSize)

    def close(self, handle):
        if self.available and handle:
            self._kernel32.CloseHandle(handle)


PEAK = PeakMem()


def run(argv, env=None, cwd=None, timeout=QUERY_TIMEOUT):
    """Run a program, capture raw bytes, time it and its peak memory."""
    started = time.perf_counter()
    proc = subprocess.Popen(
        [str(a) for a in argv],
        env=env,
        cwd=str(cwd) if cwd else None,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    handle = PEAK.open(proc.pid)
    timed_out = False
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        proc.kill()
        try:
            out, err = proc.communicate(timeout=5)
        except subprocess.TimeoutExpired as expired:
            # A descendant can keep the pipes open after the child exits.
            out, err = expired.output or b"", expired.stderr or b""
            proc.wait(timeout=5)
        err += ("\nTIMEOUT after %ss" % timeout).encode("ascii")
    finally:
        peak = PEAK.read(handle)
        PEAK.close(handle)
    elapsed = time.perf_counter() - started
    return {
        "rc": proc.returncode,
        "timed_out": timed_out,
        "out": out,
        "err": err,
        "secs": elapsed,
        "peak": peak,
        "argv": [str(a) for a in argv],
    }


def show(text):
    """Render bytes/str for a log line without losing information."""
    if isinstance(text, bytes):
        try:
            decoded = text.decode("utf-8")
            return repr(decoded)
        except UnicodeDecodeError:
            return "0x" + text.hex()
    return repr(text)


# --------------------------------------------------------------------------
# MO writer (own code; layout documented in SPEC.md 2.3 A)
# --------------------------------------------------------------------------


def mo_bytes(entries, endian="<", magic=0x950412DE, revision=0, hash_size=0,
             hash_offset=0):
    """Serialise (original, translation) pairs into a revision 0 MO image."""
    order = "little" if endian == "<" else "big"
    count = len(entries)
    orig_tab = 28
    trans_tab = 28 + 8 * count
    base = 28 + 16 * count
    body = bytearray()
    orig_desc = []
    trans_desc = []
    for original, translation in entries:
        off = base + len(body)
        body += original + b"\x00"
        orig_desc.append((len(original), off))
        off = base + len(body)
        body += translation + b"\x00"
        trans_desc.append((len(translation), off))
    out = bytearray()
    out += magic.to_bytes(4, order)
    for value in (revision, count, orig_tab, trans_tab, hash_size, hash_offset):
        out += (value & 0xFFFFFFFF).to_bytes(4, order)
    for length, off in orig_desc + trans_desc:
        out += length.to_bytes(4, order)
        out += off.to_bytes(4, order)
    out += body
    # Hash table area (when requested) is appended so that a well formed
    # catalog with S > 0 stays in range; the probe never relies on it.
    if hash_size:
        out += b"\x00" * (4 * hash_size)
    return bytes(out), {"orig": orig_desc, "trans": trans_desc,
                        "order": order, "count": count}


def patch_u32(buf, offset, value, order="little"):
    if isinstance(buf, tuple):
        buf = buf[0]
    buf = bytearray(buf)
    buf[offset:offset + 4] = (value & 0xFFFFFFFF).to_bytes(4, order)
    return bytes(buf)


def patch_byte(buf, offset, value):
    if isinstance(buf, tuple):
        buf = buf[0]
    buf = bytearray(buf)
    buf[offset] = value & 0xFF
    return bytes(buf)


HDR_UTF8 = (
    b"Project-Id-Version: t2a 1.0\n"
    b"Content-Type: text/plain; charset=UTF-8\n"
    b"Plural-Forms: nplurals=2; plural=(n != 1);\n"
)


def catalog(entries, header=HDR_UTF8, endian="<", **kwargs):
    """Craft a catalog whose entry 0 is the metadata header."""
    table = [(b"", header)] + list(entries)
    return mo_bytes(table, endian=endian, **kwargs)


# --------------------------------------------------------------------------
# GNU consumer driver
# --------------------------------------------------------------------------


class Gnu:
    def __init__(self, msgfmt, gettext, ngettext, textdomain_dir, log):
        self.msgfmt = pathlib.Path(msgfmt)
        self.gettext = pathlib.Path(gettext)
        self.ngettext = pathlib.Path(ngettext)
        self.td = pathlib.Path(textdomain_dir)
        self.log = log
        self.domain = DOMAIN

    def base_env(self):
        env = dict(os.environ)
        for key in ("LANG", "LANGUAGE", "LC_ALL", "LC_MESSAGES", "LC_CTYPE",
                    "TEXTDOMAIN", "TEXTDOMAINDIR", "OUTPUT_CHARSET"):
            env.pop(key, None)
        env["LC_ALL"] = LOCALE
        env["LANGUAGE"] = LANGUAGE
        env["TEXTDOMAIN"] = self.domain
        env["TEXTDOMAINDIR"] = str(self.td)
        env["OUTPUT_CHARSET"] = "UTF-8"
        return env

    def catalog_path(self, domain=None):
        domain = domain or self.domain
        return self.td / LOCALE_DIR / "LC_MESSAGES" / (domain + ".mo")

    def install(self, data, domain=None):
        """Place a MO image at TEXTDOMAINDIR/<locale>/LC_MESSAGES/<domain>.mo."""
        path = self.catalog_path(domain)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def compile_po(self, po_text, domain=None):
        """Compile a PO source with the real msgfmt."""
        domain = domain or self.domain
        src = self.td.parent / "po" / (domain + ".po")
        src.parent.mkdir(parents=True, exist_ok=True)
        src.write_text(po_text, encoding="utf-8")
        out = self.catalog_path(domain)
        out.parent.mkdir(parents=True, exist_ok=True)
        if out.exists():
            out.unlink()
        env = dict(os.environ)
        env["LC_ALL"] = "C"
        result = run([self.msgfmt, "-o", out, src], env=env)
        self.log("msgfmt %s: rc=%s%s" % (
            domain, result["rc"], " (TIMEOUT)" if result["timed_out"] else ""))
        if result["rc"] != 0 or result["timed_out"]:
            raise RuntimeError(
                "msgfmt failed for %s: %s" % (domain, result["err"].decode(
                    "utf-8", "replace")))
        return out

    def query(self, q, *, root=None):
        """Run one query through the GNU command line consumer.

        ``gettext`` adds a trailing newline unless ``-n`` is given, and
        ``ngettext`` always adds one; the probe therefore asks ``gettext``
        for the raw string with ``-n`` and strips exactly one trailing
        newline from ``ngettext`` output.
        """
        kind = q[0]
        env = self.base_env()
        if root is not None:
            env["TEXTDOMAINDIR"] = str(root)
        if kind.startswith("try_"):
            # The command line consumer has no checked-lookup mode; such rows
            # are verified against moonmo only.
            return {"text": None, "rc": None, "stderr": b"", "secs": 0.0,
                    "peak": None, "supported": False}
        if kind == "gettext":
            argv = [self.gettext, "-n", "-d", self.domain, q[1]]
        elif kind == "pgettext":
            argv = [self.gettext, "-n", "-c", q[1], "-d", self.domain, q[2]]
        elif kind == "ngettext":
            argv = [self.ngettext, "-d", self.domain, q[1], q[2], str(q[3])]
        elif kind == "npgettext":
            argv = [self.ngettext, "-c", q[1], "-d", self.domain, q[2], q[3],
                    str(q[4])]
        else:
            raise ValueError("unsupported GNU query %r" % (q,))
        result = run(argv, env=env)
        out = result["out"]
        raw = out
        # The GNU tools write through the C runtime text stream on Windows, so
        # an embedded LF leaves the tool as CRLF.  The catalog itself only ever
        # stores LF; the probe records the raw bytes once (see the artifact
        # control) and compares with CRLF collapsed on both sides.
        if b"\r\n" in out:
            out = out.replace(b"\r\n", b"\n")
        if kind in ("ngettext", "npgettext"):
            if out.endswith(b"\n"):
                out = out[:-1]
        return {
            "text": out,
            "raw": raw,
            "rc": result["rc"],
            "timed_out": result["timed_out"],
            "stderr": result["err"],
            "secs": result["secs"],
            "peak": result["peak"],
            "supported": True,
        }


# --------------------------------------------------------------------------
# moonmo consumer driver (generated package, built against the checkout)
# --------------------------------------------------------------------------

CONSUMER_MAIN = r'''///|
fn sval(v : String) -> Json {
  { "ok": true, "value": Json::string(v) }
}

///|
fn oval(v : String?) -> Json {
  match v {
    Some(s) => { "ok": true, "value": Json::string(s) }
    None => { "ok": true, "value": Json::null() }
  }
}

///|
fn errval(e : @moonmo.GettextError) -> Json {
  { "ok": false, "error": Json::string(@debug.to_string(e)) }
}

///|
fn checked(f : () -> String? raise @moonmo.GettextError) -> Json {
  let hit = f() catch {
    e => return errval(e)
  }
  oval(hit)
}

///|
fn count_of(j : Json) -> UInt64 raise {
  let n : Double = @json.from_json(j)
  n.to_uint().to_uint64()
}

///|
fn answer(cat : @moonmo.Catalog, q : Array[Json]) -> Json raise {
  match q {
    [String("gettext"), String(id)] => sval(cat.gettext(id))
    [String("pgettext"), String(ctx), String(id)] => sval(cat.pgettext(ctx, id))
    [String("ngettext"), String(id), String(pl), n] => {
      let c = count_of(n)
      sval(cat.ngettext(id, pl, c))
    }
    [String("npgettext"), String(ctx), String(id), String(pl), n] => {
      let c = count_of(n)
      sval(cat.npgettext(ctx, id, pl, c))
    }
    [String("try_gettext"), String(id)] => oval(cat.try_gettext(id))
    [String("try_pgettext"), String(ctx), String(id)] =>
      oval(cat.try_pgettext(ctx, id))
    [String("try_ngettext"), String(id), String(_pl), n] => {
      let c = count_of(n)
      checked(fn() { cat.try_ngettext_checked(id, c) })
    }
    [String("try_npgettext"), String(ctx), String(id), String(_pl), n] => {
      let c = count_of(n)
      checked(fn() { cat.try_npgettext_checked(ctx, id, c) })
    }
    [String("metadata")] => {
      let m = cat.metadata()
      {
        "ok": true,
        "value": {
          "nplurals": @json.to_json(m.nplurals),
          "charset": match m.charset {
            Some(s) => Json::string(s)
            None => Json::null()
          },
          "language": match m.language {
            Some(s) => Json::string(s)
            None => Json::null()
          },
          "raw_header": match m.raw_header {
            Some(s) => Json::string(s)
            None => Json::null()
          },
        },
      }
    }
    _ => fail("unknown query")
  }
}

///|
fn run(mo : String, plan : String) -> Unit raise {
  let queries : Array[Array[Json]] = @json.from_json(
    @json.parse(@files.read_file_to_string(plan)),
  )
  let bytes = @files.read_file_to_bytes(mo)
  let answers : Array[Json] = []
  let loaded = @moonmo.Catalog::from_bytes(bytes) catch {
    e => {
      let doc : Json = { "load": errval(e), "answers": Json::array(answers) }
      println(doc.stringify())
      return
    }
  }
  for q in queries {
    answers.push(answer(loaded, q))
  }
  let doc : Json = {
    "load": { "ok": true, "value": Json::string("loaded") },
    "answers": Json::array(answers),
  }
  println(doc.stringify())
}

///|
fn main {
  let args = @env.args()[1:]
  guard args is [mo, plan] else { fail("usage: MO PLAN") }
  try! run(mo, plan)
}
'''

CONSUMER_MOD = '''name = "probe/consumer"

version = "0.1.0"

import {
  "LP-XXX/moonmo@0.1.1",
  "moonbitlang/x@0.5.7",
}
'''

CONSUMER_PKG = '''import {
  "LP-XXX/moonmo",
  "moonbitlang/core/debug",
  "moonbitlang/core/encoding/utf8",
  "moonbitlang/core/env",
  "moonbitlang/core/json",
  "moonbitlang/x/fs" @files,
}

pkgtype(kind: "executable")
'''


class Moonmo:
    """Build the probe consumer against the checkout and drive it per target."""

    def __init__(self, repo, work, targets, log):
        self.repo = pathlib.Path(repo).resolve()
        self.dir = pathlib.Path(work) / "consumer"
        self.targets = targets
        self.log = log
        self.paths = {}
        self.moonrun = None

    def _find_moonrun(self):
        moon = shutil.which("moon")
        if moon:
            candidate = pathlib.Path(moon).with_name(
                "moonrun.exe" if os.name == "nt" else "moonrun")
            if candidate.exists():
                return candidate
        found = shutil.which("moonrun")
        return pathlib.Path(found) if found else None

    def prepare(self):
        self.dir.mkdir(parents=True, exist_ok=True)
        rel = os.path.relpath(str(self.repo), str(self.dir)).replace("\\", "/")
        (self.dir / "moon.mod").write_text(CONSUMER_MOD, encoding="utf-8")
        (self.dir / "moon.work").write_text(
            'members = [".", "%s"]\n' % rel, encoding="utf-8")
        (self.dir / "moon.pkg").write_text(CONSUMER_PKG, encoding="utf-8")
        (self.dir / "main.mbt").write_text(CONSUMER_MAIN, encoding="utf-8")
        self.moonrun = self._find_moonrun()
        self.build_secs = {}
        for target in self.targets:
            started = time.perf_counter()
            result = run(["moon", "build", "--target", target], cwd=self.dir,
                         timeout=BUILD_TIMEOUT)
            self.build_secs[target] = time.perf_counter() - started
            self.log("moon build --target %s: rc=%s%s" % (
                target, result["rc"], " (TIMEOUT)" if result["timed_out"] else ""))
            if result["rc"] != 0 or result["timed_out"]:
                raise RuntimeError(
                    "moon build --target %s failed:\n%s\n%s" % (
                        target,
                        result["out"].decode("utf-8", "replace")[-2000:],
                        result["err"].decode("utf-8", "replace")[-3000:]))
            path = None
            for line in result["out"].decode("utf-8", "replace").splitlines():
                parts = line.split()
                if len(parts) == 3 and parts[0] == "probe/consumer":
                    path = pathlib.Path(parts[2])
            if path is None:
                raise RuntimeError(
                    "artifact path for probe/consumer (%s) not found" % target)
            self.paths[target] = path
        self.log("moonmo consumer artifacts (built against %s, "
                 "moon.work member):" % self.repo)
        for target in self.targets:
            self.log("  %-8s %-6.1fs %s" % (target, self.build_secs[target],
                                            self.paths[target]))

    def command(self, target, mo, plan):
        artifact = self.paths[target]
        if artifact.suffix == ".wasm" and self.moonrun is not None:
            return [self.moonrun, artifact, mo, plan]
        if artifact.suffix == ".wasm":
            return ["moon", "run", "--target", target, "probe/consumer", "--",
                    mo, plan]
        return [artifact, mo, plan]

    def query(self, target, mo_path, queries, tag):
        plan = self.dir / (tag + ".plan.json")
        plan.write_text(json.dumps(queries), encoding="utf-8")
        result = run(self.command(target, str(mo_path), str(plan)), cwd=self.dir)
        text = result["out"].decode("utf-8", "replace").strip()
        doc = None
        if result["rc"] == 0 and not result["timed_out"]:
            try:
                doc = json.loads(text)
            except json.JSONDecodeError:
                pass
        if (not isinstance(doc, dict) or not isinstance(doc.get("load"), dict)
                or not isinstance(doc.get("answers"), list)):
            error = "consumer process failed (%s/%s): rc=%s stdout=%s stderr=%s" % (
                target, tag, result["rc"], text[:400],
                result["err"].decode("utf-8", "replace")[-800:])
            doc = {"load": {"ok": False, "error": error}, "answers": []}
        doc["rc"] = result["rc"]
        doc["timed_out"] = result["timed_out"]
        doc["secs"] = result["secs"]
        doc["peak"] = result["peak"]
        return doc


# --------------------------------------------------------------------------
# query / expectation plumbing
# --------------------------------------------------------------------------


def bytes_of(value):
    if value is None:
        return None
    return value.encode("utf-8")


def payload_bytes(value):
    """A crafted payload is either raw bytes or (bytes, layout)."""
    return value[0] if isinstance(value, tuple) else value


def answer_at(doc, index):
    """The answer of one query, or the load error when the catalog failed."""
    load = doc.get("load") or {}
    if not load.get("ok"):
        return {"ok": False, "error": load.get("error")}
    answers = doc.get("answers") or []
    if isinstance(answers, list) and index < len(answers) and isinstance(answers[index], dict):
        return answers[index]
    return {"ok": False, "error": "<missing answer>"}


def describe_expect(expect):
    kind = expect[0]
    if kind == "text":
        return "text " + show(expect[1])
    if kind == "category":
        return "category " + expect[1]
    if kind == "error":
        return "error " + expect[1]
    if kind == "null":
        return "null (no hit)"
    if kind == "skip":
        return "gnu n/a"
    raise ValueError(kind)


def canon(text):
    """Collapse whitespace so that pretty-printed Debug output matches."""
    return re.sub(r"\s+", "", text) if isinstance(text, str) else ""


def err_matches(text, expected, exact=False):
    if not isinstance(text, str):
        return False
    if exact:
        # Ignore Debug layout whitespace and trailing commas, but preserve
        # every character inside a quoted field.
        layout = r'"(?:\\.|[^"\\])*"|,\s*(?=\))|\s+'
        normalized = re.sub(layout, lambda m: m[0] if m[0].startswith('"') else "", text)
        return normalized == expected
    return canon(text).startswith(canon(expected))


def one_line(text):
    return " ".join(text.split()) if isinstance(text, str) else str(text)


def match_gnu(expect, result):
    kind = expect[0]
    if kind == "skip":
        return not result["supported"]
    if not result["supported"] or result["rc"] != 0 or result.get("timed_out"):
        return False
    if kind == "text":
        return result["text"] == bytes_of(expect[1])
    if kind == "category":
        if expect[1] == "no_error":
            return True
        raise ValueError(expect[1])
    return False


def match_moonmo(expect, answer):
    kind = expect[0]
    if kind == "text":
        return bool(answer.get("ok")) and answer.get("value") == expect[1]
    if kind == "null":
        return bool(answer.get("ok")) and "value" in answer and answer["value"] is None
    if kind == "error":
        text = answer.get("error")
        return (not answer.get("ok")) and err_matches(text, *expect[1:])
    if kind == "skip":
        return True
    raise ValueError(kind)


def normalize_pair(expect):
    """One expectation covers both sides; a pair states each side."""
    if isinstance(expect[0], tuple):
        return expect[0], expect[1]
    if expect[0] == "null":
        return ("skip",), expect
    return expect, expect


# --------------------------------------------------------------------------
# the case matrix
# --------------------------------------------------------------------------


def po_plain():
    return """msgid ""
msgstr ""
"Project-Id-Version: t2a 1.0\\n"
"Content-Type: text/plain; charset=UTF-8\\n"
"Plural-Forms: nplurals=2; plural=(n != 1);\\n"

msgid "ProbeKey"
msgstr "PROBE_TRANSLATED_OK"

msgctxt "menu"
msgid "ProbeKey"
msgstr "PROBE_CTX_OK"

msgid "ProbeOne"
msgid_plural "ProbeMany"
msgstr[0] "PROBE_PLURAL_ONE"
msgstr[1] "PROBE_PLURAL_MANY"

msgctxt "legend"
msgid "ProbeItem"
msgid_plural "ProbeItems"
msgstr[0] "PROBE_CTX_PLURAL_ONE"
msgstr[1] "PROBE_CTX_PLURAL_MANY"

msgid "Untranslated"
msgstr ""
"""


def po_utf8():
    return """msgid ""
msgstr ""
"Project-Id-Version: t2a 1.0\\n"
"Content-Type: text/plain; charset=UTF-8\\n"
"Plural-Forms: nplurals=2; plural=(n != 1);\\n"

msgid "Tide window"
msgstr "\\u6f6e\\u6c50\\u89c2\\u6d4b\\u7a97"

msgid "buoy"
msgid_plural "buoys"
msgstr[0] "\\u4fe1\\u6807\\u6d6e\\u7403"
msgstr[1] "\\u4fe1\\u6807\\u6d6e\\u7403"
""".replace("\\u6f6e\\u6c50\\u89c2\\u6d4b\\u7a97", "\u6f6e\u6c50\u89c2\u6d4b\u7a97").replace(
        "\\u4fe1\\u6807\\u6d6e\\u7403", "\u4fe1\u6807\u6d6e\u7403")


def po_nplurals1():
    return """msgid ""
msgstr ""
"Project-Id-Version: t2a 1.0\\n"
"Content-Type: text/plain; charset=UTF-8\\n"
"Plural-Forms: nplurals=1; plural=0;\\n"

msgid "ProbeOne"
msgid_plural "ProbeMany"
msgstr[0] "PROBE_SINGLE_FORM"
"""


def case_definitions():
    """Return the ordered probe cases.

    Each case: id, cls, title, kind ('po' | 'mo'), payload, queries and the
    per-query registered expectations for GNU and moonmo.
    """
    cases = []

    # ---------------- A class: the common contract ----------------
    cases.append({
        "id": "A1",
        "cls": "A",
        "title": "ordinary/contextual/plural hits plus an untranslated entry "
                 "compiled by msgfmt",
        "kind": "po",
        "payload": po_plain(),
        "queries": [
            ("gettext", PROBE_KEY),
            ("gettext", "Untranslated"),
            ("pgettext", "menu", PROBE_KEY),
            ("pgettext", "absent", "Untranslated"),
            ("ngettext", "ProbeOne", "ProbeMany", 1),
            ("ngettext", "ProbeOne", "ProbeMany", 0),
            ("ngettext", "ProbeOne", "ProbeMany", 2),
            ("npgettext", "legend", "ProbeItem", "ProbeItems", 1),
            ("npgettext", "legend", "ProbeItem", "ProbeItems", 5),
        ],
        "expect": [
            ("text", PROBE_TRANSLATED),
            ("text", "Untranslated"),
            ("text", "PROBE_CTX_OK"),
            ("text", "Untranslated"),
            ("text", "PROBE_PLURAL_ONE"),
            ("text", "PROBE_PLURAL_MANY"),
            ("text", "PROBE_PLURAL_MANY"),
            ("text", "PROBE_CTX_PLURAL_ONE"),
            ("text", "PROBE_CTX_PLURAL_MANY"),
        ],
    })

    cases.append({
        "id": "A2",
        "cls": "A",
        "title": "non-ASCII UTF-8 translations stay byte identical",
        "kind": "po",
        "payload": po_utf8(),
        "queries": [
            ("gettext", "Tide window"),
            ("ngettext", "buoy", "buoys", 1),
            ("ngettext", "buoy", "buoys", 3),
        ],
        "expect": [
            ("text", "\u6f6e\u6c50\u89c2\u6d4b\u7a97"),
            ("text", "\u4fe1\u6807\u6d6e\u7403"),
            ("text", "\u4fe1\u6807\u6d6e\u7403"),
        ],
    })

    cases.append({
        "id": "A3",
        "cls": "A",
        "title": "explicitly empty translation (crafted MO): hit, never a "
                 "fallback",
        "kind": "mo",
        "payload": ("empty", lambda: catalog([
            (b"ProbeEmpty", b""),
            (b"ProbeKey", b"PROBE_TRANSLATED_OK"),
        ])),
        "queries": [
            ("gettext", "ProbeEmpty"),
            ("try_gettext", "ProbeEmpty"),
            ("gettext", "ProbeKey"),
        ],
        "expect": [
            ("text", ""),
            (("skip",), ("text", "")),
            ("text", PROBE_TRANSLATED_OK),
        ],
    })

    cases.append({
        "id": "A4",
        "cls": "A",
        "title": "explicitly empty plural slot (forms[1] == \"\")",
        "kind": "mo",
        "payload": ("empty_slot", lambda: catalog([
            (b"Item\x00Items", b"ITEM_ONE\x00"),
            (b"ProbeKey", b"PROBE_TRANSLATED_OK"),
        ])),
        "queries": [
            ("ngettext", "Item", "Items", 1),
            ("ngettext", "Item", "Items", 2),
            ("try_ngettext", "Item", "Items", 2),
        ],
        "expect": [
            ("text", "ITEM_ONE"),
            ("text", ""),
            (("skip",), ("text", "")),
        ],
    })

    cases.append({
        "id": "A5",
        "cls": "A",
        "title": "missing key falls back to the source text (no context "
                 "leakage, n==1 rule)",
        "kind": "mo",
        "payload": ("missing", lambda: catalog([
            (b"ProbeKey", b"PROBE_TRANSLATED_OK"),
        ])),
        "queries": [
            ("gettext", "Absent"),
            ("pgettext", "menu", "Absent"),
            ("ngettext", "Absent", "Absents", 1),
            ("ngettext", "Absent", "Absents", 2),
            ("try_gettext", "Absent"),
        ],
        "expect": [
            ("text", "Absent"),
            ("text", "Absent"),
            ("text", "Absent"),
            ("text", "Absents"),
            (("skip",), ("null",)),
        ],
    })

    cases.append({
        "id": "A6",
        "cls": "A",
        "title": "metadata key \"\" returns the raw header",
        "kind": "mo",
        "payload": ("header", lambda: catalog([
            (b"ProbeKey", b"PROBE_TRANSLATED_OK"),
        ])),
        "queries": [("gettext", ""), ("try_gettext", "")],
        "expect": [
            ("text", HDR_UTF8.decode("utf-8")),
            (("skip",), ("text", HDR_UTF8.decode("utf-8"))),
        ],
    })

    cases.append({
        "id": "A7",
        "cls": "A",
        "title": "big-endian catalog (magic 95 04 12 DE) is consumed the same",
        "kind": "mo",
        "payload": ("bigendian", lambda: catalog([
            (b"ProbeKey", b"PROBE_TRANSLATED_OK"),
        ], endian=">")),
        "queries": [("gettext", PROBE_KEY), ("gettext", "Absent")],
        "expect": [
            ("text", PROBE_TRANSLATED_OK),
            ("text", "Absent"),
        ],
    })

    cases.append({
        "id": "A8",
        "cls": "A",
        "title": "no Plural-Forms header: GNU default nplurals=2; "
                 "plural=(n != 1)",
        "kind": "mo",
        "payload": ("no_plural_header", lambda: catalog(
            [(b"ProbeKey", b"PROBE_TRANSLATED_OK"),
             (b"ProbeOne\x00ProbeMany", b"PROBE_PLURAL_ONE\x00PROBE_PLURAL_MANY")],
            header=b"Project-Id-Version: t2a 1.0\n"
                   b"Content-Type: text/plain; charset=UTF-8\n")),
        "queries": [
            ("ngettext", "ProbeOne", "ProbeMany", 1),
            ("ngettext", "ProbeOne", "ProbeMany", 2),
        ],
        "expect": [
            ("text", "PROBE_PLURAL_ONE"),
            ("text", "PROBE_PLURAL_MANY"),
        ],
    })

    cases.append({
        "id": "A9",
        "cls": "A",
        "title": "nplurals=1 catalog (single form) via msgfmt",
        "kind": "po",
        "payload": po_nplurals1(),
        "queries": [
            ("ngettext", "ProbeOne", "ProbeMany", 1),
            ("ngettext", "ProbeOne", "ProbeMany", 7),
        ],
        "expect": [
            ("text", "PROBE_SINGLE_FORM"),
            ("text", "PROBE_SINGLE_FORM"),
        ],
    })

    # ---------------- B class: pre-registered differences ----------------
    cases.append({
        "id": "B1",
        "cls": "B",
        "title": "ordinary gettext lookup of a plural entry with "
                 "plural(1) != 0: GNU takes msgstr[0], moonmo takes "
                 "msgstr[plural(1)] (SPEC 2.3 C, Python GNUTranslations)",
        "kind": "mo",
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
        "cls": "B",
        "title": "declared ISO-8859-1 charset: moonmo rejects "
                 "(UnsupportedCharset), GNU consumes and transcodes",
        "kind": "mo",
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
        "cls": "B",
        "title": "no charset declared but non-ASCII bytes present: moonmo "
                 "rejects (UnsupportedCharset), GNU consumes",
        "kind": "mo",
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
        "cls": "B",
        "title": "unsorted original table: moonmo rejects "
                 "(UnsortedOriginalTable), GNU binary-searches it silently",
        "kind": "mo",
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
        "cls": "B",
        "title": "duplicate original key: moonmo rejects "
                 "(DuplicateOriginalKey), GNU keeps searching",
        "kind": "mo",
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
        "cls": "B",
        "title": "missing NUL terminator after a translation: moonmo "
                 "rejects (MissingNulTerminator), GNU returns the trailing X",
        "kind": "mo",
        "payload": ("no_nul", lambda: no_nul_catalog()),
        "queries": [("gettext", "ProbeKey")],
        "expect": [
            (("text", "PROBE_TRANSLATED_OKX"),
             ("error", "Mo(MissingNulTerminator(")),
        ],
    })

    cases.append({
        "id": "B7",
        "cls": "B",
        "title": "hash table header out of range: moonmo rejects "
                 "(InvalidTableRange), GNU ignores the hash table",
        "kind": "mo",
        "payload": ("bad_hash", lambda: catalog(
            [(b"ProbeKey", b"PROBE_TRANSLATED_OK")],
            hash_size=1, hash_offset=0xFFFFFF)),
        "queries": [("gettext", PROBE_KEY)],
        "expect": [
            (("text", PROBE_TRANSLATED_OK),
             ("error", "Mo(InvalidTableRange(")),
        ],
    })

    cases.append({
        "id": "B8",
        "cls": "B",
        "title": "nplurals=65 out of the 1..=64 window: moonmo rejects "
                 "(InvalidNplurals), GNU accepts the header",
        "kind": "mo",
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

    # ---------------- C class: malformed input, moonmo must be precise ----
    cases.append({
        "id": "C1",
        "cls": "C",
        "title": "truncated header (14 of 28 bytes)",
        "kind": "mo",
        "payload": ("truncated",
                    lambda: catalog([(b"ProbeKey", b"X")])[0][:14]),
        "queries": [("gettext", PROBE_KEY)],
        "expect": ("error", "Mo(TruncatedHeader("),
    })

    cases.append({
        "id": "C2",
        "cls": "C",
        "title": "plain text posing as a catalog (invalid magic)",
        "kind": "mo",
        "payload": ("not_mo", lambda: b'msgid "ProbeKey"\nmsgstr "X"\n'),
        "queries": [("gettext", PROBE_KEY)],
        "expect": ("error", "Mo(InvalidMagic("),
    })

    cases.append({
        "id": "C3",
        "cls": "C",
        "title": "revision 0.1 is not supported",
        "kind": "mo",
        "payload": ("rev01", lambda: mo_bytes(
            [(b"ProbeKey", b"X")], revision=0x00000001)),
        "queries": [("gettext", PROBE_KEY)],
        "expect": ("error", "Mo(UnsupportedRevision("),
    })

    cases.append({
        "id": "C4",
        "cls": "C",
        "title": "num_strings = 0xFFFFFFFF (multiplication overflow guard)",
        "kind": "mo",
        "payload": ("count_overflow", lambda: patch_u32(
            mo_bytes([(b"ProbeKey", b"X")]), 8, 0xFFFFFFFF)),
        "queries": [("gettext", PROBE_KEY)],
        "expect": ("error", "Mo(InvalidTableRange("),
    })

    cases.append({
        "id": "C5",
        "cls": "C",
        "title": "original table offset below the header",
        "kind": "mo",
        "payload": ("table_low", lambda: patch_u32(
            mo_bytes([(b"ProbeKey", b"X")]), 12, 8)),
        "queries": [("gettext", PROBE_KEY)],
        "expect": ("error", "Mo(InvalidTableRange("),
    })

    cases.append({
        "id": "C6",
        "cls": "C",
        "title": "entry offset past the end of the file",
        "kind": "mo",
        "payload": ("offset_oob", lambda: patch_u32(
            mo_bytes([(b"ProbeKey", b"X")]), 28 + 4, 0x7FFFFFF0)),
        "queries": [("gettext", PROBE_KEY)],
        "expect": ("error", "Mo(OffsetOutOfBounds("),
    })

    cases.append({
        "id": "C7",
        "cls": "C",
        "title": "charset=UTF-8 with an illegal byte sequence",
        "kind": "mo",
        "payload": ("bad_utf8", lambda: catalog([
            (b"ProbeKey", b"BAD\xffBYTES"),
        ])),
        "queries": [("gettext", PROBE_KEY)],
        "expect": ("error", "Mo(InvalidUtf8("),
    })

    cases.append({
        "id": "C8",
        "cls": "C",
        "title": "two embedded NULs in the original key",
        "kind": "mo",
        "payload": ("two_nuls", lambda: catalog([
            (b"A\x00B\x00C", b"X"),
        ])),
        "queries": [("gettext", "A")],
        "expect": ("error", "Mo(MalformedPluralOriginal("),
    })

    cases.append({
        "id": "C9",
        "cls": "C",
        "title": "malformed Plural-Forms evaluated at load time",
        "kind": "mo",
        "payload": ("bad_plural", lambda: catalog(
            [(b"ProbeKey", b"X")],
            header=b"Project-Id-Version: t2a 1.0\n"
                   b"Content-Type: text/plain; charset=UTF-8\n"
                   b"Plural-Forms: nplurals=2; plural=;\n")),
        "queries": [("gettext", PROBE_KEY)],
        "expect": ("error", 'Plural(UnexpectedToken(expected="n, decimal integer, ! or (",'
                            'found="end of input",pos=0))', True),
    })

    # O1 retains its evidence identifier after registration as a B case.
    cases.append({
        "id": "O1",
        "cls": "B",
        "title": "a singular entry queried through ngettext (SPEC 2.3 C)",
        "kind": "mo",
        "payload": ("singular_ngettext", lambda: catalog([
            (b"ProbeKey", b"PROBE_TRANSLATED_OK"),
        ])),
        "queries": [
            ("ngettext", "ProbeKey", "ProbeKeys", 1),
            ("ngettext", "ProbeKey", "ProbeKeys", 2),
            ("try_ngettext", "ProbeKey", "ProbeKeys", 1),
            ("try_ngettext", "ProbeKey", "ProbeKeys", 2),
        ],
        "expect": [
            (("text", PROBE_TRANSLATED), ("text", "ProbeKey")),
            (("text", PROBE_TRANSLATED), ("text", "ProbeKeys")),
            ("null",),
            ("null",),
        ],
    })

    return cases


def no_nul_catalog():
    """A catalog whose translation terminator is not 0x00."""
    data, layout = catalog([(b"ProbeKey", b"PROBE_TRANSLATED_OK")])
    length, offset = layout["trans"][1]
    return patch_byte(data, offset + length, 0x58)


# --------------------------------------------------------------------------
# throughput baseline
# --------------------------------------------------------------------------

KEY_COUNT = 50


def throughput_catalogs(gnu, work, dirs):
    """Create ``dirs`` independent TEXTDOMAINDIR roots, 50 keys each."""
    roots = []
    for index in range(dirs):
        root = work / ("tp%02d" % index)
        (root / LOCALE_DIR / "LC_MESSAGES").mkdir(parents=True, exist_ok=True)
        entries = []
        for key in range(KEY_COUNT):
            entries.append((("Key%02d" % key).encode(), ("VAL%02d" % key).encode()))
            entries.append((("Item%02d\x00Items%02d" % (key, key)).encode(),
                            ("ONE%02d\x00MANY%02d" % (key, key)).encode()))
        entries.sort(key=lambda item: item[0])
        data, _ = catalog(entries)
        (root / LOCALE_DIR / "LC_MESSAGES" / (DOMAIN + ".mo")).write_bytes(data)
        roots.append(root)
    return roots


def throughput_expected():
    wants = []
    for key in range(KEY_COUNT):
        if key % 2 == 0:
            wants.append("VAL%02d" % key)
        else:
            wants.append("ONE%02d" % key if key % 5 == 1 else "MANY%02d" % key)
    return wants


def throughput_queries():
    queries = []
    for key in range(KEY_COUNT):
        if key % 2 == 0:
            queries.append(("gettext", "Key%02d" % key))
        else:
            queries.append(("ngettext", "Item%02d" % key, "Items%02d" % key,
                            key % 5))
    return queries


def measure_throughput(gnu, consumer, work, dirs, log, targets):
    roots = throughput_catalogs(gnu, work, dirs)
    queries = throughput_queries()
    expected = throughput_expected()
    stats = {"dirs": dirs, "queries_per_dir": len(queries)}

    # GNU: one process per query, the price of the command line consumer.
    gnu_seconds = 0.0
    gnu_calls = 0
    gnu_peak = 0
    gnu_failures = 0
    started = time.perf_counter()
    for root in roots:
        for query, want in zip(queries, expected):
            result = gnu.query(query, root=root)
            gnu_calls += 1
            gnu_seconds += result["secs"]
            if result["peak"]:
                gnu_peak = max(gnu_peak, result["peak"])
            if not match_gnu(("text", want), result):
                if not gnu_failures:
                    log("GNU throughput first failure: %s %s rc=%s output=%s stderr=%s"
                        % (root.name, short_query(query), result["rc"],
                           show(result["text"]), show(result["stderr"])))
                gnu_failures += 1
    gnu_wall = time.perf_counter() - started
    stats["gnu"] = {
        "wall": gnu_wall, "calls": gnu_calls, "sum_secs": gnu_seconds,
        "peak": gnu_peak, "failures": gnu_failures,
        "per_call_ms": 1000.0 * gnu_wall / max(gnu_calls, 1),
    }
    log("GNU   : %d catalogs x %d queries = %d processes, wall %.2fs "
        "(%.1f ms/process), failures %d, peak %s"
        % (dirs, len(queries), gnu_calls, gnu_wall,
           1000.0 * gnu_wall / max(gnu_calls, 1), gnu_failures,
           human_bytes(gnu_peak)))

    # moonmo: one process per catalog (the natural consumer shape) and, for a
    # like for like process count, one process per query.
    per_dir = {}
    for target in targets:
        calls = 0
        peak = 0
        failures = 0
        started = time.perf_counter()
        for index, root in enumerate(roots):
            mo = root / LOCALE_DIR / "LC_MESSAGES" / (DOMAIN + ".mo")
            doc = consumer.query(target, mo, queries, "tp_%s_%02d" % (target, index))
            calls += 1
            if doc.get("peak"):
                peak = max(peak, doc["peak"])
            answers = doc.get("answers") or []
            if len(answers) != len(queries) or not all(
                match_moonmo(("text", want), answer_at(doc, j))
                for j, want in enumerate(expected)
            ):
                if not failures:
                    log("moonmo %s batch first failure (%s): %s"
                        % (target, root.name, show(doc["load"])))
                failures += 1
        wall = time.perf_counter() - started
        per_dir[target] = {"wall": wall, "calls": calls, "peak": peak,
                           "failures": failures}

    # per-query spawning for the native consumer only (process count parity)
    native_peak = 0
    native_wall = 0.0
    native_calls = 0
    native_failures = 0
    if "native" in targets:
        started = time.perf_counter()
        for index, root in enumerate(roots):
            mo = root / LOCALE_DIR / "LC_MESSAGES" / (DOMAIN + ".mo")
            for j, query in enumerate(queries):
                doc = consumer.query("native", mo, [query],
                                     "tq_%02d_%02d" % (index, j))
                native_calls += 1
                if doc.get("peak"):
                    native_peak = max(native_peak, doc["peak"])
                answer = answer_at(doc, 0)
                if len(doc.get("answers") or []) != 1 or not match_moonmo(
                    ("text", expected[j]), answer
                ):
                    if not native_failures:
                        log("moonmo native single first failure (%s %s): %s"
                            % (root.name, short_query(query), show(answer)))
                    native_failures += 1
        native_wall = time.perf_counter() - started

    stats["moonmo_per_dir"] = per_dir
    stats["moonmo_per_query_native"] = {
        "wall": native_wall, "calls": native_calls, "peak": native_peak,
        "failures": native_failures,
    }
    for target in targets:
        item = per_dir[target]
        log("moonmo %-8s: %d catalogs x %d queries = %d processes, wall %.2fs, "
            "failures %d, peak %s"
            % (target, dirs, len(queries), item["calls"], item["wall"],
               item["failures"], human_bytes(item["peak"])))
    if native_calls:
        log("moonmo native  : %d processes of one query each, wall %.2fs "
            "(%.1f ms/process), failures %d, peak %s"
            % (native_calls, native_wall, 1000.0 * native_wall / native_calls,
               native_failures, human_bytes(native_peak)))
    return stats


def human_bytes(value):
    if not value:
        return "n/a"
    scale = float(value)
    for unit in ("B", "KiB", "MiB", "GiB"):
        if scale < 1024.0 or unit == "GiB":
            return "%.1f %s" % (scale, unit)
        scale /= 1024.0
    return "%.1f GiB" % scale


# --------------------------------------------------------------------------
# main probe
# --------------------------------------------------------------------------


def main():
    # Redirected stdout on Windows otherwise uses the active ANSI code page.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    if os.name == "nt":
        import ctypes

        # The malformed GNU fixtures can crash. Child processes inherit this
        # mode, which suppresses critical-error and crash message boxes.
        kernel32 = ctypes.WinDLL("kernel32")
        SEM_FAILCRITICALERRORS = 0x0001
        SEM_NOGPFAULTERRORBOX = 0x0002
        kernel32.SetErrorMode(kernel32.GetErrorMode() |
                              SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX)

    parser = argparse.ArgumentParser(
        description="Black-box GNU gettext consumer calibration and the SPEC "
                    "1.5 rule 6 three-class semantic matrix.")
    parser.add_argument("--msgfmt", required=True)
    parser.add_argument("--gettext", required=True)
    parser.add_argument("--ngettext", required=True)
    parser.add_argument("--repo", default=str(pathlib.Path(__file__).resolve().parent.parent))
    parser.add_argument("--work", default=None,
                        help="scratch directory (default: a fresh temp dir)")
    parser.add_argument("--log", default=None, help="evidence log path")
    parser.add_argument("--targets", default="native,wasm,wasm-gc")
    parser.add_argument("--throughput", dest="throughput", action="store_true",
                        default=True,
                        help="measure the batch throughput baseline and the "
                             "T2B sizing recommendation (default: on)")
    parser.add_argument("--no-throughput", dest="throughput",
                        action="store_false",
                        help="skip the batch throughput baseline")
    parser.add_argument("--dirs", type=int, default=20)
    parser.add_argument("--json", default=None,
                        help="write the machine readable summary here")
    args = parser.parse_args()
    targets = [t.strip() for t in args.targets.split(",") if t.strip()]
    if not targets or len(set(targets)) != len(targets):
        parser.error("--targets must list at least one target without duplicates")
    if args.throughput and args.dirs < 1:
        parser.error("--dirs must be positive when measuring throughput")

    log = Log(args.log)
    work = pathlib.Path(args.work) if args.work else pathlib.Path(
        tempfile_dir())
    work.mkdir(parents=True, exist_ok=True)
    log("== T2A GNU consumer probe ==")
    log("repo      : %s" % pathlib.Path(args.repo).resolve())
    head = run(["git", "rev-parse", "HEAD"], cwd=args.repo)
    dirty = run(["git", "status", "--porcelain"], cwd=args.repo)
    if any(result["rc"] != 0 or result["timed_out"] for result in (head, dirty)):
        log("RESULT: FAIL (git rev-parse rc=%s, git status rc=%s)"
            % (head["rc"], dirty["rc"]))
        log.close()
        return 1
    log("git HEAD  : %s (rc=%s)" % (
        head["out"].decode("utf-8", "replace").strip(), head["rc"]))
    log("git dirty : %s (rc=%s)" % (
        dirty["out"].decode("utf-8", "replace").strip() or "<clean>", dirty["rc"]))
    log("work      : %s" % work)
    log("targets   : %s" % ", ".join(targets))
    log("timeouts  : %ds per query, %ds per target build"
        % (QUERY_TIMEOUT, BUILD_TIMEOUT))
    log("")

    gnu = Gnu(args.msgfmt, args.gettext, args.ngettext, work / "locale", log)
    log("-- tool versions --")
    for label, path in (("msgfmt", gnu.msgfmt), ("gettext", gnu.gettext),
                        ("ngettext", gnu.ngettext)):
        env = dict(os.environ)
        env["LC_ALL"] = "C"
        result = run([path, "--version"], env=env)
        first = result["out"].decode("utf-8", "replace").splitlines()
        log("%-9s %s" % (label, path))
        log("          %s (rc=%s)" % (
            first[0] if first else "<no --version output>", result["rc"]))
        if result["rc"] != 0 or result["timed_out"]:
            log("RESULT: FAIL (%s --version rc=%s stderr=%s)"
                % (label, result["rc"], show(result["err"])))
            log.close()
            return 1
    log("")

    # ---------------- phase 1: calibration (hard gate) ----------------
    log("-- phase 1: GNU consumer calibration --")
    log("TEXTDOMAINDIR=%s  TEXTDOMAIN=%s  LC_ALL=%s  LANGUAGE=%s  "
        "OUTPUT_CHARSET=UTF-8" % (gnu.td, gnu.domain, LOCALE, LANGUAGE))
    po = """msgid ""
msgstr ""
"Project-Id-Version: t2a-calibration 1.0\\n"
"Content-Type: text/plain; charset=UTF-8\\n"
"Plural-Forms: nplurals=2; plural=(n != 1);\\n"

msgid "ProbeKey"
msgstr "PROBE_TRANSLATED_OK"

msgctxt "menu"
msgid "ProbeKey"
msgstr "PROBE_CTX_OK"

msgid "ProbeOne"
msgid_plural "ProbeMany"
msgstr[0] "PROBE_PLURAL_ONE"
msgstr[1] "PROBE_PLURAL_MANY"
"""
    mo_path = gnu.compile_po(po, domain=gnu.domain)
    log("msgfmt compiled %s (%d bytes)" % (mo_path, mo_path.stat().st_size))

    calibration_queries = [
        ("gettext", PROBE_KEY),
        ("pgettext", "menu", PROBE_KEY),
        ("ngettext", "ProbeOne", "ProbeMany", 1),
        ("gettext", "AbsentKey"),
    ]
    calibration_expect = [PROBE_TRANSLATED, "PROBE_CTX_OK", "PROBE_PLURAL_ONE",
                          "AbsentKey"]
    calibration = []
    hit = True
    for query, expected in zip(calibration_queries, calibration_expect):
        result = gnu.query(query)
        text = result["text"].decode("utf-8", "replace")
        log("query %-9s -> rc=%d %s %s" % (
            query[0], result["rc"], show(text),
            "(stderr " + show(result["stderr"].decode("utf-8", "replace")) + ")"
            if result["stderr"] else ""))
        calibration.append({"query": list(query), "text": text,
                            "rc": result["rc"], "timed_out": result["timed_out"]})
        hit = match_gnu(("text", expected), result) and hit

    # Negative control: an unserved locale must fall back to the original,
    # which proves the hit above came from the catalog and not from anywhere
    # else.
    control_env = gnu.base_env()
    control_env["LC_ALL"] = "fr_FR.UTF-8"
    control_env["LANGUAGE"] = "fr"
    control = run([gnu.gettext, "-n", "-d", gnu.domain, PROBE_KEY],
                  env=control_env)
    control_text = control["out"].decode("utf-8", "replace")
    log("negative control (LC_ALL=fr_FR.UTF-8, LANGUAGE=fr) -> rc=%d %s stderr=%s"
        % (control["rc"], show(control_text), show(control["err"])))
    control_ok = (control["rc"] == 0 and not control["timed_out"]
                  and control["out"] == bytes_of(PROBE_KEY))

    if not hit or not control_ok:
        log("")
        log("CALIBRATION BLOCKED: a calibration query or the negative "
            "control failed its exit-code or output check.")
        log("No GNU comparison is meaningful in this state; the probe stops "
            "here without claiming PASS.")
        log.close()
        return 2
    log("calibration OK: %s observed, negative control fell back to the "
        "original text" % PROBE_TRANSLATED)
    log("")

    # Artifact control: the Windows GNU tools write through the C runtime text
    # stream, so an embedded LF leaves the tool as CRLF while the catalog keeps
    # LF.  Record that once here instead of hiding it inside the comparison.
    control_po = """msgid ""
msgstr ""
"Project-Id-Version: t2a-control 1.0\\n"
"Content-Type: text/plain; charset=UTF-8\\n"

msgid "LineBreak"
msgstr "FIRST\\nSECOND"
"""
    control_mo = gnu.compile_po(control_po, domain=gnu.domain)
    control_bytes = control_mo.read_bytes()
    control_raw = gnu.query(("gettext", "LineBreak"))
    log("newline artifact control: catalog holds FIRST<LF>SECOND "
        "(CRLF stored in catalog: %s), GNU rc=%d stdout raw %s"
        % (b"FIRST\r\nSECOND" in control_bytes, control_raw["rc"],
           show(control_raw["raw"])))
    if control_raw["raw"] != control_raw["text"]:
        log("note: CRLF in GNU stdout is collapsed to LF before comparison; "
            "the catalog bytes themselves contain no CR")
    log("")
    failures = 0
    if not match_gnu(("text", "FIRST\nSECOND"), control_raw):
        failures += 1
        log("newline artifact control failed: %s" % show(control_raw["stderr"]))

    # ---------------- phase 2: three-class matrix ----------------
    consumer = Moonmo(args.repo, work, targets, log)
    log("-- building the moonmo consumer --")
    consumer.prepare()
    log("")

    log("-- phase 2: A/B/C matrix --")
    summary = {"a_cases": 0, "a_gnu_checks": 0, "a_moonmo_only_checks": 0,
               "a_diffs": [], "a_moonmo_only_fail": [],
               "b_cases": 0, "b_checks": 0, "b_fail": [],
               "c_cases": 0, "c_checks": 0, "c_fail": [], "c_gnu_reference": []}
    for case in case_definitions():
        cls = case["cls"]
        tag = case["id"]
        if case["kind"] == "po":
            mo = gnu.compile_po(case["payload"], domain=gnu.domain)
        else:
            mo = gnu.install(payload_bytes(case["payload"][1]()),
                             domain=gnu.domain)
        queries = case["queries"]
        log("")
        log("[%s] %s" % (tag, case["title"]))
        log("    catalog %d bytes" % mo.stat().st_size)
        moonmo = {}
        for target in targets:
            moonmo[target] = consumer.query(target, mo, queries,
                                            "case_%s_%s" % (tag, target))
        log("    moonmo process: %s" % ", ".join(
            "%s rc=%s%s" % (
                target, moonmo[target]["rc"],
                " (TIMEOUT)" if moonmo[target]["timed_out"] else "")
            for target in targets))
        gnu_results = [gnu.query(q) for q in queries]

        if cls == "A":
            summary["a_cases"] += 1
            for index, query in enumerate(queries):
                gnu_expect, moon_expect = normalize_pair(case["expect"][index])
                result = gnu_results[index]
                gnu_text = None if result["text"] is None else \
                    result["text"].decode("utf-8", "replace")
                gnu_ok = match_gnu(gnu_expect, result)
                moon_ok = all(
                    match_moonmo(moon_expect, answer_at(moonmo[target], index))
                    for target in targets)
                # Whenever both sides produced a string they must agree, byte
                # for byte: that is the common contract of the A class.
                agree = True
                if result["supported"]:
                    agree = all(
                        answer_at(moonmo[target], index).get("value") == gnu_text
                        for target in targets)
                count = "a_moonmo_only_checks" if gnu_expect[0] == "skip" else "a_gnu_checks"
                summary[count] += 1
                ok = gnu_ok and moon_ok and agree
                if not ok:
                    failures += 1
                    bucket = "a_moonmo_only_fail" if gnu_expect[0] == "skip" else "a_diffs"
                    summary[bucket].append(
                        {"case": tag, "query": list(query), "gnu": gnu_text,
                         "gnu_rc": result["rc"],
                         "moonmo": target_answer(moonmo, targets, index),
                         "expected": describe_expect(moon_expect)})
                log("    %-9s %-26s gnu=%-22s rc=%s expected=%-22s %s"
                    % (query[0], short_query(query), show(gnu_text),
                       result["rc"],
                       describe_expect(moon_expect), "OK" if ok else "DIFF"))
        elif cls == "B":
            summary["b_cases"] += 1
            for index, query in enumerate(queries):
                gnu_expect, moon_expect = normalize_pair(case["expect"][index])
                result = gnu_results[index]
                gnu_text = None if result["text"] is None else \
                    result["text"].decode("utf-8", "replace")
                gnu_ok = match_gnu(gnu_expect, result)
                per_target = {}
                for target in targets:
                    per_target[target] = match_moonmo(
                        moon_expect, answer_at(moonmo[target], index))
                moonmo_ok = all(per_target.values())
                raw = result.get("raw")
                if raw is not None:
                    try:
                        raw.decode("utf-8")
                    except UnicodeDecodeError:
                        log("    gnu raw bytes: 0x" + raw.hex())
                summary["b_checks"] += 1
                if not (gnu_ok and moonmo_ok):
                    failures += 1
                    summary["b_fail"].append(
                        {"case": tag, "query": list(query),
                         "gnu": gnu_text, "gnu_rc": result["rc"], "targets": per_target})
                log("    %-9s %-28s gnu=%-22s rc=%s [%s]  moonmo=%s [%s]"
                    % (query[0], short_query(query), show(gnu_text),
                       result["rc"], "n/a" if gnu_expect[0] == "skip" else
                       ("as registered" if gnu_ok else "UNEXPECTED"),
                       target_answer(moonmo, targets, index),
                       "as registered" if moonmo_ok else "UNEXPECTED"))
        elif cls == "C":
            summary["c_cases"] += 1
            expected = case["expect"]
            errors = {}
            for target in targets:
                load = moonmo[target]["load"]
                errors[target] = load.get("error") if not load.get("ok") \
                    else "<loaded>"
            moonmo_ok = all(
                err_matches(errors[target], *expected[1:]) for target in targets)
            consistent = len({canon(value) for value in errors.values()}) == 1
            reference = gnu_results[0]
            gnu_text = reference["text"].decode("utf-8", "replace")
            summary["c_gnu_reference"].append({
                "case": tag, "rc": reference["rc"], "text": gnu_text,
                "timed_out": reference["timed_out"],
            })
            summary["c_checks"] += 1
            if not (moonmo_ok and consistent) or reference["timed_out"]:
                failures += 1
                summary["c_fail"].append({"case": tag, "errors": errors,
                                          "gnu_timed_out": reference["timed_out"]})
            log("    expected %s" % describe_expect(expected))
            for target in targets:
                log("    %-8s moonmo %s" % (target, one_line(errors[target])))
            log("    GNU reference: rc=%d %s%s"
                % (reference["rc"], show(gnu_text),
                   " (TIMEOUT)" if reference["timed_out"] else ""))
            log("    result: %s%s%s" % (
                "OK" if moonmo_ok else "WRONG ERROR",
                "" if consistent else " (targets disagree)",
                " (GNU reference timed out)" if reference["timed_out"] else ""))

    log("")
    log("-- phase 2 summary --")
    log("A class: %d cases, %d GNU comparisons (%d differences), "
        "%d moonmo-only assertions (%d failures)"
        % (summary["a_cases"], summary["a_gnu_checks"], len(summary["a_diffs"]),
           summary["a_moonmo_only_checks"], len(summary["a_moonmo_only_fail"])))
    log("B class: %d cases, %d checks, %d unexpected"
        % (summary["b_cases"], summary["b_checks"], len(summary["b_fail"])))
    log("C class: %d cases, %d checks, %d unexpected"
        % (summary["c_cases"], summary["c_checks"], len(summary["c_fail"])))

    # ---------------- phase 3: throughput baseline ----------------
    throughput = None
    if args.throughput:
        log("")
        log("-- phase 3: batch throughput baseline (%d catalogs x %d queries) --"
            % (args.dirs, KEY_COUNT))
        throughput = measure_throughput(gnu, consumer, work, args.dirs, log,
                                        targets)
        throughput_failures = (
            throughput["gnu"]["failures"]
            + sum(item["failures"] for item in throughput["moonmo_per_dir"].values())
            + throughput["moonmo_per_query_native"]["failures"]
        )
        throughput["failures"] = throughput_failures
        failures += throughput_failures
        log("throughput process failures: %d" % throughput_failures)
        log("")
        log("-- T2B sizing recommendation --")
        per_gnu_ms = throughput["gnu"]["per_call_ms"]
        smoke_catalogs = 6
        smoke_queries = 8
        smoke_calls = smoke_catalogs * smoke_queries
        smoke_estimate = smoke_calls * per_gnu_ms / 1000.0
        log("measured GNU consumer cost: %.1f ms/process (single process per "
            "query)" % per_gnu_ms)
        log("recommended CI smoke : %d catalogs x %d queries = %d GNU "
            "processes (~%.1fs measured cost) plus %d moonmo consumer "
            "processes" % (smoke_catalogs, smoke_queries, smoke_calls,
                           smoke_estimate, smoke_catalogs))
        log("recommended deep run : %d catalogs x %d queries = %d GNU "
            "processes (~%.0fs), hard timeout %.0fs, one moonmo process per "
            "catalog" % (throughput["dirs"], throughput["queries_per_dir"],
                         throughput["gnu"]["calls"],
                         throughput["gnu"]["wall"],
                         max(60.0, throughput["gnu"]["wall"] * 1.5)))
        throughput["recommendation"] = {
            "gnu_ms_per_process": per_gnu_ms,
            "smoke_catalogs": smoke_catalogs,
            "smoke_queries_per_catalog": smoke_queries,
            "smoke_gnu_processes": smoke_calls,
            "smoke_estimate_secs": smoke_estimate,
            "deep_catalogs": throughput["dirs"],
            "deep_queries_per_catalog": throughput["queries_per_dir"],
            "deep_gnu_processes": throughput["gnu"]["calls"],
            "deep_measured_secs": throughput["gnu"]["wall"],
            "deep_timeout_secs": max(60.0, throughput["gnu"]["wall"] * 1.5),
        }

    if args.json:
        payload = {"calibration": calibration, "matrix": summary,
                   "throughput": throughput}
        pathlib.Path(args.json).write_text(
            json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    log("")
    if failures:
        log("RESULT: FAIL (%d validation or throughput failures)"
            % failures)
        log.close()
        return 1
    log("RESULT: PASS (A class 0 differences, B class as registered, "
        "C class precise and target consistent)")
    log.close()
    return 0


def short_query(query):
    if query[0] in ("gettext", "try_gettext"):
        return query[1]
    if query[0] in ("pgettext", "try_pgettext"):
        return query[1] + "\x04" + query[2]
    if query[0] in ("ngettext", "try_ngettext"):
        return "%s #%d" % (query[1], query[3])
    if query[0] in ("npgettext", "try_npgettext"):
        return "%s\x04%s #%d" % (query[1], query[2], query[4])
    return " ".join(str(part) for part in query)


def target_answer(moonmo, targets, index):
    parts = []
    for target in targets:
        answer = answer_at(moonmo[target], index)
        if answer.get("ok"):
            parts.append(show(answer.get("value")))
        else:
            parts.append(show(one_line(answer.get("error"))))
    return " / ".join(parts)


def tempfile_dir():
    import tempfile
    return tempfile.mkdtemp(prefix="t2a-gnu-probe-")


if __name__ == "__main__":
    sys.exit(main())
