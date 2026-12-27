// T1A deterministic property tests.
//
// This file is a black-box test of the root package. It carries the single
// shared, test-private generator used by both property groups: a fixed-seed
// SplitMix64 PRNG and a minimal MO byte builder. Every helper is private (no
// `pub`), so the public API of `LP-XXX/moonmo`, `mo`, `plural`, `fs` and
// `adapters/moonpug` cannot change.
//
// A1 drives the real `@mo.parse_mo` entry to check binary layout, table
// ranges, terminators, key order and charset rules. A2 drives the public
// `@moonmo.Catalog` queries against an independent linear reference model.
// Failures always print the property name, fixed seed, sample index and a
// digest of the exact input bytes, so a case can be rebuilt from this file.

///|
struct T1aRng {
  mut state : UInt64
}

///|
fn t1a_rng(seed : UInt64) -> T1aRng {
  { state: seed, }
}

///|
fn T1aRng::next(self : T1aRng) -> UInt64 {
  self.state = self.state + 0x9E3779B97F4A7C15
  let mut z = self.state
  z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9
  z = (z ^ (z >> 27)) * 0x94D049BB133111EB
  z ^ (z >> 31)
}

///|
fn T1aRng::below(self : T1aRng, bound : Int32) -> Int32 {
  if bound <= 0 {
    0
  } else {
    (self.next() % bound.to_uint64()).to_int()
  }
}

///|
fn T1aRng::bytes(self : T1aRng, len : Int32) -> Bytes {
  let buffer = Buffer()
  for _ in 0..<len {
    buffer.write_byte((self.next() % 256).to_byte())
  }
  buffer.to_bytes()
}

///|
fn T1aRng::word(self : T1aRng) -> UInt32 {
  self.next().to_uint()
}

///|
fn T1aRng::ascii_char(self : T1aRng, low : Int32, high : Int32) -> Char {
  (low + self.below(high - low + 1)).to_byte().to_char()
}

///|
fn T1aRng::ascii(self : T1aRng, len : Int32) -> String {
  let builder = StringBuilder()
  for _ in 0..<len {
    builder.write_char(self.ascii_char(1, 127))
  }
  builder.to_string()
}

///|
fn t1a_hex64(value : UInt64) -> String {
  let text = value.to_string(radix=16)
  let padding = StringBuilder()
  for _ in 0..<(16 - text.length()) {
    padding.write_string("0")
  }
  padding.to_string() + text
}

///|
fn t1a_digest(bytes : BytesView) -> String {
  let mut hash : UInt64 = 0xCBF29CE484222325
  for byte in bytes {
    hash = (hash ^ byte.to_uint64()) * 0x100000001B3
  }
  t1a_hex64(hash)
}

///|
fn t1a_fail(
  property : String,
  seed : UInt64,
  sample : Int32,
  bytes : BytesView,
  detail : String,
) -> Unit raise {
  fail(
    "\{property} seed=\{seed} sample=\{sample} digest=\{t1a_digest(bytes)}: \{detail}",
  )
}

///|
fn t1a_note(property : String, seed : UInt64, executed : Int32) -> Unit {
  println("T1A_COUNT|\{property}|seed=\{seed}|executed=\{executed}")
}

///|
// Test-local expectation, so every property can state the exact error variant
// and every diagnostic field without constructing read-only `MoError` values.
enum T1aExpect {
  EOk
  ETruncated(Int32)
  EBadMagic(UInt32)
  EBadRevision(UInt32, UInt32)
  ETableRange(String, UInt64, UInt64, Int32)
  EOffsetOob(String, Int32, UInt64, UInt64, Int32)
  ENulMissing(String, Int32, UInt64)
  EUnsorted(Int32)
  EDuplicate(Int32)
  EPluralNul(Int32, Int32)
  ECharset(String)
  EInvalidUtf8(String, Int32, Int32)
}

///|
fn t1a_describe(expected : T1aExpect) -> String {
  match expected {
    EOk => "success"
    ETruncated(len) => "TruncatedHeader(actual_len=\{len})"
    EBadMagic(magic) => "InvalidMagic(magic=0x\{t1a_hex64(magic.to_uint64())})"
    EBadRevision(major, minor) => "UnsupportedRevision(\{major}, \{minor})"
    ETableRange(table, offset, byte_len, file_len) =>
      "InvalidTableRange(table=\{table}, offset=\{offset}, byte_len=\{byte_len}, file_len=\{file_len})"
    EOffsetOob(table, index, offset, length, file_len) =>
      "OffsetOutOfBounds(table=\{table}, index=\{index}, offset=\{offset}, length=\{length}, file_len=\{file_len})"
    ENulMissing(table, index, at) =>
      "MissingNulTerminator(table=\{table}, index=\{index}, expected_nul_at=\{at})"
    EUnsorted(index) => "UnsortedOriginalTable(index=\{index})"
    EDuplicate(index) => "DuplicateOriginalKey(index=\{index})"
    EPluralNul(index, count) =>
      "MalformedPluralOriginal(index=\{index}, nul_count=\{count})"
    ECharset(label) => "UnsupportedCharset(declared=\{label})"
    EInvalidUtf8(table, index, offset) =>
      "InvalidUtf8(table=\{table}, index=\{index}, byte_offset=\{offset})"
  }
}

///|
fn t1a_matches(actual : @mo.MoError?, expected : T1aExpect) -> Bool {
  match (actual, expected) {
    (None, EOk) => true
    (Some(TruncatedHeader(actual_len=got)), ETruncated(want)) => got == want
    (Some(InvalidMagic(magic=got)), EBadMagic(want)) => got == want
    (
      Some(UnsupportedRevision(major=got_major, minor=got_minor)),
      EBadRevision(want_major, want_minor),
    ) => got_major == want_major && got_minor == want_minor
    (
      Some(
        InvalidTableRange(
          table=got_table,
          offset=got_offset,
          byte_len=got_byte_len,
          file_len=got_file_len,
        ),
      ),
      ETableRange(want_table, want_offset, want_byte_len, want_file_len),
    ) =>
      got_table == want_table &&
      got_offset == want_offset &&
      got_byte_len == want_byte_len &&
      got_file_len == want_file_len
    (
      Some(
        OffsetOutOfBounds(
          table=got_table,
          index=got_index,
          offset=got_offset,
          length=got_length,
          file_len=got_file_len,
        ),
      ),
      EOffsetOob(
        want_table,
        want_index,
        want_offset,
        want_length,
        want_file_len,
      ),
    ) =>
      got_table == want_table &&
      got_index == want_index &&
      got_offset == want_offset &&
      got_length == want_length &&
      got_file_len == want_file_len
    (
      Some(
        MissingNulTerminator(
          table=got_table,
          index=got_index,
          expected_nul_at=got_at,
        ),
      ),
      ENulMissing(want_table, want_index, want_at),
    ) => got_table == want_table && got_index == want_index && got_at == want_at
    (Some(UnsortedOriginalTable(index=got)), EUnsorted(want)) => got == want
    (Some(DuplicateOriginalKey(index=got)), EDuplicate(want)) => got == want
    (
      Some(MalformedPluralOriginal(index=got_index, nul_count=got_count)),
      EPluralNul(want_index, want_count),
    ) => got_index == want_index && got_count == want_count
    (Some(UnsupportedCharset(declared=got)), ECharset(want)) => got == want
    (
      Some(
        InvalidUtf8(table=got_table, index=got_index, byte_offset=got_offset),
      ),
      EInvalidUtf8(want_table, want_index, want_offset),
    ) =>
      got_table == want_table &&
      got_index == want_index &&
      got_offset == want_offset
    _ => false
  }
}

///|
fn t1a_parse_error(bytes : Bytes) -> @mo.MoError? {
  try {
    ignore(@mo.parse_mo(bytes))
    None
  } catch {
    error => Some(error)
  }
}

///|
fn t1a_expect(
  property : String,
  seed : UInt64,
  sample : Int32,
  bytes : Bytes,
  expected : T1aExpect,
) -> Unit raise {
  let actual = t1a_parse_error(bytes)
  if !t1a_matches(actual, expected) {
    let observed = match actual {
      None => "success"
      Some(error) => "\{error}"
    }
    t1a_fail(
      property,
      seed,
      sample,
      bytes[:],
      "expected \{t1a_describe(expected)}, observed \{observed}",
    )
  }
}

///|
fn t1a_parse_ok(
  property : String,
  seed : UInt64,
  sample : Int32,
  bytes : Bytes,
) -> @mo.MoFile raise {
  match t1a_parse_error(bytes) {
    None => ()
    Some(error) =>
      t1a_fail(
        property,
        seed,
        sample,
        bytes[:],
        "expected success, observed \{error}",
      )
  }
  @mo.parse_mo(bytes)
}

///|
fn t1a_write_word(big : Bool, buffer : Buffer, value : UInt32) -> Unit {
  if big {
    buffer.write_uint_be(value)
  } else {
    buffer.write_uint_le(value)
  }
}

///|
fn t1a_words(big : Bool, values : Array[UInt32]) -> Bytes {
  let buffer = Buffer()
  for value in values {
    t1a_write_word(big, buffer, value)
  }
  buffer.to_bytes()
}

///|
fn t1a_omitted(
  omit_nul : Array[(Int32, Int32)],
  table : Int32,
  index : Int32,
) -> Bool {
  for (which, row) in omit_nul {
    if which == table && row == index {
      return true
    }
  }
  false
}

///|
// Canonical layout: header at 0, original table at 28, translation table
// right after it, then payload strings, then an optional hash table. Every
// descriptor normally gets a trailing NUL; `omit_nul` drops selected ones.
fn t1a_directory(
  entries : Array[(Bytes, Bytes)],
  big~ : Bool = false,
  revision~ : UInt32 = 0,
  omit_nul~ : Array[(Int32, Int32)] = [],
  hash_values~ : Array[UInt32] = [],
) -> Bytes {
  let count = entries.length()
  let original_start = 28
  let translation_start = 28 + 8 * count
  let payload_start = 28 + 16 * count
  let original_table = Buffer()
  let translation_table = Buffer()
  let payload = Buffer()
  for index in 0..<count {
    let (original, translation) = entries[index]
    let original_offset = payload_start + payload.length()
    t1a_write_word(big, original_table, original.length().reinterpret_as_uint())
    t1a_write_word(big, original_table, original_offset.reinterpret_as_uint())
    payload.write_bytesview(original)
    if !t1a_omitted(omit_nul, 0, index) {
      payload.write_byte(0)
    }
    let translation_offset = payload_start + payload.length()
    t1a_write_word(
      big,
      translation_table,
      translation.length().reinterpret_as_uint(),
    )
    t1a_write_word(
      big,
      translation_table,
      translation_offset.reinterpret_as_uint(),
    )
    payload.write_bytesview(translation)
    if !t1a_omitted(omit_nul, 1, index) {
      payload.write_byte(0)
    }
  }
  let hash_size = hash_values.length()
  let hash_offset = if hash_size == 0 {
    0
  } else {
    payload_start + payload.length()
  }
  let hash_table = Buffer()
  for value in hash_values {
    t1a_write_word(big, hash_table, value)
  }
  let header = t1a_words(big, [
    0x950412DE,
    revision,
    count.reinterpret_as_uint(),
    original_start.reinterpret_as_uint(),
    translation_start.reinterpret_as_uint(),
    hash_size.reinterpret_as_uint(),
    hash_offset.reinterpret_as_uint(),
  ])
  header +
  original_table.to_bytes() +
  translation_table.to_bytes() +
  payload.to_bytes() +
  hash_table.to_bytes()
}

///|
// Fully explicit image: the caller supplies every header word, every
// descriptor and the payload, so bad ranges, offsets and terminators can be
// isolated one field at a time.
fn t1a_custom(
  count~ : UInt32,
  original_start~ : UInt32,
  translation_start~ : UInt32,
  hash_size~ : UInt32 = 0,
  hash_offset~ : UInt32 = 0,
  revision~ : UInt32 = 0,
  big~ : Bool = false,
  original_desc~ : Array[(UInt32, UInt32)],
  translation_desc~ : Array[(UInt32, UInt32)],
  payload~ : Bytes,
) -> Bytes {
  let original_table = Buffer()
  for (length, offset) in original_desc {
    t1a_write_word(big, original_table, length)
    t1a_write_word(big, original_table, offset)
  }
  let translation_table = Buffer()
  for (length, offset) in translation_desc {
    t1a_write_word(big, translation_table, length)
    t1a_write_word(big, translation_table, offset)
  }
  let header = t1a_words(big, [
    0x950412DE, revision, count, original_start, translation_start, hash_size, hash_offset,
  ])
  header + original_table.to_bytes() + translation_table.to_bytes() + payload
}

///|
fn t1a_compare(left : Bytes, right : Bytes) -> Int32 {
  let common = left.length().min(right.length())
  for index in 0..<common {
    let a = left[index].to_int()
    let b = right[index].to_int()
    if a != b {
      return a - b
    }
  }
  left.length() - right.length()
}

///|
fn t1a_lookup_key(original : Bytes) -> Bytes {
  match original.find(b"\x00") {
    Some(position) => original[:position].to_owned()
    None => original
  }
}

///|
fn t1a_nul_count(original : Bytes) -> Int32 {
  let mut count = 0
  for byte in original {
    if byte == 0 {
      count += 1
    }
  }
  count
}

///|
fn t1a_sorted_entries(entries : Array[(Bytes, Bytes)]) -> Array[(Bytes, Bytes)] {
  let result = entries.copy()
  result.sort_by(fn(left, right) {
    t1a_compare(t1a_lookup_key(left.0), t1a_lookup_key(right.0))
  })
  result
}

///|
fn t1a_le_word(bytes : Bytes) -> UInt32 {
  bytes[0].to_uint() |
  (bytes[1].to_uint() << 8) |
  (bytes[2].to_uint() << 16) |
  (bytes[3].to_uint() << 24)
}

///|
fn t1a_row_offsets(
  entries : Array[(Bytes, Bytes)],
) -> Array[(Int32, Int32, Int32, Int32)] {
  let mut running = 28 + 16 * entries.length()
  let result = []
  for (original, translation) in entries {
    let original_offset = running
    running = running + original.length() + 1
    let translation_offset = running
    running = running + translation.length() + 1
    result.push(
      (
        original.length(),
        original_offset,
        translation.length(),
        translation_offset,
      ),
    )
  }
  result
}

///|
fn t1a_payload_length(entries : Array[(Bytes, Bytes)]) -> Int32 {
  let mut total = 0
  for (original, translation) in entries {
    total = total + original.length() + translation.length() + 2
  }
  total
}

///|
// Reference model for every prefix of a canonical directory: header length,
// table ranges, then the first descriptor whose declared end is not before
// the cut (the reader needs one byte of NUL inside the file), then the hash
// range check that runs before any descriptor is read.
fn t1a_prefix_expected(
  entries : Array[(Bytes, Bytes)],
  cut : Int32,
  hash_size : Int32,
) -> T1aExpect {
  if cut < 28 {
    return ETruncated(cut)
  }
  let count = entries.length()
  let table_bytes = 8 * count
  if count > 0 && cut < 28 + table_bytes {
    return ETableRange("original", 28, table_bytes.to_uint64(), cut)
  }
  if count > 0 && cut < 28 + 2 * table_bytes {
    return ETableRange(
      "translation",
      (28 + table_bytes).to_uint64(),
      table_bytes.to_uint64(),
      cut,
    )
  }
  let payload_start = 28 + 16 * count
  let hash_offset = payload_start + t1a_payload_length(entries)
  if hash_size > 0 && cut < hash_offset + 4 * hash_size {
    return ETableRange(
      "hash",
      hash_offset.to_uint64(),
      (4 * hash_size).to_uint64(),
      cut,
    )
  }
  let rows = t1a_row_offsets(entries)
  for index in 0..<rows.length() {
    let (original_len, original_offset, translation_len, translation_offset) = rows[index]
    if original_offset + original_len >= cut {
      return EOffsetOob(
        "original",
        index,
        original_offset.to_uint64(),
        original_len.to_uint64(),
        cut,
      )
    }
    if translation_offset + translation_len >= cut {
      return EOffsetOob(
        "translation",
        index,
        translation_offset.to_uint64(),
        translation_len.to_uint64(),
        cut,
      )
    }
  }
  EOk
}

///|
test "T1A P01 header truncation lengths 0..27 are exact" {
  let property = "P01-truncated-header"
  let seed : UInt64 = 0xA1010001
  let rng = t1a_rng(seed)
  let mut executed = 0
  let mut sample = 0
  for len in 0..<28 {
    for bytes in [Bytes::make(len, 0), rng.bytes(len)] {
      t1a_expect(property, seed, sample, bytes, ETruncated(len))
      executed += 1
      sample += 1
    }
  }
  t1a_note(property, seed, executed)
  assert_eq(executed, 56, msg="P01 executed")
}

///|
test "T1A P02 random bytes and every prefix of valid layouts" {
  let property = "P02-prefixes"
  let seed : UInt64 = 0xA1020002
  let rng = t1a_rng(seed)
  let mut executed = 0
  let mut sample = 0
  // Random byte strings: either a fully validated parse or a typed MoError.
  for _ in 0..<160 {
    let len = rng.below(120)
    let bytes = rng.bytes(len)
    match t1a_parse_error(bytes) {
      None => {
        let file = t1a_parse_ok(property, seed, sample, bytes)
        let count = file.header.num_strings.reinterpret_as_int()
        assert_eq(file.entries.length(), count, msg="P02 random entry count")
        for index in 1..<count {
          let order = t1a_compare(
            t1a_lookup_key(file.entries[index - 1].key_bytes),
            t1a_lookup_key(file.entries[index].key_bytes),
          )
          assert_true(order < 0, msg="P02 random keys sorted")
        }
      }
      Some(_) => ()
    }
    executed += 1
    sample += 1
  }
  // Every prefix of three valid layouts, including every structural boundary.
  let header = b"Content-Type: text/plain; charset=UTF-8\nPlural-Forms: nplurals=2; plural=(n != 1);\n"
  let with_header : Array[(Bytes, Bytes)] = [
    (b"", header),
    (b"a", b"A"),
    (b"lamp\x00lamps", b"one\x00many"),
  ]
  let no_header : Array[(Bytes, Bytes)] = [
    (b"a", b"A"),
    (b"b", b"B"),
    (b"ctx\x04x", b"CX"),
    (b"z", b"Z"),
  ]
  let hash_values : Array[UInt32] = [
    rng.word(),
    rng.word(),
    rng.word(),
    rng.word(),
    rng.word(),
  ]
  let images = [
    (with_header, t1a_directory(with_header, hash_values=[]), 0),
    (with_header, t1a_directory(with_header, big=true, hash_values~), 5),
    (no_header, t1a_directory(no_header, hash_values~), 5),
  ]
  let mut prefix_total = 0
  for (entries, bytes, hash_size) in images {
    prefix_total += bytes.length() + 1
    for cut in 0..<=bytes.length() {
      let expected = t1a_prefix_expected(entries, cut, hash_size)
      t1a_expect(property, seed, sample, bytes[:cut].to_owned(), expected)
      executed += 1
      sample += 1
    }
  }
  t1a_note(property, seed, executed)
  assert_eq(executed, 160 + prefix_total, msg="P02 executed")
}

///|
test "T1A P03 magic and revision variants" {
  let property = "P03-magic-revision"
  let seed : UInt64 = 0xA1030003
  let rng = t1a_rng(seed)
  let mut executed = 0
  let mut sample = 0
  for _ in 0..<96 {
    let mut first = rng.bytes(4)
    while first == b"\xde\x12\x04\x95" || first == b"\x95\x04\x12\xde" {
      first = rng.bytes(4)
    }
    let bytes = first + rng.bytes(24)
    t1a_expect(property, seed, sample, bytes, EBadMagic(t1a_le_word(first)))
    executed += 1
    sample += 1
  }
  for big in [false, true] {
    for revision in [1U, 0x10000U, 0x10001U, 0x20000U, 0xFFFFFFFFU] {
      let bytes = t1a_words(big, [0x950412DE, revision, 0, 0, 0, 0, 0])
      t1a_expect(
        property,
        seed,
        sample,
        bytes,
        EBadRevision(revision >> 16, revision & 0xFFFF),
      )
      executed += 1
      sample += 1
    }
    let mut random_revisions = 0
    while random_revisions < 32 {
      let revision = rng.word()
      if revision == 0 {
        continue
      }
      let bytes = t1a_words(big, [0x950412DE, revision, 0, 0, 0, 0, 0])
      t1a_expect(
        property,
        seed,
        sample,
        bytes,
        EBadRevision(revision >> 16, revision & 0xFFFF),
      )
      executed += 1
      sample += 1
      random_revisions += 1
    }
    let empty = t1a_words(big, [0x950412DE, 0, 0, 0, 0, 0, 0])
    t1a_expect(property, seed, sample, empty, EOk)
    executed += 1
    sample += 1
  }
  t1a_note(property, seed, executed)
  assert_eq(executed, 96 + 2 * 38, msg="P03 executed")
}

///|
test "T1A P04 table ranges and 64-bit multiplication" {
  let property = "P04-table-range"
  let seed : UInt64 = 0xA1040004
  let rng = t1a_rng(seed)
  let mut executed = 0
  let mut sample = 0
  for big in [false, true] {
    for count in [1, 2, 7] {
      let byte_len = (8 * count).to_uint64()
      for offset in [0U, 1U, 27U] {
        let bytes = t1a_words(big, [
          0x950412DE,
          0,
          count.reinterpret_as_uint(),
          offset,
          0,
          0,
          0,
        ])
        t1a_expect(
          property,
          seed,
          sample,
          bytes,
          ETableRange("original", offset.to_uint64(), byte_len, 28),
        )
        executed += 1
        sample += 1
      }
    }
    let overflow = t1a_words(big, [0x950412DE, 0, 0xFFFFFFFF, 28, 0, 0, 0])
    t1a_expect(
      property,
      seed,
      sample,
      overflow,
      ETableRange("original", 28, 34359738360, 28),
    )
    executed += 1
    sample += 1
    for count in [1, 2, 5] {
      let byte_len = (8 * count).to_uint64()
      let file_len = 28 + 8 * count
      for offset in [0U, 27U, 29U, 0xFFFFFFFFU] {
        let bytes = t1a_custom(
          count=count.reinterpret_as_uint(),
          original_start=28,
          translation_start=offset,
          original_desc=[],
          translation_desc=[],
          payload=Bytes::make(8 * count, 0),
        )
        t1a_expect(
          property,
          seed,
          sample,
          bytes,
          ETableRange("translation", offset.to_uint64(), byte_len, file_len),
        )
        executed += 1
        sample += 1
      }
    }
    for count in [1, 3] {
      let file_len = 28 + 16 * count
      let hash_cases : Array[(UInt32, UInt32, UInt64)] = [
        (0, 1, 4),
        (27, 1, 4),
        ((28 + 16 * count).reinterpret_as_uint(), 1, 4),
        (28, 0xFFFFFFFF, 17179869180),
      ]
      for (hash_offset, hash_size, byte_len) in hash_cases {
        let bytes = t1a_custom(
          count=count.reinterpret_as_uint(),
          original_start=28,
          translation_start=(28 + 8 * count).reinterpret_as_uint(),
          hash_size~,
          hash_offset~,
          original_desc=[],
          translation_desc=[],
          payload=Bytes::make(16 * count, 0),
        )
        t1a_expect(
          property,
          seed,
          sample,
          bytes,
          ETableRange("hash", hash_offset.to_uint64(), byte_len, file_len),
        )
        executed += 1
        sample += 1
      }
    }
    // N=0 skips every table range check, even with nonsense offsets.
    let empty = t1a_words(big, [
      0x950412DE, 0, 0, 0xFFFFFFFF, 0xFFFFFFFF, 0, 0xFFFFFFFF,
    ])
    t1a_expect(property, seed, sample, empty, EOk)
    executed += 1
    sample += 1
    // A revision is validated before any table word is interpreted.
    for _ in 0..<8 {
      let revision = rng.word() | 1
      let bytes = t1a_words(big, [0x950412DE, revision, 0xFFFFFFFF, 0, 0, 0, 0])
      t1a_expect(
        property,
        seed,
        sample,
        bytes,
        EBadRevision(revision >> 16, revision & 0xFFFF),
      )
      executed += 1
      sample += 1
    }
  }
  t1a_note(property, seed, executed)
  assert_eq(executed, 2 * (9 + 1 + 12 + 8 + 1 + 8), msg="P04 executed")
}

///|
fn t1a_descriptors3() -> Array[(UInt32, UInt32)] {
  let payload_start = 28 + 16 * 3
  [
    (1, payload_start.reinterpret_as_uint()),
    (1, (payload_start + 4).reinterpret_as_uint()),
    (1, (payload_start + 8).reinterpret_as_uint()),
  ]
}

///|
test "T1A P05 descriptor offsets, end boundary and 32-bit wrap" {
  let property = "P05-descriptor"
  let seed : UInt64 = 0xA1050005
  let mut executed = 0
  let mut sample = 0
  let payload = b"A\x00a\x00B\x00b\x00C\x00c\x00"
  let payload_start = 28 + 16 * 3
  let file_len = payload_start + payload.length()
  let original = t1a_descriptors3()
  let translation : Array[(UInt32, UInt32)] = [
    (1, (payload_start + 2).reinterpret_as_uint()),
    (1, (payload_start + 6).reinterpret_as_uint()),
    (1, (payload_start + 10).reinterpret_as_uint()),
  ]
  for big in [false, true] {
    for table in [0, 1] {
      for index in 0..<3 {
        let row_offset = payload_start + 2 * index
        let row_length = if table == 0 { 1 } else { 1 }
        let cases : Array[(UInt32, UInt32)] = [
          (row_length.reinterpret_as_uint(), 0),
          (row_length.reinterpret_as_uint(), 1),
          (row_length.reinterpret_as_uint(), 27),
          (
            row_length.reinterpret_as_uint(),
            (file_len - row_length).reinterpret_as_uint(),
          ),
          (
            row_length.reinterpret_as_uint(),
            (file_len - row_length + 1).reinterpret_as_uint(),
          ),
          (0xFFFFFFFF, row_offset.reinterpret_as_uint()),
          (4, 0xFFFFFFFE),
        ]
        for (length, offset) in cases {
          let original_desc = original.copy()
          let translation_desc = translation.copy()
          if table == 0 {
            original_desc[index] = (length, offset)
          } else {
            translation_desc[index] = (length, offset)
          }
          let bytes = t1a_custom(
            big~,
            count=3,
            original_start=28,
            translation_start=(28 + 8 * 3).reinterpret_as_uint(),
            original_desc~,
            translation_desc~,
            payload~,
          )
          let name = if table == 0 { "original" } else { "translation" }
          t1a_expect(
            property,
            seed,
            sample,
            bytes,
            EOffsetOob(
              name,
              index,
              offset.to_uint64(),
              length.to_uint64(),
              file_len,
            ),
          )
          executed += 1
          sample += 1
        }
      }
    }
  }
  t1a_note(property, seed, executed)
  assert_eq(executed, 2 * 2 * 3 * 7, msg="P05 executed")
}

///|
test "T1A P06 missing NUL terminators everywhere" {
  let property = "P06-missing-nul"
  let seed : UInt64 = 0xA1060006
  let mut executed = 0
  let mut sample = 0
  let count = 3
  let payload_start = 28 + 16 * count
  for big in [false, true] {
    for table in [0, 1] {
      for index in 0..<count {
        for length in [0, 1, 2] {
          let offset = payload_start +
            4 * index +
            (if table == 0 { 0 } else { 2 })
          if length == 2 && table == 1 && index == 2 {
            // end would reach EOF and the range check wins; covered by P05.
            continue
          }
          let data : Array[Byte] = []
          for position in 0..<12 {
            if position % 2 == 1 {
              data.push(0)
            } else {
              data.push((65 + position / 2).to_byte())
            }
          }
          data[offset - payload_start + length] = b'X'
          let payload = Bytes::from_array(data)
          let original : Array[(UInt32, UInt32)] = []
          let translation : Array[(UInt32, UInt32)] = []
          for row in 0..<count {
            original.push((1, (payload_start + 4 * row).reinterpret_as_uint()))
            translation.push(
              (1, (payload_start + 4 * row + 2).reinterpret_as_uint()),
            )
          }
          if table == 0 {
            original[index] = (
              length.reinterpret_as_uint(),
              offset.reinterpret_as_uint(),
            )
          } else {
            translation[index] = (
              length.reinterpret_as_uint(),
              offset.reinterpret_as_uint(),
            )
          }
          let bytes = t1a_custom(
            big~,
            count=count.reinterpret_as_uint(),
            original_start=28,
            translation_start=(28 + 8 * count).reinterpret_as_uint(),
            original_desc=original,
            translation_desc=translation,
            payload~,
          )
          let name = if table == 0 { "original" } else { "translation" }
          t1a_expect(
            property,
            seed,
            sample,
            bytes,
            ENulMissing(name, index, (offset + length).to_uint64()),
          )
          executed += 1
          sample += 1
        }
      }
    }
  }
  t1a_note(property, seed, executed)
  assert_eq(executed, 2 * 17, msg="P06 executed")
}

///|
fn t1a_first_unsorted(rows : Array[(Bytes, Bytes)]) -> Int32 {
  for index in 1..<rows.length() {
    if t1a_compare(
        t1a_lookup_key(rows[index - 1].0),
        t1a_lookup_key(rows[index].0),
      ) >
      0 {
      return index
    }
  }
  -1
}

///|
test "T1A P07 unsorted keys at every position" {
  let property = "P07-unsorted"
  let seed : UInt64 = 0xA1070007
  let mut executed = 0
  let mut sample = 0
  let base : Array[(Bytes, Bytes)] = [
    (b"a", b"A"),
    (b"b", b"B"),
    (b"c", b"C"),
    (b"d", b"D"),
  ]
  let cases : Array[Array[(Bytes, Bytes)]] = []
  for (left, right) in [(0, 1), (1, 2), (2, 3), (0, 3), (1, 3)] {
    let rows = base.copy()
    let saved = rows[left]
    rows[left] = rows[right]
    rows[right] = saved
    cases.push(rows)
  }
  let reversed = base.rev()
  cases.push(reversed)
  let moved = [base[0], base[2], base[1], base[3]]
  cases.push(moved)
  let with_header : Array[(Bytes, Bytes)] = [
    (b"", b"Language: en\n"),
    (b"a", b"A"),
    (b"b", b"B"),
    (b"c", b"C"),
  ]
  cases.push([with_header[0], with_header[1], with_header[3], with_header[2]])
  let plural : Array[(Bytes, Bytes)] = [
    (b"a\x00as", b"A"),
    (b"b\x00bs", b"B"),
    (b"c\x00cs", b"C"),
  ]
  cases.push([plural[1], plural[0], plural[2]])
  let contexts : Array[(Bytes, Bytes)] = [
    (b"a\x04x", b"AX"),
    (b"a\x04y", b"AY"),
    (b"b", b"B"),
  ]
  cases.push([contexts[0], contexts[2], contexts[1]])
  for rows in cases {
    let expected = t1a_first_unsorted(rows)
    assert_true(expected > 0, msg="P07 case must be unsorted")
    for big in [false, true] {
      let bytes = t1a_directory(rows, big~)
      t1a_expect(property, seed, sample, bytes, EUnsorted(expected))
      executed += 1
      sample += 1
    }
  }
  t1a_note(property, seed, executed)
  assert_eq(executed, cases.length() * 2, msg="P07 executed")
}

///|
test "T1A P08 duplicate keys including shared singular prefixes" {
  let property = "P08-duplicate"
  let seed : UInt64 = 0xA1080008
  let mut executed = 0
  let mut sample = 0
  let base : Array[(Bytes, Bytes)] = [(b"a", b"A"), (b"b", b"B"), (b"c", b"C")]
  let first = base.copy()
  first[1] = (b"a", b"B2")
  let middle = base.copy()
  middle[2] = (b"b", b"C2")
  let shared = [(b"k\x00ks", b"A"), (b"k", b"B")]
  let shared_plural = [(b"x\x00aa", b"A"), (b"x\x00zz", b"B")]
  let with_header : Array[(Bytes, Bytes)] = [
    (b"", b"Language: en\n"),
    (b"a", b"A"),
    (b"b", b"B"),
  ]
  let header_dup = with_header.copy()
  header_dup[2] = (b"a", b"B2")
  let four : Array[(Bytes, Bytes)] = [
    (b"a", b"A"),
    (b"b", b"B"),
    (b"c", b"C"),
    (b"d", b"D"),
  ]
  four[3] = (b"c", b"D2")
  let cases : Array[(Array[(Bytes, Bytes)], Int32)] = [
    (first, 1),
    (middle, 2),
    (shared, 1),
    (shared_plural, 1),
    (header_dup, 2),
    (four, 3),
  ]
  for (rows, index) in cases {
    for big in [false, true] {
      let bytes = t1a_directory(rows, big~)
      t1a_expect(property, seed, sample, bytes, EDuplicate(index))
      executed += 1
      sample += 1
    }
  }
  t1a_note(property, seed, executed)
  assert_eq(executed, cases.length() * 2, msg="P08 executed")
}

///|
test "T1A P09 malformed plural originals with exact index and count" {
  let property = "P09-plural-nul"
  let seed : UInt64 = 0xA1090009
  let mut executed = 0
  let mut sample = 0
  let base : Array[(Bytes, Bytes)] = [(b"a", b"A"), (b"b", b"B"), (b"c", b"C")]
  let at_zero : Array[(Bytes, Bytes)] = [
    (b"\x00x\x00y", b"Header"),
    (b"b", b"B"),
    (b"c", b"C"),
  ]
  let at_one = base.copy()
  at_one[1] = (b"b\x00x\x00y", b"B")
  let at_two = base.copy()
  at_two[2] = (b"c\x00x\x00y\x00z", b"C")
  let four = base.copy()
  four[1] = (b"b\x00w\x00x\x00y\x00z", b"B")
  let unsorted_nul : Array[(Bytes, Bytes)] = [
    (b"b\x00x\x00y", b"B"),
    (b"a", b"A"),
  ]
  let cases : Array[(Array[(Bytes, Bytes)], Int32, Int32)] = [
    (at_zero, 0, 2),
    (at_one, 1, 2),
    (at_two, 2, 3),
    (four, 1, 4),
    (unsorted_nul, 0, 2),
  ]
  for (rows, index, nul_count) in cases {
    assert_eq(
      t1a_nul_count(rows[index].0),
      nul_count,
      msg="P09 declared NUL count",
    )
    for big in [false, true] {
      let bytes = t1a_directory(rows, big~)
      t1a_expect(property, seed, sample, bytes, EPluralNul(index, nul_count))
      executed += 1
      sample += 1
    }
  }
  t1a_note(property, seed, executed)
  assert_eq(executed, cases.length() * 2, msg="P09 executed")
}

///|
fn t1a_new_key(
  rng : T1aRng,
  used : Map[String, Bool],
  length : Int32,
) -> String {
  let mut candidate = rng.ascii(length)
  let mut searching = true
  while searching {
    if used.get(candidate) is None {
      searching = false
    } else {
      candidate = rng.ascii(length)
    }
  }
  used[candidate] = true
  candidate
}

///|
test "T1A P10 undeclared ASCII directories round-trip exactly" {
  let property = "P10-undeclared-ascii"
  let seed : UInt64 = 0xA1100010
  let rng = t1a_rng(seed)
  let mut executed = 0
  let mut sample = 0
  let headers : Array[Bytes?] = [
    None,
    Some(b"Language: en\n"),
    Some(b"Language: fr\r\nMIME-Version: 1.0\r\n"),
    Some(b"Project-Id-Version: moonmo\nX-Empty:\n\n"),
    Some(b"Content-Type: text/plain\n"),
  ]
  for header in headers {
    for count in [0, 1, 2, 5, 17, 64] {
      let used : Map[String, Bool] = Map([])
      let rows : Array[(Bytes, Bytes)] = []
      if header is Some(bytes) {
        rows.push((b"", bytes))
      }
      let specials = if count >= 2 {
        ["\u0001low", "\u007fhigh"]
      } else if count == 1 {
        ["\u0001low"]
      } else {
        []
      }
      for special in specials {
        used[special] = true
        let bytes = @utf8.encode(special)
        rows.push((bytes, if special == "\u0001low" { b"\x7f" } else { b"" }))
      }
      let mut made = specials.length()
      while made < count {
        let key = t1a_new_key(rng, used, 1 + rng.below(4))
        let bytes = @utf8.encode(key)
        if made % 5 == 0 && count > 1 {
          rows.push((bytes + b"\x00" + bytes + b"s", b"one\x00many"))
        } else {
          rows.push((bytes, if made % 7 == 0 { b"" } else { b"T" + bytes }))
        }
        made += 1
      }
      let sorted = t1a_sorted_entries(rows)
      let bytes = t1a_directory(sorted)
      let file = t1a_parse_ok(property, seed, sample, bytes)
      match header {
        None =>
          assert_eq(file.metadata.raw_header, None, msg="P10 header absent")
        Some(raw) =>
          assert_eq(
            file.metadata.raw_header,
            Some(@utf8.decode(raw[:])),
            msg="P10 raw header",
          )
      }
      assert_eq(file.metadata.charset, None, msg="P10 charset absent")
      assert_eq(file.entries.length(), sorted.length(), msg="P10 entry count")
      for index in 0..<sorted.length() {
        let (original, translation) = sorted[index]
        let entry = file.entries[index]
        let key = t1a_lookup_key(original)
        assert_eq(entry.key_bytes, key, msg="P10 key bytes")
        match original.find(b"\x00") {
          Some(position) =>
            assert_eq(
              entry.plural_orig_bytes,
              Some(original[position + 1:].to_owned()),
              msg="P10 plural original",
            )
          None =>
            assert_eq(
              entry.plural_orig_bytes,
              None,
              msg="P10 no plural original",
            )
        }
        assert_eq(entry.trans_bytes, translation, msg="P10 translation bytes")
      }
      let catalog = @moonmo.Catalog::from_bytes(bytes)
      assert_eq(catalog.len(), sorted.length(), msg="P10 catalog length")
      executed += 1
      sample += 1
    }
  }
  t1a_note(property, seed, executed)
  assert_eq(executed, 30, msg="P10 executed")
}

///|
test "T1A P11 undeclared high bytes in every segment and position" {
  let property = "P11-undeclared-high"
  let seed : UInt64 = 0xA1110011
  let mut executed = 0
  let mut sample = 0
  let reason = "unspecified (non-ASCII bytes present)"
  let headerless = b"Language: en\n"
  for index in 0..<128 {
    let high = (0x80 + index).to_byte()
    let one = Bytes::make(1, high)
    let cases : Array[Bytes] = [
      t1a_directory([(b"a" + one, b"v")]),
      t1a_directory([(b"a\x00x" + one, b"one\x00many")]),
      t1a_directory([(b"a", b"v" + one)]),
      t1a_directory([(b"a\x00as", b"one\x00x" + one)]),
      t1a_directory([(b"", b"Language: x" + one + b"\n")]),
      t1a_directory([(b"", headerless), (b"a", b"v" + one)]),
      t1a_directory([(b"", headerless), (b"a" + one, b"v")]),
    ]
    for bytes in cases {
      t1a_expect(property, seed, sample, bytes, ECharset(reason))
      executed += 1
      sample += 1
    }
  }
  t1a_note(property, seed, executed)
  assert_eq(executed, 128 * 7, msg="P11 executed")
}

///|
test "T1A P12 declared non-UTF-8 charsets are rejected and UTF-8 accepted" {
  let property = "P12-charset"
  let seed : UInt64 = 0xA1120012
  let rng = t1a_rng(seed)
  let mut executed = 0
  let mut sample = 0
  let rejected = [
    "ISO-8859-1", "GBK", "UTF-16", "CHARSET", "US-ASCII", "latin1", "utf-16le", "KOI8-R",
    "iso-8859-1", "Cp1252",
  ]
  for label in rejected {
    for
      (form, expected) in [
        ("Content-Type: text/plain; charset=" + label + "\n", label),
        ("Content-Type: text/plain; charset=\"" + label + "\"\n", label),
        (
          "Content-Type: text/plain; x-charset=UTF-8; charset=" + label + " \n",
          label,
        ),
      ] {
      for count in [0, 1, 3] {
        for big in [false, true] {
          let rows : Array[(Bytes, Bytes)] = [(b"", @utf8.encode(form))]
          for row in 0..<count {
            rows.push((@utf8.encode("k\{row}"), b"v"))
          }
          let bytes = t1a_directory(t1a_sorted_entries(rows), big~)
          t1a_expect(property, seed, sample, bytes, ECharset(expected))
          executed += 1
          sample += 1
        }
      }
    }
  }
  let alphabet : Array[Char] = [
    'a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l', 'm', 'n', 'o', 'p',
    'q', 'r', 's', 't', 'u', 'v', 'w', 'x', 'y', 'z', 'A', 'B', 'C', 'D', 'E', 'F',
    'G', 'H', 'I', 'J', 'K', 'L', 'M', 'N', 'O', 'P', 'Q', 'R', 'S', 'T', 'U', 'V',
    'W', 'X', 'Y', 'Z', '0', '1', '2', '3', '4', '5', '6', '7', '8', '9', '-', '_',
  ]
  for _ in 0..<8 {
    let builder = StringBuilder()
    for _ in 0..<(1 + rng.below(8)) {
      builder.write_char(alphabet[rng.below(alphabet.length())])
    }
    let label = builder.to_string()
    let form = "Content-Type: text/plain; charset=" + label + "\n"
    let bytes = t1a_directory([(b"", @utf8.encode(form))])
    t1a_expect(property, seed, sample, bytes, ECharset(label))
    executed += 1
    sample += 1
  }
  for label in ["UTF-8", "utf-8", "Utf8", "UTF8", "utf8"] {
    for big in [false, true] {
      let form = "Content-Type: text/plain; charset=" + label + "\n"
      let bytes = t1a_directory(
        [
          (b"", @utf8.encode(form)),
          (b"a", b"A"),
          (b"\xc3\xa9", @utf8.encode("中文 🏮")),
        ],
        big~,
      )
      let file = t1a_parse_ok(property, seed, sample, bytes)
      assert_eq(file.metadata.charset, Some(label), msg="P12 accepted label")
      assert_eq(file.entries.length(), 3, msg="P12 entry count")
      let catalog = @moonmo.Catalog::from_bytes(bytes)
      assert_eq(
        catalog.try_gettext("\u00e9"),
        Some("中文 🏮"),
        msg="P12 utf8 hit",
      )
      executed += 1
      sample += 1
    }
  }
  // A charset-looking quoted value is not a declaration.
  for
    form in [
      "Content-Type: text/plain; x-charset=GBK; charset=UTF-8\n", "Content-Type: text/plain; note=\"extra; charset=GBK\"; charset=UTF-8\n",
    ] {
    let bytes = t1a_directory([(b"", @utf8.encode(form)), (b"a", b"A")])
    let file = t1a_parse_ok(property, seed, sample, bytes)
    assert_eq(file.metadata.charset, Some("UTF-8"), msg="P12 decoy charset")
    executed += 1
    sample += 1
  }
  t1a_note(property, seed, executed)
  assert_eq(executed, 10 * 3 * 3 * 2 + 8 + 5 * 2 + 2, msg="P12 executed")
}

///|
test "T1A P13 declared UTF-8 enforces RFC 3629 at every location" {
  let property = "P13-invalid-utf8"
  let seed : UInt64 = 0xA1130013
  let mut executed = 0
  let mut sample = 0
  let header = b"Content-Type: text/plain; charset=UTF-8\n"
  let bad_sequences : Array[Bytes] = [
    b"\xff", b"\x80", b"\xc0\x80", b"\xc3(", b"\xe0\x80\x80", b"\xed\xa0\x80", b"\xf0\x9f\x92",
    b"\xf4\x90\x80\x80", b"\xf5\x80\x80\x80",
  ]
  for bad in bad_sequences {
    for big in [false, true] {
      let cases : Array[(Array[(Bytes, Bytes)], Int32, String, Int32, Int32)] = [
        ([(b"ab" + bad, b"ok")], 1, "original", 1, 2),
        ([(b"a", b"A"), (b"b" + bad, b"B")], 2, "original", 2, 1),
        ([(b"c\x00ab" + bad, b"one\x00many")], 1, "original", 1, 4),
        ([(b"a", b"xy" + bad)], 1, "translation", 1, 2),
        ([(b"a", b"A"), (b"b", b"z" + bad)], 2, "translation", 2, 1),
        ([(b"a\x00as", b"one\x00z" + bad)], 1, "translation", 1, 5),
      ]
      for (payload_rows, index, table, wanted_index, offset) in cases {
        let rows : Array[(Bytes, Bytes)] = [(b"", header)]
        for row in payload_rows {
          rows.push(row)
        }
        let bytes = t1a_directory(t1a_sorted_entries(rows), big~)
        t1a_expect(
          property,
          seed,
          sample,
          bytes,
          EInvalidUtf8(table, wanted_index, offset),
        )
        executed += 1
        sample += 1
        ignore(index)
      }
      let prefix = b"Content-Type: text/plain; charset=UTF-8\nComment: "
      let header_bytes = prefix + bad + b"\n"
      let bytes = t1a_directory([(b"", header_bytes)], big~)
      t1a_expect(
        property,
        seed,
        sample,
        bytes,
        EInvalidUtf8("translation", 0, prefix.length()),
      )
      executed += 1
      sample += 1
    }
  }
  let valid = [
    "\u007f", "\u0080", "\u07ff", "\u0800", "\ue000", "\uffff", "🏮", "𐀀",
  ]
  // The lowercase accepted spelling must enforce the same RFC 3629 rules.
  for bad in bad_sequences {
    for big in [false, true] {
      let lower_header = b"Content-Type: text/plain; charset=utf8\n"
      let bytes = t1a_directory(
        [(b"", lower_header), (b"ab" + bad, b"ok")],
        big~,
      )
      t1a_expect(property, seed, sample, bytes, EInvalidUtf8("original", 1, 2))
      executed += 1
      sample += 1
    }
  }
  for text in valid {
    for big in [false, true] {
      let bytes = t1a_directory(
        t1a_sorted_entries([
          (b"", header),
          (@utf8.encode(text), @utf8.encode(text + text)),
        ]),
        big~,
      )
      let file = t1a_parse_ok(property, seed, sample, bytes)
      assert_eq(file.entries.length(), 2, msg="P13 valid entry count")
      assert_eq(
        @utf8.decode(file.entries[1].key_bytes[:]),
        text,
        msg="P13 valid key",
      )
      assert_eq(
        @utf8.decode(file.entries[1].trans_bytes[:]),
        text + text,
        msg="P13 valid translation",
      )
      executed += 1
      sample += 1
    }
  }
  t1a_note(property, seed, executed)
  assert_eq(executed, 9 * 2 * 7 + 9 * 2 + 8 * 2, msg="P13 executed")
}

///|
enum T1aRefValue {
  RText(String)
  RForms(Array[String])
}

///|
fn t1a_split_forms(bytes : Bytes) -> Array[String] raise {
  let forms : Array[String] = []
  let mut start = 0
  for index in 0..<=bytes.length() {
    if index == bytes.length() || bytes[index] == 0 {
      forms.push(@utf8.decode(bytes[start:index]))
      start = index + 1
    }
  }
  forms
}

///|
fn t1a_reference(
  rows : Array[(Bytes, Bytes)],
) -> Map[String, T1aRefValue] raise {
  let reference : Map[String, T1aRefValue] = Map([])
  for (original, translation) in rows {
    let key = @utf8.decode(t1a_lookup_key(original)[:])
    match original.find(b"\x00") {
      Some(_) => reference[key] = RForms(t1a_split_forms(translation))
      None => reference[key] = RText(@utf8.decode(translation[:]))
    }
  }
  reference
}

///|
fn t1a_ref_get(reference : Map[String, T1aRefValue], key : String) -> String? {
  match reference.get(key) {
    None => None
    Some(RText(text)) => Some(text)
    Some(RForms(forms)) => Some(forms.get(0).unwrap_or(""))
  }
}

///|
fn t1a_ref_forms(
  reference : Map[String, T1aRefValue],
  key : String,
) -> Array[String]? {
  match reference.get(key) {
    Some(RForms(forms)) => Some(forms)
    _ => None
  }
}

///|
fn t1a_show_option(value : String?) -> String {
  match value {
    None => "None"
    Some(text) => "Some(\{text})"
  }
}

///|
fn t1a_check_gettext(
  catalog : @moonmo.Catalog,
  reference : Map[String, T1aRefValue],
  key : String,
  property : String,
  seed : UInt64,
  sample : Int32,
) -> Unit raise {
  let expected = t1a_ref_get(reference, key)
  let actual = catalog.try_gettext(key)
  if actual != expected || catalog.gettext(key) != expected.unwrap_or(key) {
    t1a_fail(
      property,
      seed,
      sample,
      @utf8.encode(key)[:],
      "gettext(\{key}) expected \{t1a_show_option(expected)}, got \{t1a_show_option(actual)} / \{catalog.gettext(key)}",
    )
  }
}

///|
fn t1a_check_pgettext(
  catalog : @moonmo.Catalog,
  reference : Map[String, T1aRefValue],
  context : String,
  msgid : String,
  property : String,
  seed : UInt64,
  sample : Int32,
) -> Unit raise {
  let key = context + "\u0004" + msgid
  let expected = t1a_ref_get(reference, key)
  let actual = catalog.try_pgettext(context, msgid)
  if actual != expected ||
    catalog.pgettext(context, msgid) != expected.unwrap_or(msgid) {
    t1a_fail(
      property,
      seed,
      sample,
      @utf8.encode(key)[:],
      "pgettext(\{context}, \{msgid}) expected \{t1a_show_option(expected)}, got \{t1a_show_option(actual)}",
    )
  }
}

///|
fn t1a_plural_index(n : UInt64) -> Int32 {
  if n == 1 {
    0
  } else {
    1
  }
}

///|
fn t1a_check_plural(
  catalog : @moonmo.Catalog,
  reference : Map[String, T1aRefValue],
  msgid : String,
  msgid_plural : String,
  n : UInt64,
  property : String,
  seed : UInt64,
  sample : Int32,
) -> Unit raise {
  let expected = match t1a_ref_forms(reference, msgid) {
    Some(forms) => forms.get(t1a_plural_index(n))
    None => None
  }
  let fallback = if n == 1 { msgid } else { msgid_plural }
  let actual = catalog.try_ngettext_checked(msgid, n)
  if actual != expected ||
    catalog.ngettext(msgid, msgid_plural, n) != expected.unwrap_or(fallback) {
    t1a_fail(
      property,
      seed,
      sample,
      @utf8.encode(msgid)[:],
      "ngettext(\{msgid}, \{msgid_plural}, \{n}) expected \{t1a_show_option(expected)}, got \{t1a_show_option(actual)}",
    )
  }
}

///|
fn t1a_check_npgettext(
  catalog : @moonmo.Catalog,
  reference : Map[String, T1aRefValue],
  context : String,
  msgid : String,
  msgid_plural : String,
  n : UInt64,
  property : String,
  seed : UInt64,
  sample : Int32,
) -> Unit raise {
  let key = context + "\u0004" + msgid
  let expected = match t1a_ref_forms(reference, key) {
    Some(forms) => forms.get(t1a_plural_index(n))
    None => None
  }
  let fallback = if n == 1 { msgid } else { msgid_plural }
  let actual = catalog.try_npgettext_checked(context, msgid, n)
  if actual != expected ||
    catalog.npgettext(context, msgid, msgid_plural, n) !=
    expected.unwrap_or(fallback) {
    t1a_fail(
      property,
      seed,
      sample,
      @utf8.encode(key)[:],
      "npgettext(\{context}, \{msgid}, \{n}) expected \{t1a_show_option(expected)}, got \{t1a_show_option(actual)}",
    )
  }
}

///|
fn t1a_layout_directory() -> Array[(Bytes, Bytes)] {
  let header = "Project-Id-Version: moonmo\nLanguage: fr\nContent-Type: text/plain; charset=UTF-8\nPlural-Forms: nplurals=2; plural=(n != 1);\n"
  t1a_sorted_entries([
    (b"", @utf8.encode(header)),
    (b"\x04File", b"Fichier-ctx"),
    (b"File", b""),
    (b"a", b"A"),
    (b"aa", b"AA"),
    (b"empty", b""),
    (b"blank\x00blanks", b"first\x00\x00third"),
    (b"inventory\x04lamp\x00lamps", b"inv0\x00inv1"),
    (b"lamp\x00lamps", b"lanterne\x00lanternes"),
    (b"menu\x04Open", b"Ouvrir la carte"),
    (b"status\x04Open", b"Carte ouverte"),
    (b"中文", b"中文值"),
    (b"\xee\x80\x80", b"private"),
    (b"🏮", b"灯笼"),
    (b"𐀀", b"linear-b"),
  ])
}

///|
test "T1A P14 LE, BE and hashless layouts agree with the reference" {
  let property = "P14-layouts"
  let seed : UInt64 = 0xA1140014
  let rng = t1a_rng(seed)
  let mut executed = 0
  let mut sample = 0
  let rows = t1a_layout_directory()
  let reference = t1a_reference(rows)
  let header = match rows[0] {
    (_, translation) => translation
  }
  let hash_values : Array[UInt32] = [
    rng.word(),
    rng.word(),
    rng.word(),
    rng.word(),
    rng.word(),
    rng.word(),
    rng.word(),
  ]
  let layouts = [
    t1a_directory(rows, hash_values~),
    t1a_directory(rows, big=true, hash_values~),
    t1a_directory(rows),
  ]
  let first = @moonmo.Catalog::from_bytes(layouts[0])
  let probes : Array[String] = [
    "", "File", "\u0004File", "a", "aa", "aaa", "empty", "blank", "blank\u0000blanks",
    "lamp", "lamp\u0000lamps", "menu\u0004Open", "Open", "status\u0004Open", "中文",
    "\ue000", "🏮", "𐀀", "Missing", "zzz",
  ]
  for layout_index in 0..<layouts.length() {
    let bytes = layouts[layout_index]
    let file = t1a_parse_ok(property, seed, sample, bytes)
    assert_eq(file.entries.length(), rows.length(), msg="P14 entry count")
    for index in 0..<rows.length() {
      let (original, translation) = rows[index]
      let entry = file.entries[index]
      assert_eq(entry.key_bytes, t1a_lookup_key(original), msg="P14 key")
      assert_eq(entry.trans_bytes, translation, msg="P14 translation")
      match original.find(b"\x00") {
        Some(position) =>
          assert_eq(
            entry.plural_orig_bytes,
            Some(original[position + 1:].to_owned()),
            msg="P14 plural original",
          )
        None => assert_eq(entry.plural_orig_bytes, None, msg="P14 no plural")
      }
    }
    assert_eq(
      file.metadata.raw_header,
      Some(@utf8.decode(header[:])),
      msg="P14 raw header",
    )
    let catalog = @moonmo.Catalog::from_bytes(bytes)
    assert_eq(catalog.len(), rows.length(), msg="P14 catalog length")
    for key in probes {
      t1a_check_gettext(catalog, reference, key, property, seed, sample)
      executed += 1
    }
    for
      (context, msgid) in [
        ("menu", "Open"),
        ("status", "Open"),
        ("other", "Open"),
        ("", "File"),
        ("ctx", "File"),
        ("ctx1", "Same"),
      ] {
      t1a_check_pgettext(
        catalog, reference, context, msgid, property, seed, sample,
      )
      executed += 1
    }
    for n in [0UL, 1UL, 2UL, 5UL, 100UL] {
      t1a_check_plural(
        catalog, reference, "lamp", "LAMPS", n, property, seed, sample,
      )
      t1a_check_plural(
        catalog, reference, "blank", "BLANKS", n, property, seed, sample,
      )
      t1a_check_npgettext(
        catalog, reference, "inventory", "lamp", "LAMPS", n, property, seed, sample,
      )
      executed += 3
    }
    for key in probes {
      assert_eq(
        catalog.try_gettext(key),
        first.try_gettext(key),
        msg="P14 layout agreement try_gettext",
      )
      assert_eq(
        catalog.gettext(key),
        first.gettext(key),
        msg="P14 layout agreement gettext",
      )
    }
    executed += 1
    sample += 1
  }
  t1a_note(property, seed, executed)
  assert_eq(executed, 3 * (20 + 6 + 15 + 1), msg="P14 executed")
}

///|
fn t1a_size_directory(
  size : Int32,
  rng : T1aRng,
) -> (Array[(Bytes, Bytes)], String) {
  let header = "Project-Id-Version: moonmo\nLanguage: en\nContent-Type: text/plain; charset=UTF-8\nPlural-Forms: nplurals=2; plural=(n != 1);\n"
  let used : Map[String, Bool] = Map([])
  let rows : Array[(Bytes, Bytes)] = []
  if size > 0 {
    rows.push((b"", @utf8.encode(header)))
  }
  fn fixed(key : String, value : String) {
    used[key] = true
    rows.push((@utf8.encode(key), @utf8.encode(value)))
  }

  if size >= 1 {
    fixed("empty_probe_key", "")
  }
  if size >= 2 {
    fixed("plain_value", "Plain")
  }
  if size >= 3 {
    fixed("same_id", "PlainSame")
  }
  if size >= 4 {
    fixed("ctxA\u0004same_id", "ContextA")
  }
  if size >= 5 {
    fixed("ctxB\u0004same_id", "ContextB")
  }
  if size >= 6 {
    fixed("ctxC\u0004same_id", "ContextC")
  }
  if size >= 7 {
    fixed("\u0004same_id", "EmptyContext")
  }
  if size >= 8 {
    used["lamp"] = true
    rows.push((b"lamp\x00lamps", b"lanterne\x00lanternes"))
  }
  if size >= 9 {
    fixed("zz_last", "Last")
  }
  let mut made = rows.length()
  while made < size {
    let key = t1a_new_key(rng, used, 1 + rng.below(6))
    let bytes = @utf8.encode(key)
    if made % 11 == 0 {
      rows.push((bytes, b""))
    } else {
      rows.push((bytes, @utf8.encode("value-" + key)))
    }
    made += 1
  }
  (t1a_sorted_entries(rows), header)
}

///|
test "T1A P15 lookup misses, empty hits and sizes 0..256" {
  let property = "P15-lookup"
  let seed : UInt64 = 0xA1150015
  let rng = t1a_rng(seed)
  let mut executed = 0
  let mut sample = 0
  let sizes = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 16, 63, 64, 127, 255, 256]
  for size in sizes {
    if size == 0 {
      let empty_mo = b"\xde\x12\x04\x95" + Bytes::make(24, 0)
      let catalogs = [
        @moonmo.Catalog::empty(),
        @moonmo.Catalog::from_bytes(empty_mo),
      ]
      let probes = ["", "empty_probe_key", "Absent", "same_id"]
      for catalog in catalogs {
        for key in probes {
          assert_eq(catalog.try_gettext(key), None, msg="P15 empty miss")
          assert_eq(catalog.gettext(key), key, msg="P15 empty fallback")
          executed += 1
        }
        for (context, msgid) in [("", "same_id"), ("ctx", "Absent")] {
          assert_eq(
            catalog.try_pgettext(context, msgid),
            None,
            msg="P15 empty ctx miss",
          )
          assert_eq(
            catalog.pgettext(context, msgid),
            msgid,
            msg="P15 empty ctx fallback",
          )
          executed += 1
        }
        sample += 1
      }
      continue
    }
    let (rows, header) = t1a_size_directory(size, rng)
    let reference = t1a_reference(rows)
    let bytes = t1a_directory(rows)
    let catalog = @moonmo.Catalog::from_bytes(bytes)
    assert_eq(catalog.len(), rows.length(), msg="P15 length")
    assert_eq(catalog.metadata().raw_header, Some(header), msg="P15 header")
    let probes : Array[String] = [
      "", "empty_probe_key", "plain_value", "same_id", "missing_probe_key", "Absent",
      "\u0004same_id", "ctxA\u0004same_id", "ctxB\u0004same_id", "ctxC\u0004same_id",
      "lamp", "zz_last", "@@", "same_i",
    ]
    for key in probes {
      t1a_check_gettext(catalog, reference, key, property, seed, sample)
      executed += 1
    }
    for
      (context, msgid) in [
        ("", "same_id"),
        ("ctxA", "same_id"),
        ("ctxB", "same_id"),
        ("ctxC", "same_id"),
        ("ctxA", "missing"),
        ("", "plain_value"),
        ("ctx", "missing_probe_key"),
      ] {
      t1a_check_pgettext(
        catalog, reference, context, msgid, property, seed, sample,
      )
      executed += 1
    }
    // Mixed miss and explicit empty must be distinct, verifiable keys.
    assert_eq(
      catalog.try_gettext("empty_probe_key"),
      Some(""),
      msg="P15 empty hit",
    )
    assert_eq(catalog.gettext("empty_probe_key"), "", msg="P15 empty fallback")
    assert_eq(catalog.try_gettext("missing_probe_key"), None, msg="P15 miss")
    assert_eq(
      catalog.gettext("missing_probe_key"),
      "missing_probe_key",
      msg="P15 miss fallback",
    )
    executed += 1
    if size >= 8 {
      for n in [0UL, 1UL, 2UL] {
        t1a_check_plural(
          catalog, reference, "lamp", "LAMPS", n, property, seed, sample,
        )
        executed += 1
      }
    }
    // A random unrelated key is never treated as a hit.
    for _ in 0..<4 {
      let key = t1a_new_key(rng, Map([]), 1 + rng.below(8))
      t1a_check_gettext(catalog, reference, key, property, seed, sample)
      executed += 1
    }
    sample += 1
  }
  t1a_note(property, seed, executed)
  assert_eq(executed, 2 * 6 + 7 * 26 + 8 * 29, msg="P15 executed")
}

///|
test "T1A P16 raw metadata and context isolation" {
  let property = "P16-metadata-context"
  let seed : UInt64 = 0xA1160016
  let mut executed = 0
  let mut sample = 0
  let header = "Project-Id-Version: moonmo\r\nLanguage: fr\r\nContent-Type: text/plain;\r\n\tcharset=UTF-8\r\nPlural-Forms: nplurals=2;\r\n plural=(n != 1);\r\n"
  let rows = t1a_sorted_entries([
    (b"", @utf8.encode(header)),
    (b"\x04File", b"CtxEmpty"),
    (b"File", b"PlainFile"),
    (b"ctx1\x04Same", b"One"),
    (b"ctx2\x04Same", b"Two"),
    (b"ctx3\x04Same", b"Three"),
    (b"ctx4\x04Same", b"Four"),
    (b"OnlyCtx\x04Only", b"OnlyValue"),
    (b"OnlyPlain", b"PlainValue"),
    (b"ctx1\x04", b"EmptyId"),
  ])
  let reference = t1a_reference(rows)
  let bytes = t1a_directory(rows)
  let catalog = @moonmo.Catalog::from_bytes(bytes)
  let metadata = catalog.metadata()
  assert_eq(metadata.raw_header, Some(header), msg="P16 raw header")
  assert_eq(metadata.language, Some("fr"), msg="P16 language")
  assert_eq(
    metadata.headers.get("content-type"),
    Some("text/plain; charset=UTF-8"),
    msg="P16 folded content type",
  )
  assert_eq(
    metadata.plural_forms_raw,
    Some("nplurals=2; plural=(n != 1);"),
    msg="P16 plural forms",
  )
  assert_eq(catalog.try_gettext(""), Some(header), msg="P16 header hit")
  assert_eq(catalog.gettext(""), header, msg="P16 header gettext")
  for
    (context, msgid, expected) in [
      ("ctx1", "Same", "One"),
      ("ctx2", "Same", "Two"),
      ("ctx3", "Same", "Three"),
      ("ctx4", "Same", "Four"),
      ("", "File", "CtxEmpty"),
      ("ctx1", "", "EmptyId"),
      ("OnlyCtx", "Only", "OnlyValue"),
    ] {
    assert_eq(
      catalog.try_pgettext(context, msgid),
      Some(expected),
      msg="P16 context hit",
    )
    assert_eq(
      catalog.pgettext(context, msgid),
      expected,
      msg="P16 context gettext",
    )
    t1a_check_pgettext(
      catalog, reference, context, msgid, property, seed, sample,
    )
    executed += 1
  }
  assert_eq(catalog.try_gettext("Same"), None, msg="P16 only-context key miss")
  assert_eq(catalog.gettext("Same"), "Same", msg="P16 only-context fallback")
  assert_eq(
    catalog.try_gettext("OnlyPlain"),
    Some("PlainValue"),
    msg="P16 plain hit",
  )
  assert_eq(
    catalog.try_pgettext("OnlyCtx", "OnlyPlain"),
    None,
    msg="P16 ctx miss",
  )
  assert_eq(
    catalog.pgettext("OnlyCtx", "OnlyPlain"),
    "OnlyPlain",
    msg="P16 ctx fallback",
  )
  assert_eq(catalog.pgettext("nope", "Same"), "Same", msg="P16 no prefix")
  assert_eq(
    catalog.try_pgettext("", "File"),
    Some("CtxEmpty"),
    msg="P16 empty ctx",
  )
  assert_eq(
    catalog.try_gettext("File"),
    Some("PlainFile"),
    msg="P16 plain File",
  )
  executed += 1
  sample += 1
  // No header: the metadata key and every context are missing semantics.
  let plain_rows = t1a_sorted_entries([
    (b"File", b"Plain"),
    (b"\x04File", b"Ctx"),
    (b"ctx\x04Same", b"A"),
    (b"Same", b"B"),
  ])
  let plain_bytes = t1a_directory(plain_rows)
  let plain = @moonmo.Catalog::from_bytes(plain_bytes)
  assert_eq(plain.metadata().raw_header, None, msg="P16 no header")
  assert_eq(plain.try_gettext(""), None, msg="P16 no header empty miss")
  assert_eq(plain.gettext(""), "", msg="P16 no header empty fallback")
  assert_eq(plain.try_gettext("Same"), Some("B"), msg="P16 plain same")
  assert_eq(plain.try_pgettext("ctx", "Same"), Some("A"), msg="P16 ctx same")
  assert_eq(
    plain.try_pgettext("", "File"),
    Some("Ctx"),
    msg="P16 empty ctx present",
  )
  assert_eq(plain.try_gettext("File"), Some("Plain"), msg="P16 plain present")
  assert_eq(plain.try_pgettext("other", "Same"), None, msg="P16 other ctx miss")
  executed += 1
  sample += 1
  // Varied raw headers survive verbatim, including blank and merged lines.
  for
    raw in [
      "Language: en\n", "Language: en\r\n\r\n#-#-#-#-# merged #-#-#-#-#\r\nComment: x\r\n",
      "X: 1\n\n", "\n\n",
    ] {
    let rows = t1a_sorted_entries([(b"", @utf8.encode(raw)), (b"k", b"v")])
    let bytes = t1a_directory(rows)
    let catalog = @moonmo.Catalog::from_bytes(bytes)
    assert_eq(catalog.metadata().raw_header, Some(raw), msg="P16 varied header")
    assert_eq(catalog.try_gettext(""), Some(raw), msg="P16 varied header hit")
    assert_eq(catalog.gettext(""), raw, msg="P16 varied header gettext")
    executed += 1
    sample += 1
  }
  t1a_note(property, seed, executed)
  assert_eq(executed, 13, msg="P16 executed")
}
