///|
test "read a GNU catalog from disk" {
  let cat = @fs.load_catalog_from_file("../fixtures/mo/fr_be.mo")
  assert_eq(cat.gettext("Ready"), "Lanterne prête 🏮")
}

///|
test "an embedded NUL cannot redirect a read to an existing catalog" {
  let path = "../fixtures/mo/fr_be.mo\u0000x"
  match @test.expect_error(() => @fs.load_catalog_from_file(path)) {
    IoError(path=p, message~) => {
      assert_eq(p, path)
      assert_true(message.contains("NUL"))
    }
    err => fail("\{err}")
  }
}

///|
test "file and catalog errors remain distinguishable" {
  let path = "../fixtures/mo/does-not-exist.mo"
  match @test.expect_error(() => @fs.load_catalog_from_file(path)) {
    IoError(path=p, message~) => {
      assert_eq(p, path)
      assert_true(message != "")
    }
    err => fail("\{err}")
  }
  assert_true(
    @test.expect_error(() => {
      @fs.load_catalog_from_file("../fixtures/malformed/empty_file.mo")
    })
    is CatalogError(Mo(TruncatedHeader(actual_len=0))),
  )
}
