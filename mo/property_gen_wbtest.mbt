// T1A reader-level supplements (white-box, package `mo`).
//
// The shared deterministic generator lives in the root package
// (`property_lookup_test.mbt`) and drives `@mo.parse_mo`. This file only adds
// assertions that need the private header/descriptor readers, reusing the
// existing `words`, `sample`, `header_error`, `entry_error` and
// `catalog_bytes` fixtures. Every helper is private; no production symbol is
// added or changed.

///|
fn t1a_wb_pattern(len : Int32) -> Bytes {
  Bytes::makei(len, fn(index) { ((len * 31 + index * 7) % 256).to_byte() })
}

///|
fn t1a_wb_digest(bytes : Bytes) -> String {
  let mut hash : UInt64 = 0xCBF29CE484222325
  for byte in bytes {
    hash = (hash ^ byte.to_uint64()) * 0x100000001B3
  }
  let text = hash.to_string(radix=16)
  let padding = StringBuilder()
  for _ in 0..<(16 - text.length()) {
    padding.write_string("0")
  }
  padding.to_string() + text
}

///|
fn t1a_wb_entry(
  bytes : Bytes,
  table : StringTable,
  index : Int32,
) -> MoError? raise MoError {
  let header = read_header(bytes)
  try {
    ignore(read_string(bytes, header, table, index))
    None
  } catch {
    error => Some(error)
  }
}

///|
fn t1a_wb_two_rows(
  original_desc : Array[(UInt32, UInt32)],
  translation_desc : Array[(UInt32, UInt32)],
  original_start~ : UInt32 = 28,
  translation_start~ : UInt32 = 44,
  hash_size~ : UInt32 = 0,
  hash_offset~ : UInt32 = 0,
  order~ : Endianness = Little,
) -> Bytes {
  let header = words(order, [
    0x950412DE, 0, 2, original_start, translation_start, hash_size, hash_offset,
  ])
  let originals = Buffer()
  for (length, offset) in original_desc {
    match order {
      Little => {
        originals.write_uint_le(length)
        originals.write_uint_le(offset)
      }
      Big => {
        originals.write_uint_be(length)
        originals.write_uint_be(offset)
      }
    }
  }
  let translations = Buffer()
  for (length, offset) in translation_desc {
    match order {
      Little => {
        translations.write_uint_le(length)
        translations.write_uint_le(offset)
      }
      Big => {
        translations.write_uint_be(length)
        translations.write_uint_be(offset)
      }
    }
  }
  header +
  originals.to_bytes() +
  translations.to_bytes() +
  b"a\x00b\x00A\x00B\x00"
}

///|
test "T1A W01 short headers are exact under every filler pattern" {
  let mut executed = 0
  for len in 0..<28 {
    let bytes = t1a_wb_pattern(len)
    match header_error(bytes) {
      Some(TruncatedHeader(actual_len=actual)) =>
        assert_eq(
          actual,
          len,
          msg="W01 seed=0 sample=\{len} digest=\{t1a_wb_digest(bytes)}",
        )
      Some(other) =>
        fail(
          "W01 seed=0 sample=\{len} digest=\{t1a_wb_digest(bytes)} unexpected \{other}",
        )
      None =>
        fail(
          "W01 seed=0 sample=\{len} digest=\{t1a_wb_digest(bytes)} accepted a short header",
        )
    }
    executed += 1
  }
  println("T1A_COUNT|W01-short-header|seed=0|executed=\{executed}")
  assert_eq(executed, 28, msg="W01 executed")
}

///|
test "T1A W02 table, descriptor and NUL boundaries in both orders" {
  let mut executed = 0
  let mut sample = 0
  for order in [Little, Big] {
    let valid = t1a_wb_two_rows([(1, 60), (1, 62)], [(1, 64), (1, 66)], order~)
    let header = read_header(valid)
    assert_eq(header.num_strings, 2, msg="W02 count")
    assert_eq(header.orig_tab_offset, 28, msg="W02 original table")
    assert_eq(header.trans_tab_offset, 44, msg="W02 translation table")
    assert_eq(
      read_string(valid, header, Original, 0).to_owned(),
      b"a",
      msg="W02 first original",
    )
    assert_eq(
      read_string(valid, header, Original, 1).to_owned(),
      b"b",
      msg="W02 second original",
    )
    assert_eq(
      read_string(valid, header, Translation, 1).to_owned(),
      b"B",
      msg="W02 second translation",
    )
    executed += 1
    for
      (case, expected) in [
        (
          t1a_wb_two_rows(
            [(1, 60), (1, 62)],
            [(1, 64), (1, 66)],
            original_start=27,
            order~,
          ),
          InvalidTableRange(
            table="original",
            offset=27,
            byte_len=16,
            file_len=68,
          ),
        ),
        (
          t1a_wb_two_rows(
            [(1, 60), (1, 62)],
            [(1, 64), (1, 66)],
            translation_start=53,
            order~,
          ),
          InvalidTableRange(
            table="translation",
            offset=53,
            byte_len=16,
            file_len=68,
          ),
        ),
        (
          t1a_wb_two_rows(
            [(1, 60), (1, 62)],
            [(1, 64), (1, 66)],
            hash_size=1,
            hash_offset=67,
            order~,
          ),
          InvalidTableRange(table="hash", offset=67, byte_len=4, file_len=68),
        ),
      ] {
      assert_eq(
        header_error(case),
        Some(expected),
        msg="W02 seed=0 sample=\{sample} digest=\{t1a_wb_digest(case)} header range",
      )
      executed += 1
      sample += 1
    }
    let descriptor_cases : Array[((UInt32, UInt32), MoError)] = [
      (
        (0, 0),
        OffsetOutOfBounds(
          table="original",
          index=0,
          offset=0,
          length=0,
          file_len=68,
        ),
      ),
      (
        (1, 27),
        OffsetOutOfBounds(
          table="original",
          index=0,
          offset=27,
          length=1,
          file_len=68,
        ),
      ),
      (
        (1, 59),
        MissingNulTerminator(table="original", index=0, expected_nul_at=60),
      ),
      (
        (0, 66),
        MissingNulTerminator(table="original", index=0, expected_nul_at=66),
      ),
      (
        (1, 67),
        OffsetOutOfBounds(
          table="original",
          index=0,
          offset=67,
          length=1,
          file_len=68,
        ),
      ),
      (
        (2, 66),
        OffsetOutOfBounds(
          table="original",
          index=0,
          offset=66,
          length=2,
          file_len=68,
        ),
      ),
      (
        (0xFFFFFFFF, 60),
        OffsetOutOfBounds(
          table="original",
          index=0,
          offset=60,
          length=4294967295,
          file_len=68,
        ),
      ),
    ]
    for (descriptor, expected) in descriptor_cases {
      let bytes = t1a_wb_two_rows(
        [descriptor, (1, 62)],
        [(1, 64), (1, 66)],
        order~,
      )
      assert_eq(
        t1a_wb_entry(bytes, Original, 0),
        Some(expected),
        msg="W02 seed=0 sample=\{sample} digest=\{t1a_wb_digest(bytes)} index0",
      )
      executed += 1
      sample += 1
    }
    // The same descriptors on the second row are reached only after row zero.
    let second_row_cases : Array[((UInt32, UInt32), MoError)] = [
      (
        (1, 59),
        MissingNulTerminator(table="original", index=1, expected_nul_at=60),
      ),
      (
        (1, 67),
        OffsetOutOfBounds(
          table="original",
          index=1,
          offset=67,
          length=1,
          file_len=68,
        ),
      ),
    ]
    for (descriptor, expected) in second_row_cases {
      let bytes = t1a_wb_two_rows(
        [(1, 60), descriptor],
        [(1, 64), (1, 66)],
        order~,
      )
      assert_eq(
        t1a_wb_entry(bytes, Original, 1),
        Some(expected),
        msg="W02 seed=0 sample=\{sample} digest=\{t1a_wb_digest(bytes)} index1",
      )
      executed += 1
      sample += 1
    }
  }
  println("T1A_COUNT|W02-reader-boundaries|seed=0|executed=\{executed}")
  assert_eq(executed, 2 * (1 + 3 + 7 + 2), msg="W02 executed")
}

///|
test "T1A W03 metadata headline and entry slices stay byte exact" {
  let header = b"Language: en\r\nContent-Type: text/plain\r\n"
  let bytes = catalog_bytes([(b"", header), (b"a", b"A")])
  let parsed = parse_mo(bytes)
  let raw = read_header(bytes)
  assert_eq(raw.orig_tab_offset, 28, msg="W03 original table")
  assert_eq(raw.trans_tab_offset, 44, msg="W03 translation table")
  assert_eq(
    read_string(bytes, raw, Translation, 0).to_owned(),
    header,
    msg="W03 raw header slice",
  )
  assert_eq(
    parsed.metadata.raw_header,
    Some("Language: en\r\nContent-Type: text/plain\r\n"),
  )
  assert_eq(parsed.metadata.charset, None, msg="W03 charset absent")
  assert_eq(parsed.entries[1].key_bytes, b"a", msg="W03 key slice")
  assert_eq(parsed.entries[1].trans_bytes, b"A", msg="W03 translation slice")
  println("T1A_COUNT|W03-metadata-slices|seed=0|executed=1")
}
