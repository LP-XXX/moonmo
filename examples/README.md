# 示例程序

在仓库根目录运行以下命令。示例自带 `.mo` 文件，无需安装 GNU gettext。

| 示例 | 命令 |
| --- | --- |
| 字节序、上下文、复数与 moonpug 模板 | `moon run --target wasm-gc examples/demo` |
| 从文件查询法语菜单项 | `moon run --target native examples/lookup -- fixtures/mo/fr_le.mo Open --context menu` |
| 阿拉伯语的六种复数形式 | `moon run --target wasm-gc examples/wasm` |
| 法语待办清单 | `moon run --target wasm-gc examples/todo -- fr --done README.md` |
| 捷克语计分牌 | `moon run --target wasm-gc examples/scoreboard -- cs home home` |
| 法语时长换算 | `moon run --target wasm-gc examples/duration -- fr 125` |

`todo`、`scoreboard` 和 `duration` 省略参数时会依次显示三种语言。使用 Node.js 24 时，可用 `--target js` 运行 `demo` 和 `wasm`。
