// GameVoice AI — sade panel
"use strict";

const $ = (id) => document.getElementById(id);
let ws = null;
let cfg = {};
let state = "idle";
let chatMode = "ai";
const pending = [];          // gönderilmiş, cevabı beklenen mesajlar (aynı mesaj iki kez çizilmesin)
const sentHistory = [];      // yukarı/aşağı ok ile yazılan mesaj geçmişi
let sentIdx = -1;
let typingEl = null;
let lastHistoryData = null;
let activeMapFilter = "";

const STATE_TEXT = { idle: "Hazır", listening: "Dinliyor", thinking: "Düşünüyor", speaking: "Konuşuyor" };

document.addEventListener("DOMContentLoaded", async () => {
    bindUi();
    connect();
    await loadPersonas();
    await loadConfig();
    loadGames();
    loadTones();
    loadPresets();
    loadPhrases();
    loadSoundboard();
    loadMemes();
    loadDevices();
    loadVersion();
    checkSetup();
});

// ---------------------------------------------------------------- yardımcılar
async function api(path, body) {
    const opts = { method: body === undefined ? "GET" : "POST" };
    if (body !== undefined && body !== null) {
        opts.headers = { "Content-Type": "application/json" };
        opts.body = JSON.stringify(body);
    }
    const res = await fetch(path, opts);
    if (!res.ok) throw new Error(`${path} ${res.status}`);
    return res.json();
}
const post = (path, body = null) => api(path, body);

let toastTimer = 0;
function toast(msg) {
    const t = $("toast");
    t.textContent = msg;
    t.classList.remove("hidden");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.classList.add("hidden"), 2800);
}
async function saveCfg(updates, okMsg) {
    try {
        await post("/api/config", updates);
        Object.assign(cfg, updates);
        syncActivePreset();
        if (okMsg) toast(okMsg);
    } catch (e) {
        toast("Ayar kaydedilemedi");
    }
}

// ---------------------------------------------------------------- websocket
function connect() {
    const proto = location.protocol === "https:" ? "wss:" : "ws:";
    ws = new WebSocket(`${proto}//${location.host}/ws`);
    ws.onopen = () => {
        setState("idle");
        clearInterval(window._wsPing);
        window._wsPing = setInterval(() => ws && ws.readyState === 1 && ws.send("ping"), 20000);
    };
    ws.onmessage = (ev) => {
        try { onMessage(JSON.parse(ev.data)); } catch (e) { console.error(e); }
    };
    ws.onclose = () => {
        const b = $("status-badge");
        b.className = "status status-offline";
        $("status-text").textContent = "Sunucu kapalı";
        setTimeout(connect, 2000);
    };
}

function onMessage(m) {
    switch (m.type) {
        case "init":
            setState(m.state);
            setChecked("toggle-auto-mode", m.auto_mode);
            setChecked("toggle-text-output", m.text_output_enabled);
            setChecked("toggle-voice-playback", m.voice_playback_enabled);
            if (m.language) $("lang-select").value = m.language;
            if (m.provider) setProvider(m.provider);
            if (m.game) applyGame(m.game);
            if (m.telemetry) setTelemetry(m.telemetry);
            $("chat-messages").querySelectorAll(".msg").forEach((n) => n.remove());
            (m.history || []).forEach(renderItem);
            break;
        case "state": setState(m.state); break;
        case "volume": setLevel(m.level); break;
        case "chat": renderItem(m.data); break;
        case "clear_history": clearChat(); break;
        case "auto_mode": setChecked("toggle-auto-mode", m.enabled); break;
        case "text_output_state": setChecked("toggle-text-output", m.enabled); break;
        case "voice_playback_state": setChecked("toggle-voice-playback", m.enabled); break;
        case "language_changed": $("lang-select").value = m.language; break;
        case "provider_changed": if (m.provider) setProvider(m.provider); break;
        case "match_summary":
            if (m.data) toast(`📊 Maç bitti${m.data.map ? " · " + m.data.map : ""}${m.data.score_us != null ? ` (${m.data.score_us}-${m.data.score_them})` : ""}`);
            break;
        case "typed_chat": toast(`💬 Oyuna yazıldı: ${m.text}`); break;
        case "preset_applied":
            toast(`⚡ Profil: ${m.label}`);
            document.querySelectorAll("#preset-row button").forEach((b) => b.classList.toggle("on", b.dataset.id === m.id));
            loadConfig().then(loadTones);
            break;
        case "morale": toast("🧯 Takım morali düşük, sakinleştirici bir cümle söylendi"); break;
        case "command":
            toast(`🎙️ ${m.text}`);
            if (["style", "info", "calibration", "preset", "money", "banter"].includes(m.action)) loadConfig().then(loadTones);
            if (m.action === "text") setChecked("toggle-text-output", m.value);
            if (m.action === "voice") setChecked("toggle-voice-playback", m.value);
            break;
        case "info_skipped": if (m.reason) toast(`ℹ️ ${m.reason}`); break;
        case "gsi_update": setTelemetry(m.telemetry); break;
        case "radar_enemy_spotted": setRadar(m.loc, m.visible); break;
        case "setup_report":
            if (m.data) { renderSetup(m.data); if (m.data.show) openSetup(); loadConfig(); }
            break;
        case "game_changed":
            if (m.game) { applyGame(m.game); loadSoundboard(); toast(`Oyun: ${m.game.name}`); }
            break;
    }
}

function setChecked(id, v) { if (v !== undefined && $(id)) $(id).checked = !!v; }

function setState(s) {
    state = s || "idle";
    $("status-badge").className = `status status-${state}`;
    $("status-text").textContent = STATE_TEXT[state] || state;
    const mic = $("btn-mic-toggle");
    mic.classList.toggle("rec", state === "listening");
    mic.classList.toggle("busy", state === "thinking");
    mic.title = state === "listening" ? "Bitir ve cevapla" : "Sesle konuş (bas, konuş, tekrar bas)";
    if (state !== "listening") setLevel(0);
    if (state === "idle" || state === "speaking") hideTyping();
}
function setLevel(level) {
    const ring = $("mic-level");
    const v = state === "listening" ? Math.min(1, level || 0) : 0;
    ring.style.transform = `scale(${0.95 + v * 0.35})`;
}
function setProvider(p) {
    $("header-provider").textContent = { xai: "Grok", gemini: "Gemini", local: "Yerel", offline: "Çevrimdışı", auto: "Oto" }[p] || p;
}

// ---------------------------------------------------------------- sohbet
function el(tag, cls, text) {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text;
    return n;
}
function playBtn(url) {
    const b = el("button", "play", "🔊");
    b.type = "button";
    b.title = "Tekrar dinle";
    b.setAttribute("aria-label", "Tekrar dinle");
    b.addEventListener("click", () => new Audio(url).play().catch(() => toast("Ses çalınamadı")));
    return b;
}
function bubble(kind, text, metaText, audioUrl) {
    const wrap = el("div", `msg ${kind}`);
    const meta = el("div", "meta");
    if (metaText) meta.appendChild(el("span", "", metaText));
    if (audioUrl) meta.appendChild(playBtn(audioUrl));
    if (meta.childNodes.length) wrap.appendChild(meta);
    wrap.appendChild(el("div", "bubble", text));
    return wrap;
}

function renderItem(item) {
    if (!item) return;
    const box = $("chat-messages");
    $("welcome")?.remove();
    const time = item.time ? item.time.slice(0, 5) : "";
    const user = (item.user || "").trim();
    const frag = document.createDocumentFragment();

    const isEvent = user.startsWith("[");
    if (item.source === "summary") {
        const wrap = bubble("summary", item.bot, time);
        box.appendChild(wrap);
        box.scrollTop = box.scrollHeight;
        return;
    }
    if (user === "[Sen]") {
        // "Aynen söyle": kullanıcının kendi cümlesi
        frag.appendChild(bubble("me", item.bot, `${time} · söylendi`, item.audio_url));
    } else if (isEvent) {
        const tag = user.replace(/^\[|\]$/g, "").replace(/^(Canlı Takip|AI Makro|CS2 İnfo|Hızlı Ses|Meme):\s*/i, "").replace("Manuel Tetikleme", "");
        const wrap = bubble("event", "", time, item.audio_url);
        const b = wrap.querySelector(".bubble");
        if (tag) b.appendChild(el("span", "tag", tag));
        b.appendChild(document.createTextNode(item.bot || ""));
        frag.appendChild(wrap);
    } else {
        const idx = ["text", "command"].includes(item.source) ? pending.indexOf(user) : -1;
        if (idx >= 0) pending.splice(idx, 1); // zaten ekranda
        else if (user) {
            const tags = { team: "🎮 oyun", discord: "🎧 Discord", allchat: "💬 rakip/all", teamchat: "💬 takım", command: "🎙️ komut" };
            const who = item.sender ? `${item.sender} · ` : "";
            const meta = item.source === "text" ? time : `${who}${tags[item.source] || "🎤 duyulan"} · ${time}`;
            frag.appendChild(bubble(item.source === "text" ? "me" : "heard", user, meta));
        }
        const botMeta = item.sender && !user ? `↪ ${item.sender} · ${time}` : time;
        if (item.bot) frag.appendChild(bubble("bot", item.bot, botMeta, item.audio_url));
        hideTyping();
    }
    box.appendChild(frag);
    if (typingEl) box.appendChild(typingEl); // yazıyor... en altta kalsın
    box.scrollTop = box.scrollHeight;
}

function showTyping() {
    hideTyping();
    typingEl = el("div", "msg bot typing");
    const b = el("div", "bubble");
    b.append(el("i"), el("i"), el("i"));
    typingEl.appendChild(b);
    $("chat-messages").appendChild(typingEl);
    $("chat-messages").scrollTop = $("chat-messages").scrollHeight;
}
function hideTyping() { typingEl?.remove(); typingEl = null; }
function clearChat() {
    $("chat-messages").querySelectorAll(".msg").forEach((n) => n.remove());
    pending.length = 0;
}

async function sendChat(text) {
    const toGame = $("chat-to-game").checked;
    $("welcome")?.remove();
    if (chatMode === "ai") {
        pending.push(text);
        $("chat-messages").appendChild(bubble("me", text, "şimdi"));
        showTyping();
    }
    try {
        const r = await post("/api/chat", { text, mode: chatMode, to_game: toGame });
        if (chatMode === "ai" && !r.reply) { hideTyping(); toast("AI cevap veremedi, anahtarı Ayarlar'dan kontrol et"); }
    } catch (e) {
        hideTyping();
        toast("Mesaj gönderilemedi — sunucu çalışıyor mu?");
    }
}

// ---------------------------------------------------------------- olaylar
function bindUi() {
    $("chat-form").addEventListener("submit", (e) => {
        e.preventDefault();
        const input = $("chat-input");
        const text = input.value.trim();
        if (!text) return;
        if (sentHistory[sentHistory.length - 1] !== text) sentHistory.push(text);
        if (sentHistory.length > 30) sentHistory.shift();
        sentIdx = sentHistory.length;
        input.value = "";
        sendChat(text);
    });
    $("chat-input").addEventListener("keydown", (e) => {
        if (e.key !== "ArrowUp" && e.key !== "ArrowDown") return;
        if (!sentHistory.length) return;
        const input = e.target;
        if (e.key === "ArrowUp") {
            e.preventDefault();
            sentIdx = Math.max(0, sentIdx - 1);
            input.value = sentHistory[sentIdx] || "";
        } else if (sentIdx < sentHistory.length) {
            e.preventDefault();
            sentIdx = Math.min(sentHistory.length, sentIdx + 1);
            input.value = sentHistory[sentIdx] || "";
        }
    });
    $("chat-mode").addEventListener("click", (e) => {
        const b = e.target.closest("button[data-mode]");
        if (!b) return;
        chatMode = b.dataset.mode;
        $("chat-mode").querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b));
        $("chat-input").placeholder = chatMode === "ai" ? "Mesaj yaz… (Enter)" : "Söyletmek istediğini yaz… (Enter)";
        $("chat-input").focus();
    });
    try { $("chat-to-game").checked = localStorage.getItem("chat-to-game") === "1"; } catch (e) {}
    $("chat-to-game").addEventListener("change", (e) => {
        try { localStorage.setItem("chat-to-game", e.target.checked ? "1" : "0"); } catch (err) {}
    });

    $("btn-mic-toggle").addEventListener("click", async () => {
        try {
            if (state === "listening") await post("/api/listen/stop");
            else {
                await post("/api/listen/start");
                toast("🎤 Dinliyorum… bitince tekrar bas");
            }
        } catch (e) { toast("Mikrofon başlatılamadı"); }
    });

    $("btn-match-summary").addEventListener("click", async () => {
        try {
            const r = await api("/api/match/summary");
            renderItem({ source: "summary", bot: (r.final ? "" : "⏳ ") + r.text, time: "" });
        } catch (e) { toast("Özet alınamadı"); }
    });

    $("btn-match-history").addEventListener("click", openHistoryModal);
    $("btn-close-history").addEventListener("click", () => $("history-modal").classList.add("hidden"));
    $("btn-close-setup").addEventListener("click", finishSetup);
    $("btn-setup-done").addEventListener("click", finishSetup);
    $("btn-setup-rerun").addEventListener("click", runSetup);
    $("btn-auto-setup").addEventListener("click", () => { $("settings-modal").classList.add("hidden"); openSetup(); runSetup(); });
    $("setup-steps").addEventListener("click", async (e) => {
        const b = e.target.closest("[data-setup-action]");
        if (!b) return;
        b.disabled = true;
        try {
            const r = await post("/api/setup/" + b.dataset.setupAction);
            toast(r.message || "Tamam");
        } catch (err) { toast("Başlatılamadı"); }
        b.disabled = false;
    });
    $("history-modal").addEventListener("click", (e) => { if (e.target === $("history-modal")) $("history-modal").classList.add("hidden"); });
    $("btn-history-to-chat").addEventListener("click", () => {
        if (lastHistoryData?.text) renderItem({ source: "summary", bot: lastHistoryData.text, time: "" });
        $("history-modal").classList.add("hidden");
    });
    $("btn-history-clear").addEventListener("click", async () => {
        if (!confirm("Tüm kayıtlı maç geçmişi silinsin mi?")) return;
        try {
            await post("/api/match/history/clear");
            toast("Maç geçmişi temizlendi");
            openHistoryModal();
        } catch (e) { toast("Geçmiş temizlenemedi"); }
    });

    $("phrase-form").addEventListener("submit", async (e) => {
        e.preventDefault();
        const inp = $("phrase-input");
        const text = inp.value.trim();
        if (!text) return;
        try {
            const r = await post("/api/phrases", { text });
            inp.value = "";
            renderPhrases(r.phrases);
        } catch (err) { toast("Eklenemedi (en fazla 20 cümle)"); }
    });

    $("people-card").addEventListener("toggle", (e) => { if (e.target.open) loadPeople(); });
    $("friend-form").addEventListener("submit", async (e) => {
        e.preventDefault();
        const inp = $("friend-input");
        const name = inp.value.trim();
        if (!name) return;
        try {
            await post("/api/people/friend", { name, friend: true });
            inp.value = "";
            toast(`⭐ ${name} ekibe eklendi`);
            loadPeople();
        } catch (err) { toast("Eklenemedi"); }
    });
    $("btn-history-open").addEventListener("click", async () => {
        try {
            const r = await post("/api/conversations/open", {});
            toast(r.ok ? "Konuşma geçmişi açıldı" : `Dosya: ${r.path}`);
        } catch (e) { toast("Açılamadı"); }
    });
    $("btn-people-clear").addEventListener("click", async () => {
        if (!confirm("Tüm tanıdıklar ve bütün konuşma geçmişi kalıcı olarak silinsin mi?")) return;
        try {
            await post("/api/people/forget", { name: "" });
            toast("Tüm tanıdıklar silindi");
            loadPeople();
        } catch (e) { toast("Silinemedi"); }
    });
    $("btn-cs2-diag").addEventListener("click", runDiagnostics);
    $("meme-cats").addEventListener("click", (e) => {
        const b = e.target.closest("button[data-cat]");
        if (!b) return;
        $("meme-cats").querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b));
        loadMemes(b.dataset.cat || "");
    });
    $("meme-search-form").addEventListener("submit", async (e) => {
        e.preventDefault();
        await searchMemesOnline($("meme-search-input").value.trim());
    });

    $("btn-clear-chat").addEventListener("click", async () => {
        await post("/api/clear_history").catch(() => {});
        clearChat();
    });

    // Hızlı tepki makroları
    document.querySelectorAll(".act[data-action]").forEach((btn) => {
        btn.addEventListener("click", async () => {
            btn.classList.add("loading");
            try {
                const r = await post("/api/ai_macro/trigger", { action: btn.dataset.action });
                if (!r.reply) toast("Şu an başka bir cevap hazırlanıyor ya da bu özellik kapalı");
            } catch (e) { toast("AI isteği başarısız"); }
            finally { btn.classList.remove("loading"); }
        });
    });

    // CS2 info butonları
    document.querySelectorAll("[data-cs2-info]").forEach((btn) => {
        btn.addEventListener("click", async () => {
            btn.classList.add("loading");
            try {
                const r = await post("/api/cs2/info", { kind: btn.dataset.cs2Info });
                if (r.callout) toast(`🎯 ${r.callout}`);
            } catch (e) { toast("Info gönderilemedi"); }
            finally { btn.classList.remove("loading"); }
        });
    });

    // Anahtarlar
    const flip = (id, path, key, onMsg, offMsg) => $(id).addEventListener("change", async () => {
        try {
            const r = await post(path);
            $(id).checked = !!r[key];
            toast(r[key] ? onMsg : offMsg);
        } catch (e) { toast("Değiştirilemedi"); }
    });
    flip("toggle-voice-playback", "/api/voice_playback/toggle", "voice_playback_enabled", "🔊 Sesli cevap açık", "🔇 Sesli cevap kapalı");
    flip("toggle-text-output", "/api/text_output/toggle", "text_output_enabled", "💬 Oyuna yazma açık", "Oyuna yazma kapalı");
    flip("toggle-auto-mode", "/api/auto_mode/toggle", "auto_mode", "⚡ Canlı takip açık", "Canlı takip kapalı");

    $("toggle-team-voice").addEventListener("change", (e) =>
        saveCfg({ team_voice_listen: e.target.checked },
            e.target.checked ? "🎮 Oyun sesi dinleniyor" : "Oyun sesi dinlenmiyor"));
    $("toggle-discord-voice").addEventListener("change", (e) =>
        saveCfg({ team_voice_discord: e.target.checked },
            e.target.checked ? "🎧 Discord dinleniyor" : "Discord dinlenmiyor"));

    $("persona-select").addEventListener("change", (e) => {
        const label = e.target.selectedOptions[0].textContent;
        syncPersonaBadge(e.target.value, label);
        saveCfg({ selected_persona: e.target.value }, `Cevap tarzı: ${label}`).then(loadTones);
    });
    document.querySelectorAll(".starter-chip").forEach((btn) => {
        btn.addEventListener("click", () => {
            const p = btn.dataset.prompt || "";
            if (!p) return;
            $("chat-input").value = p;
            $("chat-form").requestSubmit();
        });
    });
    $("lang-select").addEventListener("change", async (e) => {
        try { await post("/api/language/set", { language: e.target.value }); } catch (err) { toast("Dil değiştirilemedi"); }
    });
    $("game-select").addEventListener("change", (e) => post("/api/games/select", { id: e.target.value }).catch(() => toast("Oyun seçilemedi")));
    $("toggle-auto-switch").addEventListener("change", (e) =>
        saveCfg({ auto_switch_game: e.target.checked }, e.target.checked ? "Oyun otomatik seçilecek" : "Oyun elle seçilecek"));

    // CS2 info seçenekleri: anında kaydedilir
    document.querySelectorAll("#banter-strip [data-cfg]").forEach((inp) =>
        inp.addEventListener("change", () => saveCfg({ [inp.dataset.cfg]: inp.checked })));
    document.querySelectorAll("#banter-strip [data-cfg-seg]").forEach((seg) =>
        seg.addEventListener("click", (e) => {
            const b = e.target.closest("button[data-v]");
            if (!b) return;
            seg.querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b));
            saveCfg({ [seg.dataset.cfgSeg]: b.dataset.v });
        }));

    // Çark: yalnızca sayfa içinde açılır (masaüstü çark penceresi oyun içi Alt+Z içindir)
    const wheelModal = $("action-wheel-modal");
    const closeWheel = () => { wheelModal.classList.add("hidden"); $("wheel-frame").src = "about:blank"; };
    $("btn-toggle-wheel").addEventListener("click", () => {
        $("wheel-frame").src = "/wheel?embed=1";
        wheelModal.classList.remove("hidden");
        setTimeout(() => $("wheel-frame").focus(), 50);
    });
    wheelModal.addEventListener("click", (e) => { if (e.target === wheelModal) closeWheel(); });
    window.addEventListener("message", (e) => {
        if (e.source !== $("wheel-frame").contentWindow || !e.data) return;
        if (e.data.type === "close-wheel") closeWheel();
        if (e.data.type === "wheel-fired" && e.data.text) toast(`🎡 ${e.data.text}`);
    });

    // Ayarlar
    const modal = $("settings-modal");
    $("btn-open-settings").addEventListener("click", async () => {
        // Form her açılışta güncel ayarla dolar: sesli komut, çark ya da otomatik kurulumun değiştirdiği ayarı Kaydet geri almasın
        await loadConfig();
        await loadDevices();
        modal.classList.remove("hidden");
    });
    document.querySelectorAll("[data-clear-key]").forEach((b) => b.addEventListener("click", async () => {
        const name = b.dataset.clearKey === "xai_api_key" ? "xAI / Grok" : "Gemini";
        if (!confirm(`Kayıtlı ${name} anahtarı bu bilgisayardan silinsin mi?`)) return;
        try {
            await post("/api/config", { clear_keys: [b.dataset.clearKey] });
            await loadConfig();
            toast(`${name} anahtarı silindi`);
        } catch (e) { toast("Anahtar silinemedi"); }
    }));
    watchModals();
    $("btn-close-settings").addEventListener("click", () => modal.classList.add("hidden"));
    modal.addEventListener("click", (e) => { if (e.target === modal) modal.classList.add("hidden"); });
    document.addEventListener("keydown", (e) => {
        if (e.key !== "Escape") return;
        modal.classList.add("hidden");
        $("history-modal")?.classList.add("hidden");
        closeWheel();
    });
    $("btn-save-settings").addEventListener("click", saveSettings);
    $("btn-test-voice").addEventListener("click", () => post("/api/test_voice").then(() => toast("🔊 Test sesi çalınıyor")).catch(() => toast("Ses testi başarısız")));
    $("btn-local-refresh").addEventListener("click", () => loadLocalModels($("setting-local-model").value));

    $("btn-test-ai").addEventListener("click", async () => {
        const out = $("ai-test-result");
        out.textContent = "Deneniyor…";
        try {
            const r = await post("/api/ai/test");
            const name = { xai: "xAI Grok", gemini: "Gemini", local: "Yerel AI", offline: "Çevrimdışı" }[r.provider] || r.provider;
            out.textContent = r.ok ? `✅ ${name} çalışıyor` : `❌ ${name}: ${r.error || "bağlanamadı"}`;
            if (r.ok) setProvider(r.provider);
        } catch (e) { out.textContent = "❌ Sunucuya ulaşılamadı"; }
    });
    $("btn-toggle-hud").addEventListener("click", () => post("/api/hud/toggle").then(() => toast("HUD değiştirildi (F4)")).catch(() => {}));
}

// ---------------------------------------------------------------- ayarlar
// Açılan pencere odağı alır, arkadaki panel klavyeyle gezilemez; kapanınca odak eski yerine döner
function watchModals() {
    const app = document.querySelector(".app");
    let back = null;
    const sync = () => {
        const open = [...document.querySelectorAll(".modal:not(.hidden)")].pop();
        if (open) {
            if (!app.inert) back = document.activeElement;
            app.inert = true;
            if (!open.contains(document.activeElement)) (open.querySelector("button, input, select, iframe") || open).focus();
        } else if (app.inert) {
            app.inert = false;
            if (back && back.isConnected) back.focus();
            back = null;
        }
    };
    document.querySelectorAll(".modal").forEach((m) => new MutationObserver(sync).observe(m, { attributes: true, attributeFilter: ["class"] }));
}

async function loadConfig() {
    try {
        cfg = await api("/api/config");
    } catch (e) { return; }
    const hk = (cfg.hotkey || "caps_lock").toUpperCase().replace("_", " ");
    const wheelHk = (cfg.action_wheel_hotkey || "f2").toUpperCase().replace("_", " ");
    $("header-hotkey").textContent = hk;
    // Karşılama kutusu sohbet gelince kaldırılır: öğe yoksa atla (eskiden burada çöküp
    // ayarların geri kalanı yüklenmiyor, kayıttan sonra "kaydedilemedi" gösteriliyordu)
    const guideHk = $("guide-hotkey-txt");
    if (guideHk) guideHk.textContent = hk;
    const guideWheelHk = $("guide-wheel-hotkey-txt");
    const wheelLabel = wheelHk === "NONE" ? "KAPALI" : wheelHk;
    if (guideWheelHk) guideWheelHk.textContent = wheelLabel;
    if ($("header-wheel-key")) $("header-wheel-key").textContent = wheelLabel;
    if ($("btn-toggle-wheel")) {
        $("btn-toggle-wheel").title = `Eylem, Meme & Hamamböceği çarkı (oyunda ${wheelHk === "NONE" ? "Kapalı" : wheelHk})`;
    }
    setProvider(cfg.ai_provider_active || cfg.ai_provider || "offline");
    $("persona-select").value = cfg.selected_persona || "argo";
    syncPersonaBadge(cfg.selected_persona || "argo");
    $("lang-select").value = cfg.ai_language || "tr";
    $("toggle-auto-switch").checked = cfg.auto_switch_game !== false;
    setChecked("toggle-voice-playback", cfg.voice_playback_enabled !== false);
    setChecked("toggle-text-output", cfg.text_output_enabled !== false);
    setChecked("toggle-team-voice", !!cfg.team_voice_listen);
    setChecked("toggle-discord-voice", !!cfg.team_voice_discord);

    for (const [id, key, empty] of [["setting-xai-key", "xai_api_key", "xai-..."], ["setting-api-key", "gemini_api_key", "AIzaSy... veya AQ..."]]) {
        const masked = cfg[`${key}_masked`];
        $(id).placeholder = masked ? `Kayıtlı: ${masked}` : empty;
        document.querySelector(`[data-clear-key="${key}"]`).classList.toggle("hidden", !masked);
    }
    const set = (id, v) => {
        const node = $(id);
        if (v === undefined || v === null || !node) return;
        v = String(v);
        // Kayıtlı değer listede yoksa ekle (yoksa Kaydet o ayarı boşaltırdı)
        if (node.tagName === "SELECT" && v && ![...node.options].some((o) => o.value === v)) node.appendChild(new Option(v, v));
        node.value = v;
    };
    set("setting-ai-provider", cfg.ai_provider || "auto");
    set("setting-local-url", cfg.local_ai_url || "http://127.0.0.1:11434/v1");
    set("setting-local-fallback", cfg.local_ai_fallback ? "true" : "false");
    set("setting-local-device", cfg.local_ai_device || "gpu");
    set("setting-local-keep-alive", cfg.local_ai_keep_alive || 10);
    set("setting-output-mode", cfg.output_mode || "smart");
    set("setting-xai-model", cfg.xai_model || "grok-4.6");
    set("setting-local-model", cfg.local_ai_model || "");
    loadLocalModels(cfg.local_ai_model || "");
    set("setting-custom-prompt", cfg.custom_persona_prompt || "");
    set("setting-player-name", cfg.player_name || "");
    set("setting-identity-nick", cfg.identity_nick || "");
    set("setting-identity-words", cfg.identity_words ?? "kanka, reis");
    set("setting-identity-about", cfg.identity_about || "");
    set("setting-identity-avoid", cfg.identity_avoid || "");
    set("setting-voice", cfg.tts_voice);
    set("setting-tts-engine", cfg.tts_engine || "fast");
    set("setting-stt-engine", cfg.stt_engine || "local");
    set("setting-multilingual", cfg.multilingual_reply === false ? "false" : "true");
    set("setting-fresh", cfg.fresh_replies === false ? "false" : "true");
    loadTtsStatus();
    loadSttStatus();
    set("setting-rate", cfg.tts_rate);
    set("setting-hotkey", cfg.hotkey);
    set("setting-listen-mode", cfg.listen_mode);
    set("setting-chat-key", cfg.game_chat_key);
    set("setting-type-hotkey", cfg.type_hotkey);
    set("setting-wheel-hotkey", (cfg.action_wheel_hotkey || "f2").toLowerCase());
    set("setting-game-ptt-key", cfg.game_ptt_key);
    set("setting-auto-mic", cfg.auto_mic_enabled !== false);
    set("setting-mirror-headset", cfg.mirror_to_headset !== false);

    document.querySelectorAll("#banter-strip [data-cfg]").forEach((inp) => {
        const v = cfg[inp.dataset.cfg];
        inp.checked = v === undefined ? inp.dataset.default !== "off" : !!v;
    });
    document.querySelectorAll("#banter-strip [data-cfg-seg]").forEach((seg) => {
        const key = seg.dataset.cfgSeg;
        const val = cfg[key] || ({ info_noise: "minimal", reply_mode: "most" }[key] || "normal");
        seg.querySelectorAll("button").forEach((b) => b.classList.toggle("on", b.dataset.v === val));
    });
    syncActivePreset();
}

async function loadDevices() {
    try {
        const d = await api("/api/devices");
        const fill = (id, list, first, pick, tagFn) => {
            const s = $(id);
            s.innerHTML = "";
            s.appendChild(new Option(first, ""));
            list.forEach((x) => {
                const o = new Option(`${x.name}${tagFn ? tagFn(x) : ""}`, x.id);
                o.selected = pick === x.id;
                s.appendChild(o);
            });
        };
        fill("setting-input-device", d.inputs || [], "Varsayılan mikrofon", cfg.input_device_index);
        fill("setting-output-device", d.outputs || [], "Otomatik (sanal mikrofon)", cfg.output_device_index ?? d.recommended_output_id,
            (x) => (x.is_virtual_bridge ? "  ★ oyun mikrofonu" : (x.is_cable ? "  ★ sanal" : "")));
        fill("setting-headset-device", d.outputs || [], "Otomatik (kulaklık)", cfg.headset_device_index ?? d.recommended_headset_id);
        $("audio-device-name").textContent = d.routing_label || "";
    } catch (e) { /* ayarlar açılınca boş kalır */ }
}

async function loadSttStatus() {
    const hint = $("stt-engine-hint");
    let s;
    try { s = await api("/api/stt/status"); } catch (e) { return; }
    const text = {
        ready: `Hazır${s.last_ms ? ` · son cümle ${(s.last_ms / 1000).toFixed(1)} sn` : ""}. Ses bilgisayarından çıkmaz.`,
        loading: "Model yükleniyor; bu sırada internetten tanınır.",
        downloading: `Model iniyor (%${s.progress}); bu sırada internetten tanınır.`,
        error: `Yüklenemedi, internetten tanınıyor: ${s.error}`,
    }[s.status];
    if (text) hint.textContent = text;
}

async function loadTtsStatus() {
    const hint = $("tts-engine-hint");
    if (!hint) return;
    let s;
    try { s = await api("/api/tts/status"); } catch (e) { return; }
    const text = {
        ready: `Hazır${s.last_ms ? ` · son cümle ${(s.last_ms / 1000).toFixed(1)} sn` : ""}. Ekran kartını kullanmaz.`,
        loading: "Model yükleniyor; bu sırada Edge sesi kullanılır.",
        downloading: "Model indiriliyor (~385 MB); bu sırada Edge sesi kullanılır.",
        error: `Yüklenemedi, Edge sesi kullanılıyor: ${s.error}`,
    }[s.status];
    if (text) hint.textContent = text;
}

async function saveSettings() {
    const v = (id) => $(id).value;
    const intOrNull = (x) => (x === "" ? null : parseInt(x, 10));
    const updates = {
        ai_provider: v("setting-ai-provider"),
        local_ai_url: v("setting-local-url").trim(),
        local_ai_model: v("setting-local-model"),
        local_ai_fallback: v("setting-local-fallback") === "true",
        local_ai_device: v("setting-local-device"),
        local_ai_keep_alive: parseInt(v("setting-local-keep-alive") || "10", 10),
        output_mode: v("setting-output-mode") || "smart",
        xai_model: v("setting-xai-model").trim() || "grok-4.6",
        custom_persona_prompt: v("setting-custom-prompt").trim(),
        player_name: v("setting-player-name").trim(),
        identity_nick: v("setting-identity-nick").trim(),
        identity_words: v("setting-identity-words").trim(),
        identity_about: v("setting-identity-about").trim(),
        identity_avoid: v("setting-identity-avoid").trim(),
        tts_voice: v("setting-voice"),
        tts_engine: v("setting-tts-engine"),
        stt_engine: v("setting-stt-engine"),
        multilingual_reply: v("setting-multilingual") === "true",
        fresh_replies: v("setting-fresh") === "true",
        tts_rate: v("setting-rate"),
        hotkey: v("setting-hotkey"),
        listen_mode: v("setting-listen-mode"),
        game_chat_key: v("setting-chat-key"),
        type_hotkey: v("setting-type-hotkey"),
        action_wheel_hotkey: v("setting-wheel-hotkey") || "f2",
        game_ptt_key: v("setting-game-ptt-key"),
        auto_mic_enabled: v("setting-auto-mic") === "true",
        mirror_to_headset: v("setting-mirror-headset") === "true",
        input_device_index: intOrNull(v("setting-input-device")),
        output_device_index: intOrNull(v("setting-output-device")),
        headset_device_index: intOrNull(v("setting-headset-device")),
    };
    const xai = v("setting-xai-key").trim();
    const gem = v("setting-api-key").trim();
    if (xai) updates.xai_api_key = xai;
    if (gem) updates.gemini_api_key = gem;
    const btn = $("btn-save-settings");
    btn.disabled = true;
    try {
        const res = await fetch("/api/config", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(updates),
        });
        if (!res.ok) {
            let detail = "";
            try { detail = JSON.stringify((await res.json()).detail || "").slice(0, 160); } catch (err) {}
            toast(`Ayarlar kaydedilemedi (sunucu ${res.status}) ${detail}`);
            return;
        }
    } catch (e) {
        toast("Ayarlar kaydedilemedi: sunucuya ulaşılamadı, uygulama açık mı?");
        return;
    } finally {
        btn.disabled = false;
    }
    $("setting-xai-key").value = "";
    $("setting-api-key").value = "";
    toast(xai || gem ? "Ayarlar kaydedildi. Anahtar deneniyor…" : "Ayarlar kaydedildi");
    await loadConfig();
    if (xai || gem) $("btn-test-ai").click(); // anahtar girildiyse hemen dene, sonucu göster
    else $("settings-modal").classList.add("hidden");
}

// ---------------------------------------------------------------- temalar (kimlik, karakterler, memeler)
const QUICK_PERSONAS = [
    ["grok", "💀 Sert"],
    ["argo", "😎 Argo"],
    ["egirl", "🎀 E-Girl"],
    ["hamambocegi", "🪳 Böcek"],
    ["darth_vader", "😈 Vader"],
    ["yoda", "🧙 Yoda"],
    ["tryhard", "🏆 IGL"],
];

function syncPersonaBadge(pid, label) {
    const sel = $("persona-select");
    const opt = sel && sel.querySelector(`option[value="${CSS.escape(pid || "")}"]`);
    const txt = label || (opt ? opt.textContent : pid || "—");
    if ($("header-persona")) $("header-persona").textContent = txt;
    const row = $("quick-personas");
    if (row) row.querySelectorAll(".qchip").forEach((b) => b.classList.toggle("on", b.dataset.pid === pid));
}

function renderQuickPersonas() {
    const row = $("quick-personas");
    if (!row) return;
    row.innerHTML = "";
    const cur = $("persona-select")?.value || "argo";
    QUICK_PERSONAS.forEach(([pid, lbl]) => {
        const b = el("button", "qchip" + (cur === pid ? " on" : ""), lbl);
        b.type = "button";
        b.dataset.pid = pid;
        b.addEventListener("click", () => {
            const sel = $("persona-select");
            if (!sel || !sel.querySelector(`option[value="${CSS.escape(pid)}"]`)) return;
            sel.value = pid;
            sel.dispatchEvent(new Event("change"));
        });
        row.appendChild(b);
    });
}

async function loadPersonas() {
    let d;
    try { d = await api("/api/personas"); } catch (e) { return; }
    const sel = $("persona-select");
    if (!sel || !Array.isArray(d.personas) || !d.personas.length) return;
    const prev = sel.value;
    sel.innerHTML = "";
    const groups = {};
    d.personas.forEach((p) => { (groups[p.group] = groups[p.group] || []).push(p); });
    Object.entries(groups).forEach(([g, items]) => {
        const og = document.createElement("optgroup");
        og.label = g;
        items.forEach((p) => og.appendChild(new Option(p.label, p.id)));
        sel.appendChild(og);
    });
    if (prev && sel.querySelector(`option[value="${CSS.escape(prev)}"]`)) sel.value = prev;
    renderQuickPersonas();
    syncPersonaBadge(sel.value);
}

// ---------------------------------------------------------------- internet memeleri
let activeMemeCat = "";
async function loadMemes(cat) {
    if (cat !== undefined) activeMemeCat = cat;
    let d;
    try { d = await api(`/api/memes${activeMemeCat ? `?category=${encodeURIComponent(activeMemeCat)}` : ""}`); }
    catch (e) { return; }
    const grid = $("meme-grid");
    if (!grid) return;
    grid.innerHTML = "";
    const items = d.memes || [];
    if (!activeMemeCat) $("meme-count").textContent = items.length ? `${items.length} ses` : "";
    items.forEach((m) => {
        const b = el("button", "act meme-btn", m.title);
        b.type = "button";
        b.title = `${m.title}${m.duration ? ` (${m.duration}s)` : ""} — Tıkla ve oyunda çal`;
        b.addEventListener("click", async () => {
            b.classList.add("loading");
            try {
                await post("/api/memes/play", { id: m.id });
                toast(`🎭 ${m.title}`);
            } catch (e) { toast("Meme çalınamadı"); }
            finally { b.classList.remove("loading"); }
        });
        grid.appendChild(b);
    });
    if (!items.length) grid.appendChild(el("div", "muted", "Bu kategoride ses yok. Aşağıdan indir!"));
}

async function searchMemesOnline(query) {
    const box = $("meme-search-results");
    box.innerHTML = "";
    box.appendChild(el("div", "muted", "İnternetten aranıyor…"));
    try {
        const d = await api(`/api/memes/search?q=${encodeURIComponent(query)}`);
        box.innerHTML = "";
        if (!d.ok) { box.appendChild(el("div", "muted", d.error || "Arama başarısız")); return; }
        const list = d.results || [];
        if (!list.length) { box.appendChild(el("div", "muted", "Sonuç bulunamadı.")); return; }
        list.forEach((item) => {
            const row = el("div", "phrase");
            const btn = el("button", "say", `${item.downloaded ? "✅" : "⬇️"} ${item.title}`);
            btn.type = "button";
            btn.title = "İndir ve sesli çal";
            btn.addEventListener("click", async () => {
                btn.disabled = true;
                btn.textContent = "⏳ İndiriliyor…";
                try {
                    const r = await post("/api/memes/download", { url: item.url, title: item.title, play: true });
                    toast(`⬇️ İndirildi ve çalınıyor: ${r.meme.title}`);
                    btn.textContent = `✅ ${item.title}`;
                    loadMemes();
                } catch (err) {
                    btn.disabled = false;
                    btn.textContent = `⬇️ ${item.title}`;
                    toast("İndirilemedi");
                }
            });
            row.appendChild(btn);
            box.appendChild(row);
        });
    } catch (e) {
        box.innerHTML = "";
        box.appendChild(el("div", "muted", "Sunucu hatası"));
    }
}

// ---------------------------------------------------------------- ton başlıkları
async function loadTones() {
    let d;
    try { d = await api("/api/tones"); } catch (e) { return; }
    const grid = $("tone-grid");
    grid.innerHTML = "";
    const groups = {};
    (d.options || []).forEach((o) => { (groups[o.group] = groups[o.group] || []).push(o); });
    const optLabel = Object.fromEntries((d.options || []).map((o) => [o.id, o.label]));
    const summary = () => {
        const custom = (d.areas || []).filter((a) => a.value !== "auto");
        $("tone-summary").textContent = custom.length
            ? custom.map((a) => `${a.label.split(" ")[1]}: ${(optLabel[a.value] || a.value).replace(/^\S+\s/, "")}`).join(" · ")
            : "hepsi ana tarzda";
    };
    (d.areas || []).forEach((a) => {
        const lab = el("label", "", a.label);
        lab.htmlFor = `tone-${a.id}`;
        const sel = document.createElement("select");
        sel.id = `tone-${a.id}`;
        sel.appendChild(new Option(`Ana tarz (${(optLabel[a.effective] || "").replace(/^\S+\s/, "")})`, "auto"));
        Object.entries(groups).forEach(([g, list]) => {
            const og = document.createElement("optgroup");
            og.label = g;
            list.forEach((o) => og.appendChild(new Option(o.label, o.id)));
            sel.appendChild(og);
        });
        sel.value = a.value;
        sel.addEventListener("change", async () => {
            await saveCfg({ [`tone_${a.id}`]: sel.value }, `${a.label}: ${sel.selectedOptions[0].textContent}`);
            a.value = sel.value;
            summary();
        });
        grid.append(lab, sel);
    });
    summary();
}

// ---------------------------------------------------------------- yerel AI modelleri
async function loadLocalModels(selected) {
    const sel = $("setting-local-model");
    const hint = $("local-model-hint");
    const url = ($("setting-local-url").value || "").trim();
    let d;
    try { d = await api(`/api/local_ai/models${url ? `?url=${encodeURIComponent(url)}` : ""}`); } catch (e) { return; }
    sel.innerHTML = "";
    sel.appendChild(new Option("— seçilmedi —", ""));
    (d.models || []).forEach((m) => sel.appendChild(new Option(m, m)));
    if (selected && !(d.models || []).includes(selected)) sel.appendChild(new Option(`${selected} (sunucuda yok)`, selected));
    sel.value = selected || "";
    hint.textContent = d.ok
        ? `${(d.models || []).length} model bulundu. Yalnızca Sağlayıcı "Yerel AI" iken kullanılır.`
        : d.error;
}

// ---------------------------------------------------------------- hızlı profiller ve kendi cümlelerin
async function loadPresets() {
    let d;
    try { d = await api("/api/presets"); } catch (e) { return; }
    const row = $("preset-row");
    row.innerHTML = "";
    (d.presets || []).forEach((p) => {
        const b = el("button", "", p.label);
        b.type = "button";
        b.dataset.id = p.id;
        b.title = p.desc;
        b.addEventListener("click", () => post("/api/presets/apply", { id: p.id }).catch(() => toast("Profil uygulanamadı")));
        row.appendChild(b);
    });
    syncActivePreset();
}

function syncActivePreset() {
    let active = "";
    if (cfg && Object.keys(cfg).length) {
        if (cfg.voice_playback_enabled === false && cfg.text_output_enabled !== false && cfg.enemy_banter_enabled === false) {
            active = "sessiz";
        } else if (cfg.selected_persona === "tryhard" && cfg.enemy_banter_enabled === false && cfg.kill_taunt_enabled === false) {
            active = "rekabetci";
        } else if (cfg.selected_persona === "argo" && cfg.enemy_banter_enabled !== false && cfg.banter_spice !== "spicy") {
            active = "eglence";
        } else if (cfg.selected_persona === "grok" && cfg.banter_spice === "spicy" && cfg.enemy_banter_enabled !== false) {
            active = "sert";
        }
    }
    document.querySelectorAll("#preset-row button").forEach((b) => b.classList.toggle("on", b.dataset.id === active));
}

async function runDiagnostics() {
    const out = $("diag-result");
    out.textContent = "Kontrol ediliyor…";
    try {
        const d = await api("/api/diagnostics");
        const parts = [];
        parts.push(d.cs2_open ? "CS2: açık" : "CS2: kapalı");
        const g = d.game_voice || {}, dc = d.discord_voice || {};
        if (g.enabled) parts.push(`Oyun sesi: ${g.running ? "aktif" : (g.error || "bekliyor")}`);
        if (dc.enabled) parts.push(`Discord: ${dc.running ? "aktif" : (dc.error || "bekliyor")}`);
        if (d.radar_last && d.radar_last.enemies) parts.push(`Radar: ${d.radar_last.enemies.length} nokta`);
        out.textContent = parts.join(" · ");
    } catch (e) {
        out.textContent = "Kontrol başarısız";
    }
}

async function openHistoryModal() {
    const modal = $("history-modal");
    const body = $("history-body");
    modal.classList.remove("hidden");
    body.innerHTML = "";
    body.appendChild(el("p", "muted", "Yükleniyor…"));
    try {
        lastHistoryData = await api("/api/match/history");
        renderHistoryModal();
    } catch (e) {
        body.innerHTML = "";
        body.appendChild(el("p", "muted", "Maç geçmişi alınamadı."));
    }
}

function renderHistoryModal() {
    const body = $("history-body");
    const d = lastHistoryData;
    body.innerHTML = "";
    if (!d || !d.matches || !d.matches.length) {
        body.appendChild(el("p", "muted", "Henüz kayıtlı maç yok. CS2 maçında her el sonunda otomatik kaydedilir."));
        return;
    }

    const o = d.overall || {};
    const st = d.streak || {};
    const kpis = el("div", "kpi-grid");
    const addKpi = (lbl, val, sub) => {
        const card = el("div", "kpi");
        card.append(el("div", "k-lbl", lbl), el("div", "k-val", val));
        if (sub) card.appendChild(el("div", "k-sub", sub));
        kpis.appendChild(card);
    };
    addKpi("Toplam Maç", String(d.total || o.matches || 0), o.wins != null ? `${o.wins}G - ${o.losses}M` : "");
    addKpi("Kazanma", o.winrate != null ? `%${o.winrate}` : "—", st.n >= 2 ? `Seri: ${st.n} ${st.kind === "win" ? "galibiyet" : "mağlubiyet"}` : "");
    addKpi("Ortalama K/D", o.kd != null ? String(o.kd) : "—", o.hs_pct != null ? `HS %${o.hs_pct}` : "");
    addKpi("Ortalama ADR", o.adr != null ? String(o.adr) : "—", d.best ? `En iyi: ${d.best.map || "?"} (${d.best.kd})` : "");
    body.appendChild(kpis);

    const trendEntries = Object.entries(d.trend || {});
    if (trendEntries.length) {
        const tr = el("div", "trend-row");
        tr.appendChild(el("span", "muted", "Son 5 / önceki 5:"));
        trendEntries.forEach(([k, v]) => {
            const cls = v > 0 ? "t-badge up" : (v < 0 ? "t-badge down" : "t-badge");
            const lbl = k === "winrate" ? "Kazanma" : k.toUpperCase();
            const arrow = v > 0 ? "▲" : (v < 0 ? "▼" : "■");
            tr.appendChild(el("span", cls, `${lbl} ${arrow} ${v > 0 ? "+" : ""}${v}`));
        });
        body.appendChild(tr);
    }

    const maps = Object.entries(d.by_map || {}).sort((a, b) => (b[1].matches || 0) - (a[1].matches || 0));
    if (activeMapFilter && !maps.some(([name]) => name === activeMapFilter)) activeMapFilter = "";   // o haritanın son maçı silindi
    if (maps.length) {
        const mc = el("div", "map-chips");
        const allBtn = el("button", `map-chip${!activeMapFilter ? " on" : ""}`, `Tümü (${d.total})`);
        allBtn.type = "button";
        allBtn.addEventListener("click", () => { activeMapFilter = ""; renderHistoryModal(); });
        mc.appendChild(allBtn);
        maps.forEach(([name, a]) => {
            const wr = a.winrate != null ? ` · %${a.winrate}` : "";
            const btn = el("button", `map-chip${activeMapFilter === name ? " on" : ""}`, `${name} (${a.matches}) K/D ${a.kd}${wr}`);
            btn.type = "button";
            btn.addEventListener("click", () => { activeMapFilter = (activeMapFilter === name ? "" : name); renderHistoryModal(); });
            mc.appendChild(btn);
        });
        body.appendChild(mc);
    }

    const list = el("div", "mh-list");
    const filtered = (d.matches || []).filter((m) => !activeMapFilter || (m.map || "?") === activeMapFilter);
    filtered.forEach((m) => {
        const item = el("div", "mh-item");
        const top = el("div", "mh-top");
        const finished = (m.status || "finished") === "finished";
        const resKey = finished ? (m.result || "inc") : "inc";
        const resTxt = finished ? ({ win: "G", loss: "M", draw: "B" }[m.result] || "—") : "⏸ Yarım";
        top.appendChild(el("span", `mh-res ${resKey}`, resTxt));
        top.appendChild(el("span", "mh-map", `${m.map || "?"}${m.side ? " " + m.side : ""}`));
        const score = m.score_us != null ? `${m.score_us}-${m.score_them}` : "—";
        top.appendChild(el("span", "mh-score", score));
        top.appendChild(el("span", "muted", (m.date || "").slice(5)));
        const hsTxt = m.hs_pct != null ? ` · HS %${m.hs_pct}` : "";
        const adrTxt = m.adr != null ? ` · ADR ${m.adr}` : "";
        top.appendChild(el("span", "mh-stats", `${m.kills || 0}/${m.assists || 0}/${m.deaths || 0} (K/D ${m.kd ?? "—"})${adrTxt}${hsTxt}`));
        if (m.id) {
            const del = el("button", "mh-del", "×");
            del.type = "button";
            del.title = "Maçı sil";
            del.addEventListener("click", async (ev) => {
                ev.stopPropagation();
                try {
                    await post("/api/match/history/delete", { id: m.id });
                    lastHistoryData.matches = lastHistoryData.matches.filter((x) => x.id !== m.id);
                    openHistoryModal();
                } catch (err) { toast("Maç silinemedi"); }
            });
            top.appendChild(del);
        }
        item.appendChild(top);

        const hasDetails = (m.timeline && m.timeline.length) || (m.moments && m.moments.length) || (m.friends && m.friends.length) || (m.teammates && m.teammates.length);
        if (hasDetails) {
            const det = el("div", "mh-detail hidden");
            if (m.timeline && m.timeline.length) {
                const tl = el("div", "tl-row");
                m.timeline.forEach((r) => {
                    const cls = r.endsWith("W") ? "tl-pill w" : (r.endsWith("L") ? "tl-pill l" : "tl-pill");
                    tl.appendChild(el("span", cls, r));
                });
                det.appendChild(tl);
            }
            const metaParts = [];
            if (m.moments && m.moments.length) metaParts.push("Anlar: " + m.moments.map(([lbl, c]) => `${c}× ${lbl}`).join(", "));
            if (m.friends && m.friends.length) metaParts.push("⭐ Ekip: " + m.friends.join(", "));
            if (m.teammates && m.teammates.length) metaParts.push("Takım: " + m.teammates.join(", "));
            if (m.joined_late) metaParts.push("Maça sonradan girildi");
            if (metaParts.length) det.appendChild(el("div", "", metaParts.join(" · ")));
            item.appendChild(det);
            const flip = () => top.setAttribute("aria-expanded", String(!det.classList.toggle("hidden")));
            top.tabIndex = 0;
            top.setAttribute("role", "group");
            top.setAttribute("aria-expanded", "false");
            top.addEventListener("click", flip);
            top.addEventListener("keydown", (e) => {
                if (e.target === top && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); flip(); }
            });
        }
        list.appendChild(item);
    });
    body.appendChild(list);
}

async function loadPeople() {
    try {
        const d = await api("/api/people");
        renderPeople(d.people);
        const L = d.learning || {};
        const best = (L.angles || []).filter((a) => a.good > a.bad).slice(0, 3).map((a) => a.angle);
        $("people-learning").textContent = L.lines
            ? `${L.lines} konuşma kayıtlı${best.length ? ` · en çok tutan: ${best.join(", ")}` : ""}` : "";
    } catch (e) {}
}

async function toggleHistory(row, name) {
    const next = row.nextElementSibling;
    if (next && next.classList.contains("history")) { next.remove(); return; }
    let d;
    try { d = await api(`/api/people/history?name=${encodeURIComponent(name)}`); } catch (e) { toast("Geçmiş okunamadı"); return; }
    const box = el("div", "history");
    if (d.notes.length) box.appendChild(el("div", "notes", `🧠 ${d.notes.join(" · ")}`));
    let day = "";
    d.lines.forEach((l) => {
        const head = `${l.time.slice(0, 10)}${l.map ? ` · ${l.map}` : ""}`;
        if (head !== day) { box.appendChild(el("div", "day", head)); day = head; }
        box.appendChild(el("div", l.me ? "line me" : "line", `${l.time.slice(11)}  ${l.me ? "Bot" : d.name}: ${l.text}`));
    });
    if (!d.lines.length) box.appendChild(el("div", "muted", "Kayıtlı konuşma yok."));
    row.after(box);
    box.scrollTop = box.scrollHeight;
}

function renderPeople(list) {
    const box = $("people-list");
    box.innerHTML = "";
    const friends = (list || []).filter((p) => p.friend).length;
    $("people-count").textContent = list && list.length ? `${friends} ekip · ${list.length} kişi` : "";
    (list || []).forEach((p) => {
        const row = el("div", "phrase");
        const star = el("button", "del", p.friend ? "⭐" : "☆");
        star.type = "button";
        star.title = p.friend ? (p.friend_set === true ? "Ekipten çıkar" : "Otomatik bulundu — ekipten çıkar")
                              : "Ekip arkadaşım";
        star.addEventListener("click", async () => {
            try { await post("/api/people/friend", { name: p.name, friend: !p.friend }); loadPeople(); }
            catch (e) { toast("Kaydedilemedi"); }
        });
        const info = el("div", "say stage-" + p.stage, `${p.name} · ${p.matches} maç${p.team_matches ? ` (${p.team_matches} beraber)` : ""} · ${p.stage_label}${p.last ? " — " + p.last : ""}`);
        info.title = `Son görülme: ${p.last_seen}${p.maps && p.maps.length ? " · " + p.maps.join(", ") : ""}`;
        info.setAttribute("role", "button");
        info.tabIndex = 0;
        info.addEventListener("click", () => toggleHistory(row, p.name));
        info.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggleHistory(row, p.name); } });
        const del = el("button", "del", "×");
        del.type = "button";
        del.title = "Unut (konuşmaları da silinir)";
        del.setAttribute("aria-label", `Unut: ${p.name}`);
        del.addEventListener("click", async () => {
            if (!confirm(`${p.name} ve onunla bütün konuşmalar silinsin mi?`)) return;
            try { await post("/api/people/forget", { name: p.name }); loadPeople(); } catch (e) { toast("Silinemedi"); }
        });
        row.append(star, info, del);
        box.appendChild(row);
    });
    if (!list || !list.length) box.appendChild(el("div", "muted", "Henüz kimse yok. Oyunda yazışınca burada görünür."));
}

function renderPhrases(list) {
    const box = $("phrase-list");
    box.innerHTML = "";
    (list || []).forEach((text) => {
        const row = el("div", "phrase");
        const say = el("button", "say", text);
        say.type = "button";
        say.title = "Söyle";
        say.addEventListener("click", () => post("/api/speak", { text }).then(() => toast(`🗣️ ${text}`)).catch(() => toast("Söylenemedi")));
        const del = el("button", "del", "×");
        del.type = "button";
        del.title = "Sil";
        del.setAttribute("aria-label", `Sil: ${text}`);
        del.addEventListener("click", async () => {
            try { renderPhrases((await post("/api/phrases/delete", { text })).phrases); } catch (e) { toast("Silinemedi"); }
        });
        row.append(say, del);
        box.appendChild(row);
    });
    if (!list || !list.length) box.appendChild(el("div", "muted", "Henüz cümle yok."));
}

async function loadPhrases() {
    try { renderPhrases((await api("/api/phrases")).phrases); } catch (e) { /* yok */ }
}

// ---------------------------------------------------------------- oyun
const QUICK_GAMES = [
    ["cs2", "🔫 CS2"],
    ["lol", "🐉 LoL"],
    ["dota2", "🛡️ Dota 2"],
    ["fortnite", "🏗️ Fortnite"],
    ["poe2", "⚔️ PoE2"],
    ["valorant", "🎯 Valo"],
];
const GENRE_LABELS = {
    tactical_fps: "Taktik FPS", moba: "MOBA", battle_royale: "Battle Royale",
    hero_shooter: "Hero Shooter", arpg: "ARPG", extraction: "Extraction",
    sports: "Spor", action_rpg: "Action RPG", rpg: "RPG", survival: "Survival",
    coop_horror: "Co-op Korku", coop: "Co-op", sandbox: "Sandbox",
    mmorpg: "MMORPG", moba_shooter: "MOBA Shooter", voice: "Ses Kanalı",
};

function renderQuickGames(activeId) {
    const row = $("quick-games");
    if (!row) return;
    row.innerHTML = "";
    QUICK_GAMES.forEach(([gid, lbl]) => {
        const b = el("button", "qchip" + (activeId === gid ? " on" : ""), lbl);
        b.type = "button";
        b.dataset.gid = gid;
        b.addEventListener("click", () => {
            post("/api/games/select", { id: gid }).catch(() => toast("Oyun seçilemedi"));
        });
        row.appendChild(b);
    });
}

async function loadGames() {
    try {
        const d = await api("/api/games");
        const s = $("game-select");
        s.innerHTML = "";
        const games = d.games || [];
        const buckets = {
            "🟢 Çalışan / PC'de": [],
            "⭐ Popüler Oyunlar": [],
            "🎮 Diğer Oyunlar": [],
        };
        games.forEach((g) => {
            if (g.running || g.installed) buckets["🟢 Çalışan / PC'de"].push(g);
            else if (g.popular) buckets["⭐ Popüler Oyunlar"].push(g);
            else buckets["🎮 Diğer Oyunlar"].push(g);
        });
        Object.entries(buckets).forEach(([grp, items]) => {
            if (!items.length) return;
            const og = document.createElement("optgroup");
            og.label = grp;
            items.forEach((g) => {
                const tag = g.running ? " · çalışıyor" : (g.installed ? " · PC'de" : "");
                og.appendChild(new Option(`${g.icon || "🎮"} ${g.name}${tag}`, g.id));
            });
            s.appendChild(og);
        });
        renderQuickGames(d.active?.id || "");
        if (d.active) applyGame(d.active);
    } catch (e) { /* sunucu yoksa boş */ }
}
function applyGame(g) {
    if ($("game-select").querySelector(`option[value="${CSS.escape(g.id)}"]`)) $("game-select").value = g.id;
    $("cs2-info-card").classList.toggle("hidden", !g.supports_gsi);
    $("sb-game-name").textContent = g.name || "";
    if ($("header-game")) $("header-game").textContent = `${g.icon || "🎮"} ${g.name || "Oyun"}`;
    const badge = $("game-mode-badge");
    if (badge) {
        badge.textContent = g.supports_gsi ? "GSI Canlı" : (g.companion ? "🎧 Yoldaş" : (GENRE_LABELS[g.genre] || ""));
    }
    const qg = $("quick-games");
    if (qg) qg.querySelectorAll(".qchip").forEach((b) => b.classList.toggle("on", b.dataset.gid === g.id));
}

async function loadSoundboard() {
    const grid = $("soundboard-grid");
    try {
        const d = await api("/api/soundboard");
        grid.innerHTML = "";
        const labels = d.labels || {};
        Object.keys(d.phrases || {}).forEach((key) => {
            const b = el("button", "act sb-btn", labels[key] || key);
            b.type = "button";
            b.addEventListener("click", async () => {
                b.classList.add("loading");
                try { await post("/api/soundboard", { key }); } catch (e) { toast("Ses çalınamadı"); }
                finally { b.classList.remove("loading"); }
            });
            grid.appendChild(b);
        });
    } catch (e) { /* yok */ }
}

// ---------------------------------------------------------------- CS2 telemetri
function setTelemetry(t) {
    if (!t) return;
    const parts = [];
    const map = t.map_label || (t.map || "").replace(/^de_/, "");
    if (map) parts.push(map);
    if (t.score_us != null && t.score_them != null && !["deathmatch", "armsrace"].includes(t.mode)) parts.push(`${t.score_us}-${t.score_them}`);
    if (t.loc) parts.push(t.loc);
    if (t.health !== undefined) parts.push(t.health === 0 ? "ölü" : `${t.health} HP`);
    if (t.money !== undefined) parts.push(`${t.money}$`);
    if (t.kills !== undefined && t.deaths !== undefined) parts.push(`K/D ${t.kills}/${t.deaths}`);
    if (t.adr != null) parts.push(`ADR ${t.adr}`);
    if (t.bomb === "planted" || t.bomb === "defusing") parts.push(`💣 ${t.bomb_loc || "kuruldu"}${t.bomb_left != null ? ` ${t.bomb_left}sn` : ""}`);
    $("gsi-line").textContent = parts.join(" · ") || "Oyun bekleniyor";
    if (t.radar_enemy !== undefined) setRadar(t.radar_enemy, !!t.radar_enemy);
}
function setRadar(loc, visible) {
    const hot = !!(visible && loc);
    $("gsi-radar").classList.toggle("hot", hot);
    $("gsi-radar-val").textContent = hot ? `Radar: ${loc}` : "Radar temiz";
}

// ---------------------------------------------------------------- sürüm + ilk kurulum
async function loadVersion() {
    try { $("app-version").textContent = (await api("/api/version")).version || ""; } catch (e) { /* sürüm yoksa boş kalır */ }
}

function openSetup() { $("setup-modal").classList.remove("hidden"); }

function renderSetup(rep) {
    const ul = $("setup-steps");
    ul.textContent = "";
    if (!(rep.steps || []).length) {
        $("setup-intro").textContent = "Her şeyi senin yerine ayarlıyoruz, bir şey yapmana gerek yok…";
        return;
    }
    const bad = (rep.steps || []).filter((s) => !s.ok).length;
    $("setup-intro").textContent = bad
        ? `Hazır, ${bad} konu senin bir tıklamanı bekliyor:`
        : "Her şey ayarlandı. Değiştirmek istersen Ayarlar'dan yapabilirsin.";
    for (const st of rep.steps || []) {
        const li = document.createElement("li");
        li.className = st.ok ? (st.optional ? "opt" : "ok") : "bad";
        const ic = document.createElement("span");
        ic.className = "ic";
        ic.textContent = st.ok ? (st.optional ? "!" : "✓") : "✗";
        const txt = document.createElement("div");
        const b = document.createElement("b");
        b.textContent = st.label;
        const d = document.createElement("span");
        d.className = "muted";
        d.textContent = st.detail;
        txt.append(b, d);
        li.append(ic, txt);
        if (st.action) {
            const btn = document.createElement("button");
            btn.type = "button";
            btn.className = "btn btn-sm btn-primary";
            btn.dataset.setupAction = st.action;
            btn.textContent = st.action_label || "Düzelt";
            li.append(btn);
        }
        ul.append(li);
    }
}

async function checkSetup() {
    try {
        const rep = await api("/api/setup/status");
        if (!rep.show) return;
        renderSetup(rep);
        openSetup();
        // Açılıştaki kurulum hâlâ sürüyorsa sonucu gelene kadar bekle
        if (!(rep.steps || []).length) setTimeout(checkSetup, 1500);
    } catch (e) { /* kurulum raporu alınamadı: panel normal açılır */ }
}

async function runSetup() {
    const btn = $("btn-setup-rerun");
    btn.disabled = true;
    renderSetup({ running: true, steps: [] });
    try {
        renderSetup(await post("/api/setup/run"));
        await loadConfig();
    } catch (e) {
        $("setup-intro").textContent = "Otomatik kurulum çalışmadı; Ayarlar'dan elle seçebilirsin.";
    }
    btn.disabled = false;
}

async function finishSetup() {
    $("setup-modal").classList.add("hidden");
    try { await post("/api/setup/done"); } catch (e) { /* bir sonraki açılışta tekrar sorar */ }
}
