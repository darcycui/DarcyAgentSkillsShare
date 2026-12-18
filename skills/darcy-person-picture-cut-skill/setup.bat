@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "VENV_PY=%~dp0.venv\Scripts\python.exe"

where python >nul 2>nul
if errorlevel 1 (
    echo 未找到 Python。请先安装 Python 3.14，并勾选“Add python.exe to PATH”。
    goto :fail
)

if not exist "%VENV_PY%" (
    echo [1/4] 创建独立 Python 环境...
    python -m venv "%~dp0.venv"
    if errorlevel 1 goto :fail
)

echo [2/4] 升级 pip...
"%VENV_PY%" -m pip install --upgrade pip -i https://pypi.tuna.tsinghua.edu.cn/simple
if errorlevel 1 (
    echo 镜像源不可用，改用官方源重试...
    "%VENV_PY%" -m pip install --upgrade pip
    if errorlevel 1 goto :fail
)

echo [3/4] 安装依赖（首次可能需要几分钟）...
"%VENV_PY%" -m pip install -r "%~dp0requirements.txt" -i https://pypi.tuna.tsinghua.edu.cn/simple
if errorlevel 1 (
    echo 镜像源不可用，改用官方源重试...
    "%VENV_PY%" -m pip install -r "%~dp0requirements.txt"
    if errorlevel 1 goto :fail
)

echo [4/4] 检查并下载人像模型（约 928MB，仅首次）...
"%VENV_PY%" -c "from rembg import new_session; new_session('birefnet-portrait')"
if errorlevel 1 goto :fail

echo.
echo 安装完成！可以把图片拖到“抠图.bat”上使用。
pause
exit /b 0

:fail
echo.
echo 安装失败，请把上面的错误信息发给助手。
pause
exit /b 1
