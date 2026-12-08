///|
// T1B property group B2/B3: plural lookup layering in the root package.
//
// This file is a blackbox test of `LP-XXX/moonmo`, so it shares the test
// package and the private helpers of T1A's `property_lookup_test.mbt`
// (`T1aRng`/`t1a_rng`, `t1a_directory`, `t1a_sorted_entries`,
// `t1a_show_option`, `t1a_fail`). The generator is reused rather than
// re-implemented, exactly as the T1A entries require.
//
// B2 drives `Catalog::from_bytes` and the two checked queries to prove the
// load-time and strict-query halves of the SPEC.md:186-189 layering; every
// expectation is one exact `GettextError` variant with its diagnostic fields.
// B3 asserts the three-way semantics of SPEC.md:153-162 for plural keys,
// including the locked convenient fallback of `catalog.mbt:280-286`.
const T1B_EVAL_LIMIT : Int32 = 4096

///|
fn t1b_header(rule : String) -> String {
  "Project-Id-Version: moonmo\nLanguage: t1b\nMIME-Version: 1.0\n" +
  "Content-Type: text/plain; charset=UTF-8\n" +
  "Plural-Forms: \{rule};\n"
}

///|
// Minimal MO directory through the T1A builder: one metadata row carrying the
// Plural-Forms header plus the caller's entries, in strict key order.
fn t1b_build(
  rule : String,
  entries : Array[(Bytes, Bytes)],
) -> @moonmo.Catalog raise @moonmo.GettextError {
  let rows : Array[(Bytes, Bytes)] = [(b"", @utf8.encode(t1b_header(rule)))]
  for entry in entries {
    rows.push(entry)
  }
  @moonmo.Catalog::from_bytes(t1a_directory(t1a_sorted_entries(rows)))
}

///|
enum T1bLoaded {
  T1bCatalog(@moonmo.Catalog)
  T1bLoadError(@moonmo.GettextError)
}

///|
fn t1b_load(rule : String, entries : Array[(Bytes, Bytes)]) -> T1bLoaded {
  T1bCatalog(t1b_build(rule, entries)) catch {
    error => T1bLoadError(error)
  }
}

///|
// Result of one checked query: the exact `String?` payload, or the exact
// strong-typed error that escaped.
enum T1bChecked {
  T1bSome(String?)
  T1bError(@moonmo.GettextError)
}

///|
fn t1b_ng(catalog : @moonmo.Catalog, msgid : String, n : UInt64) -> T1bChecked {
  T1bSome(catalog.try_ngettext_checked(msgid, n)) catch {
    error => T1bError(error)
  }
}

///|
fn t1b_npg(
  catalog : @moonmo.Catalog,
  msgctxt : String,
  msgid : String,
  n : UInt64,
) -> T1bChecked {
  T1bSome(catalog.try_npgettext_checked(msgctxt, msgid, n)) catch {
    error => T1bError(error)
  }
}

///|
// Test-local expectation for every GettextError variant the judgement table
// pins, so fields can be asserted without building read-only production values.
enum T1bWant {
  T1bWantDivision
  T1bWantLimit(Int32)
  T1bWantIndex(UInt64, Int32)
  T1bWantSlot(String, Int32, Int32, Int32)
  T1bWantNplurals(String)
  T1bWantOverflow(String, Int32)
  T1bWantBadChar(Char, Int32)
  T1bWantBadToken(String, String)
  T1bWantTrailing(String)
  T1bWantMalformed(String)
  T1bWantDepth(Int32)
}

///|
fn t1b_want_text(expected : T1bWant) -> String {
  match expected {
    T1bWantDivision => "Plural(DivisionByZero)"
    T1bWantLimit(limit) => "Plural(EvalLimitExceeded(limit=\{limit}))"
    T1bWantIndex(index, nplurals) =>
      "Plural(InvalidPluralIndex(index=\{index}, nplurals=\{nplurals}))"
    T1bWantSlot(msgid, index, available, nplurals) =>
      "PluralFormOutOfRange(msgid=\{msgid}, index=\{index}, available_forms=\{available}, nplurals=\{nplurals})"
    T1bWantNplurals(value) => "Plural(InvalidNplurals(value=\{value}))"
    T1bWantOverflow(lexeme, pos) =>
      "Plural(IntegerOverflow(lexeme=\{lexeme}, pos=\{pos}))"
    T1bWantBadChar(ch, pos) => "Plural(UnexpectedChar(ch=\{ch}, pos=\{pos}))"
    T1bWantBadToken(expect, found) =>
      "Plural(UnexpectedToken(expected=\{expect}, found=\{found}))"
    T1bWantTrailing(found) => "Plural(TrailingTokens(found=\{found}))"
    T1bWantMalformed(raw) => "Plural(MalformedPluralHeader(raw=\{raw}))"
    T1bWantDepth(limit) => "Plural(MaxDepthExceeded(limit=\{limit}))"
  }
}

///|
fn t1b_error_matches(actual : @moonmo.GettextError, expected : T1bWant) -> Bool {
  match (actual, expected) {
    (Plural(DivisionByZero), T1bWantDivision) => true
    (Plural(EvalLimitExceeded(limit=got)), T1bWantLimit(want)) => got == want
    (
      Plural(InvalidPluralIndex(index=got_index, nplurals=got_nplurals)),
      T1bWantIndex(want_index, want_nplurals),
    ) => got_index == want_index && got_nplurals == want_nplurals
    (
      PluralFormOutOfRange(
        msgid=got_msgid,
        index=got_index,
        available_forms=got_available,
        nplurals=got_nplurals,
      ),
      T1bWantSlot(want_msgid, want_index, want_available, want_nplurals),
    ) =>
      got_msgid == want_msgid &&
      got_index == want_index &&
      got_available == want_available &&
      got_nplurals == want_nplurals
    (Plural(InvalidNplurals(value=got)), T1bWantNplurals(want)) => got == want
    (
      Plural(IntegerOverflow(lexeme=got_lexeme, pos=got_pos)),
      T1bWantOverflow(want_lexeme, want_pos),
    ) => got_lexeme == want_lexeme && got_pos == want_pos
    (
      Plural(UnexpectedChar(ch=got_ch, pos=got_pos)),
      T1bWantBadChar(want_ch, want_pos),
    ) => got_ch == want_ch && got_pos == want_pos
    (
      Plural(UnexpectedToken(expected=got_expect, found=got_found, ..)),
      T1bWantBadToken(want_expect, want_found),
    ) => got_expect == want_expect && got_found == want_found
    (Plural(TrailingTokens(found=got, ..)), T1bWantTrailing(want)) =>
      got == want
    (Plural(MalformedPluralHeader(raw=got, ..)), T1bWantMalformed(want)) =>
      got == want
    (Plural(MaxDepthExceeded(limit=got)), T1bWantDepth(want)) => got == want
    _ => false
  }
}

///|
fn t1b_expect_value(
  actual : T1bChecked,
  expected : String?,
  property : String,
  seed : UInt64,
  sample : Int32,
  label : String,
) -> Unit raise {
  match actual {
    T1bSome(got) =>
      if got != expected {
        fail(
          "\{property} seed=\{seed} sample=\{sample} \{label}: expected \{t1a_show_option(expected)}, got \{t1a_show_option(got)}",
        )
      }
    T1bError(error) =>
      fail(
        "\{property} seed=\{seed} sample=\{sample} \{label}: expected \{t1a_show_option(expected)}, got error \{error}",
      )
  }
}

///|
fn t1b_expect_error(
  actual : T1bChecked,
  expected : T1bWant,
  property : String,
  seed : UInt64,
  sample : Int32,
  label : String,
) -> Unit raise {
  match actual {
    T1bSome(got) =>
      fail(
        "\{property} seed=\{seed} sample=\{sample} \{label}: expected \{t1b_want_text(expected)}, got \{t1a_show_option(got)}",
      )
    T1bError(error) =>
      if !t1b_error_matches(error, expected) {
        fail(
          "\{property} seed=\{seed} sample=\{sample} \{label}: expected \{t1b_want_text(expected)}, got \{error}",
        )
      }
  }
}

///|
fn t1b_expect_load_error(
  loaded : T1bLoaded,
  expected : T1bWant,
  property : String,
  seed : UInt64,
  sample : Int32,
  label : String,
) -> Unit raise {
  match loaded {
    T1bCatalog(catalog) =>
      fail(
        "\{property} seed=\{seed} sample=\{sample} \{label}: expected \{t1b_want_text(expected)}, loaded \{catalog.len()} entries",
      )
    T1bLoadError(error) =>
      if !t1b_error_matches(error, expected) {
        fail(
          "\{property} seed=\{seed} sample=\{sample} \{label}: expected \{t1b_want_text(expected)}, got \{error}",
        )
      }
  }
}

///|
fn t1b_note(property : String, seed : UInt64, executed : Int32) -> Unit {
  println("T1B_COUNT|\{property}|\{seed}|\{executed}")
}

///|
fn t1b_parens(levels : Int32) -> String {
  let open = StringBuilder()
  let close = StringBuilder()
  for _ in 0..<levels {
    open.write_string("(")
    close.write_string(")")
  }
  open.to_string() + "n" + close.to_string()
}

///|
fn t1b_ternaries(levels : Int32) -> String {
  let text = StringBuilder()
  for _ in 0..<levels {
    text.write_string("n ? 7 : ")
  }
  text.write_string("n")
  text.to_string()
}

///|
fn t1b_balanced(leaves : Int32) -> String {
  if leaves <= 1 {
    "n"
  } else {
    let half = leaves / 2
    "(" + t1b_balanced(half) + "+" + t1b_balanced(leaves - half) + ")"
  }
}

///|
fn t1b_source_form(msgid : String, msgid_plural : String, n : UInt64) -> String {
  if n == 1UL {
    msgid
  } else {
    msgid_plural
  }
}

///|
test "T1B B2 Catalog from_bytes wraps plural header errors" {
  let property = "T1B B2 Catalog from_bytes wraps plural header errors"
  let seed = 0UL
  let mut executed = 0
  let entries : Array[(Bytes, Bytes)] = [(b"lamp\x00lamps", b"lampe\x00lampes")]
  let headers : Array[(String, T1bWant)] = [
    ("nplurals=0; plural=0", T1bWantNplurals("0")),
    ("nplurals=65; plural=n", T1bWantNplurals("65")),
    ("nplurals=; plural=0", T1bWantNplurals("")),
    (
      "nplurals=2; plural=18446744073709551616",
      T1bWantOverflow("18446744073709551616", 0),
    ),
    ("nplurals=2; plural=n @ 1", T1bWantBadChar('@', 2)),
    (
      "nplurals=2; plural=n +",
      T1bWantBadToken("n, decimal integer, ! or (", "end of input"),
    ),
    ("nplurals=2; plural=n n", T1bWantTrailing("n")),
    ("plural=n", T1bWantMalformed("plural=n;")),
    (
      "nplurals=2; plural=n; x=1",
      T1bWantMalformed("nplurals=2; plural=n; x=1;"),
    ),
  ]
  for (rule, expected) in headers {
    t1b_expect_load_error(
      t1b_load(rule, entries),
      expected,
      property,
      seed,
      executed,
      "Plural-Forms: \{rule}",
    )
    executed += 1
  }
  for levels in [65, 66, 80, 100, 120] {
    for
      rule in [
        "nplurals=2; plural=" + t1b_parens(levels),
        "nplurals=2; plural=" + t1b_ternaries(levels),
      ] {
      t1b_expect_load_error(
        t1b_load(rule, entries),
        T1bWantDepth(64),
        property,
        seed,
        executed,
        "levels=\{levels}",
      )
      executed += 1
    }
  }
  t1b_note(property, seed, executed)
}

///|
test "T1B B2 checked plural queries wrap runtime plural errors" {
  let property = "T1B B2 checked plural queries wrap runtime plural errors"
  let seed = 0UL
  let mut executed = 0
  let entries : Array[(Bytes, Bytes)] = [
    (b"inventory\x04lamp\x00lamps", b"stock\x00stocks"),
    (b"lamp\x00lamps", b"lampe\x00lampes"),
  ]
  let zero_rules : Array[String] = [
    "nplurals=2; plural=n / 0", "nplurals=2; plural=n % 0", "nplurals=2; plural=n / (n - n)",
    "nplurals=2; plural=n % (n - n)",
  ]
  for rule in zero_rules {
    let catalog = t1b_build(rule, entries)
    for n in [0UL, 1UL, 5UL] {
      let label = "\{rule} at n=\{n}"
      t1b_expect_error(
        t1b_ng(catalog, "lamp", n),
        T1bWantDivision,
        property,
        seed,
        executed,
        label,
      )
      t1b_expect_error(
        t1b_npg(catalog, "inventory", "lamp", n),
        T1bWantDivision,
        property,
        seed,
        executed,
        label,
      )
      let wanted = t1b_source_form("lamp", "lamps", n)
      assert_eq(catalog.ngettext("lamp", "lamps", n), wanted)
      assert_eq(catalog.npgettext("inventory", "lamp", "lamps", n), wanted)
      executed += 1
    }
  }
  let budget_rule = "nplurals=2; plural=!!" + t1b_balanced(2048)
  let budget = t1b_build(budget_rule, entries)
  for n in [0UL, 1UL] {
    let label = "eval budget at n=\{n}"
    t1b_expect_error(
      t1b_ng(budget, "lamp", n),
      T1bWantLimit(T1B_EVAL_LIMIT),
      property,
      seed,
      executed,
      label,
    )
    t1b_expect_error(
      t1b_npg(budget, "inventory", "lamp", n),
      T1bWantLimit(T1B_EVAL_LIMIT),
      property,
      seed,
      executed,
      label,
    )
    let wanted = t1b_source_form("lamp", "lamps", n)
    assert_eq(budget.ngettext("lamp", "lamps", n), wanted)
    assert_eq(budget.npgettext("inventory", "lamp", "lamps", n), wanted)
    executed += 1
  }
  let indexed = t1b_build("nplurals=2; plural=n", entries)
  for n in [2UL, 3UL, 0xffffffffffffffffUL] {
    let label = "rule index at n=\{n}"
    t1b_expect_error(
      t1b_ng(indexed, "lamp", n),
      T1bWantIndex(n, 2),
      property,
      seed,
      executed,
      label,
    )
    t1b_expect_error(
      t1b_npg(indexed, "inventory", "lamp", n),
      T1bWantIndex(n, 2),
      property,
      seed,
      executed,
      label,
    )
    let wanted = t1b_source_form("lamp", "lamps", n)
    assert_eq(indexed.ngettext("lamp", "lamps", n), wanted)
    assert_eq(indexed.npgettext("inventory", "lamp", "lamps", n), wanted)
    executed += 1
  }
  let singular_rule = "nplurals=2; plural=n+1"
  let singular_index = t1b_build(singular_rule, entries)
  let label = "\{singular_rule} at n=1"
  t1b_expect_error(
    t1b_ng(singular_index, "lamp", 1UL),
    T1bWantIndex(2UL, 2),
    property,
    seed,
    executed,
    label,
  )
  t1b_expect_error(
    t1b_npg(singular_index, "inventory", "lamp", 1UL),
    T1bWantIndex(2UL, 2),
    property,
    seed,
    executed,
    label,
  )
  assert_eq(singular_index.ngettext("lamp", "lamps", 1UL), "lamp")
  assert_eq(singular_index.npgettext("inventory", "lamp", "lamps", 1UL), "lamp")
  executed += 1
  t1b_note(property, seed, executed)
}

///|
test "T1B B3 missing plural keys keep the source fallback" {
  let property = "T1B B3 missing plural keys keep the source fallback"
  let seed = 0UL
  let mut executed = 0
  let entries : Array[(Bytes, Bytes)] = [
    (b"empty", b""),
    (b"lamp\x00lamps", b"lampe\x00lampes"),
    (b"menu\x04Open", b"Ouvrir la carte"),
  ]
  // French `plural=(n > 1)` and Chinese `plural=0` disagree on every count
  // below, so a directory-rule fallback would be visible immediately.
  let rules : Array[String] = [
    "nplurals=2; plural=(n > 1)", "nplurals=1; plural=0", "nplurals=3; plural=n % 3",
  ]
  for rule in rules {
    let catalog = t1b_build(rule, entries)
    for n in [0UL, 1UL, 2UL, 5UL, 100UL] {
      let label = "\{rule} at n=\{n}"
      t1b_expect_value(
        t1b_ng(catalog, "absent", n),
        None,
        property,
        seed,
        executed,
        label,
      )
      t1b_expect_value(
        t1b_npg(catalog, "inventory", "absent", n),
        None,
        property,
        seed,
        executed,
        label,
      )
      let wanted = t1b_source_form("absent", "absents", n)
      assert_eq(catalog.ngettext("absent", "absents", n), wanted)
      assert_eq(catalog.npgettext("inventory", "absent", "absents", n), wanted)
      executed += 1
    }
  }
  // Lookup happens before evaluation: a rule that always divides by zero must
  // still report a plain miss instead of a Plural error.
  let broken = t1b_build("nplurals=2; plural=n / (n - n)", entries)
  for n in [0UL, 1UL, 2UL] {
    let label = "broken rule at n=\{n}"
    t1b_expect_value(
      t1b_ng(broken, "absent", n),
      None,
      property,
      seed,
      executed,
      label,
    )
    t1b_expect_value(
      t1b_npg(broken, "inventory", "absent", n),
      None,
      property,
      seed,
      executed,
      label,
    )
    executed += 1
  }
  t1b_note(property, seed, executed)
}

///|
test "T1B B3 explicit empty plural slots survive the fallback" {
  let property = "T1B B3 explicit empty plural slots survive the fallback"
  let seed = 0UL
  let mut executed = 0
  let entries : Array[(Bytes, Bytes)] = [
    (b"blank\x00blanks", b"zero\x00\x00two"),
    (b"inventory\x04blank\x00blanks", b"ctx0\x00\x00ctx2"),
  ]
  let catalog = t1b_build("nplurals=3; plural=n % 3", entries)
  let plain : Array[(UInt64, String)] = [
    (0UL, "zero"),
    (1UL, ""),
    (2UL, "two"),
    (3UL, "zero"),
    (4UL, ""),
  ]
  for (n, wanted) in plain {
    t1b_expect_value(
      t1b_ng(catalog, "blank", n),
      Some(wanted),
      property,
      seed,
      executed,
      "blank at n=\{n}",
    )
    assert_eq(catalog.ngettext("blank", "blanks", n), wanted)
    executed += 1
  }
  let contextual : Array[(UInt64, String)] = [
    (0UL, "ctx0"),
    (1UL, ""),
    (2UL, "ctx2"),
    (3UL, "ctx0"),
    (4UL, ""),
  ]
  for (n, wanted) in contextual {
    t1b_expect_value(
      t1b_npg(catalog, "inventory", "blank", n),
      Some(wanted),
      property,
      seed,
      executed,
      "inventory/blank at n=\{n}",
    )
    assert_eq(catalog.npgettext("inventory", "blank", "blanks", n), wanted)
    executed += 1
  }
  t1b_note(property, seed, executed)
}

///|
test "T1B B3 short entry slots differ from an invalid rule index" {
  let property = "T1B B3 short entry slots differ from an invalid rule index"
  let seed = 0UL
  let mut executed = 0
  let entries : Array[(Bytes, Bytes)] = [
    (b"inventory\x04lamp\x00lamps", b"stock\x00stocks"),
    (b"lamp\x00lamps", b"lampe\x00lampes"),
  ]
  // The rule accepts index 2 while the entries carry only two slots, so this
  // is `idx < nplurals` but `idx >= available_forms`.
  let short = t1b_build("nplurals=3; plural=n % 3", entries)
  for n in [2UL, 5UL] {
    let label = "short slots at n=\{n}"
    t1b_expect_error(
      t1b_ng(short, "lamp", n),
      T1bWantSlot("lamp", 2, 2, 3),
      property,
      seed,
      executed,
      label,
    )
    t1b_expect_error(
      t1b_npg(short, "inventory", "lamp", n),
      T1bWantSlot("lamp", 2, 2, 3),
      property,
      seed,
      executed,
      label,
    )
    let wanted = t1b_source_form("lamp", "lamps", n)
    assert_eq(short.ngettext("lamp", "lamps", n), wanted)
    assert_eq(short.npgettext("inventory", "lamp", "lamps", n), wanted)
    executed += 1
  }
  // The complementary case: the index itself is not below nplurals.
  let narrow = t1b_build("nplurals=2; plural=n", entries)
  for n in [2UL, 9UL] {
    let label = "invalid index at n=\{n}"
    t1b_expect_error(
      t1b_ng(narrow, "lamp", n),
      T1bWantIndex(n, 2),
      property,
      seed,
      executed,
      label,
    )
    t1b_expect_error(
      t1b_npg(narrow, "inventory", "lamp", n),
      T1bWantIndex(n, 2),
      property,
      seed,
      executed,
      label,
    )
    let wanted = t1b_source_form("lamp", "lamps", n)
    assert_eq(narrow.ngettext("lamp", "lamps", n), wanted)
    assert_eq(narrow.npgettext("inventory", "lamp", "lamps", n), wanted)
    executed += 1
  }
  let singular_rule = "nplurals=3; plural=n+1"
  let singular_short = t1b_build(singular_rule, entries)
  let label = "\{singular_rule} with two slots at n=1"
  t1b_expect_error(
    t1b_ng(singular_short, "lamp", 1UL),
    T1bWantSlot("lamp", 2, 2, 3),
    property,
    seed,
    executed,
    label,
  )
  t1b_expect_error(
    t1b_npg(singular_short, "inventory", "lamp", 1UL),
    T1bWantSlot("lamp", 2, 2, 3),
    property,
    seed,
    executed,
    label,
  )
  assert_eq(singular_short.ngettext("lamp", "lamps", 1UL), "lamp")
  assert_eq(singular_short.npgettext("inventory", "lamp", "lamps", 1UL), "lamp")
  executed += 1
  t1b_note(property, seed, executed)
}

///|
test "T1B B3 ordinary lookups follow plural(1) and fall back to slot zero" {
  let property = "T1B B3 ordinary lookups follow plural(1) and fall back to slot zero"
  let seed = 0UL
  let mut executed = 0
  // plural(1) == 2, so an ordinary lookup must take slot 2 (SPEC.md:162).
  let rule = "nplurals=3; plural=(n != 0) ? 2 : 0"
  let three = t1b_build(rule, [
    (b"apple\x00apples", b"a0\x00a1\x00a2"),
    (b"empty", b""),
    (b"plain", b"plain-value"),
  ])
  assert_eq(three.plural_rule().nplurals, 3)
  assert_eq(three.try_gettext("apple"), Some("a2"))
  assert_eq(three.gettext("apple"), "a2")
  executed += 1
  // The same rule with only two slots: index 2 is legal, the slot is absent.
  let two = t1b_build(rule, [(b"apple\x00apples", b"a0\x00a1")])
  assert_eq(two.try_gettext("apple"), Some("a0"))
  assert_eq(two.gettext("apple"), "a0")
  executed += 1
  // plural(1) == 2 is not a legal index for nplurals=2: load falls back to 0.
  let overflow = t1b_build("nplurals=2; plural=n + 1", [
    (b"apple\x00apples", b"a0\x00a1"),
  ])
  assert_eq(overflow.plural_rule().nplurals, 2)
  assert_eq(overflow.try_gettext("apple"), Some("a0"))
  assert_eq(overflow.gettext("apple"), "a0")
  executed += 1
  // Singular and explicit empty entries keep their ordinary semantics.
  assert_eq(three.try_gettext("plain"), Some("plain-value"))
  assert_eq(three.gettext("plain"), "plain-value")
  assert_eq(three.try_gettext("empty"), Some(""))
  assert_eq(three.gettext("empty"), "")
  assert_eq(three.try_gettext("absent"), None)
  assert_eq(three.gettext("absent"), "absent")
  executed += 1
  t1b_note(property, seed, executed)
}
