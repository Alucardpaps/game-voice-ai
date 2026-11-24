// GameVoice AI — Eylem Çarkı (tek sayfa, 8 dilim)
// Eylemler sunucudan gelir (/api/wheel/items -> action_wheel_bridge.WHEEL_ITEMS).
// Oyunda: Alt+Z ile açılır, fareyle yön + tık ya da 1–8. Panelde: iframe içinde (?embed=1).
(function () {
    "use strict";
    const EMBED = /embed=1/.test(location.search) || window.parent !== window;
    const PREVIEW = !location.host || location.port === "8765"; // statik önizleme

    // Sunucuya ulaşılamazsa (statik önizleme) kullanılan kopya
    let ITEMS = [
        { kind: "enemy", label: "DÜŞMAN", sub: "Radardaki yer", desc: "Radarda görünen düşmanı takıma yazar", c: "#ff4d6d", icon: "i-enemy" },
        { kind: "clear", label: "TEMİZ", sub: "Burası boş", desc: "Bulunduğun yerin temiz olduğunu yazar", c: "#34d399", icon: "i-clear" },
        { kind: "rotate", label: "ROTATE", sub: "Yardıma gelin", desc: "Takımı yardıma çağırır", c: "#38bdf8", icon: "i-rotate" },
        { kind: "bomb", label: "BOMBA", sub: "C4 nerede", desc: "Bomba konumu (biliniyorsa) ve süresi", c: "#facc15", icon: "i-bomb" },
        { kind: "reply", label: "CEVAP", sub: "Son söze", desc: "Son duyulan söze anında komik cevap", c: "#22d3ee", icon: "i-reply" },
        { kind: "roast", label: "LAF SOK", sub: "Rakibe", desc: "Rakibe all chat'te kısa laf sokar", c: "#fb923c", icon: "i-fire" },
        { kind: "excuse", label: "BAHANE", sub: "Öldüm ama…", desc: "Ölümün için komik bahane", c: "#a78bfa", icon: "i-shrug" },
        { kind: "hype", label: "GAZ VER", sub: "Takımı coştur", desc: "Takımı gazlayan kısa cümle", c: "#4ade80", icon: "i-mega" },
    ];

    const NS = "http://www.w3.org/2000/svg";
    const C = 280, R_OUT = 258, R_IN = 112, GAP = 1.6;
    const svgSectors = document.getElementById("sectors");
    const wheel = document.getElementById("wheel");
    const hub = document.getElementById("hub");
    const hubTitle = document.getElementById("hub-title");
    const hubDesc = document.getElementById("hub-desc");
    const hubKey = document.getElementById("hub-key");
    const hubRadar = document.getElementById("hub-radar");
    const hubRadarText = document.getElementById("hub-radar-text");
    const hubStatus = document.getElementById("hub-status");

    let activeIdx = -1;
    let busy = false;
    let sectorEls = [];
    const live = { map: "", modeLabel: "", us: null, them: null, mode: "", bomb: "", bombLoc: "", bombLeft: null, bombAt: 0 };
    const step = () => 360 / ITEMS.length;

    const pt = (deg, r) => {
        const a = (deg - 90) * Math.PI / 180;
        return [C + r * Math.cos(a), C + r * Math.sin(a)];
    };
    function arcPath(a0, a1, r0, r1) {
        const [x0, y0] = pt(a0, r1), [x1, y1] = pt(a1, r1);
        const [x2, y2] = pt(a1, r0), [x3, y3] = pt(a0, r0);
        const large = a1 - a0 > 180 ? 1 : 0;
        return `M${x0} ${y0} A${r1} ${r1} 0 ${large} 1 ${x1} ${y1} L${x2} ${y2} A${r0} ${r0} 0 ${large} 0 ${x3} ${y3}Z`;
    }
    function edgePath(a0, a1, r) {
        const [x0, y0] = pt(a0, r), [x1, y1] = pt(a1, r);
        return `M${x0} ${y0} A${r} ${r} 0 0 1 ${x1} ${y1}`;
    }
    const mk = (tag, attrs, parent) => {
        const n = document.createElementNS(NS, tag);
        for (const k in attrs) n.setAttribute(k, attrs[k]);
        if (parent) parent.appendChild(n);
        return n;
    };

    function render() {
        svgSectors.textContent = "";
        const s = step();
        ITEMS.forEach((it, i) => {
            const mid = i * s, a0 = mid - s / 2 + GAP / 2, a1 = mid + s / 2 - GAP / 2;
            const g = mk("g", { class: "sector", "data-idx": i }, svgSectors);
            g.style.setProperty("--c", it.c);
            mk("path", { class: "shape", d: arcPath(a0, a1, R_IN, R_OUT) }, g);
            mk("path", { class: "edge", d: edgePath(a0 + 3, a1 - 3, R_OUT - 5) }, g);
            const [cx, cy] = pt(mid, (R_IN + R_OUT) / 2 + 4);
            mk("use", { href: `#${it.icon}`, class: "icon", x: cx - 13, y: cy - 38, width: 26, height: 26 }, g);
            mk("text", { class: "label", x: cx, y: cy + 6 }, g).textContent = it.label;
            mk("text", { class: "sub", x: cx, y: cy + 21, "data-sub": i }, g).textContent = it.sub;
            const [nx, ny] = pt(mid, R_IN + 14);
            mk("text", { class: "num", x: nx, y: ny + 4 }, g).textContent = String(i + 1);
        });
        sectorEls = [...svgSectors.querySelectorAll(".sector")];
        activeIdx = -2;
        setActive(-1);
        applyLive();
    }

    function setActive(i) {
        if (i === activeIdx) return;
        activeIdx = i;
        sectorEls.forEach((g, k) => g.classList.toggle("active", k === i));
        if (i < 0) {
            hubTitle.textContent = "EYLEM ÇARKI";
            hubDesc.innerHTML = "Yöne çek + tıkla<br>ya da <b>1–8</b>";
            hubKey.textContent = "";
            hub.style.removeProperty("--hub-c");
        } else {
            const it = ITEMS[i];
            hubTitle.textContent = it.label;
            hubDesc.textContent = it.desc;
            hubKey.textContent = `TUŞ ${i + 1}`;
            hub.style.setProperty("--hub-c", it.c);
        }
    }

    // Yön ile seçim: merkezden yeterince uzak ve çarkın içindeyse açıya göre dilim
    function pickFromPoint(x, y) {
        const r = wheel.getBoundingClientRect();
        const scale = r.width / 560;
        const dx = x - (r.left + r.width / 2), dy = y - (r.top + r.height / 2);
        const dist = Math.hypot(dx, dy) / scale;
        if (dist < R_IN * 0.7) return -1;
        let deg = Math.atan2(dx, -dy) * 180 / Math.PI;
        if (deg < 0) deg += 360;
        return Math.round(deg / step()) % ITEMS.length;
    }

    // pointerdown tek yerden: hem fare hem dokunmatik; dilim üzerindeki click ayrıca dinlenmez
    window.addEventListener("pointermove", (e) => setActive(pickFromPoint(e.clientX, e.clientY)));
    window.addEventListener("pointerdown", (e) => {
        if (e.button !== 0) return;
        if (hub.contains(e.target)) { closeWheel(); return; }
        const i = pickFromPoint(e.clientX, e.clientY);
        if (i >= 0) { e.preventDefault(); fire(i); }
    });

    function closeWheel() {
        setActive(-1);
        if (EMBED) {
            try { window.parent.postMessage({ type: "close-wheel" }, "*"); } catch (e) {}
        } else {
            fetch("/api/wheel/hide", { method: "POST" }).catch(() => {});
        }
    }

    async function fire(i) {
        if (busy || i < 0 || i >= ITEMS.length) return;
        busy = true;
        const it = ITEMS[i];
        setActive(i);
        sectorEls[i]?.classList.add("fired");
        // Masaüstünde pencere hemen kapanır (oyuna dönülür); istek arkada sürer
        if (!EMBED) closeWheel();
        let text = "";
        try {
            if (!PREVIEW) {
                const r = await fetch("/api/wheel/fire", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ kind: it.kind }),
                });
                text = (await r.json()).text || "";
            }
        } catch (e) {
            console.error("Eylem çarkı hatası:", e);
        } finally {
            sectorEls[i]?.classList.remove("fired");
            busy = false;
            if (EMBED) {
                try { window.parent.postMessage({ type: "wheel-fired", kind: it.kind, text: text || `${it.label}: gönderilecek veri yok` }, "*"); } catch (e) {}
                closeWheel();
            }
        }
    }

    window.addEventListener("contextmenu", (e) => { e.preventDefault(); closeWheel(); });
    window.addEventListener("keydown", (e) => {
        if (e.key === "Escape") { closeWheel(); return; }
        const k = e.code && e.code.startsWith("Numpad") ? e.code.slice(6) : e.key;
        const n = parseInt(k, 10);
        if (n >= 1 && n <= ITEMS.length) { e.preventDefault(); fire(n - 1); }
    });
    document.addEventListener("visibilitychange", () => { if (!document.hidden) setActive(-1); });

    // ---- Canlı durum ----
    function bombLeftNow() {
        if (live.bombLeft == null || !(live.bomb === "planted" || live.bomb === "defusing")) return null;
        return Math.max(0, Math.round(live.bombLeft - (Date.now() - live.bombAt) / 1000));
    }
    function applyLive() {
        const parts = [];
        if (live.map) parts.push(live.map);
        if (live.modeLabel) parts.push(live.modeLabel);
        if (live.us != null && live.them != null && !["deathmatch", "armsrace"].includes(live.mode)) parts.push(`${live.us}–${live.them}`);
        const left = bombLeftNow();
        hubStatus.textContent = left != null ? `💣 ${live.bombLoc || "C4"} · ${left} sn` : (parts.join(" · ") || "Oyun bekleniyor");
        hubStatus.classList.toggle("bomb", left != null);
        ITEMS.forEach((it, i) => {
            const g = sectorEls[i];
            if (!g) return;
            const sub = g.querySelector("[data-sub]");
            if (sub) sub.textContent = it.kind === "bomb" && left != null ? `${live.bombLoc || "Kuruldu"} · ${left} sn` : it.sub;
            g.classList.toggle("urgent", it.kind === "bomb" && left != null && left <= 10);
        });
    }
    setInterval(() => { if (bombLeftNow() != null) applyLive(); }, 500);

    function setRadar(loc, visible) {
        const hot = !!(visible && loc);
        hubRadar.classList.toggle("hot", hot);
        hubRadarText.textContent = hot ? `Radar: ${loc}` : "Radar temiz";
    }
    function onTelemetry(t) {
        if (!t) return;
        if (t.mode) live.mode = t.mode;
        if (t.mode_label) live.modeLabel = t.mode_label;
        if (t.map_label || t.map) live.map = t.map_label || String(t.map).replace(/^de_/, "");
        if (t.score_us !== undefined) { live.us = t.score_us; live.them = t.score_them; }
        live.bomb = t.bomb || "";
        live.bombLoc = t.bomb_loc || "";
        if (t.bomb_left != null) { live.bombLeft = t.bomb_left; live.bombAt = Date.now(); } else live.bombLeft = null;
        if (t.radar_enemy !== undefined) setRadar(t.radar_enemy, !!t.radar_enemy);
        applyLive();
    }
    function connect() {
        if (PREVIEW) return;
        let ws;
        try { ws = new WebSocket(`${location.protocol === "https:" ? "wss:" : "ws:"}//${location.host}/ws`); }
        catch (e) { return; }
        ws.onmessage = (ev) => {
            try {
                const m = JSON.parse(ev.data);
                if (m.type === "init" && m.telemetry) onTelemetry(m.telemetry);
                else if (m.type === "radar_enemy_spotted") setRadar(m.loc, m.visible);
                else if (m.type === "gsi_update") onTelemetry(m.telemetry);
            } catch (e) {}
        };
        ws.onclose = () => setTimeout(connect, 2000);
    }

    if (EMBED) document.body.classList.add("embed");
    render();
    connect();
    if (!PREVIEW) {
        fetch("/api/wheel/items").then((r) => r.json()).then((d) => {
            if (d && Array.isArray(d.items) && d.items.length) { ITEMS = d.items; render(); }
        }).catch(() => {});
    }
    if (/demo=1/.test(location.search)) {
        setRadar("2 düşman - B Site x2", true);
        onTelemetry({ mode: "competitive", mode_label: "Rekabetçi", map_label: "Mirage", score_us: 7, score_them: 5, bomb: "planted", bomb_loc: "B Site", bomb_left: 23 });
    }
})();
