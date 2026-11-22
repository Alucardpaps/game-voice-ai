@echo off
cd /d "%~dp0"
echo [*] GameVoiceAI.exe paketleniyor (konsolsuz)...
where uv >nul 2>nul
if %errorlevel% equ 0 (
  uv run pyinstaller --noconfirm GameVoiceAI.spec
) else if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m pip install pyinstaller -q
  ".venv\Scripts\python.exe" -m PyInstaller --noconfirm GameVoiceAI.spec
) else (
  py -3 -m pip install pyinstaller -q
  py -3 -m PyInstaller --noconfirm GameVoiceAI.spec
)
if exist "dist\GameVoiceAI\GameVoiceAI.exe" (
  if exist "EXE" rmdir /s /q "EXE"
  xcopy /e /i /y "dist\GameVoiceAI" "EXE" >nul
  echo.
  echo [OK] EXE\GameVoiceAI.exe
) else (
  echo [!] Paketleme basarisiz.
  pause
)
