# 用法语目录翻译同一个 Open

准备好 `moonc 1.0.0-rc3` 或更高版本，在本仓库根目录运行下面的命令。
示例自带编译好的翻译文件，无需安装 GNU gettext。在自己的项目中使用时，先按 [README](../README.md#安装) 安装根包。

```sh
moon run --target wasm-gc examples/demo
```

## 1. 从文件得到目录

[示例的 moon.pkg](../examples/demo/moon.pkg) 用 `embed-fr` 规则把 `fixtures/mo/fr_le.mo` 嵌入为 `Bytes` 类型的 `fr`。
[main.mbt](../examples/demo/main.mbt#L20-L35) 用 `let french = @moonmo.Catalog::from_bytes(fr)` 加载它。
输出第一段中，`LE` 和 `BE` 分别对应小端和大端文件，两个目录都有 6 条记录。

## 2. 用上下文区分菜单和状态

`french.pgettext("menu", "Open")` 查询菜单动作。把第一个参数换成 `"status"`，就能读到描述当前状态的译文。
在输出第二段对照下面四行。

```text
  menu / Open -> Ouvrir la carte
  status / Open -> Carte ouverte
  Untranslated -> None -> Untranslated
  blank -> Some("") -> ""
```

法语目录没收录 `Untranslated`，所以 `try_gettext` 返回 `None`，`gettext` 返回原文。
最后一行来自专门测试空译文的目录。`blank` 已收录，查询保留空字符串。

## 3. 预测复数形式

看第三段的 `fr` 列。法语目录的规则是 `n > 1`，因此 0 和 1 都选第 0 项 `lanterne`，2 选第 1 项 `lanternes`。
试着在创建 `french` 后加一行 `println(french.ngettext("lamp", "lamps", 0))`，重新运行并与[示例中的严格查询](../examples/demo/main.mbt#L43-L52) 对照。
第四段演示如何让同一份模板切换语言。更多查询和错误处理见 [API 参考](api.md)。
