# -*- coding: utf-8 -*-
"""
微信聊天记录导出工具 - 图形界面版 v3.0
基于 wechat-insight 的傻瓜式操作界面

架构设计（v3.0 底层重构）：
- GUI 层：使用 Homebrew Python 3.13+（有 Tkinter）
- 后端层：使用 wechat-insight 的 .venv Python（有 pycryptodome + zstandard）
- 通信方式：通过 subprocess 调用 .venv/bin/python 运行 wechat_insight_cli.py
- 自动修复：一键安装缺失依赖，小白无需碰终端

v3.0 改进：
- 完整依赖链检查（pycryptodome + zstandard）
- 一键修复按钮
- 详细诊断面板
- 正确的 CLI 参数（--chats, --contacts, -o, --days）
- 仅支持 JSONL 格式（wechat-insight 原生格式）
"""

import os
import sys
import subprocess
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
import shutil
import json
import queue
import time

# ============================================================
# 颜色主题
# ============================================================
COLORS = {
    "primary": "#07c160",
    "primary_dark": "#06ad56",
    "bg": "#f5f5f5",
    "card_bg": "#ffffff",
    "text": "#333333",
    "text_secondary": "#666666",
    "text_hint": "#999999",
    "border": "#e0e0e0",
    "danger": "#fa5151",
    "warning": "#ff9800",
    "success": "#07c160",
    "info": "#2196f3",
}

# wechat-insight 需要的 Python 依赖
REQUIRED_PACKAGES = {
    "pycryptodome": {
        "import_test": "from Crypto.Cipher import AES; print('ok')",
        "pip_name": "pycryptodome",
        "desc": "微信数据库 AES 解密",
    },
    "zstandard": {
        "import_test": "import zstandard; print('ok')",
        "pip_name": "zstandard",
        "desc": "消息内容 zstd 解压",
    },
}


# ============================================================
# wechat-insight 后端管理器（v3.0 增强版）
# ============================================================
class WeChatInsightBackend:
    """
    管理 wechat-insight 后端调用
    核心原则：使用 .venv 中的 Python 来运行，确保依赖完整

    v3.0 增强：
    - 完整依赖链检查（pycryptodome + zstandard）
    - 自动安装缺失依赖
    - 详细的诊断信息
    - 正确的 CLI 参数映射
    """

    def __init__(self):
        self.insight_path = self._find_insight_path()
        self.venv_python = self._find_venv_python()
        self.cli_script = None
        if self.insight_path:
            # 优先使用 wechat_insight_cli.py
            cli = os.path.join(self.insight_path, "wechat_insight_cli.py")
            if os.path.isfile(cli):
                self.cli_script = cli

        self._diag_cache = {}  # 诊断信息缓存

    def _find_insight_path(self):
        """查找 wechat-insight 安装路径"""
        for path in [
            os.path.expanduser("~/Desktop/wechat-insight"),
            os.path.expanduser("~/wechat-insight"),
        ]:
            if os.path.isdir(path):
                return path
        return None

    def _find_venv_python(self):
        """查找 wechat-insight 的虚拟环境 Python"""
        if not self.insight_path:
            return None
        candidates = [
            os.path.join(self.insight_path, ".venv", "bin", "python3"),
            os.path.join(self.insight_path, ".venv", "bin", "python"),
            os.path.join(self.insight_path, "venv", "bin", "python3"),
            os.path.join(self.insight_path, "venv", "bin", "python"),
        ]
        for py in candidates:
            if os.path.isfile(py):
                return py
        return None

    def _run_python_check(self, code, timeout=10):
        """在 .venv Python 中执行一段代码，返回 (returncode, stdout, stderr)"""
        if not self.venv_python:
            return 1, "", "未找到 .venv Python"
        try:
            r = subprocess.run(
                [self.venv_python, "-c", code],
                capture_output=True, text=True, timeout=timeout
            )
            return r.returncode, r.stdout.strip(), r.stderr.strip()
        except subprocess.TimeoutExpired:
            return 1, "", "执行超时"
        except Exception as e:
            return 1, "", str(e)

    def check_dependencies(self):
        """
        检查所有必需的 Python 依赖
        返回: {包名: {"installed": bool, "error": str}}
        """
        result = {}
        for pkg_name, pkg_info in REQUIRED_PACKAGES.items():
            rc, stdout, stderr = self._run_python_check(pkg_info["import_test"])
            result[pkg_name] = {
                "installed": (rc == 0 and "ok" in stdout),
                "error": stderr if rc != 0 else "",
                "desc": pkg_info["desc"],
                "pip_name": pkg_info["pip_name"],
            }
        return result

    def install_missing_dependencies(self):
        """
        安装所有缺失的依赖
        返回: {"success": bool, "installed": [包名], "failed": {包名: 错误信息}}
        """
        dep_status = self.check_dependencies()
        installed = []
        failed = {}

        for pkg_name, status in dep_status.items():
            if status["installed"]:
                continue

            pip_name = status["pip_name"]
            try:
                r = subprocess.run(
                    [self.venv_python, "-m", "pip", "install", pip_name],
                    capture_output=True, text=True, timeout=120
                )
                if r.returncode == 0:
                    # 验证安装是否成功
                    pkg_info = REQUIRED_PACKAGES[pkg_name]
                    rc, stdout, stderr = self._run_python_check(pkg_info["import_test"])
                    if rc == 0 and "ok" in stdout:
                        installed.append(pkg_name)
                    else:
                        failed[pkg_name] = f"安装完成但验证失败: {stderr}"
                else:
                    failed[pkg_name] = r.stderr[-500:] if r.stderr else "未知错误"
            except subprocess.TimeoutExpired:
                failed[pkg_name] = "安装超时（120秒）"
            except Exception as e:
                failed[pkg_name] = str(e)

        return {
            "success": len(failed) == 0,
            "installed": installed,
            "failed": failed,
        }

    def run_command(self, args, timeout=120):
        """
        运行 wechat-insight 命令

        Args:
            args: 命令参数列表，如 ["list"] 或 ["export", "--days", "7"]
            timeout: 超时秒数

        Returns:
            (success: bool, stdout: str, stderr: str)
        """
        if not self.insight_path:
            return False, "", "未找到 wechat-insight 目录\n请确保 ~/Desktop/wechat-insight 存在"
        if not self.venv_python:
            return False, "", "未找到 .venv 虚拟环境\n请在 ~/Desktop/wechat-insight 目录下运行过 setup"
        if not self.cli_script:
            return False, "", "未找到 wechat_insight_cli.py\nwechat-insight 安装可能不完整"

        # 先检查依赖
        dep_status = self.check_dependencies()
        missing = [name for name, status in dep_status.items() if not status["installed"]]
        if missing:
            missing_desc = ", ".join([f"{name}({REQUIRED_PACKAGES[name]['desc']})" for name in missing])
            return False, "", f"缺少依赖: {missing_desc}\n请点击「一键修复」按钮安装"

        # 用 .venv 的 Python 直接运行 wechat_insight_cli.py
        cmd = [self.venv_python, self.cli_script] + args

        try:
            result = subprocess.run(
                cmd,
                capture_output=True, text=True, timeout=timeout,
                cwd=self.insight_path
            )
            return result.returncode == 0, result.stdout, result.stderr
        except subprocess.TimeoutExpired:
            return False, "", f"命令执行超时（{timeout}秒）"
        except Exception as e:
            return False, "", str(e)

    def get_diagnosis(self):
        """获取完整的诊断信息"""
        if self._diag_cache:
            return self._diag_cache

        info = {}

        # 1. wechat-insight 路径
        info["insight_path"] = self.insight_path or "未找到"
        info["insight_exists"] = self.insight_path is not None

        # 2. .venv Python
        info["venv_python"] = self.venv_python or "未找到"
        info["venv_exists"] = self.venv_python is not None

        # 3. Python 版本
        if self.venv_python:
            rc, stdout, stderr = self._run_python_check("import sys; print(sys.version)")
            info["python_version"] = stdout if rc == 0 else "未知"
        else:
            info["python_version"] = "N/A"

        # 4. CLI 脚本
        info["cli_script"] = self.cli_script or "未找到"
        info["cli_exists"] = self.cli_script is not None and os.path.exists(self.cli_script)

        # 5. 密钥文件
        keys_path = os.path.expanduser("~/.config/wechat-keys.json")
        info["keys_file"] = keys_path
        info["keys_exists"] = os.path.exists(keys_path)
        if info["keys_exists"]:
            try:
                with open(keys_path, "r") as f:
                    keys = json.load(f)
                info["keys_count"] = len(keys) if isinstance(keys, list) else "未知格式"
            except:
                info["keys_count"] = "读取失败"
        else:
            info["keys_count"] = "N/A"

        # 6. 配置文件
        config_path = os.path.expanduser("~/.config/wechat-insight.json")
        info["config_file"] = config_path
        info["config_exists"] = os.path.exists(config_path)

        # 7. 依赖状态
        info["dependencies"] = self.check_dependencies()

        # 8. 导出数据目录
        data_dir = os.path.expanduser("~/.wechat-insight/data/")
        info["data_dir"] = data_dir
        info["data_dir_exists"] = os.path.isdir(data_dir)
        if info["data_dir_exists"]:
            try:
                files = [f for f in os.listdir(data_dir) if f.startswith("messages_")]
                info["exported_files"] = len(files)
                info["exported_files_list"] = files[-5:]  # 最近5个
            except:
                info["exported_files"] = 0
                info["exported_files_list"] = []
        else:
            info["exported_files"] = 0
            info["exported_files_list"] = []

        self._diag_cache = info
        return info

    def clear_cache(self):
        """清除诊断缓存"""
        self._diag_cache = {}


# ============================================================
# 主应用
# ============================================================
class WeChatExporterGUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("微信聊天记录导出工具 v3.0")
        self.root.geometry("1050x780")
        self.root.minsize(950, 700)
        self.root.configure(bg=COLORS["bg"])

        # 初始化后端
        self.backend = WeChatInsightBackend()

        # 数据
        self.groups = []
        self.contacts = []
        self.export_path = os.path.expanduser("~/Desktop/微信导出")
        self.is_exporting = False
        self._load_queue = queue.Queue()
        self._export_queue = queue.Queue()

        self._build_ui()
        self._center_window()

        # 延迟检查环境
        self.root.after(300, self._check_environment)

    def _center_window(self):
        self.root.update_idletasks()
        w = self.root.winfo_width()
        h = self.root.winfo_height()
        x = (self.root.winfo_screenwidth() // 2) - (w // 2)
        y = (self.root.winfo_screenheight() // 2) - (h // 2)
        self.root.geometry(f"+{x}+{y}")

    def _build_ui(self):
        # ---- 标题栏 ----
        header = tk.Frame(self.root, bg=COLORS["primary"], height=56)
        header.pack(fill=tk.X)
        header.pack_propagate(False)
        tk.Label(header, text="微信聊天记录导出工具", font=("PingFang SC", 18, "bold"),
                 bg=COLORS["primary"], fg="white").pack(side=tk.LEFT, padx=20, pady=10)
        tk.Label(header, text="v3.0  点点鼠标，导出消息", font=("PingFang SC", 10),
                 bg=COLORS["primary"], fg="#c8f7d5").pack(side=tk.LEFT, padx=(5, 0), pady=16)

        # ---- 主体 ----
        main = tk.Frame(self.root, bg=COLORS["bg"])
        main.pack(fill=tk.BOTH, expand=True, padx=12, pady=12)

        # 左侧面板
        left = tk.Frame(main, bg=COLORS["card_bg"], width=400)
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 8))
        left.pack_propagate(False)
        self._build_left_panel(left)

        # 右侧面板
        right = tk.Frame(main, bg=COLORS["card_bg"])
        right.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        self._build_right_panel(right)

        # ---- 状态栏 ----
        status = tk.Frame(self.root, bg="#e8e8e8", height=26)
        status.pack(fill=tk.X, side=tk.BOTTOM)
        status.pack_propagate(False)
        self.status_label = tk.Label(status, text="正在初始化...", font=("PingFang SC", 9),
                                     bg="#e8e8e8", fg=COLORS["text_secondary"], anchor=tk.W)
        self.status_label.pack(side=tk.LEFT, padx=10, pady=3)
        self.progress = ttk.Progressbar(status, mode='indeterminate', length=140)

    def _build_left_panel(self, parent):
        # ---- 群聊选择 ----
        group_frame = tk.LabelFrame(parent, text=" 选择要导出的群聊",
                                     font=("PingFang SC", 11, "bold"),
                                     bg=COLORS["card_bg"], fg=COLORS["text"], padx=10, pady=6)
        group_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(10, 6))

        self.group_search = tk.Entry(group_frame, font=("PingFang SC", 10), bg="#f8f8f8", relief=tk.FLAT)
        self.group_search.pack(fill=tk.X, pady=(0, 6))
        self.group_search.insert(0, "搜索群聊...")
        self.group_search.bind("<FocusIn>", lambda e: self._clear_placeholder(self.group_search, "搜索群聊..."))
        self.group_search.bind("<FocusOut>", lambda e: self._restore_placeholder(self.group_search, "搜索群聊..."))
        self.group_search.bind("<KeyRelease>", self._on_group_search)

        btn_row = tk.Frame(group_frame, bg=COLORS["card_bg"])
        btn_row.pack(fill=tk.X, pady=(0, 6))
        tk.Button(btn_row, text="全选", font=("PingFang SC", 9), relief=tk.FLAT, bg="#e3f2fd",
                  fg=COLORS["info"], cursor="hand2",
                  command=lambda: self.group_listbox.selection_set(0, tk.END)).pack(side=tk.LEFT)
        tk.Button(btn_row, text="取消全选", font=("PingFang SC", 9), relief=tk.FLAT, bg="#f5f5f5",
                  fg=COLORS["text_secondary"], cursor="hand2",
                  command=lambda: self.group_listbox.selection_clear(0, tk.END)).pack(side=tk.LEFT, padx=(4, 0))
        tk.Button(btn_row, text="重新加载列表", font=("PingFang SC", 9), relief=tk.FLAT, bg="#e8f5e9",
                  fg=COLORS["primary"], cursor="hand2",
                  command=self._load_data).pack(side=tk.RIGHT)

        list_frame = tk.Frame(group_frame, bg=COLORS["card_bg"])
        list_frame.pack(fill=tk.BOTH, expand=True)
        scroll = tk.Scrollbar(list_frame)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.group_listbox = tk.Listbox(list_frame, font=("PingFang SC", 10),
                                        selectmode=tk.EXTENDED, bg="white", fg=COLORS["text"],
                                        selectbackground=COLORS["primary"], selectforeground="white",
                                        relief=tk.FLAT, highlightthickness=0, yscrollcommand=scroll.set)
        self.group_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.config(command=self.group_listbox.yview)
        self.group_count = tk.Label(group_frame, text="等待加载", font=("PingFang SC", 9),
                                     bg=COLORS["card_bg"], fg=COLORS["text_hint"])
        self.group_count.pack(anchor=tk.E, pady=(4, 0))

        # ---- 联系人选择 ----
        contact_frame = tk.LabelFrame(parent, text=" 选择要导出的联系人（可选）",
                                       font=("PingFang SC", 11, "bold"),
                                       bg=COLORS["card_bg"], fg=COLORS["text"], padx=10, pady=6)
        contact_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

        self.contact_search = tk.Entry(contact_frame, font=("PingFang SC", 10), bg="#f8f8f8", relief=tk.FLAT)
        self.contact_search.pack(fill=tk.X, pady=(0, 6))
        self.contact_search.insert(0, "搜索联系人...")
        self.contact_search.bind("<FocusIn>", lambda e: self._clear_placeholder(self.contact_search, "搜索联系人..."))
        self.contact_search.bind("<FocusOut>", lambda e: self._restore_placeholder(self.contact_search, "搜索联系人..."))
        self.contact_search.bind("<KeyRelease>", self._on_contact_search)

        list_frame2 = tk.Frame(contact_frame, bg=COLORS["card_bg"])
        list_frame2.pack(fill=tk.BOTH, expand=True)
        scroll2 = tk.Scrollbar(list_frame2)
        scroll2.pack(side=tk.RIGHT, fill=tk.Y)
        self.contact_listbox = tk.Listbox(list_frame2, font=("PingFang SC", 10),
                                          selectmode=tk.EXTENDED, bg="white", fg=COLORS["text"],
                                          selectbackground=COLORS["info"], selectforeground="white",
                                          relief=tk.FLAT, highlightthickness=0, yscrollcommand=scroll2.set)
        self.contact_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll2.config(command=self.contact_listbox.yview)
        self.contact_count = tk.Label(contact_frame, text="等待加载", font=("PingFang SC", 9),
                                       bg=COLORS["card_bg"], fg=COLORS["text_hint"])
        self.contact_count.pack(anchor=tk.E, pady=(4, 0))

    def _build_right_panel(self, parent):
        # ---- 导出设置 ----
        settings = tk.LabelFrame(parent, text=" 导出设置",
                                  font=("PingFang SC", 11, "bold"),
                                  bg=COLORS["card_bg"], fg=COLORS["text"], padx=12, pady=10)
        settings.pack(fill=tk.X, padx=10, pady=(10, 6))

        # 时间范围
        time_row = tk.Frame(settings, bg=COLORS["card_bg"])
        time_row.pack(fill=tk.X, pady=(0, 10))
        tk.Label(time_row, text="时间范围:", font=("PingFang SC", 10, "bold"),
                 bg=COLORS["card_bg"], fg=COLORS["text"]).pack(side=tk.LEFT)
        self.days_var = tk.StringVar(value="7")
        for txt, val in [("最近7天", "7"), ("最近30天", "30"), ("最近90天", "90"), ("全部", "0")]:
            tk.Radiobutton(time_row, text=txt, variable=self.days_var, value=val,
                           font=("PingFang SC", 10), bg=COLORS["card_bg"], fg=COLORS["text_secondary"],
                           activebackground=COLORS["card_bg"], selectcolor=COLORS["card_bg"]).pack(side=tk.LEFT, padx=(4, 0))

        # 导出格式说明
        fmt_row = tk.Frame(settings, bg=COLORS["card_bg"])
        fmt_row.pack(fill=tk.X, pady=(0, 10))
        tk.Label(fmt_row, text="导出格式:", font=("PingFang SC", 10, "bold"),
                 bg=COLORS["card_bg"], fg=COLORS["text"]).pack(side=tk.LEFT)
        tk.Label(fmt_row, text="JSONL（微信聊天记录结构化格式）", font=("PingFang SC", 10),
                 bg=COLORS["card_bg"], fg=COLORS["text_hint"]).pack(side=tk.LEFT, padx=(4, 0))

        # 导出目录
        path_row = tk.Frame(settings, bg=COLORS["card_bg"])
        path_row.pack(fill=tk.X, pady=(0, 10))
        tk.Label(path_row, text="导出到:", font=("PingFang SC", 10, "bold"),
                 bg=COLORS["card_bg"], fg=COLORS["text"]).pack(side=tk.LEFT)
        path_entry_frame = tk.Frame(path_row, bg=COLORS["card_bg"])
        path_entry_frame.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(8, 0))
        self.path_entry = tk.Entry(path_entry_frame, font=("PingFang SC", 10), bg="white", relief=tk.FLAT)
        self.path_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.path_entry.insert(0, self.export_path)
        tk.Button(path_entry_frame, text="选择", font=("PingFang SC", 9), relief=tk.FLAT, bg="#e8e8e8",
                 cursor="hand2", command=self._select_path, width=5).pack(side=tk.RIGHT, padx=(4, 0))

        # 按钮行：一键修复 + 开始导出
        btn_row = tk.Frame(settings, bg=COLORS["card_bg"])
        btn_row.pack(fill=tk.X, pady=(0, 6))

        self.repair_btn = tk.Button(btn_row, text="一键修复", font=("PingFang SC", 11, "bold"),
                                    bg=COLORS["warning"], fg="white", relief=tk.FLAT,
                                    cursor="hand2", height=1, command=self._one_click_repair)
        self.repair_btn.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))

        self.export_btn = tk.Button(btn_row, text="开始导出", font=("PingFang SC", 11, "bold"),
                                    bg=COLORS["primary"], fg="white", relief=tk.FLAT,
                                    cursor="hand2", height=1, command=self._start_export)
        self.export_btn.pack(side=tk.RIGHT, fill=tk.X, expand=True, padx=(4, 0))

        # ---- 诊断/预览面板 ----
        preview = tk.LabelFrame(parent, text=" 诊断信息 / 导出预览",
                                font=("PingFang SC", 11, "bold"),
                                bg=COLORS["card_bg"], fg=COLORS["text"], padx=12, pady=8)
        preview.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

        self.preview_text = scrolledtext.ScrolledText(preview, font=("Menlo", 10),
                                                       bg="#fafafa", fg=COLORS["text"],
                                                       relief=tk.FLAT, wrap=tk.WORD, state=tk.DISABLED)
        self.preview_text.pack(fill=tk.BOTH, expand=True)
        self.preview_text.tag_configure("title", foreground=COLORS["primary"], font=("PingFang SC", 12, "bold"))
        self.preview_text.tag_configure("subtitle", foreground=COLORS["text"], font=("PingFang SC", 10, "bold"))
        self.preview_text.tag_configure("ok", foreground=COLORS["success"])
        self.preview_text.tag_configure("err", foreground=COLORS["danger"])
        self.preview_text.tag_configure("warn", foreground=COLORS["warning"])
        self.preview_text.tag_configure("info", foreground=COLORS["text_secondary"])
        self.preview_text.tag_configure("cmd", foreground="#7b68ee", font=("Menlo", 9))

    # ============================================================
    # 搜索框占位符
    # ============================================================
    def _clear_placeholder(self, entry, placeholder):
        if entry.get() == placeholder:
            entry.delete(0, tk.END)

    def _restore_placeholder(self, entry, placeholder):
        if not entry.get().strip():
            entry.insert(0, placeholder)

    # ============================================================
    # 环境检查
    # ============================================================
    def _check_environment(self):
        """检查环境并显示诊断信息"""
        self.status_label.config(text="正在检查环境...")
        self.backend.clear_cache()
        info = self.backend.get_diagnosis()

        self.preview_text.config(state=tk.NORMAL)
        self.preview_text.delete(1.0, tk.END)
        self.preview_text.insert(tk.END, "环境诊断报告\n\n", "title")

        # 基础环境
        self.preview_text.insert(tk.END, "【基础环境】\n", "subtitle")
        checks = [
            ("wechat-insight 路径", info["insight_path"], info["insight_exists"]),
            (".venv Python", info["venv_python"], info["venv_exists"]),
            ("Python 版本", info["python_version"], info["python_version"] != "N/A"),
            ("CLI 脚本", info["cli_script"], info["cli_exists"]),
        ]
        for name, value, ok in checks:
            icon = "✅" if ok else "❌"
            tag = "ok" if ok else "err"
            self.preview_text.insert(tk.END, f"  {icon} {name}\n", tag)
            self.preview_text.insert(tk.END, f"      {value}\n", "info")

        # 密钥和配置
        self.preview_text.insert(tk.END, "\n【密钥与配置】\n", "subtitle")
        key_icon = "✅" if info["keys_exists"] else "❌"
        key_tag = "ok" if info["keys_exists"] else "err"
        self.preview_text.insert(tk.END, f"  {key_icon} 密钥文件", key_tag)
        if info["keys_exists"]:
            self.preview_text.insert(tk.END, f"（已提取 {info['keys_count']} 个密钥）\n", "info")
        else:
            self.preview_text.insert(tk.END, "\n", "info")

        cfg_icon = "✅" if info["config_exists"] else "⚠️"
        cfg_tag = "ok" if info["config_exists"] else "warn"
        self.preview_text.insert(tk.END, f"  {cfg_icon} 配置文件\n", cfg_tag)

        # 依赖状态
        self.preview_text.insert(tk.END, "\n【Python 依赖】\n", "subtitle")
        all_deps_ok = True
        for pkg_name, dep_info in info["dependencies"].items():
            if dep_info["installed"]:
                self.preview_text.insert(tk.END, f"  ✅ {pkg_name}（{dep_info['desc']}）\n", "ok")
            else:
                self.preview_text.insert(tk.END, f"  ❌ {pkg_name}（{dep_info['desc']}）— 未安装\n", "err")
                all_deps_ok = False

        # 导出数据
        self.preview_text.insert(tk.END, "\n【导出数据】\n", "subtitle")
        if info["data_dir_exists"] and info["exported_files"] > 0:
            self.preview_text.insert(tk.END, f"  ✅ 已有 {info['exported_files']} 个导出文件\n", "ok")
            for f in info["exported_files_list"]:
                self.preview_text.insert(tk.END, f"      📄 {f}\n", "info")
        else:
            self.preview_text.insert(tk.END, "  ⚠️ 暂无导出数据\n", "warn")

        # 总结和建议
        self.preview_text.insert(tk.END, "\n", "info")
        if all_deps_ok and info["keys_exists"] and info["insight_exists"]:
            self.preview_text.insert(tk.END, "✅ 环境就绪！正在加载数据...\n", "ok")
            self.status_label.config(text="环境检查通过，正在加载数据...")
            self.root.after(500, self._load_data)
        else:
            self.preview_text.insert(tk.END, "⚠️ 环境存在问题，请点击「一键修复」按钮\n", "warn")
            if not info["keys_exists"]:
                self.preview_text.insert(tk.END, "\n💡 密钥文件不存在，需要先提取密钥：\n", "warn")
                self.preview_text.insert(tk.END, "  请在终端执行以下命令：\n", "info")
                self.preview_text.insert(tk.END, "  cd ~/Desktop/wechat-insight\n", "cmd")
                self.preview_text.insert(tk.END, "  .venv/bin/python wechat_insight_cli.py setup\n", "cmd")
            self.status_label.config(text="环境检查未通过，请点击一键修复")

        self.preview_text.config(state=tk.DISABLED)

    # ============================================================
    # 一键修复
    # ============================================================
    def _one_click_repair(self):
        """一键修复所有环境问题"""
        self.repair_btn.config(state=tk.DISABLED, text="修复中...")
        self.status_label.config(text="正在修复环境...")

        def do_repair():
            self.backend.clear_cache()
            result = self.backend.install_missing_dependencies()

            def done():
                self.repair_btn.config(state=tk.NORMAL, text="一键修复")
                self.preview_text.config(state=tk.NORMAL)
                self.preview_text.delete(1.0, tk.END)
                self.preview_text.insert(tk.END, "修复结果\n\n", "title")

                if result["installed"]:
                    self.preview_text.insert(tk.END, "✅ 成功安装以下依赖：\n", "ok")
                    for pkg in result["installed"]:
                        self.preview_text.insert(tk.END, f"  ✅ {pkg}\n", "ok")

                if result["failed"]:
                    self.preview_text.insert(tk.END, "\n❌ 以下依赖安装失败：\n", "err")
                    for pkg, err in result["failed"].items():
                        self.preview_text.insert(tk.END, f"  ❌ {pkg}: {err[:200]}\n", "err")
                    self.preview_text.insert(tk.END, "\n💡 请尝试手动安装：\n", "warn")
                    for pkg, err in result["failed"].items():
                        pip_name = REQUIRED_PACKAGES[pkg]["pip_name"]
                        self.preview_text.insert(tk.END, f"  {self.backend.venv_python} -m pip install {pip_name}\n", "cmd")

                if result["success"]:
                    self.preview_text.insert(tk.END, "\n✅ 所有依赖已就绪！正在重新加载数据...\n", "ok")
                    self.status_label.config(text="修复成功，正在加载数据...")
                    self.root.after(500, self._load_data)
                else:
                    self.preview_text.insert(tk.END, "\n⚠️ 部分修复失败，请查看上方错误信息\n", "warn")
                    self.status_label.config(text="修复未完全成功")

                self.preview_text.config(state=tk.DISABLED)

            self.root.after(0, done)

        threading.Thread(target=do_repair, daemon=True).start()

    # ============================================================
    # 数据加载
    # ============================================================
    def _load_data(self):
        """加载群聊和联系人数据"""
        if not self.backend.insight_path:
            self._show_error("未找到 wechat-insight", "请确保 wechat-insight 文件夹在 ~/Desktop/ 下")
            return

        self.group_listbox.delete(0, tk.END)
        self.contact_listbox.delete(0, tk.END)
        self.group_listbox.insert(tk.END, "正在加载群聊...")
        self.contact_listbox.insert(tk.END, "正在加载联系人...")
        self.group_count.config(text="加载中...")
        self.contact_count.config(text="加载中...")
        self.status_label.config(text="正在加载群聊和联系人列表...")

        def load():
            start = time.time()
            try:
                success, stdout, stderr = self.backend.run_command(["list"], timeout=120)
                elapsed = time.time() - start
                if success:
                    groups, contacts = self._parse_list_output(stdout)
                    self._load_queue.put(("success", groups, contacts, elapsed, stdout))
                else:
                    error_detail = stderr or stdout or "未知错误"
                    self._load_queue.put(("error", error_detail, elapsed))
            except Exception as e:
                elapsed = time.time() - start
                self._load_queue.put(("error", f"{type(e).__name__}: {e}", elapsed))

        threading.Thread(target=load, daemon=True).start()
        self.root.after(100, self._poll_load_queue)

    def _poll_load_queue(self):
        """在 Tk 主线程处理后台加载结果。"""
        try:
            result = self._load_queue.get_nowait()
        except queue.Empty:
            self.root.after(100, self._poll_load_queue)
            return

        if result[0] == "success":
            _, groups, contacts, elapsed, stdout = result
            self._update_lists(groups, contacts, elapsed, stdout)
        else:
            _, error_detail, elapsed = result
            self._show_load_error(f"{error_detail}\n\n加载耗时: {elapsed:.1f} 秒")

    def _show_load_error(self, error_msg):
        """显示加载错误"""
        short = error_msg[:100].replace('\n', ' ')
        self.group_listbox.delete(0, tk.END)
        self.group_listbox.insert(0, f"加载失败: {short}")
        self.group_count.config(text="加载失败")
        self.contact_count.config(text="加载失败")
        self.status_label.config(text="数据加载失败")

        self.preview_text.config(state=tk.NORMAL)
        self.preview_text.delete(1.0, tk.END)
        self.preview_text.insert(tk.END, "数据加载失败\n\n", "title")
        self.preview_text.insert(tk.END, "错误信息:\n", "subtitle")
        self.preview_text.insert(tk.END, error_msg[:3000] + "\n", "err")

        # 智能分析错误原因
        self.preview_text.insert(tk.END, "\n", "info")
        if "No module named" in error_msg:
            missing = error_msg.split("No module named")[1].strip().strip("'\"")
            self.preview_text.insert(tk.END, f"💡 缺少 Python 模块: {missing}\n", "warn")
            self.preview_text.insert(tk.END, "请点击「一键修复」按钮自动安装\n", "warn")
        elif "keys" in error_msg.lower() or "密钥" in error_msg:
            self.preview_text.insert(tk.END, "💡 密钥文件可能过期，需要重新提取\n", "warn")
            self.preview_text.insert(tk.END, "请在终端执行:\n", "info")
            self.preview_text.insert(tk.END, "  cd ~/Desktop/wechat-insight\n", "cmd")
            self.preview_text.insert(tk.END, "  .venv/bin/python wechat_insight_cli.py setup\n", "cmd")
        elif "Permission" in error_msg or "permission" in error_msg:
            self.preview_text.insert(tk.END, "💡 权限问题，请检查文件访问权限\n", "warn")
        else:
            self.preview_text.insert(tk.END, "💡 请尝试以下步骤：\n", "warn")
            self.preview_text.insert(tk.END, "  1. 点击「一键修复」安装依赖\n", "info")
            self.preview_text.insert(tk.END, "  2. 确保微信已登录\n", "info")
            self.preview_text.insert(tk.END, "  3. 如果仍然失败，请截图反馈\n", "info")

        self.preview_text.insert(tk.END, "\n手动测试命令:\n", "subtitle")
        self.preview_text.insert(tk.END, f"  cd {self.backend.insight_path}\n", "cmd")
        self.preview_text.insert(tk.END, f"  {self.backend.venv_python} wechat_insight_cli.py list\n", "cmd")
        self.preview_text.config(state=tk.DISABLED)

    def _show_error(self, title, message):
        self.group_listbox.insert(0, f"错误: {title}")
        self.group_count.config(text="错误")
        self.contact_count.config(text="错误")
        self.status_label.config(text=f"错误: {title}")
        messagebox.showerror(title, message)

    # ============================================================
    # 数据解析
    # ============================================================
    def _parse_list_output(self, output):
        """解析 wechat-insight list 命令的输出"""
        groups, contacts = [], []
        in_group = False
        in_contact = False

        for line in output.split("\n"):
            line_stripped = line.strip()
            if not line_stripped:
                continue

            # 检测分组标题
            if "群聊" in line_stripped and ("列表" in line_stripped or "Group" in line_stripped):
                in_group = True
                in_contact = False
                continue
            if "联系人" in line_stripped and ("列表" in line_stripped or "Contact" in line_stripped):
                in_group = False
                in_contact = True
                continue
            if "最近" in line_stripped and "天" in line_stripped:
                continue

            # 解析条目: "1. 群名 — 1234条" 或 "1. 群名 - 1234条"
            if ". " in line_stripped:
                # 尝试多种分隔符
                parts = None
                for sep in ["—", "-", "–"]:
                    if sep in line_stripped:
                        parts = line_stripped.split(sep)
                        break

                if parts and len(parts) >= 2:
                    name_part = parts[0].split(". ", 1)
                    if len(name_part) >= 2:
                        name = name_part[1].strip()
                        count_str = parts[-1].strip()
                        # 提取数字
                        try:
                            count = int(''.join(filter(str.isdigit, count_str)))
                        except:
                            count = 0

                        if in_group:
                            groups.append((name, count))
                        elif in_contact:
                            contacts.append((name, count))

        return groups, contacts

    def _update_lists(self, groups, contacts, elapsed=None, raw_output=None):
        """更新群聊和联系人列表"""
        self.group_listbox.delete(0, tk.END)
        for name, count in groups:
            self.group_listbox.insert(tk.END, f"群: {name} ({count}条)")
        if not groups:
            self.group_listbox.insert(tk.END, "未找到群聊")
        self.group_count.config(text=f"共 {len(groups)} 个群聊")

        self.contact_listbox.delete(0, tk.END)
        display_contacts = contacts[:100]
        for name, count in display_contacts:
            self.contact_listbox.insert(tk.END, f"人: {name} ({count}条)")
        if len(contacts) > 100:
            self.contact_listbox.insert(tk.END, f"... 还有 {len(contacts) - 100} 个联系人")
        if not contacts:
            self.contact_listbox.insert(tk.END, "未找到联系人")
        self.contact_count.config(text=f"共 {len(contacts)} 个联系人" + (f"（显示前100个）" if len(contacts) > 100 else ""))

        self.groups = groups
        self.contacts = contacts
        elapsed_text = f"，耗时 {elapsed:.1f} 秒" if elapsed is not None else ""
        self.status_label.config(text=f"已加载 {len(groups)} 个群聊, {len(contacts)} 个联系人{elapsed_text}")

        # 自动切换到预览模式
        self._update_preview()

    # ============================================================
    # 搜索
    # ============================================================
    def _on_group_search(self, e=None):
        keyword = self.group_search.get().strip().lower()
        if keyword == "搜索群聊...":
            keyword = ""
        self.group_listbox.delete(0, tk.END)
        for name, count in self.groups:
            if keyword in name.lower():
                self.group_listbox.insert(tk.END, f"群: {name} ({count}条)")

    def _on_contact_search(self, e=None):
        keyword = self.contact_search.get().strip().lower()
        if keyword == "搜索联系人...":
            keyword = ""
        self.contact_listbox.delete(0, tk.END)
        for name, count in self.contacts:
            if keyword in name.lower():
                self.contact_listbox.insert(tk.END, f"人: {name} ({count}条)")

    def _select_path(self):
        path = filedialog.askdirectory(title="选择导出目录", initialdir=self.export_path)
        if path:
            self.export_path = path
            self.path_entry.delete(0, tk.END)
            self.path_entry.insert(0, path)

    def _update_preview(self):
        """更新导出预览"""
        self.preview_text.config(state=tk.NORMAL)
        self.preview_text.delete(1.0, tk.END)
        self.preview_text.insert(tk.END, "导出预览\n\n", "title")

        g_sel = self.group_listbox.curselection()
        c_sel = self.contact_listbox.curselection()

        days_map = {"7": "最近7天", "30": "最近30天", "90": "最近90天", "0": "全部"}
        self.preview_text.insert(tk.END, f"  时间范围: {days_map.get(self.days_var.get(), '7天')}\n", "info")
        self.preview_text.insert(tk.END, f"  导出格式: JSONL\n", "info")
        self.preview_text.insert(tk.END, f"  导出目录: {self.export_path}\n\n", "info")

        # 列出选中的群聊
        if g_sel:
            self.preview_text.insert(tk.END, f"  已选群聊 ({len(g_sel)}个):\n", "subtitle")
            for idx in g_sel[:10]:
                text = self.group_listbox.get(idx)
                self.preview_text.insert(tk.END, f"    • {text}\n", "info")
            if len(g_sel) > 10:
                self.preview_text.insert(tk.END, f"    ... 还有 {len(g_sel) - 10} 个\n", "info")

        # 列出选中的联系人
        if c_sel:
            self.preview_text.insert(tk.END, f"\n  已选联系人 ({len(c_sel)}个):\n", "subtitle")
            for idx in c_sel[:10]:
                text = self.contact_listbox.get(idx)
                self.preview_text.insert(tk.END, f"    • {text}\n", "info")
            if len(c_sel) > 10:
                self.preview_text.insert(tk.END, f"    ... 还有 {len(c_sel) - 10} 个\n", "info")

        if g_sel or c_sel:
            self.preview_text.insert(tk.END, f"\n  总计: {len(g_sel)} 个群聊 + {len(c_sel)} 个联系人\n", "ok")
            self.preview_text.insert(tk.END, "\n  点击「开始导出」按钮进行导出\n", "info")
        else:
            self.preview_text.insert(tk.END, "  请在左侧选择要导出的群聊或联系人\n", "warn")
            self.preview_text.insert(tk.END, "  提示: 按住 Cmd 键可多选\n", "info")

        self.preview_text.config(state=tk.DISABLED)

    # ============================================================
    # 导出
    # ============================================================
    def _start_export(self):
        """开始导出"""
        g_sel = self.group_listbox.curselection()
        c_sel = self.contact_listbox.curselection()

        if not g_sel and not c_sel:
            messagebox.showwarning("提示", "请先在左侧选择要导出的群聊或联系人")
            return

        self.is_exporting = True
        self.export_btn.config(state=tk.DISABLED, text="导出中...")
        self.repair_btn.config(state=tk.DISABLED)
        self.progress.pack(side=tk.RIGHT, padx=10)
        self.progress.start(10)
        self.status_label.config(text="正在导出...")

        def do_export():
            # 构建导出命令参数
            args = ["export"]
            args.extend(["--days", self.days_var.get()])

            # 指定输出目录
            export_dir = self.path_entry.get().strip() or self.export_path
            os.makedirs(export_dir, exist_ok=True)
            args.extend(["-o", export_dir])

            # 指定群聊
            if g_sel:
                chat_names = []
                for idx in g_sel:
                    text = self.group_listbox.get(idx)
                    # 去掉 "群: " 前缀和 " (xxx条)" 后缀
                    name = text
                    if name.startswith("群: "):
                        name = name[3:]
                    if " (" in name:
                        name = name.rsplit(" (", 1)[0]
                    chat_names.append(name)
                args.extend(["--chats", ",".join(chat_names)])

            # 指定联系人
            if c_sel:
                contact_names = []
                for idx in c_sel:
                    text = self.contact_listbox.get(idx)
                    name = text
                    if name.startswith("人: "):
                        name = name[3:]
                    if " (" in name:
                        name = name.rsplit(" (", 1)[0]
                    contact_names.append(name)
                args.extend(["--contacts", ",".join(contact_names)])

            try:
                success, stdout, stderr = self.backend.run_command(args, timeout=300)
                self._export_queue.put((success, stdout, stderr, export_dir))
            except Exception as e:
                self._export_queue.put((False, "", f"{type(e).__name__}: {e}", export_dir))

        threading.Thread(target=do_export, daemon=True).start()
        self.root.after(100, self._poll_export_queue)

    def _poll_export_queue(self):
        """在 Tk 主线程处理导出结果，确保进度条一定能收尾。"""
        try:
            success, stdout, stderr, export_dir = self._export_queue.get_nowait()
        except queue.Empty:
            if self.is_exporting:
                self.root.after(100, self._poll_export_queue)
            return

        self._finish_export_ui()
        if success:
            self._show_export_success(stdout, export_dir)
        else:
            self._show_export_error(stderr or stdout or "未知错误")

    def _finish_export_ui(self):
        """停止导出忙碌状态并恢复按钮。"""
        self.progress.stop()
        self.progress.pack_forget()
        self.is_exporting = False
        self.export_btn.config(state=tk.NORMAL, text="开始导出")
        self.repair_btn.config(state=tk.NORMAL)

    def _show_export_success(self, stdout, export_dir):
        self.status_label.config(text="导出完成")

        self.preview_text.config(state=tk.NORMAL)
        self.preview_text.delete(1.0, tk.END)
        self.preview_text.insert(tk.END, "导出完成！\n\n", "title")

        if stdout:
            self.preview_text.insert(tk.END, "输出信息:\n", "subtitle")
            self.preview_text.insert(tk.END, stdout[:2000] + "\n", "info")

        if os.path.isdir(export_dir):
            files = [f for f in os.listdir(export_dir) if f.startswith("messages_")]
            if files:
                self.preview_text.insert(tk.END, f"\n导出文件 ({len(files)}个):\n", "subtitle")
                for f in files:
                    fpath = os.path.join(export_dir, f)
                    size_kb = os.path.getsize(fpath) / 1024
                    self.preview_text.insert(tk.END, f"  📄 {f} ({size_kb:.1f} KB)\n", "ok")

        self.preview_text.insert(tk.END, f"\n文件保存在: {export_dir}\n", "info")
        self.preview_text.config(state=tk.DISABLED)

        messagebox.showinfo("导出成功", f"导出完成！\n\n文件已保存到:\n{export_dir}")
        if messagebox.askyesno("打开文件夹", "是否打开导出目录？"):
            subprocess.run(["open", export_dir])

    def _show_export_error(self, err):
        self.status_label.config(text="导出失败")

        self.preview_text.config(state=tk.NORMAL)
        self.preview_text.delete(1.0, tk.END)
        self.preview_text.insert(tk.END, "导出失败\n\n", "title")
        self.preview_text.insert(tk.END, "错误信息:\n", "subtitle")
        self.preview_text.insert(tk.END, err[:3000] + "\n", "err")

        if "No module named" in err:
            self.preview_text.insert(tk.END, "\n💡 缺少依赖，请点击「一键修复」\n", "warn")
        self.preview_text.config(state=tk.DISABLED)

        messagebox.showerror("导出失败", f"导出失败:\n{err[:500]}")

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    WeChatExporterGUI().run()
