# moonmo 答辩讲稿

配合 README 的六步演示，先用法语说明一次查找，再用俄语和波兰语解释复数，最后展示机器怎样核对结果。

## 第一步：给同一个调用传两种字节序

“应用把 MO 的字节交给 Catalog。文件可能来自磁盘，也可能像今天的 Wasm 演示这样嵌在程序里。核心只依赖 MoonBit 标准库；读文件和模板回调各在独立模块。”

让评委看第一步的 LE 和 BE 两行。MO 的头是 28 字节，由七个 32 位无符号整数组成：

| 字节偏移 | 字段和加载时的检查 |
| --- | --- |
| 0、4 | 魔数决定字节序。磁盘字节 `DE 12 04 95` 为小端，`95 04 12 DE` 为大端；随后读取 revision，只接受 0.0 |
| 8、12、16 | 条目数 N、原文表起点 O、译文表起点 T。每张表有 N 对长度与偏移，相同行号配成一条消息 |
| 20、24 | 哈希表的槽数和偏移。槽数为零合法，有槽时校验整张表的范围 |

“描述符的长度不含最后一个 NUL。先把偏移和长度升到 UInt64，再检查末端严格小于文件长度，并在那个位置核对零字节。这样即使文件给出接近 32 位上限的偏移，加载器也能报出位置。”

原文遇到首个 NUL 就得到查找键；例如 `lamp\0lamps` 用 `lamp` 查。上下文留在键里，如 `menu\x04Open`。加载时按无符号字节检查键严格递增，查询时二分，最多做 O(log N) 次键比较。因此 GNU 无哈希表目录走同一条查询路径。对版本、字符集或损坏数据的拒绝都在加载期给出具体错误。[读取器](../mo/reader.mbt) · [解析与排序](../mo/mo.mbt) · [Catalog](../catalog.mbt)

## 第二步：为什么界面上有意留空的文字不会又出现

“看 `Untranslated`。原 PO 里有它，但 GNU msgfmt 省掉了未翻译项，所以严格查询得到 `None`，界面显示源文。再看 `blank`。合成 MO 的原文表里有这个键，译文长度为零，所以结果是 `Some("")`，界面保留空白。复数译文中两个相邻的 NUL 也能保留一个空槽。”

拿 `Open` 做对照。菜单动作译为 `Ouvrir la carte`，状态译为 `Carte ouverte`。两个键的上下文前缀不同。查不到时，`pgettext` 只显示源文；复数源文按数量是否等于 1 选单复数。另一个特殊键是空消息 ID，它对应原始元数据头。[查询测试](https://github.com/LP-XXX/moonmo/blob/main/fixtures/queries_test.mbt) · [显式空译文夹具](https://github.com/LP-XXX/moonmo/blob/main/fixtures/README.md)

## 第三步：为什么同一个 21 得到两个索引

“俄语按个位和末两位分支，21 落在索引 0；波兰语只有数量等于 1 才走第一支，21 落在索引 2。演示中显示的索引由目录自己的 Plural-Forms 算出。”

加载目录时，词法器读出整数、变量和运算符，递归下降解析器按优先级建立 AST。由紧到松依次为原子和括号、一元 `!`、乘除余、加减、关系比较、相等比较、逻辑与、逻辑或、三元条件。同级二元算符左结合。三元右结合，例如 `a ? b : c ? d : e` 的后半段是一棵完整的条件子树（字母在这里表示子表达式）。

求值器使用跨目标位宽一致的 UInt64。以 `n != 0 && 10 / n > 1` 为例，n 为 0 时直接得到假；`?:` 也只访问选中的分支。解析的嵌套与树高上限是 64，求值每次最多访问 4,096 个节点。严格查询分别报告除零、索引超出 nplurals、合法索引对应的译文槽缺失。缺少复数声明时使用 `n != 1`；声明本身有语法错误会导致加载失败。[解析器](../plural/parser.mbt) · [求值器](../plural/eval.mbt) · [语言采样](../plural/samples_test.mbt)

## 第四步：模板切换语言时做了什么

“我们只编译一次模板。回调闭包读取当前的 Catalog 引用，切换引用后重新渲染，英语和俄语各自选择对应的复数槽。moonpug 给的数量是可选 Int32，我们先判断负数；负数返回 None，模板自行按源文渲染。这个判断放在转为 UInt64 之前。” [适配器](https://github.com/LP-XXX/moonmo/blob/main/adapters/moonpug/adapter.mbt) · [模板测试](https://github.com/LP-XXX/moonmo/blob/main/adapters/moonpug/adapter_test.mbt)

## 最后两步：两份一样的输出，怎样判断它们也算对了

“Native 和 wasm-gc 各自读取同一批 MO，按固定顺序执行同一份查询清单，写 UTF-8 JSON。脚本直接比较两个文件的字节。接下来三个目标各跑 107 项测试，其中一项重新计算全部黄金行，逐条核对结果值。”

“实时 Oracle 又多走一步。输入由 GNU msgfmt 和指定的合成夹具提供，Python GNUTranslations 独立产生普通语义期望。每个目标的 17,646 行中，17,612 行按 Python 判定，34 行按 SPEC 判定更严格的加载或查询行为。举例说，乱序表会破坏二分查找的前提，moonmo 必须拒绝它。这 34 行的 Python 实际表现也记在黄金文件里。现场没有 Python 时，仍可展示入库断言和字节比较。”

若评委追问 GNU 和 Python 的差异，可举非标准公式让 `plural(1) != 0` 的例子。普通 `gettext` 查一个复数键时，本项目优先选 Python 的 `plural(1)`，索引无效或槽缺失时再尝试槽 0。GNU libintl 的普通查询直接取第一槽。[黄金数据及方法](oracle-diff.md) · [严格错误测试](https://github.com/LP-XXX/moonmo/blob/main/fixtures/query_errors_test.mbt)

## 答辩交接包：三道必考可实演题

本节的源码行号与输出均在候选工作树 `a50d54d` 上**实测复核**（2026-12-12）；若后续提交改动这些文件，须重新测量行号。三次实演的原始输出存仓外 `moonmo-evidence/T11/`。

### 题① 显式空译文与缺失键如何走到不同输出

- **源码位置**：契约见 `SPEC.md:155–160`（三种语义表）；`catalog.mbt:189` `Catalog::try_gettext` 保留零长度译文为 `Some("")`、缺失返回 `None`；`catalog.mbt:205–206` `Catalog::gettext` 用 `unwrap_or(msgid)` 回退。可重复断言在 `property_lookup_test.mbt:1840`（`test "T1A P15 …"`），直接断言段在 `:1908–1919`。
- **现场实演**：

```powershell
moon run --target wasm-gc examples/demo
moon test --target wasm-gc . --filter 'T1A P15*'
```

- **实测输出**（退出码均 0）：demo 打印 `Untranslated -> None -> Untranslated` 与 `blank -> Some("") -> ""`；属性用例输出 `T1A_COUNT|P15-lookup|seed=…|executed=426` 与 `Total tests: 1, passed: 1, failed: 0.`。注：`examples/demo` 在起点 `aa0351c` 已存在（用 `git rev-parse <commit>:examples/demo/main.mbt` 比对四个提交可见 blob 相同），T1A 净增的是 P15 等性质测试，demo 只作实演入口。
- **证据**：`T11/demo_wasm_gc.out.txt`、`T11/test_t1a_p15.out.txt`。

### 题② 普通查询命中复数键为何依 Python `plural(1)` 语义而不是 GNU 第 0 槽

- **源码位置**：`SPEC.md:162` 写明选择 Python Oracle；`catalog.mbt:85` `Catalog::from_bytes` 装载期在 `:96` 求 `eval_index(1)`，`:104` 的 `Forms(forms, forms.get(singular_index).unwrap_or(forms[0]))` 保存选定槽并在缺槽时回落槽 0；`:189` 的查询只读该缓存。性质用例 `property_plural_lookup_test.mbt:648`；预登记差异 B1 在 `scripts/gnu_consumer_probe.py:975` 起。
- **现场实演**：

```powershell
moon test --target wasm-gc . --filter 'T1B B3 ordinary lookups*'
```

- **三消费者短演示**（同一份 MO 交给 GNU、Python 与 moonmo；把 `tools` 指向本机 GNU bin 目录；实测退出 0，输出 `GNU APPLE_ZERO Python APPLE_ONE moonmo APPLE_ONE`）：

```powershell
@'
import gettext, io, os, pathlib, runpy, subprocess, tempfile
p = runpy.run_path("scripts/gnu_consumer_probe.py")
case = next(c for c in p["case_definitions"]() if c["id"] == "B1")
data = p["payload_bytes"](case["payload"][1]())
with tempfile.TemporaryDirectory() as work:
    tools = pathlib.Path(os.environ["TEMP"]) / "moongettext-tools-1.0" / "bin"
    gnu = p["Gnu"](tools/"msgfmt.exe", tools/"gettext.exe", tools/"ngettext.exe", work, print)
    mo = gnu.install(data)
    actual = gnu.query(("gettext", "apple"))
    assert actual["rc"] == 0
    py = gettext.GNUTranslations(io.BytesIO(data)).gettext("apple")
    mb = subprocess.check_output(["moon", "run", "--target", "native", "examples/lookup", "--", str(mo), "apple"], text=True).strip()
    print("GNU", actual["text"].decode(), "Python", py, "moonmo", mb)
    assert (actual["text"], py, mb) == (b"APPLE_ZERO", "APPLE_ONE", "APPLE_ONE")
'@ | python -B -
```

- **实测输出**：T1B 用例 `Total tests: 1, passed: 1, failed: 0.`；三消费者行如上。
- **证据**：`T11/test_t1b_b3.out.txt`、`T11/b1_three_consumers.out.txt`。

### 题③ 如何从 opt1 数据得出「本次未分辨方向」

- **判据**：`bench/PROTOCOL.md:32` 规定用配对差（装载 A−B，查询与页面 B−A）并分别计正/零/负，**至少九个严格同号**才算稳定；单侧 CV 只描述离散度。表行 `docs/perf-opt1-2026-12-03.md:21`；受测库与驱动登记在 `bench/results-opt1/collection.json`（库 `7a82617e2747f9d2c1f2f7eb0872ba531a4f7a5c`、驱动 `170214dbae0abf600b04350c356b8171c1b7a2cc`），数据归档提交 `27e425da18188eb4a58634e1f16e898f6b3fe485`。本轮不重新采样，只对同一批原始行重算。
- **现场实演**：

```powershell
@'
import json, statistics as s
from pathlib import Path
rows = [r for r in map(json.loads, Path("bench/results-opt1/raw.jsonl").read_text().splitlines())
        if (r["backend"], r["catalog_id"], r["scenario"]) == ("native", "simple", "query_plain")]
assert len(rows) == 20 and all(r["exit_code"] == 0 for r in rows)
side = {lib: {r["pair_id"]: r["elapsed_ns"] / r["batch_ops"] for r in rows if r["lib"] == lib}
        for lib in ("moonmo", "yan")}
a, b = side["moonmo"], side["yan"]
assert len(a) == 10 and a.keys() == b.keys()
d = [b[i] - a[i] for i in a]
print(f"moonmo={s.median(a.values()):.6f} yan={s.median(b.values()):.6f} ns/op")
print(f"paired={s.median(d):+.6f} signs={sum(x>0 for x in d)}/{d.count(0)}/{sum(x<0 for x in d)}")
print(f"moonmo sample CV={100*s.stdev(a.values())/s.mean(a.values()):.6f}%")
'@ | python -B -
```

- **实测输出**（退出 0）：`moonmo=23.744728 yan=22.985268 ns/op`、`paired=+1.230963 signs=6/0/4`、`moonmo sample CV=19.435796%`。6/0/4 未达 9/10 门槛，故结论是「本次未分辨出稳定方向」。
- **证据**：`T11/opt1_recompute.out.txt`。

### 签收边界

- 本节只能签「**答辩材料与实演入口已备妥**」（2026-12-12）。
- **交接参赛者本人**：标准⑥的本人解释确认、`DECLARATION-FACTS.md` 的本人待办（飞书报名、群昵称 `LP-XXX`、本人手写一页申报书）均由本人完成，当前未勾选。不得由代理签收标准⑥。
- 未触发项一行：T6 触发门槛未命中、T7 可选未启动。
