@echo off
chcp 65001 >nul
setlocal
set "SKILL_DIR=%~dp0"
set "VENV_PY=%SKILL_DIR%.venv\Scripts\python.exe"

if not exist "%VENV_PY%" (
    echo 还没有安装运行环境，请先双击 setup.bat 完成安装。
    pause
    exit /b 1
)

if "%~1"=="" (
    echo 请把一个或多个人像图片拖到本文件上。
    echo 本工具只处理人像，风景/动物/物体图片请勿使用。
    pause
    exit /b 1
)

for %%F in (%*) do (
    "%VENV_PY%" "%SKILL_DIR%scripts\remove_bg.py" "%%~fF" --output-dir "%%~dpF..\Output\抠图"
)
echo.
echo 处理结束。原图未做任何修改。
pause
