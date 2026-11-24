"""Tek bir uygulamanın (ve alt işlemlerinin) sesini yakalar — Windows 10 2004+ / 11.

Kulaklık loopback'i her şeyi karışık verir (oyun + Discord + müzik). WASAPI
"process loopback" ise yalnızca hedef işlem ağacının sesini verir; böylece oyun
sesi ve Discord sesi ayrı ayrı dinlenebilir.

Arayüz footstep_detector.LoopbackCapture ile aynıdır: open(), read(), close(),
sample_rate, channels, device_name.
"""
from __future__ import annotations

import collections
import ctypes
import threading
import time
from ctypes import POINTER, byref, c_float, c_uint32, c_uint64, c_ulong, c_void_p, wintypes
from typing import Deque, List, Optional

import numpy as np

import comtypes
from comtypes import COMMETHOD, GUID, HRESULT, IUnknown

# ----------------------------------------------------------------------------- COM tanımları
CLSCTX_ALL = 23
AUDCLNT_SHAREMODE_SHARED = 0
AUDCLNT_STREAMFLAGS_LOOPBACK = 0x00020000
AUDCLNT_STREAMFLAGS_EVENTCALLBACK = 0x00040000
AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM = 0x80000000
AUDCLNT_STREAMFLAGS_SRC_DEFAULT_QUALITY = 0x08000000
AUDCLNT_BUFFERFLAGS_SILENT = 0x2
WAVE_FORMAT_IEEE_FLOAT = 3
VT_BLOB = 65
AUDIOCLIENT_ACTIVATION_TYPE_PROCESS_LOOPBACK = 1
PROCESS_LOOPBACK_MODE_INCLUDE_TARGET_PROCESS_TREE = 0
VIRTUAL_AUDIO_DEVICE_PROCESS_LOOPBACK = "VAD\\Process_Loopback"


class WAVEFORMATEX(ctypes.Structure):
    _fields_ = [
        ("wFormatTag", wintypes.WORD), ("nChannels", wintypes.WORD), ("nSamplesPerSec", wintypes.DWORD),
        ("nAvgBytesPerSec", wintypes.DWORD), ("nBlockAlign", wintypes.WORD), ("wBitsPerSample", wintypes.WORD),
        ("cbSize", wintypes.WORD),
    ]


class AUDIOCLIENT_PROCESS_LOOPBACK_PARAMS(ctypes.Structure):
    _fields_ = [("TargetProcessId", wintypes.DWORD), ("ProcessLoopbackMode", ctypes.c_int)]


class AUDIOCLIENT_ACTIVATION_PARAMS(ctypes.Structure):
    _fields_ = [("ActivationType", ctypes.c_int), ("ProcessLoopbackParams", AUDIOCLIENT_PROCESS_LOOPBACK_PARAMS)]


class BLOB(ctypes.Structure):
    _fields_ = [("cbSize", c_ulong), ("pBlobData", c_void_p)]


class PROPVARIANT(ctypes.Structure):
    _fields_ = [("vt", ctypes.c_ushort), ("r1", ctypes.c_ushort), ("r2", ctypes.c_ushort), ("r3", ctypes.c_ushort),
                ("blob", BLOB)]


class IAudioCaptureClient(IUnknown):
    _iid_ = GUID("{C8ADBD64-E71E-48a0-A4DE-185C395CD317}")
    _methods_ = [
        COMMETHOD([], HRESULT, "GetBuffer", (["out"], POINTER(POINTER(ctypes.c_byte)), "data"),
                  (["out"], POINTER(c_uint32), "frames"), (["out"], POINTER(wintypes.DWORD), "flags"),
                  (["out"], POINTER(c_uint64), "devpos"), (["out"], POINTER(c_uint64), "qpc")),
        COMMETHOD([], HRESULT, "ReleaseBuffer", (["in"], c_uint32, "frames")),
        COMMETHOD([], HRESULT, "GetNextPacketSize", (["out"], POINTER(c_uint32), "frames")),
    ]


class IAudioClient(IUnknown):
    _iid_ = GUID("{1CB9AD4C-DBFA-4c32-B178-C2F568A703B2}")
    _methods_ = [
        COMMETHOD([], HRESULT, "Initialize", (["in"], ctypes.c_int, "mode"), (["in"], wintypes.DWORD, "flags"),
                  (["in"], ctypes.c_longlong, "duration"), (["in"], ctypes.c_longlong, "period"),
                  (["in"], POINTER(WAVEFORMATEX), "fmt"), (["in"], POINTER(GUID), "session")),
        COMMETHOD([], HRESULT, "GetBufferSize", (["out"], POINTER(c_uint32), "n")),
        COMMETHOD([], HRESULT, "GetStreamLatency", (["out"], POINTER(ctypes.c_longlong), "lat")),
        COMMETHOD([], HRESULT, "GetCurrentPadding", (["out"], POINTER(c_uint32), "pad")),
        COMMETHOD([], HRESULT, "IsFormatSupported", (["in"], ctypes.c_int, "mode"), (["in"], POINTER(WAVEFORMATEX), "fmt"),
                  (["out"], POINTER(POINTER(WAVEFORMATEX)), "closest")),
        COMMETHOD([], HRESULT, "GetMixFormat", (["out"], POINTER(POINTER(WAVEFORMATEX)), "fmt")),
        COMMETHOD([], HRESULT, "GetDevicePeriod", (["out"], POINTER(ctypes.c_longlong), "d"), (["out"], POINTER(ctypes.c_longlong), "m")),
        COMMETHOD([], HRESULT, "Start"),
        COMMETHOD([], HRESULT, "Stop"),
        COMMETHOD([], HRESULT, "Reset"),
        COMMETHOD([], HRESULT, "SetEventHandle", (["in"], wintypes.HANDLE, "h")),
        COMMETHOD([], HRESULT, "GetService", (["in"], POINTER(GUID), "iid"), (["out"], POINTER(POINTER(IUnknown)), "obj")),
    ]


class IActivateAudioInterfaceAsyncOperation(IUnknown):
    _iid_ = GUID("{72A22D78-CDE4-431D-B8CC-843A71199B6D}")
    _methods_ = [
        COMMETHOD([], HRESULT, "GetActivateResult", (["out"], POINTER(HRESULT), "hr"),
                  (["out"], POINTER(POINTER(IUnknown)), "iface")),
    ]


class IActivateAudioInterfaceCompletionHandler(IUnknown):
    _iid_ = GUID("{41D949AB-9862-444A-80F6-C261334DA5EB}")
    _methods_ = [
        COMMETHOD([], HRESULT, "ActivateCompleted", (["in"], POINTER(IActivateAudioInterfaceAsyncOperation), "op")),
    ]


class IAgileObject(IUnknown):
    _iid_ = GUID("{94ea2b94-e9cc-49e0-c0ff-ee64ca8f5b90}")
    _methods_ = []


class _Completion(comtypes.COMObject):
    # Windows, tamamlanma nesnesinin "agile" olmasını şart koşar
    _com_interfaces_ = [IActivateAudioInterfaceCompletionHandler, IAgileObject]

    def __init__(self):
        super().__init__()
        self.done = threading.Event()

    def ActivateCompleted(self, op):
        self.done.set()
        return 0


_mmdev = ctypes.WinDLL("Mmdevapi.dll")
_ActivateAudioInterfaceAsync = _mmdev.ActivateAudioInterfaceAsync
_ActivateAudioInterfaceAsync.restype = HRESULT
_ActivateAudioInterfaceAsync.argtypes = [
    wintypes.LPCWSTR, POINTER(GUID), POINTER(PROPVARIANT),
    POINTER(IActivateAudioInterfaceCompletionHandler), POINTER(POINTER(IActivateAudioInterfaceAsyncOperation)),
]


# ----------------------------------------------------------------------------- işlem bulma
def find_root_pid(exe_names: List[str]) -> Optional[int]:
    """Verilen exe adlarından çalışan, ebeveyni aynı uygulama olmayan (kök) işlemin PID'i."""
    import psutil
    names = {n.lower() for n in exe_names if n}
    procs = {}
    for p in psutil.process_iter(["pid", "ppid", "name"]):
        if (p.info.get("name") or "").lower() in names:
            procs[p.info["pid"]] = p.info.get("ppid")
    for pid, ppid in procs.items():
        if ppid not in procs:
            return pid
    return next(iter(procs), None)


# ----------------------------------------------------------------------------- yakalayıcı
class ProcessLoopbackCapture:
    def __init__(self, pid: int, label: str = "", sample_rate: int = 48000, channels: int = 2):
        self.pid = int(pid)
        self.device_name = f"{label or 'işlem'} (PID {pid})"
        self.sample_rate = sample_rate
        self.channels = channels
        self._q: Deque[np.ndarray] = collections.deque(maxlen=200)
        self._cv = threading.Condition()
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._ready = threading.Event()
        self._error: Optional[str] = None

    def open(self, timeout: float = 5.0) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True, name=f"proc-loopback-{self.pid}")
        self._thread.start()
        if not self._ready.wait(timeout):
            self.close()
            raise RuntimeError("işlem sesi yakalayıcı zaman aşımı")
        if self._error:
            err = self._error
            self.close()
            raise RuntimeError(err)

    def _activate(self) -> IAudioClient:
        params = AUDIOCLIENT_ACTIVATION_PARAMS()
        params.ActivationType = AUDIOCLIENT_ACTIVATION_TYPE_PROCESS_LOOPBACK
        params.ProcessLoopbackParams.TargetProcessId = self.pid
        params.ProcessLoopbackParams.ProcessLoopbackMode = PROCESS_LOOPBACK_MODE_INCLUDE_TARGET_PROCESS_TREE
        pv = PROPVARIANT()
        pv.vt = VT_BLOB
        pv.blob.cbSize = ctypes.sizeof(params)
        pv.blob.pBlobData = ctypes.cast(ctypes.pointer(params), c_void_p)
        handler = _Completion()
        op = POINTER(IActivateAudioInterfaceAsyncOperation)()
        iid = IAudioClient._iid_
        _ActivateAudioInterfaceAsync(
            VIRTUAL_AUDIO_DEVICE_PROCESS_LOOPBACK, byref(iid), byref(pv),
            handler.QueryInterface(IActivateAudioInterfaceCompletionHandler), byref(op),
        )
        if not handler.done.wait(5.0):
            raise RuntimeError("ses arayüzü etkinleştirilemedi (zaman aşımı)")
        hr, unk = op.GetActivateResult()
        if hr != 0 or not unk:
            raise OSError(f"ses arayüzü etkinleştirilemedi (HRESULT {hr & 0xFFFFFFFF:#010x})")
        return unk.QueryInterface(IAudioClient)

    def _run(self) -> None:
        try:
            comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
        except OSError:
            pass
        client = None
        try:
            client = self._activate()
            fmt = WAVEFORMATEX()
            fmt.wFormatTag = WAVE_FORMAT_IEEE_FLOAT
            fmt.nChannels = self.channels
            fmt.nSamplesPerSec = self.sample_rate
            fmt.wBitsPerSample = 32
            fmt.nBlockAlign = self.channels * 4
            fmt.nAvgBytesPerSec = self.sample_rate * fmt.nBlockAlign
            fmt.cbSize = 0
            flags = (AUDCLNT_STREAMFLAGS_LOOPBACK | AUDCLNT_STREAMFLAGS_EVENTCALLBACK
                     | AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM | AUDCLNT_STREAMFLAGS_SRC_DEFAULT_QUALITY)
            client.Initialize(AUDCLNT_SHAREMODE_SHARED, flags, 2_000_000, 0, byref(fmt), None)
            event = ctypes.windll.kernel32.CreateEventW(None, False, False, None)
            client.SetEventHandle(event)
            cap = client.GetService(byref(IAudioCaptureClient._iid_)).QueryInterface(IAudioCaptureClient)
            client.Start()
            self._ready.set()
            wait = ctypes.windll.kernel32.WaitForSingleObject
            while not self._stop.is_set():
                wait(event, 100)
                while True:
                    n = cap.GetNextPacketSize()
                    if not n:
                        break
                    data, frames, bflags, _, _ = cap.GetBuffer()
                    if frames:
                        if bflags & AUDCLNT_BUFFERFLAGS_SILENT:
                            a = np.zeros((frames, self.channels), dtype=np.float32)
                        else:
                            buf = ctypes.cast(data, POINTER(c_float * (frames * self.channels))).contents
                            a = np.frombuffer(buf, dtype=np.float32).reshape(-1, self.channels).copy()
                        with self._cv:
                            self._q.append(a)
                            self._cv.notify()
                    cap.ReleaseBuffer(frames)
            client.Stop()
            ctypes.windll.kernel32.CloseHandle(event)
        except Exception as e:
            self._error = f"işlem sesi yakalanamadı: {e}"
            self._ready.set()
        finally:
            client = None
            try:
                comtypes.CoUninitialize()
            except Exception:
                pass

    def read(self, timeout: float = 0.5) -> Optional[np.ndarray]:
        with self._cv:
            if not self._q:
                self._cv.wait(timeout)
            if not self._q:
                return None
            parts = list(self._q)
            self._q.clear()
        return np.concatenate(parts)

    def close(self) -> None:
        self._stop.set()
        if self._thread and self._thread.is_alive() and threading.current_thread() is not self._thread:
            self._thread.join(timeout=1.0)


if __name__ == "__main__":  # elle deneme: python process_loopback.py cs2.exe
    import sys
    pid = find_root_pid(sys.argv[1:] or ["cs2.exe"])
    print("pid:", pid)
    c = ProcessLoopbackCapture(pid, sys.argv[1] if len(sys.argv) > 1 else "cs2")
    c.open()
    t0 = time.time()
    total = 0
    peak = 0.0
    while time.time() - t0 < 3:
        b = c.read(0.5)
        if b is not None:
            total += len(b)
            peak = max(peak, float(np.abs(b).max()))
    c.close()
    print(f"frames={total} ({total / c.sample_rate:.1f}s) peak={peak:.4f}")
