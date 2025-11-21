@echo off
chcp 65001 >nul
title 实时语音转写翻译系统

echo ================================================
echo   实时语音转写翻译系统 - 启动器
echo ================================================
echo.

REM 检查Python是否安装
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未检测到Python环境
    echo 请先安装Python 3.8-3.11: https://www.python.org/downloads/
    pause
    exit /b 1
)

echo [1/4] 检测Python环境...
python --version

REM 检查虚拟环境
if exist "venv\Scripts\activate.bat" (
    echo [2/4] 激活虚拟环境...
    call venv\Scripts\activate.bat
) else (
    echo [2/4] 未检测到虚拟环境，使用全局Python
)

REM 检查依赖
echo [3/4] 检查依赖包...
python -c "import soundcard, faster_whisper, transformers" >nul 2>&1
if errorlevel 1 (
    echo [警告] 依赖包未完全安装
    echo 正在自动安装依赖...
    pip install -r requirements.txt
    if errorlevel 1 (
        echo [错误] 依赖安装失败，请手动运行: pip install -r requirements.txt
        pause
        exit /b 1
    )
)

REM 启动程序
echo [4/4] 启动程序...
echo.
echo ================================================
echo   程序启动中，首次运行会下载模型文件（约3GB）
echo   请保持网络畅通，下载时间约10-30分钟
echo ================================================
echo.

python main.py

if errorlevel 1 (
    echo.
    echo [错误] 程序异常退出
    pause
)
