# moonmo API 参考

安装 `LP-XXX/moonmo` 后，可在 `moon.pkg` 中按需导入根包及其 `/mo`、`/plural` 子包。
从已有的 `.mo` 字节开始，用 `@moonmo.Catalog::from_bytes(bytes)` 创建目录，再用 `cat.gettext("Ready")` 查询。
下文的实例方法省略接收者，`String?` 表示可选字符串。运行示例见[入门教程](tutorial.md)。

## 创建和查看目录

[`LP-XXX/moonmo`](../catalog.mbt) 的 `Catalog` 是只读目录。加载一次后可以反复查询。

| 签名 | 结果 |
| --- | --- |
| `Catalog::from_bytes(bytes : Bytes) -> Catalog raise GettextError` | 校验 MO 结构和编码，编译复数规则，返回可查询的目录。 |
| `Catalog::empty() -> Catalog` | 创建零条目的目录，使用默认双形式规则。 |
| `Catalog::len() -> Int32` | 返回原文表条目数，包含文件中实际存储的元数据行。 |
| `Catalog::metadata() -> CatalogMetadata` | 返回元数据快照。修改其中的字段表不会影响目录。 |
| `Catalog::plural_rule() -> @plural.PluralRule` | 返回生效的规则。缺少 `Plural-Forms` 时使用 `default_germanic()`。 |

### CatalogMetadata

| 字段 | 含义 |
| --- | --- |
| `language : String?`、`charset : String?` | 头中声明的语言与字符集，未声明时为 `None`。 |
| `nplurals : Int32`、`plural_forms_raw : String?` | 生效的形式数和可选的 `Plural-Forms` 字段值。 |
| `raw_header : String?` | 空消息 ID 对应的原始头文本，保留开头的 BOM。无头为 `None`，空头为 `Some("")`。 |
| `headers : Map[String, String]` | 字段名小写，续行合并。用 `headers.get("language")` 读取语言。 |

## 查询译文

下表用 `msgid` 表示原文或单数原文，`msgid_plural` 表示用于回退的复数原文，`msgctxt` 表示上下文。
带上下文的查询只匹配指定的上下文和原文。命中空译文时，字符串方法返回 `""`，可选方法返回 `Some("")`。

| 签名 | 命中与回退 |
| --- | --- |
| `Catalog::gettext(msgid : String) -> String` | 返回译文，未命中返回 `msgid`。 |
| `Catalog::pgettext(msgctxt : String, msgid : String) -> String` | 返回上下文译文，未命中返回 `msgid`。 |
| `Catalog::try_gettext(msgid : String) -> String?` | 返回 `Some(译文)`，未命中返回 `None`。 |
| `Catalog::try_pgettext(msgctxt : String, msgid : String) -> String?` | 按上下文查询，未命中返回 `None`。 |
| `Catalog::ngettext(msgid : String, msgid_plural : String, n : UInt64) -> String` | 按数量选词，缺失或出错时按数量回退。 |
| `Catalog::npgettext(msgctxt : String, msgid : String, msgid_plural : String, n : UInt64) -> String` | 在指定上下文选词，回退同上。 |
| `Catalog::try_ngettext_checked(msgid : String, n : UInt64) -> String? raise GettextError` | 返回选中的译文，条目缺失或只有单数时返回 `None`，求值失败或缺少对应形式时抛错。 |
| `Catalog::try_npgettext_checked(msgctxt : String, msgid : String, n : UInt64) -> String? raise GettextError` | 在指定上下文执行同样的严格查询。 |

普通单数查询命中复数条目时使用规则在 `n = 1` 选出的形式，求值失败或该形式缺失时使用第 0 项。
`ngettext` 和 `npgettext` 回退时，`n = 1` 返回 `msgid`，其余数量返回 `msgid_plural`。

### [GettextError](../errors.mbt)

- `Mo(@mo.MoError)` 表示文件结构或编码无效。
- `Plural(@plural.PluralError)` 表示复数头解析失败，或查询时求值失败、索引超出规则声明的范围。
- `PluralFormOutOfRange` 表示规则选出的索引合法，但条目缺少该形式。可检查 `msgid`、`index`、`available_forms` 和 `nplurals`。

## 读取 MO 和计算复数形式

[`LP-XXX/moonmo/mo`](../mo/mo.mbt) 的 `parse_mo(bytes : Bytes) -> MoFile raise MoError` 支持大端和小端 MO 0.0。
它校验表范围、终止符、键顺序和编码，返回文件头 `header`、原始字节条目 `entries` 和 `metadata`。
支持 UTF-8，未声明字符集时只接受 ASCII。结构和编码错误见 [MoError](../mo/types.mbt)。

[`LP-XXX/moonmo/plural`](../plural/ast.mbt) 可单独使用。下列接口中的解析和求值错误均为 [PluralError](../plural/token.mbt)。

| 签名 | 结果 |
| --- | --- |
| `parse_expr(input : String) -> PluralExpr raise PluralError` | 将 `n > 1` 这类表达式解析为语法树，拒绝非法语法和越界整数。 |
| `PluralExpr::eval(n : UInt64) -> UInt64 raise PluralError` | 以无符号整数求值，逻辑和条件运算会短路。除零、模零或超限时抛错。 |
| `PluralRule::parse(header_value : String) -> PluralRule raise PluralError` | 解析字段值，如 `nplurals=2; plural=n>1;`。两项各写一次，顺序可交换，形式数为 1 到 64。 |
| `PluralRule::default_germanic() -> PluralRule` | 返回双形式规则 `n != 1`，数量 1 选第 0 项，其余选第 1 项。 |
| `PluralRule::eval_index(n : UInt64) -> Int32 raise PluralError` | 求值并检查索引，结果须小于 `nplurals`，否则抛出 `InvalidPluralIndex`。 |

## 工作区适配器

以下两个模块由仓库的 `moon.work` 提供，单独安装根模块不会安装它们。

[`LP-XXX/moonmo/fs`](../fs/loader.mbt) 提供 `load_catalog_from_file(path : String) -> @moonmo.Catalog raise FsLoadError`。
路径含 NUL 或读取失败时抛出 `IoError`，其中保留路径和原因。目录无效时抛出 `CatalogError(GettextError)`。

[`LP-XXX/moonmo/adapters/moonpug`](../adapters/moonpug/adapter.mbt) 提供两个回调工厂。

- `make_translator(catalog : @moonmo.Catalog) -> (String, String?, Int32?) -> String?` 固定使用传入的目录。
- `make_switchable_translator(active : Ref[@moonmo.Catalog]) -> (String, String?, Int32?) -> String?` 每次查询都读取 `active.val`。

回调依次接收原文、可选上下文和可选数量。数量为 `None` 时查单数，为 `Some(n)` 时查复数。
未命中、负数或严格查询出错时返回 `None`，空译文仍返回 `Some("")`。
