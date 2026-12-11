# 增量设计决策记录（ADR）

范围：仅记录本轮提升区间 `aa0351c876deb827486aebed5b0618fcb5407469..a50d54d2f12744506c36ecf34d0929d7db656e03` 内真实发生的工程取舍。每条按「背景 / 决策 / 备选与被否决假设 / 实证与局限」四段固定，不收录未发生的实验。历史赛季成果（如 382,720 变异、三份 Fork、opt1 计时）属于起点已有，只在需要对照时引用。

数据主张的受测 SHA、数据文件与适用边界集中登记在 [证据索引](evidence-index.md)「数据主张绑定」一节；本文只引用，不另造数字。

---

## ADR-001 显式空译文与缺失键的运行时契约

### 背景

GNU `msgfmt` 会剔除未翻译项，因此「键不存在」与「键存在但译文为空」在 `.mo` 里是两种不同编码。两者若在 API 层合并，界面会把作者有意留空的文字重新显示为源文。`SPEC.md:155–160` 的三种语义表已把它们分开。

### 决策

`Catalog::try_gettext`（`catalog.mbt:189`）保留零长度译文为命中，返回 `Some("")`；键缺失返回 `None`；便捷层 `Catalog::gettext`（`catalog.mbt:205`）只在 `None` 时用 `unwrap_or(msgid)` 回退。`pgettext` 回退时不含 `msgctxt\x04` 前缀。上下文与复数槽的空值按同一规则保留。

### 备选与被否决假设

- 把空串当未命中、在 `gettext` 层统一回退：与 GNU `libintl`（`resultlen = len + 1`）和 Python `GNUTranslations` 的实测行为不符，且会销毁显式空白，否决。
- 只在 `try_*` 层区分、`gettext` 也返回空串而不回退：会让缺失键返回 `None` 后变成空串，破坏回退语义，否决。

### 实证与局限

- 属性用例 `property_lookup_test.mbt:1840`（T1A P15）在候选工作树实测 `executed=426`，1 项通过；
- `moon run --target wasm-gc examples/demo` 打印 `Untranslated -> None -> Untranslated` 与 `blank -> Some("") -> ""`；
- 局限：契约只覆盖四目标 Oracle 与属性用例，不约束业务层如何渲染空串；T1A 新增的是 `mo/property_gen_wbtest.mbt` 与 `property_lookup_test.mbt` 的 P15 等性质断言；`examples/demo` 在起点 `aa0351c` 已存在（用 `git rev-parse <commit>:examples/demo/main.mbt` 逐一比对四个提交，blob 相同），本轮只作实演复核；运行时语义在起点即已存在。

---

## ADR-002 普通查询命中复数键：采用 Python `plural(1)` 选槽而非 GNU 第 0 槽

### 背景

同一个 `apple\0apples` 条目，GNU `libintl` 的普通查询返回 `msgstr[0]`，Python `GNUTranslations` 返回 `msgstr[plural(1)]`。对标准语言两者相同（`plural(1)==0`），对自定义公式可能不同。`SPEC.md:162` 明确本项目选择 Python Oracle。

### 决策

装载期在 `Catalog::from_bytes`（`catalog.mbt:85`）用 `rule.eval_index(1)`（`catalog.mbt:96`）预选并缓存普通查询要用的译文槽，求值失败或槽缺失时回落槽 0（`catalog.mbt:104` 的 `Forms(forms, forms.get(singular_index).unwrap_or(forms[0]))`）；查询期只读缓存（`catalog.mbt:189`），不再求值。

### 备选与被否决假设

- 查询期每次求值：把解释器放进热路径，成本与失败路径都不可控，否决；
- 对齐 GNU 第 0 槽：会与本项目的 Python Oracle 判定冲突，并在预登记差异里制造假阴性，否决；
- 一律映射槽 0：等价于放弃 Python 对齐，否决。

### 实证与局限

- 属性用例 `property_plural_lookup_test.mbt:648`（T1B B3）覆盖有效索引与回落；
- 预登记差异 B1 在 `scripts/gnu_consumer_probe.py:975` 起的 case 表，三消费者演示（GNU / Python / moonmo 读同一份 MO）实测输出 `GNU APPLE_ZERO Python APPLE_ONE moonmo APPLE_ONE`；
- 局限：这是**有意**的跨实现差异，登记为 B1，不能表述为「与 GNU 一致」；只有 `plural(1)==0` 的语言两者才重合。

---

## ADR-003 包边界：根包只装运行时、测试与文档

### 背景

仓库是单仓多模块：根运行时、`mo/`、`plural/`、`fs/`、`adapters/moonpug/`、`bench/`、`interop/`、`examples/`、`spikes/` 与脚本、夹具共存。发布包若照单全收，会把第三方翻译夹具、基准脚本与外部对拍代码带进注册表。

### 决策

用 `.moonignore` 的白名单式 `!` 规则，仅放行根运行时、`mo/`、`plural/`、根级测试、`docs/`（`perf-round7*.md` 除外）与根清单/许可证文档。判据一律以候选工作树上的 `moon package --list` 实际文件行为准，剔除末尾 `Package to …zip` 行后计数。

### 备选与被否决假设

- 打包含全部源码：会把第三方夹具与基准带入发布物，合规与体积都不可接受，否决；
- 拆成多个仓库：验证语料与运行时分离后难以保证同一提交的端到端门禁，否决。

### 实证与局限

- T10 在 `a50d54d` 实测 51 个文件（根 16、`docs/` 14、`mo/` 9、`plural/` 12），28 条增量中 15 入包、13 不入包；台账见仓外 `T10/compliance_ledger.md`；
- 局限：**包大小不是固定验收值**。T11 候选新增 `docs/DESIGN_DECISIONS.md`，包计数须在候选上重跑；任何文档不得把 51 写成 T11 的固定值。

---

## ADR-004 增量合规：六类台账与「两组翻译资产分开判定」

### 背景

本轮新增第三方翻译资产与外部工具的使用，但它们的许可性质不同：`moonbitlang/moonbit-docs` 的中文 introduction PO 无法证明整份翻译的再分发权，而 Sphinx / Spyder / Django 的 7 份 `.mo` 有明确 BSD/MIT 许可。把两者合并判定，任一侧都会失真。

### 决策

按六类分层建台账（根包、自有源码/夹具、仓外翻译、模块依赖、外部工具、对照库）。组 A 维持「整份再分发权证不足、原件不入仓不入包」；组 B 逐份登记来源发行件、许可、字节数与 SHA-256，仍只在仓外使用，仓内只留脱敏 `SUMMARY.json`。依赖许可只引用**实有**文件（moonpug 的 `LICENSE`、moongettext zip 内的 `LICENSE`；`moonbitlang/x` 无顶层 LICENSE，故只引其 `moon.mod` 声明与源码 Apache 头）。GNU 工具与 `libintl-8.dll` 只作外部黑盒调用，零源码/头文件入库。

### 备选与被否决假设

- 两组统一按「不可再分发」处理：把有 BSD/MIT 许可的 7 份 MO 一并降级，事实错误，否决；
- 以 `grep` 关键词扫描代替逐项核查：只能提供线索，不能证明依赖链，否决；
- 把 Python / Node / 运行库统称 GPL：误判许可，否决。

### 实证与局限

- 交付文档 `THIRD_PARTY_NOTICES.md` 与仓外 `T10/compliance_ledger.md`；`python -B bench/audit.py` 退出 0、`failures=[]`；
- 局限：7 份 MO 未重新下载复核哈希（沿用仓库内 `MANIFEST.json`）；Mooncakes 上架事实按任务单给定信息记录，未联网复核。

---

## ADR-005 性能口径：机制机会估计，轴 2 维持 `PENDING`

### 背景

T5 在单机上用隔离 AB/BA 对照分离出「查询前整串 ASCII 分类」这一机制，但采样无法归因到 20 ns 级操作，且被测窗口有外部游戏负载。整条查询路径的可回收收益不能由此直接得出。

### 决策

报告配对中位 `scan − flag = 5.546632 ns/op`（10/10 同向）；相对首次基线 22.497964 / 确认基线 23.304284 ns/op，给出 **24.65% / 23.80% 的机制机会估计**，不称上界、不称已实现收益。轴 2 保持 `PENDING`，前置三项：静默主机 W2/W4 复测、字符串域与未配对 UTF-16 代理项契约、3% 护栏判据预登记。三者未闭合前不签发技术触发。

### 备选与被否决假设

- 直接宣称「可回收 24.65%」：副本 arm 可能被 C 编译器内联，且对照不含二分查找与装载成本，证据不支持，否决；
- 用 WPR 采样占比归因：release 二进制无符号、分母过小，`xperf -a stats` 也非合法 action，否决；
- 沿用首轮 23.08% 作为本轮结论：首轮数字只作对照保留，否决。

### 实证与局限

- `bench/current_profile/native_lookup_profile.md` §§2、5–8；仓外 `T5FIX/03_microbench_summary.json`、`T5FIX2` 复用的同一批计时；
- 局限：仅 native / simple / query_plain、单主机；负载对三条路径的影响不同，比值未证明对负载不变；字符串域与代理项行为只有源码与生成 C 的推论。

---

## ADR-006 对外采用与诚信层级：三条邀约 + 一条分享，`T9-B` 未触发

### 背景

赛季对外记录里有三份作者 Fork 的采用邀约和一条互操作矩阵分享。作者自建样板、本地 ZIP 与自述都容易被误当成第三方采用或上游接受。

### 决策

按五类诚信层级物理分区：官方示例、官方仓外独立消费者、作者 Fork 与已发出邀约、第三方独立复跑回执、上游接受或采用。矩阵分享单列为「分享评论」，不计入邀约数；三条邀约按 2026-12-11 23:26（北京时间）快照记为 OPEN、0 评论、无维护者回复；第 4、5 类本轮均记为「无」。据此登记 `T9-B = NOT_TRIGGERED`。

### 备选与被否决假设

- 把矩阵分享计入采用邀约：数量虚增，否决；
- 以作者自建样板或本地 ZIP 抵扣第三方复跑：违反诚信层级，否决；
- 把普通回复（若有）当作第三方复跑：回复不等于复验，否决。

### 实证与局限

- `docs/evidence-index.md` §§8.1–8.5 与仓外 `T9/issue_*.json` 快照；
- 局限：快照有时点，上游后续可能变化；本轮只做只读快照，未做代码级「新适配点」审查。

---

**未触发项**：T6 触发门槛未命中、T7 可选未启动；`T9-B = NOT_TRIGGERED` 见 ADR-006。本文不为未启动项立实验章节。
