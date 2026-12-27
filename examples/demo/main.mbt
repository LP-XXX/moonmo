///|
fn demonstrate() -> Unit raise {
  println("[1/4] Read two GNU msgfmt catalogs")
  for (bytes, expected) in [(fr, "LE"), (fr_be, "BE")] {
    let h = @mo.parse_mo(bytes).header
    let cat = @moonmo.Catalog::from_bytes(bytes)
    let m = cat.metadata()
    let label = match h.endianness {
      Little => "LE"
      Big => "BE"
    }
    assert_eq(label, expected)
    assert_eq(h.num_strings.reinterpret_as_int(), cat.len())
    assert_eq(m.charset, Some("UTF-8"))
    println(
      "  \{label}: revision \{h.major_revision}.\{h.minor_revision}, \{cat.len()} entries, \{m.charset.unwrap()}, \{m.plural_forms_raw.unwrap()}",
    )
  }
  println("  PASS: both byte orders loaded")
  let french = @moonmo.Catalog::from_bytes(fr)
  let synthetic = @moonmo.Catalog::from_bytes(empty_hit)
  println("[2/4] Look up ordinary, contextual, missing and empty messages")
  assert_eq(french.gettext("Ready"), "Lanterne prête 🏮")
  assert_eq(french.pgettext("menu", "Open"), "Ouvrir la carte")
  assert_eq(french.pgettext("status", "Open"), "Carte ouverte")
  assert_eq(french.gettext("Untranslated"), "Untranslated")
  println("  Ready -> \{french.gettext("Ready")}")
  for ctx in ["menu", "status"] {
    println("  \{ctx} / Open -> \{french.pgettext(ctx, "Open")}")
  }
  assert_eq(french.try_gettext("Untranslated"), None)
  assert_eq(synthetic.try_gettext("blank"), Some(""))
  assert_eq(synthetic.gettext("blank"), "")
  println("  Untranslated -> None -> \{french.gettext("Untranslated")}")
  println("  blank -> Some(\"\") -> \"\"")
  println("  PASS: missing falls back; an empty hit stays empty")

  println("[3/4] Plural forms for lamp (index and translation)")
  let english = @moonmo.Catalog::from_bytes(en)
  let russian = @moonmo.Catalog::from_bytes(ru)
  let polish = @moonmo.Catalog::from_bytes(pl)
  println("  n | en | fr | ru | pl")
  for n in [0UL, 1, 2, 5, 11, 21] {
    let cells = [n.to_string()]
    for cat in [english, french, russian, polish] {
      let index = cat.plural_rule().eval_index(n)
      let hit = cat.try_ngettext_checked("lamp", n)
      guard hit is Some(translation) else { fail("missing lamp translation") }
      cells.push("\{index}: \{translation}")
    }
    println("  " + cells.join(" | "))
  }
  assert_eq(french.plural_rule().eval_index(0), 0)
  assert_eq(russian.plural_rule().eval_index(21), 0)
  assert_eq(polish.plural_rule().eval_index(21), 2)
  println("  PASS: French zero and Russian/Polish 21 select the expected forms")

  println("[4/4] Render one compiled moonpug template in two languages")
  let active = Ref(english)
  let env = @pug.Env::new(translate=@adapter.make_switchable_translator(active))
  let tpl = env.compile(
    "{% trans %}Ready{% endtrans %} | {% trans count=n %}lamp{% pluralize %}lamps{% endtrans %}",
    format=@pug.text,
  )
  for (locale, cat) in [("en", english), ("ru", russian)] {
    active.val = cat
    let rendered = tpl.render_values({ "n": Int(2) })
    assert_eq(
      rendered,
      cat.gettext("Ready") + " | " + cat.ngettext("lamp", "lamps", 2),
    )
    println("  \{locale}: \{rendered}")
  }
  println("  PASS: the compiled template followed the active catalog")
}

///|
fn main {
  try! demonstrate()
}
