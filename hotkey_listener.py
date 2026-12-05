import time
import threading
import keyboard
from typing import Callable, Optional
from config import load_config, save_config

class HotkeyListener:
    def __init__(self, on_toggle: Optional[Callable[[], None]] = None,
                 on_press: Optional[Callable[[], None]] = None,
                 on_release: Optional[Callable[[], None]] = None,
                 on_type_funny: Optional[Callable[[], None]] = None,
                 on_ai_macro: Optional[Callable[[str], None]] = None,
                 on_toggle_ai: Optional[Callable[[bool], None]] = None,
                 on_toggle_lang: Optional[Callable[[], None]] = None,
                 on_toggle_voice: Optional[Callable[[], None]] = None,
                 on_toggle_hud: Optional[Callable[[], None]] = None,
                 on_toggle_hud_lock: Optional[Callable[[], None]] = None,
                 on_enemy_ping: Optional[Callable[[], None]] = None):
        self.on_toggle = on_toggle
        self.on_press = on_press
        self.on_release = on_release
        self.on_type_funny = on_type_funny
        self.on_ai_macro = on_ai_macro
        self.on_toggle_text = on_toggle_ai  # F8 artık metinli yanıtı açar/kapatır
        self.on_toggle_lang = on_toggle_lang
        self.on_toggle_voice = on_toggle_voice
        self.on_toggle_hud = on_toggle_hud
        self.on_toggle_hud_lock = on_toggle_hud_lock
        self.on_enemy_ping = on_enemy_ping
        self.current_hotkey = ""
        self.type_hotkey = "f9"
        self.text_toggle_hotkey = "f8"
        self.lang_toggle_hotkey = "f7"
        self.voice_toggle_hotkey = "f6"
        self.hud_toggle_hotkey = "f4"
        self.hud_lock_hotkey = "f10"
        self.is_running = False
        self.is_pressed = False
        self._hook = None
        self._last_macro_time = 0.0
        self.ai_macros_enabled = True

    def start(self):
        config = load_config()
        self.current_hotkey = config.get("hotkey", "caps_lock").lower()
        self.type_hotkey = config.get("type_hotkey", "f9").lower()
        self.text_toggle_hotkey = config.get("text_toggle_hotkey", "f8").lower()
        self.lang_toggle_hotkey = config.get("language_toggle_hotkey", "f7").lower()
        self.voice_toggle_hotkey = config.get("voice_toggle_hotkey", "f6").lower()
        self.hud_toggle_hotkey = config.get("hud_toggle_hotkey", "f4").lower()
        self.hud_lock_hotkey = config.get("hud_interact_hotkey", "f10").lower()
        self.mode = config.get("listen_mode", "toggle")
        self.ai_macros_enabled = bool(config.get("ai_macro_keys_enabled", True))
        self.is_running = True

        try:
            keyboard.unhook_all()
        except Exception:
            pass

        # 1. Bas-Konuş Tuşu
        if self.mode == "toggle":
            keyboard.on_press_key(self.current_hotkey, self._handle_toggle, suppress=False)
        else:
            keyboard.on_press_key(self.current_hotkey, self._handle_press, suppress=False)
            keyboard.on_release_key(self.current_hotkey, self._handle_release, suppress=False)

        # 2. Rastgele Replik Tuşu (F9)
        if self.type_hotkey and self.on_type_funny:
            try:
                keyboard.on_press_key(self.type_hotkey, self._handle_type_funny, suppress=False)
                print(f"[*] Komik Yazı Kısayolu: [{self.type_hotkey.upper()}]")
            except Exception as e:
                print(f"[!] Type hotkey hook error: {e}")

        # 3. Metinli Yanıt Açma / Kapatma Tuşu (F8)
        if self.text_toggle_hotkey:
            try:
                keyboard.on_press_key(self.text_toggle_hotkey, self._handle_text_toggle, suppress=False)
                print(f"[*] Metinli Yanıt Açma/Kapatma Tuşu: [{self.text_toggle_hotkey.upper()}]")
            except Exception as e:
                print(f"[!] Text toggle hotkey hook error: {e}")

        # 4. Dil Değiştirme Tuşu (F7: Türkçe <-> İngilizce)
        if self.lang_toggle_hotkey:
            try:
                keyboard.on_press_key(self.lang_toggle_hotkey, self._handle_lang_toggle, suppress=False)
                print(f"[*] Dil Değiştirme Tuşu (TR/EN): [{self.lang_toggle_hotkey.upper()}]")
            except Exception as e:
                print(f"[!] Lang toggle hotkey hook error: {e}")

        # 5. Sesli Konuşma / TTS Açma Kapatma Tuşu (F6)
        if self.voice_toggle_hotkey:
            try:
                keyboard.on_press_key(self.voice_toggle_hotkey, self._handle_voice_toggle, suppress=False)
                print(f"[*] Sesli Konuşma Açma/Kapatma Tuşu: [{self.voice_toggle_hotkey.upper()}]")
            except Exception as e:
                print(f"[!] Voice toggle hotkey hook error: {e}")

        # 6. AI Makro Tuşları: I / J / K / L / Ş
        if self.on_ai_macro and self.ai_macros_enabled:
            self._hook = keyboard.hook(self._handle_global_key)
            print("[*] AI Makro Tuşları AKTİF: [J: Roast] [K: Bahane] [L: Grok +18] [Ş: Cevap] [I: Hype]")
        elif not self.ai_macros_enabled:
            print("[*] AI Makro Tuşları kapalı (ayarlar).")

        if self.hud_toggle_hotkey and self.on_toggle_hud:
            try:
                keyboard.on_press_key(self.hud_toggle_hotkey, lambda e: threading.Thread(target=self.on_toggle_hud, daemon=True).start(), suppress=False)
                print(f"[*] HUD Aç/Kapa: [{self.hud_toggle_hotkey.upper()}]")
            except Exception as e:
                print(f"[!] HUD hotkey: {e}")
        if self.hud_lock_hotkey and self.on_toggle_hud_lock:
            try:
                keyboard.on_press_key(self.hud_lock_hotkey, lambda e: threading.Thread(target=self.on_toggle_hud_lock, daemon=True).start(), suppress=False)
                print(f"[*] HUD kilit (click-through): [{self.hud_lock_hotkey.upper()}]")
            except Exception as e:
                print(f"[!] HUD lock hotkey: {e}")

        # 7. CS2 Düşman Ping Takibi (Mouse Middle Click - Tekerlek basışı)
        try:
            import mouse
            mouse.on_middle_click(self._handle_middle_click)
            print("[*] CS2 Düşman Ping Takibi Aktif: [MOUSE TEKERLEK BASIŞI]")
        except Exception as e:
            print(f"[!] Mouse listener başlatılamadı: {e}")

        # 8. Action Wheel (Varsayılan F2 - NVIDIA Alt+Z ile çakışmaz, ayarlardan değişebilir)
        self.wheel_hotkey = str(config.get("action_wheel_hotkey", "f2") or "").strip().lower()
        if self.wheel_hotkey and self.wheel_hotkey not in ("none", "kapali"):
            try:
                if self.wheel_hotkey in ("mouse4", "x"):
                    import mouse
                    mouse.on_button(self._handle_action_wheel, buttons=("x",), types=("down",))
                elif self.wheel_hotkey in ("mouse5", "x2"):
                    import mouse
                    mouse.on_button(self._handle_action_wheel, buttons=("x2",), types=("down",))
                elif "+" not in self.wheel_hotkey:
                    # Tek tuşlarda (ör. F2) CS2'de Shift/Ctrl basılıyken de çalışması için on_press_key kullan
                    def _on_single_wheel_key(e):
                        try:
                            if keyboard.is_pressed("alt") or keyboard.is_pressed("windows"):
                                return
                        except Exception:
                            pass
                        self._handle_action_wheel()

                    keyboard.on_press_key(self.wheel_hotkey, _on_single_wheel_key, suppress=False)
                else:
                    keyboard.add_hotkey(self.wheel_hotkey, self._handle_action_wheel, suppress=False)
                print(f"[*] Action Wheel Kısayolu: [{self.wheel_hotkey.upper()}]")
            except Exception as e:
                print(f"[!] Action wheel hotkey hook error: {e}")

        print(f"[*] Global Ses Kısayolu Aktif: [{self.current_hotkey.upper()}] (Mod: {self.mode})")

    def _handle_action_wheel(self):
        """Kısayola basıldığında arka planda dairesel Action Wheel penceresini açar/kapatır."""
        now = time.time()
        if now - getattr(self, "_last_wheel_time", 0.0) < 0.35:
            return
        self._last_wheel_time = now

        def _toggle():
            try:
                from action_wheel_bridge import action_wheel_bridge
                action_wheel_bridge.toggle()
            except Exception as e:
                print(f"[!] Action wheel toggle error: {e}")

        threading.Thread(target=_toggle, daemon=True).start()

    def _handle_voice_toggle(self, event):
        """F6 tuşuna basıldığında sesli TTS konuşmasını açar veya kapatır."""
        if self.on_toggle_voice:
            threading.Thread(target=self.on_toggle_voice, daemon=True).start()

    def _handle_text_toggle(self, event):
        """F8 tuşuna basıldığında oyun içi chate yazmayı açar veya kapatır."""
        if self.on_toggle_text:
            threading.Thread(target=self.on_toggle_text, daemon=True).start()

    def _handle_lang_toggle(self, event):
        """F7 tuşuna basıldığında TR ve EN dilleri arasında geçiş yapar."""
        if self.on_toggle_lang:
            threading.Thread(target=self.on_toggle_lang, daemon=True).start()

    def _handle_global_key(self, event):
        """I, J, K, L, Ş tuşlarını yakalar. Ctrl/Alt basılıyken veya makrolar kapalıyken yok sayar."""
        if event.event_type != "down":
            return
        if not self.ai_macros_enabled:
            return
        # Modifier (ctrl/alt/windows) basılıyken makrolar tetiklenmesin
        try:
            if keyboard.is_pressed("ctrl") or keyboard.is_pressed("alt") or keyboard.is_pressed("windows"):
                return
        except Exception:
            pass

        # Tarayıcı, kod editörü, terminal, discord vb. yazı alanlarındayken tuşları engelle
        try:
            from game_detector import is_typing_app_focused, is_game_focused
            if is_typing_app_focused():
                return
            from config import load_config
            cfg = load_config()
            active_game = cfg.get("active_game", "cs2")
            if not is_game_focused(active_game):
                return
        except Exception:
            return

        name = (event.name or "").lower()
        scan = event.scan_code

        action = None
        if name == "j" or scan == 36:
            action = "roast"
        elif name == "k" or scan == 37:
            action = "excuse"
        elif name == "l" or scan == 38:
            action = "grok"
        elif name == "ş" or scan == 39:
            action = "reply"
        elif name in ("ı", "i") or scan == 23:
            action = "hype"

        if action and self.on_ai_macro:
            now = time.time()
            if now - self._last_macro_time < 1.2:
                return
            self._last_macro_time = now
            threading.Thread(target=self.on_ai_macro, args=(action,), daemon=True).start()

    def _handle_type_funny(self, event):
        if self.on_type_funny:
            self.on_type_funny()

    def _handle_toggle(self, event):
        if self.on_toggle:
            self.on_toggle()

    def _handle_press(self, event):
        if not self.is_pressed:
            self.is_pressed = True
            if self.on_press:
                self.on_press()

    def _handle_release(self, event):
        if self.is_pressed:
            self.is_pressed = False
            if self.on_release:
                self.on_release()

    def _handle_middle_click(self):
        """CS2 içinde fare tekerleğine basıldığında (ping atıldığında) takıma otomatik info verir."""
        try:
            from game_detector import is_game_focused
            if not is_game_focused("cs2"):
                return
            if self.on_enemy_ping:
                self.on_enemy_ping()
        except Exception:
            pass

    def stop(self):
        self.is_running = False
        try:
            keyboard.unhook_all()
        except Exception:
            pass
        try:
            import mouse
            mouse.unhook_all()
        except Exception:
            pass
        print("[*] Kısayol dinleyicisi durduruldu.")

    def reload(self):
        self.stop()
        self.start()
