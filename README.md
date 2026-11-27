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
