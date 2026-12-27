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
