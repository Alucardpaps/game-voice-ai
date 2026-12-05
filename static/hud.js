// GameVoice AI — mini HUD
const $ = (id) => document.getElementById(id);
const STATE_LABEL = { idle: "HAZIR", listening: "DİNLİYOR", thinking: "DÜŞÜNÜYOR", speaking: "KONUŞUYOR" };

function setBodyMode(state, locked) {
    if (state) {
        for (const s of ["listening", "thinking", "speaking", "idle"]) {
            document.body.classList.toggle(s, s === state);
        }
    }
    if (locked !== undefined && locked !== null) {
        document.body.classList.toggle("locked", !!locked);
        document.body.classList.toggle("interactive", !locked);
    }
}

function setState(state) {
    $("hud-state").textContent = STATE_LABEL[state] || "HAZIR";
    setBodyMode(state);
}

function setGame(g) {
    if (!g) return;
    $("hud-game").textContent = g.name || g.id || "—";
}

let lineTimer = null;
function setLine(text) {
    if (!text) return;
    const el = $("hud-line");
    el.textContent = text;
    el.title = text;
    el.classList.remove("flash");
    void el.offsetWidth;
    el.classList.add("flash");
    clearTimeout(lineTimer);
}

function setVol(level) {
    const lvl = Math.max(0, Math.min(1, level || 0));
    document.querySelectorAll("#hud-eq i").forEach((b, i) => {
        const h = 2 + lvl * 10 * (0.55 + ((i * 37) % 5) * 0.11);
        b.style.height = `${Math.min(12, h)}px`;
    });
}

function setRadar(loc, visible) {
    const hot = !!(visible && loc);
    document.body.classList.toggle("radar-hot", hot);
    $("hud-radar-text").textContent = hot ? `RADAR · ${loc}` : "Radar temiz";
}

const bombLive = { state: "", loc: "", left: null, at: 0 };
function updateBombChip() {
    const bomb = $("chip-bomb");
    if (!bomb) return;
    if (bombLive.state === "planted" || bombLive.state === "defusing") {
        let secs = null;
        if (bombLive.left != null) {
            secs = Math.max(0, Math.round(bombLive.left - (Date.now() - bombLive.at) / 1000));
        }
        const prefix = bombLive.state === "defusing" ? "ÇÖZ" : "C4";
        const locPart = bombLive.loc ? ` ${bombLive.loc}` : "";
        const timePart = secs != null ? ` · ${secs}s` : "";
        bomb.textContent = `${prefix}${locPart}${timePart}`.trim();
        bomb.classList.toggle("urgent", secs != null && secs <= 10);
        bomb.classList.remove("hidden");
    } else {
        bomb.classList.remove("urgent");
        bomb.classList.add("hidden");
    }
}
setInterval(() => {
    if (bombLive.state === "planted" || bombLive.state === "defusing") updateBombChip();
}, 500);

function setTelemetry(t) {
    if (!t) return;
    if (t.map) {
        const m = String(t.map).replace(/^de_|^cs_|^ar_/, "").toUpperCase();
        const side = t.team ? ` · ${String(t.team).toUpperCase()}` : "";
        const score = (t.score_us != null && t.score_them != null && !["deathmatch", "armsrace"].includes(t.mode))
            ? ` ${t.score_us}-${t.score_them}` : "";
        $("hud-game").textContent = `${m}${side}${score}`;
    }
    const loc = $("chip-loc");
    if (t.loc && t.loc !== "—") { loc.textContent = t.loc; loc.classList.remove("hidden"); }
    else loc.classList.add("hidden");

    const moneyEl = $("chip-money");
    if (moneyEl) {
        if (t.phase === "freezetime" && t.money !== undefined && t.map) {
            moneyEl.textContent = `${t.money}$`;
            moneyEl.classList.remove("hidden");
        } else if (t.kills !== undefined && t.deaths !== undefined && t.map) {
            moneyEl.textContent = `${t.kills}/${t.deaths}`;
            moneyEl.classList.remove("hidden");
        } else {
            moneyEl.classList.add("hidden");
        }
    }

    const hp = $("chip-hp");
    if (t.health !== undefined && t.health !== null && t.map) {
        const v = Number(t.health) || 0;
        hp.textContent = v > 0 ? `${v} HP` : "ÖLÜ";
        hp.classList.toggle("mid", v > 0 && v <= 50 && v > 25);
        hp.classList.toggle("low", v <= 25);
        hp.classList.remove("hidden");
    }
    bombLive.state = t.bomb || "";
    bombLive.loc = t.bomb_loc || "";
    if (t.bomb_left != null) {
        bombLive.left = Number(t.bomb_left);
        bombLive.at = Date.now();
    } else {
        bombLive.left = null;
    }
    updateBombChip();
    if (t.radar_enemy !== undefined) setRadar(t.radar_enemy, !!t.radar_enemy);
}

function handle(msg) {
    switch (msg.type) {
        case "init":
            setState(msg.state);
            if (msg.game) setGame(msg.game);
            if (msg.telemetry) setTelemetry(msg.telemetry);
            if (msg.history && msg.history.length) {
                const last = msg.history[msg.history.length - 1];
                setLine(last.bot || last.user || "");
            }
            setBodyMode(msg.state, msg.hud_click_through !== false);
            break;
        case "state":
            setState(msg.state);
            if (msg.state === "idle") setVol(0);
            break;
        case "volume": setVol(msg.level); break;
        case "chat": if (msg.data) setLine(msg.data.bot || msg.data.user || ""); break;
        case "typed_chat": if (msg.text) setLine(`💬 ${msg.text}`); break;
        case "gsi_update": setTelemetry(msg.telemetry); break;
        case "radar_enemy_spotted": setRadar(msg.loc, msg.visible); break;
        case "info_skipped": setLine(`ℹ ${msg.reason || "İnfo atlandı"}`); break;
        case "coach": if (msg.text) setLine(`🎯 ${msg.text}`); break;
        case "game_changed": if (msg.game) { setGame(msg.game); setLine(`${msg.game.name} modu`); } break;
        case "hud_click_through": setBodyMode(null, msg.enabled); break;
    }
}

let ws = null;
function connect() {
    if (location.port === "8765") return; // statik önizleme
    const proto = location.protocol === "https:" ? "wss:" : "ws:";
    ws = new WebSocket(`${proto}//${location.host}/ws`);
    ws.onmessage = (ev) => { try { handle(JSON.parse(ev.data)); } catch (e) {} };
    ws.onclose = () => setTimeout(connect, 1500);
}

document.querySelectorAll("#hud-macros button[data-action]").forEach((btn) => {
    btn.addEventListener("click", async (e) => {
        e.stopPropagation();
        try {
            await fetch("/api/ai_macro/trigger", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ action: btn.dataset.action }),
            });
        } catch (err) {}
    });
});
document.querySelectorAll("#hud-macros button[data-cs2-info]").forEach((btn) => {
    btn.addEventListener("click", async (e) => {
        e.stopPropagation();
        try {
            await fetch("/api/cs2/info", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ kind: btn.dataset.cs2Info }),
            });
        } catch (err) {}
    });
});

connect();
fetch("/api/games").then((r) => r.json()).then((d) => { if (d && d.active) setGame(d.active); }).catch(() => {});

// Önizleme: ?demo=1 (dolu) / ?demo=2 (kilit açık)
if (/demo=/.test(location.search)) {
    setState("speaking");
    setTelemetry({ map: "de_mirage", team: "CT", loc: "Jungle", health: 42, bomb: "planted", bomb_loc: "A" });
    setRadar("2 düşman: Palace x2", true);
    setLine("💬 2 düşman: Palace x2 - kokuları buraya geliyor");
    setVol(0.7);
    if (/demo=2/.test(location.search)) setBodyMode(null, false);
}
