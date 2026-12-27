# moonmo 申报事实核对包

根模块 `LP-XXX/moonmo` 源码版本为 `0.1.3`。核对[注册表版本](https://mooncakes.io/api/v0/manifest/LP-XXX/moonmo)和 [main 分支 CI](https://github.com/LP-XXX/moonmo/actions/workflows/ci.yml?query=branch%3Amain) 时，请按提交 SHA 查看对应运行的 `moonc` 版本与四目标测试结果。

核心目录解析、查询和复数求值由纯 MoonBit 实现，只依赖标准库。Python 用于测试、夹具生成和基准。检出仓库后可直接运行 `moon run --target wasm-gc examples/demo`，无需 Python。协作分工见 [SPEC](SPEC.md)。

## 2026-12-03 历史记录

| 事实 | 性质或状态 | 证据入口 | 核对时间（北京时间） |
| --- | --- | --- | --- |
| `LP-XXX/moonmo 0.1.0` 已上架，空目录 `moon add LP-XXX/moonmo@0.1.0` 后可运行普通查询、复数查询和未收录回退示例 | 注册表版本与消费者实测，运行退出 0 | [Mooncakes 0.1.0](https://mooncakes.io/docs/LP-XXX/moonmo@0.1.0) · [空目录消费记录](docs/evidence-index.md#发布与空目录消费记录) | 12/03 |
| 轮 6 参赛 CODE_SHA 为 `0056b627e4c9828c79dff291a16f2212df0377cf`。四目标各 107/107、互操作 190/190、真实上游查询零差异 | 同 SHA 本地验收和互操作记录 | [被测提交](https://github.com/LP-XXX/moonmo/commit/0056b627e4c9828c79dff291a16f2212df0377cf) · [轮 6 证据](docs/evidence-index.md#被测版本与编译回归结果) | 12/03 |
| `MoonBit tests` 的发布基线、Q3 报告、Q4 报告 run 分别为 `47070421110`、`47090152970`、`47095218640`，均 `success` | GitHub 实际 `head_sha` 依次为 `94b209ae0149bab159f1370c20475fe4b6278a1a`、`25a39d09d860c3099fd4150985be9e52f1aec2c3`、`baea16538fe1e1c328112319d1592813eb6369db` | [发布 run](https://github.com/LP-XXX/moonmo/actions/runs/47070421110) · [Q3 run](https://github.com/LP-XXX/moonmo/actions/runs/47090152970) · [Q4 run](https://github.com/LP-XXX/moonmo/actions/runs/47095218640) · [job 明细](docs/evidence-index.md#被测版本与编译回归结果) | 12/03 |
| 轮 7 Q3 报告为 `25a39d09d860c3099fd4150985be9e52f1aec2c3`，完成 12/12 格、240 次独立进程启动尝试、0 次失败 | native、wasm-gc，每格 10/10 对的正式计时 | [正式报告与数据](https://github.com/LP-XXX/moonmo/blob/25a39d09d860c3099fd4150985be9e52f1aec2c3/docs/perf-round7.md#正式配对结果) | 12/03 |
| 每个后端的 `正/零/负` 配对数均为两种复数查询各 10/0/0、普通查询 0/0/10、整页热渲染 7/0/3 | native、wasm-gc 均为 moonmo 复数稳定较快、Yan 普通查询稳定较快、整页未分辨稳定方向。整页为自建适配页，稳定门槛为 9/10 对 | [正式场景判定](https://github.com/LP-XXX/moonmo/blob/25a39d09d860c3099fd4150985be9e52f1aec2c3/docs/perf-round7.md#正式配对结果) | 12/03 |
| native 普通热查询反向交叉约 161 次查询 | 模型估计，实测未确认 | [报告成本解释](https://github.com/LP-XXX/moonmo/blob/25a39d09d860c3099fd4150985be9e52f1aec2c3/docs/perf-round7.md#成本解释) | 12/03 |
| 轮 7 Q4 从 19:00:57 至 19:07:21，公开路径 384.390 秒（6 分 24.390 秒），12/12 格、每格 10/10 对。重算偏差 0 | 满足十分钟计时阈值。整体封账「阻断」，十分钟验收未达成，因 `moon publish --dry-run` 对已存在的 0.1.0 返回 HTTP 409，Windows 退出码 4294967295。最后全绿基线 `94b209a` | [当次计时、重算与门槛](https://github.com/LP-XXX/moonmo/blob/baea16538fe1e1c328112319d1592813eb6369db/docs/perf-round7-q4.md) | 12/03 |
| MoPress Book 搜索按钮英文与中文标签 | fork 集成验证已完成，已发出邀约，暂未收到回复（Issue 开放，0 条评论） | [固定版本与复现](docs/evidence-index.md#轮-8-对外记录) · [MoPress #3](https://github.com/biyuehu/mopress/issues/3) | 12/03 19:55:21 |
| HexEditor CLI 搜索摘要中英文单复数，迁移新增 51 行、删除 1 行（排除生成目录） | fork 集成验证已完成，已发出邀约，暂未收到回复（Issue 开放，0 条评论） | [固定版本与复现](docs/evidence-index.md#轮-8-对外记录) · [HexEditor #2](https://github.com/R00TK17/moonbit-HexEditor/issues/2) | 12/03 19:55:21 |
| tokencalc-mbt CLI 中文帮助标题及缺参提示 | fork 集成验证已完成，已发出邀约，暂未收到回复（Issue 开放，0 条评论） | [固定版本与复现](docs/evidence-index.md#轮-8-对外记录) · [tokencalc-mbt #1](https://github.com/xy200303/tokencalc-mbt/issues/1) | 12/03 19:55:21 |
| YanFangNie/moongettext 已分享互操作矩阵 | 已公开评论，单独登记 | [Issue #2 评论](https://github.com/YanFangNie/moongettext/issues/2#issuecomment-7376408526) | 12/03 19:14:19 发布 |
| B 计划 MoPress Book 仓外样板 | 仓外集成验证、尚未获上游合并。冷缓存、双语 HTML 和四张截图复验完成，本地 ZIP 的 12 项 SHA-256 校验通过 | [样板状态与归档摘要](docs/evidence-index.md#轮-8-对外记录) | 12/03 |

## 截至 19:55:21 仍待核（北京时间）

| 事实 | 性质或状态 | 证据入口 | 核对时间（北京时间） |
| --- | --- | --- | --- |
| 轮 6 参赛 CODE_SHA 的独立 Actions run | 精确 SHA 查询未取得 run。本地四目标验收已有记录 | [版本与 CI](docs/evidence-index.md#被测版本与编译回归结果) | 12/03 |
| Q4 发布校验门槛 | 登记的运行返回 HTTP 409，尚无通过同一门槛的后续记录 | [Q4 封账](https://github.com/LP-XXX/moonmo/blob/baea16538fe1e1c328112319d1592813eb6369db/docs/perf-round7-q4.md#三档判定) | 12/03 |
| Q4 当次新采样原始文件与完整执行日志 | 尚待公开归档。公开报告有 SHA-256 和轨迹摘要，Q3 正式原始数据已入库 | [Q4 当次记录](https://github.com/LP-XXX/moonmo/blob/baea16538fe1e1c328112319d1592813eb6369db/docs/perf-round7-q4.md) · [Q3 原始记录](https://github.com/LP-XXX/moonmo/blob/25a39d09d860c3099fd4150985be9e52f1aec2c3/bench/results/raw.jsonl) | 12/03 |
| 三封邀约的维护者回复、公开采用及独立第三方复验回执 | 三封 Issue 均开放，各 0 条评论。独立采用及第三方复验待核 | [轮 8 对外记录](docs/evidence-index.md#轮-8-对外记录) | 12/03 19:55:21 |
| MoPress Book 仓外样板 ZIP 的公开入口 | 归档已完成本地校验，公开 fork 提供原邀约复现入口 | [样板状态](docs/evidence-index.md#轮-8-对外记录) | 12/03 |

## 本轮提升后的事实（T5 / T9 / T10，2026-12-12 核对）

| 事实 | 性质或状态 | 证据入口 |
| --- | --- | --- |
| T5 收口：查询前 ASCII 分类的隔离对照 `scan − flag` 配对中位 5.546632 ns/op，10/10 同向；对 22.497964 / 23.304284 ns/op 基线为 24.65% / 23.80% 的机制机会估计 | 轴 2 维持 `PENDING`；三项前置（静默主机 W2/W4 复测、字符串域与未配对代理项契约、3% 护栏判据预登记）未闭合 | [T5 画像](https://github.com/LP-XXX/moonmo/blob/main/bench/current_profile/native_lookup_profile.md) · [证据索引](docs/evidence-index.md#t11-净增量对照aa0351ca50d54d) · [ADR](docs/DESIGN_DECISIONS.md) |
| T9 收口：三条采用邀约在 2026-12-11 23:26（北京时间）复核为 OPEN、0 评论、无维护者回复；互操作矩阵分享单列，只有作者本人一条评论 | `T9-B = NOT_TRIGGERED`；五类诚信层级物理分区，第 4、5 类本轮均「无」 | [对外记录](docs/evidence-index.md#轮-8-对外记录) |
| T10 收口：增量合规审计覆盖 `aa0351c..dce9c39` 的 28 条路径；根包在 `a50d54d` 实测 51 文件（根 16、`docs/` 14、`mo/` 9、`plural/` 12） | `python -B bench/audit.py` 退出 0；7 份上游 MO 与 MoonBit 文档 PO 分开判定 | [第三方声明](THIRD_PARTY_NOTICES.md) · [变更记录](CHANGELOG.md) |
| 版本状态：根包 `0.1.0` 已上架且有 `v0.1.0` 标签；`0.1.1` 已上架 Mooncakes（升版提交 `a6e2ab9`），本地与 `origin` 均无 `v0.1.1` 标签 | 如实记录，不补造标签、不推定发布提交 | [变更记录](CHANGELOG.md) |
| 三个区间口径：提升轮 `aa0351c..a50d54d` 为 16 个提交、29 个路径；T10 台账覆盖 `aa0351c..dce9c39` 为 28 个路径；51 文件是 T10 在 `a50d54d` 的根包实测 | 三者不得混用；51 不是 T11 候选的固定值 | [证据索引](docs/evidence-index.md#t11-净增量对照aa0351ca50d54d) |
