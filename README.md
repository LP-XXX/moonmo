# moonmo

[English](README-en.md)

moonmo 在 MoonBit 应用里读取 GNU gettext 的 `.mo` 文件，按消息、上下文和数量查找译文。

## 主要功能

- 从 `Bytes` 加载大端或小端的 MO 0.0 文件，支持 UTF-8。
- 同一个 `Open` 在菜单和状态栏里可以有不同的译文。
- 按译文文件里的 `Plural-Forms` 规则选择复数形式。
- 找不到译文时返回原文，也可以单独判断译文是否存在。

核心用纯 MoonBit 编写，没有第三方依赖。Python 仅用于测试验证。

## 安装

已有项目直接运行 `moon add LP-XXX/moonmo`。从头试用可以这样建一个应用。

```sh
moon new myapp
cd myapp
moon add LP-XXX/moonmo
```

将 `cmd/main/moon.pkg` 替换为以下内容。

```moonbit
import {
  "LP-XXX/moonmo",
}

pkgtype(kind: "executable")
```

## 最小示例

先用空翻译目录看看缺少译文时会输出什么，无需准备 `.mo` 文件。
将 `cmd/main/main.mbt` 替换为以下内容。

```moonbit
fn main {
  let cat = @moonmo.Catalog::empty()
  println(cat.gettext("Open"))
  for n in [1UL, 2UL] {
    let unit = cat.ngettext("file", "files", n)
    println("\{n} \{unit}")
  }
}
```

在 `myapp` 目录运行。

```sh
moon run --target wasm-gc cmd/main
```

输出

```text
Open
1 file
2 files
```

有了 `.mo` 文件后，把它读成 `Bytes`，用 `@moonmo.Catalog::from_bytes(bytes)` 加载，查询方式不变。

## 示例程序

在仓库根目录运行 `moon run --target wasm-gc examples/demo`，可以看到法语里两种不同的 `Open` 译文，其他用法见[示例目录](https://github.com/LP-XXX/moonmo/tree/main/examples)。

## API 速览

[入门教程](https://github.com/LP-XXX/moonmo/blob/main/docs/tutorial.md) · [完整 API 参考](https://github.com/LP-XXX/moonmo/blob/main/docs/api.md)

| 方法 | 用途 |
| --- | --- |
| `Catalog::from_bytes` / `Catalog::empty` | 加载译文或创建空翻译目录 |
| `gettext` / `pgettext` | 按消息查找，后者还需传入上下文 |
| `ngettext` / `npgettext` | 按 `UInt64` 数量选词，后者还需传入上下文 |
| `try_gettext` / `try_pgettext` | 区分未收录的 `None` 和空译文 `Some("")` |
| `try_ngettext_checked` / `try_npgettext_checked` | 查询复数译文，规则求值失败或缺少对应形式时抛错 |
| `metadata()` / `plural_rule()` | 查看目录头和复数规则 |

## 开发

在仓库根目录用 `moonc 1.0.0-rc3` 或更高版本运行 `moon test --target native`。
[CI](https://github.com/LP-XXX/moonmo/actions/workflows/ci.yml) 覆盖 native、wasm、wasm-gc 和 js。

在仓库根目录运行 `moon bench --target native --release examples/todo`，分别测量从内存加载法语目录和 `gettext("Checklist")` 命中查询的耗时。

## 许可证

[Apache-2.0](LICENSE) · [第三方来源说明](THIRD_PARTY_NOTICES.md)
