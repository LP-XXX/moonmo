///|
test "Catalog validates every Content-Type after unfolding" {
  let utf8 = b"Content-Type: text/plain; charset=UTF-8\n"
  let gbk = b"Content-Type: text/plain; charset=GBK\n"
  let folded = b"content-TYPE: text/plain;\r\n\tcharset=\"GBK\"\r\n"
  for raw in [gbk + utf8, utf8 + gbk, folded + utf8, utf8 + folded] {
    let bytes = t1a_directory([(b"", raw)])
    let err = @test.expect_error(() => @moonmo.Catalog::from_bytes(bytes))
    match err {
      Mo(UnsupportedCharset(declared~)) => assert_eq(declared, "GBK")
      e => fail("unexpected error: \{e}")
    }
  }
  for raw in [utf8, utf8 + utf8, utf8 + b"Content-Type: text/plain\n"] {
    let bytes = t1a_directory([(b"", raw), (b"k", b"\xc3\xa9")])
    let catalog = @moonmo.Catalog::from_bytes(bytes)
    assert_eq(catalog.metadata().charset, Some("UTF-8"))
    assert_eq(catalog.gettext("k"), "é")
  }
}

///|
test "Catalog ignores MIME comments only outside quoted strings" {
  for
    params in [
      "charset=UTF-8 (Plain text)", "(note) charset=UTF-8", "charset (name) = (label) \"UTF-8\" (end)",
      "(outer (inner) \" \\) ; charset=GBK; \\() charset=UTF-8", "note=\"(\\\"; charset=GBK\"; charset=UTF-8",
    ] {
    let content = "text/plain; " + params
    let raw = "Content-Type: " + content + "\n"
    let bytes = t1a_directory([(b"", @utf8.encode(raw)), (b"k", b"\xc3\xa9")])
    let catalog = @moonmo.Catalog::from_bytes(bytes)
    assert_eq(catalog.metadata().raw_header, Some(raw))
    assert_eq(catalog.metadata().headers.get("content-type"), Some(content))
    assert_eq(catalog.metadata().charset, Some("UTF-8"))
    assert_eq(catalog.gettext("k"), "é")
  }
}

///|
test "Catalog validates whole charset labels and conflicting commented declarations" {
  for
    (params, expected) in [
      ("charset=\"UTF-8(note)\"", "UTF-8(note)"),
      ("charset=UTF-8 extra", "UTF-8 extra"),
      ("charset=UTF-8 (unfinished", "UTF-8 (unfinished"),
      ("charset=UTF(note)-8", "UTF -8"),
      ("charset=UTF-8; (note) charset=GBK", "GBK"),
      ("charset=UTF-8\nContent-Type: text/plain; (note) charset=GBK", "GBK"),
    ] {
    let raw = "Content-Type: text/plain; " + params + "\n"
    let bytes = t1a_directory([(b"", @utf8.encode(raw))])
    let err = @test.expect_error(() => @moonmo.Catalog::from_bytes(bytes))
    match err {
      Mo(UnsupportedCharset(declared~)) => assert_eq(declared, expected)
      e => fail("unexpected error: \{e}")
    }
  }
}

///|
test "Catalog skips one leading BOM only when reading structured header fields" {
  let content = "Content-Type: text/plain; charset=UTF-8\n"
  let plural = "Plural-Forms: nplurals=2; plural=(n > 1);\n"
  for fields in [plural + content, content + plural] {
    let raw = "\uFEFF" + fields + "\uFEFFLanguage: fr\n"
    let bytes = t1a_directory([
      (b"", @utf8.encode(raw)),
      (b"k", @utf8.encode("\uFEFFtext")),
      (b"lamp\x00lamps", b"lanterne\x00lanternes"),
    ])
    let catalog = @moonmo.Catalog::from_bytes(bytes)
    assert_eq(catalog.metadata().raw_header, Some(raw))
    assert_eq(catalog.gettext(""), raw)
    assert_eq(catalog.metadata().language, None)
    assert_eq(catalog.metadata().charset, Some("UTF-8"))
    assert_eq(catalog.gettext("k"), "\uFEFFtext")
    assert_eq(catalog.ngettext("lamp", "lamps", 0), "lanterne")
  }
  let raw = "\uFEFF\uFEFFLanguage: fr\n" + content
  let bytes = t1a_directory([(b"", @utf8.encode(raw))])
  assert_eq(@moonmo.Catalog::from_bytes(bytes).metadata().language, None)
}
