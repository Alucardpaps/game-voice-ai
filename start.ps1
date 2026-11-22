Set-Location -LiteralPath $PSScriptRoot
$exe = Join-Path $PSScriptRoot "GameVoiceAI.exe"
$dist = Join-Path $PSScriptRoot "dist\GameVoiceAI\GameVoiceAI.exe"
$pyw = Join-Path $PSScriptRoot ".venv\Scripts\pythonw.exe"
if (Test-Path $exe) { Start-Process $exe; exit }
if (Test-Path $dist) { Start-Process $dist; exit }
if (Test-Path $pyw) { Start-Process $pyw -ArgumentList "`"$PSScriptRoot\desktop_app.py`""; exit }
Start-Process pythonw -ArgumentList "`"$PSScriptRoot\desktop_app.py`""
