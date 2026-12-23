"""Bilinen durumlar için elle yazılmış cevaplar. Modele örnek olarak verilir; model uygun cevap çıkaramazsa doğrudan kullanılır."""
from typing import Dict, List

LINES: Dict[str, Dict[str, List[str]]] = {
    "vote_no": {"tr": ["kimse atılmasın, devam edelim", "gerek yok atmaya ya, oynayalım", "tamamdır, atılmasın kimse"],
                "en": ["no kicks, let's just play", "yeah nobody needs to get kicked", "got you, let's keep the team together"],
                "ru": ["никого не кикаем, играем дальше", "да, кик тут ни к чему", "понял, оставляем команду как есть"]},
    "surrender": {"tr": ["bir el daha deneyelim, belli olmaz", "dur ya daha bitmedi", "bırakma hemen, dönülür bu maç"],
                  "en": ["one more round, then we talk", "nah we can still turn this", "too early to give up"],
                  "ru": ["давай ещё раунд, потом решим", "рано сдаваться, ещё вытащим", "не, ещё поиграем"]},
    "vote_yes": {"tr": ["biraz daha bekleyelim, belki döner", "gelmezse atarız artık", "bana uyar, oylamayı aç"],
                 "en": ["give it a minute, maybe he's back", "fine by me if he stays like this", "start the vote then"],
                 "ru": ["подождём минуту, вдруг вернётся", "если так и будет, я за", "ну запускай голосование"]},
    "lag": {"tr": ["geçmiş olsun, modemi bir kapat aç", "o pingle oynanmaz ya, arka planda indirme var mı", "kötüymüş, biz idare ederiz"],
            "en": ["ouch, try restarting the router", "that's rough, any downloads running", "unplayable, we'll cover for you"],
            "ru": ["жесть, попробуй роутер перезагрузить", "с таким не поиграешь, может качается что-то", "держись, мы прикроем"]},
    "hardware": {"tr": ["hay aksi, hallet gel bekleriz", "tam zamanını bulmuş ya, geçmiş olsun", "sorun yok, biz idare ederiz"],
                 "en": ["worst timing ever, go fix it", "rip, we'll hold until you're back", "no stress, we'll manage"],
                 "ru": ["вовремя, конечно, чини, мы подождём", "эх, держись, мы справимся", "не парься, прикроем"]},
    "away": {"tr": ["tamamdır, bekliyoruz", "hallet gel, acele etme", "sıkıntı yok, biz buradayız"],
             "en": ["no rush, we'll be here", "all good, take your time", "sure, we'll hold on"],
             "ru": ["давай, ждём", "не торопись, мы тут", "без проблем, подождём"]},
    "leaving": {"tr": ["eyvallah, güzel oyundu", "görüşürüz, kendine iyi bak", "sağlık olsun, sonra yine oynarız"],
                "en": ["take care, good games", "see you next time", "all good, thanks for playing"],
                "ru": ["давай, хорошо поиграли", "удачи, увидимся", "пока, спасибо за игру"]},
    "stop_typing": {"tr": ["haklısın, sustum", "tamam tamam, oyundayım", "doğru, odaklanıyorum"],
                    "en": ["fair, focusing now", "ok ok, back to it", "you're right, hands on the mouse"],
                    "ru": ["справедливо, играю", "всё, молчу", "ладно, сосредоточился"]},
    "hours": {"tr": ["saymayı bıraktım çoktan", "ailemin bildiğinden fazla", "söylesem üzülürsün"],
              "en": ["stopped counting a long time ago", "more than I'd ever admit", "enough to be embarrassed"],
              "ru": ["давно перестал считать", "больше, чем готов признать", "лучше не спрашивай"]},
    "origin": {"tr": ["internetten geliyorum, sen nerelisin", "haritanın dışından, sen", "o sır, önce sen söyle"],
               "en": ["the internet mostly, you?", "somewhere with bad wifi, what about you", "you first, where are you from"],
               "ru": ["из интернета, а ты", "сначала ты скажи, откуда", "секрет, а сам откуда"]},
    "plans": {"tr": ["iyilik, oyundayım, sen ne yapıyorsun", "buradayım işte, sende ne var ne yok", "plan yok, sen"],
              "en": ["nothing much, just gaming, you?", "no big plans, what about you", "doing fine, how are you"],
              "ru": ["да ничего, играю, а ты", "планов нет, а у тебя", "нормально всё, сам как"]},
    "bot_talk": {"tr": ["bot olsam daha az ölürdüm", "öyleyse de skor ortada", "iltifat olarak alıyorum"],
                 "en": ["a bot would die less than me", "I'll take that as a compliment", "beep boop, check the score"],
                 "ru": ["бот бы умирал реже", "приму как комплимент", "бип-буп, глянь на счёт"]},
    "buy_advice": {"tr": ["haklısın, bu el biriktirelim", "tamam, pahalı almıyorum", "doğru, toparlanınca alırız"],
                   "en": ["true, let's save this one", "fair, no expensive buys", "agreed, we buy next round together"],
                   "ru": ["согласен, этот копим", "да, дорогое не берём", "верно, потом закупимся вместе"]},
    "apology": {"tr": ["sorun değil, takma kafana", "olur öyle, devam", "hiç dert etme"],
                "en": ["no worries at all", "all good, happens to everyone", "don't sweat it"],
                "ru": ["ничего страшного", "всё нормально, бывает", "не парься"]},
    "insult": {"tr": ["bu kadar sinir iyi değil, su iç", "tamam, kendini iyi hissettiysen devam", "laf çok da skor nerede"],
               "en": ["deep breath, it's just a game", "feel better now?", "big words, small scoreboard"],
               "ru": ["выдохни, это просто игра", "полегчало?", "слов много, а счёт где"]},
    "luck": {"tr": ["şans da çalışana gelir", "her el şanslıyım nedense", "olsun, sayıldı mı sayıldı"],
             "en": ["lucky every round then", "still counts though", "practice makes lucky"],
             "ru": ["везёт каждый раунд, странно", "но засчитали же", "везёт сильнейшим"]},
}
_MIC = {True: {"tr": ["geliyor, net duyuyorum", "duyuyorum, devam et"], "en": ["yep, loud and clear", "I hear you fine"], "ru": ["слышу отлично", "да, слышно хорошо"]},
        False: {"tr": ["ses gelmiyor bende, ayarına bak", "ben duymadım, mikrofonu kontrol et"], "en": ["can't hear you, check your mic", "nothing on my side, check settings"],
                "ru": ["не слышу тебя, проверь микрофон", "у меня тишина, глянь настройки"]}}


def lines(name: str, lang: str, voice: bool = False) -> List[str]:
    if name == "mic_check":
        return list(_MIC[voice].get(lang) or _MIC[voice]["en"])
    entry = LINES.get(name) or {}
    return list(entry.get(lang) or entry.get("en") or [])
