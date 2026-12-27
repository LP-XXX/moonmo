# 从两个词条开始使用 moonmo

在本仓库的干净克隆根目录打开 Bash（Windows 可用 Git Bash），按顺序执行。需要 MoonBit 工具链（`moonc >= 1.0.0-rc3`）与 native 目标的 C 工具链；不需要 Python、Node.js 或 GNU gettext，第 1 步里重新编译译文的那条 `msgfmt` 是可选的。工作区首次解析依赖时需要能访问注册表，或本机已有包缓存。下面的预期输出只列程序的标准输出；命令退出码非零即失败。

## 1. 准备一份最小法语目录

待办示例的 `fr.po` 除了 UTF-8 和复数规则头，只有两个词条：标题 `Checklist` 和带占位符的剩余任务数。先把它和已由 GNU msgfmt 编译的 `fr.mo` 复制到练习目录。这个目录放在已有的 `examples/lookup` 模块下，可以直接使用它声明的文件适配器依赖。

```bash
mkdir -p examples/lookup/lesson/locale
cp examples/todo/locale/fr.{po,mo} examples/lookup/lesson/locale/
grep '^msgid' examples/lookup/lesson/locale/fr.po
```

```text
msgid ""
msgid "Checklist"
msgid "{n} task left"
msgid_plural "{n} tasks left"
```

第一项是目录头。如果想重新编译译文，安装 GNU gettext 后可执行下面这一条。成功时没有标准输出。直接使用上一步复制的 MO 也能完成后续练习。

```bash
msgfmt --endianness=little -o examples/lookup/lesson/locale/fr.mo examples/lookup/lesson/locale/fr.po
```

## 2. 加载 MO 并查询普通译文

创建一个 Native 可执行包。`load_catalog_from_file` 读入字节并调用核心的 `Catalog::from_bytes`。练习包建在仓库内，`fs` 由本仓库的 `moon.work` 作为工作区成员解析，不需要额外 `moon add`；仓库外消费 `fs` 的办法见 README 的「独立消费者接入」。练习对已知文件使用 `try!`，应用若接收用户提供的文件，可以像查词示例一样捕获加载错误。所有运行命令的当前目录都是仓库根目录。[查词示例](https://github.com/LP-XXX/moonmo/blob/main/examples/lookup/main.mbt)

```bash
cat > examples/lookup/lesson/moon.pkg <<'EOF'
import {
  "LP-XXX/moonmo/fs",
}
pkgtype(kind: "executable")
EOF
cat > examples/lookup/lesson/main.mbt <<'EOF'
fn main {
  let cat = try! @fs.load_catalog_from_file("examples/lookup/lesson/locale/fr.mo")
  println(cat.gettext("Checklist"))
}
EOF
moon run --target native examples/lookup/lesson
```

```text
Liste de tâches
```

## 3. 让目录选择单复数

将入口替换为下面的循环。`ngettext` 接受单数键、复数源文以及数量，返回选中的翻译。`{n}` 是这份 PO 约定的占位符，由应用替换。法语头部使用 `plural=(n > 1)`，因此 0 和 1 选同一个槽。

```bash
cat > examples/lookup/lesson/main.mbt <<'EOF'
fn main {
  let cat = try! @fs.load_catalog_from_file("examples/lookup/lesson/locale/fr.mo")
  for n in [0, 1, 2] {
    let label = cat.ngettext("{n} task left", "{n} tasks left", n.to_uint64())
    println(label.replace(old="{n}", new=n.to_string()))
  }
}
EOF
moon run --target native examples/lookup/lesson
```

```text
0 tâche restante
1 tâche restante
2 tâches restantes
```

## 4. 在同一进程里切换语言

加入英文目录，按用户选择的语言换用对应的 Catalog。下面用固定顺序模拟连续两次选择。同一条查询在两种语言下都会取数量 0，可以看到复数规则也随目录切换。

```bash
cp examples/todo/locale/en.mo examples/lookup/lesson/locale/
cat > examples/lookup/lesson/main.mbt <<'EOF'
fn main {
  for lang in ["fr", "en"] {
    let path = "examples/lookup/lesson/locale/" + lang + ".mo"
    let cat = try! @fs.load_catalog_from_file(path)
    println(cat.gettext("Checklist"))
    println(cat.ngettext("{n} task left", "{n} tasks left", 0).replace(old="{n}", new="0"))
  }
}
EOF
moon run --target native examples/lookup/lesson
```

```text
Liste de tâches
0 tâche restante
Checklist
0 tasks left
```

## 5. 观察缺失翻译如何回退

法语目录里没有 `Archive` 和 `file`。`gettext` 返回原文，`ngettext` 对缺失项在数量等于 1 时返回单数源文。因此，同一份法语目录对缺失项在数量 0 时返回英文复数。要单独判断是否命中，可使用 `try_gettext`，缺失时返回 `None`。注意「缺失」和「显式空译文」是两种结果：若目录收了一条长度为零的译文，`try_gettext` 返回 `Some("")`，便捷接口返回空串而不是回退源文；`fixtures/malformed/explicit_empty_le.mo` 就是这种目录。

```bash
cat > examples/lookup/lesson/main.mbt <<'EOF'
fn main {
  let cat = try! @fs.load_catalog_from_file("examples/lookup/lesson/locale/fr.mo")
  println(cat.gettext("Archive"))
  for n in [0, 1, 2] {
    println(n.to_string() + " " + cat.ngettext("file", "files", n.to_uint64()))
  }
}
EOF
moon run --target native examples/lookup/lesson
```

```text
Archive
0 files
1 file
2 files
```

## 下一步

上面五步只用到一个目录。接下来按目的选入口：

- 只想看效果：`moon run --target wasm-gc examples/demo`，见 [README 的仓库演示](../README.md#运行仓库演示)；
- 要在自己的项目里消费：注册表路线 `moon add LP-XXX/moonmo`，本地路线把检出写进消费者的 `moon.work`，见 README 的「独立消费者接入」与[是否发布的边界说明](api.md)；本地路线的消费者仍要在自己的 `moon.mod` 里用带版本的 `import` 声明 `LP-XXX/moonmo`（要用文件适配器就再加 `LP-XXX/moonmo/fs`），版本按工作区成员解析；
- 要跑完整回归：`bash scripts/verify_all.sh`（或 `.ps1`），见 README 的「维护者完整回归」；
- 字段、错误分类与两个适配包见 [API 参考](api.md)。
