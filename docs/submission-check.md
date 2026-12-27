# moonmo 评审验收记录

根模块 `LP-XXX/moonmo` 源码版本为 `0.1.3`。核对[注册表版本](https://mooncakes.io/api/v0/manifest/LP-XXX/moonmo)和 [main 分支 CI](https://github.com/LP-XXX/moonmo/actions/workflows/ci.yml?query=branch%3Amain) 时，请按提交 SHA 查看对应运行的 `moonc` 版本与四目标测试结果。 [安装与演示](../README.md)

## 2026-12 历史记录

以下结果按当时版本归档，测试数、工具链和发布状态均对应所列提交。

轮 6 本地参赛 CODE_SHA 为 `0056b627e4c9828c79dff291a16f2212df0377cf`。[轮 6 同 SHA 复验与五命令入口](polish6-baseline.md)

以下各节归档轮 5 的原始计时、提交数、旧代码基线和旧测试数。第 3 节另保存改名后可复用的独立消费者源码。

## 1. 固定参赛版本与工具链

[公开仓库](https://github.com/LP-XXX/moonmo) · [Apache-2.0 许可证](../LICENSE) · [基线提交](https://github.com/LP-XXX/moonmo/commit/fb030f6c9a3059d5387b1d7fe502037ab168b7ae)

轮 5 旧 CODE_SHA 为 `fb030f6c9a3059d5387b1d7fe502037ab168b7ae`（`fb030f6`）。本轮开始时 `git rev-parse HEAD` 与此值一致，`git status --short` 输出为空，`git rev-list --count HEAD` 输出 `45`。匿名查询公开仓库的 `refs/heads/main` 也得到同一对象。后续文档提交可从这份记录追溯到受测代码。

实测环境为 Windows x64（`Microsoft Windows NT 10.0.26100.0`），Git 输出 `git version 2.53.0.windows.2`。以下是 `moon version --all` 的完整输出。

```text
moon 0.1.20261126 (ccd306a 2026-11-26) ~\.moon\bin\moon.exe
moonc v1.0.0-rc1+3c0520448 (2026-11-26) ~\.moon\bin\moonc.exe
moonrun 0.1.20261126 (ccd306a 2026-11-26) ~\.moon\bin\moonrun.exe
```

对计分牌传入非法语言参数（`examples/scoreboard -- invalid`），三个后端均退出 2。此版本的 wasm-gc 将应用的 `eprintln` 用法提示写入 stdout；native 和 wasm 将其写入 stderr。

## 2. 基线量化快照

目标顺序为 native / wasm / wasm-gc。查询、变异和测试均为每个目标的计数。下表由本轮重跑和固定提交中的文件清点得到。

| 检查 | 结果 |
| --- | --- |
| Moon 测试 | 三目标各 105/105，失败 0 |
| 目录 | 29 门语言，36 份 PO，140 个 MO 夹具。GNU 目录覆盖 LE、BE、无哈希三种布局 |
| Oracle | 17,612 条 Python 对照 + 34 条 SPEC 策略检查，三目标各 0 差异 |
| 固定种子 20261203 | 3,000 个随机目录，111,772 次查询对照，0 差异 |
| 变异 | 96,000 个随机目录变异 + 286,720 个逐夹具变异，共 382,720 个。三目标接受与拒绝结果一致，0 panic |
| 公共 API | 5 个包，共 22 个显式 `pub fn`（含方法），7 个 `pub struct`、4 个 `pub enum`、4 个 `pub suberror` |

API 按已跟踪的非测试源文件统计，根包、`mo`、`plural`、`fs`、`adapters/moonpug` 分别有 13、1、5、1、2 个公开函数或方法。类型按 MoonBit 声明种类计数，派生及 trait 实现另计。[API 参考](api.md) · [夹具来源](https://github.com/LP-XXX/moonmo/blob/main/fixtures/README.md) · [差分与变异方法](oracle-diff.md) · [变更记录](../CHANGELOG.md)

同一 100,000 条消息 MO，每个目标以 8 个新进程交错运行。每格依次列出 native / wasm / wasm-gc。轮 4 行抄录自固定提交的原始报告，用于追溯赛季结果；轮 5 行是本轮重新运行同一基准所得。耗时随宿主负载而变化。[基准方法与轮 4 记录](perf.md)

| 测量批次 | 构建中位数（ms） | 单数命中中位数（ns/次） |
| --- | --- | --- |
| 轮 4 归档 | 143.11 / 133.86 / 89.23 | 1,039.48 / 869.96 / 812.14 |
| 轮 5 复测 | 92.25 / 116.82 / 85.06 | 719.20 / 743.81 / 933.38 |

复测命令（从基线仓库根运行，基准另需 psutil）：

```sh
python scripts/oracle_diff.py --check --target native --target wasm --target wasm-gc
python scripts/fuzz_catalogs.py --seed 20261203 --catalogs 3000
python scripts/mutate_fixtures.py --per-fixture 2048
python scripts/benchmark.py --target native --target wasm --target wasm-gc --runs 8
```

## 3. 外部 moonpug 消费验收

受测 CODE_SHA 为 `fb030f6c9a3059d5387b1d7fe502037ab168b7ae`。当时的消费者工作区引入改名前对应的核心与适配器模块，从本机已有的 Moon 注册表包缓存解析 `moonbitstack/moonpug@0.2.1`。已检查实际解析的模块版本。模板测试只调用公开接口，私有接口调用数为 0。[Moon 工作区配置](https://docs.moonbitlang.com/en/latest/toolchain/moon/module.html#dependency-management)

下面用改名后的模块路径复跑同一消费者测试。请从仓外空目录克隆已包含改名提交的仓库。若改名提交仍在本地，将克隆源换成本地仓库路径。`baseline` 是只读检出，`moonmo-dep` 是从该检出的 HEAD 原样导出的编译输入。复核轮 5 旧 CODE_SHA 时，使用[改名前的原始步骤](https://github.com/LP-XXX/moonmo/blob/456b90d171687780fbc9e36d4ec64474efd674fb/docs/submission-check.md#3-外部-moonpug-消费验收)。

```sh
git clone https://github.com/LP-XXX/moonmo.git baseline
git -C baseline archive --format=tar -o ../source.tar HEAD
mkdir moonmo-dep
tar -xf source.tar -C moonmo-dep
mkdir consumer
cd consumer
cp ../baseline/fixtures/mo/fr_le.mo .
cp ../baseline/fixtures/mo/ru_le.mo .
```

将以下四个文件保存到 `consumer/`。两个 MO 文件由消费者自己的 `:embed --binary` 规则嵌入。

**moon.work**

```text
members = [".", "../moonmo-dep", "../moonmo-dep/adapters/moonpug"]
```

**moon.mod**

```text
name = "judge/consumer"
version = "0.1.0"

import {
  "LP-XXX/moonmo@0.1.0",
  "LP-XXX/moonmo/adapters/moonpug@0.1.0",
  "moonbitstack/moonpug@0.2.1",
}
```

**moon.pkg**

```text
import {
  "LP-XXX/moonmo",
  "LP-XXX/moonmo/adapters/moonpug" @adapter,
  "moonbitstack/moonpug" @pug,
} for "test"

rule(name: "embed-fr", command: ":embed --binary --name fr -i $input -o $output")
dev_build(rule: "embed-fr", input: "fr_le.mo", output: "fr_generated_test.mbt")
rule(name: "embed-ru", command: ":embed --binary --name ru -i $input -o $output")
dev_build(rule: "embed-ru", input: "ru_le.mo", output: "ru_generated_test.mbt")
```

**consumer_test.mbt**

```moonbit
fn fixed(bytes : Bytes, expected : Array[String]) -> Unit raise {
  let cat = @moonmo.Catalog::from_bytes(bytes)
  let env = @pug.Env::new(translate=@adapter.make_translator(cat))
  let sources = [
    "{% trans %}Ready{% endtrans %}",
    "{% trans 'menu' %}Open{% endtrans %}",
    "{% trans %}Untranslated{% endtrans %}",
  ]
  for i, source in sources {
    assert_eq(env.compile(source[:], format=@pug.text).render_values({}), expected[i])
  }
  let lamps = env.compile("{% trans count=n %}lamp{% pluralize %}lamps{% endtrans %}", format=@pug.text)
  for i, n in [0L, 1L, 2L, 5L] {
    assert_eq(lamps.render_values({ "n": Int(n) }), expected[3 + i])
  }
}

test "French catalog" {
  fixed(fr, ["Lanterne prête 🏮", "Ouvrir la carte", "Untranslated", "lanterne", "lanterne", "lanternes", "lanternes"])
}

test "Russian catalog" {
  fixed(ru, ["Фонарь готов 🏮", "Открыть карту", "Untranslated", "фонарей", "фонарь", "фонаря", "фонарей"])
}

test "switch catalogs after compiling" {
  let active = Ref(@moonmo.Catalog::from_bytes(fr))
  let env = @pug.Env::new(translate=@adapter.make_switchable_translator(active))
  let ready = env.compile("{% trans %}Ready{% endtrans %}", format=@pug.text)
  assert_eq(ready.render_values({}), "Lanterne prête 🏮")
  active.val = @moonmo.Catalog::from_bytes(ru)
  assert_eq(ready.render_values({}), "Фонарь готов 🏮")
}
```

同一组模板按顺序断言 Ready、menu/Open、未收录的 Untranslated，以及灯笼数量 0、1、2、5；各语言的逐字期望值见测试数组。再对同一已编译模板切换法语和俄语各渲染一次。每目标共 16 条最终文本断言（7 + 7 + 2）。

在 `consumer/` 下运行下表命令，将 TARGET 依次替换为第一列。无包参数时 Moon 也运行工作区成员的测试；带 `.` 的命令单独核对消费者的三个具名测试。

| TARGET | `moon test --target TARGET` 通过/总数 | `moon test . --target TARGET` 通过/总数 | 两次退出码 |
| --- | --- | --- | --- |
| native | 105/105 | 3/3 | 0 / 0 |
| wasm | 105/105 | 3/3 | 0 / 0 |
| wasm-gc | 105/105 | 3/3 | 0 / 0 |

直接以干净检出作为工作区成员的试跑同样通过。适配器的 `../../fixtures` 路径能正确解析；全工作区测试会在成员目录产生 53 个被 Git 忽略的嵌入输出。只运行消费者包也会生成适配器自身的测试嵌入文件。两种情况下均无需手工改动依赖源码。

上面的原样导出流程另从空目录实跑。只读检出在运行前后的文件集合和全部 299 个文件的 SHA-256 完全一致（排除 Git 管理目录）；`git -C baseline status --porcelain` 和 `git -C baseline diff` 输出均为空。编译输入目录的 299 个原始文件也逐一比对一致，新增的 53 个文件均为 Moon 生成物。

## 4. 干净检出复现

从可写空目录逐行执行。两次均从 GitHub 匿名克隆，目标目录事前不存在；首次运行计分牌前没有 `_build` 或 `.mooncakes`，每次使用独立的空构建缓存路径。两次检出的 HEAD 都等于第 1 节的完整 SHA。

```sh
git clone https://github.com/LP-XXX/moonmo.git moonmo-eval
cd moonmo-eval
git checkout fb030f6
moon version --all
moon run --target wasm-gc examples/scoreboard
```

| 命令 | 常规 PATH（秒） | 隐藏 Python/msgfmt（秒） |
| --- | ---: | ---: |
| `git clone https://github.com/LP-XXX/moonmo.git moonmo-eval` | 2.203400 | 2.365000 |
| `cd moonmo-eval` | 0.000128 | 0.000099 |
| `git checkout fb030f6` | 0.082700 | 0.074500 |
| `moon version --all` | 0.077900 | 0.070300 |
| `moon run --target wasm-gc examples/scoreboard` | 1.000300 | 1.077100 |
| **端到端壁钟** | **3.3671** | **3.5899** |

两次主链均为五条命令，均成功。总壁钟从发起克隆到收齐计分牌输出为止，包含冷启动编译、进程启动和记录开销。时长受网络、缓存与宿主负载影响。PowerShell 显示变音符或 emoji 乱码时可先执行 `chcp 65001`。

计分牌 stdout 按英语、法语、捷克语依次输出，每种语言由上到下读取一列，语种之间有一个空行。以 Python 标准库独立读取计分牌三个 MO 并按样例比分生成预期文本，逐字比较包含分隔空行的完整 stdout。两次各 12 行非空译文，差异均为 0 行。

| 顺序 | 英语 | 法语 | 捷克语 |
| --- | --- | --- | --- |
| 标题 | `Scoreboard` | `Tableau des scores` | `Výsledková tabule` |
| 主队 · 2 | `Home · 2 goals` | `Domicile · 2 buts` | `Domácí · 2 góly` |
| 客队 · 1 | `Away · 1 goal` | `Extérieur · 1 but` | `Hosté · 1 gól` |
| 胜方 | `Home wins` | `Victoire à domicile` | `Domácí vítězí` |

## 5. 全目标门禁与外部工具依赖

在常规 PATH 的同一干净检出上运行。测试摘要来自 Moon；native 编译器还会在 stderr 打印构建产物路径。

| 命令 | 摘要 | 退出码 | 秒 |
| --- | --- | ---: | ---: |
| `moon test --target native` | `Total tests: 105, passed: 105, failed: 0.` | 0 | 8.0378 |
| `moon test --target wasm` | `Total tests: 105, passed: 105, failed: 0.` | 0 | 6.1444 |
| `moon test --target wasm-gc` | `Total tests: 105, passed: 105, failed: 0.` | 0 | 5.9923 |
| `moon check --deny-warn` | `Finished. moon: ran 65 tasks, now up to date` | 0 | 1.7382 |
| `moon check --deny-warn --target native` | `Finished. moon: ran 49 tasks, now up to date` | 0 | 1.5037 |
| `moon check --deny-warn --target wasm` | `Finished. moon: no work to do` | 0 | 0.1211 |
| `moon check --deny-warn --target wasm-gc` | `Finished. moon: ran 49 tasks, now up to date` | 0 | 1.4675 |
| `moon fmt --check` | `Finished. moon: ran 66 tasks, now up to date` | 0 | 1.9995 |
| `moon run --target wasm-gc examples/duration -- fr 61` | `Durée · 1 heure · 1 minute` | 0 | 0.3078 |

三目标测试各 105/105，失败 0；默认与三个显式目标的 `--deny-warn` 均通过，Moon 诊断警告 0，格式差异 0。

第二个独立检出从 PATH 中移除了提供 `python`、`python3`、`msgfmt` 的目录。`where.exe` 对三者均返回 1。相同的五条命令全部成功；随后 native / wasm / wasm-gc 测试各 105/105，退出码均为 0，分别耗时 8.5237 / 7.0898 / 10.0072 秒。这些命令使用已提交的 MO 与黄金数据。上文生成独立对照文本的记录程序在受测子进程之外运行。

复现需要 Git 和 Moon 工具链，native 测试还需要可用的 C 工具链。公开克隆需要访问 GitHub。完整工作区会解析 `fs/` 的 `moonbitlang/x` 与 `adapters/moonpug/` 的 `moonbitstack/moonpug` 等依赖，首次构建需要可访问 Mooncakes 或事先填充本机包缓存。本机已有注册表包缓存；本次计时覆盖全新工作树的冷编译，没有测量空注册表缓存的首次下载时间。
