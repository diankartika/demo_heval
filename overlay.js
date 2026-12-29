// Disuntikkan oleh periksa.py ke halaman yang dibuka. Memutar ulang hasil 18 konfigurasi (diproses
// sebelumnya) secara bertahap: suara, peluang agregator, dan kotak elemen muncul satu per satu.
(() => {
  const D = window.HEVAL_DEMO, SPEED = window.HEVAL_SPEED || 1200;
  if (!D || window.__hevalStarted) return;
  window.__hevalStarted = true; window.__hevalDone = false;
  const M = D.meta, CFG = M.konfigurasi, ML = M.model_label, TAU = M.ambang, TAUS = String(TAU).replace(".", ",");
  const screens = D.screens;
  const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const pct = p => (p * 100).toFixed(0) + "%";
  const label = c => { const [m, v, s] = c.split("|"); return `${ML[m]} · ${v} · ${s === "cot" ? "CoT" : s.toUpperCase()}`; };
  let cur = 0, k = 0, sel = null, done = false;

  // ------------------------------------------------------------ agregator parsial (konfigurasi yang sudah "selesai")
  const revealed = () => new Set(CFG.slice(0, k));
  function prob(h, rev) {
    let z = M.intersep;
    M.kolom.forEach((col, i) => {
      if (col.startsWith("is_")) z += M.koefisien[i] * (col === `is_${h.h}` ? 1 : 0);
      else { const c = col.slice(6); if (rev.has(c) && h.suara_konfigurasi[c]) z += M.koefisien[i]; }
    });
    return 1 / (1 + Math.exp(-z));
  }
  function state(s) {
    const rev = revealed();
    return s.heuristik.map(h => {
      const votes = CFG.filter(c => rev.has(c) && h.suara_konfigurasi[c]).length;
      const lok = h.lokasi.map(l => ({ ...l, temuan: l.temuan.filter(t => rev.has(t.konfigurasi)) })).filter(l => l.temuan.length);
      const p = prob(h, rev);
      return { ...h, p, votes, pos: p >= TAU, lok };
    });
  }

  // ------------------------------------------------------------ DOM terisolasi
  const host = document.createElement("div");
  host.style.cssText = "position:fixed;inset:0;pointer-events:none;z-index:2147483647;";
  document.documentElement.appendChild(host);
  const root = host.attachShadow({ mode: "open" });
  root.innerHTML = `<style>
    * { box-sizing: border-box; font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
    .layer { position: fixed; inset: 0; }
    .bx { position: fixed; border: 2.5px solid #c2410c; background: rgba(194,65,12,.07); border-radius: 4px;
          animation: pop .45s ease-out; }
    @keyframes pop { from { opacity: 0; transform: scale(1.25); } to { opacity: 1; transform: scale(1); } }
    .bx.dim { border-color: #7c8596; border-style: dashed; background: rgba(124,133,150,.05); }
    .bx span { position: absolute; left: -2px; top: -21px; background: #c2410c; color: #fff; font: 600 12px/19px system-ui;
               padding: 0 6px; border-radius: 4px; white-space: nowrap; }
    .bx.dim span { background: #7c8596; }
    .scan { position: fixed; left: 0; right: 0; height: 70px; top: -70px;
            background: linear-gradient(180deg, rgba(194,65,12,0), rgba(194,65,12,.16), rgba(194,65,12,0)); }
    .scan.go { animation: scan var(--dur) linear; }
    @keyframes scan { from { top: -70px; } to { top: 100vh; } }
    .panel { position: fixed; top: 14px; right: 14px; width: 380px; max-height: calc(100vh - 28px); overflow: auto;
             background: #fff; color: #1d2433; border: 1px solid #e2e5ea; border-radius: 12px; pointer-events: auto;
             box-shadow: 0 12px 40px rgba(20,25,35,.2); font-size: 13px; line-height: 1.45; }
    .hd { padding: 12px 14px 10px; border-bottom: 1px solid #eef0f3; }
    .hd b { font-size: 14px; } .sub { color: #5d6677; font-size: 12px; }
    .replay { display: inline-block; margin-top: 6px; background: #fff1ea; color: #c2410c; border-radius: 999px; padding: 1px 8px; font-size: 11.5px; font-weight: 600; }
    .prog { margin-top: 8px; height: 6px; background: #eef0f3; border-radius: 3px; overflow: hidden; }
    .prog i { display: block; height: 100%; background: #c2410c; transition: width .3s; }
    .now { margin-top: 5px; font-size: 12px; color: #1d2433; min-height: 18px; }
    .list { padding: 6px 8px 8px; }
    .h { display: grid; grid-template-columns: 46px 1fr 70px 40px; gap: 6px; align-items: center; padding: 4px 6px; border-radius: 8px; cursor: pointer; }
    .h:hover { background: #f6f7f9; } .h.on { background: #fff1ea; }
    .c { font-weight: 700; } .c i { display: inline-block; width: 7px; height: 7px; border-radius: 50%; background: #9aa3b2; margin-right: 5px; vertical-align: 1px; transition: background .3s; }
    .h.pos .c i { background: #c2410c; } .h:not(.pos) .n { color: #5d6677; } .n { font-size: 12px; }
    .bar { position: relative; height: 7px; background: #d8dce3; border-radius: 4px; }
    .bar i { position: absolute; left: 0; top: 0; bottom: 0; background: #9aa3b2; border-radius: 4px; transition: width .4s, background .3s; }
    .h.pos .bar i { background: #c2410c; }
    .bar b { position: absolute; top: -3px; bottom: -3px; width: 2px; background: #1d2433; }
    .v { text-align: right; color: #5d6677; font-size: 11px; line-height: 1.2; }
    .det { border-top: 1px solid #eef0f3; padding: 9px 14px 12px; font-size: 12.5px; }
    .det h4 { margin: 0 0 4px; font-size: 13.5px; }
    .f { margin-top: 6px; padding-top: 6px; border-top: 1px dashed #e2e5ea; }
    .chip { display: inline-block; font-size: 11px; border: 1px solid #e2e5ea; border-radius: 999px; padding: 0 6px; margin-right: 3px; color: #5d6677; }
    .f p { margin: 2px 0; } .l { color: #5d6677; }
    .pill { margin-top: 8px; border: 1px solid #e2e5ea; background: #fff; border-radius: 999px; padding: 2px 9px; cursor: pointer; font-size: 12px; }
    .pill.on { background: #1d2433; color: #fff; border-color: #1d2433; }
  </style>
  <div class="layer" id="layer"></div><div class="scan" id="scan"></div><div class="panel" id="panel"></div>`;
  const $ = id => root.getElementById(id);

  // ------------------------------------------------------------ elemen di halaman live
  const cache = new Map();
  function findEl(l) {
    const key = l.selector + "|" + l.teks_elemen;
    if (cache.has(key)) { const c = cache.get(key); if (!c || c.isConnected) return c; }
    let el = null;
    try { el = l.selector ? document.querySelector(l.selector) : null; } catch (e) { el = null; }
    const want = (l.teks_elemen || "").trim().slice(0, 24).toLowerCase();
    const txt = e => ((e.innerText || "") + " " + (e.getAttribute("aria-label") || "") + " " + (e.getAttribute("alt") || "") + " " + (e.getAttribute("placeholder") || "")).toLowerCase();
    if (el && want && !txt(el).includes(want)) el = null;
    if (!el && want && l.tag) el = Array.from(document.querySelectorAll(l.tag)).find(e => txt(e).includes(want)) || null;
    cache.set(key, el);
    return el;
  }
  function rectOf(l) {
    const el = findEl(l);
    if (el) { const r = el.getBoundingClientRect(); if (r.width > 0 && r.height > 0) return r; }
    const b = l.page_box;
    return b ? { left: b.x - scrollX, top: b.y - scrollY, width: b.w, height: b.h } : null;
  }

  // ------------------------------------------------------------ gambar ulang
  let drawn = new Map();
  function draw() {
    const st = state(screens[cur]), layer = $("layer"), want = new Map();
    for (const h of st) {
      if (sel ? h.h !== sel : !h.pos) continue;
      h.lok.filter(l => l.box).forEach((l, i) => want.set(`${h.h}|${l.selector}|${l.box.x},${l.box.y}`, { h, l, i }));
    }
    for (const [key, d] of drawn) if (!want.has(key)) { d.remove(); drawn.delete(key); }
    for (const [key, { h, l, i }] of want) {
      let d = drawn.get(key);
      if (!d) { d = document.createElement("div"); layer.appendChild(d); drawn.set(key, d); }
      d.className = "bx" + (h.pos ? "" : " dim");
      d.innerHTML = `<span>${sel ? i + 1 : h.h}</span>`;
      d._l = l;
    }
    position();
  }
  function position() {
    for (const d of drawn.values()) {
      const r = rectOf(d._l);
      if (!r) { d.style.display = "none"; continue; }
      Object.assign(d.style, { display: "", left: r.left + "px", top: r.top + "px", width: r.width + "px", height: r.height + "px" });
    }
  }
  let tick = false;
  const onMove = () => { if (!tick) { tick = true; requestAnimationFrame(() => { position(); tick = false; }); } };
  addEventListener("scroll", onMove, { passive: true }); addEventListener("resize", onMove);

  function panel(now) {
    const s = screens[cur], st = state(s);
    const pos = st.filter(h => h.pos).map(h => h.h);
    let det = "";
    if (sel) {
      const h = st.find(x => x.h === sel);
      det = `<div class="det"><h4>${h.h} · ${esc(h.nama)}</h4><div class="sub">Peluang ${pct(h.p)} · ${h.votes}/${k} konfigurasi melaporkan</div>` +
        h.lok.map((l, i) => `<div class="f"><b>${l.box ? i + 1 + ". " + esc(l.elemen_dom) : "Tingkat halaman"}</b> · ${l.temuan.length} temuan
          <p><span class="chip">${esc(label(l.temuan[0].konfigurasi))}</span></p>
          <p><span class="l">Alasan:</span> ${esc(l.temuan[0].alasan)}</p>${l.temuan[0].saran ? `<p><span class="l">Saran:</span> ${esc(l.temuan[0].saran)}</p>` : ""}</div>`).join("") + "</div>";
    } else if (done) {
      det = `<div class="det">Selesai. Agregator menandai <b>${pos.length ? pos.join(", ") : "tidak ada heuristik"}</b> (ambang ${TAUS}). Klik heuristik untuk melihat temuannya.</div>`;
    }
    const totalSteps = CFG.length * screens.length, stepNow = cur * CFG.length + k;
    $("panel").innerHTML = `<div class="hd"><b>Evaluasi heuristik Nielsen</b>
      <div class="sub">Qwen3-VL · Gemma 3 · Phi-4-multimodal → agregator regresi logistik</div>
      <span class="replay">Memutar ulang hasil yang diproses sebelumnya (${esc(M.dibuat)})</span>
      <div class="prog"><i style="width:${(100 * stepNow / totalSteps).toFixed(1)}%"></i></div>
      <div class="now">${now || ""}</div>
      ${done && screens.length > 1 ? `<div>${screens.map((x, i) => `<button class="pill ${i === cur ? "on" : ""}" data-i="${i}">${x.scrollY ? "Setelah scroll" : "Bagian atas"}</button>`).join(" ")}</div>` : ""}</div>
      <div class="list">${st.map(h => `<div class="h ${h.pos ? "pos" : ""} ${sel === h.h ? "on" : ""}" data-h="${h.h}" title="${esc(h.nama)}">
        <div class="c"><i></i>${h.h}</div><div class="n">${esc(h.nama)}</div>
        <div class="bar"><i style="width:${pct(h.p)}"></i><b style="left:${pct(TAU)}"></b></div>
        <div class="v">${pct(h.p)}<br>${h.votes}/${Math.max(k, 1)}</div></div>`).join("")}</div>${det}`;
    $("panel").querySelectorAll(".pill").forEach(b => b.onclick = () => {
      cur = +b.dataset.i; sel = null; scrollTo({ top: screens[cur].scrollY, behavior: "smooth" }); panel("Selesai"); draw();
    });
    $("panel").querySelectorAll(".h").forEach(r => r.onclick = () => {
      if (!done) return;
      sel = sel === r.dataset.h ? null : r.dataset.h; panel(); draw();
      const h = state(screens[cur]).find(x => x.h === sel), l = h && h.lok.find(x => x.box);
      if (l) { const el = findEl(l); el ? el.scrollIntoView({ behavior: "smooth", block: "center" }) : scrollTo({ top: l.page_box.y - 200, behavior: "smooth" }); }
    });
  }

  // ------------------------------------------------------------ jalannya replay
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  async function run() {
    for (cur = 0; cur < screens.length; cur++) {
      k = 0; sel = null;
      scrollTo({ top: screens[cur].scrollY, behavior: "smooth" });
      panel(screens.length > 1 ? `Posisi ${cur + 1} dari ${screens.length}: membaca tampilan dan elemen halaman…` : "Membaca tampilan dan elemen halaman…");
      draw();
      const scan = $("scan"); scan.style.setProperty("--dur", "1.6s"); scan.classList.remove("go"); void scan.offsetWidth; scan.classList.add("go");
      await sleep(1800);
      for (k = 1; k <= CFG.length; k++) {
        panel(`✓ ${label(CFG[k - 1])}`);
        draw();
        await sleep(SPEED);
      }
      if (cur < screens.length - 1) await sleep(1500);
    }
    cur = screens.length - 1; k = CFG.length; done = true;
    panel("Selesai · menyusun laporan PDF…"); draw();
    window.__hevalDone = true;
  }
  window.__hevalReportReady = () => panel("Selesai · laporan PDF dibuka di tab baru");
  run();
})();
