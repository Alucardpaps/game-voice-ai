"""Test kullanıcılarının sesli komut ve bas-konuş bulguları."""
import pytest

import voice_commands as vc


@pytest.mark.parametrize("said,expected", [
    ("bot sesi kapatsana", ("voice", False)), ("BOT SESİ KAPAT", ("voice", False)), ("bot sesi kapatır mısın", ("voice", False)),
    ("bot yazi kapat", ("text", False)), ("bot sussana", ("quiet", True)), ("bot radarı kapat", ("info", False)),
    ("bot geçmişi göster", ("history", None)), ("bot yoda gibi konuş", ("style", "yoda")),
    ("bot türkçe konuş", ("lang", "tr")), ("bot speak english", ("lang", "en")), ("bot rusça konuş", ("lang", "ru")),
    ("bot özeti göster", ("summary", None)), ("bot lütfen sus", ("quiet", True)), ("bot sessiz mod", ("preset", "sessiz")),
    ("bot ciddi ol", ("style", "tryhard")), ("bot dalaşmayı aç", ("banter", True)),
])
def test_natural_commands(said, expected):
    assert vc.parse(said) == expected


@pytest.mark.parametrize("said", [
    "bot sert vurdu", "bot A'da sessiz yürüyor", "bot yaz diyor", "bot orada robot gibi duruyor", "bot temizle şurayı",
    "bot konuşma yapıyor mu", "bot abi", "bot ne diyor", "bot öldü", "bot", "sesi kapat", "bot B'ye geç", "bot aç kapıyı",
])
def test_ordinary_speech_is_not_a_command(said):
    assert vc.parse(said) is None


def _controller(monkeypatch):
    import ptt_controller as pc
    log = []
    monkeypatch.setattr(pc.cs2_util, "focus_cs2_window", lambda *a, **k: True)
    ctl = pc.PTTController()
    monkeypatch.setattr(ctl, "_press_key_lowlevel", lambda k: log.append(("down", k)))
    monkeypatch.setattr(ctl, "_release_key_lowlevel", lambda k: log.append(("up", k)))
    return pc, ctl, log


def test_key_table_covers_common_keys():
    from ptt_controller import KEY_VK_SCAN as K
    for k in list("abcdefghijklmnopqrstuvwxyz0123456789") + [f"f{i}" for i in range(1, 13)] + ["ctrl", "shift", "space", "tab", "alt", "caps_lock"]:
        assert k in K, k
    assert K["v"] == (0x56, 0x2F) and K["k"] == (0x4B, 0x25) and K["b"] == (0x42, 0x30) and K["n"] == (0x4E, 0x31)
    assert K["f1"] == (0x70, 0x3B) and K["f10"] == (0x79, 0x44) and K["1"] == (0x31, 2) and K["0"] == (0x30, 11)


def test_echo_ignores_punctuation():
    from voice_listener import looks_like_echo
    assert looks_like_echo("A'ya gel, bomba kuruldu!", ["a ya gel bomba kuruldu"])
    assert not looks_like_echo("rakip arkadan geliyor", ["a ya gel bomba kuruldu"])


def test_broken_mouse_does_not_leave_the_key_held(monkeypatch):
    pc, ctl, log = _controller(monkeypatch)

    def boom(*a):
        raise RuntimeError("fare yok")
    monkeypatch.setattr(pc.mouse, "press", boom)
    ctl.press("v+mouse4")
    assert log == [("down", "v"), ("up", "v")] and not ctl.is_pressed


def test_aliases_and_emergency_release(monkeypatch):
    pc, ctl, log = _controller(monkeypatch)
    monkeypatch.setattr(pc.mouse, "release", lambda *a: None)
    ctl.press("CapsLock")
    ctl.emergency_release()
    assert ("down", "caps_lock") in log and ("up", "caps_lock") in log


def test_grok_voice_speaks_russian():
    import pathlib
    assert '"language": lang if lang in ("tr", "ru")' in pathlib.Path("audio_engine.py").read_text(encoding="utf-8")
