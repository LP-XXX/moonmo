# moonmo

[![CI](https://github.com/LP-XXX/moonmo/actions/workflows/ci.yml/badge.svg)](https://github.com/LP-XXX/moonmo/actions/workflows/ci.yml)
[![license](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

[English](README-en.md)

`moonmo` 用纯 MoonBit 加载 GNU gettext `.mo` 目录，按消息、上下文和数量查译文。核心没有第三方依赖。`mo` 解析字节，`plural` 计算复数槽位，`Catalog` 负责查找和回退。Python 仅用于测试与基准，脚本体积会影响 GitHub 的主语言统计。运行时和演示都不需要 Python。

## 运行仓库演示

使用 `moonc >= 1.0.0-rc3`。首次运行需能下载演示依赖 moonpug 或已有缓存。无需安装 GNU gettext 或 Node.js。

```sh
git clone https://github.com/LP-XXX/moonmo.git
cd moonmo
moon run --target wasm-gc examples/demo
```

演示执行第 1 至 4 步。第 2 步中，同一个 `Open` 随上下文得到两种译文。

```text
menu / Open -> Ouvrir la carte
status / Open -> Carte ouverte
```

## 独立消费者接入

仓库根模块与下方安装示例均对应 [Mooncakes **0.1.3**](https://mooncakes.io/api/v0/manifest/LP-XXX/moonmo/0.1.3)。与 0.1.2 相比，0.1.3 隐藏了 `Catalog` 的内部表示，修复了 rc3 严格检查警告，并逐条校验重复的 `Content-Type`。查看 [Mooncakes](https://mooncakes.io/docs/LP-XXX/moonmo) 可用版本，用 `moon tree` 确认实际解析结果。

### 从注册表安装

在仓库和其他工作区之外新建应用。`moon add` 会自动写入 `myapp/moon.mod`。

```sh
moon new myapp
cd myapp
moon add LP-XXX/moonmo
moon tree
```

本版预期显示 `LP-XXX/moonmo@0.1.3`，来源为注册表。

### 运行最小示例

保留应用的 `moon.mod`。将 **根包** `myapp/moon.pkg` 的内容替换为下方第一段，在同目录新建或替换 `main.mbt`，写入第二段。模板自带的 `cmd/main` 是另一个包，保持原样。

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

在 `myapp` 目录运行根包。

```sh
moon run --target wasm-gc .
```

空目录中的消息会回退到源文，严格查询返回 `None`。预期输出为两行。

```text
Open
true
```

### 法语上下文查询（函数片段）

已有 `Bytes` 时，可以把下面的函数加到 `main.mbt`。它需要由 `main` 调用。字节可以来自应用自己的文件读取接口，也可以嵌入仓库中的 [fr_le.mo](https://github.com/LP-XXX/moonmo/blob/main/fixtures/mo/fr_le.mo)。该文件不随注册表包分发。

```moonbit
fn menu_label(bytes : Bytes) -> String raise @moonmo.GettextError {
  let cat = @moonmo.Catalog::from_bytes(bytes)
  cat.pgettext("menu", "Open")
}
```

要复现法语译文，把 `fixtures/mo/fr_le.mo` 复制到 `myapp/fr_le.mo`，在根包 `moon.pkg` 末尾追加以下嵌入规则。

```moonbit
rule(
  name: "embed-fr",
  command: ":embed --binary --name fr -i $input -o $output",
)

dev_build(
  rule: "embed-fr",
  input: "fr_le.mo",
  output: "fr_generated.mbt",
)
```

保留 `menu_label`，将原来的 `fn main` 替换为下方入口。再次运行 `moon run --target wasm-gc .` 会打印 `Ouvrir la carte`。

```moonbit
fn main {
  println(try! menu_label(fr))
}
```

### 改用本地源码

这条路线跳过 `moon add`。在同一个空目录下分别运行 `git clone https://github.com/LP-XXX/moonmo.git` 和 `moon new myapp`。在两个目录的共同父目录新建 `moon.work`，路径相对于该文件。若检出目录改过名，请相应替换 `moonmo`。

```text
members = ["./myapp", "./moonmo", "./moonmo/fs"]
```

保留 `myapp/moon.mod` 中的 `name`、`version` 等已有字段，追加以下模块导入。已有 `import` 块时合并条目。最后一项仅在使用文件适配器时需要。

```text
import {
  "LP-XXX/moonmo@0.1.3",
  "LP-XXX/moonmo/fs@0.1.1",
}
```

进入 `myapp` 运行 `moon tree`，应看到本地的 `LP-XXX/moonmo@0.1.3` 和 `LP-XXX/moonmo/fs@0.1.1`（若已导入），来源为 `local`。再按上面的最小示例设置根包并运行。使用 `fs` 时，另在 `moon.pkg` 中导入 `"LP-XXX/moonmo/fs"`，调用 `@fs.load_catalog_from_file(path)`。

`fs` 和 `adapters/moonpug` 是工作区模块，未单独发布。根模块归档包含核心源码、单元测试和文档，未包含适配器、示例、夹具、35 项生成的复数规则样例测试及维护和基准脚本。在仓库根目录用 `moon package --list` 核对文件。

## 范围与错误处理

`Catalog::from_bytes` 读取大端和小端的 GNU MO revision 0.0，加载时校验偏移、键顺序、字符集和复数声明语法。仅支持 UTF-8，未声明字符集时仅接受纯 7 位 ASCII。任一 `Content-Type` 声明非 UTF-8 都会导致加载失败。

复数规则取自 `Plural-Forms`，缺省时使用两槽规则 `n != 1`。条目缺槽仍可加载。只有在查询选中缺失的槽时，`try_ngettext_checked` 或 `try_npgettext_checked` 才会报 `PluralFormOutOfRange`。`ngettext` 和 `npgettext` 遇到该错误时回退到源文。

核心只接收 `Bytes`，不读取文件或环境变量。请用外部工具编译 PO，由应用选择语言和目录路径。Wasm 通过 moonrun 验证，未验证浏览器。

## 示例程序

仓库提供六个示例，均可使用已提交的 MO 直接运行。资产来源和支持的目标见[示例索引](https://github.com/LP-XXX/moonmo/blob/main/examples/README.md)。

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

## 维护者完整回归

在仓库根目录运行 `bash scripts/verify_all.sh` 或 `.\scripts\verify_all.ps1` 快速回归，需要可用的 native C 工具链。脚本执行演示，再完成第 5、6 步，逐字节比较 native 和 wasm-gc 查询输出并测试 native、wasm、wasm-gc。成功时摘要以 `SUMMARY: 6/6 steps PASS` 开头。请同时检查末尾的 `live Oracle: PASS`。没有 Python 3 时实时差分会显示 `live Oracle: SKIP`。

完整回归另含根目录检查、构建、JS 测试、互操作矩阵、GNU 差分和示例输出校验。CI 使用 Python 3.13、Node.js 24 和 GNU gettext（`msgfmt` 在 PATH 中）。GNU 冒烟测试在 Ubuntu 上需要 `sudo locale-gen de_DE.UTF-8`，在 Windows 上默认从 `msgfmt` 所在目录加载 `libintl-8.dll`。

```bash
moon check --deny-warn
moon fmt --check
moon build --target native
moon build --target js
moon test --target native
moon test --target wasm
moon test --target wasm-gc
moon test --target js
python -B interop/verify_interop.py matrix --msgfmt msgfmt
python -B scripts/gnu_diff_smoke.py --smoke
python -B scripts/verify_examples.py --no-msgfmt
python -B scripts/verify_examples.py --msgfmt msgfmt
python -B bench/audit.py
```

两条示例校验命令分别检查入库目录和在临时目录用 `msgfmt` 重编的目录。`bench/audit.py` 离线核对跟踪文档中的相对链接和本地 Git 引用，不访问外链或执行示例。请在有完整 Git 历史的检出中运行。

## 验证

以下为 2026-12-09 在 `01363d4` 干净工作区的历史结果。当前提交见 [CI](https://github.com/LP-XXX/moonmo/actions/workflows/ci.yml)。

| 目标 | 测试 | 其中五个公共包 | 查询输出 |
| --- | --- | --- | --- |
| native | 143/143 | 114 | 17,646 行 |
| wasm | 143/143 | 114 | 17,646 行 |
| wasm-gc | 143/143 | 114 | 17,646 行 |
| js（Node.js 24） | 143/143 | 114 | 17,646 行 |

143 项指仓库工作区测试。根包 27、`mo` 23、`plural` 55、`fs` 2、`adapters/moonpug` 7，五个公共包共 114 项。另有 `fixtures` 24、`fs/oracle` 1 和 `examples` 4。native 与 wasm-gc 的查询输出逐字节一致（1,751,652 字节）。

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

## GNU 与 Python 语义

GNU msgfmt 编译 PO 时，空的未翻译项会从 MO 中消失。若 MO 保留了长度为零的译文，`try_gettext` 返回 `Some("")`，便捷 API 也返回空串；缺失、便捷复数查询求值失败或缺槽时回退，源文复数按 `n == 1` 选单数。普通查询命中复数条目时，本库按 Python 取 `plural(1)` 的槽位（GNU libintl 取槽 0），该索引无效或缺槽时尝试槽 0。完整约定见[冻结规格](SPEC.md)。

要核验自己的目录，可运行 `python scripts/verify_external_mo.py --mo /path/to/catalog.mo`（PO 用 `--po`），脚本在临时目录逐项核对，外部翻译资产留在本机。

## 参赛与评审

本项目参加 MoonBit 黑客松 2026 年 12 月赛季。评审摘要、历史 CI、基准数据和交流记录见[证据索引](docs/evidence-index.md)。

## 文档

[示例索引](https://github.com/LP-XXX/moonmo/blob/93554fdd0e908d71b395b144a73e55a681011305/examples/README.md) · [入门教程](docs/tutorial.md) · [API 参考](docs/api.md) · [评审验收记录](docs/submission-check.md) · [证据索引](docs/evidence-index.md) · [设计决策（ADR）](docs/DESIGN_DECISIONS.md) · [答辩笔记](docs/defense-notes.md) · [贡献指南](CONTRIBUTING.md) · [冻结规格](SPEC.md)

## 来源说明与许可证

本项目依据 [GNU MO 格式](https://www.gnu.org/software/gettext/manual/html_node/MO-Files.html)、[GNU 复数形式](https://www.gnu.org/software/gettext/manual/html_node/Plural-forms.html)和 [Python gettext](https://docs.python.org/3/library/gettext.html) 的可观察行为独立实现运行时。项目代码及自行编写的测试消息和译文采用 [Apache-2.0](LICENSE)。测试用复数规则的来源和许可依据见[第三方来源说明](THIRD_PARTY_NOTICES.md)。
