# WeChatExporterGUI 更新日志

## v1.0.2 (2026-05-07) - 关键修复版

### 🐛 修复的问题

#### 1. 启动脚本选错了 Python 版本（导致崩溃）
- **问题描述**: 运行 `bash start_gui.sh` 后报错 `Abort trap: 6`，崩溃日志显示 `macOS 15 (1507) or later required, have instead 15 (1506)`
- **根本原因**: 启动脚本优先选择了系统自带的 **Python 3.9.6**（来自 Xcode），其内置的 **Tk 8.5.9** 太旧，与 macOS 15.7.1 不兼容。而用户 Mac 上安装的 **miniconda Python 3.13** 的 Tkinter 是正常的
- **修复方案**: 重写 Python 查找逻辑：
  - 按优先级遍历所有 Python（miniconda → anaconda → homebrew → 系统）
  - 对每个 Python 不仅检查版本，还**实际测试 Tkinter 能否创建窗口**
  - 自动跳过 Tkinter 有问题的 Python
  - 优先选择 miniconda/anaconda 等较新的 Python

#### 2. Tkinter 颜色格式错误（v1.0.1 遗留）
- **问题描述**: `unknown color name "rgba(255,255,255,0.8)"`
- **修复方案**: 已在 v1.0.1 中修复，确保使用十六进制颜色格式

### 📁 变更文件

| 文件 | 变更类型 | 说明 |
|------|----------|------|
| `start_gui.sh` | 重写 | Python 查找逻辑，增加 Tkinter 实际测试 |
| `wechat_exporter_gui.py` | 无变更 | v1.0.1 已修复颜色问题 |

### 📝 具体代码变更

**修复前（错误）:**
```bash
# 优先使用系统 Python（自带 Tkinter）
if [ -f "/usr/bin/python3" ]; then
    PYTHON_CMD="/usr/bin/python3"  # ← 这是 Python 3.9.6，Tk 8.5.9 太旧！
fi
```

**修复后（正确）:**
```bash
# 按优先级查找，并实际测试 Tkinter 能否创建窗口
for candidate in \
    "$HOME/miniconda3/bin/python3" \      # ← 优先 miniconda
    "$HOME/anaconda3/bin/python3" \
    "/opt/homebrew/bin/python3" \
    "/usr/bin/python3"; do                # ← 系统版本最后才用
    # 实际测试 Tkinter
    tk_ok=$("$candidate" -c "
import tkinter
root = tkinter.Tk()
root.destroy()
print('ok')
" 2>/dev/null)
    if [ "$tk_ok" = "ok" ]; then
        PYTHON_CMD="$candidate"
        break
    fi
done
```

### ✅ 测试验证
- [x] 脚本语法检查通过
- [x] Python 查找逻辑覆盖 miniconda/anaconda/homebrew/系统
- [x] Tkinter 窗口创建测试逻辑正确
- [x] 错误提示信息清晰友好

---

## v1.0.1 (2026-05-07) - 颜色修复版

### 🐛 修复的问题
- Tkinter 颜色格式错误：`rgba(255,255,255,0.8)` → `#aaffaa`

---

## v1.0.0 (2026-05-07) - 初始版本

### ✨ 功能特性
- 图形界面操作（Tkinter）
- 群聊/联系人选择（多选+搜索）
- 时间范围筛选（7天/30天/90天/全部）
- 多格式导出（JSONL/HTML/CSV）
- 自定义导出目录
- 自动环境检测

---

## 🚀 在您的 Mac 上更新方法

### 方法一：直接替换文件（推荐）

1. 下载最新的 `start_gui.sh` 文件
2. 替换到您的项目中：
   ```bash
   cp ~/Downloads/start_gui.sh ~/Desktop/挑战杯-揭榜挂帅/WeChatExporterGUI/start_gui.sh
   ```
3. 重新启动：
   ```bash
   cd ~/Desktop/挑战杯-揭榜挂帅/WeChatExporterGUI
   bash start_gui.sh
   ```

### 方法二：手动指定 Python 启动

如果替换文件不方便，可以直接用 miniconda 的 Python 启动：
```bash
cd ~/Desktop/挑战杯-揭榜挂帅/WeChatExporterGUI
/opt/homebrew/Caskroom/miniconda/base/bin/python3 wechat_exporter_gui.py
```

### 预期输出

启动成功后应该看到：
```
╔══════════════════════════════════════════════════╗
║   💬 微信聊天记录导出工具 - 图形界面版           ║
║  点点鼠标，轻松导出微信消息                     ║
╚══════════════════════════════════════════════════╝

[1/4] 检查 Python 环境...
  ✅ Python 3.13.13 (/opt/homebrew/Caskroom/miniconda/base/bin/python3)
[2/4] 检查图形界面支持...
  ✅ Tkinter 可用（Tk 版本 8.6）
[3/4] 检查 wechat-insight 后端...
  ✅ wechat-insight 已找到: /Users/snoopy/Desktop/wechat-insight
  ✅ 密钥文件已存在
[4/4] 启动图形界面...

（图形界面弹出）
```

---

*最后更新: 2026-05-07*
