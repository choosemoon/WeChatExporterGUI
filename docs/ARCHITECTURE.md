# 技术架构文档

## 概述

WeChatExporterGUI 采用分层架构设计，将图形界面与底层数据操作解耦，确保代码的可维护性和可扩展性。

## 架构图

```
┌─────────────────────────────────────────────────────────────────┐
│                        用户界面层 (UI Layer)                      │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐  │
│  │ 群聊列表     │  │ 联系人列表   │  │     诊断/预览面板        │  │
│  │  (Listbox)  │  │  (Listbox)  │  │    (ScrolledText)       │  │
│  └─────────────┘  └─────────────┘  └─────────────────────────┘  │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐  │
│  │  搜索框     │  │  设置面板    │  │    一键修复/导出按钮     │  │
│  │  (Entry)    │  │  (Frame)    │  │      (Button)           │  │
│  └─────────────┘  └─────────────┘  └─────────────────────────┘  │
└─────────────────────────────┬───────────────────────────────────┘
                              │
                              │ 方法调用
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      后端管理层 (Backend Layer)                   │
│                     WeChatInsightBackend                         │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐  │
│  │ 环境发现     │  │ 依赖管理     │  │      命令执行            │  │
│  │ find_path   │  │ check_deps  │  │   run_command()         │  │
│  └─────────────┘  └─────────────┘  └─────────────────────────┘  │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐  │
│  │ 自动修复     │  │ 诊断报告     │  │      错误处理            │  │
│  │ install()   │  │ get_diag()  │  │   error_handler         │  │
│  └─────────────┘  └─────────────┘  └─────────────────────────┘  │
└─────────────────────────────┬───────────────────────────────────┘
                              │
                              │ subprocess.Popen
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      数据层 (Data Layer)                         │
│                    wechat-insight (.venv)                        │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐  │
│  │ pycryptodome│  │  zstandard  │  │  wechat_insight_cli.py  │  │
│  │  AES解密    │  │  zstd解压   │  │      CLI入口            │  │
│  └─────────────┘  └─────────────┘  └─────────────────────────┘  │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐  │
│  │  密钥管理    │  │  数据库读取  │  │      消息解析            │  │
│  │  keys.json  │  │  SQLite     │  │   message parser        │  │
│  └─────────────┘  └─────────────┘  └─────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

## 核心组件详解

### 1. WeChatExporterGUI (主应用类)

**职责**: 管理整个应用程序的生命周期和 UI 渲染

**主要方法**:
```python
class WeChatExporterGUI:
    def __init__(self)              # 初始化应用
    def _build_ui(self)             # 构建界面
    def _check_environment(self)    # 环境检查
    def _load_data(self)            # 加载群聊/联系人数据
    def _start_export(self)         # 开始导出
```

**设计模式**: 
- 使用 Tkinter 的 `after()` 实现异步加载，避免界面卡顿
- 使用 `threading.Thread` 在后台执行耗时操作

### 2. WeChatInsightBackend (后端管理器)

**职责**: 封装所有与 wechat-insight 的交互

**核心功能**:

#### 2.1 环境发现
```python
def _find_insight_path(self) -> Optional[str]
def _find_venv_python(self) -> Optional[str]
```
自动搜索 wechat-insight 安装位置和虚拟环境 Python。

#### 2.2 依赖管理
```python
def check_dependencies(self) -> Dict[str, Dict]
def install_missing_dependencies(self) -> Dict[str, Any]
```
检查并自动安装 `pycryptodome` 和 `zstandard`。

#### 2.3 命令执行
```python
def run_command(self, args: List[str], timeout: int) -> Tuple[bool, str, str]
```
通过 subprocess 调用 wechat-insight CLI，返回 (success, stdout, stderr)。

#### 2.4 诊断报告
```python
def get_diagnosis(self) -> Dict[str, Any]
```
生成完整的环境诊断信息，包括：
- wechat-insight 路径
- Python 版本
- 依赖状态
- 密钥文件状态
- 导出历史

### 3. 双 Python 环境架构

这是 WeChatExporterGUI 的核心设计决策。

#### 为什么需要两个 Python？

| 问题 | 原因 | 解决方案 |
|------|------|----------|
| Tkinter 兼容性 | macOS 系统 Python 的 Tk 版本太旧 (8.5.9) | 使用 Homebrew Python 3.13 (Tk 8.6+) |
| 依赖隔离 | wechat-insight 需要特定版本的依赖 | 使用独立的 .venv 环境 |
| 避免冲突 | GUI 依赖和导出依赖可能冲突 | 物理隔离两个环境 |

#### 架构实现

```
GUI 层 (Homebrew Python 3.13)
    ↓ subprocess
后端层 (wechat-insight .venv Python)
    ↓ 调用
wechat_insight_cli.py
```

**关键代码**:
```python
def run_command(self, args, timeout=120):
    # 使用 .venv 的 Python，而不是当前 Python
    cmd = [self.venv_python, self.cli_script] + args
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout,
        cwd=self.insight_path  # 在 wechat-insight 目录下执行
    )
    return result.returncode == 0, result.stdout, result.stderr
```

## 数据流

### 启动流程

```
1. start_gui.sh
   └── 查找可用的 Python + Tkinter
       └── 启动 wechat_exporter_gui.py
           └── WeChatExporterGUI.__init__()
               └── _check_environment()
                   └── WeChatInsightBackend.get_diagnosis()
                       └── 检查所有依赖和环境
               └── _load_data()
                   └── WeChatInsightBackend.run_command(["list"])
                       └── subprocess → wechat-insight list
                           └── 返回群聊/联系人列表
```

### 导出流程

```
1. 用户点击「开始导出」
   └── _start_export()
       └── 构建导出参数
           └── --days, --chats, --contacts, -o
       └── WeChatInsightBackend.run_command(args)
           └── subprocess → wechat-insight export
               └── pycryptodome 解密数据库
               └── zstandard 解压消息
               └── 生成 JSONL 文件
       └── 显示导出结果
```

### 一键修复流程

```
1. 用户点击「一键修复」
   └── _one_click_repair()
       └── WeChatInsightBackend.install_missing_dependencies()
           └── 检查每个依赖
               └── 如果缺失: pip install
                   └── 验证安装是否成功
           └── 返回修复结果
       └── 刷新诊断报告
       └── 如果修复成功: 自动加载数据
```

## 错误处理策略

### 分层错误处理

```
UI 层: 显示用户友好的错误提示
    ↓
Backend 层: 捕获并包装异常
    ↓
Data 层: 原始错误信息
```

### 错误类型映射

| 底层错误 | 用户看到的提示 |
|---------|--------------|
| `ModuleNotFoundError: No module named 'Crypto'` | "缺少依赖: pycryptodome (微信数据库 AES 解密) — 请点击「一键修复」按钮安装" |
| `FileNotFoundError: wechat-keys.json` | "密钥文件不存在，需要先提取密钥。请在终端执行: cd ~/Desktop/wechat-insight && .venv/bin/python wechat_insight_cli.py setup" |
| `subprocess.TimeoutExpired` | "命令执行超时（120秒），请检查微信是否正常运行" |
| `PermissionError` | "权限不足，请检查导出目录是否有写入权限" |

## 扩展性设计

### 添加新的导出格式

目前只支持 JSONL，如需添加其他格式：

1. **在 wechat-insight 层添加支持**
   ```python
   # wechat_insight_cli.py
   if format == "csv":
       export_to_csv(messages)
   elif format == "html":
       export_to_html(messages)
   ```

2. **在 GUI 层添加选项**
   ```python
   # wechat_exporter_gui.py
   tk.Radiobutton(..., text="CSV", value="csv")
   tk.Radiobutton(..., text="HTML", value="html")
   ```

### 添加新的数据源

如需支持其他聊天工具：

1. 创建新的 Backend 类
   ```python
   class DingTalkBackend:
       def run_command(self, args): ...
   ```

2. 在 GUI 中切换 Backend
   ```python
   if source == "wechat":
       self.backend = WeChatInsightBackend()
   elif source == "dingtalk":
       self.backend = DingTalkBackend()
   ```

## 性能优化

### 当前优化措施

1. **异步加载**: 使用 `threading.Thread` 避免阻塞 UI
2. **延迟初始化**: 环境检查在窗口显示后进行
3. **缓存诊断**: 诊断信息缓存避免重复检查
4. **增量更新**: 列表使用 `insert` 而非重新渲染

### 未来优化方向

1. **虚拟列表**: 群聊/联系人多时只渲染可见部分
2. **导出进度**: 实时显示导出进度条
3. **增量导出**: 只导出上次导出后新增的消息
4. **并行导出**: 同时导出多个群聊

## 安全考虑

1. **密钥安全**: 密钥文件只保存在本地，不上传
2. **沙箱执行**: 使用 subprocess 隔离 wechat-insight
3. **输入验证**: 导出路径验证防止路径遍历攻击
4. **超时控制**: 所有命令都有超时，防止死锁

## 测试策略

### 单元测试

```python
def test_backend_find_path():
    backend = WeChatInsightBackend()
    assert backend.insight_path is not None

def test_check_dependencies():
    backend = WeChatInsightBackend()
    deps = backend.check_dependencies()
    assert "pycryptodome" in deps
    assert "zstandard" in deps
```

### 集成测试

```python
def test_full_export_flow():
    gui = WeChatExporterGUI()
    # 模拟选择群聊
    gui.group_listbox.selection_set(0)
    # 模拟点击导出
    gui._start_export()
    # 验证导出文件存在
    assert os.path.exists(gui.export_path)
```

## 总结

WeChatExporterGUI 的架构设计遵循以下原则：

1. **关注点分离**: UI、业务逻辑、数据访问分层
2. **容错性**: 自动检测和修复环境问题
3. **可扩展性**: 模块化设计，易于添加新功能
4. **用户体验**: 异步操作，流畅的界面响应
