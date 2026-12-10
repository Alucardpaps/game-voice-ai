"""Exercise the real service method without starting audio, hotkeys or GSI."""
import ast
import asyncio
from pathlib import Path
from types import SimpleNamespace
import time
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from unittest.mock import AsyncMock, Mock


def processing_method():
    tree = ast.parse((Path(__file__).resolve().parents[1] / "bot_service.py").read_text(encoding="utf-8"))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "BotService")
    method = next(n for n in cls.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "stop_and_process")
    namespace = {"asyncio": asyncio, "time": time, "load_config": lambda: {}}
    exec(compile(ast.Module(body=[method], type_ignores=[]), "bot_service.py", "exec"), namespace)
    return namespace["stop_and_process"]


class ConversationDeliveryTests(unittest.IsolatedAsyncioTestCase):
    def service(self, reply="Anlaşıldı."):
        bot = SimpleNamespace(
            audio=SimpleNamespace(
                is_recording=True, is_speaking=False,
                stop_listening_and_transcribe=Mock(return_value="B rush geliyor"),
                set_state=Mock(), speak_text=AsyncMock(),
            ),
            brain=SimpleNamespace(generate_response=AsyncMock(return_value=reply)),
            _job_lock=None, last_heard_text="", append_history=Mock(),
            deliver_mode=Mock(return_value=(True, False)), type_in_game_chat=Mock(),
            run_voice_command=AsyncMock(return_value=None),  # komut değil -> normal akış
        )

        async def conversation(text, voice=False):
            return await bot.brain.generate_response(text)

        bot._conversation_reply = conversation
        return bot

    async def test_deliberate_silence_returns_idle_without_sending(self):
        bot = self.service("")
        await processing_method()(bot)
        bot.audio.set_state.assert_called_with("idle")
        bot.type_in_game_chat.assert_not_called()
        bot.audio.speak_text.assert_not_awaited()
        entry = bot.append_history.call_args.args[0]
        self.assertEqual(entry["incoming_text"], "B rush geliyor")
        self.assertEqual(entry["source"], "microphone")
        self.assertIsNone(entry["audio_url"])

    async def test_provider_failure_releases_state_and_job(self):
        bot = self.service()
        bot.brain.generate_response.side_effect = RuntimeError("provider failed")
        with self.assertRaises(RuntimeError):
            await processing_method()(bot)
        bot.audio.set_state.assert_called_with("idle")
        self.assertFalse(bot._job_lock.locked())

    async def test_text_response_is_team_only(self):
        bot = self.service()
        await processing_method()(bot)
        bot.type_in_game_chat.assert_called_once_with("Anlaşıldı.", team_only=True)
        bot.audio.speak_text.assert_not_awaited()

    async def test_voice_response_uses_one_channel(self):
        bot = self.service()
        bot.deliver_mode.return_value = (False, True)
        await processing_method()(bot)
        bot.audio.speak_text.assert_awaited_once_with("Anlaşıldı.")
        bot.type_in_game_chat.assert_not_called()

    def tracker_for(self, bot):
        from auto_tracker import AutoGameTracker
        bot._broadcast = Mock()
        bot.audio.is_speaking = False
        tracker = AutoGameTracker(bot)
        tracker.loop = None  # cevap üretimi zamanlanmaz; yalnızca karar ve kayıt
        return tracker

    async def test_tracker_records_tactical_message_without_reply(self):
        bot = self.service()
        tracker = self.tracker_for(bot)
        # Mesaj okunduğu anda panele kaydedilir (birleşik sürüm), taktik callout'a cevap üretilmez
        tracker._handle_chat_log_line("11/24 21:27:38  [T] teammate‎: they are rushing lobby")
        entry = bot.append_history.call_args.args[0]
        self.assertEqual(entry["incoming_text"], "they are rushing lobby")
        self.assertEqual(entry["source"], "teamchat")
        self.assertEqual(entry["bot"], "")
        await tracker._process_chat_message("teammate", "they are rushing lobby")
        bot.brain.generate_response.assert_not_awaited()
        bot.type_in_game_chat.assert_not_called()

    async def test_tracker_records_quiet_request_without_retaliation(self):
        bot = self.service()
        tracker = self.tracker_for(bot)
        tracker._handle_chat_log_line("11/24 21:26:12  [HERKES] player‎: stfu")
        self.assertEqual(bot.append_history.call_args.args[0]["source"], "allchat")
        await tracker._process_chat_message("player", "stfu", is_enemy_or_all=True)
        bot.brain.generate_response.assert_not_awaited()
        bot.type_in_game_chat.assert_not_called()

if __name__ == "__main__":
    unittest.main()


def test_chat_reply_humanized_and_no_echo():
    import cs2_context as c
    assert c.humanize_chat('“Sen kill al önce, lan, gel buraya!”!', "tr") == "sen kill al önce lan gel buraya"
    assert c.humanize_chat("12-3'ü gördün mü.", "tr") == "12-3'ü gördün mü"
    assert c.humanize_chat("CT'ler geliyor!", "tr").startswith("CT")      # kısaltma korunur
    assert c.echoes("sen de ai gibi mk", "ai gibi mk")
    assert c.echoes("sen kill al önce lan", "SEN KİLL AL ÖNCE")
    assert not c.echoes("skora bak sonra konuş", "SEN KİLL AL ÖNCE")
    assert c.is_bot_accusation("ai gibi mk") and c.is_bot_accusation("bot musun") and not c.is_bot_accusation("aim yok")


def test_identity_card_and_no_repeat():
    import identity
    cfg = {"identity_nick": "alucard", "identity_words": "kanka, reis", "identity_avoid": "çakal"}
    card = identity.card(cfg, "tr")
    assert "alucard" in card and "kanka, reis" in card and "çakal" in card
    import cs2_context
    identity.note_reply("skora bak sonra konuş")
    identity.note_reply("Skora bak, sonra konuş!")
    assert cs2_context.repeats_recent("Skora bak, sonra konuş!")   # aynı satır tekrar yazılmaz
    identity.note_reply("mid'de az önce ne oldu")
    assert not cs2_context.repeats_recent("mid'de az önce ne oldu")


def test_character_personas_have_sheets_and_rule():
    import ai_brain
    import personas
    for pid in personas.EXTENDED_PERSONAS:
        for table in (ai_brain.PERSONA_PROMPTS_TR, ai_brain.PERSONA_PROMPTS_EN, ai_brain.PERSONA_PROMPTS_RU):
            assert pid in table
        assert "İmza sözünü nadiren" in ai_brain.PERSONA_PROMPTS_TR[pid]   # imza sözü ara sıra kuralı
    assert "Nasıl biri" in ai_brain.PERSONA_PROMPTS_TR["thanos"]
    assert "Nasıl biri" not in ai_brain.PERSONA_PROMPTS_EN["thanos"]     # TR açıklaması EN'e karışmaz
    assert "örnek" not in ai_brain.PERSONA_PROMPTS_TR["thanos"]          # örnek cümle verilmez (kopyalanıyordu)
    assert personas.EXTENDED_PERSONAS["thanos"]["offline"]["tr"]          # örnekler çevrimdışı yedek oldu
    import identity
    card = identity.card({"selected_persona": "thanos", "player_name": "alucard"}, "tr")
    assert "alucard" not in card and "soğukkanlı ve esprili" not in card  # karakterin üstüne varsayılan kişilik yazılmaz
