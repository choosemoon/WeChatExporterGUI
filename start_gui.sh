#!/bin/zsh
# ============================================================
#  微信聊天记录导出工具 - 一键启动脚本 v3.0
#  自动查找 Python + Tkinter，启动图形界面
# ============================================================

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${GREEN}"
echo "╔══════════════════════════════════════════════════╗"
echo "║   微信聊天记录导出工具 v3.0                     ║"
echo "║   点点鼠标，轻松导出微信消息                     ║"
echo "╚══════════════════════════════════════════════════╝"
echo -e "${NC}"

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo -e "${BLUE}[1/3] 查找可用 Python + Tkinter...${NC}"

PYTHON_CMD=""
TK_VERSION=""

# 收集所有候选 Python 路径
CANDIDATES=""

# Homebrew Cellar 中的 python
if [ -d /opt/homebrew/Cellar ]; then
    CANDIDATES="$CANDIDATES $(find /opt/homebrew/Cellar/python@* -name 'python3' -type f 2>/dev/null)"
fi

# Homebrew opt 中的 python
if [ -d /opt/homebrew/opt ]; then
    CANDIDATES="$CANDIDATES $(find /opt/homebrew/opt -maxdepth 3 -name 'python3' -type f 2>/dev/null)"
fi

# which 查找
for cmd in python3 python3.13 python3.12 python3.11; do
    p=$(which $cmd 2>/dev/null)
    if [ -n "$p" ] && [ -f "$p" ]; then
        CANDIDATES="$CANDIDATES $p"
    fi
done

# miniconda / anaconda
for p in "$HOME/miniconda3/bin/python3" "$HOME/anaconda3/bin/python3" "$HOME/miniforge3/bin/python3"; do
    if [ -f "$p" ]; then
        CANDIDATES="$CANDIDATES $p"
    fi
done

# 系统
if [ -f /usr/local/bin/python3 ]; then
    CANDIDATES="$CANDIDATES /usr/local/bin/python3"
fi
if [ -f /usr/bin/python3 ]; then
    CANDIDATES="$CANDIDATES /usr/bin/python3"
fi

# 去重
CANDIDATES=$(echo $CANDIDATES | tr ' ' '\n' | sort -u | grep -v '^$')

echo "  找到 $(echo $CANDIDATES | wc -w | tr -d ' ') 个 Python，正在测试 Tkinter..."
echo ""

for py in $(echo $CANDIDATES); do
    ver=$("$py" --version 2>&1 | awk '{print $2}')
    [ -z "$ver" ] && continue

    printf "  测试 %-20s %-50s " "$ver" "$py"

    result=$("$py" -c "
import tkinter,sys
try:
    r=tkinter.Tk()
    v=tkinter.Tcl().eval('info patchlevel')
    r.destroy()
    sys.stdout.write('OK:'+v)
except Exception as e:
    sys.stdout.write('FAIL:'+str(e)[:60])
" 2>&1)

    if echo "$result" | grep -q "^OK:"; then
        tk_ver=$(echo "$result" | sed 's/^OK://')
        tk_maj=$(echo "$tk_ver" | cut -d. -f1)
        tk_min=$(echo "$tk_ver" | cut -d. -f2)
        if [ "$tk_maj" -gt 8 ] || { [ "$tk_maj" -eq 8 ] && [ "$tk_min" -ge 6 ]; }; then
            echo -e "${GREEN}Tk $tk_ver${NC}"
            PYTHON_CMD="$py"
            TK_VERSION="$tk_ver"
            break
        else
            echo -e "${YELLOW}Tk $tk_ver 太旧（需要 >= 8.6）${NC}"
        fi
    else
        msg=$(echo "$result" | sed 's/^FAIL://' | head -c 50)
        echo -e "${RED}无 Tkinter${NC}"
    fi
done

echo ""

if [ -z "$PYTHON_CMD" ]; then
    echo -e "${RED}没有找到可用的 Python + Tkinter (Tk >= 8.6)${NC}"
    echo ""
    echo "请执行以下命令安装："
    echo ""
    echo "  brew install python-tk@3.13"
    echo ""
    echo "安装后重新运行本脚本即可。"
    echo ""
    read "?按 Enter 退出..."
    exit 1
fi

echo -e "${GREEN}使用: $PYTHON_CMD (Tk $TK_VERSION)${NC}"

echo ""
echo -e "${BLUE}[2/3] 检查 wechat-insight 环境...${NC}"

INSIGHT_PATH=""
for p in "$HOME/Desktop/wechat-insight" "$HOME/wechat-insight"; do
    if [ -d "$p" ]; then
        INSIGHT_PATH="$p"
        break
    fi
done

if [ -n "$INSIGHT_PATH" ]; then
    echo "  wechat-insight: $INSIGHT_PATH"

    # 检查 .venv
    if [ -f "$INSIGHT_PATH/.venv/bin/python3" ]; then
        VENV_PY="$INSIGHT_PATH/.venv/bin/python3"
        VENV_VER=$("$VENV_PY" --version 2>&1 | awk '{print $2}')
        echo "  .venv Python: $VENV_VER"

        # 检查依赖
        DEP_OK=true
        if ! "$VENV_PY" -c "from Crypto.Cipher import AES" 2>/dev/null; then
            echo -e "  ${YELLOW}pycryptodome: 未安装（GUI 中可一键修复）${NC}"
            DEP_OK=false
        else
            echo -e "  ${GREEN}pycryptodome: 已安装${NC}"
        fi

        if ! "$VENV_PY" -c "import zstandard" 2>/dev/null; then
            echo -e "  ${YELLOW}zstandard: 未安装（GUI 中可一键修复）${NC}"
            DEP_OK=false
        else
            echo -e "  ${GREEN}zstandard: 已安装${NC}"
        fi
    else
        echo -e "  ${RED}.venv 不存在${NC}"
    fi

    # 检查密钥
    if [ -f "$HOME/.config/wechat-keys.json" ]; then
        echo -e "  ${GREEN}密钥文件: 已存在${NC}"
    else
        echo -e "  ${RED}密钥文件: 不存在（需先运行 setup）${NC}"
    fi
else
    echo -e "  ${RED}wechat-insight: 未找到${NC}"
fi

echo ""
echo -e "${BLUE}[3/3] 启动图形界面...${NC}"
echo ""

"$PYTHON_CMD" "$SCRIPT_DIR/wechat_exporter_gui.py"
exit_code=$?

if [ $exit_code -ne 0 ]; then
    echo ""
    echo -e "${RED}启动失败（错误码: $exit_code）${NC}"
    echo "手动运行: $PYTHON_CMD $SCRIPT_DIR/wechat_exporter_gui.py"
    read "?按 Enter 退出..."
fi
