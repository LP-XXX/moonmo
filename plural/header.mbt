///|
/// Create the default two-form rule with index zero for n=1 and one otherwise.
/// Example: `@plural.PluralRule::default_germanic()`.
pub fn PluralRule::default_germanic() -> PluralRule {
  { nplurals: 2, expr: Binary(NotEq, VarN, Literal(1)), source: "(n != 1)", }
}

///|
/// Compile a Plural-Forms value. Raises PluralError for invalid assignments, counts outside 1..64 or expression errors.
/// Example: `@plural.PluralRule::parse("nplurals=2; plural=n!=1;")`.
pub fn PluralRule::parse(header_value : String) -> PluralRule raise PluralError {
  fn bad(reason : String) -> PluralError {
    MalformedPluralHeader(raw=header_value, reason~)
  }
  guard header_value.split_once(";") is Some((first, tail)) else {
    raise bad("expected nplurals and plural assignments")
  }
  let second = match tail.split_once(";") {
    Some((field, rest)) => {
      if !rest.trim().is_empty() {
        raise bad("unexpected field after plural assignments")
      }
      field
    }
    None => tail
  }
  // Split only the assignment sign: the expression may contain ==, !=, <= or >=.
  guard first.split_once("=") is Some((k1, v1)) &&
    second.split_once("=") is Some((k2, v2)) else {
    raise bad("expected nplurals and plural assignments")
  }
  let (digits, expr) = match (k1.trim(), k2.trim()) {
    ("nplurals", "plural") => (v1.trim(), v2.trim())
    ("plural", "nplurals") => (v2.trim(), v1.trim())
    _ => raise bad("expected one nplurals and one plural assignment")
  }
  let mut nplurals = 0
  for c in digits {
    if c < '0' || c > '9' {
      raise InvalidNplurals(value=digits.to_owned())
    }
    nplurals = nplurals * 10 + c.to_int() - 48
    if nplurals > 64 {
      raise InvalidNplurals(value=digits.to_owned())
    }
  }
  if nplurals == 0 {
    raise InvalidNplurals(value=digits.to_owned())
  }
  let source = expr.to_owned()
  { nplurals, source, expr: parse_expr(source), }
}
