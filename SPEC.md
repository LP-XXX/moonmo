# moonmo 规格说明书（SPEC v1.1）

- **项目名称**：moonmo
- **赛事**：MoonBit 黑客松 2026 · 12 月赛季
- **定位**：面向 MoonBit 多目标运行环境（Native + Wasm）的纯 MoonBit 轻量级 GNU gettext 国际化运行时
- **协作分工**：规划方（规格与验收口径）/ Codex（实现与测试闭环）/ 参赛者（仓库管理、里程碑验收与评委答辩）
- **文档状态**：v1.1（依据 `moonbitstack/moonpug@0.2.1` 的三目标 Spike 冻结 §3.3、§3.4 公共 API，见 §5.3）

---

## 1. 项目定位与边界

### 1.1 一句话定位

moonmo 是一个**零外部依赖、纯 MoonBit 实现、输入仅为 `Bytes`** 的 GNU gettext `.mo` 运行时库，提供二进制目录解析、对齐 GNU 语义的翻译查找（普通 / 上下文 / 复数）及独立复数表达式引擎，并通过可插拔适配层对接平台文件系统与模板引擎 `moonbitstack/moonpug`，在 Native 与 Wasm 目标上输出完全一致的结果。

### 1.2 核心立项依据

1. **真实生态下游需求**：`moonbitstack/moonpug` 已预留翻译回调接口 `translate: ((String, String?, Int32?) -> String?)?`。moonmo 为该接口提供纯 MoonBit 的 GNU MO 适配器。同类实现 `YanFangNie/moongettext` 0.1.1 已用于[互操作对照](https://github.com/LP-XXX/moonmo/blob/main/interop/README.md)。
2. **真实翻译资产生态**：MoonBit 官方文档仓库 `moonbitlang/moonbit-docs` 采用 Sphinx gettext（`.pot`/`.po`/`.mo`）工作流。
3. **强 Oracle 闭环验证**：以 GNU `msgfmt` 生成标准双字节序 `.mo` 夹具，以 Python 标准库 `gettext.GNUTranslations` 逐条对照输出，可实现高置信度自动化差分测试。

### 1.3 做 / 不做清单（硬边界）

| 类别 | **明确要做（v1 范围）** | **明确不做（v1 禁止蔓延）** |
| :--- | :--- | :--- |
| **文件格式** | GNU `.mo` **revision 0.0**（`major == 0 && minor == 0`）；大端（`0xde120495`）与小端（`0x950412de`）双字节序 | 不支持 `.po`/`.pot` 文本解析或 `msgfmt` 编译功能；不支持 MO revision `0.1` / `1.0` / `1.1`（含 C `sysdep` 段） |
| **字符编码** | 首版**仅支持 UTF-8**（以及未声明 charset 时的严格 7-bit US-ASCII 子集）；显式拒绝其他编码并报错 | 不做 `iconv`、Latin-1/GBK/Shift_JIS/UTF-16 字符集转换 |
| **检索算法** | 基于排序后的 Original Table 做 **O(log N) 二分查找**（GNU 规范允许无哈希表） | 不实现 GNU Hash Table 检索路径（仅校验头部哈希表偏移范围合法性，不依赖哈希表查找） |
| **查询能力** | `gettext`、`pgettext`、`ngettext`、`npgettext`；同时提供区分“未收录/显式空译文”的底层 `try_*` 与 `lookup_*` 查询 | 不做 POSIX `setlocale` / 环境变量 `LC_ALL`/`LANG`/`LANGUAGE` 扫描、不做多目录自动搜索路径（`bindtextdomain` 全局进程状态） |
| **复数引擎** | 独立词法分析 + 递归下降语法解析 + AST 求值器，覆盖 GNU `plural.y` 全部运算符与短路语义 | **严禁**使用正则替换/字符串拼接 hack 计算复数表达式；不做 Unicode CLDR 规则解析器 |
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
    DEMO --> FS
    DEMO --> PUG
    DEMO --> L2
    L2 --> L1
    L2 --> L3
```

**依赖方向铁律（Codex 必须严格遵守）**：
1. `mo/` 与 `plural/` **互不依赖**，且均只依赖 `moonbitlang/core`。
2. 根包（Layer 2 `Catalog`）只依赖 `mo/`、`plural/` 与 `moonbitlang/core`，**严禁**依赖 `fs/` 或 `adapters/moonpug/`。
3. `fs/` 与 `adapters/moonpug/` 只单向依赖根包；任何目标受限依赖（如 FS）隔离在适配子包内，通过包配置限制 `supported-targets`，确保核心库在 `native`、`wasm`、`wasm-gc` 上零阻碍编译。

### 2.2 仓库目录规划

> 说明：包清单文件名（`moon.pkg.json` 或 `moon.pkg`）以开工时本地 `moon new` 工具链版本生成的标准格式为准。

```text
moonmo/
├── moon.mod                       # 模块清单（Apache-2.0，无核心外部依赖）
├── README.md                      # 架构、API、5分钟复现指令、评委技术选型说明
├── THIRD_PARTY_NOTICES.md         # 外部参考/翻译资产来源与许可证声明
├── SPEC.md                        # 本规格书（随 Step 0 Spike 更新为 v1.1）
├── catalog.mbt                    # Layer 2: Catalog 构建、二分查找与 4 类查询 API
├── errors.mbt                     # 统一错误类型与展示格式
├── catalog_test.mbt               # Layer 2 语义单测（空译文/未收录/回退/上下文/复数）
├── mo/                            # Layer 1: MO Binary Reader
│   ├── types.mbt                  # Endianness, MoHeader, RawEntry, MoFile, MoError
│   ├── reader.mbt                 # 字节序读取、头校验、索引表校验、NUL 与排序校验
│   ├── metadata.mbt               # msgid "" 头解析（Content-Type / Plural-Forms / RFC822 折行）
│   ├── utf8.mbt                   # 严格 UTF-8 解码与 US-ASCII 校验包装
│   └── mo_test.mbt                # 合法 LE/BE 与全部损坏/恶意二进制单测
├── plural/                        # Layer 3: Plural Expression Evaluator
│   ├── token.mbt                  # Token 定义与错误位置
│   ├── lexer.mbt                  # 独立词法分析器（禁止正则）
│   ├── ast.mbt                    # PluralExpr AST 定义
│   ├── parser.mbt                 # 递归下降/优先级解析器 + 嵌套深度限制
│   ├── eval.mbt                   # UInt64 求值器（短路、除零保护、步数上限）
│   ├── header.mbt                 # "nplurals=N; plural=EXPR;" 解析器
│   └── plural_test.mbt            # en/fr/ru/pl 与边界/恶意表达式单测
├── fs/                            # 平台 I/O 适配层（仅 Native/支持 FS 目标）
│   ├── loader.mbt                 # load_catalog_from_file(path) -> Catalog
│   └── fs_test.mbt
├── adapters/
│   └── moonpug/                   # moonpug 适配子包（独立模块或独立依赖隔离）
│       ├── adapter.mbt            # Catalog -> moonpug translate 回调封装
│       └── adapter_test.mbt       # 模板渲染与语言切换测试
├── examples/
│   └── demo/                      # 评委 5 分钟验证链演示程序（支持 Native & Wasm）
├── fixtures/
│   ├── README.md                  # 夹具清单、生成命令与许可证说明
│   ├── po/                        # 自编 Apache-2.0 测试 .po（en, fr, ru, pl, ctx, edge）
│   ├── mo/                        # GNU msgfmt 生成的 LE/BE/no-hash .mo
│   ├── malformed/                 # 脚本构造的损坏/恶意 .mo 与显式空译文 .mo
│   └── oracle/                    # Python GNUTranslations 生成的黄金对照 JSON
└── scripts/
    ├── build_fixtures.py          # 调用 GNU msgfmt + 合成异常 MO 夹具
    ├── oracle_diff.py             # Python GNUTranslations 黄金数据生成与差分校验
    ├── verify_external_mo.py      # 本地外部 MO（如官方文档导出）黑盒验证脚本
    ├── verify_all.sh              # Linux/macOS 5 分钟一键验收脚本
    └── verify_all.ps1             # Windows PowerShell 5 分钟一键验收脚本
```

### 2.3 核心格式与 GNU 语义规范（实现铁律）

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
  - 声明了 `Content-Type: ... charset=<X>`：仅接受 `UTF-8` / `UTF8`（大小写不敏感）。遇到 `ISO-8859-1`、`GBK`、`UTF-16`、`CHARSET` 等任何其他值，**立即报错 `UnsupportedCharset`**。
  - 未提供元数据头或未声明 `charset=`：对齐 GNU/Python 默认 `US-ASCII` 规则——仅允许全 7-bit ASCII（所有字节 `< 0x80`）；一旦出现 `>= 0x80` 字节，报 `UnsupportedCharset("unspecified (non-ASCII bytes present)")`。
  - 通过字符集检查后，对全部条目执行严格 RFC 3629 UTF-8 解码，非法字节序列报 `InvalidUtf8`。
- **`Plural-Forms` 裁决**：
  - 存在 `Plural-Forms:` 头：解析 `nplurals=<N>; plural=<EXPR>;`（末尾分号可选），要求 `1 <= nplurals <= 64` 且表达式经 Layer 3 解析成功；格式或语法非法则**加载期直接失败**。
  - 不存在 `Plural-Forms:` 头：默认 GNU 日耳曼规则 `nplurals=2; plural=(n != 1)`。

#### C. 三种语义的严格区分（对齐 GNU `libintl` & Python `GNUTranslations`）

| 场景 | 在 `.mo` 中的表现 | 底层查找 API (`try_*` / `lookup_*`) | 便捷回退 API (`gettext` / `pgettext` / `ngettext` / `npgettext`) | 关键说明 |
| :--- | :--- | :--- | :--- | :--- |
| **1. 未收录条目（Missing）** | Original Table 中查无此键（注：`.po` 中未翻译的 `msgstr ""` 经 `msgfmt` 编译后会被剔除，因此落入此类） | 返回 `None` | **执行原文回退**：<br/>• `gettext` → `msgid`<br/>• `pgettext` → `msgid`（**不含** `msgctxt\x04`）<br/>• `ngettext`/`npgettext` → `if n == 1 { msgid } else { msgid_plural }` | 回退复数规则固定为 `n == 1`，不依赖当前目录 `Plural-Forms` |
| **2. 显式空译文（Empty Translation）** | Original Table 中**存在**该键，且 `trans_len == 0`（后跟 `\0`），或复数译文对应槽位 `forms[idx] == ""` | 返回 **`Some("")`**（命中！） | 返回 **`""`**（**绝不**回退为原文 `msgid`！） | 与 GNU `libintl` (`resultlen = len + 1`) 及 Python `GNUTranslations` (`catalog.get(k, missing)`) 完全一致 |
| **3. 原文回退（Source Fallback）** | 仅在“未收录”分支触发 | 不做回退，原样返回 `None`，把回退决策留给调用方（如 `moonpug` 或 fallback 链） | 返回对应的源字符串 | 严禁把 `Some("")` 当作未命中去触发回退 |
| **特殊键 `msgid == ""`** | 索引 0 的元数据头条目 | `try_gettext("")` 返回 `Some(raw_header)`（若存在头） | `gettext("")` 返回原始 header 文本（对齐 GNU/Python） | 文档明确警示业务勿查 `""`；另提供结构化 `metadata()` API |

> **细微差异备忘（普通查复数条目）**：若调用 `gettext("apple")` 查询一个在 `.mo` 中以 `apple\0apples` 存储的复数条目，GNU `libintl` 返回 `msgstr[0]`，Python `GNUTranslations` 返回 `msgstr[plural(1)]`。对标准语言（英/法/俄/波/中/日）`plural(1) == 0`，两者一致；若遇到极罕见自定义公式使 `plural(1) != 0`，moonmo 默认对齐 Python Oracle（取 `plural(1)` 并在越界时回落 `forms[0]`），同时在文档中明确标注该行为。

> **B 类有意差异 O1（复数查单数条目）**：键仅存单数译文时，moonmo 的 try_ngettext_checked 返回 None，ngettext 在 n == 1 时返回 msgid，其余计数返回 msgid_plural。这与 Python GNUTranslations 一致。本机 GNU gettext 1.0 的 ngettext 在 n=1、2 时均返回该条目的单数译文。差分测试分别核对两侧结果。

---

## 3. 核心数据类型与公共 API（签名级）

> 说明：§3.3 和 §3.4 已按第 5 节实测定稿。函数错误声明采用 MoonBit `suberror` + `raise`。

### 3.1 Layer 1：`mo/`（MO Binary Reader）

```moonbit
pub enum Endianness {
  Little
  Big
} derive(Show, Eq)

pub struct MoHeader {
  endianness : Endianness
  major_revision : UInt
  minor_revision : UInt
  num_strings : UInt
  orig_tab_offset : UInt
  trans_tab_offset : UInt
  hash_tab_size : UInt
  hash_tab_offset : UInt
} derive(Show, Eq)

pub struct RawEntry {
  /// 原文查找键原始字节（首个 NUL 之前，可能含 EOT 0x04）
  key_bytes : Bytes
  /// 若为复数条目，存储 NUL 之后的 msgid_plural 原始字节；否则为 None
  plural_orig_bytes : Bytes?
  /// 译文原始字节切片（复数条目内部包含 NUL 分隔符，不含末尾终止 NUL）
  trans_bytes : Bytes
} derive(Show, Eq)

pub struct MoMetadata {
  raw_header : String?
  headers : Map[String, String]   // key 已转小写，如 "content-type", "plural-forms", "language"
  charset : String?               // 声明的原始 charset 值；None 表示未声明
  plural_forms_raw : String?      // 原始 Plural-Forms 字段值
} derive(Show, Eq)

pub struct MoFile {
  header : MoHeader
  entries : Array[RawEntry]       // 按 key_bytes 无符号字典序严格递增
  metadata : MoMetadata
} derive(Show, Eq)

/// 从原始字节解析并校验 GNU MO Revision 0.0 文件（含边界/NUL/排序/编码校验）
pub fn parse_mo(bytes : Bytes) -> MoFile raise MoError
```

### 3.2 Layer 3：`plural/`（Plural Expression Evaluator）

```moonbit
pub enum UnaryOp {
  LogicalNot // !
} derive(Show, Eq)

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
} derive(Show, Eq)

pub enum PluralExpr {
  VarN
  Literal(UInt64)
  Unary(UnaryOp, PluralExpr)
  Binary(BinaryOp, PluralExpr, PluralExpr)
  Ternary(PluralExpr, PluralExpr, PluralExpr)
} derive(Show, Eq)

pub struct PluralRule {
  nplurals : Int
  expr : PluralExpr
  source : String
} derive(Show, Eq)

/// 解析纯表达式字符串（如 "(n != 1)"），独立 Lexer + Parser
pub fn parse_expr(input : String) -> PluralExpr raise PluralError

/// 解析完整 Plural-Forms 头（如 "nplurals=2; plural=(n != 1);"）
pub fn PluralRule::parse(header_value : String) -> PluralRule raise PluralError

/// GNU 默认规则：nplurals=2; plural=(n != 1)
pub fn PluralRule::default_germanic() -> PluralRule

/// 对 AST 进行 UInt64 求值（支持短路，除零与步数超限明确报错）
pub fn PluralExpr::eval(self : PluralExpr, n : UInt64) -> UInt64 raise PluralError

/// 求值并校验索引范围 0 <= idx < nplurals；越界报 InvalidPluralIndex
pub fn PluralRule::eval_index(self : PluralRule, n : UInt64) -> Int raise PluralError
```

> **类型选型说明（供答辩解释）**：GNU gettext C 接口 `ngettext` 的数量参数为 `unsigned long int n`。在 MoonBit 中选用 `UInt64` 而非 `Int` 或 `UInt`，原因有三：（1）在 Native 与 Wasm 上位宽一致为 64 位，无跨平台溢出分歧；（2）编译期阻止负数误传；（3）MoonBit 整数字面量支持多态推断，调用 `cat.ngettext("1 file", "%d files", 5)` 无需写后缀。

### 3.3 Layer 2：根包（Translation Lookup Engine）

```moonbit
pub struct CatalogMetadata {
  language : String?
  charset : String?
  nplurals : Int
  plural_forms_raw : String?
  raw_header : String?
  headers : Map[String, String]
} derive(Show, Eq)

/// 不可变翻译目录（只读、纯值、零 I/O，可安全跨调用共享）
pub struct Catalog {
  // 内部存储：排序后的 UTF-8 键与译文条目（单数 / 复数数组）、PluralRule、CatalogMetadata
}

/// 核心构造入口：只接收调用方提供的 Bytes
pub fn Catalog::from_bytes(bytes : Bytes) -> Catalog raise GettextError

/// 构造空目录（所有查询均为未收录，便于未加载语言包时的默认态或测试）
pub fn Catalog::empty() -> Catalog

/// 读取目录元数据与统计信息
pub fn Catalog::metadata(self : Catalog) -> CatalogMetadata
pub fn Catalog::plural_rule(self : Catalog) -> @plural.PluralRule
pub fn Catalog::len(self : Catalog) -> Int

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

便捷复数 API 继续接收 `msgid_plural` 以便独立执行 GNU 原文回退。`moonpug` 自行回退，适配层使用上面的严格查询。v1 不引入 `DomainSet`、`DomainCatalogs` 或 `DomainRegistry`；可选多目录回退链 `CatalogChain` 仍受 Day 7 冻结规则约束。

### 3.4 平台适配层：`fs/` 与 `adapters/moonpug/`

```moonbit
// fs/loader.mbt（仅在支持文件系统的目标编译）
pub suberror FsLoadError {
  IoError(path~ : String, message~ : String)
  CatalogError(GettextError)
} derive(Show)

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
  TruncatedHeader(actual_len~ : Int)
  InvalidMagic(magic~ : UInt)
  UnsupportedRevision(major~ : UInt, minor~ : UInt)
  InvalidTableRange(table~ : String, offset~ : UInt64, byte_len~ : UInt64, file_len~ : Int)

  // --- 条目偏移、长度与终止符错误 ---
  OffsetOutOfBounds(table~ : String, index~ : Int, offset~ : UInt64, length~ : UInt64, file_len~ : Int)
  MissingNulTerminator(table~ : String, index~ : Int, expected_nul_at~ : UInt64)

  // --- 结构不变量错误 ---
  UnsortedOriginalTable(index~ : Int)
  DuplicateOriginalKey(index~ : Int)
  MalformedPluralOriginal(index~ : Int, nul_count~ : Int)

  // --- 字符编码错误 ---
  UnsupportedCharset(declared~ : String)
  InvalidUtf8(table~ : String, index~ : Int, byte_offset~ : Int)
} derive(Show, Eq)

/// Layer 3: 复数表达式词法 / 语法 / 求值错误
pub suberror PluralError {
  // --- Plural-Forms 头格式 ---
  MalformedPluralHeader(raw~ : String, reason~ : String)
  InvalidNplurals(value~ : String)

  // --- 词法与语法 ---
  UnexpectedChar(ch~ : Char, pos~ : Int)
  IntegerOverflow(lexeme~ : String, pos~ : Int)
  UnexpectedToken(expected~ : String, found~ : String, pos~ : Int)
  TrailingTokens(found~ : String, pos~ : Int)
  MaxDepthExceeded(limit~ : Int)

  // --- 运行期求值 ---
  DivisionByZero
  EvalLimitExceeded(limit~ : Int)
  InvalidPluralIndex(index~ : UInt64, nplurals~ : Int)
} derive(Show, Eq)

/// Layer 2: 对外统一错误
pub suberror GettextError {
  Mo(MoError)
  Plural(PluralError)
  /// 复数表达式求出的合法索引超出了当前条目的实际译文槽位数
  PluralFormOutOfRange(msgid~ : String, index~ : Int, available_forms~ : Int, nplurals~ : Int)
} derive(Show, Eq)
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

## 5. 开工第 0 步：`moonpug` 集成验证 Spike 清单

**硬规则：在完成本 Spike 并产出《Spike 验证记录》之前，不得冻结 Layer 2 与 `adapters/moonpug` 的公共 API。**

### 5.1 Spike 问题清单与验证方法

> 预计耗时：**0.5 天（Day 1）**。在独立临时目录或 `spikes/moonpug_check/` 中执行 `moon add moonbitstack/moonpug`，阅读其公开 `.mbti` / 源码，并编写最小可运行单测逐项实测。

| 编号 | 核实问题 | 具体验证方法 |
| :--- | :--- | :--- |
| **Q1** | 回调第三个参数 `Int32?` 是否确为复数数量 `n`？何时传 `Some(n)`、何时传 `None`？负数 `n < 0` 时 `moonpug` 会原样透传还是拦截？ | 检查 `moonpug` 中 `Env::translate` 定义及调用点；编写模板分别测试普通 `{% trans %}`、带数量参数（`0, 1, 2, -1`）的复数模板，打印回调实际收到的 `(msg, ctx, count)` 三元组。 |
| **Q2** | `{% trans %}`（及 `gettext`/`pluralize` 等语法）是否同时支持上下文（`msgctxt`）与复数？**关键追问**：回调签名只有 1 个 `String` 参数（无 `msgid_plural`），`moonpug` 的复数块如何传递/处理复数原文？ | 检索 `moonpug` 词法/语法定义中 `trans`、`context`、`plural`/`pluralize`、`gettext` 关键字；实测上下文 + 复数联合写法，记录回调收到的精确 `msg` 字符串（是仅 `msgid`、还是拼接串、还是分两次调用）。 |
| **Q3** | 回调返回 `None` 后，回退责任归谁？返回 `Some("")`（显式空译文）时，`moonpug` 是输出空字符串还是误判为未翻译？ | 构造桩回调：（a）返回 `None`；（b）返回 `Some("")`；（c）返回 `Some("译文")`，断言三种情况下 `moonpug` 的最终渲染输出（特别验证复数未命中时 `moonpug` 是否会自行选择单数/复数模板体）。 |
| **Q4** | `moonpug` 是否区分 translation `domain`（如不同模块/页面切 domain）？ | 检查 `Env` 与 `{% trans %}` 语法中是否存在 `domain` 字段或参数。 |
| **Q5** | `moonpug` 是否支持运行时切换语言？`Env` 是不可变值还是可变配置？每次渲染能否复用同一 `Env` 动态切 `Catalog`？ | 实测两种方案：（a）闭包捕获 `Ref[Catalog]`，修改 `active.val = zh_catalog` 后重渲染同一模板；（b）重建 `Env`。验证是否存在内部缓存导致切换不生效。 |
| **Q6** | （补充工程检查）`moonbitstack/moonpug` 在当前 MoonBit 工具链下是否同时支持 `--target native` 和 `--target wasm` / `--target wasm-gc`？ | 对最小 spike 测试分别运行 `moon test --target native`、`moon test --target wasm-gc`、`moon test --target wasm`，记录构建结果与工具链版本。 |

### 5.2 验证结果 → API 设计决策分支表

| 问题 | 可能验证结果 | 对 moonmo API 与适配层的直接影响 |
| :--- | :--- | :--- |
| **Q1 (`Int32?`)** | **分支 A**：确为复数数量，且可能传入负数 | 适配层对 `Some(n)` 做边界定义：`n >= 0` 转 `n.to_uint64()` 调 `try_ngettext_checked`；`n < 0` 在适配层明确策略（对齐 Python 取绝对值或返回 `None` 回退，写入 README 与测试）。 |
| | **分支 B**：非复数数量（或仅单数调用） | 适配层忽略或仅按实际语义映射；在演示中分别展示 `moonpug` 单数渲染 + moonmo 独立复数查询。 |
| **Q2 (上下文 & 复数 & 无 `msgid_plural`)** | **分支 A**：`moonpug` 仅传 `msgid`（不含 `msgid_plural`），复数回退靠 `None` | **验证了本 SPEC 3.3 的关键设计**：核心库**必须**保留不要求 `msgid_plural` 的 `try_ngettext_checked(msgid, n)` 与 `try_npgettext_checked(ctx, msgid, n)`，由 MO 键前缀匹配直接定位复数译文！ |
| | **分支 B**：`moonpug` 将 `msgid\0msgid_plural` 拼在首参传入 | 适配层按 `\0` 拆出 `msgid` 查表；若未命中按 Q3 决定返回 `None` 还是本地回退。 |
| | **分支 C**：`{% trans %}` 仅支持单数，不支持上下文或复数 | 适配层按实际支持子集对接；在演示和 README 中诚实注明 `moonpug` 当前版本边界，并通过直接调用 moonmo 展示完整 `pgettext`/`npgettext` 能力。 |
| **Q3 (`None` 回退与 `Some("")`)** | **分支 A**：返回 `None` 时 `moonpug` 自动回退模板原文，且 `Some("")` 输出空串 | **最理想形态**：适配层**必须调用 `try_*`（而非 `gettext`）**！未收录返回 `None` 交由 `moonpug` 回退，显式空译文返回 `Some("")` 保持 GNU 语义不丢失。 |
| | **分支 B**：返回 `None` 会报错/输出空白（由回调兜底） | 适配层提供选项 `fallback_to_msgid : Bool`，默认改走 `gettext`/`pgettext` 兜底，但仍在文档中区分核心库 `try_*` 语义。 |
| **Q4 (`domain`)** | **分支 A**：`moonpug` 不区分 domain | v1 **不引入** `DomainRegistry`，保持 `Catalog` 轻量聚焦（避免过度设计）。 |
| | **分支 B**：`moonpug` 支持 domain 参数 | 核心库新增轻量 `DomainSet`（`Map[String, Catalog]` 包装），不影响单 `Catalog` API。 |
| **Q5 (运行时切语言)** | **分支 A**：闭包捕获 `Ref[Catalog]` 可实时生效且无缓存污染 | 适配层提供 `make_switchable_translator(active : Ref[Catalog])`，在 5 分钟验收演示中展示“同一模板先后渲染 `en`/`zh`/`ru`”。 |
| | **分支 B**：`Env` 内部有渲染缓存或要求不可变重建 | 适配层改为提供工厂 `make_translator(catalog)`，语言切换通过按 locale 持有多个 `Env` 实现。 |
| **Q6 (Wasm 目标兼容)** | **分支 A**：`moonpug` 同时通过 Native + Wasm | 5 分钟验收演示可在 Native 与 Wasm 上**连同 `moonpug` 模板一起**双端跑通并 diff。 |
| | **分支 B**：`moonpug` 仅支持 Native（或部分 Wasm 目标） | `adapters/moonpug` 独立配置 `supported-targets`；核心库 + 真实 MO 查表演示跑 Native + Wasm 一致性，`moonpug` 集成演示跑在其支持的目标上，在 SPEC v1.1 与 README 中明确说明。 |

---

### 5.3 v1.1 实测裁决（moonpug 0.2.1）

| 问题 | §5.2 分支 | 定稿依据与影响 |
|---|---|---|
| Q1 | A | 普通块无数量；复数块透传 0、1、2、-1。负数返回 `None`，其余有计数的调用在适配层转为 `UInt64`。 |
| Q2 | A | 带上下文的复数块只传一次单数键和可选上下文、数量。§3.3 的严格复数查询无需复数原文。 |
| Q3 | A | `None` 由模板选择原文；`Some("")` 输出空串。§3.4 原样传递可选命中结果。 |
| Q4 | A | `domain` 可作插值变量，翻译接口没有域参数。v1 绑定单目录。 |
| Q5 | A | 同一已编译模板随 Ref 切换而输出新语言；重建 Env 同样生效。§3.4 保留两种工厂。 |
| Q6 | A | 三目标各运行五组探针全部通过。后续模板演示可与核心一起在 Native、Wasm 和 Wasm-GC 验证。 |

[完整实测记录与复现命令](docs/spike-moonpug.md)

---

## 6. 测试计划、测试矩阵与双重 Oracle 方案

### 6.1 测试矩阵（7 维度全覆盖）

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

**原则：运行时核心 100% 纯 MoonBit；GNU `msgfmt` 与 Python 仅用于测试夹具生成与正确性背书，绝不参与运行时执行。**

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

### 6.3 官方翻译资产许可证核查与处置方案（专项任务）

针对 `moonbitlang/moonbit-docs` 的 Sphinx gettext 翻译资产：
- **背景风险**：公开文档仓库常存在代码片段（Apache-2.0）与散文文本（含历史日期分界或保留权利条款）分离许可的情况。
- **合规处置铁律**：
  1. **严禁未经核查直接将官方 `.po`/`.mo` 复制提交至本仓库**。
  2. Milestone 1 设立专项 Issue（`#04`）：拉取并人工阅读 `moonbitlang/moonbit-docs` 的 `LICENSE` 文件与目标 `.po` 文件头声明，形成书面核查记录。
  3. **两分支处置**：
     - **分支 1（确认开源兼容且允许再分发）**：只精选少量代表性片段或经授权文件，在 `THIRD_PARTY_NOTICES.md` 与 `fixtures/README.md` 写明仓库 URL、精确 Commit SHA、文件路径、版权归属与完整许可证。
     - **分支 2（存在 All Rights Reserved 或再分发不确定性）**：本仓库内所有提交的 `.po`/`.mo` 夹具**100% 为本项目原创编写（Apache-2.0）**；同时提供 `scripts/verify_external_mo.py --po <path_to_docs_po>`，支持评委或开发者在本地指向 `moonbit-docs` 的真实 `.po`，现场编译为临时 `.mo` 后用 moonmo 与 Python `GNUTranslations` 做全量逐条对照验证，不向仓库提交任何第三方受限文本。

---

## 7. 评委 5 分钟验证链（一键复现规范）

为确保验收评委在 5 分钟内无障碍验证全部承诺，仓库提供双平台一键脚本：`scripts/verify_all.sh`（Linux/macOS）与 `scripts/verify_all.ps1`（Windows），并在 `README.md` 首页给出单条执行命令。

### 7.1 六步验证链

| 步骤 | 动作 | 可观测输出（评委一眼可见） |
| :--- | :--- | :--- |
| **Step 1** | 加载真实 GNU `msgfmt` 编译的 `.mo` 文件（LE & BE） | 打印文件字节序、Revision `0.0`、条目数、Charset `UTF-8`、`Plural-Forms` 规则 |
| **Step 2** | 执行普通翻译与上下文翻译（含缺失回退与显式空译文对比） | 清晰对比展示：`gettext` 命中、`pgettext("menu", "Open")` vs `pgettext("status", "Open")`、`try_gettext` 缺失返回 `None` vs 显式空译文返回 `Some("")` |
| **Step 3** | 执行多语言复数翻译（`en` / `fr` / `ru` / `pl`） | 表格化打印关键 `n`（如 `0, 1, 2, 5, 11, 21`）在四国语言下的复数索引与译文结果 |
| **Step 4** | 运行 `moonpug` 模板渲染（接入 moonmo 翻译回调 + 切换语言） | 输出同一份模板在 `en` 与 `zh`/`ru` 下的完整渲染 HTML/文本结果 |
| **Step 5** | Native 与 Wasm 双目标一致性比对 | 分别在 `--target native` 和 `--target wasm-gc`（或 `wasm`）运行同一核心验证集并对比输出，打印 `NATIVE == WASM: PASS (0 diffs)` |
| **Step 6** | 运行完整自动化测试套件（含异常文件测试 + 可选 Python Oracle 差分） | `moon test --target native` 全绿 + `moon test --target wasm-gc` 全绿；若本机存在 `python3`，自动执行 `oracle_diff.py --check` 打印 `ORACLE DIFF: PASS (0 diffs)` |

### 7.2 无外部工具降级保障

- 评委机器上可能只装了 `moon` 工具链而未装 `msgfmt` 或 Python：
  - **Step 1–6 的核心流程必须只依赖 `moon` 就能 100% 跑通**（`.mo` 夹具与黄金断言已预生成在仓库中，Wasm 演示使用内置嵌入的真实 `.mo` 字节常量）。
  - 若检测到 `python3`（及 `msgfmt`），一键脚本自动追加执行 Python `GNUTranslations` 实时差分校验；未安装时打印清晰提示而不导致主流程失败。

---

## 8. 四周里程碑与 GitHub Issues 级任务拆分

> 赛事要求：**仓库公开、提交连续、可追踪**。以下按 4 个 Milestone 拆为 **20 个独立 GitHub Issues**，建议每完成 1 个 Issue 即提交 1 个清晰 PR / Commit 组（提交信息关联 `Closes #NN`），形成连贯可追溯的工程轨迹。

### Milestone 1（Week 1 / Day 1–7）：Spike、基础设施与 MO 解析基础查询

> **Day 7 硬检查点（Go / Freeze Gate）**：第 7 天结束时，必须实现“纯 MoonBit 解析 GNU `msgfmt` 生成的真实 LE/BE `.mo` 并跑通基础 `gettext` 查询，在 Native 上测试通过”。**若未跑通，立即触发第 9 节冻结规则！**

| Issue | 标题 | 执行方 | 核心交付与完成定义（DoD） |
| :--- | :--- | :---: | :--- |
| **#01** | 初始化仓库、工具链探针与 CI 骨架 | 参赛者 + Codex | 公开仓库建仓（Apache-2.0）、验证 `moon --version` 及 `--target native`/`wasm`/`wasm-gc`、配置 GitHub Actions 自动跑 `moon test` |
| **#02** | `[Spike]` `moonpug` 翻译回调集成验证 | Codex | 完成第 5 节 Q1–Q6 全部实测，产出 `docs/spike-moonpug.md` 并据此将 `SPEC.md` 冻结为 v1.1 |
| **#03** | 搭建夹具生成脚本与首版测试 `.po`/`.mo` | Codex | 编写自编 Apache-2.0 `.po`（含 en/zh/fr/ru/pl、上下文、复数），通过 `scripts/build_fixtures.py` 用 GNU `msgfmt` 生成 LE/BE/no-hash `.mo` 提交入库 |
| **#04** | `[Compliance]` 官方文档翻译资产许可证与来源核查 | 参赛者 + Codex | 核实 `moonbitlang/moonbit-docs` LICENSE 与目标 `.po` 归属；落地 `THIRD_PARTY_NOTICES.md` 并执行 6.3 节两分支之一 |
| **#05** | 实现 `mo/` 字节序读取、文件头与索引表校验 | Codex | 完成 `MoHeader`、`MoError`、LE/BE 魔数识别、Revision `0.0` 门禁、64 位安全偏移与 NUL 终止符校验及单测 |
| **#06** | 实现 `mo/` 严格 UTF-8 校验、排序校验与头元数据解析 | Codex | 完成 `orig_tab` 严格字典序校验、`msgid ""` 元数据解析（含 RFC 822 折行）、`charset=UTF-8` 白名单拒绝非 UTF-8 编码 |
| **#07** | 实现首版 `Catalog::from_bytes` 与基础 `gettext` / `try_gettext`（**Day 7 硬检查点**） | Codex | 二分查找跑通真实 LE/BE `.mo`；明确区分未收录（`None`/回退）与显式空译文（`Some("")`/`""`）；Native 单测全绿 |

### Milestone 2（Week 2 / Day 8–14）：三类查询完整 + 独立复数表达式引擎

| Issue | 标题 | 执行方 | 核心交付与完成定义（DoD） |
| :--- | :--- | :---: | :--- |
| **#08** | 实现 `plural/` 词法分析器（Lexer）与位置诊断 | Codex | 纯状态机字符扫描（零正则），支持 `n`、十进制整数（含溢出检测）、全部 C 运算符、括号与空白；覆盖非法字符单测 |
| **#09** | 实现 `plural/` 递归下降解析器（Parser）与 AST | Codex | 严格对齐 GNU `plural.y` 9 级优先级与三元右结合、`MAX_AST_DEPTH = 64` 深度防护；支持 `Plural-Forms:` 头解析 |
| **#10** | 实现 `plural/` 求值器（Evaluator）与四国规则验证 | Codex | `UInt64` 求值、`&&`/`\|\|`/`?:` 短路、除零与步数上限报错；`en`/`fr`/`ru`/`pl` 全采样点单测通过 |
| **#11** | 补齐 `pgettext` / `ngettext` / `npgettext` 及 `try_*_checked` | Codex | 实现 EOT `0x04` 上下文拼接、NUL `0x00` 复数拆段、`InvalidPluralIndex` / `PluralFormOutOfRange` 严格报错与 GNU 回退逻辑 |
| **#12** | 合成全量损坏/恶意 `.mo` 测试夹具与抗攻击单测 | Codex | `build_fixtures.py` 产出第 4.2 节全部 14 类损坏/恶意夹具；逐一断言精确错误变体，验证零 panic |

### Milestone 3（Week 3 / Day 15–21）：`moonpug` 集成 + 双目标一致 + 双重 Oracle 对照

| Issue | 标题 | 执行方 | 核心交付与完成定义（DoD） |
| :--- | :--- | :---: | :--- |
| **#13** | 实现 `fs/` 平台文件读取适配子包 | Codex | 基于 `moonbitlang/x/fs` 实现 `load_catalog_from_file`，确认不污染核心包零依赖属性与 Wasm 编译 |
| **#14** | 实现 `adapters/moonpug/` 集成适配层与模板单测 | Codex | 按 Spike v1.1 结论对接 `translate` 回调，测试 `{% trans %}`、缺失回退、显式空译文与语言切换 |
| **#15** | 落地 Python `GNUTranslations` 双重 Oracle 差分框架 | Codex | `scripts/oracle_diff.py` 生成黄金 JSON，moonmo 逐条输出并比对，达成 0 差异且接入 CI |
| **#16** | Native 与 Wasm 双目标构建验证与输出一致性比对 | Codex | `moon test --target native` 与 `moon test --target wasm-gc`（及 `wasm`）全绿；双目标运行核心查询输出字节级一致 |

### Milestone 4（Week 4 / Day 22–28）：边界收口、5 分钟验收链与发布

| Issue | 标题 | 执行方 | 核心交付与完成定义（DoD） |
| :--- | :--- | :---: | :--- |
| **#17** | 测试矩阵缺口清零与外部 MO 黑盒验证脚本 | Codex | 逐项勾稽第 6.1 节 7 维矩阵（补齐边界/大文件/多行头/长 Emoji/负计数适配测试）；完成 `scripts/verify_external_mo.py` |
| **#18** | 实现评委 5 分钟演示程序与一键脚本（`.sh` + `.ps1`） | Codex | 完成 `examples/demo/`、`scripts/verify_all.sh` 与 `scripts/verify_all.ps1`，实测无 Python/msgfmt 环境也可跑通主链 |
| **#19** | 编写完整中文/双语 README、API 文档与答辩技术说明 | 参赛者 + Codex | README 含：架构图、安装与快速开始、5 分钟验收指令、测试矩阵结果、与 GNU/Python 对齐说明、许可证与致谢 |
| **#20** | 最终冷启动验收演练与 `v0.1.0` 发布打标 | 参赛者 | 在干净目录按 README 执行一遍 5 分钟验证链；确认提交记录连续、CI 全绿、打 `v0.1.0` tag、核对赛事提交材料 |

---

## 9. 风险登记表与冻结规则

### 9.1 风险登记表

| 风险 ID | 风险描述 | 概率 / 影响 | 预防与应对措施 |
| :--- | :--- | :---: | :--- |
| **R1** | `moonpug` 翻译回调不支持复数/上下文，或仅支持单一目标（Native-only），或与当前 MoonBit 工具链不兼容 | 中 / 高 | **Day 1 执行 Step 0 Spike** 尽早暴露；`adapters/moonpug` 独立隔离不拖累核心库；最坏情况（工具链不兼容）可固定兼容版本或提供最小独立接口适配层并附上游复现报告 |
| **R2** | MoonBit 工具链在 Windows 环境（开发机）与 Linux CI 下对 `wasm` / `wasm-gc` 或 `moonbitlang/x/fs` 行为存在差异 | 中 / 中 | Day 1 即同时配好 GitHub Actions Linux CI 与本地 Windows 验证；核心库严守纯 `Bytes` 零 I/O，不依赖任何 OS 特性 |
| **R3** | GNU `libintl` 与 Python `GNUTranslations` 在极少数边界（如复数越界索引、用 `gettext` 查复数键）行为有细微差异 | 低 / 中 | 在 SPEC 2.3 与 4.1 明确定义双层契约（严格 `try_*_checked` 报错 vs 便捷 API 对齐 Python Oracle），把差异点写进测试与文档而非隐含假设 |
| **R4** | 官方文档 `moonbitlang/moonbit-docs` 散文翻译资产存在版权/再分发限制 | 中 / 高 | 严格执行 Issue #04 核查，绝不盲目 vendoring；默认使用自编 Apache-2.0 夹具 + 外部路径本地验证脚本 |
| **R5** | 参赛者答辩时对 AI 实现的底层细节（MO 二进制布局、复数 parser 优先级、空译文语义）解释不清 | 中 / 高 | 每个 Milestone 合并前参赛者须复核核心代码，并结合第 10 节答辩速查表做 3 分钟口头演练 |

### 9.2 范围冻结规则（Hard Freeze Policy）

1. **Day 7 硬检查点（Milestone 1 门禁）**：
   - **通过条件**：`mo/` 可解析真实 LE & BE `.mo`（通过全部边界/NUL/UTF-8 校验）+ `Catalog::gettext` / `try_gettext` 跑通测试。
   - **若 Day 7 未通过，立即触发冻结**：
     - 立刻砍掉/延后以下所有非必要扩展：`CatalogChain` 多级回退、`DomainSet` 多域管理、外部文档批量脚本、额外语言夹具（保留 `en`/`fr`/`ru`/`pl` 四语）、`js` 目标测试、性能微优化（如 Hash Table）。
     - 全部精力收口到“**MO 解析 + 四类查询 + 独立复数引擎 + 基础 `moonpug` 演示 + Native/Wasm 一致 + 完整单测与 README**”最小必过验收闭环。
2. **Day 14 特性冻结（Feature Freeze）**：
   - 第 14 天后**不再新增任何公共 API 或新特性**，Week 3 专注集成与对照，Week 4 只修 Bug、补测试与打磨文档/一键脚本。
3. **Day 24 代码冻结（Code Freeze）**：
   - 第 24 天后仅允许修复一键验收脚本暴露的缺陷与文档错漏，确保验收前 4 天仓库处于随时可交付状态。

---

## 10. 参赛者答辩速查（如何向评委解释关键技术选择）

1. **为什么核心库只接收 `Bytes`、把文件读取拆到独立适配层？**
   - 因为 MoonBit 的核心卖点是跨目标（Native / Wasm）。Wasm 沙箱没有统一 POSIX 文件系统；核心只接 `Bytes` 才能保证零外部依赖、在 Native 和 Wasm 跑出完全一致的结果，同时方便嵌入二进制资产或网络下发语言包。
2. **为什么不用 MO 里的哈希表而用二分查找？**
   - GNU MO 规范明确允许文件不含哈希表（`msgfmt --no-hash`，`hash_size == 0`），且 Original Table 规范强制按键字典序排列。二分查找 $O(\log N)$ 在纯 MoonBit 切片上零额外内存、代码简洁可证、对带或不带哈希表的 MO 全兼容，且加载期校验有序性还能拦截损坏文件。
3. **为什么不直接用正则或字符串替换来算 `Plural-Forms`，而要手写 Lexer + Parser + AST？**
   - `Plural-Forms` 是带 9 级优先级、右结合嵌套三元 `?:` 和逻辑短路的 C 表达式子集（如俄语/波兰语公式）。正则拼凑既无法正确处理嵌套括号与短路（`d != 0 && n % d == 0`），也无法防御恶意深嵌套或除零攻击。独立三段式前端（Lexer → Parser → AST Evaluator）用 MoonBit 的 ADT + 穷尽模式匹配实现最自然、最安全、最易单测。
4. **为什么“显式空译文”“未收录条目”“原文回退”不能混为一谈？**
   - 在 GNU gettext 中，`.po` 里未翻译的 `msgstr ""` 会被 `msgfmt` 剔除，运行时表现为“未收录”，应返回 `None` 或触发原文回退；但如果 `.mo` 里显式收录了一条长度为 0 的译文，那是“刻意译为空串”的命中结果，必须返回 `Some("")` 而不回退。拆出 `try_*`（返回 `String?`）和便捷回退方法，同时满足底层精度（如 `moonpug` 按 `None` 决定回退）和上层易用性。
5. **为什么只支持 Revision 0.0 与 UTF-8，且对损坏输入设这么细的错误分类？**
   - Revision `0.1`/`1.1` 引入的是 C 语言的 `sysdep` 宏段（如 `<PRIu64>`），对 MoonBit 运行时无意义且容易被误解析；非 UTF-8 编码若静默按字节解码会产生乱码。首版收紧边界、明确拒绝不支持的版本和字符集，并对越界、缺 NUL、乱序、除零、复数越界全部给强类型 `suberror`，保证面对恶意二进制零 panic。
6. **怎么证明实现真的对齐 GNU gettext，而不是自己写测试自圆其说？**
   - 采用双重外部 Oracle：测试二进制由真正的 GNU `msgfmt`（大端/小端/无哈希）编译，查询结果逐条与 Python 标准库 `gettext.GNUTranslations` 差分比对；同时覆盖英语、法语（`n=0` 为单数）、俄语与波兰语（`n=21` 形态不同）四套典型复数规则，并在 Native 与 Wasm 上验证输出字节级一致。
