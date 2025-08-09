#!/bin/bash

# --- VehicleVision Engine 启动脚本 ---

# 1. 确定脚本自身的绝对路径，确保无论从哪里调用都能找到项目
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"

# 2. 进入项目目录
cd "$SCRIPT_DIR"

# 3. 设置CUDA库路径 (这是一个非常重要的保险措施)
#    虽然.bashrc里应该有，但在systemd服务中有时需要明确指定
export LD_LIBRARY_PATH=/usr/local/cuda/targets/aarch64-linux/lib${LD_LIBRARY_PATH:+:${LD_LIBRARY_PATH}}

# 4. 确定要使用的Python解释器
#    我们直接使用系统的 python3，因为所有依赖都是全局安装的
PYTHON_EXEC=$(which python3)

# 5. 检查Python解释器是否存在
if [ -z "$PYTHON_EXEC" ]; then
    echo "错误：在PATH中找不到 'python3' 可执行文件。"
    exit 1
fi

# 6. 运行主Python程序
#    使用 exec 会让Python进程替换掉当前的bash脚本进程
echo "正在启动 VehicleVision Engine..."
exec "$PYTHON_EXEC" engine_main.py
