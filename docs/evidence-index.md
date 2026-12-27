# moonmo 评审证据索引

根模块 `LP-XXX/moonmo` 源码版本为 `0.1.3`。核对[注册表版本](https://mooncakes.io/api/v0/manifest/LP-XXX/moonmo)和 [main 分支 CI](https://github.com/LP-XXX/moonmo/actions/workflows/ci.yml?query=branch%3Amain) 时，请按提交 SHA 查看对应运行的 `moonc` 版本与四目标测试结果。 [安装与演示](../README.md)

## 2026-12 历史记录

以下结果按当时版本归档，测试数、工具链和发布状态均对应所列提交。

2026 年 12 月 3 日北京时间快照。后续维护者回复、复验和归档补证按实际日期增补。[申报事实核对包](https://github.com/LP-XXX/moonmo/blob/93554fdd0e908d71b395b144a73e55a681011305/DECLARATION-FACTS.md)

## 被测版本与编译、回归结果

| 要核对的结论 | 固定版本与核对位置 |
| --- | --- |
| 轮 6 参赛 CODE_SHA | `0056b627e4c9828c79dff291a16f2212df0377cf`。[提交](https://github.com/LP-XXX/moonmo/commit/0056b627e4c9828c79dff291a16f2212df0377cf) · [同 SHA 本地验收](https://github.com/LP-XXX/moonmo/blob/0056b627e4c9828c79dff291a16f2212df0377cf/docs/polish6-js.md) |
| 轮 6 四目标各 107/107 | native、wasm、wasm-gc、JS 按报告各 107/107。Node.js 24 与 native 的 Oracle 输出各 17,646 行，逐字节一致；其中 17,612 行为 Python 对照、34 行为 SPEC 策略检查。[轮 6 JS 验收](https://github.com/LP-XXX/moonmo/blob/0056b627e4c9828c79dff291a16f2212df0377cf/docs/polish6-js.md) |
| 轮 6 互操作及真实上游回归 | 互操作 6/6 格、190/190。Sphinx、Spyder、Django 的七份 MO 共 76 条查询，native、wasm、wasm-gc 各零差异。[轮 6 汇总与 CODE_SHA](https://github.com/LP-XXX/moonmo/blob/94b209ae0149bab159f1370c20475fe4b6278a1a/docs/polish6-baseline.md) · [互操作矩阵](https://github.com/LP-XXX/moonmo/blob/94b209ae0149bab159f1370c20475fe4b6278a1a/interop/README.md) · [上游摘要](https://github.com/LP-XXX/moonmo/blob/94b209ae0149bab159f1370c20475fe4b6278a1a/interop/upstream/SUMMARY.json) |
| 发布及 Q4 最后全绿基线 | `94b209ae0149bab159f1370c20475fe4b6278a1a`。[提交](https://github.com/LP-XXX/moonmo/commit/94b209ae0149bab159f1370c20475fe4b6278a1a) · [根模块清单](https://github.com/LP-XXX/moonmo/blob/94b209ae0149bab159f1370c20475fe4b6278a1a/moon.mod) |
| 轮 7 Q3 正式报告 | `25a39d09d860c3099fd4150985be9e52f1aec2c3`。正式采集驱动为 `170214dbae0abf600b04350c356b8171c1b7a2cc`，两库版本见报告首段，驱动版本见采集记录。[报告版本](https://github.com/LP-XXX/moonmo/blob/25a39d09d860c3099fd4150985be9e52f1aec2c3/docs/perf-round7.md) · [采集驱动提交](https://github.com/LP-XXX/moonmo/commit/170214dbae0abf600b04350c356b8171c1b7a2cc) |

工作流 `MoonBit tests` 的实际 `head_sha` 与结果由 GitHub Actions 查询。轮 6 CODE_SHA 对应的独立 run 待核，该提交的验收见本地记录。登记的三个 run 均无可下载 Actions 附件，基准原始数据直接保存在 Git 固定版本中。[工作流定义](https://github.com/LP-XXX/moonmo/blob/94b209ae0149bab159f1370c20475fe4b6278a1a/.github/workflows/ci.yml)

| run 与结果 | 实际 `head_sha` | 成功 job |
| --- | --- | --- |
| [47070421110](https://github.com/LP-XXX/moonmo/actions/runs/47070421110) `success` | `94b209ae0149bab159f1370c20475fe4b6278a1a` | [native](https://github.com/LP-XXX/moonmo/actions/runs/47070421110/job/144128103714) · [wasm](https://github.com/LP-XXX/moonmo/actions/runs/47070421110/job/144128103460) · [wasm-gc](https://github.com/LP-XXX/moonmo/actions/runs/47070421110/job/144128102956) · [JS](https://github.com/LP-XXX/moonmo/actions/runs/47070421110/job/144128103665) |
| [47090152970](https://github.com/LP-XXX/moonmo/actions/runs/47090152970) `success` | `25a39d09d860c3099fd4150985be9e52f1aec2c3` | [native](https://github.com/LP-XXX/moonmo/actions/runs/47090152970/job/144196645594) · [wasm](https://github.com/LP-XXX/moonmo/actions/runs/47090152970/job/144196645034) · [wasm-gc](https://github.com/LP-XXX/moonmo/actions/runs/47090152970/job/144196645540) · [JS](https://github.com/LP-XXX/moonmo/actions/runs/47090152970/job/144196645644) |
| [47095218640](https://github.com/LP-XXX/moonmo/actions/runs/47095218640) `success` | `baea16538fe1e1c328112319d1592813eb6369db` | [native](https://github.com/LP-XXX/moonmo/actions/runs/47095218640/job/144214252247) · [wasm](https://github.com/LP-XXX/moonmo/actions/runs/47095218640/job/144214252273) · [wasm-gc](https://github.com/LP-XXX/moonmo/actions/runs/47095218640/job/144214252220) · [JS](https://github.com/LP-XXX/moonmo/actions/runs/47095218640/job/144214251689) |

## 轮 7 Q3 正式计时、模型与页面结论

| 要核对的结论 | 核对位置 |
| --- | --- |
| 正式配对 12/12 格，240 次独立进程启动尝试，0 次失败 | 每格 10/10 对，6 类负载 × 2 后端。原始行用 `backend`、`scenario`、`lib`、`pair_id`、`order` 定位。另有交叉点过程记录。[正式矩阵](https://github.com/LP-XXX/moonmo/blob/25a39d09d860c3099fd4150985be9e52f1aec2c3/docs/perf-round7.md#正式配对结果) · [正式原始记录](https://github.com/LP-XXX/moonmo/blob/25a39d09d860c3099fd4150985be9e52f1aec2c3/bench/results/raw.jsonl) · [采集记录与原始数据摘要](https://github.com/LP-XXX/moonmo/blob/25a39d09d860c3099fd4150985be9e52f1aec2c3/bench/results/collection.json) |
| 两个后端的复数、普通、整页比较 | 报告 `正/零/负` 列记录各格 10 对中的配对数。热查询和页面的差值用 Yan 减 moonmo。native、wasm-gc 各自均为两种复数查询各 10/0/0（moonmo 稳定较快），普通查询 0/0/10（Yan 稳定较快），整页热渲染 7/0/3（未达 9/10 同向判定门槛）。页面为自建适配页，上游发布包缺少完整示例。[场景判定与页面口径](https://github.com/LP-XXX/moonmo/blob/25a39d09d860c3099fd4150985be9e52f1aec2c3/docs/perf-round7.md#正式配对结果) · [四路页面与轨迹](https://github.com/LP-XXX/moonmo/blob/25a39d09d860c3099fd4150985be9e52f1aec2c3/bench/evidence/page-final/page.json) |
| native 普通热查询反向交叉约 161 次查询（模型估计，实测未确认） | 同一简单目录的加载差 `−0.010750 ms` 和普通热查询差 `−66.890 ns/次` 方向相反。一次加载加 80 次查询时 moonmo 较低的配对为 8/10，加 322 次时 Yan 较低的配对为 10/10。短侧没有达到稳定门槛。[模型计算位置](https://github.com/LP-XXX/moonmo/blob/25a39d09d860c3099fd4150985be9e52f1aec2c3/docs/perf-round7.md#成本解释) · [交叉点原始记录](https://github.com/LP-XXX/moonmo/blob/25a39d09d860c3099fd4150985be9e52f1aec2c3/bench/results/crossings.jsonl) |
| 正式表可重算 | 在固定检出执行下方第二条 Python 命令，对照正式矩阵、吞吐、首查、交叉点、页面五张表。[重算实现](https://github.com/LP-XXX/moonmo/blob/5cc4ee9972b1d56fd8be790ecd778b4fd0e6b060/bench/verify_round7.py) |

## 发布与空目录消费记录

在 Mooncakes 的版本页核对 `LP-XXX/moonmo` 和 `0.1.0`。[Mooncakes 0.1.0](https://mooncakes.io/docs/LP-XXX/moonmo@0.1.0)

12 月 3 日从空目录初始化独立项目 `consume-moonmo`，使用 `moon add LP-XXX/moonmo@0.1.0`。首次包下载遇到 TLS 握手错误，重试解析并下载了 0.1.0。为 `cmd/main/moon.pkg` 补上对 `LP-XXX/moonmo` 的包导入后，`moon run cmd/main` 退出码 0。最终本地回执 `consume-test3.log` 的有效输出如下。本轮用新的空目录复查，与以下输出一致，`moon add` 使用了本机缓存。[确认模块与版本用的根清单](https://github.com/LP-XXX/moonmo/blob/94b209ae0149bab159f1370c20475fe4b6278a1a/moon.mod) · [同版本输入 `en_le.mo`](https://github.com/LP-XXX/moonmo/blob/94b209ae0149bab159f1370c20475fe4b6278a1a/fixtures/mo/en_le.mo)

```text
Lantern ready 🏮
lantern
lanterns
Untranslated
MOON_CONSUME_EXIT=0
```

复查时，在空目录运行 `moon new consume-moonmo`，进入新项目并运行 `moon add LP-XXX/moonmo@0.1.0`。将上面的 MO 放到项目根目录，运行 `moon tool embed --binary -i en_le.mo -o cmd/main/en_le.mbt --name en_le`。在 `cmd/main/moon.pkg` 声明 `import { "LP-XXX/moonmo", }` 和 `pkgtype(kind: "executable")`。将以下入口写入 `cmd/main/main.mbt` 后执行 `moon run cmd/main`。

```moonbit
fn main {
  let catalog = try! @moonmo.Catalog::from_bytes(en_le)
  println(catalog.gettext("Ready"))
  println(catalog.ngettext("lamp", "lamps", 1))
  println(catalog.ngettext("lamp", "lamps", 2))
  println(catalog.gettext("Untranslated"))
}
```

## 轮 8 对外记录

本次只读复核时点：**2026-12-11 23:26（北京时间，UTC+08:00）**，原始查询记录保存在 `moonmo-evidence/T9/`。页首 `2026-12-03` 仍是历史测试与性能记录的日期；本节的时点只覆盖下面列出的外部记录。

### 8.1 第 3 类：作者公开 Fork 原型与已发出的采用邀约

| 对象与仓外验证 | 固定 fork 对比与三条命令 | 本次只读复核的对外记录 |
| --- | --- | --- |
| MoPress Book 搜索按钮。核对中英文 tooltip、可访问名称和对话框标题 | [556917f…493f749](https://github.com/LP-XXX/mopress/compare/556917f18a9de972cf54ab92c7cacd63a0c91d19...493f749b692092137e5a96e0edbb28b0096924d8) · [三条命令与输出](https://github.com/LP-XXX/mopress/blob/13448322d6d6321c7b5774d23bb5d6019cd93e52/ROUND8-REPRO.md) | 已发出邀约，12 月 3 日 19:55:21 首次核对为 OPEN、0 条评论；**2026-12-11 23:26（北京时间）复核：仍 OPEN、0 条评论、无维护者回复**，`updatedAt` 仍为 `2026-12-03T11:13:49Z`，与创建时间相同。[biyuehu/mopress #3](https://github.com/biyuehu/mopress/issues/3) |
| HexEditor 原生 CLI 搜索摘要。核对中英文单复数、命中偏移和零命中行为。迁移新增 51 行、删除 1 行（排除生成目录） | [981e211…0dd4b28](https://github.com/LP-XXX/moonbit-HexEditor/compare/981e211da63a58c837da803c9e3a4e66b9ef4ab3...0dd4b280e85028792225650384027ba245def7fd) · [三条命令与输出](https://github.com/LP-XXX/moonbit-HexEditor/blob/0e84eb46b86f185887bbc246a180afe39f91b785/ROUND8-REPRO.md) | 已发出邀约，12 月 3 日 19:55:21 首次核对为 OPEN、0 条评论；**2026-12-11 23:26（北京时间）复核：仍 OPEN、0 条评论、无维护者回复**，`updatedAt` 仍为 `2026-12-03T11:13:51Z`，与创建时间相同。[R00TK17/moonbit-HexEditor #2](https://github.com/R00TK17/moonbit-HexEditor/issues/2) |
| tokencalc-mbt CLI。核对可选中文帮助标题和缺参提示，正常计数输出逐字节一致 | [6e6da55…dd29d59](https://github.com/LP-XXX/tokencalc-mbt/compare/6e6da55d03be2b5be67465658113c5ee66d89dd7...dd29d592fc7132733958435aa7c67ec339cdc5e8) · [三条命令与输出](https://github.com/LP-XXX/tokencalc-mbt/blob/6e231b5c8e90d977114305f26a56fa5038ee854a/ROUND8-REPRO.md) | 已发出邀约，12 月 3 日 19:55:21 首次核对为 OPEN、0 条评论；**2026-12-11 23:26（北京时间）复核：仍 OPEN、0 条评论、无维护者回复**，`updatedAt` 仍为 `2026-12-03T11:19:50Z`，与创建时间相同。[xy200303/tokencalc-mbt #1](https://github.com/xy200303/tokencalc-mbt/issues/1) |

### 8.2 互操作矩阵分享评论（不计入外部采用邀约数）

`YanFangNie/moongettext#2`（Roadmap: expand the GNU gettext interoperability matrix）是互操作矩阵的分享评论，不是采用邀约，**不计入**上面三条外部邀约数。**2026-12-11 23:26（北京时间）复核**：Issue 仍 OPEN，共 **1 条评论**，作者为 `LP-XXX` 本人（2026-12-03T11:14:19Z，`viewerDidAuthor` 为 true），无维护者回复；`updatedAt` 即该评论时间。[Issue #2 评论永久链接](https://github.com/YanFangNie/moongettext/issues/2#issuecomment-7376408526) · [所分享的固定矩阵](https://github.com/LP-XXX/moonmo/tree/94b209ae0149bab159f1370c20475fe4b6278a1a/interop)

### 8.3 第 3 类：MoPress Book 仓外样板与非公开 ZIP 边界

**MoPress Book 仓外样板（B 计划），仓外集成验证、尚未获上游合并。** 冷缓存复验在同一上游版本上分别构建原版和迁移版。两份英文 HTML 逐字节一致，中文 HTML 仅搜索按钮的 `title` 与 `aria-label` 改为「站内搜索」。四张无头浏览器截图均实际打开搜索弹窗。原邀约的附加 native 全量测试在 LF 检出下为 365/365，原版与迁移版在 CRLF 检出下均有相同的两项模板测试失败。[原邀约的 fork 复现](https://github.com/LP-XXX/mopress/blob/13448322d6d6321c7b5774d23bb5d6019cd93e52/ROUND8-REPRO.md)

冷复验 ZIP `mopress-book-sample.zip` 保存在本地，复验脚本、截图和构建日志随包附带，12 项 SHA-256 校验通过。ZIP 的 SHA-256 为 `d8499a76561728d591583fd9f96e60a29e43608567c05e4115b0483bcf6477fc`，公开下载入口待补。

**LF/CRLF 说明。** 上面的 365/365 与「改前改后各 2 项失败」是 2026-12-03 的记录：附加 native 全量测试在 LF 检出下 365/365；在 CRLF 检出下，原版与迁移版出现相同的两项模板测试失败，改前改后一致，属检出换行差异而非迁移引入。本次只补说明，未重跑该附加测试；本轮门禁结果见 8.4 节与结果报告。

### 8.4 五类诚信层级（物理分区，互不代签）

| 层级 | 含义 | 本次核查时点的实际状态 |
| --- | --- | --- |
| 1. 官方示例（T4） | 仓内 `examples/` 与 Oracle 对照 | 既有官方示例证据，本轮未改动、未重跑 |
| 2. 官方仓外独立消费者（T8） | `examples/consumer_check` 与 `scripts/verify_consumer.py` | 本轮 G6 实跑 `verify_consumer.py` 通过（摘要留存 `moonmo-evidence/T9/`） |
| 3. 作者公开 Fork 原型与已发出邀约 | 8.1 节的三条邀约与 8.3 节的仓外样板 | 3 条邀约均 OPEN、0 条评论、无维护者回复；样板与 ZIP 为作者自建、未获上游合并 |
| 4. 第三方独立复跑回执 | 外部第三方按三条命令复跑并给出回执 | **无**：本轮 0 条外部评论、0 份第三方回执 |
| 5. 上游接受或实际采用 | 上游合并、采纳或发布 | **无**：0 个合并或采纳记录 |

第 3 类不得代签第 4、5 类：作者自建的 Fork、仓外样板与本地 ZIP 都不等于第三方复跑或上游采用；本轮也没有第 4、5 类证据。

### 8.5 `T9-B` 登记

`T9-B = NOT_TRIGGERED`（依据 2026-12-11 23:26 北京时间只读核查）：三条既有邀约均仍 OPEN、0 条评论、无维护者回复，`updatedAt` 与创建时间相同；三个上游仓库默认分支的当前最新提交分别就是三份 Fork 的基线提交（见 8.1 表内 compare 链接的左侧 SHA），上游自 Fork 以来没有新提交，未出现需要新适配点的上游变更；互操作矩阵分享只有作者本人评论，属第 3 类对外分享，不构成上游接受或第三方复跑。因此未收到上游实质技术回复，也未发现三份既有 Fork 尚未覆盖的新适配点。本单只更新快照，未开启 `T9-B` 支线；若后续出现触发事实，交规划者另行立单。

## 轮 7 Q4 干净克隆复验

固定起点 `5cc4ee9972b1d56fd8be790ecd778b4fd0e6b060`。本次通过本地仓库建立独立干净克隆。下面命令用公开仓库取得同一提交。环境为 Windows 11 x64、Git for Windows、Python 3.10+、Moon 和 moonrun 0.1.20261126、可用的 native C 工具链与 Windows SDK，依赖可从注册表取得或使用本机缓存。实测用 Python 3.13.5、GCC 15.2.0、已有 Moon 全局缓存，回归另用 Node.js 24.15.0。[固定复验入口](https://github.com/LP-XXX/moonmo/blob/5cc4ee9972b1d56fd8be790ecd778b4fd0e6b060/bench/README.md) · [档位覆盖清单](https://github.com/LP-XXX/moonmo/blob/5cc4ee9972b1d56fd8be790ecd778b4fd0e6b060/bench/results/profile.json)

```sh
git clone https://github.com/LP-XXX/moonmo.git moonmo-q4
cd moonmo-q4
git checkout --detach 5cc4ee9972b1d56fd8be790ecd778b4fd0e6b060
git rev-parse HEAD
```

从首条 Python 命令启动计至第四条退出。克隆和版本登记在计时前，回归及发布校验在计时后。

```sh
python bench/verify_round7.py check-inputs
python bench/verify_round7.py summarize --raw bench/results/raw.jsonl --check-report docs/perf-round7.md
python bench/verify_round7.py verify-page --backends native,wasm-gc
python bench/verify_round7.py rerun --profile 10min --backends native,wasm-gc
```

预期四条命令均退出 0，冻结输入通过，正式表重算偏差为 0，四份 UTF-8 页面通过字节与摘要核对，`rerun` 汇总显示 `completed_cells` 为 12、`pairs_per_cell` 为 10。新的计时样本保存在 `bench/_build/perf7-verification`，方向和幅度随重新采样变化。[原始页面清单](https://github.com/LP-XXX/moonmo/blob/5cc4ee9972b1d56fd8be790ecd778b4fd0e6b060/bench/evidence/page-final/page.json)

**Q4 封账为「阻断」。** 12 月 3 日 19:00:57 至 19:07:21，公开路径耗时 384.390 秒（6 分 24.390 秒），满足 600 秒的计时阈值，完成 12/12 格、每格 10/10 对。主要耗时为 `rerun` 344.981 秒和 `verify-page` 38.626 秒。正式报告重算偏差 0，独立核对 192 个数值字段冲突 0，四份页面全文 SHA-256 与正式记录一致。native、wasm、wasm-gc 各 107/107，JS 五个公共包 78/78，四目标 Oracle 差异 0。[Q4 当次记录 `baea16538fe1e1c328112319d1592813eb6369db`](https://github.com/LP-XXX/moonmo/blob/baea16538fe1e1c328112319d1592813eb6369db/docs/perf-round7-q4.md)

首个失败门槛是 `moon publish --dry-run`。本地和解包检查通过，注册中心因 `0.1.0` 已存在返回 HTTP 409，Windows 退出码 4294967295。十分钟验收整体未通过，Q3 正式重算数字与回归结果保持有效。最后全绿基线为 `94b209a`。公开报告保存计时表、重算和 dry-run 错误摘要。Q4 新采样的原始文件与完整执行日志尚待公开归档，Q3 正式原始记录已入库。[失败门槛与当次日志摘要](https://github.com/LP-XXX/moonmo/blob/baea16538fe1e1c328112319d1592813eb6369db/docs/perf-round7-q4.md#重算页面与回归)

## T11 净增量对照（`aa0351c..a50d54d`）

### 三列对照：起点已有 / 本轮新增

| 赛季已交付成果 | 审查起点 `aa0351c876deb827486aebed5b0618fcb5407469` 状态 | 本轮逐项净新增 |
| --- | --- | --- |
| 显式空译文与缺失键的运行时契约（`SPEC.md:155–160`；`catalog.mbt` 的 `try_gettext`/`gettext`） | 起点已实现该契约（`git show aa0351c:catalog.mbt` 可见同名函数）；`examples/demo/main.mbt` 在起点、`a43bd48`、`a50d54d` 的 blob 相同（用 `git rev-parse <commit>:examples/demo/main.mbt` 逐一复算），demo 也已在起点 | T1A `a43bd48`：新增 `mo/property_gen_wbtest.mbt` 与 `property_lookup_test.mbt`（P15 等确定性性质测试，`property_lookup_test.mbt:1840`，实测 `executed=426`）；`examples/demo` 只在本轮作实演复核，**不是** T1A 净增量；不改运行时语义 |
| 普通查复数键的选槽策略（装载期 `eval_index(1)` 预选、越界回落槽 0） | 起点已有该策略与缓存 | T1B `866b60a`：新增性质用例 `property_plural_lookup_test.mbt:648`；T2A `f128b76`：GNU 边界实证与预登记差异 B1（`scripts/gnu_consumer_probe.py:975`） |
| 四目标一致性与跨树等价 | 起点 `catalog.mbt` 与候选的差异只是 `compare_key_ascii` 返回类型写法（不含语义变化） | 无新增语义；本轮以 G3/G5 复核并记录 |
| 历史性能与变异成果（382,720 变异、opt1 计时、轮 6/7 的 107/107 与 190/190） | 起点已有，属赛季历史 | 不计入本轮；仅复算与引用（见「数据主张绑定」） |
| 三份作者 Fork 与采用邀约、矩阵分享 | 起点已有 Fork 与 Issue | T9 `2ff7a57`：2026-12-11 23:26（北京时间）只读复核、五类诚信层级物理分区、`T9-B = NOT_TRIGGERED`；`dce9c39` 为修正项——只改 T5 画像里被截断的电源 GUID 一行 |
| 根包边界与依赖合规 | 起点无 T10 台账 | T10 `a50d54d`：六类合规台账、`THIRD_PARTY_NOTICES.md` 分项、`CHANGELOG.md` 校准；在 `a50d54d` 实测根包 51 文件（16/14/9/12） |
| 仓外消费者与 GNU 黑盒对拍 | 起点无 | T8 `54a17db`、`606e508`、`d0a9da9`：独立消费者检查；T2B `c0da7fa`、`01363d4`：GNU 差分 smoke 与 CI 门禁 |
| 互操作基线 | `4f66c0f` 为恢复项（恢复互操作基线并修复变更日志断链） | 计入本轮路径数，但性质是恢复，不计作新技术成果 |

### 数据主张绑定（每组数据只此一处定义）

| 主张 | 轮次 | 仓内数据文件 | 受测/报告 SHA（角色） | 适用边界 |
| --- | --- | --- | --- | --- |
| 隔离 AB/BA：`scan − flag` 配对中位 5.546632 ns/op，10/10 同向；占 22.497964 / 23.304284 ns/op 的 24.65% / 23.80% | T5（T5FIX 冻结计时） | `bench/current_profile/native_lookup_profile.md` §§2、5–8（原始文件在仓外 `T5FIX/02_*`、`T5FIX/03_microbench_summary.json`） | 受测库 `d0a9da94a4a656815c2741c4781872bb4ffd05ac`；画像入库 `7492da0` | 单主机 native / simple / query_plain；窗口有外部负载；机制机会估计，非上界 |
| opt1 十对：moonmo 23.744728、Yan 22.985268 ns/op，配对差中位 +1.230963，符号 6/0/4，moonmo CV 19.435796% | 轮 7 前身（opt1） | `bench/results-opt1/raw.jsonl`、`docs/perf-opt1-2026-12-03.md:21` | 受测库 `7a82617e2747f9d2c1f2f7eb0872ba531a4f7a5c`、冻结驱动 `170214dbae0abf600b04350c356b8171c1b7a2cc`、数据归档 `27e425da18188eb4a58634e1f16e898f6b3fe485` | 十对进程观测；未达 9/10 同向门槛，结论是「本次未分辨方向」 |
| 轮 7 Q3 正式矩阵：12/12 格、每格 10/10、0 失败 | 轮 7 Q3 | `bench/results/raw.jsonl`、`bench/results/collection.json`、`docs/perf-round7.md` | 报告 `25a39d09d860c3099fd4150985be9e52f1aec2c3` | 报告值；原始行含 backend/scenario/lib/pair_id/order |
| 轮 7 Q4 十分钟复跑：384.390 秒、12/12 格、重算偏差 0、整体「阻断」 | 轮 7 Q4 | `docs/perf-round7-q4.md`（当次原始未公开归档） | 报告 `baea16538fe1e1c328112319d1592813eb6369db` | 只覆盖报告与摘要；原始文件尚待归档 |
| 四目标 Oracle 各 17,646 条（17,612 Python + 34 SPEC） | 轮 6 | `docs/polish6-js.md`、`fixtures/oracle/golden.json` | 参赛 CODE_SHA `0056b627e4c9828c79dff291a16f2212df0377cf` | 轮 6 数字；T11 候选另以 G3 复跑 |
| 根包 51 文件（16/14/9/12） | T10 | 仓外 `T10/fix/moon_package_list_after_amend.txt` | `a50d54d2f12744506c36ecf34d0929d7db656e03` | T10 在 `a50d54d` 的实测；**不是** T11 候选的固定值 |
| T11 候选的 G1–G6 门禁 | T11 | 仓外 `T11/gates/` | 候选提交（见结果报告） | 候选干净检出；本地验收，不等同远端 CI |

### MoonBit 主体证明

一条调用链即可说明主体在 MoonBit 内完成（行号在候选工作树实测）：

1. 入口：`catalog.mbt:85` `Catalog::from_bytes`；
2. MO 解析：`mo/mo.mbt:45` `parse_mo`（头部、两张表、键排序与编码校验）；
3. 复数求值：`plural/eval.mbt:59` `PluralRule::eval_index`（装载期 `catalog.mbt:96` 以 `eval_index(1)` 预选普通查询槽）；
4. 查询：`catalog.mbt:124` `find`、`:168` `find_ascii`、`:189` `try_gettext`。

统计（提交 `a50d54d`，`git ls-tree -r --name-only` 选路径 + `git show a50d54d:<路径>` 数行；**范围只含根目录、`mo/`、`plural/` 的直接子级 `.mbt`**，`_test.mbt`/`_wbtest.mbt` 计入测试列）：

| 范围 | 运行时文件 | 运行时行数 | 测试文件 | 测试行数 |
| --- | ---: | ---: | ---: | ---: |
| 根目录（`catalog.mbt` 313、`errors.mbt` 21） | 2 | 334 | 5 | 2,857 |
| `mo/` | 5 | 411 | 3 | 758 |
| `plural/` | 6 | 444 | 5 | 2,899 |
| 合计 | 13 | 1,189 | 13 | 6,514 |

口径：只统计上述三个目录的**直接子级** `.mbt`；`bench/`、`examples/`、`fixtures/`、`scripts/`（13 个 Python 工具）、`fs/`、`adapters/moonpug/`、`interop/` 均**不在本表范围**，它们分别承担基准、演示、夹具、开发工具、可选模块、适配器与互操作，不得计入运行时主体。**不以 GitHub 语言比例代替本表**；行数随提交变化，引用时须注明统计提交。
