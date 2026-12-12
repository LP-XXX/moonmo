# moonmo

[![CI](https://github.com/LP-XXX/moonmo/actions/workflows/ci.yml/badge.svg)](https://github.com/LP-XXX/moonmo/actions/workflows/ci.yml)
[![license](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

[English](README-en.md)

`moonmo` 是一个用纯 MoonBit 编写的 GNU gettext `.mo` **运行时**：加载编译好的 MO 目录，查询普通、上下文和复数译文。它只做运行时，不做 PO 解析和编译工具链。本项目为独立实现，依据 GNU gettext 的公开格式规范与可观察行为编写；同生态的 `YanFangNie/moongettext` 是包含 PO 工具链的完整工具包，两者定位不同，下文的互操作与性能数据均与它实测对照得出。

根模块可用版本见 [Mooncakes](https://mooncakes.io/docs/LP-XXX/moonmo)。用 `moon tree --json` 核对实际版本与来源。`fs` 和 `adapters/moonpug` 通过本地工作区使用。

## 范围与不做的事

做：解析 GNU MO revision 0.0（大端、小端），加载期严格校验，普通、上下文与复数查询及源文回退，`try_*` 区分「未收录」与「显式空译文」，独立实现的 `Plural-Forms` 词法、语法与求值，另有两个可选适配包（文件加载、moonpug 回调）。核心只接受 `Bytes`，不读文件、不看环境变量。

不做：不解析 PO，不替代 GNU msgfmt 或任何 PO→MO 编译器；不支持 MO 以外的格式（JSON、XLIFF 等）；不内置 ICU/CLDR 复数表——复数语义只来自目录头部的 `Plural-Forms`；不做语言协商、locale 路径约定或翻译内容管理，这些属于调用方与 `fs` 包；没有浏览器或前端运行时承诺——本项目只在 MoonBit 的 native、wasm、wasm-gc 与 Node.js 24 的 js 后端上验证，Wasm 产物由 moonrun 或宿主加载，未在浏览器中验证。

## 三种运行入口

三条入口互不依赖。依赖列是跑通该入口的必须条件；预期输出只列标准输出；失败条件指应当停下排查的情形。

| 入口 | 依赖与平台 | 命令 | 预期输出 | 失败条件 |
| --- | --- | --- | --- | --- |
| ① 评委最短演示 | MoonBit 工具链（本文实测 `moon 0.1.20261126`）；不需要 Python、GNU gettext 或 Node；能跑 native 或 wasm-gc 的平台均可 | `moon run --target wasm-gc examples/demo` | `[1/6]` 至 `[4/6]` 四段，其中含 `PASS: missing falls back; an empty hit stays empty` 与 `PASS: the compiled template followed the active catalog`；退出码 0 | 工具链缺失或版本不符；首次解析依赖时既无注册表也无本地缓存；任一 `PASS` 行缺失 |
| ② 独立消费者接入 | MoonBit 工具链；注册表路线需要 mooncakes.io 可达或本机已有缓存，本地路线需要本仓库检出 | 见下一节的两条路线 | `Open` 与 `true`；本地路线的 `moon tree` 要在消费者成员目录内执行（`cd myapp && moon tree` 或 `moon -C myapp tree`），输出 `LP-XXX/moonmo -> LP-XXX/moonmo@0.1.2 (local …)` | `moon add` 解析不到版本；`moon.work` 成员路径写错（报 `failed to resolve workspace member` 或 `Failed to find moon.mod`）；`moon.mod` 未声明带版本的模块导入（报 `containing module is not imported`）；`moon.pkg` 未声明 `LP-XXX/moonmo` 导入 |
| ③ 维护者快速回归 | MoonBit 工具链；`scripts/oracle_diff.py` 只需 Python 3（缺失时该步降级为 `SKIP` 并明示），不需要 GNU msgfmt；脚本只跑 native、wasm、wasm-gc 三个目标，不含 js、互操作矩阵与 GNU 差分冒烟（完整命令见下文「维护者完整回归」） | `bash scripts/verify_all.sh` 或 `.\scripts\verify_all.ps1` | 最后一行以 `SUMMARY: 6/6 steps PASS` 开头 | 任一 `moon` 命令退出码非零；native 与 wasm-gc 的查询输出文件不一致；Python 可用但实时差分非零 |

### 独立消费者接入

注册表路线，从空项目开始：

```sh
moon new myapp && cd myapp
moon add LP-XXX/moonmo          # 默认解析，指定版本时使用 LP-XXX/moonmo@0.1.2
```

本地路线消费未发布的检出：把检出目录写进消费者的 `moon.work`（`members` 里的路径相对 `moon.work` 文件本身，消费者不放在检出旁边时按实际层级改写）。模块同时是工作区成员时，按本地源码解析（版本号本身不影响结果，但主版本号仍须合规，见下文）：

```text
members = ["./myapp", "../moongettext", "../moongettext/fs"]
```

两条路线都要写两层导入，缺一层就编译不过：`moon.mod` 的模块导入，加上消费者包的 `moon.pkg` 包导入（只写后者会报 `Import LP-XXX/moonmo/... exists in global environment, but its containing module is not imported by ...`）。注册表路线的 `moon add` 会替你写好 `moon.mod`；本地路线要自己写，`import` 只接受带版本的写法（`moon.mod only supports versioned registry dependencies in import`），版本本身在成员解析下不影响结果（写 `0.2.0` 也跑得通），但主版本号仍要合规：写 `9.9.9` 会被拒绝（`requires a /v9 suffix`）。

```text
// myapp/moon.mod
import {
  "LP-XXX/moonmo@0.1.2",
  "LP-XXX/moonmo/fs@0.1.1",   // 只有要用文件适配器时才需要这一行
}
```

再编译运行：

```moonbit
// myapp/moon.pkg
import {
  "LP-XXX/moonmo",
}
pkgtype(kind: "executable")
```

```moonbit
// myapp/main.mbt
fn main {
  let cat = @moonmo.Catalog::empty()
  println(cat.gettext("Open"))             // 缺失 -> 回退源文
  println(cat.try_gettext("Open") is None) // 缺失 -> None
}
```

```text
Open
true
```

注册表路线拿不到 `fs`：它和 `adapters/moonpug` 一样没有单独发布，`moon add LP-XXX/moonmo/fs` 报 `Module LP-XXX/moonmo/fs not found in registry`。根包只接受 `Bytes`，所以注册表路线要让真实目录跑起来，得把 `.mo` 字节嵌进程序（`Catalog::from_bytes`）或用你自己的文件读取 API 读成 `Bytes`；上面那个程序用 `Catalog::empty()`，只演示源文回退。

**分发边界**：根模块的归档只由根目录 `.moonignore` 决定，放行根包源码、`mo/`、`plural/`、`docs/`、README、CONTRIBUTING、SPEC、CHANGELOG、许可证与第三方来源核查；`fs` 和 `adapters/moonpug` 各自是独立模块，未单独发布到注册表，只能从检出按工作区成员引入，根包归档里没有它们；`examples/`、`fixtures/`、`bench/`、`scripts/` 同样不进归档。核对办法是 `moon package --list`，它只列出将被写入归档的文件。

### 维护者完整回归

`scripts/verify_all.sh`（或 `.ps1`）是三目标的快速六步回归入口：依次运行演示程序、用 native 与 wasm-gc 各生成一份完整查询输出并逐字节比较、再跑 native、wasm、wasm-gc 三套测试，最后在 Python 3 可用时运行 `scripts/oracle_diff.py --check` 实时差分（脚本本身不调用 `msgfmt`）。它不覆盖 js 目标、互操作矩阵与 GNU 差分冒烟，不能替代维护者完整回归。逐项命令：

```bash
moon test --target native
moon test --target wasm
moon test --target wasm-gc
moon check --deny-warn       # 四个目标也可分别加 --target
moon fmt --check
```

完整维护者回归在快速回归之上还要跑 js 目标、互操作矩阵、GNU 差分冒烟与六示例校验，另需 Node.js 24 与 GNU msgfmt（`verify_examples.py --no-msgfmt` 两者都不需要）：

```bash
moon test --target js                 # 需要 Node.js 24
python -B interop/verify_interop.py   # 互操作矩阵
python -B scripts/gnu_diff_smoke.py   # GNU 差分冒烟，需要 GNU msgfmt
python -B bench/audit.py              # 文档相对链接与断言一致性审计
python -B scripts/verify_examples.py --no-msgfmt       # 六示例全文输出断言，不需要 msgfmt
python -B scripts/verify_examples.py --msgfmt msgfmt   # 临时目录再生 .mo 后重跑，译义输出须与上一条一致
```

`verify_examples.py` 的两条命令见[示例索引](https://github.com/LP-XXX/moonmo/blob/93554fdd0e908d71b395b144a73e55a681011305/examples/README.md)：前者用仓库已提交的 `.mo` 跑完全部用例、逐字符比对完整标准输出，后者在系统临时目录里复制一份检出，用 `msgfmt` 从 `.po` 重新编译目录后再跑一遍。它不写仓库里的任何文件，跑完 `git status --porcelain` 仍为空。

## 主要功能

- 读取 MO revision 0.0，大端、小端均可；核心只接受 `Bytes`，不依赖文件系统；
- `gettext`、`pgettext`、`ngettext`、`npgettext` 四类查询，另有 `try_*` 系列区分「未收录」与「显式空译文」；
- 独立实现的 `Plural-Forms` 词法、语法与求值，不外包给宿主语言；
- 加载期严格校验（偏移、排序、字符集、复数槽位等），出错给出具体错误类型，不静默吞掉；
- 只接受 UTF-8，或未声明编码的纯 7-bit ASCII 目录；
- 核心包零依赖；另提供文件加载包 `LP-XXX/moonmo/fs` 与模板引擎 moonpug 的适配包 `LP-XXX/moonmo/adapters/moonpug`，两者都是独立模块；
- native、wasm、wasm-gc、js 四个后端均通过同一套 143 项测试（js 需 Node.js 24）；

## 安装

```bash
moon add LP-XXX/moonmo
```

在使用该包的 `moon.pkg` 中加入：

```moonbit
import {
  "LP-XXX/moonmo",
}
```

## 最小示例

以下函数接受调用方提供的法语 MO 字节，返回带上下文的译文。传入 `fixtures/mo/fr_le.mo` 会得到 `Ouvrir la carte`：

```moonbit
fn menu_label(bytes : Bytes) -> String raise @moonmo.GettextError {
  let cat = @moonmo.Catalog::from_bytes(bytes)
  cat.pgettext("menu", "Open")
}
```

运行环境能读文件时，也可用 `fs` 模块的 `load_catalog_from_file(path)`。注意 `fs` 与 `adapters/moonpug` 是独立模块、未单独发布到注册表，只能在检出里按上文「独立消费者接入」的本地路线引入。只想先看效果，运行 `moon run --target wasm-gc examples/demo`，即上文「评委最短演示」。

## 示例程序

仓库带六个官方库示例——**官方库示例，非外部下游采用（official library examples, not external third-party adoption）**——译文都来自真实 GNU MO。六个示例都直接使用仓库已提交的 `.mo`，不需要安装 GNU `msgfmt` 就能运行；只有改过 `.po` 之后重新生成 `.mo`，或跑上面维护者回归里的再生校验时才需要它。逐项的模块归属、资产来源、目标支持与一键校验见[示例索引](https://github.com/LP-XXX/moonmo/blob/93554fdd0e908d71b395b144a73e55a681011305/examples/README.md)。

```sh
moon run --target wasm-gc examples/demo        # 字节序、上下文、缺失与空译文、四语种复数、moonpug 模板
moon run --target wasm-gc examples/wasm        # 大端阿拉伯语目录的六个复数槽位
moon run --target wasm-gc examples/todo        # 待办清单，依次显示英、中、法
moon run --target wasm-gc examples/scoreboard  # 足球计分牌，英、法、捷克语
moon run --target wasm-gc examples/duration    # 时长换算，复数形式随数量变化
moon run --target native examples/lookup -- fixtures/mo/fr_le.mo Open --context menu
```

`demo` 与 `wasm` 在 native、wasm、wasm-gc 与 Node.js 24 的 js 后端上都实测通过；`todo`、`scoreboard`、`duration`、`lookup` 要读命令行参数，而 Node 的 `process.argv` 比其余后端多一层脚本路径，因此它们只在 native、wasm、wasm-gc 上验证。

## API 速览

| 入口 | 调用约定 |
| --- | --- |
| `Catalog::from_bytes` / `Catalog::empty` | 从 MO 构造只读目录，或创建用于源文回退的空目录 |
| `gettext` / `pgettext` | 按消息 ID，或按上下文与消息 ID 查询，缺失时返回源文 |
| `ngettext` / `npgettext` | 传入单数源文、复数源文和 `UInt64` 数量，上下文版本另传上下文 |
| `try_gettext` / `try_pgettext` | 直接返回 `String?`，可区分未收录和空译文 |
| `try_ngettext_checked` / `try_npgettext_checked` | 只需单数键和数量，可加上下文；求值失败或索引不可用时抛出具体错误 |
| `metadata()` / `plural_rule()` / `len()` | 查看结构化头、编译后的复数规则或目录条目数。条目数包含已存储的元数据头 |
| `mo.parse_mo` / `plural.parse_expr` / `PluralRule::parse` | 单独检查 MO 布局、解析表达式或解析整条复数声明 |
| `make_translator` / `make_switchable_translator` | 将固定目录或可切换的目录引用接到 moonpug 的 `translate` 回调 |

两类查询对「未收录」与「显式空译文」的处理不同。`examples/demo` 第 2 步输出的就是这组对照：

```text
  Untranslated -> None -> Untranslated
  blank -> Some("") -> ""
```

`try_gettext` 对未收录返回 `None`，对显式空译文返回 `Some("")`；便捷接口 `gettext` 在未收录时回退源文，命中显式空译文时返回空串。同样的区分适用于 `try_pgettext` 与 `try_ngettext_checked` / `try_npgettext_checked`。上面的 `Some("")` 是 Debug 形式；用默认 `println`（`Show`）打印同一个值会得到 `Some()`，要带引号就写 `\{Repr(x)}`。

更完整的字段、错误分类与适配包说明见[入门教程](docs/tutorial.md)与 [API 参考](docs/api.md)。

## 架构

文件适配器和模板适配器都调用根包。根包用 `mo` 校验并读取目录，用 `plural` 构建和求值复数规则，两个底层包彼此独立。

```mermaid
flowchart LR
    fs["fs · 文件 → Bytes"] --> catalog
    pug["adapters/moonpug · 翻译回调"] --> catalog
    catalog["Catalog · 查找与回退"] --> mo["mo · 二进制校验与元数据"]
    catalog --> plural["plural · 词法、语法与求值"]
```

## 验证

```bash
moon test --target native
moon test --target wasm
moon test --target wasm-gc
moon test --target js
moon check --deny-warn
moon fmt --check
```

结果（2026-12-09，在 `01363d4` 的干净工作区复测；该提交是本轮文档更新的基线）：

| 目标 | 测试 | 其中五个公共包 | 查询输出 |
| --- | --- | --- | --- |
| native | 143/143 | 114 | 17,646 行 |
| wasm | 143/143 | 114 | 17,646 行 |
| wasm-gc | 143/143 | 114 | 17,646 行 |
| js（Node.js 24） | 143/143 | 114 | 17,646 行 |

统计口径：143 是整个工作区的全部测试，按包分为根包 27、`mo` 23、`plural` 55、`fs` 2、`adapters/moonpug` 7、`fixtures` 24、`fs/oracle` 1、`examples` 4。114 只数五个公共包（前五项之和），与外部引用「公共包通过数」时的口径一致——所以工作区总数 143 和公共包数 114 不是同一个数字，差在 `fixtures`、`fs/oracle` 与 `examples` 这些不进归档的包。四个目标的数量完全相同，没有只在某个后端运行的测试。

查询输出一列用 `moon run --target native fs/oracle -- fixtures <out.json>` 得到；native 与 wasm-gc 两份文件逐字节相同（1,751,652 字节），本轮实测；wasm 与 js 的行数取自同一基线的完整门禁记录。

同一基线的门禁还核对了以下项目：

- 互操作矩阵：以 GNU msgfmt 与 `YanFangNie/moongettext` 0.1.1 为两个生产者，六方互验 190/190 一致；
- 上游真实目录：Sphinx、Spyder、Django 的 7 份 MO，76 条查询与 Python 零差异；
- 变异测试：固定种子生成 3,000 个随机目录与 382,720 个变异体（96,000 + 286,720），三目标结果一致、零 panic。

细节见[差分方法与摘要](docs/oracle-diff.md)、[互操作记录](https://github.com/LP-XXX/moonmo/blob/93554fdd0e908d71b395b144a73e55a681011305/interop/README.md)与[证据索引](docs/evidence-index.md)。

## 性能

与 `YanFangNie/moongettext` 0.1.1 在同一台机器、同一负载下配对计时（每格 10 对）：

- 复数查询：native 与 wasm-gc 均为本库稳定领先（10/0/0）；
- 普通查询：经一轮定向优化后，native 未分出稳定胜负（6/0/4），wasm-gc 本库稳定较快（9/0/1）；优化前两后端均为对方稳定领先；
- 整页渲染：轮 7 首测未分辨出稳定方向差异（7/0/3）；优化后复测本库稳定较快（native 9/0/1、wasm-gc 10/0/0）。页面为自建适配页——moonpug 0.2.1 发布包未附示例页面，故用其五个适配测试块拼装，两侧共用同一模板与渲染入口，输出逐字节一致。

原始数据与复现方法见[性能记录](docs/perf.md)与 [opt1 复测报告](docs/perf-opt1-2026-12-03.md)。

T5 用隔离 AB/BA 对照单独量化了「查询前整串 ASCII 分类」这一机制：配对中位 **5.546632 ns/op**（10/10 同向），相对首次基线 22.497964 与确认基线 23.304284 ns/op，为 **24.65% / 23.80%** 的机制机会估计（不是上界）。轴 2 维持 `PENDING`：静默主机 W2/W4 复测、字符串域与未配对代理项契约、3% 护栏判据三项前置未闭合。[T5 画像](https://github.com/LP-XXX/moonmo/blob/93554fdd0e908d71b395b144a73e55a681011305/bench/current_profile/native_lookup_profile.md) · [设计决策](docs/DESIGN_DECISIONS.md)

## GNU 与 Python 语义

GNU msgfmt 编译原创 PO 时，空的未翻译项会从 MO 中消失。若 MO 保留了长度为零的译文，`try_gettext` 返回 `Some("")`，便捷 API 也返回空串；只有缺失、或便捷复数查询遇到求值错误时才回退，源文复数按 `n == 1` 选单数。普通查询命中复数条目时，本库按 Python 取 `plural(1)` 的槽位（GNU libintl 取槽 0），该索引无效或缺槽时尝试槽 0。完整约定见[冻结规格](SPEC.md)。

要核验自己的目录，可运行 `python scripts/verify_external_mo.py --mo /path/to/catalog.mo`（PO 用 `--po`），脚本在临时目录逐项核对，外部翻译资产留在本机。

## 参赛与评审

本项目是 MoonBit 黑客松 2026 年 12 月赛季参赛项目。评委最短演示就是 `moon run --target wasm-gc examples/demo`，不依赖 Python、GNU gettext 或 Node。一页评审摘要、验收脚本与全部证据（提交 SHA、CI、基准原始数据、外部邀约记录）汇总在[证据索引](docs/evidence-index.md)。维护者一条命令跑完六步验收，实时差分要算作 PASS 需要 Python 3.13（互操作矩阵与 GNU 差分冒烟另需 GNU msgfmt）：

```powershell
.\scripts\verify_all.ps1   # Windows
```

```bash
bash scripts/verify_all.sh # Linux / macOS / Git Bash
```

成功时最后一行以 `SUMMARY: 6/6 steps PASS` 开头。已向 MoPress、HexEditor、tokencalc-mbt 三个真实项目发出最小迁移邀约（见证据索引），并在 [YanFangNie/moongettext #2](https://github.com/YanFangNie/moongettext/issues/2#issuecomment-7376408526) 分享了互操作矩阵。

## 文档

[示例索引](https://github.com/LP-XXX/moonmo/blob/93554fdd0e908d71b395b144a73e55a681011305/examples/README.md) · [入门教程](docs/tutorial.md) · [API 参考](docs/api.md) · [评审验收记录](docs/submission-check.md) · [证据索引](docs/evidence-index.md) · [设计决策（ADR）](docs/DESIGN_DECISIONS.md) · [答辩笔记](docs/defense-notes.md) · [贡献指南](CONTRIBUTING.md) · [冻结规格](SPEC.md)

## 来源说明

格式、复数表达式与参考查询行为分别依据 GNU gettext 手册与 Python 标准库；本项目未复制 GNU gettext 或其他现有实现的代码。[GNU MO 格式](https://www.gnu.org/software/gettext/manual/html_node/MO-Files.html) · [GNU 复数形式](https://www.gnu.org/software/gettext/manual/html_node/Plural-forms.html) · [Python gettext](https://docs.python.org/3/library/gettext.html)

## 许可证

项目代码和入库的 PO/MO 测试资产采用 [Apache-2.0](LICENSE)。上游版本、文件路径与核查决定见[第三方来源核查](THIRD_PARTY_NOTICES.md)。
