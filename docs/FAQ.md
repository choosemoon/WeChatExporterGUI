# 常见问题解答 (FAQ)

## 安装相关问题

### Q: 如何确认我的 macOS 版本是否支持？

**A:** 点击屏幕左上角苹果图标 → 关于本机，查看 macOS 版本。WeChatExporterGUI 支持 macOS 10.15 (Catalina) 及更高版本。

### Q: 我没有安装过 Python，可以使用吗？

**A:** macOS 系统自带 Python 3.x，可以直接使用。但为了更好的体验，建议安装 Homebrew 版本的 Python：
```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
brew install python-tk@3.13
```

### Q: 启动时提示 "无法验证开发者"

**A:** 这是 macOS 的安全机制。解决方法：
1. 打开「系统设置」→「隐私与安全性」
2. 在页面下方找到关于 `start_gui.sh` 的提示
3. 点击「仍要打开」

### Q: 如何安装 wechat-insight？

**A:** 详细步骤：
```bash
# 1. 克隆仓库
git clone https://github.com/caigee-cmd/wechat-insight.git ~/Desktop/wechat-insight

# 2. 进入目录
cd ~/Desktop/wechat-insight

# 3. 创建虚拟环境
python3 -m venv .venv
source .venv/bin/activate

# 4. 安装依赖
pip install pycryptodome zstandard

# 5. 提取密钥（需要登录微信）
./wechat-insight setup
```

---

## 使用相关问题

### Q: 为什么群聊列表显示为空？

**A:** 可能的原因：
1. **密钥过期** - 需要重新运行 `./wechat-insight setup`
2. **微信未登录** - 确保微信 Mac 版已登录
3. **数据库路径变化** - 微信更新后可能需要重新提取密钥

### Q: 导出过程中卡住不动怎么办？

**A:** 
1. 检查微信是否正在使用（建议导出时不要操作微信）
2. 检查磁盘空间是否充足
3. 尝试减少导出范围（如只选 7 天）
4. 重启程序后重试

### Q: 如何导出特定时间段的消息？

**A:** 目前支持预设时间段：
- 最近 7 天
- 最近 30 天
- 最近 90 天
- 全部

如需精确日期范围，请使用 wechat-insight 命令行：
```bash
./wechat-insight export --start 2026-01-01 --end 2026-01-31
```

### Q: 导出的 JSONL 文件如何查看？

**A:** JSONL 是每行一个 JSON 对象的格式。查看方法：

**方法 1：使用命令行**
```bash
# 查看前 10 条
head -10 messages_20260101_20260131.jsonl

# 格式化查看
cat messages_*.jsonl | python3 -m json.tool
```

**方法 2：使用 VS Code**
安装 "JSON Lines" 插件即可高亮显示。

**方法 3：转换为其他格式**
```bash
# 转换为 CSV
python3 scripts/convert_to_csv.py messages_*.jsonl

# 转换为 HTML
./wechat-insight html --input messages_*.jsonl
```

---

## 错误排查

### Q: "ModuleNotFoundError: No module named 'Crypto'"

**A:** 缺少 pycryptodome 依赖。解决方法：
1. 在 GUI 中点击「一键修复」按钮
2. 或手动安装：
```bash
~/Desktop/wechat-insight/.venv/bin/pip install pycryptodome
```

### Q: "ModuleNotFoundError: No module named 'zstandard'"

**A:** 缺少 zstandard 依赖。解决方法同上，或使用一键修复。

### Q: "Abort trap: 6" 或 "macOS 版本不兼容"

**A:** Python 的 Tkinter 版本与 macOS 不兼容。解决方法：
1. 安装 Homebrew Python：
```bash
brew install python-tk@3.13
```
2. 重新运行 `bash start_gui.sh`

### Q: "Permission denied" 权限错误

**A:** 
1. 检查导出目录是否有写入权限
2. 尝试更改导出目录到桌面：
```bash
mkdir -p ~/Desktop/微信导出
```

### Q: 微信数据库被占用，无法读取

**A:** 确保导出时：
1. 微信 Mac 版正在运行（已登录）
2. 不要同时运行其他微信数据读取工具
3. 关闭微信的"锁定"功能

---

## 性能相关问题

### Q: 导出大量消息很慢，如何优化？

**A:** 
1. **分批导出** - 按时间段分批导出，而不是一次性导出全部
2. **选择特定群聊** - 只导出需要的群聊，不要全选
3. **关闭其他应用** - 导出时关闭不必要的应用，释放内存

### Q: 导出文件很大，如何压缩？

**A:** JSONL 文件本身已经是文本格式，可以进一步压缩：
```bash
# 使用 gzip 压缩
gzip messages_*.jsonl

# 压缩后文件会变为 .jsonl.gz，可减小 70-80% 体积
```

---

## 数据安全相关问题

### Q: 导出的聊天记录是否安全？

**A:** 
- 所有数据都保存在您的本地电脑上
- 不会上传到任何服务器
- 建议妥善保管导出的文件，避免泄露

### Q: 如何删除已导出的数据？

**A:** 直接删除导出目录即可：
```bash
rm -rf ~/Desktop/微信导出
# 或
rm -rf ~/.wechat-insight/data/
```

### Q: 密钥文件泄露了怎么办？

**A:** 如果 `~/.config/wechat-keys.json` 泄露：
1. 立即删除该文件
2. 重新运行 `./wechat-insight setup` 生成新密钥
3. 旧密钥将失效，但已导出的数据不受影响

---

## 其他问题

### Q: 能否导出语音/图片/视频？

**A:** 目前 wechat-insight 主要导出文本消息。多媒体文件导出功能正在开发中。

### Q: 能否导出已删除的聊天记录？

**A:** 不能。只能导出当前微信数据库中存在的消息。

### Q: 支持企业微信吗？

**A:** 目前仅支持个人微信，不支持企业微信。

### Q: 如何更新到最新版本？

**A:** 
```bash
cd ~/WeChatExporterGUI
git pull origin main
bash start_gui.sh
```

---

如果以上问题没有解决您的问题，请在 [GitHub Issues](https://github.com/choosemoon/WeChatExporterGUI/issues) 提交问题，并附上：
- 错误截图
- macOS 版本
- Python 版本（`python3 --version`）
- 完整的错误信息
