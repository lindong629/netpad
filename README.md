# NetPad — 网络工程师的 Notepad++（macOS / Windows）

一个面向网络工程师的纯文本编辑器，专注于设备配置、日志与脚本的查看和批量修改：高亮、按列改、按行改，不联网、不加载大插件。

> 从 0.9.19 起，macOS 版为原生 **Swift + AppKit** 实现（源码在 `macos/`，无需 Python）；Windows 版仍使用 Python + PyQt6 + QScintilla。

---

## 1. 当前实现的功能

### 文本编辑（对齐 Notepad++ 的核心体验）

| 功能 | 说明 |
| --- | --- |
| 多标签页 | 可拖动排序、双击/中键关闭、标签显示未保存标记 |
| 鼠标落点 | 普通模式点击行末右侧空白，光标只落在最后一个字符之后；列块模式 / Alt 拖动才进入虚拟列 |
| 页签右键 | 重命名磁盘文件、打开当前目录、复制文件路径；未保存的新文件自动禁用路径相关项 |
| 行号 / 当前行高亮 / 括号匹配 | 双击行号区域可加书签（F2 跳转） |
| 代码折叠 | Python / YAML / Shell 等内置词法器支持折叠 |
| 撤销 / 重做 | Scintilla 原生多级撤销，`Ctrl+Z / Ctrl+Shift+Z` |
| 复制行 / 删除行 / 剪切行 | `Ctrl+D` / `Ctrl+Shift+K` / `Ctrl+L` |
| 上下移动行 / 合并行 | `Ctrl+Shift+↑↓` / `Ctrl+J` |
| 行注释切换 | `Ctrl+/`，按当前语言自动用 `#`、`!` 或 `//` |
| 大小写转换 | `Ctrl+Shift+U` 大写、`Ctrl+U` 小写、菜单可首字母大写 |
| 行尾/行首空白清理 | `Ctrl+Shift+T` |
| Tab ↔ 空格互转 | 按设置的 Tab 宽度整档转换 |
| 自动换行 | 视图菜单 / 工具栏按钮 / `Ctrl+Alt+W` 一键开关，状态记忆 |
| 缩放 | `Ctrl+=` / `Ctrl+-` / `Ctrl+0`，也支持 `Ctrl+滚轮` |
| 单词补全 | 输入 2 个字符自动弹出，`Ctrl+Shift+空格` 手动触发 |
| 打印 | `Ctrl+P`，走系统打印对话框 |
| 拖放打开 | 把文件拖进窗口即可 |
| 外部修改检测 | 窗口重新激活时检查磁盘上的文件变化并提示重载 |
| 会话恢复 | 下次启动自动打开上次的标签页（可关闭） |
| 窗口位置 | 首次启动居中显示；之后记住关闭前的窗口位置与大小 |
| 退出不丢改动 | 没保存也能直接关，改动存进备份目录，下次启动原样恢复并保持“未保存 •” |

### 查找 / 替换

- 停靠在窗口底部的查找面板：查找、替换、全部替换、计数
- 支持 `区分大小写`、`全字匹配`、`正则表达式`、`在选区中`、`循环查找`
- 正则采用 Scintilla 的 C++11（ECMAScript）引擎，支持分组，替换串用 `\1 \2` 反向引用
- `F3 / Shift+F3` 快速跳转，`Esc` 关闭面板

### 列编辑（Notepad++ 的看家功能，重点复现）

| 操作 | 方式 |
| --- | --- |
| 矩形列选区 | **Alt / Option + 鼠标拖动**（与 Notepad++ 一致） |
| 列块模式 | `Ctrl+Shift+A` 或工具栏「列块模式」，开启后直接拖动就是选列 |
| 键盘扩展列选区 | `Alt+Shift+方向键 / Home / End` |
| 列选区左侧/右侧批量插入文本 | 列工具菜单 |
| 删除列选区 | 列工具菜单 |
| 替换整块列选区 | 列工具菜单 |
| 用字符填充列选区 | 列工具菜单（例如整块填 `#`） |
| 复制列选区文本 | `Ctrl+Shift+C`，按行粘贴得到纵向文本 |
| **列选区转多光标** | `Ctrl+Shift+M`：转成每行一个光标，之后输入的文字会同时写进每一行 |
| 多光标加点 | `Ctrl + 鼠标左键` 增加一个光标 |
| 列选区缩进 | 选中列后直接按 `Tab` / `Shift+Tab`（Scintilla 原生支持） |

### 行工具（处理导出的配置、日志、清单特别顺手）

- 排序（升序 / 降序，`Ctrl+Alt+1/2`）
- 删除重复行（`Ctrl+Alt+3`）
- 反转行顺序
- 删除空行（`Ctrl+Alt+4`）
- 批量添加行号（可设起始编号、补零位数）
- 批量加前缀 / 后缀
- 选中多行后在行末统一追加文本（默认自动补一个空格，空白行跳过，`Ctrl+Shift+E`）
- 只保留 / 删除包含关键字的行
- 按 `=`、`:` 或空格对齐（把零散的 `key = value` 排整齐）

### 选中文字大小写转换

选中文字后，可以用三种方式一键转换：

- 工具栏“转大写 / 转小写”按钮
- 右键菜单“转为大写 / 转为小写”
- 快捷键 `Ctrl/⌘+Shift+U` / `Ctrl/⌘+U`

转换后会保留选区，便于继续操作；整次转换可一次撤销。中文、数字和符号不受影响。

### 多行/多光标粘贴

- 列选区里粘贴：剪贴板一行会填满整列；多行会按行依次填进选中的各行
- 多光标状态粘贴：多行文本按光标从上到下依次分配，一行文本会同时填到所有光标
- 普通流式选区仍按原生方式整体替换，不受影响

### JSON 工具

- 格式化 JSON（`Ctrl/⌘+Alt+J`）：按当前 Tab 宽度缩进，中文保持原样，不转成 `\uXXXX`
- 压缩 JSON（`Ctrl/⌘+Alt+M`）：压成单行
- 有选区时只处理选中的 JSON，没有选区处理整个文档
- 严格校验：注释、尾逗号、重复键、`NaN` 都会提示错误并保持原文不变

### 语法高亮

| 语言 | 词法器 |
| --- | --- |
| Python | QScintilla 原生（含 f-string、装饰器、折叠） |
| YAML | QScintilla 原生（含折叠） |
| Shell / Bash | QScintilla 原生（变量、关键字、here-doc） |
| **Network** | 统一自研词法器：合并 Cisco IOS、华为 VRP、H3C Comware 的段关键字与命令 |
| 附加 | JSON、XML/HTML、INI/配置文件、日志、SQL、Markdown、批处理、C/C++、Diff |

语言识别顺序：扩展名 → 内容特征（Cisco/华为/H3C 品牌词与命令组合、`sysname`、`port link-mode`、INI 段落）→ 纯文本。三种设备配置统一识别为 `Network`。
识别不准时，可以直接在工具栏的语言下拉框或「语言」菜单里改。

### 未保存内容也不会丢（Notepad++ 的会话快照）

- 直接关窗口、`⌘Q` 退出都不再拦截，改过的缓冲区会写成备份文件
- 下次启动自动把这些缓冲区按原路径、编码、换行符、语言、光标位置还原，标签上仍有 `•`
- 运行中每 20 秒也会自动快照一次，崩溃/断电后同样能恢复
- 备份位置：`~/Library/Application Support/NetPad/backups/`（Windows 在 `%APPDATA%\NetPad\backups`）
- 保存后备份自动清理；想退回“关闭时询问是否保存”，把设置里的「退出时保留未保存内容」取消勾选

### 编码与换行符

- 打开自动识别：UTF-8（含 BOM）、UTF-16、GB18030/GBK、Big5，兜底 Latin-1
- 状态栏显示当前编码与换行符，保存时按当前设定写回
- 「文档编码」「换行符」菜单可随时切换（GBK 配置、CRLF 的 Windows 导出都能处理）

### 外观

- 浅色 / 深色两套主题；浅色界面按 Sublime Text 默认浅色 UI 的中性灰（#EBEDEF 底、白色编辑区、细灰分隔线），深色保留豆包风格；标签栏参考 Sublime Text 的扁平页签（无圆角、页签紧贴、选中底部强调线），每个标签带常显关闭键，语言下拉框带独立箭头，深浅色各配一套图标
- 字体、字号、Tab 宽度、是否用空格、行号、折叠、缩进参考线等均在「设置」里可调

---

## 2. 直接运行（开发模式）

### macOS 原生版

```bash
cd netpad_app/macos
./build.sh
open build/NetPad.app
```

需要 Xcode Command Line Tools；最低 macOS 13，按当前机器架构编译。

### Windows / Python 版

```bash
cd netpad_app
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt      # Windows 用 .venv\Scripts\python
.venv/bin/python main.py
```

Windows 版需要 Python 3.9+。

---

## 3. 打包成独立程序

### macOS（生成原生 NetPad.app）

```bash
cd netpad_app/macos
./build.sh
```

产物：`netpad_app/macos/build/NetPad.app`，双击即可运行，可拖进「应用程序」。
首次打开若被 Gatekeeper 拦截：右键 → 打开，或执行
`xattr -dr com.apple.quarantine dist/NetPad.app`。

### Windows（生成单文件 NetPad.exe）

把 `netpad_app` 整个目录复制到 Windows 机器（需要 Python 3.9+），双击：

```bat
build_windows.bat
```

产物：`netpad_app\dist\NetPad.exe`，可以直接发给同事，无需安装 Python。

> 打包脚本已带 `assets`（图标、示例）与 `samples`，程序内菜单「关于」可确认版本。

---

## 4. 快捷键一览（程序内 `F1` 也能看）

| 快捷键 | 功能 |
| --- | --- |
| `Ctrl/⌘+N` / `Ctrl/⌘+O` / `Ctrl/⌘+S` | 新建 / 打开 / 保存 |
| `Ctrl/⌘+W` | 关闭当前标签页 |
| `Ctrl/⌘+F` / `Ctrl/⌘+H` | 查找 / 替换 |
| `F3` / `Shift+F3` | 查找下一个 / 上一个 |
| `Ctrl/⌘+G` | 转到行 |
| `Ctrl/⌘+D` | 复制当前行 |
| `Ctrl/⌘+Shift+K` | 删除当前行 |
| `Ctrl/⌘+L` | 剪切当前行 |
| `Ctrl/⌘+Shift+↑↓` | 上移 / 下移行 |
| `Ctrl/⌘+J` | 合并行 |
| `Ctrl/⌘+Shift+E` | 在选中行末统一追加文本 |
| `Ctrl/⌘+Alt+J` | 格式化 JSON |
| `Ctrl/⌘+Alt+M` | 压缩 JSON |
| `Ctrl/⌘+/` | 行注释切换 |
| `Ctrl/⌘+Shift+A` | 列块模式 |
| `Alt/Option + 拖动` | 矩形列选区 |
| `Alt+Shift+方向键` | 键盘扩展列选区 |
| `Ctrl/⌘+Shift+M` | 列选区转多光标 |
| `Ctrl/⌘+Shift+C` | 复制列选区 |
| `Ctrl/⌘+Shift+U` / `Ctrl/⌘+U` | 转大写 / 转小写 |
| `Ctrl/⌘+Alt+W` | 自动换行 开 / 关（也可点工具栏按钮） |
| `Ctrl/⌘+Shift+T` | 去除行尾空白 |
| `Ctrl/⌘+= / - / 0` | 放大 / 缩小 / 复位 |
| `F11` | 全屏 |
| `Ctrl/⌘+F2` / `F2` | 切换书签 / 下一个书签 |

macOS 下 Qt 会把 `Ctrl` 映射为 `⌘`，符合 Mac 习惯；`Alt` 对应 `Option`。

---

## 5. 目录结构

```
netpad_app/
├── main.py                 # 启动入口（含 NETPAD_SCREENSHOT 截图开关）
├── netpad/
│   ├── mainwindow.py       # 主窗口、菜单、工具栏、标签、会话、编码
│   ├── editor.py           # 编辑控件：矩形列选区、多光标、行/列操作、主题
│   ├── lexers.py           # 语言注册表、Network 统一词法器、自动识别
│   ├── finder.py           # 查找替换面板
│   ├── docio.py            # 编码探测、换行符识别、读写
│   └── theme.py            # 浅色/深色配色 + QSS
├── assets/                 # 应用图标（png / icns / ico）
├── samples/                # 示例：Network（Cisco/华为/H3C）配置，Python/YAML/Shell
├── netpad.spec             # PyInstaller 打包配置（mac 出 .app，Win 出单文件 exe）
├── build_macos.sh          # macOS 一键打包
├── build_windows.bat       # Windows 一键打包
├── requirements.txt
└── README.md
```

---

## 6. 已知限制

- Network（Cisco / 华为 / H3C 合并）使用自研词法器，**不做代码折叠**（配置本身层级浅，影响不大）；Python/YAML/Shell 有折叠。
- 正则基于 Scintilla 的 C++11 引擎：分组、`\d`、`|`、量词可用；Python 特有的 `(?P<name>)`、lookaround 不支持。
- 超大文件（> 几十 MB）建议用系统工具查看；本编辑器面向配置、脚本、日志片段。
- 会话快照保存在本机应用数据目录，不会上传；换机器不会带走未保存的缓冲区。
- 没有宏录制、插件系统、FTP 同步等 Notepad++ 的扩展能力——这些是刻意砍掉的。

如果需要继续加：多光标列粘贴、十六进制视图、SSH 直连抓配置、配置比对（Diff 双栏）、按关键字给配置生成目录树，都可以在这个代码基础上加。


## 跨平台自动构建

仓库已配置 GitHub Actions：推送 `v*` 标签会同时在 `windows-latest` 和 `macos-latest` 上打包：

- Windows：单文件 `NetPad.exe`
- macOS：`NetPad.app` 压缩包（自动按运行器架构命名，如 `NetPad-macOS-arm64.zip`）

两个成品都会发布到对应的 GitHub Release。也可以在 Actions 页面手动运行 `Build NetPad`，从 Artifact 分别下载。macOS 包未使用开发者证书签名，首次打开如被拦截，可右键选择“打开”。
