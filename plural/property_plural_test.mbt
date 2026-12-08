///|
// T1B property group B1/B2: deterministic Plural-Forms properties.
//
// The PRNG repeats T1A's SplitMix64 helper (`T1aRng`, 16-41 of the root
// blackbox file `property_lookup_test.mbt`) with the same fixed decimal seed
// convention. It is repeated instead of imported because the root blackbox
// helpers are not visible from the `plural` test package and the reverse
// dependency (root -> plural) makes them unreachable by design.
//
// `@plural.BinaryOp` and `@plural.PluralExpr` are read-only for other packages
// (`pub` without `pub(all)`), so a blackbox test cannot build production
// values. The shared reference model therefore uses the test-local
// `T1bTree`/`T1bOp` mirror, renders source text from it, and reads production
// trees back only through patterns.
const T1B_EVAL_LIMIT : Int32 = 4096

///|
struct T1bRng {
  mut state : UInt64
}

///|
fn t1b_rng(seed : UInt64) -> T1bRng {
  { state: seed, }
}

///|
fn T1bRng::next(self : T1bRng) -> UInt64 {
  self.state = self.state + 0x9E3779B97F4A7C15
  let mut z = self.state
  z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9
  z = (z ^ (z >> 27)) * 0x94D049BB133111EB
  z ^ (z >> 31)
}

///|
fn T1bRng::below(self : T1bRng, bound : Int32) -> Int32 {
  if bound <= 0 {
    0
  } else {
    (self.next() % bound.to_uint64()).to_int()
  }
}

///|
fn T1bRng::pick(self : T1bRng, values : Array[UInt64]) -> UInt64 {
  let size : Int32 = values.length()
  values[self.below(size).to_int()]
}

///|
// The 13 binary operators of SPEC.md:222-236, mirrored one for one.
#derive(Eq)
enum T1bOp {
  T1bOr
  T1bAnd
  T1bEq
  T1bNotEq
  T1bLt
  T1bLtEq
  T1bGt
  T1bGtEq
  T1bAdd
  T1bSub
  T1bMul
  T1bDiv
  T1bMod
}

///|
// Test-local tree shared by the generator and the reference model; the parser
// only ever sees the rendered source text.
enum T1bTree {
  T1bVar
  T1bLit(UInt64)
  T1bNot(T1bTree)
  T1bBin(T1bOp, T1bTree, T1bTree)
  T1bCond(T1bTree, T1bTree, T1bTree)
}

///|
fn t1b_ops() -> Array[T1bOp] {
  [
    T1bOr,
    T1bAnd,
    T1bEq,
    T1bNotEq,
    T1bLt,
    T1bLtEq,
    T1bGt,
    T1bGtEq,
    T1bAdd,
    T1bSub,
    T1bMul,
    T1bDiv,
    T1bMod,
  ]
}

///|
fn t1b_literals() -> Array[UInt64] {
  [
    0UL, 1UL, 2UL, 3UL, 5UL, 7UL, 10UL, 11UL, 21UL, 100UL, 101UL, 1000000UL, 0x7fffffffffffffffUL,
    0x8000000000000000UL, 0xfffffffffffffffeUL, 0xffffffffffffffffUL,
  ]
}

///|
fn t1b_counts() -> Array[UInt64] {
  [
    0UL, 1UL, 2UL, 3UL, 10UL, 11UL, 21UL, 100UL, 101UL, 1000000UL, 0x7fffffffffffffffUL,
    0x8000000000000000UL, 0xfffffffffffffffeUL, 0xffffffffffffffffUL,
  ]
}

///|
fn t1b_gen(rng : T1bRng, depth : Int32) -> T1bTree {
  if depth <= 0 {
    return if rng.below(3) == 0 {
      T1bVar
    } else {
      T1bLit(rng.pick(t1b_literals()))
    }
  }
  match rng.below(5) {
    0 => T1bNot(t1b_gen(rng, depth - 1))
    1 =>
      T1bCond(
        t1b_gen(rng, depth - 1),
        t1b_gen(rng, depth - 1),
        t1b_gen(rng, depth - 1),
      )
    2 | 3 => {
      let ops = t1b_ops()
      let op = ops[rng.below(13).to_int()]
      T1bBin(op, t1b_gen(rng, depth - 1), t1b_gen(rng, depth - 1))
    }
    _ => T1bVar
  }
}

///|
fn t1b_op_prec(op : T1bOp) -> Int32 {
  match op {
    T1bOr => 2
    T1bAnd => 3
    T1bEq | T1bNotEq => 4
    T1bLt | T1bLtEq | T1bGt | T1bGtEq => 5
    T1bAdd | T1bSub => 6
    T1bMul | T1bDiv | T1bMod => 7
  }
}

///|
fn t1b_prec(tree : T1bTree) -> Int32 {
  match tree {
    T1bCond(_, _, _) => 1
    T1bBin(op, _, _) => t1b_op_prec(op)
    _ => 8
  }
}

///|
fn t1b_symbol(op : T1bOp) -> String {
  match op {
    T1bOr => "||"
    T1bAnd => "&&"
    T1bEq => "=="
    T1bNotEq => "!="
    T1bLt => "<"
    T1bLtEq => "<="
    T1bGt => ">"
    T1bGtEq => ">="
    T1bAdd => "+"
    T1bSub => "-"
    T1bMul => "*"
    T1bDiv => "/"
    T1bMod => "%"
  }
}

///|
fn t1b_wrap(tree : T1bTree, parent : Int32, right : Bool) -> String {
  let body = t1b_body(tree)
  let prec = t1b_prec(tree)
  if prec < parent || (right && prec == parent) {
    "(" + body + ")"
  } else {
    body
  }
}

///|
// Minimal-parenthesis rendering: a subtree is bracketed only where precedence
// or the left-associative reading of equal precedence would change the tree.
fn t1b_body(tree : T1bTree) -> String {
  match tree {
    T1bVar => "n"
    T1bLit(value) => value.to_string()
    T1bNot(arg) => "!" + t1b_wrap(arg, 8, false)
    T1bBin(op, left, right) => {
      let prec = t1b_prec(tree)
      t1b_wrap(left, prec, false) +
      " " +
      t1b_symbol(op) +
      " " +
      t1b_wrap(right, prec, true)
    }
    T1bCond(cond, yes, no) =>
      t1b_wrap(cond, 2, false) +
      " ? " +
      t1b_wrap(yes, 1, false) +
      " : " +
      t1b_wrap(no, 1, false)
  }
}

///|
// Fully bracketed rendering of the model tree. Comparing it with the same
// rendering of the parsed production tree proves grouping, not just values.
fn t1b_canon(tree : T1bTree) -> String {
  match tree {
    T1bVar => "n"
    T1bLit(value) => value.to_string()
    T1bNot(arg) => "(!\{t1b_canon(arg)})"
    T1bBin(op, left, right) =>
      "(\{t1b_canon(left)} \{t1b_symbol(op)} \{t1b_canon(right)})"
    T1bCond(cond, yes, no) =>
      "(\{t1b_canon(cond)} ? \{t1b_canon(yes)} : \{t1b_canon(no)})"
  }
}

///|
fn t1b_ast_symbol(op : @plural.BinaryOp) -> String {
  match op {
    LogicalOr => "||"
    LogicalAnd => "&&"
    Eq => "=="
    NotEq => "!="
    Lt => "<"
    LtEq => "<="
    Gt => ">"
    GtEq => ">="
    Add => "+"
    Sub => "-"
    Mul => "*"
    Div => "/"
    Mod => "%"
  }
}

///|
fn t1b_canon_ast(expr : @plural.PluralExpr) -> String {
  match expr {
    VarN => "n"
    Literal(value) => value.to_string()
    Unary(_, arg) => "(!\{t1b_canon_ast(arg)})"
    Binary(op, left, right) =>
      "(\{t1b_canon_ast(left)} \{t1b_ast_symbol(op)} \{t1b_canon_ast(right)})"
    Ternary(cond, yes, no) =>
      "(\{t1b_canon_ast(cond)} ? \{t1b_canon_ast(yes)} : \{t1b_canon_ast(no)})"
  }
}

///|
// Independent model: UInt64 wraparound, boolean results as 0/1 and GNU short
// circuit. `None` means division or remainder by zero and nothing else.
fn t1b_ref(tree : T1bTree, n : UInt64) -> UInt64? {
  match tree {
    T1bVar => Some(n)
    T1bLit(value) => Some(value)
    T1bNot(arg) =>
      match t1b_ref(arg, n) {
        None => None
        Some(value) => Some(if value == 0UL { 1UL } else { 0UL })
      }
    T1bCond(cond, yes, no) =>
      match t1b_ref(cond, n) {
        None => None
        Some(value) =>
          if value == 0UL {
            t1b_ref(no, n)
          } else {
            t1b_ref(yes, n)
          }
      }
    T1bBin(op, left, right) => {
      let first = match t1b_ref(left, n) {
        None => return None
        Some(value) => value
      }
      if op == T1bOr && first != 0UL {
        return Some(1UL)
      }
      if op == T1bAnd && first == 0UL {
        return Some(0UL)
      }
      let second = match t1b_ref(right, n) {
        None => return None
        Some(value) => value
      }
      match op {
        T1bOr | T1bAnd => Some(if second != 0UL { 1UL } else { 0UL })
        T1bEq => Some(if first == second { 1UL } else { 0UL })
        T1bNotEq => Some(if first != second { 1UL } else { 0UL })
        T1bLt => Some(if first < second { 1UL } else { 0UL })
        T1bLtEq => Some(if first <= second { 1UL } else { 0UL })
        T1bGt => Some(if first > second { 1UL } else { 0UL })
        T1bGtEq => Some(if first >= second { 1UL } else { 0UL })
        T1bAdd => Some(first + second)
        T1bSub => Some(first - second)
        T1bMul => Some(first * second)
        T1bDiv => if second == 0UL { None } else { Some(first / second) }
        T1bMod => if second == 0UL { None } else { Some(first % second) }
      }
    }
  }
}

///|
fn t1b_bump(counts : Map[String, Int32], key : String) -> Unit {
  counts[key] = counts.get(key).unwrap_or(0) + 1
}

///|
fn t1b_tally(
  tree : T1bTree,
  ops : Map[String, Int32],
  nodes : Map[String, Int32],
) -> Unit {
  match tree {
    T1bVar | T1bLit(_) => ()
    T1bNot(arg) => {
      t1b_bump(nodes, "!")
      t1b_tally(arg, ops, nodes)
    }
    T1bCond(cond, yes, no) => {
      t1b_bump(nodes, "?:")
      t1b_tally(cond, ops, nodes)
      t1b_tally(yes, ops, nodes)
      t1b_tally(no, ops, nodes)
    }
    T1bBin(op, left, right) => {
      t1b_bump(ops, t1b_symbol(op))
      t1b_tally(left, ops, nodes)
      t1b_tally(right, ops, nodes)
    }
  }
}

///|
fn t1b_parse_err(source : String) -> @plural.PluralError? {
  try {
    ignore(@plural.parse_expr(source))
    None
  } catch {
    error => Some(error)
  }
}

///|
fn t1b_rule_err(source : String) -> @plural.PluralError? {
  try {
    ignore(@plural.PluralRule::parse(source))
    None
  } catch {
    error => Some(error)
  }
}

///|
fn t1b_eval_err(expr : @plural.PluralExpr, n : UInt64) -> @plural.PluralError? {
  try {
    ignore(expr.eval(n))
    None
  } catch {
    error => Some(error)
  }
}

///|
fn t1b_index_err(rule : @plural.PluralRule, n : UInt64) -> @plural.PluralError? {
  try {
    ignore(rule.eval_index(n))
    None
  } catch {
    error => Some(error)
  }
}

///|
// Test-local expectation for every PluralError variant the SPEC pins, so the
// exact variant and its diagnostic fields can be asserted without building
// read-only production values.
enum T1bErr {
  T1bDivByZero
  T1bLimit(Int32)
  T1bIndex(UInt64, Int32)
  T1bOverflow(String, Int32)
  T1bBadChar(Char, Int32)
  T1bBadToken(String, String)
  T1bTrailing(String)
  T1bNplurals(String)
  T1bMalformed(String)
  T1bDepth(Int32)
}

///|
fn t1b_err_text(expected : T1bErr) -> String {
  match expected {
    T1bDivByZero => "DivisionByZero"
    T1bLimit(limit) => "EvalLimitExceeded(limit=\{limit})"
    T1bIndex(index, nplurals) =>
      "InvalidPluralIndex(index=\{index}, nplurals=\{nplurals})"
    T1bOverflow(lexeme, pos) => "IntegerOverflow(lexeme=\{lexeme}, pos=\{pos})"
    T1bBadChar(ch, pos) => "UnexpectedChar(ch=\{ch}, pos=\{pos})"
    T1bBadToken(expect, found) =>
      "UnexpectedToken(expected=\{expect}, found=\{found})"
    T1bTrailing(found) => "TrailingTokens(found=\{found})"
    T1bNplurals(value) => "InvalidNplurals(value=\{value})"
    T1bMalformed(raw) => "MalformedPluralHeader(raw=\{raw})"
    T1bDepth(limit) => "MaxDepthExceeded(limit=\{limit})"
  }
}

///|
fn t1b_err_matches(actual : @plural.PluralError?, expected : T1bErr) -> Bool {
  match (actual, expected) {
    (Some(DivisionByZero), T1bDivByZero) => true
    (Some(EvalLimitExceeded(limit=got)), T1bLimit(want)) => got == want
    (
      Some(InvalidPluralIndex(index=got_index, nplurals=got_nplurals)),
      T1bIndex(want_index, want_nplurals),
    ) => got_index == want_index && got_nplurals == want_nplurals
    (
      Some(IntegerOverflow(lexeme=got_lexeme, pos=got_pos)),
      T1bOverflow(want_lexeme, want_pos),
    ) => got_lexeme == want_lexeme && got_pos == want_pos
    (Some(UnexpectedChar(ch=got_ch, pos=got_pos)), T1bBadChar(want_ch, want_pos)
    ) => got_ch == want_ch && got_pos == want_pos
    (
      Some(UnexpectedToken(expected=got_expect, found=got_found, ..)),
      T1bBadToken(want_expect, want_found),
    ) => got_expect == want_expect && got_found == want_found
    (Some(TrailingTokens(found=got, ..)), T1bTrailing(want)) => got == want
    (Some(InvalidNplurals(value=got)), T1bNplurals(want)) => got == want
    (Some(MalformedPluralHeader(raw=got, ..)), T1bMalformed(want)) =>
      got == want
    (Some(MaxDepthExceeded(limit=got)), T1bDepth(want)) => got == want
    _ => false
  }
}

///|
fn t1b_show_err(actual : @plural.PluralError?) -> String {
  match actual {
    None => "no error"
    Some(error) => "\{error}"
  }
}

///|
fn t1b_mismatch(
  property : String,
  seed : UInt64,
  sample : Int32,
  detail : String,
) -> Unit raise {
  fail("\{property} seed=\{seed} sample=\{sample}: \{detail}")
}

///|
fn t1b_expect_error(
  property : String,
  seed : UInt64,
  sample : Int32,
  source : String,
  actual : @plural.PluralError?,
  expected : T1bErr,
) -> Unit raise {
  if !t1b_err_matches(actual, expected) {
    t1b_mismatch(
      property,
      seed,
      sample,
      "<\{source}> expected \{t1b_err_text(expected)}, got \{t1b_show_err(actual)}",
    )
  }
}

///|
fn t1b_note(property : String, seed : UInt64, executed : Int32) -> Unit {
  println("T1B_COUNT|\{property}|\{seed}|\{executed}")
}

///|
fn t1b_grouped(levels : Int32) -> String {
  let open = StringBuilder()
  let close = StringBuilder()
  for _ in 0..<levels {
    open.write_string("(")
    close.write_string(")")
  }
  open.to_string() + "n" + close.to_string()
}

///|
fn t1b_nots(levels : Int32) -> String {
  let text = StringBuilder()
  for _ in 0..<levels {
    text.write_string("!")
  }
  text.to_string() + "n"
}

///|
fn t1b_chain(levels : Int32) -> String {
  let text = StringBuilder()
  text.write_string("n")
  for _ in 0..<levels {
    text.write_string("+1")
  }
  text.to_string()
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
// Expected outcome of one `eval` call: an exact value, or the single
// arithmetic error the SPEC allows here.
enum T1bWant {
  T1bWantValue(UInt64)
  T1bWantDivision
}

///|
test "T1B B1 random trees match an independent reference evaluator" {
  let property = "T1B B1 random trees match an independent reference evaluator"
  let seed = 20261207UL
  let rng = t1b_rng(seed)
  let ops : Map[String, Int32] = Map([])
  let nodes : Map[String, Int32] = Map([])
  let mut executed = 0
  for sample in 0..<240 {
    let tree = t1b_gen(rng, 1 + rng.below(4))
    t1b_tally(tree, ops, nodes)
    let source = t1b_body(tree)
    let parsed = @plural.parse_expr(source)
    let canon_ast = t1b_canon_ast(parsed)
    let canon_model = t1b_canon(tree)
    if canon_ast != canon_model {
      t1b_mismatch(
        property,
        seed,
        sample,
        "<\{source}> parsed as \{canon_ast}, model is \{canon_model}",
      )
    }
    for n in t1b_counts() {
      let expected = t1b_ref(tree, n)
      match t1b_eval_err(parsed, n) {
        Some(DivisionByZero) =>
          if expected is Some(value) {
            t1b_mismatch(
              property,
              seed,
              sample,
              "<\{source}> at n=\{n}: raised, model \{value}",
            )
          }
        Some(error) =>
          t1b_mismatch(
            property,
            seed,
            sample,
            "<\{source}> at n=\{n}: unexpected \{error}",
          )
        None =>
          match expected {
            None =>
              t1b_mismatch(
                property,
                seed,
                sample,
                "<\{source}> at n=\{n}: model expected division by zero",
              )
            Some(value) => {
              let actual = parsed.eval(n)
              if actual != value {
                t1b_mismatch(
                  property,
                  seed,
                  sample,
                  "<\{source}> at n=\{n}: \{actual} != model \{value}",
                )
              }
            }
          }
      }
      executed += 1
    }
  }
  let coverage = StringBuilder()
  for op in t1b_ops() {
    let hits = ops.get(t1b_symbol(op)).unwrap_or(0)
    assert_true(hits > 0)
    coverage.write_string("\{t1b_symbol(op)}=\{hits} ")
  }
  let nots = nodes.get("!").unwrap_or(0)
  let conds = nodes.get("?:").unwrap_or(0)
  assert_true(nots > 0 && conds > 0)
  println("T1B_COVER|\{property}|!=\{nots}|?:=\{conds}|\{coverage.to_string()}")
  t1b_note(property, seed, executed)
}

///|
test "T1B B1 precedence and associativity grouping is distinguishable" {
  let property = "T1B B1 precedence and associativity grouping is distinguishable"
  let seed = 0UL
  let rows : Array[(String, UInt64, UInt64)] = [
    ("2 + 3 * 4", 0UL, 14UL),
    ("20 - 3 - 2", 0UL, 15UL),
    ("3 - 2 - 1", 0UL, 0UL),
    ("40 / 4 / 2", 0UL, 5UL),
    ("17 % 5 % 3", 0UL, 2UL),
    ("20 % 6 % 4", 0UL, 2UL),
    ("1 - 2 + 3", 0UL, 2UL),
    ("100 / 10 * 3", 0UL, 30UL),
    ("2 * 3 % 4", 0UL, 2UL),
    ("1 || 0 && 0", 0UL, 1UL),
    ("0 && 1 == 0", 0UL, 0UL),
    ("2 < 3 == 1", 0UL, 1UL),
    ("1 < 2 <= 2", 0UL, 1UL),
    ("1 + 2 < 4", 0UL, 1UL),
    ("2 * 3 < 7", 0UL, 1UL),
    ("!0 + 1", 0UL, 2UL),
    ("!1 + 1", 0UL, 1UL),
    ("1 ? 10 : 0 ? 20 : 30", 0UL, 10UL),
    ("0 ? 10 : 1 ? 20 : 30", 0UL, 20UL),
    ("0 ? 7 : 1 ? 8 : 9", 0UL, 8UL),
    ("1 || 0 ? 5 : 6", 0UL, 5UL),
    ("(1 ? 2 : 3) + 4", 0UL, 6UL),
    ("2 + 3 == 5", 0UL, 1UL),
    ("n + 1", 5UL, 6UL),
    ("(n)", 7UL, 7UL),
  ]
  let mut executed = 0
  for (source, n, expected) in rows {
    let actual = @plural.parse_expr(source).eval(n)
    if actual != expected {
      t1b_mismatch(
        property,
        seed,
        executed,
        "<\{source}> at n=\{n}: \{actual} != \{expected}",
      )
    }
    executed += 1
  }
  t1b_note(property, seed, executed)
}

///|
test "T1B B1 short circuit skips division by zero at n == 0" {
  let property = "T1B B1 short circuit skips division by zero at n == 0"
  let seed = 0UL
  let rows : Array[(String, UInt64, T1bWant)] = [
    ("n == 0 || (100 / n) > 1", 0UL, T1bWantValue(1UL)),
    ("n == 0 || (100 % n) == 0", 0UL, T1bWantValue(1UL)),
    ("n != 0 && (100 % n) == 0", 0UL, T1bWantValue(0UL)),
    ("n != 0 && (100 / n) > 1", 0UL, T1bWantValue(0UL)),
    ("n != 0 && (1 / n) > 0", 0UL, T1bWantValue(0UL)),
    ("n == 0 ? 7 : 100 / n", 0UL, T1bWantValue(7UL)),
    ("n != 0 ? 100 / n : 9", 0UL, T1bWantValue(9UL)),
    ("0 ? 1 / n : 2", 0UL, T1bWantValue(2UL)),
    ("n == 0 || (100 / n) > 1", 1UL, T1bWantValue(1UL)),
    ("n != 0 && (100 % n) == 0", 1UL, T1bWantValue(1UL)),
    ("n == 0 ? 7 : 100 / n", 4UL, T1bWantValue(25UL)),
    ("n == 0 || (100 / n) > 1", 101UL, T1bWantValue(0UL)),
    ("n != 0 ? 100 / n : 9", 101UL, T1bWantValue(0UL)),
    ("n == 1 ? 1 / (n - 1) : 2", 1UL, T1bWantDivision),
  ]
  let mut executed = 0
  for (source, n, expected) in rows {
    let expr = @plural.parse_expr(source)
    let error = t1b_eval_err(expr, n)
    match (expected, error) {
      (T1bWantValue(want), None) => {
        let actual = expr.eval(n)
        if actual != want {
          t1b_mismatch(
            property,
            seed,
            executed,
            "<\{source}> at n=\{n}: \{actual} != \{want}",
          )
        }
      }
      (T1bWantValue(want), Some(error)) =>
        t1b_mismatch(
          property,
          seed,
          executed,
          "<\{source}> at n=\{n}: \{error}, wanted \{want}",
        )
      (T1bWantDivision, Some(DivisionByZero)) => ()
      (T1bWantDivision, Some(error)) =>
        t1b_mismatch(
          property,
          seed,
          executed,
          "<\{source}> at n=\{n}: \{error}, wanted DivisionByZero",
        )
      (T1bWantDivision, None) =>
        t1b_mismatch(
          property,
          seed,
          executed,
          "<\{source}> at n=\{n}: did not raise",
        )
    }
    executed += 1
  }
  t1b_note(property, seed, executed)
}

///|
test "T1B B1 uint64 wraparound matches the reference near the maximum" {
  let property = "T1B B1 uint64 wraparound matches the reference near the maximum"
  let seed = 0UL
  let max = 0xffffffffffffffffUL
  let rows : Array[(String, UInt64, UInt64)] = [
    ("18446744073709551615 + 1", 0UL, 0UL),
    ("18446744073709551615 * 2", 0UL, 0xfffffffffffffffeUL),
    ("0 - 1", 0UL, max),
    ("9223372036854775808 * 2", 0UL, 0UL),
    ("n + n", max, 0xfffffffffffffffeUL),
    ("n * n", max, 1UL),
    ("n - 1", 0UL, max),
    ("n + 1", max, 0UL),
    ("n / 2", max, 0x7fffffffffffffffUL),
    ("n % 10", max, 5UL),
    ("n >= 18446744073709551614", max, 1UL),
    ("n < 18446744073709551615", max, 0UL),
    ("n > 9223372036854775807", max, 1UL),
    ("n + n == n * 2", max, 1UL),
    ("18446744073709551615 / 18446744073709551615", 0UL, 1UL),
    ("18446744073709551615 % 18446744073709551615", 0UL, 0UL),
  ]
  let mut executed = 0
  for (source, n, expected) in rows {
    let actual = @plural.parse_expr(source).eval(n)
    if actual != expected {
      t1b_mismatch(
        property,
        seed,
        executed,
        "<\{source}> at n=\{n}: \{actual} != \{expected}",
      )
    }
    executed += 1
  }
  t1b_note(property, seed, executed)
}

///|
test "T1B B2 division and remainder by zero raise DivisionByZero" {
  let property = "T1B B2 division and remainder by zero raise DivisionByZero"
  let seed = 0UL
  let rows : Array[(String, UInt64)] = [
    ("n / 0", 5UL),
    ("n % 0", 5UL),
    ("0 / 0", 0UL),
    ("0 % 0", 0UL),
    ("n / (n - n)", 5UL),
    ("n % (n - n)", 5UL),
    ("(n - n) / (n - n)", 0UL),
    ("1 / (n * 0)", 3UL),
    ("1 % (n - n)", 3UL),
    ("18446744073709551615 % (n - n)", 7UL),
  ]
  let mut executed = 0
  for (source, n) in rows {
    let expr = @plural.parse_expr(source)
    t1b_expect_error(
      property,
      seed,
      executed,
      source,
      t1b_eval_err(expr, n),
      T1bDivByZero,
    )
    let rule = @plural.PluralRule::parse("nplurals=2; plural=" + source)
    t1b_expect_error(
      property,
      seed,
      executed,
      source,
      t1b_index_err(rule, n),
      T1bDivByZero,
    )
    executed += 1
  }
  t1b_note(property, seed, executed)
}

///|
test "T1B B2 evaluation budget stops at 4096 visited nodes" {
  let property = "T1B B2 evaluation budget stops at 4096 visited nodes"
  let seed = 0UL
  let mut executed = 0
  // A depth-compliant tree with exactly 4096 visited nodes still evaluates.
  let exact = "!" + t1b_balanced(2048)
  assert_eq(@plural.parse_expr(exact).eval(1UL), 0UL)
  executed += 1
  let over = "!" + exact
  t1b_expect_error(
    property,
    seed,
    executed,
    over[:64].to_owned(),
    t1b_eval_err(@plural.parse_expr(over), 1UL),
    T1bLimit(T1B_EVAL_LIMIT),
  )
  executed += 1
  // 16383 visited nodes: the budget, not the parser, must stop this one.
  let wide = t1b_balanced(8192)
  t1b_expect_error(
    property,
    seed,
    executed,
    wide[:64].to_owned(),
    t1b_eval_err(@plural.parse_expr(wide), 0UL),
    T1bLimit(T1B_EVAL_LIMIT),
  )
  executed += 1
  let rule = @plural.PluralRule::parse("nplurals=2; plural=" + over)
  t1b_expect_error(
    property,
    seed,
    executed,
    over[:64].to_owned(),
    t1b_index_err(rule, 0UL),
    T1bLimit(T1B_EVAL_LIMIT),
  )
  executed += 1
  let deep_rule = @plural.PluralRule::parse("nplurals=2; plural=" + wide)
  t1b_expect_error(
    property,
    seed,
    executed,
    wide[:64].to_owned(),
    t1b_index_err(deep_rule, 1UL),
    T1bLimit(T1B_EVAL_LIMIT),
  )
  executed += 1
  t1b_note(property, seed, executed)
}

///|
test "T1B B2 lexer and parser diagnostics keep exact variants" {
  let property = "T1B B2 lexer and parser diagnostics keep exact variants"
  let seed = 0UL
  let mut executed = 0
  let lexemes : Array[(String, T1bErr)] = [
    ("18446744073709551616", T1bOverflow("18446744073709551616", 0)),
    ("n + 99999999999999999999999", T1bOverflow("99999999999999999999999", 4)),
    ("n @ 1", T1bBadChar('@', 2)),
    ("n = 1", T1bBadChar('=', 2)),
    ("n & 1", T1bBadChar('&', 2)),
    ("n | 1", T1bBadChar('|', 2)),
    ("n ^ 1", T1bBadChar('^', 2)),
    ("n$", T1bBadChar('$', 1)),
  ]
  for (source, expected) in lexemes {
    t1b_expect_error(
      property,
      seed,
      executed,
      source,
      t1b_parse_err(source),
      expected,
    )
    executed += 1
  }
  let tokens : Array[(String, T1bErr)] = [
    ("", T1bBadToken("n, decimal integer, ! or (", "end of input")),
    ("n +", T1bBadToken("n, decimal integer, ! or (", "end of input")),
    ("(n", T1bBadToken(")", "end of input")),
    ("1 ? 2", T1bBadToken(":", "end of input")),
    ("! ", T1bBadToken("n, decimal integer, ! or (", "end of input")),
  ]
  for (source, expected) in tokens {
    t1b_expect_error(
      property,
      seed,
      executed,
      source,
      t1b_parse_err(source),
      expected,
    )
    executed += 1
  }
  let trailing : Array[(String, T1bErr)] = [
    ("n n", T1bTrailing("n")),
    ("1 2", T1bTrailing("2")),
    ("n == 1 n", T1bTrailing("n")),
  ]
  for (source, expected) in trailing {
    t1b_expect_error(
      property,
      seed,
      executed,
      source,
      t1b_parse_err(source),
      expected,
    )
    executed += 1
  }
  let headers : Array[(String, T1bErr)] = [
    ("nplurals=0; plural=0", T1bNplurals("0")),
    ("nplurals=65; plural=n", T1bNplurals("65")),
    ("nplurals=; plural=0", T1bNplurals("")),
    (
      "nplurals=2; plural=18446744073709551616",
      T1bOverflow("18446744073709551616", 0),
    ),
    ("nplurals=2; plural=n @ 1", T1bBadChar('@', 2)),
    (
      "nplurals=2; plural=n +",
      T1bBadToken("n, decimal integer, ! or (", "end of input"),
    ),
    ("nplurals=2; plural=n n", T1bTrailing("n")),
  ]
  for (source, expected) in headers {
    t1b_expect_error(
      property,
      seed,
      executed,
      source,
      t1b_rule_err(source),
      expected,
    )
    executed += 1
  }
  let malformed : Array[(String, T1bErr)] = [
    ("plural=n", T1bMalformed("plural=n")),
    ("nplurals=2", T1bMalformed("nplurals=2")),
    ("nplurals=2; n=x", T1bMalformed("nplurals=2; n=x")),
    ("nplurals=2; plural=n; x=1", T1bMalformed("nplurals=2; plural=n; x=1")),
  ]
  for (source, expected) in malformed {
    t1b_expect_error(
      property,
      seed,
      executed,
      source,
      t1b_rule_err(source),
      expected,
    )
    executed += 1
  }
  t1b_note(property, seed, executed)
}

///|
test "T1B B2 depth limit accepts 64 and rejects 65 through 120" {
  let property = "T1B B2 depth limit accepts 64 and rejects 65 through 120"
  let seed = 0UL
  let mut executed = 0
  let zero_depth = @plural.parse_expr("n")
  assert_eq(zero_depth.eval(0UL), 0UL)
  assert_eq(zero_depth.eval(1UL), 1UL)
  executed += 1
  for levels in [1, 32, 63, 64] {
    assert_eq(@plural.parse_expr(t1b_grouped(levels)).eval(1UL), 1UL)
    executed += 1
  }
  for levels in [1, 63, 64] {
    assert_eq(
      @plural.parse_expr(t1b_chain(levels)).eval(0UL),
      levels.to_uint64(),
    )
    executed += 1
  }
  for levels in [2, 62, 64] {
    assert_eq(@plural.parse_expr(t1b_nots(levels)).eval(1UL), 1UL)
    executed += 1
  }
  for levels in [1, 63] {
    assert_eq(@plural.parse_expr(t1b_nots(levels)).eval(1UL), 0UL)
    executed += 1
  }
  for levels in [1, 63, 64] {
    assert_eq(@plural.parse_expr(t1b_ternaries(levels)).eval(0UL), 0UL)
    assert_eq(@plural.parse_expr(t1b_ternaries(levels)).eval(1UL), 7UL)
    executed += 1
  }
  for levels in [65, 66, 80, 100, 120] {
    for
      source in [
        t1b_grouped(levels),
        t1b_nots(levels),
        t1b_ternaries(levels),
        t1b_chain(levels),
      ] {
      t1b_expect_error(
        property,
        seed,
        executed,
        source[:32].to_owned(),
        t1b_parse_err(source),
        T1bDepth(64),
      )
      executed += 1
    }
  }
  t1b_note(property, seed, executed)
}

///|
test "T1B B2 eval_index rejects indices at or beyond nplurals" {
  let property = "T1B B2 eval_index rejects indices at or beyond nplurals"
  let seed = 0UL
  let max = 0xffffffffffffffffUL
  let invalid : Array[(String, UInt64, T1bErr)] = [
    ("nplurals=2; plural=n", 2UL, T1bIndex(2UL, 2)),
    ("nplurals=2; plural=n", 3UL, T1bIndex(3UL, 2)),
    ("nplurals=2; plural=n", max, T1bIndex(max, 2)),
    ("nplurals=1; plural=n % 2", 1UL, T1bIndex(1UL, 1)),
    ("nplurals=3; plural=n - 1", 0UL, T1bIndex(max, 3)),
    ("nplurals=64; plural=n % 65", 64UL, T1bIndex(64UL, 64)),
  ]
  let mut executed = 0
  for (source, n, expected) in invalid {
    let rule = @plural.PluralRule::parse(source)
    t1b_expect_error(
      property,
      seed,
      executed,
      source,
      t1b_index_err(rule, n),
      expected,
    )
    executed += 1
  }
  let valid : Array[(String, UInt64, Int32)] = [
    ("nplurals=2; plural=(n != 1)", 0UL, 1),
    ("nplurals=2; plural=(n != 1)", 1UL, 0),
    ("nplurals=2; plural=(n != 1)", 2UL, 1),
    ("nplurals=3; plural=n % 3", 7UL, 1),
    ("nplurals=1; plural=0", 100UL, 0),
    ("nplurals=64; plural=n % 64", 63UL, 63),
    ("nplurals=64; plural=n % 64", 64UL, 0),
  ]
  for (source, n, expected) in valid {
    let actual = @plural.PluralRule::parse(source).eval_index(n)
    if actual != expected {
      t1b_mismatch(
        property,
        seed,
        executed,
        "<\{source}> at n=\{n}: \{actual} != \{expected}",
      )
    }
    executed += 1
  }
  assert_eq(@plural.parse_expr("n").eval(1000UL), 1000UL)
  executed += 1
  t1b_note(property, seed, executed)
}
