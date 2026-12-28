///|
test "Catalog::from_bytes(fr) load" (it : @bench.T) {
  it.bench(fn() { it.keep(try! @moonmo.Catalog::from_bytes(fr)) })
}

///|
test "gettext Checklist hit" (it : @bench.T) {
  let cat = @moonmo.Catalog::from_bytes(fr)
  assert_eq(cat.gettext("Checklist"), "Liste de tâches")
  it.bench(fn() { it.keep(cat.gettext("Checklist")) })
}
