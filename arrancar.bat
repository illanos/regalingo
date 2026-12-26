@echo off
rem Arranca Regalingo en Windows: doble clic en este fichero.
rem La primera vez instala uv (si falta), Python y las dependencias.
chcp 65001 >nul
cd /d "%~dp0"
set "PATH=%USERPROFILE%\.local\bin;%PATH%"

where uv >nul 2>nul
if errorlevel 1 (
  echo Instalando uv ^(se encarga de Python; solo la primera vez^)...
  powershell -NoProfile -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  if errorlevel 1 goto error
)

uv run --no-dev python -m app %*
if errorlevel 1 goto error
goto :eof

:error
echo.
echo Algo ha fallado. Revisa los mensajes de arriba.
pause
