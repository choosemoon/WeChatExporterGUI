# Contributing to WeChatExporterGUI

首先，感谢您抽出宝贵时间来为 WeChatExporterGUI 做出贡献！🎉

## 如何贡献

### 报告 Bug

如果您发现了 Bug，请通过 [GitHub Issues](https://github.com/choosemoon/WeChatExporterGUI/issues) 报告，并包含以下信息：

- **问题描述**：清晰简洁地描述 Bug
- **复现步骤**：详细说明如何复现问题
- **期望行为**：描述您期望看到的行为
- **实际行为**：描述实际看到的行为
- **环境信息**：
  - macOS 版本
  - Python 版本
  - wechat-insight 版本
- **截图**：如果适用，请添加截图

### 建议新功能

我们欢迎新功能建议！请通过 GitHub Issues 提交，并包含：

- **功能描述**：清晰描述您想要的功能
- **使用场景**：描述这个功能的使用场景
- **可能的实现方案**：（可选）如果您有实现思路，请分享

### 提交代码

1. **Fork 仓库**
   ```bash
   git clone https://github.com/choosemoon/WeChatExporterGUI.git
   cd WeChatExporterGUI
   ```

2. **创建分支**
   ```bash
   git checkout -b feature/your-feature-name
   # 或
   git checkout -b fix/your-bug-fix
   ```

3. **提交更改**
   ```bash
   git add .
   git commit -m "feat: 添加新功能"
   # 或
   git commit -m "fix: 修复某个问题"
   ```

4. **推送到您的 Fork**
   ```bash
   git push origin feature/your-feature-name
   ```

5. **创建 Pull Request**
   - 描述您的更改
   - 关联相关的 Issue
   - 等待审核

### 代码规范

- 使用 4 空格缩进
- 函数和变量使用 snake_case 命名
- 类使用 PascalCase 命名
- 常量使用 UPPER_CASE 命名
- 添加适当的注释和文档字符串

### 提交信息规范

我们使用 [Conventional Commits](https://www.conventionalcommits.org/) 规范：

- `feat:` 新功能
- `fix:` Bug 修复
- `docs:` 文档更新
- `style:` 代码格式（不影响代码运行的变动）
- `refactor:` 重构（既不是新增功能，也不是修改 bug 的代码变动）
- `test:` 测试相关
- `chore:` 构建过程或辅助工具的变动

示例：
```
feat: 添加导出进度条显示
fix: 修复群聊名称包含特殊字符时导出失败的问题
docs: 更新 README 中的安装说明
```

## 开发环境设置

### 前置要求

- macOS 10.15 或更高版本
- Python 3.9+
- wechat-insight 已安装

### 设置步骤

```bash
# 克隆仓库
git clone https://github.com/choosemoon/WeChatExporterGUI.git
cd WeChatExporterGUI

# 创建虚拟环境
python3 -m venv venv
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 运行测试
python3 wechat_exporter_gui.py
```

## 社区

- 有问题？查看 [FAQ](docs/FAQ.md)
- 需要帮助？在 [Discussions](https://github.com/choosemoon/WeChatExporterGUI/discussions) 中提问

## 许可证

通过贡献代码，您同意您的贡献将在 [MIT 许可证](LICENSE) 下发布。

---

再次感谢您的贡献！❤️
