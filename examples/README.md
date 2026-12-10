# 示例程序

> **官方库示例，非外部下游采用（Official library examples, not external third-party adoption）。**
> 本目录下的六个程序都由本仓库维护，用来演示 `LP-XXX/moonmo` 自身的运行时能力：加载
> 编译好的 GNU MO 目录，查询普通、上下文与复数译文，并把查到的译文交给调用方。
> 它们不是外部项目接入本库的案例，也不代表第三方已经采用；外部消费者的接入证据另见
> [根 README](../README.md) 的「独立消费者接入」与证据索引。

六个示例都直接使用仓库里已提交的 `.mo` 资产，**不需要安装 GNU `msgfmt` 就能运行**。
`msgfmt` 只在两种情况下需要：改过 `.po` 之后重新编译 `.mo`，或运行下面「一键校验」的阶段 2。

## 一览

| 目录 | 归属 | 实测支持目标 | 涉及模块 | 目录资产 | 覆盖特性 |
| --- | --- | --- | --- | --- | --- |
| [demo](demo/main.mbt) | `moon.work` 成员，独立 `moon.mod` | native、wasm、wasm-gc、js | 根包、`mo`、`adapters/moonpug`、`moonbitstack/moonpug` | `fixtures/mo` 的 `en_le`、`fr_le`、`fr_be`、`ru_le`、`pl_le`，加合成夹具 `explicit_empty_le` | 小端/大端解析与元数据；普通与上下文查询（`menu`、`status`）；缺失键回退与显式空译文保留的区别；英、法、俄、波四语种复数槽位；编译一次 moonpug 模板后按活动目录切换语言 |
| [lookup](lookup/main.mbt) | `moon.work` 成员，独立 `moon.mod` | native、wasm、wasm-gc | `fs`、`moonbitlang/core/env` | 运行期从命令行加载任意 `.mo`（常用 `fixtures/mo/fr_le.mo` 与 `fixtures/malformed/explicit_empty_le.mo`） | 文件加载、普通与 `--context` 上下文查询、缺失键回退、显式空译文返回空串、缺文件与用法错误各自的退出码 |
| [wasm](wasm/main.mbt) | 根模块内的包 | native、wasm、wasm-gc、js | 根包 | `fixtures/mo/ar_be.mo`（大端阿拉伯语） | 大端嵌入；阿拉伯语六个复数槽位（`n = 0, 1, 2, 3, 11, 100` 对应槽位 0 至 5）；`try_npgettext_checked` |
| [todo](todo/main.mbt) | 根模块内的包 | native、wasm、wasm-gc | 根包、`moonbitlang/core/env` | `locale/{en,zh,fr}` 三对 PO/MO | 无参三语演示与带语种参数的 `todo` 模式（语种取 `en`、`zh`、`fr`，可再带若干任务与 `--done` 标记）；中文单形态、英文 `n != 1`、法文 `n > 1`（0 算单数） |
| [scoreboard](scoreboard/main.mbt) | 根模块内的包 | native、wasm、wasm-gc | 根包、`moonbitlang/core/env` | `locale/{en,cs,fr}` 三对 PO/MO | 无参三语演示与带语种参数的 `scoreboard` 模式（语种取 `en`、`fr`、`cs`，其余参数为 `home` / `away`）；捷克语三形态（`1 gól`、`2 góly`、`5 gólů`）与法语 `n > 1` |
| [duration](duration/main.mbt) | 根模块内的包 | native、wasm、wasm-gc | 根包、`moonbitlang/core/env`、`moonbitlang/core/string` | `locale/{en,zh,fr}` 三对 PO/MO | 无参三语演示（125 分钟）与带语种参数的 `duration` 模式（语种取 `en`、`zh`、`fr`，外加分钟数）；小时与分钟两个单位各自选形 |

目标支持列的取舍见下面「目标支持」一节；`js` 只在两个不读命令行参数的示例上通过。

## 运行前提

- MoonBit 工具链；`moon run` 会按需编译工作区，首次运行要能解析本地工作区成员或注册表缓存。
- **不需要 GNU `msgfmt`**：所有示例读的 `.mo` 都已经入库，直接运行即可。
- `js` 目标另需 Node.js 24，并且只对 `demo`、`wasm` 两个示例成立（原因见下节）；本项目没有浏览器承诺。
- 需要 `msgfmt` 的场景只有两个：改 `.po` 后重新生成 `.mo`，以及「一键校验」的阶段 2。

## 直接运行

```sh
moon run --target wasm-gc examples/demo
moon run --target wasm-gc examples/wasm
moon run --target wasm-gc examples/todo
moon run --target wasm-gc examples/scoreboard
moon run --target wasm-gc examples/duration
moon run --target native examples/lookup -- fixtures/mo/fr_le.mo Open --context menu
```

后四个示例还接受命令行参数（`--` 之后的都是程序参数）：

```sh
moon run --target wasm-gc examples/todo -- fr --done README.md
moon run --target wasm-gc examples/scoreboard -- cs home home
moon run --target wasm-gc examples/duration -- fr 1
moon run --target native examples/lookup -- fixtures/malformed/explicit_empty_le.mo blank
```

## 一键校验

```sh
python -B scripts/verify_examples.py --no-msgfmt
python -B scripts/verify_examples.py --msgfmt msgfmt
```

- 阶段 1（`--no-msgfmt`）用仓库已提交的 `.mo` 跑全部用例，逐字符比对**完整**标准输出，并校验退出码；
  该路径不探测也不调用 `msgfmt`，没有 GNU gettext 的机器同样通过。
- 阶段 2（`--msgfmt`）先跑阶段 1，再在系统临时目录里复制一份检出，用给定的 `msgfmt` 从 `.po`
  重新编译 9 份示例目录与 6 份夹具目录，然后在副本里重跑同样的用例，要求运行期输出与阶段 1 完全一致。
  仓库里的 `.mo` 不会被改写；阶段 2 会比对该阶段前后的 `git status --porcelain`，工作树必须零变更。
- 加 `--js` 会额外跑 `demo` 与 `wasm` 的 js 目标用例（需要 Node.js 24）。
- 另有 `--evidence-dir DIR` 落盘逐用例 JSON 与文本摘要、`--verbose` 打印每条命令、`--timeout SECONDS`
  设置单进程超时。

两条命令的最后一行都是 `RESULT: PASS`，它上面一行是以 `SUMMARY: examples PASS` 开头的汇总；任一用例失败时
退出码非零，并打印预期的与实际输出的差异。

## 目标支持

| 示例 | native | wasm | wasm-gc | js |
| --- | --- | --- | --- | --- |
| demo | 通过 | 通过 | 通过 | 通过（Node.js 24） |
| wasm | 通过 | 通过 | 通过 | 通过（Node.js 24） |
| todo | 通过 | 通过 | 通过 | 不支持 |
| scoreboard | 通过 | 通过 | 通过 | 不支持 |
| duration | 通过 | 通过 | 通过 | 不支持 |
| lookup | 通过 | 通过 | 通过 | 不支持 |

`js` 下的四个「不支持」不是译文问题，而是命令行约定的差异：这几个示例和仓库其余命令行程序一样，
假定 `@env.args()` 的首个元素是程序名，用户参数从下标 1 开始；Node 的 `process.argv` 依次是 Node
可执行文件、脚本路径、用户参数，于是参数整体后移一位，程序读到的第一个参数变成脚本路径，落到用法分支
并以退出码 2 结束。`demo` 与 `wasm` 不读参数，所以在 js 上照常通过。

另有一条与运行时宿主有关的差异：wasm 与 wasm-gc 目标下，程序写到标准错误的文本会由 `moonrun` 转写到
标准输出，错误信息里的系统错误串也随宿主变化。因此 `scripts/verify_examples.py` 把错误路径（用法错误、
目录缺失）的断言放在 native 上做，成功路径则在每个支持的目标上逐字符比对同一份预期输出。

## 目录资产

### 示例自带的 9 对 PO/MO

| 示例 | 目录文件 | 语种 | 复数形态 |
| --- | --- | --- | --- |
| todo | `locale/en.po`、`locale/en.mo` | 英语 | `n != 1` |
| todo | `locale/zh.po`、`locale/zh.mo` | 中文 | 单形态 |
| todo | `locale/fr.po`、`locale/fr.mo` | 法语 | `n > 1`（0 算单数） |
| scoreboard | `locale/en.po`、`locale/en.mo` | 英语 | `n != 1` |
| scoreboard | `locale/cs.po`、`locale/cs.mo` | 捷克语 | 三形态 |
| scoreboard | `locale/fr.po`、`locale/fr.mo` | 法语 | `n > 1` |
| duration | `locale/en.po`、`locale/en.mo` | 英语 | `n != 1` |
| duration | `locale/zh.po`、`locale/zh.mo` | 中文 | 单形态 |
| duration | `locale/fr.po`、`locale/fr.mo` | 法语 | `n > 1` |

这 9 份 `.mo` 都是小端，与 `msgfmt --endianness=little` 的产物一致。

### demo、wasm、lookup 用的夹具

| 夹具 | 来源 | 用途 |
| --- | --- | --- |
| [fixtures/mo](../fixtures/mo) 的 `en_le`、`fr_le`、`ru_le`、`pl_le` | [fixtures/po](../fixtures/po) 的对应 `.po`，小端编译 | demo 的复数与模板演示；lookup 的常规与上下文查询 |
| `fixtures/mo/fr_be.mo` | `fixtures/po/fr.po`，大端编译 | demo 的字节序演示 |
| `fixtures/mo/ar_be.mo` | `fixtures/po/ar.po`，大端编译 | wasm 示例的六槽位演示 |
| [fixtures/malformed](../fixtures/malformed) 的 `explicit_empty_le.mo` | **不是** `msgfmt` 产物 | demo 的 `blank -> Some("")` 与 lookup 的显式空译文用例 |

`explicit_empty_le.mo` 是合成夹具：GNU `msgfmt` 按规范会省略 `msgstr` 为空的条目，所以「显式空译文」
这种情形无法由 PO 编译得到。[scripts/build_fixtures.py](../scripts/build_fixtures.py) 按 MO 布局逐字节合成它。
阶段 2 不会重新生成这份文件，`scripts/verify_examples.py` 会断言副本中该文件与仓库里的字节完全一致。

## 相关入口

- [根 README](../README.md) 与 [English README](../README-en.md)：安装、API 速览、维护者回归与验证口径。
- [scripts/verify_examples.py](../scripts/verify_examples.py)：本文「一键校验」的实现，纯 Python 3 标准库。
- [scripts/verify_all.sh](../scripts/verify_all.sh)：三目标六步快速回归；第 1 步跑 `demo` 的 `[1/6]` 至 `[4/6]`，
  第 5 步比对 native 与 wasm-gc 的查询输出，第 6 步跑三个目标的测试；它不覆盖本目录其余示例。
- [SPEC.md](../SPEC.md)：冻结的语义规格。
