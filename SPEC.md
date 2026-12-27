# moonmo 规格说明书（SPEC v1.1）

- **项目名称**：moonmo
- **赛事**：MoonBit 黑客松 2026 · 12 月赛季
- **定位**：面向 MoonBit 多目标运行环境（Native + Wasm）的纯 MoonBit 轻量级 GNU gettext 国际化运行时
- **协作说明**：规划方负责规格与验收口径，Codex 参与实现与测试，参赛者负责仓库管理、验收和答辩。
- **文档状态**：v1.1（§3.3、§3.4 的接口依据见 §5）

---

## 1. 项目定位与边界

### 1.1 一句话定位

moonmo 是一个**零外部依赖、纯 MoonBit 实现、输入仅为 `Bytes`** 的 GNU gettext `.mo` 运行时库，提供二进制目录解析、对齐 GNU 语义的翻译查找（普通 / 上下文 / 复数）及独立复数表达式引擎，并通过可插拔适配层对接平台文件系统与模板引擎 `moonbitstack/moonpug`，在 Native 与 Wasm 目标上输出完全一致的结果。

### 1.2 核心立项依据

1. **真实生态下游需求**：`moonbitstack/moonpug` 已预留翻译回调接口 `translate: ((String, String?, Int32?) -> String?)?`。moonmo 为该接口提供纯 MoonBit 的 GNU MO 适配器。同类实现 `YanFangNie/moongettext` 0.1.1 已用于[互操作对照](https://github.com/LP-XXX/moonmo/blob/main/interop/README.md)。
2. **真实翻译资产生态**：MoonBit 官方文档仓库 `moonbitlang/moonbit-docs` 采用 Sphinx gettext（`.pot`/`.po`/`.mo`）工作流。
3. **外部对照**：以 GNU `msgfmt` 生成标准双字节序 `.mo` 夹具，以 Python 标准库 `gettext.GNUTranslations` 逐条对照输出。

### 1.3 v1 范围

| 类别 | **支持** | **范围外** |
| :--- | :--- | :--- |
| **文件格式** | GNU `.mo` **revision 0.0**（`major == 0 && minor == 0`）；大端（`0xde120495`）与小端（`0x950412de`）双字节序 | 不支持 `.po`/`.pot` 文本解析或 `msgfmt` 编译功能；不支持 MO revision `0.1` / `1.0` / `1.1`（含 C `sysdep` 段） |
| **字符编码** | 首版**仅支持 UTF-8**（以及未声明 charset 时的严格 7-bit US-ASCII 子集）；显式拒绝其他编码并报错 | 不做 `iconv`、Latin-1/GBK/Shift_JIS/UTF-16 字符集转换 |
| **检索算法** | 基于排序后的 Original Table 做 **O(log N) 二分查找**（GNU 规范允许无哈希表） | 不实现 GNU Hash Table 检索路径（仅校验头部哈希表偏移范围合法性，不依赖哈希表查找） |
| **查询能力** | `gettext`、`pgettext`、`ngettext`、`npgettext`；同时提供区分“未收录/显式空译文”的严格查询 `try_gettext`、`try_pgettext`、`try_ngettext_checked`、`try_npgettext_checked` | 不做 POSIX `setlocale` / 环境变量 `LC_ALL`/`LANG`/`LANGUAGE` 扫描、不做多目录自动搜索路径（`bindtextdomain` 全局进程状态） |
| **复数引擎** | 独立词法分析 + 递归下降语法解析 + AST 求值器，覆盖 GNU `plural.y` 全部运算符与短路语义 | 不用正则替换或字符串拼接计算复数表达式；不做 Unicode CLDR 规则解析器 |
| **I/O 抽象** | 核心库只接收 `Bytes`，完全脱离 OS / FS；文件读取由独立平台适配子包负责 | 核心包禁止引入任何 FS / C-FFI / WASI / JS 绑定 |
| **生态集成** | 提供独立 `moonpug` 适配子包与可运行模板渲染演示 | 不修改或 fork `moonpug` 上游源码；不捆绑其他 Web/UI 框架 |
| **运行时目标** | 核心库在 **Native** 与 **Wasm**（`wasm` / `wasm-gc`）编译通过且行为完全一致 | 不针对浏览器的 DOM/Fetch 封装做额外前端 SDK |

---

## 2. 架构与模块划分

### 2.1 三层核心架构 + 独立适配层

```mermaid
flowchart TD
    subgraph Adapters["外围适配层（可选依赖，不污染核心）"]
        FS["fs/ 平台文件读取适配层<br/>(Native FS -> Bytes)"]
        PUG["adapters/moonpug/<br/>moonpug translate 回调适配"]
        DEMO["examples/demo/<br/>5 分钟一键验收演示"]
    end

    subgraph Core["纯 MoonBit 核心库（零外部依赖，仅接收 Bytes，全目标 Native/Wasm）"]
        L2["Layer 2: Translation Lookup Engine (root / catalog)<br/>Catalog / gettext / pgettext / ngettext / npgettext / 语义回退"]
        L1["Layer 1: MO Binary Reader (mo/)<br/>字节序识别 / 28B 文件头 / 索引表 / 越界与 NUL 校验 / 头元数据"]
        L3["Layer 3: Plural Expression Evaluator (plural/)<br/>独立 Lexer -> Parser -> AST -> UInt64 求值器"]
    end

    FS -->|Bytes| L2
    PUG -->|Catalog API| L2
    DEMO --> PUG
    DEMO --> L2
    L2 --> L1
    L2 --> L3
```

**包依赖**

1. `mo/` 与 `plural/` **互不依赖**，且均只依赖 `moonbitlang/core`。
2. 根包（Layer 2 `Catalog`）只依赖 `mo/`、`plural/` 与 `moonbitlang/core`，不依赖 `fs/` 或 `adapters/moonpug/`。
3. `fs/` 与 `adapters/moonpug/` 只单向依赖根包；任何目标受限依赖（如 FS）隔离在适配子包内，通过包配置限制 `supported-targets`，确保核心库在 `native`、`wasm`、`wasm-gc` 上零阻碍编译。

### 2.2 源码与工作区

| 路径 | 职责 |
| --- | --- |
| `catalog.mbt`、`errors.mbt` | 目录构建、查找、回退和统一错误 |
| `mo/` | 二进制格式、元数据和严格编码检查 |
| `plural/` | 词法、语法、头部解析和 UInt64 求值 |
| `fs/`、`adapters/moonpug/` | 独立的文件和模板适配模块 |
| `examples/demo/` | 用嵌入的 MO 字节演示双端序、查询和模板切换 |
| `fixtures/`、`scripts/` | 仓库测试夹具、生成脚本和差分验证 |

### 2.3 核心格式与 GNU 语义规范

#### A. MO 二进制布局（Revision 0.0）

1. **文件头固定 28 字节（7 个 uint32）**：
   - `0..4`：`magic` — 字节序 `DE 12 04 95` 识别为 **LittleEndian**（读出 `0x950412de`）；`95 04 12 DE` 识别为 **BigEndian**（读出 `0x950412de`）；其余报错 `InvalidMagic`。
   - `4..8`：`revision` — `major = revision >> 16`，`minor = revision & 0xFFFF`。**仅接受 `major == 0 && minor == 0`**，其余报错 `UnsupportedRevision`。
   - `8..12`：`num_strings`（$N$）。
   - `12..16`：`orig_tab_offset`（$O$），每项 8 字节 `(length: u32, offset: u32)`。
   - `16..20`：`trans_tab_offset`（$T$），每项 8 字节 `(length: u32, offset: u32)`。
   - `20..24`：`hash_tab_size`（$S$）；`24..28`：`hash_tab_offset`（$H$）。
2. **所有偏移与长度计算必须升为 `UInt64`**，防止 32 位整数回绕溢出。
3. **边界与 NUL 终止符校验**：
   - 当 $N > 0$ 时，$O \ge 28, O + 8N \le L$ 且 $T \ge 28, T + 8N \le L$（$L$ 为文件总字节数）。
   - 若 $S > 0$，须校验 $H \ge 28, H + 4S \le L$（尽管查找不使用哈希表，但仍拦截被破坏的头部）。
   - 对每一项索引描述符 `(len, off)`：须满足 `off >= 28` 且 `off + len < L`（**严格小于**），且 **`bytes[off + len] == 0x00`**。缺失终止符必报 `MissingNulTerminator`。
4. **排序不变量与二分查找键**：
   - 原文条目可能是普通条目 `msgid`、上下文条目 `msgctxt\x04msgid`、复数条目 `msgid\x00msgid_plural` 或上下文复数条目 `msgctxt\x04msgid\x00msgid_plural`。
   - GNU `libintl` 的二分查找使用 `strcmp`（在首个 `0x00` 处截止，按无符号字节 `0x00..0xFF` 字典序比较）。
   - 因此，每个条目的**查找键（lookup key）**定义为原文原始字节切片中**首个 `0x00` 之前的字节前缀**（不含 `msgid_plural`）。
   - 解析阶段按 $O(N)$ 校验相邻条目的查找键严格递增（无乱序、无重复键），否则分别报 `UnsortedOriginalTable` / `DuplicateOriginalKey`。原文切片中嵌入的 `0x00` 最多允许 1 个，否则报 `MalformedPluralOriginal`。

#### B. 编码与头元数据解析规则

- 若存在 `orig_len == 0` 的条目（因字典序最小，必位于索引 `0`），其对应 `msgstr` 为目录元数据头（按 `\n` 切分，兼容 `\r\n`，忽略空行与 `#-#-#-#-#` 合并标记，支持 RFC 822 折行续接以兼容多行 `Plural-Forms`）。
- **字符集裁决**：
  - 每个 `Content-Type` 字段在折行拼接后单独校验，重复字段的顺序不影响拒绝结果。对每个显式 `charset=<X>`，仅接受 `UTF-8` / `UTF8`（大小写不敏感）。遇到 `ISO-8859-1`、`GBK`、`UTF-16`、`CHARSET` 等任何其他值，**立即报错 `UnsupportedCharset`**。
  - `metadata().charset` 记录最后一个显式声明的合法值。后续字段省略字符集不会清除该值。`headers` 对同名字段保留最后一个字段的值。
  - 未提供元数据头或未声明 `charset=`：对齐 GNU/Python 默认 `US-ASCII` 规则——仅允许全 7-bit ASCII（所有字节 `< 0x80`）；一旦出现 `>= 0x80` 字节，报 `UnsupportedCharset("unspecified (non-ASCII bytes present)")`。
  - 通过字符集检查后，对全部条目执行严格 RFC 3629 UTF-8 解码，非法字节序列报 `InvalidUtf8`。
- **`Plural-Forms` 裁决**：
  - 存在 `Plural-Forms:` 头时，取最后一个同名字段并解析 `nplurals=<N>; plural=<EXPR>;`（末尾分号可选），要求 `1 <= nplurals <= 64` 且表达式经 Layer 3 解析成功；格式或语法非法则**加载期直接失败**。
  - 不存在 `Plural-Forms:` 头：默认 GNU 日耳曼规则 `nplurals=2; plural=(n != 1)`。

#### C. 三种语义的严格区分（对齐 GNU `libintl` & Python `GNUTranslations`）

| 场景 | 在 `.mo` 中的表现 | 严格查询 (`try_*`) | 便捷回退 API (`gettext` / `pgettext` / `ngettext` / `npgettext`) | 关键说明 |
| :--- | :--- | :--- | :--- | :--- |
| **1. 未收录条目（Missing）** | Original Table 中查无此键（注：`.po` 中未翻译的 `msgstr ""` 经 `msgfmt` 编译后会被剔除，因此落入此类） | 返回 `None` | **执行原文回退**：<br/>• `gettext` → `msgid`<br/>• `pgettext` → `msgid`（**不含** `msgctxt\x04`）<br/>• `ngettext`/`npgettext` → `if n == 1 { msgid } else { msgid_plural }` | 回退复数规则固定为 `n == 1`，不依赖当前目录 `Plural-Forms` |
| **2. 显式空译文（Empty Translation）** | Original Table 中**存在**该键，且 `trans_len == 0`（后跟 `\0`），或复数译文对应槽位 `forms[idx] == ""` | 返回 **`Some("")`**（命中！） | 返回 **`""`**（**绝不**回退为原文 `msgid`！） | 与 GNU `libintl` (`resultlen = len + 1`) 及 Python `GNUTranslations` (`catalog.get(k, missing)`) 完全一致 |
| **3. 原文回退（Source Fallback）** | 未收录，或复数查询不匹配、求值失败、命中缺槽 | 未收录或类型不匹配返回 `None`，严格复数查询遇到求值或槽位错误则抛出 `GettextError` | 返回对应的源字符串 | 严禁把 `Some("")` 当作未命中去触发回退 |
| **特殊键 `msgid == ""`** | 索引 0 的元数据头条目 | `try_gettext("")` 返回 `Some(raw_header)`（若存在头） | `gettext("")` 返回原始 header 文本（对齐 GNU/Python） | 文档明确警示业务勿查 `""`；另提供结构化 `metadata()` API |

> **细微差异备忘（普通查复数条目）**：若调用 `gettext("apple")` 查询一个在 `.mo` 中以 `apple\0apples` 存储的复数条目，GNU `libintl` 返回 `msgstr[0]`，Python `GNUTranslations` 返回 `msgstr[plural(1)]`。对标准语言（英/法/俄/波/中/日）`plural(1) == 0`，两者一致；若遇到极罕见自定义公式使 `plural(1) != 0`，moonmo 默认对齐 Python Oracle（取 `plural(1)` 并在越界时回落 `forms[0]`），同时在文档中明确标注该行为。

> **B 类有意差异 O1（复数查单数条目）**：键仅存单数译文时，moonmo 的 try_ngettext_checked 返回 None，ngettext 在 n == 1 时返回 msgid，其余计数返回 msgid_plural。这与 Python GNUTranslations 一致。本机 GNU gettext 1.0 的 ngettext 在 n=1、2 时均返回该条目的单数译文。差分测试分别核对两侧结果。

---

## 3. 核心数据类型与公共 API（签名级）

> 以下为接口摘要，省略派生和 trait 实现。公开查询示例见 [API 参考](docs/api.md)。

### 3.1 Layer 1：`mo/`（MO Binary Reader）

```moonbit
pub enum Endianness {
  Little
  Big
}

pub struct MoHeader {
  endianness : Endianness
  major_revision : UInt32
  minor_revision : UInt32
  num_strings : UInt32
  orig_tab_offset : UInt32
  trans_tab_offset : UInt32
  hash_tab_size : UInt32
  hash_tab_offset : UInt32
}

pub struct RawEntry {
  /// 原文查找键原始字节（首个 NUL 之前，可能含 EOT 0x04）
  key_bytes : Bytes
  /// 若为复数条目，存储 NUL 之后的 msgid_plural 原始字节；否则为 None
  plural_orig_bytes : Bytes?
  /// 译文原始字节切片（复数条目内部包含 NUL 分隔符，不含末尾终止 NUL）
  trans_bytes : Bytes
}

pub struct MoMetadata {
  raw_header : String?
  headers : Map[String, String]   // key 已转小写，如 "content-type", "plural-forms", "language"
  charset : String?               // 声明的原始 charset 值；None 表示未声明
  plural_forms_raw : String?      // 原始 Plural-Forms 字段值
}

pub struct MoFile {
  header : MoHeader
  entries : Array[RawEntry]       // 按 key_bytes 无符号字典序严格递增
  metadata : MoMetadata
}

/// 从原始字节解析并校验 GNU MO Revision 0.0 文件（含边界/NUL/排序/编码校验）
pub fn parse_mo(bytes : Bytes) -> MoFile raise MoError
```

### 3.2 Layer 3：`plural/`（Plural Expression Evaluator）

```moonbit
pub enum UnaryOp {
  LogicalNot // !
}

pub enum BinaryOp {
  LogicalOr  // ||
  LogicalAnd // &&
  Eq         // ==
  NotEq      // !=
  Lt         // <
  LtEq       // <=
  Gt         // >
  GtEq       // >=
  Add        // +
  Sub        // -
  Mul        // *
  Div        // /
  Mod        // %
}

pub enum PluralExpr {
  VarN
  Literal(UInt64)
  Unary(UnaryOp, PluralExpr)
  Binary(BinaryOp, PluralExpr, PluralExpr)
  Ternary(PluralExpr, PluralExpr, PluralExpr)
}

pub struct PluralRule {
  nplurals : Int32
  expr : PluralExpr
  source : String
}

/// 解析纯表达式字符串（如 "(n != 1)"），独立 Lexer + Parser
pub fn parse_expr(input : String) -> PluralExpr raise PluralError

/// 解析完整 Plural-Forms 头（如 "nplurals=2; plural=(n != 1);"）
pub fn PluralRule::parse(header_value : String) -> PluralRule raise PluralError

/// GNU 默认规则：nplurals=2; plural=(n != 1)
pub fn PluralRule::default_germanic() -> PluralRule

/// 对 AST 进行 UInt64 求值（支持短路，除零与步数超限明确报错）
pub fn PluralExpr::eval(self : PluralExpr, n : UInt64) -> UInt64 raise PluralError

/// 求值并校验索引范围 0 <= idx < nplurals；越界报 InvalidPluralIndex
pub fn PluralRule::eval_index(self : PluralRule, n : UInt64) -> Int32 raise PluralError
```

> **数量类型**：GNU gettext C 接口 `ngettext` 的数量参数为 `unsigned long int n`。在 MoonBit 中选用 `UInt64` 而非 `Int` 或 `UInt`，原因有三：（1）在 Native 与 Wasm 上位宽一致为 64 位，无跨平台溢出分歧；（2）编译期阻止负数误传；（3）MoonBit 整数字面量支持多态推断，调用 `cat.ngettext("1 file", "%d files", 5)` 无需写后缀。

### 3.3 Layer 2：根包（Translation Lookup Engine）

`Catalog` 是公开类型，内部字段对调用方不可见。使用 `Catalog::from_bytes` 或 `Catalog::empty` 构造目录，通过方法查询译文和元数据。

```moonbit
pub struct CatalogMetadata {
  language : String?
  charset : String?
  nplurals : Int32
  plural_forms_raw : String?
  raw_header : String?
  headers : Map[String, String]
}

/// 核心构造入口：只接收调用方提供的 Bytes
pub fn Catalog::from_bytes(bytes : Bytes) -> Catalog raise GettextError

/// 构造空目录（所有查询均为未收录，便于未加载语言包时的默认态或测试）
pub fn Catalog::empty() -> Catalog

/// 读取目录元数据与统计信息
pub fn Catalog::metadata(self : Catalog) -> CatalogMetadata
pub fn Catalog::plural_rule(self : Catalog) -> @plural.PluralRule
pub fn Catalog::len(self : Catalog) -> Int32

// ---------- 底层严格查找 API（区分未收录 None 与显式空译文 Some("")，暴露复数错误） ----------

pub fn Catalog::try_gettext(self : Catalog, msgid : String) -> String?
pub fn Catalog::try_pgettext(self : Catalog, msgctxt : String, msgid : String) -> String?

/// 严格复数查询只需单数键和数量，可加上下文。moonpug 的回调只传单数原文。
pub fn Catalog::try_ngettext_checked(
  self : Catalog,
  msgid : String,
  n : UInt64,
) -> String? raise GettextError

pub fn Catalog::try_npgettext_checked(
  self : Catalog,
  msgctxt : String,
  msgid : String,
  n : UInt64,
) -> String? raise GettextError

// ---------- GNU 兼容便捷 API（未收录时执行原文回退；显式空译文返回 ""；永不 panic） ----------

pub fn Catalog::gettext(self : Catalog, msgid : String) -> String
pub fn Catalog::pgettext(self : Catalog, msgctxt : String, msgid : String) -> String
pub fn Catalog::ngettext(
  self : Catalog,
  msgid : String,
  msgid_plural : String,
  n : UInt64,
) -> String
pub fn Catalog::npgettext(
  self : Catalog,
  msgctxt : String,
  msgid : String,
  msgid_plural : String,
  n : UInt64,
) -> String
```

便捷复数 API 继续接收 `msgid_plural` 以便独立执行 GNU 原文回退。`moonpug` 自行回退，适配层使用上面的严格查询。加载时只解析复数规则，允许条目的实际槽数少于声明值。严格复数查询选中缺失槽时才抛出 `PluralFormOutOfRange`，便捷复数查询则回退到源文。

### 3.4 平台适配层：`fs/` 与 `adapters/moonpug/`

```moonbit
// fs/loader.mbt（仅在支持文件系统的目标编译）
pub suberror FsLoadError {
  IoError(path~ : String, message~ : String)
  CatalogError(@moonmo.GettextError)
}

pub fn load_catalog_from_file(path : String) -> @moonmo.Catalog raise FsLoadError
```

```moonbit
// adapters/moonpug/adapter.mbt（moonpug 0.2.1，固定目录）
pub fn make_translator(
  catalog : @moonmo.Catalog,
) -> (String, String?, Int32?) -> String?

/// 每次回调读取 active.val；同一 Env 和已编译模板可在普通渲染间切换目录
pub fn make_switchable_translator(
  active : Ref[@moonmo.Catalog],
) -> (String, String?, Int32?) -> String?
```

两个工厂使用同一套分派规则。固定工厂捕获给定目录，切换工厂在每次调用时读取当前目录。

| 回调参数 `(ctx, count)` | 适配层行为 |
|---|---|
| `(None, None)` | `catalog.try_gettext(msg)` |
| `(Some(ctx), None)` | `catalog.try_pgettext(ctx, msg)` |
| `(None, Some(n))` 且 `n >= 0` | `catalog.try_ngettext_checked(msg, n.to_uint64())` |
| `(Some(ctx), Some(n))` 且 `n >= 0` | `catalog.try_npgettext_checked(ctx, msg, n.to_uint64())` |
| 任意上下文，`Some(n)` 且 `n < 0` | 返回 `None`，让模板选择原文。 |

查找命中时保留整个 `Some` 值（含空串）。未收录返回 `None`。上游回调签名不允许抛错，适配层将 checked 查询的求值或槽位错误映射为 `None`，交由模板回退；直接调用 §3.3 的 checked API 仍可取得精确错误。插值由 moonpug 在回调之后完成。

---

## 4. 错误分类（Error Taxonomy）

所有损坏、截断、恶意或不支持的输入必须通过强类型 `suberror` 明确返回，**严禁 `panic` / 数组越界崩溃 / 静默吞错**。

### 4.1 三层错误类型定义

```moonbit
/// Layer 1: 二进制容器与编码错误
pub suberror MoError {
  // --- 头部损坏 / 版本不支持 ---
  TruncatedHeader(actual_len~ : Int32)
  InvalidMagic(magic~ : UInt32)
  UnsupportedRevision(major~ : UInt32, minor~ : UInt32)
  InvalidTableRange(table~ : String, offset~ : UInt64, byte_len~ : UInt64, file_len~ : Int32)

  // --- 条目偏移、长度与终止符错误 ---
  OffsetOutOfBounds(table~ : String, index~ : Int32, offset~ : UInt64, length~ : UInt64, file_len~ : Int32)
  MissingNulTerminator(table~ : String, index~ : Int32, expected_nul_at~ : UInt64)

  // --- 结构不变量错误 ---
  UnsortedOriginalTable(index~ : Int32)
  DuplicateOriginalKey(index~ : Int32)
  MalformedPluralOriginal(index~ : Int32, nul_count~ : Int32)

  // --- 字符编码错误 ---
  UnsupportedCharset(declared~ : String)
  InvalidUtf8(table~ : String, index~ : Int32, byte_offset~ : Int32)
}

/// Layer 3: 复数表达式词法 / 语法 / 求值错误
pub suberror PluralError {
  // --- Plural-Forms 头格式 ---
  MalformedPluralHeader(raw~ : String, reason~ : String)
  InvalidNplurals(value~ : String)

  // --- 词法与语法 ---
  UnexpectedChar(ch~ : Char, pos~ : Int32)
  IntegerOverflow(lexeme~ : String, pos~ : Int32)
  UnexpectedToken(expected~ : String, found~ : String, pos~ : Int32)
  TrailingTokens(found~ : String, pos~ : Int32)
  MaxDepthExceeded(limit~ : Int32)

  // --- 运行期求值 ---
  DivisionByZero
  EvalLimitExceeded(limit~ : Int32)
  InvalidPluralIndex(index~ : UInt64, nplurals~ : Int32)
}

/// Layer 2: 对外统一错误
pub suberror GettextError {
  Mo(@mo.MoError)
  Plural(@plural.PluralError)
  /// 复数表达式求出的合法索引超出了当前条目的实际译文槽位数
  PluralFormOutOfRange(msgid~ : String, index~ : Int32, available_forms~ : Int32, nplurals~ : Int32)
}
```

### 4.2 损坏/恶意输入 → 错误映射覆盖表

| 攻击/损坏场景 | 触发位置 | 预期错误变体 | 关键防线 |
| :--- | :--- | :--- | :--- |
| 文件长度 0~27 字节 | `parse_mo` | `MoError::TruncatedHeader` | 读取前先查 `bytes.length() < 28` |
| 非法魔数（如纯文本 `.po` 冒充 `.mo`） | `parse_mo` | `MoError::InvalidMagic` | 精确匹配 LE/BE 双魔数 |
| Revision `0.1` / `1.0` / `1.1` / `2.0` | `parse_mo` | `MoError::UnsupportedRevision` | 拆 `major`/`minor`，仅放行 `(0, 0)` |
| `num_strings = 0xFFFFFFFF` 制造乘法溢出 | `parse_mo` | `MoError::InvalidTableRange` | `UInt64` 计算 `off + N * 8` 并校验 `off >= 28` |
| `orig_off + orig_len` 溢出 `u32` 或 `>= file_len` | `parse_mo` | `MoError::OffsetOutOfBounds` | `UInt64` 加法 + 严格 `< file_len`（预留 1B NUL） |
| 译文末尾字节不是 `0x00` | `parse_mo` | `MoError::MissingNulTerminator` | 强制检查 `bytes[off + len] == 0x00` |
| 原文表乱序或存在重复 `msgid` | `parse_mo` | `UnsortedOriginalTable` / `DuplicateOriginalKey` | 加载期 $O(N)$ 验证二分查找前提 |
| `charset=ISO-8859-1` / `GBK` / `CHARSET` | `parse_mo` | `MoError::UnsupportedCharset` | 严格白名单 `UTF-8`/`UTF8` |
| 声称 `UTF-8` 但含非法截断多字节序列 | `parse_mo` | `MoError::InvalidUtf8` | 全量 RFC 3629 校验 |
| `Plural-Forms: nplurals=0; plural=0;` | `Catalog::from_bytes` | `PluralError::InvalidNplurals` | 要求 `1 <= nplurals <= 64` |
| 恶意嵌套 `((((...100层...))))` | `parse_expr` | `PluralError::MaxDepthExceeded` | 递归深度硬上限 `64` |
| 公式含 `n / 0` 或 `n % (n - n)` | `eval` / `try_ngettext_checked` | `PluralError::DivisionByZero` | 除法/取模前显式检查 `rhs == 0UL` |
| `plural=n` 导致 `index >= nplurals` | `eval_index` / `try_ngettext_checked` | `PluralError::InvalidPluralIndex` | 强制校验 `index < nplurals` |
| 头声明 `nplurals=3` 但条目只有 2 段 `\0` 译文 | `try_ngettext_checked` | `GettextError::PluralFormOutOfRange` | 查槽前校验 `idx < forms.length()` |

---

## 5. moonpug 0.2.1 实测与接口选择

在仓库根目录运行 `moon test --target native adapters/moonpug`。将目标替换为 `wasm`、`wasm-gc` 或 `js` 可复查同一组断言。[回调测试](https://github.com/LP-XXX/moonmo/blob/main/adapters/moonpug/translate_test.mbt)检查模板引擎传入的参数和渲染结果，[适配器测试](https://github.com/LP-XXX/moonmo/blob/main/adapters/moonpug/adapter_test.mbt)检查真实 MO 目录与回退行为。

| 检查 | 结论 |
| --- | --- |
| Q1 数量 | 普通块无数量；复数块透传 0、1、2、-1。负数返回 `None`，其余有计数的调用在适配层转为 `UInt64`。 |
| Q2 上下文与复数 | 带上下文的复数块只传一次单数键和可选上下文、数量。§3.3 的严格复数查询无需复数原文。 |
| Q3 回退 | `None` 由模板选择原文；`Some("")` 输出空串。§3.4 原样传递可选命中结果。 |
| Q4 翻译域 | `domain` 可作插值变量，翻译接口没有域参数。v1 绑定单目录。 |
| Q5 切换语言 | 同一已编译模板随 Ref 切换而输出新语言；重建 Env 同样生效。§3.4 保留两种工厂。 |
---

## 6. 测试矩阵与外部对照

### 6.1 测试矩阵

| 维度 | 必须覆盖的用例集合 | 验收断言 |
| :--- | :--- | :--- |
| **1. 字节序** | Little-Endian（默认 `msgfmt`）× Big-Endian（`msgfmt --endianness=big`）× 无哈希表（`msgfmt --no-hash`） | 同一 `.po` 编译出的 LE / BE / no-hash 三份 `.mo` 解析后查询结果 100% 相同 |
| **2. 查询类型** | `gettext`（普通）、`pgettext`（`msgctxt\x04msgid`）、`ngettext`（`msgid\x00msgid_plural`）、`npgettext`（`msgctxt\x04msgid\x00msgid_plural`） | 同 `msgid` 不同 `msgctxt` 互不串译；无上下文条目不匹配带上下文查询（反之亦然） |
| **3. 复数规则语言** | • **英语 `en`**：`nplurals=2; plural=(n != 1);`（测 `n = 0, 1, 2, 5, 100`）<br/>• **法语 `fr`**：`nplurals=2; plural=(n > 1);`（重点测 `n = 0` 取单数形，与英语区分！测 `0, 1, 2, 10`）<br/>• **俄语 `ru`**：`nplurals=3; plural=(n%10==1 && n%100!=11 ? 0 : n%10>=2 && n%10<=4 && (n%100<10 \|\| n%100>=20) ? 1 : 2);`（测 `0, 1, 2, 4, 5, 11, 12, 14, 21, 22, 25, 101, 111, 112`）<br/>• **波兰语 `pl`**：`nplurals=3; plural=(n==1 ? 0 : n%10>=2 && n%10<=4 && (n%100<12 \|\| n%100>14) ? 1 : 2);`（测 `0, 1, 2, 4, 5, 12, 13, 14, 21, 22, 24, 25, 112`；重点验证 `n=21` 在波兰语为 form 2 而俄语为 form 0） | 全部测试点与 Python `GNUTranslations` 100% 一致；另补 `nplurals=1; plural=0;`（中文/日语）及运算优先级、三元右结合、`&&`/`\|\|` 短路（如 `n != 0 && (10 / n) > 1`）单测 |
| **4. 缺失与空译文** | • 未收录条目（普通/上下文/复数）<br/>• `.po` 含 `msgstr ""` 经 `msgfmt` 编译后自动缺失<br/>• 合成 `.mo` 中显式收录 `trans_len == 0` 的空译文条目<br/>• 复数条目中某一槽位为空（如 `form0\0\0form2`）<br/>• `msgid == ""` 元数据查询 | 未收录：`try_*` 返回 `None`，便捷 API 回退原文（`pgettext` 不带 `msgctxt\x04`）；显式空译文：`try_*` 返回 `Some("")`，便捷 API 返回 `""` 不回退 |
| **5. 字符编码** | • 合法 UTF-8：ASCII、中文、西里尔字母、波兰变音符、4 字节 Emoji<br/>• 未声明 charset 的纯 ASCII `.mo`（通过）vs 含非 ASCII 字节的未声明 charset `.mo`（拒绝）<br/>• 显式声明 `ISO-8859-1`、`GBK`、`UTF-16`、`CHARSET`（拒绝）<br/>• 声明 `UTF-8` 但含非法字节序列如 `0xFF`, `0xC3 0x28`, 截断 4 字节序列（拒绝） | 合法 UTF-8 无损还原；不支持编码返回 `UnsupportedCharset`；非法 UTF-8 字节返回 `InvalidUtf8` |
| **6. 损坏/恶意文件** | 0B 空文件、27B 截断头、错魔数、Revision `0.1`/`1.0`/`1.1`、`num_strings` 溢出、索引表越界、条目标记 `off+len` 越界/溢出、缺失结尾 `0x00`、原文表乱序、重复键、损坏 `Plural-Forms`、`nplurals=0`、65 层括号嵌套、`n / 0` 除零、`plural(n) >= nplurals`、条目槽位数不足 | 全部返回对应 `MoError` / `PluralError` / `GettextError` 精确变体，**零 panic** |
| **7. 多平台一致** | `--target native` × `--target wasm-gc`（及 `--target wasm`） | 核心测试全绿；同一组查询的序列化输出在 Native 与 Wasm 上**字节级一致** |

### 6.2 双重 Oracle 对照架构

核心只依赖 MoonBit 标准库。测试使用 GNU `msgfmt` 生成夹具，并用 Python 独立计算期望值。

1. **Oracle 1（标准二进制生产者：GNU `msgfmt`）**：
   - `scripts/build_fixtures.py` 调用系统 `msgfmt` 将 `fixtures/po/*.po` 分别编译为：
     - `*_le.mo`（小端，含哈希表）
     - `*_be.mo`（大端，`--endianness=big`）
     - `*_nohash.mo`（小端，`--no-hash`）
   - 同一脚本用 Python `struct.pack` 生成确定性的 `fixtures/malformed/*.mo` 以及包含显式空译文 `trans_len == 0` 的 `explicit_empty_le.mo` / `explicit_empty_be.mo`。
   - 生成后的 `.mo` 提交进仓库，保证没有安装 `msgfmt` 的评委机器也能直接跑 `moon test`！
2. **Oracle 2（语义对照基准：Python `gettext.GNUTranslations`）**：
   - `scripts/oracle_diff.py` 定义统一的查询清单（每语言覆盖普通、上下文、全部测试 `n` 值的复数与上下文复数、缺失键、显式空译文）。
   - 用 Python `gettext.GNUTranslations(open(mo_path, "rb"))` 执行全部查询，输出规范化黄金 JSON 到 `fixtures/oracle/golden.json`。
   - moonmo 的测试/验证程序在 **Native** 与 **Wasm** 上分别执行完全相同的查询集，产出相同结构 JSON，由 `oracle_diff.py --check`（及 MoonBit 内置断言测试）逐条比对，**要求差异数为 0**。
   - 对 moonmo 比 Python 更严格的防御项（例如：拒绝 `ISO-8859-1`、拒绝乱序表、拒绝无 NUL 终止符、严格报告 `InvalidPluralIndex`），在独立测试组中明确记录为“严格安全增强项”。

### 6.3 测试资产与来源

测试消息与译文由本项目编写，以 Apache-2.0 发布。复数规则取自或参考多种 gettext 目录与规则表，具体来源见[夹具清单](https://github.com/LP-XXX/moonmo/blob/main/fixtures/README.md)和[第三方声明](THIRD_PARTY_NOTICES.md)。仓库的 `plural/samples_test.mbt` 含从 MO 头生成的规则与样本，根模块发布时排除该文件及原始夹具。

`moonbitlang/moonbit-docs` 的完整译文再分发条件尚未确认，因此仅通过 `python scripts/verify_external_mo.py --po <path_to_docs_po>` 在本地临时编译和对照，不随本项目分发。

## 7. 仓库验证

在仓库根目录执行 `moon run --target wasm-gc examples/demo` 可完成前四步。运行 `bash scripts/verify_all.sh` 或 PowerShell 下的 `./scripts/verify_all.ps1` 可执行六步，需要本机支持 native 构建。仓库已包含编译好的 MO 文件和黄金断言，运行这些命令无需安装 `msgfmt`。

| 步骤 | 可检查的结果 |
| --- | --- |
| 1 | 加载法语 LE 和 BE 目录，打印修订号、条目数、字符集和复数规则 |
| 2 | 比较 `Open` 的菜单与状态译文、未收录键和显式空串 |
| 3 | 核对英、法、俄、波四种语言在 0、1、2、5、11、21 的槽位与译文 |
| 4 | 同一份已编译的 moonpug 模板依次渲染英语和俄语 |
| 5 | 比较 native 与 wasm-gc 的完整查询输出文件，要求逐字节相同 |
| 6 | 在 native、wasm、wasm-gc 上运行测试。检测到 Python 3 时另执行 `scripts/oracle_diff.py --check`，否则摘要显示 `live Oracle: SKIP` |

## 8. 设计取舍

1. **为什么核心库只接收 `Bytes`、把文件读取拆到独立适配层？**
   - 因为 MoonBit 的核心卖点是跨目标（Native / Wasm）。Wasm 沙箱没有统一 POSIX 文件系统；核心只接 `Bytes` 才能保证零外部依赖、在 Native 和 Wasm 跑出完全一致的结果，同时方便嵌入二进制资产或网络下发语言包。
2. **为什么不用 MO 里的哈希表而用二分查找？**
   - GNU MO 规范明确允许文件不含哈希表（`msgfmt --no-hash`，`hash_size == 0`），且 Original Table 规范强制按键字典序排列。二分查找 $O(\log N)$ 在纯 MoonBit 切片上零额外内存、代码简洁可证、对带或不带哈希表的 MO 全兼容，且加载期校验有序性还能拦截损坏文件。
3. **为什么不直接用正则或字符串替换来算 `Plural-Forms`，而要手写 Lexer + Parser + AST？**
   - `Plural-Forms` 是带 9 级优先级、右结合嵌套三元 `?:` 和逻辑短路的 C 表达式子集（如俄语/波兰语公式）。正则拼凑既无法正确处理嵌套括号与短路（`d != 0 && n % d == 0`），也无法防御恶意深嵌套或除零攻击。独立三段式前端（Lexer → Parser → AST Evaluator）用 MoonBit 的 ADT + 穷尽模式匹配实现，方便逐层单测。
4. **为什么“显式空译文”“未收录条目”“原文回退”不能混为一谈？**
   - 在 GNU gettext 中，`.po` 里未翻译的 `msgstr ""` 会被 `msgfmt` 剔除，运行时表现为“未收录”，应返回 `None` 或触发原文回退；但如果 `.mo` 里显式收录了一条长度为 0 的译文，那是“刻意译为空串”的命中结果，必须返回 `Some("")` 而不回退。拆出 `try_*`（返回 `String?`）和便捷回退方法，同时满足底层精度（如 `moonpug` 按 `None` 决定回退）和上层易用性。
5. **为什么只支持 Revision 0.0 与 UTF-8，且对损坏输入设这么细的错误分类？**
   - Revision `0.1`/`1.1` 引入的是 C 语言的 `sysdep` 宏段（如 `<PRIu64>`），对 MoonBit 运行时无意义且容易被误解析；非 UTF-8 编码若静默按字节解码会产生乱码。首版收紧边界、明确拒绝不支持的版本和字符集，并对越界、缺 NUL、乱序、除零、复数越界全部给强类型 `suberror`，保证面对恶意二进制零 panic。
6. **怎样核对 GNU 目录和查询语义？**
   - 采用双重外部 Oracle：测试二进制由真正的 GNU `msgfmt`（大端/小端/无哈希）编译，查询结果逐条与 Python 标准库 `gettext.GNUTranslations` 差分比对；同时覆盖英语、法语（`n=0` 为单数）、俄语与波兰语（`n=21` 形态不同）四套典型复数规则，并在 Native 与 Wasm 上验证输出字节级一致。
