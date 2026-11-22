import os
import shutil
import subprocess
import time
import psutil

BASE = r"C:\Users\apo_q\.gemini\antigravity\scratch\game-voice-ai"
os.chdir(BASE)

# 1. Kill running GameVoiceAI processes
print("[1/4] Stopping existing GameVoiceAI processes...")
for p in psutil.process_iter(['pid', 'name', 'exe']):
    try:
        exe = p.info['exe'] or ''
        if 'gamevoiceai' in p.info['name'].lower() or ('game-voice-ai' in exe.lower() and 'gamevoiceai.exe' in exe.lower()):
            print(f"Killing process {p.info['pid']} ({p.info['name']})")
            p.kill()
    except Exception:
        pass
time.sleep(1.5)

# 2. Rebuild with PyInstaller
print("[2/4] Running PyInstaller build...")
cmd = [
    os.path.join(BASE, ".venv", "Scripts", "pyinstaller.exe"),
    "--noconfirm",
    "--clean",
    "GameVoiceAI.spec"
]
res = subprocess.run(cmd, capture_output=True, text=True)
if res.returncode != 0:
    print("[ERROR] PyInstaller failed!")
    print(res.stderr[-500:])
    exit(1)
print("[OK] PyInstaller build completed successfully.")

# 3. Copy to EXE folder
print("[3/4] Copying build to EXE folder...")
src_dir = os.path.join(BASE, "dist", "GameVoiceAI")
dst_dir = os.path.join(BASE, "EXE")

if not os.path.exists(dst_dir):
    os.makedirs(dst_dir, exist_ok=True)

# Copy all files
for item in os.listdir(src_dir):
    s = os.path.join(src_dir, item)
    d = os.path.join(dst_dir, item)
    if os.path.isdir(s):
        if os.path.exists(d):
            shutil.rmtree(d)
        shutil.copytree(s, d)
    else:
        shutil.copy2(s, d)

print("[OK] All files copied to EXE folder.")

# 4. Sync config.json to EXE/config.json
cfg_src = os.path.join(BASE, "config.json")
cfg_dst = os.path.join(dst_dir, "config.json")
if os.path.exists(cfg_src):
    shutil.copy2(cfg_src, cfg_dst)
    print("[OK] config.json synced to EXE/config.json.")

for old_log in ("out.log", "err.log", "crash.log"):
    lp = os.path.join(dst_dir, old_log)
    if os.path.exists(lp):
        try:
            os.remove(lp)
        except Exception:
            pass

# 5. Relaunch EXE/GameVoiceAI.exe on user desktop
exe_file = os.path.join(dst_dir, "GameVoiceAI.exe")
if os.path.exists(exe_file):
    subprocess.Popen(["explorer.exe", exe_file])
    time.sleep(3)
    print("[OK] Relaunched EXE/GameVoiceAI.exe via Explorer.")

print("\n>>> BUILD AND DEPLOY COMPLETED 100% SUCCESSFULLY! <<<")
