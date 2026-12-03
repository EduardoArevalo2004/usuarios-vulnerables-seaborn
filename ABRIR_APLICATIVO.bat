@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Aplicativo - Usuarios vulnerables de la via
set "UV=uv"
where uv >nul 2>nul
if errorlevel 1 (
  if exist "%USERPROFILE%\.local\bin\uv.exe" (
    set "UV=%USERPROFILE%\.local\bin\uv.exe"
  ) else (
    echo Instalando uv por unica vez...
    powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
    set "UV=%USERPROFILE%\.local\bin\uv.exe"
  )
)
echo.
echo  Abriendo el aplicativo... la primera vez tarda 1 o 2 minutos.
echo  Se abrira solo en el navegador (http://localhost:8501).
echo  NO cierres esta ventana mientras uses el aplicativo.
echo.
"%UV%" run --python 3.12 --with-requirements requirements.txt streamlit run app_usuarios_vulnerables.py
pause
