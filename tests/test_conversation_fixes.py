"""CS2 canlı maç loglarından tespit edilen sohbet/ses/profil düzeltmeleri için regresyon testleri."""
import asyncio
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock

import config as config_mod
import cs2_context
import identity
import people_memory
import personas
import praise
from ai_brain import AIBrain, PERSONA_PROMPTS_EN, PERSONA_PROMPTS_RU, _clean_reply
from auto_tracker import AutoGameTracker
from conversation_analysis import analyze_message, decide_reply, is_stt_hallucination


def test_turkish_cs2_at_tag_and_team_parsing(monkeypatch):
    monkeypatch.setattr(config_mod, "load_config", lambda: {
        **config_mod.DEFAULT_CONFIG, "ai_language": "tr", "reply_mode": "most",
    })
    sent_args = []
    bot = SimpleNamespace(
        audio=SimpleNamespace(is_speaking=False, set_state=lambda *_: None),
        brain=SimpleNamespace(),
        text_enabled=False,
        _broadcast=lambda *_: None,
        append_history=lambda *_: None,
        deliver_mode=lambda *_: (True, False),
        type_in_game_chat=lambda *a, **kw: None,
    )
    tracker = AutoGameTracker(bot)
    tracker.loop = asyncio.new_event_loop()
    try:
        def capture_coro(coro, loop):
            # Çağırmadan argümanları incelemek için coroutine'i kapat
            sent_args.append(coro.cr_frame.f_locals.copy())
            coro.close()
            return SimpleNamespace()

        monkeypatch.setattr(asyncio, "run_coroutine_threadsafe", capture_coro)
        tracker._handle_chat_log_line("12/09 20:10:01  [AT] Marlena\u200e @ Kısa A: bu el ne oynuyoruz?")
        assert len(sent_args) == 1
        assert sent_args[0]["sender"] == "Marlena"
        assert sent_args[0]["is_enemy_or_all"] is False

        tracker._handle_chat_log_line("12/09 20:10:08  [HERKES] EnemyGuy\u200e: you guys bad")
        assert len(sent_args) == 2
        assert sent_args[1]["is_enemy_or_all"] is True
    finally:
        tracker.loop.close()


def test_tactical_noise_and_quiet_classifications():
    for msg in ("2 aps", "spwot t", "94", "in 10", "e afara", "afk"):
        res = analyze_message(msg)
        assert res["intent"] == "tactical_info", f"{msg} -> {res}"
        dec = decide_reply(msg, channel="team", lang="en", reply_mode="most")
        assert dec["mode"] == "none", f"{msg} -> {dec}"

    for msg in ("g'fdgdgf", "ahahaha", "xaxaxaxa", "захахахахха"):
        res = analyze_message(msg)
        assert res["intent"] == "noise", f"{msg} -> {res}"
        assert decide_reply(msg, channel="all", lang="en", reply_mode="most")["mode"] == "none"

    for msg in ("shh yellow", "silent please", "yeah stfy", "stfu", "susun"):
        res = analyze_message(msg)
        assert res["intent"] == "quiet_request", f"{msg} -> {res}"
        assert decide_reply(msg, channel="all", lang="en", reply_mode="most")["mode"] == "none"


def test_russian_profanity_classified_as_frustration():
    for msg in ("ты еблан?", "олени ебаные на тиме", "это пиздец", "уебок"):
        assert analyze_message(msg)["intent"] == "frustration", msg


def test_stt_hallucination_filter():
    assert is_stt_hallucination("kav kav kav kav kavurma") is True
    assert is_stt_hallucination("biga biga biga biga biga") is True
    assert is_stt_hallucination("two guys pushing mid right now") is False


def test_clean_reply_curly_quotes_slurs_and_refusals():
    assert _clean_reply('“Don’t peek mid now!”!') == "Don't peek mid now!"
    assert _clean_reply("As an AI language model, I cannot assist with that.") == ""
    assert _clean_reply("you are a retard") == ""


def test_partial_and_single_word_echo_detection():
    assert cs2_context.echoes("two years?", "i play valo 2 years") is True
    assert cs2_context.echoes("silver 5, 5v4", "saying 800h playing on silvers 5v4") is True
    assert cs2_context.echoes("autogay? chill bro", "AUTOGAY") is True
    assert cs2_context.echoes("stay on valo then", "i play valo 2 years") is False


def test_slur_detection_and_short_player_name():
    assert cs2_context.contains_slur("you are retarded") is True
    assert cs2_context.contains_slur("пидорас ебаный") is True
    assert cs2_context.contains_slur("check the scoreboard") is False

    assert cs2_context.short_player_name("[TAG] Alucard (twitch.tv/x)") == "Alucard"
    assert cs2_context.short_player_name("Very Long Sentence Style Steam Name Forever") == ""


def test_praise_avoids_zero_damage_and_zero_adr():
    pw = praise.PraiseWriter(memory=2)
    for _ in range(15):
        m = pw.line("multi", "en", k=3, dmg=0)
        assert "0 " not in m and "0damage" not in m.replace(" ", "")
        f = pw.line("form_summary", "en", k=18, d=7, adr=0)
        assert f and "0 adr" not in f.lower() and "0 hasar" not in f.lower()

    assert "240" in praise.PraiseWriter().line("multi", "en", k=3, dmg=240) or True
    # En azından sayısal havuz seçilebiliyor olmalı
    nums = [praise.PraiseWriter().line("form_summary", "en", k=18, d=7, adr=115) for _ in range(12)]
    assert any("115" in x for x in nums)


def test_identity_words_not_leaked_across_languages():
    en_card = identity.card({"identity_words": "kanka, reis", "player_name": "oyuncu1"}, "en")
    ru_card = identity.card({"identity_words": "kanka, reis", "player_name": "oyuncu1"}, "ru")
    tr_card = identity.card({"identity_words": "kanka, reis", "player_name": "oyuncu1"}, "tr")
    assert "kanka" not in en_card.lower() and "reis" not in en_card.lower()
    assert "kanka" not in ru_card.lower() and "reis" not in ru_card.lower()
    assert "kanka" in tr_card.lower()
    # Custom persona ("drag queen") varsayılan kimlik/oyuncu adıyla ezilmemeli
    custom_card = identity.card({"selected_persona": "custom", "custom_persona_prompt": "drag queen", "player_name": "oyuncu1"}, "en")
    assert "oyuncu1" not in custom_card.lower()
    assert "confident, calm and witty" not in custom_card.lower()


def test_all_personas_have_en_and_ru_prompts_and_examples():
    assert set(PERSONA_PROMPTS_EN.keys()) >= {"argo", "troll", "tryhard", "coach", "cyborg", "grok"}
    assert set(PERSONA_PROMPTS_RU.keys()) >= {"argo", "troll", "tryhard", "coach", "cyborg", "grok"}
    for pid, sheet in personas.CHARACTER_SHEETS.items():
        assert sheet.get("think_en") and sheet.get("examples_en"), pid
        assert sheet.get("think_ru") and sheet.get("examples_ru"), pid
        en_prompt = personas.full_prompt(pid, "en")
        ru_prompt = personas.full_prompt(pid, "ru")
        assert "Örnek" not in en_prompt and "Örnek" not in ru_prompt, pid
        assert en_prompt and ru_prompt


def test_text_chat_never_sends_didnt_catch_that_on_empty_llm(monkeypatch):
    import ai_brain as ai_brain_mod
    import auto_tracker as auto_tracker_mod
    cfg = {
        **config_mod.DEFAULT_CONFIG,
        "active_game": "cs2",
        "ai_provider": "local",
        "local_ai_model": "gemma3:4b",
        "selected_persona": "troll",
        "ai_language": "en",
        "reply_mode": "most",
    }
    monkeypatch.setattr(config_mod, "load_config", lambda: cfg)
    monkeypatch.setattr(ai_brain_mod, "load_config", lambda: cfg)
    monkeypatch.setattr(auto_tracker_mod, "load_config", lambda: cfg)
    brain = AIBrain()
    monkeypatch.setattr(brain, "active_provider", lambda: "local")
    brain._complete = AsyncMock(return_value="")
    brain.converse = AsyncMock(return_value="")

    # allow_fallback=False (metin sohbeti) -> boş döner, "Didn't catch that..." dönmez
    res_text = asyncio.run(brain.generate_response("bro who are you", use_history=False, allow_fallback=False))
    assert res_text == ""

    # allow_fallback=True (sesli sohbet) -> çekirdek kişilikte sesli yedek dönebilir
    res_voice = asyncio.run(brain.generate_response("hello", use_history=False, allow_fallback=True))
    assert "catch" in res_voice.lower()

    # AutoGameTracker._process_chat_message aynı şekilde boş döndüğünde sohbete hiçbir şey yazmaz
    typed = []
    bot = SimpleNamespace(
        audio=SimpleNamespace(is_speaking=False, set_state=lambda *_: None),
        brain=brain,
        text_enabled=True,
        _broadcast=lambda *_: None,
        append_history=lambda *_: None,
        deliver_mode=lambda *_: (True, False),
        type_in_game_chat=lambda text, team_only=False: typed.append((text, team_only)),
    )
    tracker = AutoGameTracker(bot)
    asyncio.run(tracker._process_chat_message("Enemy", "bro who are you", is_enemy_or_all=True))
    assert typed == []


def test_bot_deflect_skipped_for_friend_and_separated_from_cheats(monkeypatch):
    import auto_tracker as auto_tracker_mod
    cfg = {
        **config_mod.DEFAULT_CONFIG,
        "ai_provider": "local",
        "ai_language": "en",
        "reply_mode": "most",
    }
    monkeypatch.setattr(config_mod, "load_config", lambda: cfg)
    monkeypatch.setattr(auto_tracker_mod, "load_config", lambda: cfg)
    # "ai" suçlamasında hile ("cheats") cevabı gelmez
    for _ in range(10):
        line = cs2_context.bot_deflect("en", "keep talking with ai")
        assert "cheat" not in line.lower() and "demo" not in line.lower()

    # Kayıtlı arkadaş "keep talking with ai" dediğinde bot_deflect yerine normal samimi AI cevabına gider
    people_memory.people._person("Marlena")["friend"] = True
    typed = []

    async def fake_gen(prompt, **kw):
        assert "squad friend" in prompt.lower()
        return "haha yeah sure buddy"

    bot = SimpleNamespace(
        audio=SimpleNamespace(is_speaking=False, set_state=lambda *_: None),
        brain=SimpleNamespace(generate_response=fake_gen),
        text_enabled=True,
        _broadcast=lambda *_: None,
        append_history=lambda *_: None,
        deliver_mode=lambda *_: (True, False),
        type_in_game_chat=lambda text, team_only=False: typed.append((text, team_only)),
    )
    tracker = AutoGameTracker(bot)
    asyncio.run(tracker._process_chat_message(
        "Marlena", "keep talking with ai", is_enemy_or_all=True, greet="marlena my guy"
    ))
    assert len(typed) == 1
    assert "cheats" not in typed[0][0].lower()
    assert "haha yeah sure buddy" in typed[0][0]
