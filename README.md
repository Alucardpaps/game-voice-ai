# GameVoice AI 1.0 — Oyun İçi Sesli Asistan

Masaüstü uygulaması (WebView2 penceresi + oyunda tıklamayı yutmayan küçük HUD). Takım arkadaşlarını yazılı ve sesli dinler, türüne göre cevap verir; CS2'de radar/GSI verisiyle uydurmasız info verir ve performansına göre över.

Zeka sırası: **xAI Grok** → **Gemini** → çevrimdışı hazır cümleler.

---

## Kurulum (oyuncular için)

1. GitHub sayfasında **Releases** bölümünden son sürümün **`GameVoiceAI-Setup-x.y.z.exe`** dosyasını indirin.
2. Çalıştırın; yönetici izni istemez, masaüstü ve Başlat menüsü kısayolu ekler.
3. Windows SmartScreen "tanınmayan uygulama" derse **Ek bilgi → Yine de çalıştır** (exe imzalı değil). İndirdiğiniz dosyayı Release'teki `SHA256SUMS.txt` ile doğrulayabilirsiniz.
4. Açılınca **⚙️ Ayarlar** → xAI ya da Gemini anahtarı → **Kaydet** → **🔌 Bağlantıyı test et**.

Kurulum istemiyorsanız `…-portable.zip` dosyasını açıp `GameVoiceAI.exe`'yi çalıştırın. Gereksinim: Windows 10 (2004+) / 11, 64-bit. Ayarlar `%APPDATA%\GameVoiceAI` altında durur; kaldırıp yeniden kurunca korunur. İsterseniz Ayarlar'da oyundaki adınızı (`player_name`) girin.

## Yeni sürüm yayınlama (geliştirici)

`pyproject.toml` içindeki sürümü güncelleyin, commit'leyin ve etiket gönderin:

```bat
git tag v1.0.0
git push origin v1.0.0
```

GitHub Actions (`.github/workflows/release.yml`) Windows'ta testleri çalıştırır, exe'yi paketler, Inno Setup ile yükleyiciyi (`installer/GameVoiceAI.iss`) ve taşınabilir zip'i üretir, hepsini Releases'a koyar. Etiketsiz denemek için Actions sekmesinden **Release → Run workflow** (dosyalar artifact olarak kalır).

## Kaynaktan kurulum ve çalıştırma

```bat
uv sync
start.bat
```

`start.bat` konsol açmaz: varsa paketlenmiş `EXE\GameVoiceAI.exe` / `dist\GameVoiceAI\GameVoiceAI.exe` çalışır, yoksa `.venv` ile açılır.

Paketlemek için `build_exe.bat` (çıktı `EXE\GameVoiceAI.exe`). Kod değişince yeniden paketleyin.

İlk açılışta **⚙️ Ayarlar** → xAI ya da Gemini anahtarı → **Kaydet** → **🔌 Bağlantıyı test et**. Gemini anahtarı hem `AIza…` hem `AQ.…` biçiminde olabilir.

---

## Panel

| Bölüm | İş |
| --- | --- |
| Sohbet | Yaz ya da 🎤 ile konuş, AI anında cevaplasın. **Aynen söyle**: yazdığın okunur. **Oyuna**: cevap oyun sohbetine de yazılır. |
| Cevap tarzı | Başlıklara ayrılmış: **Sert** (küfürlü) · **Eğlenceli** (komik argo, esprili) · **Ciddi** (IGL, koç, robot) · **Kimlik** (Kadın, E-Girl, Ağır Abi, Non-Binary, Femboy) · **Karakterler** (Tony Stark, Gollum, Yoda, Gandalf, Gimli, Dr. Strange, Thanos, Anime Kızı, Jim Carrey, Deadpool, Vader vb.) · **Meme** (Hamamböceği, Türkçe Meme) · Özel |
| 🎚️ Ton başlıkları | Sohbet, İnfo, Övgü ve Rakibe laf için ayrı ton (ör. sohbet sert, info ciddi). "Ana tarz" üstteki seçimi izler; "Sade" ek eklemez. Ton bilgiyi değiştirmez, ağzı değiştirir. |
| 🔊 Sesli cevap / 💬 Oyuna yaz | Cevaplar mikrofondan söylensin / oyun sohbetine yazılsın (F6 / F8) |
| 🎮 Oyun sesini dinle / 🎧 Discord'u dinle | Takım arkadaşlarının konuşmasını duyup cevap verir (aşağıya bakın) |
| ⚡ Canlı takip | CS2 olayları, radar, sohbet kaydı ve mikrofon VAD'ı |
| Hızlı tepki | Cevap ver (Ş), Laf sok (J), Bahane (K), Gaz ver (I) |
| 🎯 CS2 info | Anlık durum (harita, skor, HP, para, K/D, ADR), 1-tık info, dalaşma ve ayak sesi ayarları |

---

## Konuşmaya türüne göre cevap

Yazılı sohbet (CS2 `console.log`), takım sesi, Discord ve mikrofon aynı kuralları kullanır (`conversation_analysis.py`). Her gelen mesaj panelde görünür; cevap yalnızca gerekirse verilir.

| Tür | Örnek | Davranış |
| --- | --- | --- |
| Sus isteği | "sus", "stfu", "muted" | Cevap yok; 2 dk gereksiz yorum yapılmaz (bomba sayacı, ölüm/radar infosu sürer) |
| Taktik callout | "they are rushing lobby", "a site 3" | Araya girmez |
| Info isteği | "nerede bunlar" | Radarda düşman varsa konum, yoksa "doğrulanmış bilgim yok" |
| Drop / yardım isteği | "drop atsana", "gelsene" | Kısa onay; yapılmamış eylem ("attım", "geliyorum") söylemez |
| Övgü / teselli / teşekkür | "helal", "nt", "sağol" | Kısa, her seferinde farklı cevap |
| Rakibin laf atması | "ez noobs" (all chat) | AI ile dalaşma (sertlik ayarına göre; rakip doğrulanamazsa bir kademe yumuşak) |
| Soru / bize hitap | "bu el ne yapıyoruz?" | AI ile kısa cevap |
| Selam / gg | "glhf", "gg" | Kısa nezaket |
| Gürültü | "xd", "?", "что" | Cevap yok |

Rakibe cevap yalnızca all chat'e **yazılır**, takıma cevap takım sohbetine. Aynı oyuncuya cevaplar arası bekleme vardır. `GET /api/history/analysis` gelen konuşmaların tür dağılımını verir. Kayıt analizi: [docs/CS2_ANALYSIS.md](docs/CS2_ANALYSIS.md).

### Takım arkadaşlarını dinleme

| Anahtar | Ne dinler |
| --- | --- |
| 🎮 Oyun sesini dinle | Yalnızca oyunun kendi sesi (ör. `cs2.exe`) |
| 🎧 Discord'u dinle | Yalnızca Discord'un sesi |

Windows'un uygulama bazlı ses yakalamasıyla (Windows 10 2004+ / 11) her uygulamanın sesi ayrı alınır; konuşma silah/ayak sesinden ayrılır, yazıya çevrilir. Bot konuşurken dinlemez, kendi cümlesini yok sayar. Durum: `/api/team_voice/status`. Eşikler: `config.json` → `team_voice_*`.

---

## CS2 info ve övgü

- **Taktik info** kısa ve yalnızca gerçek veriyle: `B Site temiz.`, `B Site, 74 HP.`, `Bomba kuruldu: A Site, 23 sn!`. Bilinmeyen konum, bomba sitesi ya da kişi sayısı uydurulmaz; veri yoksa info atlanır.
- **Radar infosu**: kırmızı nokta doğrulanınca `2 düşman - B Site x2`. "Yakın" yalnızca hem mesafe hem radar konumu yakınsa. Radar ayarları CS2'nin kendi dosyasından okunur; kalibrasyon: `/api/radar/debug` → `radar_debug.png`, gerekirse `radar_box` / `radar_zoom_mult`.
- **Övgü** mermi ve hasar verisine göre ve yalnızca kayda değer anlarda: tek mermi kafa, tek atış AWP, 3 mermide kill, düşük canla kill, çoklu kill. Sıradan kill sessiz geçer. Kill'siz çatışmada az mermiyle çok hasar: takıma `3 mermiyle 81 hasar, biri bitirsin`.
- **Genel form**: üst üste kill serisi ve birkaç elde bir maç K/D + ADR özeti (yalnızca iyi giderken).
- **Ekonomi / el başı**: pistol, anti-eco, force, eco önerisi; HUD'da kişisel hatırlatmalar (zırh, kit, util) takıma gitmez.
- **Dil**: konumlar dilden bağımsız saklanır, seçili dilde (TR/EN/RU) yazılır.

### Ayak sesi (deneysel, varsayılan kapalı)

CS2 info bölümünden açılır. Ritmik ayak sesinden yalnızca kaba yön yazar (`Ayak sesi solda`). Kendi hareketin, bot konuşması, silah sesi ve radar aynı düşmanı görüyorken susar. Eşikler oyunda kalibre edilmedi: `/api/footsteps/debug?seconds=30`, ayarlar `footstep_*`.

---

## Sesli komutlar

Kendi mikrofonundan (bas-konuş ya da canlı takip) ya da panel sohbetine **"bot"** ile başlayan bir cümle: AI'ye gitmez, takıma söylenmez, yalnızca panelde onay görünür. Sözün tamamı komut olmalı: "bot sesi kapatır mısın" komuttur, "bot sert vurdu" değildir.

| Komut | İş |
| --- | --- |
| bot sus / bot konuş | 2 dk gereksiz yorum yok / tekrar konuş |
| bot ses kapat / aç | Sesli cevabı kapat / aç |
| bot info kapat / aç | Otomatik radar infosu |
| bot yazı kapat / aç | Oyuna yazma |
| bot ekonomi aç / kapat | El başı para infosu |
| bot dalaşma aç / kapat | Rakiple dalaşma |
| bot tarzı sert / argo / esprili / ciddi / koç / robot / tony stark / yoda / gollum / hamamböceği | Cevap tarzı ve karakter sesi |
| bot meme <isim> | İndirilmiş (veya internetten bulunan) meme sesini çal |
| bot dili türkçe / ingilizce / rusça | Dil |
| bot özet / bot geçmiş / bot temizle | Maç özeti, geçmişi veya sohbet temizleme |
| bot mod rekabetçi / eğlence / sert / sessiz | Hızlı profil |
| bot kalibrasyon başlat / durdur | Kalibrasyon kaydı |

## Hızlı profiller

Üst karttaki **Hızlı profil** butonları ya da "bot mod …" sesli komutu birden çok ayarı birlikte değiştirir:

| Profil | Ne yapar |
| --- | --- |
| 🏆 Rekabetçi | Ciddi IGL tarzı, info sade, rakiple dalaşma ve kill sonrası laf kapalı |
| 😎 Eğlence | Komik argo, dalaşma açık |
| 💀 Sert | Küfürlü sohbet ve dalaşma (toxic), info ciddi |
| 🤫 Sessiz | Hiç konuşmaz; yalnızca kısa info yazar |

## Kendi cümlelerin ve takım morali

- **Hazır sesler** bölümünden en fazla 20 kendi cümleni ekleyip tek tıkla söyletebilirsin.
- Takım sohbetinde ya da sesinde 2 dakikada 3+ sinirli mesaj gelirse bot (5 dakikada en fazla bir kez) sakinleştirici kısa bir cümle yazar/söyler; "bot sus" dendiyse susar.

## Konuşma kimliği ve tarzlar

**Ayarlar → 🪪 Konuşma kimliği:** takma ad, nasıl biri olduğu, ara sıra kullandığı hitaplar ve asla kullanmayacağı kelimeler. Her AI isteğine kısa bir kimlik kartı olarak eklenir; böylece her cevapta aynı kişi gibi konuşur. Kimlik ve Karakter tarzlarının (Kadın Oyuncu, Tony Stark, Thanos…) her birinde "nasıl biri" açıklaması var; imza sözü ara sıra kullanılır, her cümleye yapıştırılmaz.

Oyun sohbetine yazılan cevaplar gerçek oyuncu gibidir: tırnak ve ünlem yok, küçük harf, kısa. Karşının mesajını tekrar eden ya da az önce yazılanın aynısı olan cevap atılmaz; bot/hile suçlamasına skora dayalı kısa cevap verilir.

## Tanıdıklar ve ekip arkadaşları

Oyunda yazışılan herkes ayar klasöründeki `people.json` dosyasına kaydedilir: kaç maçta görüldüğü, hangi haritalar, son konuşmalar. AI cevap verirken o kişiyle önceki maçlarda ne konuşulduğunu ve bu maçtaki yazılı/sesli konuşma akışını bağlam olarak alır.

- Önceki bir maçtan tanınan oyuncu bu maçta ilk kez yazınca bir kez selam verilir ("Selam kanka, yine beraberiz!" / rakipse "yine mi sen?").
- **Ekip arkadaşları (⭐):** panelde *👥 Ekip & tanıdıklar* kartından adı yazıp ekleyebilir ya da listedeki yıldıza basıp seçebilirsin. Aynı takımda 3 farklı maçta görülen oyuncu otomatik ⭐ olur (oyun verisi ve takım sohbetinden). Ekip arkadaşına her maç "selam kanka" denir, laf sokulmaz, samimi konuşulur. Elle seçim otomatiği ezer.
- Takım sohbetinde konuşulanlar herkese açık sohbete verilen cevaplarda kullanılmaz.
- Kişiyi ya da herkesi panelden unutturabilirsin: hafıza, konuşma arşivi, maç geçmişi ve panel sohbetinden silinir. Veriler yalnızca bu bilgisayarda kalır.

## Maç özeti

Maç bitince (GSI `gameover`) panelde özet kartı: skor, K/A/Ö, ADR, MVP elleri, en iyi el, en uzun seri, en iyi anlar (tek mermi kafa, çoklu kill…), yazılı/sesli iletişim sayıları; övgü tonunda kısa sesli özet. Maç sürerken sohbet başlığındaki **📊 Özet** o ana kadarki durumu gösterir. Maç **her el sonunda** kaydedilir (son 200 maç): oyundan erken çıksan ya da uygulama kapansa bile maç kaybolmaz, yarım kalan maç ⏸ ile işaretlenir ve kazanma oranına sayılmaz. Kayıtta harita, mod, başlangıç tarafı, skor, K/A/Ö, ADR, HS %, MVP, el el akış (taraf, kill, sonuç), takım arkadaşları, maçtaki ⭐ ekip ve yazıştığın oyuncular var. **📈 Geçmiş** son maçları, ortalamayı (K/D, ADR, HS %, kazanma), harita bazında istatistiği, galibiyet/mağlubiyet serisini, en iyi maçı ve son 5 maçın önceki 5'e göre değişimini gösterir. API: `/api/match/summary`, `/api/match/history`.

## Kalibrasyon kaydı

CS2 info bölümündeki **🧪 Kalibrasyon kaydı** açıkken maç boyunca ölçümler `calibration/kalibrasyon-*.jsonl` dosyasına yazılır: radarın gördüğü noktalar, ölü/izleyiciyken GSI'ın verdiği gerçek düşman konumları (oyuncu adı olmadan), takım sesi parçaları, sohbet türleri ve botun her çıktısı. Ses kaydı tutulmaz. Özet: `/api/calibration`. Eşikler bu gerçek veriye göre ayarlanır.

## Oyunun mikrofonuna bağlama

Ses hoparlöre değil sanal mikrofona gitmeli; Voicemod / VB-Cable / VoiceMeeter varsa otomatik seçilir.

- **Voicemod:** Ses çıkışı `Dummy Output (Voicemod)`, oyunda mikrofon `Mikrofon (Voicemod)`, kulaklık aynası kendi kulaklığın.
- **VB-Cable:** Ses çıkışı `CABLE Input`, oyunda mikrofon `CABLE Output`; PTT tuşunu eşleştir (çoğu oyunda `V`).

Oyunu **borderless windowed** çalıştırın; tam ekran HUD'u ve çarkı keser.

---

## Kısayollar

| Tuş | İş |
| --- | --- |
| Caps Lock | Bas-konuş |
| Ş / J / K / I | Cevap ver / laf sok / bahane / gaz ver |
| F2 (değiştirilebilir) | Dairesel Eylem / Meme / Böcek çarkı (1–8 seçer, Tab / 0 ile Taktik↔Meme↔Böcek değişir, ESC kapatır) |
| F6 / F8 / F7 | Ses / yazı / dil |
| F9 | Rastgele espri |
| F4 / F10 | HUD göster-gizle / HUD kilidi |

---

## Yerel AI (internetsiz, anahtarsız)

Ollama ya da LM Studio ile yapay zeka bilgisayarında çalışır; xAI/Gemini anahtarı gerekmez.

1. [Ollama](https://ollama.com) kurun ve bir model indirin. Önerilen: `ollama pull gemma4:e4b` (≈6,5 GB indirme, ekran kartında ≈4,6 GB, cevap ~0,2 sn; Türkçesi gemma3:4b'den belirgin iyi). Yanına `ollama pull gemma3:4b` (ekran kartında ≈3,8 GB) da kurarsanız, oyun açıkken yer kalmadığında kendiliğinden ona geçilir. `gemma3:12b` daha iyi yazar ama ≈8 GB ekran kartı belleği kaplar; 12 GB kartta CS2 ile birlikte belleği doldurup oyunu dondurur.
2. **⚙️ Ayarlar** → Sağlayıcı: **Yerel AI** → Yerel model: listeden seçin → **Kaydet** → **🔌 Bağlantıyı test et**.

- Yerel model yalnızca Sağlayıcı **Yerel AI** iken kullanılır. **Otomatik** modda bulut AI hata verince yerel modele düşmek isterseniz Ayarlar'da **Otomatikte yerele düş**'ü açın (kapalı önerilir: model yüklenince 12B için ~8 GB ekran kartı + RAM kullanılır, oyunda kasma yapabilir).
- **Yerel AI** seçiliyse sohbet cevapları internete hiç çıkmaz. Konuşma tanıma (Qwen3-ASR) ve seslendirme (Supertonic 3) da bilgisayarında, yalnızca işlemcide çalışır; modeller ilk kullanımda bir kez iner (~1 GB ve ~385 MB). Hazır olana kadar ya da hata olursa çevrimiçi servislere (Google/xAI, Edge) düşülür.

### Diller, tavır ve öğrenme

- **Başka dilde yazana/konuşana** kendi dilinde cevap verir ve sistemin dilinde konuşmasını ister (kişi başına 2 dakikada en fazla bir kez).
- **Kişiye göre tavır:** hakaret eden gerginleşir, sonra "kanlı bıçaklı" olur; öven, teşekkür eden saygı görür, kankalaşır; özür dileyen affedilir. Tavır maçlar arası hatırlanır, her maçta biraz unutulur ve panelde "tanıdıklar" listesinde görünür. Oyun, konuşanın adını vermediği için sesli konuşmada tavır kişi değil kanal (takım / Discord) başınadır.
- **Öğrenme:** güldüren cevapların havası daha sık seçilir, ters tepenler tekrarlanmaz. 
- **Kalıcı konuşma geçmişi:** kiminle, ne zaman, hangi haritada ne konuşulduysa `conversations/tum_konusmalar.jsonl` dosyasında süresiz saklanır (yalnızca bu bilgisayarda). Panelde **👥 Ekip & tanıdıklar**'da bir isme basınca o kişiyle bütün konuşma görünür; **📄 Tüm konuşmaları aç** hepsini okunabilir dosya olarak açar. Kişiyi silince (×) konuşmaları da silinir.
- **Geçmişi kullanma:** her maçtan sonra kişilerin kendileri hakkında söylediklerinden kısa notlar çıkarılır (yalnızca gerçekten söylenmiş sözden). Aynı kişiyle yeniden karşılaşınca notlar ve aynı konuda eskiden söyledikleri cevaba katılır; "beni hatırladın mı" sorusu da buradan cevaplanır. Bulut AI seçiliyse bu sözler cevap için o servise gönderilir.
- "Yerel AI" seçiliyken model 10 dk bellekte tutulur (`local_ai_keep_alive`); "Yerel AI"dan çıkınca ve uygulama kapanınca bellekten boşaltılır. 
- **Önce anlar, sonra cevaplar:** yerel modelde her cevap önce mesajın ne demek istediğini çıkarır; "f2 bas", "pingim 200", "1 dk geliyorum", "sesim geliyor mu" gibi oyuncu durumları ayrıca tanınır ve sesli konuşmada botun az önce söylediği söz hatırlanır.
- LM Studio için sunucu adresi: `http://127.0.0.1:1234/v1`.

## API anahtarları

- xAI: https://console.x.ai/team/default/api-keys
- Gemini: https://aistudio.google.com/app/apikey
- Ortam değişkeni olarak da verilebilir: `XAI_API_KEY`, `GEMINI_API_KEY`

Kayıtlı anahtarı silmek için **⚙️ Ayarlar** → **Kayıtlı anahtarı sil** (alanı boş bırakmak anahtarı silmez).

Panel yalnızca bu bilgisayardan ve kendi sayfasından kullanılabilir; tarayıcıda açık başka bir sitenin istekleri reddedilir.

## Test

```bat
uv run pytest tests -q
```

Testler sentetik ses, örnek GSI elleri ve gerçek sohbet satırlarıyla çalışır; gerçek maç kalibrasyonu yerine geçmez.

---

## Otomatik kurulum (ilk açılış)

İlk açılışta uygulama her şeyi kendisi ayarlar ve sonucu bir pencerede gösterir; elle bir şey seçmek gerekmez:

- **Ses:** sanal mikrofon (Voicemod / VB-Cable), kulaklık ve mikrofon seçilir. Sanal mikrofon yoksa pencerede **VB-Cable kur** düğmesi çıkar.
- **Oyun:** kurulu/çalışan oyun bulunur (CS2 varsa o seçilir).
- **CS2:** oyunun kendi tuş ayarından bas-konuş ve sohbet tuşu okunur; GSI, sohbet okuma ve makro dosyaları yazılır.
- **Dil:** Windows diline göre Türkçe / English / Русский (yalnızca ilk kurulumda).
- **Yapay zeka:** anahtar yoksa ve bilgisayarda Ollama / LM Studio varsa hafif bir yerel model seçilir; yoksa hazır cümlelerle çalışır.

Emin olmadığı ayarı değiştirmez, elle seçtiklerinin üstüne yazmaz. Tekrar çalıştırmak için: **Ayarlar → 🪄 Otomatik kur**.

Sürüm numarası `version.py` içindedir (panelin üstünde görünür).
