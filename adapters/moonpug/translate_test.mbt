///|
type Calls = Array[(String, String?, Int32?)]

///|
fn probe(
  source : StringView,
  n : Int32,
  reply : String?,
) -> (Calls, String) raise {
  let calls : Calls = []
  let tpl = @pug.Env::new(translate=fn(msg, ctx, count) {
    calls.push((msg, ctx, count))
    reply
  }).compile(source, format=@pug.text)
  let rendered = tpl.render_values({ "n": Int(n.to_int64()) })
  (calls, rendered)
}

///|
let quantities : String = "{% trans 'shop' count=n %}{{ count }} item{% pluralize %}{{ count }} items{% endtrans %}"

///|
test "Q1 plain and signed counts, Q2 contextual plural block" {
  let (plain, out) = probe("{% trans %}Hello{% endtrans %}", 0, None)
  assert_eq(plain, [("Hello", None, None)])
  assert_eq(out, "Hello")
  for
    (n, expected) in [
      (0, "0 items"),
      (1, "1 item"),
      (2, "2 items"),
      (-1, "-1 items"),
    ] {
    let (calls, out) = probe(quantities[:], n, None)
    assert_eq(calls, [("%(count)s item", Some("shop"), Some(n))])
    assert_eq(out, expected)
  }
}

///|
test "Q2 gettext globals forward one singular key each" {
  let (calls, out) = probe(
    "{{ gettext('item') }}|{{ pgettext('shop','item') }}|{{ ngettext('item','items',n) }}|{{ npgettext('shop','item','items',n) }}",
    2,
    None,
  )
  assert_eq(calls, [
    ("item", None, None),
    ("item", Some("shop"), None),
    ("item", None, Some(2)),
    ("item", Some("shop"), Some(2)),
  ])
  assert_eq(out, "item|item|items|items")
}

///|
test "Q3 missing, empty and translated results" {
  for
    (reply, plain, one, two) in [
      (None, "Hello", "1 item", "2 items"),
      (Some(""), "", "", ""),
      (Some("译文"), "译文", "译文", "译文"),
    ] {
    assert_eq(probe("{% trans %}Hello{% endtrans %}", 2, reply).1, plain)
    assert_eq(probe(quantities[:], 1, reply).1, one)
    assert_eq(probe(quantities[:], 2, reply).1, two)
  }
}

///|
test "Q4 domain is an ordinary trans variable" {
  let (calls, out) = probe(
    "{% trans domain='billing' %}{{ domain }}{% endtrans %}",
    0,
    None,
  )
  assert_eq(calls, [("%(domain)s", None, None)])
  assert_eq(out, "billing")
}

///|
test "Q5 switch a captured catalog and rebuild an environment" {
  let en : Map[String, String] = { "Hi": "Hello" }
  let zh : Map[String, String] = { "Hi": "你好" }
  let active = Ref(en)
  let source = "{% trans %}Hi{% endtrans %}"
  let seen : Array[String] = []
  let env = @pug.Env::new(translate=fn(msg, _, _) {
    seen.push(msg)
    active.val.get(msg)
  })
  let template = env.compile(source[:], format=@pug.text)
  assert_eq(template.render_values({}), "Hello")
  active.val = zh
  assert_eq(template.render_values({}), "你好")
  assert_eq(seen, ["Hi", "Hi"])
  for (catalog, expected) in [(en, "Hello"), (zh, "你好")] {
    let rebuilt = @pug.Env::new(translate=fn(msg, _, _) { catalog.get(msg) })
    assert_eq(
      rebuilt.compile(source[:], format=@pug.text).render_values({}),
      expected,
    )
  }
}
