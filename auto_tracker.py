import re
import time
import os
import io
import asyncio
import threading
import urllib.parse
from typing import Optional, Dict, Any, List, Set
import numpy as np
import sounddevice as sd
import soundfile as sf
from config import load_config
import cs2_util
import cs2_context
from cs2_util import find_cs2_console_log, strip_name_prefix
from cs2_context import has_word, is_flame


class AutoGameTracker:
    """
    Gelişmiş Canlı Oyun & Ses Takipçisi (Auto-Pilot 3.0):
    1. Adaptif Gürültü Filtreli VAD (Klavye/nefes filtreli, tek heceli komutları yakalar).
    2. CS2 Game State Integration (GSI) ile Kill, Death, Round, Bomba takibi.
    3. İzleyici Verisi Düzeltmesi: Öldükten sonra izlenen kişinin verisi karışmaz, sadece kendi verimizi gösterir.
    4. Takım & İsim Analizi: Tüm takımın durumunu analiz eder, oyuncuların isimlerine hitap eder (Kill, Clutch, Eco).
    5. Maç Başlangıç Selamı: Oyun başladığında aktif dilde lobiye selam verir.
    6. Otonom Konuşma Başlatıcı: Sessizlikte duruma uygun takım taktiği veya espri üretip konuşmayı sürdürür.
    7. Oyun İçi Sohbet İzleyici: CS2 console.log'dan takım/genel mesajları algılayıp sesli yanıt verir.
    8. Türkçe, İngilizce ve Rusça tam dil ve ultra kısa (5-8 kelime) gamer komut desteği.
    """
    # info_noise="minimal" iken hiç söylenmeyen olaylar
    NOISY_EVENTS = {"FLASHED", "BURNING", "DAMAGE_TAKEN"}
    # Takım sohbetine YAZILAN olaylar (geri kalanlar yalnızca sesli tepki)
    CHAT_EVENTS = {
        "RADAR", "BOMB_PLANTED", "BOMB_DROPPED", "BOMB_DEFUSING", "BOMB_DEFUSED",
        "CLUTCH", "MAN_ADVANTAGE", "MAN_DISADVANTAGE",
    }

    def __init__(self, bot_service):
        self.bot = bot_service
        self.is_running = False
        self.loop: Optional[asyncio.AbstractEventLoop] = None
        
        # Adaptif VAD Ayarları (Hızlı oyuncu callout'ları için optimize)
        self.ambient_noise_level = 0.008
        self.energy_threshold = 0.022
        self.silence_limit = 0.55          # Konuşma bitti sayılma süresi (sn)
        self.min_speech_duration = 0.35    # 'A', 'B', 'Drop' gibi 1 heceli çağrıları kaçırma
        self.max_speech_duration = 10.0   # Aşırı uzun kayıtları kes
        
        # Otonom Yorum & Canlı Olay Ayarları
        self.auto_commentary_enabled = False  # Rastgele saçma otonom monologları kapat (kullanıcıyı rahatsız etmez)
        self.last_speech_time = time.time()
        self.last_comment_time = 0.0
        self.event_cooldown = 7.0         # Olaylar arası en az bekleme süresi (sn) (3.5 yerine 7.0)
        self.commentary_interval = 120.0  # Sessizlikte otonom konuşma başlatma süresi (sn)
        self._round_start_announced_round: int = -1
        self._last_damage_alert_time: float = 0.0
        
        # CS2 GSI Canlı Oyun ve Takım Durumu
        self.last_gsi_state: Dict[str, Any] = {
            "health": 100,
            "kills": 0,
            "deaths": 0,
            "round": 0,
            "bomb": "",
            "phase": "",
            "team": "",
            "map": "",
            "player_name": "Ben",
            "spectating": "",
            "alive_teammates": [],
        }
        self.last_spectated_kills: Dict[str, int] = {}
        self.last_spectated_hp: Dict[str, int] = {}
        self.last_allplayers: Dict[str, Dict[str, Any]] = {}
        self._last_clutch_round = -1
        self._greeted_maps: Set[str] = set()
        self._gsi_ready = False
        self._busy = False
        
        # Oyun İçi Chat ve Konum Takibi
        self.my_last_position: str = ""
        self.my_last_loc: str = ""
        self.my_forward: str = "0.0, 1.0, 0.0"
        self.last_radar_enemy_loc: str = ""
        self.last_radar_enemy_time: float = 0.0
        self.last_gsi_enemy_loc: str = ""
        self.last_gsi_enemy_time: float = 0.0
        self.is_enemy_on_radar: bool = False
        self._last_radar_check_time: float = 0.0
        self._last_broadcast_radar_loc: str = ""
        self._chat_thread: Optional[threading.Thread] = None
        self._radar_thread: Optional[threading.Thread] = None
        self._last_chat_time = 0.0
        self._last_info_time = 0.0

        # Radar otomatik info durumu
        self.radar_enemies: List[Dict[str, Any]] = []      # son taramadaki düşmanlar
        self._radar_seen: Dict[str, List[float]] = {}       # anahtar -> görülme zamanları (debounce)
        self._radar_reported: Dict[str, tuple] = {}         # anahtar -> (zaman, adet)
        self._radar_last_call_time: float = 0.0
        self._radar_round_calls: int = 0
        self._radar_round_id: Any = None
        self._radar_tracker = cs2_context.RadarTracker()

        # Ayak sesi algılama (oyun sesi loopback) — config footstep_detect ile açılır
        self._footstep_thread: Optional[threading.Thread] = None
        self.footstep_detector = None
        self.footstep_status: Dict[str, Any] = {"running": False, "device": "", "error": "", "sample_rate": 0}
        self._my_move_time: float = 0.0          # GSI konumumuz en son ne zaman değişti
        self._my_prev_xyz: Optional[tuple] = None
        self._fs_last_dir_time: Dict[str, float] = {}
        self._fs_round_id: Any = None
        self._fs_round_calls: int = 0

        # Mod / harita / skor bağlamı ve dalaşma hafızası
        self.game_mode: str = "competitive"
        self.score_us: Optional[int] = None
        self.score_them: Optional[int] = None
        self.rivals = cs2_context.RivalMemory()
        self._last_taunt_time: float = 0.0
        self._round_taunts: int = 0
        self._bomb_plant_time: float = 0.0
        self._bomb_timer_called: Set[int] = set()
        self._last_killer: str = ""

        # Sabit Oyuncu & Takım Kimliği (İzleyici ve ölüm durumlarında karışıklığı önler)
        self.my_steamid: str = ""
        self.my_name: str = "Alucard"
        self.my_team: str = ""
        self._last_flashed: int = 0
        self._last_burning: int = 0
        self._last_round_kills: int = 0
        self._last_round_killhs: int = 0
        self._last_hp_alert_time: float = 0.0
        self._last_man_advantage_time: float = 0.0
        self._last_advantage_announced: bool = False
        self._last_disadvantage_announced: bool = False
        self._first_blood_announced: bool = False
        
        # İş parçacığı yönetimi
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

    def set_loop(self, loop: asyncio.AbstractEventLoop):
        self.loop = loop

    def start(self):
        if self.is_running:
            return
        self.is_running = True
        self._stop_event.clear()
        self.last_speech_time = time.time()
        self._thread = threading.Thread(target=self._tracker_loop, daemon=True)
        self._thread.start()
        self._chat_thread = threading.Thread(target=self._chat_log_loop, daemon=True)
        self._chat_thread.start()
        self._radar_thread = threading.Thread(target=self._radar_loop, daemon=True)
        self._radar_thread.start()
        self._footstep_thread = threading.Thread(target=self._footstep_loop, daemon=True)
        self._footstep_thread.start()
        print("[*] Gelişmiş Canlı Takip, VAD & CS2 Sohbet Takipçisi Başlatıldı!")

    def stop(self):
        self.is_running = False
        self._stop_event.set()
        print("[*] Canlı Takip Durduruldu.")

    # =========================================================================
    # 1. ADAPTİF VAD & MİKROFON DİNLEME DÖNGÜSÜ
    # =========================================================================
    def _tracker_loop(self):
        """Mikrofon döngüsünü çalıştırır; hata olursa ölmek yerine bekleyip yeniden bağlanır."""
        backoff = 1.0
        while not self._stop_event.is_set():
            started = time.time()
            try:
                self._mic_session()
            except Exception as e:
                print(f"[!] Mikrofon döngüsü hatası (yeniden denenecek): {e}")
            if self._stop_event.is_set():
                break
            if time.time() - started > 30:
                backoff = 1.0
            self._stop_event.wait(backoff)
            backoff = min(15.0, backoff * 2)

    def _mic_session(self):
        """Sürekli mikrofon dinleme (Adaptif VAD) ve ses seviyesi döngüsü."""
        from audio_engine import AudioEngine
        in_dev = AudioEngine.resolve_input_device()
        sample_rate = 48000
        channels = 1
        if in_dev is not None:
            try:
                info = sd.query_devices(in_dev)
                sample_rate = int(info.get("default_samplerate") or 48000)
                max_in = int(info.get("max_input_channels") or 1)
                channels = min(max_in, 1)
            except Exception:
                sample_rate = 48000
                channels = 1

        is_speaking = False
        speech_frames = []
        silence_start = None
        speech_start_time = None
        pre_buffer = []

        def _get_stream():
            candidates = [
                (in_dev, sample_rate, channels),
                (in_dev, 48000, 1),
                (in_dev, 44100, 1),
                (None, 48000, 1),
                (None, 16000, 1),
            ]
            for dev, sr, ch in candidates:
                try:
                    bs = int(sr * 0.05)
                    st = sd.InputStream(samplerate=sr, channels=ch, dtype='float32',
                                        device=dev, blocksize=bs)
                    return st, sr, bs
                except Exception:
                    continue
            raise RuntimeError("Mikrofon akışı başlatılamadı")

        if True:
            stream, actual_sr, block_size = _get_stream()
            with stream:
                while not self._stop_event.is_set():
                    # Bot konuşuyorsa kendi sesini dinlememesi için bekle (Self-Deafening)
                    if self.bot.audio.is_speaking:
                        time.sleep(0.08)
                        is_speaking = False
                        speech_frames = []
                        pre_buffer = []
                        continue

                    data, overflowed = stream.read(block_size)
                    if data.ndim > 1:
                        data = np.mean(data, axis=1)
                    data = data.flatten()
                    rms = float(np.sqrt(np.mean(data**2)))
                    now = time.time()

                    # Adaptif gürültü tabanı güncellemesi (Ortam sessizken öğren)
                    if not is_speaking and rms < self.energy_threshold:
                        self.ambient_noise_level = (self.ambient_noise_level * 0.95) + (rms * 0.05)
                        self.energy_threshold = max(0.016, min(0.055, (self.ambient_noise_level * 2.6) + 0.009))

                    # Web paneline canlı ses seviyesini ilet
                    if self.bot.audio.on_volume_update:
                        level = min(1.0, rms * 14.0)
                        self.bot.audio.on_volume_update(level)

                    # Ön tampon (Son 0.2 saniyelik sesi tut)
                    pre_buffer.append(data.copy())
                    if len(pre_buffer) > 4:
                        pre_buffer.pop(0)

                    # SES ALGILAMA (VAD)
                    if rms > self.energy_threshold:
                        silence_start = None
                        if not is_speaking:
                            is_speaking = True
                            speech_start_time = now
                            speech_frames = list(pre_buffer) + [data.copy()]
                            if self.loop:
                                asyncio.run_coroutine_threadsafe(self._notify_state("listening"), self.loop)
                        else:
                            speech_frames.append(data.copy())
                            if now - speech_start_time > self.max_speech_duration:
                                silence_start = now - self.silence_limit
                    else:
                        if is_speaking:
                            speech_frames.append(data.copy())
                            if silence_start is None:
                                silence_start = now
                            elif now - silence_start >= self.silence_limit:
                                total_duration = now - speech_start_time if speech_start_time else 0
                                is_speaking = False
                                silence_start = None
                                
                                if total_duration >= self.min_speech_duration and len(speech_frames) > 0:
                                    audio_chunk = np.concatenate(speech_frames, axis=0)
                                    if audio_chunk.ndim > 1:
                                        audio_chunk = np.mean(audio_chunk, axis=1)
                                    audio_chunk = audio_chunk.flatten()
                                    speech_frames = []
                                    pre_buffer = []
                                    self.last_speech_time = now
                                    if self.loop:
                                        asyncio.run_coroutine_threadsafe(
                                            self._process_auto_speech(audio_chunk, actual_sr), self.loop
                                        )
                                else:
                                    speech_frames = []
                                    pre_buffer = []
                                    if self.loop:
                                        asyncio.run_coroutine_threadsafe(self._notify_state("idle"), self.loop)

                    # OTONOM DÜŞÜNÜP KONUŞMA BAŞLATMA (PROACTIVE TALK) - Kullanıcı isteği: Saçma otomatik konuşmalar ve dalaşmalar kaldırıldı
                    # Bot sessizlikte gereksiz yere kendi kendine konuşmaz; sadece gerçek olaylarda ve sohbete yanıt verir.

                    time.sleep(0.01)

    # =========================================================================
    # 1.5 RADAR TARAYICI (ayrı thread) + OTOMATİK DÜŞMAN İNFOSU
    # =========================================================================
    def _radar_loop(self):
        """Radarı ~7 Hz tarar. Mikrofon döngüsünden bağımsızdır; hata olsa da ölmez."""
        from cs2_radar_scanner import radar_scanner
        from game_detector import is_game_focused
        cfg_cache: Dict[str, Any] = {}
        cfg_ts = 0.0
        was_visible = False
        while not self._stop_event.is_set():
            try:
                now = time.time()
                if now - cfg_ts > 2.0:
                    cfg_cache = load_config()
                    cfg_ts = now
                if cfg_cache.get("active_game") != "cs2" or not cfg_cache.get("radar_enabled", True):
                    self._stop_event.wait(1.5)
                    continue
                if not is_game_focused("cs2"):
                    self._stop_event.wait(0.6)
                    continue
                phase = self.last_gsi_state.get("phase", "")
                alive = self.last_gsi_state.get("health", 100) > 0
                if self._gsi_ready and (not alive or phase in ("freezetime", "over", "gameover", "warmup")):
                    self._radar_tracker.reset()
                    if was_visible:
                        was_visible = False
                        self.radar_enemies = []
                        self.bot._broadcast({"type": "radar_enemy_spotted", "loc": "", "visible": False})
                    self._stop_event.wait(0.4)
                    continue

                lang = (cfg_cache.get("ai_language") or "tr").lower()
                res = radar_scanner.scan(
                    map_name=self.last_gsi_state.get("map", ""),
                    player_pos=self.my_last_position or self.last_gsi_state.get("position", ""),
                    player_forward=self.my_forward,
                    lang=lang,
                )
                if res.get("ok") and not res.get("noisy"):
                    # Ham noktalar -> kareler arası takip -> yalnızca doğrulanmış, bölgesi sabit düşmanlar
                    tracks = self._radar_tracker.update(res.get("enemies", []), now)
                    enemies = [self._track_view(t, lang) for t in tracks]
                    self.radar_enemies = enemies
                    if enemies:
                        label = self._format_enemy_list(enemies, lang, short=True)
                        self.last_radar_enemy_loc = label
                        self.last_radar_enemy_time = now
                        self.is_enemy_on_radar = True
                        if label != self._last_broadcast_radar_loc or not was_visible:
                            self._last_broadcast_radar_loc = label
                            self.bot._broadcast({
                                "type": "radar_enemy_spotted",
                                "loc": label,
                                "visible": True,
                                "count": len(enemies),
                                "time": time.strftime("%H:%M:%S"),
                            })
                        was_visible = True
                    elif was_visible:
                        was_visible = False
                        self.is_enemy_on_radar = False
                        self.bot._broadcast({"type": "radar_enemy_spotted", "loc": "", "visible": False})
                    self._radar_autocall(tracks, cfg_cache, lang, now)
            except Exception as e:
                print(f"[!] Radar döngüsü hatası: {e}")
                self._stop_event.wait(1.0)
            self._stop_event.wait(0.14)

    # =========================================================================
    # 1.6 AYAK SESİ ALGILAMA (oyun sesi WASAPI loopback, ayrı thread)
    # =========================================================================
    def _note_own_movement(self, pos: str):
        """GSI konumu değiştiyse kendi hareketimiz: o sırada duyulan adımlar bizimdir."""
        try:
            xyz = tuple(float(v) for v in str(pos).split(",")[:3])
        except ValueError:
            return
        prev = self._my_prev_xyz
        self._my_prev_xyz = xyz
        if prev and len(xyz) == 3 and len(prev) == 3:
            if sum((a - b) ** 2 for a, b in zip(xyz, prev)) > 4.0 ** 2:
                self._my_move_time = time.time()

    def _footstep_loop(self):
        """CS2 modunda ve footstep_detect açıkken oyun sesini dinler. Hata olsa da ölmez."""
        from footstep_detector import FootstepDetector, LoopbackCapture
        from game_detector import is_game_focused
        cap = None
        cfg: Dict[str, Any] = {}
        cfg_ts = 0.0
        tts_end = 0.0
        backoff = 2.0

        def _close():
            nonlocal cap
            if cap:
                cap.close()
                cap = None
            self.footstep_status["running"] = False

        while not self._stop_event.is_set():
            try:
                now = time.time()
                if now - cfg_ts > 2.0:
                    cfg = load_config()
                    cfg_ts = now
                    if self.footstep_detector is not None:
                        self.footstep_detector.update_config(cfg)
                if cfg.get("active_game") != "cs2" or not cfg.get("footstep_detect", False):
                    _close()
                    self._stop_event.wait(1.5)
                    continue
                if cap is None:
                    cap = LoopbackCapture(
                        device_hint=cfg.get("footstep_device_name"),
                        fallback_names=[cfg.get("headset_device_name") or ""],
                    )
                    try:
                        cap.open()
                    except Exception as e:
                        self.footstep_status.update(running=False, error=str(e))
                        print(f"[!] Ayak sesi: loopback açılamadı: {e}")
                        _close()
                        self._stop_event.wait(backoff)
                        backoff = min(30.0, backoff * 2)
                        continue
                    backoff = 2.0
                    if self.footstep_detector is None or self.footstep_detector.sr != cap.sample_rate:
                        self.footstep_detector = FootstepDetector(cap.sample_rate, cfg)
                    else:
                        self.footstep_detector.reset()
                    self.footstep_status.update(running=True, error="", device=cap.device_name,
                                                sample_rate=cap.sample_rate)
                    print(f"[*] Ayak sesi algılama: {cap.device_name} dinleniyor")

                block = cap.read(0.5)
                if block is None:
                    continue  # sessizlikte WASAPI loopback veri göndermez
                det = self.footstep_detector
                now = time.time()
                # Bastırma nedenleri: o sırada biten darbeler elenir, ritim zinciri sıfırlanır
                if self.bot.audio.is_speaking:
                    tts_end = now
                phase = self.last_gsi_state.get("phase", "")
                alive = self.last_gsi_state.get("health", 100) > 0
                suppress = None
                if now - tts_end < float(cfg.get("footstep_tts_tail", 0.4)):
                    suppress = "tts"
                elif self._my_prev_xyz is None:
                    suppress = "no_gsi_position"  # kendi hareketimizi bilemiyoruz -> emin değiliz, sus
                elif now - self._my_move_time < float(cfg.get("footstep_own_move_hold", 0.8)):
                    suppress = "own_move"
                elif self._gsi_ready and (not alive or phase in ("freezetime", "over", "gameover", "warmup")):
                    suppress = "not_live"
                elif not is_game_focused("cs2"):
                    suppress = "not_focused"
                for d in det.process(block, suppress=suppress):
                    self._footstep_autocall(d, cfg, now)
            except Exception as e:
                self.footstep_status["error"] = str(e)
                print(f"[!] Ayak sesi döngüsü hatası: {e}")
                _close()
                self._stop_event.wait(2.0)
        _close()

    def _footstep_autocall(self, det: Dict[str, Any], cfg: Dict[str, Any], now: float):
        """Doğrulanmış ayak sesi dizisini (kurallara uyuyorsa) takım sohbetine yazar."""
        from footstep_detector import format_callout
        fd = self.footstep_detector
        if not self.bot.auto_mode:
            return fd.log_decision(det, "auto_mode_off")
        if self.game_mode in ("deathmatch", "armsrace"):
            return fd.log_decision(det, "mode")
        if self.radar_enemies and now - self.last_radar_enemy_time < float(cfg.get("footstep_radar_fresh", 2.0)):
            return fd.log_decision(det, "radar")  # radar zaten aynı düşmanı söylüyor
        round_id = (self.last_gsi_state.get("map"), self.last_gsi_state.get("round"))
        if round_id != self._fs_round_id:
            self._fs_round_id = round_id
            self._fs_round_calls = 0
            self._fs_last_dir_time.clear()
        if self._fs_round_calls >= int(cfg.get("footstep_round_cap", 4)):
            return fd.log_decision(det, "round_cap")
        key = det["direction"]
        if now - self._fs_last_dir_time.get(key, 0.0) < float(cfg.get("footstep_cooldown", 8.0)):
            return fd.log_decision(det, "cooldown")
        lang = (cfg.get("ai_language") or "tr").lower()
        msg = format_callout(det, lang)
        self._fs_last_dir_time[key] = now
        self._fs_round_calls += 1
        fd.log_decision(det, "sent", text=msg)
        print(f"[*] Ayak sesi info: {msg}")
        if self.loop:
            asyncio.run_coroutine_threadsafe(
                self._emit(msg, "AYAK_SESI", type_chat=True, speak=bool(cfg.get("footstep_voice", False))),
                self.loop,
            )

    @staticmethod
    def _enemy_key(e: Dict[str, Any]) -> str:
        return e.get("loc_en") or f"{e.get('dir', '?')}|{e.get('dist_label', '')}"

    def _format_enemy_list(self, enemies: List[Dict[str, Any]], lang: str, short: bool = False) -> str:
        """[{loc, dir, dist_label}] -> 'B Site x2, Mid' (konum yoksa 'sağ önde yakın')."""
        groups: Dict[str, int] = {}
        order: List[str] = []
        for e in enemies:
            name = e.get("loc") or " ".join(x for x in (e.get("dir"), e.get("dist_label")) if x) or "?"
            if name not in groups:
                order.append(name)
            groups[name] = groups.get(name, 0) + 1
        order.sort(key=lambda n: -groups[n])
        parts = [f"{n} x{groups[n]}" if groups[n] > 1 else n for n in order[:3]]
        return ", ".join(parts)

    def _track_view(self, t: Dict[str, Any], lang: str) -> Dict[str, Any]:
        zone = t.get("zone") or ""
        return {
            "id": t.get("id"),
            "loc_en": zone,
            "loc": cs2_util.get_localized_callout(zone, lang=lang) if zone else "",
            "dir": t.get("dir") or "",
            "dist_label": t.get("dist_label") or "",
            "dist_units": t.get("dist_units"),
            "world": t.get("world"),
        }

    def _radar_autocall(self, tracks: List[Dict[str, Any]], cfg: Dict[str, Any], lang: str, now: float):
        """Doğrulanmış radar track'lerini takım sohbetine yazar.

        Tutarlılık kuralları:
        - Yalnızca RadarTracker'ın doğruladığı (>=3 kare, >=0.35 sn) düşmanlar yazılır.
        - Aynı düşman bölgesi değişmedikçe tekrar yazılmaz; bölge değişince "Mid -> Connector" yazılır.
        - Kısa kaybolup geri gelen düşman, aynı bölge `radar_callout_cooldown` içinde zaten
          bu sayıyla yazıldıysa yeniden yazılmaz.
        - İki mesaj arası en az `radar_min_gap` sn, el başına en fazla 8 mesaj.
        - Deathmatch / Silah Yarışı'nda kapalı (takım sohbetine info anlamsız).
        """
        if not cfg.get("radar_auto_callouts", True) or not self.bot.auto_mode:
            return
        if self.game_mode in ("deathmatch", "armsrace"):
            return
        round_id = (self.last_gsi_state.get("map"), self.last_gsi_state.get("round"))
        if round_id != self._radar_round_id:
            self._radar_round_id = round_id
            self._radar_round_calls = 0
            self._radar_reported.clear()
        if not tracks:
            return

        cooldown = float(cfg.get("radar_callout_cooldown", 12.0))
        min_gap = float(cfg.get("radar_min_gap", 3.5))

        zone_counts: Dict[str, int] = {}
        for t in tracks:
            key = t.get("zone") or f"{t.get('dir', '?')}|{t.get('dist_label', '')}"
            zone_counts[key] = zone_counts.get(key, 0) + 1

        new_tracks, movers = [], []
        for t in tracks:
            zone = t.get("zone") or ""
            key = zone or f"{t.get('dir', '?')}|{t.get('dist_label', '')}"
            if t.get("reported_zone") is None:
                prev = self._radar_reported.get(key)
                if prev and now - prev[0] < cooldown and zone_counts[key] <= prev[1]:
                    t["reported_zone"] = zone  # aynı adam kısa kaybolup döndü, tekrar yazma
                    continue
                new_tracks.append(t)
            elif zone and t["reported_zone"] and zone != t["reported_zone"]:
                movers.append(t)
        if not new_tracks and not movers:
            return
        if now - self._radar_last_call_time < min_gap or self._radar_round_calls >= 8:
            return  # bir sonraki taramada (bekleyen olaylar kaybolmaz) tekrar denenir

        moves_txt = []
        for t in movers:
            a = cs2_util.get_localized_callout(t["reported_zone"], lang=lang)
            b = cs2_util.get_localized_callout(t["zone"], lang=lang)
            if a and b:
                moves_txt.append(f"{a} -> {b}")
        for t in tracks:
            t["reported_zone"] = t.get("zone") or ""
        for key, n in zone_counts.items():
            self._radar_reported[key] = (now, n)
        self._radar_last_call_time = now
        self._radar_round_calls += 1

        views = [self._track_view(t, lang) for t in tracks]
        msg = self._build_radar_message(views, lang, moves=moves_txt if not new_tracks else moves_txt[:1])
        if not msg:
            return
        print(f"[*] Radar info: {msg}")
        if self.loop:
            asyncio.run_coroutine_threadsafe(
                self._emit(msg, "RADAR", type_chat=True, speak=bool(cfg.get("radar_voice_callouts", False))),
                self.loop,
            )

    _RADAR_TAILS = {
        "tr": [
            "radar domates gibi", "kokuları buraya geliyor", "çay demleyin", "biri alarm çalsın",
            "kimse panik yapmasın, ben yaptım", "harita kızardı", "misafir geldi", "kapıyı kilitleyin",
            "bu ne kalabalık düğün mü var", "annem bile gördü",
        ],
        "en": [
            "radar looks like ketchup", "I can smell them", "send help", "they brought friends",
            "lock the doors", "map's blushing", "this is fine",
        ],
        "ru": ["радар как помидор", "гости пришли", "закрывайте двери", "чую их запах"],
    }

    def _build_radar_message(self, enemies: List[Dict[str, Any]], lang: str, moves: Optional[List[str]] = None) -> str:
        import random
        if not enemies:
            return ""
        listing = self._format_enemy_list(enemies, lang)
        n = len(enemies)
        if lang == "en":
            core = f"{n} enemy - {listing}" if n == 1 else f"{n} enemies - {listing}"
        elif lang == "ru":
            core = f"{n} враг - {listing}" if n == 1 else f"{n} врага - {listing}"
        else:
            core = f"{n} düşman - {listing}"
        if moves:
            word = {"en": "moving", "ru": "идут"}.get(lang, "geçiyor")
            core += f" ({word} {', '.join(moves[:2])})"
        cfg = load_config()
        # Absürt kuyruk yalnızca ilk görmede; hareket infosu net kalsın
        if not moves and cfg.get("absurd_tails", True) and random.random() < float(cfg.get("absurd_tail_chance", 0.35)):
            pool = self._RADAR_TAILS.get(lang, self._RADAR_TAILS["tr"])
            core = f"{core} - {random.choice(pool)}"
        return core

    async def _emit(self, text: str, label: str, type_chat: bool = True, speak: bool = True):
        """Olay mesajını yazar/seslendirir. GSI isteğini veya radar thread'ini BLOKLAMAZ."""
        text = strip_name_prefix(text or "").strip()
        if not text:
            return
        self.last_comment_time = time.time()
        # TEK KANAL: info -> yazı, tepki/espri -> ses. Aynı cümle hem yazılıp hem söylenmez
        # ("both" modu config.output_mode ile geri açılabilir).
        do_type, do_speak = self.bot.deliver_mode("info" if type_chat else "talk")
        if load_config().get("output_mode", "smart") == "both":
            do_type, do_speak = type_chat and self.bot.text_enabled, speak and self.bot.voice_enabled
        elif type_chat and not speak and not self.bot.text_enabled:
            do_speak = False  # yalnız-yazı info (ör. ölüm infosu) yazı kapalıysa susar
        if do_type:
            self.bot.type_in_game_chat(text, team_only=True)
        used_voice = ""
        if do_speak and not self.bot.audio.is_speaking:
            try:
                await self.bot.audio.speak_text(text)
                used_voice = getattr(self.bot.audio, "last_used_voice", "") or ""
            except Exception as e:
                print(f"[!] Seslendirme hatası: {e}")
        voice_param = f"&voice={urllib.parse.quote(used_voice)}" if used_voice else ""
        self.bot.append_history({
            "user": f"[Canlı Takip: {label}]",
            "bot": text,
            "time": time.strftime("%H:%M:%S"),
            "audio_url": f"/api/tts?text={urllib.parse.quote(text)}{voice_param}",
        })

    def get_enemy_callout(self, lang: str = "tr", allow_guess: bool = False) -> str:
        """Düşman konumu: önce canlı radar (kırmızı nokta), sonra GSI.

        UYDURMA YOK: radar/GSI bilgisi yoksa "" döner. allow_guess=True ise (ping/tekerlek)
        oyuncunun baktığı yöne ışın atılır — ping zaten baktığın yeri işaretler.
        """
        now = time.time()
        map_name = self.last_gsi_state.get("map", "")
        pos_str = self.my_last_position or self.last_gsi_state.get("position", "")

        # 1. Canlı radar (radar thread'inin son sonucu; burada ekran yakalanmaz)
        if self.radar_enemies and now - self.last_radar_enemy_time < 1.5:
            return self._format_enemy_list(self.radar_enemies, lang)
        # 2. Yakın zamanda radarda görülen
        if self.last_radar_enemy_loc and now - self.last_radar_enemy_time < 4.0:
            return self.last_radar_enemy_loc
        # 3. GSI (yalnızca izleyici/GOTV modunda düşman pozisyonu gelir)
        if self.last_gsi_enemy_loc and now - self.last_gsi_enemy_time < 5.0:
            return cs2_util.get_localized_callout(self.last_gsi_enemy_loc, lang=lang)
        # 4. Ping: bakış yönü
        if allow_guess and pos_str and self.my_forward:
            projected = cs2_util.project_forward_callout(
                map_name=map_name, pos_str=pos_str, forward_str=self.my_forward,
                current_callout=self.my_last_loc, lang=lang,
            )
            if projected:
                return cs2_util.get_localized_callout(projected, lang=lang)
        return ""

    # =========================================================================
    # 2. OYUN İÇİ METİN SOHBETİ (console.log) İZLEYİCİ
    # =========================================================================
    def _chat_log_loop(self):
        """CS2 console.log dosyasını takip ederek oyun içi yazılı sohbet mesajlarını yakalar."""
        log_file = None
        while not self._stop_event.is_set():
            if not log_file or not log_file.exists():
                log_file = find_cs2_console_log()
                if not log_file:
                    time.sleep(3.0)
                    continue

            try:
                with open(log_file, "r", encoding="utf-8", errors="ignore") as f:
                    f.seek(0, 2)  # Dosya sonuna git
                    while not self._stop_event.is_set():
                        try:
                            if os.path.getsize(log_file) < f.tell():
                                f.seek(0, 0)
                        except Exception:
                            pass
                        line = f.readline()
                        if not line:
                            time.sleep(0.35)
                            continue
                        line = line.strip()
                        if line:
                            self._handle_chat_log_line(line)
            except Exception:
                time.sleep(2.0)

    def _handle_chat_log_line(self, line: str):
        """Konsol satırından gerçek oyuncu sohbetini ayıklar (CS2 Source 2 uyumlu)."""
        clean_line = re.sub(r'[\x00-\x1f\u200b-\u200f\u202a-\u202e]', '', line).strip()
        if not clean_line:
            return

        # Hizli filtre: Gercek sohbet kanali icermeyen hicbir satiri isleme
        chat_markers = (
            "[ALL]", "[TEAM]", "[CT]", "[T]", "[HERKES]",
            "(TEAM)", "(Terrorist)", "(Counter-Terrorist)",
            "[all]", "[team]", "[ct]", "[t]", "[herkes]",
        )
        if not any(m in clean_line for m in chat_markers):
            return

        # 1. Engine/Sistem mesajlarını doğrudan ele
        engine_blacklist = [
            "[clients]", "[client]", "[rendersystem]", "[inputservice]", "[inputsystem]",
            "[worldrenderer]", "[steamnetsockets]", "[vprof]", "[prediction]", "[developer]",
            "[host]", "[resourcesystem]", "[engine]", "[soundsystem]", "[netcon]",
            "execing ai_team.cfg", "execing ai_say.cfg", "prop_physics", "can't set position", "vproflite",
            "determined driver", "swap chain", "telling steam not to update"
        ]
        line_lower = clean_line.lower()
        if any(ign in line_lower for ign in engine_blacklist):
            return

        # 2. Timestamp önekini kaldır ("10/19 22:15:07 ")
        clean_line = re.sub(r'^\d{2}/\d{2}\s+\d{2}:\d{2}:\d{2}\s+', '', clean_line).strip()

        # 3. CS2 sohbet formatını ara (MUTLAKA bir sohbet kanalı içermelidir)
        m = re.match(
            r"^(?:(?:\*DEAD\*|\*SPEC\*|\[DEAD\]|\[SPEC\]|\*ÖLÜ\*|\[ÖLÜ\])\s*)?"
            r"(\[ALL\]|\[HERKES\]|\[TEAM\]|\[CT\]|\[T\]|\(TEAM\)|\(Terrorist\)|\(Counter-Terrorist\))\s+"
            r"(.+)$",
            clean_line,
            re.IGNORECASE
        )
        if not m:
            return

        raw_channel = (m.group(1) or "").upper()
        is_enemy_or_all = raw_channel in ("[ALL]", "[HERKES]")
        if is_enemy_or_all and not load_config().get("enemy_banter_enabled", True):
            return  # karşı takım / all chat ile dalaşma kapalı

        chat_body = m.group(2).strip()
        if ":" not in chat_body:
            return

        raw_sender, msg = chat_body.split(":", 1)
        # Sender temizliği: Dead etiketlerini, @ / ﹫ lokasyon ekini ve görünmez Unicode (LRM \u200e vb.) işaretleri temizle
        clean_raw = re.sub(r'[\u2000-\u206f\ufeff\ufffd\?]', '', raw_sender)
        clean_raw = re.sub(r'\[.*?\]|\(.*?\)|\*.*?\*', '', clean_raw)
        parts_at = re.split(r'[@\ufe6b\uff20]', clean_raw, maxsplit=1)
        clean_sender = parts_at[0].strip()
        sender_callout = parts_at[1].strip() if len(parts_at) > 1 else ""
        msg = msg.strip()

        if not clean_sender or not msg or len(msg) < 2:
            return

        # 4. Kendi adımızdan veya botun kendi yazdığı mesajlardan gelen satırları kesinlikle atla
        my_name = (self.my_name or self.last_gsi_state.get("player_name") or "Alucard").strip()
        my_name_lower = re.sub(r'[\u2000-\u206f\ufeff]', '', my_name).lower().strip()
        sender_lower = clean_sender.lower().strip()

        known_self = getattr(self, "_known_my_names", {"alucard"})
        if my_name_lower:
            known_self.add(my_name_lower)
        self._known_my_names = known_self

        if any(k and (k in sender_lower or sender_lower in k) for k in known_self):
            # CS2 konsolunda kendi takım mesajımızın yanında ﹫<Bölge> varsa canlı konum olarak kaydet!
            if sender_callout:
                self.my_last_loc = sender_callout
                self.last_gsi_state["loc"] = sender_callout
            return

        recent_typed = getattr(self.bot, "_recent_typed_messages", set())
        from cs2_util import clean_for_cfg
        msg_ascii = clean_for_cfg(msg).lower().strip()
        if msg.lower().strip() in recent_typed or msg_ascii in recent_typed:
            return

        # Botun kendi mesajlarını yankı yapmasını önle
        if msg.lower().startswith(f"{my_name_lower} (") or msg.lower().startswith(f"{my_name_lower}:"):
            return

        if any(ign in sender_lower for ign in ["server", "host", "connected", "console", "cvar", "executing", "binding", "unknown"]):
            return

        now = time.time()
        # Sohbet yanıtları arası soğuma moda göre (DM hızlı, rekabetçi daha seyrek).
        # Bize laf atan biri soğumanın yarısını bekler — lafı cevapsız bırakmayız.
        cd = float(cs2_context.mode_profile(self.game_mode)["chat_cooldown"])
        if is_flame(msg, (load_config().get("ai_language") or "tr").lower()):
            cd *= 0.5
        if now - self._last_chat_time < cd:
            return
        self._last_chat_time = now

        print(f"[Oyun İçi Chat Algılandı {'(All Chat)' if is_enemy_or_all else '(Takım)'}] {clean_sender}: {msg}")
        if self.loop:
            asyncio.run_coroutine_threadsafe(self._process_chat_message(clean_sender, msg, is_enemy_or_all=is_enemy_or_all), self.loop)

    async def _process_chat_message(self, sender: str, msg: str, is_enemy_or_all: bool = False):
        if self._busy:
            return
        config = load_config()
        lang = config.get("ai_language", "tr").lower()
        
        lower = msg.lower()
        quick_reply = ""
        my_name = self.my_name or (self.last_gsi_state.get("player_name") or "Alucard").strip()
        if not my_name or my_name.lower() in ("ben", "player", ""):
            my_name = "Alucard"
        loc = cs2_util.get_localized_callout(self.my_last_loc or "Mid", lang=lang)

        if lang == "tr":
            if has_word(lower, ["drop", "silah at", "para yok", "silah ver", "bana al"]):
                quick_reply = f"{sender} tabanca bıraktım kanka, idare et."
            elif has_word(lower, ["rush a", "a rush", "a push", "a git"]):
                quick_reply = f"Tamamdır {sender}, A'ya akıyoruz flashlayıp girin."
            elif has_word(lower, ["rush b", "b rush", "b push", "b git"]):
                quick_reply = f"Tamamdır {sender}, B'ye koşuyoruz durmayın!"
            elif has_word(lower, ["a gel", "a gelin", "a da adam"]):
                quick_reply = f"Geliyorum {sender}, A açısını tutun düşmeyin!"
            elif has_word(lower, ["b gel", "b gelin", "b de adam"]):
                quick_reply = f"Geliyorum {sender}, dayan B'ye dönüyorum!"
            elif has_word(lower, ["bomba", "c4", "nereye kurdu", "plant"]):
                b_loc = cs2_util.get_localized_callout(self.last_gsi_state.get("bomb_loc") or loc, lang=lang)
                quick_reply = f"{sender} bomba {b_loc} tarafında, birlikte oynayın!"
            elif has_word(lower, ["nerede", "nerde", "info", "nerdeler", "ses var mı"]):
                quick_reply = f"{sender} ben {loc} tutuyorum, benim taraf temiz."
            elif has_word(lower, ["helal", "adamsın", "güzel vuruş", "eline sağlık", "krall"]):
                quick_reply = f"Eyvallah {sender}, böyle devam ediyoruz!"
            elif has_word(lower, ["save", "eco", "alma", "silah sakla"]):
                quick_reply = f"Aynen {sender}, silahları saklayalım sonraki ele odaklanın."
            elif has_word(lower, ["nt", "sağlık olsun", "canın sağolsun"]):
                quick_reply = f"Sağlık olsun {sender}, toparlarız sıkıntı yok."
            elif has_word(lower, ["sa", "selam", "merhaba"]):
                quick_reply = f"Aleykümselam {sender}, hoş geldin."
            elif has_word(lower, ["pus", "bekle", "çıkma", "peekleme"]):
                quick_reply = f"Tamamdır {sender}, {loc} açısını tuttum beklemedeyim."
            elif has_word(lower, ["ez", "kolay", "noob", "bot", "çöp"]):
                quick_reply = f"Oyun daha bitmedi {sender}, scoreboard'a bakıp konuşalım."
        elif lang == "ru":
            if has_word(lower, ["drop", "дроп", "дай оружие", "скинь"]):
                quick_reply = f"{sender} скинул пистолет, играй аккуратно."
            elif has_word(lower, ["rush a", "раш а"]):
                quick_reply = f"Принял {sender}, рашим А с флешками!"
            elif has_word(lower, ["rush b", "раш б"]):
                quick_reply = f"Погнали {sender}, выходим на Б!"
            elif has_word(lower, ["где", "инфо", "шаги"]):
                quick_reply = f"{sender} держу {loc}, у меня чисто."
            elif has_word(lower, ["хорош", "красава", "красиво"]):
                quick_reply = f"Спасибо {sender}, продолжаем раунд!"
        else:
            if has_word(lower, ["drop", "buy me", "need gun", "drop me", "buy"]):
                quick_reply = f"Dropped a pistol {sender}, make it count."
            elif has_word(lower, ["rush a", "push a"]):
                quick_reply = f"Copy that {sender}, rushing A with utility!"
            elif has_word(lower, ["rush b", "push b"]):
                quick_reply = f"On it {sender}, rushing B together!"
            elif has_word(lower, ["where", "info", "callout", "steps", "footsteps"]):
                quick_reply = f"{sender} holding {loc}, my side is clear."
            elif has_word(lower, ["nice", "wp", "good job", "clean"]):
                quick_reply = f"Thanks {sender}, let's keep winning."
            elif has_word(lower, ["save", "eco"]):
                quick_reply = f"Agreed {sender}, saving weapons for next round."
            elif has_word(lower, ["nt", "unlucky"]):
                quick_reply = f"Unlucky {sender}, we got the next one."

        # Gönderen gerçekten rakip mi? (allplayers varsa takım bilgisinden; yoksa all chat = rakip say)
        sender_is_enemy = is_enemy_or_all
        for p in self.last_allplayers.values():
            if (p.get("name") or "").strip().lower() == sender.strip().lower() and p.get("team"):
                sender_is_enemy = bool(self.my_team) and p.get("team") != self.my_team
                break

        flame = is_flame(msg, lang)
        if is_enemy_or_all and not flame:
            # All chat nezaket kalıpları
            if has_word(lower, ["glhf", "gl hf", "gl", "hf"]):
                quick_reply = {"en": "gl hf, may the better aim win.", "ru": "gl hf, пусть победит лучший."}.get(lang, "gl hf, iyi olan kazansın.")
            elif has_word(lower, ["gg", "ggwp", "gg wp", "wp"]):
                quick_reply = {"en": "gg wp.", "ru": "gg wp."}.get(lang, "gg wp, eyvallah.")
        if flame:
            quick_reply = ""  # laf atana kalıp cevap değil, bağlamlı dalaşma

        if quick_reply:
            reply = quick_reply
        elif not self.rivals.allow_reply(sender):
            return  # aynı kişiyle dakikada 4'ten fazla atışma yok (bot-bot döngüsü önlenir)
        else:
            ctx = self._ctx_for(sender, lang)
            history = self.rivals.lines(sender)
            spice = config.get("banter_spice", "normal")
            if not sender_is_enemy and spice == "spicy":
                spice = "normal"  # takım arkadaşına karşı bir kademe yumuşak
            if is_enemy_or_all or flame:
                system, user = cs2_context.build_banter_prompt(lang, sender, msg, ctx, history, sender_is_enemy, spice)
                raw_reply = await self.bot.brain._complete(system, user, max_tokens=50, use_history=False)
            else:
                if lang == "en":
                    prompt = (
                        f"In CS2 ({cs2_context.map_display(ctx['map'])}), teammate '{sender}' typed in team chat: '{msg}'. "
                        f"Respond like a real CS2 teammate in strictly 3-6 words, punchy, 1 sentence in English."
                    )
                elif lang == "ru":
                    prompt = f"В CS2 тиммейт '{sender}' написал в командный чат: '{msg}'. Ответь кратко в 3-6 слов на русском."
                else:
                    prompt = (
                        f"CS2 ({cs2_context.map_display(ctx['map'])}) oyununda takım arkadaşın '{sender}' takım sohbetine şunu yazdı: '{msg}'. "
                        f"Ona en fazla 3-6 kelimelik kısa, net ve doğal tek bir gamer cümlesiyle cevap ver."
                    )
                raw_reply = await self.bot.brain.generate_response(prompt)
            reply = (raw_reply or "").strip().strip('"')
            if not reply and (is_enemy_or_all or flame):
                reply = cs2_context.offline_comeback(lang, sender, ctx)
            self.rivals.add_line(sender, sender, msg)
            if reply:
                self.rivals.add_line(sender, "me", reply)

        reply = strip_name_prefix(reply)
        if reply:
            if is_enemy_or_all:
                # KARŞI TAKIM / ALL CHAT: Sadece yazılı mesajla All Chat'e gönder (say), ASLA seslendirme yapma / mikrofona basma!
                item = {
                    "user": f"[{sender} (All Chat)]: {msg}",
                    "bot": f"[All Chat]: {reply}",
                    "time": time.strftime("%H:%M:%S"),
                    "audio_url": "",
                }
                self.bot.append_history(item)
                if self.bot.text_enabled:
                    self.bot.type_in_game_chat(reply, team_only=False)
            else:
                # TAKIM İÇİ CHAT: Hem takıma say_team yaz hem de sanal mikrofondan seslendir
                item = {
                    "user": f"[{sender} (Takım)]: {msg}",
                    "bot": reply,
                    "time": time.strftime("%H:%M:%S"),
                    "audio_url": f"/api/tts?text={urllib.parse.quote(reply)}",
                }
                self.bot.append_history(item)
                # Takım yazıyla sordu -> tek kanal: yazıyla cevap (yazı kapalıysa sesli)
                do_type, do_speak = self.bot.deliver_mode("info")
                if do_type:
                    self.bot.type_in_game_chat(reply, team_only=True)
                if do_speak and not self.bot.audio.is_speaking:
                    await self.bot.audio.speak_text(reply)
                else:
                    self.bot.audio.set_state("idle")

    async def _notify_state(self, state: str):
        self.bot.audio.set_state(state)

    async def _process_auto_speech(self, audio_data: np.ndarray, sample_rate: int):
        """Otomatik algılanan konuşmayı metne çevirir ve niyet analiziyle yanıtlar."""
        if self._busy or self.bot.audio.is_speaking:
            return
        if getattr(self.bot, "_job_lock", None) is not None and self.bot._job_lock.locked():
            return
        self._busy = True
        self.bot.audio.set_state("thinking")

        try:
            wav_buf = io.BytesIO()
            sf.write(wav_buf, audio_data, sample_rate, format="WAV", subtype="PCM_16")
            text = await asyncio.to_thread(self.bot.audio.transcribe_wav_bytes, wav_buf.getvalue())

            if not text or len(text.strip()) < 2:
                self.bot.audio.set_state("idle")
                return

            print(f"[Canlı Takip] Duyulan Söz: '{text}'")
            self.bot.last_heard_text = text
            config = load_config()
            lang = config.get("ai_language", "tr").lower()
            reply = await self._analyze_intent_and_reply(text, lang)

            item = {
                "user": text,
                "bot": reply,
                "time": time.strftime("%H:%M:%S"),
                "audio_url": f"/api/tts?text={urllib.parse.quote(reply)}" if reply else None,
            }
            self.bot.append_history(item)

            reply = strip_name_prefix(reply)
            if reply:
                if self.bot.text_enabled:
                    self.bot.type_in_game_chat(reply)
                if self.bot.voice_enabled:
                    await self.bot.audio.speak_text(reply)
                else:
                    self.bot.audio.set_state("idle")
        except Exception as e:
            print(f"[Canlı Takip] Beklenmedik ses işleme hatası: {e}")
            self.bot.audio.set_state("idle")
        finally:
            self._busy = False

    async def _analyze_intent_and_reply(self, text: str, lang: str) -> str:
        """Kullanıcının veya takım arkadaşının sözündeki niyeti anlayıp 5-8 kelimelik yanıt verir."""
        try:
            from game_profiles import get_profile, is_tactical_fps
            if not is_tactical_fps(get_profile()):
                return await self.bot.brain.generate_response(text)
        except Exception:
            pass
        lower = text.lower()
        
        my_name = self.my_name or (self.last_gsi_state.get("player_name") or "Alucard").strip()
        if not my_name or my_name.lower() in ("ben", "player", ""):
            my_name = "Alucard"
        loc = cs2_util.get_localized_callout(self.my_last_loc or "Mid", lang=lang)
        bomb_loc = cs2_util.get_localized_callout(self.last_gsi_state.get("bomb_loc") or loc, lang=lang)

        # 1. Hızlı Türkçe Niyetler (Ultra kısa, 5-8 kelime, gerçek konumlu)
        if lang == "tr":
            if has_word(lower, ["drop", "silah at", "para yok", "silah ver", "bana al"]):
                return f"Tabanca attım kanka, idare et."
            elif has_word(lower, ["bomba nerede", "bomba nerde", "c4 nerde", "c4 nerede"]):
                return f"Bomba {bomb_loc} tarafında beyler, dikkat!"
            elif has_word(lower, ["nerede", "nerdeler", "nerde", "info ver", "ses var mı"]):
                return f"{loc} tarafını tutuyorum beyler, gözüm açık."
            elif has_word(lower, ["helal", "adamsın", "güzel vuruş", "eline sağlık", "krall"]):
                return f"Eyvallah kral, devam ediyoruz!"
            elif has_word(lower, ["kolsuz", "bot", "oynama", "çöp", "noob"]):
                return f"Sıkıntı yok kanka, oyuna odaklanalım."
            elif has_word(lower, ["oy oy", "eyvah", "off", "ulan", "hay aksi"]):
                return f"Sıkıntı yok kanka, toparlarız devam et."
        elif lang == "ru":
            # 2. Hızlı Rusça Niyetler
            if has_word(lower, ["drop", "дроп", "дай оружие", "денег нет", "купи"]):
                return f"Дропнул пистолет бро, держи."
            elif has_word(lower, ["где бомба", "где пачка"]):
                return f"Бомба на {bomb_loc}, пацаны!"
            elif has_word(lower, ["где", "инфа", "инфу", "шаги", "откуда"]):
                return f"Держу {loc}, чекайте углы пацаны."
            elif has_word(lower, ["красава", "хорош", "молодец", "гг"]):
                return f"Спасибо бро, тащим дальше!"
            elif has_word(lower, ["бот", "нуб", "рак", "удаляй"]):
                return f"На свой счёт посмотри, чемпион."
        else:
            # 3. Hızlı İngilizce Niyetler
            if has_word(lower, ["drop", "buy me", "need a gun", "no money", "drop me", "buy"]):
                return f"Dropped a pistol, make it count."
            elif has_word(lower, ["where is bomb", "bomb where"]):
                return f"Bomb is at {bomb_loc} team!"
            elif has_word(lower, ["where", "info", "callout", "steps", "footsteps"]):
                return f"Holding {loc} right now, watch crosshairs."
            elif has_word(lower, ["nice", "wp", "good job", "clutch", "clean"]):
                return f"Thanks team, let's keep winning."
            elif has_word(lower, ["bot", "trash", "noob", "uninstall"]):
                return f"Check scoreboard before talking champ."

        # Özel kelime yoksa AI'den ultra kısa yanıt al
        raw_r = await self.bot.brain.generate_response(text)
        if raw_r:
            if not raw_r.startswith(f"{my_name} (") and not (":" in raw_r[:30] and "(" in raw_r[:15]):
                return f"{raw_r}"
            return raw_r
        return ""

    # =========================================================================
    # 3. CS2 GSI CANLI OYUN & TAKIM DURUMU (SPECTATOR DÜZELTMELİ)
    # =========================================================================
    async def process_gsi_payload(self, data: Dict[str, Any]):
        """CS2 oyun motorundan gelen verileri işler; izleyici karmaşasını önler ve takımı analiz eder."""
        try:
            from game_profiles import get_profile
            if not get_profile().supports_gsi:
                return
        except Exception:
            return

        provider = data.get("provider", {})
        my_steamid = str(provider.get("steamid", "")).strip()
        allplayers = data.get("allplayers", {})
        player_obj = data.get("player", {})
        player_steamid = str(player_obj.get("steamid", "")).strip()
        round_info = data.get("round", {})
        map_info = data.get("map", {})
        map_name = map_info.get("name", self.last_gsi_state.get("map", ""))

        now = time.time()
        config = load_config()
        lang = config.get("ai_language", "tr").lower()

        # 1. KULLANICININ STEAM ID'SİNİ BUL VE KİLİTLE (provider.steamid her zaman yerel oyuncudur!)
        if my_steamid:
            self.my_steamid = my_steamid

        p_obj_hp = player_obj.get("state", {}).get("health", 0)
        p_obj_spectarget = player_obj.get("spectarget")
        p_obj_team = player_obj.get("team", "")
        p_obj_name = player_obj.get("name", "")

        # player_obj yalnızca steamid'si provider.steamid ile eşleştiğinde bizim kendi karakterimizdir!
        is_local_player = (not self.my_steamid) or (not player_steamid) or (player_steamid == self.my_steamid)

        if is_local_player and p_obj_hp > 0 and not p_obj_spectarget:
            if not self.my_steamid and player_steamid:
                self.my_steamid = player_steamid
            if p_obj_name and p_obj_name.lower() not in ("ben", "player", ""):
                self.my_name = p_obj_name
                known_self = getattr(self, "_known_my_names", {"alucard"})
                known_self.add(p_obj_name.lower().strip())
                self._known_my_names = known_self
            if p_obj_team:
                self.my_team = p_obj_team

        # Eğer self.my_steamid allplayers'da varsa oradan da doğrula
        my_info = {}
        if self.my_steamid and self.my_steamid in allplayers:
            my_info = allplayers[self.my_steamid]
            if my_info.get("name"):
                self.my_name = my_info.get("name")
            if my_info.get("team"):
                self.my_team = my_info.get("team")
        elif not self.my_steamid:
            # Fallback: allplayers içinde 'alucard' ara
            for sid, p in allplayers.items():
                if "alucard" in p.get("name", "").lower():
                    self.my_steamid = str(sid).strip()
                    self.my_name = p.get("name")
                    self.my_team = p.get("team", "")
                    my_info = p
                    break

        # Kullanıcının anlık verilerini hesapla (İzleyiciyken izlenen kişinin istatistiklerini ASLA kendi verimiz sanma!)
        if my_info:
            my_state = my_info.get("state", {})
            my_match_stats = my_info.get("match_stats", {})
            current_health = my_state.get("health", 0)
            current_kills = my_match_stats.get("kills", 0)
            current_deaths = my_match_stats.get("deaths", 0)
            current_flashed = my_state.get("flashed", 0)
            current_burning = my_state.get("burning", 0)
            my_money = my_state.get("money", 0)
            my_equip = my_state.get("equip_value", 0)
            round_kills = my_state.get("round_kills", 0)
            round_killhs = my_state.get("round_killhs", 0)
            player_pos = my_info.get("position") or (player_obj.get("position") if is_local_player else "") or ""
        elif is_local_player and not p_obj_spectarget and p_obj_hp > 0:
            my_state = player_obj.get("state", {})
            my_match_stats = player_obj.get("match_stats", {})
            current_health = my_state.get("health", 100)
            current_kills = my_match_stats.get("kills", 0)
            current_deaths = my_match_stats.get("deaths", 0)
            current_flashed = my_state.get("flashed", 0)
            current_burning = my_state.get("burning", 0)
            my_money = my_state.get("money", 0)
            my_equip = my_state.get("equip_value", 0)
            round_kills = my_state.get("round_kills", 0)
            round_killhs = my_state.get("round_killhs", 0)
            player_pos = player_obj.get("position") or ""
        else:
            # Öldük ve takım arkadaşını izliyoruz (current_health = 0 olarak kilitlenir)
            current_health = 0
            current_kills = self.last_gsi_state.get("kills", 0)
            current_deaths = self.last_gsi_state.get("deaths", 0)
            current_flashed = 0
            current_burning = 0
            my_money = self.last_gsi_state.get("money", 0)
            my_equip = 0
            round_kills = self._last_round_kills
            round_killhs = self._last_round_killhs
            player_pos = self.my_last_position or self.last_gsi_state.get("position", "")

        my_name = self.my_name or "Alucard"
        my_team = self.my_team or player_obj.get("team", "")

        # Oyun modu ve skor (info/dalaşma buna göre değişir)
        if map_info.get("mode"):
            self.game_mode = cs2_context.normalize_mode(map_info.get("mode", ""))
        mprof = cs2_context.mode_profile(self.game_mode)
        try:
            ct_s = int((map_info.get("team_ct") or {}).get("score"))
            t_s = int((map_info.get("team_t") or {}).get("score"))
            is_t_side = "T" in my_team.upper() and "C" not in my_team.upper()
            if my_team:
                self.score_us, self.score_them = (t_s, ct_s) if is_t_side else (ct_s, t_s)
        except (TypeError, ValueError):
            pass

        # Kullanıcının anlık konumunu, baktığı yönü (forward) ve callout bölgesini daima hafızaya kaydet
        p_forward = my_info.get("forward") or (player_obj.get("forward") if is_local_player else "") or ""
        if p_forward:
            self.my_forward = p_forward

        if player_pos:
            self._note_own_movement(player_pos)
            self.my_last_position = player_pos
            loc_resolved = cs2_util.resolve_cs2_callout(map_name, player_pos, lang=lang)
            if loc_resolved:
                self.my_last_loc = loc_resolved
        elif self.my_last_position and not player_pos:
            player_pos = self.my_last_position

        # 2. TAKIM VE DÜŞMANLARI AYIR (KENDİMİZİ ASLA DÜŞMAN VEYA TAKIM LİSTESİNE KATMA)
        teammates = []
        alive_teammates = []
        enemies = []
        alive_enemies = []
        total_team_money = 0

        for sid, p_data in allplayers.items():
            sid_str = str(sid).strip()
            p_name = p_data.get("name", "").strip()
            p_team = p_data.get("team", "").strip()
            p_hp = p_data.get("state", {}).get("health", 0)
            p_k = p_data.get("match_stats", {}).get("kills", 0)
            p_d = p_data.get("match_stats", {}).get("deaths", 0)
            p_m = p_data.get("state", {}).get("money", 0)

            # KENDİMİZ Mİ? (Kesinlikle hariç tutulur)
            if (self.my_steamid and sid_str == self.my_steamid) or (my_name and p_name.lower() == my_name.lower()):
                continue

            # TAKIM ARKADAŞI MI? (Aynı takım)
            if my_team and p_team == my_team:
                teammates.append({
                    "steamid": sid_str,
                    "name": p_name,
                    "hp": p_hp,
                    "kills": p_k,
                    "deaths": p_d,
                    "money": p_m,
                })
                if p_hp > 0:
                    alive_teammates.append(p_name)
                total_team_money += p_m

            # DÜŞMAN MI? (Karşı takım - CT vs T)
            elif my_team and p_team and p_team != my_team:
                p_pos = p_data.get("position", "")
                enemies.append({
                    "steamid": sid_str,
                    "name": p_name,
                    "hp": p_hp,
                    "kills": p_k,
                    "deaths": p_d,
                    "position": p_pos,
                })
                if p_hp > 0:
                    alive_enemies.append(p_name)
                    if p_pos:
                        e_callout = cs2_util.resolve_cs2_callout(map_name, p_pos, lang=lang)
                        if e_callout:
                            self.last_gsi_enemy_loc = e_callout
                            self.last_gsi_enemy_time = now

        # 3. İZLENEN KİŞİYİ AYIKLA (YALNIZCA TAKIM ARKADAŞI İZLENDİĞİNDE)
        is_spectating = False
        spectated_name = ""
        spectated_steamid = ""
        spectated_kills = 0

        if current_health == 0 or (player_steamid and player_steamid != self.my_steamid):
            spec_name = player_obj.get("name", "")
            spec_sid = player_steamid
            # Kendimizi izlemiyorsak ve bu kişi bir TAKIM ARKADAŞIYSA:
            if spec_sid != self.my_steamid and spec_name.lower() != my_name.lower():
                is_teammate = any(t["steamid"] == spec_sid or t["name"].lower() == spec_name.lower() for t in teammates)
                if is_teammate or (player_obj.get("team") == my_team):
                    is_spectating = True
                    spectated_name = spec_name
                    spectated_steamid = spec_sid
                    spectated_kills = player_obj.get("match_stats", {}).get("kills", 0)

        bomb_obj = data.get("bomb", {})
        bomb_state = bomb_obj.get("state") or round_info.get("bomb", "")
        bomb_pos = bomb_obj.get("position", "")
        bomb_loc = (
            cs2_util.resolve_bomb_site(map_name, bomb_pos, lang=lang)
            or cs2_util.resolve_cs2_callout(map_name, bomb_pos, lang=lang)
            or cs2_util.get_localized_callout(self.last_gsi_state.get("bomb_loc", ""), lang=lang)
            or cs2_util.get_localized_callout(self.my_last_loc, lang=lang)
            or cs2_util.get_localized_callout("A Site", lang=lang)
        )
        round_phase = round_info.get("phase", "")
        win_team = round_info.get("win_team", "")
        map_name = map_info.get("name", "")
        round_num = map_info.get("round", self.last_gsi_state.get("round", 0))

        snapshot = {
            "health": current_health,
            "kills": current_kills,
            "deaths": current_deaths,
            "money": my_money,
            "bomb": bomb_state,
            "bomb_loc": bomb_loc,
            "phase": round_phase,
            "team": my_team,
            "round": round_num,
            "map": map_name,
            "player_name": my_name,
            "spectating": spectated_name,
            "alive_teammates": alive_teammates,
            "alive_enemies_count": len(alive_enemies),
            "position": player_pos,
            "loc": self.my_last_loc,
        }

        # 4. MAÇ BAŞLANGICI OTOMATİK SELAM
        if map_name and map_name not in self._greeted_maps:
            self._greeted_maps.add(map_name)
            self.rivals.reset()  # yeni maç: eski dalaşma hafızası silinir
        if map_name and map_name not in getattr(self, "_greet_done", set()) and mprof.get("greet", True):
            self._greet_done = getattr(self, "_greet_done", set()) | {map_name}
            greeting = (
                f"Selam beyler, mikrofon açık iyi oyunlar herkese!" if lang == "tr"
                else (f"Всем привет пацаны, микрофон работает, тащим игру!" if lang == "ru"
                else f"What's up team, mic is active, let's win this!")
            )
            if self.bot.auto_mode and not self.bot.audio.is_speaking:
                self.last_comment_time = now
                # Arka planda: GSI isteği konuşma bitene kadar bekletilmez (eskiden çift olay üretiyordu)
                asyncio.create_task(self._emit(greeting, "Maç Başlangıcı", type_chat=True, speak=True))

        # 5. VICTIM TESPİTİ (Kullanıcı kill aldığında ölen DÜŞMANIN ismini yakala - Takım arkadaşları asla seçilmez)
        victim_name = ""
        last_k = self.last_gsi_state.get("kills", 0)
        if current_health > 0 and current_kills > last_k:
            for en in enemies:
                sid = en["steamid"]
                old_p = self.last_allplayers.get(sid, {})
                old_hp = old_p.get("state", {}).get("health", 100)
                new_hp = en["hp"]
                old_d = old_p.get("match_stats", {}).get("deaths", 0)
                new_d = en["deaths"]
                if (old_hp > 0 and new_hp == 0) or (new_d > old_d):
                    victim_name = en["name"]
                    break
            self.rivals.note_kill(victim_name)

        # 5.5 KATİL TESPİTİ (bizi kim vurdu, kaç HP'si kaldı, hangi silahla) — allplayers varsa
        killer_info: Dict[str, Any] = {}
        if self._gsi_ready and current_health == 0 and self.last_gsi_state.get("health", 0) > 0:
            for en in enemies:
                old_p = self.last_allplayers.get(en["steamid"], {})
                if en["kills"] > old_p.get("match_stats", {}).get("kills", en["kills"]):
                    killer_info = {
                        "name": en["name"],
                        "hp": en["hp"],
                        "weapon": self._active_weapon(allplayers.get(en["steamid"], {})),
                        "loc": cs2_util.resolve_cs2_callout(map_name, en.get("position", ""), lang=lang) if en.get("position") else "",
                    }
                    break
            if killer_info:
                self._last_killer = killer_info["name"]
                self.rivals.note_death(killer_info["name"])

        # İlk paket sadece taban durum — maça ortada girince sahte kill tetikleme
        if not self._gsi_ready:
            self.last_gsi_state.update(snapshot)
            if spectated_steamid:
                self.last_spectated_kills[spectated_steamid] = spectated_kills
                self.last_spectated_hp[spectated_steamid] = player_obj.get("state", {}).get("health", 100)
            self.last_allplayers = {sid: dict(p) for sid, p in allplayers.items()}
            self._gsi_ready = True
            self.bot._broadcast({
                "type": "gsi_update",
                "telemetry": {
                    "health": current_health,
                    "kills": current_kills,
                    "deaths": current_deaths,
                    "money": my_money,
                    "bomb": bomb_state,
                    "bomb_loc": bomb_loc,
                    "loc": self.my_last_loc or "—",
                    "team": my_team,
                    "round": round_num,
                    "map": map_name,
                    "event": "CONNECTED",
                    "spectating": spectated_name,
                },
            })
            return

        last_h = self.last_gsi_state["health"]
        last_b = self.last_gsi_state["bomb"]
        last_phase = self.last_gsi_state.get("phase", "")

        event_text = ""
        action_type = ""
        cooled = now - self.last_comment_time > self.event_cooldown
        # "minimal" modda gereksiz kişisel durum olayları hiç tetiklenmez (sonraki önemli olayları da bloklamaz)
        quiet = (config.get("info_noise") or "minimal").lower() == "minimal"

        round_num = round_info.get("round", map_info.get("round", self.last_gsi_state.get("round", 0)))
        last_round_num = self.last_gsi_state.get("round", 0)
        if round_num != last_round_num:
            self._first_blood_announced = False
            self._last_advantage_announced = False
            self._last_disadvantage_announced = False
            self._last_clutch_round = -1
            self._round_start_announced_round = -1
            self._last_round_kills = 0
            self._last_round_killhs = 0
            self._round_taunts = 0
            self._bomb_plant_time = 0.0
            self._bomb_timer_called = set()

        # Freezetime başlangıcında avantaj duyurularını sıfırla
        if round_phase == "freezetime":
            self._last_advantage_announced = False
            self._last_disadvantage_announced = False
            self._first_blood_announced = False
            self._last_round_kills = 0
            self._last_round_killhs = 0

        # OLAY 0.5: İLK KAN (FIRST BLOOD - Elin ilk skoru)
        if round_phase == "live" and not self._first_blood_announced and cooled and mprof["clutch"]:
            for sid, p in allplayers.items():
                prev_p = self.last_allplayers.get(sid, {})
                prev_hp = prev_p.get("state", {}).get("health", 100)
                cur_hp = p.get("state", {}).get("health", 0)
                if prev_hp > 0 and cur_hp == 0:
                    p_team = (p.get("team") or "").upper()
                    p_pos = p.get("position", "")
                    fb_loc = cs2_util.resolve_cs2_callout(map_name, p_pos, lang=lang) or cs2_util.get_localized_callout(self.my_last_loc, lang=lang) or cs2_util.get_localized_callout("Mid", lang=lang)
                    from fallback_pool import FIRST_BLOOD_US_POOL, FIRST_BLOOD_THEM_POOL, pick_event_phrase
                    if p_team and my_team and p_team != my_team:
                        self._first_blood_announced = True
                        event_text = pick_event_phrase(FIRST_BLOOD_US_POOL, lang, loc=fb_loc)
                        action_type = "FIRST_BLOOD"
                        break
                    elif p_team and my_team and p_team == my_team:
                        self._first_blood_announced = True
                        event_text = pick_event_phrase(FIRST_BLOOD_THEM_POOL, lang, loc=fb_loc)
                        action_type = "FIRST_BLOOD"
                        break

        # OLAY 1: KENDİ KILL'İMİZ (Multi-kill, Headshot ve Konum Farkındalıklı - Respawn sahte tetiklemesini önle)
        if current_health > 0 and last_h > 0 and current_kills > last_k and round_kills > self._last_round_kills and (now - self.last_comment_time > 2.5):
            import random
            from fallback_pool import (
                pick_event_phrase,
                ACE_POOL,
                QUAD_KILL_POOL,
                TRIPLE_KILL_POOL,
                HEADSHOT_POOL,
                SELF_KILL_POOL,
            )
            loc_val = cs2_util.get_localized_callout(self.my_last_loc or "Mid", lang=lang)
            vic = victim_name or ("Rakip" if lang == "tr" else ("Enemy" if lang == "en" else "Враг"))
            is_hs = round_killhs > self._last_round_killhs

            if round_kills >= 5:
                event_text = pick_event_phrase(ACE_POOL, lang, loc=loc_val, name=my_name)
            elif round_kills == 4:
                event_text = pick_event_phrase(QUAD_KILL_POOL, lang, loc=loc_val, name=my_name)
            elif round_kills == 3:
                event_text = pick_event_phrase(TRIPLE_KILL_POOL, lang, loc=loc_val, name=my_name)
            elif is_hs and random.random() < 0.5:
                event_text = pick_event_phrase(HEADSHOT_POOL, lang, loc=loc_val, victim=vic, name=my_name)
            else:
                event_text = pick_event_phrase(SELF_KILL_POOL, lang, loc=loc_val, victim=vic, name=my_name)
            action_type = "SELF_KILL"
        # OLAY 2: İZLEDİĞİMİZ TAKIM ARKADAŞININ VURUŞU VEYA ÖLÜMÜ
        elif is_spectating and spectated_name and spectated_steamid and (now - self.last_comment_time > 3.0):
            last_spec_k = self.last_spectated_kills.get(spectated_steamid, spectated_kills)
            last_spec_hp = self.last_spectated_hp.get(spectated_steamid, 100)
            spec_hp = player_obj.get("state", {}).get("health", 0)
            loc_val = cs2_util.get_localized_callout(self.my_last_loc or "Mid", lang=lang)
            clean_spec_name = re.sub(r'\[.*?\]|\(.*?\)', '', spectated_name).strip() or spectated_name

            if spectated_kills > last_spec_k:
                import random
                from fallback_pool import TEAMMATE_PRAISE_POOL
                pool = TEAMMATE_PRAISE_POOL.get(lang, TEAMMATE_PRAISE_POOL["tr"])
                last_praise = getattr(self, "_last_praise_tmpl", "")
                choices = [t for t in pool if t != last_praise] or pool
                template = random.choice(choices)
                self._last_praise_tmpl = template
                event_text = f"" + template.format(name=clean_spec_name)
                action_type = "TEAMMATE_PRAISE"
            elif last_spec_hp > 0 and spec_hp == 0:
                # Kullanıcı isteği: Saçma otomatik dalaşma ve takım arkadaşına laf sokma kaldırıldı
                pass
        # OLAY 2.5: AĞIR HASAR ALDIK (Sadece ciddi hasarda ve en az 20 saniyede bir)
        elif current_health > 0 and last_h > 0 and (last_h - current_health >= 35) and cooled and not quiet and (now - self._last_damage_alert_time > 20.0):
            self._last_damage_alert_time = now
            loc_val = cs2_util.get_localized_callout(self.my_last_loc or "Mid", lang=lang)
            from fallback_pool import DAMAGE_TAKEN_POOL, pick_event_phrase
            event_text = pick_event_phrase(DAMAGE_TAKEN_POOL, lang, loc=loc_val, hp=current_health)
            action_type = "DAMAGE_TAKEN"
        # OLAY 2.7: MOLOTOF / YANMA UYARISI (BURNING > 150)
        elif current_burning > 150 and self._last_burning <= 150 and current_health > 0 and cooled and not quiet:
            loc_val = cs2_util.get_localized_callout(self.my_last_loc or "Mid", lang=lang)
            from fallback_pool import BURNING_POOL, pick_event_phrase
            event_text = pick_event_phrase(BURNING_POOL, lang, loc=loc_val)
            action_type = "BURNING"
        # OLAY 2.8: KRİTİK CAN UYARISI (< 25 HP)
        elif current_health > 0 and current_health <= 25 and last_h > 25 and (now - self._last_hp_alert_time > 25.0) and cooled:
            self._last_hp_alert_time = now
            loc_val = cs2_util.get_localized_callout(self.my_last_loc or "Mid", lang=lang)
            from fallback_pool import CRITICAL_HP_POOL, pick_event_phrase
            event_text = pick_event_phrase(CRITICAL_HP_POOL, lang, loc=loc_val, hp=current_health)
            action_type = "CRITICAL_HP"
        # OLAY 2.9: KÖR OLDUK (FLASHED > 180)
        elif current_flashed > 180 and self._last_flashed <= 180 and current_health > 0 and cooled and not quiet:
            loc_val = cs2_util.get_localized_callout(self.my_last_loc or "Mid", lang=lang)
            from fallback_pool import FLASHED_POOL, pick_event_phrase
            event_text = pick_event_phrase(FLASHED_POOL, lang, loc=loc_val)
            action_type = "FLASHED"
        # OLAY 3: KENDİ ÖLÜMÜMÜZ (Konum Bildirimli ve Absürt/Komik Tepkili)
        elif current_health == 0 and last_h > 0 and cooled and self.game_mode not in ("deathmatch", "armsrace"):
            loc_val = cs2_util.get_localized_callout(self.my_last_loc or "Mid", lang=lang)
            from fallback_pool import DEATH_EVENT_POOL, pick_event_phrase
            event_text = pick_event_phrase(DEATH_EVENT_POOL, lang, loc=loc_val)
            action_type = "DEATH"
        # OLAY 4: CLUTCH DURUMU (Takımda tek kişi hayatta kaldığında ismine hitap et)
        elif current_health == 0 and len(alive_teammates) == 1 and self._last_clutch_round != round_num and cooled and mprof["clutch"]:
            self._last_clutch_round = round_num
            clutch_player = alive_teammates[0]
            from fallback_pool import CLUTCH_POOL, pick_event_phrase
            event_text = pick_event_phrase(CLUTCH_POOL, lang, name=clutch_player)
            action_type = "CLUTCH"
        # OLAY 5: EL BAŞI İNFOSU (Rekabetçi & Premier Uyumlu Ekonomi, Pistol, Force, Buy ve Harita Taktikleri)
        elif (round_phase == "freezetime" or (round_phase == "live" and last_phase == "freezetime")) and self._round_start_announced_round != round_num and cooled and mprof["round_start"]:
            self._round_start_announced_round = round_num
            if teammates:
                avg_m = (total_team_money + my_money) / (len(teammates) + 1)
            else:
                avg_m = my_money + my_equip
            loc_val = cs2_util.get_localized_callout(
                self.my_last_loc or ("T Spawn" if my_team == "T" else "CT Spawn"),
                lang=lang,
            )
            from fallback_pool import get_dynamic_round_start_speech
            event_text, action_type = get_dynamic_round_start_speech(
                map_name=map_name,
                team=my_team,
                lang=lang,
                name=my_name,
                loc=loc_val,
                round_num=int(round_num or 1),
                my_money=int(my_money or 0),
                avg_money=int(avg_m or 0),
            )
        # OLAY 5.5: SAYI ÜSTÜNLÜĞÜ / DEZAVANTAJI (MAN ADVANTAGE - CT ve T'ye özel taktik)
        # (Koşul gerçekten duyurulacak bir durum varken eşleşmeli; yoksa canlı her pakette bu
        #  elif yakalayıp aşağıdaki bomba/el sonu olaylarını yutuyordu.)
        elif round_phase == "live" and cooled and mprof["man_advantage"] and (now - self._last_man_advantage_time > 25.0) and self._man_adv_due(
            len(alive_teammates) + (1 if current_health > 0 else 0), len(alive_enemies)
        ):
            current_team_living = len(alive_teammates) + (1 if current_health > 0 else 0)
            current_enemy_living = len(alive_enemies)
            is_t = "t" in my_team.lower() and "c" not in my_team.lower()

            from fallback_pool import (
                MAN_ADVANTAGE_T_POOL,
                MAN_ADVANTAGE_CT_POOL,
                MAN_DISADVANTAGE_T_POOL,
                MAN_DISADVANTAGE_CT_POOL,
                BOMB_DROPPED_POOL,
                BOMB_DEFUSING_T_POOL,
                BOMB_DEFUSING_CT_POOL,
                pick_event_phrase,
            )
            if current_team_living >= 3 and current_enemy_living >= 1 and (current_team_living - current_enemy_living >= 2):
                if not self._last_advantage_announced:
                    self._last_advantage_announced = True
                    self._last_disadvantage_announced = False
                    self._last_man_advantage_time = now
                    adv_pool = MAN_ADVANTAGE_T_POOL if is_t else MAN_ADVANTAGE_CT_POOL
                    event_text = pick_event_phrase(adv_pool, lang, us=current_team_living, them=current_enemy_living)
                    action_type = "MAN_ADVANTAGE"
            elif current_enemy_living >= 3 and current_team_living >= 1 and (current_enemy_living - current_team_living >= 2):
                if not self._last_disadvantage_announced:
                    self._last_disadvantage_announced = True
                    self._last_advantage_announced = False
                    self._last_man_advantage_time = now
                    dis_pool = MAN_DISADVANTAGE_T_POOL if is_t else MAN_DISADVANTAGE_CT_POOL
                    event_text = pick_event_phrase(dis_pool, lang, us=current_team_living, them=current_enemy_living)
                    action_type = "MAN_DISADVANTAGE"
        # OLAY 6: EL ORTASI - BOMBA DURUMLARI (Gerçek A/B Site Tespiti, Dropped, Defusing, Planted, Defused)
        elif mprof["bomb"] and bomb_state == "dropped" and last_b != "dropped" and cooled and ("ct" in my_team.lower()):
            from fallback_pool import BOMB_DROPPED_POOL, pick_event_phrase
            event_text = pick_event_phrase(BOMB_DROPPED_POOL, lang, loc=bomb_loc)
            action_type = "BOMB_DROPPED"
        elif mprof["bomb"] and bomb_state == "defusing" and last_b != "defusing" and cooled:
            is_t = "t" in my_team.lower() and "c" not in my_team.lower()
            from fallback_pool import BOMB_DEFUSING_T_POOL, BOMB_DEFUSING_CT_POOL, pick_event_phrase
            def_pool = BOMB_DEFUSING_T_POOL if is_t else BOMB_DEFUSING_CT_POOL
            event_text = pick_event_phrase(def_pool, lang, loc=bomb_loc)
            action_type = "BOMB_DEFUSING"
        elif mprof["bomb"] and bomb_state == "planted" and last_b != "planted" and cooled:
            import random
            from fallback_pool import BOMB_PLANTED_POOL
            loc_val = cs2_util.get_localized_callout(bomb_loc or self.my_last_loc or "A Site", lang=lang)
            team_key = "t" if ("t" in my_team.lower() and "c" not in my_team.lower()) else "ct"
            pool = BOMB_PLANTED_POOL.get(team_key, BOMB_PLANTED_POOL["ct"]).get(lang, BOMB_PLANTED_POOL["ct"]["tr"])
            template = random.choice(pool)
            try:
                event_text = template.format(name=my_name, loc=loc_val)
            except Exception:
                event_text = template.replace("{name}", my_name).replace("{loc}", loc_val)
            tip = cs2_context.bomb_site_tip(map_name, my_team, bomb_loc, lang)
            if tip:
                event_text = tip  # haritaya özel retake / post-plant planı genel cümleden daha işe yarar
            action_type = "BOMB_PLANTED"
        elif mprof["bomb"] and bomb_state == "defused" and last_b != "defused" and cooled:
            import random
            from fallback_pool import BOMB_DEFUSED_POOL
            loc_val = cs2_util.get_localized_callout(bomb_loc or self.my_last_loc or "A Site", lang=lang)
            team_key = "t" if ("t" in my_team.lower() and "c" not in my_team.lower()) else "ct"
            pool = BOMB_DEFUSED_POOL.get(team_key, BOMB_DEFUSED_POOL["ct"]).get(lang, BOMB_DEFUSED_POOL["ct"]["tr"])
            template = random.choice(pool)
            try:
                event_text = template.format(name=my_name, loc=loc_val)
            except Exception:
                event_text = template.replace("{name}", my_name).replace("{loc}", loc_val)
            action_type = "BOMB_DEFUSED"
        # OLAY 7: EL SONU - ROUND KAZANMA / KAYBETME (İsimli ve Yüksek Çeşitlilik)
        elif mprof["bomb"] and round_phase == "over" and last_phase != "over" and win_team and cooled:
            won = bool(my_team) and win_team.lower() == my_team.lower()
            import random
            loc_val = cs2_util.get_localized_callout(self.my_last_loc or "Mid", lang=lang)
            teammate_call = alive_teammates[0] if alive_teammates else ("beyler" if lang == "tr" else ("team" if lang == "en" else "пацаны"))
            if won:
                from fallback_pool import ROUND_WIN_POOL
                pool = ROUND_WIN_POOL.get(lang, ROUND_WIN_POOL["tr"])
                template = random.choice(pool)
                try:
                    event_text = template.format(name=my_name, loc=loc_val, teammate=teammate_call)
                except Exception:
                    event_text = template.replace("{name}", my_name).replace("{loc}", loc_val).replace("{teammate}", teammate_call)
                action_type = "ROUND_WIN"
            else:
                from fallback_pool import ROUND_LOSS_POOL
                pool = ROUND_LOSS_POOL.get(lang, ROUND_LOSS_POOL["tr"])
                template = random.choice(pool)
                try:
                    event_text = template.format(name=my_name, loc=loc_val, teammate=teammate_call)
                except Exception:
                    event_text = template.replace("{name}", my_name).replace("{loc}", loc_val).replace("{teammate}", teammate_call)
                action_type = "ROUND_LOSS"

        # Ölünce takıma tek satır İŞE YARAR info yaz (cooldown'dan bağımsız: ölüm infosu kaçmamalı).
        # Yazı açıksa sesli ölüm tepkisi söylenmez (aynı anda hem ses hem yazı olmasın).
        just_died = current_health == 0 and last_h > 0
        if just_died and mprof["death_info"] and self.bot.auto_mode and self.bot.text_enabled:
            if action_type == "DEATH":
                event_text = ""
            info = self._build_death_info(lang, killer_info, round_kills, len(alive_enemies) if allplayers else None, now)
            asyncio.create_task(self._emit(info, "DEATH_INFO", type_chat=True, speak=False))

        # BOMBA SAYACI: kurulunca zamanı kaydet, 10 sn kala takıma net uyarı
        if mprof["bomb"]:
            if bomb_state == "planted" and last_b != "planted":
                self._bomb_plant_time = now
                self._bomb_timer_called = set()
            if bomb_state in ("defused", "exploded") or round_phase in ("over", "freezetime"):
                self._bomb_plant_time = 0.0
            if bomb_state in ("planted", "defusing") and self._bomb_plant_time:
                pc = data.get("phase_countdowns") or {}
                secs_left = None
                if pc.get("phase") == "bomb":
                    try:
                        secs_left = float(pc.get("phase_ends_in"))
                    except (TypeError, ValueError):
                        secs_left = None
                if secs_left is None:
                    secs_left = 40.0 - (now - self._bomb_plant_time)
                if 0 < secs_left <= 10.5 and 10 not in self._bomb_timer_called and self.bot.auto_mode:
                    self._bomb_timer_called.add(10)
                    line = cs2_context.bomb_timer_line(lang, my_team, 10, map_name, bomb_loc)
                    asyncio.create_task(self._emit(line, "BOMB_TIMER", type_chat=True, speak=current_health > 0))

        # KILL SONRASI LAF SOKMA (all chat, moda göre sıklık)
        if action_type == "SELF_KILL":
            self._maybe_kill_taunt(victim_name, lang, config, mprof, round_kills, round_killhs > self._last_round_killhs, now)

        self._last_flashed = current_flashed
        self._last_burning = current_burning
        self._last_round_kills = round_kills
        self._last_round_killhs = round_killhs
        if spectated_steamid:
            self.last_spectated_kills[spectated_steamid] = spectated_kills
            self.last_spectated_hp[spectated_steamid] = player_obj.get("state", {}).get("health", 0)
        self.last_allplayers = {sid: dict(p) for sid, p in allplayers.items()}
        self.last_gsi_state.update(snapshot)

        self.bot._broadcast({
            "type": "gsi_update",
            "telemetry": {
                "health": current_health,
                "kills": current_kills,
                "deaths": current_deaths,
                "money": my_money,
                "bomb": bomb_state,
                "bomb_loc": bomb_loc,
                "loc": self.my_last_loc or "—",
                "radar_enemy": self.last_radar_enemy_loc if (now - self.last_radar_enemy_time < 5.0) else "",
                "team": my_team,
                "round": round_num,
                "map": map_name,
                "spectating": spectated_name,
                "event": action_type or "LIVE",
                "mode": self.game_mode,
                "mode_label": cs2_context.mode_profile(self.game_mode)["label"].get(lang, self.game_mode),
                "map_label": cs2_context.map_display(map_name),
                "score_us": self.score_us,
                "score_them": self.score_them,
                "bomb_left": round(max(0.0, 40.0 - (now - self._bomb_plant_time))) if self._bomb_plant_time and bomb_state in ("planted", "defusing") else None,
            },
        })

        event_text = strip_name_prefix(event_text)
        noise_level = (config.get("info_noise") or "minimal").lower()
        if noise_level == "minimal" and action_type in self.NOISY_EVENTS:
            event_text = ""  # gereksiz info (kör oldum, yanıyorum, hasar aldım...) susturuldu
        if event_text and self.bot.auto_mode and not self.bot.audio.is_speaking:
            self.last_comment_time = now
            # Takım sohbetine yalnızca işe yarayan info yazılır; espri/tepki olayları sadece sesli
            type_chat = noise_level == "all" or action_type in self.CHAT_EVENTS or action_type.startswith("ROUND_START")
            asyncio.create_task(self._emit(event_text, action_type, type_chat=type_chat, speak=True))

    def _man_adv_due(self, us: int, them: int) -> bool:
        """Duyurulmamış bir sayı üstünlüğü/dezavantajı var mı?"""
        if us >= 3 and them >= 1 and us - them >= 2:
            return not self._last_advantage_announced
        if them >= 3 and us >= 1 and them - us >= 2:
            return not self._last_disadvantage_announced
        return False

    @staticmethod
    def _active_weapon(p: Dict[str, Any]) -> str:
        for w in (p.get("weapons") or {}).values():
            if w.get("state") == "active":
                name = (w.get("name") or "").replace("weapon_", "")
                return {"ak47": "AK", "m4a1_silencer": "M4A1-S", "m4a1": "M4", "awp": "AWP", "deagle": "Deagle",
                        "ssg08": "Scout", "usp_silencer": "USP", "glock": "Glock"}.get(name, name.upper())
        return ""

    def _ctx_for(self, sender: str, lang: str) -> Dict[str, Any]:
        """Dalaşma için gerçek bağlam: harita, mod, skor, K/D, karşılıklı kill sayısı."""
        ctx: Dict[str, Any] = {
            "map": self.last_gsi_state.get("map", ""),
            "mode": self.game_mode,
            "score_us": self.score_us,
            "score_them": self.score_them,
            "my_loc": cs2_util.get_localized_callout(self.my_last_loc, lang=lang) if self.my_last_loc else "",
        }
        k, d = self.last_gsi_state.get("kills", 0), self.last_gsi_state.get("deaths", 0)
        if k or d:
            ctx["my_kd"] = f"{k}/{d}"
        key = (sender or "").strip().lower()
        for p in self.last_allplayers.values():
            if (p.get("name") or "").strip().lower() == key:
                ms = p.get("match_stats") or {}
                ctx["sender_kd"] = f"{ms.get('kills', 0)}/{ms.get('deaths', 0)}"
                break
        ctx["i_killed"] = self.rivals.i_killed.get(key, 0)
        ctx["killed_me"] = self.rivals.killed_me.get(key, 0)
        return ctx

    def _build_death_info(self, lang: str, killer: Dict[str, Any], round_kills: int, enemies_left: Optional[int], now: float) -> str:
        my_l = cs2_util.get_localized_callout(self.my_last_loc, lang=lang) if self.my_last_loc else ""
        fresh = now - self.last_radar_enemy_time < 3.0
        seen = (self._format_enemy_list(self.radar_enemies, lang) if self.radar_enemies else self.last_radar_enemy_loc) if fresh else ""
        parts = []
        if lang == "en":
            parts.append(f"Died {my_l}" if my_l else "I'm dead")
            if killer:
                k = f"{killer['name']} {killer['hp']}hp"
                k += f" {killer['weapon']}" if killer.get("weapon") else ""
                k += f" at {cs2_util.get_localized_callout(killer['loc'], lang=lang)}" if killer.get("loc") else ""
                parts.append(k)
            elif seen:
                parts.append(f"enemy {seen}")
            if round_kills:
                parts.append(f"got {round_kills}")
            if enemies_left is not None:
                parts.append(f"{enemies_left} left")
        elif lang == "ru":
            parts.append(f"Умер {my_l}" if my_l else "Я умер")
            if killer:
                k = f"{killer['name']} {killer['hp']}хп"
                k += f" {killer['weapon']}" if killer.get("weapon") else ""
                parts.append(k)
            elif seen:
                parts.append(f"враг {seen}")
            if round_kills:
                parts.append(f"забрал {round_kills}")
            if enemies_left is not None:
                parts.append(f"осталось {enemies_left}")
        else:
            parts.append(f"Öldüm {my_l}" if my_l else "Öldüm")
            if killer:
                k = f"{killer['name']} {killer['hp']} HP"
                k += f" {killer['weapon']}" if killer.get("weapon") else ""
                k += f" ({cs2_util.get_localized_callout(killer['loc'], lang=lang)})" if killer.get("loc") else ""
                parts.append(k)
            elif seen:
                parts.append(f"düşman {seen}")
            if round_kills:
                parts.append(f"{round_kills} aldım")
            if enemies_left is not None:
                parts.append(f"{enemies_left} kaldı")
        return ", ".join(parts)

    def _maybe_kill_taunt(self, victim: str, lang: str, config: Dict[str, Any], mprof: Dict[str, Any],
                          round_kills: int, headshot: bool, now: float) -> None:
        """Kill sonrası genel sohbete laf sokar. Moda göre sıklık; spam yok."""
        import random
        if not (config.get("kill_taunt_enabled", True) and config.get("enemy_banter_enabled", True)):
            return
        if not (self.bot.auto_mode and self.bot.text_enabled):
            return
        if now - self._last_taunt_time < mprof["taunt_gap"] or self._round_taunts >= mprof["taunts_per_round"]:
            return
        chance = mprof["taunt_chance"] + (0.25 if round_kills >= 3 else 0.0) + (0.1 if headshot else 0.0)
        if random.random() > min(0.9, chance):
            return
        self._last_taunt_time = now
        self._round_taunts += 1
        ctx = self._ctx_for(victim, lang)
        ctx.update({"headshot": headshot, "round_kills": round_kills})
        asyncio.ensure_future(self._send_taunt(victim, lang, ctx, config.get("banter_spice", "normal")))

    async def _send_taunt(self, victim: str, lang: str, ctx: Dict[str, Any], spice: str) -> None:
        reply = ""
        try:
            system, user = cs2_context.build_taunt_prompt(lang, victim, ctx, spice)
            reply = await self.bot.brain._complete(system, user, max_tokens=40, use_history=False)
        except Exception as e:
            print(f"[!] Taunt AI hatası: {e}")
        reply = strip_name_prefix(reply or "").strip().strip('"') or cs2_context.offline_taunt(lang, victim, ctx)
        if victim:
            self.rivals.add_line(victim, "me", reply)
        self.bot.type_in_game_chat(reply, team_only=False)
        self.bot.append_history({"user": f"[Kill: {victim or '?'}]", "bot": f"[All Chat]: {reply}",
                                 "time": time.strftime("%H:%M:%S"), "audio_url": ""})

    async def trigger_banter(self, kind: str = "killer") -> str:
        """Elle tetiklenen dalaşma (çark / kısayol). All chat'e yazar, seslendirmez."""
        import random
        now = time.time()
        if now - getattr(self, "_last_manual_banter", 0.0) < 2.0:
            return ""
        self._last_manual_banter = now
        config = load_config()
        lang = (config.get("ai_language") or "tr").lower()
        spice = config.get("banter_spice", "normal")
        reply = ""
        if kind == "gg":
            reply = random.choice({
                "tr": ["gg wp, eyvallah.", "gg, iyi oyundu.", "gg wp, rövanşta görüşürüz."],
                "en": ["gg wp.", "gg, well played.", "gg wp, rematch soon."],
                "ru": ["gg wp.", "gg, хорошая игра."],
            }.get(lang, ["gg wp."]))
        elif kind == "killer":
            target = self._last_killer
            ctx = self._ctx_for(target, lang)
            if target:
                hint = {"tr": "(beni az önce vurdu, ona laf sok)", "en": "(he just killed me, clap back)",
                        "ru": "(он только что убил меня, ответь)"}.get(lang, "")
                system, user = cs2_context.build_banter_prompt(lang, target, hint, ctx, self.rivals.lines(target), True, spice)
                reply = await self.bot.brain._complete(system, user, max_tokens=50, use_history=False)
            reply = (reply or "").strip().strip('"') or cs2_context.offline_comeback(lang, target or {"tr": "kanka", "en": "buddy"}.get(lang, "bro"), ctx)
            if target:
                self.rivals.add_line(target, "me", reply)
        elif kind == "score":
            ctx = self._ctx_for("", lang)
            system, user = cs2_context.build_taunt_prompt(lang, "", ctx, spice)
            reply = await self.bot.brain._complete(system, user, max_tokens=40, use_history=False)
            reply = (reply or "").strip().strip('"') or cs2_context.offline_comeback(lang, {"tr": "beyler", "en": "boys"}.get(lang, "ребята"), ctx)
        else:
            return ""
        reply = strip_name_prefix(reply)
        if reply:
            self.bot.type_in_game_chat(reply, team_only=False)
            self.bot.append_history({"user": f"[Çark: {kind}]", "bot": f"[All Chat]: {reply}",
                                     "time": time.strftime("%H:%M:%S"), "audio_url": ""})
        return reply

    async def trigger_tactical_info(self, kind: str = "enemy", source: str = "panel") -> str:
        """CS2 için 1-Tık veya kısayol ile konum/can/ekonomi tabanlı anlık taktiksel info gönderir."""
        now = time.time()
        min_gap = 0.35 if source == "panel" else 4.0
        if now - self._last_info_time < min_gap:
            return ""
        self._last_info_time = now
        self.last_comment_time = now

        config = load_config()
        lang = config.get("ai_language", "tr").lower()
        import random
        from fallback_pool import COMBAT_FOOTSTEP_POOL, COMBAT_FOOTSTEP_FALLBACKS

        map_name = self.last_gsi_state.get("map", "")
        pos_str = self.my_last_position or self.last_gsi_state.get("position", "")
        kind_key = (kind or "enemy").lower().strip()

        # DÜŞMAN İNFOSU: Kullanıcının konumunu değil, radarda/görüşte kırmızı yanan düşmanın konumunu al!
        # "konum olarak benim konumumu değil düzmanı radarda gördüğü konumu yaz. kırmızı yanıyor ya"
        if kind_key == "enemy":
            # Radarda kırmızı nokta varsa: net, sayılı info (ör. "2 düşman: B Site x2")
            if self.radar_enemies and now - self.last_radar_enemy_time < 1.5:
                msg = self._build_radar_message(self.radar_enemies, lang)
                await self._emit(msg, "RADAR (manuel)", type_chat=True, speak=True)
                return msg
            loc = self.get_enemy_callout(lang=lang, allow_guess=(source != "panel"))
            if not loc:
                # Uydurma konum YAZMA — sadece arayüze bildir
                self.bot._broadcast({"type": "radar_enemy_spotted", "loc": "", "visible": False})
                self.bot._broadcast({"type": "info_skipped", "reason": "Radarda düşman yok"})
                print("[*] Düşman info atlandı: radarda/GSI'da düşman yok (uydurma yazılmadı)")
                return ""
        elif kind_key == "rotate":
            radar_enemy = self.get_enemy_callout(lang=lang)
            loc = radar_enemy or cs2_util.get_localized_callout(self.my_last_loc or "A Site", lang=lang)
        else:
            loc = cs2_util.get_localized_callout(
                self.my_last_loc or cs2_util.resolve_cs2_callout(map_name, pos_str, lang=lang),
                lang=lang,
            )
            if not loc:
                loc = cs2_util.get_localized_callout("A Site" if ("dust2" in map_name or "mirage" in map_name) else "Mid", lang=lang)

        my_name = self.my_name or (self.last_gsi_state.get("player_name") or "Alucard").strip()
        if not my_name or my_name.lower() in ("ben", "player", ""):
            my_name = "Alucard"

        hp = self.last_gsi_state.get("health", 100)
        money = self.last_gsi_state.get("money", 0)
        bomb_loc = cs2_util.get_localized_callout(self.last_gsi_state.get("bomb_loc") or loc, lang=lang)
        alive_team = self.last_gsi_state.get("alive_teammates", [])
        teammate = random.choice(alive_team) if alive_team else ("beyler" if lang == "tr" else ("team" if lang == "en" else "пацаны"))
        tactical_pools = {
            "rotate": {
                "tr": [
                    "{loc} tarafı çok kalabalık {teammate}, acil yardıma dönün!",
                    "{loc} üstümüze yıkılıyor {teammate}, hemen rotate atın!",
                    "Bütün takım {loc} tarafına giriyor {teammate}, çabuk destek verin!",
                    "{loc} tutulmuyor, çok fazla ayak sesi var {teammate}, hemen dönün!",
                    "Tam kadro {loc} basıyorlar {teammate}, site'ı bırakmayın yardıma gelin!",
                    "{loc} tarafında en az üç kişi var {teammate}, hızlı rotate lazım!",
                    "Flash-smoke yağdı {loc} tarafına {teammate}, ana giriş burası çabuk dönün!",
                    "{loc} kırılmak üzere {teammate}, diğer tarafı bırakıp yardıma gelin!",
                    "Çok sert {loc} execute geliyor {teammate}, acil destek atın!",
                    "{loc} hattını zorluyorlar {teammate}, hemen çapraz ateşe gelin!",
                    "Seslerin hepsi {loc} tarafında {teammate}, vakit kaybetmeden dönün!",
                    "{loc} girişinde yığılma var {teammate}, hızlıca buraya kayın!",
                ],
                "en": [
                    "Heavy push at {loc} {teammate}, rotate fast!",
                    "Full execute on {loc} {teammate}, we need backup right now!",
                    "At least three pushing {loc} {teammate}, drop your spot and rotate!",
                    "Utility pouring into {loc} {teammate}, fast rotate please!",
                    "They are flooding {loc} {teammate}, come help hold the site!",
                    "Multiple footsteps rushing {loc} {teammate}, rotate immediately!",
                    "{loc} is getting overrun {teammate}, need instant support!",
                    "Main hit is on {loc} {teammate}, rotate over and set crossfires!",
                ],
                "ru": [
                    "На {loc} выход {teammate}, нужна быстрая стяжка!",
                    "Фулл пуш на {loc} {teammate}, срочно хелпуйте!",
                    "Раскидка летит на {loc} {teammate}, быстро стягивайтесь сюда!",
                    "На {loc} минимум трое {teammate}, бросайте опорку и к нам!",
                    "Жесткий заход на {loc} {teammate}, нужна помощь прямо сейчас!",
                    "Топот по всему {loc} {teammate}, быстрая ротация!",
                ],
            },
            "clear": {
                "tr": [
                    "{loc} tarafı tertemiz {teammate}, tek bir ayak sesi bile yok.",
                    "{loc} boş {teammate}, diğer site'a odaklanabilirsiniz.",
                    "{loc} kontrol edildi temiz {teammate}, ses soluk yok burada.",
                    "{loc} tarafında kimse görünmüyor {teammate}, diğer tarafa yüklenebilirler.",
                    "{loc} hattı tamamen sakin {teammate}, rotasyona hazır bekliyorum.",
                    "{loc} güvenli {teammate}, buradan geçiş olmadı bilginiz olsun.",
                    "{loc} temiz {teammate}, pusuda kimse yok rahat oynayın.",
                    "{loc} cephesinde hareket yok {teammate}, bomba diğer tarafa gidebilir.",
                    "{loc} açısını kontrol ettim boş {teammate}, arkanız sağlam.",
                    "{loc} tarafında çıt çıkmıyor {teammate}, diğer girişleri sıkı tutun.",
                    "{loc} bölgesini taradım temiz {teammate}, buradan tehdit yok.",
                    "{loc} şu an bizde {teammate}, hiçbir temas veya ses yok.",
                ],
                "en": [
                    "{loc} is completely clear {teammate}, zero footsteps here.",
                    "No presence at {loc} {teammate}, watch the other site.",
                    "{loc} checked and clear {teammate}, nothing showing up.",
                    "Dead quiet at {loc} {teammate}, they must be stacking the other side.",
                    "{loc} is safe {teammate}, holding for a fast rotate.",
                    "Cleared {loc} corners {teammate}, nobody holding here.",
                    "{loc} is under control {teammate}, no utility or contact.",
                    "Nothing at {loc} {teammate}, anchor strong on the other site.",
                ],
                "ru": [
                    "На {loc} чисто {teammate}, вообще никаких шагов.",
                    "{loc} пустой {teammate}, смотрите другой плент.",
                    "Проверил {loc}, тут никого {teammate}, играют под другую точку.",
                    "На {loc} тишина {teammate}, готов быстро стянуться.",
                    "{loc} полностью под контролем {teammate}, контакта нет.",
                    "Углы на {loc} чистые {teammate}, спина в безопасности.",
                ],
            },
            "status": {
                "tr": [
                    "{loc} tarafındayım, {hp} HP canım var {teammate}, açıyı tutuyorum.",
                    "Şu an {loc} pozisyonundayım {teammate}, canım {hp}, ilk teması ben alırım.",
                    "{loc} hattını kesiyorum {teammate}, {hp} canla bekliyorum.",
                    "Ben {loc} tutuyorum {teammate}, {hp} HP var, cross'um hazır.",
                    "{loc} kilitli bende {teammate}, {hp} canım kaldı dikkatli peekliyorum.",
                    "{loc} noktasında pusudayım {teammate}, {hp} HP ile takas bekliyorum.",
                    "{loc} girişini izliyorum {teammate}, can durumu {hp} HP, flash isteyebilirsiniz.",
                    "{loc} tarafında sabit kaldım {teammate}, {hp} canım var, geçit vermem.",
                    "{loc} açısındayım {teammate}, {hp} HP canla savunmadayım.",
                    "{loc} bende {teammate}, {hp} HP var, yan açıya dikkat edin yeter.",
                    "{loc} bölgesinde pozisyon aldım {teammate}, {hp} canla tutuyorum.",
                    "{loc} tarafını gözetliyorum {teammate}, {hp} HP ile hazır bekliyorum.",
                ],
                "en": [
                    "Holding {loc} with {hp} HP {teammate}, watching the cross.",
                    "Posted up at {loc} on {hp} HP {teammate}, ready to trade.",
                    "I have {loc} locked down {teammate}, sitting at {hp} HP.",
                    "Playing {loc} angle with {hp} HP {teammate}, call if you need a flash.",
                    "Anchoring {loc} right now {teammate}, {hp} HP left.",
                    "Watching {loc} push with {hp} HP {teammate}, holding passive.",
                    "Positioned at {loc} {teammate}, {hp} health and holding tight.",
                    "Covering {loc} lane on {hp} HP {teammate}, got your flank.",
                ],
                "ru": [
                    "Я на {loc}, у меня {hp} ХП {teammate}, держу позицию.",
                    "Контролю {loc} с {hp} ХП {teammate}, готов под размен.",
                    "Стою в приемке на {loc} {teammate}, {hp} здоровья.",
                    "Закрываю {loc} {teammate}, у меня {hp} ХП, могу дать флешку.",
                    "Держу угол на {loc} {teammate}, осталось {hp} ХП.",
                    "Опорю {loc} {teammate}, {hp} ХП, играю аккуратно.",
                ],
            },
            "eco": {
                "tr": [
                    "Param {money}$ {teammate}, bu el eco kalalım sonraki el tam alım yaparız!",
                    "Bende {money}$ var {teammate}, paranızı sıfırlamayın birlikte eco yapalım.",
                    "Ekonomi {money}$ seviyesinde {teammate}, bu tur tabanca çekip haftaya full buy girelim.",
                    "Kasada {money}$ var {teammate}, zorlama alım yapmayın sonraki el tüfek çekelim.",
                    "{money}$ param var {teammate}, hafif alım yapıp bombaya oynayalım.",
                    "Ekonomiyi bozmayalım {teammate}, bende {money}$ var, tek el sabredin full buy yapacağız.",
                    "Şu an {money}$ param var {teammate}, deagle-p250 çekip stack deneyelim.",
                    "Takım ekonomisi için bu el tutalım {teammate}, {money}$ var bir sonraki el tam donanım çıkarız.",
                    "Bütçe {money}$ {teammate}, gereksiz force atmayın bir sonraki el AWP ve tüfek alırız.",
                    "Bende {money}$ birikti {teammate}, yarı alım yapıp en az iki bin dolar saklayın.",
                    "Ekonomi kritik {teammate}, {money}$ param var, bu el pusu kurup silah düşürmeye oynayalım.",
                    "Param {money}$ {teammate}, herkes parasını korusun sonraki raundu garantiye alalım.",
                ],
                "en": [
                    "I have ${money} {teammate}, let's eco this round and full buy next!",
                    "Sitting on ${money} {teammate}, save your cash so we have rifles next round.",
                    "Economy is tight at ${money} {teammate}, light pistol buy and stack a site.",
                    "Don't force {teammate}, I'm at ${money}—let's sync our buy for next round.",
                    "Only ${money} here {teammate}, let's half-buy and hunt for exit frags.",
                    "Save money this round {teammate}, I've got ${money}, full utility and rifles next!",
                    "At ${money} right now {teammate}, let's play close angles with pistols.",
                    "Keep at least two thousand {teammate}, I have ${money} for next round's full buy.",
                ],
                "ru": [
                    "У меня {money}$ {teammate}, давайте эко и фулл бай в следующем!",
                    "Денег всего {money}$ {teammate}, не форсите, копим на девайсы.",
                    "На руках {money}$ {teammate}, берем пистолеты и стакаем точку.",
                    "Экономика {money}$ {teammate}, сделаем сейв-раунд под фулл закуп.",
                    "У меня {money}$ {teammate}, сыграем близкие углы и выбьем пушки.",
                    "Оставьте минимум две тысячи {teammate}, у меня {money}$ на следующий раунд.",
                ],
            },
            "bomb": {
                "tr": [
                    "Bomba {bomb_loc} tarafında {teammate}, hemen pozisyon alın!",
                    "C4 {bomb_loc} bölgesinde görüldü {teammate}, bütün açıları kapatın!",
                    "Bombayı {bomb_loc} tarafında düşürdüler {teammate}, üstünü tutun kimse alamasın!",
                    "Dikkat {teammate}, bomba {bomb_loc} noktasında, çapraz ateş kurun!",
                    "C4 taşıyıcısı {bomb_loc} tarafında {teammate}, bombayı kilitleyin!",
                    "Bomba {bomb_loc} üstünde {teammate}, smoke ve molotof saklayın!",
                    "Oyun {bomb_loc} etrafında dönecek {teammate}, bomba orada, açıları paylaşın!",
                    "Bomba {bomb_loc} bölgesinde {teammate}, tek tek çıkmayın birlikte tutalım!",
                    "C4 bilgisi kesin {teammate}, bomba {bomb_loc} tarafında, savunmayı sıkılaştırın!",
                    "Bombayı {bomb_loc} yakınında gördüm {teammate}, retake için el bombalarını koruyun!",
                    "Bomba {bomb_loc} hattında {teammate}, zaman kazanmaya oynayın!",
                    "C4 {bomb_loc} noktasında {teammate}, bombayı görecek şekilde cross koyun!",
                ],
                "en": [
                    "Bomb is at {bomb_loc} {teammate}, set up crossfires!",
                    "C4 spotted at {bomb_loc} {teammate}, lock down the angles!",
                    "We have bomb info at {bomb_loc} {teammate}, play off each other!",
                    "Bomb carrier is around {bomb_loc} {teammate}, keep utility for the post-plant!",
                    "C4 is right on {bomb_loc} {teammate}, don't give them free picks!",
                    "Focus on {bomb_loc} {teammate}, that's where the bomb is!",
                    "Bomb is down near {bomb_loc} {teammate}, hold the cross and trade!",
                    "Confirmed C4 at {bomb_loc} {teammate}, play time and crossfire!",
                ],
                "ru": [
                    "Бомба на {bomb_loc} {teammate}, занимайте позиции!",
                    "Пачка засветилась на {bomb_loc} {teammate}, держите перекрестный огонь!",
                    "Инфа сотка: бомба на {bomb_loc} {teammate}, не пикайте по одному!",
                    "Бомба в районе {bomb_loc} {teammate}, оставьте гранаты под плент!",
                    "С4 на {bomb_loc} {teammate}, контролируйте подходы к пачке!",
                    "Внимание {teammate}, бомба на {bomb_loc}, играем от времени!",
                ],
            },
            "rush": {
                "tr": [
                    "{loc} üzerinden hızlı basıyoruz {teammate}, durmak yok takaslı girin!",
                    "Flashlarla {loc} yarıyoruz {teammate}, öndekini hemen takaslayın!",
                    "Tam gaz {loc} rushlıyoruz {teammate}, smoke içinde beklemeyin!",
                    "{loc} hattından içeri dalıyoruz {teammate}, birbirinize yakın oynayın!",
                ],
                "en": [
                    "Rushing {loc} fast {teammate}, don't stop in the choke, trade the entry!",
                    "Full speed into {loc} {teammate}, flash over and swing together!",
                ],
                "ru": [
                    "Быстрый раш через {loc} {teammate}, не стойте в смоках, разменивайте!",
                    "Врываемся на {loc} под флешки {teammate}, идем плотно!",
                ],
            },
            "hold": {
                "tr": [
                    "Açılmayın beyler {teammate}, {loc} açısını tutup cross bekleyin!",
                    "Peeklemeyin sakiniz {teammate}, {loc} tarafına oturup takas bekleyelim!",
                    "Pusudayız {teammate}, sabırlı oynayın üstümüze gelmelerini bekleyelim!",
                    "Gereksiz açılmayın {teammate}, {loc} hattını kitleyip zaman oynayalım!",
                ],
                "en": [
                    "Don't peek team, hold your angles at {loc} and wait!",
                    "Play passive {teammate}, sit on {loc} crossfires and trade!",
                ],
                "ru": [
                    "Не пикайте пацаны {teammate}, держим кросс на {loc}!",
                    "Играем от дефа {teammate}, ждем их выход на {loc}!",
                ],
            },
        }

        try:
            from en_lines import EN_TACTICAL
            for _k, _lines in EN_TACTICAL.items():
                if _k in tactical_pools:
                    tactical_pools[_k]["en"] = _lines
        except Exception:
            pass
        if kind_key in tactical_pools:
            lang_pool = tactical_pools[kind_key].get(lang, tactical_pools[kind_key]["tr"])
        else:
            pool = COMBAT_FOOTSTEP_POOL.get(lang, COMBAT_FOOTSTEP_POOL["tr"])
            fallbacks = COMBAT_FOOTSTEP_FALLBACKS.get(lang, COMBAT_FOOTSTEP_FALLBACKS["tr"])
            lang_pool = pool + fallbacks

        last_callout = getattr(self, "_last_tactical_callout", "")
        candidates = []
        for tmpl in lang_pool:
            try:
                rendered = tmpl.format(name=my_name, loc=loc, teammate=teammate, hp=hp, money=money, bomb_loc=bomb_loc)
            except Exception:
                rendered = (
                    tmpl.replace("{name}", str(my_name))
                    .replace("{loc}", str(loc))
                    .replace("{teammate}", str(teammate))
                    .replace("{hp}", str(hp))
                    .replace("{money}", str(money))
                    .replace("{bomb_loc}", str(bomb_loc))
                )
            rendered = strip_name_prefix(rendered)
            candidates.append(rendered)

        non_repeat = [c for c in candidates if c != last_callout]
        callout = random.choice(non_repeat if non_repeat else candidates)
        self._last_tactical_callout = callout

        # Tek kanal: taktik info yazılır (yazı kapalıysa sesli söylenir)
        do_type, do_speak = self.bot.deliver_mode("info")
        if do_type:
            self.bot.type_in_game_chat(callout, team_only=True)

        used_voice = ""
        if do_speak:
            await self.bot.audio.speak_text(callout)
            used_voice = getattr(self.bot.audio, "last_used_voice", "") or ""
        else:
            self.bot.audio.set_state("idle")

        voice_Param = f"&voice={urllib.parse.quote(used_voice)}" if used_voice else ""
        print(f"[*] CS2 Taktik İnfo ({kind_key}/{source}) [Oyuncu: {my_name}, Konum: {loc}, Ses: {used_voice or 'varsayılan'}]: {callout}")
        self.bot.append_history({
            "user": f"[CS2 İnfo: {kind_key.upper()}]",
            "bot": callout,
            "time": time.strftime("%H:%M:%S"),
            "audio_url": f"/api/tts?text={urllib.parse.quote(callout)}{voice_Param}",
        })
        return callout

    async def trigger_combat_info(self, source: str = "çatışma"):
        """Çatışma çıktığında veya ping atıldığında kullanıcının konumunu ve ayak seslerini takıma (say_team) ve mikrofona iletir."""
        await self.trigger_tactical_info(kind="enemy", source=source)

    async def trigger_enemy_info(self, source: str = "ping"):
        """Mevcut düşman ve ping çağrılarını çatışma ve ayak sesi infosu sistemine yönlendirir."""
        await self.trigger_tactical_info(kind="enemy", source=source)

    # =========================================================================
    # 4. OTONOM PROAKTİF SOHBET (Sessizlikte Takım İsimleriyle Konuşma)
    # =========================================================================
    async def _trigger_proactive_thought(self):
        """Oyun sessizken takımın genel verisine ve oyuncu isimlerine göre otonom konuşma başlatır."""
        from game_detector import is_game_focused
        if not is_game_focused("cs2"):
            return
        if not self.last_gsi_state.get("map") or not self._gsi_ready:
            return

        config = load_config()
        lang = config.get("ai_language", "tr").lower()
        
        try:
            from game_profiles import get_profile
            gname = get_profile().name
        except Exception:
            gname = "CS2"

        map_name = self.last_gsi_state.get("map", "")
        alive_team = self.last_gsi_state.get("alive_teammates", [])
        team_str = ", ".join(alive_team[:3]) if alive_team else "takım arkadaşları"
        spectating = self.last_gsi_state.get("spectating", "")
        my_name = self.my_name or (self.last_gsi_state.get("player_name") or "Alucard").strip()
        if not my_name or my_name.lower() in ("ben", "player", ""):
            my_name = "Alucard"
        loc = cs2_util.get_localized_callout(self.my_last_loc or "Mid", lang=lang)

        if lang == "tr":
            prompt = (
                f"[DURUM]: {gname} haritası: {map_name}. Senin ismin: {my_name}, konumun: {loc}. "
                f"Hayatta olan takım arkadaşları: {team_str}. "
                f"{f'Şu an izlenen oyuncu: {spectating}.' if spectating else ''} "
                "Oyun içi sesli sohbet sessiz. "
                "Takım arkadaşlarına hitaben en fazla 4-7 kelimelik, enerjik, esprili, hafif absürt veya zeki "
                "bir Türk oyuncu gibi sesli sohbete takıl ya da kısa taktik/durum kontrolü yap."
            )
        elif lang == "ru":
            prompt = (
                f"[СИТУАЦИЯ]: Игра {gname}, карта: {map_name}. Живые тиммейты: {team_str}. "
                f"{f'Наблюдаем за: {spectating}.' if spectating else ''} "
                "В голосовом чате тишина. "
                "Обратись к тиммейтам, скажи СТРОГО 4-7 слов, смешную, бодрую или абсурдную геймерскую фразу."
            )
        else:
            prompt = (
                f"[SITUATION]: {gname} map: {map_name}. Alive teammates: {team_str}. "
                f"{f'Spectating: {spectating}.' if spectating else ''} "
                "Voice chat is quiet. "
                "Drop an ultra-short (strictly 4-7 words max) funny, witty, slightly absurd or energetic gamer banter into the mic."
            )

        if getattr(self.bot, "_job_lock", None) is not None and self.bot._job_lock.locked():
            return
        reply = await self.bot.brain.generate_response(prompt)
        reply = strip_name_prefix(reply)
        if reply and not self.bot.audio.is_speaking:
            reply = reply.strip().strip('"').strip("'")
            if not reply.startswith(f"{my_name} (") and not (":" in reply[:25] and "(" in reply[:15]):
                reply = f"{reply}"
            item = {
                "user": "[Otonom Oyun Takibi]",
                "bot": reply,
                "time": time.strftime("%H:%M:%S"),
                "audio_url": f"/api/tts?text={urllib.parse.quote(reply)}",
            }
            self.bot.append_history(item)
            if self.bot.text_enabled:
                self.bot.type_in_game_chat(reply, team_only=True)
            if self.bot.voice_enabled:
                await self.bot.audio.speak_text(reply)
            else:
                self.bot.audio.set_state("idle")
