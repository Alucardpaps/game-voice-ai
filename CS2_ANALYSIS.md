# CS2 konuşma ve info incelemesi

İncelenen kaynak: yerel CS2 `game/csgo/console.log` (10.978.576 bayt). Dosyadaki tarih önekli `[HERKES]`, `[ALL]`, `[TEAM]`, `[CT]`, `[T]` satırları ayıklandı. Örneklem 22 Kasım 20:40:57–21:42:25 aralığını kapsıyor; log yıl ve saat dilimi belirtmiyor.

## Gözlenenler

- 168 yazılı sohbet satırı: yerel oyuncu hesabından 145, diğer oyunculardan 23. Kanal dağılımı: 138 takım, 30 genel sohbet. Yerel hesaptaki her mesajın bot tarafından yazıldığını kanıtlamak mümkün değil; elle yazılan mesajlar da olabilir.
- 21:17:10 takım kanalındaki `muted` ve 21:26:12 genel kanaldaki susturma isteği olumsuz iletişim işaretleri. Kime yönelik oldukları veya bot yüzünden söylendikleri logdan kesinleşmiyor.
- Diğer oyuncuların gerçek taktik mesajları: `1 more ramp`, `1 a site`, `1ramp`, `lets go outside?`, `they are rushing lobby`, `every round`.
- 21:27:31 dışarı çıkma önerisi ve 21:27:38 lobi baskını bilgisi sonrasında, yerel hesap 21:28:02 takım kanalına `Cry harder while bottom fragging outside.` yazmış. Mesajların nedensel bağı doğrulanamaz; ancak takımın taktik konuşmasının arasına saldırgan cevap girmesi doğrudan görülebiliyor.
- Yerel hesap çok sık yön infosu, ölüm bildirimi ve ekonomi cümlesi yazıyor. Bazı radar mesajlarının sonunda espri var. Bu yoğunluk diğer oyuncuların kısa, konum odaklı iletişiminden belirgin biçimde farklı.
- `lol`, `gg` ve skor mesajları tek başına saldırı sayılmamalı. Genel kanal bir oyuncunun rakip olduğunu kanıtlamaz.

## Uygulanan konuşma düzeltmeleri

- Türkçe/İngilizce/Rusça niyet sınıflandırması: taktik bilgi, konum isteği, drop isteği, sessizlik isteği, övgü, destek, hayal kırıklığı ve selamlama.
- Yukarıdaki gerçek taktik örnekleri ve sessizlik istekleri gereksiz karşılık üretmiyor. `muted` olumsuz iletişim işareti olarak sınıflandırılıyor.
- Drop isteği artık silah bırakılmış gibi yanıtlanmıyor; bilinmeyen bomba/düşman konumu kendi konumundan veya varsayılan Mid değerinden üretilmiyor.
- Takım konuşmalarında sakin destek kullanılıyor; rakiplik yalnızca mevcut takım verisiyle doğrulanıyor.
- Otomatik ses yanıtı tek kanaldan iletiliyor; yazıya düşerse takım kanalı kullanılıyor. Sessiz sonuçta arayüz tekrar idle durumuna geçiyor.
- AI yanıt talimatı doğrulanmamış konum, ekonomi ve gerçekleştirilmemiş eylem iddialarını açıkça dışlıyor. Çevrimdışı genel yanıtta rastgele taktik veya hakaret yerine açıklama isteniyor.
- Çalışma zamanındaki özet yalnızca `incoming_text` alanıyla açıkça işaretlenen, işlenmiş gelen mesajları sayıyor. Üretilmiş GSI/radar/makro satırlarını insan tepkisi gibi saymıyor.

## Sınırlar ve doğrulama

Bu çalışma yazılı sohbet kaydı ve kaynak kod analizidir; geçmiş ses kayıtları bulunmadı ve sesli iletişimin tamamı değerlendirilmedi. Mesaj sınıflandırması anahtar kelime tabanlıdır; ironiyi, kişileri, kime hitap edildiğini ve uzun bağlamı kesin çözmez. Sessizlik isteği o mesaj için cevap üretimini durdurur; kalıcı mikrofon susturma ayarı değildir. Çalışma zamanı özeti soğuma/busy filtrelerinden önceki bütün sohbeti temsil etmez. Canlı maçta oyuncu memnuniyetinin arttığı henüz ölçülmedi.

Regresyon testleri gerçek kısa taktik mesajlarını, sessizlik isteklerini, uydurulmuş drop/konum iddiasının engellenmesini ve üretilmiş olayların özetten dışlanmasını kapsıyor.
