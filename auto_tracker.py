import re
import time
import os
import io
import asyncio
import threading
import urllib.parse
import attitude
import dialogue
import languages
from conversation_analysis import decide_reply, template
import tone as tone_mod
from calibration import recorder as calib
from match_summary import MatchReport
from people_memory import people
from typing import Optional, Dict, Any, List, Set, Iterable
import numpy as np
import sounddevice as sd
import soundfile as sf
from config import load_config
import cs2_util
import cs2_context
import cs2_gameplay
import identity
import player_names
from cs2_util import find_cs2_console_log, note_speaker, strip_name_prefix
from cs2_context import has_word, is_flame


def _without_nulls(value: Any) -> Any:
    """GSI'da boş (null) alan yok sayılır; tek bir null bütün paketi düşürüyordu."""
    if isinstance(value, dict):
        return {k: _without_nulls(v) for k, v in value.items() if v is not None}
    return value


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
    # "Övgü" tonunu alan olaylar (geri kalanı "İnfo")
    PRAISE_EVENTS = {"SELF_KILL", "ROUND_WIN", "ROUND_LOSS", "FORM", "TEAMMATE_PRAISE"}
    # Takım sohbetine YAZILAN olaylar (geri kalanlar yalnızca sesli tepki)
    CHAT_EVENTS = {
        "RADAR", "BOMB_PLANTED", "BOMB_DROPPED", "BOMB_DEFUSING", "BOMB_DEFUSED",
        "CLUTCH", "MAN_ADVANTAGE", "MAN_DISADVANTAGE", "HIT_INFO",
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
        self.last_speech_time = time.time()
        self.last_comment_time = 0.0
        self.event_cooldown = 7.0         # Olaylar arası en az bekleme süresi (sn) (3.5 yerine 7.0)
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
        self._match_map: str = ""          # süren maç: harita, toplam skor, canlı oynandı mı
        self._match_total: int = 0
        self._match_live: bool = False
        self._played_match: bool = False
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
        # Takım arkadaşlarının sesli konuşması (oyun sesi loopback) -> yazıya çevir, cevap ver
        self._team_voice_threads: List[threading.Thread] = []
        # Kaynak başına durum: "game" = oyunun kendi sesi, "discord" = Discord sesi
        self.team_voice_status: Dict[str, Dict[str, Any]] = {
            src: {"running": False, "device": "", "error": "", "mode": "", "segments": 0,
                  "last_text": "", "last_reply": "", "frame": {}}
            for src in ("game", "discord")
        }
        self._team_voice_last_reply: float = 0.0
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
        self.losses_us: int = 0
        self.losses_them: int = 0
        self._won_last: Optional[bool] = None
        self._coach_round: Any = None
        self._last_ammo_hint: float = 0.0

        # Sabit Oyuncu & Takım Kimliği (İzleyici ve ölüm durumlarında karışıklığı önler)
        self.my_steamid: str = ""
        self.my_name: str = ""  # gerçek ad GSI ya da ayarlardan gelir; yer tutucu ad "ben" sayılmaz
        self.my_team: str = ""
        self._last_flashed: int = 0
        self._last_burning: int = 0
        self._last_round_kills: int = 0
        self._last_round_killhs: int = 0

        # Mermi/hasar takibi ve performans övgüsü (praise.py)
        from praise import ShotTracker, PraiseWriter
        self.shots = ShotTracker()
        self.praise = PraiseWriter()
        self._round_praise: int = 0          # bu el söylenen övgü sayısı (gevezeliği sınırlar)
        self._last_mate_praise: float = 0.0
        self._match_rounds: int = 0
        self._match_dmg: int = 0
        self._round_dmg: int = 0
        self._kill_streak_rounds: int = 0    # üst üste kill alınan el
        self._form_summary_round: int = 0
        self._form_round_done: Any = None
        self.match_report = MatchReport()
        self._team_voice_busy = False
        self.chat_error = ""   # son sohbet cevabı hatası (panel teşhisi)
        self.last_match_summary: Optional[Dict[str, Any]] = None
        self._last_map_phase: str = ""
        # Takım morali: kısa sürede birden çok sinirli takım mesajı -> bir kez sakinleştir
        self._neg_team: List[float] = []
        self._last_morale: float = 0.0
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
        self.wait_stopped(1.0)   # kapat-aç hızlı yapılırsa eski döngüler durmadan yenisi başlayıp her şeyi iki kez yapmasın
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
        self._team_voice_threads = [
            threading.Thread(target=self._team_voice_loop, args=(src,), daemon=True, name=f"voice-{src}")
            for src in ("game", "discord")
        ]
        for th in self._team_voice_threads:
            th.start()
        print("[*] Gelişmiş Canlı Takip, VAD & CS2 Sohbet Takipçisi Başlatıldı!")

    def stop(self):
        self.is_running = False
        self._stop_event.set()
        print("[*] Canlı Takip Durduruldu.")

    def wait_stopped(self, timeout: float = 1.5) -> None:
        """Döngüler bitene kadar (en çok timeout sn) bekler; açık mikrofonla kapanan uygulama çökebiliyor."""
        end = time.monotonic() + timeout
        for name in ("_thread", "_chat_thread", "_radar_thread", "_footstep_thread"):
            th = getattr(self, name, None)
            if th and th is not threading.current_thread() and th.is_alive():
                th.join(max(0.0, end - time.monotonic()))
        for th in getattr(self, "_team_voice_threads", None) or []:
            if th is not threading.current_thread() and th.is_alive():
                th.join(max(0.0, end - time.monotonic()))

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
                    # Bot konuşuyorsa ya da kullanıcı bas-konuş ile kayıt yapıyorsa VAD susar
                    if self.bot.audio.is_speaking or getattr(self.bot.audio, "is_recording", False):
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
    def _clear_radar_observations(self):
        """Geçersiz ekran verisini canlı düşman bilgisi olarak saklama."""
        had_visible = self.is_enemy_on_radar or bool(self.radar_enemies)
        self._radar_tracker.reset()
        self.radar_enemies = []
        self.last_radar_enemy_loc = ""
        self.last_radar_enemy_time = 0.0
        self.is_enemy_on_radar = False
        self._last_broadcast_radar_loc = ""
        if had_visible:
            self.bot._broadcast({"type": "radar_enemy_spotted", "loc": "", "visible": False})

    def _radar_loop(self):
        """Radarı ~7 Hz tarar. Mikrofon döngüsünden bağımsızdır; hata olsa da ölmez."""
        from cs2_radar_scanner import radar_scanner
        from game_detector import is_game_focused
        cfg_cache: Dict[str, Any] = {}
        cfg_ts = 0.0
        was_visible = False
        observation_context = None
        while not self._stop_event.is_set():
            try:
                now = time.time()
                if now - cfg_ts > 2.0:
                    cfg_cache = load_config()
                    cfg_ts = now
                if cfg_cache.get("active_game") != "cs2" or not cfg_cache.get("radar_enabled", True):
                    self._clear_radar_observations()
                    was_visible = False
                    self._stop_event.wait(1.5)
                    continue
                if not is_game_focused("cs2"):
                    self._clear_radar_observations()
                    was_visible = False
                    self._stop_event.wait(0.6)
                    continue
                phase = self.last_gsi_state.get("phase", "")
                alive = self.last_gsi_state.get("health", 100) > 0
                if self._gsi_ready and (not alive or phase in ("freezetime", "over", "gameover", "warmup")):
                    self._clear_radar_observations()
                    was_visible = False
                    self._stop_event.wait(0.4)
                    continue

                context = (self.last_gsi_state.get("map"), self.last_gsi_state.get("round"))
                if context != observation_context:
                    self._clear_radar_observations()
                    was_visible = False
                    observation_context = context
                lang = (cfg_cache.get("ai_language") or "tr").lower()
                res = radar_scanner.scan(
                    map_name=self.last_gsi_state.get("map", ""),
                    player_pos=self.my_last_position or self.last_gsi_state.get("position", ""),
                    player_forward=self.my_forward,
                    lang=lang,
                )
                if res.get("ok") and not res.get("noisy"):
                    # Ham noktalar -> kareler arası takip -> yalnızca doğrulanmış, bölgesi sabit düşmanlar
                    if res.get("enemies"):
                        calib.log("radar", map=self.last_gsi_state.get("map", ""), radar_px=res.get("radar_px"),
                                  units_per_px=res.get("units_per_px"), my_pos=self.my_last_position, my_fwd=self.my_forward,
                                  enemies=[{k: e.get(k) for k in ("dist_units", "dist_label", "dir", "loc_en", "world", "px", "area")}
                                           for e in res["enemies"]])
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
                else:
                    self._clear_radar_observations()
                    was_visible = False
            except Exception as e:
                self._clear_radar_observations()
                was_visible = False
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

    # =========================================================================
    # TAKIM ARKADAŞLARININ SESİ (oyun sesi -> konuşma parçası -> yazı -> cevap)
    # =========================================================================
    # Kaynak -> (açma anahtarı, işlem adları)
    DISCORD_EXES = ["Discord.exe", "DiscordPTB.exe", "DiscordCanary.exe"]

    def _voice_source_exes(self, src: str) -> List[str]:
        if src == "discord":
            return self.DISCORD_EXES
        try:
            from game_profiles import get_profile
            return [e for e in (get_profile().processes or []) if e]
        except Exception:
            return []

    def _team_voice_loop(self, src: str = "game"):
        """Bir ses kaynağını (oyun ya da Discord) dinler. Yalnızca o uygulamanın sesi yakalanır
        (Windows işlem loopback'i); oyun için bu desteklenmezse kulaklık loopback'ine düşülür."""
        from footstep_detector import LoopbackCapture
        from process_loopback import ProcessLoopbackCapture, find_root_pid
        from voice_listener import SpeechSegmenter, to_wav16k
        import psutil
        key = "team_voice_discord" if src == "discord" else "team_voice_listen"
        status = self.team_voice_status[src]
        cap = None
        seg = None
        pid = None
        cfg: Dict[str, Any] = {}
        cfg_ts = 0.0
        pid_ts = 0.0
        tts_end = 0.0
        backoff = 2.0

        def _close():
            nonlocal cap, pid
            if cap:
                cap.close()
                cap = None
            pid = None
            status["running"] = False

        while not self._stop_event.is_set():
            try:
                now = time.time()
                if now - cfg_ts > 2.0:
                    cfg = load_config()
                    cfg_ts = now
                    if seg is not None:
                        seg.update_config(cfg)
                if not cfg.get(key, False):
                    _close()
                    self._stop_event.wait(1.5)
                    continue
                # Uygulama kapandıysa/yeniden açıldıysa yakalayıcıyı yenile
                if cap is not None and pid and now - pid_ts > 3.0:
                    pid_ts = now
                    if not psutil.pid_exists(pid):
                        print(f"[*] Ses kaynağı kapandı ({src}), yeniden aranacak")
                        _close()
                if cap is None:
                    if (cfg.get("stt_engine") or "local").lower() == "local":
                        import local_stt
                        local_stt.ensure_loading()   # ilk cümle gelmeden model hazır olsun
                    exes = self._voice_source_exes(src)
                    pid = find_root_pid(exes) if exes else None
                    if not pid:
                        name = "Discord" if src == "discord" else "Oyun"
                        status.update(running=False, error=f"{name} çalışmıyor", device="", mode="")
                        self._stop_event.wait(3.0)
                        continue
                    label = "Discord" if src == "discord" else exes[0]
                    try:
                        cap = ProcessLoopbackCapture(pid, label)
                        cap.open()
                        status["mode"] = "process"
                    except Exception as e:
                        cap = None
                        if src == "discord":
                            # Discord'u ayırmanın başka yolu yok: kulaklığın tamamını dinlemek oyunu da karıştırır
                            status.update(running=False, error=str(e))
                            print(f"[!] Discord sesi yakalanamadı: {e}")
                            self._stop_event.wait(backoff)
                            backoff = min(30.0, backoff * 2)
                            continue
                        print(f"[!] Oyun sesi ayrı yakalanamadı ({e}); kulaklığın tamamı dinlenecek")
                        try:
                            cap = LoopbackCapture(device_hint=cfg.get("footstep_device_name"),
                                                  fallback_names=[cfg.get("headset_device_name") or ""])
                            cap.open()
                            status["mode"] = "device"
                        except Exception as e2:
                            cap = None
                            status.update(running=False, error=str(e2))
                            self._stop_event.wait(backoff)
                            backoff = min(30.0, backoff * 2)
                            continue
                    backoff = 2.0
                    pid_ts = now
                    seg = SpeechSegmenter(cap.sample_rate, cfg)
                    status.update(running=True, error="", device=cap.device_name)
                    print(f"[*] Ses dinleniyor ({src}): {cap.device_name} [{status['mode']}]")

                block = cap.read(0.5)
                if block is None:
                    continue
                now = time.time()
                # Bot konuşurken / bas-konuş kaydı sürerken dinleme (yankı ve kendi sesimiz)
                if self.bot.audio.is_speaking or getattr(self.bot.audio, "is_recording", False):
                    tts_end = now
                if now - tts_end < float(cfg.get("team_voice_tts_tail", 1.0)):
                    seg.reset()
                    continue
                mono = block.mean(axis=1) if block.ndim > 1 else block
                for piece in seg.push(mono):
                    status["segments"] += 1
                    if self.loop:
                        wav = to_wav16k(piece, seg.sr)
                        asyncio.run_coroutine_threadsafe(self._handle_team_voice(wav, src), self.loop)
                status["frame"] = seg.last_frame
            except Exception as e:
                status["error"] = str(e)
                print(f"[!] Ses dinleme döngüsü hatası ({src}): {e}")
                _close()
                self._stop_event.wait(2.0)
        _close()

    async def _handle_team_voice(self, wav: bytes, src: str = "game"):
        """Takım arkadaşının (oyun ya da Discord) konuşmasını yazıya çevirir ve gerekirse cevaplar."""
        from voice_listener import looks_like_echo
        cfg = load_config()
        lang = (cfg.get("ai_language") or "tr").lower()
        try:
            text = await asyncio.to_thread(self.bot.audio.transcribe_wav_bytes, wav, True)  # her dilde konuşabilirler
        except Exception as e:
            print(f"[!] Takım sesi yazıya çevrilemedi: {e}")
            return
        from conversation_analysis import is_stt_hallucination
        from voice_listener import is_game_radio
        text = (text or "").strip()
        from conversation_analysis import analyze_message
        drop = ("anlaşılmadı" if not text else
                # tek kelime çoğunlukla gürültü; "hello?" ya da "thanks" ise gerçek sözdür
                "tek kelime" if len(text.split()) < 2 and analyze_message(text)["intent"] not in ("greeting", "question", "thanks", "quiet_request") else
                "gürültü" if is_stt_hallucination(text) else
                "oyun telsizi" if src == "game" and is_game_radio(text) else "")
        if drop:
            calib.log("voice_skip", src=src, reason=drop, text=text)
            return
        recent_bot = [h.get("bot", "") for h in self.bot.chat_history[-6:]]
        if looks_like_echo(text, recent_bot):
            return
        status = self.team_voice_status.get(src) or self.team_voice_status["game"]
        source_tag = "discord" if src == "discord" else "team"
        status["last_text"] = text
        now = time.time()
        if (self.bot.audio.is_speaking or self._team_voice_busy
                or now - self._team_voice_last_reply < float(cfg.get("team_voice_cooldown", 6.0))):
            # Cevap vermesek de duyulanı panele yaz (konuşma kaçmasın)
            self.bot.append_history({"user": text, "source": source_tag, "bot": "", "incoming_text": text, "time": time.strftime("%H:%M:%S")})
            calib.log("voice", src=src, seconds=round(max(0, len(wav) - 44) / 32000, 2), text=text, intent="", replied=False)
            return
        lock = getattr(self.bot, "_job_lock", None)
        if lock is not None and lock.locked():
            self.bot.append_history({"user": text, "source": source_tag, "bot": "", "incoming_text": text, "time": time.strftime("%H:%M:%S")})
            calib.log("voice", src=src, seconds=round(max(0, len(wav) - 44) / 32000, 2), text=text, intent="", replied=False)
            return
        self._team_voice_busy = True
        self.bot.last_heard_text = text
        people.note_heard("discord" if src == "discord" else "takım (ses)", text, "discord" if src == "discord" else "team")
        self.bot.audio.set_state("thinking")
        try:
            people.note_voice(self.VOICE_LABEL[src], text, analyze_message(text)["intent"], languages.detect(text) or "")
            reply_mode = cfg.get("reply_mode", "most")
            if src == "game" and len(text.split()) < 3:
                reply_mode = "selective"   # oyun sesinde iki kelimelik düz söz çoğunlukla bozuk tanımadır
            reply = strip_name_prefix(
                await self._voice_reply(text, lang, channel="discord" if src == "discord" else "team",
                                        reply_mode=reply_mode) or ""
            )
        except Exception as e:
            print(f"[!] Takım sesine cevap üretilemedi: {e}")
            reply = ""
        finally:
            self._team_voice_busy = False
        status["last_reply"] = reply
        if reply:
            self._team_voice_last_reply = time.time()   # yalnızca cevap verilince bekle: cevapsız söz sonrakini yutmasın
            people.note_reply(self.VOICE_LABEL[src], reply)
        print(f"[Ses: {src}] '{text}' -> '{reply}'")
        calib.log("voice", src=src, seconds=round(max(0, len(wav) - 44) / 32000, 2), text=text,
                  intent=analyze_message(text)["intent"], replied=bool(reply))
        self.match_report.note_voice(replied=bool(reply))
        if analyze_message(text)["intent"] == "frustration":
            self._note_team_mood()
        self.bot.append_history({
            "user": text, "source": source_tag, "bot": reply, "incoming_text": text, "time": time.strftime("%H:%M:%S"),
            "audio_url": f"/api/tts?text={urllib.parse.quote(reply)}" if reply else None,
        })
        if not reply:
            self.bot.audio.set_state("idle")
            return
        self.last_comment_time = time.time()
        # Sesli mesaja YALNIZCA sesle cevap (oyun sohbetine yazılmaz). Sesli cevap kapalıysa yalnızca panelde kalır.
        if self.bot.voice_enabled:
            await self.bot.audio.speak_text(reply)
        else:
            self.bot.audio.set_state("idle")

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
            name = e.get("loc") or " ".join(x for x in (e.get("dir"), e.get("dist_label")) if x) or {"en": "on radar", "ru": "на радаре"}.get(lang, "radarda")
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
        # Info net kalır: sonuna espri eklenmez (eski "absürt kuyruk" infoyu okunmaz yapıyordu)
        return core

    async def _emit(self, text: str, label: str, type_chat: bool = True, speak: bool = True):
        """Olay mesajını yazar/seslendirir. GSI isteğini veya radar thread'ini BLOKLAMAZ."""
        text = (text or "").strip()   # kendi cümlemiz: "Bomba kuruldu: A Site" önek sanılıp kesilmesin
        if not text:
            return
        critical = label in ("BOMB_TIMER", "DEATH_INFO", "RADAR", "RADAR (manuel)", "HIT_INFO") or label.startswith("BOMB")
        if not critical and time.time() < getattr(self, "_quiet_until", 0.0):
            print(f"[*] Susma isteği: '{label}' söylenmedi")
            return
        # Ton: övgü olayları "Övgü", diğerleri "İnfo" başlığının tonunu alır (bilgi değişmez)
        cfg_t = load_config()
        area = "praise" if label in self.PRAISE_EVENTS else "info"
        text = tone_mod.stylize(text, area, (cfg_t.get("ai_language") or "tr").lower(), tone_mod.tone_for(area, cfg_t))
        text = identity.drop_avoided(text, cfg_t)
        if not text:
            return
        self.last_comment_time = time.time()
        # TEK KANAL: info -> yazı, tepki/espri -> ses. Aynı cümle hem yazılıp hem söylenmez
        # ("both" modu config.output_mode ile geri açılabilir).
        do_type, do_speak = self.bot.deliver_mode("info" if type_chat else "talk")
        calib.log("emit", label=label, text=text, type_chat=type_chat, speak=speak)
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
    @staticmethod
    def _file_id(path) -> Any:
        try:
            st = os.stat(path)
            return (st.st_ino, st.st_ctime)
        except Exception:
            return None

    @staticmethod
    def _line_is_stale(line: str, max_age: float = 120.0) -> bool:
        """'11/28 20:31:40 ...' satırı max_age sn'den eskiyse True (yeni log baştan okunurken eski mesajlara cevap verme)."""
        m = re.match(r"^(\d{2})/(\d{2}) (\d{2}):(\d{2}):(\d{2})", line)
        if not m:
            return False
        import datetime as _dt
        now = _dt.datetime.now()
        try:
            ts = now.replace(month=int(m.group(1)), day=int(m.group(2)), hour=int(m.group(3)),
                             minute=int(m.group(4)), second=int(m.group(5)), microsecond=0)
        except ValueError:
            return False
        return (now - ts).total_seconds() > max_age

    def _chat_log_loop(self):
        """CS2 console.log dosyasını takip ederek oyun içi yazılı sohbet mesajlarını yakalar.

        Dosya AÇIK TUTULMAZ: her ~0,15 sn kısa süre açılıp yeni baytlar okunur ve kapatılır.
        (Açık tutulan tanıtıcı CS2'nin açılışta console.log'u silip yeniden oluşturmasını engelliyor,
        uygulama da eski dosyayı okumaya devam ediyordu: oyun sonradan açılınca hiçbir mesaj gelmiyordu.)
        Dosya değişince (yeni kimlik ya da küçüldü) baştan okunur; 2 dakikadan eski satırlar atlanır.
        """
        pos: Optional[int] = None
        fid: Any = None
        from_start = False
        pending = b""
        while not self._stop_event.is_set():
            try:
                log_file = find_cs2_console_log()
                if not log_file or not log_file.exists():
                    pos, fid = None, None
                    self._stop_event.wait(3.0)
                    continue
                st = os.stat(log_file)
                cur = (st.st_ino, st.st_ctime)
                if pos is None:                      # ilk görüş: yalnızca bundan sonrası
                    pos, fid, from_start = st.st_size, cur, False
                elif cur != fid or st.st_size < pos:  # CS2 yeniden açıldı: yeni ya da kesilmiş dosya
                    print("[*] CS2 console.log yenilendi, baştan okunuyor")
                    pos, fid, from_start, pending = 0, cur, True, b""
                if st.st_size > pos:
                    with open(log_file, "rb") as f:
                        f.seek(pos)
                        data = f.read(min(st.st_size - pos, 4 * 1024 * 1024))
                    pos += len(data)
                    pending += data
                    *lines, pending = pending.split(b"\n")  # son parça yarım satır olabilir: bekle
                    for raw in lines:
                        line = raw.decode("utf-8", errors="ignore").strip().lstrip("﻿")
                        if not line or (from_start and self._line_is_stale(line)):
                            continue
                        try:
                            self._handle_chat_log_line(line)
                        except Exception as e:
                            print(f"[!] Sohbet satırı işlenemedi: {e}")
                    continue  # okunacak daha çok veri olabilir
            except Exception:
                self._stop_event.wait(1.0)
                continue
            self._stop_event.wait(0.15)

    def _pop_echo(self, msg: str) -> bool:
        """Az önce botun yazdığı satır konsoldan geri mi geldi? Bir kez tüketilir; aynı sözü sonra yazan başkası duyulur."""
        from cs2_util import clean_for_cfg
        typed = getattr(self.bot, "_recent_typed_messages", None) or {}
        now, hit = time.time(), False
        for k in {msg.lower().strip(), clean_for_cfg(msg).lower().strip()}:
            hit = now - typed.pop(k, -1e9) < 15.0 or hit
        return hit

    def _handle_chat_log_line(self, line: str):
        """Konsol satırından gerçek oyuncu sohbetini ayıklar (CS2 Source 2 uyumlu)."""
        clean_line = re.sub(r'[\x00-\x1f\u200b-\u200f\u202a-\u202e]', '', line).strip()
        if not clean_line:
            return

        # Hizli filtre: Gercek sohbet kanali icermeyen hicbir satiri isleme
        chat_markers = (
            "[ALL]", "[TEAM]", "[CT]", "[T]", "[AT]", "[HERKES]", "[TAKIM]",
            "[ВСЕМ]", "[КОМАНДА]", "[КТ]", "[Т]",
            "(TEAM)", "(Terrorist)", "(Counter-Terrorist)",
            "[all]", "[team]", "[ct]", "[t]", "[at]", "[herkes]", "[takim]",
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
            r"^(?:(?:\*DEAD\*|\*SPEC\*|\[DEAD\]|\[SPEC\]|\*ÖLÜ\*|\[ÖLÜ\]|\[İZLEYİCİ\])\s*)?"
            r"(\[ALL\]|\[HERKES\]|\[TEAM\]|\[TAKIM\]|\[CT\]|\[AT\]|\[T\]|\[ВСЕМ\]|\[КОМАНДА\]|\[КТ\]|\[Т\]|"
            r"\(TEAM\)|\(Terrorist\)|\(Counter-Terrorist\))\s+"
            r"(.+)$",
            clean_line,
            re.IGNORECASE
        )
        if not m:
            return

        raw_channel = (m.group(1) or "").upper()
        is_enemy_or_all = raw_channel in ("[ALL]", "[HERKES]", "[ВСЕМ]")

        chat_body = m.group(2).strip()
        if ":" not in chat_body:
            return

        raw_sender, msg = chat_body.split(":", 1)
        # Sender temizliği: Dead etiketlerini, @ / ﹫ lokasyon ekini ve görünmez Unicode (LRM \u200e vb.) işaretleri temizle
        clean_sender = player_names.clean(raw_sender)
        parts_at = re.split(r'[@\ufe6b\uff20]', re.sub(r'[\u2000-\u206f\ufeff\ufffd]', '', raw_sender), maxsplit=1)
        sender_callout = parts_at[1].strip() if len(parts_at) > 1 else ""
        msg = msg.strip()

        if not clean_sender or not msg or len(msg) < 2:
            return
        note_speaker(clean_sender)

        # 4. Kendi adımızdan veya botun kendi yazdığı mesajlardan gelen satırları kesinlikle atla
        my_name = (self.my_name or self.last_gsi_state.get("player_name") or "Oyuncu").strip()
        my_name_lower = re.sub(r'[\u2000-\u206f\ufeff]', '', my_name).lower().strip()
        sender_lower = clean_sender.lower().strip()

        known_self = getattr(self, "_known_my_names", set()) | self._configured_names()
        if my_name_lower and my_name_lower != "oyuncu":  # yer tutucu ad başkasıyla eşleşmesin
            known_self.add(my_name_lower)
        self._known_my_names = known_self

        # Tam ad karşılaştırılır: "alucard" iken "al" ya da "car" adlı oyuncular da "ben" sanılıyordu
        me_cores = {player_names.core(k) for k in known_self if k}
        if player_names.core(clean_sender) in me_cores:
            self._pop_echo(msg)
            # CS2 konsolunda kendi takım mesajımızın yanında ﹫<Bölge> varsa canlı konum olarak kaydet!
            # CS2 bu adı OYUNUN dilinde yazar (ör. Türkçe CS2). Yalnızca tanınan bölgeyse,
            # dilden bağımsız anahtar olarak alınır; tanınmayan ad konum olarak kullanılmaz.
            canon = cs2_util.canonical_callout(sender_callout) if sender_callout else ""
            if canon:
                self.my_last_loc = canon
                self.last_gsi_state["loc"] = canon
            return

        if self._pop_echo(msg):
            return

        # Botun kendi mesajlarını yankı yapmasını önle
        if msg.lower().startswith(f"{my_name_lower} (") or msg.lower().startswith(f"{my_name_lower}:"):
            return

        if sender_lower in ("server", "host", "connected", "console", "cvar", "executing", "binding", "unknown"):
            return

        now = time.time()
        cfg = load_config()
        lang = (cfg.get("ai_language") or "tr").lower()
        source = "allchat" if is_enemy_or_all else "teamchat"
        # Her mesaj cevap beklenmeden panele düşer (eskiden cevap gelene kadar görünmüyordu)
        self.bot.append_history({"user": msg, "sender": clean_sender, "source": source, "bot": "",
                                 "incoming_text": msg, "time": time.strftime("%H:%M:%S")})

        # Türüne göre: cevaplanmayacaksa (sus, taktik callout, gürültü, rakiplerin kendi sohbeti) burada dur
        from conversation_analysis import decide_reply
        banter_ok = bool(cfg.get("enemy_banter_enabled", True))
        pre = decide_reply(msg, channel="all" if is_enemy_or_all else "team", lang=lang,
                           my_names=list(known_self | {my_name_lower}), banter_enabled=banter_ok,
                           reply_mode=cfg.get("reply_mode", "most"))
        if pre["intent"] == "quiet_request" and not is_enemy_or_all:
            self._team_quiet(now)  # takım "sus" dedi: 2 dk gereksiz yorum yok
        calib.log("chat", channel="all" if is_enemy_or_all else "team", intent=pre["intent"], mode=pre["mode"], text=msg)
        self.match_report.note_chat(replied=pre["mode"] != "none")
        self.match_report.note_person(clean_sender)
        mentioned = any(len(n) >= 3 and n in msg.lower() for n in known_self | {my_name_lower})
        skip = not mentioned and self._quiet_blocks(pre["intent"], now, all_chat=is_enemy_or_all)
        if not is_enemy_or_all and pre["intent"] == "frustration":
            # Takım toptan sinirliyken herkese ayrı ayrı "sakin ol" yazma: ya moral cümlesi ya dakikada bir teselli
            calmed = self._note_team_mood() or now - getattr(self, "_last_calm", 0.0) < 60.0
            if calmed and not mentioned:
                skip = True
            else:
                self._last_calm = now
        is_enemy_known = self._sender_is_enemy(clean_sender)
        people.note_message(clean_sender, msg, "all" if is_enemy_or_all else "team", is_enemy=is_enemy_known, intent=pre["intent"],
                            mentioned=mentioned,
                            lang=languages.detect(msg) or "")
        if skip:
            print(f"[Sohbet] susuluyor ({pre['intent']}) {clean_sender}: {msg}")
            return
        side = "enemy" if is_enemy_known else "team"
        if pre["mode"] == "none" and not self._foreign_wants_reply(msg, lang, clean_sender, pre, not is_enemy_or_all or banter_ok):
            print(f"[Sohbet] cevapsız ({'all' if is_enemy_or_all else 'takım'}, {pre['intent']}) {clean_sender}: {msg}")
            if pre["intent"] not in ("quiet_request", "noise", "tactical_info"):
                greet = people.greeting(clean_sender, lang, side)
                if greet and self.loop:  # cevaplık mesaj değil ama eski tanıdık: yalnızca selam ver
                    asyncio.run_coroutine_threadsafe(self._send_chat_reply(clean_sender, greet, is_enemy_or_all), self.loop)
            return

        # Soğuma OYUNCU BAŞINA (moda göre; laf atana yarısı) + KANAL BAŞINA flood engeli
        cd = float(cs2_context.mode_profile(self.game_mode)["chat_cooldown"])
        if pre["mode"] == "banter":
            cd *= 0.5
        last_by = getattr(self, "_last_chat_by", {})
        self._last_chat_by = last_by
        if now - last_by.get(sender_lower, 0.0) < cd:
            return
        last_ch = getattr(self, "_last_channel_reply", {})
        self._last_channel_reply = last_ch
        ch_gap = 3.5 if is_enemy_or_all else 1.0
        if now - last_ch.get(is_enemy_or_all, 0.0) < ch_gap:
            return
        last_by[sender_lower] = now
        last_ch[is_enemy_or_all] = now
        self._last_chat_time = now

        print(f"[Oyun İçi Chat Algılandı {'(All Chat)' if is_enemy_or_all else '(Takım)'}] {clean_sender}: {msg}")
        if self.loop:
            greet = people.greeting(clean_sender, lang, side)
            asyncio.run_coroutine_threadsafe(
                self._answer_chat(clean_sender, msg, is_enemy_or_all, greet), self.loop)

    def _team_quiet(self, now: float) -> None:
        if now >= getattr(self, "_quiet_until", 0.0):
            self._quiet_by_user = False   # kullanıcının kendi "bot sus" isteği sürüyorsa hafifletilmez
        self._quiet_until = max(getattr(self, "_quiet_until", 0.0), now + 120.0)

    def _quiet_blocks(self, intent: str, now: float, all_chat: bool = False) -> bool:
        """Susma süresinde bu söz cevapsız mı kalmalı?

        Kullanıcı "bot sus" dediyse bilgi isteği dışında hepsi. Takımdan biri "stfu" yazdıysa kendiliğinden konuşma durur
        ama soru, selam ve istek cevapsız kalmaz; rakiplerin okuduğu genel sohbeti de etkilemez.
        """
        if now >= getattr(self, "_quiet_until", 0.0) or intent == "info_request":
            return False
        if getattr(self, "_quiet_by_user", False):
            return True
        return not all_chat and intent not in ("question", "greeting", "drop_request", "help_request")

    async def _answer_chat(self, sender: str, msg: str, is_enemy_or_all: bool, greet: str) -> None:
        """Cevap hazırlanırken çıkan hata sessizce kaybolmasın: kalibrasyon kaydına ve panel teşhisine düşer."""
        try:
            await self._process_chat_message(sender, msg, is_enemy_or_all=is_enemy_or_all, greet=greet)
        except Exception as e:
            import traceback
            where = traceback.extract_tb(e.__traceback__)[-1]
            self.chat_error = f"{type(e).__name__}: {e} ({os.path.basename(where.filename)}:{where.lineno})"
            print(f"[!] Sohbet cevabı üretilemedi: {self.chat_error}")
            calib.log("error", where="chat_reply", text=msg, error=self.chat_error)

    # Oyun konuşanın adını vermiyor: ses kanalı tek kişi gibi hatırlanır
    VOICE_LABEL = {"game": "Takım sesi", "discord": "Discord sesi"}

    # Hazır cümle yerine AI'nin özgün cevap verdiği sosyal türler (info/silah/yardım hazır kalır: uydurma olmasın)
    FRESH_INTENTS = ("encouragement", "praise", "thanks", "frustration")

    # Özgün cevapta niyet kaymasın: övgüye laf sokma, sinirli arkadaşı daha da germe
    FRESH_HINTS = {
        "praise": {"tr": "Seni övdü: içten ve mütevazı teşekkür et, laf sokma.", "en": "They praised you: thank them warmly, no roasting.",
                   "ru": "Тебя похвалили: поблагодари тепло, без подколов."},
        "thanks": {"tr": "Sana teşekkür etti: samimi ve kısa karşılık ver.", "en": "They thanked you: answer warmly and briefly.",
                   "ru": "Тебя поблагодарили: ответь тепло и коротко."},
        "encouragement": {"tr": "Moral verdi: pozitif karşılık ver, sonraki ele motive et.", "en": "They cheered you up: stay positive about the next round.",
                          "ru": "Тебя подбодрили: ответь позитивно про следующий раунд."},
        "frustration": {"tr": "Morali bozuk ya da sinirli: sakinleştir, laf sokma.", "en": "They are tilted: calm them down, no roasting.",
                        "ru": "Он на нервах: успокой, без подколов."},
    }

    @staticmethod
    def _foreign_lang(text: str, lang: str) -> Optional[str]:
        if not load_config().get("multilingual_reply", True):
            return None
        return languages.foreign(text, lang)

    def _foreign_wants_reply(self, text: str, lang: str, who: str, decision: Dict[str, Any], allowed: bool = True) -> bool:
        """Yabancı dildeki mesaj normalde cevapsız kalacaksa da arada bir "şu dilde söyle" denir.
        Sus isteği, gürültü ve gerçek callout'a araya girilmez."""
        if not allowed or decision["intent"] in ("quiet_request", "noise", "tactical_info") or not self._foreign_lang(text, lang):
            return False
        return decision["mode"] != "none" or languages.asks.due(who)

    async def _foreign_reply(self, text: str, their: str, lang: str, who: str, decision: Dict[str, Any], *,
                             sender: str = "", facts: str = "", persona: str = "", friend: bool = False,
                             voice: bool = False, history=None, flame: bool = False, public: bool = False) -> str:
        """Karşıdakinin dilinde cevap + (arada bir) sistemin dilinde konuşma ricası."""
        reply = ""
        if decision["intent"] in ("info_request", "drop_request", "help_request"):
            # Bilgi/istek: AI konum ya da söz uydurmasın
            if their in languages.OWN_LANGS:
                loc = self.get_enemy_callout(lang=their)
                known = decision["intent"] == "info_request" and loc
                reply = template("info_known", their, loc=loc) if known else template(decision["intent"], their)
        else:
            try:
                reply = await asyncio.wait_for(self.bot.brain.reply_foreign(
                    text, their, sender=sender, facts=facts, persona=persona, flame=flame or decision["mode"] == "banter", public=public,
                    friend=friend, voice=voice, history=history, attitude=people.attitude_prompt(sender or who, "en")), timeout=7.0)
            except asyncio.TimeoutError:
                reply = ""
            if reply and (cs2_context.echoes(reply, text) or cs2_context.contains_slur(reply)):
                reply = ""
        if not voice:
            reply = cs2_context.humanize_chat(reply, their)
        ask = ""
        if languages.asks.due(who):
            ask = languages.ask_line(their, lang)
            languages.asks.mark(who)
        print(f"[Dil] {their} -> {lang}: '{text}' cevap='{reply}' rica='{ask}'")
        return languages.with_ask(reply, ask)

    def _sender_is_enemy(self, sender: str) -> Optional[bool]:
        """Rakiplik yalnızca allplayers takım bilgisiyle doğrulanır (all chat'e takım arkadaşı da yazabilir)."""
        for p in self.last_allplayers.values():
            if player_names.key(p.get("name") or "") == player_names.key(sender) and p.get("team"):
                return bool(self.my_team) and p.get("team") != self.my_team
        return None

    def _addressed_other_player(self, msg: str, sender: str, my_names: Iterable[str]) -> bool:
        """Mesaj bizi değil de allplayers'daki başka bir oyuncuyu açıkça adıyla hedef alıyorsa True."""
        low = (msg or "").casefold()
        if any(n and len(n) >= 3 and re.search(rf"(?<!\w){re.escape(n.casefold())}(?!\w)", low) for n in my_names):
            return False
        sender_key = player_names.key(sender)
        my_keys = {player_names.key(n) for n in my_names if n}
        for p in self.last_allplayers.values():
            pname = (p.get("name") or "").strip()
            pk = player_names.key(pname)
            if len(pname) < 3 or not pk or pk == sender_key or pk in my_keys:
                continue
            if re.search(rf"(?<!\w){re.escape(pname.casefold())}(?!\w)", low):
                return True
        return False

    async def _process_chat_message(self, sender: str, msg: str, is_enemy_or_all: bool = False, greet: str = ""):
        # Mikrofon konuşması işleniyorsa bekle (eskiden yazılı mesaj sessizce atılıyordu)
        for _ in range(30):
            if not self._busy:
                break
            await asyncio.sleep(0.1)
        config = load_config()
        lang = config.get("ai_language", "tr").lower()
        
        from conversation_analysis import decide_reply
        my_name = self.my_name or (self.last_gsi_state.get("player_name") or "Oyuncu").strip()
        my_names = [n for n in (getattr(self, "_known_my_names", set()) | self._configured_names() | {my_name.lower()}) if n and n != "oyuncu"]
        # Rakiplik yalnızca allplayers takım bilgisiyle doğrulanır: all chat'e takım arkadaşı da yazabilir.
        sender_is_enemy = self._sender_is_enemy(sender)
        decision = decide_reply(
            msg, channel="all" if is_enemy_or_all else "team", lang=lang,
            my_names=my_names,
            sender_is_enemy=sender_is_enemy, banter_enabled=bool(config.get("enemy_banter_enabled", True)),
            known={"enemy_loc": self.get_enemy_callout(lang=lang)}, reply_mode=config.get("reply_mode", "most"),
        )
        print(f"[Sohbet] {sender}: {msg} -> tür={decision['intent']} cevap={decision['mode']}")
        # ALL chat'te açıkça başka bir oyuncuya sorulan soru/bot suçlamasına üstümüze alınıp atlama
        if is_enemy_or_all and self._addressed_other_player(msg, sender, my_names):
            if decision["intent"] != "greeting":
                return
        is_friend = people.is_friend(sender)
        # Bot suçlaması yabancı dil yoluna girmeden önce yakalanır (yoksa AI "beep boop, speak Turkish pls" üretiyordu)
        if (
            is_enemy_or_all
            and not is_friend
            and sender_is_enemy is not False
            and cs2_context.is_bot_accusation(msg)
            and bool(config.get("enemy_banter_enabled", True))
            and (decision["mode"] != "none" or self._foreign_lang(msg, lang))
        ):
            if not self.rivals.allow_reply(sender):
                return   # karşıdaki de botsa sonsuz "bot musun" döngüsüne girme
            deflect_lang = self._foreign_lang(msg, lang) or lang
            if deflect_lang not in languages.OWN_LANGS:
                deflect_lang = lang
            reply = cs2_context.humanize_chat(cs2_context.bot_deflect(deflect_lang, msg), deflect_lang)
            await self._send_chat_reply(sender, reply, is_enemy_or_all)
            return
        # Evrensel oyun selamı/vedası ("gg wp everyone", "glhf"): yabancı dil "speak X pls" zinciri başlatma
        if decision["intent"] == "greeting" and decision["mode"] == "template" and re.search(r"\b(?:gg|ggwp|glhf|gl\s+hf|gg\s+wp)\b", msg, re.I):
            reply = cs2_context.humanize_chat(strip_name_prefix(decision["reply"]), lang)
            await self._send_chat_reply(sender, reply, is_enemy_or_all)
            return
        their = self._foreign_lang(msg, lang)
        if their and self._foreign_wants_reply(
                msg, lang, sender, decision, not is_enemy_or_all or bool(config.get("enemy_banter_enabled", True))):
            if not self.rivals.allow_reply(sender):
                return
            history = self.rivals.lines(sender) or people.history_pairs(sender, public=is_enemy_or_all)
            self.rivals.add_line(sender, sender, msg)
            reply = await self._foreign_reply(
                msg, their, lang, sender, decision, sender=sender, friend=is_friend, history=history,
                facts=cs2_context.chat_facts(self._ctx_for(sender, "en"), sender, "en"),
                flame=is_enemy_or_all and people.stage(sender) == "nemesis", public=is_enemy_or_all,
                persona=tone_mod.persona_for("banter" if is_enemy_or_all else "chat", config))
            if reply:
                self.rivals.add_line(sender, "me", reply)
            await self._send_chat_reply(sender, reply, is_enemy_or_all)
            return
        if decision["mode"] == "none":
            if greet and decision["intent"] not in ("quiet_request", "noise", "tactical_info"):
                await self._send_chat_reply(sender, greet, is_enemy_or_all)
            return
        stage = people.stage(sender)  # bu kişiye karşı tavrımız (maçlar arası hatırlanır)
        quick_reply = decision["reply"] if decision["mode"] == "template" else ""
        ready_reply = ""  # AI özgün cevap üretemezse kullanılacak hazır cümle
        if quick_reply and self._wants_fresh(decision, config):
            ready_reply, quick_reply = quick_reply, ""
        used_deflect = False
        if (
            not quick_reply
            and not ready_reply
            and is_enemy_or_all
            and not is_friend
            and sender_is_enemy is not False
            and cs2_context.is_bot_accusation(msg)
        ):
            quick_reply = cs2_context.bot_deflect(lang, msg)
            used_deflect = True
        if quick_reply:
            area = "banter" if is_enemy_or_all else "chat"
            quick_reply = tone_mod.stylize(quick_reply, "chat", lang, tone_mod.tone_for(area, config))
        # Kanlı bıçaklıysak sıradan lafına da iğneli cevap; kankaysak sataşması şaka sayılır
        flame = decision["mode"] == "banter" or (
            decision["mode"] == "ai" and is_enemy_or_all and stage == "nemesis" and bool(config.get("enemy_banter_enabled", True)))
        if stage == "close":
            flame = False

        if quick_reply:
            reply = quick_reply
        elif ready_reply and not self.rivals.allow_reply(sender):
            reply = ready_reply
        elif not ready_reply and not self.rivals.allow_reply(sender):
            if greet and decision["intent"] not in ("quiet_request", "noise", "tactical_info"):
                await self._send_chat_reply(sender, greet, is_enemy_or_all)
            return  # aynı kişiyle dakikada 4'ten fazla atışma yok (bot-bot döngüsü önlenir)
        else:
            ctx = self._ctx_for(sender, lang)
            # Genel sohbete takım içi sözler ve kişisel notlar girmez: rakip okur, üstelik adaş başka biri olabilir
            history = self.rivals.lines(sender) or people.history_pairs(sender, public=is_enemy_or_all)  # bu maç yoksa eski maçlar
            memory = people.context(sender, lang, public=is_enemy_or_all)  # tanıdık mı, eski konuşmalar, bu maçın akışı
            if greet:
                memory += {"en": "\nYou already greet them separately; don't greet again.",
                           "ru": "\nПриветствие уже отправлено, не здоровайся снова."}.get(lang, "\nSelamı ayrıca verdin, tekrar selam verme.")
            recalled = people.remembered(sender, msg, lang, dialogue.situation(msg) == "remember", public=is_enemy_or_all)
            if recalled:
                memory += {"tr": "\nHatırladıkların: ", "ru": "\nТы помнишь: "}.get(lang, "\nYou remember: ") + recalled
            spice = attitude.spice_for(stage, tone_mod.spice_for(config))
            if is_friend:
                flame = False  # ekip arkadaşına laf sokma, samimi cevap
            if not sender_is_enemy and spice == "spicy":
                spice = "normal"  # rakip doğrulanmadı / takım arkadaşı: bir kademe yumuşak

            async def _ask_ai(extra_note: str = "") -> str:
                if self._uses_local_brain():
                    mine, theirs = self._last_exchange(history, sender, lang)
                    return await self._converse(
                        msg, lang, persona=tone_mod.persona_for("banter" if is_enemy_or_all else "chat", config),
                        who="friend" if is_friend else "enemy" if sender_is_enemy else "all" if is_enemy_or_all else "team",
                        last_bot=mine, before=theirs, memory=recalled, mood=people.attitude_prompt(sender, lang),
                        facts=cs2_context.chat_facts(ctx, sender, lang) if flame else "", extra=extra_note,
                        styled=is_enemy_or_all)
                if flame:
                    system, user = cs2_context.build_banter_prompt(lang, sender, msg, ctx, history, bool(sender_is_enemy), spice)
                    if memory:
                        user = f"{user}\n{memory}"
                    if extra_note:
                        user = f"{user}\n{extra_note}"
                    try:
                        return await asyncio.wait_for(
                            self.bot.brain._complete(system, user, max_tokens=50, use_history=False), timeout=7.0)
                    except asyncio.TimeoutError:
                        return ""
                persona = tone_mod.persona_for("banter" if is_enemy_or_all else "chat", config)
                if (is_friend or not is_enemy_or_all) and persona == "grok" and (config.get("tone_chat") or "auto").lower() == "auto":
                    persona = "argo"  # takım arkadaşına veya kankaya durduk yere grok küfür tonu kullanma
                prompt = cs2_context.build_chat_reply_prompt(lang, sender, msg, ctx, is_enemy_or_all, is_friend, memory, persona=persona)
                if extra_note:
                    prompt = f"{prompt}\n{extra_note}"
                try:
                    return await asyncio.wait_for(
                        self.bot.brain.generate_response(
                            prompt,
                            persona=persona,
                            remember_as=f"{sender}{' (all)' if is_enemy_or_all else ''}: {msg}",
                            use_history=False,
                            allow_fallback=False,
                        ),
                        timeout=7.0,
                    )
                except asyncio.TimeoutError:
                    return ""

            raw_reply = await _ask_ai(self.FRESH_HINTS[decision["intent"]].get(lang, "") if ready_reply and stage not in ("nemesis", "tense") else "")
            reply = cs2_context.humanize_chat(strip_name_prefix(raw_reply or ""), lang)
            bad = bool(reply) and (
                cs2_context.echoes(reply, msg)
                or cs2_context.repeats_recent(reply)
                or cs2_context.contains_slur(reply)
            )
            if bad:
                retry_note = {
                    "tr": "Önceki cevabın tekrar veya uygunsuzdu; tamamen farklı, kısa ve doğal bir cevap yaz.",
                    "en": "Your last attempt echoed/repeated or had slurs; write a completely different short natural reply.",
                    "ru": "Прошлый вариант повторялся или был грубым; напиши совсем другой короткий ответ.",
                }.get(lang, "Write a completely different short natural reply.")
                raw2 = await _ask_ai(retry_note)
                reply2 = cs2_context.humanize_chat(strip_name_prefix(raw2 or ""), lang)
                if reply2 and not (cs2_context.echoes(reply2, msg) or cs2_context.repeats_recent(reply2) or cs2_context.contains_slur(reply2)):
                    reply = reply2
                else:
                    print(f"[Sohbet] tekrar/uygunsuz cevap atıldı: {reply!r}")
                    reply = ""
            if not reply and flame:
                reply = cs2_context.humanize_chat(cs2_context.offline_comeback(lang, sender, ctx), lang)
            if not reply and ready_reply:
                reply = tone_mod.stylize(ready_reply, "chat", lang, tone_mod.tone_for("chat", config))
            self.rivals.add_line(sender, sender, msg)
            if reply:
                self.rivals.add_line(sender, "me", reply)

        reply = cs2_context.humanize_chat(strip_name_prefix(reply), lang)
        if greet and not used_deflect and not flame and decision["intent"] not in ("quiet_request", "noise", "tactical_info"):
            greet = cs2_context.humanize_chat(greet, lang)
            if reply and greet.lower() not in reply.lower():
                reply = f"{greet}, {reply}"
            else:
                reply = reply or greet
        await self._send_chat_reply(sender, reply, is_enemy_or_all)

    async def _send_chat_reply(self, sender: str, reply: str, is_enemy_or_all: bool) -> None:
        """Yazılı mesaja yazılı cevap: panele ekler, açıksa oyun sohbetine yazar, kalıcı hafızaya kaydeder."""
        reply = identity.drop_avoided(reply, load_config())
        if reply:
            people.note_reply(sender, reply, channel="all" if is_enemy_or_all else "team")
            if is_enemy_or_all:
                # KARŞI TAKIM / ALL CHAT: Sadece yazılı mesajla All Chat'e gönder (say), ASLA seslendirme yapma / mikrofona basma!
                item = {"user": "", "sender": sender, "source": "allchat", "bot": reply,
                        "time": time.strftime("%H:%M:%S")}
                self.bot.append_history(item)
                if self.bot.text_enabled:
                    self.bot.type_in_game_chat(reply, team_only=False)
                calib.log("emit", label="CHAT_REPLY_ALL", text=reply, type_chat=True, speak=False)
            else:
                # TAKIM İÇİ CHAT: Hem takıma say_team yaz hem de sanal mikrofondan seslendir
                item = {"user": "", "sender": sender, "source": "teamchat", "bot": reply,
                        "time": time.strftime("%H:%M:%S")}
                self.bot.append_history(item)
                # Yazılı mesaja YALNIZCA yazıyla cevap (sesli söylenmez). Yazı kapalıysa cevap yalnızca panelde kalır.
                if self.bot.text_enabled:
                    self.bot.type_in_game_chat(reply, team_only=True)
                calib.log("emit", label="CHAT_REPLY_TEAM", text=reply, type_chat=True, speak=False)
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
            if hasattr(self.bot, "run_voice_command") and await self.bot.run_voice_command(text) is not None:
                return  # "bot ..." komutu: AI'ye gitmez, takıma söylenmez
            self.bot.last_heard_text = text
            config = load_config()
            lang = config.get("ai_language", "tr").lower()
            reply = await self._analyze_intent_and_reply(text, lang)

            item = {
                "user": text,
                "incoming_text": text, "source": "auto_speech",
                "bot": reply,
                "time": time.strftime("%H:%M:%S"),
                "audio_url": f"/api/tts?text={urllib.parse.quote(reply)}" if reply else None,
            }
            self.bot.append_history(item)

            reply = strip_name_prefix(reply)
            if reply:
                # Sesli konuşmaya YALNIZCA sesle cevap
                if self.bot.voice_enabled:
                    await self.bot.audio.speak_text(reply)
                else:
                    self.bot.audio.set_state("idle")
        except Exception as e:
            print(f"[Canlı Takip] Beklenmedik ses işleme hatası: {e}")
            self.bot.audio.set_state("idle")
        finally:
            self.bot.audio.set_state("idle")
            self._busy = False

    async def _analyze_intent_and_reply(self, text: str, lang: str) -> str:
        """Kullanıcının veya takım arkadaşının sözündeki niyeti anlayıp 5-8 kelimelik yanıt verir."""
        try:
            from game_profiles import get_profile, is_tactical_fps
            if not is_tactical_fps(get_profile()):
                return await self.bot.brain.generate_response(text)
        except Exception:
            pass
        return await self._voice_reply(text, lang, channel="team")

    def _wants_fresh(self, decision: Dict[str, Any], cfg: Dict[str, Any]) -> bool:
        return (bool(cfg.get("fresh_replies", True)) and decision["intent"] in self.FRESH_INTENTS
                and self.bot.brain.active_provider() != "offline")

    def _uses_local_brain(self) -> bool:
        brain = self.bot.brain
        return hasattr(brain, "converse") and brain.active_provider() == "local"

    async def _converse(self, msg: str, lang: str, **info) -> str:
        try:
            return await asyncio.wait_for(self.bot.brain.converse(msg, lang, **info), timeout=7.0)
        except asyncio.TimeoutError:
            return ""

    @staticmethod
    def _last_exchange(history, sender: str, lang: str) -> tuple:
        """Bu kişiyle son (benim sözüm, onun ondan önceki sözü). Arada benim cevabım yoksa ya da dil farklıysa boş."""
        import dialogue
        lines = list(history or [])
        if not lines or lines[-1][0] != "me":
            return "", ""
        mine = lines[-1][1]
        theirs = lines[-2][1] if len(lines) > 1 and lines[-2][0] != "me" else ""
        return tuple((dialogue.same_language([x], lang) or [""])[0] if x else "" for x in (mine, theirs))

    async def _voice_reply(self, text: str, lang: str, channel: str = "team", reply_mode: Optional[str] = None) -> str:
        """Duyulan konuşmaya türüne göre cevap: sus/taktik -> sessiz, övgü/teselli/istek -> hazır,
        soru/hitap -> AI. Hiçbir cevap konum/para uydurmaz."""
        my_name = self.my_name or (self.last_gsi_state.get("player_name") or "Oyuncu").strip()
        cfg = load_config()
        decision = decide_reply(
            text, channel=channel, lang=lang,
            my_names=[n for n in (getattr(self, "_known_my_names", set()) | self._configured_names() | {my_name.lower()}) if n and n != "oyuncu"],
            known={"enemy_loc": self.get_enemy_callout(lang=lang)},
            reply_mode=reply_mode or cfg.get("reply_mode", "most"),
        )
        print(f"[Ses] '{text}' -> tür={decision['intent']} cevap={decision['mode']}")
        if decision["intent"] == "quiet_request":
            self._team_quiet(time.time())  # "sus" dendi: 2 dk gereksiz yorum yok
        elif self._quiet_blocks(decision["intent"], time.time()):
            return ""
        their = self._foreign_lang(text, lang)
        if their and self._foreign_wants_reply(
                text, lang, self.VOICE_LABEL["discord" if channel == "discord" else "game"], decision):
            return await self._foreign_reply(text, their, lang, self.VOICE_LABEL["discord" if channel == "discord" else "game"], decision,
                                             persona=tone_mod.persona_for("chat", cfg), voice=True)
        if decision["mode"] == "none":
            return ""
        ready_reply = ""
        if decision["mode"] == "template":
            ready_reply = tone_mod.stylize(decision["reply"], "chat", lang, tone_mod.tone_for("chat", cfg))
            if not self._wants_fresh(decision, cfg):
                return ready_reply
        label = self.VOICE_LABEL["discord" if channel == "discord" else "game"]
        mood = people.attitude_prompt(label, lang)
        if self._uses_local_brain():
            last = self.__dict__.setdefault("_voice_last", {})
            theirs, mine, at = last.get(label, ("", "", 0.0))
            fresh = time.time() - at < 45.0   # konuşma sürüyorsa önceki sözlerle birlikte anlaşılır
            same = self._last_exchange([(label, theirs), ("me", mine)], label, lang) if fresh and mine else ("", "")
            reply = await self._converse(
                text, lang, persona=tone_mod.persona_for("chat", cfg), who="friend" if channel == "discord" else "team", voice=True,
                last_bot=same[0], before=same[1], mood=mood, styled=False,
                # takım sesi her maç başka insanlar (ve eski tanıma gürültüsü): yalnızca Discord grubunun geçmişi hatırlanır
                memory=people.remembered(label, text, lang) if channel == "discord" else "",
                extra=self.FRESH_HINTS[decision["intent"]].get(lang, "") if ready_reply else "")
            reply = reply or ready_reply
            if reply:
                last[label] = (text, reply, time.time())
            return reply
        flow = people.context("", lang)  # bu maçın konuşma akışı (yazılı + sesli)
        persona = tone_mod.persona_for("chat", cfg)
        if persona == "grok" and (cfg.get("tone_chat") or "auto").lower() == "auto":
            persona = "argo"  # takım sesine durduk yere toxic/küfür tonu kullanma
        if lang == "en":
            prompt = f"Teammate said in voice comms: '{text}'." + (f"\n({flow})" if flow else "") + "\nReply naturally in 4-8 words."
        elif lang == "ru":
            prompt = f"Тиммейт сказал в войсе: '{text}'." + (f"\n({flow})" if flow else "") + "\nОтветь естественно, 4-8 слов."
        else:
            prompt = f"Takım arkadaşın seslide şunu dedi: '{text}'." + (f"\n({flow})" if flow else "") + "\nDoğal ve kısa cevap ver (4-8 kelime)."
        if mood:
            prompt += f"\n{mood}"
        if ready_reply:
            prompt += "\n" + self.FRESH_HINTS[decision["intent"]].get(lang, "")
        try:
            return await asyncio.wait_for(
                self.bot.brain.generate_response(
                    prompt,
                    persona=persona,
                    remember_as=text,
                    use_history=False,
                    allow_fallback=not ready_reply,
                ),
                timeout=4.0 if ready_reply else 7.0,
            ) or ready_reply
        except asyncio.TimeoutError:
            return ready_reply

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

        data = _without_nulls(data)
        if not (data.get("map") or {}).get("name"):
            # Ana menü: maç verisi yok. Eskiden can=0 sanılıp takıma "Öldüm" yazılıyordu
            self._gsi_ready = False
            return

        from ai_brain import note_game_live
        note_game_live()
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
                known_self = getattr(self, "_known_my_names", set()) | self._configured_names()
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
        elif not self.my_steamid and (load_config().get("player_name") or "").strip():
            # Yedek: steamid yoksa ayarlardaki oyuncu adıyla ara
            wanted = load_config().get("player_name", "").strip().lower()
            for sid, p in allplayers.items():
                if wanted and wanted in p.get("name", "").lower():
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

        my_name = self.my_name or "Oyuncu"
        my_team = self.my_team or player_obj.get("team", "")

        # Mermi/hasar takibi için aktif silah ve el içi toplam hasar (yalnızca kendimiz)
        from praise import active_weapon
        my_weapon: Dict[str, Any] = {}
        my_round_dmg: Optional[int] = None
        if my_info or (is_local_player and not p_obj_spectarget and p_obj_hp > 0):
            src = my_info if my_info.get("weapons") else (player_obj if is_local_player else {})
            my_weapon = active_weapon(src.get("weapons"))
            rd = ((my_info.get("state") if my_info else player_obj.get("state")) or {}).get("round_totaldmg")
            my_round_dmg = rd if isinstance(rd, int) else None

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
                ct_l = int((map_info.get("team_ct") or {}).get("consecutive_round_losses") or 0)
                t_l = int((map_info.get("team_t") or {}).get("consecutive_round_losses") or 0)
                self.losses_us, self.losses_them = (t_l, ct_l) if is_t_side else (ct_l, t_l)
        except (TypeError, ValueError):
            pass
        # Kendi durumumuz ve silahlarımız (izlerken başkasınınkini kullanma)
        me_obj = my_info if my_info else (player_obj if (is_local_player and not p_obj_spectarget) else {})
        me_state = me_obj.get("state", {}) if me_obj else {}
        me_weapons = me_obj.get("weapons", {}) if me_obj else {}

        # Kullanıcının anlık konumunu, baktığı yönü (forward) ve callout bölgesini daima hafızaya kaydet
        p_forward = my_info.get("forward") or (player_obj.get("forward") if is_local_player else "") or ""
        if p_forward:
            self.my_forward = p_forward
        if me_obj and int(me_state.get("health") or 0) > 0:
            self._played_match = True   # yalnızca izlenen maç bizim maçımız olarak kaydedilmez

        if player_pos:
            self._note_own_movement(player_pos)
            self.my_last_position = player_pos
            # Dilden bağımsız anahtar saklanır; çıktıda seçili dile çevrilir
            loc_resolved = cs2_util.resolve_cs2_callout(map_name, player_pos, lang="canon")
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

        truth = [{"pos": e["position"], "hp": e["hp"]} for e in enemies if e.get("position") and e.get("hp", 0) > 0]
        if truth:
            calib.log("gsi_enemies", map=map_name, my_pos=player_pos, my_fwd=p_forward, enemies=truth)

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
        # Bomba konumu yalnızca GSI bomba pozisyonundan: bilinmiyorsa boş kalır
        # (eskiden kendi konumuna ya da "A Site"a düşüyordu -> yanlış bomba infosu)
        bomb_loc = ""
        if bomb_pos:
            bomb_loc = (
                cs2_util.resolve_bomb_site(map_name, bomb_pos, lang=lang)
                or cs2_util.resolve_cs2_callout(map_name, bomb_pos, lang=lang)
                or ""
            )
        elif bomb_state in ("planted", "defusing"):
            bomb_loc = self.last_gsi_state.get("bomb_loc", "") or ""
        round_phase = round_info.get("phase", "")
        win_team = round_info.get("win_team", "")
        map_name = map_info.get("name") or self.last_gsi_state.get("map", "")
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
            "loc": cs2_util.get_localized_callout(self.my_last_loc, lang=lang) if self.my_last_loc else "",
        }

        # 4. MAÇ BAŞLANGICI OTOMATİK SELAM
        phase_now = (map_info.get("phase") or "").lower()
        warmup = phase_now == "warmup"
        if self._is_new_match(map_name, phase_now, map_info):
            self._greet_done = set()
            self.last_match_summary = None      # "özet" artık bu maçı anlatır
            self._last_map_phase = ""
            self._form_round_done = None
            self._played_match = False
            self._neg_team = []
            self.rivals.reset()  # yeni maç: eski dalaşma hafızası silinir
            self._match_rounds = self._match_dmg = self._round_dmg = 0
            self.match_report.start(map_name, self.game_mode)
            people.start_match(map_name)
            self._kill_streak_rounds = 0
            self._form_summary_round = 0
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
                people.note_event(killer_info["name"], "killed_me")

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
                    "loc": cs2_util.get_localized_callout(self.my_last_loc, lang=lang) if self.my_last_loc else "—",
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
        # El bittiğinde (phase -> over) maç istatistiğine ekle (round sayacının ne zaman arttığından bağımsız)
        if round_phase == "freezetime" and last_phase != "freezetime":
            self._round_dmg = 0  # yeni el: hasar sayacı sıfır (round numarası geç değişse de)
        if my_round_dmg is not None and round_phase in ("live", "over"):
            # el içi hasar yalnızca artar; ölüm/izleme anında kaybolmasın diye en yüksek değer tutulur
            self._round_dmg = max(self._round_dmg, my_round_dmg)
        if round_phase == "over" and last_phase != "over" and self._played_match and not warmup:
            won_r = (win_team.lower() == my_team.lower()) if (win_team and my_team) else None
            self.match_report.on_round(round_kills, self._round_dmg, won_r, hs=round_killhs, side=my_team)
            self._checkpoint_match(lang, map_name)  # her el sonu kaydet: erken çıkışta da maç kaybolmaz
            self._match_rounds += 1
            self._match_dmg += self._round_dmg
            self._kill_streak_rounds = self._kill_streak_rounds + 1 if round_kills > 0 else 0
        if round_num != last_round_num:
            if round_phase != "over":
                self._round_dmg = 0
            self._round_praise = 0
            self.shots.reset_round()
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

        # Mermi/hasar takibi (kill değerlendirmesinden ÖNCE: aynı pakette atılan mermi sayılsın)
        if current_health > 0 and round_phase == "live" and (my_weapon or my_round_dmg is not None):
            self.shots.update(my_weapon, my_round_dmg, now)
            if my_round_dmg is not None:
                self._round_dmg = max(self._round_dmg, my_round_dmg)
        prev_enemies_alive = self.last_gsi_state.get("alive_enemies_count", 0)
        if round_phase == "live" and not self._first_blood_announced and len(alive_enemies) < prev_enemies_alive:
            self._first_blood_announced = True  # ilk kan oldu (genel duyuru yapılmaz, gevezelikti)
            first_kill_of_round = True
        else:
            first_kill_of_round = False

        # Bomba kuruldu/çözüldü haberi bekleme süresine ya da izleme durumuna takılmaz (kaçarsa bir daha söylenmiyordu)
        bomb_news = mprof["bomb"] and bomb_state in ("planted", "defused") and last_b != bomb_state and not (
            bomb_state == "planted" and last_b == "defusing")

        # OLAY 1: KENDİ KILL'İMİZ (Multi-kill, Headshot ve Konum Farkındalıklı - Respawn sahte tetiklemesini önle)
        if current_health > 0 and last_h > 0 and current_kills > last_k and round_kills > self._last_round_kills:
            from praise import kill_praise_kind, WEAPON_LABEL
            shot = self.shots.on_kill()
            wname = my_weapon.get("name", "")
            facts = {
                "bullets": shot["bullets"],
                "hs": round_killhs > self._last_round_killhs,
                "weapon": wname,
                "round_kills": round_kills,
                "hp": current_health,
                "entry": first_kill_of_round and prev_enemies_alive >= 5,
            }
            kind = kill_praise_kind(facts)
            if not warmup:
                self.match_report.add_moment(kind)
            # Çoklu kill her zaman; diğer övgüler el başına en fazla 2 ve konuşmalar arası boşluk varsa
            if kind and (kind == "multi" or (self._round_praise < 2 and now - self.last_comment_time > 2.5)):
                event_text = self.praise.line(
                    kind, lang, k=round_kills, n=shot["bullets"], hp=current_health,
                    dmg=self._round_dmg, w=WEAPON_LABEL.get(wname, wname.upper()),
                )
                self._round_praise += 1
            else:
                event_text = ""  # sıradan kill: sessiz
            print(f"[*] Kill: mermi={shot['bullets']} hs={facts['hs']} silah={wname} el={round_kills} -> {kind or 'sessiz'}")
            action_type = "SELF_KILL"
        # OLAY 2: İZLEDİĞİMİZ TAKIM ARKADAŞININ VURUŞU VEYA ÖLÜMÜ
        elif is_spectating and not bomb_news and spectated_name and spectated_steamid and (now - self.last_comment_time > 3.0):
            last_spec_k = self.last_spectated_kills.get(spectated_steamid, spectated_kills)
            last_spec_hp = self.last_spectated_hp.get(spectated_steamid, 100)
            spec_hp = player_obj.get("state", {}).get("health", 0)
            loc_val = cs2_util.get_localized_callout(self.my_last_loc or "Mid", lang=lang)
            clean_spec_name = re.sub(r'\[.*?\]|\(.*?\)', '', spectated_name).strip() or spectated_name

            if spectated_kills > last_spec_k and now - self._last_mate_praise > 12.0:
                st = player_obj.get("state", {}) or {}
                mate_k = st.get("round_kills", 0) or 0
                prev_hs = getattr(self, "_last_mate_hs", {}).get(spectated_steamid, 0)
                mate_hs = (st.get("round_killhs", 0) or 0) > prev_hs
                kind = "mate_multi" if mate_k >= 2 else ("mate_hs" if mate_hs else None)
                if kind:
                    event_text = self.praise.line(kind, lang, name=clean_spec_name, k=mate_k)
                    action_type = "TEAMMATE_PRAISE"
                    self._last_mate_praise = now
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
        elif (round_phase == "freezetime" or (round_phase == "live" and last_phase == "freezetime")) and self._round_start_announced_round != round_num and cooled and mprof["round_start"] and config.get("round_start_money", False):
            self._round_start_announced_round = round_num
            if teammates:
                avg_m = (total_team_money + my_money) / (len(teammates) + 1)
            else:
                avg_m = my_money + my_equip
            loc_val = cs2_util.get_localized_callout(
                self.my_last_loc or ("T Spawn" if my_team == "T" else "CT Spawn"),
                lang=lang,
            )
            import random
            from fallback_pool import get_dynamic_round_start_speech
            rctx = cs2_gameplay.round_context(self.game_mode, int(round_num or 0), self.score_us, self.score_them)
            event_text, action_type = cs2_gameplay.round_start_call(
                lang, int(my_money or 0), my_team, rctx, self.losses_us, self.losses_them, self._won_last
            )
            # Sıradan full alım elinde bazen harita taktiği (ekonomi söylenecek kadar ilginç değil)
            plain_full = action_type == "ROUND_START_FULL" and not (
                rctx.get("last_of_half") or rctx.get("match_point_us") or rctx.get("match_point_them")
            ) and cs2_gameplay.enemy_econ(rctx, self.losses_them, None) == ""
            if not event_text or (plain_full and random.random() < 0.5):
                event_text, action_type = get_dynamic_round_start_speech(
                    map_name=map_name,
                    team=my_team,
                    lang=lang,
                    name=my_name,
                    loc=loc_val,
                    round_num=int(round_num or 0) + 1,  # map.round 0'dan başlar; havuz 1-tabanlı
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
        elif mprof["bomb"] and bomb_state == "dropped" and last_b != "dropped" and cooled and bomb_loc and ("ct" in my_team.lower()):
            from fallback_pool import BOMB_DROPPED_POOL, pick_event_phrase
            event_text = pick_event_phrase(BOMB_DROPPED_POOL, lang, loc=bomb_loc)
            action_type = "BOMB_DROPPED"
        elif mprof["bomb"] and bomb_state == "defusing" and last_b != "defusing" and cooled and bomb_loc:
            is_t = "t" in my_team.lower() and "c" not in my_team.lower()
            from fallback_pool import BOMB_DEFUSING_T_POOL, BOMB_DEFUSING_CT_POOL, pick_event_phrase
            def_pool = BOMB_DEFUSING_T_POOL if is_t else BOMB_DEFUSING_CT_POOL
            event_text = pick_event_phrase(def_pool, lang, loc=bomb_loc)
            action_type = "BOMB_DEFUSING"
        elif bomb_news and bomb_state == "planted":
            import random
            from fallback_pool import BOMB_PLANTED_POOL
            team_key = "t" if ("t" in my_team.lower() and "c" not in my_team.lower()) else "ct"
            if bomb_loc:
                loc_val = cs2_util.get_localized_callout(bomb_loc, lang=lang)
                pool = BOMB_PLANTED_POOL.get(team_key, BOMB_PLANTED_POOL["ct"]).get(lang, BOMB_PLANTED_POOL["ct"]["tr"])
                template = random.choice(pool)
                try:
                    event_text = template.format(name=my_name, loc=loc_val)
                except Exception:
                    event_text = template.replace("{name}", my_name).replace("{loc}", loc_val)
            else:
                # Site bilinmiyor (normal maçta GSI bomba konumu göndermez): yanlış site söyleme
                event_text = {"en": "Bomb planted!", "ru": "Бомба установлена!"}.get(lang, "Bomba kuruldu!")
            tip = cs2_context.bomb_site_tip(map_name, my_team, bomb_loc, lang) if bomb_loc else ""
            if tip:
                event_text = tip  # haritaya özel retake / post-plant planı genel cümleden daha işe yarar
            elif not bomb_loc and cs2_gameplay.side_key(my_team) == "CT":
                # Konum bilinmiyor: kendi yerimizi bomba yeri diye söyleme
                event_text = {"tr": "Bomba kuruldu, site belli değil; sese ve radara göre birlikte dönün.",
                              "en": "Bomb's down, site unknown; rotate together on sound and radar.",
                              "ru": "Бомба заложена, плент неизвестен; крутимся вместе по звуку и радару."}.get(lang, "")
            if cs2_gameplay.side_key(my_team) == "CT" and current_health > 0:
                has_kit = bool(me_state.get("defusekit"))
                kit_txt = {"tr": ("Kitim var, ben açarım." if has_kit else "Kitim yok."),
                           "en": ("I have a kit, I'll defuse." if has_kit else "No kit on me."),
                           "ru": ("Кит есть, я дефузю." if has_kit else "Кита нет.")}.get(lang, "")
                event_text = f"{event_text} {kit_txt}".strip()
            action_type = "BOMB_PLANTED"
        elif bomb_news and bomb_state == "defused":
            import random
            from fallback_pool import BOMB_DEFUSED_POOL
            loc_val = cs2_util.get_localized_callout(bomb_loc, lang=lang) if bomb_loc else ""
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
            # Her el sonu teselli/kutlama cümlesi gevezelikti: yalnızca oyuncunun eli iyiyse konuşur
            if won and (round_kills >= 2 or self._round_dmg >= 200):
                event_text = self.praise.line("round_mvp", lang, k=round_kills, dmg=self._round_dmg)
                action_type = "ROUND_WIN"
            elif not won and self._round_dmg >= 200:
                event_text = self.praise.line("round_loss_dmg", lang, dmg=self._round_dmg)
                action_type = "ROUND_LOSS"

        if not event_text and current_health > 0:
            from praise import engagement_praise_ok
            eng = self.shots.pop_finished_engagement(now)
            if eng and engagement_praise_ok(eng["bullets"], eng["dmg"]):
                event_text = self.praise.line("efficient_hit", lang, n=eng["bullets"], dmg=eng["dmg"])
                action_type = "HIT_INFO"
        if round_phase == "freezetime" and self._form_round_done != round_num and self._match_rounds:
            from praise import form_kind
            self._form_round_done = round_num
            adr = round(self._match_dmg / max(1, self._match_rounds)) if self._match_dmg > 0 else 0
            fk = form_kind(self._match_rounds, current_kills, current_deaths, adr, self._kill_streak_rounds, self._form_summary_round)
            if fk:
                if fk == "form_summary":
                    self._form_summary_round = self._match_rounds
                event_text = self.praise.line(fk, lang, r=self._kill_streak_rounds, k=current_kills, d=current_deaths, adr=adr)
                action_type = "FORM"

        # Ölünce takıma tek satır İŞE YARAR info yaz (cooldown'dan bağımsız: ölüm infosu kaçmamalı).
        # Yazı açıksa sesli ölüm tepkisi söylenmez (aynı anda hem ses hem yazı olmasın).
        just_died = current_health == 0 and last_h > 0
        if just_died and not warmup and mprof["death_info"] and self.bot.auto_mode and self.bot.text_enabled:
            if action_type == "DEATH":
                event_text = ""
            info = self._build_death_info(lang, killer_info, round_kills, len(alive_enemies) if allplayers else None, now)
            asyncio.create_task(self._emit(info, "DEATH_INFO", type_chat=True, speak=False))

        # BOMBA SAYACI: kurulunca zamanı kaydet, 10 sn kala takıma net uyarı
        if mprof["bomb"]:
            # Defuse iptali yeni bir kurulum değildir; çalışan sayacı yeniden başlatma.
            if bomb_state == "planted" and last_b not in ("planted", "defusing"):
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
                    line = cs2_context.bomb_timer_line(lang, my_team, 10, map_name, bomb_loc,
                                                       has_kit=bool(me_state.get("defusekit")) if current_health > 0 else None)
                    asyncio.create_task(self._emit(line, "BOMB_TIMER", type_chat=True, speak=current_health > 0))

        # El sonucu: bir sonraki elin ekonomi tahmini için
        if round_phase == "over" and last_phase != "over" and win_team and my_team:
            self._won_last = win_team.upper() == my_team.upper()

        # KILL SONRASI LAF SOKMA (all chat, moda ve kill türüne göre)
        my_kill_now = not warmup and current_health > 0 and last_h > 0 and current_kills > last_k and round_kills > self._last_round_kills
        if my_kill_now:
            aw = cs2_gameplay.active_weapon(me_weapons)
            flavor = cs2_gameplay.kill_flavor(
                aw.get("name", ""), aw.get("type", ""), int(me_state.get("flashed") or 0), int(me_state.get("smoked") or 0),
                current_health, round_killhs > self._last_round_killhs, round_kills, int(me_state.get("equip_value") or 0),
                cs2_gameplay.round_context(self.game_mode, int(round_num or 0), self.score_us, self.score_them),
            )
            self._maybe_kill_taunt(victim_name, lang, config, mprof, round_kills, round_killhs > self._last_round_killhs, now, flavor)

        # KİŞİSEL KOÇ (yalnızca HUD'a; takıma yazılmaz/söylenmez)
        if config.get("coach_hints_enabled", True) and current_health > 0 and me_state:
            if round_phase == "live" and last_phase == "freezetime" and mprof["economy"] and self._coach_round != round_num:
                self._coach_round = round_num
                rctx = cs2_gameplay.round_context(self.game_mode, int(round_num or 0), self.score_us, self.score_them)
                for hint in cs2_gameplay.buy_phase_hints(lang, my_team, me_state, me_weapons, rctx):
                    self.bot._broadcast({"type": "coach", "text": hint})
            elif round_phase == "live" and now - self._last_ammo_hint > 20.0:
                hint = cs2_gameplay.low_ammo_hint(lang, me_weapons)
                if hint:
                    self._last_ammo_hint = now
                    self.bot._broadcast({"type": "coach", "text": hint})

        self._last_flashed = current_flashed
        self._last_burning = current_burning
        self._last_round_kills = round_kills
        self._last_round_killhs = round_killhs
        if spectated_steamid:
            self.last_spectated_kills[spectated_steamid] = spectated_kills
            self.last_spectated_hp[spectated_steamid] = player_obj.get("state", {}).get("health", 0)
            self._last_mate_hs = getattr(self, "_last_mate_hs", {})
            self._last_mate_hs[spectated_steamid] = (player_obj.get("state", {}) or {}).get("round_killhs", 0) or 0
        self.last_allplayers = {sid: dict(p) for sid, p in allplayers.items()}
        if self.my_team and allplayers and people.match_id:  # aynı takımdakiler -> ekip arkadaşı adayı
            mates = [p.get("name", "") for sid, p in allplayers.items()
                     if p.get("team") == self.my_team and sid != my_steamid]
            people.note_teammates(mates)
            self.match_report.note_teammates(mates)
        self.last_gsi_state.update(snapshot)
        if my_info or (is_local_player and not p_obj_spectarget):
            self.match_report.note_stats(my_info.get("match_stats") if my_info else player_obj.get("match_stats", {}))
        map_phase = (map_info.get("phase") or "").lower()
        if map_phase == "gameover" and self._last_map_phase != "gameover" and not self.match_report.done:
            self.match_report.done = True
            if self._played_match:
                asyncio.create_task(self._publish_match_summary(lang, map_name))
        if map_phase:
            self._last_map_phase = map_phase

        self.bot._broadcast({
            "type": "gsi_update",
            "telemetry": {
                "health": current_health,
                "kills": current_kills,
                "deaths": current_deaths,
                "money": my_money,
                "bomb": bomb_state,
                "bomb_loc": bomb_loc,
                "loc": cs2_util.get_localized_callout(self.my_last_loc, lang=lang) if self.my_last_loc else "—",
                "radar_enemy": self.last_radar_enemy_loc if (now - self.last_radar_enemy_time < 5.0) else "",
                "team": my_team,
                "round": round_num,
                "phase": round_phase,
                "map": map_name,
                "spectating": spectated_name,
                "event": action_type or "LIVE",
                "mode": self.game_mode,
                "mode_label": cs2_context.mode_profile(self.game_mode)["label"].get(lang, self.game_mode),
                "map_label": cs2_context.map_display(map_name),
                "adr": round(self._match_dmg / self._match_rounds) if self._match_rounds else None,
                "score_us": self.score_us,
                "score_them": self.score_them,
                "bomb_left": round(max(0.0, 40.0 - (now - self._bomb_plant_time))) if self._bomb_plant_time and bomb_state in ("planted", "defusing") else None,
            },
        })

        if warmup:
            event_text = ""   # ısınmada övgü, laf ve info yok
        noise_level = (config.get("info_noise") or "minimal").lower()
        if noise_level == "minimal" and action_type in self.NOISY_EVENTS:
            event_text = ""  # gereksiz info (kör oldum, yanıyorum, hasar aldım...) susturuldu
        if event_text and self.bot.auto_mode and (bomb_news or not self.bot.audio.is_speaking):
            self.last_comment_time = now
            # Takım sohbetine yalnızca işe yarayan info yazılır; espri/tepki olayları sadece sesli
            type_chat = noise_level == "all" or action_type in self.CHAT_EVENTS or action_type.startswith("ROUND_START")
            asyncio.create_task(self._emit(event_text, action_type, type_chat=type_chat, speak=True))

    MORALE_LINES = {
        "tr": ["Beyler sakin, bir el sıfırlayalım; iletişim kısa ve net.", "Kafalar soğusun, birbirimize değil rakibe odak.",
               "Gerilmeyelim, sıradaki el toparlarız; info kısa olsun."],
        "en": ["Let's reset, short and clear comms.", "Cool heads, focus on them not each other.",
               "Deep breath, we get the next one; keep comms short."],
        "ru": ["Спокойно, перезапускаемся; коротко и по делу.", "Остынем, фокус на сопернике, не друг на друге."],
    }

    def _is_new_match(self, map_name: str, phase: str, map_info: Dict[str, Any]) -> bool:
        """Yeni maç mı? Yalnızca harita adına bakmak aynı haritadaki ikinci maçı öncekiyle birleştiriyordu."""
        try:
            total = sum(int((map_info.get(t) or {}).get("score") or 0) for t in ("team_ct", "team_t"))
        except (TypeError, ValueError):
            total = self._match_total
        new = bool(map_name) and (
            map_name != self._match_map
            or (self.match_report.done and phase in ("warmup", "live"))
            or total < self._match_total
            or (phase == "warmup" and self._match_live))
        if new:
            self._match_live = False
        self._match_map, self._match_total = map_name or self._match_map, total
        self._match_live = self._match_live or phase in ("live", "intermission", "gameover")
        return new

    def _note_team_mood(self) -> bool:
        """Takım sinirliyse (2 dk'da 3+ sinirli mesaj) 5 dk'da en fazla bir kez sakinleştirici cümle."""
        import random as _r
        now = time.time()
        self._neg_team = [t for t in self._neg_team if now - t < 120.0] + [now]
        if len(self._neg_team) < 3 or now - self._last_morale < 300.0:
            return False
        self._last_morale = now
        self._neg_team = []
        lang = (load_config().get("ai_language") or "tr").lower()
        line = _r.choice(self.MORALE_LINES.get(lang, self.MORALE_LINES["tr"]))
        self.bot._broadcast({"type": "morale", "level": "low"})
        print("[*] Takım morali düşük: sakinleştirme")
        if self.loop:
            asyncio.run_coroutine_threadsafe(self._emit(line, "MORAL", type_chat=True, speak=True), self.loop)
        return True

    def _save_history(self, data: Dict[str, Any], status: str) -> None:
        try:
            import match_history
            names = list(dict.fromkeys((data.get("teammates") or []) + (data.get("talked_to") or [])))
            data["friends"] = [n for n in names if people.is_friend(n)]
            match_history.save(data, match_id=self.match_report.match_id, status=status)
        except Exception as e:
            print(f"[!] Maç geçmişi kaydedilemedi: {e}")

    def _checkpoint_match(self, lang: str, map_name: str) -> None:
        """Maç sürerken el sonu ara kayıt (status=incomplete). Maç bitince 'finished' ile üzerine yazılır."""
        if self.match_report.done:
            return
        try:
            data = self.match_report.build(lang, self.score_us, self.score_them, cs2_context.map_display(map_name))
        except Exception as e:
            print(f"[!] Ara maç kaydı oluşturulamadı: {e}")
            return
        self._save_history(data, "incomplete")

    async def _publish_match_summary(self, lang: str, map_name: str) -> None:
        """Maç bitince panele özet kartı ve kısa sesli özet (övgü tonunda)."""
        try:
            data = self.match_report.build(lang, self.score_us, self.score_them, cs2_context.map_display(map_name))
        except Exception as e:
            print(f"[!] Maç özeti oluşturulamadı: {e}")
            return
        self.last_match_summary = data
        self._save_history(data, "finished")
        # Maçta konuşulanlardan kişi notları çıkar (sonraki karşılaşmada kullanılır)
        self._notes_task = asyncio.ensure_future(self._learn_people(lang))
        print("[*] " + data["text"].replace("\n", " | "))
        self.bot.append_history({"user": "", "source": "summary", "bot": data["text"], "summary": data,
                                 "time": time.strftime("%H:%M:%S")})
        self.bot._broadcast({"type": "match_summary", "data": data})
        if self.bot.voice_enabled and data["rounds"]:
            # 0 kill veya düşük ADR'li maç sonuna "övgü" tonu (ör. "you're cooking!") ekleme
            good_match = (data.get("kills", 0) >= 3) or (data.get("kills", 0) > 0 and (data.get("adr") or 0) >= 65)
            await self._emit(data["spoken"], "FORM" if good_match else "MATCH_SUMMARY", type_chat=False, speak=True)

    async def _learn_people(self, lang: str) -> None:
        try:
            import person_notes
            await person_notes.learn(self.bot.brain, people, lang)
        except Exception as e:
            print(f"[!] Kişi notları çıkarılamadı: {e}")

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

    @staticmethod
    def _configured_names() -> Set[str]:
        """Ayarlardaki oyuncu adı (GSI gelmeden önce kendi sohbet satırlarımızı tanımak için)."""
        cfg = load_config()
        n = (cfg.get("player_name") or "").strip().lower()
        for own in (n, cfg.get("identity_nick") or ""):
            note_speaker(own)
        return {n} if n else set()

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
        ctx["their_loss_streak"] = self.losses_them
        ctx["our_loss_streak"] = self.losses_us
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
            if enemies_left:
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
            if enemies_left:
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
            if enemies_left:
                parts.append(f"{enemies_left} kaldı")
        return ", ".join(parts)

    def _maybe_kill_taunt(self, victim: str, lang: str, config: Dict[str, Any], mprof: Dict[str, Any],
                          round_kills: int, headshot: bool, now: float, flavor: Optional[List[str]] = None) -> None:
        """Kill sonrası genel sohbete laf sokar. Moda göre sıklık; spam yok."""
        import random
        if not (config.get("kill_taunt_enabled", True) and config.get("enemy_banter_enabled", True)):
            return
        if not (self.bot.auto_mode and self.bot.text_enabled):
            return
        if now - self._last_taunt_time < mprof["taunt_gap"] or self._round_taunts >= mprof["taunts_per_round"]:
            return
        flavor = flavor or []
        chance = mprof["taunt_chance"] + (0.25 if round_kills >= 3 else 0.0) + (0.1 if headshot else 0.0)
        if any(f in flavor for f in ("knife", "zeus")):
            chance = 0.95  # bıçak/Zeus kill'i lafsız geçmez
        elif any(f in flavor for f in ("blind", "low_hp", "through_smoke", "eco_frag")):
            chance += 0.3
        if random.random() > min(0.95, chance):
            return
        self._last_taunt_time = now
        self._round_taunts += 1
        ctx = self._ctx_for(victim, lang)
        ctx.update({"headshot": headshot, "round_kills": round_kills, "flavor": flavor})
        asyncio.ensure_future(self._send_taunt(victim, lang, ctx, config.get("banter_spice", "normal")))

    async def _send_taunt(self, victim: str, lang: str, ctx: Dict[str, Any], spice: str) -> None:
        reply = ""
        try:
            system, user = cs2_context.build_taunt_prompt(
                lang, victim, ctx, attitude.spice_for(people.stage(victim) if victim else "neutral", spice))
            mood = people.attitude_prompt(victim, lang) if victim else ""
            if mood:
                system += "\n" + mood
            reply = await self.bot.brain._complete(system, user, max_tokens=40, use_history=False)
        except Exception as e:
            print(f"[!] Taunt AI hatası: {e}")
        if not (reply or "").strip():
            special = [f for f in ctx.get("flavor", []) if f in cs2_gameplay.SPECIAL_TAUNT.get(lang, {})]
            if special:
                import random
                pool = cs2_gameplay.SPECIAL_TAUNT[lang][special[0]]
                reply = random.choice(pool).format(name=victim or {"tr": "kanka", "en": "buddy"}.get(lang, "bro"))
        reply = cs2_context.humanize_chat(strip_name_prefix(reply or ""), lang)
        if not reply or cs2_context.contains_slur(reply):
            reply = cs2_context.humanize_chat(cs2_context.offline_taunt(lang, victim, ctx), lang)
        if victim:
            self.rivals.add_line(victim, "me", reply)
        self.bot.type_in_game_chat(reply, team_only=False)
        self.bot.append_history({"user": f"[Kill: {victim}]" if victim else "[Kill]", "bot": f"[All Chat]: {reply}",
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
        spice = tone_mod.spice_for(config)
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
            reply = cs2_context.humanize_chat(strip_name_prefix(reply or ""), lang)
            if not reply or cs2_context.contains_slur(reply):
                reply = cs2_context.humanize_chat(
                    cs2_context.offline_comeback(lang, target or {"tr": "kanka", "en": "buddy"}.get(lang, "bro"), ctx), lang
                )
            if target:
                self.rivals.add_line(target, "me", reply)
        elif kind == "score":
            ctx = self._ctx_for("", lang)
            system, user = cs2_context.build_taunt_prompt(lang, "", ctx, spice)
            reply = await self.bot.brain._complete(system, user, max_tokens=40, use_history=False)
            reply = cs2_context.humanize_chat(strip_name_prefix(reply or ""), lang)
            if not reply or cs2_context.contains_slur(reply):
                reply = cs2_context.humanize_chat(
                    cs2_context.offline_comeback(lang, {"tr": "beyler", "en": "boys"}.get(lang, "ребята"), ctx), lang
                )
        else:
            return ""
        reply = strip_name_prefix(reply)
        if reply:
            self.bot.type_in_game_chat(reply, team_only=False)
            self.bot.append_history({"user": f"[Çark: {kind}]", "bot": f"[All Chat]: {reply}",
                                     "time": time.strftime("%H:%M:%S"), "audio_url": ""})
        return reply

    # Taktik info cümleleri: kısa, net, uydurmasız. {loc} yalnızca bilinen konumla doldurulur.
    _TAC_LINES = {
        "rotate": {
            "tr": ("Rotate {loc}, yardım lazım!", "Rotate, yardım lazım!"),
            "en": ("Rotate {loc}, need help!", "Rotate, need help!"),
            "ru": ("Стяжка на {loc}, нужна помощь!", "Стяжка, нужна помощь!"),
        },
        "clear": {
            "tr": ("{loc} temiz.", "Burası temiz."),
            "en": ("{loc} clear.", "Clear here."),
            "ru": ("{loc} чисто.", "Тут чисто."),
        },
        "status": {
            "tr": ("{loc}, {hp} HP.", "{hp} HP kaldı."),
            "en": ("{loc}, {hp} HP.", "{hp} HP left."),
            "ru": ("{loc}, {hp} ХП.", "Осталось {hp} ХП."),
        },
        "rush": {
            "tr": ("{loc} rush, takaslı girin!", "Rush, takaslı girin!"),
            "en": ("Rush {loc}, trade the entry!", "Rush, trade the entry!"),
            "ru": ("Раш {loc}, разменивайте!", "Раш, разменивайте!"),
        },
        "hold": {
            "tr": ("Açılmayın, {loc} tutun.", "Açılmayın, açıları tutun."),
            "en": ("Don't peek, hold {loc}.", "Don't peek, hold angles."),
            "ru": ("Не пикайте, держим {loc}.", "Не пикайте, держим углы."),
        },
    }

    def _compose_tactical_callout(self, kind: str, lang: str, loc: str, map_name: str, pos_str: str) -> str:
        lang = lang if lang in ("tr", "en", "ru") else "tr"
        st = self.last_gsi_state

        if kind == "enemy":
            if not loc:
                return ""
            return {"en": f"Enemy {loc}!", "ru": f"Враг {loc}!"}.get(lang, f"Düşman {loc}!")

        if kind == "bomb":
            bomb = (st.get("bomb") or "").lower()
            b_raw = st.get("bomb_loc") or ""
            b_loc = cs2_util.get_localized_callout(b_raw, lang=lang) if b_raw else ""
            left = st.get("bomb_left")
            if bomb in ("planted", "defusing"):
                where = (f": {b_loc}" if lang == "tr" else f" {b_loc}") if b_loc else ""
                secs = f", {int(left)} sn" if left is not None and lang == "tr" else (f", {int(left)}s" if left is not None else "")
                return {"en": f"Bomb planted{where}{secs}!", "ru": f"Бомба стоит{where}{secs}!"}.get(lang, f"Bomba kuruldu{where}{secs}!")
            if bomb == "dropped" and b_loc:
                return {"en": f"Bomb dropped at {b_loc}.", "ru": f"Бомба упала на {b_loc}."}.get(lang, f"Bomba yerde: {b_loc}.")
            if b_loc:
                return {"en": f"Bomb {b_loc}.", "ru": f"Бомба {b_loc}."}.get(lang, f"Bomba {b_loc}.")
            return ""  # bomba konumu bilinmiyor: uydurma

        if kind == "eco":
            money = st.get("money")
            if money is None:
                return {"en": "Eco this round, full buy next.", "ru": "Эко, в следующем фулл бай."}.get(lang, "Bu el eco, sonraki el full alım.")
            return {"en": f"Eco, I have ${money}. Full buy next.", "ru": f"Эко, у меня {money}$. Фулл бай потом."}.get(
                lang, f"Eco, bende {money}$ var. Sonraki el full alım.")

        lines = self._TAC_LINES.get(kind)
        if not lines:
            return ""
        with_loc, no_loc = lines[lang]
        if not loc:
            mine = self.my_last_loc or (cs2_util.resolve_cs2_callout(map_name, pos_str, lang=lang) if pos_str else "")
            loc = cs2_util.get_localized_callout(mine, lang=lang) if mine else ""
        hp = st.get("health")
        if kind == "status" and hp is None:
            hp = 100
        tmpl = with_loc if loc else no_loc
        return tmpl.format(loc=loc, hp=hp)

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
            loc = self.get_enemy_callout(lang=lang)  # düşman radarda görünüyorsa oraya çağır
        else:
            loc = ""

        # Kısa ve SADECE gerçek veriye dayalı info. Bilinmeyen konum/bomba/kişi sayısı
        # uydurulmaz; gerekli veri yoksa info atlanır ya da konumsuz kısa haliyle gider.
        callout = self._compose_tactical_callout(kind_key, lang, loc, map_name, pos_str)
        if not callout:
            self.bot._broadcast({"type": "info_skipped", "reason": "Bu info için oyundan veri yok"})
            print(f"[*] Taktik info atlandı ({kind_key}): oyundan yeterli veri yok")
            return ""
        last_callout = getattr(self, "_last_tactical_callout", "")
        callout = tone_mod.stylize(callout, "info", lang, tone_mod.tone_for("info", load_config()))
        if callout == last_callout and now - getattr(self, "_last_tactical_time", 0) < 6.0:
            return ""  # aynı info art arda gitmesin
        self._last_tactical_time = now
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
        print(f"[*] CS2 Taktik İnfo ({kind_key}/{source}) [Konum: {loc or '-'}, Ses: {used_voice or 'varsayılan'}]: {callout}")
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

