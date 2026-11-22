import sounddevice as sd
import numpy as np

print("=== SOUND DEVICE DIAGNOSTIC ===")
print("Default Devices [in, out]:", sd.default.device)

devices = sd.query_devices()
print("\n--- OUTPUT DEVICES ---")
for idx, d in enumerate(devices):
    if d['max_output_channels'] > 0:
        is_def = (idx == sd.default.device[1])
        print(f"ID {idx:2d} {'[DEFAULT]' if is_def else '         '}: {d['name']} (Channels: {d['max_output_channels']}, HostAPI: {d['hostapi']})")

print("\n--- INPUT DEVICES ---")
for idx, d in enumerate(devices):
    if d['max_input_channels'] > 0:
        is_def = (idx == sd.default.device[0])
        print(f"ID {idx:2d} {'[DEFAULT]' if is_def else '         '}: {d['name']} (Channels: {d['max_input_channels']}, HostAPI: {d['hostapi']})")
