# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
from PyInstaller.utils.hooks import collect_all

root = Path(SPECPATH)

extra_datas = [(str(root / 'static'), 'static')]
if (root / 'meme_sounds').exists():
    extra_datas.append((str(root / 'meme_sounds'), 'meme_sounds'))
extra_binaries = []
extra_hidden = []
for pkg in ('sounddevice', 'numpy', 'webview', 'pythonnet', 'edge_tts', 'comtypes', 'pyaudiowpatch', 'supertonic', 'onnxruntime', 'sherpa_onnx'):
    try:
        d, b, h = collect_all(pkg)
        extra_datas += d
        extra_binaries += b
        extra_hidden += h
    except Exception:
        pass

a = Analysis(
    ['desktop_app.py'],
    pathex=[str(root)],
    binaries=extra_binaries,
    datas=extra_datas,
    hiddenimports=[
        'uvicorn',
        'uvicorn.logging',
        'uvicorn.loops',
        'uvicorn.loops.auto',
        'uvicorn.protocols',
        'uvicorn.protocols.http',
        'uvicorn.protocols.http.auto',
        'uvicorn.protocols.websockets',
        'uvicorn.protocols.websockets.auto',
        'uvicorn.lifespan',
        'uvicorn.lifespan.on',
        'starlette',
        'fastapi',
        'webview',
        'pythonnet',
        'clr_loader',
        'sounddevice',
        'soundfile',
        'numpy',
        'edge_tts',
        'keyboard',
        'mouse',
        'psutil',
        'openai',
        'google.genai',
        'speech_recognition',
        'pyperclip',
        'server',
        'bot_service',
        'ai_brain',
        'audio_engine',
        'auto_tracker',
        'hotkey_listener',
        'ptt_controller',
        'chat_typer',
        'config',
        'paths',
        'game_profiles',
        'game_detector',
        'hud_bridge',
        'action_wheel_bridge',
        'cs2_util',
        'cs2_context',
        'conversation_analysis',
        'cs2_gameplay',
        'cs2_radar_scanner',
        'mss',
        'fallback_pool',
        'en_lines',
        'tts_prewarm',
        'praise',
        'tone',
        'calibration',
        'match_summary',
        'people_memory',
        'identity',
        'languages',
        'fast_tts',
        'attitude',
        'conversation_log',
        'local_stt',
        'personas',
        'meme_audio',
        'voice_commands',
        'match_history',
        'presets',
        'voice_listener',
        'process_loopback',
        'footstep_detector',
        'comtypes',
        'pyaudiowpatch',
        *extra_hidden,
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='GameVoiceAI',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='GameVoiceAI',
)
