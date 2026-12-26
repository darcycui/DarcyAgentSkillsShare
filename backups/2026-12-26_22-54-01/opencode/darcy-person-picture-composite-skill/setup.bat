@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "VENV_PY=%~dp0.venv\Scripts\python.exe"

where python >nul 2>nul
if errorlevel 1 (
    echo 未找到 Python，请先安装 Python 3.14 并勾选 "Add python.exe to PATH"。
    goto :fail
)

if not exist "%VENV_PY%" (
    echo [1/3] 创建技能专用虚拟环境 .venv ...
    python -m venv "%~dp0.venv"
    if errorlevel 1 goto :fail
)

echo [2/3] 升级 pip...
"%VENV_PY%" -m pip install --upgrade pip -i https://pypi.tuna.tsinghua.edu.cn/simple
if errorlevel 1 "%VENV_PY%" -m pip install --upgrade pip

echo [3/3] 安装依赖（仅 Python 包，不下载任何模型）...
"%VENV_PY%" -m pip install -r "%~dp0requirements.txt" -i https://pypi.tuna.tsinghua.edu.cn/simple
if errorlevel 1 "%VENV_PY%" -m pip install -r "%~dp0requirements.txt"
if errorlevel 1 goto :fail

"%VENV_PY%" -c "import PIL, numpy, scipy, skimage; print('依赖检查通过')"
if errorlevel 1 goto :fail
echo.
echo 安装完成！现在可以让人像合成技能开始工作了。
pause
exit /b 0

:fail
echo.
echo 安装失败，请把上面的错误信息发给助手。
pause
exit /b 1
