# moonmo API

本页对应 SPEC v1.1 第 3、4 节。应用通常只需导入根包 `LP-XXX/moonmo`。目录构建接收调用方提供的 `Bytes`，查询在内存中完成。本仓库的 native、wasm、wasm-gc 与 Node.js 24 上的 JS 后端各跑通同一套 143 项测试（工作区全部包，其中五个公共包 114 项）；这四个后端之外的运行环境（包括浏览器）不在验证范围内。[冻结规格](../SPEC.md)

## 构建目录与读取元数据

| 根包入口 | 返回值与行为 |
| --- | --- |
| `Catalog::from_bytes(bytes : Bytes)` | 返回 `Catalog`，加载或编译规则失败时抛出 `GettextError`。支持大端和小端的 GNU MO revision 0.0，接受 UTF-8，缺少 charset 声明时只接受 7-bit ASCII。 |
| `Catalog::empty()` | 返回使用默认两槽规则的空目录，可直接用于源文回退。 |
| `cat.len()` | 返回原文表的条目数（`Int32`），包含实际存储的元数据条目。 |
| `cat.metadata()` | 返回 `CatalogMetadata`。其中 `language`、`charset`、`plural_forms_raw`、`raw_header` 均为可选字符串，`nplurals` 为生效的槽数，`headers` 以小写字段名索引。 |
| `cat.plural_rule()` | 返回已编译的 `@plural.PluralRule`。头部省略复数声明时采用 `nplurals=2; plural=(n != 1);`。 |

## 查询译文

表中的 `ctx`、`id`、`plural_id` 都是 `String`，`n` 是 `UInt64`。上下文参与精确匹配。传入源文复数，可以让便捷接口在缺失或求值出错时返回合适的源文。

| 查询 | 返回类型 | 缺失、空值和错误 |
| --- | --- | --- |
| `cat.gettext(id)`、`cat.pgettext(ctx, id)` | `String` | 缺失时返回 `id`，命中显式空译文时返回空串。 |
| `cat.ngettext(id, plural_id, n)`、`cat.npgettext(ctx, id, plural_id, n)` | `String` | 查询复数条目。回退时仅 `n == 1` 返回 `id`，其余返回 `plural_id`。 |
| `cat.try_gettext(id)`、`cat.try_pgettext(ctx, id)` | `String?` | 缺失返回 `None`，显式空值返回 `Some("")`。 |
| `cat.try_ngettext_checked(id, n)`、`cat.try_npgettext_checked(ctx, id, n)` | `String? raise GettextError` | 缺失或命中单数条目时返回 `None`。命中空槽返回 `Some("")`。表达式错误、无效索引和缺槽可分别诊断。 |

`cat.gettext("")` 可读取已存储的原始元数据头，结构化字段可通过 `cat.metadata()` 获取。普通查询命中复数条目时选择 `plural(1)`，遇到无效或缺失的槽时尝试槽 0。数量只参与选槽，占位符由调用方替换。例如以下函数接收教程里的法语目录字节，传入 2 可得到 `2 tâches restantes`。[入门教程](tutorial.md)

```moonbit
fn remaining(bytes : Bytes, n : UInt64) -> String raise @moonmo.GettextError {
  let cat = @moonmo.Catalog::from_bytes(bytes)
  cat.ngettext("{n} task left", "{n} tasks left", n).replace(old="{n}", new=n.to_string())
}
```

「未收录」与「显式空译文」是两件事，`try_*` 把它们分开：未收录返回 `None`，命中的空译文返回 `Some("")`；便捷接口 `gettext` 在未收录时回退源文，命中空译文时返回空串。仓库里的 `fixtures/malformed/explicit_empty_le.mo` 就是「收录了 `blank` 且译文长度为 0」的目录，`examples/demo` 第 2 步用它打出这一对照：

```text
  Untranslated -> None -> Untranslated
  blank -> Some("") -> ""
```

```moonbit
fn show_empty(bytes : Bytes) -> String raise @moonmo.GettextError {
  let cat = @moonmo.Catalog::from_bytes(bytes)
  match cat.try_gettext("blank") {
    None => "未收录，便捷接口回退到源文：" + cat.gettext("blank")
    Some(text) => "命中显式空译文，长度为 " + text.length().to_string()
  }
}
```

对 `explicit_empty_le.mo`，上面返回 `命中显式空译文，长度为 0`。文档与 `examples/demo` 里的 `Some("")` 是 Debug 形式（`\{Repr(x)}`）；用默认 `println`（`Show`）打印同一个值得到 `Some()`，两者是同一个值。

## 二进制读取与复数表达式

| 包与入口 | 用途 |
| --- | --- |
| `LP-XXX/moonmo/mo` 的 `parse_mo(bytes : Bytes) -> MoFile raise MoError` | 校验头、表范围、NUL、键顺序和编码。返回的 `MoFile` 包含 `MoHeader`（含 `Endianness`、版本、条目数和表位置）、按键排序的 `Array[RawEntry]`，以及含原始头和字段映射的 `MoMetadata`。 |
| `RawEntry` | `key_bytes` 保存截至首个 NUL 的键，可能含上下文分隔字节。`plural_orig_bytes` 保存可选的复数原文。`trans_bytes` 保存译文字节，多个槽由 NUL 分隔。 |
| `LP-XXX/moonmo/plural` 的 `parse_expr(input : String) -> PluralExpr raise PluralError` | 解析独立表达式。`PluralExpr` 的节点包括变量 n、无符号字面量、`UnaryOp`、`BinaryOp` 和三元条件。 |
| `expr.eval(n : UInt64) -> UInt64 raise PluralError` | 对语法树求值。逻辑与、逻辑或以及三元条件按短路语义选择分支。 |
| `PluralRule::parse(header_value : String) -> PluralRule raise PluralError` | 解析完整的 `nplurals=…; plural=…;` 字段值，槽数取值为 1 至 64。规则保存 `nplurals`、`expr` 和 `source`。 |
| `PluralRule::default_germanic() -> PluralRule`、`rule.eval_index(n : UInt64) -> Int32 raise PluralError` | 前者创建默认规则，后者求值并校验索引在 `0..<nplurals` 范围内。 |

根包的 `GettextError::Mo` 包装读取器的 `MoError`，例如版本、偏移、编码或键顺序错误。`GettextError::Plural` 包装 `PluralError`，涵盖头部语法、深度、求值步数、除零及索引越界。若索引合法而译文缺槽，严格查询抛出 `PluralFormOutOfRange`，并提供消息 ID、槽号、实际槽数和声明槽数。[错误分类及字段](../SPEC.md#41-三层错误类型定义)

## 可选适配包

- `LP-XXX/moonmo/fs` 提供 `load_catalog_from_file(path : String) -> Catalog raise FsLoadError`，用于具备文件系统的宿主。读取失败返回带路径和原因的 `IoError`，目录校验失败返回包装 `GettextError` 的 `CatalogError`。
- `LP-XXX/moonmo/adapters/moonpug` 提供 `make_translator(catalog : Catalog)` 和 `make_switchable_translator(active : Ref[Catalog])`。两者都返回 `(String, String?, Int32?) -> String?`，参数依次为消息、上下文、数量。固定版本捕获传入目录，可切换版本每次查询读取 `active.val`。缺失、负数或严格查询错误返回 `None`，由模板回退。命中空译文返回 `Some("")`。[模板接入示例](https://github.com/LP-XXX/moonmo/blob/main/examples/demo/main.mbt)

在独立消费者里接入时有两条路线，二者对模块的可见性不同：根模块 `LP-XXX/moonmo` 已发布到注册表，用 `moon add LP-XXX/moonmo` 即可；`LP-XXX/moonmo/fs` 与 `LP-XXX/moonmo/adapters/moonpug` 是独立模块、没有单独发布，只能在检出里作为 Moon 工作区成员引入，按本地源码解析（版本号本身不影响结果，但主版本号仍须合规，见下文）。两条路线都要写两层导入：消费者的 `moon.mod` 用带版本的 `import` 声明模块（注册表路线由 `moon add` 写入，本地路线自己写，例如 `LP-XXX/moonmo/fs@0.1.1`），消费者的 `moon.pkg` 再声明包导入；只写 `moon.pkg` 会报 containing module is not imported。根模块的归档只包含根包源码、`mo/`、`plural/` 与文档，适配包不在其中，可用 `moon package --list` 核对。固定目录与运行时切换的完整配置、模板断言及只读检出办法见[外部 moonpug 消费验收](submission-check.md#3-外部-moonpug-消费验收)。
