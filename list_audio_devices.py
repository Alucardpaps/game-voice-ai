import sounddevice as sd

print("--- DEFAULT DEVICES ---")
print("Default device:", sd.default.device)

print("\n--- ALL AUDIO DEVICES ---")
for idx, d in enumerate(sd.query_devices()):
    name = d["name"]
    max_in = d["max_input_channels"]
    max_out = d["max_output_channels"]
    hostapi = sd.query_hostapis(d["hostapi"])["name"]
    print(f"[{idx:2d}] in={max_in} out={max_out} | {hostapi:16s} | {name}")
