///|
// Preserve the given row order and bytes, including deliberately invalid text.
fn catalog_bytes(rows : Array[(Bytes, Bytes)]) -> Bytes {
  let count = rows.length()
  let table = Buffer()
  let data = Buffer()
  let payload = 28 + count * 16
  for originals in [true, false] {
    for (key, value) in rows {
      let bytes = if originals { key } else { value }
      table.write_uint_le(bytes.length().reinterpret_as_uint())
      table.write_uint_le((payload + data.length()).reinterpret_as_uint())
      data.write_bytesview(bytes)
      data.write_byte(0)
    }
  }
  words(Little, [
    0x950412de,
    0,
    count.reinterpret_as_uint(),
    28,
    (28 + 8 * count).reinterpret_as_uint(),
    0,
    0,
  ]) +
  table.to_bytes() +
  data.to_bytes()
}

///|
fn parse_error(rows : Array[(Bytes, Bytes)]) -> MoError? {
  try {
    ignore(parse_mo(catalog_bytes(rows)))
    None
  } catch {
    err => Some(err)
  }
}

///|
test "metadata preserves raw text while unfolding fields and normalizing names" {
  let raw = b"Language: fr\r\n\r\n#-#-#-#-# merged header #-#-#-#-#\r\n" +
    b"CoNtEnT-TyPe: text/plain;\r\n\tCHARSET=\"uTf8\"\r\n" +
    b"Plural-Forms: nplurals=2;\r\n plural=(n > 1);\r\n"
  let mo = parse_mo(catalog_bytes([(b"", raw)]))
  assert_eq(mo.metadata.headers.get("language"), Some("fr"))
  assert_eq(
    mo.metadata.headers.get("plural-forms"),
    Some("nplurals=2; plural=(n > 1);"),
  )
  assert_eq(mo.metadata.plural_forms_raw, Some("nplurals=2; plural=(n > 1);"))
  assert_eq(mo.metadata.charset, Some("uTf8"))
  assert_eq(mo.metadata.headers.length(), 3)
  assert_eq(
    mo.metadata.raw_header,
    Some(
      "Language: fr\r\n\r\n#-#-#-#-# merged header #-#-#-#-#\r\nCoNtEnT-TyPe: text/plain;\r\n\tCHARSET=\"uTf8\"\r\nPlural-Forms: nplurals=2;\r\n plural=(n > 1);\r\n",
    ),
  )
}

///|
test "require an actual charset parameter and ignore charset-like quoted text" {
  let raw = b"Content-Type: text/plain; x-charset=GBK; note=\"extra; charset=ISO-8859-1\"\n"
  let mo = parse_mo(catalog_bytes([(b"", raw), (b"k", b"v")]))
  assert_eq(mo.metadata.charset, None)
  assert_eq(
    parse_error([(b"", raw), (b"k", b"\xc3\xa9")]),
    Some(UnsupportedCharset(declared="unspecified (non-ASCII bytes present)")),
  )
}

///|
test "reject named charsets outside the UTF-8 whitelist even on ASCII payloads" {
  for
    (encoded, declared) in [
      (b"ISO-8859-1", "ISO-8859-1"),
      (b"GBK", "GBK"),
      (b"UTF-16", "UTF-16"),
      (b"CHARSET", "CHARSET"),
      (b"US-ASCII", "US-ASCII"),
    ] {
    let raw = b"Content-Type: text/plain; charset=" + encoded + b"\n"
    assert_eq(parse_error([(b"", raw)]), Some(UnsupportedCharset(declared~)))
  }
}

///|
test "an undeclared charset permits ASCII in all entry segments" {
  let mo = parse_mo(catalog_bytes([(b"a\x00as", b"one\x00many")]))
  assert_eq(mo.metadata.raw_header, None)
  assert_eq(mo.metadata.charset, None)
  assert_eq(mo.entries[0].plural_orig_bytes, Some(b"as"))
  let reason = Some(
    UnsupportedCharset(declared="unspecified (non-ASCII bytes present)"),
  )
  assert_eq(parse_error([(b"a\xff", b"v")]), reason)
  assert_eq(parse_error([(b"a\x00\xc3\xa9", b"one\x00many")]), reason)
  assert_eq(parse_error([(b"a\x00as", b"one\x00\xff")]), reason)
  assert_eq(parse_error([(b"", b"Language: fr\nComment: \xc3\xa9\n")]), reason)
}

///|
test "choose an explicitly unsupported charset before decoding its header" {
  let raw = b"Comment: \xff\nContent-Type: text/plain; charset=GBK\n"
  assert_eq(parse_error([(b"", raw)]), Some(UnsupportedCharset(declared="GBK")))
}

///|
test "enforce RFC 3629 in both payloads with descriptor-relative diagnostics" {
  let raw = b"Content-Type: text/plain; charset=UTF-8\n"
  let prefix = b"\xef\xbb\xbf\xc2\x80\xe0\xa0\x80\xed\x9f\xbf\xf0\x90\x80\x80\xf4\x8f\xbf\xbf"
  for
    bad in [
      b"\xff", b"\xc3(", b"\xf0\x9f\x92", b"\xc0\x80", b"\xed\xa0\x80", b"\xf4\x90\x80\x80",
      b"\x80", b"\xe0\x9f\xbf", b"\xf0\x8f\xbf\xbf", b"\xf1\x80\x80x",
    ] {
    assert_eq(
      parse_error([(b"", raw), (b"x", prefix + bad + b"\xff")]),
      Some(
        InvalidUtf8(table="translation", index=1, byte_offset=prefix.length()),
      ),
    )
    assert_eq(
      parse_error([(b"", raw), (b"x" + bad, b"valid")]),
      Some(InvalidUtf8(table="original", index=1, byte_offset=1)),
    )
    assert_eq(
      parse_error([(b"", raw), (b"x\x00ab" + bad, b"valid")]),
      Some(InvalidUtf8(table="original", index=1, byte_offset=4)),
    )
    assert_eq(
      parse_error([(b"", raw), (b"x\x00xs", b"ok\x00" + bad)]),
      Some(InvalidUtf8(table="translation", index=1, byte_offset=3)),
    )
  }
}

///|
test "strict UTF-8 validation includes the raw metadata translation" {
  let prefix = b"Content-Type: text/plain; charset=UTF-8\nComment: "
  assert_eq(
    parse_error([(b"", prefix + b"\xff\n")]),
    Some(InvalidUtf8(table="translation", index=0, byte_offset=prefix.length())),
  )
}

///|
test "originals use unsigned byte lexicographic order with short prefixes first" {
  let rows = [
    (b"", b"Content-Type: text/plain; charset=UTF-8\n"),
    (b"a", b"A"),
    (b"aa", b"AA"),
    (b"alphabet", b"word"),
    (b"b", b"B"),
    (b"z", b"Z"),
    (b"\xc3\xa9", b"accent"),
    (b"\xf0\x9f\x8f\xae", b"lantern"),
  ]
  assert_eq(parse_mo(catalog_bytes(rows)).entries.length(), 8)
  assert_eq(
    parse_error([(b"aa", b"A"), (b"a", b"B")]),
    Some(UnsortedOriginalTable(index=1)),
  )
  assert_eq(
    parse_error([(b"b", b"B"), (b"alphabet", b"A")]),
    Some(UnsortedOriginalTable(index=1)),
  )
}

///|
test "duplicate and unsorted diagnostics compare only through the first NUL" {
  assert_eq(
    parse_error([(b"k", b"A"), (b"k", b"B")]),
    Some(DuplicateOriginalKey(index=1)),
  )
  assert_eq(
    parse_error([(b"k", b"A"), (b"k\x00ks", b"B")]),
    Some(DuplicateOriginalKey(index=1)),
  )
  assert_eq(
    parse_error([(b"x\x00aa", b"A"), (b"x\x00zz", b"B")]),
    Some(DuplicateOriginalKey(index=1)),
  )
  assert_eq(
    parse_error([(b"x\x00aa", b"A"), (b"w\x00zz", b"B")]),
    Some(UnsortedOriginalTable(index=1)),
  )
  assert_eq(
    parse_error([(b"x\x00y\x00z\x00", b"A")]),
    Some(MalformedPluralOriginal(index=0, nul_count=3)),
  )
}

///|
test "preserve EOT, plural slots, UTF-8 BOM and four-byte scalars" {
  let key = b"menu\x04lamp"
  let value = b"\xef\xbb\xbf\xf0\x9f\x8f\xae\x00\x00last"
  let mo = parse_mo(
    catalog_bytes([
      (b"", b"Content-Type: text/plain; charset=UTF-8\n"),
      (key + b"\x00lamps", value),
    ]),
  )
  assert_eq(mo.entries[1].key_bytes, key)
  assert_eq(mo.entries[1].plural_orig_bytes, Some(b"lamps"))
  assert_eq(mo.entries[1].trans_bytes, value)
}

///|
test "metadata requires a genuinely zero-length original" {
  let mo = parse_mo(catalog_bytes([(b"\x00many", b"one\x00many")]))
  assert_eq(mo.metadata.raw_header, None)
  assert_eq(mo.entries[0].key_bytes, b"")
  assert_eq(mo.entries[0].plural_orig_bytes, Some(b"many"))
}
