///|
/// Official standalone consumer verification outside publisher workspace,
/// not external third-party adoption.
///
/// 官方仓外独立消费者验证（非发布者 `moon.work` 成员；本地源码通过消费者自建
/// 临时 `moon.work` 解析），非外部第三方采用。
///
/// This program uses only the frozen public API of `LP-XXX/moonmo`,
/// `LP-XXX/moonmo/fs` and `LP-XXX/moonmo/adapters/moonpug`. It never reaches
/// into a private field, a private function or a `_generated` fixture, and it
/// loads catalogs exclusively through `@fs.load_catalog_from_file`.
///
/// Modes (both fixed; there are no other options):
///   consumer_check --locale-dir <DIR> --locale <TAG>
///   consumer_check --file <PATH> --locale <LABEL>
///
/// Output contract: one `consumer_check` header line, then the CLI section and
/// then exactly one `html ` line holding the `@pug.html` rendering. A
/// translation is printed as `Some([text])` (hit) or `None` (miss) for the
/// checked queries and as `[text]` for the infallible ones, so an explicit
/// empty translation prints `Some([])` / `[]` and never looks like a miss.
/// A checked plural failure prints Error and sends details via eprintln
/// (stderr on native, stdout on wasm-gc with rc3).
/// CLI values escape backslashes and CR/LF. HTML uses character references
/// for line breaks to preserve the single-line record.
const USAGE : String = "usage: consumer_check --locale-dir <DIR> --locale <TAG>\n       consumer_check --file <PATH> --locale <LABEL>"

///|
/// The parsed command line. Exactly one of `dir` and `file` is set.
struct Invocation {
  dir : String?
  file : String?
  locale : String
}

///|
/// What a single `load_catalog_from_file` call produced. Nothing is written to
/// stderr here: a miss that a later candidate recovers from must stay silent,
/// so the caller decides what to report.
enum LoadOutcome {
  LoadedCat(@moonmo.Catalog)
  Missing(String)
  Broken(@moonmo.GettextError)
}

///|
/// A usable catalog plus the labels this run reports for it.
struct Loaded {
  catalog : @moonmo.Catalog
  source : String
  resolved : String
  reason : String
}

///|
fn bracket(text : String) -> String {
  let escaped = text
    .replace_all(old="\\", new="\\\\")
    .replace_all(old="\r", new="\\r")
    .replace_all(old="\n", new="\\n")
  "[" + escaped + "]"
}

///|
fn show_hit(value : String?) -> String {
  match value {
    None => "None"
    Some(text) => "Some(" + bracket(text) + ")"
  }
}

///|
fn fallback_catalog(reason : String) -> Loaded {
  {
    catalog: @moonmo.Catalog::empty(),
    source: "fallback-empty",
    resolved: "none",
    reason,
  }
}

///|
fn report_io(path : String, message : String) -> Unit {
  eprintln(
    "consumer_check: error=FsLoadError::IoError path=\{path} detail=\{message}",
  )
}

///|
fn report_catalog(path : String, error : @moonmo.GettextError) -> Unit {
  eprintln(
    "consumer_check: error=FsLoadError::CatalogError path=\{path} detail=\{error}",
  )
}

///|
/// Load one file and say which kind of failure it was, without reporting it.
fn load_one(path : String) -> LoadOutcome {
  let catalog = @fs.load_catalog_from_file(path) catch {
    @fs.IoError(message~, ..) => return Missing(message)
    @fs.CatalogError(error) => return Broken(error)
  }
  LoadedCat(catalog)
}

///|
/// The base language of a region tag: `zh_CN` and `zh-CN` both give `zh`.
fn base_language(tag : String) -> String? {
  let underscored = tag.split("_").collect()
  if underscored.length() > 1 {
    return Some(underscored[0].to_owned())
  }
  let dashed = tag.split("-").collect()
  if dashed.length() > 1 {
    return Some(dashed[0].to_owned())
  }
  None
}

///|
/// Directory mode. This demo policy tries the exact tag and then the base
/// language, and it rewrites an I/O miss into a regional fallback. `IoError`
/// means "the read failed", not "the file is absent", so the policy is only
/// sound for a caller that already knows the exact-tag file is missing; a
/// catalog error is never retried against a second candidate. A miss that the
/// base language recovers from is not an error and stays off stderr.
fn load_directory(dir : String, tag : String) -> Loaded {
  let candidates : Array[String] = match base_language(tag) {
    Some(base) => [tag, base]
    None => [tag]
  }
  let mut last_path = ""
  let mut last_detail = ""
  for index, candidate in candidates {
    let path = "\{dir}/\{candidate}.mo"
    match load_one(path) {
      LoadedCat(catalog) =>
        return {
          catalog,
          source: if index == 0 {
            "exact"
          } else {
            "regional-fallback"
          },
          resolved: candidate,
          reason: "none",
        }
      Broken(error) => {
        report_catalog(path, error)
        return fallback_catalog("catalog-error")
      }
      Missing(detail) => {
        last_path = path
        last_detail = detail
      }
    }
  }
  report_io(last_path, last_detail)
  fallback_catalog("io-error")
}

///|
/// Direct mode: one named file, no fallback candidates.
fn load_direct(path : String, label : String) -> Loaded {
  match load_one(path) {
    LoadedCat(catalog) =>
      { catalog, source: "direct", resolved: label, reason: "none", }
    Broken(error) => {
      report_catalog(path, error)
      fallback_catalog("catalog-error")
    }
    Missing(detail) => {
      report_io(path, detail)
      fallback_catalog("io-error")
    }
  }
}

///|

///|
/// The outcome of command-line parsing: either a usable invocation or the
/// reason the arguments are invalid (reported on stderr before exiting 2).
enum Parsed {
  Okay(Invocation)
  Invalid(String)
}

///|
/// Parse the two fixed forms. Empty values, repeated options and unknown
/// options are all invalid, so an empty or repeated label can never reach the
/// catalog lookup as a silently accepted default.
fn parse_invocation(args : ArrayView[String]) -> Parsed {
  let mut dir : String? = None
  let mut file : String? = None
  let mut locale : String? = None
  let mut index = 0
  while index < args.length() {
    let flag = args[index]
    if flag != "--locale-dir" && flag != "--file" && flag != "--locale" {
      return Invalid("unknown option \{flag}")
    }
    if index + 1 >= args.length() {
      return Invalid("missing value after \{flag}")
    }
    let value = args[index + 1]
    if value.length() == 0 {
      return Invalid("empty value after \{flag}")
    }
    if value.has_prefix("--") {
      return Invalid(
        "missing value after \{flag}: the next token looks like an option",
      )
    }
    if flag == "--locale-dir" {
      if dir is Some(_) {
        return Invalid("repeated --locale-dir")
      }
      dir = Some(value)
    } else if flag == "--file" {
      if file is Some(_) {
        return Invalid("repeated --file")
      }
      file = Some(value)
    } else if locale is Some(_) {
      return Invalid("repeated --locale")
    } else {
      locale = Some(value)
    }
    index = index + 2
  }
  let locale = match locale {
    Some(value) => value
    None => return Invalid("missing --locale")
  }
  let has_dir = dir is Some(_)
  let has_file = file is Some(_)
  if has_dir == has_file {
    return Invalid("expected exactly one of --locale-dir and --file")
  }
  Okay({ dir, file, locale, })
}

///|
/// The HTML section. Every field carries a `data-k` marker so an empty node and
/// a source-text fallback stay distinguishable by machine and by eye.
fn html_template() -> String {
  let head = "<section data-source=\"{{ source }}\">"
  let ready = "<h1 data-k=\"ready\">{% trans %}Ready{% endtrans %}</h1>"
  let menu = "<a data-k=\"menu\">{% trans 'menu' %}Open{% endtrans %}</a>"
  let status = "<span data-k=\"status\">{% trans 'status' %}Open{% endtrans %}</span>"
  let blank = "<span data-k=\"blank\">{% trans %}blank{% endtrans %}</span>"
  let missing = "<span data-k=\"missing\">{% trans %}Untranslated{% endtrans %}</span>"
  let plural0 = "<span data-k=\"plural0\">{% trans count=n0 %}lamp{% pluralize %}lamps{% endtrans %}</span>"
  let plural1 = "<span data-k=\"plural1\">{% trans count=n1 %}lamp{% pluralize %}lamps{% endtrans %}</span>"
  let plural2 = "<span data-k=\"plural2\">{% trans count=n2 %}lamp{% pluralize %}lamps{% endtrans %}</span>"
  head +
  ready +
  menu +
  status +
  plural0 +
  plural1 +
  plural2 +
  blank +
  missing +
  "</section>"
}

///|
/// Compile the template with `@pug.html` and render it against the catalog.
fn render_html(catalog : @moonmo.Catalog, source : String) -> String raise {
  let env = @pug.Env::new(translate=@adapter.make_translator(catalog))
  let template = env.compile(
    html_template(),
    name="consumer.html",
    format=@pug.html,
  )
  let values : Map[String, @pug.Value] = {
    "source": Text(source),
    "n0": Int(0),
    "n1": Int(1),
    "n2": Int(2),
  }
  template
  .render_values(values)
  .replace_all(old="\r", new="&#13;")
  .replace_all(old="\n", new="&#10;")
}

///|
fn emit(invocation : Invocation, loaded : Loaded) -> Unit raise {
  println(
    "consumer_check requested=\{invocation.locale} resolved=\{loaded.resolved} source=\{loaded.source} reason=\{loaded.reason}",
  )
  let catalog = loaded.catalog
  println("cli try_gettext(Ready) = \{show_hit(catalog.try_gettext("Ready"))}")
  println("cli gettext(Ready) = \{bracket(catalog.gettext("Ready"))}")
  println(
    "cli try_pgettext(menu,Open) = \{show_hit(catalog.try_pgettext("menu", "Open"))}",
  )
  println(
    "cli pgettext(menu,Open) = \{bracket(catalog.pgettext("menu", "Open"))}",
  )
  println(
    "cli pgettext(status,Open) = \{bracket(catalog.pgettext("status", "Open"))}",
  )
  for n in [0UL, 1UL, 2UL] {
    let checked = show_hit(catalog.try_ngettext_checked("lamp", n)) catch {
      error => {
        eprintln(
          "consumer_check: try_ngettext_checked(lamp,\{n}) error=\{error}",
        )
        "Error"
      }
    }
    println("cli try_ngettext_checked(lamp,\{n}) = \{checked}")
    println(
      "cli ngettext(lamp,lamps,\{n}) = \{bracket(catalog.ngettext("lamp", "lamps", n))}",
    )
  }
  println("cli try_gettext(blank) = \{show_hit(catalog.try_gettext("blank"))}")
  println("cli gettext(blank) = \{bracket(catalog.gettext("blank"))}")
  println(
    "cli try_gettext(Untranslated) = \{show_hit(catalog.try_gettext("Untranslated"))}",
  )
  println(
    "cli gettext(Untranslated) = \{bracket(catalog.gettext("Untranslated"))}",
  )
  println("html \{render_html(catalog, loaded.source)}")
}

///|
fn main {
  match parse_invocation(@env.args()[1:]) {
    Invalid(reason) => {
      eprintln("consumer_check: invalid arguments (\{reason})")
      eprintln(USAGE)
      @env.exit(2)
    }
    Okay(invocation) => {
      let loaded = match (invocation.dir, invocation.file) {
        (Some(dir), _) => load_directory(dir, invocation.locale)
        (_, Some(file)) => load_direct(file, invocation.locale)
        _ => fallback_catalog("io-error")
      }
      emit(invocation, loaded)
    }
  }
}
