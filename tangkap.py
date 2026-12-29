"""Tangkap halaman web untuk demo: screenshot viewport 1280x800 + daftar elemen DOM beserta posisinya.

Pakai (di Mac):
    pip install playwright
    playwright install chromium
    python3 tangkap.py urls.txt              # mode manual (bawaan): kamu yang menentukan kapan memotret
    python3 tangkap.py urls.txt --otomatis   # tanpa campur tangan, hanya posisi paling atas

Mode manual membuka jendela browser sungguhan. Untuk tiap URL: tutup pop-up/banner cookie kalau
perlu, scroll ke posisi yang mau dinilai, lalu kembali ke Terminal dan tekan Enter untuk memotret.
Ketik 'l' + Enter untuk lanjut ke URL berikutnya, 'q' + Enter untuk berhenti.

Hasil masuk ke folder heval-demo/ (format sama dengan dataset 75 screen):
    heval-demo/screens.csv     kartu konteks (judul dan deskripsi terisi otomatis, mohon dicek)
    heval-demo/images/*.png    screenshot 1280x800
    heval-demo/dom/*.json      elemen yang terlihat beserta kotak koordinatnya (untuk penandaan)
"""
import argparse
import csv
import json
import os
import re
import sys
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "heval-demo")
VIEW = {"width": 1280, "height": 800}
FIELDS = ["id", "image_url", "title", "page_description", "user_goal", "target_users",
          "capture_settings", "batch", "url", "kelompok"]

# Ambil elemen yang terlihat di viewport: elemen interaktif/semantik + elemen yang punya teks langsung.
EXTRACT_JS = r"""
() => {
  const W = window.innerWidth, H = window.innerHeight;
  const SEL = 'a,button,input,select,textarea,img,svg,video,iframe,label,nav,header,footer,form,' +
              'h1,h2,h3,h4,h5,h6,[role],[aria-label],[title],[placeholder]';
  const seen = new Set(), out = [];
  const clean = s => (s || '').replace(/\s+/g, ' ').trim().slice(0, 160);
  const uniqId = el => el.id && document.querySelectorAll('#' + CSS.escape(el.id)).length === 1;
  const cssPath = el => {           // selector untuk menemukan elemen yang sama di halaman live
    if (uniqId(el)) return '#' + CSS.escape(el.id);
    const parts = []; let n = el;
    while (n && n.nodeType === 1 && n !== document.body && parts.length < 30) {
      if (uniqId(n)) { parts.unshift('#' + CSS.escape(n.id)); return parts.join(' > '); }
      let s = n.tagName.toLowerCase();
      const p = n.parentElement;
      if (p) {
        const sib = Array.from(p.children).filter(c => c.tagName === n.tagName);
        if (sib.length > 1) s += `:nth-of-type(${sib.indexOf(n) + 1})`;
      }
      parts.unshift(s); n = p;
    }
    return 'body > ' + parts.join(' > ');
  };
  const directText = el => clean(Array.from(el.childNodes).filter(n => n.nodeType === 3)
                                      .map(n => n.textContent).join(' '));
  const visible = (el, r) => {
    if (r.width < 4 || r.height < 4) return false;
    if (r.bottom <= 0 || r.right <= 0 || r.top >= H || r.left >= W) return false;
    const st = getComputedStyle(el);
    return st.visibility !== 'hidden' && st.display !== 'none' && parseFloat(st.opacity || '1') > 0.05;
  };
  const add = el => {
    if (seen.has(el) || out.length >= 800) return;
    const r = el.getBoundingClientRect();
    if (!visible(el, r)) return;
    seen.add(el);
    const tag = el.tagName.toLowerCase();
    const isSemantic = el.matches(SEL);
    const text = isSemantic ? clean(el.innerText || '') : directText(el);
    const x = Math.max(0, r.left), y = Math.max(0, r.top);
    out.push({
      tag, text,
      role: el.getAttribute('role') || '',
      type: el.getAttribute('type') || '',
      aria: clean(el.getAttribute('aria-label')), alt: clean(el.getAttribute('alt')),
      title: clean(el.getAttribute('title')), placeholder: clean(el.getAttribute('placeholder')),
      name: clean(el.getAttribute('name')),
      href: (el.getAttribute('href') || '').slice(0, 120),
      x: Math.round(x), y: Math.round(y),
      w: Math.round(Math.min(r.right, W) - x), h: Math.round(Math.min(r.bottom, H) - y),
      area_full: Math.round(r.width * r.height),
      selector: cssPath(el),
      px: Math.round(r.left + window.scrollX), py: Math.round(r.top + window.scrollY),
      pw: Math.round(r.width), ph: Math.round(r.height),
    });
  };
  document.querySelectorAll(SEL).forEach(add);
  document.querySelectorAll('body *').forEach(el => { if (directText(el).length >= 2) add(el); });
  return {
    title: document.title || '',
    description: (document.querySelector('meta[name="description"]') || {}).content || '',
    lang: document.documentElement.lang || '',
    scrollY: Math.round(window.scrollY),
    elements: out,
  };
}
"""


def site_name(url):
    host = urlparse(url).netloc.replace("www.", "")
    return host.split(":")[0]


def read_urls(path):
    """Satu baris per situs: URL | tujuan pengguna | target pengguna (dua kolom terakhir opsional)."""
    rows = []
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#"):
            parts = [p.strip() for p in line.split("|")] + ["", ""]
            rows.append({"url": parts[0], "goal": parts[1], "target": parts[2]})
    return rows


def load_existing():
    path = os.path.join(OUT, "screens.csv")
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def save_rows(rows):
    with open(os.path.join(OUT, "screens.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def capture(page, item, rows, n_site, n_shot):
    url = item["url"]
    sid = f"d{n_site:02d}_{n_shot}"
    info = page.evaluate(EXTRACT_JS)
    page.screenshot(path=os.path.join(OUT, "images", f"{sid}.png"))  # viewport saja, 1280x800
    with open(os.path.join(OUT, "dom", f"{sid}.json"), "w", encoding="utf-8") as fh:
        json.dump({"id": sid, "url": url, "viewport": VIEW, **info}, fh, ensure_ascii=False, indent=1)
    site = site_name(url)
    lang = info["lang"] or "tidak diketahui"
    posisi = ("area tampilan layar (viewport) tanpa scroll" if info["scrollY"] == 0
              else "area tampilan layar (viewport) setelah halaman di-scroll ke bawah")
    rows[:] = [r for r in rows if r["id"] != sid]
    rows.append({
        "id": sid, "image_url": f"images/{sid}.png",
        "title": f"{site}: {info['title']}"[:140],
        "page_description": info["description"] or f"Halaman {site}.",
        "user_goal": item["goal"], "target_users": item["target"],
        "capture_settings": f"Desktop, {posisi}. Bahasa antarmuka {lang}, belum login.",
        "batch": "demo", "url": url, "kelompok": "demo",
    })
    save_rows(rows)
    print(f"  tersimpan {sid}: {len(info['elements'])} elemen, scrollY={info['scrollY']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("urls")
    ap.add_argument("--otomatis", action="store_true", help="tanpa jeda manual, hanya posisi teratas")
    ap.add_argument("--mulai", type=int, default=1, help="nomor situs pertama (bawaan 1 -> d01)")
    ap.add_argument("--chrome", action="store_true",
                    help="pakai Google Chrome yang terpasang (bukan Chromium bawaan Playwright)")
    a = ap.parse_args()
    os.makedirs(os.path.join(OUT, "images"), exist_ok=True)
    os.makedirs(os.path.join(OUT, "dom"), exist_ok=True)
    rows = load_existing()
    urls = read_urls(a.urls)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=a.otomatis, channel="chrome" if a.chrome else None)
        ctx = browser.new_context(viewport=VIEW, device_scale_factor=1, locale="id-ID")
        page = ctx.new_page()
        for k, item in enumerate(urls, start=a.mulai):
            url = item["url"]
            print(f"\n[{k}] {url}")
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(4000)
            except Exception as e:
                print(f"  gagal membuka: {e}")
                continue
            if a.otomatis:
                capture(page, item, rows, k, 1)
                continue
            shot = 1
            while True:
                cmd = input("  Enter = potret | l = URL berikutnya | q = berhenti > ").strip().lower()
                if cmd == "q":
                    browser.close(); print("Selesai."); return
                if cmd == "l":
                    break
                capture(page, item, rows, k, shot)
                shot += 1
        browser.close()
    print(f"\nSelesai. {len(rows)} screen di {os.path.join(OUT, 'screens.csv')}.")
    print("Cek kolom title, page_description, user_goal, dan target_users di screens.csv sebelum diunggah ke Kaggle.")


if __name__ == "__main__":
    main()
