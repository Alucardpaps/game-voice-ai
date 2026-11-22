// GameVoice AI — Eylem Çarkı (2 sayfa: TAKTİK / DALAŞ)
(function () {
    // dimIn: bu modlarda anlamsız olan dilimler soluk gösterilir (yine de tıklanabilir)
    const NO_BOMB = ["deathmatch", "armsrace"];
    const NO_ECO = ["deathmatch", "armsrace", "casual", "retakes"];
    const PAGES = [
        {
            id: "tactic", title: "TAKTİK", hint: "Takıma info",
            items: [
                { kind: "enemy",  label: "DÜŞMAN",   sub: "Radardaki konum", desc: "Radarda doğrulanmış düşmanları ve bölgelerini takıma yazar", c: "#ff4d6d", icon: "i-enemy" },
                { kind: "rotate", label: "ROTASYON", sub: "Yardıma gelin",   desc: "Bulunduğun bölgeye destek çağırır", c: "#38bdf8", icon: "i-rotate", dimIn: NO_BOMB },
                { kind: "clear",  label: "TEMİZ",    sub: "Burası boş",      desc: "Bölgenin temiz olduğunu bildirir", c: "#34d399", icon: "i-clear", dimIn: NO_BOMB },
                { kind: "bomb",   label: "BOMBA",    sub: "C4 nerede",       desc: "Bombanın site / konum bilgisini verir", c: "#facc15", icon: "i-bomb", dimIn: NO_BOMB },
                { kind: "rush",   label: "RUSH",     sub: "Durmadan gir",    desc: "Takımı hızlı girişe çağırır", c: "#fb923c", icon: "i-rush", dimIn: NO_BOMB },
                { kind: "eco",    label: "ECO",      sub: "Para sakla",      desc: "Paranla birlikte eco / save çağrısı", c: "#c084fc", icon: "i-eco", dimIn: NO_ECO },
                { kind: "hold",   label: "PUSU",     sub: "Peekleme",        desc: "Açıyı tut, sabırla bekle çağrısı", c: "#2dd4bf", icon: "i-hold", dimIn: NO_BOMB },
                { kind: "reply",  label: "AI CEVAP", sub: "Sohbete yanıt",   desc: "Son sohbet mesajına anında AI yanıtı", c: "#22d3ee", icon: "i-reply", macro: "reply" },
            ],
        },
        {
            id: "banter", title: "DALAŞ", hint: "Rakibe laf",
            items: [
                { kind: "roast",   label: "ROAST",    sub: "All chat laf",     desc: "Rakibe genel sohbette kısa laf sokar", c: "#ff4d6d", icon: "i-fire", macro: "roast" },
                { kind: "killer",  label: "İNTİKAM",  sub: "Seni vurana",      desc: "Seni son vuran rakibe adıyla, skorla laf sokar", c: "#f43f5e", icon: "i-skull", banter: "killer" },
                { kind: "score",   label: "SKOR",     sub: "Tabloyu göster",   desc: "Skor, K/D ve haritaya göre hava atar", c: "#facc15", icon: "i-trophy", banter: "score" },
                { kind: "grok",    label: "AĞIR",     sub: "Ağır roast",       desc: "Daha sert bir laf (sertlik ayarına göre)", c: "#fb923c", icon: "i-bolt", macro: "grok" },
                { kind: "excuse",  label: "BAHANE",   sub: "Takıma sesli",     desc: "Ölümün için komik bahane, takıma sesli", c: "#a78bfa", icon: "i-shrug", macro: "excuse" },
                { kind: "hype",    label: "HYPE",     sub: "Takımı coştur",    desc: "Takımı gazlayan kısa sesli cümle", c: "#34d399", icon: "i-mega", macro: "hype" },
                { kind: "gg",      label: "GG",       sub: "Centilmen",        desc: "gg wp — maç sonu ya da güzel el", c: "#38bdf8", icon: "i-hand", banter: "gg" },
                { kind: "reply",   label: "AI CEVAP", sub: "Sohbete yanıt",    desc: "Son sohbet mesajına anında AI yanıtı", c: "#22d3ee", icon: "i-reply", macro: "reply" },
            ],
        },
    ];

    const NS = "http://www.w3.org/2000/svg";
    const C = 280, R_OUT = 258, R_IN = 112, GAP = 1.6; // derece
    const svgSectors = document.getElementById("sectors");
    const wheel = document.getElementById("wheel");
    const hub = document.getElementById("hub");
    const hubTitle = document.getElementById("hub-title");
    const hubDesc = document.getElementById("hub-desc");
    const hubKey = document.getElementById("hub-key");
    const hubRadar = document.getElementById("hub-radar");
    const hubRadarText = document.getElementById("hub-radar-text");
    const hubStatus = document.getElementById("hub-status");
    const pageBtns = [...document.querySelectorAll(".page-pill")];

    let pageIdx = 0;
    try { pageIdx = Math.max(0, Math.min(PAGES.length - 1, parseInt(localStorage.getItem("wheel-page") || "0", 10) || 0)); } catch (e) {}
    let activeIdx = -1;
    let busy = false;
    let sectorEls = [];
    const live = { mode: "", map: "", us: null, them: null, bomb: "", bombLoc: "", bombLeft: null, bombAt: 0 };

    const defaultDesc = () => `Yöne çek + tıkla · 1–8<br><b>TAB</b> / tekerlek: sayfa`;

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
    const el = (tag, attrs, parent) => {
        const n = document.createElementNS(NS, tag);
        for (const k in attrs) n.setAttribute(k, attrs[k]);
        if (parent) parent.appendChild(n);
        return n;
    };

    const items = () => PAGES[pageIdx].items;

    function render() {
        svgSectors.textContent = "";
        items().forEach((it, i) => {
            const mid = i * 45, a0 = mid - 22.5 + GAP / 2, a1 = mid + 22.5 - GAP / 2;
            const g = el("g", { class: "sector", "data-idx": i }, svgSectors);
            g.style.setProperty("--c", it.c);
            el("path", { class: "shape", d: arcPath(a0, a1, R_IN, R_OUT) }, g);
            el("path", { class: "edge", d: edgePath(a0 + 3, a1 - 3, R_OUT - 5) }, g);
            const [cx, cy] = pt(mid, (R_IN + R_OUT) / 2 + 4);
            el("use", { href: `#${it.icon}`, class: "icon", x: cx - 13, y: cy - 38, width: 26, height: 26 }, g);
            el("text", { class: "label", x: cx, y: cy + 6 }, g).textContent = it.label;
            el("text", { class: "sub", x: cx, y: cy + 21, "data-sub": i }, g).textContent = it.sub;
            const [nx, ny] = pt(mid, R_IN + 14);
            el("text", { class: "num", x: nx, y: ny + 4 }, g).textContent = String(i + 1);
            g.addEventListener("click", (e) => { e.stopPropagation(); fire(i); });
        });
        sectorEls = [...svgSectors.querySelectorAll(".sector")];
        pageBtns.forEach((b, k) => b.classList.toggle("on", k === pageIdx));
        wheel.dataset.page = PAGES[pageIdx].id;
        activeIdx = -2;
        setActive(-1);
        applyLive();
    }

    function setPage(i) {
        const n = ((i % PAGES.length) + PAGES.length) % PAGES.length;
        if (n === pageIdx) return;
        pageIdx = n;
        try { localStorage.setItem("wheel-page", String(n)); } catch (e) {}
        wheel.classList.remove("flip"); void wheel.offsetWidth; wheel.classList.add("flip");
        render();
    }
    pageBtns.forEach((b, k) => b.addEventListener("mousedown", (e) => { e.stopPropagation(); e.preventDefault(); setPage(k); }));

    function setActive(i) {
        if (i === activeIdx) return;
        activeIdx = i;
        sectorEls.forEach((g, k) => g.classList.toggle("active", k === i));
        if (i < 0) {
            hubTitle.textContent = PAGES[pageIdx].title;
            hubDesc.innerHTML = defaultDesc();
            hubKey.textContent = "";
            hub.style.removeProperty("--hub-c");
        } else {
            const it = items()[i];
            hubTitle.textContent = it.label;
            hubDesc.textContent = it.desc;
            hubKey.textContent = `TUŞ ${i + 1}`;
            hub.style.setProperty("--hub-c", it.c);
        }
    }

    // Yön ile seçim: merkezden uzaklık > iç yarıçapın %70'i ise açıya göre dilim
    function pickFromPoint(clientX, clientY) {
        const r = wheel.getBoundingClientRect();
        const scale = r.width / 560;
        const dx = clientX - (r.left + r.width / 2), dy = clientY - (r.top + r.height / 2);
        const dist = Math.hypot(dx, dy) / scale;
        if (dist < R_IN * 0.7) return -1;
        let deg = Math.atan2(dx, -dy) * 180 / Math.PI;
        if (deg < 0) deg += 360;
        return Math.round(deg / 45) % 8;
    }

    window.addEventListener("mousemove", (e) => setActive(pickFromPoint(e.clientX, e.clientY)));
    window.addEventListener("mousedown", (e) => {
        if (e.button !== 0) return;
        if (hub.contains(e.target)) return;
        const i = pickFromPoint(e.clientX, e.clientY);
        if (i >= 0) { e.preventDefault(); fire(i); }
    });
    window.addEventListener("wheel", (e) => { e.preventDefault(); setPage(pageIdx + (e.deltaY > 0 ? 1 : -1)); }, { passive: false });

    function closeWheel() {
        setActive(-1);
        try { window.parent.postMessage({ type: "close-wheel" }, "*"); } catch (e) {}
        fetch("/api/wheel/hide", { method: "POST" }).catch(() => {});
    }

    async function fire(i) {
        if (busy || i < 0) return;
        busy = true;
        const it = items()[i];
        setActive(i);
        sectorEls[i].classList.add("fired");
        try {
            if (it.macro) {
                await fetch("/api/macro", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ action: it.macro, category: it.macro }),
                });
            } else if (it.banter) {
                await fetch(`/api/banter?kind=${encodeURIComponent(it.banter)}`, { method: "POST" });
            } else {
                await fetch(`/api/trigger-info?kind=${encodeURIComponent(it.kind)}&source=action_wheel`, { method: "POST" });
            }
        } catch (e) {
            console.error("Eylem çarkı hatası:", e);
        } finally {
            setTimeout(() => {
                if (sectorEls[i]) sectorEls[i].classList.remove("fired");
                busy = false;
                closeWheel();
            }, 110);
        }
    }

    hub.addEventListener("click", (e) => { e.stopPropagation(); closeWheel(); });
    window.addEventListener("contextmenu", (e) => { e.preventDefault(); closeWheel(); });
    window.addEventListener("keydown", (e) => {
        if (e.key === "Escape") { closeWheel(); return; }
        if (e.key === "Tab" || e.key === "q" || e.key === "Q") { e.preventDefault(); setPage(pageIdx + (e.shiftKey ? -1 : 1)); return; }
        const k = e.code && e.code.startsWith("Numpad") ? e.code.slice(6) : e.key;
        const n = parseInt(k, 10);
        if (n >= 1 && n <= 8) { e.preventDefault(); fire(n - 1); }
    });
    // Pencere tekrar açıldığında seçim sıfırlansın
    document.addEventListener("visibilitychange", () => { if (!document.hidden) setActive(-1); });

    // ---- Canlı durum (mod, skor, bomba sayacı) ----
    function bombLeftNow() {
        if (live.bombLeft == null || !(live.bomb === "planted" || live.bomb === "defusing")) return null;
        return Math.max(0, Math.round(live.bombLeft - (Date.now() - live.bombAt) / 1000));
    }
    function applyLive() {
        const parts = [];
        if (live.map) parts.push(live.map);
        if (live.modeLabel) parts.push(live.modeLabel);
        if (live.us != null && live.them != null && !NO_BOMB.includes(live.mode)) parts.push(`${live.us}–${live.them}`);
        hubStatus.textContent = parts.join(" · ") || "Oyun bekleniyor";
        const left = bombLeftNow();
        hubStatus.classList.toggle("bomb", left != null);
        if (left != null) hubStatus.textContent = `💣 ${live.bombLoc || "C4"} · ${left} sn`;

        items().forEach((it, i) => {
            const g = sectorEls[i];
            if (!g) return;
            g.classList.toggle("dim", !!(it.dimIn && live.mode && it.dimIn.includes(live.mode)));
            const sub = g.querySelector("[data-sub]");
            if (!sub) return;
            if (it.kind === "bomb" && left != null) sub.textContent = `${live.bombLoc || "Kuruldu"} · ${left} sn`;
            else sub.textContent = it.sub;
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
        if (t.mode) live.mode = t.mode;
        if (t.mode_label) live.modeLabel = t.mode_label;
        if (t.map_label || t.map) live.map = t.map_label || String(t.map).replace(/^de_/, "");
        if (t.score_us !== undefined) { live.us = t.score_us; live.them = t.score_them; }
        live.bomb = t.bomb || "";
        live.bombLoc = t.bomb_loc || "";
        if (t.bomb_left !== undefined && t.bomb_left !== null) { live.bombLeft = t.bomb_left; live.bombAt = Date.now(); }
        else live.bombLeft = null;
        if (t.radar_enemy !== undefined) setRadar(t.radar_enemy, !!t.radar_enemy);
        applyLive();
    }
    function connect() {
        if (!location.host || location.port === "8765") return; // statik önizleme
        let ws;
        try { ws = new WebSocket(`${location.protocol === "https:" ? "wss:" : "ws:"}//${location.host}/ws`); }
        catch (e) { return; }
        ws.onmessage = (ev) => {
            try {
                const m = JSON.parse(ev.data);
                if (m.type === "radar_enemy_spotted") setRadar(m.loc, m.visible);
                else if (m.type === "gsi_update" && m.telemetry) onTelemetry(m.telemetry);
            } catch (e) {}
        };
        ws.onclose = () => setTimeout(connect, 2000);
    }

    render();
    connect();

    // Önizleme: ?demo=1 -> radar + bomba sayacı, ?demo=dm -> deathmatch soluk dilimler
    if (/demo=1/.test(location.search)) {
        setRadar("2 düşman - B Site x2", true);
        onTelemetry({ mode: "competitive", mode_label: "Rekabetçi", map_label: "Mirage", score_us: 7, score_them: 5, bomb: "planted", bomb_loc: "B Site", bomb_left: 23 });
    } else if (/demo=dm/.test(location.search)) {
        onTelemetry({ mode: "deathmatch", mode_label: "Deathmatch", map_label: "Dust 2" });
    }
})();
