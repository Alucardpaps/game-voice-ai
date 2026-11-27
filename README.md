# GameVoice AI — Masaüstü Oyun Ses Asistanı

Chrome açılmaz. `start.bat` native bir pencere (WebView2) ve oyunda tıklamayı yutmayan küçük bir HUD açar.

Zeka sırası: **xAI Grok** → Gemini → çevrimdışı cümleler.

---

## Hızlı Başlangıç

`start.bat` konsol açmaz. Varsa `dist\GameVoiceAI\GameVoiceAI.exe` çalışır, yoksa `pythonw` ile native pencere açılır.

Exe paketlemek için: `build_exe.bat` (çıktı: `dist\GameVoiceAI\GameVoiceAI.exe`).

```bat
uv sync
start.bat
```

Ayarlar'dan xAI veya Gemini anahtarı girin.

---

## HUD (oyun içi, yer kaplamaz)

Küçük, her zaman üstte, varsayılan **click-through**: fare tıklamaları oyuna geçer, HUD nişanı/boşluğu çalmaz.

| Tuş | İş |
| --- | --- |
| **F4** | HUD göster / gizle |
| **F10** | Kilidi aç (sürükle / buton) veya tekrar kilitle |

Oyunu **borderless windowed** (tam ekran değil) çalıştırın; exclusive fullscreen overlay'i keser.

---

## Oyun modları

Paneldeki çiplerle oyun seçilir. **PC'de kurulu** oyunlar `PC` rozetiyle, çalışan oyun `ÇALIŞIYOR` ile öne çıkar. Otomatik geçiş varsayılan açık.

Bu PC'de görülenler (Steam / Xbox): CS2, Path of Exile 2, PEAK, God of War, FF7 Remake, Devil May Cry 5, BioShock Infinite, No Man's Sky, Contra, RV There Yet?, Discord.

Popüler çok oyunculu: Valorant, LoL, Dota 2, Apex, Fortnite, Warzone, Overwatch 2, R6, PUBG, Rust, Lethal Company, GTA/FiveM, Minecraft, Roblox, Helldivers 2, Marvel Rivals, Deadlock, WoW.

Tek oyunculu (GoW, FF7, DMC5…): **yoldaş modu** — oyuna PTT basmaz, kulaklıktan kısa yorum yapar.

CS2 GSI yalnızca CS2 modundayken yazılır.

## CS2 konuşma analizi

Taktik konuşmalar, drop/konum istekleri, övgü, gerilim ve sessizlik
istekleri yerel kurallarla ayrılır. Taktik bilgiye gereksiz yanıt verilmez;
bilinmeyen konum veya yapılmamış silah bırakma eylemi uydurulmaz.
Otomatik ses yanıtları ses açıksa sesle, değilse takım yazı kanalından iletilir.

`GET /api/history/analysis`, bellekteki son 100 geçmiş öğesi içindeki açıkça
işaretlenmiş gelen konuşmaların niyet/tepki sayılarını verir. Üretilmiş radar,
GSI ve makro mesajları sayılmaz. Bu özet tüm maçın kaydı veya oyuncu
memnuniyeti ölçümü değildir; geçmiş temizlendiğinde sıfırlanır.
Gerçek yerel konsol kaydının bulguları ve sınırlar: [CS2_ANALYSIS.md](CS2_ANALYSIS.md).

Kod değişikliklerini mevcut EXE'ye geçirmek için `build_exe.bat` ile yeniden
paketleyin; `start.bat`, varsa önceden oluşturulmuş EXE'yi tercih eder.

---

## Oyunun mikrofonuna bağlama

Ses hoparlöre değil sanal mikrofona gitmeli. Uygulama Voicemod / VB-Cable / VoiceMeeter varsa otomatik seçer.

**Voicemod (önerilen, bu PC'de var):**
1. Voicemod açık olsun.
2. Ayarlar → Ses Çıkışı: `Dummy Output (Voicemod)` (otomatik seçilir).
3. Kulaklık aynası: kendi kulaklığın.
4. Oyunda mikrofon: `Mikrofon (Voicemod)`.

**VB-Cable:**
1. [VB-Audio CABLE](https://vb-audio.com/Cable/) kurun.
2. Ayarlar → Ses Çıkışı: `CABLE Input`.
3. Kulaklık aynası: kendi kulaklığın.
4. Oyunda mikrofon: `CABLE Output`.
5. PTT tuşunu eşleştir (çoğu oyunda `V`).

---

## Sohbet (yazarak veya sesle)

Paneldeki sohbet kutusuna yaz ya da 🎤'a bas: AI anında cevap verir, cevap ekranda hemen görünür ve sesli cevap açıksa arkada okunur. **Aynen söyle** modunda yazdığın cümle olduğu gibi okunur, **Oyuna** işaretliyse cevap oyun sohbetine de yazılır. Cevap tarzı varsayılanı **Komik + Argo**.

## Takım arkadaşlarını dinleme

İki ayrı anahtar var:

| Anahtar | Ne dinler |
| --- | --- |
| **🎮 Oyun sesini dinle** | Yalnızca oyunun kendi sesi (CS2 sesli sohbeti). Discord ve müzik karışmaz. |
| **🎧 Discord'u dinle** | Yalnızca Discord'un sesi. |

Windows'un uygulama bazlı ses yakalamasıyla (Windows 10 2004+ / 11) her uygulamanın sesi ayrı alınır. Konuşma silah/ayak sesinden ayrılır, yazıya çevrilir ve AI cevap verir. Sohbette "🎮 oyun" ya da "🎧 Discord" etiketiyle görünür. Oyun sesi ayrı yakalanamazsa kulaklığın tamamı dinlenir (durumda `mode: device`).

- Bot konuşurken ve hemen sonrasında dinlemez; kendi cümlesi geri duyulursa yok sayılır.
- İki cevap arasında en az 6 sn (`team_voice_cooldown`). Arada duyulanlar yine de sohbete yazılır.
- Durum: `http://127.0.0.1:8000/api/team_voice/status` (kaynak başına: yakalama modu, duyulan parça sayısı, son duyulan ve cevap).
- Eşikler `config.json`'da `team_voice_*` anahtarlarıyla ayarlanır.

## Eylem çarkı

Oyunda **Alt+Z**: fareyi bir yöne çekip tıkla ya da **1–8** tuşuna bas (çark açıkken bu tuşlar oyuna gitmez), ESC kapatır. Panelde üstteki **Çark** butonu aynı çarkı sayfa içinde açar.

## Kısayollar

| Tuş | İş |
| --- | --- |
| Caps Lock | Bas-konuş |
| J / K / L / Ş / I | Roast, bahane, ağır roast, cevap, hype |
| F8 / F6 / F7 | Metin / ses / dil |
| F9 | Rastgele chat |
| F4 / F10 | HUD / HUD kilit |

---

## API anahtarları

- xAI: https://console.x.ai/team/default/api-keys
- Gemini yedek: https://aistudio.google.com/app/apikey
- Ortam: `XAI_API_KEY`, `GEMINI_API_KEY`

---

## Radar infosu (CS2)

Radarda **kırmızı** düşman noktası görünce bot takım sohbetine kısa info yazar: `2 düşman: B Site x2` (bazen sonuna kısa absürt espri ekler).

- Bir nokta en az 2 taramada görülmeli (tek karelik parlama yazılmaz).
- Aynı bölge 12 sn içinde tekrar yazılmaz; düşman sayısı artarsa yazılır. El başına en fazla 6 mesaj.
- Harita/konum bilinmiyorsa uydurmaz, yön verir: `1 düşman: sağ önde yakın`.
- Radar ayarları CS2'nin kendi dosyasından okunur (`cl_radar_scale`, `cl_radar_rotate`, `cl_hud_radar_scale`).

**Kalibrasyon:** CS2 açıkken tarayıcıda `http://127.0.0.1:8000/api/radar/debug` aç → proje klasörüne `radar_debug.png` yazılır. Sarı kare radarın üstüne oturmalı, mavi daire senin oku olmalı. Oturmuyorsa `config.json`'a `"radar_box": [sol, üst, kenar]` (piksel) yaz. Konumlar kayıyorsa `"radar_zoom_mult"` (0.6–1.6) ile oyna.

| Ayar | Varsayılan | İş |
| --- | --- | --- |
| `radar_auto_callouts` | `true` | Otomatik radar infosu |
| `radar_voice_callouts` | `false` | Radar infosunu mikrofondan da söyle |
| `info_noise` | `minimal` | `minimal`: kör oldum/yanıyorum/hasar aldım susar · `all`: her şey sohbete |
| `absurd_tails` | `true` | Info sonuna espri (%35) |

---

## Ayak sesi infosu (CS2, deneysel — varsayılan kapalı)

Oyunun sesini (kulaklığa giden varsayılan çıkış, WASAPI loopback) dinler; ritmik ayak sesi duyunca takım sohbetine **yalnızca kaba yön** yazar: `Ayak sesi solda` / `Ayak sesi sağda` / `Ayak sesi önde/arkada` (çok yüksekse sonuna `, yakın`). Konum/bölge **asla** uydurulmaz.

Açmak için `config.json`: `"footstep_detect": true` (yalnızca CS2 modunda çalışır).

Ne zaman **susar**:
- Bot konuşurken ve bittikten sonra 0,4 sn (kulaklık aynasındaki kendi TTS'imiz).
- GSI'dan konumumuz değişiyorsa (kendi adımlarımız); GSI konum vermiyorsa hiç yazmaz.
- Donma süresi / ölüyken / CS2 odakta değilken; radar aynı anda düşman görüyorsa.
- Silah sesi (çok yüksek ya da geniş bant), uzun sesler, tonal sesler (konuşma/müzik), ritmi olmayan tek darbeler.
- Aynı yön 8 sn içinde tekrar yazılmaz; el başına en fazla 4 info.

Varsayılan çıkış sanal kabloysa (Voicemod/CABLE) dinlemez; `"footstep_device_name": "kulaklık adı"` ile belirtin.

**Kalibrasyon:** Eşikler gerçek oyunda değil, sentetik sinyalle (`tests/test_footstep_detector.py`) ayarlandı. Oyunda `http://127.0.0.1:8000/api/footsteps/debug?seconds=30` aç: her darbe seviyesi (dBFS), L/R oranı, düzlük ve **neden elendiği** ile listelenir. Ayarlar `config.json`'da:

| Ayar | Varsayılan | İş |
| --- | --- | --- |
| `footstep_onset_ratio` | `4.0` | Darbe için bant enerjisi / gürültü tabanı |
| `footstep_min_dbfs` | `-60` | Bundan sessiz darbe yok sayılır |
| `footstep_gun_dbfs` / `footstep_gun_hf_ratio` | `-8` / `1.2` | Silah eleme (tepe seviye / yüksek frekans oranı) |
| `footstep_min_flatness` | `0.15` | Altı tonal sayılır (konuşma/müzik) |
| `footstep_step_interval` | `[0.25, 0.45]` | Adımlar arası sn |
| `footstep_min_steps` | `3` | Ritmik dizide en az darbe |
| `footstep_lr_threshold` | `0.25` | Sol/sağ için (L−R)/(L+R) eşiği |
| `footstep_near_dbfs` | `-18` | Bunun üstü "yakın" |
| `footstep_cooldown` / `footstep_round_cap` | `8` / `4` | Aynı yön bekleme sn / el başına üst sınır |
| `footstep_voice` | `false` | Infoyu mikrofondan da söyle |

Test: `uv run pytest tests -q`
