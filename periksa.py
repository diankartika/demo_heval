"""Demo seminar: buka URL di browser, putar ulang hasil evaluasi secara bertahap di halaman live,
lalu susun laporan PDF dan buka di tab baru.

    python3 periksa.py https://github.com/
    python3 periksa.py https://github.com/ --cepat        # jeda antarkonfigurasi lebih singkat
    python3 periksa.py --daftar                           # URL yang sudah diproses

Hanya URL yang sudah diproses (tangkap.py -> Kaggle -> proses_demo.py) yang bisa diperiksa.
Hasil model TIDAK dijalankan ulang di sini: yang diputar adalah hasil 18 konfigurasi dari Kaggle.
"""
import argparse
import base64
import html
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
PAYLOAD = os.path.join(HERE, "hasil_demo.json")
REPORT_DIR = os.path.join(HERE, "laporan")
HEADLESS = os.environ.get("HEVAL_HEADLESS") == "1"   # hanya untuk pengujian otomatis


def norm(u):
    p = urlparse(u if "://" in u else "https://" + u)
    return p.netloc.lower().removeprefix("www.") + p.path.rstrip("/")


def load():
    if not os.path.exists(PAYLOAD):
        sys.exit("hasil_demo.json belum ada. Jalankan dulu: python3 proses_demo.py")
    return json.load(open(PAYLOAD, encoding="utf-8"))


# ------------------------------------------------------------------ laporan
def esc(s):
    return html.escape(str(s if s is not None else ""))


def pct(p):
    return f"{p * 100:.0f}%"


def report_html(D, screens, url):
    M = D["meta"]
    ML = M["model_label"]
    tau = str(M["ambang"]).replace(".", ",")
    parts = []
    for s in screens:
        img = base64.b64encode(open(os.path.join(HERE, "web", s["gambar"]), "rb").read()).decode()
        pos = [h for h in s["heuristik"] if h["positif"]]
        boxes = ""
        for h in pos:
            for l in h["lokasi"]:
                if l["box"]:
                    b = l["box"]
                    boxes += (f'<rect x="{b["x"]}" y="{b["y"]}" width="{b["w"]}" height="{b["h"]}" class="b"/>'
                              f'<rect x="{b["x"]}" y="{max(0, b["y"] - 24)}" width="{14 + 11 * len(h["h"])}" height="22" class="t"/>'
                              f'<text x="{b["x"] + 6}" y="{max(0, b["y"] - 24) + 16}">{h["h"]}</text>')
        rows = ""
        for h in s["heuristik"]:
            pm = " · ".join(f"{ML[m]}: {n}/6" for m, n in h["suara_per_model"].items())
            rows += (f'<tr class="{"pos" if h["positif"] else ""}"><td><b>{h["h"]}</b></td><td>{esc(h["nama"])}</td>'
                     f'<td class="num">{pct(h["peluang"])}</td><td class="num">{h["suara"]}/18</td>'
                     f'<td class="small">{pm}</td><td>{"Ya" if h["positif"] else "Tidak"}</td></tr>')
        finds = ""
        for h in pos:
            items = ""
            for l in h["lokasi"]:
                t = l["temuan"][0]
                sev = [x["severity"] for x in l["temuan"] if isinstance(x["severity"], (int, float))]
                sev_txt = f"{min(sev)}–{max(sev)}" if sev and min(sev) != max(sev) else (str(sev[0]) if sev else "–")
                where = esc(l["elemen_dom"]) if l["box"] else "Tingkat halaman (tidak terpetakan ke elemen)"
                items += (f'<li><b>{where}</b> <span class="small">· {len(l["temuan"])} konfigurasi · severity {sev_txt}</span>'
                          f'<br><span class="lbl">Contoh temuan ({esc(ML[t["konfigurasi"].split("|")[0]])}):</span> {esc(t["alasan"])}'
                          + (f'<br><span class="lbl">Saran:</span> {esc(t["saran"])}' if t["saran"] else "") + "</li>")
            finds += f'<h4>{h["h"]} · {esc(h["nama"])} <span class="small">(peluang {pct(h["peluang"])}, {h["suara"]}/18 konfigurasi)</span></h4><ul>{items}</ul>'
        posisi = "Bagian atas halaman" if not s.get("scrollY") else f"Setelah di-scroll {s['scrollY']} px"
        parts.append(f"""
        <section>
          <h2>{posisi}</h2>
          <p class="small">{esc(s["pengambilan"])}</p>
          <div class="shot"><img src="data:image/png;base64,{img}"><svg viewBox="0 0 1280 800" preserveAspectRatio="none">{boxes}</svg></div>
          <h3>Ringkasan per heuristik</h3>
          <table><tr><th>Kode</th><th>Heuristik</th><th>Peluang</th><th>Suara</th><th>Suara per model</th><th>Keputusan</th></tr>{rows}</table>
          <h3>Temuan pada heuristik yang ditandai agregator</h3>
          {finds or '<p>Tidak ada heuristik yang melewati ambang.</p>'}
          {f'<p class="small">Keluaran gagal urai: {len(s["gagal_urai"])} konfigurasi.</p>' if s["gagal_urai"] else ""}
        </section>""")
    hp = M["hiperparameter"]
    return f"""<!DOCTYPE html><html lang="id"><head><meta charset="utf-8"><title>Laporan evaluasi heuristik · {esc(url)}</title>
<style>
  @page {{ size: A4; margin: 16mm 14mm; }}
  body {{ font: 10.5pt/1.45 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: #1d2433; }}
  h1 {{ font-size: 17pt; margin: 0 0 4px; }} h2 {{ font-size: 13pt; margin: 18px 0 2px; border-bottom: 1px solid #e2e5ea; padding-bottom: 3px; }}
  h3 {{ font-size: 11pt; margin: 12px 0 6px; }} h4 {{ font-size: 10.5pt; margin: 10px 0 4px; }}
  .meta {{ color: #5d6677; font-size: 9.5pt; }} .small {{ color: #5d6677; font-size: 9pt; font-weight: normal; }}
  .note {{ background: #fff1ea; border-left: 3px solid #c2410c; padding: 6px 10px; font-size: 9.5pt; margin: 10px 0; }}
  .shot {{ position: relative; border: 1px solid #e2e5ea; }} .shot img {{ display: block; width: 100%; }}
  .shot svg {{ position: absolute; inset: 0; width: 100%; height: 100%; }}
  .b {{ fill: rgba(194,65,12,.08); stroke: #c2410c; stroke-width: 3; }} .t {{ fill: #c2410c; }}
  svg text {{ fill: #fff; font: 700 15px system-ui, sans-serif; }}
  table {{ border-collapse: collapse; width: 100%; font-size: 9.5pt; }}
  th, td {{ border-bottom: 1px solid #e2e5ea; padding: 4px 6px; text-align: left; vertical-align: top; }}
  th {{ color: #5d6677; font-weight: 600; }} td.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  tr.pos td {{ background: #fff6f1; }} tr.pos td:last-child {{ color: #c2410c; font-weight: 700; }}
  ul {{ margin: 0 0 6px; padding-left: 18px; }} li {{ margin-bottom: 5px; }} .lbl {{ color: #5d6677; }}
  section {{ break-before: page; }} section:first-of-type {{ break-before: auto; }}
</style></head><body>
<h1>Laporan Evaluasi Heuristik Nielsen</h1>
<div class="meta">{esc(url)} · laporan disusun {datetime.now().strftime("%d-%m-%Y %H:%M")} · hasil diproses {esc(M["dibuat"])}</div>
<div class="note">Evaluasi dilakukan oleh tiga MLLM open-weight (Qwen3-VL-4B, Gemma 3 4B, Phi-4-multimodal) dengan dua varian prompt
dan tiga strategi (18 konfigurasi). Keputusannya digabung oleh agregator regresi logistik ({esc(hp["fitur"])}, C = {hp["C"]},
ambang {tau}; dilatih pada {esc(M["label_agregator"])}). Kotak lokasi elemen dihasilkan oleh prototipe pencocokan deskripsi elemen
dengan DOM dan akurasinya belum dievaluasi. Laporan ini membantu pemeriksaan awal, bukan pengganti evaluasi oleh ahli.</div>
{''.join(parts)}
</body></html>"""


def make_report(p, D, screens, url):
    os.makedirs(REPORT_DIR, exist_ok=True)
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", norm(url)).strip("_") + "_" + datetime.now().strftime("%Y%m%d_%H%M")
    html_path = os.path.join(REPORT_DIR, name + ".html")
    pdf_path = os.path.join(REPORT_DIR, name + ".pdf")
    open(html_path, "w", encoding="utf-8").write(report_html(D, screens, url))
    try:                                   # PDF dicetak oleh browser headless
        b = p.chromium.launch()
    except Exception:
        b = p.chromium.launch(channel="chrome")
    pg = b.new_page()
    pg.goto("file://" + html_path)
    pg.wait_for_timeout(300)
    pg.pdf(path=pdf_path, format="A4", print_background=True)
    b.close()
    return pdf_path


# ------------------------------------------------------------------ utama
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url", nargs="?")
    ap.add_argument("--cepat", action="store_true", help="jeda 0,5 detik per konfigurasi (bawaan 1,2 detik)")
    ap.add_argument("--daftar", action="store_true", help="tampilkan URL yang sudah diproses")
    ap.add_argument("--chromium", action="store_true", help="pakai Chromium bawaan Playwright, bukan Google Chrome")
    a = ap.parse_args()
    D = load()
    urls = sorted({s["url"] for s in D["screens"]})
    if a.daftar or not a.url:
        print("URL yang sudah diproses:\n  " + "\n  ".join(urls))
        return
    screens = [s for s in D["screens"] if norm(s["url"]) == norm(a.url)]
    if not screens:
        sys.exit(f"{a.url} belum diproses. Demo ini hanya memutar ulang hasil yang sudah dijalankan di Kaggle.\n"
                 "URL yang tersedia:\n  " + "\n  ".join(urls))
    screens.sort(key=lambda s: s.get("scrollY", 0))
    sub = {"meta": D["meta"], "screens": screens}
    overlay = open(os.path.join(HERE, "overlay.js"), encoding="utf-8").read()

    print(f"Membuka {screens[0]['url']} ({len(screens)} posisi tangkapan)…")
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=HEADLESS, channel=None if a.chromium else "chrome")
        except Exception:
            browser = p.chromium.launch(headless=HEADLESS)
        ctx = browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1, locale="id-ID")
        page = ctx.new_page()
        page.goto(screens[0]["url"], wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(2500)
        page.evaluate("d => { window.HEVAL_DEMO = d.data; window.HEVAL_SPEED = d.speed; }",
                      {"data": sub, "speed": 500 if a.cepat else 1200})
        page.add_script_tag(content=overlay)
        print("Memutar ulang hasil 18 konfigurasi…")
        page.wait_for_function("window.__hevalDone === true", timeout=0)
        if HEADLESS:
            page.screenshot(path=os.path.join(REPORT_DIR if os.path.isdir(REPORT_DIR) else HERE, "_uji_selesai.png"))
        pdf = make_report(p, D, screens, screens[0]["url"])
        page.evaluate("() => window.__hevalReportReady && window.__hevalReportReady()")
        tab = ctx.new_page()
        try:
            tab.goto("file://" + pdf)
        except Exception:                     # browser tanpa penampil PDF: buka versi HTML + Preview
            tab.goto("file://" + pdf[:-4] + ".html")
            if sys.platform == "darwin":
                subprocess.run(["open", pdf])
        print(f"Laporan: {pdf}")
        if not HEADLESS:
            input("Tekan Enter untuk menutup browser… ")
        browser.close()


if __name__ == "__main__":
    main()
