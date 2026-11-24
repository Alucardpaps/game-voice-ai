"""Ayak sesi dedektörü için sentetik WAV testleri.

Gerçek CS2 sesiyle DEĞİL, sentetik darbe dizisi + gürültü ile test edilir. Eşikler
config.json `footstep_*` anahtarlarıyla oyunda kalibre edilmelidir.
"""
import os
import sys

import numpy as np
import pytest
import soundfile as sf

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from footstep_detector import FootstepDetector, format_callout  # noqa: E402

SR = 48000
RNG = np.random.default_rng(1234)


def _bandpass_noise(n, lo, hi):
    x = RNG.standard_normal(n)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    X[(f < lo) | (f > hi)] = 0
    y = np.fft.irfft(X, n)
    return y / (np.max(np.abs(y)) + 1e-12)


def _step(peak=0.1, dur=0.04):
    n = int(SR * dur)
    env = np.exp(-np.linspace(0, 6, n))
    return _bandpass_noise(n, 150, 1500) * env * peak


def _gun(peak=0.9, dur=0.06):
    n = int(SR * dur)
    env = np.exp(-np.linspace(0, 4, n))
    return _bandpass_noise(n, 80, 16000) * env * peak


def _tone(peak=0.1, dur=0.06):
    n = int(SR * dur)
    t = np.arange(n) / SR
    env = np.exp(-np.linspace(0, 5, n))
    return np.sin(2 * np.pi * 220 * t) * env * peak


def _render(times, make, pan=(1.0, 1.0), total=4.0, noise_dbfs=-55.0):
    n = int(SR * total)
    sig = np.zeros((n, 2))
    for t in times:
        s = make()
        i = int(t * SR)
        j = min(n, i + len(s))
        sig[i:j, 0] += s[: j - i] * pan[0]
        sig[i:j, 1] += s[: j - i] * pan[1]
    sig += RNG.standard_normal((n, 2)) * 10 ** (noise_dbfs / 20)
    return sig.astype(np.float32)


def _run_wav(tmp_path, sig, suppress=None, cfg=None):
    path = tmp_path / "clip.wav"
    sf.write(str(path), sig, SR, subtype="FLOAT")
    data, sr = sf.read(str(path), dtype="float32", always_2d=True)
    det = FootstepDetector(sr, cfg)
    out = []
    for i in range(0, len(data), 1024):  # gerçek akış gibi 1024 örneklik bloklar
        out += det.process(data[i:i + 1024], suppress=suppress)
    return out, det


STEPS = [1.0, 1.35, 1.70, 2.05, 2.40]


def test_left_steps_detected(tmp_path):
    out, _ = _run_wav(tmp_path, _render(STEPS, _step, pan=(1.0, 0.35)))
    assert out, "solda ritmik adımlar algılanmalı"
    assert all(d["direction"] == "left" for d in out)
    assert format_callout(out[0], "tr").startswith("Ayak sesi solda")


def test_right_steps_detected(tmp_path):
    out, _ = _run_wav(tmp_path, _render(STEPS, _step, pan=(0.35, 1.0)))
    assert out and all(d["direction"] == "right" for d in out)
    assert format_callout(out[0], "en").startswith("Steps right")


def test_centered_steps_are_unclear(tmp_path):
    out, _ = _run_wav(tmp_path, _render(STEPS, _step, pan=(1.0, 1.0)))
    assert out and all(d["direction"] == "unclear" for d in out)
    assert format_callout(out[0], "tr") == "Ayak sesi önde/arkada"


def test_quiet_steps_not_near_loud_steps_near(tmp_path):
    quiet, _ = _run_wav(tmp_path, _render(STEPS, lambda: _step(peak=0.03), pan=(1.0, 0.35)))
    loud, _ = _run_wav(tmp_path, _render(STEPS, lambda: _step(peak=0.25), pan=(1.0, 0.35)))
    assert quiet and not quiet[0]["near"]
    assert loud and loud[0]["near"]
    assert format_callout(loud[0], "tr") == "Ayak sesi solda, yakın"


def test_isolated_transients_no_rhythm(tmp_path):
    out, det = _run_wav(tmp_path, _render([0.6, 1.6, 2.4, 3.4], _step, pan=(1.0, 0.35)))
    assert out == []
    assert any(e["kind"] == "transient" for e in det.recent_events(60))


def test_irregular_fast_transients_rejected(tmp_path):
    # 0.15 sn arayla (adım için fazla hızlı) darbeler
    out, _ = _run_wav(tmp_path, _render([1.0 + 0.15 * i for i in range(10)], _step))
    assert out == []


def test_gunshots_rejected(tmp_path):
    out, det = _run_wav(tmp_path, _render(STEPS, _gun, pan=(1.0, 0.35)))
    assert out == []
    reasons = {e.get("reason") for e in det.recent_events(60) if e["kind"] == "rejected"}
    assert reasons & {"gun_loud", "gun_broadband"}


def test_quiet_broadband_gun_rejected(tmp_path):
    out, det = _run_wav(tmp_path, _render(STEPS, lambda: _gun(peak=0.1), pan=(1.0, 0.35)))
    assert out == []
    assert any(e.get("reason") == "gun_broadband" for e in det.recent_events(60))


def test_tonal_bursts_rejected(tmp_path):
    out, det = _run_wav(tmp_path, _render(STEPS, _tone, pan=(1.0, 0.35)))
    assert out == []
    assert any(e.get("reason") == "tonal" for e in det.recent_events(60))


def test_suppressed_while_tts_speaking(tmp_path):
    out, det = _run_wav(tmp_path, _render(STEPS, _step, pan=(1.0, 0.35)), suppress="tts")
    assert out == []
    assert any(e.get("reason") == "tts" for e in det.recent_events(60))


def test_noise_only_silent(tmp_path):
    out, _ = _run_wav(tmp_path, _render([], _step, noise_dbfs=-40.0))
    assert out == []


def test_thresholds_configurable(tmp_path):
    # min_steps=6 iken 5 adım yetmez
    out, _ = _run_wav(tmp_path, _render(STEPS, _step, pan=(1.0, 0.35)), cfg={"footstep_min_steps": 6})
    assert out == []
