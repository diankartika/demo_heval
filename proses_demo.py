"""Gabungkan keluaran 3 model (Kaggle) untuk screen demo: agregator + penandaan lokasi -> web/data.js

    python3 proses_demo.py                       # pakai folder bawaan di bawah
    python3 proses_demo.py --hasil hasil_demo --data heval-demo --model model_agregator.json

hasil_demo/  : isi ketiga hasil_<model>.zip dari Kaggle (berkas *.jsonl), boleh dalam subfolder
heval-demo/  : screens.csv, images/, dom/ dari tangkap.py
Hanya butuh Python standar (tanpa numpy/scikit-learn).

Penandaan lokasi adalah prototipe: deskripsi elemen dari keluaran model dicocokkan ke elemen DOM
(teks dalam tanda kutip, kata yang sama, jenis elemen, dan posisi). Akurasinya belum dievaluasi.
"""
import argparse
import csv
import glob
import json
import math
import os
import re
import shutil
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
HEURISTICS = [f"H{i}" for i in range(1, 11)]
H_NAMES = {
    "H1": "Visibility of system status", "H2": "Match between system and the real world",
    "H3": "User control and freedom", "H4": "Consistency and standards", "H5": "Error prevention",
    "H6": "Recognition rather than recall", "H7": "Flexibility and efficiency of use",
    "H8": "Aesthetic and minimalist design",
    "H9": "Help users recognize, diagnose, and recover from errors", "H10": "Help and documentation",
}
MODEL_LABEL = {"qwen3vl4b": "Qwen3-VL", "gemma3_4b": "Gemma 3", "phi4mm": "Phi-4-mm"}

STOP = set("""a an the of on in at to for and or with without by from into onto over under is are be
this that these those it its as which while where when there their user users page screen interface
element elements section area visible displayed shown show shows lack lacks missing not no only very
more less than can may might should could would there's has have having within top-level main""".split())
TAG_WORDS = {
    "a": ["link", "links"], "button": ["button", "buttons", "btn", "cta"],
    "input": ["input", "field", "box", "bar", "form", "textbox"], "select": ["dropdown", "select", "menu"],
    "textarea": ["field", "textarea", "text"], "img": ["image", "logo", "banner", "icon", "picture", "photo"],
    "svg": ["icon", "icons", "logo"], "nav": ["navigation", "menu", "nav", "navbar", "menus"],
    "header": ["header", "top", "bar"], "footer": ["footer", "bottom"], "form": ["form"],
    "h1": ["heading", "title", "headline", "hero"], "h2": ["heading", "title", "section"],
    "h3": ["heading", "title"], "label": ["label"], "video": ["video"], "iframe": ["embed", "frame"],
}


# Padanan istilah antarmuka Indonesia -> Inggris (model menulis deskripsi dalam bahasa Inggris).
ID_EN = {
    "keranjang": "cart basket", "cari": "search", "pencarian": "search", "masuk": "login sign",
    "daftar": "register signup sign", "bantuan": "help support", "beranda": "home", "kategori": "category categories",
    "akun": "account profile", "profil": "profile account", "notifikasi": "notification notifications",
    "keluar": "logout exit", "beli": "buy purchase", "selanjutnya": "next", "berikutnya": "next",
    "kembali": "back", "tutup": "close", "unduh": "download", "berita": "news", "kontak": "contact",
    "tentang": "about", "layanan": "services service", "promo": "promotion promo", "diskon": "discount sale",
    "pesan": "message order", "bahasa": "language", "lihat": "view see", "semua": "all", "kirim": "submit send",
    "simpan": "save", "hapus": "delete remove", "ubah": "edit change", "jadwal": "schedule", "harga": "price",
    "produk": "product products", "toko": "store shop", "pengaturan": "settings", "beli sekarang": "buy",
}


def words(s):
    return [w for w in re.findall(r"[a-z0-9\u00C0-\u024F]+", (s or "").lower()) if len(w) >= 3 and w not in STOP]


def quoted(s):
    return [q.strip() for q in re.findall(r"[\"'“‘](.{2,80}?)[\"'”’]", s or "") if len(q.strip()) >= 2]


def element_score(desc, e, view):
    """Skor kecocokan deskripsi elemen (dari model) dengan satu elemen DOM."""
    fields = [e.get(k, "") for k in ("text", "aria", "alt", "placeholder", "title", "name")]
    blob = " ".join(f for f in fields if f).lower()
    score = 0.0
    for q in quoted(desc):
        ql = q.lower()
        if any(ql == f.lower() for f in fields if f):
            score += 3.0
        elif len(ql) >= 3 and ql in blob:
            score += 2.0 if len(blob) <= 3 * len(ql) + 30 else 1.0
    base = set(words(blob))
    ew = base | set(TAG_WORDS.get(e["tag"], []))
    ew |= {t for w in base for t in ID_EN.get(w, "").split()}
    if e["tag"] == "input" and e.get("type") == "search":
        ew |= {"search"}
    if e["tag"] in ("button", "a", "svg", "img") and not re.search(r"[A-Za-z0-9]", e.get("text") or ""):
        ew |= {"icon", "icons"}                       # tombol/tautan ikon tanpa teks
    if e.get("role"):
        ew |= set(words(e["role"]))
    dw = set(words(desc))
    if dw and ew:
        score += len(dw & ew) / math.sqrt(len(base) + 1)
    d = (desc or "").lower()
    W, H = view["width"], view["height"]
    if re.search(r"\b(top|header|upper)\b", d) and e["y"] < 0.2 * H:
        score += 0.3
    if re.search(r"\b(bottom|footer|lower)\b", d) and e["y"] + e["h"] > 0.8 * H:
        score += 0.3
    if re.search(r"\bleft\b", d) and e["x"] < 0.3 * W:
        score += 0.2
    if re.search(r"\bright\b", d) and e["x"] + e["w"] > 0.7 * W:
        score += 0.2
    if e["w"] * e["h"] > 0.4 * W * H:      # elemen raksasa (body/main) jarang yang dimaksud
        score -= 0.8
    return score


def el_label(e):
    for k in ("text", "aria", "alt", "placeholder", "title", "name"):
        v = e.get(k) or ""
        if re.search(r"[A-Za-z0-9]", v):
            return f"{v[:70]}" + (f" ({e['tag']})" if k == "text" else f" ({e['tag']}, {k})")
    return f"<{e['tag']}>"


def locate(desc, dom, extra=""):
    """Cari elemen terbaik untuk deskripsi elemen dari model. Teks alasan (extra) hanya dipakai
    sebagai tambahan kata, tanpa kutipannya, supaya elemen lain yang disebut di alasan tidak terpilih."""
    extra = re.sub(r"[\"'“”‘’].*?[\"'“”‘’]", " ", extra or "")
    best, best_s = None, 0.0
    for e in dom["elements"]:
        s = element_score(desc, e, dom["viewport"]) + 0.3 * element_score(extra, e, dom["viewport"]) * bool(extra)
        if s > best_s + 1e-9 or (abs(s - best_s) < 1e-9 and best and e["w"] * e["h"] < best["w"] * best["h"]):
            best, best_s = e, s
    return (best, round(best_s, 2)) if best and best_s >= 1.0 else (None, round(best_s, 2))


def load_outputs(folder, ids):
    """{(screen, config): [violations]} dan daftar konfigurasi; gagal urai dicatat terpisah."""
    out, configs, failed = {}, set(), set()
    for path in sorted(glob.glob(os.path.join(folder, "**", "*.jsonl"), recursive=True)):
        for line in open(path, encoding="utf-8"):
            if not line.strip():
                continue
            r = json.loads(line)
            if r["screen_id"] not in ids:
                continue
            cfg = f"{r['model']}|{r['variant']}|{r['strategy']}"
            configs.add(cfg)
            ok = bool(r.get("parse_ok")) and not r.get("error")
            if not ok:
                failed.add((r["screen_id"], cfg))
            out[(r["screen_id"], cfg)] = (r.get("violations") or []) if ok else []
    return out, configs, failed


def predict(model, feats, h):
    z = model["intersep"]
    for col, w in zip(model["kolom"], model["koefisien"]):
        if col.startswith("is_"):
            z += w * (1.0 if col == f"is_{h}" else 0.0)
        else:
            z += w * feats.get(col, 0.0)
    return 1 / (1 + math.exp(-z))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=os.path.join(HERE, "heval-demo"))
    ap.add_argument("--hasil", default=os.path.join(HERE, "hasil_demo"))
    ap.add_argument("--model", default=os.path.join(HERE, "model_agregator.json"))
    ap.add_argument("--web", default=os.path.join(HERE, "web"))
    a = ap.parse_args()

    model = json.load(open(a.model, encoding="utf-8"))
    with open(os.path.join(a.data, "screens.csv"), newline="", encoding="utf-8") as fh:
        screens = list(csv.DictReader(fh))
    ids = {s["id"] for s in screens}
    outs, configs, failed = load_outputs(a.hasil, ids)
    missing = [c for c in model["konfigurasi"] if c not in configs]
    if missing:
        print(f"PERINGATAN: {len(missing)} konfigurasi belum ada hasilnya (dianggap 0): {missing}")

    os.makedirs(os.path.join(a.web, "images"), exist_ok=True)
    data = []
    n_box = n_find = 0
    for s in screens:
        sid = s["id"]
        dom = json.load(open(os.path.join(a.data, "dom", f"{sid}.json"), encoding="utf-8"))
        shutil.copy(os.path.join(a.data, s["image_url"]), os.path.join(a.web, "images", f"{sid}.png"))
        heur = []
        for h in HEURISTICS:
            feats, votes, items = {}, {}, {}
            for cfg in model["konfigurasi"]:
                viol = [v for v in outs.get((sid, cfg), []) if v.get("heuristic") == h]
                feats[f"biner:{cfg}"] = 1.0 if viol else 0.0
                votes[cfg] = 1 if viol else 0
                for v in viol:
                    desc = v.get("element") or ""
                    el, sc = locate(desc, dom, v.get("justification") or "")
                    key = (el["x"], el["y"], el["w"], el["h"]) if el else ("halaman",)
                    it = items.setdefault(key, {
                        "box": {k: el[k] for k in ("x", "y", "w", "h")} if el else None,
                        "page_box": ({"x": el.get("px", el["x"]), "y": el.get("py", el["y"] + dom.get("scrollY", 0)),
                                      "w": el.get("pw", el["w"]), "h": el.get("ph", el["h"])} if el else None),
                        "selector": el.get("selector") if el else None,
                        "teks_elemen": (el.get("text") or el.get("aria") or el.get("alt") or "")[:80] if el else None,
                        "elemen_dom": el_label(el) if el else None,
                        "tag": el["tag"] if el else None, "temuan": []})
                    it["temuan"].append({
                        "konfigurasi": cfg, "elemen": desc, "alasan": v.get("justification") or "",
                        "saran": v.get("suggestion") or "", "severity": v.get("severity"), "skor_cocok": sc})
                    n_find += 1
            p = predict(model, feats, h)
            items = sorted(items.values(), key=lambda i: (i["box"] is None, -len(i["temuan"])))
            n_box += sum(1 for i in items if i["box"])
            per_model = {m: sum(votes[c] for c in votes if c.startswith(m + "|")) for m in MODEL_LABEL}
            heur.append({"h": h, "nama": H_NAMES[h], "peluang": round(p, 3), "positif": p >= model["ambang"],
                         "suara": sum(votes.values()), "suara_per_model": per_model, "suara_konfigurasi": votes,
                         "lokasi": items})
        data.append({"id": sid, "judul": s["title"], "url": s.get("url", ""), "gambar": f"images/{sid}.png",
                     "scrollY": dom.get("scrollY", 0),
                     "pengambilan": s["capture_settings"],
                     "gagal_urai": sorted(c for (x, c) in failed if x == sid), "heuristik": heur})

    meta = {"dibuat": datetime.now().strftime("%Y-%m-%d %H:%M"), "ambang": model["ambang"],
            "label_agregator": model["label"], "hiperparameter": model["hiperparameter"],
            "konfigurasi": model["konfigurasi"], "model_label": MODEL_LABEL,
            "kolom": model["kolom"], "koefisien": model["koefisien"], "intersep": model["intersep"]}
    payload = json.dumps({"meta": meta, "screens": data}, ensure_ascii=False)
    with open(os.path.join(a.web, "data.js"), "w", encoding="utf-8") as fh:
        fh.write("window.DEMO = " + payload + ";\n")
    with open(os.path.join(HERE, "hasil_demo.json"), "w", encoding="utf-8") as fh:   # dibaca periksa.py
        fh.write(payload)
    pos = sum(h["positif"] for d in data for h in d["heuristik"])
    print(f"{len(data)} screen, {pos} heuristik positif menurut agregator (ambang {model['ambang']}), "
          f"{n_find} temuan model, {n_box} lokasi elemen tertandai. Buka {os.path.join(a.web, 'index.html')}")


if __name__ == "__main__":
    main()
