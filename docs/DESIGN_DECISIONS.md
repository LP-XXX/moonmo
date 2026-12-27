# 设计决策

## ADR-001 区分缺失键与显式空译文

GNU `msgfmt` 通常会略过未翻译的条目。其他工具生成的 MO 也可能明确存入空串。若把两者合并，界面可能重新显示原本应留空的文字。

`try_gettext` 对缺失键返回 `None`，对空译文返回 `Some("")`。`gettext` 只在缺失时回退到源文。上下文查询回退时只显示消息，不带上下文前缀。复数查询也保留选中槽位的空串。

在仓库运行 `moon run --target wasm-gc examples/demo`，比较第 2 步的 `Untranslated` 和 `blank`。[查询属性测试](../property_lookup_test.mbt)覆盖两种编码，[仓外接入验证](consumer-verification.md)还检查最终渲染的 HTML。

## ADR-002 普通查询命中复数条目时选择哪个槽

当 `plural(1)` 不为零时，GNU libintl 的普通查询返回第 0 槽，Python 的 `GNUTranslations` 返回 `plural(1)` 对应的槽。moonmo 采用 Python 的规则，使普通查询与数量为 1 的查询在槽位有效时一致。

[目录加载代码](../catalog.mbt)在加载期计算一次 `plural(1)` 并缓存选中的译文，普通查询无需重复求值。如果求值失败或槽位不存在，普通查询尝试第 0 槽。严格复数查询仍按实际数量求值并报告错误。

[复数属性测试](../property_plural_lookup_test.mbt)覆盖选槽与回退。[GNU 差分验证](oracle-diff.md)的 B1 用例为两边分别指定预期值。

## ADR-003 发布边界

应用可以自行决定文件来源和模板引擎。因此根模块只接收 `Bytes`，文件读取和 moonpug 适配器各自声明依赖，留在同一个 Git 工作区里做集成测试。

根目录的 `.moonignore` 只放行运行时、根模块单元测试和文档。生成的 `plural/samples_test.mbt` 含上游规则样本，仅在仓库运行。可用 `moon package --list` 核对实际清单。适配器接入方式见 [API 参考](api.md)。

## ADR-004 区分测试输入与可分发内容

原创测试消息和译文随仓库提供。复数表达式的来源单独列入[第三方说明](../THIRD_PARTY_NOTICES.md)。外部译文仅用于验证，仓库保存上游清单和结果摘要，CI 按清单取回七份目录。应用自己的 MO 也可以在本机用 `python scripts/verify_external_mo.py --mo PATH` 核对。
