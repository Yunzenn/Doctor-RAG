@echo off
chcp 65001 >nul
title Doctor RAG - 一键打包工具

echo.
echo  ╔═══════════════════════════════════════════╗
echo  ║     Doctor RAG 一键打包工具               ║
echo  ╚═══════════════════════════════════════════╝
echo.

:: ─────────────────────────────────────────
:: 步骤 1：检查 Python
:: ─────────────────────────────────────────
echo [1/4] 检查 Python 环境...
python --version >nul 2>&1
if errorlevel 1 (
    echo.
    echo  ❌ 错误: 未找到 Python
    echo  请先安装 Python 3.10+: https://www.python.org/downloads/
    echo  安装时请勾选 "Add Python to PATH"
    echo.
    pause
    exit /b 1
)
for /f "tokens=*" %%i in ('python --version 2^>^&1') do echo  ✅ %%i

:: ─────────────────────────────────────────
:: 步骤 2：安装依赖
:: ─────────────────────────────────────────
echo.
echo [2/4] 安装 Python 依赖...
pip install -r scripts\requirements.txt --quiet
if errorlevel 1 (
    echo  ⚠️ 部分依赖安装失败，尝试继续...
)
pip install pyinstaller --quiet
echo  ✅ 依赖安装完成

:: ─────────────────────────────────────────
:: 步骤 3：PyInstaller 打包
:: ─────────────────────────────────────────
echo.
echo [3/4] 正在打包为 exe（可能需要 1-3 分钟）...

:: 清理旧的构建文件
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist Doctor_RAG_Demo.spec del /q Doctor_RAG_Demo.spec

pyinstaller ^
    --onefile ^
    --windowed ^
    --name Doctor_RAG_Demo ^
    --add-data "questions;questions" ^
    --add-data "fastgpt_prompts;fastgpt_prompts" ^
    --add-data "scripts;scripts" ^
    --hidden-import requests ^
    --hidden-import tqdm ^
    --hidden-import fitz ^
    --hidden-import jieba ^
    gui.py

if errorlevel 1 (
    echo.
    echo  ❌ 打包失败，请检查上方错误信息
    echo.
    pause
    exit /b 1
)

:: ─────────────────────────────────────────
:: 步骤 4：完成
:: ─────────────────────────────────────────
echo.
echo [4/4] 打包完成!
echo.
echo  ╔═══════════════════════════════════════════╗
echo  ║  可执行文件: dist\Doctor_RAG_Demo.exe       ║
echo  ║                                           ║
echo  ║  双击 exe 即可运行，无需 Python 环境      ║
echo  ╚═══════════════════════════════════════════╝
echo.

:: 打开 dist 文件夹
explorer dist

pause
