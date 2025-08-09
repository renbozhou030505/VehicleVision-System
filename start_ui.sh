#!/bin/bash

# --- VehicleVision UI 启动脚本 ---

# 1. 确定脚本自身的绝对路径，这样无论从哪里调用它都不会出错。
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"

# 2. 确定项目总目录 (Whole_project) 和虚拟环境 (venv) 的路径。
#    我们假设 .venv 文件夹在当前目录 (VehicleVision_UI) 的上一级。
PROJECT_ROOT_DIR="$(dirname "$SCRIPT_DIR")"
VENV_PATH="$PROJECT_ROOT_DIR/.venv/bin/activate"

# 3. 检查虚拟环境是否存在，如果不存在则报错退出。
if [ ! -f "$VENV_PATH" ]; then
    echo "错误：找不到虚拟环境激活脚本: $VENV_PATH"
    # 使用 zenity (GNOME的对话框工具) 弹出一个错误提示框
    zenity --error --text="找不到虚拟环境，请在 'Whole_project' 目录下重新创建！" --width=400
    exit 1
fi

# 4. 激活虚拟环境。
#    source 命令会在当前的shell会话中执行脚本，这是激活的关键。
source "$VENV_PATH"

# 5. 进入UI程序的目录 (虽然 SCRIPT_DIR 已经是了，但再次确认更稳妥)。
cd "$SCRIPT_DIR"

# 6. 运行主Python程序。
#    使用 exec 会让Python进程替换掉当前的bash脚本进程，程序关闭后不会留下僵尸进程。
echo "正在启动 VehicleVision UI..."
exec python3 main.py
