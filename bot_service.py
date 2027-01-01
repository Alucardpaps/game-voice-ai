from cs2_util import strip_name_prefix
import asyncio
import random
import time
from typing import List, Dict, Any, Optional
from config import load_config, save_config
from audio_engine import AudioEngine
from ai_brain import AIBrain
from hotkey_listener import HotkeyListener

SOUNDBOARD_PHRASES = {
    "call_1": "Beyler toplanın, birlikte basıyoruz durmak yok!",
    "call_2": "Eco kalıyoruz, boşuna para harcamayın.",
    "call_3": "Helal olsun, tertemiz vuruş!",
    "call_4": "Arkana bak, arkanda adam var!",
    "call_5": "GG beyler, elinize sağlık.",
    "call_6": "Info verin, ses kasamıyorum.",
    "call_7": "Rotate edin, o site düştü.",
    "call_8": "Utility atıyorum, bas!",
    "rush_b": "Beyler toplanın direkt B rush atıyoruz durmak yok!",
    "eco": "Beyler eco kalıyoruz, boşuna para harcamayın.",
    "helal": "Helal olsun be! İşte oyunculuk budur, tertemiz vuruş!",
    "arkanda": "Arkana bak arkana! Arkanda adam var!",
    "gg": "GG beyler, elinize sağlık güzel maçtı.",
    "kolsuz": "Aga adam önünden geçti vuramadın mı cidden, neyse sağlık olsun.",
    "info": "Info verin beyler neredeler ses kasamıyorum.",
    "fake": "A'ya fake atıyoruz, sonra hep beraber B'ye dönüyoruz.",
    "drop": "Kanka bana bir drop atsana param kalmadı ya.",
    "kurtar": "Gel beni kaldır çabuk arkadasın güvenli!",
    "grok_roast": "Did you buy your hands on Wish, or is missing every shot your personal signature?",
    "grok_aim": "I have seen bots in tutorial mode with better crosshair placement than that.",
    "grok_touchgrass": "Imagine sweating this hard just to finish bottom frag. Go outside and touch grass.",
    "grok_uninstall": "Bro, uninstalling is completely free and your teammates will genuinely thank you.",
    "grok_gg": "GG to the enemy team for carrying you guys across the finish line.",
    "grok_clutch": "Watch him choke this harder than an old vacuum cleaner.",
}

SOUNDBOARD_VARIETY = {
    "tr": {
        "call_1": [
            "Beyler toplanın, birlikte basıyoruz durmak yok!",
            "Herkes yaklaşsın, flashla aynı anda içeri dalıyoruz!",
            "Durmak yok beyler, takaslı şekilde site'a giriyoruz!",
            "Tam gaz basıyoruz, öndekini yalnız bırakmayın!",
            "Smoke açılır açılmaz hep beraber yürüyoruz, hadi beyler!",
            "Beklemek yok, hızlı tempo girip site'ı düşürüyoruz!",
        ],
        "call_2": [
            "Eco kalıyoruz beyler, boşuna para harcamayın sonraki el tam alım!",
            "Bu el tabanca kalalım, sonraki raundu garantiye alalım.",
            "Kimse zorlama alım yapmasın, iki bin dolar saklayın haftaya full buy!",
            "Ekonomiyi koruyalım beyler, bu tur pusu kurup silah düşürelim.",
            "Paraları tutun, bir sonraki el AWP ve tam utility çekeceğiz!",
        ],
        "call_3": [
            "Helal olsun be! İşte oyunculuk budur, tertemiz vuruş!",
            "Eline koluna sağlık, ne vurdun öyle be!",
            "İşte bu kadar! Çok soğukkanlı kapattın raundu!",
            "Şapka çıkarılır bu vuruşa, harika oynadın!",
            "Mükemmel takas, tam zamanında vurdun helal!",
        ],
        "call_4": [
            "Arkana bak arkana! Arkanda adam var!",
            "Dikkat et arkanızdan dolaşıyorlar, lurker var!",
            "Sırtını kontrol et, sessizce arkadan yaklaşıyor!",
            "Flank geliyor dikkat, hemen arkaya cross koy!",
            "Arka koridor boş kaldı, arkana dön bak hemen!",
        ],
        "call_5": [
            "GG beyler, elinize sağlık güzel maçtı.",
            "Herkesin eline sağlık, çok temiz oyundu GG!",
            "Güzel mücadeleydi beyler, bir sonraki maçta görüşürüz GG!",
            "Takım oyunu harikaydı, elinize kolunuza sağlık GG!",
        ],
        "call_6": [
            "İnfo verin beyler neredeler, ses kasamıyorum!",
            "Kaç kişi gördünüz, haritada ne taraf dolu söyleyin!",
            "Son temas nerede beyler, ona göre pozisyon alacağım!",
            "C4 nerede göründü, hızlı info verin döneyim!",
            "Ayak sesi alan var mı beyler, hangi koridor kalabalık?",
        ],
        "call_7": [
            "Rotate edin beyler, diğer site çok kalabalık!",
            "Hemen dönün yardıma, bütün takım buraya yükleniyor!",
            "Site'ı bırakıp hızlı rotate atın, bomba burada!",
            "Acil destek lazım, diğer tarafı boşaltıp gelin!",
            "Çabuk kayın bu tarafa, execute başladı!",
        ],
        "call_8": [
            "Utility atıyorum, kör oldular hemen basın!",
            "Tepe flashı geliyor, patlar patlamaz çıkın vurun!",
            "Smoke ve molotof bıraktım, açıyı kapatıp ilerleyin!",
            "Girişi bombalıyorum, hazır olun birlikte çıkıyoruz!",
            "Flash patlıyor, gözünüzü çevirip hemen peekleyin!",
        ],
    },
    "en": {
        "call_1": [
            "Stack up, we hit together, no stopping!",
            "Swing together on the flash, trade the entry!",
            "Full tempo push, don't stop in the choke!",
            "Everybody group up, we're taking site right now!",
        ],
        "call_2": [
            "Eco round boys, save your cash for a full buy next!",
            "Don't force this round, keep two thousand for rifles.",
            "Light pistol buy only, let's stack and hunt for exits.",
        ],
        "call_3": [
            "Clean frag, that's how you do it!",
            "What a shot, clinical clutch right there!",
            "Huge impact frag, well played!",
        ],
        "call_4": [
            "Watch your back, he's right behind you!",
            "Careful on the flank, lurker is creeping behind!",
            "Check your six right now, footsteps behind!",
        ],
        "call_5": [
            "GG boys, well played all around.",
            "Solid game team, GG WP!",
        ],
        "call_6": [
            "Call it out boys, where was the last contact?",
            "Need info on how many pushed and where the bomb is!",
        ],
        "call_7": [
            "Rotate fast, they are executing on this site!",
            "Drop your anchor spot and rotate over now!",
        ],
        "call_8": [
            "Throwing flash right now, swing off my utility!",
            "Smoking the cross and flashing in, get ready to push!",
        ],
    },
}

try:
    from en_lines import SOUNDBOARD_EN as _SB_EN
    SOUNDBOARD_VARIETY["en"] = _SB_EN
except Exception:
    pass

SOUNDBOARD_PHRASES_EN = {
    "rush_b": "Stack up, we are rushing B, no stopping!",
    "eco": "Eco round, don't buy, save for the next one.",
    "helal": "Clean hit, that's how you play the game!",
    "arkanda": "Watch your back, he's behind you!",
    "gg": "GG boys, well played.",
    "kolsuz": "He walked right in front of you and you still missed.",
    "info": "Call it out, I can't hear a thing.",
    "fake": "Fake A then rotate B together.",
    "drop": "Can I get a drop, I'm broke.",
    "kurtar": "Trade me, I'm in a bad spot!",
    "grok_roast": "Did you buy your hands on Wish, or is missing every shot your personal signature?",
    "grok_aim": "I have seen bots in tutorial mode with better crosshair placement than that.",
    "grok_touchgrass": "Imagine sweating this hard just to finish bottom frag. Go outside and touch grass.",
    "grok_uninstall": "Bro, uninstalling is completely free and your teammates will genuinely thank you.",
    "grok_gg": "GG to the enemy team for carrying you guys across the finish line.",
    "grok_clutch": "Watch him choke this harder than an old vacuum cleaner.",
}

SOUNDBOARD_PHRASES_RU = {
    "rush_b": "Пацаны, рашим Б прямо сейчас, без остановки!",
    "eco": "Эко раунд пацаны, сейвим деньги на следующий.",
    "helal": "Красава! Вот это выстрел, чисто развалил!",
    "arkanda": "Сзади смотри, сзади обошёл!",
    "gg": "ГГ пацаны, хорошая игра была.",
    "kolsuz": "Чел прямо перед тобой прошёл, ты как не попал вообще?",
    "info": "Дайте инфу, откуда стреляют, не слышно ничего.",
    "fake": "Фейкуем А, потом все вместе стягиваемся на Б.",
    "drop": "Бро, дропни ствол пожалуйста, денег вообще ноль.",
    "kurtar": "Прикрой меня быстро, я на открытом месте!",
    "grok_roast": "Ты руки на распродаже купил или промахиваться — это твоя фишка?",
    "grok_aim": "Туториал-боты и те прицел лучше ставят, честное слово.",
    "grok_touchgrass": "Так потеть чтобы сидеть на дне таблицы, иди траву потрогай.",
    "grok_uninstall": "Бро, удалить игру — это бесплатно, тиммейты спасибо скажут.",
    "grok_gg": "ГГ вражеской команде за то что дотащили вас до финиша.",
    "grok_clutch": "Смотрите как он сейчас сольёт этот раунд на ровном месте.",
}

from auto_tracker import AutoGameTracker

class BotService:
    def __init__(self):
        try:
            AudioEngine.ensure_audio_routing(persist=True)
        except Exception as e:
            print(f"[!] ensure_audio_routing init error: {e}")
        self.audio = AudioEngine()
        self.brain = AIBrain()
        self.loop: Optional[asyncio.AbstractEventLoop] = None
        self.ws_clients: List[Any] = []
        self.chat_history: List[Dict[str, Any]] = []
        self.auto_mode = load_config().get("auto_mode_enabled", True)
        self.last_heard_text = ""
        self.voice_enabled = load_config().get("voice_playback_enabled", True)
        self.text_enabled = load_config().get("text_output_enabled", True)
        self.auto_mic_enabled = load_config().get("auto_mic_enabled", True)
        
        # Audio callbacks
        self.audio.on_state_change = self._on_state_change
        self.audio.on_volume_update = self._on_volume_update
        
        # Hotkey listener setup
        self.hotkey = HotkeyListener(
            on_toggle=self._handle_hotkey_toggle,
            on_press=self._handle_hotkey_press,
            on_release=self._handle_hotkey_release,
            on_type_funny=self._handle_type_funny,
            on_ai_macro=self._handle_ai_macro,
            on_toggle_ai=self._handle_toggle_text,
            on_toggle_lang=self._handle_toggle_lang,
            on_toggle_voice=self._handle_toggle_voice,
            on_toggle_hud=self._handle_toggle_hud,
            on_toggle_hud_lock=self._handle_toggle_hud_lock,
            on_enemy_ping=self._handle_enemy_ping,
        )
        
        # Auto-pilot tracker
        self.tracker = AutoGameTracker(self)
        self._job_lock: Optional[asyncio.Lock] = None

        # "Bot konuşunca oyun mikini aç" kapalıyken de sohbet okuma, radar ve takım sesi çalışır
        if self.auto_mode:
            self.start_auto_mode()

        # CS2 CFG / GSI yalnızca CS2 modunda
        self._sync_cs2_cfgs()

    def append_history(self, item: Dict[str, Any]):
        self.chat_history.append(item)
        if len(self.chat_history) > 100:
            self.chat_history = self.chat_history[-100:]
        self._broadcast({"type": "chat", "data": item})

    def forget_person(self, name: str = "") -> int:
        """Kişiyi (boşsa herkesi) her yerden siler: hafıza, arşiv, maç geçmişi, süren maçın dalaşma kaydı, panel sohbeti."""
        import match_history
        import player_names
        from people_memory import people
        n = people.forget(name or None)
        match_history.forget_person(name)
        t, gone = self.tracker, player_names.key(name)
        t.rivals.forget(name)
        for names in (t.match_report.teammates, t.match_report.talked_to):
            names[:] = [x for x in names if name and player_names.key(x) != gone]
        self.chat_history = [h for h in self.chat_history if not h.get("sender") or (name and player_names.key(h["sender"]) != gone)]
        return n

    def _sync_cs2_cfgs(self):
        """CS2 CFG ve GSI dosyalarını yazar (yalnızca CS2 modu)."""
        try:
            from game_profiles import get_profile
            if not get_profile().supports_gsi:
                return
        except Exception:
            return
        import cs2_util
        cfg = load_config()
        bind_key = cfg.get("game_ptt_key", "v")
        if bind_key in ("mouse4", "mouse5", "both"):
            bind_key = "v"
        cs2_util.write_macro_cfgs(self.text_enabled, bind_key=bind_key)
        written = cs2_util.write_gsi_cfg(cfg.get("web_port", 8000))
        if written:
            print(f"[*] CS2 GSI cfg yazıldı ({written} klasör)")

    def apply_game(self, game_id: str) -> dict:
        from game_detector import snapshot
        from game_profiles import get_profile
        snapshot()
        profile = get_profile(game_id)
        updates = {
            "active_game": profile.id,
            "game_chat_key": profile.chat_key,
            "game_ptt_key": profile.ptt_key,
        }
        cfg = load_config()
        if profile.companion:
            if cfg.get("auto_mic_enabled", True):
                updates["auto_mic_before_companion"] = True
            updates["auto_mic_enabled"] = self.auto_mic_enabled = False
        elif cfg.get("auto_mic_before_companion"):   # oyuna dönünce kullanıcının ayarı geri gelir
            updates.update(auto_mic_enabled=True, auto_mic_before_companion=False)
            self.auto_mic_enabled = True
        save_config(updates)
        self.brain.clear_history()
        self._sync_cs2_cfgs()
        pub = profile.public()
        self._broadcast({"type": "game_changed", "game": pub})
        print(f"[*] Oyun modu: {profile.name}")
        return pub

    def _handle_toggle_hud(self):
        from hud_bridge import hud_bridge
        if hud_bridge.toggle:
            hud_bridge.toggle()
            self._broadcast({"type": "hud_state", "visible": hud_bridge.visible})

    def _handle_toggle_hud_lock(self):
        from hud_bridge import hud_bridge
        enabled = True
        if hud_bridge.toggle_click_through:
            enabled = hud_bridge.toggle_click_through()
        self._broadcast({"type": "hud_click_through", "enabled": enabled})

    def _handle_toggle_voice(self):
        if self.loop:
            asyncio.run_coroutine_threadsafe(self.toggle_voice_playback(), self.loop)

    async def toggle_voice_playback(self, enabled: Optional[bool] = None) -> bool:
        if enabled is None:
            self.voice_enabled = not self.voice_enabled
        else:
            self.voice_enabled = enabled
        save_config({"voice_playback_enabled": self.voice_enabled})
        self._broadcast({"type": "voice_playback_state", "enabled": self.voice_enabled})
        if self.voice_enabled:
            await self.speak_phrase("Sesli konuşma aktif edildi.")
        return self.voice_enabled

    async def toggle_auto_mic(self, enabled: Optional[bool] = None) -> bool:
        """Bot konuştuğunda oyun içi mikrofonu (PTT) otomatik açıp kapatmayı yönetir."""
        if enabled is None:
            self.auto_mic_enabled = not self.auto_mic_enabled
        else:
            self.auto_mic_enabled = enabled
        save_config({"auto_mic_enabled": self.auto_mic_enabled})
        self._broadcast({"type": "auto_mic_state", "enabled": self.auto_mic_enabled})
        return self.auto_mic_enabled

    def _handle_toggle_text(self):
        if self.loop:
            asyncio.run_coroutine_threadsafe(self.toggle_text_output(), self.loop)

    async def toggle_text_output(self, enabled: Optional[bool] = None, announce: bool = True) -> bool:
        """F8 tuşuna basıldığında metinli yanıt yazmayı açar veya kapatır."""
        if enabled is None:
            self.text_enabled = not self.text_enabled
        else:
            self.text_enabled = enabled
        save_config({"text_output_enabled": self.text_enabled})
        self._broadcast({"type": "text_output_state", "enabled": self.text_enabled})

        self._sync_cs2_cfgs()

        if self.voice_enabled and announce:
            phrase = "Metinli yanıt aktif edildi." if self.text_enabled else "Metinli yanıt kapatıldı."
            await self.speak_phrase(phrase)
        return self.text_enabled

    def deliver_mode(self, kind: str = "talk"):
        """Bir mesaj için (yaz, söyle) kararı. Aynı cümle hem yazılıp hem söylenmez.

        kind="info": taktik bilgi -> yazı (yazı kapalıysa ses)
        kind="talk": tepki/espri/sohbet -> ses (ses kapalıysa yazı)
        config output_mode="both" eski davranış: ikisi birden.
        """
        if (load_config().get("output_mode") or "smart") == "both":
            return self.text_enabled, self.voice_enabled
        if kind == "info":
            return (True, False) if self.text_enabled else (False, self.voice_enabled)
        return (False, True) if self.voice_enabled else (self.text_enabled, False)

    def banter_enabled(self) -> bool:
        return bool(load_config().get("enemy_banter_enabled", True))

    def type_in_game_chat(self, text: str, team_only: bool = False) -> None:
        """Mesajı oyun sohbeti kuyruğuna ekler (tek işçi thread sırayla yazar).

        Eskiden her mesaj aynı cfg dosyasının üstüne anında yazılıp F5'e basılıyordu:
        üst üste gelen iki mesajda biri kayboluyor ya da iki kez gidiyordu. Artık:
        - mesajlar sırayla, aralarında en az ~1.1 sn ile gönderilir (CS2 flood koruması),
        - aynı metin 15 sn içinde tekrar gönderilmez,
        - kuyrukta en fazla 3 mesaj bekler (eskiler atılır, bayat info gitmez).
        """
        if not self.text_enabled or not text or not text.strip():
            return
        import threading
        import collections
        if not hasattr(self, "_chat_q"):
            self._chat_q = collections.deque(maxlen=3)
            self._chat_cv = threading.Condition()
            self._chat_recent = {}
            threading.Thread(target=self._chat_worker, daemon=True, name="chat-writer").start()
        key = text.strip().lower()
        now = time.time()
        with self._chat_cv:
            if now - self._chat_recent.get(key, 0) < 15.0:
                return
            self._chat_recent[key] = now
            if len(self._chat_recent) > 200:
                self._chat_recent = {k: t for k, t in self._chat_recent.items() if now - t < 15.0}
            self._chat_q.append((text, team_only, now))
            self._chat_cv.notify()

    def _chat_worker(self):
        while True:
            with self._chat_cv:
                while not self._chat_q:
                    self._chat_cv.wait()
                text, team_only, queued_at = self._chat_q.popleft()
            if time.time() - queued_at > 8.0:
                continue  # bayat info: gönderme
            try:
                self._type_in_game_chat_now(text, team_only)
            except Exception as e:
                print(f"[!] Sohbet yazıcı hatası: {e}")
            time.sleep(1.1)

    def _type_in_game_chat_now(self, text: str, team_only: bool = False) -> None:
        """team_only=True: CS2'de say_team; False: say."""
        try:
            import cs2_util
            now = time.time()   # metin -> yazılma zamanı; yankısı birkaç saniye içinde konsola düşer
            typed = {k: t for k, t in getattr(self, "_recent_typed_messages", {}).items() if now - t < 15.0}
            typed[text.strip().lower()] = typed[cs2_util.clean_for_cfg(text).strip().lower()] = now
            self._recent_typed_messages = typed

            cfg = load_config()
            active_game = cfg.get("active_game", "cs2")
            if active_game == "cs2":
                from game_detector import is_game_focused
                bind_key = cfg.get("game_ptt_key", "v")
                if bind_key in ("mouse4", "mouse5", "both"):
                    bind_key = "v"

                # CS2 açık veya ön plandaysa komutu gönder
                cs2_active = is_game_focused("cs2") or bool(cs2_util.find_cs2_hwnd())

                if team_only:
                    # CS2 TAKIM CHATİ (say_team) - 'u' kutucuğu açmadan yazar
                    cs2_util.write_team_cfg(text, bind_key=bind_key)
                    if cs2_active:
                        cs2_util.execute_in_game(team_only=True)
                    self._broadcast({"type": "typed_chat", "text": f"[TAKIM] {text}"})
                else:
                    # CS2 GENEL CHATİ (say) - 'y' kutucuğu açmadan yazar
                    cs2_util.write_say_cfg(text, bind_key=bind_key)
                    if cs2_active:
                        cs2_util.execute_in_game(team_only=False)
                    self._broadcast({"type": "typed_chat", "text": text})
            else:
                from chat_typer import type_text_into_game
                chat_key = cfg.get("game_chat_key", "enter")
                type_text_into_game(text, chat_key=chat_key, auto_enter=True)
                self._broadcast({"type": "typed_chat", "text": text})
        except Exception as e:
            print(f"[!] Oyun içine yazma hatası: {e}")

    def _handle_enemy_ping(self):
        """CS2 içinde fare tekerleğine basıldığında (düşman ping) takıma otomatik info verir."""
        if self.loop and self.tracker:
            asyncio.run_coroutine_threadsafe(self.tracker.trigger_enemy_info(source="ping"), self.loop)

    def _handle_toggle_lang(self):
        if self.loop:
            asyncio.run_coroutine_threadsafe(self.toggle_language(), self.loop)

    async def toggle_language(self, target_lang: Optional[str] = None) -> str:
        cfg = load_config()
        current_lang = cfg.get("ai_language", "tr").lower()
        if target_lang:
            new_lang = target_lang.lower()
        else:
            cycle = {"tr": "en", "en": "ru", "ru": "tr"}
            new_lang = cycle.get(current_lang, "tr")

        current_voice = str(cfg.get("tts_voice", "dynamic") or "dynamic").strip()
        preserve_mode = current_voice.lower() in ("dynamic", "random", "multi", "persona", "auto") or current_voice.startswith("fast:")

        if new_lang == "en":
            new_voice = current_voice if preserve_mode else "en-US-AndrewMultilingualNeural"
            announce = "English language activated."
        elif new_lang == "ru":
            new_voice = current_voice if preserve_mode else "ru-RU-DmitryNeural"
            announce = "Русский язык активирован."
        else:
            new_voice = current_voice if preserve_mode else "dynamic"
            announce = "Türkçe dil aktif edildi."

        save_config({
            "ai_language": new_lang,
            "tts_voice": new_voice,
        })

        self.brain.clear_history()
        self._sync_cs2_cfgs()

        self._broadcast({
            "type": "language_changed",
            "language": new_lang,
            "voice": new_voice,
        })

        await self.speak_phrase(announce, also_type=False)
        self.schedule_tts_prewarm(delay=2.0)
        return new_lang

    def _handle_ai_macro(self, action: str):
        if self.loop:
            asyncio.run_coroutine_threadsafe(self.trigger_ai_macro(action), self.loop)

    def _handle_type_funny(self):
        from chat_typer import get_random_funny_text, type_text_into_game
        config = load_config()
        chat_key = config.get("game_chat_key", "y")
        if self.banter_enabled():
            text = get_random_funny_text()
        else:
            # Karşı takıma laf sokan "roast" havuzu kapalı; sadece kendine gülen espriler
            text = get_random_funny_text(category=random.choice(["excuses", "memes", "trolls", "movies"]))
        type_text_into_game(text, chat_key=chat_key, auto_enter=True)
        self._broadcast({"type": "typed_chat", "text": text})

    def set_loop(self, loop: asyncio.AbstractEventLoop):
        self.loop = loop
        self.tracker.set_loop(loop)
        self._job_lock = asyncio.Lock()
        self.schedule_tts_prewarm(delay=6.0)
        try:
            from game_detector import start_auto_switch
            start_auto_switch(lambda gid: self.apply_game(gid))
        except Exception as e:
            print(f"[!] Oyun otomatik geçiş başlatılamadı: {e}")

    def start_hotkey(self):
        self.hotkey.start()

    def shutdown(self):
        try:
            from people_memory import people
            people.save(force=True)   # kayıt 5 sn'de bir yapılır: son sözler kaybolmasın
        except Exception as e:
            print(f"[!] Kişi hafızası kaydedilemedi: {e}")
        try:
            self.hotkey.stop()
        except Exception:
            pass
        try:
            from ai_brain import unload_local_model
            unload_local_model()  # yerel model RAM/ekran kartı belleğinde kalmasın
        except Exception:
            pass
        try:
            self.stop_auto_mode()
            self.tracker.wait_stopped()
        except Exception:
            pass
        try:
            from ptt_controller import ptt_controller
            ptt_controller.emergency_release()
        except Exception:
            pass

    def start_auto_mode(self):
        self.auto_mode = True
        self.tracker.start()
        self._broadcast({"type": "auto_mode", "enabled": True})

    def stop_auto_mode(self):
        self.auto_mode = False
        self.tracker.stop()
        self._broadcast({"type": "auto_mode", "enabled": False})

    def toggle_auto_mode(self) -> bool:
        if self.auto_mode:
            self.stop_auto_mode()
        else:
            self.start_auto_mode()
        return self.auto_mode

    def _broadcast(self, msg: Dict[str, Any]):
        """WebSocket ile bağlı olan tüm arayüz istemcilerine bildirim gönderir."""
        if not self.loop or not self.ws_clients:
            return
            
        async def _send():
            dead_clients = []
            for ws in self.ws_clients:
                try:
                    await ws.send_json(msg)
                except Exception:
                    dead_clients.append(ws)
            for dc in dead_clients:
                if dc in self.ws_clients:
                    self.ws_clients.remove(dc)
                    
        asyncio.run_coroutine_threadsafe(_send(), self.loop)

    def _on_state_change(self, new_state: str):
        self._broadcast({"type": "state", "state": new_state})

    def _on_volume_update(self, level: float):
        # Saniyede 20 kez tüm pencerelere (panel, HUD, çark) yayın yerine: sessizlikte hiç,
        # konuşurken yalnızca seviye belirgin değişince ya da 0,15 sn'de bir
        now = time.time()
        last_lvl, last_t = getattr(self, "_vol_last", (0.0, 0.0))
        if level < 0.03 and last_lvl < 0.03:
            return
        if abs(level - last_lvl) < 0.04 and now - last_t < 0.15:
            return
        self._vol_last = (level, now)
        self._broadcast({"type": "volume", "level": level})

    def _handle_hotkey_toggle(self):
        if self.loop:
            asyncio.run_coroutine_threadsafe(self.toggle_listening(), self.loop)

    def _handle_hotkey_press(self):
        if self.loop:
            asyncio.run_coroutine_threadsafe(self.start_listening(), self.loop)

    def _handle_hotkey_release(self):
        if self.loop:
            asyncio.run_coroutine_threadsafe(self.stop_and_process(), self.loop)

    async def start_listening(self):
        # Canlı Takip açıkken de bas-konuş çalışır: VAD döngüsü kayıt sürerken kendini susturur
        if self.audio.is_recording or self.audio.is_speaking:
            return
        self.audio.start_listening()

    async def stop_and_process(self):
        if not self.audio.is_recording:
            return
        if self._job_lock is None:
            self._job_lock = asyncio.Lock()
        if self._job_lock.locked():
            user_text = await asyncio.to_thread(self.audio.stop_listening_and_transcribe)
            self.last_heard_text = user_text or self.last_heard_text
            return

        async with self._job_lock:
            try:
                user_text = await asyncio.to_thread(self.audio.stop_listening_and_transcribe)
                if not user_text:
                    return

                if await self.run_voice_command(user_text) is not None:
                    return
                self.last_heard_text = user_text
                self.audio.set_state("thinking")
                bot_reply = await self._conversation_reply(user_text, voice=True)

                import urllib.parse
                item = {
                    "user": user_text,
                    "incoming_text": user_text,
                    "source": "microphone",
                    "bot": bot_reply,
                    "time": time.strftime("%H:%M:%S"),
                    "audio_url": f"/api/tts?text={urllib.parse.quote(bot_reply)}" if bot_reply else None,
                }
                self.append_history(item)

                if bot_reply:
                    do_type, do_speak = self.deliver_mode("talk")
                    if do_type:
                        self.type_in_game_chat(bot_reply, team_only=True)
                    if do_speak:
                        await self.audio.speak_text(bot_reply)
            finally:
                # Deliberate silence and provider failures must also release the HUD.
                if not self.audio.is_speaking:
                    self.audio.set_state("idle")

    async def run_voice_command(self, text: str) -> Optional[str]:
        """Kullanıcının "bot ..." komutunu uygular; komut değilse None. Onay takıma söylenmez."""
        import voice_commands
        cmd = voice_commands.parse(text)
        if not cmd:
            return None
        action, value = cmd
        cfg = load_config()
        lang = (cfg.get("ai_language") or "tr").lower()
        if action == "quiet":
            self.tracker._quiet_until = (time.time() + 120.0) if value else 0.0
            self.tracker._quiet_by_user = bool(value)
        elif action == "info":
            save_config({"radar_auto_callouts": bool(value)})
        elif action == "voice":
            save_config({"voice_playback_enabled": bool(value)})
            if hasattr(self, "voice_enabled"):
                self.voice_enabled = bool(value)
            self._broadcast({"type": "voice_playback_state", "enabled": bool(value)})
        elif action == "money":
            save_config({"round_start_money": bool(value)})
        elif action == "banter":
            save_config({"enemy_banter_enabled": bool(value)})
            if hasattr(self, "_sync_cs2_cfgs"):
                self._sync_cs2_cfgs()
        elif action == "text":
            await self.toggle_text_output(enabled=bool(value), announce=False)   # komut onayı takıma söylenmez
        elif action == "calibration":
            save_config({"calibration_record": bool(value)})
        elif action == "lang":
            lang_updates = {"ai_language": value}
            cur_voice = str(cfg.get("tts_voice", "dynamic") or "dynamic").strip()
            if cur_voice.lower() not in ("dynamic", "random", "multi", "persona", "auto") and not cur_voice.startswith("fast:"):
                voice_map = {"tr": "dynamic", "en": "en-US-AndrewMultilingualNeural", "ru": "ru-RU-DmitryNeural"}
                lang_updates["tts_voice"] = voice_map.get(value, "dynamic")
            save_config(lang_updates)
            self.brain.clear_history()
            if hasattr(self, "_sync_cs2_cfgs"):
                self._sync_cs2_cfgs()
            self._broadcast({"type": "language_changed", "language": value, "voice": lang_updates.get("tts_voice")})
            lang = value
        elif action == "style":
            save_config({"selected_persona": value})
        elif action == "meme":
            if hasattr(self, "play_meme"):
                asyncio.create_task(self.play_meme(str(value or ""), force=True))
        elif action == "preset":
            import presets
            await presets.apply(self, value)
        elif action == "clear":
            if hasattr(self, "chat_history"):
                self.chat_history.clear()
            self.brain.clear_history()
            self._broadcast({"type": "clear_history"})
        elif action == "history":
            import match_history
            txt = match_history.text(lang)
            self.append_history({"user": "", "source": "summary", "bot": txt, "time": time.strftime("%H:%M:%S")})
            self.audio.set_state("idle")
            return txt
        elif action == "summary":
            from cs2_context import map_display
            t = self.tracker
            data = t.last_match_summary or t.match_report.build(lang, t.score_us, t.score_them,
                                                                 map_display(t.last_gsi_state.get("map", "")))
            self.append_history({"user": "", "source": "summary", "bot": data["text"], "summary": data,
                                 "time": time.strftime("%H:%M:%S")})
            self.audio.set_state("idle")
            return data["text"]
        reply = voice_commands.confirm_text(action, value, lang)
        print(f"[Komut] '{text}' -> {action}={value}")
        self.append_history({"user": text, "source": "command", "bot": reply, "time": time.strftime("%H:%M:%S")})
        self._broadcast({"type": "command", "text": reply, "action": action, "value": value})
        self.audio.set_state("idle")
        return reply

    async def _conversation_reply(self, text: str, voice: bool = False) -> str:
        """Panel ve bas-konuş sohbeti: sistem dilindeyse normal cevap; başka dildeyse o dilde cevap + dil ricası."""
        import languages
        import tone as tone_mod
        cfg = load_config()
        persona = tone_mod.persona_for("chat", cfg)
        own = (cfg.get("ai_language") or "tr").lower()
        their = languages.foreign(text, own) if cfg.get("multilingual_reply", True) else None
        if not their:
            return await self.brain.generate_response(text, persona=persona)
        reply = await self.brain.reply_foreign(text, their, persona=persona, friend=True, voice=voice)
        ask = ""
        if languages.asks.due("panel") or not reply:   # dil ricası her cevaba eklenmez (AI yoksa tek cevabımız odur)
            ask = languages.ask_line(their, own)
            languages.asks.mark("panel")
        return languages.with_ask(reply, ask)

    async def chat(self, text: str, mode: str = "ai", to_game: bool = False) -> Dict[str, Any]:
        """Uygulamadaki mesaj kutusu.

        mode="ai": AI anında cevap verir; cevap hemen döner, seslendirme arkada çalar.
        mode="say": yazılan metin aynen söylenir.
        to_game=True ise cevap oyun sohbetine de yazılır (yazı açıksa).
        """
        import urllib.parse
        text = (text or "").strip()[:1000]
        if not text:
            return {"reply": ""}
        if mode == "say":
            asyncio.create_task(self.speak_phrase(text, label="[Sen]", also_type=to_game))
            return {"reply": text}
        done = await self.run_voice_command(text)
        if done is not None:
            return {"reply": done, "command": True}

        self.last_heard_text = text
        self.audio.set_state("thinking")
        try:
            reply = await self._conversation_reply(text)
        except Exception as e:
            print(f"[!] Sohbet cevabı üretilemedi: {e}")
            reply = ""
        reply = strip_name_prefix((reply or "").strip())
        item = {
            "user": text,
            "source": "text",
            "bot": reply,
            "time": time.strftime("%H:%M:%S"),
            "audio_url": f"/api/tts?text={urllib.parse.quote(reply)}" if reply else None,
        }
        self.append_history(item)
        if not reply:
            self.audio.set_state("idle")
            return {"reply": ""}
        if to_game:
            self.type_in_game_chat(reply, team_only=True)
        if self.voice_enabled:
            async def _say():
                try:
                    await self.audio.speak_text(reply)
                except Exception as e:
                    print(f"[!] Sohbet seslendirme hatası: {e}")
                    self.audio.set_state("idle")
            asyncio.create_task(_say())
        else:
            self.audio.set_state("idle")
        return {"reply": reply}

    async def trigger_ai_macro(self, action: str, from_web: bool = False) -> Optional[str]:
        """I, J, K, L, Ş tuşları basıldığında AI ile anında içerik üretir, CS2'ye yansıtır ve seslendirir."""
        import urllib.parse
        import cs2_util

        if self._job_lock is None:
            self._job_lock = asyncio.Lock()
        if self._job_lock.locked():
            return None
        if action in ("roast", "grok") and not self.banter_enabled():
            self._broadcast({"type": "info_skipped", "reason": "Karşı takımla dalaşma kapalı"})
            return None

        async with self._job_lock:
            self.audio.set_state("thinking")
            self._broadcast({"type": "ai_macro_start", "action": action})

            context = self.last_heard_text if self.last_heard_text else None
            reply = await self.brain.generate_ai_macro(action, last_context=context)

            if not reply:
                self.audio.set_state("idle")
                return None

            cfg = load_config()
            lang = cfg.get("ai_language", "tr").lower()
            my_name = getattr(self.tracker, "my_name", None) or "Oyuncu"
            loc = getattr(self.tracker, "my_last_loc", None) or ""
            import cs2_util
            import tone as tone_mod
            loc = cs2_util.get_localized_callout(loc, lang) if loc else {"en": "here", "ru": "тут"}.get(lang, "burada")
            reply = strip_name_prefix(reply.strip().strip('"').strip("'"))
            reply = reply.replace("{loc}", loc).replace("{name}", my_name)
            macro_area = "banter" if action in ("roast", "grok") else ("praise" if action == "hype" else "chat")
            reply = tone_mod.stylize(reply, "chat" if macro_area == "banter" else macro_area, lang,
                                     tone_mod.tone_for(macro_area, cfg))
            bind_key = cfg.get("game_ptt_key", "v")
            if bind_key in ("mouse4", "mouse5", "both"):
                bind_key = "v"
            try:
                from game_profiles import get_profile
                if get_profile().supports_gsi:
                    cs2_util.write_action_cfg(action, self.text_enabled, reply, bind_key=bind_key)
            except Exception:
                pass

            # Karşı takıma laf atma (roast/grok): Yalnızca mesajla yazılır, mikrofonda KONUŞULMAZ!
            is_enemy_banter = action in ("roast", "grok")
            # Tek kanal: takım makroları sesli (ses kapalıysa yazı); dalaşma (açıksa) sadece yazı
            do_type, do_speak = (True, False) if is_enemy_banter else self.deliver_mode("talk")
            if do_type and self.text_enabled:
                if cfg.get("active_game") != "cs2" or from_web:
                    self.type_in_game_chat(reply, team_only=(not is_enemy_banter))

            voice_url = f"/api/tts?text={urllib.parse.quote(reply)}" if not is_enemy_banter else ""
            item = {
                "user": f"[AI Makro: {action.upper()}]",
                "bot": reply,
                "time": time.strftime("%H:%M:%S"),
                "audio_url": voice_url,
            }
            self.append_history(item)

            # Sadece takım içi durumlarda mikrofondan seslendir
            if do_speak and self.voice_enabled and not is_enemy_banter:
                await self.audio.speak_text(reply)
            else:
                self.audio.set_state("idle")

            return reply

    def schedule_tts_prewarm(self, delay: float = 5.0) -> None:
        """Hazır cümleleri arka planda önceden seslendir (tts_cache/)."""
        if not self.loop:
            return
        cfg = load_config()
        if (cfg.get("tts_engine") or "fast").lower() == "fast":
            if not self.voice_enabled:
                return  # ses kapalı: model belleğe alınmaz, ilk seslendirmede yüklenir
            import fast_tts
            fast_tts.ensure_loading()
        if not cfg.get("tts_prewarm", True):
            return

        async def _run():
            await asyncio.sleep(delay)
            try:
                import tts_prewarm
                lang = (load_config().get("ai_language") or "tr").lower()
                name = getattr(self.tracker, "my_name", "") or "Oyuncu"
                await tts_prewarm.prewarm(self.audio, lang, name, soundboard=SOUNDBOARD_VARIETY)
            except Exception as e:
                print(f"[!] TTS ön ısıtma hatası: {e}")

        asyncio.run_coroutine_threadsafe(_run(), self.loop)

    async def trigger_cs2_info(self, kind: str = "enemy") -> str:
        """CS2 için 1-Tık taktiksel info gönderir."""
        return await self.tracker.trigger_tactical_info(kind=kind, source="panel")

    async def toggle_listening(self):
        if self.audio.is_recording:
            await self.stop_and_process()
        else:
            await self.start_listening()

    async def speak_phrase(
        self,
        text: str,
        label: str = "[Manuel Tetikleme]",
        also_type: bool = True,
        team_only: bool = True,
    ):
        """Kullanıcının yazdığı veya butonla tetiklediği bir metni doğrudan seslendirir ve oyuna yazar."""
        import urllib.parse
        if not text or not text.strip():
            return

        # Tek kanal: ses açıksa söyle, değilse yaz (ikisi birden değil)
        do_type, do_speak = self.deliver_mode("talk")
        if also_type and do_type:
            self.type_in_game_chat(text, team_only=team_only)

        used_voice = ""
        if do_speak:
            await self.audio.speak_text(text)
            used_voice = getattr(self.audio, "last_used_voice", "") or ""

        voice_param = f"&voice={urllib.parse.quote(used_voice)}" if used_voice else ""
        item = {
            "user": label,
            "bot": text,
            "time": time.strftime("%H:%M:%S"),
            "audio_url": f"/api/tts?text={urllib.parse.quote(text)}{voice_param}",
        }
        self.append_history(item)

    async def play_soundboard(self, key: str):
        import random
        cfg = load_config()
        lang = cfg.get("ai_language", "tr").lower()
        active_game = cfg.get("active_game", "cs2")

        text = None
        if active_game in ("cs2", "valorant", "r6", "apex", "cod", "pubg", "ow2"):
            lang_pool = SOUNDBOARD_VARIETY.get(lang, SOUNDBOARD_VARIETY["tr"]).get(key, [])
            if lang_pool:
                last_sb = getattr(self, "_last_sb_phrase", "")
                candidates = [p for p in lang_pool if p != last_sb] or lang_pool
                text = random.choice(candidates)
                self._last_sb_phrase = text

        if not text:
            try:
                from game_profiles import get_profile, soundboard_for
                table = soundboard_for(get_profile(), lang)
                text = table.get(key)
            except Exception:
                if lang == "ru":
                    table = SOUNDBOARD_PHRASES_RU
                elif lang == "en":
                    table = SOUNDBOARD_PHRASES_EN
                else:
                    table = SOUNDBOARD_PHRASES
                text = table.get(key) or SOUNDBOARD_PHRASES.get(key)
        if not text:
            if lang == "ru":
                legacy = SOUNDBOARD_PHRASES_RU
            elif lang == "en":
                legacy = SOUNDBOARD_PHRASES_EN
            else:
                legacy = SOUNDBOARD_PHRASES
            text = legacy.get(key)
        if text:
            await self.speak_phrase(text, label=f"[Hızlı Ses: {key.upper()}]", also_type=True, team_only=True)

    async def play_meme(self, meme_id_or_query: str = "", auto_download: bool = True,
                        force: bool = False) -> Optional[Dict[str, Any]]:
        """İndirilmiş internet meme sesini (yoksa arayıp indirerek) sanal mikrofon + kulaklıktan çalar."""
        import random as _r
        import meme_audio

        q = (meme_id_or_query or "").strip()
        entry = meme_audio.find_meme(q) if q else None
        if entry is None and not q:
            all_items = meme_audio.list_memes()
            entry = _r.choice(all_items) if all_items else None
        if entry is None and q and auto_download:
            try:
                hits = await asyncio.to_thread(meme_audio.search_online, q, 3)
                if hits:
                    entry = await asyncio.to_thread(meme_audio.download_meme, hits[0]["url"], hits[0]["title"], "downloaded")
            except Exception as e:
                print(f"[!] Meme arama/indirme hatası ({q}): {e}")
        if entry is None:
            return None
        loaded = await asyncio.to_thread(meme_audio.load_audio, entry["id"])
        if not loaded:
            return None
        data, sr, meta = loaded
        self.append_history({
            "user": f"[Meme: {meta['title']}]",
            "bot": meta.get("text") or meta["title"],
            "time": time.strftime("%H:%M:%S"),
            "audio_url": entry.get("audio_url") or f"/api/memes/file/{entry['id']}",
        })
        if self.voice_enabled or force:
            await asyncio.to_thread(self.audio.play_audio, data, sr)
        return entry

bot_service = BotService()
