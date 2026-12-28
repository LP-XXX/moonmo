///|
test "GNU precedence and associativity are reflected in the tree" {
  let n = VarN
  assert_eq(
    parse_expr("n||n&&n==n<n+n*!n"),
    Binary(
      LogicalOr,
      n,
      Binary(
        LogicalAnd,
        n,
        Binary(
          Eq,
          n,
          Binary(Lt, n, Binary(Add, n, Binary(Mul, n, Unary(LogicalNot, n)))),
        ),
      ),
    ),
  )
  assert_eq(parse_expr("n-n+n"), Binary(Add, Binary(Sub, n, n), n))
  assert_eq(
    parse_expr("n||n?n?n:1:n?2:n"),
    Ternary(
      Binary(LogicalOr, n, n),
      Ternary(n, n, Literal(1)),
      Ternary(n, Literal(2), n),
    ),
  )
}

///|
test "syntax errors retain the lookahead position" {
  for
    (input, expected) in [
      ("n n", TrailingTokens(found="n", pos=2)),
      ("(n", UnexpectedToken(expected=")", found="end of input", pos=2)),
      ("n ? 1", UnexpectedToken(expected=":", found="end of input", pos=5)),
      (
        "-1",
        UnexpectedToken(expected="n, decimal integer, ! or (", found="-", pos=0),
      ),
    ] {
    let err = try {
      ignore(parse_expr(input))
      None
    } catch {
      e => Some(e)
    }
    assert_eq(err, Some(expected))
  }
}

///|
test "depth limit applies to groups, unary, conditional and left-folded trees" {
  for (prefix, suffix) in [("(", ")"), ("!", ""), ("n?1:", ""), ("", "+1")] {
    let mut expr = "n"
    for _ in 0..<64 {
      expr = prefix + expr + suffix
    }
    ignore(parse_expr(expr))
    let err = try {
      ignore(parse_expr(prefix + expr + suffix))
      None
    } catch {
      e => Some(e)
    }
    assert_eq(err, Some(MaxDepthExceeded(limit=64)))
  }
}

///|
test "plural assignments may be reversed but must occur exactly once" {
  let fr = PluralRule::parse("plural=(n > 1); nplurals=2;")
  assert_eq(fr.eval_index(0), 0)
  assert_eq(fr.eval_index(2), 1)
  for expr in ["n == 1", "n != 1", "n >= 2", "n <= 1"] {
    assert_eq(
      PluralRule::parse(" plural = \{expr} ; nplurals = 2 "),
      PluralRule::parse("nplurals=2; plural=\{expr};"),
    )
  }
}

///|
test "header accepts a final semicolon and whitespace, and validates both fields" {
  for ending in ["", ";  "] {
    let rule = PluralRule::parse(" nplurals = 64 ; plural = n % 64 " + ending)
    assert_eq(rule.nplurals, 64)
    assert_eq(rule.source, "n % 64")
  }
  for count in ["", "0", "-1", "65", "99999999999999999999"] {
    let err = try {
      ignore(PluralRule::parse("nplurals=" + count + "; plural=n"))
      None
    } catch {
      e => Some(e)
    }
    assert_eq(err, Some(InvalidNplurals(value=count)))
  }
  for
    bad in [
      "plural=n", "nplurals=2; x=n", "nplurals=2; plural=n; x=1", "plural=n; plural=1;",
      "nplurals=2; nplurals=3;", "plural=n;", "plural=n; nplurals=2; extra=0", "plural=n; nplurals=2;;",
    ] {
    let err = try {
      ignore(PluralRule::parse(bad))
      None
    } catch {
      e => Some(e)
    }
    assert_true(err is Some(MalformedPluralHeader(raw=_, reason=_)))
  }
  assert_eq(
    PluralRule::parse("nplurals=2; plural=(n != 1);"),
    PluralRule::default_germanic(),
  )
}
