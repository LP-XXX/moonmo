///|
test "ASCII comparator preserves unsigned UTF-8 ordering" {
  let prefix = "a shared prefix that exceeds a short machine word"
  let ascii = [
    "",
    "a",
    "a\u0000",
    "a\u0004b",
    "b",
    "b-long",
    prefix,
    prefix + "x",
  ]
  for query in ascii {
    assert_true(is_ascii(query))
    let encoded = @utf8.encode(query)
    for key in ascii + ["aą", "b中", "c🚀", prefix + "ą", "🚀"] {
      let bytes = @utf8.encode(key)
      let old = bytes.lexical_compare(encoded)
      let new = compare_key_ascii(bytes, query)
      assert_eq(new < 0, old < 0)
      assert_eq(new == 0, old == 0)
      assert_eq(new > 0, old > 0)
    }
  }
  for query in ["aą", "b中", "c🚀", prefix + "ą"] {
    assert_false(is_ascii(query))
  }
}

///|
test "ordinary lookup agrees with encoded lookup throughout a mixed catalog" {
  let cat = Catalog::empty()
  let rows : Array[(String, Translation)] = [
    ("", Singular("header")),
    ("a", Singular("short")),
    ("a\u0004item", Singular("context")),
    ("aa", Singular("")),
    ("aą", Singular("Polish")),
    ("b", Forms(["first", "plural one"], "plural one")),
    ("b中", Singular("Chinese")),
    ("c🚀", Singular("emoji")),
  ]
  for row in rows {
    let (key, translation) = row
    cat.messages.push({ key: @utf8.encode(key), translation, })
  }
  let cases = [
    ("", Some("header")),
    ("a", Some("short")),
    ("a\u0000", None),
    ("a\u0004item", Some("context")),
    ("aa", Some("")),
    ("aaa", None),
    ("aą", Some("Polish")),
    ("b", Some("plural one")),
    ("b\u0000s", None),
    ("b中", Some("Chinese")),
    ("c🚀", Some("emoji")),
    ("c🌙", None),
  ]
  for pair in cases {
    let (key, expected) = pair
    let old = match cat.find(key) {
      None => None
      Some(Singular(text)) | Some(Forms(_, text)) => Some(text)
    }
    assert_eq(old, expected)
    assert_eq(cat.try_gettext(key), old)
    assert_eq(cat.gettext(key), old.unwrap_or(key))
  }
  assert_eq(cat.try_pgettext("a", "item"), Some("context"))
}
