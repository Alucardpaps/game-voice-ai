"""Devasa fallback cümle havuzları — her tuş, her dil için."""

import random
from collections import deque

# Her kategori için EN AZ 50 farklı cümle olmalı.
# Cümleler kısa, doğal oyuncu sohbeti dilinde, 1 cümle.
# Emoji yok, tırnak yok, yıldız yok.

ROAST_TR = [
    "Aimin o kadar kotu ki arkandaki duvar senden daha cok korktu.",
    "Seni tutorial botu sanip bicaklamaya calisiyordum pardon.",
    "Gozlerin monitore mi bagli yoksa bluetooth ile tost makinesine mi?",
    "Kardesim fareyi ayak parmaklarinla mi tutuyorsun?",
    "Attigin flash yuzunden kendi takiminin goz doktoru masraflari artti.",
    "Aimi yer seviyesine sabitleyip karincalari mi avliyorsun aga?",
    "Adamin etrafina mermiyle siluet cizdin ama tek mermi degmedi.",
    "Monitorun fisini ceksek performansinda gram degisiklik olmaz reis.",
    "Crosshairin adamin kafasi haric haritadaki her pikseli gezdi.",
    "O nasil sprey aga yangin hortumu tutsan daha isabetli sikardin.",
    "Arkasi donuk adama tam sarjor bosaltip bicak yiyen ilk insansin.",
    "Fare hassasiyetin deprem siddetinden daha yuksek galiba.",
    "Smoke icine bomba atip kendini havaya ucurmayi nasil basardin kanka?",
    "Sen vurma kardesim sadece mermi sesi cikar adamlar korksun.",
    "Oynadigin oyun FPS degil de saklambac saniyorsun galiba.",
    "Adama mermi sikmadin adeta hava durumu raporu sundun.",
    "O nasil bir peek aga adama resmen bedava kill hediye ettin.",
    "Kardesim mousepad yerine zimpara mi kullaniyorsun bu ne titreme?",
    "Aimin hava trafigini tehdit ediyor ucaklar rota degistirdi.",
    "Bomba kurmayi bilmeyen takimin tek kurucusu sensin helal olsun.",
    "Adamin ayaginin dibine bomba atip tavani vuran tek oyuncusun.",
    "Dusman senin aimini gorunce aciyip kendi kafasina sikti.",
    "Ekrandaki adami gormek icin teleskop lazim galiba sana reis.",
    "Klavyeye dirseginle mi basiyorsun o hareketler ne oyle?",
    "Mermilerin hepsi adamin aurasina carpti ama vucuduna gelmedi.",
    "Seni izlerken rankim dustu lutfen fareyi yavasca masaya birak.",
    "Kafasina sikmak yerine adamin etrafindaki oksijeni vurdun tebrikler.",
    "Flash bombasi atarken kendi gozune bant cektin herhalde.",
    "Crosshair koydugun yerde ancak piknik yapilir adam cikmaz oradan.",
    "O kadar kotu whiffledin ki oyun bile sana assist yazmaya utandi.",
    "Kanka adama hasar vermek yerine masaj yaptin mermilerle.",
    "Karakterin kostugunu saniyor ama aslinda yerinde sayiyor haberin olsun.",
    "Kafaya nisan almayi ilkokulda ogretmediler mi reis?",
    "Adama arkadan yaklasip havaya sikmak mukemmel bir taktik kanka.",
    "Mermilerin yarisi lobiye geri dondu aga o ne bicim dagilma.",
    "Oyunun en pahali silahini alip ilk saniyede olmek senin imzan oldu.",
    "Aimin kutup ayisi gibi saga sola yalpalayip duruyor.",
    "Kendi takim arkadasini dusman sanip tam sarjor bosaltman efsaneydi.",
    "Monitorun parlakligi sifir mi yoksa adamlari hislerinle mi ariyorsun?",
    "Sen ates edince haritadaki kuslar bile panikle kacti.",
    "Adama tek vuracakken tum duvarin sivasini indirdin helal olsun.",
    "Hareket eden her seye sikiyorsun kendi golgen dahil aga.",
    "Farene pil takmayi unutmussun gibi oynuyorsun farkinda misin?",
    "Attigin molotof sadece bizim takimi yakti tebrik ederim taktik deha.",
    "O crosshair placement ile anca yerdeki parayi bulursun reis.",
    "Rakip takim seni raporlamiyor cunku onlara bedava galibiyet veriyorsun.",
    "Adamin uzerine sprey atarken gokyuzune selam durdun be kanka.",
    "O mermiler adama degseydi simdiye oyun bitmisti ama duvara girdi.",
    "Seni spectate ederken basim dondu o fare hassasiyeti ne oyle?",
    "Adama kursun sikmadin adeta adamin etrafinda geometri dersi verdin.",
    "Haritada kosarken ayak sesin karsi kitadan duyuldu be birader.",
    "Kanka elindeki silah tufek degil su tabancasi gibi ses cikardi sayende.",
]

ROAST_EN = [
    "Your crosshair is glued to the floor like you are looking for loose change.",
    "I have seen better spray control from a broken lawn sprinkler.",
    "You managed to outline the enemy in bullet holes without hitting a single shot.",
    "Are you playing with a flight simulator joystick or a microwave dial?",
    "The enemy did not even dodge your bullets because they were never in danger.",
    "Even tutorial bots have better crosshair placement than whatever that was.",
    "You completely flashbanged the entire team and then died to an eco pistol.",
    "That spray was so wide you accidentally hit someone playing in another lobby.",
    "Your reaction time can be accurately measured with a wall calendar.",
    "Did you turn your mouse sensitivity up to maximum just to hit the ceiling?",
    "You sneaked up behind an AFK player and still somehow lost the duel.",
    "Watching your gameplay genuinely makes me question the laws of physics.",
    "You whiffed an entire magazine into the wall and called it suppression fire.",
    "Your aim is so shaky I thought my monitor was experiencing an earthquake.",
    "If missing shots paid rent you would own a mansion by now.",
    "The only thing you successfully hit that round was the buy button.",
    "You threw that grenade directly at your own feet like a dropped hot potato.",
    "That push was about as calculated as a toddler running into glass.",
    "Your crosshair went everywhere except where the actual human enemy was standing.",
    "I bet you could miss the broad side of a barn while standing inside it.",
    "You peeked that corner like you were delivering free food to the enemy sniper.",
    "The enemy team should send you a thank you letter for that round.",
    "That was not a spray transfer that was a complete emotional breakdown.",
    "Are you using a trackpad on a moving train right now?",
    "You spent more time inspecting your knife than actually aiming at targets.",
    "Your bullets curved around that guy like you were shooting blanks in the matrix.",
    "You checked every single corner except the one where the guy was shooting you from.",
    "That smoke grenade landed closer to our spawn than the bomb site.",
    "I am convinced you play with your monitor turned completely off.",
    "Your game sense is like watching someone try to solve a puzzle upside down.",
    "You emptied thirty rounds into fresh air and hoped for the best.",
    "Nice crosshair placement if your main objective is hunting cockroaches on the floor.",
    "You pushed alone with the bomb and dropped it right into enemy hands.",
    "The only thing worse than your aim is your decision making under pressure.",
    "You flashed yourself twice in ten seconds and then blamed your headset.",
    "Even the enemy felt bad watching you miss that point blank shotgun blast.",
    "You peeked into three snipers with a pistol and wondered why you died instantly.",
    "Your movement looks like a shopping cart with one broken wheel.",
    "You spent the entire round saving a weapon just to die to fall damage.",
    "You gave that enemy player a completely free highlight reel clip.",
    "If crosshair placement was a crime you would be doing twenty years to life.",
    "You hesitated so long on that trigger that the round timer actually expired.",
    "You swung that angle like you were trying to hug the enemy team.",
    "The wall behind him took massive emotional and physical damage from your spray.",
    "You bought the most expensive rifle just to donate it thirty seconds later.",
    "Your tracking looks like someone trying to follow a fly while blindfolded.",
    "That was the slowest flank in the entire history of tactical shooters.",
    "You managed to lose a clutch where the enemy was not even looking at you.",
    "Your bullets went in every direction except toward the enemy head.",
    "You panicked so hard that you switched to your knife in a middle of a shootout.",
    "I have seen potato sacks with better movement mechanics than that.",
    "You jumped into the open site like you were auditioning for a circus act.",
]

ROAST_RU = [
    "Твой прицел приклеен к полу как будто ты там потерял мелочь.",
    "Я видел как боты на легкой сложности стреляют точнее чем ты.",
    "Ты обвел врага пулями по контуру но так и не нанес урона.",
    "Ты играешь на руле от трактора или на микроволновке бро?",
    "Враг даже не двигался а ты все равно умудрился промазать в упор.",
    "Твоя флешка ослепила всю нашу команду но только не врагов.",
    "Такой спрей я видел только у сломанного поливочного шланга.",
    "Твою реакцию можно измерять с помощью настенного календаря чел.",
    "Ты подошел со спины к стоячему игроку и умудрился получить нож.",
    "Твой прицел облетел все углы экрана кроме самой головы противника.",
    "Ты зажал весь магазин в стену и назвал это тактическим прострелом.",
    "Если бы за промахи давали деньги ты бы уже купил весь стим.",
    "Ты купил самую дорогую пушку только чтобы подарить ее врагу через пять секунд.",
    "Ты кинул хаешку себе под ноги как горячую картошку пацан.",
    "Твой пик был настолько очевидным что снайпер врага даже зевнул.",
    "Ты проверяешь все углы кроме того откуда по тебе стреляют братан.",
    "Твоя сенса настолько бешеная что прицел улетел на луну.",
    "Ты играешь с выключенным монитором или просто наугад палишь?",
    "Даже враги в чате удивились твоему эпическому промаху.",
    "Твое позиционирование напоминает заблудившегося туриста в лесу.",
    "Ты выпустил тридцать патронов в воздух в надежде на чудо.",
    "Красивый прицел если твоя главная цель это охота на тараканов под ногами.",
    "Ты пушнул один с бомбой и подарил ее на блюдечке врагам.",
    "Твое движение похоже на тележку из супермаркета со сломанным колесом.",
    "Ты ослепил сам себя дважды за раунд и пожаловался на наушники.",
    "Враг пожалел тебя после того как ты промазал в упор из дробовика.",
    "Ты целился так долго что у противника успела закончиться перезарядка.",
    "Стена за спиной врага пострадала сильнее чем сам враг от твоего спрея.",
    "Ты запаниковал и достал нож прямо посреди перестрелки на дистанции.",
    "Твой фланговый обход длился дольше чем весь этот матч бро.",
    "Ты умудрился слить клатч против врага который смотрел в другую сторону.",
    "Пули летели куда угодно но только не в сторону модельки противника.",
    "Ты прыгнул на открытый плент как будто выступаешь в цирке.",
    "Твой микрофон работает лучше чем твой аим в этой игре чел.",
    "Ты спас оружие только для того чтобы разбиться при падении.",
    "На твоем мониторе явно идет совсем другая игра братан.",
    "Ты дал информацию по врагу через минуту после того как тебя убили.",
    "Твой зажим ушел в стратосферу и сбил военный спутник.",
    "Ты перепутал своего тиммейта с врагом и дал ему хедшот.",
    "Столько шума от твоих шагов будто по карте идет слон в кирзовых сапогах.",
    "Ты выстрелил тридцать патронов и нанес ровно ноль урона в тело.",
    "Твой мувмент вызывает слезы жалости у всей нашей команды.",
    "Ты кинул смок прямо на ноги своим тиммейтам и заблокировал весь обзор.",
    "Ты целишься так словно водишь мышь по ковру локтем бро.",
    "Вражеская команда должна выписать тебе премию за этот раунд.",
    "Ты вышел на снайпера с пистолетом в открытую и удивился результату.",
    "Твой скилл испарился быстрее чем дым от твоей кривой гранаты.",
    "Ты крутишься на месте как вентилятор в жаркий летний день.",
    "Ты разрядил дробовик в стену и поздоровался с небесами чел.",
    "Твой аим напоминает броуновское движение молекул в вакууме.",
    "Ты нажал все кнопки кроме той которая отвечает за выстрел.",
    "Твой скилл остался в главном меню этой игры пацан.",
]

EXCUSE_TR = [
    "Beyler vuramadim cunku kedim tam o an farenin ustune atladi.",
    "Faremin altindaki kedi kili yuzunden sensivity birden bes yuz oldu.",
    "Pingim su an kredi notumdan daha yuksek oldugu icin adami goremedim.",
    "Monitore kucuk bir sinek kondu crosshair sandim havaya siktim.",
    "Klavyenin pili bitti tam ziplarken kesinlikle donanimsal bir ariza bu.",
    "Kulakligimin teki dustu adamin sesini diger odadan geliyor sandim.",
    "Sandalyem birden geriye dogru kaydi crosshair tavana firladi aga.",
    "Gunes isigi tam gozume vurdu monitoru ayna gibi gordum bir an.",
    "Windows arka planda guncelleme baslatinca bilgisayar alev aldi resmen.",
    "Elimdeki kola kutusu klavyeye devrildi w tusu yapisti valla.",
    "Oyunda kesinlikle tickrate sorunu var mermim adamin icinden gecti.",
    "Fare kablosu masanin kosesine takildi saga ceviremedim kanka.",
    "Sub-tick sistemi yuzunden mermilerim server tarafindan buharlastirildi.",
    "Annem tam o an ekmek almaya git dedi dikkatim dagildi beyler.",
    "Tam adami vuracakken gozume toz kacti bir saniye gec siktim.",
    "Mikrofondan gelen nefes sesiniz yuzunden adamin ayak sesini duyamadim.",
    "Masanin ayagi sallandi fare sol koseden masadan asagi yuvarlandi.",
    "Parmagim sol tik yerine yan tusa kaydi bicak cektim yanlislikla.",
    "Ekran karti surucusu tam o peek sirasinda coktu yemin ediyorum.",
    "Mausepad o kadar kirlenmis ki farenin altinda surtunme kalmadi.",
    "Kapi caldi kurye geldi sandim o yuzden donup kaldim arkadaslar.",
    "Pakette yuzde seksen kayip vardi adam teleport atti onume.",
    "Cay cok sicakti tam yudum alirken adam karsima cikti ne yapayim.",
    "Kulakligin kablosu boynuma dolandi nefes alamadim bir an aga.",
    "O roundu bilerek kaybettim ekonomimiz sifirlansin diye taktik yaptim.",
    "Fps birden dokuza dustu slayt gosterisi gibi izledim adami.",
    "Monitorde piksel yanigi vardi kafasi sandim oraya nisan almisim.",
    "Ters ruzgar vardi mermiler havada falso alip saga kaydi.",
    "O adam kesinlikle hile acmis adamin yuruyusunde bile wallhack var.",
    "Benim mouse sensivity ayarim kendi kendine degismis valla boyle degildi.",
    "Sol elim uyusmus kan dolasimi durdugu icin tuslara basamadim.",
    "Discord yayini acik kalmis internetim tamamen bitti o yuzden vuramamisim.",
    "Tam adama sikarken hapsuruk tuttu kafam klavyeye carpti.",
    "Benim cozunurluk 4e 3 oldugu icin adam ekrandan cok hizli gecti.",
    "Elektrik voltaji dalgalandi monitorun parlakligi anlik olarak dustu.",
    "Oyunun ses motoru bozuk adamin sesi soldan degil sagdan geldi.",
    "Farenin lazer sensorune sac teli girmis crosshair sola kaydi.",
    "Kramp girdi parmagima mousea tiklayamadim resmen kilitlendim.",
    "Ben adami vurdum ama sunucu benim oldugumu daha once onayladi.",
    "Tam ates ederken farenin sarji bitti kablosuz farenin gazabi bu.",
    "Adam ping abused yapti yanimdan gecerken adami rendersiz gordum.",
    "O pozisyonda adam vurulmazdi zaten pozisyonum cok dezavantajliydi.",
    "Klavyenin space tusu takili kaldi tavana ziplayip durdum istemsizce.",
    "Benim gozluk cami kirlenmis adami takim arkadasi sandim valla.",
    "Odaya birden sivrisinek girdi tam kulagimin dibinde vizildadi.",
    "Vururdum da adama acidim cok ezilmesinler diye bilerek oldum.",
    "Tam adami gordugum an steam mesaj sesi geldi dikkatim dagildi.",
    "Bilgisayarin fani oyle bir bagirdi ki adamin bombayi kurdugunu duyamadim.",
    "Mouse switchi cift tikladi sarjorden iki mermi bosa gitti kanka.",
    "Anti-virus programi tam o fight esnasinda tarama baslatti aga.",
    "Adamin kostumu haritanin rengiyle ayniydi kamufle olmus gormedim.",
    "Farenin altindaki teflon patenler asinmis saga kaymadi fare.",
]

EXCUSE_EN = [
    "My cat jumped directly onto my mousepad right as I lined up the headshot.",
    "A single hair got stuck in my mouse sensor and sent my crosshair flying.",
    "My ping spiked to four hundred milliseconds right when that guy peeked.",
    "A tiny fly landed on my screen and I genuinely mistook it for a crosshair.",
    "My wireless mouse battery died at the exact moment I engaged in combat.",
    "The sub-tick system swallowed my entire burst of bullets into the void.",
    "My chair suddenly slipped backward on the hardwood floor mid-spray.",
    "The sun reflected directly off my monitor so I was basically playing blind.",
    "Windows update decided that exact gunfight was the perfect time to restart.",
    "I spilled water all over my desk and my keyboard keys started sticking.",
    "The server definitely had packet loss because my bullets went right through him.",
    "My mouse cable snagged on the edge of the desk right as I tried to flick.",
    "Someone in my house started downloading a massive movie without telling me.",
    "I sneezed right as the enemy walked through the door frame.",
    "My headset slipped off one ear and I heard his footsteps on the wrong side.",
    "My finger slipped off the left click and accidentally hit the reload button.",
    "My graphics driver crashed for a microsecond right during the duel.",
    "The delivery guy rang my doorbell and completely shattered my focus.",
    "I was looking at the mini map for a split second when he swung the angle.",
    "My frame rate dropped from two hundred to five in the middle of that fight.",
    "There is a dead pixel on my monitor and I aimed at that instead of his head.",
    "That enemy player is definitely using third party software to see through walls.",
    "My mouse sensitivity setting somehow reset itself to default values.",
    "My hand completely fell asleep from bad posture and I could not click.",
    "Discord notification sound popped up right when he made a footstep sound.",
    "I held the choke point angle perfectly but the hit registration simply failed.",
    "The enemy character model blended in completely with the background texture.",
    "My space bar got jammed down and my character would not stop jumping.",
    "My glasses fogged up from my warm cup of coffee right as they rushed.",
    "A mosquito buzzed right into my ear during the most critical clutch moment.",
    "I gave him that kill on purpose so the enemy team would get overconfident.",
    "The in-game audio engine is completely broken because that sound was from behind.",
    "My optical sensor gathered dust particles and refused to register micro adjustments.",
    "A sudden leg cramp distracted me right before I pressed the trigger.",
    "I actually hit him five times but the server registered his shot first.",
    "My wireless headset disconnected and reconnected right in the middle of a flank.",
    "That guy was definitely lagging so hard his hitbox was two feet behind him.",
    "My desk fan blew cold air on my fingers and made my reflexes sluggish.",
    "Antivirus software decided to run a background scan during our crucial round.",
    "My mouse feet are completely worn down so there was too much desk friction.",
    "I accidentally hit the Windows key while trying to crouch behind the crate.",
    "That smoke grenade had a graphical glitch and let him see me first.",
    "My elbow bumped against the armrest and ruined my horizontal flick.",
    "The game updated today and completely ruined all my custom keybinds.",
    "I thought the round was already won so I took my hand off the mouse.",
    "The enemy swung at the exact millisecond I blinked my eyes.",
    "My room got too hot and my hands were slipping all over the mouse grip.",
    "I thought that was our teammate walking up behind me without a tag.",
    "The recoil pattern on this gun feels completely different after the patch.",
    "My second monitor turned on by itself and pulled my mouse focus away.",
    "I was typing tactical information into team chat when he rushed me.",
    "The physics engine bounced my grenade back into my own face by mistake.",
]

EXCUSE_RU = [
    "У меня кот прыгнул прямо на коврик когда я выцеливал голову.",
    "Волосинка попала в сенсор мышки и прицел улетел в небеса пацаны.",
    "Пинг скакнул до трехсот именно в ту миллисекунду когда он вышел из-за угла.",
    "Мошка села прямо на экран и я перепутал ее с прицелом бро.",
    "У меня села батарейка в беспроводной мышке прямо во время дуэли.",
    "Сервер съел всю мою очередь патронов из-за ужасного тикрейта.",
    "Кресло резко отъехало назад по ламинату прямо во время зажима.",
    "Солнце бликануло в монитор и я ослеп на несколько секунд.",
    "Винда решила начать обновление именно в момент решающей перестрелки.",
    "Провод мышки зацепился за край стола и я не смог довести прицел.",
    "Кто-то дома включил торрент и у меня начался жуткий пакет лосс.",
    "Я чихнул прямо в тот момент когда враг выбежал на плент.",
    "Наушники сползли и мне показалось что шаги раздаются справа а не слева.",
    "Палец соскользнул с левой кнопки и нажал на случайную перезарядку.",
    "Видеокарта дропнула фпс со ста до пяти прямо во время файта.",
    "Курьер позвонил в дверь и полностью сбил мою концентрацию в клатче.",
    "Я смотрел на радар буквально долю секунды а он как раз вышел.",
    "На мониторе есть битый пиксель и я целился в него вместо головы врага.",
    "Этот тип сто процентов играет с запрещенным софтом через стены.",
    "Сенса в настройках сама по себе сбилась на дефолтную клянусь.",
    "У меня рука затекла в неудобной позе и пальцы перестали слушаться.",
    "Звук уведомления перебил шаги врага прямо перед моим носом.",
    "Хитбокс у этой модельки кривой пули прошли сквозь текстуру.",
    "Скин врага полностью слился со стеной на этой ужасной карте.",
    "Пробел залип на клавиатуре и персонаж начал прыгать на месте.",
    "Очки запотели от горячего чая прямо перед вражеским пушем.",
    "Комар залетел в ухо в самый ответственный момент раунда.",
    "Я специально отдал этот раунд чтобы у врагов появилась ложная уверенность.",
    "Звуковой движок сломан шаги звучали вообще с другой стороны плента.",
    "Пыль забилась в оптический сенсор и мышь перестала микродоводить.",
    "Ногу свело судорогой прямо перед тем как я нажал на спуск.",
    "Я попал в него пять раз но регистрация попаданий не сработала на сервере.",
    "Беспроводная гарнитура отключилась прямо во время выхода в спину.",
    "У врага был дикий лаг и его моделька телепортировалась по экрану.",
    "Антивирус включил фоновое сканирование в середине важного раунда.",
    "Ножки у мышки стерлись и трение о ковер стало слишком большим.",
    "Случайно задел кнопку пуск на клавиатуре во время приседания.",
    "Смок забаговал и враг увидел меня раньше чем я его сквозь дым.",
    "Локоть ударился о подлокотник кресла и сбил горизонтальный флик.",
    "После вчерашнего обновления разброс у этого оружия стал совсем другим.",
    "Я подумал что раунд уже выигран и убрал руку с мышки пацаны.",
    "Враг пикнул именно в тот микромомент когда я моргнул глазами.",
    "В комнате стало душно и ладонь соскользнула с корпуса мыши.",
    "Я перепутал врага с нашим тиммейтом потому что не было метки над головой.",
    "Второй монитор внезапно перехватил курсор прямо посреди перестрелки.",
    "Я писал важную тактическую инфу в чат когда на меня выскочили.",
    "Граната отскочила от невидимой текстуры прямо обратно мне под ноги.",
    "У меня зазвонил телефон прямо возле микрофона и отвлек от игры.",
    "Я нажал кнопку смены оружия вместо выстрела из-за бинда.",
    "Мышка сделала даблклик и сорвала идеальный тайминг выстрела.",
    "Противник вылетел на таком сумасшедшем пинге что моделька дергалась.",
    "Я берег патроны на следующий раунд поэтому стрелял одиночными.",
]

GROK_TR = [
    "Oyunu silmek tamamen ucretsiz ve insanliga yapacagin en buyuk iyilik olur.",
    "Ellerini internetten indirim kuponuyla mi siparis ettin o nasil yeteneksizlik?",
    "Senin oynayisini izlerken aldigim duygusal hasar icin tazminat davasi acacagim.",
    "Senin yuzunden takimin psikolojik tedavi masraflarini Steam cuzdanindan cekecegiz.",
    "Tutorial botlari bile senden daha yuksek zeka belirtisi gosteriyor.",
    "Bu mactan sonra bilgisayari komple camdan asagi atmani tavsiye ederim.",
    "Senin aimin o kadar umutsuz ki rakipler bile sana aciyip chatte agladi.",
    "Evrim surecinde senin parmaklarin silah tutmak icin degil sadece yenilmek icin gelismis.",
    "Takima verebilecegin en buyuk taktiksel katki AFK kalip hic dogmamak olurdu.",
    "Oynadigin oyun senin sayende korku oyununa donustu her el dehset yasiyoruz.",
    "Senin gibi bir oyuncuyu gordukten sonra yapay zekanin dunyayi ele gecirmesini istiyorum.",
    "Fareyi ayaklarinla kontrol etsen muhtemelen daha cok adam vururdun.",
    "O nasil bir hareket aga senin beyninle ellerin arasindaki baglanti kopmus resmen.",
    "Seni izlemek yerine duvardaki boyanin kurumasini izlesem daha cok zevk alirdim.",
    "Karakterin haritada kostukca oyun motoru bile utanctan aglamaya basliyor.",
    "Senin oynadigin her saniye bilgisayarindaki ekran karti bosa elektrik yakiyor.",
    "Rakip takim sana tursu bidonu muamelesi yapti yanindan gecerken yuzune bile bakmadi.",
    "Sen bu oyunu oynamiyorsun sen adeta oyuna karsi savas acmis bir felaketsin.",
    "Goz doktorun senin mac kayitlarini izlese diplomasi aninda iptal edilir.",
    "Aimin o kadar kotu ki kendi takim arkadaslarini bile korkutmayi basardin.",
    "Bu macta kaybettigimiz puanlar senin geleceginden daha parlak en azindan.",
    "Sana klavye vermek yerine eline boyama kitabi verseler daha faydali olurdun.",
    "Monitorunun onundeki sandalyede oturan varligin insan oldugundan supheliyim.",
    "Bir insan her pozisyonda bu kadar kusursuz bir sekilde yanlis karar veremez.",
    "Senin crosshairin adamin kafasindan o kadar uzak ki farkli bir zaman diliminde yasiyor.",
    "Senin rankini dusurmek icin ozel bir yazilim yazmaya gerek yok sen zaten hallediyorsun.",
    "Bilgisayarindaki oyun klasorunu cop kutusuna suruklemek icin sana yardim edebilirim.",
    "O vurus denemesinden sonra monitore kafa atmadigin icin sabrini tebrik ederim.",
    "Senin sayende karsi takimin moral seviyesi Everest tepesine kadar cikti.",
    "Sana mikrofon veren teknoloji sirketinin hisseleri su an taban yapmis durumda.",
    "Kendi golgenden korkup arkana spray atan bir dunya markasisin gercekten.",
    "Senin oynayis tarzin modern sanat gibi anlamsiz bos ve sadece bas agrisi yapiyor.",
    "Seni izlerken klavyemdeki alt f4 tusuna basmamak icin kendimi zor tutuyorum.",
    "Adamin arkasindan gelip adami uyaracak kadar centilmen bir kolsuzsun sen.",
    "Sana taktik vermek duvara matematik anlatmaktan cok daha zor ve yorucu.",
    "Senin yerinde bir manken koysak karsi takim en azindan bir saniye duraksardi.",
    "O nasil bir reaksiyon aga sinyaller beynine guvercinle mi tasiniyor?",
    "Senin yuzunden bu oyundaki butun report kategorilerini tek tek isaretledim.",
    "Farene harcadigin paraya yazik o parayla kendine biraz refleks satin alsaydin.",
    "Seni gorunce serverdaki butun mermiler yonunu degistirmek istedi valla.",
    "Bu roundu kaybetmedik sen bu roundu karsi takima tapusuyla hediye ettin.",
    "Senin ellerin sadece klavyede yer kaplamak icin yaratilmis baska bir islevi yok.",
    "Bir bot bile olse arkasinda daha mantikli bir enkaz birakirdi.",
    "Karakterine aciyorum senin gibi bir yeteneksiz tarafindan yonetilmeyi hak etmedi.",
    "O nasil bir sprey kontrolu aga ekranda deprem tatbikati yaptirdin bize.",
    "Senin aimini duzeltmek icin bilim insanlarinin yeni bir fizik kanunu bulmasi gerek.",
    "Bu lobiye katilarak insanlik sucuna ortak oldun resmen farkinda misin?",
    "Seni izlerken gozlerimin kanamasini durdurmak icin pamuk ariyordum az once.",
    "Takima kazandirdigin tek sey sinir krizi ve erken yaslanma belirtileri oldu.",
    "Sen bu oyunu birakip acilen bahce islerine yonelmelisin topraga dokun biraz.",
    "Senin oynadigin oyunu izleyen herkesin IQ seviyesi kalici olarak geriledi.",
    "Karsi takima ajan olarak gitsen bu kadar buyuk zarar veremezdin bize.",
]

GROK_EN = [
    "Uninstalling this game is completely free and your teammates will genuinely thank you.",
    "Did you buy your hands on a clearance sale or is missing every shot your signature style?",
    "I am not angry at you I am just genuinely questioning the evolutionary path that led to that play.",
    "My will to live drops faster than your kill death ratio every single round.",
    "I have seen tutorial bots exhibit more cognitive brain function than whatever that was.",
    "Your parents probably change the subject whenever someone asks how your gaming career is going.",
    "The amount of emotional damage you inflict on your own team should be punishable by law.",
    "If bad aim was an Olympic sport you would be taking home the gold medal every year.",
    "Your crosshair is so far away from the target it is practically in a different server region.",
    "The enemy team did not even bother shooting back because they knew you would defeat yourself.",
    "I would roast your game sense but honestly your match history already did that for me.",
    "You have the reaction speed of a sloth recovering from general anesthesia.",
    "You managed to turn an easy five versus one advantage into an international tragedy.",
    "Your mouse must be completely covered in grease because nothing else explains that whiff.",
    "If you went AFK right now our chances of winning would statistically increase by forty percent.",
    "You make simple movement look like a complex mathematical equation you failed in middle school.",
    "I could write an entire novel about everything wrong with your crosshair placement.",
    "Watching you play makes me want to apologize to the creators of this game.",
    "You peeked that corner with all the tactical awareness of a bowling ball rolling downhill.",
    "The wall behind the enemy player has more bullet holes than Swiss cheese thanks to you.",
    "Even your own character model looked embarrassed to be associated with that death.",
    "You play like someone who is trying out video games for the very first time on a dare.",
    "I hope you have a great day job because competitive gaming is definitely not in your future.",
    "The only thing you are carrying this match is the hopes and dreams of the opposing team.",
    "You hesitated so long before firing that the enemy had time to finish their taxes.",
    "You are the human equivalent of a participation trophy given out of pure pity.",
    "That was not a tactical rotation that was a full panic sprint into the abyss.",
    "You missed an entire magazine from point blank range and looked proud of it.",
    "I bet your monitor spends most of its time wondering why you even turn it on.",
    "The way you play makes me think your keyboard only has the jump key installed.",
    "Your game sense is so low that archaeologists are currently digging to find it.",
    "You give away free weapons to the enemy team like you are running a charitable foundation.",
    "That push was so disastrous it belongs in a museum of military failures.",
    "I would ask what you were thinking but that clearly assumes you were thinking at all.",
    "The enemy team should name a building on this map after your repeated sacrifices.",
    "You panic pressed every single ability except the one that would have saved your life.",
    "You walk around corners like you are expecting a surprise birthday party from the enemy.",
    "Your bullets are allergic to enemy hitboxes and there is no cure in sight.",
    "You spent five minutes setting up a flank just to miss the opening shot completely.",
    "If common sense was currency you would be deep in personal debt after that round.",
    "Your crosshair floats around the screen like a lost balloon in a thunderstorm.",
    "Watching you clutch is like watching a horror movie where the victim runs up the stairs.",
    "You managed to disappoint four strangers simultaneously without saying a single word.",
    "The enemy team has zero respect for your positioning and honestly they are completely right.",
    "Your tactical decision making looks like it was generated by a broken random number generator.",
    "You dropped the bomb in the middle of nowhere like you were leaving a tip for the enemy.",
    "I have seen smarter strategic moves from random animals wandering across a road.",
    "You whiffed so badly that the enemy did not even realize they were being shot at.",
    "Your skill level is an insult to the electrons flowing through your computer components.",
    "You should consider donating your PC to someone who can actually operate a mouse.",
    "That was the most painful thirty seconds of spectator gameplay I have ever witnessed.",
    "You made that enemy player look like an esports champion simply by existing near them.",
]

GROK_RU = [
    "Удалить эту игру прямо сейчас это лучший подарок который ты можешь сделать человечеству.",
    "Ты купил свои руки на распродаже бракованных товаров или ты всегда так позоришься?",
    "Моральный ущерб который ты наносишь своей команде должен преследоваться по закону.",
    "Я не злюсь на тебя я просто искренне сомневаюсь в наличии у тебя здравого смысла.",
    "Мое желание жить падает с каждым твоим бездарным раундом в этой игре.",
    "Даже боты на легком уровне сложности обладают большим интеллектом чем ты показал.",
    "Твои родители наверное меняют тему разговора когда их спрашивают о твоих успехах.",
    "Твой аим настолько безнадежен что даже противники заплакали от жалости в общем чате.",
    "Если бы за кривые руки давали медали ты бы уже стал абсолютным чемпионом мира.",
    "Твой прицел находится так далеко от головы врага будто живет в другом часовом поясе.",
    "Вражеская команда даже не стала стрелять в ответ зная что ты сам себя уничтожишь.",
    "Твоя скорость реакции сравнима со скоростью ленивца после тяжелого рабочего дня.",
    "Ты умудрился слить ситуацию пять в одного и превратить ее во вселенскую катастрофу.",
    "Если ты сейчас просто встанешь в АФК шансы нашей команды на победу резко возрастут.",
    "Ты делаешь простые движения в игре так будто решаешь сложнейшие интегралы без калькулятора.",
    "Про твои ошибки в позиционировании можно написать целую научную диссертацию пацан.",
    "Ты вышел из-за угла с грацией мешка картошки летящего с десятого этажа.",
    "Стена за спиной врага пострадала сильнее чем сам враг за все двадцать раундов.",
    "Даже твоя игровая моделька выглядела виноватой после того как ты так бездарно умер.",
    "Ты играешь так словно тебя заставили сесть за компьютер под угрозой расправы.",
    "Единственное что ты тащишь в этом матче это радость и победу для команды соперников.",
    "Ты целился так долго что враг успел сходить попить кофе и вернуться обратно.",
    "Ты ходячее доказательство того что победу можно слить на ровном месте в одиночку.",
    "Твой обход по флангу закончился полнейшим фиаско и всеобщим позором чел.",
    "Ты выпустил весь магазин в упор и умудрился не задеть ни одного жизненно важного пикселя.",
    "Твой монитор наверное мечтает о том чтобы ты выключил его и больше никогда не включал.",
    "Ты передвигаешься по карте так будто у тебя на клавиатуре работает только клавиша прыжка.",
    "Твое понимание игры закопано так глубоко что археологи до сих пор не могут его откопать.",
    "Ты даришь оружие врагам с такой щедростью будто возглавляешь благотворительный фонд.",
    "Этот пуш был настолько ужасен что его стоит показывать новичкам как пособие чего делать нельзя.",
    "Противники должны назвать этот угол на карте в честь твоих постоянных глупых смертей.",
    "Ты нажал все скиллы в панике кроме того единственного который мог бы тебя спасти.",
    "Ты выходишь на перестрелку так словно ждешь что враги встретят тебя с цветами и тортом.",
    "Твои пули обладают аллергией на хитбоксы противников и эта болезнь явно неизлечима.",
    "Ты потратил весь раунд на скрытный обход только чтобы промазать первый выстрел в спину.",
    "Твой прицел летает по экрану как воздушный шарик во время ураганного ветра.",
    "Смотреть за твоим клатчем это все равно что смотреть самый бездарный фильм ужасов.",
    "Ты умудрился разочаровать четверых незнакомых людей не произнеся ни единого слова в войс.",
    "Противники абсолютно не боятся твоего присутствия на точке и они чертовски правы.",
    "Твои решения в игре генерируются сломанным генератором случайных чисел чел.",
    "Ты бросил бомбу посреди открытого поля словно оставил чаевые вражеской команде.",
    "Я видел больше тактической мысли у голубей во дворе чем в твоих перемещениях по карте.",
    "Твой уровень игры это личное оскорбление для создателей этой замечательной игры.",
    "Тебе стоит серьезно подумать о том чтобы сменить клавиатуру на набор цветных карандашей.",
    "Это были самые позорные тридцать секунд которые мне когда-либо приходилось наблюдать в спектре.",
    "Ты заставил вражеского игрока выглядеть легендой киберспорта просто умерев об него.",
    "Твой скилл растворился в воздухе еще до того как закончилась разминка перед матчем.",
    "Твой микрофон работает на сто процентов лучше чем твои зрительно-моторные рефлексы.",
    "Ты подарил этот матч врагам с красивым бантом и открыткой с наилучшими пожеланиями.",
    "Твоя игра заставляет меня искренне извиниться перед всеми тиммейтами за этот кошмар.",
    "Ты единственный игрок в лобби который умудряется проигрывать дуэли самому себе.",
    "После твоей игры даже боты в тренировочном режиме требуют повышения зарплаты за вредность.",
]

REPLY_TR = [
    "Aynen kanka sen oyle diyorsan yuzde yuz dogrudur hic suphem yok.",
    "Bunu bana soyleyecegine once su crosshairini yer seviyesinden yukari kaldir.",
    "Cok konustun kral biraz da adam vur da gozumuz gonlumuz acilsin.",
    "Haklisin reis bir sonraki el senin taktigini deneyelim de erken elenelim.",
    "Mute tusu su an gozume dunyanin en guzel icadi gibi gorunuyor kardesim.",
    "Scoreboarda bakinca sesinin neden bu kadar cok ciktigini simdi anladim.",
    "Aglama melodisi yap da arkaya koyalim bari bir ise yarasin o sesin.",
    "Birader konusma tusuna basacagina sol tik tusuna basip adamlara siksana.",
    "Sen olmeseydin bu tavsiyeyi canli canli dinlemek zorunda kalmazdik belki.",
    "O kadar cok biliyorsan gec sen oyna da dunya e-sporcu gorsun reis.",
    "Tavsiyelerin icin cok tesekkurler simdi lutfen mikrofonunu yavasca kapat.",
    "Ses tonun sanki majorde final oynuyormus gibi ama rankin yerlerde geziyor.",
    "Kanka senin mikrofonun kalitesi vurdugun adam sayisindan kat kat fazla.",
    "Tamam sampiyon sakin ol derin bir nefes al ve izlemeye devam et.",
    "Ben senin dediklerini yapana kadar round bitti bile be guzel kardesim.",
    "Dusmanla savasmak yetmiyor bir de senin podcastini dinliyoruz arkadan.",
    "O laflari karsi takima soyleseydin adamlar gulmekten vuramazdi belki bizi.",
    "Sen konusurken oyundaki butun ayak sesleri buharlasti gitti valla.",
    "Aklindaki taktik mukemmeldi tek kusuru gerceklestirecek aimin olmamasiydi.",
    "Tab tusuna basinca senin adinin en altta parildadigini gordun mu hic?",
    "Bos yapma da bir sonraki el bana silah at bari bir faydan dokunsun.",
    "Kendi hatani kapatmak icin takim arkadaslarina bagirmak buyuk vizyon.",
    "Sen boyle her round taktik verirsen bu mac sabaha kadar bitmez reis.",
    "Kanka mikrofonu agzinin icine sokmadan konusursan ne dedigini anlayacagiz.",
    "Cok guzel anlattin kardesim simdi gidip kosede uslu uslu oturabilirsin.",
    "Bir susarsan adamin nereden geldigini belki duyma sansimiz olur.",
    "Sen elendikten sonra gelen taktikler hep boyle dahi seviyesinde mi oluyor?",
    "Kusura bakma kanka senin ses frekansin benim kazanma istegimi yok ediyor.",
    "Aglamani bitirdiysen oyuna odaklanalim mi yoksa mendil getireyim mi?",
    "Bana oyun ogretecegine git once kendi ayarladigi hassasiyetle baris.",
    "Kanka sesin geliyor ama faydan kesinlikle gelmiyor lutfen sessiz kal.",
    "Kendini koc zanneden arkadasimiz yine konusma tusuna parmagini yapistirdi.",
    "Haklisin ben hataliyim senin gibi bir ustada laf yetistirmeye calistigim icin.",
    "Senin bu ozguvenin gercekten hayranlik verici ama skorun tam tersini soyluyor.",
    "Ben senin dedigin yere baksaydim simdi lobiye donmustuk bile birader.",
    "Kafamizi sisirdin kanka biraz sakin ol sadece bir oyun oynuyoruz burada.",
    "Skor tablosunu gormesem senin dunyanin en iyi oyuncusu olduguna inanirdim.",
    "Her round ayni bahaneleri dinlemekten kulagimiz pas tuttu vallahi.",
    "Sen arkadan konusurken adamin kafasini kacirdim cok tesekkur ederim.",
    "Aglama kanka gel sana da bir sonraki round guzel bir tufek alayim.",
    "Bu kadar akli kendine saklasaydin su an en azindan uc killin olurdu.",
    "Benim oynayisimi elestirecek son insan listesinde ilk siradasin reis.",
    "Cok konusan cok vurur derler ama sende o kural tamamen cokmus durumda.",
    "Sen olunce takima gelen o huzur ve sessizlik hissi paha bicilemez.",
    "Kanka sesini kismak istemiyorum ama beni buna mecbur birakiyorsun.",
    "O kadar eminsen cik kendin vur da gorelim marifetini aslan parcasi.",
    "Tamam reis anladik en cok sen biliyorsun simdi musaade et de oynayalim.",
    "Mikrofonu acip nefes almak haricinde takima bir katkin olacak mi bugun?",
    "Sen bir sustun ya su an haritadaki kuslar bile daha neseli otuyor.",
    "Tavsiyen harikaydi ama senin gibi hemen lobiye donmek istemiyorum.",
    "Konusurken harcadigin enerjiyi nisan almaya harcasan belki adam vurursun.",
    "Kanka senin analiz yetenegin e-spor masasina layik ama ellerin musaade etmiyor.",
]

REPLY_EN = [
    "The mute button is looking like the best feature in this game right now.",
    "You can talk all you want after your kill count reaches positive numbers.",
    "Your microphone is significantly louder than your actual impact on the scoreboard.",
    "Thanks for the free coaching session from the bottom of the scoreboard buddy.",
    "If you put half that energy into aiming you might actually hit someone today.",
    "Keep talking maybe the enemy team will get bored and surrender the match.",
    "You died in the first five seconds so maybe let the surviving players focus.",
    "I would agree with your tactical callout but then we would both be wrong.",
    "Your voice is completely drowning out every single footstep audio cue on this site.",
    "Did you leave your brain in the buy menu along with all your economy?",
    "You are giving advice like you are in the grand finals while sitting at zero kills.",
    "I hear you loud and clear but I am choosing to completely ignore that call.",
    "Relax champion you are spectating for a reason so enjoy the free show.",
    "It is always the first person to die who suddenly becomes an esports general.",
    "If I wanted to hear endless whining I would have visited a nursery instead.",
    "Pressing your push to talk key does not magically improve your game sense.",
    "I would roast you back but honestly nature already did a thorough job.",
    "Keep crying your tears might actually put out that enemy molotov grenade.",
    "We could have won that round if you had spent less time giving commentary.",
    "Check the scoreboard before you start lecturing the rest of the lobby.",
    "Your callout was so late the enemy already planted defused and started next round.",
    "Take a deep breath take a sip of water and let the adults handle this clutch.",
    "I am playing this game with my hands while you are clearly playing with your mouth.",
    "You are very brave to talk that much trash with zero points next to your name.",
    "Thanks for the input but I prefer winning this round over following your plan.",
    "Every time you open your microphone our collective team morale drops ten points.",
    "You have a lot of opinions for someone who spent the last four rounds spectating.",
    "Maybe try shooting the bad guys instead of shooting your mouth off in team chat.",
    "I was actually having a great day until you decided to turn your microphone on.",
    "The only thing you successfully carried this game is a massive ego into silver rank.",
    "Your advice is about as useful as a screen door on a submarine.",
    "Do not blame your team just because your fingers refuse to cooperate with your brain.",
    "I will consider your tactical opinion right after you win a single duel today.",
    "You are complaining so much I thought you were getting paid by the word.",
    "Silence is golden and right now your silence would be worth pure platinum.",
    "We heard you the first ten times please give the voice channel a rest.",
    "You talk like an immortal player but you move like an unranked beginner.",
    "Let me know when you finish your speech so we can actually play the game.",
    "The enemy team loves your callouts because they always know where we are not going.",
    "You must be tired from carrying all that useless tactical baggage around.",
    "If shouting into the microphone gave combat damage you would be MVP every game.",
    "I am muting you for the sake of my own sanity and hearing health.",
    "You are trying to micro manage players who have triple your current score.",
    "Keep complaining it really motivates the team to play worse on purpose.",
    "You are the reason developers invented the toggle voice chat keybind.",
    "Your tactical masterclass just cost us an entire eco round so thank you.",
    "Nobody asked for your audio documentary about why you missed that shot.",
    "Focus on your own crosshair placement before inspecting everyone else on the team.",
    "I would love to hear your thoughts after you finish watching this round from heaven.",
    "Your voice is proof that some people should stick to single player campaigns.",
    "Talk less shoot more and maybe we will actually stand a chance this half.",
    "That was a lot of words just to admit that you got completely outplayed.",
]

REPLY_RU = [
    "Кнопка мута сейчас выглядит как самое гениальное изобретение в этой игре.",
    "Ты начни попадать по врагам а потом уже раздавай советы в голосовой чат.",
    "Твой микрофон работает громче чем твоя реальная польза на табло счета.",
    "Спасибо за бесплатную тренерскую работу от игрока с самого низа таблицы.",
    "Если бы ты целился с такой же энергией как говоришь мы бы уже выиграли.",
    "Продолжай говорить может враги просто умрут со смеху в следующем раунде.",
    "Ты умер на пятой секунде раунда так что дай живым игрокам спокойно доиграть.",
    "Я бы согласился с твоим гениальным планом но тогда мы оба будем неправы.",
    "Твой голос заглушает абсолютно все шаги противника на этой точке бро.",
    "Ты раздаешь команды так словно играешь в финале мейджора с нулевым счетом.",
    "Я тебя прекрасно слышу чел но предпочитаю полностью проигнорировать этот бред.",
    "Успокойся чемпион ты сидишь в спектрах не просто так наслаждайся зрелищем.",
    "Всегда именно первый погибший игрок внезапно становится великим стратегом.",
    "Если бы я хотел слушать бесконечное нытье я бы зашел в детский сад.",
    "Нажатие на кнопку войса не делает твое понимание игры хоть немного лучше.",
    "Поплачь еще в микрофон твои слезы как раз потушат вражеский молотов.",
    "Мы бы спокойно взяли этот раунд если бы ты не комментировал каждый шаг.",
    "Открой таб и посмотри на свой счет перед тем как учить команду играть.",
    "Твоя информация опоздала настолько что враги уже разминировали и начали новый матч.",
    "Сделай глубокий вдох выпей водички и не мешай взрослым брать этот клатч.",
    "Я играю руками а ты судя по всему играешь исключительно своим языком.",
    "Ты очень смело высказываешь претензии для человека с нулем фрагов в таблице.",
    "Спасибо за твое мнение но я предпочитаю побеждать а не слушать твои крики.",
    "Каждый раз когда ты открываешь рот мораль нашей команды падает ниже нуля.",
    "У тебя слишком много претензий для того кто провел последние пять раундов мертвым.",
    "Попробуй стрелять по врагам вместо того чтобы безостановочно стрелять словами в чат.",
    "У меня был отличный день ровно до того момента пока ты не включил свой микрофон.",
    "Единственное что ты успешно протащил в этот матч это свое раздутое эго.",
    "Твои советы полезны примерно так же как зонтик во время торнадо.",
    "Не вини всю команду только потому что твои пальцы не попадают по нужным кнопкам.",
    "Я обязательно прислушаюсь к твоему совету как только ты сделаешь хотя бы один килл.",
    "Ты так усердно жалуешься будто тебе платят за каждое произнесенное слово.",
    "Тишина это золото и прямо сейчас твоя тишина стоила бы целое состояние.",
    "Мы услышали твою мысль с первого раза хватит засорять голосовой эфир.",
    "Ты рассуждаешь как про-игрок а двигаешься по карте как полный новичок.",
    "Дай знать когда закончишь свою речь чтобы мы могли продолжить играть в игру.",
    "Вражеская команда обожает твои подсказки потому что мы никогда не идем туда куда ты орешь.",
    "Если бы крики в микрофон наносили урон ты был бы самым ценным игроком лобби.",
    "Я отправляю тебя в мут исключительно ради сохранения своего душевного здоровья.",
    "Ты пытаешься командовать игроками у которых на табло в три раза больше очков.",
    "Продолжай возмущаться это ведь так сильно мотивирует команду играть хуже.",
    "Именно из-за таких говорунов разработчики и придумали кнопку отключения голосового чата.",
    "Твой тактический мастер-класс только что стоил нам целого оружейного раунда.",
    "Никто не просил аудиокнигу о том почему именно ты сейчас не попал по врагу.",
    "Следи за своим прицелом перед тем как инспектировать действия каждого тиммейта.",
    "Мне очень интересно послушать твои мысли особенно когда ты вещаешь из могилы.",
    "Твой голос это весомый повод задуматься о переходе в одиночные игры.",
    "Меньше говори больше стреляй и может быть мы сможем зацепиться за эту игру.",
    "Ты потратил слишком много слов просто чтобы признать что тебя вчистую перестреляли.",
    "Ты замолчал на секунду и в мире сразу стало чуточку спокойнее и приятнее.",
    "Не трать воздух на споры в чате лучше сохрани силы на следующий бай раунд.",
    "Твой микрофон транслирует слишком много шума и слишком мало полезной информации.",
]

HYPE_TR = [
    "Toparlanin beyler bu mac bizim donus basladi arkalarindayiz!",
    "Hadi beyler vurdugunuz kafadan gitsin bu el tamamen bizde!",
    "Sakin olun arkadaslar bu roundu tertemiz kapatiyoruz focuslanin!",
    "Pes etmek yok beyler boyle maclar bizim genlerimizde var ceviririz!",
    "Korkmayin onlar da insan onlar da hata yapiyor basin gitsin!",
    "Bu round sahaya agirligimizi koyuyoruz herkes hazir olsun!",
    "Silahlari cekin beyler simdi sov zamani dagitiyoruz ortaligi!",
    "Helal olsun o nasil vurus kral aynen boyle devam ediyoruz!",
    "Beyler enerji yukseliyor bu karsilasmayi vermeye niyetimiz yok!",
    "Bir el verdik diye moral bozmak yok siradaki raund tamamen bizim!",
    "Birlikte oynuyoruz takim oyununu bozmayin ezip gececegiz!",
    "Oynayin su oyunu beyler karsi takima nefes aldirmak yok!",
    "Krallar sahaya indi bu dakikadan sonra karsi takim dusunsun!",
    "Mukemmel pozisyon aldik beyler bu savasi kesinlikle kazaniyoruz!",
    "Hadi aslanlarim bir clutch daha izletin su servera!",
    "Kafalari kaldirin beyler bu geri donus tarihe gececek!",
    "Iste aradigimiz ruh bu herkes odaklansin roundu aliyoruz!",
    "Gozler hedefte olsun arkadaslar hicbirini sag cikartmiyoruz oradan!",
    "Harika iletisim beyler boyle devam edersek kimse durduramaz bizi!",
    "Bastigimiz yeri inletiyoruz beyler girin sitea dagitin onlari!",
    "Simdi sira bizde tufekleri konusturma zamani geldi hadi bakalim!",
    "Bu karsi takim bize rakip olamaz toparlanin gercek gucumuzu gorsunler!",
    "Cok guzel vurus beyler arkasi geliyor sakinliginizi koruyun!",
    "Biz bu maci cevirmek icin buradayiz pes etmek bizim kitabimizda yazmaz!",
    "Herkes kendi gorevini yapsin bu el tarihin en temiz eli olacak!",
    "Vurdugunuz yer ses getirsin aslanlarim sahne sizin!",
    "Mukemmel takim oyunu beyler iletisimi hic koparmayin boyle devam!",
    "Adim adim geliyoruz beyler bu maci sokup alacagiz ellerinden!",
    "Kimse panik yapmasin pozisyonlarinizi koruyun zafer cok yakin!",
    "Hadi gosterin su adamlara bu serverin gercek sahibinin kim oldugunu!",
    "Caninizi sikmayin beyler daha hicbir sey bitmedi yeni basliyoruz!",
    "Mermi gibi giriyoruz beyler kimse onumuzde duramaz bu el!",
    "Kafaniza gore oynamayin beraber hareket edin adamlari ezelim!",
    "Moral bozmak yasak arkadaslar son raunda kadar savasiyoruz!",
    "Boyle vuruslar geldikce bu maci kimse elimizden alamaz kral!",
    "Mukemmel bir enerji var takimda bunu galibiyete cevirelim hadi!",
    "Korkunun ecele faydasi yok basin sitea paramparca edin!",
    "Bu round eco falan dinlemiyoruz tabancalarla bile kafalarini kopaririz!",
    "Herkes odagini iki katina cikarsin geri donus ruzgari basladi!",
    "Adamsiniz beyler iste boyle oynayin helal olsun hepinize!",
    "Savunmayi tas gibi yapiyoruz tek bir adam bile gecemez buradan!",
    "Bu elden sonra karsi takim tamamen oyundan dusecek bastirin!",
    "Biz bu haritayi avucumuzun ici gibi biliyoruz rahat olun!",
    "Hadi beyler clutch zamani gosterin hucum gucunuzu!",
    "Arkamiza ruzgari aldik beyler durmak yok sonuna kadar hucum!",
    "Herkes mikrofonu dinlesin temiz calloutlar ile roundu kapatiyoruz!",
    "Aslanlar gibi savasiyoruz beyler hak ettigimiz galibiyeti alacagiz!",
    "O vurusla adamlari tamamen kirdik simdi temizleme zamani!",
    "Takim dedigin boyle oynar beyler tebrik ederim harikasiniz!",
    "Son nefesimize kadar savasiyoruz beyler bu lobi bizimle gurur duyacak!",
    "Hadi kardeslerim gosterin kendinizi zafer bayragini dikiyoruz!",
    "Enerjinizi yuksek tutun beyler bu mac bizim hanemize yazilacak!",
]

HYPE_EN = [
    "Lock in boys this comeback starts right now and we are not stopping!",
    "Heads up team we take this next round easy so keep your focus sharp!",
    "Beautiful shots right there keep this relentless pressure on them!",
    "We got this completely just play together and trade every single kill!",
    "Clutch up boys do not let them breathe for even a single second!",
    "That was a massive round win now let us carry this momentum forward!",
    "Keep your heads high team because this match is still entirely in our hands!",
    "Nobody panics we have the better economy and the better positioning now!",
    "Incredible trade right there that is exactly how champion teams play!",
    "Shake off that last round boys the next one belongs completely to us!",
    "Let us show this lobby who actually runs this server right here right now!",
    "Great communication team keep calling out those positions clearly!",
    "One round at a time boys step by step we are taking this victory home!",
    "That was pure textbook gameplay keep that same energy for the rest of the half!",
    "Do not give them an inch team push together and shut down their attack!",
    "Huge clutch right there you absolutely saved our entire economy with that play!",
    "We are reading their setups like an open book just keep executing cleanly!",
    "Stay composed boys we have all the tools we need to close this out!",
    "Fire in your eyes team let us wipe them off the map this round!",
    "Beautiful crossfire setup they literally had nowhere to run against that!",
    "Trust your aim and trust your teammates we are turning this match around!",
    "That is the winning spirit right there keep hyping each other up!",
    "No regrets no hesitation just clean entries and solid post plant holds!",
    "We are breaking their mental game round by round keep hitting those shots!",
    "Every single one of you can hit those headshots believe in your mechanics!",
    "Excellent utility usage that smoke and flash completely won us the site!",
    "Keep this defensive wall rock solid nobody gets through our crosshairs!",
    "Time to bring the thunder boys load up your rifles and let us hunt!",
    "That was a clinical round execution absolutely zero mistakes from anyone!",
    "We thrive under pressure boys this is where true gamers make history!",
    "Pick your heads up and look at the scoreboard we are right back in this!",
    "Absolute masterclass on that retake everyone did their job perfectly!",
    "Keep the comms clean and crisp we are cruising straight to victory!",
    "They are terrified of our pushes right now keep stepping on the gas pedal!",
    "What a ridiculous flick shot you are playing out of your mind today!",
    "Stack up together trade effectively and this round is an easy checkmark!",
    "We have fought back from worse deficits than this let us get to work!",
    "Fantastic awareness all around everyone is locked in and dialed right now!",
    "That round win was huge for our morale now let us double down and break them!",
    "Clean angles patient crosshairs and smart trades will win us this match!",
    "Do not let up for a millisecond keep suffocating their map control!",
    "You guys are absolute warriors out there let us finish what we started!",
    "Play your game with confidence because you have already outplayed them!",
    "That was poetry in motion beautiful teamwork from the whole squad!",
    "Bring that same ruthless aggression into this buy round and crush them!",
    "Nothing can stop us when we communicate like this keep it rolling!",
    "Ice in your veins boys take your time and hit those crispy headshots!",
    "What an unbelievable clutch you just single handedly revived this game!",
    "The comeback train has officially left the station and there are no brakes!",
    "Keep your spacing tight and your focus high we are taking this trophy!",
    "That is how we respond to adversity proud of every single one of you!",
    "Finish strong boys leave everything on the server and secure the win!",
]

HYPE_RU = [
    "Собрались пацаны этот раунд наш камбэк начинается прямо сейчас!",
    "Не вешать нос команда мы забираем эту игру играем плотно вместе!",
    "Отличная стрельба братья продолжайте давить их по всей карте!",
    "Мы полностью контролируем игру просто разменивайте каждый фраг!",
    "Тащим этот клатч мужики не давайте им сделать даже вдох!",
    "Это была мощнейшая победа в раунде теперь несем этот темп дальше!",
    "Выше нос пацаны весь этот матч все еще полностью в наших руках!",
    "Никакой паники у нас лучше экономика и позиционка на этом бай раунде!",
    "Шикарный размен именно так и играют настоящие чемпионы в этой игре!",
    "Забыли прошлый раунд следующий раунд полностью и безоговорочно наш!",
    "Покажем этому лобби кто на самом деле держит этот сервер пацаны!",
    "Отличная инфа в войсе продолжайте так же четко давать позиции врага!",
    "Раунд за раундом шаг за шагом мы вырываем эту победу из их рук!",
    "Образцовая игра команды сохраняем этот бешеный заряд до самого конца матча!",
    "Не отдаем им ни метра карты выходим вместе и закрываем их выход!",
    "Бешеный клатч ты буквально спас всю нашу экономику этим выстрелом!",
    "Мы читаем их действия как открытую книгу просто действуйте по плану!",
    "Спокойствие и хладнокровие у нас есть все шансы закрыть эту встречу!",
    "Огонь в глазах пацаны сотрем их с этой карты в текущем раунде!",
    "Идеальный перекрестный огонь у них вообще не было шансов выжить!",
    "Верьте в свой аим и в своих тиммейтов мы переворачиваем эту игру!",
    "Вот это настоящий боевой дух поддерживайте друг друга до победы!",
    "Никаких сомнений только четкие выходы и надежное удержание плента!",
    "Мы ломаем их мораль с каждым раундом продолжайте ставить эти хедшоты!",
    "Каждый из вас способен развалить кабинеты верьте в свои силы мужики!",
    "Шикарная раскидка смок и флешка полностью выиграли нам этот плент!",
    "Держим оборону железной стеной ни один враг не пройдет мимо нас!",
    "Время шуметь пацаны заряжайте винтовки и погнали на охоту!",
    "Чистейшее исполнение раунда абсолютно ноль ошибок от каждого из нас!",
    "Мы умеем играть под давлением именно в таких матчах рождаются легенды!",
    "Поднимите головы и посмотрите на счет мы уже почти сравняли игру!",
    "Абсолютный мастер-класс на выбивании плента каждый сделал свою работу!",
    "Держим войс чистым и коротким мы уверенно идем к нашей победе!",
    "Они в панике от наших атак жмите педаль газа до самого упора!",
    "Что за сумасшедший выстрел ты сегодня в невероятной форме братан!",
    "Держитесь вместе грамотно разменивайтесь и этот раунд легко наш!",
    "Мы вытаскивали матчи и похуже этого так что за работу пацаны!",
    "Отличное понимание ситуации все включены и максимально сфокусированы!",
    "Эта победа в раунде вернула нам уверенность теперь добиваем их окончательно!",
    "Чистые углы терпеливые прицелы и умные размены принесут нам победу!",
    "Ни секунды расслабления душите их по всей карте до конца раунда!",
    "Вы настоящие тигры на этой карте давайте закончим начатое дело!",
    "Играйте уверенно вы уже доказали что стреляете намного сильнее их!",
    "Это была настоящая поэзия командной игры браво всей нашей пятерке!",
    "Перенесите эту спортивную злость на оружейный раунд и сокрушите их!",
    "Ничто не остановит нас когда мы так слаженно общаемся в команде!",
    "Ледяное спокойствие в венах пацаны не торопитесь и вешайте хедшоты!",
    "Невероятный клатч ты в соло вернул нашу команду в эту борьбу!",
    "Поезд нашего камбэка набрал полный ход и тормозов у него больше нет!",
    "Держите строй и максимальный фокус мы забираем этот кубок себе!",
    "Вот как надо отвечать на трудности горжусь каждым из вас пацаны!",
    "Мощный финиш мужики оставляем все силы на сервере и побеждаем!",
]

OFFLINE_TR = [
    "Sesim oyuna net geliyor mu beyler bir iki kontrol edelim.",
    "Nereye basiyoruz beyler taktik nedir bu round icin?",
    "Ben bir yudum su alip geliyorum beni spawn kosesinde koruyun.",
    "Bu el eco mu yapiyoruz yoksa full buy mi cekiyoruz arkadaslar?",
    "Arkami kollayin beyler bombayi kuruyorum kimse baktirmasin.",
    "Mide bir smoke salliyorum dikkatli bakin oradan pushlayabilirler.",
    "Bana bir drop atabilecek var mi beyler param sifirlandi bu el.",
    "Beyler adim seslerini dinleyin kosmayin sessiz yuruyusle ilerleyelim.",
    "Flash atiyorum sakin donup bakmayin kor olmayin beyler.",
    "Su an ping durumum gayet iyi temiz bir mac cikaririz insallah.",
    "B tarafini ben tutarim yanima bir kisi daha gelsin yeter.",
    "Mid kontrolunu kaybetmeyelim orasi haritanin kalbi beyler.",
    "Ayak sesleri duydum A kisa tarafindan geliyor olabilirler dikkat.",
    "Ben arkada kaliyorum lurk oynayacagim siz sitea baski yapin.",
    "El bombalarini hazirlayin ilk temasta toplu sekilde atiyoruz.",
    "Kulakligi biraz duzelteyim sesler sag taraftan biraz boguk geldi.",
    "Herkes can durumunu soylesin gerekirse can kiti paylasalim arkadaslar.",
    "Adamlar buyuk ihtimalle bu round eco yapacak pencerelere dikkat edin.",
    "Ben plant sonrasi pozisyonumu aldim siz girisleri tutun yeter.",
    "Iletisimi temiz tutalim beyler gereksiz konusma yapmayalim round sirasinda.",
    "Karsi takimda sniper kimdeydi hatirlayan var mi dikkatli peekleyin.",
    "Ben smoke icinden gecmeyi deneyecegim beni flash ile destekleyin.",
    "Arkadan dolanan olabilir sirtimizi duvara verip bekleyelim.",
    "Fazla acilmayin beyler crossfire kurup adamlari iceri cekelim.",
    "Mermim cok az kaldi biraz dikkatli sikmam lazim bu round.",
    "Bombayi tasiyan kimse lutfen tek basina one firlamasin beyler.",
    "Spawn noktasinda bir saniye bekleyin taktik konusalim sonra basalim.",
    "Su koseye bir molotof atiyorum ordaki adami disari cikaracagim.",
    "Takim arkadaslari haritada cok dagildi biraz toplu duralim.",
    "Sesim cok mu yuksek geliyor biraz kisayim mi mikrofonu?",
    "Bu harita savunmada cok avantajli yerinizi koruyun acele etmeyin.",
    "Mermi seslerini duyan var mi nereye dogru siktilar acaba?",
    "Ben flashimi hazirladim say dediginizde gokyuzune firlatiyorum.",
    "Bizim takimin ekonomisi duzeldi artik rahat rahat silah cekebiliriz.",
    "Yerdeki silahlari toplayin sonraki round icin tasarruf yapmis oluruz.",
    "Merdiven tarafina bakan var mi orasi bos kalmasin dikkat edin.",
    "Arkadaslar sakin olun panic yapmadan rotasyon yapalim A noktasina.",
    "Biri bana cover versin bombayi defuse etmeye basliyorum simdi.",
    "Bu round fantezi yapmayalim en garanti taktikle oynuyoruz.",
    "Karsi takimin parasini sifirladik artik tabanca ile gelecekler.",
    "Ben arka sokagi kestim oradan kimse gelemez rahat olun.",
    "Klavyenin sesini cok duyuyor musunuz mikrofon hassasiyetini ayarlayayim.",
    "Beyler bu adamlar cok agresif oynuyor bekleyip vuracagiz onlari.",
    "Herkes flashina ve smokuna sahip ciksin bosa harcamayin utilityleri.",
    "Ben tuneli kontrol ediyorum siz ana girise odaklanin arkadaslar.",
    "Defuse kitiniz var mi beyler kit olmadan son saniyede yetismez.",
    "Adamin dustugu yerde AWP var isteyen varsa gidip alsin hemen.",
    "Bu pozisyon cok guvenli adamlari tam capraz atese alacagiz burada.",
    "Ben biraz one gecip ses kasacagim arkamda durun destek verin.",
    "Oyun cok akici su an baglantida hicbir sikinti yok harika.",
    "Herkes hazirsa geri sayimla ayni anda patlatiyoruz site girisini.",
    "Kisa bir ara verdik toparlandik simdi oyuna tam odak devam ediyoruz.",
]

OFFLINE_EN = [
    "Can you guys hear my voice clearly in the voice chat?",
    "What is the tactical plan for this round team?",
    "Grabbing a quick sip of water cover me in spawn for five seconds.",
    "Are we going for a full buy or saving our economy this round?",
    "Watch my back while I plant the spike on the site.",
    "Dropping a smoke on mid be careful of an aggressive push.",
    "Can anyone drop me a rifle my credits are completely empty.",
    "Listen for footsteps and walk quietly do not give away our position.",
    "Throwing a flashbang high above the site do not look directly at it.",
    "My latency seems completely stable right now let us have a clean match.",
    "I will anchor B site by myself just send one player to help mid.",
    "Let us not lose middle control that is the most important area on this map.",
    "I heard distinct footsteps coming from the short hallway stay alert.",
    "I am playing as the lurker on the opposite site make noise on main.",
    "Get your utility ready we dump all grenades on the first contact.",
    "Let me adjust my headset the audio balance feels slightly off.",
    "Call out your health levels so we can share any available utility.",
    "The enemy team is likely on an eco round watch out for shotgun corners.",
    "I am in my post plant position just delay them from defusing the bomb.",
    "Keep the voice channel clear during the round so we can hear footsteps.",
    "Does anyone remember who has the sniper rifle on the enemy squad?",
    "I will push through the smoke with a flash cover my right side.",
    "Watch out for a flanker coming from behind let us watch our backs.",
    "Do not overextend into their spawn let us set up a solid crossfire.",
    "I am very low on ammunition I need to conserve bullets this fight.",
    "Whoever has the bomb please do not rush in alone ahead of the pack.",
    "Wait in the spawn area for three seconds while we coordinate the attack.",
    "Throwing an incendiary into that deep corner to flush out the camper.",
    "We are spread too thin across the map let us group up together.",
    "Is my microphone volume too loud or is the sound quality comfortable?",
    "This map favors defensive setups so hold your angles and be patient.",
    "Did anyone hear where those distant rifle shots were coming from?",
    "I have my flash ready just tell me when to pop it over the wall.",
    "Our team economy is reset and healthy we can buy whatever we need.",
    "Pick up any dropped weapons on the ground before the round timer ends.",
    "Is someone watching the vent entrance make sure that flank is covered.",
    "Stay calm everyone rotate smoothly toward the opposite objective.",
    "Give me cover fire right now I am starting the defuse process.",
    "Let us avoid risky hero plays and stick to our standard execution.",
    "We completely broke their economy they will be on basic pistols now.",
    "I am locking down the back alley nobody is sneaking past my sightline.",
    "Can you hear my mechanical keyboard clicks through the microphone?",
    "The enemy team is playing super aggressive let us wait for them to push.",
    "Save your utility for the retake do not waste smokes too early.",
    "I am monitoring the connector tunnel keep your eyes on the main choke.",
    "Make sure someone has a defuse kit so we do not lose to the clock.",
    "There is an expensive sniper lying on the ground go grab it quickly.",
    "This corner setup creates a deadly crossfire against their incoming push.",
    "I am creeping forward to gather audio information stay close behind.",
    "Everything feels smooth right now zero frame drops and solid ping.",
    "On my signal we all execute onto the site at the exact same moment.",
    "Ready up team take a breath and let us execute this round cleanly.",
]

OFFLINE_RU = [
    "Меня нормально слышно в голосовом чате пацаны один два проверка.",
    "Какой тактический план у нас на этот раунд команда?",
    "Я отойду на секунду попить воды прикройте на спавне пять секунд.",
    "Мы закупаемся в этот раунд или делаем фулл эко пацаны?",
    "Прикройте мне спину пока я устанавливаю бомбу на точку.",
    "Даю смок на центр карты осторожно они могут агрессивно запушить.",
    "Кто-нибудь может скинуть мне девайс у меня совсем нет денег на закуп.",
    "Слушайте шаги и не бегайте без шифта не палите нашу позицию.",
    "Кидаю флешку высоко над плентом не смотрите в небо пацаны.",
    "Пинг вроде стабильный соединение отличное давайте сыграем красиво.",
    "Я в соло подержу Б точку отправьте одного игрока на подстраховку центра.",
    "Не отдавайте контроль над мидом это ключевая позиция на этой карте.",
    "Слышу отчетливые шаги со стороны шорта будьте наготове.",
    "Я останусь в роли люркера на другой точке создайте шум на основном входе.",
    "Приготовьте гранаты при первом контакте закидываем их всем что есть.",
    "Поправлю наушники звук справа показался немного приглушенным.",
    "Назовите количество своего здоровья чтобы правильно распределить позиции.",
    "Враги скорее всего на эко раунде осторожно проверяйте углы с дробовиками.",
    "Я занял позицию под установленную пачку просто тяните время на диффузе.",
    "Давайте держать голосовой чат чистым во время раунда чтобы слышать шаги.",
    "Кто помнит у кого из врагов была снайперская винтовка в прошлом раунде?",
    "Попробую пройти сквозь дым под вашу световую гранату прикройте.",
    "Будьте внимательны сзади может зайти враг не подставляйте спину.",
    "Не выбегайте слишком далеко вперед строим перекрестный огонь на точке.",
    "У меня почти не осталось патронов нужно стрелять очень экономно.",
    "Игрок с бомбой не беги впереди всех держись позади команды.",
    "Подождите на базе три секунды согласуем выход и пойдем вместе.",
    "Закину молотов в глубокий угол чтобы выкурить кемпера оттуда.",
    "Мы слишком сильно растянулись по карте давайте держаться компактнее.",
    "Мой микрофон не слишком громко звучит в войсе пацаны?",
    "На этой карте легче обороняться так что держите углы и не спешите.",
    "Кто-нибудь слышал откуда именно доносились эти далекие выстрелы?",
    "Флешка наготове скажите тайминг и я сразу закину ее через крышу.",
    "Наша экономика полностью восстановилась покупаем нормальные пушки.",
    "Подберите оружие с земли пока таймер раунда не закончился.",
    "Кто-нибудь смотрит вентиляцию проверьте чтобы спина была закрыта.",
    "Без паники пацаны спокойно смещаемся в сторону противоположной точки.",
    "Прикройте меня огнем прямо сейчас я начинаю разминировать пачку.",
    "Давайте без глупого риска сыграем в самый надежный и проверенный вариант.",
    "Мы обнулили их экономику они выйдут только с дефолтными пистолетами.",
    "Я полностью контролирую задний проход оттуда точно никто не пройдет.",
    "Слышно ли как щелкает моя клавиатура через микрофон в игре?",
    "Соперники играют очень нагло давайте просто примем их на ошибке.",
    "Поберегите гранаты для выбивания не тратьте смоки в первые секунды.",
    "Я держу коннектор смотрите в оба на главном направлении атаки.",
    "Проверьте есть ли у кого-то набор сапера чтобы не сгореть по таймингу.",
    "Там на земле лежит дорогая снайперка подберите ее пока есть время.",
    "Отличная позиция для перекрестного огня встретим их в узком проходе.",
    "Пройду немного вперед послушать шаги прикройте меня сзади.",
    "Картинка плавная задержки нет ничто не мешает нам взять эту катку.",
    "По моему сигналу одновременно врываемся на точку со всех сторон.",
    "Собрались пацаны глубокий вдох и аккуратно доводим этот раунд до победы.",
]

# Convenience dicts for easy lookup
MACRO_POOL = {
    "roast": {"tr": ROAST_TR, "en": ROAST_EN, "ru": ROAST_RU},
    "excuse": {"tr": EXCUSE_TR, "en": EXCUSE_EN, "ru": EXCUSE_RU},
    "grok": {"tr": GROK_TR, "en": GROK_EN, "ru": GROK_RU},
    "reply": {"tr": REPLY_TR, "en": REPLY_EN, "ru": REPLY_RU},
    "hype": {"tr": HYPE_TR, "en": HYPE_EN, "ru": HYPE_RU},
}

OFFLINE_POOL = {"tr": OFFLINE_TR, "en": OFFLINE_EN, "ru": OFFLINE_RU}
# =========================================================================
# CS2 CANLI OYUN TAKİP HAVUZLARI (TAMAMI 1. TEKİL ŞAHIS & DOĞAL OYUNCU DİLİ)
# Her cümle: "<Doğal ve gerçekçi CS2 oyuncu cümlesi>"
# =========================================================================

# =========================================================================
# ABSÜRT, KOMİK VE TEKRARSIZ OYUN İÇİ OLAY HAVUZLARI
# =========================================================================

_GLOBAL_RECENT_HISTORY: deque = deque(maxlen=40)

def pick_event_phrase(pool: dict, lang: str, **kwargs) -> str:
    """Verilen olay havuzundan dile uygun, parametreleri doldurulmuş ve son 40 konuşmada
    kullanılmamış tekrarsız ve taze bir replik seçer."""
    global _GLOBAL_RECENT_HISTORY
    l_key = (lang or "tr").lower().strip()
    if l_key not in ("tr", "en", "ru"):
        l_key = "tr"

    raw_candidates = pool.get(l_key) or pool.get("tr", [])
    if not raw_candidates:
        return ""

    formatted_candidates = []
    for tmpl in raw_candidates:
        s = tmpl
        for k, v in kwargs.items():
            s = s.replace(f"{{{k}}}", str(v))
        # Kalan veya boş bırakılan şablon taglerini temizle
        if "{loc}" in s:
            if l_key == "en":
                s = s.replace(" at {loc}", "").replace("{loc}", "here")
            elif l_key == "ru":
                s = s.replace(" на {loc}", "").replace(" на позиции {loc}", "").replace("{loc}", "тут")
            else:
                s = s.replace(" {loc} tarafında", " burada").replace(" {loc} civarında", " burada").replace("{loc}", "bura")
        if "{attacker}" in s:
            s = s.replace("{attacker}", "Adam" if l_key == "tr" else ("Enemy" if l_key == "en" else "Враг"))
        if "{hp}" in s:
            s = s.replace("{hp}", "az" if l_key == "tr" else ("low" if l_key == "en" else "мало"))
        s = s.replace("Rakip'ı", "Rakibi").replace("rakip'ı", "rakibi").replace("Rakip'ın", "Rakibin").replace("rakip'ın", "rakibin")
        formatted_candidates.append(s)

    available = [c for c in formatted_candidates if c not in _GLOBAL_RECENT_HISTORY]
    if not available:
        available = formatted_candidates

    chosen = random.choice(available)
    _GLOBAL_RECENT_HISTORY.append(chosen)
    return chosen


# --- 1. KENDİ KILL'İMİZ (Absürt, komik ve taktiksel karışık) ---
SELF_KILL_TR = [
    "{victim} düştü beyler, biri eksildi!",
    "{victim}'ı indirdim temiz, önümüz açıldı!",
    "{victim} pert, sakin devam devam!",
    "Birini düşürdüm kafadan, site'a giriyoruz!",
    "{victim} lobiye gitti, sayı avantajı bizde!",
    "Kafadan tek mermi, önümüz temizlendi!",
    "{victim}'ı vurdum temiz, cross tutun!",
    "Çok temiz aldım adamı, pushlayın beyler!",
    "{victim} bitti, acele etmeyin sakin!",
    "Girişteki adamı düşürdüm, devam devam!",
    "{victim}'ın biletini kestim, önüm açıldı!",
    "Güzel vuruş aldım beyler, rahat oynayın!",
    "{victim} yerde, açıları kapatın!",
    "Tertemiz aldım adamı, sayı bizde!",
    "{victim} düştü, arkasını kollayın!",
    "Adamı direkt lobiye kargoladım, kargo takip numarası veriyorum!",
    "Aimi kapatmayı unutmuşum kanka, kafası koptu elemanın!",
    "Oha tek attım, ben bile korktum kendimden!",
    "Bebek oyuncağı gibi yere serdim {victim}'ı, devam!",
    "Adamın ruhunu bedeninden ayırdım, helvasını kavurun!",
    "Böyle bir vuruş yok, ekran görüntüsü alıp duvara asın!",
    "{victim}'ı uzaya fırlattım, yerçekimi iptal oldu!",
    "Adama mermi sıkmadım adeta sanat icra ettim!",
]

SELF_KILL_EN = [
    "{victim} is down, one less!",
    "Got {victim} clean, site is open!",
    "{victim} eliminated, we have numbers!",
    "Clean one tap, push forward team!",
    "Dropped {victim}, hold your crosshairs!",
    "Deleted {victim}, play patient boys!",
    "Entry pick secured, move in!",
    "{victim} is out, keep the momentum!",
    "Nice headshot, one less enemy to worry about!",
    "{victim} sent to lobby, stay focused!",
    "Sent {victim} back to the main menu with expedited shipping!",
    "Accidentally hit the nastiest shot of my entire career!",
    "Folded {victim} like a lawn chair, push up boys!",
    "Sent him straight to the spectator box, move move!",
]

SELF_KILL_RU = [
    "{victim} упал, минус один!",
    "Забрал {victim}, путь свободен!",
    "{victim} минус, играем от преимущества!",
    "Чистый фраг, заходим аккуратно!",
    "Убрал {victim}, держите углы!",
    "Отправил {victim} в главное меню первым классом!",
    "Я сам испугался своего выстрела, минус {victim}!",
    "Сложил {victim} как шезлонг, заходим!",
    "Расщепил {victim} на атомы, забираем сайт!",
]

ACE_POOL = {
    "tr": [
        "ACE! {loc} tarafında beşini de sildim beyler!",
        "ACE! Beşini de mezara koydum, helvalarını kavurun!",
        "ACE GELDİ! Elim titriyor beyler, klip alın klip!",
        "Takımı tek başıma sırtladım, beşini de lobiye kargoladım!",
        "ACE! Benden kaçamazlar aga, tek tabanca temizledim!",
        "Beş adamı birden sildim, oyun bitti dağılın beyler!",
    ],
    "en": [
        "ACE! Wiped the whole team at {loc}!",
        "ACE! Put all five in the dirt, someone clip that!",
        "ACE SECURED! My hands are shaking, let's go boys!",
        "Single-handedly deleted their whole roster, clean Ace!",
    ],
    "ru": [
        "ЭЙС! Всю пятёрку положил на {loc}!",
        "ЭЙС! Все пять трупов на мне, клипайте пацаны!",
        "ЭЙС СЮДА! Руки трясутся, я стёр их всю команду!",
    ],
}

QUAD_KILL_POOL = {
    "tr": [
        "{loc} tarafında 4 oldu, sonuncuyu bana bırakın Ace gelsin!",
        "Dörtledim beyler! Sonuncu adamı salın Ace atıyorum!",
        "Dört kişi düştü benden! Sonuncuyu çalanı oyundan atarım!",
        "Quad kill! Son adam nerede acele edin bana bırakın!",
        "Dört leş benden, sonuncuyu sakın vurmayın Ace benim!",
    ],
    "en": [
        "Quad kill at {loc}, leave the last for Ace!",
        "Four down by me! Don't steal my Ace boys!",
        "Quad kill! Where is the last guy, leave him to me!",
    ],
    "ru": [
        "Минус четыре на {loc}, оставьте эйс!",
        "Четверых положил! Не трогайте последнего, дайте эйс!",
        "Квадрокилл! Последнего мне оставьте, пацаны!",
    ],
}

TRIPLE_KILL_POOL = {
    "tr": [
        "{loc} tarafında 3 kişi indirdim, site açıldı!",
        "Üçüncüyü de lobiye kargoladım, önümüz bomboş akın!",
        "Triple kill beyler! Aimim alev aldı tutamıyorum!",
        "Üç leş benden, adamlar neye uğradığını şaşırdı!",
        "Üçünü birden devirdim, içeriye dökülün!",
    ],
    "en": [
        "Triple kill at {loc}, site is wide open!",
        "Three sent to the lobby by me, rush in boys!",
        "Triple kill! My aim is on absolute fire today!",
    ],
    "ru": [
        "Минус три на {loc}, точка чистая!",
        "Троих уложил, заходим всей командой на сайт!",
        "Триплкилл! У меня прицел прилип к головам!",
    ],
}

HEADSHOT_POOL = {
    "tr": [
        "{loc} tarafında {victim} kafadan tek yedi, temiz!",
        "Karpuz gibi patlattım {victim}'ın kafasını, tertemiz!",
        "{victim}'a tek mermi tek kafa, bay bay canım!",
        "Beynini monitörden toplasın {victim}, one tap!",
        "{victim} kafadan yedi, ruhu lobiye uçtu!",
        "Tek tık kafasına koydum {victim}'ın, devam!",
    ],
    "en": [
        "Clean headshot on {victim} at {loc}!",
        "Popped {victim}'s head like a balloon, one tap!",
        "Cleanest headshot of my life on {victim}, sit down!",
        "Crisp one tap on {victim}, sent to spectator mode!",
    ],
    "ru": [
        "Хэдшот по {victim} на {loc}, чисто!",
        "Сбрил голову {victim} одной пулькой, спать!",
        "Идеальный ван-тап по {victim}, в таверну!",
    ],
}

DAMAGE_TAKEN_POOL = {
    "tr": [
        "{loc} tarafından ağır hasar aldım ({hp} HP), dikkat!",
        "{loc} tarafından fena taradılar, canım {hp} kaldı geri çekiliyorum!",
        "Ciğerimi söktüler beyler, {loc} açısından {hp} canla kaçtım!",
        "Adam roket attı sanki, {hp} HP kaldım arkamı kollayın!",
        "{loc} tarafından delik deşik ettiler, {hp} canım var yardım!",
        "Monitörüm titredi resmen, {loc} açısından ağır vurdular!",
        "{hp} can bıraktılar beni {loc} tarafında, kafamı çıkaramıyorum!",
        "Beni fena hırpaladılar beyler, {hp} canla pusudayım!",
    ],
    "en": [
        "Taking heavy damage at {loc} ({hp} HP), heads up!",
        "Got shredded from {loc}, sitting on {hp} HP, falling back!",
        "They almost erased me at {loc}, {hp} health left!",
        "Bro hit me with a freight train, {hp} HP watch my cross!",
        "Tagged me down to {hp} HP at {loc}, need backup!",
        "Taking heavy fire from {loc}, barely survived on {hp} HP!",
    ],
    "ru": [
        "Сильный урон на {loc} ({hp} ХП), осторожно!",
        "Мне оторвали лицо на {loc}, осталось {hp} ХП, отхожу!",
        "Жестко прошили с {loc}, у меня {hp} здоровья, прикройте!",
        "Чуть на атомы не расщепили, {hp} ХП на {loc}!",
        "В меня всадили тонну урона на {loc}, {hp} ХП осталось!",
    ],
}

BURNING_POOL = {
    "tr": [
        "{loc} tarafına molotof düştü, geri çıkıyorum!",
        "Ayaklarım pişti beyler, mangal partisi veriyoruz resmen!",
        "Yandım bittim kül oldum, molotofun içinden kebap gibi çıktım!",
        "{loc} alev aldı, üstüme su atın geri kaçıyorum!",
        "Künefe gibi kızardım molotofta, pozisyon değiştiriyorum!",
        "Yangın var beyler, {loc} tarafından çekildim yanıyoruz!",
        "Ateş dansı yapıyorum resmen, molotofun içinden zor kaçtım!",
    ],
    "en": [
        "Molotov at {loc}, falling back!",
        "Cooking like barbecue inside this molly, backing up!",
        "My legs are on fire at {loc}, rotating out!",
        "Stepping out of the flames at {loc}, someone extinguish me!",
        "Deep molotov at {loc}, moving to safe ground!",
    ],
    "ru": [
        "Молотов на {loc}, отхожу назад!",
        "Жарюсь в молотове как шашлык, сваливаю с {loc}!",
        "Горим пацаны, ухожу из огня на {loc}!",
        "Молотов прямо под ноги на {loc}, отступаю!",
        "Меня поджарили на {loc}, меняю позицию срочно!",
    ],
}

CRITICAL_HP_POOL = {
    "tr": [
        "{loc} tarafındayım, {hp} HP kaldı, arkamı kollayın!",
        "{hp} canım kaldı, rüzgar esse öleceğim sakın peşime düşman salmayın!",
        "1 mermilik canım var, sinek ısırsa mevta oluyorum!",
        "Canım {hp} beyler, hayata pamuk ipliğiyle bağlıyım dokunmayın bana!",
        "Kalbime pil taktırmam lazım, {hp} canla pusuya yattım!",
        "{loc} noktasında can çekişiyorum, {hp} HP ile takas bekliyorum!",
        "Can barım tükendi ({hp} HP), teması siz alın arkadan destek atarım!",
    ],
    "en": [
        "At {loc} with {hp} HP left, watch my cross!",
        "I have {hp} HP, a light sneeze from an enemy will finish me off!",
        "Literally hanging by a thread with {hp} health at {loc}!",
        "One tap away from the lobby, holding {loc} passively on {hp} HP!",
        "I'm on {hp} HP, don't let them touch me, trade my angle!",
    ],
    "ru": [
        "Я на {loc}, осталось {hp} ХП, прикройте!",
        "У меня {hp} ХП, на меня даже чихнуть нельзя, держите углы!",
        "Я на один плевок остался, {hp} здоровья на {loc}!",
        "Вишу на волоске, {hp} ХП, стою закрыто на {loc}!",
    ],
}

FLASHED_POOL = {
    "tr": [
        "{loc} tarafında tam kör oldum, önümü tutun!",
        "Gözlerim yandı beyler, monitör cennet ışığı saçıyor hiçbir şey görmüyorum!",
        "Kör oldum, şu an sadece sesi dinleyerek felsefe yapıyorum!",
        "Ekran bembeyaz oldu, biri fişi mi çekti n'oldu lan?!",
        "Göz doktoru masraflarımı kim karşılıyor beyler, önümü kapatın!",
        "Bembeyaz bir ışık gördüm, dedem bana el sallıyor vurmayın beni!",
        "Full beyaz yedim {loc} tarafında, körlemesine sıkıyorum!",
        "Kör oldum önümü göremiyorum, açıları tutun düşmeyeyim!",
    ],
    "en": [
        "Full blind at {loc}, hold my angle!",
        "I'm full white, literally staring at the gates of heaven!",
        "Completely blinded at {loc}, spray and pray time!",
        "My screen is whiter than snow, cover my crosshair!",
        "Blind as a bat at {loc}, don't let them push through!",
    ],
    "ru": [
        "Фулл белый на {loc}, держите передо мной!",
        "Я слепой, вижу свет в конце туннеля, прикройте!",
        "Экран белый как молоко, стреляю по звуку на {loc}!",
        "Словил фулл флешку, держите позицию пацаны!",
    ],
}

DEATH_EVENT_POOL = {
    "tr": [
        "{loc} tarafında düştüm beyler, oraya dikkat edin!",
        "Adam monitörümün içinden geçti beyler, fişi çektim!",
        "O nasıl bir kafa vuruşuydu aga, beynim masaya döküldü!",
        "Kardeşim adam Matrix gibi kurşunların arasından dans edip beni vurdu!",
        "Fare masadan kaydı balkondan aşağı düştü, öyle öldüm!",
        "Tavuk bile benden daha iyi peeklerdi, rezil olduk!",
        "{loc} tarafında timing yedim beyler, trade'imi alın hemen!",
        "Kendi mermim duvardan sekip kafama girdi galiba, başka açıklaması yok!",
        "Adam beni uzaydan vurdu, NASA'yı arayın {loc} temiz değil!",
        "{loc} açısında beni sildiler, sakın tek tek çıkmayın!",
        "Adam beni öldürmedi, direkt hayatımı kararttı trade alın!",
        "Ben öldüm siz beni unutun site'a koşun!",
        "{loc} kapısında pusmuşlar, kafamı uzattığım an uçurdular!",
        "Ağır hile kokusu aldım beyler, {loc} tarafına dikkat edin!",
    ],
    "en": [
        "Down at {loc} team, watch the cross!",
        "Bro sent me straight into the shadow realm from {loc}!",
        "My mouse literally flew off my desk, trade me at {loc}!",
        "He Neo-dodged all my bullets and one-tapped me, absurd!",
        "Unlucky timing at {loc}, don't peek dry, trade my body!",
        "He deleted me from existence, enemy holding {loc}!",
        "A chicken could have hit that shot better than me, unlucky!",
        "Down at {loc}, hold passive crossfire and avenge me!",
        "Bro hit me from orbit, watch out around {loc}!",
    ],
    "ru": [
        "Я упал на {loc}, аккуратно пацаны!",
        "Он мне сквозь монитор прописал на {loc}, разменяйте!",
        "Мышка со стола улетела, минус я на {loc}!",
        "Он увернулся как в Матрице и дал мне в лоб, жесть!",
        "Тайминг поймал на {loc}, не выходите по одному!",
        "Меня стерли на {loc}, держите перекрестный огонь!",
        "Он меня с орбиты убил, осторожно на {loc}!",
    ],
}

FIRST_BLOOD_US_POOL = {
    "tr": [
        "{loc} tarafında ilk adam düştü, sayı bizde sakin oynayın!",
        "İlk kanı aldım beyler, lobiye biletini kestik!",
        "Açılış benden geldi, 5v4'üz ezici baskı kuruyoruz!",
        "İlk skor bizde, adamların morali çöktü yüklenin!",
        "İlk killi kopardım, dağılmayın sayı avantajını koruyun!",
    ],
    "en": [
        "First blood at {loc} is ours, play the numbers!",
        "First kill secured, 5v4 stay patient and trade!",
        "Opening pick is ours boys, exploit the gap!",
        "First blood on the board, keep up the pressure!",
    ],
    "ru": [
        "Первый фраг на {loc} наш, играем аккуратно!",
        "Первая кровь за нами, 5 в 4, не сливайте преимущество!",
        "Открыли счет пацаны, давим на сайт!",
    ],
}

FIRST_BLOOD_THEM_POOL = {
    "tr": [
        "{loc} tarafında ilk adamı verdik, trade'e odaklanın!",
        "İlk adamı kaybettik beyler panik yok, takaslayarak toparlarız!",
        "İlk kanı verdik, sakin kalın gereksiz peeklemeyin!",
        "4v5 kaldık ama sıkıntı yok, pozisyonunuzu koruyun!",
    ],
    "en": [
        "Lost first blood at {loc}, play safe and trade!",
        "First pick went to them, no panic, play for trades!",
        "Down a man early, stay disciplined and hold angles!",
    ],
    "ru": [
        "Отдали первый фраг на {loc}, играем на размен!",
        "Минус один у нас, без паники, играем от перекрестного!",
        "Первая кровь не наша, собрались и размениваем!",
    ],
}

BOMB_DROPPED_POOL = {
    "tr": [
        "Bomba {loc} tarafında yere düştü beyler, üstünü tutun!",
        "Bomba {loc} bölgesinde yerde, açılmayın üstüne kamp kurun!",
        "C4 düştü beyler! {loc} tarafını kapatın gelip alsınlar da görelim!",
        "Paket yerde {loc} tarafında, cross koyup bekleyin bedava kill!",
    ],
    "en": [
        "Bomb dropped at {loc} boys, lock it down!",
        "C4 is down at {loc}, hold angles on the package!",
        "Bomb dropped, camp the site and wait for them to walk in!",
    ],
    "ru": [
        "Бомба упала на {loc}, держите пачку!",
        "Пачка лежит на {loc}, ставим перекрестный и ждем!",
        "Бомба на земле, не поджимайте, пусть сами идут за ней!",
    ],
}

BOMB_DEFUSING_T_POOL = {
    "tr": [
        "{loc} tarafında bombayı çözüyorlar, peekleyin!",
        "Bombayı elliyorlar {loc} tarafında, koşun vurun!",
        "Defuse sesi geldi {loc} tarafından, zaman vermeyin çıkın!",
        "Çözüyor çakal {loc} tarafında, hemen kafasını koparın!",
    ],
    "en": [
        "They are defusing at {loc}, peek the bomb!",
        "Defuse sound at {loc}, swing and kill the defuser!",
        "He's sticking the defuse at {loc}, peek now!",
    ],
    "ru": [
        "Дефьюзят на {loc}, пикайте!",
        "Слышу дефьюз на {loc}, выходите и разменивайте!",
        "Он сидит на пачке на {loc}, убивайте дефьюзера!",
    ],
}

BOMB_DEFUSING_CT_POOL = {
    "tr": [
        "{loc} tarafında bomba çözülüyor, çözümü koruyun!",
        "Bombaya oturdum çözüyorum, üstüme gelen olursa vurun!",
        "Defuse bende beyler, cross tutun koruyun beni!",
        "Çözüyorum {loc} tarafında, kafamı kollayın!",
    ],
    "en": [
        "Defusing at {loc}, cover the defuser!",
        "Defuse is on, watch my back and trade any peeks!",
        "Sticking the defuse, hold the angles boys!",
    ],
    "ru": [
        "Дефьюзим на {loc}, прикройте!",
        "Я сел на дефьюз, прикройте спину пацаны!",
        "Дефьюз пошел на {loc}, держите углы!",
    ],
}

MAN_ADVANTAGE_T_POOL = {
    "tr": [
        "{us}v{them} sayı bizde, birlikte site'a girip bomba kuralım!",
        "{us}v{them} üstünüz beyler, tek tek vermeyin plant'i alalım!",
        "Sayı avantajı bizde, dağılmadan site'a çöküyoruz!",
        "{us}v{them} temiz durumdayız, sakin kalıp round'u alalım!",
    ],
    "en": [
        "Numbers advantage {us}v{them}, group up and plant!",
        "{us}v{them} advantage, don't hunt for kills, secure the site!",
        "We have numbers, group up tight and trade cleanly!",
    ],
    "ru": [
        "Нас больше {us} в {them}, заходим на сайт и ставим пачку!",
        "Преимущество {us} в {them}, не ищите фраги, ставим бомбу!",
    ],
}

MAN_ADVANTAGE_CT_POOL = {
    "tr": [
        "{us}v{them} sayı bizde beyler, açılmayın cross bekleyin!",
        "{us}v{them} fazlayız, ava çıkmayın pusuya oturun!",
        "Sayı bizde beyler, agresif oynamayın onlar bize gelecek!",
        "{us}v{them} rahatız, disiplinli savunma yapın süre erisin!",
    ],
    "en": [
        "Numbers advantage {us}v{them}, hold sites, don't peek!",
        "We are up {us}v{them}, don't hunt, let them walk into crossfires!",
        "Play disciplined defense, clock is on our side boys!",
    ],
    "ru": [
        "Нас больше {us} в {them}, играем аккуратно от кроссфайра!",
        "Не бегайте за фрагами {us} в {them}, сидим в закрытых позициях!",
    ],
}

MAN_DISADVANTAGE_T_POOL = {
    "tr": [
        "{us}v{them} eksildik beyler, tek site'a yüklenip trade alalım!",
        "{us}v{them} kaldık, dağılmayın tek yumruk giriyoruz!",
        "Sayıca azız beyler, sürpriz yapıp site'ı koparmamız lazım!",
        "{us}v{them} durumundayız, ya tek site ya da silahları save edelim!",
    ],
    "en": [
        "Down in numbers {us}v{them}, stack one site for trades!",
        "{us}v{them} disadvantage, hit one site together or save!",
        "Fewer men on the board, make every duel count!",
    ],
    "ru": [
        "Нас меньше {us} в {them}, играйте плотно под размен!",
        "{us} в {them}, выходим вместе на одну точку или сейвим!",
    ],
}

MAN_DISADVANTAGE_CT_POOL = {
    "tr": [
        "{us}v{them} az kişi kaldık, birlikte oynayın ya da save'e çekilin.",
        "{us}v{them} eksildik, tek tek gitmeyin retake için toplanın!",
        "Sayıca gerideyiz beyler, pozisyon koruyun ya da silah kurtarın!",
        "{us}v{them} durumundayız, gereksiz risk almayın!",
    ],
    "en": [
        "Down in numbers {us}v{them}, stay together or save guns.",
        "{us}v{them} disadvantage, wait for retake utility or save!",
        "Careful team, play for exit kills or group up tight!",
    ],
    "ru": [
        "Нас меньше {us} в {them}, собираемся на ретейк или сейвим!",
        "Тяжелая ситуация {us} в {them}, не отдавайте оружие бесплатно!",
    ],
}

# --- 2. İZLENEN TAKIM ARKADAŞINI ÖVME (Doğal ve samimi tebrik) ---
TEAMMATE_PRAISE_TR = [
    "{name} helal be güzel vuruş, aynen böyle!",
    "{name} temiz headshot kanka, eline sağlık!",
    "{name} harika trade aldın devam devam!",
    "{name} çok iyi vurdun kanka önümüz açıldı!",
    "{name} helal olsun kanka klas vuruş!",
    "{name} tertemiz vurdun devam böyle!",
    "{name} çok iyi aldın adamı, eline sağlık!",
    "{name} helal be tam zamanında vurdun!",
    "{name} süper vuruş kanka, tempoyu bozma!",
    "{name} eline sağlık harika aldın onu!",
]

TEAMMATE_PRAISE_EN = [
    "Clean shot {name}, well played!",
    "Great trade {name}, keep that up!",
    "Huge kill {name}, site is open!",
    "Nice headshot {name}, great timing!",
    "Beautiful shot {name}, love it!",
    "Huge impact {name}, let's close this round!",
]

TEAMMATE_PRAISE_RU = [
    "Красиво {name}, отличный выстрел!",
    "Хорош {name}, отличный размен!",
    "Четко снял {name}, так держать!",
    "Красава {name}, минус один!",
]

# --- 3. TAKIM ARKADAŞI DÜŞÜNCE MORAL / BİLGİ (Yapay aşağılama yok, samimi gamer desteği) ---
TEAMMATE_ROAST_TR = [
    "{name} ah be kanka, canı çok azdı onun!",
    "{name} sağlık olsun kanka, trade'ini alıyoruz şimdi!",
    "{name} canın sağolsun kanka, arkaladı seni!",
    "{name} nazarlık olsun kanka, sonraki el toparlarız!",
    "{name} canını baya yedin zaten kanka, sıkıntı yok!",
    "{name} timing yedin kanka, sağlık olsun sonraki el sende!",
    "{name} sağlık olsun kanka, pozisyon zordu zaten!",
    "{name} canını tek mermi bıraktın kanka, alıyoruz şimdi!",
]

TEAMMATE_ROAST_EN = [
    "Unlucky {name}, he was super low!",
    "All good {name}, we'll get your trade!",
    "Tough timing {name}, reset for next round!",
    "You tagged him heavy {name}, good effort!",
    "No worries {name}, we got this for you!",
]

TEAMMATE_ROAST_RU = [
    "Не повезло {name}, он был лоу хп!",
    "Ничего {name}, сейчас разменяем тебя!",
    "Бывает {name}, в следующем раунде заберешь!",
    "Нормально {name}, ты снял ему много!",
]

# --- 4. CLUTCH ANINDA MORAL (Sakin, fısıldar gibi taktiksel destek) ---
CLUTCH_TR = [
    "{name} sakin ol kanka ses dinle, round sende!",
    "{name} acele etme kanka süre senin lehine, tek tek gelecekler!",
    "{name} crosshair'e odaklan kanka panik yok, alırsın!",
    "{name} arkana bakma kanka cross tut, dinle sesleri!",
    "{name} sakin kal kanka, pozisyonunu koru alırsın!",
    "{name} info vermiyoruz kanka, ses dinle clutch senin!",
]

CLUTCH_EN = [
    "{name} stay calm bro, listen to steps, clutch is yours!",
    "{name} don't rush, you have the timer, take them one by one!",
    "{name} hold your angle bro, no panic, you got this!",
    "{name} quiet comms, listen for sound, round is on you!",
]

CLUTCH_RU = [
    "{name} спокойно, слушай шаги, раунд за тобой!",
    "{name} не торопись, время в твою пользу, бери по одному!",
    "{name} держи прицел, тихо в войсе, ты справишься!",
]

# --- 5. ÖLÜM ANINDA TAKIMA İNFO / TRADE ÇAĞRISI (Gerçekçi konumlu info) ---
DEATH_EXCUSE_TR = [
    "{loc} tarafında düştüm beyler, trade'imi alın!",
    "{loc} açısında vuruldum, dikkatli peekleyin!",
    "Düştüm beyler, düşman {loc} tutuyor cross koyun!",
    "Ah be {loc} tarafında düştüm, tek tek çıkmayın!",
    "{loc} yakınında vuruldum kanka, açıyı kapatın!",
    "Timing yedim düştüm, adamlar {loc} bölgesinde dikkat!",
    "{loc} tarafında adam var, düştüm trade alın!",
    "{loc} girişinde vuruldum beyler, birlikte oynayın!",
]

DEATH_EXCUSE_EN = [
    "I'm down at {loc}, trade my death!",
    "Down at {loc}, enemy is holding the angle!",
    "Unlucky timing, enemy spotted at {loc}!",
    "Died at {loc}, don't peek dry, hold crossfire!",
    "Enemy at {loc} got me, play together for trades!",
]

DEATH_EXCUSE_RU = [
    "Упал на {loc}, разменяйте меня!",
    "Минус я на позиции {loc}, враг держит угол!",
    "Враг на {loc}, осторожно, играйте под размен!",
]

# --- 6. EL BAŞI TAKTİK / ROUND START (Pistol, Eco, Force, Full Buy ve Harita Taktikleri) ---
_RECENT_ROUND_START_HISTORY: deque = deque(maxlen=15)

ROUND_START_PISTOL_POOL = {
    "tr": [
        "İlk el tabanca eli beyler, kafaya tek tek sakin oynuyoruz!",
        "Pistol round, armor çekenler önden açılsın arkadan takaslayalım.",
        "Tabanca round'u beyler, mermileri saydırın ve crossfire kurun.",
        "İlk raunt çok kritik beyler, dağılmadan birlikte site'a giriyoruz.",
        "Pistol eli sakin, kafaya odaklanın tek tek peek vermeyin.",
        "Tabancalardayız beyler, rush gelirse panik yok geri çekilip çapraz ateş açın.",
        "İlk raundu alıp seriye bağlayalım beyler, odaklanın!",
        "Pistol elinde gereksiz koşturmayın, adım seslerini dinleyip vuralım.",
        "Tabanca eli beyler, armor üstünlüğünü kullanıp site'ı koparalım.",
        "Pistol round, headshot odaklı oynuyoruz, ilk temasta desteğe gelin.",
    ],
    "en": [
        "Pistol round boys, click heads and play together for trades!",
        "First round is crucial, armor up and hold tight crossfires.",
        "Pistol round team, don't rush blindly, aim for clean headshots!",
        "First round, stick close and trade the entry immediately.",
        "Pistol round boys, coordinate our peeks and don't give solo kills.",
        "Let's win this pistol and build the economy, stay sharp!",
        "Pistol round team, group up and overwhelm the site together.",
        "Hold passive on pistol round, make them walk into our crosshairs.",
        "Pistol round boys, armor advantage is key, trade every duel.",
        "Fresh pistol round, let's take early momentum and lock in!",
    ],
    "ru": [
        "Пистолетка пацаны, закупаем броню и играем плотно на размен!",
        "Первый раунд, стреляем только в голову и не разбегаемся.",
        "Пистолетный раунд, очень важно забрать, играем от перекрестного огня.",
        "Пацаны, пистолетка, выходим вместе и размениваем первого!",
        "Первый раунд, аккуратно по головам, соло не пикайте.",
        "Пистолетный раунд, держим прицелы на уровне головы и помогаем тиммейтам.",
        "Забираем пистолетку и строим экономику, собрались!",
        "Не летите вперед на пистолетке, принимаем на ошибках соперника.",
        "Пистолетка, берем броню и заходим одной пачкой!",
        "Начало половины, играем чисто в голову, тащим раунд!",
    ],
}

ROUND_START_ECO_POOL = {
    "tr": [
        "Beyler para az ({money}$), bu el eco kalıp sonraki el full çekelim!",
        "Bu el eco elindeyiz beyler, para harcamayın sonraki el silahlanıyoruz.",
        "Eco elindeyiz, deagle veya p250 çekenler kafaya oynasın, silah düşürelim.",
        "Para biriktiriyoruz beyler, bu round save kalıp sonraki el AWP ve tüfek alalım.",
        "Full eco oynuyoruz beyler, pusup tek gezen olursa silahını kapın.",
        "Parayı sıfırlamıyoruz beyler, eco kalıp sonraki raunt full buy yapıyoruz.",
        "Bu el save round'u, gereksiz risk almayın, düşen silahları toplayın.",
        "Ekonomi zayıf beyler, zorlamıyoruz. Sonraki rauntta intikamı alırız.",
        "Eco round beyler, harcamayın sonraki el tam teçhizat giriyoruz.",
        "Bu el para biriktirme round'u, canlarını sıkıp sonraki el silelim.",
    ],
    "en": [
        "Team is low on cash ({money}$), full eco this round boys!",
        "We're saving this round, don't buy so we can full buy next.",
        "Eco round team, grab a P250 or Deagle and hunt for an enemy rifle.",
        "Full eco boys, play passive and stack up money for next round.",
        "Saving cash this round, hide and look for exit kills or dropped weapons.",
        "Low economy, save up team, we need full utility and rifles next round.",
        "Eco round, don't waste utility, just play for picks and save.",
        "Save round boys, let's stack one site and see if we can steal guns.",
        "Full eco this round, keep your economy healthy for the next hit.",
        "No big buys team, save for full AKs and AWPs next round.",
    ],
    "ru": [
        "Денег мало ({money}$), делаем эко раунд пацаны!",
        "Эко раунд, не тратим деньги, копим на фуллбай в следующем.",
        "Сейв раунд пацаны, берём диглы или п250 и пробуем выбить оружие.",
        "Полное эко, играем от углов и сейвим деньги на нормальный закуп.",
        "Экономим в этом раунде, не сливайте лишнее, копим на АВП и калаши.",
        "Пацаны, сейв раунд, играем скрытно и ищем легкие киллы.",
        "Эко раунд, стакаемся на одной точке и выбиваем стволы.",
        "Не тратимся пацаны, следующий раунд берем фулл закуп и разваливаем.",
        "Экономия, стреляем по головам из пистолетов, оружие не покупаем.",
        "Сейвим деньги, играем без фанатизма, забираем девайсы на следующий раунд.",
    ],
}

ROUND_START_FORCE_POOL = {
    "tr": [
        "Bu el force buy giriyoruz beyler, armor ve galil/famas/smg ile baskı kuruyoruz!",
        "Paramız ucu ucuna ama force çekiyoruz, ilk killi alırsak raunt bizim!",
        "Force buy girdik beyler, deagle ve smg ile yakın mesafe oynayalım.",
        "Bu round force oynuyoruz, bombaları koordineli atıp sürpriz yapalım.",
        "Force round'u beyler, hızlı ve agresif çıkıp silahlarını düşürelim!",
        "Bütün parayı yatırdık force elindeyiz, birbirinizi takaslamadan bırakmayın.",
        "Force buy round'u, yakın açılarda pusu kurup silahlarını çalıyoruz.",
        "Paramız az ama pes etmek yok, force çekip baskıyı kuruyoruz!",
    ],
    "en": [
        "Force buy round boys, grab armor and SMGs, hit them fast!",
        "We are forcing this round, hit heads and trade immediately!",
        "Low cash but we force, coordinate utility and catch them off guard.",
        "Force buy team, play tight angles and upgrade their weapons!",
        "Full force round boys, don't stop moving, overwhelm their setup!",
        "We spent everything on this force, make every bullet count!",
        "Force buy, play aggressive and steal an AWP or rifle early!",
        "All-in on this round team, trade each other cleanly and win it!",
    ],
    "ru": [
        "Форс раунд пацаны, берём броню и фармганы, давим агрессивно!",
        "Закупаемся на последние, форсбай, играем плотно под флешки!",
        "Форсим этот раунд, забираем первое оружие и ломаем им экономику.",
        "Форсбай пацаны, играем в упор с пистолетами и ПП, размениваем сразу!",
        "Все деньги в этот раунд, форсим и ловим их на ошибках!",
        "Играем форс, не бойтесь размениваться, главное выбить первые фраги.",
        "Форс раунд, агрессивный выход под флешки, забираем раунд!",
        "Закупились на всё, играем жестко и забираем девайсы соперника.",
    ],
}

ROUND_START_BUY_POOL = {
    "tr": [
        "Ekonomi sağlam beyler, full buy çekip bombaları eksik etmeyin!",
        "Full çektik beyler, duman ve flashları iyi kullanıp site'a giriyoruz.",
        "Paramız yerinde, tüfekler ve AWP hazır, hatasız oynuyoruz.",
        "Full buy round'u beyler, silah üstünlüğü bizde, sakin ve odaklı.",
        "Ekonomi çok iyi, herkes yelek kask ve tam bomba çeksin.",
        "Full teçhizatız beyler, erken peek vermeyin, birbirimizi takaslayalım.",
        "Bütün takıma yetecek para var, acele etmeden harita kontrolü alalım.",
        "Silahlar ve bombalar tam takım, bu raundu temiz kapatıyoruz.",
        "Full buy elindeyiz beyler, disiplinli savunma yapıp hatayı cezalandıralım.",
        "Paramız bol, utility'leri boşa atmayın, execute zamanı patlatalım.",
    ],
    "en": [
        "Economy is strong, full buy with full utility boys!",
        "Full buy round, guns and utility ready, let's execute clean.",
        "We're fully kitted boys, play patient and trade efficiently.",
        "Good money this round, make sure you buy full grenades and armor.",
        "Full rifles and AWPs in hand, stay focused and take map control.",
        "We have the gun advantage, don't throw it away with dry peeks.",
        "Full buy team, coordinate smokes and flashes for the site hit.",
        "Great economy, buy full kits and defusers, play disciplined.",
        "Full buy round boys, set up crossfires and trade immediately.",
        "We have full buy power, take space methodically and close the round.",
    ],
    "ru": [
        "Бабки есть, полный закуп с гранатами, тащим!",
        "Фуллбай раунд пацаны, раскидываем гранаты и играем дисциплинированно.",
        "Закуп полный, играем аккуратно и размениваем тиммейтов.",
        "Оружие и броня готовы, забираем этот раунд без глупых смертей.",
        "Экономика отличная, фулл утилити и держим позиции.",
        "Полный закуп пацаны, перестреливаем на дистанции, у нас преимущество.",
        "Фуллбай, не пикайте по одному, раскидываемся и заходим.",
        "Все при оружии и гранатах, играем хладнокровно и забираем раунд.",
        "Деньги позволяют, фулл закуп с дефьюзами, держим кроссфаеры.",
        "Фуллбай раунд, строгий дефолт и быстрый размен по первому контакту.",
    ],
}

ROUND_START_TR = [
    "Bu round {loc} tarafını tutuyorum, arkamı kollayın.",
    "Ben buradayım kanka, girişleri kapatıyoruz.",
    "Bu round A'ya default açılıp pick arıyoruz beyler.",
    "Girişleri tutun beyler, acele etmeden sakin oynuyoruz.",
    "İlk kill'i arayalım beyler, tek tek vermeyin.",
    "Sakin ve taktiksel oynuyoruz, dağılmayın.",
    "Pozisyonları alın beyler, bol şans.",
    "Flashları hazırlayın beyler, koordineli giriyoruz.",
    "Bu round hatasız oynuyoruz beyler, odaklanın.",
    "Ben bu açıyı tutuyorum, sen arkama bak kanka.",
]

ROUND_START_EN = [
    "Holding {loc} this round, watch my back.",
    "Setting up default on {loc}, play for picks.",
    "Don't rush blindly boys, coordinate utility.",
    "Ready up utility, let's take map control.",
    "Play patient team, wait for their mistake.",
    "Holding crossfires, good luck this round!",
]

# --- 6.1 HARİTAYA VE CT (ANTİ) / T TARAFINA ÖZEL ROUND BAŞI TAKTİKLERİ ---
MAP_ROUND_START_POOL = {
    "dust2": {
        "CT": {
            "tr": [
                "A Long ve B'yi kapatıyoruz beyler, Mid'e duman atın.",
                "Ben {loc} açısını tutuyorum, Short'tan gelen olursa ses verin.",
                "B tüneli dinliyorum, A'ya erken açılmayın cross bekleyin.",
                "Mid kapılara dikkat edin, erken pick vermeyin beyler.",
                "Long kapıya flashlayıp açılıyoruz, arkamı kollayın.",
                "Short ve Mid bende, B'ye hızlı girerlerse dönün.",
                "A crossfire kurduk beyler, sakin bekleyip infoya göre dönelim.",
                "Ben {loc} tutuyorum, B kapıyı kapatıp temasta takaslayalım.",
            ],
            "en": [
                "Holding {loc}, smoke Mid and hold Long cross.",
                "I'm watching {loc}, call if they push Short or Tunnels.",
                "Anchor B site, don't peek dry on Long doors.",
                "Setting up crossfire on A site, watch Mid doors.",
                "Flash over Long doors, I'll take the duel, trade me!",
                "Watching Short from site, hold passive in B site.",
                "I'm anchoring {loc}, play disciplined and rotate on contact.",
                "Don't give them Long control for free, smoke and hold.",
            ],
            "ru": [
                "Держу {loc}, дым в мид, закрываем лонг и Б.",
                "Слушаю туннель, не пикайте соло на длине.",
                "Контролирую {loc}, осторожно шорт и двери мида.",
                "Ставим перекрестный огонь на пленте А, ждем инфу.",
                "Даю флешку на лонг, держите позицию под размен.",
                "Опорю Б, не отдавайте мид без боя.",
                "Держу {loc}, закрываем приёмку и играем на ошибках.",
                "Не поджимайте лонг, держим углы и размениваем.",
            ],
        },
        "T": {
            "tr": [
                "Bu round A Long'a flashlayıp çıkıyoruz beyler.",
                "B tünelden hızlı rush koşuyoruz, durmak yok!",
                "Mid'den Short'a split atıyoruz, dumanları hazırlayın.",
                "Default açılıp pick arıyoruz, dağılmayın sakin.",
                "Xbox'a smoke atıp Short'tan A'ya akıyoruz beyler.",
                "Mid kapıyı kırıp B'ye split yapalım, flaşları hazır tutun.",
                "A Long kontrolü alıp pit'e yerleşiyoruz, bombayı düşürmeyin.",
                "Önce haritayı açalım beyler, temas aldığımız yere yükleniriz.",
            ],
            "en": [
                "Taking Long control with flash, move up together.",
                "Fast B rush through tunnels, do not stop!",
                "Splitting Mid to Short, prepare smokes.",
                "Play default for picks, don't rush into their AWPs.",
                "Smoke Xbox, split Short and take A together.",
                "Mid to B split this round, utility ready boys!",
                "Secure Long and Pit first, protect the bomb carrier.",
                "Spread out, find an opening and execute together.",
            ],
            "ru": [
                "Занимаем лонг под флешки, выходим вместе.",
                "Быстрый раш Б через темку, без остановки!",
                "Сплит мид на шорт, готовим дымы и гранаты.",
                "Играем дефолт, ждем ошибку соперника на миду.",
                "Дым на иксбокс, выходим на А через шорт.",
                "Быстрый выход мид-Б, флешки готовы, заходим плотно.",
                "Забираем лонг и яму, пачку держите за спиной.",
                "Растягиваемся по карте, по первому киллу собираемся.",
            ],
        },
    },
    "mirage": {
        "CT": {
            "tr": [
                "Window ve Connector bende, Palace'a dikkat edin.",
                "B apartmanı dinliyorum, A'ya rush gelirse dönün.",
                "Ben {loc} açısını tutuyorum, Mid'i boş bırakmayın.",
                "A rampa ve Palace'a crossfire kuruyoruz beyler.",
                "Mid'e erken agresif flash atıyoruz, arkamda durun.",
                "Short ve Market kontrolü bende, B'yi tek bırakmam.",
                "Stairs ve Jungle açısını tuttum, rampa basarlarsa ses verin.",
                "Sakin savunma yapıyoruz beyler, site'a girmelerine izin vermeyin.",
            ],
            "en": [
                "Holding {loc}, watch Mid and Palace push.",
                "Listening B apps, hold crossfire on A ramp.",
                "Anchor on site, call rotations early.",
                "Window and Connector locked down, watch for Underpass.",
                "Aggressive flash into Mid, trade me if I make contact.",
                "Holding {loc}, save your utility for the execute.",
                "Crossfire set on A site, Stairs and Jungle covered.",
                "Watching Short from B, let's deny them map control.",
            ],
            "ru": [
                "Смотрю окно и коннектор, осторожно палас.",
                "Слушаю апартаменты Б, держим перекрёстный огонь.",
                "Держу {loc}, контролируем мид и шорт.",
                "Рампа А под прицелом, не пикайте без смока.",
                "Держу {loc}, играем плотно на сайте, ждем выход.",
                "Даю флеш на мид, прикройте андерпас.",
                "Опорю Б, раскидывайте гранаты на задержку.",
                "Ступеньки и джангл закрыты, смотрим палас.",
            ],
        },
        "T": {
            "tr": [
                "A site execute yapıyoruz, smoke'ları hazır tutun.",
                "B apartman hızlı koşuyoruz, flash atıp girin!",
                "Mid kontrolü alıp Connector'dan A'ya sıkıştırıyoruz.",
                "Default oynuyoruz beyler, ilk kill'i bekleyin.",
                "Window'a smoke, Underpass ve Mid'den Short'a çıkıyoruz.",
                "Palace ve Rampadan aynı anda A'ya giriyoruz, durmak yok!",
                "B'ye sahte ses verip Mid üzerinden A'ya dönüyoruz.",
                "Önce pick arayalım, AWP peek vermeden dumanla kapatalım.",
            ],
            "en": [
                "Full A execute with smokes, get ready.",
                "Fast B apartments rush, flash and go!",
                "Take Mid control, split Connector to A.",
                "Play default, wait for the first pick before moving.",
                "Smoke Window and Short, take Top Mid together.",
                "Simultaneous hit on A from Palace and Ramp, full utility!",
                "Fake B presence and rotate fast through Mid to A.",
                "Clear Underpass and Mid, then isolate the site.",
            ],
            "ru": [
                "Раскидка на А, выходим под смоки.",
                "Быстрый выход на Б через ковры под флешки!",
                "Забираем мид, сплитим А через коннектор.",
                "Играем дефолт, ждем пока они ошибутся на пике.",
                "Смок в окно и шорт, выходим топ мид всей командой.",
                "Одновременный выход с паласа и рампы на А, давим!",
                "Фейкуем Б и быстро стягиваемся через мид на А.",
                "Чистим андер и мид, зажимаем плент в клещи.",
            ],
        },
    },
    "inferno": {
        "CT": {
            "tr": [
                "Banana'ya molotof attım, Apartmanı dinleyin.",
                "B'de crossfire kurduk, A'yı tek bırakmayın.",
                "Ben {loc} tutuyorum, Mid'e erken pick vermeyin.",
                "Arch ve Library bende, Long'dan gelirlerse uyarın.",
                "Pit'e oturdum beyler, A site içine çekip vuralım.",
                "Banana kontrolünü bırakmayın, derin smoke atın.",
                "Apartmana flash atıp kontrol ediyorum, arkamda durun.",
                "Sakin kalıyoruz beyler, molotoflar bitmeden çıkmayın.",
            ],
            "en": [
                "Holding {loc}, utility ready on Banana.",
                "Crossfire set on B, watch Apps and Mid.",
                "Watching {loc}, don't dry peek Mid or Banana.",
                "Arch and Library covered, rotate fast on call.",
                "Sitting Pit, play retake or crossfire on A site.",
                "Heavy utility on Banana, delay their push as long as possible.",
                "Listening Apartments, hold passive and trade.",
                "Disciplined defense boys, make them burn their clock.",
            ],
            "ru": [
                "Молотов в банан, слушаем апартаменты.",
                "Держу {loc}, не пикайте мид без инфы.",
                "Перекрестный огонь на Б, смотрим ковры.",
                "Арка и библиотека на мне, держите шорт.",
                "Сел в пески, принимаю выход на А под размен.",
                "Закидываем гранаты в банан, тормозим их пуш.",
                "Слушаю второй мид и апартаменты, играем от закрытых.",
                "Не отдавайте банан бесплатно, смок и молотов готовы.",
            ],
        },
        "T": {
            "tr": [
                "Banana kontrolü alıp B'ye giriyoruz beyler.",
                "Apartmandan ve Short'tan A'ya split atıyoruz.",
                "Molotofları hazırlayın, Banana'yı temizleyip giriyoruz.",
                "İkinci Mid kontrolü alıp Arch'a duman atıyoruz.",
                "Hızlı B koşuyoruz, ilk flaşla içeri akın!",
                "Default bekleyip agresif açılan CT'yi avlayalım.",
                "Apartmandan balkona duman atıp Pit'i molotoflayın.",
                "Bütün takım Banana'ya yüklensin, takaslı oynuyoruz.",
            ],
            "en": [
                "Taking Banana control, push B with utility.",
                "Split A through Apps and Short.",
                "Molly the corners on Banana, swing together!",
                "Control Second Mid, smoke Arch and split A.",
                "Fast B execute, flash over and overwhelm the site!",
                "Hold default, punish any aggressive CT peeks.",
                "Execute A: smoke Moto and Pit, rush site together.",
                "Group up on Banana, trade the entry cleanly.",
            ],
            "ru": [
                "Забираем банан, выходим на Б под флешки.",
                "Сплит на А через шорт и ковры.",
                "Молотовы на банан, заходим и зачищаем углы.",
                "Контролируем второй мид, дым на арку и сплит А.",
                "Быстрый заход на Б, ослепляем и врываемся!",
                "Играем дефолт, ловим их агрессивные пики.",
                "Раскидка на А, дым на библиотеку и выбиваем пески.",
                "Все вместе на банан, плотный выход под размен.",
            ],
        },
    },
    "nuke": {
        "CT": {
            "tr": [
                "Dışarıyı ve Rampayı tutuyoruz, Secret'ı kaçırmayın.",
                "Ben {loc} tutuyorum, havalandırmaya dikkat edin.",
                "Heaven ve A site bende, Hut'tan çıkarlarsa ses verin.",
                "Rampa açısını tuttum, ses aldığım an haber veririm.",
                "Dışarıya smoke attım, Secret'a inen olursa vururum.",
                "Alt Site'a pusudayım, kapıyı dinliyorum.",
                "Lobiye agresif bakmayın, çapraz ateşte bekleyelim.",
                "Ben {loc} hattındayım, sakin oynayıp zamanı eritelim.",
            ],
            "en": [
                "Holding {loc}, watch Outside and Secret.",
                "Watching Ramp, don't let them drop Vents.",
                "Heaven and Upper locked down, call Hut push.",
                "Smoke Outside, prevent them from taking Secret.",
                "Anchoring Lower site, listening doors and vents.",
                "Holding Ramp passive, ready for instant rotate.",
                "Don't overextend into Lobby, play site crossfire.",
                "Watching {loc}, play disciplined and bleed the clock.",
            ],
            "ru": [
                "Контролим улицу и рампу, не пропустите сикрет.",
                "Держу {loc}, осторожно с вентиляцией и будкой.",
                "Хэвен и верхний плент под контролем, слушаем лобби.",
                "Дым на улицу, закрываем проход в сикрет.",
                "Опорю нижний плент, слушаю двери и венты.",
                "Держу рампу на приеме, готова ротация.",
                "Не поджимайте лобби соло, играем от перекрестного.",
                "Держу {loc}, играем строго по позициям.",
            ],
        },
        "T": {
            "tr": [
                "Dışarıya duman duvarı atıp Secret'a iniyoruz.",
                "Hızlı Rampa giriyoruz, flash atıp düşün!",
                "Hut ve Squeaky'den aynı anda A'ya basıyoruz.",
                "Dışarıdan Garage kontrolü alıp AWP'yi düşürelim.",
                "Lobi kontrolü alıp Havalandırmadan alt site'a iniyoruz.",
                "Default bekleyip dışarı açılanı vuralım.",
                "Rampayı yarıp Alt Site'a plant kuruyoruz.",
                "Sessizce Secret'a akıyoruz, bombayı koruyun.",
            ],
            "en": [
                "Smoke wall Outside, drop down to Secret.",
                "Fast Ramp push, flash and trade!",
                "Simultaneous A hit through Hut and Squeaky.",
                "Clear Garage Outside, isolate their sniper.",
                "Control Lobby, drop vents to Lower site.",
                "Hold default, punish over-aggressive CT peeks.",
                "Break Ramp, plant Lower and hold angles.",
                "Sneak down to Secret, keep the bomb carrier safe.",
            ],
            "ru": [
                "Стенка смоков на улице, падаем в сикрет.",
                "Быстрый выход на рампу, флешки и заходим!",
                "Одновременный пуш на А через будку и скрику.",
                "Зачищаем улицу и гараж, снимаем снайпера.",
                "Контроль лобби, падаем в венты на нижний плент.",
                "Играем дефолт, ловим их выходы на улицу.",
                "Пробиваем рампу, ставим бомбу на нижнем пленте.",
                "Тихо проходим в сикрет, пачку не теряем.",
            ],
        },
    },
    "ancient": {
        "CT": {
            "tr": [
                "Donut ve Cave tutuluyor, Mid'i vermeyin.",
                "Ben {loc} tutuyorum, B'ye hızlı koşarlarsa ses verin.",
                "A Main ve Donut çaprazındayım, A'yı erken vermeyelim.",
                "Mid kontrolünü dumanla tutuyoruz, Cave'i dinleyin.",
                "B rampa molotoflandı, arkamı kollayın.",
                "Sakin kalalım beyler, ses aldığımız an rotasyon verelim.",
            ],
            "en": [
                "Holding {loc}, watch Donut and Cave.",
                "Watching {loc}, call early if they rush B.",
                "Crossfire on A Main and Donut, hold tight.",
                "Smoke Mid, keep Cave under control.",
                "Molly on B ramp, anchor the site.",
                "Stay passive, rotate on contact.",
            ],
            "ru": [
                "Держу {loc}, контролируем пончик и пещеру.",
                "Слушаю Б, при быстром выходе сразу стягивайтесь.",
                "Перекрестный огонь на мейне А и пончике.",
                "Дым в мид, держим пещеру под прицелом.",
                "Молотов на рампу Б, держим плент.",
                "Играем аккуратно, ротация по первому выстрелу.",
            ],
        },
        "T": {
            "tr": [
                "Mid ve Donut kontrolü alıp A'ya sıkıştırıyoruz.",
                "B site'a execute yapıyoruz, flash hazırlayın.",
                "Cave ve B Rampadan aynı anda B'ye giriyoruz.",
                "A Main'e duman atıp site içine giriyoruz.",
                "Default yayılıp Mid'e açılanı vuralım.",
                "Hızlı B basıyoruz beyler, durmak yok!",
            ],
            "en": [
                "Take Mid and Donut control, split A.",
                "Execute B site with full utility, get ready.",
                "Pincer B site through Cave and B Ramp.",
                "Smoke A Main, flood onto the site together.",
                "Spread out default, look for an opening pick.",
                "Fast B rush, flash over and trade entry!",
            ],
            "ru": [
                "Забираем мид и пончик, сплитим А.",
                "Раскидка на Б, выходим под флешки.",
                "Заходим на Б одновременно с пещеры и рампы.",
                "Дым на мейн А, заходим плотной группой.",
                "Дефолт по карте, ждем ошибку соперника на миду.",
                "Быстрый раш Б, не останавливаемся на входе!",
            ],
        },
    },
    "anubis": {
        "CT": {
            "tr": [
                "Köprü ve B site tutun, Su'ya dikkat edin.",
                "Ben {loc} açısındayım, A'yı erken vermeyin.",
                "A Main'e erken molotof atıyorum, Mid'i kollayın.",
                "B Main ve Kanal bende, ses alırsam haber ederim.",
                "Su kanalını boş bırakmayın, arkalamasınlar.",
                "Ben {loc} tutuyorum, crossfire kurup bekleyelim.",
            ],
            "en": [
                "Holding {loc}, watch Canal and Bridge.",
                "Watching {loc}, don't give up A site easily.",
                "Early molly on A Main, watch Mid pushes.",
                "Anchor B Main and Water, call rotations.",
                "Don't leave Water open, watch the flank.",
                "Set up crossfire on site, wait for their push.",
            ],
            "ru": [
                "Держим мост и Б, осторожно на воде.",
                "Держу {loc}, не отдаем А в начале раунда.",
                "Молотов на мейн А, контролируйте мид.",
                "Опорю Б мейн и воду, даю инфу по шагам.",
                "Не бросайте канал без присмотра, прикройте спину.",
                "Держу {loc}, стоим на перекрестном огне.",
            ],
        },
        "T": {
            "tr": [
                "Su tarafından B'ye giriyoruz, flash atın.",
                "A site'a split atıyoruz, dumanları hazırlayın.",
                "Mid ve Köprü kontrolünü alıp A'ya dönüyoruz.",
                "Hızlı B Main rush, durmadan içeri akın!",
                "Default oynayıp A Main'deki AWP'yi smoke'layın.",
                "Kanal kontrolü bizde, B site'a yükleniyoruz.",
            ],
            "en": [
                "Pushing B through Water, ready utility.",
                "Split A site, prepare your smokes and flashes.",
                "Take Mid and Bridge control, then rotate to A.",
                "Fast B Main push, swing together and trade!",
                "Play default, smoke off the A Main sniper.",
                "We have Water control, group up for B hit.",
            ],
            "ru": [
                "Выходим на Б через воду под гранаты.",
                "Сплит на А, готовим дымы и молотовы.",
                "Забираем мид и мост, стягиваемся на А.",
                "Быстрый пуш через Б мейн, размениваемся!",
                "Играем дефолт, закрываем снайпера на мейне А.",
                "Вода под нашим контролем, давим на Б плент.",
            ],
        },
    },
    "vertigo": {
        "CT": {
            "tr": [
                "A Rampa ve Alt Kat'ı tutuyoruz, B'yi dinleyin.",
                "Ben {loc} tutuyorum, erken peek vermeyin.",
                "A rampa dumanı hazır, yaklaşanı molotoflayın.",
                "B Merdiven ve Alt Kat bende, dikkatli oynayın.",
            ],
            "en": [
                "Holding {loc}, watch A Ramp and Lower Level.",
                "Watching {loc}, don't peek into their AWPs.",
                "Smoke ready on A Ramp, molly the push.",
                "Locking down B Stairs, call rotations early.",
            ],
            "ru": [
                "Держу {loc}, контролируем рампу А и нижний этаж.",
                "Держу {loc}, не пикайте под снайпера.",
                "Смок на рампу А, закидываем молотовы.",
                "Контролю лестницу Б, быстро сообщаю о контакте.",
            ],
        },
        "T": {
            "tr": [
                "A Rampadan dumanlarla A site'a execute yapıyoruz.",
                "Alt Kat'tan B'ye split atıyoruz, flash hazırlayın.",
                "Hızlı A Rampa basıyoruz, durmak yok!",
                "B Merdivenden sessizce çıkıp arkalıyoruz.",
            ],
            "en": [
                "Execute A site through A Ramp with full smokes.",
                "Split B from Lower Level, utility ready!",
                "Fast push up A Ramp, overwhelm the site!",
                "Quiet push up B Stairs, catch them off guard.",
            ],
            "ru": [
                "Раскидка на А через рампу, выходим под смоки.",
                "Сплит на Б с нижнего этажа, флешки готовы!",
                "Быстрый пуш рампы А, давим массой!",
                "Тихий выход по лестнице Б в спину.",
            ],
        },
    },
    "overpass": {
        "CT": {
            "tr": [
                "A Long ve Monster'ı tutuyoruz, Mid'i boş bırakmayın.",
                "Ben {loc} tutuyorum, B'ye rush gelirse dönün.",
                "Tuvaletler ve A site bende, sakin karşılayın.",
                "Monster'a molotof attım, B'de çapraz ateş kurduk.",
            ],
            "en": [
                "Holding {loc}, watch Long and Monster push.",
                "Watching {loc}, rotate fast if they rush B.",
                "Toilets and A site covered, play crossfires.",
                "Molly in Monster, crossfire established on B.",
            ],
            "ru": [
                "Держу {loc}, контролируем лонг и монстр.",
                "Держу {loc}, быстрая стяжка если раш на Б.",
                "Туалеты и плент А закрыты, играем от дефа.",
                "Молотов в монстр, перекрестный огонь на Б.",
            ],
        },
        "T": {
            "tr": [
                "Monster ve Su tarafından B'ye yükleniyoruz.",
                "Mid ve Tuvaletler üzerinden A'ya split atıyoruz.",
                "Monster'dan hızlı flashlayıp B'ye giriyoruz.",
                "Default açılıp AWP pick arayalım, sakin.",
            ],
            "en": [
                "Push B through Monster and Water, utility ready.",
                "Split A through Mid and Toilets.",
                "Fast B execute through Monster with flashes.",
                "Hold default, bait out their utility first.",
            ],
            "ru": [
                "Давим на Б через монстр и воду.",
                "Сплит на А через мид и туалеты.",
                "Быстрый выход на Б через монстр под флешки.",
                "Играем дефолт, выбиваем гранаты соперника.",
            ],
        },
    },
    "train": {
        "CT": {
            "tr": [
                "A Site trenleri tutuyoruz, Ivy'e dikkat edin.",
                "Ben {loc} açısındayım, B rampa basarlarsa ses verin.",
                "Popdog ve Mid bende, A'ya rush gelirse uyarın.",
            ],
            "en": [
                "Holding {loc}, watch trains and Ivy.",
                "Watching {loc}, call early on B ramp push.",
                "Popdog and Mid covered, ready to rotate.",
            ],
            "ru": [
                "Держу {loc}, контролируем зелень и поезда.",
                "Держу {loc}, сообщайте если рашат Б рампу.",
                "Попдог и мид под прицелом, готов стягиваться.",
            ],
        },
        "T": {
            "tr": [
                "Ivy ve Ana kapıdan A'ya split atıyoruz.",
                "B rampa üzerinden hızlı B execute giriyoruz.",
                "Popdog kontrolü alıp A site'a sıkıştırıyoruz.",
            ],
            "en": [
                "Split A through Ivy and Main, smokes ready.",
                "Fast B execute through Ramp, trade clean!",
                "Control Popdog and sandwich A site.",
            ],
            "ru": [
                "Сплит А через зелень и мейн, дымы готовы.",
                "Быстрый выход на Б через рампу, размениваемся!",
                "Забираем попдог и зажимаем плент А.",
            ],
        },
    },
}

GENERIC_CT_POOL = {
    "tr": [
        "Bu round {loc} savunuyorum beyler, açılmayın cross tutun.",
        "Herkes tuttuğu açıyı bildirsin beyler, erken peek vermeyelim.",
        "Bombaları erken harcamayın, ilk temasta birbirimizi takaslayalım.",
        "Ben {loc} tarafına geçiyorum, yan açıyı boş bırakmayın.",
        "Sakin savunma yapalım beyler, site içine çekip çapraz ateş kuralım.",
        "Bu el agresif çıkmayın, smoke ve molotoflarla zaman kazanalım.",
        "Crossfire pozisyonu aldım {loc} tarafındayım, ses verirseniz dönerim.",
        "Erken ölmemeye çalışalım beyler, sayı bizde kalınca kazanıyoruz.",
    ],
    "en": [
        "Holding {loc} this round, stay on crossfires.",
        "Play disciplined defense boys, save utility for the execute.",
        "Don't give them an early pick, hold passive and trade!",
        "Anchoring {loc} side, call out any footsteps early.",
        "Set up crossfires on both sites, no solo peeks!",
        "Save utility for when they execute, don't waste smokes early.",
        "Holding tight angles, rotate instantly on heavy contact.",
        "Play patient on defense team, let them make the mistake.",
    ],
    "ru": [
        "Держу {loc}, играем от закрытых углов.",
        "Не пикайте в начале раунда, держим перекрестный огонь.",
        "Сохраните гранаты под выход, играем на размен!",
        "Опорю {loc}, сообщайте при первых шагах соперника.",
        "Держим кроссфайры на обоих плентах, без соло авантюр.",
        "Играем дисциплинированно в защите, пусть ошибаются они.",
    ],
}

GENERIC_T_POOL = {
    "tr": [
        "Bu el birlikte açılıyoruz beyler, tek başınıza önden fırlamayın.",
        "Flash ve smoke'ları hazırlayın, ilk skoru alıp site'a girelim.",
        "Orta kontrolünü alıp açık bulduğumuz site'a yüklenelim beyler.",
        "Bombayı düşürmeyin, öndeki oyuncuyu anında takaslayın!",
        "Sakin açılıp harita kontrolü alalım, pusuya dikkat edin.",
        "Herkes birbirine yakın oynasın, bedava skor vermeyelim!",
        "Girişleri dumanlayıp tek site'a yükleniyoruz, durmak yok!",
        "İlk temasta arkada kalmayın beyler, takaslayarak giriyoruz.",
    ],
    "en": [
        "Work picks together this round boys, trade the entry!",
        "Take map control first, then execute together with utility.",
        "Don't solo peek AWPs, flash over and swing together!",
        "Keep the bomb safe and group up for the site hit.",
        "Spread out for map control, call if they push!",
        "Group up tight, trade the first entry without stopping.",
        "Smoke the choke points and flood the site as a team!",
        "Stay patient on T side, wait for utility to clear before pushing.",
    ],
    "ru": [
        "Играем плотно на размен, по одному не выходите!",
        "Забираем контроль карты под флешки, пачку не теряйте.",
        "Раскидываем смоки и заходим на плент все вместе!",
        "Не пикайте под АВП в соло, выходим строго под флеш.",
        "Держим пачку в безопасности, готовимся к заходу.",
        "Играем всей командой, первый выходит — второй сразу разменивает!",
    ],
}


def _select_non_repeating(candidates: list[str]) -> str:
    """Aday cümleler arasından son söylenenleri eleyerek tekrarsız seçim yapar."""
    global _RECENT_ROUND_START_HISTORY
    if not candidates:
        return ""
    available = [c for c in candidates if c not in _RECENT_ROUND_START_HISTORY]
    if not available:
        available = candidates
    chosen = random.choice(available)
    _RECENT_ROUND_START_HISTORY.append(chosen)
    return chosen


def get_dynamic_round_start_speech(
    map_name: str,
    team: str,
    lang: str,
    name: str,
    loc: str,
    round_num: int,
    my_money: int,
    avg_money: int,
) -> tuple[str, str]:
    """CS2 el başında ekonomiye, tura ve haritaya göre tekrarsız, çeşitli ve doğal el başı konuşması üretir.

    Döndürdüğü değer: (event_text, action_type)
    """
    from cs2_util import get_localized_callout

    l_key = (lang or "tr").lower().strip()
    if l_key not in ("tr", "en", "ru"):
        l_key = "tr"

    loc_clean = get_localized_callout(loc, l_key) or ("Mid" if l_key != "ru" else "Мид")
    t_clean = (team or "CT").upper()
    t_key = "T" if ("T" in t_clean and "C" not in t_clean) else "CT"
    m_clean = (map_name or "").lower()

    # 1. PISTOL ROUND (Tur 1 veya Tur 13 - Devre Başlangıcı)
    if round_num in (1, 13):
        pistol_pool = ROUND_START_PISTOL_POOL.get(l_key, ROUND_START_PISTOL_POOL["tr"])
        if random.random() < 0.75:
            formatted = [p.replace("{loc}", loc_clean).replace("{name}", name) for p in pistol_pool]
            return _select_non_repeating(formatted), "ROUND_START_PISTOL"
        else:
            # Pistol elinde harita veya genel taktik açılışı (ASLA buy havuzuna girme)
            matched_map = None
            for map_key in MAP_ROUND_START_POOL:
                if map_key in m_clean:
                    matched_map = map_key
                    break
            candidates = []
            if matched_map and t_key in MAP_ROUND_START_POOL[matched_map]:
                m_pool = MAP_ROUND_START_POOL[matched_map][t_key].get(l_key) or MAP_ROUND_START_POOL[matched_map][t_key].get("tr", [])
                for tmpl in m_pool:
                    candidates.append(tmpl.replace("{loc}", loc_clean).replace("{name}", name))
            gen_pool = (GENERIC_CT_POOL if t_key == "CT" else GENERIC_T_POOL).get(
                l_key, (GENERIC_CT_POOL if t_key == "CT" else GENERIC_T_POOL)["tr"]
            )
            for tmpl in gen_pool:
                candidates.append(tmpl.replace("{loc}", loc_clean).replace("{name}", name))
            return _select_non_repeating(candidates), "ROUND_START_PISTOL"

    # 2. ECO ROUND (Tur 1 ve 13 hariç ortalama para < 2100)
    if round_num not in (1, 13) and avg_money < 2100:
        eco_pool = ROUND_START_ECO_POOL.get(l_key, ROUND_START_ECO_POOL["tr"])
        formatted = [
            p.replace("{money}", str(int(my_money)))
            .replace("{loc}", loc_clean)
            .replace("{name}", name)
            for p in eco_pool
        ]
        return _select_non_repeating(formatted), "ROUND_START_ECO"

    # 3. FORCE BUY ROUND (2100 <= avg_money < 3900)
    if round_num not in (1, 13) and avg_money < 3900:
        if random.random() < 0.6:
            force_pool = ROUND_START_FORCE_POOL.get(l_key, ROUND_START_FORCE_POOL["tr"])
            formatted = [p.replace("{loc}", loc_clean).replace("{name}", name) for p in force_pool]
            return _select_non_repeating(formatted), "ROUND_START_FORCE"
        else:
            # Force durumunda harita taktiği
            matched_map = None
            for map_key in MAP_ROUND_START_POOL:
                if map_key in m_clean:
                    matched_map = map_key
                    break
            candidates = []
            if matched_map and t_key in MAP_ROUND_START_POOL[matched_map]:
                m_pool = MAP_ROUND_START_POOL[matched_map][t_key].get(l_key) or MAP_ROUND_START_POOL[matched_map][t_key].get("tr", [])
                for tmpl in m_pool:
                    candidates.append(tmpl.replace("{loc}", loc_clean).replace("{name}", name))
            gen_pool = (GENERIC_CT_POOL if t_key == "CT" else GENERIC_T_POOL).get(
                l_key, (GENERIC_CT_POOL if t_key == "CT" else GENERIC_T_POOL)["tr"]
            )
            for tmpl in gen_pool:
                candidates.append(tmpl.replace("{loc}", loc_clean).replace("{name}", name))
            return _select_non_repeating(candidates), "ROUND_START_FORCE"

    # 4. FULL BUY VE NORMAL TAKTİK ROUNDLARI (avg_money >= 3900 veya taktik seçim)
    roll = random.random()
    if roll < 0.35:
        # Full buy ekonomi ve ekipman duyurusu
        buy_pool = ROUND_START_BUY_POOL.get(l_key, ROUND_START_BUY_POOL["tr"])
        formatted = [p.replace("{loc}", loc_clean).replace("{name}", name) for p in buy_pool]
        return _select_non_repeating(formatted), "ROUND_START_BUY"

    # Harita özel taktiği veya genel CT/T taktiği
    matched_map = None
    for map_key in MAP_ROUND_START_POOL:
        if map_key in m_clean:
            matched_map = map_key
            break

    candidates = []
    if matched_map and t_key in MAP_ROUND_START_POOL[matched_map]:
        m_pool = MAP_ROUND_START_POOL[matched_map][t_key].get(l_key) or MAP_ROUND_START_POOL[matched_map][t_key].get("tr", [])
        for tmpl in m_pool:
            candidates.append(tmpl.replace("{loc}", loc_clean).replace("{name}", name))

    gen_pool = (GENERIC_CT_POOL if t_key == "CT" else GENERIC_T_POOL).get(
        l_key, (GENERIC_CT_POOL if t_key == "CT" else GENERIC_T_POOL)["tr"]
    )
    for tmpl in gen_pool:
        candidates.append(tmpl.replace("{loc}", loc_clean).replace("{name}", name))

    return _select_non_repeating(candidates), "ROUND_START"


def get_map_team_round_start(map_name: str, team: str, lang: str, name: str, loc: str) -> str:
    """Geriye dönük uyumluluk: get_dynamic_round_start_speech üzerinden taktiksel cümle döndürür."""
    speech, _ = get_dynamic_round_start_speech(
        map_name=map_name,
        team=team,
        lang=lang,
        name=name,
        loc=loc,
        round_num=2,
        my_money=4000,
        avg_money=4000,
    )
    return speech

# --- 7. İLK KAN HAVUZU (FIRST BLOOD) ---
FIRST_BLOOD_US_TR = [
    "İlk adamı düşürdüm beyler, sayı bizde sakin oynayın!",
    "İlk kan bizde beyler, 5v4'üz acele etmeyin!",
    "İlk adam düştü, sayı üstünlüğü bizde dağılmayın!",
]

FIRST_BLOOD_US_EN = [
    "First blood is ours boys, play the numbers!",
    "First pick secured, 5v4 stay patient!",
]

FIRST_BLOOD_US_RU = [
    "Первый фраг наш, нас больше, играем от преимущества!",
]

FIRST_BLOOD_THEM_TR = [
    "İlk adamı verdik beyler, dikkatli oynayın trade'e odaklanın!",
    "İlk kan gitti beyler, sakin kalın tek tek vermeyin!",
    "Bir kişi eksildik, birlikte oynayıp trade arayın!",
]

FIRST_BLOOD_THEM_EN = [
    "First blood to enemy, play safe and trade!",
    "Down one early, group up and play for trades!",
]

FIRST_BLOOD_THEM_RU = [
    "Отдали первый фраг, осторожно, играем на размен!",
]

FIRST_BLOOD_POOL = {
    "us": {"tr": FIRST_BLOOD_US_TR, "en": FIRST_BLOOD_US_EN, "ru": FIRST_BLOOD_US_RU},
    "them": {"tr": FIRST_BLOOD_THEM_TR, "en": FIRST_BLOOD_THEM_EN, "ru": FIRST_BLOOD_THEM_RU},
}

# --- 8. BOMBA KURULDU (BOMB PLANTED - CT RETAKE vs T POST-PLANT) ---
BOMB_PLANTED_CT_TR = [
    "Bomba {loc} kuruldu beyler, toplanıp retake giriyoruz!",
    "Bomba {loc} düştü, tek tek girmeyin birlikte retake!",
    "{loc} bomba kuruldu, smoke flash hazırlayın retake'e akıyoruz!",
    "Bomba {loc} tarafında, rotasyon verin birlikte temizleyelim!",
]

BOMB_PLANTED_CT_EN = [
    "Bomb planted at {loc}, group up for the retake!",
    "Bomb down on {loc}, wait for team and retake together!",
    "Bomb is planted at {loc}, coordinate utility for retake!",
]

BOMB_PLANTED_CT_RU = [
    "Бомба заложена на {loc}, собираемся на ретейк вместе!",
    "Бомба стоит на {loc}, ждём команду и заходим на ретейк!",
]

BOMB_PLANTED_T_TR = [
    "Bomba {loc} kuruldu beyler, açılmayın süreye oynuyoruz!",
    "{loc} bombayı kurduk, crossfire tutun süre bizde!",
    "Bomba {loc} kuruldu, sakin kalın peek atmayın süre bizde!",
    "{loc} post-plant pozisyonu alın, çözen olursa vurun!",
]

BOMB_PLANTED_T_EN = [
    "Bomb planted at {loc}, hold post-plant angles, play time!",
    "Bomb down on {loc}, hold crossfire and play the clock!",
    "We got the plant on {loc}, stay disciplined and trade defuser!",
]

BOMB_PLANTED_T_RU = [
    "Бомба установлена на {loc}, держим пост-плант, играем по времени!",
    "Бомба стоит на {loc}, держим перекрестный, не пикаем!",
]

BOMB_PLANTED_POOL = {
    "ct": {"tr": BOMB_PLANTED_CT_TR, "en": BOMB_PLANTED_CT_EN, "ru": BOMB_PLANTED_CT_RU},
    "t": {"tr": BOMB_PLANTED_T_TR, "en": BOMB_PLANTED_T_EN, "ru": BOMB_PLANTED_T_RU},
}

# --- 9. BOMBA ÇÖZÜLDÜ (BOMB DEFUSED - CT KAZANDI vs T KAYBETTİ) ---
BOMB_DEFUSED_CT_TR = [
    "Bomba çözüldü beyler, tertemiz elinize sağlık!",
    "Çözüldü bomba, round bizim helal olsun!",
    "Defuse başarılı, sakin ve temiz round!",
]

BOMB_DEFUSED_CT_EN = [
    "Bomb defused, clean work team!",
    "Defuse secured, great round boys!",
]

BOMB_DEFUSED_CT_RU = [
    "Бомба обезврежена, отличная работа!",
    "Дефьюз успешен, раунд наш!",
]

BOMB_DEFUSED_T_TR = [
    "Bombayı çözdürdük el gitti, sonraki ele odaklanın.",
    "Sağlık olsun beyler, sonraki el toparlarız.",
    "Çözdüler bombayı, reset atıp sonraki ele bakın.",
]

BOMB_DEFUSED_T_EN = [
    "They defused the bomb, reset for next round.",
    "Unlucky, focus on next round buy.",
]

BOMB_DEFUSED_T_RU = [
    "Они задефьюзили, фокус на следующий раунд.",
]

BOMB_DEFUSED_POOL = {
    "ct": {"tr": BOMB_DEFUSED_CT_TR, "en": BOMB_DEFUSED_CT_EN, "ru": BOMB_DEFUSED_CT_RU},
    "t": {"tr": BOMB_DEFUSED_T_TR, "en": BOMB_DEFUSED_T_EN, "ru": BOMB_DEFUSED_T_RU},
}

# --- 10. ROUND KAZANMA (ROUND WIN) ---
ROUND_WIN_TR = [
    "Helal olsun takıma, tertemiz round kazandık!",
    "İşte böyle beyler, tempoyu düşürmeden devam!",
    "Çok temiz rounddu beyler, elinize sağlık!",
    "Takım oyunu budur işte, aynen böyle devam!",
    "Round bizde beyler, bir sonraki ele odaklanın!",
]

ROUND_WIN_EN = [
    "Great round boys, clean teamwork!",
    "That's how we play, onto the next one!",
    "Round secured, keep this momentum!",
    "Flawless round, stay focused for the next!",
]

ROUND_WIN_RU = [
    "Отличный раунд, хорошая командная игра!",
    "Забрали раунд, продолжаем в том же духе!",
    "Раунд наш, фокус на следующий!",
]

# --- 11. ROUND KAYBETME (ROUND LOSS) ---
ROUND_LOSS_TR = [
    "Sağlık olsun beyler, sonraki ele odaklanın toparlarız!",
    "Sıkıntı yok beyler, silah çekip telafi ederiz!",
    "Reset atıyoruz beyler, kafayı toparlayıp sonraki roundu alalım!",
    "Ekonomiyi toparlayıp geri dönüyoruz, pes etmek yok!",
    "Canınız sağ olsun beyler, sonraki el bizde!",
]

ROUND_LOSS_EN = [
    "Unlucky round boys, reset and get the next one!",
    "No worries, save cash and bounce back next round!",
    "Reset mental team, game is still completely open!",
]

ROUND_LOSS_RU = [
    "Не повезло, сброс и берем следующий раунд!",
    "Ничего страшного, копим экономику и отыгрываемся!",
]

# --- 12. DÜŞMAN GÖRÜLDÜ / ÇATIŞMA & AYAK SESİ (Konumlu Net CS2 İnfosu) ---
ENEMY_SPOTTED_TR = [
    "{loc} tarafında düşman var, dikkat!",
    "{loc} ayak sesi aldım, buraya koşuyorlar!",
    "{loc} girişinde hareket var, açı tutun beyler!",
    "{loc} kalabalık, buraya pushluyorlar destek lazım!",
    "{loc} tarafında çatışma var, yardıma dönün!",
    "{loc} yakınında adım sesleri var, cross koyun!",
    "{loc} tarafından geliyorlar, flash atın!",
    "{loc} bölgesinde düşman gördüm, dikkatli peekleyin!",
    "{loc} baskı altında, rotasyon verin beyler!",
    "{loc} tarafında birden fazla ayak sesi var!",
]

ENEMY_SPOTTED_EN = [
    "Enemy spotted at {loc}, heads up!",
    "Hearing footsteps at {loc}, hold crosshairs!",
    "They are pushing {loc}, heavy footsteps!",
    "Multiple footsteps at {loc}, need backup!",
    "Contact at {loc}, hold your angles!",
    "Heavy push on {loc}, rotate over!",
]

ENEMY_SPOTTED_RU = [
    "Слышу шаги на {loc}, осторожно!",
    "Контакт на {loc}, слышу топот!",
    "Пушат {loc}, нужна помощь!",
    "Враг на {loc}, держите углы!",
]

COMBAT_FOOTSTEP_FALLBACKS_TR = ENEMY_SPOTTED_TR
COMBAT_FOOTSTEP_FALLBACKS_EN = ENEMY_SPOTTED_EN
COMBAT_FOOTSTEP_FALLBACKS_RU = ENEMY_SPOTTED_RU


ROUND_START_RU = [
    "Держу {loc} в этом раунде, прикройте спину.",
    "Играем дефолт, ждём ошибку соперника.",
    "Не пушьте соло, играем на размен.",
    "Готовим гранаты, забираем контроль карты.",
]

BOMB_PLANTED_TR = BOMB_PLANTED_CT_TR + BOMB_PLANTED_T_TR
BOMB_PLANTED_EN = BOMB_PLANTED_CT_EN + BOMB_PLANTED_T_EN
BOMB_PLANTED_RU = BOMB_PLANTED_CT_RU + BOMB_PLANTED_T_RU

BOMB_DEFUSED_TR = BOMB_DEFUSED_CT_TR + BOMB_DEFUSED_T_TR
BOMB_DEFUSED_EN = BOMB_DEFUSED_CT_EN + BOMB_DEFUSED_T_EN
BOMB_DEFUSED_RU = BOMB_DEFUSED_CT_RU + BOMB_DEFUSED_T_RU

SELF_KILL_POOL = {"tr": SELF_KILL_TR, "en": SELF_KILL_EN, "ru": SELF_KILL_RU}
TEAMMATE_PRAISE_POOL = {"tr": TEAMMATE_PRAISE_TR, "en": TEAMMATE_PRAISE_EN, "ru": TEAMMATE_PRAISE_RU}
TEAMMATE_ROAST_POOL = {"tr": TEAMMATE_ROAST_TR, "en": TEAMMATE_ROAST_EN, "ru": TEAMMATE_ROAST_RU}
CLUTCH_POOL = {"tr": CLUTCH_TR, "en": CLUTCH_EN, "ru": CLUTCH_RU}
DEATH_EXCUSE_POOL = {"tr": DEATH_EXCUSE_TR, "en": DEATH_EXCUSE_EN, "ru": DEATH_EXCUSE_RU}
ROUND_START_POOL = {"tr": ROUND_START_TR, "en": ROUND_START_EN, "ru": ROUND_START_RU}
BOMB_PLANTED_POOL = {
    "ct": {"tr": BOMB_PLANTED_CT_TR, "en": BOMB_PLANTED_CT_EN, "ru": BOMB_PLANTED_CT_RU},
    "t": {"tr": BOMB_PLANTED_T_TR, "en": BOMB_PLANTED_T_EN, "ru": BOMB_PLANTED_T_RU},
    "tr": BOMB_PLANTED_TR,
    "en": BOMB_PLANTED_EN,
    "ru": BOMB_PLANTED_RU,
}
BOMB_DEFUSED_POOL = {
    "ct": {"tr": BOMB_DEFUSED_CT_TR, "en": BOMB_DEFUSED_CT_EN, "ru": BOMB_DEFUSED_CT_RU},
    "t": {"tr": BOMB_DEFUSED_T_TR, "en": BOMB_DEFUSED_T_EN, "ru": BOMB_DEFUSED_T_RU},
    "tr": BOMB_DEFUSED_TR,
    "en": BOMB_DEFUSED_EN,
    "ru": BOMB_DEFUSED_RU,
}
ROUND_WIN_POOL = {"tr": ROUND_WIN_TR, "en": ROUND_WIN_EN, "ru": ROUND_WIN_RU}
ROUND_LOSS_POOL = {"tr": ROUND_LOSS_TR, "en": ROUND_LOSS_EN, "ru": ROUND_LOSS_RU}
ENEMY_SPOTTED_POOL = {"tr": ENEMY_SPOTTED_TR, "en": ENEMY_SPOTTED_EN, "ru": ENEMY_SPOTTED_RU}
COMBAT_FOOTSTEP_POOL = {"tr": ENEMY_SPOTTED_TR, "en": ENEMY_SPOTTED_EN, "ru": ENEMY_SPOTTED_RU}
COMBAT_FOOTSTEP_FALLBACKS = {"tr": COMBAT_FOOTSTEP_FALLBACKS_TR, "en": COMBAT_FOOTSTEP_FALLBACKS_EN, "ru": COMBAT_FOOTSTEP_FALLBACKS_RU}


# Doğal İngilizce satırlar (yapay çeviri tonundaki "en" havuzlarını değiştirir)
try:
    import sys as _sys
    import en_lines as _en_lines
    _en_lines.apply(_sys.modules[__name__])
except Exception as _e:  # pragma: no cover
    print(f"[!] en_lines uygulanamadı: {_e}")
