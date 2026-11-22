// GameVoice AI Frontend Controller

let ws = null;
let currentConfig = {};
let currentState = "idle";

// DOM Elements
const statusBadge = document.getElementById("status-badge");
const statusText = document.getElementById("status-text");
const headerHotkey = document.getElementById("header-hotkey");
const guideHotkeyTxt = document.getElementById("guide-hotkey-txt");
const btnMicToggle = document.getElementById("btn-mic-toggle");
const micLabel = document.getElementById("mic-label");
const visualizerCard = document.querySelector(".visualizer-card");
const waveformBars = document.querySelectorAll(".waveform-bars .bar");
const chatMessages = document.getElementById("chat-messages");
const btnClearChat = document.getElementById("btn-clear-chat");
const speakForm = document.getElementById("speak-form");
const customTextInput = document.getElementById("custom-text-input");
const btnTestVoice = document.getElementById("btn-test-voice");

// Modals
const btnOpenSettings = document.getElementById("btn-open-settings");
const btnCloseSettings = document.getElementById("btn-close-settings");
const settingsModal = document.getElementById("settings-modal");
const btnSaveSettings = document.getElementById("btn-save-settings");

const btnOpenGuide = document.getElementById("btn-open-guide");
const btnCloseGuide = document.getElementById("btn-close-guide");
const guideModal = document.getElementById("guide-modal");

const toast = document.getElementById("toast");

// Initialize Application
document.addEventListener("DOMContentLoaded", async () => {
    initWebSocket();
    await loadConfig();
    await loadDevices();
    await loadGames();
    await loadSoundboard();
    setupEventListeners();
});

// WEBSOCKET
function initWebSocket() {
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const wsUrl = `${protocol}//${window.location.host}/ws`;

    ws = new WebSocket(wsUrl);

    ws.onopen = () => {
        console.log("[WS] Sunucuya bağlanıldı.");
        statusText.textContent = "HAZIR (BOŞTA)";
        statusBadge.className = "status-badge status-idle";
        if (window._wsPing) clearInterval(window._wsPing);
        window._wsPing = setInterval(() => {
            if (ws && ws.readyState === WebSocket.OPEN) ws.send("ping");
        }, 20000);
    };

    ws.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);
            handleWsMessage(data);
        } catch (e) {
            console.error("WS Parse Error:", e);
        }
    };

    ws.onclose = () => {
        console.log("[WS] Bağlantı koptu, 2 saniye içinde tekrar deneniyor...");
        statusBadge.className = "status-badge status-thinking";
        statusText.textContent = "SUNUCU KAPALI (start.bat ÇALIŞTIRIN)";
        setTimeout(initWebSocket, 2000);
    };
}

function handleWsMessage(msg) {
    if (msg.type === "init") {
        updateState(msg.state);
        if (msg.auto_mode !== undefined) {
            updateAutoModeUI(msg.auto_mode);
        }
        if (msg.text_output_enabled !== undefined) {
            updateTextOutputUI(msg.text_output_enabled);
        }
        if (msg.voice_playback_enabled !== undefined) {
            updateVoicePlaybackUI(msg.voice_playback_enabled);
        }
        if (msg.auto_mic_enabled !== undefined) {
            updateAutoMicUI(msg.auto_mic_enabled, msg.game_ptt_key);
        }
        if (msg.language) {
            updateLanguageUI(msg.language);
        }
        if (msg.provider) {
            updateProviderUI(msg.provider);
        }
        if (msg.game) {
            markActiveGame(msg.game.id);
            updateGameChrome(msg.game);
        }
        if (msg.telemetry) {
            updateGsiTelemetry(msg.telemetry);
        }
        if (msg.history && msg.history.length > 0) {
            clearWelcomeMessage();
            msg.history.forEach(appendChatMessage);
        }
    } else if (msg.type === "state") {
        updateState(msg.state);
    } else if (msg.type === "auto_mode") {
        updateAutoModeUI(msg.enabled);
    } else if (msg.type === "volume") {
        updateVolume(msg.level);
    } else if (msg.type === "chat") {
        clearWelcomeMessage();
        appendChatMessage(msg.data);
    } else if (msg.type === "clear_history") {
        chatMessages.innerHTML = "";
    } else if (msg.type === "typed_chat") {
        showToast(`💬 Oyuna yazıldı: ${msg.text}`);
    } else if (msg.type === "text_output_state") {
        updateTextOutputUI(msg.enabled);
        showToast(msg.enabled ? "💬 Metinli Yanıt: AÇIK (F8)" : "🔇 Metinli Yanıt: KAPALI (F8)");
    } else if (msg.type === "voice_playback_state") {
        updateVoicePlaybackUI(msg.enabled);
        showToast(msg.enabled ? "🔊 Sesli Yanıt: AÇIK (F6)" : "🔇 Sesli Yanıt: KAPALI (F6)");
    } else if (msg.type === "auto_mic_state") {
        updateAutoMicUI(msg.enabled);
        showToast(msg.enabled ? "🎙️ Oyun İçi Otomatik Mikrofon: AÇIK" : "🔇 Oyun İçi Otomatik Mikrofon: KAPALI");
    } else if (msg.type === "language_changed") {
        updateLanguageUI(msg.language);
        if (msg.language === "en") showToast("🇬🇧 Dil: English");
        else if (msg.language === "ru") showToast("🇷🇺 Dil: Русский");
        else showToast("🇹🇷 Dil: Türkçe");
    } else if (msg.type === "gsi_update") {
        updateGsiTelemetry(msg.telemetry);
    } else if (msg.type === "radar_enemy_spotted") {
        updateRadarEnemy(msg.loc, msg.visible);
    } else if (msg.type === "game_changed" && msg.game) {
        markActiveGame(msg.game.id);
        updateGameChrome(msg.game);
        loadSoundboard();
        showToast(`Oyun modu: ${msg.game.name}`);
    }
}

// STATE MANAGEMENT
function updateState(state) {
    currentState = state;
    statusBadge.className = "status-badge";
    visualizerCard.classList.remove("is-active-listening");

    switch (state) {
        case "listening":
            statusBadge.classList.add("status-listening");
            statusText.textContent = "DİNLİYOR (MİKROFON AKTİF)";
            micLabel.textContent = "DİNLENİYOR...";
            visualizerCard.classList.add("is-active-listening");
            break;
        case "thinking":
            statusBadge.classList.add("status-thinking");
            statusText.textContent = "DÜŞÜNÜYOR (AI)";
            micLabel.textContent = "DÜŞÜNÜYOR...";
            break;
        case "speaking":
            statusBadge.classList.add("status-speaking");
            statusText.textContent = "OYUNA KONUŞUYOR";
            micLabel.textContent = "KONUŞUYOR...";
            break;
        default:
            statusBadge.classList.add("status-idle");
            statusText.textContent = "HAZIR (BOŞTA)";
            micLabel.textContent = "DİNLEMEYE BAŞLA";
            resetWaveform();
            break;
    }
}

function updateVolume(level) {
    if (currentState !== "listening" && currentState !== "speaking") {
        resetWaveform();
        return;
    }
    const factor = Math.max(0.1, level);
    waveformBars.forEach((bar, idx) => {
        // Doğal rastgele dalga efekti
        const randomFactor = 0.5 + Math.random() * 0.8;
        const height = Math.min(28, Math.max(4, factor * 28 * randomFactor));
        bar.style.height = `${height}px`;
        if (currentState === "listening") {
            bar.style.background = `rgba(0, 255, 136, ${Math.min(1, factor * 1.5 + 0.3)})`;
        } else {
            bar.style.background = `rgba(0, 242, 254, ${Math.min(1, factor * 1.5 + 0.3)})`;
        }
    });
}

function resetWaveform() {
    waveformBars.forEach(bar => {
        bar.style.height = "6px";
        bar.style.background = "rgba(255, 255, 255, 0.15)";
    });
}

// CHAT RENDER
function clearWelcomeMessage() {
    const welcome = document.querySelector(".welcome-message");
    if (welcome) welcome.remove();
}

function appendChatMessage(item) {
    const wrapper = document.createElement("div");
    wrapper.className = "chat-item";

    if (item.user && item.user !== "[Manuel Tetikleme]") {
        const userBubble = document.createElement("div");
        userBubble.className = "msg-bubble msg-user";
        userBubble.innerHTML = `
            <div class="msg-user-label">
                <span>🎤 Oyuncu / Takım</span>
                <span style="opacity: 0.6; font-size: 10px; font-weight: normal;">${item.time || ''}</span>
            </div>
            <div style="font-weight: 500;">${escapeHtml(item.user)}</div>
        `;
        wrapper.appendChild(userBubble);
    }

    if (item.bot) {
        const botBubble = document.createElement("div");
        botBubble.className = "msg-bubble msg-bot";
        const replayBtn = item.audio_url ? `
            <button class="btn-replay-audio" title="Sesi tekrar dinle" onclick="new Audio('${item.audio_url}').play()">🔊 Dinle</button>
        ` : '';
        botBubble.innerHTML = `
            <div class="msg-bot-label">
                <span>🤖 GameVoice AI</span>
                <div style="display: flex; align-items: center; gap: 8px;">
                    <span style="opacity: 0.7; font-size: 10px; font-weight: 400;">${item.time || ''}</span>
                    ${replayBtn}
                </div>
            </div>
            <div style="font-size: 13.5px; line-height: 1.5; font-weight: 500;">${escapeHtml(item.bot)}</div>
        `;
        wrapper.appendChild(botBubble);
    }

    chatMessages.appendChild(wrapper);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

// LOAD CONFIG & DEVICES
async function loadConfig() {
    try {
        const res = await fetch("/api/config");
        currentConfig = await res.json();

        // Kısayol göstergesini güncelle
        const hotkeyStr = (currentConfig.hotkey || "caps_lock").toUpperCase().replace("_", " ");
        headerHotkey.textContent = hotkeyStr;
        if (guideHotkeyTxt) guideHotkeyTxt.textContent = hotkeyStr;

        // Aktif personayı seç
        const activePersona = currentConfig.selected_persona || "troll";
        document.querySelectorAll(".persona-option").forEach(opt => {
            if (opt.dataset.persona === activePersona) {
                opt.classList.add("active");
            } else {
                opt.classList.remove("active");
            }
        });

        // Ayarlar formunu doldur
        if (currentConfig.gemini_api_key_masked) {
            document.getElementById("setting-api-key").placeholder = `Mevcut: ${currentConfig.gemini_api_key_masked}`;
        }
        if (currentConfig.xai_api_key_masked) {
            const xaiEl = document.getElementById("setting-xai-key");
            if (xaiEl) xaiEl.placeholder = `Mevcut: ${currentConfig.xai_api_key_masked}`;
        }
        if (currentConfig.ai_provider) {
            const provEl = document.getElementById("setting-ai-provider");
            if (provEl) provEl.value = currentConfig.ai_provider;
        }
        updateProviderUI(currentConfig.ai_provider_active || currentConfig.ai_provider || "offline");
        if (currentConfig.tts_voice) {
            document.getElementById("setting-voice").value = currentConfig.tts_voice;
            const quickVoiceEl = document.getElementById("quick-voice-select");
            if (quickVoiceEl) quickVoiceEl.value = currentConfig.tts_voice;
        }
        if (currentConfig.tts_rate) {
            document.getElementById("setting-rate").value = currentConfig.tts_rate;
        }
        if (currentConfig.hotkey) {
            document.getElementById("setting-hotkey").value = currentConfig.hotkey;
        }
        if (currentConfig.listen_mode) {
            document.getElementById("setting-listen-mode").value = currentConfig.listen_mode;
        }
        if (currentConfig.custom_persona_prompt) {
            document.getElementById("setting-custom-prompt").value = currentConfig.custom_persona_prompt;
        }
        let chatKey = currentConfig.game_chat_key || "y";
        if (currentConfig.active_game === "cs2" && chatKey === "k") {
            chatKey = "y";
        }
        const chatKeyEl = document.getElementById("setting-chat-key");
        if (chatKeyEl) chatKeyEl.value = chatKey;
        if (currentConfig.type_hotkey) {
            document.getElementById("setting-type-hotkey").value = currentConfig.type_hotkey;
        }
        if (currentConfig.auto_mic_enabled !== undefined) {
            const el = document.getElementById("setting-auto-mic");
            if (el) el.value = currentConfig.auto_mic_enabled ? "true" : "false";
        }
        if (currentConfig.game_ptt_key) {
            const el = document.getElementById("setting-game-ptt-key");
            if (el) el.value = currentConfig.game_ptt_key;
        }

        // Metinli Yanıt, Sesli Yanıt, Otomatik PTT ve Dil UI durumunu güncelle
        updateTextOutputUI(currentConfig.text_output_enabled !== false);
        updateVoicePlaybackUI(currentConfig.voice_playback_enabled !== false);
        updateAutoMicUI(currentConfig.auto_mic_enabled !== false, currentConfig.game_ptt_key || "v");
        updateLanguageUI(currentConfig.ai_language || "tr");
    } catch (e) {
        console.error("Config yüklenemedi:", e);
    }
}

async function loadDevices() {
    try {
        const res = await fetch("/api/devices");
        const devices = await res.json();

        const inputSelect = document.getElementById("setting-input-device");
        const outputSelect = document.getElementById("setting-output-device");
        const headsetSelect = document.getElementById("setting-headset-device");

        inputSelect.innerHTML = '<option value="">Varsayılan Mikrofon</option>';
        outputSelect.innerHTML = '<option value="">Otomatik (sanal mikrofon)</option>';
        if (headsetSelect) headsetSelect.innerHTML = '<option value="">Otomatik (kulaklık)</option>';

        devices.inputs.forEach(d => {
            const opt = document.createElement("option");
            opt.value = d.id;
            const cable = d.is_cable || d.is_virtual ? " ★SANAL" : "";
            opt.textContent = `[#${d.id}] ${d.name} (${d.hostapi})${cable}`;
            if (currentConfig.input_device_index === d.id) opt.selected = true;
            inputSelect.appendChild(opt);
        });

        const outPick = currentConfig.output_device_index ?? devices.recommended_output_id;
        const hsPick = currentConfig.headset_device_index ?? devices.recommended_headset_id;

        devices.outputs.forEach(d => {
            const opt = document.createElement("option");
            opt.value = d.id;
            const tag = d.is_virtual_bridge ? " ★OYUN MİKROFONU" : (d.is_cable ? " ★SANAL" : "");
            opt.textContent = `[#${d.id}] ${d.name} (${d.hostapi})${tag}`;
            if (outPick === d.id) opt.selected = true;
            outputSelect.appendChild(opt);
            if (headsetSelect) {
                const hs = opt.cloneNode(true);
                hs.selected = hsPick === d.id;
                headsetSelect.appendChild(hs);
            }
        });

        const deviceName = document.getElementById("audio-device-name");
        if (deviceName) {
            deviceName.textContent = devices.routing_label || "Mikrofon yönlendirmesi hazır";
            deviceName.classList.toggle("route-ok", !!devices.routing_ok);
            deviceName.classList.toggle("route-warn", !devices.routing_ok);
        }
        const hint = document.getElementById("audio-state-hint");
        if (hint && devices.routing_ok) {
            hint.textContent = "Bot konuşunca ses oyunun mikrofonuna gider; kulaklıktan da duyarsın";
        }
        const mirrorEl = document.getElementById("setting-mirror-headset");
        if (mirrorEl && currentConfig.mirror_to_headset !== undefined) {
            mirrorEl.value = currentConfig.mirror_to_headset ? "true" : "false";
        }
    } catch (e) {
        console.error("Cihazlar yüklenemedi:", e);
    }
}

// EVENT LISTENERS
function setupEventListeners() {
    // Mic Button
    btnMicToggle.addEventListener("click", async () => {
        if (currentState === "listening") {
            await fetch("/api/listen/stop", { method: "POST" });
        } else {
            await fetch("/api/listen/start", { method: "POST" });
        }
    });

    // Persona Seçimi
    document.querySelectorAll(".persona-option").forEach(opt => {
        opt.addEventListener("click", async () => {
            const persona = opt.dataset.persona;
            document.querySelectorAll(".persona-option").forEach(o => o.classList.remove("active"));
            opt.classList.add("active");

            await fetch("/api/config", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ selected_persona: persona })
            });
            showToast(`Karakter değiştirildi: ${opt.querySelector("strong").textContent}`);
        });
    });

    bindSoundboardClicks();

    const btnWheel = document.getElementById("btn-toggle-wheel");
    const wheelModal = document.getElementById("action-wheel-modal");
    const btnCloseWheelModal = document.getElementById("btn-close-wheel-modal");

    if (btnWheel) {
        btnWheel.addEventListener("click", async () => {
            if (wheelModal) wheelModal.classList.remove("hidden");
            await fetch("/api/wheel/toggle", { method: "POST" }).catch(() => {});
            showToast("Action Wheel açıldı. [Alt+Z] veya 1-8 tuşlayabilirsiniz.");
        });
    }

    if (btnCloseWheelModal && wheelModal) {
        btnCloseWheelModal.addEventListener("click", () => {
            wheelModal.classList.add("hidden");
        });
    }

    if (wheelModal) {
        wheelModal.addEventListener("click", (e) => {
            if (e.target === wheelModal) wheelModal.classList.add("hidden");
        });
    }

    window.addEventListener("message", (e) => {
        if (e.data && e.data.type === "close-wheel" && wheelModal) {
            wheelModal.classList.add("hidden");
        }
    });

    const btnHud = document.getElementById("btn-toggle-hud");
    if (btnHud) {
        btnHud.addEventListener("click", async () => {
            await fetch("/api/hud/toggle", { method: "POST" });
            showToast("HUD F4 ile de açılıp kapanır. F10: kilidi aç / sürükle.");
        });
    }

    const autoSwitch = document.getElementById("toggle-auto-switch");
    if (autoSwitch) {
        autoSwitch.checked = currentConfig.auto_switch_game !== false;
        autoSwitch.addEventListener("change", async () => {
            await fetch("/api/config", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ auto_switch_game: autoSwitch.checked })
            });
            showToast(autoSwitch.checked ? "Oyun otomatik algılama açık" : "Oyun otomatik algılama kapalı");
        });
    }

    // Hızlı Konuşma Formu
    speakForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const text = customTextInput.value.trim();
        if (!text) return;
        customTextInput.value = "";
        await fetch("/api/speak", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ text: text })
        });
    });

    // Ses Testi
    btnTestVoice.addEventListener("click", async () => {
        showToast("Ses testi oynatılıyor...");
        try {
            await fetch("/api/test_voice", { method: "POST" });
        } catch (err) {
            showToast("Sunucuya bağlanılamadı! start.bat çalışıyor mu?");
        }
    });

    // Sohbet Temizle
    btnClearChat.addEventListener("click", async () => {
        await fetch("/api/clear_history", { method: "POST" });
        chatMessages.innerHTML = "";
        showToast("Sohbet geçmişi temizlendi.");
    });

    // Modallar
    btnOpenSettings.addEventListener("click", () => settingsModal.classList.remove("hidden"));
    btnCloseSettings.addEventListener("click", () => settingsModal.classList.add("hidden"));
    settingsModal.addEventListener("click", (e) => {
        if (e.target === settingsModal) settingsModal.classList.add("hidden");
    });

    btnOpenGuide.addEventListener("click", () => guideModal.classList.remove("hidden"));
    btnCloseGuide.addEventListener("click", () => guideModal.classList.add("hidden"));
    guideModal.addEventListener("click", (e) => {
        if (e.target === guideModal) guideModal.classList.add("hidden");
    });

    // Ayarları Kaydet
    btnSaveSettings.addEventListener("click", async () => {
        const apiKey = document.getElementById("setting-api-key").value.trim();
        const xaiKeyEl = document.getElementById("setting-xai-key");
        const xaiKey = xaiKeyEl ? xaiKeyEl.value.trim() : "";
        const providerEl = document.getElementById("setting-ai-provider");
        const inputDev = document.getElementById("setting-input-device").value;
        const outputDev = document.getElementById("setting-output-device").value;
        const headsetDevEl = document.getElementById("setting-headset-device");
        const headsetDev = headsetDevEl ? headsetDevEl.value : "";
        const mirrorEl = document.getElementById("setting-mirror-headset");
        const voice = document.getElementById("setting-voice").value;
        const rate = document.getElementById("setting-rate").value;
        const hotkey = document.getElementById("setting-hotkey").value;
        const listenMode = document.getElementById("setting-listen-mode").value;
        const customPrompt = document.getElementById("setting-custom-prompt").value.trim();
        const chatKey = document.getElementById("setting-chat-key").value;
        const typeHotkey = document.getElementById("setting-type-hotkey").value;
        const autoMicEl = document.getElementById("setting-auto-mic");
        const autoMic = autoMicEl ? autoMicEl.value === "true" : true;
        const gamePttKeyEl = document.getElementById("setting-game-ptt-key");
        const gamePttKey = gamePttKeyEl ? gamePttKeyEl.value : "v";

        const updates = {
            tts_voice: voice,
            tts_rate: rate,
            hotkey: hotkey,
            listen_mode: listenMode,
            custom_persona_prompt: customPrompt,
            game_chat_key: chatKey,
            type_hotkey: typeHotkey,
            auto_mic_enabled: autoMic,
            game_ptt_key: gamePttKey,
            mirror_to_headset: mirrorEl ? mirrorEl.value === "true" : true,
            input_device_index: inputDev !== "" ? parseInt(inputDev) : null,
            output_device_index: outputDev !== "" ? parseInt(outputDev) : null,
            headset_device_index: headsetDev !== "" ? parseInt(headsetDev) : null,
        };
        if (providerEl && providerEl.value) updates.ai_provider = providerEl.value;

        if (apiKey) {
            updates.gemini_api_key = apiKey;
        }
        if (xaiKey) {
            updates.xai_api_key = xaiKey;
        }

        const res = await fetch("/api/config", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(updates)
        });

        if (res.ok) {
            settingsModal.classList.add("hidden");
            showToast("Ayarlar başarıyla kaydedildi!");
            await loadConfig();
        } else {
            showToast("Ayarlar kaydedilirken hata oluştu!");
        }
    });

    // Film Replikleri & Chat Butonları
    document.querySelectorAll(".type-btn").forEach(btn => {
        btn.addEventListener("click", async () => {
            const text = btn.dataset.text;
            showToast(`Oyuna yazılıyor: ${text.substring(0, 25)}...`);
            await fetch("/api/type_chat", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ text: text })
            });
        });
    });

    const btnRandomType = document.getElementById("btn-random-type");
    if (btnRandomType) {
        btnRandomType.addEventListener("click", async () => {
            showToast("Rastgele replik oyuna yazılıyor...");
            const res = await fetch("/api/type_chat", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ category: "movies" })
            });
            const data = await res.json();
            if (data && data.typed_text) showToast(`Yazıldı: ${data.typed_text}`);
        });
    }

    // AI Makro Tuşları (I, J, K, L, Ş) Buton Tıklamaları
    document.querySelectorAll(".macro-btn").forEach(btn => {
        btn.addEventListener("click", async () => {
            const action = btn.dataset.action;
            showToast(`AI [${action.toUpperCase()}] üretiliyor...`);
            btn.classList.add("loading");
            try {
                const res = await fetch("/api/ai_macro/trigger", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ action })
                });
                const data = await res.json();
                if (data && data.reply) {
                    showToast(`Yazıldı & Söylendi: ${data.reply}`);
                }
            } catch (e) {
                showToast("AI isteği başarısız oldu!");
            } finally {
                btn.classList.remove("loading");
            }
        });
    });

    const btnAiType = document.getElementById("btn-ai-type");
    if (btnAiType) {
        btnAiType.addEventListener("click", async () => {
            showToast("Yapay zeka espri üretiyor...");
            const res = await fetch("/api/type_chat/generate", { method: "POST" });
            const data = await res.json();
            if (data && data.typed_text) showToast(`Yazıldı: ${data.typed_text}`);
        });
    }

    // Otomatik Oyun Takibi (Auto-Pilot) Toggle
    const toggleAuto = document.getElementById("toggle-auto-mode");
    if (toggleAuto) {
        toggleAuto.addEventListener("change", async () => {
            try {
                const res = await fetch("/api/auto_mode/toggle", { method: "POST" });
                const data = await res.json();
                updateAutoModeUI(data.auto_mode);
                showToast(data.auto_mode ? "⚡ Otomatik Takip Aktif! (Tuşsuz Dinleme)" : "Otomatik Takip Kapatıldı.");
            } catch (e) {
                showToast("Sunucuya bağlanılamadı!");
            }
        });
    }

    // Metinli Yanıt (Chat Yazısı) Açma / Kapatma Toggle (F8)
    const toggleText = document.getElementById("toggle-text-output");
    if (toggleText) {
        toggleText.addEventListener("change", async () => {
            try {
                const res = await fetch("/api/text_output/toggle", { method: "POST" });
                const data = await res.json();
                updateTextOutputUI(data.text_output_enabled);
                showToast(data.text_output_enabled ? "💬 Metinli Yanıt: AÇIK (F8)" : "🔇 Metinli Yanıt: KAPALI (F8)");
            } catch (e) {
                showToast("Metin durumu değiştirilemedi!");
            }
        });
    }

    // Sesli Mesaj / Konuşma Açma / Kapatma Toggle (F6)
    const toggleVoice = document.getElementById("toggle-voice-playback");
    if (toggleVoice) {
        toggleVoice.addEventListener("change", async () => {
            try {
                const res = await fetch("/api/voice_playback/toggle", { method: "POST" });
                const data = await res.json();
                updateVoicePlaybackUI(data.voice_playback_enabled);
                showToast(data.voice_playback_enabled ? "🔊 Sesli Yanıt: AÇIK (F6)" : "🔇 Sesli Yanıt: KAPALI (F6)");
            } catch (e) {
                showToast("Sesli yanıt durumu değiştirilemedi!");
            }
        });
    }

    // Oyun İçi Mikrofon (PTT) Açma / Kapatma Toggle
    const toggleAutoMic = document.getElementById("toggle-auto-mic");
    if (toggleAutoMic) {
        toggleAutoMic.addEventListener("change", async () => {
            try {
                const res = await fetch("/api/auto_mic/toggle", { method: "POST" });
                const data = await res.json();
                updateAutoMicUI(data.auto_mic_enabled, (currentConfig && currentConfig.game_ptt_key) || "v");
                showToast(data.auto_mic_enabled ? "🎙️ Oyun İçi Otomatik Mikrofon: AÇIK" : "🔇 Oyun İçi Otomatik Mikrofon: KAPALI");
            } catch (e) {
                showToast("Mikrofon durumu değiştirilemedi!");
            }
        });
    }

    // Dil Seçimi Butonları (F7: TR / EN / RU)
    const btnLangTr = document.getElementById("btn-lang-tr");
    const btnLangEn = document.getElementById("btn-lang-en");
    const btnLangRu = document.getElementById("btn-lang-ru");
    if (btnLangTr) {
        btnLangTr.addEventListener("click", async () => {
            await setLanguage("tr");
        });
    }
    if (btnLangEn) {
        btnLangEn.addEventListener("click", async () => {
            await setLanguage("en");
        });
    }
    if (btnLangRu) {
        btnLangRu.addEventListener("click", async () => {
            await setLanguage("ru");
        });
    }

    // 1-Tık CS2 Taktik İnfo Butonları
    document.querySelectorAll("[data-cs2-info]").forEach(btn => {
        btn.addEventListener("click", async () => {
            const kind = btn.dataset.cs2Info;
            btn.classList.add("loading");
            try {
                const res = await fetch("/api/cs2/info", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ kind })
                });
                const data = await res.json();
                if (data && data.callout) {
                    showToast(`🎯 CS2 İnfo: ${data.callout}`);
                } else {
                    showToast("⏳ Çok sık info gönderildi, birkaç saniye bekleyin.");
                }
            } catch (e) {
                showToast("CS2 info gönderilemedi!");
            } finally {
                btn.classList.remove("loading");
            }
        });
    });

    // Hızlı Ses Seçici ve Hızlı Test Butonu
    const quickVoiceSelect = document.getElementById("quick-voice-select");
    if (quickVoiceSelect) {
        quickVoiceSelect.addEventListener("change", async () => {
            const selectedVoice = quickVoiceSelect.value;
            const settingVoiceEl = document.getElementById("setting-voice");
            if (settingVoiceEl) settingVoiceEl.value = selectedVoice;
            try {
                const res = await fetch("/api/config", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ tts_voice: selectedVoice })
                });
                if (res.ok) {
                    const label = quickVoiceSelect.options[quickVoiceSelect.selectedIndex]?.textContent || selectedVoice;
                    showToast(`🎙️ Seslendirici değiştirildi: ${label}`);
                }
            } catch (e) {
                showToast("Ses değiştirilemedi!");
            }
        });
    }

    const btnQuickTestVoice = document.getElementById("btn-quick-test-voice");
    if (btnQuickTestVoice) {
        btnQuickTestVoice.addEventListener("click", async () => {
            showToast("🔊 Ses sanal mikrofona ve kulaklığa gönderiliyor...");
            await fetch("/api/test_voice", { method: "POST" });
        });
    }

    // Sekmeli Eylem Paneli (AI Kısayolları / Hızlı Tepkiler / Replikler)
    document.querySelectorAll(".action-tab-btn").forEach(tabBtn => {
        tabBtn.addEventListener("click", () => {
            const targetId = tabBtn.dataset.tab;
            document.querySelectorAll(".action-tab-btn").forEach(b => b.classList.remove("active"));
            document.querySelectorAll(".action-tab-pane").forEach(p => {
                p.classList.remove("active");
                p.classList.add("hidden");
            });
            tabBtn.classList.add("active");
            const pane = document.getElementById(targetId);
            if (pane) {
                pane.classList.remove("hidden");
                pane.classList.add("active");
            }
        });
    });
}

async function setLanguage(lang) {
    try {
        const res = await fetch("/api/language/set", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ language: lang })
        });
        const data = await res.json();
        updateLanguageUI(data.language);
        if (lang === "en") showToast("🇬🇧 English mode activated!");
        else if (lang === "ru") showToast("🇷🇺 Русский режим активирован!");
        else showToast("🇹🇷 Türkçe mod aktif edildi!");
    } catch (e) {
        showToast("Dil değiştirilemedi!");
    }
}

function updateTextOutputUI(enabled) {
    const toggleText = document.getElementById("toggle-text-output");
    const pill = document.getElementById("text-output-status-pill");
    if (toggleText) toggleText.checked = !!enabled;
    if (pill) {
        pill.textContent = enabled ? "💬 YAZI (F8)" : "🔇 YAZI KAPALI";
    }
}

function updateVoicePlaybackUI(enabled) {
    const toggleVoice = document.getElementById("toggle-voice-playback");
    const pill = document.getElementById("voice-playback-status-pill");
    if (toggleVoice) toggleVoice.checked = !!enabled;
    if (pill) {
        pill.textContent = enabled ? "🔊 SES (F6)" : "🔇 SES KAPALI";
    }
}

function updateAutoMicUI(enabled, key) {
    const toggleAutoMic = document.getElementById("toggle-auto-mic");
    const pill = document.getElementById("auto-mic-status-pill");
    const pttKey = (key || (currentConfig && currentConfig.game_ptt_key) || "v").toUpperCase();
    if (toggleAutoMic) toggleAutoMic.checked = !!enabled;
    if (pill) {
        pill.textContent = enabled ? `🎙️ OTO-MIC (${pttKey})` : "🔇 MIC KAPALI";
    }
}

async function loadGames() {
    try {
        const res = await fetch("/api/games");
        const data = await res.json();
        const row = document.getElementById("game-chip-row");
        if (!row) return;
        row.innerHTML = "";
        (data.games || []).forEach((g) => {
            const btn = document.createElement("button");
            btn.type = "button";
            btn.className = "game-chip" + (data.active && data.active.id === g.id ? " active" : "");
            btn.dataset.id = g.id;
            btn.innerHTML = `${g.icon || "🎮"} ${g.name}` +
                (g.running ? ' <span class="tag run">ÇALIŞIYOR</span>' : (g.installed ? ' <span class="tag">PC</span>' : ""));
            btn.addEventListener("click", async () => {
                await fetch("/api/games/select", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ id: g.id })
                });
            });
            row.appendChild(btn);
        });
        if (data.active) updateGameChrome(data.active);
        const hint = document.getElementById("game-mode-hint");
        if (hint) hint.textContent = `Otomatik algıla (${data.installed_count || 0} oyun PC'de)`;
    } catch (e) {
        console.error("Oyun listesi yüklenemedi", e);
    }
}

function markActiveGame(id) {
    document.querySelectorAll(".game-chip").forEach((c) => {
        c.classList.toggle("active", c.dataset.id === id);
    });
}

function updateGameChrome(game) {
    const label = `${game.icon || "🎮"} ${game.name || game.id}`;
    const banner = document.getElementById("active-game-banner");
    if (banner) banner.textContent = label;
    const sbName = document.getElementById("sb-game-name");
    if (sbName) sbName.textContent = game.name || "—";
    const macName = document.getElementById("macro-game-name");
    if (macName) macName.textContent = game.name || "—";
    const cs2Card = document.getElementById("cs2-info-card");
    if (cs2Card) cs2Card.classList.toggle("hidden", !game.supports_gsi);
    const desc = document.getElementById("ap-desc");
    if (desc) {
        desc.textContent = game.supports_gsi
            ? "Tuşa basmadan dinler. CS2'de kill / death / bomba / konum yorumu aktiftir."
            : (game.companion
                ? "Kulaklık yoldaşı: oyuna mikrofon basmaz, kısa yorum yapar."
                : `${game.name} jargonuyla dinler ve cevaplar.`);
    }
    const mapVal = document.getElementById("gsi-map-val");
    if (mapVal && !game.supports_gsi) mapVal.textContent = game.name || "";
}

async function loadSoundboard() {
    const grid = document.getElementById("soundboard-grid");
    if (!grid) return;
    try {
        const res = await fetch("/api/soundboard");
        const data = await res.json();
        grid.innerHTML = "";
        const labels = data.labels || {};
        Object.keys(data.phrases || {}).forEach((key) => {
            const btn = document.createElement("button");
            btn.className = "sb-btn";
            btn.dataset.key = key;
            btn.textContent = labels[key] || key;
            grid.appendChild(btn);
        });
        bindSoundboardClicks();
    } catch (e) {
        console.error("Soundboard yüklenemedi", e);
    }
}

function bindSoundboardClicks() {
    document.querySelectorAll("#soundboard-grid .sb-btn").forEach((btn) => {
        btn.onclick = async () => {
            btn.classList.add("loading");
            try {
                const res = await fetch("/api/soundboard", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ key: btn.dataset.key })
                });
                if (res.ok) {
                    showToast(`🔊 Oyuna sesli info gönderiliyor: ${btn.textContent}`);
                }
            } finally {
                btn.classList.remove("loading");
            }
        };
    });
}

function updateProviderUI(provider) {
    const el = document.getElementById("header-provider");
    if (!el) return;
    const labels = {
        xai: "GROK / xAI",
        gemini: "GEMINI",
        offline: "ÇEVRİMDIŞI",
        auto: "OTO",
    };
    el.textContent = labels[provider] || (provider || "ÇEVRİMDIŞI").toUpperCase();
}

function updateLanguageUI(lang) {
    const btnTr = document.getElementById("btn-lang-tr");
    const btnEn = document.getElementById("btn-lang-en");
    const btnLangRu = document.getElementById("btn-lang-ru");
    [btnTr, btnEn, btnLangRu].forEach(b => {
        if (b) b.classList.remove("active");
    });
    if (lang === "en" && btnEn) btnEn.classList.add("active");
    else if (lang === "ru" && btnLangRu) btnLangRu.classList.add("active");
    else if (btnTr) btnTr.classList.add("active");
}

function updateAutoModeUI(enabled) {
    const toggleAuto = document.getElementById("toggle-auto-mode");
    const apCard = document.querySelector(".auto-pilot-card");
    const apBanner = document.getElementById("ap-status-banner");
    
    if (toggleAuto) toggleAuto.checked = !!enabled;
    if (apCard) {
        apCard.classList.toggle("is-active", !!enabled);
    }
    if (apBanner) {
        apBanner.classList.toggle("hidden", !enabled);
    }
}

function showToast(msg) {
    toast.textContent = msg;
    toast.classList.remove("hidden");
    setTimeout(() => {
        toast.classList.add("hidden");
    }, 3000);
}

function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
}

function updateGsiTelemetry(t) {
    if (!t) return;
    const locVal = document.getElementById("gsi-loc-val");
    const hVal = document.getElementById("gsi-health-val");
    const kdaVal = document.getElementById("gsi-kda-val");
    const moneyVal = document.getElementById("gsi-money-val");
    const mapVal = document.getElementById("gsi-map-val");
    const evVal = document.getElementById("gsi-event-val");

    if (locVal) {
        locVal.textContent = t.loc || "Mid / Spawn";
    }
    if (hVal && t.health !== undefined) {
        if (t.health === 0) {
            hVal.textContent = t.spectating ? `0 HP (${t.spectating})` : "0 HP (ÖLÜ)";
            hVal.style.color = "#ff4444";
        } else {
            hVal.textContent = `${t.health} HP`;
            hVal.style.color = t.health > 50 ? "#00ff88" : (t.health > 20 ? "#ffaa00" : "#ff4444");
        }
    }
    if (kdaVal && t.kills !== undefined) {
        kdaVal.textContent = `${t.kills} / ${t.deaths}`;
    }
    if (moneyVal) {
        const cash = t.money !== undefined ? `${t.money}$` : "800$";
        if (t.bomb === "planted" || t.bomb === "defusing") {
            const left = t.bomb_left != null ? ` ${t.bomb_left}sn` : "";
            moneyVal.textContent = `${cash} · 💣 ${t.bomb_loc || "KURULDU"}${left}`;
            moneyVal.style.color = "#ff4444";
        } else if (t.bomb === "defused") {
            moneyVal.textContent = `${cash} · ✅ ÇÖZÜLDÜ`;
            moneyVal.style.color = "#00ff88";
        } else {
            moneyVal.textContent = cash;
            moneyVal.style.color = "";
        }
    }
    if (mapVal) {
        const cleanMap = (t.map_label || (t.map || "").replace("de_", "")).toUpperCase();
        const teamTag = t.team ? ` (${t.team})` : "";
        const score = (t.score_us != null && t.score_them != null && !["deathmatch", "armsrace"].includes(t.mode)) ? ` ${t.score_us}-${t.score_them}` : "";
        mapVal.textContent = cleanMap ? `${cleanMap}${teamTag}${score}` : "CS2 Hazır";
    }
    const modeChip = document.getElementById("gsi-mode-chip");
    if (modeChip && t.mode_label) {
        modeChip.textContent = `Mod: ${t.mode_label}`;
        modeChip.classList.add("live");
    }
    if (t.radar_enemy !== undefined) {
        updateRadarEnemy(t.radar_enemy, !!t.radar_enemy);
    }
    if (evVal && t.event) {
        evVal.textContent = t.event;
        evVal.style.color = t.event.includes("KILL") ? "var(--accent-neon)" : (t.event === "DEATH" || t.event === "BOMB_PLANTED" ? "#ff4444" : "var(--accent-cyan)");
    }
}

// Dalaşma & İnfo şeridi: config ile senkron, değişiklik anında kaydedilir
function syncBanterStrip(cfg) {
    document.querySelectorAll("#banter-strip [data-cfg]").forEach((inp) => {
        const v = cfg[inp.dataset.cfg];
        inp.checked = v === undefined ? true : !!v;
    });
    document.querySelectorAll("#banter-strip [data-cfg-seg]").forEach((seg) => {
        const key = seg.dataset.cfgSeg;
        const val = cfg[key] || (key === "info_noise" ? "minimal" : "normal");
        seg.querySelectorAll("button").forEach((b) => {
            b.classList.toggle("on", b.dataset.v === val);
            b.setAttribute("role", "radio");
            b.setAttribute("aria-checked", b.dataset.v === val ? "true" : "false");
        });
    });
}
async function saveCfgKey(key, value) {
    try {
        await fetch("/api/config", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ [key]: value }) });
        if (typeof currentConfig === "object" && currentConfig) currentConfig[key] = value;
    } catch (e) {
        if (typeof showToast === "function") showToast("Ayar kaydedilemedi");
    }
}
function initBanterStrip() {
    document.querySelectorAll("#banter-strip [data-cfg]").forEach((inp) => {
        inp.addEventListener("change", () => saveCfgKey(inp.dataset.cfg, inp.checked));
    });
    document.querySelectorAll("#banter-strip [data-cfg-seg]").forEach((seg) => {
        seg.addEventListener("click", (e) => {
            const b = e.target.closest("button[data-v]");
            if (!b) return;
            seg.querySelectorAll("button").forEach((x) => { x.classList.toggle("on", x === b); x.setAttribute("aria-checked", x === b ? "true" : "false"); });
            saveCfgKey(seg.dataset.cfgSeg, b.dataset.v);
        });
    });
    syncBanterStrip({});
    fetch("/api/config").then((r) => r.json()).then(syncBanterStrip).catch(() => {});
}
if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", initBanterStrip);
else initBanterStrip();

function updateRadarEnemy(loc, visible) {
    const radarBadge = document.getElementById("gsi-radar");
    const radarVal = document.getElementById("gsi-radar-val");
    if (!radarBadge || !radarVal) return;
    if (visible && loc) {
        radarVal.textContent = loc;
        radarBadge.classList.add("has-enemy");
    } else {
        radarVal.textContent = "Temiz / Aranıyor";
        radarBadge.classList.remove("has-enemy");
    }
}


