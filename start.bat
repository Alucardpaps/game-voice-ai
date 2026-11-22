@echo off
cd /d "%~dp0"

if exist "EXE\GameVoiceAI.exe" (
  start "" "%~dp0EXE\GameVoiceAI.exe"
  exit /b 0
)
if exist "GameVoiceAI.exe" (
  start "" "%~dp0GameVoiceAI.exe"
  exit /b 0
)
if exist "dist\GameVoiceAI\GameVoiceAI.exe" (
  start "" "%~dp0dist\GameVoiceAI\GameVoiceAI.exe"
  exit /b 0
)

if exist ".venv\Scripts\pythonw.exe" (
  start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0desktop_app.py"
  exit /b 0
)

start "" pythonw "%~dp0desktop_app.py"
exit /b 0
